"""Shared Jira login-page detection and headed-window helpers."""

from __future__ import annotations

import re
import sys

from jira_pw import jira_cli

RECOVER_PATTERNS = ("Unknown command", "Daemon", "exited")


def extract_field(output: str, label: str) -> str | None:
    m = re.search(rf"- {re.escape(label)}:\s*(.+)", output)
    return m.group(1).strip() if m else None


def is_login_page(page_url: str | None, page_title: str | None) -> bool:
    if page_url and re.search(r"login\.jsp|/login", page_url):
        return True
    if page_title and re.search(r"登录|Log in|Sign in", page_title):
        return True
    return False


def snapshot_page() -> tuple[int, str | None, str | None, str]:
    """Return (exit_code, page_url, page_title, raw_output)."""
    code, output = jira_cli(["snapshot"], capture=True)
    output = output or ""
    return code, extract_field(output, "Page URL"), extract_field(output, "Page Title"), output


def open_persistent(url: str, *, headed: bool = False, capture: bool = False) -> tuple[int, str | None]:
    """Open url in persistent session. Returns (exit_code, captured_output_or_none)."""
    args = ["open", url, "--persistent"]
    if headed:
        args.append("--headed")
    code, output = jira_cli(args, capture=capture)
    if capture and output:
        print(output)
    return code, output


def open_with_recovery(url: str, *, headed: bool = False) -> int:
    """Open persistent session; on stale-daemon errors close and retry once."""
    code, output = open_persistent(url, headed=headed, capture=True)
    need_retry = code != 0 or (output and any(p in output for p in RECOVER_PATTERNS))
    if need_retry:
        mode = "headed" if headed else "headless"
        print(f"Open failed; closing stale session and retrying ({mode})...", file=sys.stderr)
        jira_cli(["close"], capture=True)
        code, _ = open_persistent(url, headed=headed, capture=False)
    return code


def prompt_login(page_url: str | None, screenshot: str | None = None) -> int:
    """Reopen headed on the login URL. Optionally capture explicit evidence. Returns 2."""
    login_url = page_url or "http://jira.moco.com"
    print("Login required; opening a visible browser window...")
    if page_url:
        print(f"URL: {page_url}")

    jira_cli(["close"], capture=True)
    jira_cli(["open", login_url, "--persistent", "--headed"], capture=True)
    if screenshot:
        jira_cli(["screenshot", f"--filename={screenshot}"], capture=True)

    print("Please complete login in the visible browser window.")
    if screenshot:
        print(f"Screenshot: {screenshot}")
    print("After login: python scripts/jira_pw.py reload; python scripts/jira_pw.py snapshot")
    return 2
