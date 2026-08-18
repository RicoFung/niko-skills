"""Check the jira-explorer session page state.

When a login page is detected, pop up a VISIBLE browser window so the user can
log in interactively. When already logged in, do not open any window.
Only playwright-cli is used; never Atlassian MCP / REST.

Usage:
    python check_login.py [--screenshot <absolute-output-path>]

Exit codes: 0 = target page ready, 2 = login page (window popped up), 1 = error.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jira_login import is_login_page, prompt_login, snapshot_page  # noqa: E402


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Check Jira session login state.")
    parser.add_argument(
        "--screenshot",
        help="optional explicit output path; no screenshot is created by default",
    )
    args = parser.parse_args(argv)

    code, page_url, page_title, _ = snapshot_page()
    if code != 0:
        return code

    if is_login_page(page_url, page_title):
        print("Login page detected.")
        if page_title:
            print(f"Title: {page_title}")
        return prompt_login(page_url, screenshot=args.screenshot)

    print("Target page is ready.")
    if page_url:
        print(f"URL: {page_url}")
    if page_title:
        print(f"Title: {page_title}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
