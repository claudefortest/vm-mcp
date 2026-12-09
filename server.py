"""vm-mcp: a small MCP server that gives an agent a VM to work in.

Tools: shell, python, read/write/edit/append files, list/tree/search, move/delete,
upload/download via URL, background processes, system info.

Run:
  python server.py                       # stdio (for Claude Desktop / Claude Code)
  VM_MCP_PATH=<random> python server.py --http   # streamable HTTP at /<random>/mcp
"""
import argparse, os, shutil, signal, subprocess, sys, tempfile, urllib.request
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

ROOT = Path(os.environ.get("VM_MCP_ROOT", "/")).resolve()  # set to jail file tools
CWD = Path(os.environ.get("VM_MCP_CWD", Path.home())).resolve()
MAX_OUT = int(os.environ.get("VM_MCP_MAX_OUT", 50_000))

# Host-header check off: we sit behind a tunnel/proxy and gate access with VM_MCP_TOKEN instead.
mcp = FastMCP("vm-mcp", transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))
_procs: dict[int, subprocess.Popen] = {}


def _p(path: str) -> Path:
    p = Path(path).expanduser()
    p = (p if p.is_absolute() else CWD / p).resolve()
    if ROOT != Path("/") and not p.is_relative_to(ROOT):
        raise PermissionError(f"{p} is outside VM_MCP_ROOT={ROOT}")
    return p


def _clip(s: str) -> str:
    return s if len(s) <= MAX_OUT else s[: MAX_OUT // 2] + "\n...[truncated]...\n" + s[-MAX_OUT // 2 :]


def _run(cmd, timeout, cwd=None, stdin=None, shell=False) -> str:
    try:
        r = subprocess.run(cmd, shell=shell, cwd=_p(cwd) if cwd else CWD, input=stdin,
                           capture_output=True, text=True, timeout=timeout)
        return _clip(f"exit={r.returncode}\n--- stdout ---\n{r.stdout}\n--- stderr ---\n{r.stderr}")
    except subprocess.TimeoutExpired as e:
        return _clip(f"TIMEOUT after {timeout}s\n{(e.stdout or b'').decode(errors='ignore') if isinstance(e.stdout, bytes) else e.stdout or ''}")


# ---------- execution ----------
@mcp.tool()
def shell(command: str, timeout: int = 120, cwd: str = "") -> str:
    """Run a bash command. Returns exit code, stdout, stderr."""
    return _run(["bash", "-lc", command], timeout, cwd or None)


@mcp.tool()
def python(code: str, timeout: int = 120, cwd: str = "") -> str:
    """Execute Python code in a fresh interpreter."""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(code)
    try:
        return _run([sys.executable, f.name], timeout, cwd or None)
    finally:
        os.unlink(f.name)


@mcp.tool()
def spawn(command: str, cwd: str = "") -> str:
    """Start a long-running background process (servers, watchers). Returns its pid."""
    log = tempfile.NamedTemporaryFile("w", prefix="vm-mcp-", suffix=".log", delete=False)
    p = subprocess.Popen(["bash", "-lc", command], cwd=_p(cwd) if cwd else CWD,
                         stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    _procs[p.pid] = p
    return f"pid={p.pid} log={log.name}"


@mcp.tool()
def processes() -> str:
    """List background processes started with spawn and their status."""
    return "\n".join(f"{pid}: {'running' if p.poll() is None else f'exited {p.returncode}'}"
                     for pid, p in _procs.items()) or "none"


@mcp.tool()
def kill(pid: int, sig: int = 15) -> str:
    """Send a signal (default SIGTERM) to a process group started with spawn."""
    os.killpg(os.getpgid(pid), sig)
    return f"sent {sig} to {pid}"


# ---------- files ----------
@mcp.tool()
def read_file(path: str, start: int = 1, end: int = 0) -> str:
    """Read a text file. Optional 1-indexed inclusive line range (end=0 means to EOF). Lines are numbered."""
    lines = _p(path).read_text(errors="replace").splitlines()
    end = end or len(lines)
    return _clip("\n".join(f"{i}\t{l}" for i, l in enumerate(lines[start - 1 : end], start)))


@mcp.tool()
def write_file(path: str, content: str) -> str:
    """Create or overwrite a file (parent dirs are created)."""
    p = _p(path); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(content)
    return f"wrote {len(content)} chars to {p}"


@mcp.tool()
def append_file(path: str, content: str) -> str:
    """Append text to a file."""
    p = _p(path); p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f: f.write(content)
    return f"appended {len(content)} chars to {p}"


@mcp.tool()
def edit_file(path: str, old: str, new: str, replace_all: bool = False) -> str:
    """Replace `old` with `new`. `old` must be unique unless replace_all is true."""
    p = _p(path); s = p.read_text(); n = s.count(old)
    if n == 0: return "error: old string not found"
    if n > 1 and not replace_all: return f"error: old string found {n} times; add context or set replace_all"
    p.write_text(s.replace(old, new)); return f"replaced {n} occurrence(s)"


@mcp.tool()
def list_dir(path: str = ".", depth: int = 1) -> str:
    """List a directory up to `depth` levels. Directories end with /."""
    base, out = _p(path), []
    def walk(d: Path, lvl: int):
        for e in sorted(d.iterdir()):
            out.append("  " * lvl + e.name + ("/" if e.is_dir() else f"  ({e.stat().st_size}b)"))
            if e.is_dir() and lvl + 1 < depth and not e.is_symlink(): walk(e, lvl + 1)
    walk(base, 0)
    return _clip("\n".join(out))


@mcp.tool()
def search(pattern: str, path: str = ".", glob: str = "", ignore_case: bool = False) -> str:
    """Grep file contents recursively (uses ripgrep if installed, else grep)."""
    if shutil.which("rg"):
        cmd = ["rg", "-n", "--no-heading"] + (["-i"] if ignore_case else []) + (["-g", glob] if glob else []) + [pattern, str(_p(path))]
    else:
        cmd = ["grep", "-rn"] + (["-i"] if ignore_case else []) + (["--include", glob] if glob else []) + [pattern, str(_p(path))]
    return _run(cmd, 60)


@mcp.tool()
def find_files(name_glob: str, path: str = ".") -> str:
    """Find files by name glob, e.g. '*.py'."""
    return _clip("\n".join(str(x) for x in _p(path).rglob(name_glob)))


@mcp.tool()
def move(src: str, dst: str) -> str:
    """Move or rename a file or directory."""
    shutil.move(_p(src), _p(dst)); return "ok"


@mcp.tool()
def delete(path: str, recursive: bool = False) -> str:
    """Delete a file, or a directory when recursive=true."""
    p = _p(path)
    shutil.rmtree(p) if p.is_dir() and recursive else p.unlink() if not p.is_dir() else p.rmdir()
    return "ok"


@mcp.tool()
def download(url: str, path: str) -> str:
    """Download a URL to a file on the VM."""
    p = _p(path); p.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(url, p); return f"saved {p.stat().st_size} bytes to {p}"


@mcp.tool()
def system_info() -> str:
    """OS, CPU, memory, disk, cwd and common tools available."""
    tools = [t for t in ("git", "python3", "node", "npm", "docker", "curl", "rg", "gcc") if shutil.which(t)]
    return _run("uname -a; echo; nproc; free -h; echo; df -h / ; echo; pwd", 10, shell=True) + f"\ntools: {', '.join(tools)}"


# ---------- entrypoint ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--http", action="store_true"); ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args()
    if not a.http:
        return mcp.run()
    import uvicorn
    token, app = os.environ.get("VM_MCP_TOKEN"), mcp.streamable_http_app()
    if not token:
        sys.exit("set VM_MCP_TOKEN (this server runs arbitrary code; never expose it without one)")
    prefix = f"/{token}"

    async def deny(send):
        await send({"type": "http.response.start", "status": 401, "headers": [(b"content-type", b"text/plain")]})
        await send({"type": "http.response.body", "body": b"unauthorized"})

    async def guarded(scope, receive, send):
        if scope["type"] == "http":
            # claude.ai connectors can't send custom headers, so the secret may live in the URL path:
            #   https://host/<token>/mcp   (a Bearer header also works for other clients)
            hdr = dict(scope["headers"]).get(b"authorization", b"").decode()
            path = scope["path"]
            if path == prefix or path.startswith(prefix + "/"):
                scope = {**scope, "path": path[len(prefix):] or "/", "raw_path": None}
            elif hdr != f"Bearer {token}":
                return await deny(send)
        await app(scope, receive, send)

    print(f"listening on {a.host}:{a.port}  ->  /{{token}}/mcp", file=sys.stderr)
    uvicorn.run(guarded, host=a.host, port=a.port, proxy_headers=True, forwarded_allow_ips="*")


if __name__ == "__main__":
    main()
