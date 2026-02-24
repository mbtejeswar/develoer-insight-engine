"""
ReqClarify Agent - Main Agent Logic
Coordinates all components for requirement gap analysis
"""

import asyncio
from typing import Dict, Any, Optional
from fastapi import BackgroundTasks
from config.settings import get_settings
from utils.logger import get_logger
from utils.state import get_state_tracker

logger = get_logger(__name__)


class ReqClarifyAgent:
    """
    Main agent for automated requirement gap analysis
    Triggered by JIRA webhook when ticket reaches "To Do" status
    """

    def __init__(self):
        """Initialize ReqClarify agent"""
        self.state_tracker = get_state_tracker()
        self.settings = get_settings()
        logger.info(f"ReqClarify Agent initialized (trigger: {self.settings.trigger_status})")

    def process_webhook(self, webhook_data: Dict[str, Any], jira_url: Optional[str] = None) -> Dict[str, Any]:
        """
        Process JIRA webhook event

        Args:
            webhook_data: Webhook payload from JIRA
            jira_url: JIRA instance URL (for multi-instance support)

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
            # TODO: Implement actual webhook processing logic
            logger.info(f"Processing webhook for {issue_key}")
            result = {
                "success": True,
                "issue_key": issue_key,
                "new_status": new_status,
                "jira_url": jira_url
            }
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
            result = self.process_webhook(webhook_data, jira_url=jira_url)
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

    def get_status(self) -> Dict[str, Any]:
        """

        Get current system status

        Returns:
            Dictionary with processing statistics
        """
        state = self.state_tracker.get_stats()
        return state

    def quick_review(self, issue_key: str) -> str:
        """
        Perform quick review without posting to JIRA

        Args:
            issue_key: JIRA issue key

        Returns:
            Analysis text
        """
        logger.info(f"Quick review for: {issue_key}")

        try:
            return self.gap_analyzer.quick_analyze(issue_key)
        except Exception as e:
            logger.error(f"Quick review failed: {e}")
            return f"Review failed: {str(e)}"


# Global agent instance (lazy loaded)
_agent: Optional[ReqClarifyAgent] = None


def get_reqclarify_agent() -> ReqClarifyAgent:
    """
    Get or create global ReqClarify agent instance
    This ensures the agent is initialized only once
    """
    global _agent
    if _agent is None:
        _agent = ReqClarifyAgent()
    return _agent
