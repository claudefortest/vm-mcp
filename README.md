# vm-mcp

A small [MCP](https://modelcontextprotocol.io) server that turns a VM into an agent workspace.

## Tools

| Group | Tools |
|---|---|
| Execute | `shell`, `python`, `spawn`, `processes`, `kill` |
| Files | `read_file`, `write_file`, `append_file`, `edit_file`, `move`, `delete`, `download` |
| Explore | `list_dir`, `search`, `find_files`, `system_info` |

## Install

```bash
git clone https://github.com/claudefortest/vm-mcp && cd vm-mcp
./setup.sh        # makes .venv and installs deps (needed on Debian/Ubuntu, PEP 668)
```

## Use it

**Claude Code (local, stdio, no tunnel needed):**

```bash
claude mcp add vm -- $(pwd)/.venv/bin/python $(pwd)/server.py
```

**Claude Desktop**, in `claude_desktop_config.json`:

```json
{"mcpServers": {"vm": {"command": "/abs/path/vm-mcp/.venv/bin/python", "args": ["/abs/path/vm-mcp/server.py"]}}}
```

**claude.ai / mobile app** (needs a public HTTPS URL, so tunnel it):

```bash
export VM_MCP_PATH=$(openssl rand -hex 24)       # secret URL path = your auth
.venv/bin/python server.py --http --port 8000 &
cloudflared tunnel --url http://localhost:8000    # or: ngrok http 8000
```

Then in Claude: Settings → Connectors → Add custom connector →
`https://<tunnel-host>/<VM_MCP_PATH>/mcp`

claude.ai connectors can't send a custom bearer header, so the unguessable path is the secret.
`VM_MCP_TOKEN` (Bearer auth) also works for clients that can send headers. HTTP mode refuses to start with neither set.

## Config (env)

| Var | Default | Purpose |
|---|---|---|
| `VM_MCP_ROOT` | `/` | Jail file tools to this directory |
| `VM_MCP_CWD` | `$HOME` | Default working directory |
| `VM_MCP_MAX_OUT` | `50000` | Max chars returned per call |
| `VM_MCP_PATH` | – | Secret URL prefix for HTTP mode (`/<path>/mcp`) |
| `VM_MCP_TOKEN` | – | Bearer token for HTTP mode |

> ⚠️ This server gives full shell access. `VM_MCP_ROOT` only restricts the file tools, not `shell`/`python`.
> Anyone with your tunnel URL can run commands as the user running the server. Treat it like an SSH key,
> don't share it, and kill the tunnel when you're done. Avoid running as root on a machine you care about.
