#!/usr/bin/env python3
"""
Upload a design-doc folder to Feishu via lark-cli.

Typical folder layout:
  README.md          -> docs +create (cloud document)
  flowchart.png      -> docs +media-insert (if README exists)
  other files        -> drive +upload

Usage:
  python upload_doc_folder.py --dir ./path --wiki-node wikcnXXXX [--title "Title"]
  python upload_doc_folder.py --dir ./path --folder-token fldcnXXXX
  python upload_doc_folder.py --dir ./path --wiki-space my_library --title "Title"
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
DOC_CREATE_NAME = "README.md"


def run(cmd: list[str], *, dry_run: bool = False) -> subprocess.CompletedProcess[str]:
    printable = " ".join(_quote(a) for a in cmd)
    print(f"$ {printable}")
    if dry_run:
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")


def _quote(s: str) -> str:
    if " " in s or '"' in s:
        return '"' + s.replace('"', '\\"') + '"'
    return s


def parse_create_result(stdout: str) -> tuple[str | None, str | None]:
    """Extract doc_id and doc_url from lark-cli JSON output."""
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError:
        return None, None
    if isinstance(data, dict):
        doc_id = data.get("doc_id") or data.get("data", {}).get("document_id")
        doc_url = data.get("doc_url") or data.get("data", {}).get("url")
        return doc_id, doc_url
    return None, None


def build_create_cmd(
    readme: Path,
    title: str,
    *,
    wiki_node: str | None,
    wiki_space: str | None,
    folder_token: str | None,
) -> list[str]:
    cmd = [
        "lark-cli",
        "docs",
        "+create",
        "--api-version",
        "v2",
        "--title",
        title,
        "--markdown",
        f"@{readme.resolve()}",
    ]
    if wiki_node:
        cmd.extend(["--wiki-node", wiki_node])
    elif wiki_space:
        cmd.extend(["--wiki-space", wiki_space])
    elif folder_token:
        cmd.extend(["--folder-token", folder_token])
    return cmd


def build_upload_cmd(
    file: Path,
    *,
    wiki_node: str | None,
    folder_token: str | None,
) -> list[str]:
    cmd = ["lark-cli", "drive", "+upload", "--file", str(file.resolve())]
    if wiki_node:
        cmd.extend(["--wiki-token", wiki_node])
    elif folder_token:
        cmd.extend(["--folder-token", folder_token])
    return cmd


def build_media_insert_cmd(doc_id: str, image: Path, width: int) -> list[str]:
    return [
        "lark-cli",
        "docs",
        "+media-insert",
        "--doc",
        doc_id,
        "--file",
        str(image.resolve()),
        "--type",
        "image",
        "--width",
        str(width),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload design-doc folder to Feishu")
    parser.add_argument("--dir", required=True, type=Path, help="Local document directory")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--wiki-node", help="Wiki node token or URL")
    target.add_argument("--wiki-space", help="Wiki space ID (e.g. my_library)")
    target.add_argument("--folder-token", help="Drive folder token")
    parser.add_argument("--title", help="Document title (default: parent directory name)")
    parser.add_argument("--image-width", type=int, default=1100, help="Width for flowchart insert")
    parser.add_argument("--dry-run", action="store_true", help="Print commands only")
    args = parser.parse_args()

    doc_dir: Path = args.dir.resolve()
    if not doc_dir.is_dir():
        print(f"error: not a directory: {doc_dir}", file=sys.stderr)
        return 1

    title = args.title or doc_dir.name
    readme = doc_dir / DOC_CREATE_NAME
    doc_id: str | None = None
    doc_url: str | None = None

    # 1. README.md -> cloud document
    if readme.is_file():
        result = run(
            build_create_cmd(
                readme,
                title,
                wiki_node=args.wiki_node,
                wiki_space=args.wiki_space,
                folder_token=args.folder_token,
            ),
            dry_run=args.dry_run,
        )
        if not args.dry_run and result.returncode != 0:
            print(result.stderr or result.stdout, file=sys.stderr)
            return result.returncode
        if not args.dry_run:
            doc_id, doc_url = parse_create_result(result.stdout)
            if doc_url:
                print(f"created: {doc_url}")
    else:
        print(f"skip: {DOC_CREATE_NAME} not found, will only upload loose files")

    # 2. flowchart.png -> media-insert if doc was created
    flowchart = doc_dir / "flowchart.png"
    if flowchart.is_file() and doc_id:
        result = run(build_media_insert_cmd(doc_id, flowchart, args.image_width), dry_run=args.dry_run)
        if not args.dry_run and result.returncode != 0:
            print(f"warn: media-insert failed: {result.stderr or result.stdout}", file=sys.stderr)
        elif not args.dry_run:
            print(f"inserted: {flowchart.name} into {doc_id}")

    # 3. Other files -> drive upload (skip README and flowchart if already handled)
    skip = {DOC_CREATE_NAME}
    if doc_id and flowchart.is_file():
        skip.add("flowchart.png")

    for path in sorted(doc_dir.iterdir()):
        if not path.is_file() or path.name in skip:
            continue
        if path.suffix.lower() in IMAGE_EXTS and doc_id:
            # images already covered by flowchart; upload extras as standalone files
            pass
        result = run(
            build_upload_cmd(path, wiki_node=args.wiki_node, folder_token=args.folder_token),
            dry_run=args.dry_run,
        )
        if not args.dry_run and result.returncode != 0:
            print(f"warn: upload failed for {path.name}: {result.stderr or result.stdout}", file=sys.stderr)
        elif not args.dry_run:
            print(f"uploaded: {path.name}")

    if doc_id:
        print(f"doc_id: {doc_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
