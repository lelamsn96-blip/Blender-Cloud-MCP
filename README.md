# Blender Cloud MCP

A small remote MCP service that runs Blender in background mode and exposes a restricted scene-generation tool to Claude Web.

## Status

This repository is a **starter implementation**, not a verified live deployment. It needs a public HTTPS host that can run the Docker image and the Blender binary. GitHub stores the code; GitHub Pages alone cannot run Blender or host an MCP server.

## What it is designed to do

- Generate a procedural low-poly fantasy village or stylized character.
- Render a PNG preview.
- Export a GLB model/scene and a native BLEND project.
- Return temporary download links from the running service.
- Expose tools over Streamable HTTP at `/mcp`.

The generator accepts constrained parameters; it does not execute arbitrary Python supplied by Claude.

## Deploy (when a suitable host is available)

1. Create a web service from this GitHub repository.
2. Select **Docker** as the runtime.
3. Set the health-check path to `/health`.
4. Set `PUBLIC_BASE_URL` to the service's public HTTPS origin (no trailing slash).
5. Deploy and wait for `/health` to return `{"status":"ok"}`.
6. Test `https://YOUR-HOST/mcp` with an MCP-compatible client.

### Free-hosting limitation

Free web services commonly sleep when idle and may have tight RAM, CPU, execution-time, and ephemeral-storage limits. Blender can exceed the memory available on some free plans. A successful GitHub build does **not** prove that Blender can render on the host. Check the host's current limits and run the health and generation tests before connecting Claude.

## Claude Web

Claude's custom connector must point to the deployed public HTTPS MCP URL:

`https://YOUR-HOST/mcp`

Claude connects to the server from Anthropic's cloud, so localhost, private-network URLs, and GitHub repository URLs will not work. Claude Free currently allows one custom connector. See Anthropic's current instructions: https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp

## Safety and limits

- Do not expose this service without access controls if you add private or costly hosting.
- The current sample has bounded generation parameters and no arbitrary shell/code tool.
- Download links are temporary and files may disappear when a free host restarts.
- Do not put passwords, API keys, or other secrets in this repository.
