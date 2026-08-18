#!/usr/bin/env python3
"""
Export .drawio diagrams to png/pdf/svg/jpg/xml via draw.io desktop CLI.

Requires: https://github.com/jgraph/drawio-desktop/releases
Override executable: set DRAWIO_EXECUTABLE to full path of draw.io / draw.io.exe
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

FORMATS = ("png", "pdf", "svg", "jpg", "jpeg", "xml")


def find_drawio_executable() -> Path | None:
    env = os.environ.get("DRAWIO_EXECUTABLE")
    if env:
        path = Path(env)
        if path.is_file():
            return path

    for name in ("draw.io", "drawio"):
        found = shutil.which(name)
        if found:
            return Path(found)

    if sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA", "")
        candidates = [
            Path(r"C:\Program Files\draw.io\draw.io.exe"),
            Path(r"C:\Program Files (x86)\draw.io\draw.io.exe"),
            Path(local_app) / "Programs" / "draw.io" / "draw.io.exe",
        ]
        for candidate in candidates:
            if candidate.is_file():
                return candidate
    elif sys.platform == "darwin":
        app_path = Path("/Applications/draw.io.app/Contents/MacOS/draw.io")
        if app_path.is_file():
            return app_path

    return None


def default_output(input_path: Path, fmt: str) -> Path:
    ext = "jpg" if fmt == "jpeg" else fmt
    return input_path.with_suffix(f".{ext}")


def build_command(
    drawio: Path,
    input_path: Path,
    output_path: Path,
    fmt: str,
    border: int,
    width: int | None,
    height: int | None,
    scale: float | None,
    transparent: bool,
    page_index: int | None,
) -> list[str]:
    cmd = [
        str(drawio),
        "-x",
        "-f",
        fmt,
        "-o",
        str(output_path),
        "-b",
        str(border),
    ]
    if width is not None:
        cmd.extend(["--width", str(width)])
    if height is not None:
        cmd.extend(["--height", str(height)])
    if scale is not None:
        cmd.extend(["-s", str(scale)])
    if transparent:
        cmd.append("-t")
    if page_index is not None:
        cmd.extend(["-p", str(page_index)])
    cmd.append(str(input_path))
    return cmd


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export draw.io diagram via desktop CLI (-x export mode)",
    )
    parser.add_argument("input", type=Path, help="Input .drawio file")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Output file path (default: same name with target extension)",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=FORMATS,
        default="png",
        help="Export format (default: png)",
    )
    parser.add_argument(
        "-b",
        "--border",
        type=int,
        default=20,
        help="Border width around diagram (default: 20)",
    )
    parser.add_argument("--width", type=int, help="Fit export into width (keeps aspect ratio)")
    parser.add_argument("--height", type=int, help="Fit export into height (keeps aspect ratio)")
    parser.add_argument("-s", "--scale", type=float, help="Scale factor")
    parser.add_argument(
        "-t",
        "--transparent",
        action="store_true",
        help="Transparent background (PNG only)",
    )
    parser.add_argument(
        "-p",
        "--page-index",
        type=int,
        help="Page index for multi-page diagrams (1-based)",
    )
    parser.add_argument(
        "--drawio",
        type=Path,
        dest="drawio_exe",
        help="Path to draw.io executable (overrides auto-detect)",
    )
    args = parser.parse_args()

    input_path = args.input.resolve()
    if not input_path.is_file():
        print(f"Error: input not found: {input_path}", file=sys.stderr)
        return 1

    fmt = "jpg" if args.format == "jpeg" else args.format
    output_path = (args.output or default_output(input_path, fmt)).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    drawio = args.drawio_exe or find_drawio_executable()
    if not drawio:
        print(
            "Error: draw.io desktop not found.\n"
            "  Install: https://github.com/jgraph/drawio-desktop/releases\n"
            "  Or set environment variable DRAWIO_EXECUTABLE to the executable path.",
            file=sys.stderr,
        )
        return 2

    cmd = build_command(
        drawio,
        input_path,
        output_path,
        fmt,
        args.border,
        args.width,
        args.height,
        args.scale,
        args.transparent,
        args.page_index,
    )
    print("Running:", " ".join(cmd))
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as exc:
        print(f"Error: export failed (exit {exc.returncode})", file=sys.stderr)
        return exc.returncode or 3

    if not output_path.is_file():
        print(f"Error: output not created: {output_path}", file=sys.stderr)
        return 4

    size = output_path.stat().st_size
    print(f"OK: {output_path} ({size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
