#!/usr/bin/env python3
"""Verify feishu-jira-track prerequisites."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.cli_tools import preflight_check  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="校验 feishu-jira-track 依赖")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    info = preflight_check()
    if args.json:
        print(json.dumps(info, ensure_ascii=False))
        return

    print("Preflight OK")
    print(f"jira-explorer: {info['jira_explorer_skill']}")
    print(f"lark-cli: {info['lark_cli']}")
    print(f"playwright-cli: {info['playwright_cli']}")


if __name__ == "__main__":
    main()
