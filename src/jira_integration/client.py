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
        max_results: int = 50,
        next_page_token: str = None
    ) -> Dict[str, Any]:
        """
        Search for issues using JQL

        IMPORTANT: The new /rest/api/3/search/jql API uses nextPageToken for pagination!

        Args:
            jql: JQL query string
            fields: Comma-separated list of fields to return
            start_at: DEPRECATED - Starting index (kept for backward compatibility)
            max_results: Maximum results to return per page
            next_page_token: Token from previous page's nextPageToken for pagination

        Returns:
            Dictionary with search results including:
            - issues: list of issues
            - nextPageToken: token for next page (None if isLast=True)
            - isLast: whether this is the last page
        """
        logger.debug(f"Searching with JQL: {jql}")

        try:
            import requests

            # Default fields if not specified
            if not fields:
                fields = "summary,description,status,priority,labels,components,reporter,assignee,issuetype,created,issuelinks"

            # Build request body for the new JQL search API
            body = {
                "jql": jql,
                "maxResults": max_results,
                "fields": [f.strip() for f in fields.split(",")]
            }

            # Use nextPageToken for pagination if provided (new API format)
            if next_page_token:
                body["nextPageToken"] = next_page_token
            # Otherwise fall back to startAt for backward compatibility (if > 0)
            elif start_at > 0:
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

            # Return in expected format - include new pagination fields
            return {
                "issues": result.get("issues", []),
                "total": result.get("total", 0),  # Deprecated field, kept for backward compatibility
                "startAt": start_at,
                "maxResults": max_results,
                "nextPageToken": result.get("nextPageToken"),  # New pagination
                "isLast": result.get("isLast", False)  # New pagination
            }
        except Exception as exc:
            logger.error(f"Search failed: {exc}")
            raise Exception(f"JQL search failed: {exc}") from exc

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """
        Get JIRA user account ID by email address.

        Args:
            email: User email address

        Returns:
            Dictionary with user data including accountId, or None if not found

        Raises:
            Exception: If user lookup fails
        """
        logger.info(f"Looking up user by email: {email}")

        try:
            import requests

            # Use JIRA REST API to find user by email
            url = f"{self.base_url}/rest/api/3/user/search"
            headers = {
                "Accept": "application/json"
            }
            params = {
                "query": email
            }

            response = requests.get(
                url,
                params=params,
                headers=headers,
                auth=(self.email, self.api_token),
                timeout=30
            )

            if response.status_code == 200:
                users = response.json()
                if users and len(users) > 0:
                    # Find exact match by email
                    for user in users:
                        if user.get("emailAddress", "").lower() == email.lower():
                            logger.info(f"Found user: {user.get('displayName')} ({user.get('accountId')})")
                            return user
                    # If no exact match, return first result
                    user = users[0]
                    logger.info(f"Found user (partial match): {user.get('displayName')} ({user.get('accountId')})")
                    return user
                else:
                    logger.warning(f"No user found with email: {email}")
                    return None
            else:
                logger.error(f"Failed to lookup user: {response.status_code} - {response.text[:200]}")
                return None

        except Exception as exc:
            logger.error(f"Failed to lookup user {email}: {exc}")
            raise

    def assign_ticket(self, issue_key: str, assignee_email: str) -> Dict[str, Any]:
        """
        Assign a JIRA ticket to a user.

        Args:
            issue_key: JIRA issue key (e.g., "KAN-1")
            assignee_email: Email address of the user to assign to

        Returns:
            Dictionary with assignment result

        Raises:
            Exception: If assignment fails
        """
        logger.info(f"Assigning ticket {issue_key} to {assignee_email}")

        try:
            # Get user account ID from email
            user = self.get_user_by_email(assignee_email)
            if user is None:
                raise Exception(f"User not found with email: {assignee_email}")

            account_id = user.get("accountId")

            # Use JIRA REST API to assign ticket
            import requests

            url = f"{self.base_url}/rest/api/3/issue/{issue_key}/assignee"
            headers = {
                "Accept": "application/json",
                "Content-Type": "application/json"
            }
            payload = {
                "accountId": account_id
            }

            response = requests.put(
                url,
                json=payload,
                headers=headers,
                auth=(self.email, self.api_token),
                timeout=30
            )

            if response.status_code == 204:  # No content = success
                logger.info(f"Successfully assigned {issue_key} to {assignee_email}")
                return {
                    "success": True,
                    "issue_key": issue_key,
                    "assignee": assignee_email,
                    "account_id": account_id
                }
            else:
                error_msg = f"Assignment failed: {response.status_code} - {response.text[:200]}"
                logger.error(error_msg)
                raise Exception(error_msg)

        except Exception as exc:
            logger.error(f"Failed to assign {issue_key} to {assignee_email}: {exc}")
            raise

    def get_available_transitions(self, issue_key: str) -> List[Dict[str, Any]]:
        """
        Get available workflow transitions for a ticket.

        Args:
            issue_key: JIRA issue key

        Returns:
            List of available transition dictionaries

        Raises:
            Exception: If transition lookup fails
        """
        logger.info(f"Getting available transitions for {issue_key}")

        try:
            transitions = self.jira.get_transitions(issue_key)
            logger.info(f"Found {len(transitions)} available transitions for {issue_key}")
            return transitions
        except Exception as exc:
            logger.error(f"Failed to get transitions for {issue_key}: {exc}")
            raise

    def transition_ticket(self, issue_key: str, transition_name: str) -> Dict[str, Any]:
        """
        Transition a ticket to a new status.

        Args:
            issue_key: JIRA issue key
            transition_name: Name of the transition (e.g., "In Progress", "To Do")

        Returns:
            Dictionary with transition result

        Raises:
            Exception: If transition fails
        """
        logger.info(f"Transitioning ticket {issue_key} to '{transition_name}'")

        try:
            import requests

            # First, find the transition ID
            transitions = self.get_available_transitions(issue_key)

            transition_id = None
            for transition in transitions:
                if transition.get("name", "").lower() == transition_name.lower():
                    transition_id = transition.get("id")
                    break

            if transition_id is None:
                available = [t.get("name") for t in transitions]
                raise Exception(
                    f"Transition '{transition_name}' not found. "
                    f"Available transitions: {', '.join(available)}"
                )

            # Execute the transition
            url = f"{self.base_url}/rest/api/3/issue/{issue_key}/transitions"
            headers = {
                "Accept": "application/json",
                "Content-Type": "application/json"
            }
            payload = {
                "transition": {
                    "id": transition_id
                }
            }

            response = requests.post(
                url,
                json=payload,
                headers=headers,
                auth=(self.email, self.api_token),
                timeout=30
            )

            if response.status_code == 204:  # No content = success
                logger.info(f"Successfully transitioned {issue_key} to '{transition_name}'")
                return {
                    "success": True,
                    "issue_key": issue_key,
                    "transition": transition_name
                }
            else:
                error_msg = f"Transition failed: {response.status_code} - {response.text[:200]}"
                logger.error(error_msg)
                raise Exception(error_msg)

        except Exception as exc:
            logger.error(f"Failed to transition {issue_key} to '{transition_name}': {exc}")
            raise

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


    def update_labels(self, issue_key: str, labels: List[str]) -> bool:
        """Update labels on a JIRA issue via REST API."""
        import requests
        try:
            url = f"{self.base_url}/rest/api/3/issue/{issue_key}"
            resp = requests.put(
                url,
                json={"fields": {"labels": labels}},
                headers={"Accept": "application/json", "Content-Type": "application/json"},
                auth=(self.email, self.api_token),
                timeout=30,
            )
            if resp.status_code in (200, 204):
                logger.info(f"Labels updated for {issue_key}: {labels}")
                return True
            logger.warning(f"Label update returned {resp.status_code} for {issue_key}: {resp.text[:200]}")
            return False
        except Exception as exc:
            logger.warning(f"Label update failed for {issue_key}: {exc}")
            return False

    def get_labels(self, issue_key: str) -> List[str]:
        """Return current labels for a JIRA issue."""
        try:
            data = self.get_issue(issue_key)
            return data.get("fields", {}).get("labels", [])
        except Exception:
            return []

    def create_issue(self, fields: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new JIRA issue and return its key and id."""
        import requests
        try:
            url = f"{self.base_url}/rest/api/3/issue"
            resp = requests.post(
                url,
                json={"fields": fields},
                headers={"Accept": "application/json", "Content-Type": "application/json"},
                auth=(self.email, self.api_token),
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()
            logger.info(f"Created issue {data.get('key')}")
            # Return object with .key attribute for compatibility
            return _IssueRef(data.get("key"), data.get("id"))
        except Exception as exc:
            logger.error(f"create_issue failed: {exc}")
            raise


class _IssueRef:
    """Minimal issue reference returned by create_issue."""
    def __init__(self, key: str, id: str):
        self.key = key
        self.id = id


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
