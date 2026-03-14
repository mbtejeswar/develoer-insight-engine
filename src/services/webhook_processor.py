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
            f"WebhookProcessor ready — trigger status: '{self.settings.trigger_status}'"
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

        # ── Status gate: only process configured trigger status ──
        trigger = self.settings.trigger_status.strip().lower()
        if new_status.strip().lower() != trigger:
            logger.info(
                f"Skipping {issue_key} — status '{new_status}' "
                f"does not match trigger '{self.settings.trigger_status}'"
            )
            return {
                "status": "skipped",
                "issue_key": issue_key,
                "reason": f"Status '{new_status}' is not trigger status",
            }

        # ── Duplicate guard ──────────────────────────────────────
        if self.state_tracker.is_processed(issue_key):
            logger.info(f"Skipping {issue_key} — already processed")
            return {
                "status": "skipped",
                "issue_key": issue_key,
                "reason": "Already processed",
            }

        # ── Mark as processing IMMEDIATELY to prevent race condition ──
        # This must happen before queuing the background task to prevent
        # duplicate webhooks from triggering multiple analyses
        self.state_tracker.mark_processing(issue_key)
        logger.debug(f"Marked {issue_key} as 'processing'")

        # ── Dispatch analysis as background task ─────────────────
        # Returns immediately; JIRA won't timeout.
        background_tasks.add_task(self._run_analysis, issue_key)
        logger.info(f"Analysis queued for {issue_key}")

        return {
            "status": "accepted",
            "issue_key": issue_key,
            "message": "Analysis queued — result will appear as JIRA comment",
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
        """Background task: runs full enhanced gap analysis."""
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


# ── Singleton ──────────────────────────────────────────────────

_processor: Optional[WebhookProcessor] = None


def get_webhook_processor() -> WebhookProcessor:
    global _processor
    if _processor is None:
        _processor = WebhookProcessor()
    return _processor