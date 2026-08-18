"""Close the Jira browser session and remove all disposable runtime artifacts.

The persistent Playwright profile is intentionally retained so Jira login state
can be reused by the next task.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from jira_pw import jira_cli
from pw_cli import cleanup_runtime_dir


SKILL_ROOT = Path(__file__).resolve().parent.parent
CALLER_ROOT = Path.cwd().resolve()
LEGACY_ARTIFACTS = (
    SKILL_ROOT / ".playwright-cli",
    SKILL_ROOT / "scripts" / ".playwright-cli",
    SKILL_ROOT / "scripts" / "__pycache__",
    CALLER_ROOT / ".playwright-cli",
    CALLER_ROOT / "jira-login.png",
)


def remove_legacy_artifacts() -> None:
    for path in LEGACY_ARTIFACTS:
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        elif path.exists():
            path.unlink(missing_ok=True)


def main() -> int:
    # Closing may fail when no daemon exists; cleanup must still continue.
    jira_cli(["close"], capture=True)
    cleanup_runtime_dir()
    remove_legacy_artifacts()
    print("Jira session closed; temporary files removed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
