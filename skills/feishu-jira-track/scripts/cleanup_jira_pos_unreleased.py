#!/usr/bin/env python3
"""Keep only unreleased-version issues in JIRA-POS table."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.cli_tools import find_lark_cli, parse_feishu_base_url  # noqa: E402
from lib.config import DEFAULT_BASE_URL, TABLE_CONFIGS  # noqa: E402
from lib.feishu_base import cleanup_unreleased_versions  # noqa: E402
from lib.temp_cleanup import cleanup_temp_files  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description="删除 JIRA-POS 中非未发布版本的记录"
    )
    parser.add_argument("--versions", nargs="+", required=True, help="要保留的未发布版本名")
    parser.add_argument("--base-token", help="飞书 Base token")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="飞书 Base 链接")
    parser.add_argument("--table", default="JIRA-POS", help="数据表名称")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    try:
        base_token = args.base_token or parse_feishu_base_url(args.base_url)["base_token"]
        if args.table not in TABLE_CONFIGS:
            raise SystemExit(f"不支持的数据表: {args.table}")

        lark = find_lark_cli()
        cleanup_unreleased_versions(
            lark,
            base_token,
            args.table,
            args.versions,
            dry_run=args.dry_run,
        )
    finally:
        cleanup_temp_files()


if __name__ == "__main__":
    main()
