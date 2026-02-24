"""
JIRA REST API Client
Handles all communication with JIRA Cloud REST API
"""

import requests
from typing import Optional, Dict, Any, List
from requests.auth import HTTPBasicAuth

from config.settings import get_settings
from utils.logger import get_logger


logger = get_logger(__name__)


class JiraClient:
    """
    JIRA Cloud REST API Client
    Provides methods for common JIRA operations
    """

    def __init__(self):
        """Initialize JIRA client with credentials from settings"""
        settings = get_settings()

        self.base_url = settings.jira_instance
        self.email = settings.jira_email
        self.api_token = settings.jira_api_token
        self.project_key = settings.jira_project_key

        # Create authentication object
        self.auth = HTTPBasicAuth(self.email, self.api_token)

        logger.info(f"JIRA client initialized for {self.base_url}")

    def _make_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        json_data: Optional[Dict[str, Any]] = None,
        retry: bool = True
    ) -> requests.Response:
        """
        Make HTTP request to JIRA API with error handling

        Args:
            method: HTTP method (GET, POST, PUT, DELETE)
            endpoint: API endpoint path
            params: URL query parameters
            data: Form data for POST/PUT
            json_data: JSON body for POST/PUT
            retry: Whether to retry on transient failures

        Returns:
            requests.Response object

        Raises:
            requests.HTTPError: On HTTP errors
        """
        url = f"{self.base_url}/rest/api/3{endpoint}"

        logger.debug(f"{method} {endpoint}: {url}")

        try:
            response = requests.request(
                method=method,
                url=url,
                auth=self.auth,
                params=params,
                data=data,
                json=json_data,
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json"
                },
                timeout=30
                )

            # Check for HTTP errors
            if response.status_code >= 400:
                error_msg = f"JIRA API error: {response.status_code}"
                logger.error(error_msg)
                raise requests.HTTPError(error_msg)

            # Retry logic for transient failures
            if retry and response.status_code in [429, 50, 502, 503]:
                logger.warning("Request timeout/connection error, retrying...")
                return self._make_request(method, endpoint, params, data, json_data=None, retry=False)

            return response

        except requests.RequestException as e:
            logger.error(f"Request failed: {e}")
            raise

    def get_issue(self, issue_key: str) -> Dict[str, Any]:
        """
        Get complete issue details from JIRA

        Args:
            issue_key: JIRA issue key (e.g., "KAN-1")

        Returns:
            Dictionary with issue data

        Raises:
            requests.HTTPError: If issue not found or API error
        """
        logger.info(f"Fetching issue: {issue_key}")
        response = self._make_request("GET", f"/issue/{issue_key}")
        return response.json() if hasattr(response, 'json') else response

    def add_comment(self, issue_key: str, body: str) -> Dict[str, Any]:
        """
        Add comment to a JIRA issue

        Args:
            issue_key: JIRA issue key
            body: Comment body text (supports Markdown/Atlassian Wiki)

        Returns:
            Dictionary with created comment data

        Raises:
            requests.HTTPError: If comment creation fails
        """
        logger.info(f"Adding comment to issue {issue_key}")

        # Use Atlassian Document Format (ADF) for better compatibility
        comment_data = {
            "body": {
                "version": 1,
                "type": "doc",
                "content": [
                    {
                        "type": "paragraph",
                        "content": [
                            {
                                "type": "text",
                                "text": body
                            }
                        ]
                    }
                ]
            }
        }

        try:
            response = self._make_request(
                "POST",
                f"/issue/{issue_key}/comment",
                json_data=comment_data
            )

            result = response.json()
            logger.info(f"Successfully added comment to {issue_key}")
            return result

        except requests.HTTPError as e:
            logger.error(f"Failed to add comment to {issue_key}: {e}")
            raise

    def search_users(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for users in JIRA

        Args:
            query: Search query (name or email)

        Returns:
            List of user dictionaries

        Raises:
            requests.HTTPError: If search fails
        """
        logger.info(f"Searching for users: {query}")
        try:
            response = self._make_request(
                "GET",
                "/users/search",
                params={"query": query}
            )
            users = response.json()
            logger.info(f"Found {len(users)} users matching '{query}'")
            return users
        except requests.HTTPError as e:
            logger.error(f"Failed to search users: {e}")
            raise

    def get_user(self, account_id: str) -> Dict[str, Any]:
        """
        Get user by account ID

        Args:
            account_id: JIRA user account ID

        Returns:
            Dictionary with user data

        Raises:
            requests.HTTPError: If user not found
        """
        logger.info(f"Fetching user: {account_id}")
        return self._make_request("GET", f"/user?accountId={account_id}")

    def test_connection(self) -> bool:
        """
        Test connection to JIRA

        Returns:
            True if connection successful, False otherwise
        """
        logger.info("Testing JIRA connection")
        try:
            response = self._make_request("GET", "/myself")
            if response.status_code == 200:
                logger.info("JIRA connection test successful")
                return True
            else:
                logger.warning(f"JIRA connection test failed: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"JIRA connection test failed: {e}")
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
