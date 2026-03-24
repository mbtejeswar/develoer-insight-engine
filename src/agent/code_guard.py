"""
CodeGuard — Automated Code Review Agent (Build Phase)
======================================================
Triggered when a JIRA ticket transitions to "Code Review" status.

Novel Algorithm: AST-GNN Three-Tier Code Review
  Tier 1: CodeEntityGNN on AST-derived Code Entity Graph
  Tier 2: BRDHistorian NAMING_PATTERN retrieval (organisational memory)
  Tier 3: LLM self-reflection review (Pass 1 generate, Pass 2 refine)

Workflow:
  1. Collect JIRA ticket data
  2. Find Bitbucket PR, fetch changed files + diff
  3. Build Code Entity Graph via ASTGraphBuilder
  4. Run three-tier review via CodeReviewService
  5. Add CODE_ENTITY node to SDLC Knowledge Graph
  6. Post structured JIRA comment with verdict + GNN scores
  7. Add JIRA labels (code-review-passed | needs-code-revision)
  8. SLA escalation: if ticket has been in Code Review too long → escalate
"""

from datetime import datetime
from typing import Any, Dict, Optional

from config.settings import get_settings
from jira_integration.client import get_jira_client
from services.code_review_service import get_code_review_service
from graph.sdlc_knowledge_graph import get_sdlc_knowledge_graph
from utils.logger import get_logger

logger = get_logger(__name__)

LABEL_PASS = "code-review-passed"
LABEL_WARN = "needs-code-revision"
LABEL_FAIL = "needs-code-revision"


class CodeGuard:
    """
    CodeGuard agent: automated code review at the Build phase.

    Triggered by: JIRA status → settings.code_guard_trigger_status
                  (default "Code Review")
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.jira_client = get_jira_client()
        self.review_service = get_code_review_service()
        self.sdlc_graph = get_sdlc_knowledge_graph()
        logger.info(
            f"[CodeGuard] Initialised "
            f"(trigger={self.settings.code_guard_trigger_status}, "
            f"enabled={self.settings.enable_code_guard})"
        )

    def review(self, issue_key: str) -> Dict[str, Any]:
        """
        Run full AST-GNN code review for a JIRA ticket.

        Returns result dict with success, verdict, issues, etc.
        """
        logger.info(f"[CodeGuard] Starting review for {issue_key}")

        result: Dict[str, Any] = {
            "issue_key": issue_key,
            "success": False,
            "verdict": "UNKNOWN",
            "timestamp": None,
            "error": None,
        }

        if not self.settings.enable_code_guard:
            result["error"] = "CodeGuard is disabled in settings"
            return result

        try:
            # Run review service (three-tier algorithm)
            review_result = self.review_service.review(issue_key)
            result.update(review_result)

            verdict = review_result.get("verdict", "WARN")

            # Add CODE_ENTITY node to SDLC Knowledge Graph
            ceg_summary_for_graph = {
                "entity_count": review_result.get("gnn_scores", {}).__len__(),
                "violation_count": len(review_result.get("issues", [])),
                "undocumented_count": sum(
                    1 for i in review_result.get("issues", [])
                    if "docstring" in i.get("description", "").lower()
                ),
                "avg_complexity": 1.0,
                "review_verdict": verdict,
                "pr_id": (review_result.get("pr_details") or {}).get("id"),
            }
            self.sdlc_graph.add_code_entity_node(issue_key=issue_key, **ceg_summary_for_graph)

            # Post comment to JIRA
            comment = self._build_jira_comment(issue_key, review_result)
            self.jira_client.add_comment(issue_key, comment)

            # Apply JIRA label
            label = LABEL_PASS if verdict == "PASS" else LABEL_FAIL
            try:
                existing_labels = self.jira_client.get_labels(issue_key)
                new_labels = list(set(existing_labels) - {LABEL_PASS, LABEL_WARN} | {label})
                self.jira_client.update_labels(issue_key, new_labels)
            except Exception as exc:
                logger.warning(f"[CodeGuard] Label update failed for {issue_key}: {exc}")

            # SLA check
            self._check_sla_and_escalate(issue_key)

            result["success"] = True
            result["timestamp"] = datetime.now().isoformat()
            logger.info(f"[CodeGuard] Review complete for {issue_key}: {verdict}")

        except Exception as exc:
            logger.error(f"[CodeGuard] Review failed for {issue_key}: {exc}", exc_info=True)
            result["error"] = str(exc)

        return result

    def _build_jira_comment(
        self, issue_key: str, review_result: Dict[str, Any]
    ) -> str:
        """Build structured JIRA Markdown comment for the code review."""
        verdict = review_result.get("verdict", "UNKNOWN")
        verdict_icon = {"PASS": "✅", "WARN": "⚠️", "FAIL": "❌"}.get(verdict, "❓")
        issues = review_result.get("issues", [])
        recommendations = review_result.get("recommendations", [])
        violation_ratio = review_result.get("violation_ratio", 0.0)
        pr_details = review_result.get("pr_details")
        gnn_scores = review_result.get("gnn_scores", {})
        llm_review = review_result.get("llm_review", "")

        lines = [
            f"h3. {verdict_icon} CodeGuard Review — {verdict}",
            "",
            f"*Automated code review powered by AST-GNN three-tier analysis.*",
            f"* *Ticket*: {issue_key}",
            f"* *Reviewed*: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"* *Agent*: CodeGuard (Developer Insight Engine)",
            "",
        ]

        # PR summary
        if pr_details:
            branch = pr_details.get("source_branch", "unknown")
            state = pr_details.get("state", "")
            lines += [
                "h4. Bitbucket PR",
                f"* PR #{pr_details['id']}: _{pr_details['title']}_",
                f"* Branch: {{{{{{branch}}}}}}",
                f"* State: {state}",
                f"* Open comments: {pr_details.get('comment_count', 0)}",
                "",
            ]

        # GNN stats
        flagged_count = sum(
            1 for s in gnn_scores.values() if s >= 0.55
        )
        lines += [
            "h4. AST-GNN Analysis",
            f"* Entities analysed: {len(gnn_scores)}",
            f"* Entities flagged: {flagged_count} "
            f"(violation ratio: {violation_ratio:.1%})",
            "",
        ]

        # Issues
        if issues:
            lines.append("h4. Issues Found")
            for iss in issues[:10]:
                sev = iss.get("severity", "MINOR")
                sev_icon = {"BLOCKER": "🔴", "MAJOR": "🟠", "MINOR": "🟡"}.get(sev, "⚪")
                entity = iss.get("entity", "")
                file_loc = iss.get("file", "")
                line_no = iss.get("line", 0)
                desc = iss.get("description", "")
                loc = f" (`{file_loc}:{line_no}`)" if file_loc else ""
                src = f" [{iss.get('source', 'LLM')}]"
                lines.append(f"* {sev_icon} *{sev}*{src}{loc}: {desc}")
            lines.append("")

        # LLM review excerpt
        if llm_review:
            # Extract just the summary line from LLM output
            summary_line = ""
            for ln in llm_review.splitlines():
                if ln.strip() and not ln.startswith("FINAL REVIEW"):
                    summary_line = ln.strip()[:200]
                    break
            if summary_line:
                lines += [
                    "h4. Review Summary",
                    f"_{summary_line}_",
                    "",
                ]

        # Recommendations
        if recommendations:
            lines.append("h4. Recommendations")
            for rec in recommendations[:5]:
                lines.append(f"* {rec}")
            lines.append("")

        # Next steps
        if verdict == "PASS":
            lines += [
                "h4. Next Steps",
                "* ✅ Code review passed — proceed to Testing phase",
                "* Assign QA and update ticket status to *Testing*",
            ]
        else:
            lines += [
                "h4. Next Steps",
                "* Address the issues listed above",
                "* Re-push to the same PR branch — CodeGuard will re-review automatically",
                "* If you disagree with a finding, comment below to discuss",
            ]

        return "\n".join(lines)

    def _check_sla_and_escalate(self, issue_key: str) -> None:
        """
        Check if the ticket has been in Code Review longer than the SLA.
        If so, post an escalation comment mentioning the Tech Lead.
        """
        tech_lead = self.settings.code_guard_tech_lead_email
        if not tech_lead:
            return

        try:
            issue_data = self.jira_client.get_issue(issue_key)
            updated = issue_data.get("fields", {}).get("updated", "")
            if not updated:
                return

            from datetime import timezone
            import dateutil.parser
            updated_dt = dateutil.parser.parse(updated)
            now_dt = datetime.now(timezone.utc)
            hours_elapsed = (now_dt - updated_dt).total_seconds() / 3600

            if hours_elapsed >= self.settings.code_guard_sla_hours:
                escalation = (
                    f"h5. ⚠️ CodeGuard SLA Escalation\n\n"
                    f"This ticket has been in Code Review for "
                    f"{int(hours_elapsed)} hours "
                    f"(SLA: {self.settings.code_guard_sla_hours} hours).\n\n"
                    f"Escalating to Tech Lead: [{tech_lead}|mailto:{tech_lead}]"
                )
                self.jira_client.add_comment(issue_key, escalation)
                logger.info(f"[CodeGuard] SLA escalation posted for {issue_key}")

        except Exception as exc:
            logger.debug(f"[CodeGuard] SLA check error for {issue_key}: {exc}")


# ── Singleton ──────────────────────────────────────────────────────────────
_code_guard: Optional[CodeGuard] = None


def get_code_guard() -> CodeGuard:
    global _code_guard
    if _code_guard is None:
        _code_guard = CodeGuard()
    return _code_guard
