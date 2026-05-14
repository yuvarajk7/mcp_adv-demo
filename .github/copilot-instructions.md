# MCP Adv Demo — Copilot Instructions

## Project overview
This repository is a minimal MCP HTTP demo for tool-enabled LLM workflows.

Key components:
- `mcp_http_server.py` — FastMCP HTTP server exposing MCP tools, resources, and prompts.
- `mcp_http_client_base.py` — HTTP MCP client base used by both GUI clients and the OpenAI host.
- `mcp_http_client_app.py` — Gradio GUI client for exploring server tools, resources, and prompts.
- `mcp_http_host_app.py` — OpenAI-based host app that attempts to invoke MCP tools and synthetic helpers via function calling.
- `workspace/` — sample workspace files and readme.

## How to run

Using UV package manager (recommended):
```bash
# Sync dependencies
uv sync

# Terminal 1: Start the server
uv run python mcp_http_server.py

# Terminal 2: Start the client UI
uv run python mcp_http_client_app.py http://127.0.0.1:8000 workspace

# Terminal 3: Start the AI host UI
uv run python mcp_http_host_app.py http://127.0.0.1:8000 workspace
```

Or with traditional venv:
```bash
source .venv/bin/activate
python mcp_http_server.py
python mcp_http_client_app.py http://127.0.0.1:8000 workspace
python mcp_http_host_app.py http://127.0.0.1:8000 workspace
```

## Agent guidance
- Prefer using the servers existing MCP tools first.
- If the user asks to inspect or modify workspace files, check whether the host app already exposes a tool for it.
- The trusted workspace root is the `workspace/` directory under the repository.
- Avoid editing `.venv/` or generated files.

## What to look for
- Tool list and prompt discovery behavior is implemented in `mcp_http_host_app.py`.
- The host app may need normalization for MCP resource and prompt response formats.
- The server defines file operations in `mcp_http_server.py`.
- The client GUI shows how tools, resources, and prompts are listed.

## Common tasks
- Fix tool schema generation when the OpenAI SDK rejects non-string descriptions.
- Ensure prompt listing and prompt retrieval use the correct MCP response fields.
- Keep `mcp_http_host_app.py` and `mcp_http_client_app.py` consistent in how they handle `list_tools`, `list_resources`, and `list_prompts` results.

## Notes for the agent
- This is not a full production system; it is a demo for HTTP MCP integration.
- Do not assume prompts or resources are always returned as plain lists; they may be wrapped in `prompts`, `resourceTemplates`, `meta`, or similar response fields.
- The model should call tools when possible rather than only returning manual instructions.
