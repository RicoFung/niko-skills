from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

JIRA_BASE = "http://jira.moco.com:8080"
SKIP_VERSIONS = frozenset({"需求任务池", "所有问题"})

TRACK_FIELDS = [
    "Jira编号",
    "概要",
    "经办人",
    "状态",
    "版本号",
    "类型",
    "优先级",
    "Jira链接",
    "开发完成日期",
]

SyncStrategy = Literal["upsert_cleanup", "append"]
IssueSource = Literal["release", "issues"]

NO_VERSION = "无版本"


@dataclass(frozen=True)
class TableConfig:
    name: str
    jira_project: str
    release_status: str
    strategy: SyncStrategy
    recent_n: int = 0  # 0 = all versions from page filter
    enrich_dev_date: bool = True
    source: IssueSource = "release"
    fallback_version: str = NO_VERSION


TABLE_CONFIGS: dict[str, TableConfig] = {
    "JIRA-POS": TableConfig(
        name="JIRA-POS",
        jira_project="IPOS",
        release_status="unreleased",
        strategy="upsert_cleanup",
    ),
    "JIRA-MUSEUM": TableConfig(
        name="JIRA-MUSEUM",
        jira_project="MUSEUM",
        release_status="no-filter",
        strategy="upsert_cleanup",
        recent_n=2,
    ),
    "JIRA-FSSC": TableConfig(
        name="JIRA-FSSC",
        jira_project="FSSC",
        release_status="unreleased",
        strategy="upsert_cleanup",
        source="issues",
        fallback_version=NO_VERSION,
    ),
    "JIRA-PFS": TableConfig(
        name="JIRA-PFS",
        jira_project="PFS",
        release_status="unreleased",
        strategy="upsert_cleanup",
        source="issues",
        fallback_version=NO_VERSION,
    ),
    "JIRA-FEISHU": TableConfig(
        name="JIRA-FEISHU",
        jira_project="FEISHU",
        release_status="unreleased",
        strategy="upsert_cleanup",
        source="issues",
        fallback_version=NO_VERSION,
    ),
}

DEFAULT_BASE_URL = (
    "https://epofashiongroup.feishu.cn/base/VmxTbNSq0aErKEsPod3cqcmonRf"
)
