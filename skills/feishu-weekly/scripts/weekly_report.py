#!/usr/bin/env python3
"""Collect last-week Jira issues from Feishu Base and format a Dev weekly summary."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape
from html import unescape

sys.dont_write_bytecode = True

SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
TMP_DIR = SCRIPTS_DIR / ".tmp"
TEMP_FILE_NAMES = frozenset(
    {
        "preview.json",
        "weekly_table.xml",
        "weekly_table.md",
        "_content.md",
        "_content.xml",
    }
)

DEFAULT_BASE_URL = (
    "https://epofashiongroup.feishu.cn/base/"
    "VmxTbNSq0aErKEsPod3cqcmonRf?table=tblqIOuVZOivHTEC&view=vewVrs31fb"
)
DEFAULT_WIKI_URL = "https://epofashiongroup.feishu.cn/wiki/ZYxfwpAuMiENODkLPhqcHHZ1nWh"
DEFAULT_WIKI_NODE = "ZYxfwpAuMiENODkLPhqcHHZ1nWh"
REPORTER_QUERY = "冯卓君"
REPORTER_DISPLAY_NAME = "冯卓君 Niko"
REPORTER_NAME_HINTS = ("冯卓君", "Niko")
ROW_SUMMARY_RE = re.compile(
    r"(<tr><td[^>]*>.*?</td>\s*)<td[^>]*>.*?</td>(\s*<td[^>]*>.*?</td>\s*<td[^>]*>.*?</td></tr>)",
    re.S,
)
SKIP_VERSIONS = frozenset({"需求任务池", "所有问题"})
RELEASED_STATUSES = frozenset({"已上线"})
DEV_WEEK_TITLE = re.compile(r"^(\d{4})【(\d+)周】Dev周报\s*$")
PERIOD_RE = re.compile(
    r"周期[：:]\s*(\d{4})[./\-](\d{1,2})[./\-](\d{1,2})\s*[-~—至]\s*"
    r"(\d{4})[./\-](\d{1,2})[./\-](\d{1,2})"
)
DATE_RE = re.compile(r"(\d{4})[./\-](\d{1,2})[./\-](\d{1,2})")
TABLE_MAP = {
    "IPOS": "JIRA-POS",
    "FSSC": "JIRA-FSSC",
    "PFS": "JIRA-PFS",
    "FEISHU": "JIRA-FEISHU",
}
TABLE_TO_SYSTEM = {table: system for system, table in TABLE_MAP.items()}
DEFAULT_TABLES = ["JIRA-POS", "JIRA-FSSC"]


def _unlink(path: Path) -> bool:
    try:
        if path.is_file() or path.is_symlink():
            path.unlink(missing_ok=True)
            return True
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
            return True
    except OSError:
        return False
    return False


def cleanup_temp_files(*, verbose: bool = False) -> dict[str, int]:
    """Remove run artifacts. Safe if nothing exists. Never touches source files."""
    removed = {"tmp": 0, "pycache": 0, "stray": 0}

    if TMP_DIR.exists():
        for child in list(TMP_DIR.iterdir()):
            if child.name == ".gitignore":
                continue
            if _unlink(child):
                removed["tmp"] += 1

    for cache in SKILL_ROOT.rglob("__pycache__"):
        if cache.is_dir() and _unlink(cache):
            removed["pycache"] += 1

    for folder in (SKILL_ROOT, SCRIPTS_DIR):
        for path in folder.glob("*.pyc"):
            if _unlink(path):
                removed["stray"] += 1
        for name in TEMP_FILE_NAMES:
            path = folder / name
            if path.is_file() and _unlink(path):
                removed["stray"] += 1
        for path in folder.glob("tmp*.json"):
            if path.is_file() and _unlink(path):
                removed["stray"] += 1
        for path in folder.glob("tmp*.xml"):
            if path.is_file() and _unlink(path):
                removed["stray"] += 1

    total = sum(removed.values())
    if verbose:
        message = (
            f"Temp cleanup: removed {total} item(s) {removed}"
            if total
            else "Temp cleanup: nothing to remove"
        )
        print(message, file=sys.stderr)
    return removed


def find_lark_cli() -> str:
    cli = shutil.which("lark-cli")
    if cli:
        return cli
    nvm_root = Path.home() / "AppData" / "Roaming" / "nvm"
    for d in sorted(nvm_root.glob("v*"), reverse=True):
        cmd = d / "lark-cli.cmd"
        if cmd.exists():
            return str(cmd)
    raise SystemExit("未找到 lark-cli，请先安装并完成 `lark-cli auth login`。")


def _decode_proc_output(raw: bytes) -> str:
    for encoding in ("utf-8", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def run_lark_json(lark: str, args: list[str]) -> dict[str, Any]:
    proc = subprocess.run(
        [lark, *args],
        capture_output=True,
        cwd=str(SCRIPTS_DIR),
    )
    stdout = _decode_proc_output(proc.stdout or b"")
    stderr = _decode_proc_output(proc.stderr or b"")
    raw = (stdout + "\n" + stderr).strip()
    start = raw.find("{")
    if start < 0:
        cmd = " ".join(args)
        raise RuntimeError(
            f"lark-cli 未返回 JSON ({cmd}); exit={proc.returncode}; "
            f"stdout={stdout[:400]!r}; stderr={stderr[:400]!r}"
        )
    payload, _end = json.JSONDecoder().raw_decode(raw[start:])
    if payload.get("ok") is False or (
        proc.returncode != 0 and payload.get("ok") is not True
    ):
        raise RuntimeError(f"lark-cli 失败: {args}\n{payload}")
    return payload


def cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        if not value:
            return ""
        first = value[0]
        if isinstance(first, dict):
            return str(first.get("name") or first.get("text") or first.get("id") or "")
        return str(first)
    if isinstance(value, dict):
        return str(value.get("name") or value.get("text") or value.get("id") or "")
    return str(value)


def parse_day(raw: str) -> date | None:
    text = (raw or "").strip()
    if not text:
        return None
    match = DATE_RE.search(text)
    if not match:
        return None
    year, month, day = (int(part) for part in match.groups())
    try:
        return date(year, month, day)
    except ValueError:
        return None


def last_natural_week(today: date | None = None) -> tuple[date, date]:
    today = today or date.today()
    this_monday = today - timedelta(days=today.weekday())
    start = this_monday - timedelta(days=7)
    end = this_monday - timedelta(days=1)
    return start, end


def this_natural_week(today: date | None = None) -> tuple[date, date]:
    today = today or date.today()
    start = today - timedelta(days=today.weekday())
    end = start + timedelta(days=6)
    return start, end


def iso_week_of(day: date) -> tuple[int, int]:
    iso = day.isocalendar()
    return iso.year, iso.week


def parse_range_arg(text: str) -> date:
    parsed = parse_day(text)
    if not parsed:
        raise SystemExit(f"无法解析日期：{text}，请使用 YYYY-MM-DD")
    return parsed


def version_sort_key(name: str) -> tuple[tuple[int, ...], str]:
    nums = tuple(int(part) for part in re.findall(r"\d+", name))
    return (nums, name)


def jira_sort_key(key: str) -> tuple[str, int]:
    match = re.match(r"^([A-Za-z]+)-(\d+)$", key.strip())
    if not match:
        return (key, 0)
    return (match.group(1), int(match.group(2)))


def list_tables(lark: str, base_token: str) -> dict[str, str]:
    payload = run_lark_json(
        lark,
        ["base", "+table-list", "--base-token", base_token, "--as", "user", "--format", "json"],
    )
    return {item["name"]: item["id"] for item in payload["data"]["tables"]}


def list_records(lark: str, base_token: str, table_id: str) -> tuple[list[str], list[list[Any]]]:
    fields: list[str] | None = None
    rows: list[list[Any]] = []
    offset = 0
    while True:
        payload = run_lark_json(
            lark,
            [
                "base",
                "+record-list",
                "--base-token",
                base_token,
                "--table-id",
                table_id,
                "--as",
                "user",
                "--format",
                "json",
                "--limit",
                "200",
                f"--offset={offset}",
            ],
        )
        data = payload["data"]
        if fields is None:
            fields = data["fields"]
        chunk = data.get("data") or []
        rows.extend(chunk)
        if not data.get("has_more") and len(chunk) < 200:
            break
        offset += len(chunk)
        if not chunk:
            break
    assert fields is not None
    return fields, rows


def row_map(fields: list[str], row: list[Any]) -> dict[str, Any]:
    return {name: row[idx] if idx < len(row) else None for idx, name in enumerate(fields)}


def match_assignee(value: str, query: str | None) -> bool:
    if not query:
        return True
    text = value or ""
    return query.lower() in text.lower()


def collect_issues(
    lark: str,
    base_token: str,
    start: date,
    end: date,
    assignee: str | None,
    table_names: list[str] | None = None,
) -> list[dict[str, Any]]:
    tables = list_tables(lark, base_token)
    selected = table_names or DEFAULT_TABLES
    missing = [name for name in selected if name not in tables]
    if missing:
        raise SystemExit(f"Base 中找不到数据表: {', '.join(missing)}")
    issues: list[dict[str, Any]] = []
    for table_name in selected:
        system = TABLE_TO_SYSTEM.get(table_name)
        if not system:
            raise SystemExit(f"不支持的数据表: {table_name}")
        table_id = tables[table_name]
        fields, rows = list_records(lark, base_token, table_id)
        for row in rows:
            item = row_map(fields, row)
            key = cell_text(item.get("Jira编号")).strip()
            summary = cell_text(item.get("概要")).strip()
            status = cell_text(item.get("状态")).strip()
            version = cell_text(item.get("版本号")).strip() or "无版本"
            owner = cell_text(item.get("经办人")).strip()
            completed = parse_day(cell_text(item.get("开发完成日期")))
            if not key or completed is None:
                continue
            if completed < start or completed > end:
                continue
            if version in SKIP_VERSIONS:
                continue
            if not match_assignee(owner, assignee):
                continue
            issues.append(
                {
                    "system": system,
                    "key": key,
                    "summary": summary,
                    "status": status or "未知",
                    "version": version,
                    "assignee": owner,
                    "completed": completed.isoformat(),
                    "table": table_name,
                }
            )
    issues.sort(key=lambda item: (item["system"], item["version"], jira_sort_key(item["key"])))
    return issues


def group_ipos(issues: list[dict[str, Any]]) -> list[tuple[str, list[dict[str, Any]]]]:
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in issues:
        buckets[item["version"]].append(item)

    def version_rank(name: str) -> tuple[int, tuple[int, ...], str]:
        group = buckets[name]
        released = all(issue["status"] in RELEASED_STATUSES for issue in group) if group else False
        # 已发布在前（0），未发布在后（1）；组内按版本号倒序
        nums, label = version_sort_key(name)
        return (0 if released else 1, tuple(-n for n in nums), label)

    ordered: list[tuple[str, list[dict[str, Any]]]] = []
    for name in sorted(buckets, key=version_rank):
        items = sorted(buckets[name], key=lambda item: jira_sort_key(item["key"]))
        ordered.append((name, items))
    return ordered


def format_issue_line(item: dict[str, Any]) -> str:
    return f"{item['key']} ({item['status']}) - {item['summary']}"


def build_sections(
    issues: list[dict[str, Any]],
    feishu_items: list[str],
) -> list[tuple[str, list[str]]]:
    by_system: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in issues:
        by_system[item["system"]].append(item)

    sections: list[tuple[str, list[str]]] = []

    ipos = by_system.get("IPOS") or []
    if ipos:
        lines: list[str] = []
        for version, items in group_ipos(ipos):
            lines.append(f"【{version}】{len(items)} 条")
            lines.extend(format_issue_line(item) for item in items)
        sections.append(("1.IPOS", lines))

    fssc = by_system.get("FSSC") or []
    if fssc:
        items = sorted(fssc, key=lambda item: jira_sort_key(item["key"]))
        lines = [f"【费控】{len(items)} 条"]
        lines.extend(format_issue_line(item) for item in items)
        sections.append(("2.FSSC", lines))

    pfs = by_system.get("PFS") or []
    if pfs:
        items = sorted(pfs, key=lambda item: jira_sort_key(item["key"]))
        lines = [f"【PFS】{len(items)} 条"]
        lines.extend(format_issue_line(item) for item in items)
        number = "3.PFS" if fssc else "2.PFS"
        sections.append((number, lines))

    feishu_issues = by_system.get("FEISHU") or []
    feishu_clean = [text.strip() for text in feishu_items if text and text.strip()]
    if feishu_issues or feishu_clean:
        items = sorted(feishu_issues, key=lambda item: jira_sort_key(item["key"]))
        lines: list[str] = []
        if items:
            lines.append(f"【FEISHU】{len(items)} 条")
            lines.extend(format_issue_line(item) for item in items)
        lines.extend(feishu_clean)
        feishu_n = 1 + len(sections)
        sections.append((f"{feishu_n}.FEISHU", lines))
    return sections


def render_markdown(sections: list[tuple[str, list[str]]]) -> str:
    if not sections:
        return "本周无符合条件的 ISSUE。"
    blocks: list[str] = []
    for title, lines in sections:
        body = "\n".join(lines)
        blocks.append(f"**{title}**\n\n{body}" if body else f"**{title}**")
    return "\n\n".join(blocks)


def render_xml(sections: list[tuple[str, list[str]]]) -> str:
    if not sections:
        return "<p>本周无符合条件的 ISSUE。</p>"
    parts: list[str] = []
    for index, (title, lines) in enumerate(sections):
        parts.append(f"<p><b>{xml_escape(title)}</b></p>")
        for line in lines:
            if line.startswith("【") and "条" in line:
                parts.append(f"<p><b>{xml_escape(line)}</b></p>")
            else:
                parts.append(f"<p>{xml_escape(line)}</p>")
        if index != len(sections) - 1:
            parts.append("<p></p>")
    return "".join(parts)


def wiki_children(lark: str, space_id: str, parent_token: str) -> list[dict[str, Any]]:
    payload = run_lark_json(
        lark,
        [
            "wiki",
            "+node-list",
            "--space-id",
            space_id,
            "--parent-node-token",
            parent_token,
            "--as",
            "user",
            "--page-all",
            "--format",
            "json",
        ],
    )
    return payload["data"].get("nodes") or []


def fetch_period(lark: str, obj_token: str) -> str:
    payload = run_lark_json(
        lark,
        [
            "docs",
            "+fetch",
            "--doc",
            obj_token,
            "--as",
            "user",
            "--doc-format",
            "xml",
            "--scope",
            "outline",
            "--max-depth",
            "1",
        ],
    )
    content = payload["data"]["document"]["content"]
    match = PERIOD_RE.search(content)
    if not match:
        return ""
    y1, m1, d1, y2, m2, d2 = (int(part) for part in match.groups())
    start = date(y1, m1, d1)
    end = date(y2, m2, d2)
    return f"{start.isoformat()}/{end.isoformat()}"


def parse_period_range(text: str) -> tuple[date, date] | None:
    match = PERIOD_RE.search(text) if "周期" in text else None
    if not match and "/" in text:
        start_s, end_s = text.split("/", 1)
        start, end = parse_day(start_s), parse_day(end_s)
        if start and end:
            return start, end
        return None
    if not match:
        return None
    y1, m1, d1, y2, m2, d2 = (int(part) for part in match.groups())
    return date(y1, m1, d1), date(y2, m2, d2)


def _child_meta(child: dict[str, Any], year: int, week: int, period: str, start: date, end: date) -> dict[str, Any]:
    parsed = parse_period_range(period) if period else None
    return {
        "year": year,
        "week": week,
        "title": child.get("title") or "",
        "node_token": child["node_token"],
        "obj_token": child["obj_token"],
        "obj_type": child.get("obj_type"),
        "period": period,
        "period_match": bool(parsed and parsed == (start, end)),
        "url": f"https://epofashiongroup.feishu.cn/wiki/{child['node_token']}",
    }


def locate_weekly_doc(
    lark: str,
    wiki_url: str,
    start: date,
    end: date,
) -> dict[str, Any]:
    node = run_lark_json(
        lark,
        ["wiki", "+node-get", "--node-token", wiki_url, "--as", "user", "--format", "json"],
    )["data"]
    space_id = str(node["space_id"])
    parent_token = node["node_token"]
    children = wiki_children(lark, space_id, parent_token)
    titled: list[tuple[dict[str, Any], int, int]] = []
    for child in children:
        match = DEV_WEEK_TITLE.match(child.get("title") or "")
        if not match:
            continue
        titled.append((child, int(match.group(1)), int(match.group(2))))
    titled.sort(key=lambda item: (item[1], item[2]), reverse=True)

    expect_year, expect_week = iso_week_of(start)
    candidates: list[dict[str, Any]] = []
    chosen: dict[str, Any] | None = None

    # 先核标题等于目标 ISO 周的文档，避免遍历全部历史周报
    for child, year, week in titled:
        if year == expect_year and week == expect_week:
            meta = _child_meta(child, year, week, fetch_period(lark, child["obj_token"]), start, end)
            candidates.append(meta)
            if meta["period_match"]:
                chosen = meta
            break

    if chosen is None:
        for child, year, week in titled:
            if year == expect_year and week == expect_week:
                continue
            meta = _child_meta(child, year, week, fetch_period(lark, child["obj_token"]), start, end)
            candidates.append(meta)
            if meta["period_match"]:
                chosen = meta
                break

    if not candidates and titled:
        child, year, week = titled[0]
        candidates.append(
            _child_meta(child, year, week, fetch_period(lark, child["obj_token"]), start, end)
        )

    candidates.sort(key=lambda item: (item["year"], item["week"]), reverse=True)
    matched = [item for item in candidates if item["period_match"]]
    if chosen is None and matched:
        chosen = matched[0]
    largest = None
    if titled:
        child, year, week = titled[0]
        largest = next((item for item in candidates if item["node_token"] == child["node_token"]), None)
        if largest is None:
            largest = {
                "year": year,
                "week": week,
                "title": child.get("title") or "",
                "node_token": child["node_token"],
                "obj_token": child["obj_token"],
                "url": f"https://epofashiongroup.feishu.cn/wiki/{child['node_token']}",
                "period": "",
                "period_match": False,
            }
    return {
        "parent_title": node.get("title"),
        "space_id": space_id,
        "parent_token": parent_token,
        "chosen": chosen,
        "largest": largest,
        "matched_count": len(matched),
        "dev_report_count": len(titled),
    }


def locate_reporter_row(table_xml: str, reporter_open_id: str) -> bool:
    if reporter_open_id and f'user-id="{reporter_open_id}"' in table_xml:
        return True
    return any(hint in table_xml for hint in REPORTER_NAME_HINTS)


def is_blank_report_row(row: str) -> bool:
    """Only reuse four empty text cells; preserve rows with resources or content."""
    cells = re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.S)
    if len(cells) != 4 or re.search(r"\b(?:rowspan|colspan)=", row):
        return False
    for cell in cells:
        tags = re.findall(r"</?([\w-]+)\b", cell)
        if any(tag not in {"p", "br", "span", "b", "em", "u", "del"} for tag in tags):
            return False
        if unescape(re.sub(r"<[^>]+>", "", cell)).replace("\u200b", "").strip():
            return False
    return True


def report_row_action(table_xml: str, open_id: str) -> str:
    tbody = re.search(r"<tbody>(.*?)</tbody>", table_xml, re.S)
    rows = re.findall(r"<tr>.*?</tr>", tbody.group(1), re.S) if tbody else []
    if any(locate_reporter_row(row.split("</td>", 1)[0], open_id) for row in rows):
        return "update_row"
    if any(is_blank_report_row(row) for row in rows):
        return "fill_blank_row"
    return "create_row"


ROW_ACTION_LABELS = {
    "update_row": "更新已有行",
    "fill_blank_row": "填入空白行",
    "create_row": "创建新行",
}


def search_reporter_id(lark: str, query: str) -> str:
    payload = run_lark_json(
        lark,
        [
            "contact",
            "+search-user",
            "--query",
            query,
            "--as",
            "user",
            "--format",
            "json",
        ],
    )
    data = payload.get("data") or {}
    users = data.get("users") or data.get("items") or []
    if isinstance(data, list):
        users = data
    for user in users:
        open_id = user.get("open_id") or user.get("openId") or user.get("user_id")
        name = user.get("name") or user.get("user_name") or ""
        if open_id and any(hint in name for hint in REPORTER_NAME_HINTS):
            return str(open_id)
        if open_id:
            return str(open_id)
    who = run_lark_json(lark, ["auth", "status", "--json", "--verify"])
    identities = (who.get("identities") or {}).get("user") or {}
    return str(identities.get("openId") or "")


def extract_table_xml(content: str) -> tuple[str, str]:
    match = re.search(r'(<table id="([^"]+)">.*?</table>)', content, re.S)
    if not match:
        raise RuntimeError("文档中未找到汇报表")
    return match.group(1), match.group(2)


def fetch_document_table(lark: str, obj_token: str) -> dict[str, Any]:
    payload = run_lark_json(
        lark,
        [
            "docs",
            "+fetch",
            "--doc",
            obj_token,
            "--as",
            "user",
            "--doc-format",
            "xml",
            "--scope",
            "full",
            "--detail",
            "with-ids",
            "--format",
            "json",
        ],
    )
    content = payload["data"]["document"]["content"]
    table_xml, table_id = extract_table_xml(content)
    return {
        "table_id": table_id,
        "content": table_xml,
        "revision_id": payload["data"]["document"].get("revision_id"),
    }


def reporter_cite_xml(open_id: str) -> str:
    return (
        f'<cite type="user" user-id="{open_id}" '
        f'user-name="{REPORTER_DISPLAY_NAME}"></cite>'
    )


def build_reporter_row(open_id: str, summary_xml: str) -> str:
    return (
        "<tr>"
        f'<td vertical-align="top"><p>{reporter_cite_xml(open_id)}</p></td>'
        f'<td vertical-align="top">{summary_xml}</td>'
        '<td vertical-align="top"><p></p></td>'
        '<td vertical-align="top"><p></p></td>'
        "</tr>"
    )


def normalize_reporter_cell(row: str, open_id: str) -> str:
    if f'user-id="{open_id}"' in row:
        return row
    cite = reporter_cite_xml(open_id)
    return re.sub(
        r"(<tr><td[^>]*>)(.*?)(</td>)",
        rf"\1<p>{cite}</p>\3",
        row,
        count=1,
        flags=re.S,
    )


def replace_row_summary(row: str, summary_xml: str) -> str:
    updated = ROW_SUMMARY_RE.sub(
        rf'\1<td vertical-align="top">{summary_xml}\2',
        row,
        count=1,
    )
    if updated == row:
        raise RuntimeError("未能替换目标行的「本周总结」")
    return updated


def patch_weekly_table(
    table_xml: str,
    *,
    open_id: str,
    summary_xml: str,
    create_row: bool,
) -> str:
    tbody_match = re.search(r"(<tbody>)(.*?)(</tbody>)", table_xml, re.S)
    if not tbody_match:
        raise RuntimeError("汇报表缺少 tbody")
    rows = re.findall(r"<tr>.*?</tr>", tbody_match.group(2), re.S)
    action = report_row_action(table_xml, open_id)
    if action == "create_row":
        rows.append(build_reporter_row(open_id, summary_xml))
    elif action == "fill_blank_row":
        index = next(i for i, row in enumerate(rows) if is_blank_report_row(row))
        row = replace_row_summary(rows[index], summary_xml)
        rows[index] = normalize_reporter_cell(row, open_id)
    else:
        updated = False
        for index, row in enumerate(rows):
            if locate_reporter_row(row.split("</td>", 1)[0], open_id):
                row = replace_row_summary(row, summary_xml)
                row = normalize_reporter_cell(row, open_id)
                rows[index] = row
                updated = True
                break
        if not updated:
            raise RuntimeError("未找到汇报人行，无法更新")
    new_tbody = tbody_match.group(1) + "".join(rows) + tbody_match.group(3)
    return table_xml.replace(tbody_match.group(0), new_tbody, 1)


def write_table_block(lark: str, obj_token: str, table_id: str, table_xml: str) -> dict[str, Any]:
    proc = subprocess.run(
        [
            lark,
            "docs",
            "+update",
            "--doc",
            obj_token,
            "--command",
            "block_replace",
            "--block-id",
            table_id,
            "--content",
            "-",
            "--as",
            "user",
            "--format",
            "json",
        ],
        input=table_xml.encode("utf-8"),
        capture_output=True,
        cwd=str(SCRIPTS_DIR),
    )
    stdout = _decode_proc_output(proc.stdout or b"")
    stderr = _decode_proc_output(proc.stderr or b"")
    raw = (stdout + "\n" + stderr).strip()
    start = raw.find("{")
    if start < 0 or proc.returncode != 0:
        raise RuntimeError(
            f"写入失败: exit={proc.returncode}; stdout={stdout[:400]!r}; stderr={stderr[:400]!r}"
        )
    payload, _end = json.JSONDecoder().raw_decode(raw[start:])
    if not payload.get("ok"):
        raise RuntimeError(f"写入失败: {payload}")
    return payload


def verification_markers(preview: dict[str, Any]) -> list[str]:
    markers = ["1.IPOS"]
    markdown = preview["markdown"]
    if "【" in markdown:
        markers.append("【")
    if "等待测试" in markdown:
        markers.append("等待测试")
    for line in markdown.splitlines():
        if line.startswith(("IPOS-", "FSSC-", "PFS-")):
            markers.append(line.split(" (", 1)[0])
            break
    return markers


def verify_written_doc(
    lark: str,
    obj_token: str,
    open_id: str,
    preview: dict[str, Any],
) -> dict[str, Any]:
    payload = run_lark_json(
        lark,
        [
            "docs",
            "+fetch",
            "--doc",
            obj_token,
            "--scope",
            "full",
            "--detail",
            "simple",
            "--doc-format",
            "xml",
            "--as",
            "user",
            "--format",
            "json",
        ],
    )
    content = payload["data"]["document"]["content"]
    errors: list[str] = []
    if open_id not in content:
        errors.append("未找到汇报人 cite")
    for marker in verification_markers(preview):
        if marker not in content:
            errors.append(f"缺少预期内容：{marker}")
    if "【" in preview["markdown"] and re.search(r"\?[A-Z]", content):
        errors.append("疑似中文乱码")
    return {
        "ok": not errors,
        "errors": errors,
        "revision_id": payload["data"]["document"].get("revision_id"),
    }


def fetch_weekly_table(lark: str, obj_token: str) -> dict[str, Any]:
    payload = run_lark_json(
        lark,
        [
            "docs",
            "+fetch",
            "--doc",
            obj_token,
            "--as",
            "user",
            "--doc-format",
            "xml",
            "--scope",
            "keyword",
            "--keyword",
            "汇报人",
            "--detail",
            "with-ids",
        ],
    )
    content = payload["data"]["document"]["content"]
    table_id_match = re.search(r'<table id="([^"]+)"', content)
    table_id = table_id_match.group(1) if table_id_match else ""
    if table_id:
        full = run_lark_json(
            lark,
            [
                "docs",
                "+fetch",
                "--doc",
                obj_token,
                "--as",
                "user",
                "--doc-format",
                "xml",
                "--scope",
                "range",
                "--start-block-id",
                table_id,
                "--end-block-id",
                table_id,
                "--detail",
                "with-ids",
            ],
        )
        content = full["data"]["document"]["content"]
    return {
        "table_id": table_id,
        "content": content,
        "revision_id": payload["data"]["document"].get("revision_id"),
    }


def build_preview(
    *,
    start: date,
    end: date,
    issues: list[dict[str, Any]],
    sections: list[tuple[str, list[str]]],
    wiki: dict[str, Any],
    reporter_open_id: str,
    table_info: dict[str, Any] | None,
) -> dict[str, Any]:
    year, week = iso_week_of(start)
    chosen = wiki.get("chosen")
    has_row = False
    action = "create_row"
    if table_info and table_info.get("content"):
        action = report_row_action(table_info["content"], reporter_open_id)
        has_row = action == "update_row"
    return {
        "range": {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "iso_year": year,
            "iso_week": week,
            "label": f"{year}【{week}周】 {start.isoformat()} ~ {end.isoformat()}（周一~周日）",
        },
        "counts": {
            "total": len(issues),
            "IPOS": sum(1 for item in issues if item["system"] == "IPOS"),
            "FSSC": sum(1 for item in issues if item["system"] == "FSSC"),
            "PFS": sum(1 for item in issues if item["system"] == "PFS"),
        },
        "issues": issues,
        "markdown": render_markdown(sections),
        "xml": render_xml(sections),
        "wiki": wiki,
        "target_doc": chosen,
        "reporter": {
            "query": REPORTER_QUERY,
            "open_id": reporter_open_id,
            "row_exists": has_row,
            "write_action": action,
        },
        "table": {
            "table_id": (table_info or {}).get("table_id"),
            "revision_id": (table_info or {}).get("revision_id"),
        },
    }


def print_content(preview: dict[str, Any]) -> None:
    print(preview["markdown"])


def print_verify(preview: dict[str, Any]) -> None:
    rng = preview["range"]
    print("----- 周报内容 -----")
    print(preview["markdown"])
    print("-------------------")
    print()
    chosen = preview.get("target_doc")
    if chosen:
        print(f"周报位置：{chosen['title']}")
        print(f"周报 URL：{chosen['url']}")
        period = chosen.get("period") or rng["label"]
        print(f"周报周期：{rng['label']}")
        print(f"文档周期：{period}（与筛选周期一致）")
    else:
        largest = (preview.get("wiki") or {}).get("largest")
        print("周报位置：未找到周期匹配的 Dev 周报")
        print(f"筛选周期：{rng['label']}")
        if largest:
            print(f"当前最大周报：{largest['title']}")
            print(f"周报 URL：{largest['url']}")
            print(f"文档周期：{largest.get('period') or '未解析'}")
    reporter = preview["reporter"]
    print("汇报人：@冯卓君 Niko")
    print(f"行操作：{ROW_ACTION_LABELS[reporter['write_action']]}")
    print()
    if chosen:
        print("请核实周报位置和周期。回复「确认」后写入飞书；其他回复不写入。")
    else:
        print("未匹配到可写入的周报，请先指定周报位置/周期或创建对应周报。不要回复「确认」来写入。")


def print_write_result(result: dict[str, Any]) -> None:
    chosen = result["target_doc"]
    reporter = result["reporter"]
    verify = result["verification"]
    print(f"已写入：{chosen['title']}")
    print(f"周报 URL：{chosen['url']}")
    print(f"行操作：{ROW_ACTION_LABELS[reporter['write_action']]}")
    print(f"文档 revision：{result.get('revision_id')}")
    if verify["ok"]:
        print("校验：通过（汇报人与本周总结中文正常）")
    else:
        print("校验：失败")
        for item in verify["errors"]:
            print(f"- {item}")


def add_common_week_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--week", choices=("last", "this"), default="last")
    parser.add_argument("--start", help="自定义开始日期 YYYY-MM-DD")
    parser.add_argument("--end", help="自定义结束日期 YYYY-MM-DD")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--wiki-url", default=DEFAULT_WIKI_URL)
    parser.add_argument("--assignee", default=REPORTER_QUERY)
    parser.add_argument("--all-assignees", action="store_true")
    parser.add_argument("--feishu", action="append", default=[], help="FEISHU 跟进事项，可重复")
    parser.add_argument(
        "--tables",
        nargs="+",
        choices=list(TABLE_MAP.values()),
        default=DEFAULT_TABLES,
        help="要读取的 Base 数据表",
    )
    parser.add_argument("--json", action="store_true")


def gather_preview(lark: str, args: argparse.Namespace, *, need_wiki: bool) -> dict[str, Any]:
    start, end = resolve_week_range(args)
    base_token = resolve_base_token(lark, args.base_url)
    assignee = None if args.all_assignees else (args.assignee or REPORTER_QUERY)
    feishu_items = [item for item in (args.feishu or [])]
    issues = collect_issues(
        lark, base_token, start, end, assignee, getattr(args, "tables", None)
    )
    sections = build_sections(issues, feishu_items)
    wiki: dict[str, Any] = {
        "parent_title": "",
        "space_id": "",
        "parent_token": "",
        "chosen": None,
        "largest": None,
        "matched_count": 0,
        "dev_report_count": 0,
    }
    reporter_open_id = ""
    table_info = None
    if need_wiki:
        wiki = locate_weekly_doc(lark, args.wiki_url, start, end)
        reporter_open_id = search_reporter_id(lark, REPORTER_QUERY)
        chosen = wiki.get("chosen")
        if chosen:
            table_info = fetch_weekly_table(lark, chosen["obj_token"])
    return build_preview(
        start=start,
        end=end,
        issues=issues,
        sections=sections,
        wiki=wiki,
        reporter_open_id=reporter_open_id,
        table_info=table_info,
    )


def resolve_base_token(lark: str, base_url: str) -> str:
    payload = run_lark_json(
        lark,
        ["base", "+url-resolve", "--url", base_url, "--as", "user", "--format", "json"],
    )
    return payload["data"]["base_token"]


def resolve_week_range(args: argparse.Namespace) -> tuple[date, date]:
    if args.start and args.end:
        start, end = parse_range_arg(args.start), parse_range_arg(args.end)
        if end < start:
            raise SystemExit("结束日期不能早于开始日期")
        return start, end
    if getattr(args, "week", "last") == "this":
        return this_natural_week()
    return last_natural_week()


def cmd_range(args: argparse.Namespace) -> int:
    start, end = resolve_week_range(args)
    year, week = iso_week_of(start)
    payload = {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "iso_year": year,
        "iso_week": week,
        "label": f"{year}【{week}周】 {start.isoformat()} ~ {end.isoformat()}（周一~周日）",
        "base_url": DEFAULT_BASE_URL,
        "tables": ["JIRA-POS", "JIRA-FSSC"],
        "wiki_url": DEFAULT_WIKI_URL,
    }
    if args.json:
        json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
        print()
    else:
        print(f"数据源：{payload['base_url']}")
        print("数据表：JIRA-POS（IPOS）、JIRA-FSSC（FSSC）")
        print(f"周期：{payload['label']}")
    return 0


def cmd_preview(args: argparse.Namespace) -> int:
    lark = find_lark_cli()
    preview = gather_preview(lark, args, need_wiki=args.mode != "content")
    if args.json:
        json.dump(preview, sys.stdout, ensure_ascii=False, indent=2)
        print()
    elif args.mode == "verify":
        print_verify(preview)
    else:
        print_content(preview)
    return 0


def cmd_write(args: argparse.Namespace) -> int:
    lark = find_lark_cli()
    preview = gather_preview(lark, args, need_wiki=True)
    chosen = preview.get("target_doc")
    if not chosen:
        raise RuntimeError("未找到周期匹配的 Dev 周报，拒绝写入")
    if not chosen.get("period_match"):
        raise RuntimeError("目标周报文档周期与筛选周期不一致，拒绝写入")

    obj_token = chosen["obj_token"]
    open_id = preview["reporter"]["open_id"]
    if not open_id:
        raise RuntimeError("未能解析汇报人 open_id")
    summary_xml = preview["xml"]
    create_row = preview["reporter"]["write_action"] == "create_row"

    table_info = fetch_document_table(lark, obj_token)
    table_id = table_info["table_id"]
    preview["reporter"]["write_action"] = report_row_action(table_info["content"], open_id)
    new_table = patch_weekly_table(
        table_info["content"],
        open_id=open_id,
        summary_xml=summary_xml,
        create_row=create_row,
    )
    write_payload = write_table_block(lark, obj_token, table_id, new_table)
    revision_id = write_payload["data"]["document"].get("revision_id")
    verification = verify_written_doc(lark, obj_token, open_id, preview)
    if not verification["ok"]:
        raise RuntimeError("写入后校验失败：" + "；".join(verification["errors"]))

    result = {
        "target_doc": chosen,
        "range": preview["range"],
        "reporter": preview["reporter"],
        "revision_id": revision_id,
        "verification": verification,
        "markdown": preview["markdown"],
    }
    if args.json:
        json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
        print()
    else:
        print_write_result(result)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="飞书 Dev 周报")
    sub = parser.add_subparsers(dest="command", required=True)

    preview = sub.add_parser("preview", help="拉取 ISSUE 并输出周报正文")
    preview.add_argument(
        "--mode",
        choices=("content", "verify"),
        default="content",
        help="content=仅正文（周报预览）；verify=正文+位置+周期（周报编写）",
    )
    add_common_week_args(preview)
    preview.set_defaults(func=cmd_preview)

    write = sub.add_parser("write", help="写入已核实周报（仅用户回复「确认」后使用）")
    add_common_week_args(write)
    write.set_defaults(func=cmd_write)

    week_range = sub.add_parser("range", help="只计算周期与默认数据源，不访问飞书")
    week_range.add_argument("--week", choices=("last", "this"), default="last")
    week_range.add_argument("--start", help="自定义开始日期 YYYY-MM-DD")
    week_range.add_argument("--end", help="自定义结束日期 YYYY-MM-DD")
    week_range.add_argument("--json", action="store_true")
    week_range.set_defaults(func=cmd_range)

    cleanup = sub.add_parser("cleanup", help="清理脚本产生的临时文件和 __pycache__")
    cleanup.add_argument("--json", action="store_true")
    cleanup.set_defaults(func=cmd_cleanup)
    return parser


def cmd_cleanup(args: argparse.Namespace) -> int:
    result = cleanup_temp_files(verbose=not args.json)
    if args.json:
        json.dump(result, sys.stdout, ensure_ascii=False)
        print()
    return 0


def main() -> int:
    parser = build_parser()
    try:
        args = parser.parse_args()
        return args.func(args)
    except (RuntimeError, json.JSONDecodeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    finally:
        cleanup_temp_files(verbose=False)


if __name__ == "__main__":
    raise SystemExit(main())
