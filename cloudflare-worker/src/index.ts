import { McpServer } from "@modelcontextprotocol/server";
import { createMcpHandler } from "agents/mcp/server";
import { z } from "zod";

interface Env {
  MCP_API_KEY: string;
  GITHUB_TOKEN: string;
}

const OWNER = "lelamsn96-blip";
const REPO = "Blender-Cloud-MCP";
const WORKFLOW = "blender-render.yml";
const API = "https://api.github.com";

function auth(request: Request, env: Env): boolean {
  const configuredKey = (env.MCP_API_KEY ?? "").trim();
  const authorization = (request.headers.get("authorization") ?? "").trim();

  // Claude may format the API-key header with a Bearer scheme. Accept both
  // "Bearer <key>" and a raw key, while comparing the secret exactly.
  const bearerMatch = authorization.match(/^Bearer\s+(.+)$/i);
  const suppliedKey = (bearerMatch ? bearerMatch[1] : authorization).trim();

  const validConfiguration = configuredKey.length >= 32;
  const validRequest = suppliedKey.length > 0 && suppliedKey === configuredKey;

  if (!validConfiguration || !validRequest) {
    // Never log either secret; these fields only identify the failure class.
    console.warn("MCP authentication rejected", {
      secretConfigured: validConfiguration,
      authorizationPresent: authorization.length > 0,
      bearerScheme: Boolean(bearerMatch),
      suppliedKeyLength: suppliedKey.length,
      configuredKeyLength: configuredKey.length,
    });
  }

  return validConfiguration && validRequest;
}

async function github(env: Env, path: string, init: RequestInit = {}) {
  return fetch(`${API}${path}`, {
    ...init,
    headers: {
      Accept: "application/vnd.github+json",
      "User-Agent": "Blender-Cloud-MCP/1.0",
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      "X-GitHub-Api-Version": "2022-11-28",
      "Content-Type": "application/json",
      ...(init.headers ?? {}),
    },
  });
}

function createServer(env: Env) {
  const server = new McpServer({ name: "Blender Cloud MCP", version: "1.0.0" });

  server.registerTool(
    "start_blender_job",
    {
      description: "Start a Blender background render on GitHub Actions. The result is a PNG preview, GLB model, and BLEND project artifact. This is an on-demand job, not a live Blender session.",
      inputSchema: {
        scene_type: z.enum(["village", "character"]).describe("Type of scene to create"),
        detail_level: z.number().int().min(1).max(3).default(1).describe("Detail level from 1 to 3; use 1 for the first test"),
      },
    },
    async ({ scene_type, detail_level }) => {
      const response = await github(env, `/repos/${OWNER}/${REPO}/actions/workflows/${WORKFLOW}/dispatches`, {
        method: "POST",
        body: JSON.stringify({
          ref: "main",
          inputs: { scene_type, detail_level: String(detail_level) },
        }),
      });
      if (!response.ok && response.status !== 204) {
        const body = await response.text();
        return { isError: true, content: [{ type: "text", text: `GitHub rejected the render request (${response.status}): ${body.slice(0, 1200)}` }] };
      }
      return {
        content: [{
          type: "text",
          text: `Render queued for scene_type=${scene_type}, detail_level=${detail_level}. Open the Actions page to watch it: https://github.com/${OWNER}/${REPO}/actions/workflows/${WORKFLOW}. When it finishes, use check_blender_job with the run ID shown in the run URL. Artifacts are retained for 7 days.`,
        }],
      };
    },
  );

  server.registerTool(
    "check_blender_job",
    {
      description: "Check a Blender GitHub Actions run and find its downloadable artifact when finished.",
      inputSchema: {
        run_id: z.string().regex(/^\d{1,20}$/).describe("Numeric GitHub Actions run ID from the run URL"),
      },
    },
    async ({ run_id }) => {
      const response = await github(env, `/repos/${OWNER}/${REPO}/actions/runs/${run_id}`);
      if (!response.ok) {
        return { isError: true, content: [{ type: "text", text: `Could not read run (${response.status}). Check the run ID and GitHub token permissions.` }] };
      }
      const run = await response.json() as {
        status: string; conclusion: string | null; html_url: string; name: string;
      };
      let artifactText = "Artifacts are not available yet.";
      if (run.status === "completed") {
        const ar = await github(env, `/repos/${OWNER}/${REPO}/actions/runs/${run_id}/artifacts`);
        if (ar.ok) {
          const data = await ar.json() as { artifacts?: Array<{ name: string; expired: boolean; archive_download_url: string }> };
          const available = (data.artifacts ?? []).filter(a => !a.expired);
          artifactText = available.length
            ? available.map(a => `${a.name}: ${a.archive_download_url}`).join("\\n")
            : "No unexpired artifacts found.";
        }
      }
      return {
        content: [{
          type: "text",
          text: `Run: ${run.name}\\nStatus: ${run.status}\\nConclusion: ${run.conclusion ?? "not finished"}\\nRun page: ${run.html_url}\\n${artifactText}`,
        }],
      };
    },
  );

  return server;
}

export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext) {
    if (new URL(request.url).pathname === "/health") {
      return new Response("ok", { status: 200 });
    }
    if (!auth(request, env)) return new Response("Unauthorized", { status: 401 });
    return createMcpHandler(() => createServer(env), { route: "/mcp" })(request, env, ctx);
  },
};
