"""
Bitbucket REST API v2.0 Client
================================
Provides PR discovery, diff retrieval, file content, and branch metadata
for the CodeGuard, UnitTestGen, FunctionalTestGen, and ReleaseGuard agents.

Authentication: HTTP Basic Auth (username + app_password).
Set BITBUCKET_USERNAME and BITBUCKET_APP_PASSWORD in .env.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

import requests
from requests.auth import HTTPBasicAuth

from config.settings import get_settings
from utils.logger import get_logger

logger = get_logger(__name__)


class BitbucketClient:
    """
    Thin wrapper around Bitbucket REST API v2.0.

    All methods return plain dicts / strings so callers stay
    decoupled from the HTTP layer.  Returns None / empty list on
    any non-fatal failure (e.g. PR not found) so agents can
    degrade gracefully without crashing.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.base = self.settings.bitbucket_api_base.rstrip("/")
        self.workspace = self.settings.bitbucket_workspace
        self.repo_slug = self.settings.bitbucket_repo_slug
        self.auth = HTTPBasicAuth(
            self.settings.bitbucket_username,
            self.settings.bitbucket_app_password,
        )
        self._enabled = bool(
            self.settings.bitbucket_workspace
            and self.settings.bitbucket_username
            and self.settings.bitbucket_app_password
        )
        if not self._enabled:
            logger.warning(
                "[Bitbucket] Credentials incomplete — Bitbucket integration disabled. "
                "Set BITBUCKET_WORKSPACE, BITBUCKET_USERNAME, BITBUCKET_APP_PASSWORD."
            )

    # ── PR Discovery ───────────────────────────────────────────────────────

    def find_pr_for_ticket(self, issue_key: str) -> Optional[Dict[str, Any]]:
        """
        Find the most recent PR whose branch name or title contains *issue_key*.

        Search strategy (in order):
        1. Branch name contains issue_key (e.g. feature/KAN-42-payment)
        2. PR title contains issue_key
        3. Falls back to scanning last 50 open + merged PRs

        Returns:
            PR dict with keys: id, title, state, source_branch, dest_branch,
            author, created_on, updated_on — or None if not found.
        """
        if not self._enabled:
            return None

        logger.info(f"[Bitbucket] Searching PR for ticket {issue_key}")

        # Try open PRs first, then merged
        for state in ("OPEN", "MERGED"):
            prs = self._list_prs(state=state)
            for pr in prs:
                branch = pr.get("source", {}).get("branch", {}).get("name", "")
                title = pr.get("title", "")
                if issue_key.lower() in branch.lower() or issue_key.lower() in title.lower():
                    logger.info(
                        f"[Bitbucket] Found PR #{pr['id']} ({state}) for {issue_key}"
                    )
                    return self._normalise_pr(pr)

        logger.info(f"[Bitbucket] No PR found for {issue_key}")
        return None

    def _list_prs(
        self, state: str = "OPEN", page_size: int = 50
    ) -> List[Dict[str, Any]]:
        """List PRs for the configured repository."""
        url = (
            f"{self.base}/repositories/{self.workspace}/{self.repo_slug}/pullrequests"
        )
        params = {"state": state, "pagelen": page_size}
        try:
            resp = self._get(url, params=params)
            return resp.get("values", []) if resp else []
        except Exception as exc:
            logger.warning(f"[Bitbucket] Failed to list PRs: {exc}")
            return []

    # ── PR Details ─────────────────────────────────────────────────────────

    def get_pr_details(self, pr_id: int) -> Optional[Dict[str, Any]]:
        """
        Fetch detailed PR metadata including reviewers and merge status.

        Returns normalised dict or None on error.
        """
        if not self._enabled:
            return None

        url = (
            f"{self.base}/repositories/{self.workspace}/{self.repo_slug}"
            f"/pullrequests/{pr_id}"
        )
        raw = self._get(url)
        return self._normalise_pr(raw) if raw else None

    def _normalise_pr(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """Extract the key fields used by agents from a raw PR payload."""
        return {
            "id": raw.get("id"),
            "title": raw.get("title", ""),
            "state": raw.get("state", "UNKNOWN"),
            "description": raw.get("description", ""),
            "source_branch": raw.get("source", {}).get("branch", {}).get("name", ""),
            "dest_branch": raw.get("destination", {}).get("branch", {}).get("name", ""),
            "author": raw.get("author", {}).get("display_name", "Unknown"),
            "reviewer_count": len(raw.get("reviewers", [])),
            "created_on": raw.get("created_on", ""),
            "updated_on": raw.get("updated_on", ""),
            "comment_count": raw.get("comment_count", 0),
            "merge_commit": raw.get("merge_commit", {}).get("hash", ""),
            "raw": raw,
        }

    # ── Diff / Changed Files ───────────────────────────────────────────────

    def get_pr_diff(self, pr_id: int) -> str:
        """
        Fetch the unified diff for a PR.

        Returns raw diff string (may be large); callers should truncate
        as needed.  Returns empty string on failure.
        """
        if not self._enabled:
            return ""

        url = (
            f"{self.base}/repositories/{self.workspace}/{self.repo_slug}"
            f"/pullrequests/{pr_id}/diff"
        )
        try:
            resp = requests.get(url, auth=self.auth, timeout=30)
            if resp.status_code == 200:
                return resp.text
            logger.warning(
                f"[Bitbucket] Diff fetch failed for PR #{pr_id}: {resp.status_code}"
            )
            return ""
        except Exception as exc:
            logger.warning(f"[Bitbucket] Diff request error: {exc}")
            return ""

    def get_changed_files(self, pr_id: int) -> List[Dict[str, Any]]:
        """
        Return a list of files changed in a PR.

        Each entry: {path, extension, status, lines_added, lines_removed}
        """
        if not self._enabled:
            return []

        url = (
            f"{self.base}/repositories/{self.workspace}/{self.repo_slug}"
            f"/pullrequests/{pr_id}/diffstat"
        )
        raw = self._get(url)
        if not raw:
            return []

        files = []
        for entry in raw.get("values", []):
            path = (
                entry.get("new", {}) or entry.get("old", {}) or {}
            ).get("path", "")
            ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
            files.append(
                {
                    "path": path,
                    "extension": ext,
                    "status": entry.get("status", "modified"),
                    "lines_added": entry.get("lines_added", 0),
                    "lines_removed": entry.get("lines_removed", 0),
                }
            )
        return files

    # ── File Content ───────────────────────────────────────────────────────

    def get_file_content(
        self, file_path: str, commit_hash: str = "HEAD"
    ) -> str:
        """
        Retrieve raw file content at a specific commit.

        Returns empty string if the file does not exist or fetch fails.
        """
        if not self._enabled:
            return ""

        url = (
            f"{self.base}/repositories/{self.workspace}/{self.repo_slug}"
            f"/src/{commit_hash}/{file_path}"
        )
        try:
            resp = requests.get(url, auth=self.auth, timeout=30)
            if resp.status_code == 200:
                return resp.text
            logger.debug(
                f"[Bitbucket] File not found: {file_path}@{commit_hash} "
                f"({resp.status_code})"
            )
            return ""
        except Exception as exc:
            logger.warning(f"[Bitbucket] File content error: {exc}")
            return ""

    def get_pr_file_contents(
        self, pr_id: int, max_files: int = 10, max_chars_per_file: int = 4000
    ) -> Dict[str, str]:
        """
        Convenience method: fetch content for all changed files in a PR.

        Respects max_files and max_chars_per_file limits to keep LLM
        context sizes manageable.  Skips binary/generated files.

        Returns {file_path: content_string}
        """
        if not self._enabled:
            return {}

        pr = self.get_pr_details(pr_id)
        if not pr:
            return {}

        commit = pr.get("merge_commit") or pr.get("source_branch", "HEAD")
        changed_files = self.get_changed_files(pr_id)

        # Filter out binary/generated files
        skip_extensions = {
            "png", "jpg", "jpeg", "gif", "svg", "ico", "woff", "woff2",
            "ttf", "eot", "pdf", "zip", "jar", "war", "class", "pyc",
            "pyo", "lock", "min.js", "map",
        }
        source_extensions = {
            "py", "java", "js", "ts", "jsx", "tsx", "cs", "go", "rb",
            "php", "kt", "scala", "rs", "cpp", "c", "h", "swift",
        }

        contents: Dict[str, str] = {}
        for f in changed_files[:max_files]:
            ext = f.get("extension", "")
            if ext in skip_extensions:
                continue
            if source_extensions and ext not in source_extensions:
                continue
            content = self.get_file_content(f["path"], commit)
            if content:
                contents[f["path"]] = content[:max_chars_per_file]

        logger.info(
            f"[Bitbucket] Fetched {len(contents)} file(s) for PR #{pr_id}"
        )
        return contents

    # ── Branch Validation ──────────────────────────────────────────────────

    def validate_branch_naming(
        self, branch_name: str, issue_key: str
    ) -> Dict[str, Any]:
        """
        Check whether a branch follows the expected naming convention.

        Convention: feature/{issue_key}-* or bugfix/{issue_key}-*

        Returns: {valid: bool, pattern_used: str, suggestion: str}
        """
        patterns = [
            rf"^feature/{re.escape(issue_key.lower())}",
            rf"^bugfix/{re.escape(issue_key.lower())}",
            rf"^fix/{re.escape(issue_key.lower())}",
            rf"^hotfix/{re.escape(issue_key.lower())}",
            rf"^{re.escape(issue_key.lower())}",
        ]
        for pat in patterns:
            if re.match(pat, branch_name.lower()):
                return {
                    "valid": True,
                    "pattern_used": pat,
                    "suggestion": "",
                }
        return {
            "valid": False,
            "pattern_used": None,
            "suggestion": (
                f"Expected branch like 'feature/{issue_key.lower()}-description' "
                f"but got '{branch_name}'"
            ),
        }

    # ── Internal HTTP helpers ──────────────────────────────────────────────

    def _get(
        self, url: str, params: Optional[Dict] = None
    ) -> Optional[Dict[str, Any]]:
        """Authenticated GET, returns parsed JSON or None on failure."""
        try:
            resp = requests.get(
                url, auth=self.auth, params=params, timeout=30
            )
            if resp.status_code == 200:
                return resp.json()
            logger.debug(
                f"[Bitbucket] GET {url} → {resp.status_code}: {resp.text[:200]}"
            )
            return None
        except Exception as exc:
            logger.warning(f"[Bitbucket] HTTP error ({url}): {exc}")
            return None

    @property
    def is_enabled(self) -> bool:
        return self._enabled


# ── Singleton ──────────────────────────────────────────────────────────────
_bitbucket_client: Optional[BitbucketClient] = None


def get_bitbucket_client() -> BitbucketClient:
    """Return (or create) the global BitbucketClient singleton."""
    global _bitbucket_client
    if _bitbucket_client is None:
        _bitbucket_client = BitbucketClient()
    return _bitbucket_client
