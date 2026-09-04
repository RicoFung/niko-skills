from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

from .cli_tools import run_lark_json
from .config import JIRA_BASE, TRACK_FIELDS
from .paths import SCRIPTS_DIR
from .temp_cleanup import ensure_tmp_dir


def _cell_version(value) -> str:
    if isinstance(value, list):
        return value[0] if value else ""
    return value or ""


def list_records(lark: str, base_token: str, table_id: str) -> tuple[list[str], list[tuple[str, list]]]:
    fields: list[str] | None = None
    records: list[tuple[str, list]] = []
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
        chunk = list(zip(data["record_id_list"], data["data"]))
        records.extend(chunk)
        if len(chunk) < 200:
            break
        offset += 200
    assert fields is not None
    return fields, records


def _normalize_select_option(opt: dict) -> dict:
    out = {"name": opt["name"]}
    if opt.get("hue"):
        out["hue"] = opt["hue"]
    if opt.get("lightness"):
        out["lightness"] = opt["lightness"]
    return out


def ensure_version_options(
    lark: str, base_token: str, table_id: str, version_names: set[str]
) -> list[str]:
    payload = run_lark_json(
        lark,
        [
            "base",
            "+field-get",
            "--base-token",
            base_token,
            "--table-id",
            table_id,
            "--field-id",
            "版本号",
            "--as",
            "user",
            "--format",
            "json",
        ],
    )
    field = payload["data"]["field"]
    existing_opts = [_normalize_select_option(o) for o in field.get("options", [])]
    existing = {o["name"] for o in existing_opts}
    missing = sorted(version_names - existing)
    if not missing:
        return []
    new_options = existing_opts + [
        {"name": n, "hue": "Blue", "lightness": "Light"} for n in missing
    ]
    body = {
        "name": field.get("name") or "版本号",
        "type": "select",
        "multiple": bool(field.get("multiple", False)),
        "options": new_options,
    }
    body_rel = _write_json_payload(body)
    try:
        run_lark_json(
            lark,
            [
                "base",
                "+field-update",
                "--base-token",
                base_token,
                "--table-id",
                table_id,
                "--field-id",
                field.get("id") or "版本号",
                "--as",
                "user",
                "--json",
                f"@{body_rel}",
                "--yes",
            ],
        )
    finally:
        _unlink_payload(body_rel)
    return missing


def format_dev_complete_date(raw: str | None) -> str | None:
    if not raw or not raw.strip():
        return None
    raw = raw.strip()
    iso = re.match(r"(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})", raw)
    if iso:
        return f"{iso.group(1)} {iso.group(2)}:{iso.group(3)}"
    if re.match(r"\d{4}-\d{2}-\d{2}", raw):
        return raw[:16] if len(raw) >= 16 else raw[:10]
    if re.search(r"\d", raw):
        return raw
    return None


def row_from_issue(issue: dict, version: str) -> list:
    assignee = (issue.get("assignee") or "未分配").strip() or "未分配"
    return [
        issue["key"],
        issue.get("summary", ""),
        assignee,
        issue.get("status", ""),
        version,
        issue.get("type", ""),
        issue.get("priority", ""),
        f"{JIRA_BASE}/browse/{issue['key']}",
        format_dev_complete_date(issue.get("dev_complete_date")),
    ]


def row_to_fields(row: list) -> dict:
    return {k: v for k, v in zip(TRACK_FIELDS, row) if v is not None}


def _write_json_payload(data: dict) -> str:
    """Write JSON under scripts/.tmp and return path relative to SCRIPTS_DIR."""
    tmp_dir = ensure_tmp_dir()
    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".json",
        delete=False,
        encoding="utf-8",
        dir=tmp_dir,
        prefix="payload_",
    ) as f:
        json.dump(data, f, ensure_ascii=False)
        return str(Path(".tmp") / Path(f.name).name)


def _unlink_payload(rel_path: str) -> None:
    (SCRIPTS_DIR / rel_path).unlink(missing_ok=True)


def upsert_records(
    lark: str, base_token: str, table_id: str, rows: list[list]
) -> tuple[int, int]:
    fields, existing = list_records(lark, base_token, table_id)
    ji = fields.index("Jira编号")
    vi = fields.index("版本号")
    key_map: dict[tuple[str, str], str] = {}
    for rid, row in existing:
        key_map[(row[ji], _cell_version(row[vi]))] = rid

    created = updated = 0
    for row in rows:
        rid = key_map.get((row[0], row[4]))
        body_rel = _write_json_payload(row_to_fields(row))
        args = [
            "base",
            "+record-upsert",
            "--base-token",
            base_token,
            "--table-id",
            table_id,
            "--as",
            "user",
            "--json",
            f"@{body_rel}",
        ]
        try:
            if rid:
                args.extend(["--record-id", rid])
                run_lark_json(lark, args)
                updated += 1
            else:
                run_lark_json(lark, args)
                created += 1
        finally:
            _unlink_payload(body_rel)
    return created, updated


def append_records(
    lark: str, base_token: str, table_id: str, rows: list[list]
) -> tuple[int, int]:
    fields, existing = list_records(lark, base_token, table_id)
    ji = fields.index("Jira编号")
    vi = fields.index("版本号")
    existing_keys = {(row[ji], _cell_version(row[vi])) for _, row in existing}

    to_create = [r for r in rows if (r[0], r[4]) not in existing_keys]
    skipped = len(rows) - len(to_create)
    if not to_create:
        return 0, skipped

    created = 0
    for i in range(0, len(to_create), 200):
        chunk = to_create[i : i + 200]
        body_rel = _write_json_payload({"fields": TRACK_FIELDS, "rows": chunk})
        try:
            run_lark_json(
                lark,
                [
                    "base",
                    "+record-batch-create",
                    "--base-token",
                    base_token,
                    "--table-id",
                    table_id,
                    "--as",
                    "user",
                    "--json",
                    f"@{body_rel}",
                ],
            )
        finally:
            _unlink_payload(body_rel)
        created += len(chunk)
    return created, skipped


def cleanup_missing_issue_versions(
    lark: str,
    base_token: str,
    table_id: str,
    keep_pairs: set[tuple[str, str]],
    *,
    dry_run: bool = False,
) -> dict:
    """Delete Base rows whose (Jira编号, 版本号) is not in the current Jira set."""
    fields, records = list_records(lark, base_token, table_id)
    ji = fields.index("Jira编号")
    vi = fields.index("版本号")
    to_delete: list[str] = []
    kept = 0
    for rid, row in records:
        pair = (row[ji] or "", _cell_version(row[vi]))
        if pair in keep_pairs:
            kept += 1
        else:
            to_delete.append(rid)
            print(f"delete {pair[0]} version={pair[1]}")

    print(f"keep={kept} delete={len(to_delete)} pairs={len(keep_pairs)}")
    if not to_delete:
        print("Nothing to delete.")
        return {"kept": kept, "deleted": 0}

    if dry_run:
        print(f"[dry-run] would delete {len(to_delete)} records")
        return {"kept": kept, "deleted": 0, "dry_run": len(to_delete)}

    deleted = _delete_record_ids(lark, base_token, table_id, to_delete)
    return {"kept": kept, "deleted": deleted}


def _delete_record_ids(
    lark: str, base_token: str, table_id: str, to_delete: list[str]
) -> int:
    deleted = 0
    for i in range(0, len(to_delete), 50):
        chunk = to_delete[i : i + 50]
        body_rel = _write_json_payload({"record_id_list": chunk})
        try:
            run_lark_json(
                lark,
                [
                    "base",
                    "+record-delete",
                    "--base-token",
                    base_token,
                    "--table-id",
                    table_id,
                    "--as",
                    "user",
                    "--json",
                    f"@{body_rel}",
                    "--yes",
                ],
            )
        finally:
            _unlink_payload(body_rel)
        deleted += len(chunk)
        print(f"deleted {len(chunk)} records")
    return deleted


def cleanup_unreleased_versions(
    lark: str,
    base_token: str,
    table_id: str,
    keep_versions: list[str],
    *,
    dry_run: bool = False,
) -> dict:
    keep = set(keep_versions)
    fields, records = list_records(lark, base_token, table_id)
    vi = fields.index("版本号")
    ji = fields.index("Jira编号")

    to_delete: list[str] = []
    kept = 0
    for rid, row in records:
        ver = _cell_version(row[vi])
        if ver in keep:
            kept += 1
        else:
            to_delete.append(rid)
            print(f"delete {row[ji]} version={ver}")

    print(f"keep={kept} delete={len(to_delete)} versions={sorted(keep)}")
    if not to_delete:
        print("Nothing to delete.")
        return {"kept": kept, "deleted": 0}

    if dry_run:
        print(f"[dry-run] would delete {len(to_delete)} records")
        return {"kept": kept, "deleted": 0, "dry_run": len(to_delete)}

    deleted = _delete_record_ids(lark, base_token, table_id, to_delete)
    return {"kept": kept, "deleted": deleted}


def cleanup_missing_issues(
    lark: str,
    base_token: str,
    table_id: str,
    keep_keys: set[str],
    *,
    dry_run: bool = False,
) -> dict:
    fields, records = list_records(lark, base_token, table_id)
    ji = fields.index("Jira编号")
    to_delete: list[str] = []
    kept = 0
    for rid, row in records:
        key = row[ji] or ""
        if key in keep_keys:
            kept += 1
        else:
            to_delete.append(rid)
            print(f"delete {key}")

    print(f"keep={kept} delete={len(to_delete)} keys={sorted(keep_keys)}")
    if not to_delete:
        print("Nothing to delete.")
        return {"kept": kept, "deleted": 0}

    if dry_run:
        print(f"[dry-run] would delete {len(to_delete)} records")
        return {"kept": kept, "deleted": 0, "dry_run": len(to_delete)}

    deleted = _delete_record_ids(lark, base_token, table_id, to_delete)
    return {"kept": kept, "deleted": deleted}
