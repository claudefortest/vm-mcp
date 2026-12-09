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
pip install -r requirements.txt
```

## Run

**stdio** (Claude Desktop / Claude Code):

```bash
claude mcp add vm -- python /path/to/vm-mcp/server.py
```

**HTTP** (remote VM):

```bash
VM_MCP_TOKEN=$(openssl rand -hex 24) python server.py --http --host 0.0.0.0 --port 8000
# endpoint: http://<vm>:8000/mcp   header: Authorization: Bearer <token>
```

## Config (env)

| Var | Default | Purpose |
|---|---|---|
| `VM_MCP_ROOT` | `/` | Jail file tools to this directory |
| `VM_MCP_CWD` | `$HOME` | Default working directory |
| `VM_MCP_MAX_OUT` | `50000` | Max chars returned per call |
| `VM_MCP_TOKEN` | – | Bearer token for HTTP mode (required off-localhost) |

> ⚠️ This server gives full shell access. `VM_MCP_ROOT` only restricts the file tools, not `shell`/`python`.
> Run it on a disposable VM, behind a token, ideally over TLS or a tunnel.
