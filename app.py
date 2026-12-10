import os
import secrets
import subprocess
import sys
import uuid
from pathlib import Path
from urllib.parse import quote

from mcp.server.fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, PlainTextResponse
from starlette.routing import Route

ARTIFACT_DIR = Path(os.getenv("ARTIFACT_DIR", "/tmp/blender-artifacts"))
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
BLENDER_BIN = os.getenv("BLENDER_BIN", "/usr/bin/blender")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
API_KEY = os.getenv("BLENDER_API_KEY", "")

mcp = FastMCP("Blender Cloud MCP", stateless_http=True, json_response=True)


def _auth_ok(request: Request) -> bool:
    if not API_KEY:
        return False
    auth = request.headers.get("authorization", "")
    bearer_ok = secrets.compare_digest(auth, f"Bearer {API_KEY}")
    query_key = request.query_params.get("token", "")
    query_ok = bool(query_key) and secrets.compare_digest(query_key, API_KEY)
    return bearer_ok or query_ok


async def health(request: Request):
    return JSONResponse({
        "status": "ok",
        "blender_found": Path(BLENDER_BIN).exists(),
        "api_key_configured": bool(API_KEY),
    })


async def download_artifact(request: Request):
    if not _auth_ok(request):
        return PlainTextResponse("Unauthorized", status_code=401)
    name = request.path_params["filename"]
    if Path(name).name != name:
        return PlainTextResponse("Invalid filename", status_code=400)
    path = ARTIFACT_DIR / name
    if not path.is_file():
        return PlainTextResponse("Artifact not found (free-host files may expire after restart)", status_code=404)
    media = {
        ".png": "image/png",
        ".glb": "model/gltf-binary",
        ".blend": "application/octet-stream",
    }.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(path, media_type=media, filename=name)


@mcp.tool()
def blender_status() -> str:
    """Check whether Blender is installed and whether the remote service is configured."""
    try:
        result = subprocess.run(
            [BLENDER_BIN, "--version"], capture_output=True, text=True, timeout=15, check=True
        )
        version = (result.stdout.splitlines() or ["Blender available"])[0]
    except Exception as exc:
        return f"Blender check failed: {type(exc).__name__}: {exc}"
    return f"{version}. Artifact storage: temporary. Public URL configured: {bool(PUBLIC_BASE_URL)}."


@mcp.tool()
def create_3d_scene(scene_type: str = "village", detail_level: int = 2) -> str:
    """Create a stylized low-poly fantasy village or a simple humanoid character. Returns PNG, GLB, and BLEND files. scene_type must be 'village' or 'character'; detail_level must be 1, 2, or 3."""
    if scene_type not in {"village", "character"}:
        return "Invalid scene_type. Choose 'village' or 'character'."
    if detail_level not in {1, 2, 3}:
        return "Invalid detail_level. Choose 1, 2, or 3."
    if not PUBLIC_BASE_URL:
        return "Server setup incomplete: PUBLIC_BASE_URL has not been configured."
    if not API_KEY:
        return "Server setup incomplete: BLENDER_API_KEY has not been configured."
    if not Path(BLENDER_BIN).exists():
        return "Blender executable was not found on this host."

    job_id = uuid.uuid4().hex[:12]
    config_path = ARTIFACT_DIR / f"{job_id}.json"
    script_path = Path(__file__).with_name("blender_job.py")
    outputs = {
        "png": ARTIFACT_DIR / f"{job_id}.png",
        "glb": ARTIFACT_DIR / f"{job_id}.glb",
        "blend": ARTIFACT_DIR / f"{job_id}.blend",
    }
    import json
    config_path.write_text(json.dumps({
        "scene_type": scene_type,
        "detail_level": detail_level,
        "png": str(outputs["png"]),
        "glb": str(outputs["glb"]),
        "blend": str(outputs["blend"]),
    }), encoding="utf-8")

    try:
        proc = subprocess.run(
            [BLENDER_BIN, "--background", "--factory-startup", "--python", str(script_path),
             "--", str(config_path)],
            capture_output=True, text=True, timeout=150, check=False,
        )
    except subprocess.TimeoutExpired:
        config_path.unlink(missing_ok=True)
        return "Blender render timed out after 150 seconds. Try detail_level=1 or a smaller free host workload."
    finally:
        config_path.unlink(missing_ok=True)

    if proc.returncode != 0 or not all(p.exists() and p.stat().st_size > 0 for p in outputs.values()):
        tail = (proc.stderr or proc.stdout or "No Blender log output")[-3500:]
        return f"Blender job failed (exit {proc.returncode}). Host may not have enough RAM/CPU. Log tail:\n{tail}"

    links = []
    for label, path in outputs.items():
        url = f"{PUBLIC_BASE_URL}/files/{quote(path.name)}?token={quote(API_KEY)}"
        links.append(f"{label.upper()}: {url}")
    return "Scene created successfully. These files are temporary and may disappear after a free-host restart:\n" + "\n".join(links)


app = mcp.streamable_http_app(
    host="0.0.0.0",
    stateless_http=True,
    json_response=True,
    custom_starlette_routes=[
        Route("/health", health, methods=["GET"]),
        Route("/files/{filename:str}", download_artifact, methods=["GET"]),
    ],
)


class ApiKeyMiddleware:
    """Require a bearer key for MCP calls and a query token for artifact downloads."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope.get("path", "")
        if path == "/health":
            return await self.app(scope, receive, send)
        headers = {k.decode("latin1").lower(): v.decode("latin1") for k, v in scope.get("headers", [])}
        query = scope.get("query_string", b"").decode("latin1")
        from urllib.parse import parse_qs
        query_token = parse_qs(query).get("token", [""])[0]
        bearer = headers.get("authorization", "")
        allowed = bool(API_KEY) and (
            secrets.compare_digest(bearer, f"Bearer {API_KEY}") or
            (path.startswith("/files/") and bool(query_token) and secrets.compare_digest(query_token, API_KEY))
        )
        if not allowed:
            body = b"Unauthorized"
            await send({"type": "http.response.start", "status": 401,
                        "headers": [(b"content-type", b"text/plain; charset=utf-8"),
                                    (b"content-length", str(len(body)).encode())]})
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(scope, receive, send)


app = ApiKeyMiddleware(app)
