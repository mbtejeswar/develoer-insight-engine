"""
Jira Data Collector
Multi-source Jira data collection for BRD generation
"""

from typing import Dict, Any, List, Optional
import re

from jira_integration.client import get_jira_client
from utils.logger import get_logger


logger = get_logger(__name__)


class JiraDataCollector:
    """
    Multi-source Jira data collection.

    Collects:
    1. Ticket fields (summary, description, AC, priority, labels, components)
    2. Comments thread (chronological, with author metadata)
    3. Linked issues (blocks, is_blocked_by, relates_to)
    4. Epic context (Phase 4)
    5. Sprint context (Phase 4)

    Note: Attachment parsing is deferred to Phase 4
    """

    def __init__(self):
        self.jira_client = get_jira_client()
        logger.info("JiraDataCollector initialized")

    def collect(self, issue_key: str) -> Dict[str, Any]:
        """
        Collect all Jira data for a ticket.

        Args:
            issue_key: Jira ticket key

        Returns:
            Dict with all collected data
        """
        logger.info(f"[Collector] Collecting data for {issue_key}")

        # Fetch base issue
        issue = self.jira_client.get_issue(issue_key)
        fields = issue.get("fields", {})

        # Extract acceptance criteria from description
        acceptance_criteria = self._extract_acceptance_criteria(
            fields.get("description", "")
        )

        # Collect comments
        comments = self._collect_comments(issue_key)

        # Collect linked issues
        linked_issues = self._collect_linked_issues(fields)

        collected_data = {
            "issue_key": issue_key,
            "summary": fields.get("summary", ""),
            "description": fields.get("description"),
            "acceptance_criteria": acceptance_criteria,
            "priority": (fields.get("priority") or {}).get("name", ""),
            "labels": fields.get("labels", []),
            "components": [
                c.get("name", "")
                for c in fields.get("components", [])
                if isinstance(c, dict)
            ],
            "issuetype": (fields.get("issuetype") or {}).get("name", ""),
            "reporter": fields.get("reporter", {}),
            "assignee": fields.get("assignee", {}),
            "comments": comments,
            "linked_issues": linked_issues,
        }

        logger.info(
            f"[Collector] Collected data for {issue_key}: "
            f"{len(acceptance_criteria)} ACs, {len(comments)} comments, "
            f"{sum(len(v) for v in linked_issues.values())} linked issues"
        )

        return collected_data

    def _extract_acceptance_criteria(self, description: Optional[str]) -> List[str]:
        """
        Extract acceptance criteria from description.

        Multiple patterns supported:
        1. "Acceptance Criteria:" section with bullet points
        2. AC- prefixed lines
        3. Bullet points in description (fallback)
        """
        if not description:
            return []

        # Pattern 1: "Acceptance Criteria:" section
        ac_match = re.search(
            r'Acceptance\s+Criteria\s*:\s*\n+(.*?)(?:\n\n|\Z)',
            description,
            re.IGNORECASE | re.DOTALL
        )
        if ac_match:
            ac_text = ac_match.group(1).strip()
            # Split by bullet points or numbered lists
            items = re.findall(
                r'^[\s\*•\-]?\s*(\d+[\.\)]\s+|[\-\*]\s+)?(.+)$',
                ac_text,
                re.MULTILINE
            )
            extracted = [item[1].strip() for item in items if item[1].strip()]
            if extracted:
                logger.info(f"[Collector] Extracted {len(extracted)} ACs from section pattern")
                return extracted

        # Pattern 2: AC- prefixed lines
        ac_lines = re.findall(
            r'^AC[\s\-:]+(.+)$',
            description,
            re.MULTILINE | re.IGNORECASE
        )
        if ac_lines:
            logger.info(f"[Collector] Extracted {len(ac_lines)} ACs from AC- pattern")
            return [line.strip() for line in ac_lines]

        # Pattern 3: Bullet points in description (fallback)
        bullets = re.findall(r'^[\s\*•\-]\s*(.+)$', description, re.MULTILINE)
        if bullets:
            logger.info(f"[Collector] Extracted {len(bullets[:5])} ACs from bullet pattern")
            return bullets[:5]

        logger.info("[Collector] No acceptance criteria found")
        return []

    def _collect_comments(self, issue_key: str) -> List[Dict[str, Any]]:
        """Collect comments thread chronologically"""
        try:
            import requests

            url = f"{self.jira_client.base_url}/rest/api/3/issue/{issue_key}/comment"
            headers = {"Accept": "application/json"}

            response = requests.get(
                url,
                headers=headers,
                auth=(self.jira_client.email, self.jira_client.api_token),
                timeout=30,
            )

            if response.status_code == 200:
                comments_data = response.json()
                comments = comments_data.get("comments", [])

                extracted = [
                    {
                        "id": c.get("id"),
                        "author": c.get("author", {}).get("displayName", ""),
                        "body": c.get("body", ""),
                        "created": c.get("created"),
                        "updated": c.get("updated"),
                    }
                    for c in comments
                ]

                logger.info(f"[Collector] Collected {len(extracted)} comments")
                return extracted

            else:
                logger.warning(
                    f"[Collector] Comments API returned {response.status_code}"
                )

        except Exception as exc:
            logger.warning(f"[Collector] Failed to collect comments: {exc}")

        return []

    def _collect_linked_issues(
        self,
        fields: Dict[str, Any],
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Collect linked issues by type.

        Returns:
            Dict with link types as keys and lists of issues as values
        """
        issuelinks = fields.get("issuelinks", [])

        linked = {
            "blocks": [],
            "is_blocked_by": [],
            "relates_to": [],
            "depends_on": [],
            "is_required_by": [],
        }

        for link in issuelinks:
            link_type = link.get("type", {}).get("name", "").lower().replace(" ", "_")

            # Normalize link type
            if "block" in link_type:
                normalized = "blocks" if "outward" in str(link) else "is_blocked_by"
            elif "relate" in link_type:
                normalized = "relates_to"
            elif "depend" in link_type:
                normalized = "depends_on" if "outward" in str(link) else "is_required_by"
            else:
                normalized = "relates_to"

            # Extract linked issue details
            if "outwardIssue" in link:
                linked_issue = {
                    "key": link["outwardIssue"].get("key"),
                    "summary": link["outwardIssue"]
                    .get("fields", {})
                    .get("summary", ""),
                }
                if normalized in linked:
                    linked[normalized].append(linked_issue)
            elif "inwardIssue" in link:
                linked_issue = {
                    "key": link["inwardIssue"].get("key"),
                    "summary": link["inwardIssue"]
                    .get("fields", {})
                    .get("summary", ""),
                }
                # Map to inverse type
                inverse_map = {
                    "blocks": "is_blocked_by",
                    "is_blocked_by": "blocks",
                    "depends_on": "is_required_by",
                    "is_required_by": "depends_on",
                }
                inverse = inverse_map.get(normalized, normalized)
                if inverse in linked:
                    linked[inverse].append(linked_issue)

        total_linked = sum(len(v) for v in linked.values())
        logger.info(f"[Collector] Collected {total_linked} linked issues")

        return linked
