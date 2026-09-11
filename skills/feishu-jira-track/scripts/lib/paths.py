from __future__ import annotations

import tempfile
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = SKILL_ROOT / "scripts"
# lark-cli denylists workspace paths under c:\Dev; keep payloads in system temp.
TMP_DIR = Path(tempfile.gettempdir()) / "feishu-jira-track"
SKILLS_ROOT = SKILL_ROOT.parent
REPO_ROOT = SKILL_ROOT.parents[2]
JIRA_EXPLORER_SKILL = SKILLS_ROOT / "jira-explorer" / "SKILL.md"
JIRA_EXPLORER_ROOT = SKILLS_ROOT / "jira-explorer"
DEFAULT_JIRA_AUTH = Path("c:/Dev/projects/jee/chok2-project/jira-auth.json")
