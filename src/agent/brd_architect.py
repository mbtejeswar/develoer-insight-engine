"""
BRDArchitect - Business Requirements Document Generation Agent
"""

from datetime import datetime
from typing import Dict, Any, Optional

from config.settings import get_settings
from jira_integration.client import get_jira_client
from utils.logger import get_logger

from services.jira_data_collector import JiraDataCollector
from services.brd_generator import get_brd_generator
from services.clarity_enhancer import get_clarity_enhancer
from templates.brd_templates import get_brd_template_manager
from integrations.docx_renderer import get_docx_renderer
from integrations.confluence_publisher import get_confluence_publisher
from integrations.attachment_parser import get_attachment_parser
from scoring.clarity_scorer import get_clarity_scorer
from retrieval.brd_historian import get_brd_historian


logger = get_logger(__name__)


class BRDArchitect:
    """
    BRD generation agent.

    Triggered when: Jira ticket has label 'generate-brd' (configurable)

    Workflow (Phases 1-5):
    1. Collect multi-source Jira data
    2. Fetch BRD template (built-in or Confluence)
    3. Query historical context from Historian (Phase 4)
    4. Parse Jira attachments for additional context (Phase 5)
    5. Generate BRD using LLM with historical context
    6. Render to DOCX
    7. Publish to Confluence (if configured, Phase 2)
    8. Calculate clarity scores with historical alignment (Phase 3+4)
    9. Enhance clarity with automated repair (Phase 5)
    10. Attach DOCX to Jira ticket
    11. Post summary comment with clarity assessment
    12. Index BRD in Historian for future retrieval (Phase 4)
    """

    def __init__(self):
        self.settings = get_settings()
        self.jira_client = get_jira_client()

        # Initialize components
        self.data_collector = JiraDataCollector()
        self.generator = get_brd_generator()
        self.template_manager = get_brd_template_manager()
        self.renderer = get_docx_renderer()
        self.confluence_publisher = get_confluence_publisher()
        self.clarity_scorer = get_clarity_scorer()
        self.brd_historian = get_brd_historian()
        self.attachment_parser = get_attachment_parser()
        self.clarity_enhancer = get_clarity_enhancer()

        # Log Confluence status
        confluence_status = "enabled" if self.confluence_publisher else "disabled"
        logger.info(
            f"BRDArchitect initialized "
            f"(trigger_label: {self.settings.brd_trigger_label}, "
            f"enabled: {self.settings.enable_brd_architect}, "
            f"confluence: {confluence_status})"
        )

    def generate_brd(self, issue_key: str) -> Dict[str, Any]:
        """
        Generate BRD for Jira ticket.

        Args:
            issue_key: Jira ticket key

        Returns:
            Dict with generation result including:
            - success: bool
            - docx_path: str (path to generated DOCX)
            - jira_attachment_id: str (Jira attachment ID)
            - error: str (if failed)
        """
        logger.info(f"[BRD] Starting generation for {issue_key}")

        result = {
            "issue_key": issue_key,
            "success": False,
            "timestamp": None,
            "docx_path": None,
            "jira_attachment_id": None,
            "confluence_url": None,
            "clarity_score": None,
            "verdict": None,
            "error": None,
        }

        # Check if BRDArchitect is enabled
        if not self.settings.enable_brd_architect:
            logger.warning(f"[BRD] BRDArchitect is disabled in settings")
            result["error"] = "BRDArchitect is disabled"
            return result

        try:
            # Step 1: Collect Jira data
            logger.info(f"[BRD] Step 1: Collecting Jira data for {issue_key}")
            jira_data = self.data_collector.collect(issue_key)

            # Step 2: Get template
            logger.info(f"[BRD] Step 2: Fetching BRD template")
            template = self.template_manager.get_template()

            # Step 3: Query historical context (Phase 4)
            logger.info(f"[BRD] Step 3: Querying historical context")
            historical_context = self.brd_historian.get_historical_context_for_generation(
                jira_data=jira_data,
            )
            result["historical_context"] = historical_context

            # Step 4: Parse Jira attachments (Phase 5)
            logger.info(f"[BRD] Step 4: Parsing Jira attachments")
            attachment_data = self.attachment_parser.parse_attachments(issue_key)
            result["attachment_data"] = attachment_data

            # Add attachment content to jira_data for generation
            if attachment_data.get("content"):
                jira_data["_attachment_content"] = attachment_data["content"]
                logger.info(
                    f"[BRD] Added {len(attachment_data['content'])} chars from attachments"
                )

            # Step 5: Generate BRD with historical context
            logger.info(f"[BRD] Step 5: Generating BRD content")
            brd_content = self.generator.generate(
                issue_key=issue_key,
                jira_data=jira_data,
                template=template,
                historical_context=historical_context,
            )

            # Step 6: Render to DOCX
            logger.info(f"[BRD] Step 6: Rendering to DOCX")
            docx_path = self.renderer.render(brd_content, template, issue_key)
            result["docx_path"] = docx_path

            # Step 7: Publish to Confluence (Phase 2)
            confluence_url = None
            if self.confluence_publisher:
                logger.info(f"[BRD] Step 7: Publishing to Confluence")
                confluence_url = self.confluence_publisher.publish_brd(
                    issue_key=issue_key,
                    brd_content=brd_content,
                    jira_data=jira_data,
                    template=template,
                )
                result["confluence_url"] = confluence_url
            else:
                logger.info("[BRD] Step 7: Confluence publishing skipped (not configured)")

            # Step 8: Clarity Scoring (Phase 3+4)
            logger.info(f"[BRD] Step 8: Calculating clarity scores")
            clarity_result = self.clarity_scorer.score_brd(
                brd_content=brd_content,
                jira_data=jira_data,
                template=template,
                historical_context=historical_context,
            )
            result["clarity_score"] = clarity_result["overall_score"]
            result["verdict"] = clarity_result["verdict"]
            result["clarity_details"] = clarity_result

            # Step 9: Clarity Enhancement (Phase 5)
            logger.info(f"[BRD] Step 9: Enhancing clarity")
            enhancement_result = self.clarity_enhancer.enhance_brd(
                brd_content=brd_content,
                issues=clarity_result.get("issues", []),
                use_layer2=True,
                use_layer4=True,
            )
            result["enhancement"] = enhancement_result

            # Use enhanced content if repairs were made
            final_brd_content = enhancement_result.get("enhanced_content", brd_content)

            # Re-render DOCX with enhanced content if changes were made
            if final_brd_content != brd_content:
                logger.info(f"[BRD] Re-rendering DOCX with enhanced content")
                docx_path = self.renderer.render(final_brd_content, template, issue_key)
                result["docx_path"] = docx_path

            # Step 10: Attach to Jira
            logger.info(f"[BRD] Step 10: Attaching to Jira ticket")
            attachment_id = self._attach_to_jira(issue_key, docx_path)
            result["jira_attachment_id"] = attachment_id

            # Step 11: Post summary comment
            logger.info(f"[BRD] Step 11: Posting summary comment")
            self._post_summary_comment(
                issue_key,
                docx_path,
                jira_data,
                confluence_url,
                clarity_result,
                enhancement_result,
            )

            # Step 12: Index BRD in Historian (Phase 4)
            logger.info(f"[BRD] Step 12: Indexing BRD in Historian")
            self.brd_historian.index_brd(
                issue_key=issue_key,
                brd_content=final_brd_content,
                jira_data=jira_data,
                clarity_score=result["clarity_score"],
            )

            result["success"] = True
            result["timestamp"] = datetime.now().isoformat()

            logger.info(f"[BRD] Generation complete for {issue_key}")

        except Exception as exc:
            logger.error(f"[BRD] Generation failed for {issue_key}: {exc}", exc_info=True)
            result["error"] = str(exc)

        return result

    def _attach_to_jira(self, issue_key: str, docx_path: str) -> str:
        """
        Attach DOCX to Jira ticket.

        Args:
            issue_key: Jira ticket key
            docx_path: Path to DOCX file

        Returns:
            Attachment ID if successful
        """
        import requests

        url = f"{self.jira_client.base_url}/rest/api/3/issue/{issue_key}/attachments"

        try:
            with open(docx_path, 'rb') as f:
                files = {'file': f}
                response = requests.post(
                    url,
                    files=files,
                    headers={"X-Atlassian-Token": "no-check"},
                    auth=(self.jira_client.email, self.jira_client.api_token),
                    timeout=60,
                )

            if response.status_code == 200:
                attachments = response.json()
                attachment_id = attachments[0].get("id") if attachments else None
                logger.info(f"[BRD] Attached DOCX to {issue_key} (ID: {attachment_id})")
                return attachment_id
            else:
                error_msg = f"Attachment failed: {response.status_code} - {response.text}"
                logger.error(f"[BRD] {error_msg}")
                raise Exception(error_msg)

        except FileNotFoundError:
            error_msg = f"DOCX file not found: {docx_path}"
            logger.error(f"[BRD] {error_msg}")
            raise
        except Exception as exc:
            logger.error(f"[BRD] Failed to attach DOCX: {exc}")
            raise

    def _post_summary_comment(
        self,
        issue_key: str,
        docx_path: str,
        jira_data: Dict[str, Any],
        confluence_url: Optional[str] = None,
        clarity_result: Optional[Dict[str, Any]] = None,
        enhancement_result: Optional[Dict[str, Any]] = None,
    ):
        """
        Post summary comment to Jira ticket.

        Args:
            issue_key: Jira ticket key
            docx_path: Path to generated DOCX
            jira_data: Collected Jira data
            confluence_url: Optional Confluence page URL
            clarity_result: Optional clarity scoring results
            enhancement_result: Optional clarity enhancement results (Phase 5)
        """
        comment_parts = [
            "h3. BRD Generated",
            "",
            "Business Requirements Document has been generated and attached.",
            f"* **Document**: BRD_{issue_key}.docx",
            f"* **Summary**: {jira_data.get('summary', 'N/A')}",
            f"* **Type**: {jira_data.get('issuetype', 'N/A')}",
            f"* **Priority**: {jira_data.get('priority', 'N/A')}",
            f"* **Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "* **Author**: BRDArchitect (Developer Insight Engine)",
        ]

        if confluence_url:
            comment_parts.append(f"* **Confluence**: {confluence_url}")

        # Add clarity score if available
        if clarity_result:
            verdict = clarity_result.get("verdict", "UNKNOWN")
            overall_score = clarity_result.get("overall_score", 0)
            scores = clarity_result.get("scores", {})

            # Verdict icon
            verdict_icons = {"GREEN": "✅", "AMBER": "⚠️", "RED": "❌"}
            icon = verdict_icons.get(verdict, "❓")

            comment_parts.extend([
                "",
                f"* **Clarity Score**: {icon} {verdict} ({overall_score}/100)",
            ])

            # Add dimension scores
            if scores:
                comment_parts.append("* **Quality Dimensions**:")
                for dimension, score in scores.items():
                    dimension_name = dimension.replace("_", " ").title()
                    comment_parts.append(f"** {dimension_name}: {score}/100")

        comment_parts.extend([
            "",
            "h4. BRD Contents",
            "",
            "The BRD includes:",
            "* Executive Summary",
            "* Business Background",
            "* Functional Requirements (derived from acceptance criteria)",
            "* Assumptions and Constraints",
            "* Scope Definition",
            "* Stakeholder Analysis",
            "* Acceptance Criteria",
        ])

        # Add clarity recommendations if verdict is not GREEN
        if clarity_result and clarity_result.get("verdict") != "GREEN":
            recommendations = clarity_result.get("recommendations", [])
            issues = clarity_result.get("issues", [])

            if recommendations:
                comment_parts.extend([
                    "",
                    "h4. Clarity Recommendations",
                    "",
                    "The following improvements would enhance BRD quality:",
                ])
                for rec in recommendations[:5]:
                    comment_parts.append(f"* {rec}")

            if issues and clarity_result.get("verdict") == "RED":
                comment_parts.extend([
                    "",
                    "h5. Critical Issues",
                    "",
                ])
                for issue in issues[:3]:
                    comment_parts.append(f"* {issue}")

        # Add enhancement information if available (Phase 5)
        if enhancement_result:
            repairs = enhancement_result.get("repairs", [])
            ba_decisions = enhancement_result.get("ba_decisions", [])
            layer2_findings = enhancement_result.get("layer2_findings", [])

            if repairs or ba_decisions or layer2_findings:
                comment_parts.extend([
                    "",
                    "h4. Clarity Enhancement (Phase 5)",
                    "",
                ])

                if layer2_findings:
                    comment_parts.extend([
                        f"* **Layer 2 (NLP Analysis)**: {len(layer2_findings)} linguistic issues detected",
                    ])

                if repairs:
                    comment_parts.extend([
                        f"* **Auto-Repaired**: {len(repairs)} issues fixed with [AI-REPAIRED] markings",
                    ])

                if ba_decisions:
                    comment_parts.extend([
                        f"* **BA Decision Required**: {len(ba_decisions)} issues marked with [BA-DECISION]",
                    ])

        comment_parts.extend([
            "",
            "h4. Next Steps",
            "",
            "Please review the attached document for:",
            "* Accuracy and completeness",
            "* Alignment with business objectives",
            "* Testable requirements",
            "* Clear scope boundaries",
        ])

        comment = '\n'.join(comment_parts)

        try:
            self.jira_client.add_comment(issue_key, comment)
            logger.info(f"[BRD] Posted summary comment to {issue_key}")
        except Exception as exc:
            logger.warning(f"[BRD] Failed to post summary comment: {exc}")
            # Don't fail the entire process if comment posting fails


# Singleton
_brd_architect = None


def get_brd_architect() -> BRDArchitect:
    """Get or create BRDArchitect singleton"""
    global _brd_architect
    if _brd_architect is None:
        _brd_architect = BRDArchitect()
    return _brd_architect
