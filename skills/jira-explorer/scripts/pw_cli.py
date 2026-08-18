"""Resolve and invoke an already-installed playwright-cli.

Only playwright-cli is used to access Jira; never Atlassian MCP / REST / WebFetch.
No nvm, npm, or npx command is executed at runtime.

Usage as a module:
    from pw_cli import resolve_playwright_cli, run_cli
    code, _ = run_cli(["-s=jira-explorer", "list"])

Usage as a script (prints resolved CLI info):
    python pw_cli.py --info
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MIN_NODE_MAJOR = 18
RUNTIME_DIR_ENV = "JIRA_PW_RUNTIME_DIR"

# Ensure captured CLI text (often Chinese) is re-emitted as UTF-8 rather than the
# Windows console default codepage, which would otherwise show mojibake.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass


def get_nvm_root() -> Path:
    appdata = os.environ.get("APPDATA", "")
    settings = Path(appdata) / "nvm" / "settings.txt"
    if settings.is_file():
        for line in settings.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.match(r"^root:\s*(.+)$", line)
            if m:
                return Path(m.group(1).strip())
    return Path(appdata) / "nvm"


def get_latest_nvm_node_dir(min_major: int = MIN_NODE_MAJOR):
    """Return (version_tuple, Path) of the newest installed Node >= min_major, or None."""
    root = get_nvm_root()
    if not root.is_dir():
        return None
    best = None
    for child in root.iterdir():
        if not child.is_dir():
            continue
        m = re.match(r"^v(\d+)\.(\d+)\.(\d+)$", child.name)
        if not m:
            continue
        ver = tuple(int(x) for x in m.groups())
        if ver[0] < min_major:
            continue
        if best is None or ver > best[0]:
            best = (ver, child)
    return best


def get_runtime_dir() -> Path:
    """Return the isolated directory used for disposable playwright-cli artifacts."""
    configured = os.environ.get(RUNTIME_DIR_ENV)
    runtime_dir = Path(configured) if configured else Path(tempfile.gettempdir()) / "jira-explorer"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    return runtime_dir.resolve()


def cleanup_runtime_dir() -> None:
    """Remove disposable runtime artifacts without deleting the persistent browser profile."""
    runtime_dir = get_runtime_dir()
    shutil.rmtree(runtime_dir, ignore_errors=True)


def resolve_playwright_cli() -> dict:
    """Resolve how to invoke playwright-cli.

    Prefers `node.exe <playwright-cli.js>` (cleanest for subprocess), then the
    `playwright-cli.cmd` shim, then a global `playwright-cli`.

    This function only inspects nvm-windows directories; it never invokes nvm.
    Installation and Node switching are deliberately excluded from task execution
    so browser exploration cannot trigger repeated approval prompts.
    """
    node_dir = get_latest_nvm_node_dir()
    if node_dir:
        ver, path = node_dir
        ver_str = ".".join(str(x) for x in ver)
        node_exe = path / "node.exe"
        script = path / "node_modules" / "@playwright" / "cli" / "playwright-cli.js"
        if node_exe.is_file() and script.is_file():
            return {"type": "node", "node": str(node_exe), "script": str(script), "node_version": ver_str}
        cmd_path = path / "playwright-cli.cmd"
        if cmd_path.is_file():
            return {"type": "cmd", "path": str(cmd_path), "node_version": ver_str}

    global_cli = shutil.which("playwright-cli")
    if global_cli:
        return {"type": "cmd", "path": global_cli, "node_version": None}

    return {"type": "missing", "node_version": None}


def build_command(resolved: dict, cli_args: list[str]) -> list[str]:
    t = resolved["type"]
    if t == "node":
        return [resolved["node"], resolved["script"], *cli_args]
    comspec = os.environ.get("COMSPEC", "cmd.exe")
    if t == "cmd":
        # .cmd shims must be run through the command interpreter on Windows.
        return [comspec, "/c", resolved["path"], *cli_args]
    raise RuntimeError(
        "playwright-cli not found. Install Node 18+ and @playwright/cli once outside this task."
    )


def run_cli(cli_args: list[str], capture: bool = False):
    """Run playwright-cli.

    Returns (returncode, output). When capture=False the CLI output streams to
    this process's stdout/stderr and output is None. When capture=True, combined
    stdout+stderr is returned as a string.
    """
    resolved = resolve_playwright_cli()
    if resolved["type"] == "missing":
        print(
            "playwright-cli is not installed. Complete the one-time setup outside this task; "
            "automatic nvm/npm/npx installation is disabled.",
            file=sys.stderr,
        )
        return 1, "" if capture else None
    if resolved.get("node_version"):
        print(f"Using Node {resolved['node_version']} ({resolved['type']})", file=sys.stderr)
    cmd = build_command(resolved, list(cli_args))
    runtime_dir = get_runtime_dir()

    if capture:
        proc = subprocess.run(
            cmd,
            cwd=runtime_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return proc.returncode, (proc.stdout or "")

    proc = subprocess.run(cmd, cwd=runtime_dir)
    return proc.returncode, None


def main(argv: list[str]) -> int:
    if argv and argv[0] in ("--info", "-i"):
        resolved = resolve_playwright_cli()
        for k, v in resolved.items():
            print(f"{k}: {v}")
        print(f"runtime_dir: {get_runtime_dir()}")
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
