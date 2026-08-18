"""Cleanup temporary files produced during feishu-jira-track runs."""

from __future__ import annotations

import shutil
from pathlib import Path

from .paths import JIRA_EXPLORER_ROOT, REPO_ROOT, SCRIPTS_DIR, SKILL_ROOT, TMP_DIR

# playwright-cli / jira-explorer artifacts that commonly land in the repo root
_PW_NAME_PREFIXES = ("page-", "console-", "annotations-")
_LOGIN_SHOT_NAMES = ("jira-login.png",)


def ensure_tmp_dir() -> Path:
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    return TMP_DIR


def _unlink(path: Path) -> bool:
    try:
        if path.is_file() or path.is_symlink():
            path.unlink(missing_ok=True)
            return True
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
            return True
    except OSError:
        return False
    return False


def _clean_playwright_dir(directory: Path) -> int:
    if not directory.is_dir():
        return 0
    removed = 0
    for child in list(directory.iterdir()):
        if child.name.startswith(_PW_NAME_PREFIXES) or child.suffix in {
            ".yml",
            ".yaml",
            ".log",
            ".png",
        }:
            if _unlink(child):
                removed += 1
    # Drop empty .playwright-cli directories left behind
    try:
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()
            removed += 1
    except OSError:
        pass
    return removed


def cleanup_temp_files(*, verbose: bool = True) -> dict[str, int]:
    """Remove run artifacts. Safe to call even if nothing exists."""
    removed = {
        "tmp_dir": 0,
        "scripts_tmp_json": 0,
        "playwright_cli": 0,
        "login_screenshots": 0,
    }

    if TMP_DIR.exists():
        for child in list(TMP_DIR.iterdir()):
            if child.name == ".gitignore":
                continue
            if _unlink(child):
                removed["tmp_dir"] += 1

    # Legacy leftovers written directly under scripts/ (tmpXXXX.json)
    for path in SCRIPTS_DIR.glob("tmp*.json"):
        if path.is_file() and _unlink(path):
            removed["scripts_tmp_json"] += 1

    for root in (REPO_ROOT, JIRA_EXPLORER_ROOT, SCRIPTS_DIR):
        removed["playwright_cli"] += _clean_playwright_dir(root / ".playwright-cli")

    for root in (REPO_ROOT, JIRA_EXPLORER_ROOT, SCRIPTS_DIR, SKILL_ROOT):
        for name in _LOGIN_SHOT_NAMES:
            shot = root / name
            if shot.is_file() and _unlink(shot):
                removed["login_screenshots"] += 1

    total = sum(removed.values())
    if verbose and total:
        print(f"Temp cleanup: removed {total} item(s) {removed}")
    elif verbose:
        print("Temp cleanup: nothing to remove")
    return removed
