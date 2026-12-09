#!/usr/bin/env bash
# creates .venv and installs deps (works on PEP 668 / Debian systems)
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
echo "done. run: .venv/bin/python server.py"
