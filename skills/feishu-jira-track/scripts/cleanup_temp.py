#!/usr/bin/env python3
"""Remove temporary files left by feishu-jira-track / playwright-cli runs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.temp_cleanup import cleanup_temp_files  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="清理 feishu-jira-track 执行产生的临时文件")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出清理结果")
    parser.add_argument("--quiet", action="store_true", help="不打印文本摘要")
    args = parser.parse_args()

    result = cleanup_temp_files(verbose=not args.quiet and not args.json)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
