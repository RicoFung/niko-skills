"""Open a Jira page in a persistent jira-explorer session.

Default is headless (no visible window) when the persistent profile is already
logged in. Only when a login page is detected is a headed window opened for the
user to sign in interactively. Never use Atlassian MCP / REST auth here.

Usage:
    python open_jira.py
    python open_jira.py --project-key IPOS --page release
    python open_jira.py --url "http://jira.moco.com/browse/IPOS-2008"
    python open_jira.py --url "<url>" --headed   # force visible window
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jira_login import is_login_page, open_with_recovery, prompt_login, snapshot_page  # noqa: E402


def default_jira_url(key: str, page: str) -> str:
    if page == "release":
        return (
            f"http://jira.moco.com/projects/{key}"
            "?selectedItem=com.atlassian.jira.jira-projects-plugin:release-page&status=no-filter"
        )
    if page == "issues":
        return f"http://jira.moco.com/projects/{key}/issues"
    if page == "summary":
        return f"http://jira.moco.com/projects/{key}/summary"
    raise ValueError(f"unknown page type: {page}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Open Jira in persistent session (headless by default; headed only when login needed)."
    )
    parser.add_argument("--project-key", default="IPOS")
    parser.add_argument("--page", choices=["release", "issues", "summary"], default="release")
    parser.add_argument("--url")
    parser.add_argument(
        "--headed",
        action="store_true",
        help="always open a visible browser window (skip headless default)",
    )
    args = parser.parse_args(argv)

    target_url = args.url if args.url else default_jira_url(args.project_key, args.page)

    code = open_with_recovery(target_url, headed=args.headed)
    if code != 0:
        return code

    if args.headed:
        return 0

    # Already logged in: stay headless, no window popup.
    _, page_url, page_title, _ = snapshot_page()
    if is_login_page(page_url, page_title):
        return prompt_login(page_url)

    print("Target page is ready (headless, no window needed).")
    if page_url:
        print(f"URL: {page_url}")
    if page_title:
        print(f"Title: {page_title}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
