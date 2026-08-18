#!/usr/bin/env python3
"""Batch upload epo-pos-biz-task design docs to Feishu wiki with overwrite support."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def resolve_lark_cli() -> str:
    for name in ("lark-cli.cmd", "lark-cli.exe", "lark-cli"):
        path = shutil.which(name)
        if path:
            return path
    nodejs = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "nodejs" / "lark-cli.cmd"
    if nodejs.is_file():
        return str(nodejs)
    return "lark-cli"


LARK_CLI = resolve_lark_cli()
SPACE_ID = "7639946864241986517"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
DRAWIO_SUFFIXES = {".drawio"}


def run_lark(args: list[str], *, cwd: Path | None = None) -> dict:
    cmd = [LARK_CLI, *args]
    print(f"$ {' '.join(cmd)}", flush=True)
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=cwd)
    out = proc.stdout.strip()
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr or out or f"exit {proc.returncode}")
    try:
        return json.loads(out)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"invalid JSON: {out[:500]}") from e


def parse_cli_result(data: dict) -> dict:
    if data.get("ok") is False:
        err = data.get("error", {})
        raise RuntimeError(err.get("message") or str(data))
    return data.get("data") or data


def list_child_nodes(parent_token: str) -> list[dict]:
    data = parse_cli_result(
        run_lark(
            [
                "wiki",
                "+node-list",
                "--space-id",
                SPACE_ID,
                "--parent-node-token",
                parent_token,
                "--page-all",
                "--page-limit",
                "0",
            ]
        )
    )
    return data.get("nodes") or []


def find_child(parent_token: str, title: str, *, obj_type: str | None = None) -> dict | None:
    for node in list_child_nodes(parent_token):
        if node.get("title") == title and (obj_type is None or node.get("obj_type") == obj_type):
            return node
    return None


def ensure_folder(parent_token: str, title: str) -> str:
    existing = find_child(parent_token, title)
    if existing:
        return existing["node_token"]
    data = parse_cli_result(
        run_lark(
            [
                "wiki",
                "+node-create",
                "--space-id",
                SPACE_ID,
                "--parent-node-token",
                parent_token,
                "--title",
                title,
                "--obj-type",
                "docx",
            ]
        )
    )
    token = data.get("node_token") or data.get("node", {}).get("node_token")
    if not token:
        raise RuntimeError(f"failed to create folder node: {title}")
    time.sleep(0.3)
    return token


def wiki_parent_parts(rel_parent: Path) -> tuple[str, ...]:
    parts = rel_parent.parts
    if parts and parts[0] == "订单同步ECRM" and len(parts) > 1:
        return ("订单同步ECRM",)
    return parts


def resolve_wiki_target(
    root_token: str, rel_parent: Path
) -> tuple[str, dict | None]:
    """Return (parent_wiki_token, existing_doc_node_if_direct_update)."""
    parts = wiki_parent_parts(rel_parent)
    if len(parts) == 1:
        node = find_child(root_token, parts[0])
        if node and node.get("obj_type") == "docx" and not node.get("has_child"):
            return root_token, node
        folder_name = parts[0]
        for child in list_child_nodes(root_token):
            if child.get("obj_type") == "docx" and not child.get("has_child"):
                title = child.get("title", "")
                if folder_name in title or title.startswith(folder_name):
                    return root_token, child
        return ensure_folder(root_token, parts[0]), None
    token = root_token
    for part in parts:
        token = ensure_folder(token, part)
    return token, None


def read_title(readme: Path) -> str:
    first = readme.read_text(encoding="utf-8").splitlines()[0].strip()
    if first.startswith("#"):
        return first.lstrip("#").strip()
    return readme.parent.name


def create_doc(parent_token: str, title: str, readme: Path) -> str:
    data = parse_cli_result(
        run_lark(
            [
                "docs",
                "+create",
                "--title",
                title,
                "--wiki-node",
                parent_token,
                "--markdown",
                "@README.md",
            ],
            cwd=readme.parent,
        )
    )
    doc_id = data.get("doc_id") or data.get("document_id")
    if not doc_id:
        raise RuntimeError(f"create doc missing doc_id: {data}")
    url = data.get("doc_url") or ""
    print(f"  created: {url}", flush=True)
    return doc_id


def update_doc(doc_token: str, title: str, readme: Path) -> str:
    data = parse_cli_result(
        run_lark(
            [
                "docs",
                "+update",
                "--doc",
                doc_token,
                "--mode",
                "overwrite",
                "--new-title",
                title,
                "--markdown",
                "@README.md",
            ],
            cwd=readme.parent,
        )
    )
    doc_id = data.get("doc_id") or doc_token
    print(f"  updated: {doc_token}", flush=True)
    return doc_id


def upsert_doc(
    parent_token: str,
    title: str,
    readme: Path,
    *,
    direct_doc: dict | None = None,
    folder_name: str = "",
) -> str:
    if direct_doc:
        return update_doc(direct_doc["obj_token"], title, readme)

    existing = find_child(parent_token, title, obj_type="docx")
    if not existing and folder_name:
        existing = find_child(parent_token, folder_name, obj_type="docx")
    if not existing:
        docx_children = [n for n in list_child_nodes(parent_token) if n.get("obj_type") == "docx"]
        if len(docx_children) == 1:
            existing = docx_children[0]
    if existing:
        return update_doc(existing["obj_token"], title, readme)
    return create_doc(parent_token, title, readme)


def insert_flowchart(doc_id: str, image: Path) -> None:
    parse_cli_result(
        run_lark(
            [
                "docs",
                "+media-insert",
                "--doc",
                doc_id,
                "--file",
                image.name,
                "--type",
                "image",
                "--width",
                "1100",
            ],
            cwd=image.parent,
        )
    )
    print(f"  inserted image: {image.name}", flush=True)


def upload_file(parent_token: str, file_path: Path) -> None:
    existing = find_child(parent_token, file_path.name, obj_type="file")
    args = ["drive", "+upload", "--wiki-token", parent_token, "--file", file_path.name]
    if existing:
        args.extend(["--file-token", existing["obj_token"]])
    parse_cli_result(run_lark(args, cwd=file_path.parent))
    action = "overwritten" if existing else "uploaded"
    print(f"  {action} file: {file_path.name}", flush=True)


def should_skip_file(path: Path) -> bool:
    if path.name == "README.md":
        return True
    if path.suffix.lower() in DRAWIO_SUFFIXES:
        return True
    if path.name.endswith(".drawio"):
        return True
    return False


def collect_readmes(base_dir: Path) -> list[Path]:
    readmes = sorted({p.resolve() for p in base_dir.rglob("README.md")})
    return readmes


def upload_readme(base_dir: Path, root_token: str, readme: Path) -> None:
    rel_parent = readme.parent.relative_to(base_dir)
    parent_token, direct_doc = resolve_wiki_target(root_token, rel_parent)
    title = read_title(readme)
    print(f"\n[{rel_parent}] -> {title}", flush=True)
    doc_id = upsert_doc(
        parent_token,
        title,
        readme,
        direct_doc=direct_doc,
        folder_name=rel_parent.parts[-1] if rel_parent.parts else "",
    )

    flowchart = readme.parent / "flowchart.png"
    if flowchart.is_file():
        try:
            insert_flowchart(doc_id, flowchart)
        except RuntimeError as e:
            print(f"  warn: flowchart insert failed: {e}", flush=True)

    for path in sorted(readme.parent.iterdir()):
        if not path.is_file() or should_skip_file(path):
            continue
        if path.name == "flowchart.png":
            continue
        try:
            upload_file(parent_token, path)
        except RuntimeError as e:
            print(f"  warn: file upload failed ({path.name}): {e}", flush=True)

    time.sleep(0.5)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-dir", type=Path, required=True)
    parser.add_argument("--wiki-node", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    base_dir = args.base_dir.resolve()
    if not base_dir.is_dir():
        print(f"error: {base_dir} not found", file=sys.stderr)
        return 1

    readmes = collect_readmes(base_dir)
    print(f"found {len(readmes)} README.md", flush=True)
    if args.dry_run:
        for readme in readmes:
            rel = readme.parent.relative_to(base_dir)
            print(f"  {rel} -> {read_title(readme)}")
        return 0

    ok, fail = 0, 0
    for readme in readmes:
        try:
            upload_readme(base_dir, args.wiki_node, readme)
            ok += 1
        except Exception as e:
            fail += 1
            rel = readme.parent.relative_to(base_dir)
            print(f"ERROR [{rel}]: {e}", file=sys.stderr, flush=True)

    print(f"\ndone: {ok} ok, {fail} failed", flush=True)
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
