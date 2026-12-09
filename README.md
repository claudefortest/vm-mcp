# vm-mcp

A small [MCP](https://modelcontextprotocol.io) server that turns a VM into an agent workspace:
run shell/Python, read/write/edit files, search, background processes. Works with Claude (claude.ai
custom connectors, Claude Desktop, Claude Code) or any MCP client.

## Tools

| Group | Tools |
|---|---|
| Execute | `shell`, `python`, `spawn`, `processes`, `kill` |
| Files | `read_file`, `write_file`, `append_file`, `edit_file`, `move`, `delete`, `download` |
| Explore | `list_dir`, `search`, `find_files`, `system_info` |

## Quick start (remote, for Claude)

```bash
git clone https://github.com/claudefortest/vm-mcp && cd vm-mcp
./run.sh
```

`run.sh` creates a venv, installs deps, generates a secret in `.token`, starts the server on
`127.0.0.1:8000`, and, if [`cloudflared`](https://github.com/cloudflare/cloudflared) is installed,
opens a free HTTPS tunnel and prints your connector URL:

```
https://<random>.trycloudflare.com/<secret>/mcp
```

**In claude.ai:** Settings → Connectors → Add custom connector → paste that URL (leave OAuth blank).
Quick tunnels change URL on restart; for a stable one use a named Cloudflare tunnel, Tailscale Funnel,
or Caddy/nginx with your own domain.

> Claude connects from Anthropic's cloud, so the server must be reachable over public HTTPS.
> claude.ai connectors can't send custom headers, so the secret lives in the URL path.
> Treat the URL like a root password.

## Local (stdio)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
claude mcp add vm -- $PWD/.venv/bin/python $PWD/server.py
```

## Manual HTTP

```bash
VM_MCP_TOKEN=<secret> .venv/bin/python server.py --http --host 127.0.0.1 --port 8000
# URL:    http://host:8000/<secret>/mcp
# or:     http://host:8000/mcp  with header  Authorization: Bearer <secret>
```

HTTP mode refuses to start without `VM_MCP_TOKEN`.

## Config (env)

| Var | Default | Purpose |
|---|---|---|
| `VM_MCP_TOKEN` | – | Secret, required for HTTP mode |
| `VM_MCP_ROOT` | `/` | Jail the file tools to this directory (not `shell`/`python`) |
| `VM_MCP_CWD` | `$HOME` | Default working directory |
| `VM_MCP_MAX_OUT` | `50000` | Max chars returned per call |

## Security

This gives whoever holds the URL full code execution. Run it on a disposable VM as a **non-root** user,
rotate `.token` (delete it and rerun) if the URL leaks, and don't commit it.

## Run as a service (optional)

```ini
# /etc/systemd/system/vm-mcp.service
[Service]
User=agent
WorkingDirectory=/home/agent/vm-mcp
ExecStart=/home/agent/vm-mcp/run.sh
Restart=always
[Install]
WantedBy=multi-user.target
```
