"""
Gap Analyzer Service
Orchestrates the requirement gap analysis process
"""

from typing import Dict, Any, Optional
from datetime import datetime

from jira_integration.client import get_jira_client
from jira_integration.models import JiraIssue
from agent.llm import get_llm
from agent.prompts import Prompts
from utils.logger import get_logger
from utils.state import get_state_tracker


logger = get_logger(__name__)


class GapAnalyzer:
    """
    Service for analyzing JIRA tickets for requirement gaps
    Coordinates JIRA API, LLM, and prompt templates
    """

    def __init__(self):
        """Initialize gap analyzer with dependencies"""
        self.jira_client = get_jira_client()
        self.llm = get_llm()
        self.state_tracker = get_state_tracker()

        logger.info("GapAnalyzer initialized")

    def analyze_ticket(self, issue_key: str, jira_url: Optional[str] = None) -> Dict[str, Any]:
        """
        Analyze a JIRA ticket for requirement gaps

        Args:
            issue_key: JIRA issue key (e.g., "KAN-1")

        Returns:
            Dictionary with analysis results:
            {
                "issue_key": str,
                "success": bool,
                "analysis": str,
                "timestamp": str,
                "jira_comment_id": Optional[str],
                "error": Optional[str]
            }
        """
        logger.info(f"Starting gap analysis for ticket: {issue_key}")

        result = {
            "issue_key": issue_key,
            "success": False,
            "analysis": None,
            "timestamp": datetime.now().isoformat(),
            "jira_comment_id": None,
            "error": None
        }

        try:
            # Step 1: Check if already processed
            if self.state_tracker.is_processed(issue_key):
                logger.warning(f"Ticket {issue_key} already processed, skipping")
                result["error"] = "Ticket already processed"
                return result

            # Step 2: Fetch issue from JIRA
            logger.info(f"Fetching issue details from JIRA")
            issue_data = self.jira_client.get_issue(issue_key)

            # Step 3: Prepare prompt with ticket data
            logger.info(f"Formatting analysis prompt")
            prompt = self._prepare_analysis_prompt(issue_data)

            # Step 4: Invoke LLM for analysis
            logger.info(f"Invoking LLM for gap analysis")
            analysis = self.llm.invoke(
                prompt=prompt,
                system_prompt=Prompts.SYSTEM_PROMPT,
                max_tokens=3000,
                temperature=0.7
            )

            # Step 5: Format output for JIRA
            logger.info(f"Formatting analysis for JIRA comment")
            formatted_comment = Prompts.format_output(
                issue_key=issue_key,
                analysis_text=analysis,
                timestamp=result["timestamp"]
            )

            # Step 6: Post comment to JIRA
            logger.info(f"Posting comment to JIRA")
            comment_response = self.jira_client.add_comment(
                issue_key=issue_key,
                body=formatted_comment
            )

            # Extract comment ID from response
            comment_data = comment_response.json() if hasattr(comment_response, 'json') else comment_response
            result["jira_comment_id"] = comment_data.get("id") if isinstance(comment_data, dict) else None
            result["analysis"] = formatted_comment
            result["success"] = True

            # Step 7: Mark as processed
            logger.info(f"Marking ticket as completed")
            self.state_tracker.mark_completed(
                issue_key=issue_key,
                metadata={
                    "jira_comment_id": result["jira_comment_id"],
                    "analysis_length": len(formatted_comment)
                }
            )

            logger.info(f"Gap analysis completed successfully for {issue_key}")

        except Exception as e:
            error_msg = f"Analysis failed: {str(e)}"
            logger.error(error_msg)
            result["error"] = error_msg

            # Mark as failed
            try:
                self.state_tracker.mark_failed(
                    issue_key=issue_key,
                    error=str(e)
                )
            except:
                pass

        return result

    def _prepare_analysis_prompt(self, issue_data: Dict[str, Any]) -> str:
        """
        Prepare analysis prompt from JIRA issue data

        Args:
            issue_data: Raw issue data from JIRA API

        Returns:
            Formatted prompt string
        """
        # Extract relevant fields
        fields = issue_data.get("fields", {})
        key = issue_data.get("key", "UNKNOWN")

        # Get status
        status_obj = fields.get("status", {})
        status_name = status_obj.get("name", "Unknown") if isinstance(status_obj, dict) else str(status_obj)

        # Get priority
        priority_obj = fields.get("priority")
        priority_name = priority_obj.get("name", "None") if priority_obj and isinstance(priority_obj, dict) else "None"

        # Get labels
        labels = fields.get("labels", [])

        # Get components
        components_list = fields.get("components", [])
        components = [c.get("name", "") for c in components_list if isinstance(c, dict)]

        # Get reporter
        reporter_obj = fields.get("reporter")
        reporter_name = reporter_obj.get("displayName") if reporter_obj and isinstance(reporter_obj, dict) else "Unassigned"

        # Get assignee
        assignee_obj = fields.get("assignee")
        assignee_name = assignee_obj.get("displayName") if assignee_obj and isinstance(assignee_obj, dict) else "Unassigned"

        return Prompts.format_gap_analysis(
            issue_key=key,
            summary=fields.get("summary", ""),
            description=fields.get("description"),
            priority=priority_name,
            labels=labels,
            components=components,
            reporter=reporter_name,
            assignee=assignee_name
        )

    def quick_analyze(self, issue_key: str) -> str:
        """
        Perform quick analysis without posting to JIRA

        Args:
            issue_key: JIRA issue key

        Returns:
            Analysis text (for preview/testing)
        """
        logger.info(f"Quick analysis for ticket: {issue_key}")

        try:
            # Fetch issue
            issue_data = self.jira_client.get_issue(issue_key)

            # Prepare quick prompt
            prompt = self._prepare_quick_prompt(issue_data)

            # Invoke LLM
            analysis = self.llm.invoke(
                prompt=prompt,
                system_prompt=Prompts.SYSTEM_PROMPT,
                max_tokens=1000,
                temperature=0.7
            )

            return analysis

        except Exception as e:
            logger.error(f"Quick analysis failed: {e}")
            return f"Analysis failed: {str(e)}"

    def _prepare_quick_prompt(self, issue_data: Dict[str, Any]) -> str:
        """Prepare quick analysis prompt"""
        fields = issue_data.get("fields", {})
        key = issue_data.get("key", "UNKNOWN")

        return Prompts.QUICK_ANALYSIS_PROMPT.format(
            issue_key=key,
            summary=fields.get("summary", ""),
            description=fields.get("description", "")
        )


# Global gap analyzer instance (lazy loaded)
_gap_analyzer: Optional[GapAnalyzer] = None


def get_gap_analyzer() -> GapAnalyzer:
    """Get or create global gap analyzer instance"""
    global _gap_analyzer
    if _gap_analyzer is None:
        _gap_analyzer = GapAnalyzer()
    return _gap_analyzer
