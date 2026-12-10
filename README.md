# Blender Cloud MCP

Create Blender scenes on demand from Claude Web without keeping a Blender server running.

## Architecture

- **Claude Web** connects to the Cloudflare Worker at `/mcp`.
- **Cloudflare Workers** exposes two MCP tools and securely calls the GitHub Actions API.
- **GitHub Actions** installs Blender on a temporary runner, generates a scene, and uploads PNG, GLB, and BLEND outputs as a 7-day artifact.

This is an on-demand batch renderer, not a live interactive Blender session. The Worker does not run Blender itself.

## Available MCP tools

- `start_blender_job(scene_type, detail_level)`: queues a render. Supported scene types: `village`, `character`. Detail: 1–3. Start with 1.
- `check_blender_job(run_id)`: reports job status and the GitHub artifact download endpoint after completion.

The workflow validates the generated PNG, GLB, and BLEND files before uploading them.

## 1. Enable GitHub Actions

Open the repository's **Actions** tab and enable workflows if GitHub asks. The repository must remain public to use the standard public-repository Actions allowance. GitHub's current hosted-runner limits and terms apply; verify them in GitHub's billing documentation before frequent use.

## 2. Create a GitHub token for the Worker

Create a fine-grained personal access token restricted to this repository only, with:
- Repository access: only `Blender-Cloud-MCP`
- Repository permissions: **Actions: Read and write**

Do not paste the token into chat, source files, or commits. Store it only as a Cloudflare Worker secret named `GITHUB_TOKEN`. If exposed, revoke it immediately.

## 3. Deploy the Cloudflare Worker

Open the `cloudflare-worker` folder in the GitHub repository. In Cloudflare Dashboard, create a Worker and deploy this project using the Cloudflare Workers build/deploy flow, or use Wrangler from a development environment.

Worker settings:
- Build directory: `cloudflare-worker`
- Build command: `npm install`
- Deploy command: `npx wrangler deploy`

Add these Worker secrets:
- `MCP_API_KEY`: a long random secret (at least 32 characters)
- `GITHUB_TOKEN`: the fine-grained token described above

Never commit either secret or send it in chat.

After deployment, test:
- `https://YOUR-WORKER.workers.dev/health` should return `ok`.
- MCP endpoint: `https://YOUR-WORKER.workers.dev/mcp`.

## 4. Connect Claude Web

In Claude, open **Customize → Connectors → Add custom connector**. Enter the MCP URL above. Set API-key authentication and send the key as an Authorization Bearer token using the same value as `MCP_API_KEY`.

Claude Free currently allows one custom remote MCP connector. The connector must be publicly reachable over HTTPS.

## 5. Test the complete pipeline

1. Call `start_blender_job` with `scene_type=village` and `detail_level=1`.
2. Open the GitHub Actions run page returned by the tool.
3. Wait for the run to complete successfully.
4. Copy the numeric run ID from its URL and call `check_blender_job`.
5. Download the artifact from the run's Artifacts section. It contains:
   - `preview.png`
   - `scene.glb`
   - `scene.blend`

Artifacts expire after 7 days. Download anything you want to keep.

## Security and limitations

- The MCP route requires `Authorization: Bearer <MCP_API_KEY>`.
- The Worker holds the GitHub token as a secret and exposes only the two bounded tools above.
- The renderer accepts only the two predefined scene types and detail levels 1–3. It does not execute arbitrary Python or shell commands supplied by Claude.
- GitHub Actions is temporary compute; this does not provide a continuously running Blender desktop or persistent storage.
- Public repositories can expose source code and workflow logs. Never store secrets, personal data, or private assets in the repository.
- GitHub Actions quotas, concurrency, artifact retention, and acceptable-use policies apply.

## Original Render deployment

The previous Render Docker deployment files remain in the repository as an optional experiment. The recommended free test path is now Cloudflare Worker + GitHub Actions, because the small Render Free instance is not suitable for Blender rendering.
