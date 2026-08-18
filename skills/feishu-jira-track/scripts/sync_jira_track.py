#!/usr/bin/env python3
"""Sync Jira release issues to Feishu Base JIRA-POS / JIRA-MUSEUM tables."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.cli_tools import parse_feishu_base_url, preflight_check  # noqa: E402
from lib.config import DEFAULT_BASE_URL, TABLE_CONFIGS  # noqa: E402
from lib.paths import DEFAULT_JIRA_AUTH  # noqa: E402
from lib.sync_engine import JiraTrackSync  # noqa: E402
from lib.temp_cleanup import cleanup_temp_files  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description="将 Jira Release Issue 同步到飞书 Base 跟踪表"
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help="飞书 Base 链接（含 base_token）",
    )
    parser.add_argument("--base-token", help="飞书 Base token（优先于 --base-url）")
    parser.add_argument(
        "--tables",
        nargs="+",
        default=["JIRA-POS", "JIRA-MUSEUM"],
        choices=list(TABLE_CONFIGS),
        help="要同步的数据表，默认两张都同步",
    )
    parser.add_argument(
        "--museum-recent-n",
        type=int,
        default=2,
        help="JIRA-MUSEUM 同步最近 N 个版本（默认 2）",
    )
    parser.add_argument(
        "--jira-auth",
        default=str(DEFAULT_JIRA_AUTH),
        help="Jira Playwright 登录态文件路径",
    )
    parser.add_argument(
        "--versions",
        nargs="+",
        help="仅同步指定版本名（指定时跳过 JIRA-POS 全量清理）",
    )
    parser.add_argument("--skip-preflight", action="store_true")
    args = parser.parse_args()

    try:
        if not args.skip_preflight:
            preflight_check()

        base_token = args.base_token or parse_feishu_base_url(args.base_url)["base_token"]
        sync = JiraTrackSync(
            base_token,
            jira_auth=args.jira_auth,
            museum_recent_n=args.museum_recent_n,
            versions=args.versions,
        )
        summary = sync.run(args.tables)
        print("=== SUMMARY ===")
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    finally:
        cleanup_temp_files()


if __name__ == "__main__":
    main()
