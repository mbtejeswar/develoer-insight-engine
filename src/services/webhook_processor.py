"""
Webhook Processor Service
=========================

Handles incoming JIRA webhook events, validates the status transition,
and delegates analysis to the EnhancedGapAnalyzer (RARA + GNN + LLM).

Integration note
----------------
The original reqclarify.py agent had a TODO in process_webhook() and
never called gap_analyzer.py — this processor is the correct single
point to wire in the analysis layer.  The EnhancedGapAnalyzer is a
drop-in superset of the original GapAnalyzer: same analyze_ticket()
interface, but with RARA + VGAE layers added.
"""

from typing import Dict, Any, Optional
from fastapi import BackgroundTasks

from config.settings import get_settings
from services.gap_analyzer_enhanced import get_enhanced_gap_analyzer
from utils.logger import get_logger
from utils.state import get_state_tracker

# Lazy imports for new agents (avoid circular imports at module load)
def _get_code_guard():
    from agent.code_guard import get_code_guard
    return get_code_guard()

def _get_unit_test_gen():
    from agent.unit_test_gen import get_unit_test_gen
    return get_unit_test_gen()

def _get_functional_test_gen():
    from agent.functional_test_gen import get_functional_test_gen
    return get_functional_test_gen()

def _get_release_guard():
    from agent.release_guard import get_release_guard
    return get_release_guard()

logger = get_logger(__name__)


class WebhookProcessor:
    """
    Validates JIRA webhook events and triggers gap analysis.

    Responsibilities
    ----------------
    1. Extract issue_key and new_status from webhook payload.
    2. Check whether the transition matches the configured trigger status.
    3. Dispatch analysis to EnhancedGapAnalyzer as a FastAPI background task
       (so JIRA gets an immediate 200 OK without waiting for LLM inference).
    """

    def __init__(self):
        self.settings = get_settings()
        self.state_tracker = get_state_tracker()
        self.analyzer = get_enhanced_gap_analyzer()
        logger.info(
            f"WebhookProcessor ready — trigger statuses: "
            f"ReqClarify='{self.settings.trigger_status}', "
            f"CodeGuard='{self.settings.code_guard_trigger_status}', "
            f"TestGen='{self.settings.test_gen_trigger_status}', "
            f"ReleaseGuard='{self.settings.release_guard_trigger_status}'"
        )

    # ── Public API ────────────────────────────────────────────

    def process_webhook_event(
        self,
        webhook_data: Dict[str, Any],
        background_tasks: BackgroundTasks,
    ) -> Dict[str, Any]:
        """
        Entry point called by POST /webhook/jira.

        Immediately returns {"status": "accepted"} to JIRA while the
        actual analysis runs in a background task (avoids JIRA webhook
        timeout of ~10 seconds for long LLM inference).

        Parameters
        ----------
        webhook_data : dict
            Raw JIRA webhook payload.
        background_tasks : BackgroundTasks
            FastAPI background task queue.

        Returns
        -------
        dict
            Immediate acknowledgement — analysis result is posted to JIRA
            as a comment when complete.
        """
        issue_key = webhook_data.get("issue", {}).get("key", "UNKNOWN")
        new_status = (
            webhook_data.get("transition", {}).get("to", {}).get("name", "")
            or webhook_data.get("issue", {}).get("fields", {})
                         .get("status", {}).get("name", "")
        )

        logger.info(f"Webhook received: {issue_key} → '{new_status}'")

        # ── Route to correct agent based on status ──────────────
        new_status_lower = new_status.strip().lower()
        reqclarify_trigger = self.settings.trigger_status.strip().lower()
        codeguard_trigger = self.settings.code_guard_trigger_status.strip().lower()
        testgen_trigger = self.settings.test_gen_trigger_status.strip().lower()
        releaseguard_trigger = self.settings.release_guard_trigger_status.strip().lower()

        matched_agent = None
        if new_status_lower == reqclarify_trigger:
            matched_agent = "ReqClarify"
        elif new_status_lower == codeguard_trigger and self.settings.enable_code_guard:
            matched_agent = "CodeGuard"
        elif new_status_lower == testgen_trigger and (
            self.settings.enable_unit_test_gen or self.settings.enable_functional_test_gen
        ):
            matched_agent = "TestGen"
        elif new_status_lower == releaseguard_trigger and self.settings.enable_release_guard:
            matched_agent = "ReleaseGuard"

        if matched_agent is None:
            logger.info(
                f"Skipping {issue_key} — status '{new_status}' "
                "does not match any agent trigger"
            )
            return {
                "status": "skipped",
                "issue_key": issue_key,
                "reason": f"Status '{new_status}' matches no active agent trigger",
            }

        # ── Duplicate guard (only for ReqClarify — others allow re-runs) ──
        if matched_agent == "ReqClarify" and self.state_tracker.is_processed(issue_key):
            logger.info(f"Skipping {issue_key} — already processed by ReqClarify")
            return {
                "status": "skipped",
                "issue_key": issue_key,
                "reason": "Already processed",
            }

        # ── Mark ReqClarify tickets immediately to prevent race condition ──
        if matched_agent == "ReqClarify":
            self.state_tracker.mark_processing(issue_key)
            logger.debug(f"Marked {issue_key} as 'processing'")

        # ── Dispatch to correct agent ─────────────────────────────
        if matched_agent == "ReqClarify":
            background_tasks.add_task(self._run_analysis, issue_key)
            logger.info(f"[ReqClarify] Analysis queued for {issue_key}")

        elif matched_agent == "CodeGuard":
            background_tasks.add_task(self._run_code_guard, issue_key)
            logger.info(f"[CodeGuard] Review queued for {issue_key}")

        elif matched_agent == "TestGen":
            # Both test agents fire in parallel
            if self.settings.enable_unit_test_gen:
                background_tasks.add_task(self._run_unit_test_gen, issue_key)
                logger.info(f"[UnitTestGen] Test generation queued for {issue_key}")
            if self.settings.enable_functional_test_gen:
                background_tasks.add_task(self._run_functional_test_gen, issue_key)
                logger.info(f"[FunctionalTestGen] Test generation queued for {issue_key}")

        elif matched_agent == "ReleaseGuard":
            background_tasks.add_task(self._run_release_guard, issue_key)
            logger.info(f"[ReleaseGuard] Validation queued for {issue_key}")

        return {
            "status": "accepted",
            "issue_key": issue_key,
            "agent": matched_agent,
            "message": f"{matched_agent} queued — result will appear as JIRA comment",
        }

    def manual_analyze(self, issue_key: str) -> Dict[str, Any]:
        """
        Synchronous analysis triggered by POST /analyze.

        Bypasses the duplicate guard so analysts can re-trigger analysis.
        Runs synchronously (caller waits) because this is an explicit
        manual action, not a webhook (no timeout concern).

        Parameters
        ----------
        issue_key : str
            JIRA issue key (e.g. "KAN-1").

        Returns
        -------
        dict
            Full analysis result including JIRA comment ID.
        """
        logger.info(f"Manual analysis requested for {issue_key}")

        # Clear processed state so re-analysis is allowed
        if self.state_tracker.is_processed(issue_key):
            logger.info(f"Clearing existing state for {issue_key} (manual re-run)")
            tickets = self.state_tracker.state.get("tickets", {})
            tickets.pop(issue_key, None)
            self.state_tracker._save_state()

        return self.analyzer.analyze_ticket(issue_key)

    # ── Internal ──────────────────────────────────────────────

    def _run_analysis(self, issue_key: str) -> None:
        """Background task: runs full enhanced gap analysis (ReqClarify)."""
        try:
            logger.info(f"[BG] Starting enhanced analysis for {issue_key}")
            result = self.analyzer.analyze_ticket(issue_key)
            if result["success"]:
                logger.info(
                    f"[BG] Analysis complete for {issue_key} "
                    f"(RARA evidence: {result.get('rara_evidence_count', 0)}, "
                    f"GNN predictions: {result.get('gnn_predictions_count', 0)})"
                )
            else:
                logger.error(
                    f"[BG] Analysis failed for {issue_key}: {result.get('error')}"
                )
        except Exception as exc:
            logger.error(f"[BG] Unhandled error for {issue_key}: {exc}", exc_info=True)

    def _run_code_guard(self, issue_key: str) -> None:
        """Background task: AST-GNN code review (CodeGuard)."""
        try:
            logger.info(f"[BG-CodeGuard] Starting code review for {issue_key}")
            result = _get_code_guard().review(issue_key)
            verdict = result.get("verdict", "UNKNOWN")
            logger.info(f"[BG-CodeGuard] Review complete for {issue_key}: {verdict}")
        except Exception as exc:
            logger.error(f"[BG-CodeGuard] Error for {issue_key}: {exc}", exc_info=True)

    def _run_unit_test_gen(self, issue_key: str) -> None:
        """Background task: AC-Code bipartite graph unit test generation."""
        try:
            logger.info(f"[BG-UnitTestGen] Starting for {issue_key}")
            result = _get_unit_test_gen().generate(issue_key)
            count = len(result.get("test_cases", []))
            logger.info(f"[BG-UnitTestGen] Complete for {issue_key}: {count} tests")
        except Exception as exc:
            logger.error(f"[BG-UnitTestGen] Error for {issue_key}: {exc}", exc_info=True)

    def _run_functional_test_gen(self, issue_key: str) -> None:
        """Background task: Scenario DAG + VGAE BDD scenario generation."""
        try:
            logger.info(f"[BG-FunctionalTestGen] Starting for {issue_key}")
            result = _get_functional_test_gen().generate(issue_key)
            count = len(result.get("scenarios", []))
            logger.info(f"[BG-FunctionalTestGen] Complete for {issue_key}: {count} scenarios")
        except Exception as exc:
            logger.error(
                f"[BG-FunctionalTestGen] Error for {issue_key}: {exc}", exc_info=True
            )

    def _run_release_guard(self, issue_key: str) -> None:
        """Background task: SDLC Graph GNN release validation."""
        try:
            logger.info(f"[BG-ReleaseGuard] Starting validation for {issue_key}")
            result = _get_release_guard().validate(issue_key)
            verdict = result.get("verdict", "UNKNOWN")
            logger.info(f"[BG-ReleaseGuard] Validation complete for {issue_key}: {verdict}")
        except Exception as exc:
            logger.error(
                f"[BG-ReleaseGuard] Error for {issue_key}: {exc}", exc_info=True
            )


# ── Singleton ──────────────────────────────────────────────────

_processor: Optional[WebhookProcessor] = None


def get_webhook_processor() -> WebhookProcessor:
    global _processor
    if _processor is None:
        _processor = WebhookProcessor()
    return _processor