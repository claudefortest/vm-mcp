#!/usr/bin/env bash
# One-shot: venv + deps + secret + server (+ public HTTPS tunnel if cloudflared is installed).
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8000}"

[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt

[ -f .token ] || { openssl rand -hex 24 > .token; chmod 600 .token; }
export VM_MCP_TOKEN="$(cat .token)"

.venv/bin/python server.py --http --host 127.0.0.1 --port "$PORT" &
SERVER=$!
trap 'kill $SERVER ${TUNNEL:-} 2>/dev/null' EXIT

if command -v cloudflared >/dev/null; then
  cloudflared tunnel --url "http://127.0.0.1:$PORT" --no-autoupdate 2>&1 | while read -r line; do
    if [[ "$line" =~ (https://[a-z0-9-]+\.trycloudflare\.com) ]]; then
      echo; echo ">>> Add this as a custom connector in Claude:"
      echo ">>> ${BASH_REMATCH[1]}/$VM_MCP_TOKEN/mcp"; echo
    fi
  done &
  TUNNEL=$!
else
  echo "cloudflared not found: local URL is http://127.0.0.1:$PORT/$VM_MCP_TOKEN/mcp"
  echo "install it (https://github.com/cloudflare/cloudflared) or put your own HTTPS proxy in front."
fi
wait $SERVER
