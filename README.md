# Blender Cloud MCP

A starter remote MCP service that runs Blender in background mode and exposes bounded 3D-generation tools to Claude Web.

## Current implementation

- `blender_status`: checks the Blender binary.
- `create_3d_scene`: creates a low-poly fantasy village or a simple stylized humanoid character.
- Outputs: PNG preview, GLB export, and native BLEND project.
- Streamable HTTP MCP endpoint: `/mcp`.
- Health endpoint: `/health`.
- Artifact downloads: `/files/{filename}` (temporary and protected by an API key).

The generator accepts constrained scene types and detail levels. It does not execute arbitrary Python supplied by Claude.

## Deploy to Render

1. Sign in to Render and choose **New > Web Service**.
2. Connect GitHub and select `lelamsn96-blip/Blender-Cloud-MCP`.
3. Select the Docker runtime (Render detects the Dockerfile) and choose the Free plan for a test.
4. Set the health-check path to `/health`.
5. Add these environment variables:
   - `PUBLIC_BASE_URL`: the service's public HTTPS origin, e.g. `https://your-service.onrender.com` (no trailing slash).
   - `BLENDER_API_KEY`: create a long random secret (at least 32 characters). Keep it private; do not commit it to GitHub or send it in chat.
6. Deploy and wait for the build to finish.
7. Open `https://YOUR-SERVICE.onrender.com/health`. It should report `"status":"ok"` and `"blender_found":true`.
8. The MCP URL is `https://YOUR-SERVICE.onrender.com/mcp`.

Render's free web services sleep after 15 minutes without traffic, take about a minute to wake, have an ephemeral filesystem, and can restart. Temporary PNG/GLB/BLEND files may disappear after a restart. Blender rendering may also exceed the available resources on a free instance. Treat the free deployment as an experiment, not a guaranteed always-on renderer.

## Connect Claude Web

Claude's remote custom connector must use the deployed public HTTPS MCP URL:

`https://YOUR-SERVICE.onrender.com/mcp`

In Claude, add a custom connector and choose API key authentication. Send the key as a Bearer token using the same value configured as `BLENDER_API_KEY`. Do not use the GitHub repository URL as the MCP URL.

Claude connects to remote MCP from Anthropic's cloud, so the service must be publicly reachable over HTTPS on port 443. See Anthropic's current guide:
https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp

## Security

- The MCP endpoint requires an API key.
- The health endpoint reveals only basic service status.
- Artifact links include a temporary access token; do not share them publicly.
- Do not add arbitrary shell or Python execution tools.
- Rotate the API key in Render and Claude if it is exposed.

## Important

A successful GitHub commit or Render build does not prove that Blender can render. Verify the health endpoint, then call `blender_status`, then test `create_3d_scene` with `detail_level=1`.
