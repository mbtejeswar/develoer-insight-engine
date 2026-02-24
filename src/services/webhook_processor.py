"""
Webhook Processor Service
Handles incoming webhook events and coordinates agent processing
"""

import asyncio
from typing import Dict, Any, Optional
from fastapi import BackgroundTasks
from agent.reqclarify import get_reqclarify_agent
from config.settings import get_settings
from utils.logger import get_logger
from utils.state import get_state_tracker

logger = get_logger(__name__)


class WebhookProcessor:
    """
    Service for processing JIRA webhook events and coordinates agent processing
    Validates, filters, and triggers agent processing
    """

    def __init__(self):
        """Initialize webhook processor"""
        self.agent = get_reqclarify_agent()
        self.state_tracker = get_state_tracker()
        self.settings = get_settings()
        logger.info(f"Multi-JIRA support enabled: {len(get_settings().jira_configs or [])} instances")

    def _extract_jira_url(self, webhook_data: Dict[str, Any]) -> str:
        """Extract JIRA instance URL from webhook data"""
        issue = webhook_data.get("issue", {})
        if not issue:
            return None

        # Get instance URL from issue.self field (for multi-instance support)
        instance_url = issue.get("self", "")

        return instance_url

    def process_webhook_event(
        self,
        webhook_data: Dict[str, Any],
        background_tasks: BackgroundTasks
    ) -> Dict[str, Any]:
        """
        Process incoming webhook event asynchronously

        Args:
            webhook_data: Webhook payload from JIRA
            background_tasks: FastAPI BackgroundTasks for async processing

        Returns:
            Processing result dictionary
        """
        logger.info("Received JIRA webhook event")
        logger.info(f"Webhook event type: {webhook_data.get('webhookEvent')}")

        # Extract basic info
        issue_key = webhook_data.get("issue", {}).get("key", "UNKNOWN")
        new_status = webhook_data.get("transition", {}).get("to", {}).get("name", "Unknown")

        logger.info(f"Webhook: {issue_key} → {new_status}")

        # Extract JIRA instance URL to identify source
        jira_url = self._extract_jira_url(webhook_data)
        logger.info(f"JIRA instance: {jira_url}")

        # Validate and process
        try:
            result = self.agent.process_webhook(webhook_data, jira_url=jira_url)
            logger.info(f"Processing completed for {issue_key}")
            return result
        except Exception as e:
            logger.error(f"Webhook processing failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "issue_key": issue_key,
                "new_status": new_status
            }

    async def _process_event_async(self, webhook_data: Dict[str, Any]) -> None:
        """
        Async processing of webhook event

        Args:
            webhook_data: Webhook payload from JIRA
        """
        try:
            # Process webhook with agent
            result = await self.agent.process_webhook(webhook_data)

            # Add background task for processing
            background_tasks.add_task(
                self._process_event_async,
                webhook_data
            )

            logger.info(f"Processing completed for {webhook_data.get('issue', {}).get('key')}")

            # Update state
            if result.get("success"):
                logger.info("✅ Analysis completed successfully")
            else:
                error_msg = result.get("error", "Unknown error")
                logger.warning(f"⚠️ Processing completed with errors: {error_msg}")

        except Exception as e:
            logger.error(f"Async processing failed: {e}", exc_info=True)


# Global processor instance (lazy loaded)
_processor: Optional[WebhookProcessor] = None


def get_webhook_processor() -> WebhookProcessor:
    """
    Get or create global WebhookProcessor instance
    This ensures the processor is initialized only once
    """
    global _processor
    if _processor is None:
        _processor = WebhookProcessor()
    return _processor