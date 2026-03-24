"""
ReleaseGuard — Pre-Production Release Validation Agent (Release Phase)
=======================================================================
Triggered when a JIRA ticket transitions to the release_guard_trigger_status.

Novel Algorithm: Cross-Phase SDLC Knowledge Graph + GNN Release Risk Classifier
  1. Extract SDLC subgraph for this ticket (ALL prior agent outputs)
  2. Run 5 deterministic audit checks (weighted scorecard)
  3. SDLCGraphClassifier (GNN) reads cross-phase graph → P(GREEN/AMBER/RED)
  4. Blend deterministic + GNN scores (0.6 + 0.4 when GNN is trained)
  5. Attention weights identify which SDLC phase caused the risk
  6. Explainable verdict posted to JIRA with per-dimension breakdown
  7. Add RELEASE node to SDLC Knowledge Graph (closes the lifecycle loop)

Research contribution: Cross-phase GNN classifier outperforms single-phase
checklists by leveraging requirement gaps, BRD quality, code violations,
and test coverage in a unified graph-based prediction.
"""

from datetime import datetime
from typing import Any, Dict, Optional

from config.settings import get_settings
from jira_integration.client import get_jira_client
from services.release_validation_service import get_release_validation_service
from graph.sdlc_knowledge_graph import get_sdlc_knowledge_graph
from utils.logger import get_logger

logger = get_logger(__name__)

LABEL_GREEN = "release-approved"
LABEL_AMBER = "release-amber"
LABEL_RED = "release-blocked"


class ReleaseGuard:
    """
    ReleaseGuard agent: cross-phase SDLC graph release validation.

    Triggered by: JIRA status → settings.release_guard_trigger_status
                  (default "Pre-Production")
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.jira_client = get_jira_client()
        self.validation_service = get_release_validation_service()
        self.sdlc_graph = get_sdlc_knowledge_graph()
        logger.info(
            f"[ReleaseGuard] Initialised "
            f"(trigger={self.settings.release_guard_trigger_status}, "
            f"enabled={self.settings.enable_release_guard})"
        )

    def validate(self, issue_key: str) -> Dict[str, Any]:
        """
        Run full release validation for a JIRA ticket.

        Returns result dict with verdict, scores, audit breakdown.
        """
        logger.info(f"[ReleaseGuard] Starting validation for {issue_key}")

        result: Dict[str, Any] = {
            "issue_key": issue_key,
            "success": False,
            "verdict": "RED",
            "timestamp": None,
            "error": None,
        }

        if not self.settings.enable_release_guard:
            result["error"] = "ReleaseGuard is disabled in settings"
            return result

        try:
            # Run validation (5 audits + GNN)
            validation_result = self.validation_service.validate(issue_key)
            result.update(validation_result)

            verdict = validation_result.get("verdict", "RED")
            final_score = validation_result.get("final_score", 0.0)

            # Add RELEASE node to SDLC Knowledge Graph
            self.sdlc_graph.add_release_node(
                issue_key=issue_key,
                verdict=verdict,
                deterministic_score=validation_result.get("deterministic_score", 0.0),
                gnn_score=validation_result.get("gnn_score"),
                final_score=final_score,
                audit_results=validation_result.get("audit_results", {}),
            )

            # Optionally retrain GNN classifier if enough data
            self._maybe_retrain_gnn()

            # Post JIRA comment
            comment = self._build_jira_comment(issue_key, validation_result)
            self.jira_client.add_comment(issue_key, comment)

            # Apply JIRA label
            label_map = {"GREEN": LABEL_GREEN, "AMBER": LABEL_AMBER, "RED": LABEL_RED}
            label = label_map.get(verdict, LABEL_RED)
            try:
                existing = self.jira_client.get_labels(issue_key)
                new_labels = list(set(existing) - {LABEL_GREEN, LABEL_AMBER, LABEL_RED} | {label})
                self.jira_client.update_labels(issue_key, new_labels)
            except Exception as exc:
                logger.warning(f"[ReleaseGuard] Label update failed: {exc}")

            # Escalate on AMBER / RED
            if verdict in ("AMBER", "RED"):
                self._escalate(issue_key, verdict, validation_result)

            result["success"] = True
            result["timestamp"] = datetime.now().isoformat()
            logger.info(
                f"[ReleaseGuard] Validation complete for {issue_key}: "
                f"{verdict} (score={final_score:.3f})"
            )

        except Exception as exc:
            logger.error(
                f"[ReleaseGuard] Validation failed for {issue_key}: {exc}",
                exc_info=True,
            )
            result["error"] = str(exc)

        return result

    def _build_jira_comment(
        self, issue_key: str, validation_result: Dict[str, Any]
    ) -> str:
        """Build structured JIRA comment with full audit breakdown."""
        verdict = validation_result.get("verdict", "RED")
        final_score = validation_result.get("final_score", 0.0)
        det_score = validation_result.get("deterministic_score", 0.0)
        gnn_score = validation_result.get("gnn_score")
        audit_results = validation_result.get("audit_results", {})
        gnn_explanation = validation_result.get("gnn_explanation", {})
        recommendations = validation_result.get("recommendations", [])

        verdict_icon = {"GREEN": "✅", "AMBER": "⚠️", "RED": "❌"}.get(verdict, "❓")

        lines = [
            f"h3. {verdict_icon} ReleaseGuard — {verdict}",
            "",
            f"*Cross-phase SDLC Knowledge Graph + GNN Release Risk Classifier*",
            f"* *Verdict*: *{verdict}*",
            f"* *Final Score*: {final_score:.1%} "
            f"(threshold: GREEN≥{self.settings.release_guard_green_threshold:.0%}, "
            f"AMBER≥{self.settings.release_guard_amber_threshold:.0%})",
            f"* *Deterministic Score*: {det_score:.1%}",
        ]

        if gnn_score is not None:
            lines.append(f"* *GNN Score (P_GREEN)*: {gnn_score:.1%}")
        else:
            lines.append("* *GNN Score*: not available (insufficient training data)")

        lines += ["", "h4. Audit Dimension Breakdown", "||Dimension||Score||Weight||Status||Details||"]

        dim_labels = {
            "jira_audit": ("JIRA Audit", "20%"),
            "document_audit": ("Document Audit", "20%"),
            "bitbucket_audit": ("Bitbucket Audit", "25%"),
            "test_evidence": ("Test Evidence", "20%"),
            "security_review": ("Security Review", "15%"),
        }
        for dim, (label, weight) in dim_labels.items():
            audit = audit_results.get(dim, {})
            score = audit.get("score", 0)
            passed = audit.get("passed", False)
            status_icon = "✅" if passed else "❌"
            details = audit.get("details", "")
            lines.append(
                f"|{label}|{score:.0%}|{weight}|{status_icon}|{details}|"
            )

        lines.append("")

        # GNN explainability
        if gnn_explanation:
            lines += [
                "h4. GNN Phase Attention (Risk Attribution)",
                "_Attention weights show which SDLC phase most influenced the prediction:_",
                "",
            ]
            sorted_phases = sorted(
                gnn_explanation.items(), key=lambda x: x[1], reverse=True
            )
            for phase, weight in sorted_phases:
                bar = "█" * int(weight * 10) + "░" * (10 - int(weight * 10))
                lines.append(f"* {phase}: {bar} {weight:.2f}")
            lines.append("")

        # Lifecycle completeness
        lifecycle = self.sdlc_graph.get_lifecycle_summary(issue_key)
        phases = lifecycle.get("phases", {})
        lines += [
            "h4. SDLC Lifecycle Status",
            f"* Requirement Analysis: {'✅' if phases.get('requirement_analyzed') else '⬜'}",
            f"* BRD Generated: {'✅' if phases.get('brd_generated') else '⬜'}",
            f"* Code Reviewed: {'✅' if phases.get('code_reviewed') else '⬜'}",
            f"* Tests Generated: {'✅' if phases.get('tests_generated') else '⬜'}",
            f"* Release Validated: ✅ (this check)",
            "",
        ]

        # Recommendations
        if recommendations:
            lines += ["h4. Recommendations to Achieve GREEN"]
            for rec in recommendations:
                lines.append(f"* {rec}")
            lines.append("")

        # Next steps
        if verdict == "GREEN":
            lines += [
                "h4. ✅ Release Approved",
                "* All quality gates passed",
                "* Proceed to Production deployment",
                "* Update ticket status to *Production*",
            ]
        elif verdict == "AMBER":
            lines += [
                "h4. ⚠️ Release Conditional",
                "* Minor issues detected — Tech Lead review recommended",
                "* Address recommendations above before deploying",
                "* Re-run validation: `POST /release-guard/validate`",
            ]
        else:
            lines += [
                "h4. ❌ Release Blocked",
                "* Critical issues detected — do NOT deploy to Production",
                "* Resolve all issues and re-run: `POST /release-guard/validate`",
            ]

        return "\n".join(lines)

    def _escalate(
        self, issue_key: str, verdict: str, validation_result: Dict[str, Any]
    ) -> None:
        """Post escalation mention to QA Lead and/or Tech Lead."""
        qa_lead = self.settings.qa_lead_email
        tech_lead = self.settings.code_guard_tech_lead_email

        if not qa_lead and not tech_lead:
            return

        mentions = []
        if qa_lead:
            mentions.append(f"[{qa_lead}|mailto:{qa_lead}]")
        if tech_lead and verdict == "RED":
            mentions.append(f"[{tech_lead}|mailto:{tech_lead}]")

        score = validation_result.get("final_score", 0.0)
        icon = "⚠️" if verdict == "AMBER" else "🚨"
        msg = (
            f"h5. {icon} ReleaseGuard Escalation — {verdict}\n\n"
            f"Release validation for {issue_key} returned *{verdict}* "
            f"(score: {score:.1%}).\n\n"
            f"Escalation to: {', '.join(mentions)}\n\n"
            "Please review the detailed report above."
        )
        try:
            self.jira_client.add_comment(issue_key, msg)
        except Exception as exc:
            logger.warning(f"[ReleaseGuard] Escalation comment failed: {exc}")

    def _maybe_retrain_gnn(self) -> None:
        """
        Retrain SDLCGraphClassifier if enough new labelled data is available.
        Runs in a non-blocking way — failures are logged but not raised.
        """
        try:
            from graph.gnn_models import SDLCGraphClassifier, SDLCClassifierTrainer

            training_data = self.sdlc_graph.to_training_dataset(min_phases=3)
            if len(training_data) >= 10:
                model = SDLCGraphClassifier(in_channels=8)
                trainer = SDLCClassifierTrainer(
                    model=model, persist_dir="state/sdlc_knowledge_graph"
                )
                trainer.train(training_data)
                logger.info(
                    f"[ReleaseGuard] SDLCGraphClassifier retrained on "
                    f"{len(training_data)} samples"
                )
        except Exception as exc:
            logger.debug(f"[ReleaseGuard] GNN retraining skipped: {exc}")


# ── Singleton ──────────────────────────────────────────────────────────────
_release_guard: Optional[ReleaseGuard] = None


def get_release_guard() -> ReleaseGuard:
    global _release_guard
    if _release_guard is None:
        _release_guard = ReleaseGuard()
    return _release_guard
