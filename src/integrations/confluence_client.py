"""
Confluence REST API v2 Client
Handles communication with Confluence for template fetching and page publishing
"""

import requests
from typing import Dict, Any, Optional, List
from utils.logger import get_logger


logger = get_logger(__name__)


class ConfluenceClient:
    """
    Confluence REST API v2 client.

    Provides methods for:
    - Fetching pages by ID
    - Creating new pages
    - Updating existing pages
    - Getting page content in storage format
    """

    def __init__(
        self,
        instance: str,
        email: str,
        api_token: str,
    ):
        """
        Initialize Confluence client.

        Args:
            instance: Confluence instance URL (e.g., https://domain.atlassian.net/wiki)
            email: Confluence account email
            api_token: Confluence API token
        """
        self.instance = instance.rstrip("/")
        self.email = email
        self.api_token = api_token
        self.base_url = f"{self.instance}/rest/api/v2"

        logger.info(f"ConfluenceClient initialized for {self.instance}")

    def _get_auth(self) -> tuple:
        """Get authentication tuple for requests"""
        return (self.email, self.api_token)

    def get_page(self, page_id: str) -> Dict[str, Any]:
        """
        Get a Confluence page by ID using API v1.

        Args:
            page_id: Confluence page ID

        Returns:
            Page data including title, content, version, etc.
        """
        url = f"{self.instance}/rest/api/content/{page_id}?expand=body.storage,version"

        try:
            response = requests.get(
                url,
                auth=self._get_auth(),
                headers={"Accept": "application/json"},
                timeout=30,
            )

            if response.status_code == 200:
                page_data = response.json()
                logger.info(f"Successfully fetched page {page_id}")
                return page_data
            elif response.status_code == 404:
                logger.warning(f"Page {page_id} not found")
                raise FileNotFoundError(f"Confluence page {page_id} not found")
            else:
                error_msg = f"Failed to fetch page {page_id}: {response.status_code}"
                logger.error(f"{error_msg} - {response.text}")
                raise Exception(error_msg)

        except requests.exceptions.RequestException as exc:
            logger.error(f"Request failed for page {page_id}: {exc}")
            raise

    def create_page(
        self,
        space_key: str,
        title: str,
        content: str,
        parent_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Create a new Confluence page using API v1.

        Args:
            space_key: Confluence space key
            title: Page title
            content: Page content (storage format)
            parent_id: Optional parent page ID for hierarchy

        Returns:
            Created page data
        """
        # Use API v1 for page creation (more widely supported)
        url = f"{self.instance}/rest/api/content"

        payload = {
            "type": "page",
            "title": title,
            "space": {"key": space_key},
            "body": {
                "storage": {
                    "value": content,
                    "representation": "storage",
                }
            },
        }

        if parent_id:
            payload["ancestors"] = [{"id": parent_id}]

        try:
            response = requests.post(
                url,
                json=payload,
                auth=self._get_auth(),
                headers={"Accept": "application/json", "Content-Type": "application/json"},
                timeout=60,
            )

            if response.status_code == 200:
                page_data = response.json()
                page_id = page_data.get("id")
                logger.info(f"Successfully created page '{title}' (ID: {page_id})")
                return page_data
            else:
                error_msg = f"Failed to create page '{title}': {response.status_code}"
                logger.error(f"{error_msg} - {response.text}")
                raise Exception(error_msg)

        except requests.exceptions.RequestException as exc:
            logger.error(f"Request failed to create page '{title}': {exc}")
            raise

    def update_page(
        self,
        page_id: str,
        title: Optional[str] = None,
        content: Optional[str] = None,
        version: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Update an existing Confluence page.

        Args:
            page_id: Confluence page ID
            title: Optional new title
            content: Optional new content (storage format)
            version: Current version number (for optimistic locking)

        Returns:
            Updated page data
        """
        # First, get current page data if version not provided
        if version is None:
            current_page = self.get_page(page_id)
            version = current_page.get("version", {}).get("number")

        url = f"{self.base_url}/pages/{page_id}"

        payload = {
            "id": page_id,
            "status": "current",
            "version": {"number": version + 1},
        }

        if title is not None:
            payload["title"] = title

        if content is not None:
            payload["body"] = {
                "storage": {
                    "value": content,
                    "representation": "storage",
                }
            }

        try:
            response = requests.put(
                url,
                json=payload,
                auth=self._get_auth(),
                headers={"Accept": "application/json"},
                timeout=30,
            )

            if response.status_code == 200:
                page_data = response.json()
                logger.info(f"Successfully updated page {page_id} to version {version + 1}")
                return page_data
            else:
                error_msg = f"Failed to update page {page_id}: {response.status_code}"
                logger.error(f"{error_msg} - {response.text}")
                raise Exception(error_msg)

        except requests.exceptions.RequestException as exc:
            logger.error(f"Request failed to update page {page_id}: {exc}")
            raise

    def get_space_id(self, space_key: str) -> str:
        """
        Get Confluence space ID from space key using API v1.

        Args:
            space_key: Confluence space key

        Returns:
            Space ID
        """
        url = f"{self.instance}/rest/api/space/{space_key}"

        try:
            response = requests.get(
                url,
                auth=self._get_auth(),
                headers={"Accept": "application/json"},
                timeout=30,
            )

            if response.status_code == 200:
                space_data = response.json()
                space_id = space_data.get("id")
                logger.info(f"Found space ID for '{space_key}': {space_id}")
                return space_id
            else:
                error_msg = f"Failed to get space '{space_key}': {response.status_code}"
                logger.error(f"{error_msg} - {response.text}")
                raise Exception(error_msg)

        except requests.exceptions.RequestException as exc:
            logger.error(f"Request failed to get space '{space_key}': {exc}")
            raise

    def check_connection(self) -> bool:
        """
        Check if Confluence connection is working.

        Returns:
            True if connection successful
        """
        try:
            # Try to get current user info
            url = f"{self.base_url}/user/current"
            response = requests.get(
                url,
                auth=self._get_auth(),
                headers={"Accept": "application/json"},
                timeout=10,
            )

            if response.status_code == 200:
                user_data = response.json()
                username = user_data.get("displayName", "Unknown")
                logger.info(f"Confluence connection successful. User: {username}")
                return True
            else:
                logger.warning(f"Confluence connection failed: {response.status_code}")
                return False

        except Exception as exc:
            logger.error(f"Confluence connection check failed: {exc}")
            return False


# Singleton
_confluence_clients: Dict[str, ConfluenceClient] = {}


def get_confluence_client() -> Optional[ConfluenceClient]:
    """
    Get or create Confluence client singleton from settings.

    Returns:
        ConfluenceClient instance if configured, None otherwise
    """
    from config.settings import get_settings

    global _confluence_clients

    settings = get_settings()

    # Check if Confluence is configured
    if not settings.confluence_instance or not settings.confluence_email:
        logger.info("Confluence not configured - using built-in template")
        return None

    # Create a cache key
    cache_key = f"{settings.confluence_instance}_{settings.confluence_email}"

    if cache_key not in _confluence_clients:
        _confluence_clients[cache_key] = ConfluenceClient(
            instance=settings.confluence_instance,
            email=settings.confluence_email,
            api_token=settings.confluence_api_token,
        )

    return _confluence_clients[cache_key]
