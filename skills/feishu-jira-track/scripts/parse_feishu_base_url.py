#!/usr/bin/env python3
"""Extract base_token and optional table_id/view_id from Feishu Base URL."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.cli_tools import parse_feishu_base_url  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="解析飞书 Base URL")
    parser.add_argument("--url", required=True, help="飞书 Base 链接")
    args = parser.parse_args()
    print(json.dumps(parse_feishu_base_url(args.url), ensure_ascii=False))


if __name__ == "__main__":
    main()
