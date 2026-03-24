from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from agent.llm import get_llm
from agent.prompts import Prompts
from jira_integration.client import get_jira_client
from retrieval.rara_engine import get_rara_engine
from graph.requirement_graph import get_requirement_graph
from graph.gap_predictor import get_gnn_gap_predictor
from utils.logger import get_logger
from utils.state import get_state_tracker
from config.settings import get_settings

logger = get_logger(__name__)


def _build_ticket_text(fields: Dict[str, Any]) -> str:
    parts = [
        fields.get("summary", ""),
        fields.get("description") or "",
        " ".join(fields.get("labels", [])),
        " ".join(
            c.get("name", "") for c in fields.get("components", [])
            if isinstance(c, dict)
        ),
    ]
    return " ".join(p for p in parts if p).strip()


class EnhancedGapAnalyzer:
    def __init__(
        self,
        enable_rara: bool = True,
        enable_gnn: bool = True,
        enable_refinement: bool = False,
    ) -> None:
        self.jira_client = get_jira_client()
        self.llm = get_llm()
        self.state_tracker = get_state_tracker()
        self.settings = get_settings()
        self.enable_rara = enable_rara
        self.enable_gnn = enable_gnn
        self.enable_refinement = enable_refinement

        self._rara = get_rara_engine() if enable_rara else None
        self._graph = get_requirement_graph() if enable_gnn else None
        self._gnn = get_gnn_gap_predictor() if enable_gnn else None

        logger.info(
            f"EnhancedGapAnalyzer initialised "
            f"(RARA={'ON' if enable_rara else 'OFF'}, "
            f"GNN={'ON' if enable_gnn else 'OFF'}, "
            f"Refinement={'ON' if enable_refinement else 'OFF'}, "
            f"Reassignment={'ENABLED' if self.settings.enable_reassignment else 'DISABLED'})"
        )

    def analyze_ticket(
        self, issue_key: str, jira_url: Optional[str] = None
    ) -> Dict[str, Any]:
        logger.info(f"[Enhanced] Starting analysis for {issue_key}")

        result: Dict[str, Any] = {
            "issue_key": issue_key,
            "success": False,
            "analysis": None,
            "timestamp": datetime.now().isoformat(),
            "jira_comment_id": None,
            "rara_evidence_count": 0,
            "gnn_predictions_count": 0,
            "error": None,
        }

        try:
            # Note: Duplicate check is now handled in webhook_processor before
            # queuing the background task. This check is kept as a safety net.
            logger.info(f"[Enhanced] Fetching {issue_key} from JIRA")
            issue_data = self.jira_client.get_issue(issue_key)
            fields = issue_data.get("fields", {})
            ticket_text = _build_ticket_text(fields)

            if self.enable_gnn and self._graph is not None:
                self._index_into_graph(issue_key, fields, issue_data)

            base_prompt = self._build_base_prompt(issue_key, fields)

            related_tickets_section = ""
            if self.enable_rara and self._rara is not None:
                related_tickets = self._rara.get_evidence_for_ticket(
                    ticket_text=ticket_text,
                    issue_key=issue_key,
                )
                if related_tickets:
                    formatted_tickets = self._format_related_tickets(related_tickets)
                    related_tickets_section = formatted_tickets
                    result["rara_evidence_count"] = len(related_tickets)

                augmented_prompt = self._rara.build_augmented_prompt(
                    issue_key=issue_key,
                    ticket_text=ticket_text,
                    base_analysis_prompt=base_prompt,
                )
            else:
                augmented_prompt = base_prompt

            logger.info(f"[Enhanced] Invoking LLM for {issue_key}")

            # Use two-pass workflow with self-refinement if enabled
            if self.enable_refinement:
                # Pass 1: Initial analysis
                draft_analysis = self.llm.invoke(
                    prompt=augmented_prompt,
                    system_prompt=Prompts.SYSTEM_PROMPT,
                    max_tokens=3500,
                    temperature=0.7,
                )
                logger.info(f"[Enhanced] Draft analysis generated for {issue_key}")

                # Pass 2: Self-refinement
                llm_analysis = self.llm.invoke_with_refinement(
                    prompt=augmented_prompt,
                    draft_response=draft_analysis,
                    temperature=0.3,
                    max_tokens=3500,
                )
                logger.info(f"[Enhanced] Refined analysis generated for {issue_key}")

                # Compare quality metrics
                quality_metrics = Prompts.compare_analysis_quality(draft_analysis, llm_analysis)
                logger.info(
                    f"[Enhanced] Refinement metrics for {issue_key}: "
                    f"items_added={quality_metrics['items_added']}, "
                    f"length_change={quality_metrics['refined_length'] - quality_metrics['draft_length']}"
                )
            else:
                # Single-pass analysis (original behavior)
                llm_analysis = self.llm.invoke(
                    prompt=augmented_prompt,
                    system_prompt=Prompts.SYSTEM_PROMPT,
                    max_tokens=3500,
                    temperature=0.7,
                )

            requirements_complete = self._parse_requirement_completeness(llm_analysis)
            logger.info(f"[Enhanced] Requirements completeness for {issue_key}: {requirements_complete}")

            gnn_section = ""
            if self.enable_gnn and self._gnn is not None:
                try:
                    gnn_section = self._gnn.format_gap_report(issue_key)
                    if gnn_section:
                        result["gnn_predictions_count"] = gnn_section.count(
                            "- **"
                        )
                        logger.info(
                            f"[Enhanced] GNN added {result['gnn_predictions_count']} "
                            f"predictions for {issue_key}"
                        )
                except Exception as gnn_err:
                    logger.warning(f"[Enhanced] GNN section failed: {gnn_err}")

            formatted_comment = self._compose_final_comment(
                issue_key=issue_key,
                llm_analysis=llm_analysis,
                timestamp=result["timestamp"],
                gnn_section=gnn_section,
                related_tickets_section=related_tickets_section,
            )

            logger.info(f"[Enhanced] Posting comment to JIRA for {issue_key}")
            comment_resp = self.jira_client.add_comment(
                issue_key=issue_key,
                body=formatted_comment,
            )
            comment_data = (
                comment_resp.json()
                if hasattr(comment_resp, "json")
                else comment_resp
            )
            result["jira_comment_id"] = (
                comment_data.get("id") if isinstance(comment_data, dict) else None
            )
            result["analysis"] = formatted_comment
            result["requirements_complete"] = requirements_complete
            result["success"] = True

            reassignment_result = None
            if (
                self.settings.enable_reassignment
                and self.settings.reassign_on_incomplete
                and not requirements_complete
            ):
                reassignment_result = self._handle_incomplete_requirements(
                    issue_key=issue_key,
                    llm_analysis=llm_analysis,
                )
                result["reassignment"] = reassignment_result

            if self.enable_rara and self._rara is not None:
                self._rara.index_ticket(
                    issue_key=issue_key,
                    ticket_text=ticket_text,
                    metadata={
                        "priority": (fields.get("priority") or {}).get("name", ""),
                        "labels": str(fields.get("labels", [])),
                        "analysis_timestamp": result["timestamp"],
                    },
                )

            self.state_tracker.mark_completed(
                issue_key=issue_key,
                metadata={
                    "jira_comment_id": result["jira_comment_id"],
                    "rara_evidence_count": result["rara_evidence_count"],
                    "gnn_predictions_count": result["gnn_predictions_count"],
                },
            )
            logger.info(f"[Enhanced] Analysis complete for {issue_key}")

            # Check if BRD generation is requested
            if self._should_generate_brd(fields):
                logger.info(f"[Enhanced] BRD generation requested for {issue_key}")
                try:
                    from agent.brd_architect import get_brd_architect

                    brd_architect = get_brd_architect()
                    brd_result = brd_architect.generate_brd(issue_key)

                    result["brd_generated"] = brd_result.get("success", False)
                    result["brd_attachment_id"] = brd_result.get("jira_attachment_id")
                    result["brd_docx_path"] = brd_result.get("docx_path")

                    if brd_result.get("success"):
                        logger.info(
                            f"[Enhanced] BRD generated successfully for {issue_key} "
                            f"(attachment_id: {result['brd_attachment_id']})"
                        )
                    else:
                        logger.warning(
                            f"[Enhanced] BRD generation failed: {brd_result.get('error')}"
                        )

                except Exception as brd_exc:
                    logger.warning(f"[Enhanced] BRD generation error: {brd_exc}")
                    result["brd_generated"] = False
                    result["brd_error"] = str(brd_exc)

        except Exception as exc:
            msg = f"Enhanced analysis failed: {exc}"
            logger.error(msg, exc_info=True)
            result["error"] = msg
            try:
                self.state_tracker.mark_failed(issue_key, str(exc))
            except Exception:
                pass

        return result

    def _index_into_graph(
        self,
        issue_key: str,
        fields: Dict[str, Any],
        issue_data: Dict[str, Any],
    ) -> None:
        try:
            jira_links = fields.get("issuelinks", [])
            status_obj = fields.get("status", {})
            self._graph.add_ticket(
                issue_key=issue_key,
                summary=fields.get("summary", ""),
                description=fields.get("description"),
                metadata={
                    "status": status_obj.get("name", "") if isinstance(status_obj, dict) else "",
                    "priority": (fields.get("priority") or {}).get("name", ""),
                },
                jira_links=jira_links,
            )
        except Exception as exc:
            logger.warning(f"[Enhanced] Graph indexing failed for {issue_key}: {exc}")

    def _build_base_prompt(
        self, issue_key: str, fields: Dict[str, Any]
    ) -> str:
        priority_obj = fields.get("priority")
        priority = (
            priority_obj.get("name", "None")
            if priority_obj and isinstance(priority_obj, dict)
            else "None"
        )
        reporter_obj = fields.get("reporter")
        reporter = (
            reporter_obj.get("displayName", "Unassigned")
            if reporter_obj and isinstance(reporter_obj, dict)
            else "Unassigned"
        )
        assignee_obj = fields.get("assignee")
        assignee = (
            assignee_obj.get("displayName", "Unassigned")
            if assignee_obj and isinstance(assignee_obj, dict)
            else "Unassigned"
        )
        components = [
            c.get("name", "")
            for c in fields.get("components", [])
            if isinstance(c, dict)
        ]
        return Prompts.format_gap_analysis(
            issue_key=issue_key,
            summary=fields.get("summary", ""),
            description=fields.get("description"),
            priority=priority,
            labels=fields.get("labels", []),
            components=components,
            reporter=reporter,
            assignee=assignee,
        )

    def _format_related_tickets(self, tickets: List[Dict[str, Any]]) -> str:
        if not tickets:
            return ""

        lines = []
        for ticket in tickets[:5]:
            meta = ticket.get("metadata", {})
            sim_pct = round(ticket.get("reranked_score", ticket.get("rrf_score", 0)) * 100, 1)

            raw_summary = meta.get("summary", "")
            if not raw_summary:
                raw_summary = ticket.get("text", "")

            import re
            summary = re.sub(r'[*_{}[\]]', '', raw_summary)
            summary = re.sub(r'\{[^}]*\}', '', summary)
            summary = summary.strip()
            if len(summary) > 80:
                summary = summary[:77] + "..."

            lines.append(f"- {ticket['issue_key']} -- {summary} ({sim_pct}% match)\n")

        return ''.join(lines)

    def _compose_final_comment(
        self,
        issue_key: str,
        llm_analysis: str,
        timestamp: str,
        gnn_section: str,
        related_tickets_section: str = "",
    ) -> str:
        formatted_llm = Prompts.format_output(
            issue_key=issue_key,
            analysis_text=llm_analysis,
            timestamp=timestamp,
        )

        comment = formatted_llm

        if related_tickets_section:
            comment += "\n---\n\n"
            comment += "h3. Similar Resolved Tickets\n\n"
            comment += related_tickets_section

        if gnn_section:
            comment += "\n---\n\n"
            comment += "h3. Suggested Dependencies\n\n"
            comment += gnn_section
            comment += "\nNote: Verify these predictions before creating JIRA links\n"

        return comment

    def _parse_requirement_completeness(self, llm_analysis: str) -> bool:
        analysis_upper = llm_analysis.upper()

        if "REQUIREMENTS_COMPLETE: YES" in analysis_upper:
            return True
        elif "REQUIREMENTS_COMPLETE: NO" in analysis_upper:
            return False
        else:
            logger.warning("No requirements completeness indicator found in LLM output, defaulting to incomplete")
            return False

    def _handle_incomplete_requirements(
        self,
        issue_key: str,
        llm_analysis: str,
    ) -> Dict[str, Any]:
        result = {
            "issue_key": issue_key,
            "assigned": False,
            "transitioned": False,
            "assignee_email": self.settings.reassign_email,
            "new_status": self.settings.reassign_status,
        }

        try:
            logger.info(f"[Enhanced] Reassigning {issue_key} to {self.settings.reassign_email}")
            assign_result = self.jira_client.assign_ticket(
                issue_key=issue_key,
                assignee_email=self.settings.reassign_email,
            )
            result["assigned"] = True
            logger.info(f"[Enhanced] Successfully assigned {issue_key} to {self.settings.reassign_email}")

            if self.settings.reassign_status:
                try:
                    logger.info(f"[Enhanced] Transitioning {issue_key} to '{self.settings.reassign_status}'")
                    transition_result = self.jira_client.transition_ticket(
                        issue_key=issue_key,
                        transition_name=self.settings.reassign_status,
                    )
                    result["transitioned"] = True
                    logger.info(f"[Enhanced] Successfully transitioned {issue_key} to '{self.settings.reassign_status}'")
                except Exception as trans_exc:
                    logger.warning(f"[Enhanced] Failed to transition {issue_key}: {trans_exc}")
                    result["transition_error"] = str(trans_exc)

            reassignment_comment = self._format_reassignment_comment(
                issue_key=issue_key,
                assignee_email=self.settings.reassign_email,
                new_status=self.settings.reassign_status,
            )
            self.jira_client.add_comment(
                issue_key=issue_key,
                body=reassignment_comment,
            )
            result["reassignment_comment_posted"] = True

        except Exception as exc:
            logger.error(f"[Enhanced] Failed to reassign {issue_key}: {exc}")
            result["error"] = str(exc)

        return result

    def _format_reassignment_comment(
        self,
        issue_key: str,
        assignee_email: str,
        new_status: Optional[str] = None,
    ) -> str:
        lines = [
            "\n---\n\n",
            "h3. Ticket Reassignment\n\n",
            f"This ticket has been reassigned to {assignee_email} for clarification.\n",
        ]

        if new_status:
            lines.append(f"Status updated to: {new_status}\n")

        lines.extend([
            "\nPlease address the questions above and update the ticket with the required information.\n",
            f"\nAutomated by Developer Insight Engine on {datetime.now().strftime('%Y-%m-%d at %H:%M')}\n"
        ])

        return ''.join(lines)

    def _should_generate_brd(self, fields: Dict[str, Any]) -> bool:
        """
        Check if BRD generation is requested via label.

        Args:
            fields: Jira ticket fields

        Returns:
            True if ticket has the configured BRD trigger label
        """
        trigger_label = self.settings.brd_trigger_label.lower()
        labels = fields.get("labels", [])

        return any(label.lower() == trigger_label for label in labels)


_enhanced_gap_analyzer: Optional[EnhancedGapAnalyzer] = None


def get_enhanced_gap_analyzer() -> EnhancedGapAnalyzer:
    global _enhanced_gap_analyzer
    if _enhanced_gap_analyzer is None:
        _enhanced_gap_analyzer = EnhancedGapAnalyzer()
    return _enhanced_gap_analyzer
