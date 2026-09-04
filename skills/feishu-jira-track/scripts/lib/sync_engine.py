from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .cli_tools import find_lark_cli
from .config import SKIP_VERSIONS, TABLE_CONFIGS, TableConfig
from .feishu_base import (
    append_records,
    cleanup_missing_issue_versions,
    cleanup_missing_issues,
    ensure_version_options,
    row_from_issue,
    upsert_records,
)
from .jira_browser import JiraBrowser


@dataclass
class SyncResult:
    table: str
    versions: list[str]
    issues: int
    created: int
    updated: int = 0
    skipped: int = 0
    cleanup_deleted: int = 0
    added_version_options: list[str] | None = None

    def to_dict(self) -> dict:
        out = {
            "versions": self.versions,
            "issues": self.issues,
            "created": self.created,
        }
        if self.updated:
            out["updated"] = self.updated
        if self.skipped:
            out["skipped"] = self.skipped
        if self.cleanup_deleted:
            out["cleanup_deleted"] = self.cleanup_deleted
        if self.added_version_options:
            out["added_version_options"] = self.added_version_options
        return out


class JiraTrackSync:
    def __init__(
        self,
        base_token: str,
        *,
        jira_auth: str | None = None,
        museum_recent_n: int | None = None,
        versions: list[str] | None = None,
    ) -> None:
        self.base_token = base_token
        self.lark = find_lark_cli()
        self.jira = JiraBrowser(auth_state=Path(jira_auth) if jira_auth else None)
        self._jira_auth_path = Path(jira_auth) if jira_auth else None
        self.museum_recent_n = museum_recent_n
        self.version_filter = set(versions) if versions else None

    def run(self, tables: list[str]) -> dict[str, dict]:
        self.jira.ensure_session()
        if self.jira.is_login_page():
            raise SystemExit(
                "Jira 未登录。请在 Playwright 浏览器中完成登录后重试，"
                "或提供有效的 --jira-auth 状态文件。"
            )

        results: dict[str, dict] = {}
        for name in tables:
            cfg = TABLE_CONFIGS.get(name)
            if not cfg:
                raise SystemExit(f"未知数据表: {name}，支持: {', '.join(TABLE_CONFIGS)}")
            result = self._sync_table(cfg)
            results[name] = result.to_dict()
            print()

        if self._jira_auth_path:
            self.jira.save_auth(self._jira_auth_path)

        return results

    def _sync_table(self, cfg: TableConfig) -> SyncResult:
        print(f"=== {cfg.name} ({cfg.jira_project}) ===")
        if cfg.source == "issues":
            return self._sync_project_issues(cfg)
        versions = self.jira.get_version_links(cfg.jira_project, cfg.release_status)
        recent_n = self.museum_recent_n if cfg.name == "JIRA-MUSEUM" else cfg.recent_n
        if recent_n:
            versions = versions[:recent_n]
        if self.version_filter is not None:
            versions = [v for v in versions if v["name"] in self.version_filter]
            found = {v["name"] for v in versions}
            missing = sorted(self.version_filter - found)
            if missing:
                raise SystemExit(
                    f"未在 Jira {cfg.jira_project} Release 页找到版本: {', '.join(missing)}"
                )
        version_names = [v["name"] for v in versions]
        print(f"Versions: {version_names}")
        if not versions:
            raise SystemExit(f"{cfg.name}: 没有可同步的版本")

        rows = self._collect_issues(versions, enrich_dev_date=cfg.enrich_dev_date)
        added = ensure_version_options(self.lark, self.base_token, cfg.name, set(version_names))
        if added:
            print(f"Added version options: {added}")

        if cfg.strategy == "upsert_cleanup":
            created, updated = upsert_records(self.lark, self.base_token, cfg.name, rows)
            # 指定 --versions 时只处理这些版本，不清理 Base 中其他版本记录
            cleanup_deleted = 0
            if self.version_filter is None:
                keep_pairs = {(row[0], row[4]) for row in rows}
                cleanup = cleanup_missing_issue_versions(
                    self.lark, self.base_token, cfg.name, keep_pairs
                )
                cleanup_deleted = cleanup.get("deleted", 0)
            else:
                print("Skip cleanup: version filter is set")
            return SyncResult(
                table=cfg.name,
                versions=version_names,
                issues=len(rows),
                created=created,
                updated=updated,
                cleanup_deleted=cleanup_deleted,
                added_version_options=added or None,
            )

        created, skipped = append_records(self.lark, self.base_token, cfg.name, rows)
        return SyncResult(
            table=cfg.name,
            versions=version_names,
            issues=len(rows),
            created=created,
            skipped=skipped,
            added_version_options=added or None,
        )

    def _sync_project_issues(self, cfg: TableConfig) -> SyncResult:
        keys = self.jira.get_project_issue_keys(cfg.jira_project)
        if self.version_filter is not None:
            print("Skip version filter: issue-source table syncs project issues")
        print(f"Open issues: {keys}")
        if not keys:
            raise SystemExit(f"{cfg.name}: 没有可同步的 Issue")

        rows: list[list] = []
        version_names: set[str] = set()
        for key in keys:
            print(f"  Reading {key} ...")
            detail = self.jira.get_issue_detail(key)
            versions = [
                v for v in (detail.get("versions") or []) if v and v not in SKIP_VERSIONS
            ]
            if not versions:
                versions = [cfg.fallback_version]
            for ver in versions:
                version_names.add(ver)
                rows.append(row_from_issue(detail, ver))

        added = ensure_version_options(
            self.lark, self.base_token, cfg.name, version_names
        )
        if added:
            print(f"Added version options: {added}")

        created, updated = upsert_records(self.lark, self.base_token, cfg.name, rows)
        cleanup_deleted = 0
        if cfg.strategy == "upsert_cleanup":
            cleanup = cleanup_missing_issues(
                self.lark, self.base_token, cfg.name, set(keys)
            )
            cleanup_deleted = cleanup.get("deleted", 0)
        return SyncResult(
            table=cfg.name,
            versions=sorted(version_names),
            issues=len(rows),
            created=created,
            updated=updated,
            cleanup_deleted=cleanup_deleted,
            added_version_options=added or None,
        )

    def _collect_issues(self, versions: list[dict], *, enrich_dev_date: bool = True) -> list[list]:
        all_rows: list[list] = []
        seen: set[tuple[str, str]] = set()
        dev_date_cache: dict[str, str] = {}
        for ver in versions:
            print(f"  Reading {ver['name']} ...")
            issues = self.jira.get_issues_for_version(ver["href"])
            for issue in issues:
                pair = (issue["key"], ver["name"])
                if pair in seen:
                    continue
                seen.add(pair)
                if enrich_dev_date:
                    key = issue["key"]
                    if key not in dev_date_cache:
                        dev_date_cache[key] = self.jira.get_dev_complete_date(key)
                    issue["dev_complete_date"] = dev_date_cache[key]
                all_rows.append(row_from_issue(issue, ver["name"]))
            print(f"    {len(issues)} issues")
        if enrich_dev_date and dev_date_cache:
            filled = sum(1 for v in dev_date_cache.values() if v)
            print(f"  dev_complete_date: {filled}/{len(dev_date_cache)} issues")
        return all_rows
