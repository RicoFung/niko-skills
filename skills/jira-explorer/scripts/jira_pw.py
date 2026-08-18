"""Wrapper for playwright-cli bound to the jira-explorer session.

Only playwright-cli is used to access Jira; never Atlassian MCP / REST / WebFetch.

Usage:
    python jira_pw.py open "http://jira.moco.com/projects/IPOS?..." --persistent
    python jira_pw.py snapshot
    python jira_pw.py --raw eval "document.body.innerText"

Override the session name via env var JIRA_PW_SESSION (defaults to jira-explorer).
The session flag is auto-prepended as `-s=<session>` only when not already given;
it is NOT a positional arg, so it never swallows the first playwright-cli command
word (which would otherwise make the URL be misread as "Unknown command").
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pw_cli import run_cli  # noqa: E402


def _session_name() -> str:
    return os.environ.get("JIRA_PW_SESSION", "jira-explorer")


def jira_cli(args, capture: bool = False):
    """Run playwright-cli with the jira-explorer session prepended when missing."""
    args = list(args)
    has_session = any(a.startswith("-s=") or a.startswith("--session=") for a in args)
    if not has_session:
        args = [f"-s={_session_name()}", *args]
    return run_cli(args, capture=capture)


def main(argv: list[str]) -> int:
    if not argv:
        print("Usage: python jira_pw.py <playwright-cli args...>", file=sys.stderr)
        return 1
    code, _ = jira_cli(argv)
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
