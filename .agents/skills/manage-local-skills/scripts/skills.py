#!/usr/bin/env python3
"""Install, uninstall, and inspect Codex Skill links on Windows and macOS."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
from typing import Iterable


FILE_ATTRIBUTE_REPARSE_POINT = 0x0400


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="管理 niko-skills 仓库中的 Skill 链接。")
    parser.add_argument("action", choices=("install", "uninstall", "status"))
    parser.add_argument("--skill", help="仅处理指定 Skill")
    parser.add_argument(
        "--global-root",
        type=Path,
        default=Path.home() / ".agents" / "skills",
        help="全局 Skill 目标目录",
    )
    parser.add_argument("--repository-root", type=Path, help="niko-skills 仓库根目录")
    parser.add_argument("--force", action="store_true", help="替换目标不匹配的已有链接")
    return parser.parse_args()


def find_repository_root(explicit: Path | None) -> Path:
    if explicit:
        candidates = [explicit]
    else:
        script = Path(__file__).resolve()
        candidates = [Path.cwd(), *Path.cwd().parents, script.parent, *script.parents]

    seen: set[Path] = set()
    for candidate in candidates:
        candidate = candidate.expanduser().resolve()
        if candidate in seen:
            continue
        seen.add(candidate)
        if (candidate / "skills").is_dir():
            return candidate
    raise RuntimeError("无法定位仓库根目录；请传入 --repository-root。")


def skill_directories(source_root: Path, name: str | None) -> list[Path]:
    if not source_root.is_dir():
        raise RuntimeError(f"Skill 源码目录不存在：{source_root}")
    skills = sorted(
        (path for path in source_root.iterdir() if path.is_dir() and (path / "SKILL.md").is_file()),
        key=lambda path: path.name,
    )
    if name:
        skills = [path for path in skills if path.name == name]
        if not skills:
            raise RuntimeError(f"在 {source_root} 中未找到 Skill '{name}'（必须包含 SKILL.md）。")
    return skills


def path_exists(path: Path) -> bool:
    return os.path.lexists(path)


def is_link(path: Path) -> bool:
    if path.is_symlink():
        return True
    if os.name != "nt" or not path_exists(path):
        return False
    attributes = getattr(path.lstat(), "st_file_attributes", 0)
    return bool(attributes & FILE_ATTRIBUTE_REPARSE_POINT)


def link_target(path: Path) -> Path | None:
    if not is_link(path):
        return None
    try:
        return path.resolve(strict=True)
    except (OSError, RuntimeError):
        return path.resolve(strict=False)


def same_path(left: Path | None, right: Path) -> bool:
    if left is None:
        return False
    return os.path.normcase(str(left.resolve(strict=False))) == os.path.normcase(
        str(right.resolve(strict=False))
    )


def remove_link(path: Path) -> None:
    if not is_link(path):
        raise RuntimeError(f"拒绝删除非链接目标：{path}")
    if os.name == "nt" and path.is_dir() and not path.is_symlink():
        os.rmdir(path)
    else:
        path.unlink()


def create_link(source: Path, destination: Path) -> None:
    if os.name == "nt":
        result = subprocess.run(
            ["cmd", "/d", "/c", "mklink", "/J", str(destination), str(source)],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode:
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(f"创建 Junction 失败：{detail}")
    else:
        destination.symlink_to(source, target_is_directory=True)


def process_skills(
    action: str,
    skills: Iterable[Path],
    destination_root: Path,
    force: bool,
) -> None:
    if action == "install":
        destination_root.mkdir(parents=True, exist_ok=True)

    for source in skills:
        source = source.resolve()
        destination = destination_root / source.name
        exists = path_exists(destination)
        target = link_target(destination) if exists else None
        managed = same_path(target, source)

        if action == "status":
            if not exists:
                print(f"MISSING  {source.name} -> {source}")
            elif managed:
                print(f"LINKED   {source.name} -> {source}")
            elif is_link(destination):
                print(f"MISMATCH {source.name} -> {target}")
            else:
                print(f"CONFLICT {source.name}（目标不是链接）")
            continue

        if action == "uninstall":
            if not exists:
                print(f"SKIP     {source.name}（未安装）")
            elif not is_link(destination):
                print(f"WARNING  拒绝删除非链接目标：{destination}", file=sys.stderr)
            elif not managed:
                print(f"WARNING  拒绝删除不属于当前源码的链接：{destination}", file=sys.stderr)
            else:
                remove_link(destination)
                print(f"REMOVED  {source.name}")
            continue

        if exists:
            if managed:
                print(f"SKIP     {source.name}（已链接）")
                continue
            if not is_link(destination):
                raise RuntimeError(f"拒绝覆盖非链接目标：{destination}")
            if not force:
                raise RuntimeError(f"{destination} 已存在其他链接；确认后使用 --force 替换。")
            remove_link(destination)

        create_link(source, destination)
        print(f"LINKED   {source.name} -> {source}")


def main() -> int:
    args = parse_args()
    try:
        repository_root = find_repository_root(args.repository_root)
        source_root = repository_root / "skills"
        destination_root = args.global_root.expanduser().resolve()

        skills = skill_directories(source_root.resolve(), args.skill)
        if not skills:
            print(f"在 {source_root} 中未发现包含 SKILL.md 的 Skill。")
            return 0
        process_skills(args.action, skills, destination_root, args.force)
        return 0
    except (OSError, RuntimeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
