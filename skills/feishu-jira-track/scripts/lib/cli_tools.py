from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from .paths import JIRA_EXPLORER_SKILL, SCRIPTS_DIR


def find_lark_cli() -> str:
    cli = shutil.which("lark-cli")
    if cli:
        return cli
    nvm_root = Path.home() / "AppData" / "Roaming" / "nvm"
    for d in sorted(nvm_root.glob("v*"), reverse=True):
        cmd = d / "lark-cli.cmd"
        if cmd.exists():
            return str(cmd)
    raise SystemExit("lark-cli not found")


def find_playwright_cli() -> str:
    nvm_root = Path.home() / "AppData" / "Roaming" / "nvm"
    for d in sorted(nvm_root.glob("v*"), reverse=True):
        cmd = d / "playwright-cli.cmd"
        if cmd.exists():
            return str(cmd)
    raise SystemExit("playwright-cli not found")


def find_playwright_argv() -> list[str]:
    """Prefer `node playwright-cli.js` so Windows does not split URLs on `&`."""
    nvm_root = Path.home() / "AppData" / "Roaming" / "nvm"
    for d in sorted(nvm_root.glob("v*"), reverse=True):
        node = d / "node.exe"
        script = d / "node_modules" / "@playwright" / "cli" / "playwright-cli.js"
        if node.is_file() and script.is_file():
            return [str(node), str(script)]
    cmd = find_playwright_cli()
    return [cmd]


def run_lark_json(lark: str, args: list[str], *, cwd: Path | None = None) -> dict:
    proc = subprocess.run(
        [lark, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(cwd or SCRIPTS_DIR),
    )
    raw = ((proc.stdout or "") + (proc.stderr or "")).strip()
    start = raw.find("{")
    if start < 0:
        raise RuntimeError(f"lark-cli JSON error: {raw}")
    payload = json.loads(raw[start:])
    if not payload.get("ok"):
        raise RuntimeError(f"lark-cli failed: {args}\n{payload}")
    return payload


def preflight_check() -> dict[str, str]:
    errors: list[str] = []
    if not JIRA_EXPLORER_SKILL.is_file():
        errors.append(
            f"Missing jira-explorer skill at: {JIRA_EXPLORER_SKILL}. "
            "feishu-jira-track requires jira-explorer for Jira access."
        )
    try:
        lark_cli = find_lark_cli()
    except SystemExit:
        errors.append(
            "Missing lark-cli. feishu-jira-track requires lark-cli for Feishu Base access."
        )
        lark_cli = ""
    try:
        playwright_cli = find_playwright_cli()
    except SystemExit:
        errors.append(
            "Missing playwright-cli. feishu-jira-track requires playwright-cli via jira-explorer."
        )
        playwright_cli = ""

    if errors:
        raise SystemExit("\n".join(errors))

    return {
        "jira_explorer_skill": str(JIRA_EXPLORER_SKILL),
        "lark_cli": lark_cli,
        "playwright_cli": playwright_cli,
    }


def parse_feishu_base_url(url: str) -> dict[str, str | None]:
    m = re.search(r"/base/([^/?#]+)", url)
    if not m:
        raise SystemExit(f"无法从 URL 解析 base_token：{url}")
    result: dict[str, str | None] = {"base_token": m.group(1), "table_id": None, "view_id": None}
    table = re.search(r"[?&]table=([^&]+)", url)
    view = re.search(r"[?&]view=([^&]+)", url)
    if table:
        result["table_id"] = table.group(1)
    if view:
        result["view_id"] = view.group(1)
    return result
