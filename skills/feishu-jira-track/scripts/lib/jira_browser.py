from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

from .cli_tools import find_playwright_cli
from .config import JIRA_BASE, SKIP_VERSIONS

EXTRACT_VERSION_LINKS_JS = (
    "JSON.stringify([...document.querySelectorAll('a')]"
    ".filter(a => a.href && a.href.includes('fixforversion'))"
    ".map(a => ({ name: a.textContent.trim(), href: a.href })))"
)

EXTRACT_ISSUES_JS = (
    "JSON.stringify([...document.querySelectorAll('table tr')]"
    ".filter(r => { const key = r.querySelector('td a[href*=\"/browse/\"]');"
    " return key && /[A-Z]+-\\d+/.test(key.textContent.trim()); })"
    ".map(r => { const tds = [...r.querySelectorAll('td')];"
    " const keyLink = r.querySelector('td a[href*=\"/browse/\"]');"
    " const key = keyLink.textContent.trim();"
    " const imgs = [...r.querySelectorAll('td img[alt]')];"
    " const summaryCell = tds.find(td => td.querySelector('a[href*=\"/browse/\"]')"
    " && td.textContent.trim() !== key) || tds[3];"
    " return { key, priority: imgs[0] ? imgs[0].alt : '',"
    " type: imgs[1] ? imgs[1].alt : '',"
    " summary: summaryCell ? summaryCell.textContent.trim() : '',"
    " assignee: (tds[4] ? tds[4].textContent.trim() : '') || '未分配',"
    " status: tds[5] ? tds[5].textContent.trim() : '' }; }))"
)

EXTRACT_DEV_DATE_JS = (
    "(() => {"
    " for (const dt of document.querySelectorAll('dl dt')) {"
    " if (!dt.textContent.includes('开发完成日期')) continue;"
    " const dd = dt.nextElementSibling;"
    " if (!dd) return '';"
    " const timeEl = dd.querySelector('time[datetime]');"
    " if (timeEl) return timeEl.getAttribute('datetime') || '';"
    " for (const el of dd.querySelectorAll('[title]')) {"
    " const t = el.getAttribute('title');"
    " if (t && /\\d/.test(t)) return t;"
    " }"
    " return dd.textContent.trim();"
    " }"
    " return '';"
    "})()"
)


class JiraBrowser:
    def __init__(self, auth_state: Path | None = None) -> None:
        self._pw = find_playwright_cli()
        self._auth_state = auth_state

    def ensure_session(self) -> None:
        # 复用已打开的 jira-explorer 会话；仅在未登录时再 open + state-load
        try:
            title = self.eval("document.title")
            href = self.eval("location.href")
            if (
                isinstance(title, str)
                and isinstance(href, str)
                and href.startswith(JIRA_BASE)
                and "login" not in href.lower()
                and title not in ("登录 - EPO Jira", "Log in")
            ):
                return
        except Exception:
            pass

        self._run(["open", "about:blank", "--persistent"])
        if self._auth_state and self._auth_state.is_file():
            self._run(["state-load", str(self._auth_state)])

    def save_auth(self, path: Path) -> None:
        self._run(["state-save", str(path)])

    def goto(self, url: str) -> None:
        cmd = f'"{self._pw}" -s=jira-explorer goto "{url}"'
        subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        time.sleep(5)

    def eval(self, js: str):
        out = self._run(["eval", js])
        m = re.search(r"### Result\s*\n([\s\S]*?)(?:\n### |\Z)", out)
        if not m:
            raise RuntimeError(f"Cannot parse eval result:\n{out[-2000:]}")
        val = m.group(1).strip()
        if val.startswith('"') and val.endswith('"'):
            return json.loads(val)
        if val.startswith("[") or val.startswith("{"):
            return json.loads(val)
        if val in ("false", "true", "null") or re.fullmatch(r"-?\d+(?:\.\d+)?", val):
            return val
        return val

    def is_login_page(self) -> bool:
        title = self.eval("document.title")
        href = self.eval("location.href")
        if not isinstance(title, str) or not isinstance(href, str):
            return False
        return "login" in href.lower() or title in ("登录 - EPO Jira", "Log in")

    def release_page_url(self, project: str, status: str) -> str:
        return (
            f"{JIRA_BASE}/projects/{project}"
            f"?selectedItem=com.atlassian.jira.jira-projects-plugin:release-page"
            f"&status={status}"
        )

    def get_version_links(self, project: str, status: str) -> list[dict]:
        self.goto(self.release_page_url(project, status))
        links = self.eval(EXTRACT_VERSION_LINKS_JS)
        if isinstance(links, str):
            links = json.loads(links)
        return [x for x in links if x["name"] not in SKIP_VERSIONS]

    def get_issues_for_version(self, version_url: str) -> list[dict]:
        self.goto(version_url)
        issues = self.eval(EXTRACT_ISSUES_JS)
        if isinstance(issues, str):
            issues = json.loads(issues)
        return issues

    def get_dev_complete_date(self, issue_key: str) -> str:
        self.goto(f"{JIRA_BASE}/browse/{issue_key}")
        val = self.eval(EXTRACT_DEV_DATE_JS)
        return val if isinstance(val, str) else ""

    def _run(self, args: list[str], *, timeout: int = 120) -> str:
        proc = subprocess.run(
            [self._pw, "-s=jira-explorer", *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode != 0 and "Result" not in out and "### Page" not in out:
            raise RuntimeError(f"playwright-cli failed: {args}\n{out}")
        return out
