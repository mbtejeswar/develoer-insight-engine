"""
JIRA REST API Client
Handles all communication with JIRA Cloud REST API
"""

from typing import Optional, Dict, Any, List

from config.settings import get_settings
from utils.logger import get_logger

logger = get_logger(__name__)


class JiraClient:
    """
    JIRA Cloud REST API Client
    Provides methods for common JIRA operations using atlassian-python-api
    """

    def __init__(self):
        """Initialize JIRA client with credentials from settings"""
        settings = get_settings()

        self.base_url = settings.jira_instance
        self.email = settings.jira_email
        self.api_token = settings.jira_api_token
        self.project_key = settings.jira_project_key

        # Import and initialize the Atlassian JIRA client
        try:
            from atlassian import Jira
            self.jira = Jira(
                url=self.base_url,
                username=self.email,
                password=self.api_token,
            )
            logger.info(f"JIRA client initialized for {self.base_url}")
        except ImportError as exc:
            raise ImportError(
                "atlassian-python-api is required: pip install atlassian-python-api"
            ) from exc

    def get_issue(self, issue_key: str) -> Dict[str, Any]:
        """
        Get complete issue details from JIRA

        Args:
            issue_key: JIRA issue key (e.g., "KAN-1")

        Returns:
            Dictionary with issue data

        Raises:
            Exception: If issue not found or API error
        """
        logger.info(f"Fetching issue: {issue_key}")

        try:
            issue = self.jira.issue(issue_key)
            # Convert to dict format to match expected structure
            return {
                "key": issue.get("key", issue_key),
                "fields": {
                    "summary": issue.get("fields", {}).get("summary", ""),
                    "description": issue.get("fields", {}).get("description"),
                    "status": issue.get("fields", {}).get("status", {}),
                    "priority": issue.get("fields", {}).get("priority", {}),
                    "labels": issue.get("fields", {}).get("labels", []),
                    "components": issue.get("fields", {}).get("components", []),
                    "reporter": issue.get("fields", {}).get("reporter", {}),
                    "assignee": issue.get("fields", {}).get("assignee", {}),
                    "issuelinks": issue.get("fields", {}).get("issuelinks", [])
                }
            }
        except Exception as exc:
            logger.error(f"Failed to get issue {issue_key}: {exc}")
            raise

    def add_comment(self, issue_key: str, body: str) -> Dict[str, Any]:
        """
        Add comment to a JIRA issue

        Args:
            issue_key: JIRA issue key
            body: Comment body text

        Returns:
            Dictionary with created comment data

        Raises:
            Exception: If comment creation fails
        """
        logger.info(f"Adding comment to issue {issue_key}")

        try:
            response = self.jira.issue_add_comment(issue_key, body)
            logger.info(f"Successfully added comment to {issue_key}")
            return {"id": response.get("id")}
        except Exception as exc:
            logger.error(f"Failed to add comment to {issue_key}: {exc}")
            raise

    def search_issues(
        self,
        jql: str,
        fields: str = None,
        start_at: int = 0,
        max_results: int = 50
    ) -> Dict[str, Any]:
        """
        Search for issues using JQL

        IMPORTANT: The new /rest/api/3/search/jql API REQUIRES the 'fields' parameter!

        Args:
            jql: JQL query string
            fields: Comma-separated list of fields to return
            start_at: Starting index
            max_results: Maximum results to return

        Returns:
            Dictionary with search results
        """
        logger.debug(f"Searching with JQL: {jql}")

        try:
            import requests

            # Default fields if not specified
            if not fields:
                fields = "summary,description,status,priority,labels,components,reporter,assignee,issuetype,created,issuelinks"

            # Build request body for the new JQL search API
            # NOTE: The API has specific requirements - we'll use minimal params
            body = {
                "jql": jql,
                "maxResults": max_results,
                "fields": [f.strip() for f in fields.split(",")]
            }

            # Only add startAt if it's non-zero (API might not accept 0)
            if start_at > 0:
                body["startAt"] = start_at

            # Make POST request directly using requests (bypass atlassian library)
            url = f"{self.base_url}/rest/api/3/search/jql"
            headers = {
                "Accept": "application/json",
                "Content-Type": "application/json"
            }
            response = requests.post(
                url,
                json=body,
                headers=headers,
                auth=(self.email, self.api_token),
                timeout=30
            )

            # Raise for bad status codes
            if response.status_code >= 400:
                error_msg = f"JIRA API error: {response.status_code} - {response.text[:200]}"
                logger.error(error_msg)
                raise Exception(error_msg)

            result = response.json()

            # Return in expected format
            return {
                "issues": result.get("issues", []),
                "total": result.get("total", 0),
                "startAt": start_at,
                "maxResults": max_results
            }
        except Exception as exc:
            logger.error(f"Search failed: {exc}")
            raise Exception(f"JQL search failed: {exc}") from exc

    def test_connection(self) -> bool:
        """
        Test connection to JIRA

        Returns:
            True if connection successful, False otherwise
        """
        logger.info("Testing JIRA connection")
        try:
            # Try to get project info as a simple connection test
            self.jira.project(self.project_key)
            logger.info("JIRA connection test successful")
            return True
        except Exception as exc:
            logger.error(f"JIRA connection test failed: {exc}")
            return False


# Global JIRA client instance (lazy loaded)
_jira_client: Optional[JiraClient] = None


def get_jira_client() -> JiraClient:
    """
    Get or create global JIRA client instance
    """
    global _jira_client
    if _jira_client is None:
        _jira_client = JiraClient()
    return _jira_client
