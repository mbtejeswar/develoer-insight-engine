"""
Enhanced Gap Analyzer Service
==============================

Orchestrates the full requirement gap analysis pipeline, integrating:

  1. **RARA** (Retrieval-Augmented Requirements Analysis) [1]
     Augments the LLM prompt with similar historical tickets retrieved
     via hybrid dense+sparse retrieval with feedback-learned reranking.

  2. **GNN Dependency Gap Detection** [2]
     Predicts missing dependency edges in the requirements graph using
     a trained Variational Graph Autoencoder (VGAE).

  3. **Base LLM Analysis** (existing Groq/Llama layer)
     Produces text-based gap analysis using the augmented prompt.

The combined output is structurally richer than a pure LLM approach:
  - RARA: evidence-grounded gaps (fewer hallucinations, project-specific)
  - GNN:  structural dependency gaps (invisible to text-based analysis)
  - LLM:  semantic/contextual gaps (missing requirements, edge cases)

Pipeline
--------
Ticket → [Graph Indexing] → [RARA Retrieval + Reranking]
       → [Prompt Augmentation] → [LLM Analysis]
       → [GNN Link Prediction] → [Combined Report] → JIRA Comment

Academic References
-------------------
[1] Lewis, P., et al. (2020). Retrieval-augmented generation for
    knowledge-intensive NLP tasks. NeurIPS 2020.
    https://arxiv.org/abs/2005.11401

[2] Kipf, T. N., & Welling, M. (2016). Variational graph auto-encoders.
    NIPS Workshop on Bayesian Deep Learning.
    https://arxiv.org/abs/1611.07308

Author: Research Enhancement Layer — M.Tech Project
"""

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

logger = get_logger(__name__)


def _build_ticket_text(fields: Dict[str, Any]) -> str:
    """
    Concatenate JIRA fields into a single text string for embedding.

    Ordering: summary > description > labels > components
    This order reflects information density: the summary is always
    present and most informative for semantic retrieval.
    """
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
    """
    Research-grade gap analyzer combining RARA + GNN + LLM.

    Compared to the base GapAnalyzer this class:
    - Maintains a persistent ticket knowledge base (ChromaDB + BM25)
    - Learns from BA/developer feedback to improve retrieval over time
    - Builds a requirements dependency graph for structural gap detection
    - Supplements LLM output with graph-predicted missing dependencies

    Parameters
    ----------
    enable_rara : bool
        Enable RARA retrieval augmentation (default: True).
    enable_gnn : bool
        Enable GNN dependency gap prediction (default: True).
    """

    def __init__(
        self,
        enable_rara: bool = True,
        enable_gnn: bool = True,
    ) -> None:
        self.jira_client = get_jira_client()
        self.llm = get_llm()
        self.state_tracker = get_state_tracker()
        self.enable_rara = enable_rara
        self.enable_gnn = enable_gnn

        # Lazily initialise research components
        self._rara = get_rara_engine() if enable_rara else None
        self._graph = get_requirement_graph() if enable_gnn else None
        self._gnn = get_gnn_gap_predictor() if enable_gnn else None

        logger.info(
            f"EnhancedGapAnalyzer initialised "
            f"(RARA={'ON' if enable_rara else 'OFF'}, "
            f"GNN={'ON' if enable_gnn else 'OFF'})"
        )

    # ── Main analysis entry point ─────────────────────────────

    def analyze_ticket(
        self, issue_key: str, jira_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Full enhanced gap analysis for a JIRA ticket.

        Returns
        -------
        dict with keys:
          issue_key, success, analysis, timestamp,
          jira_comment_id, rara_evidence_count,
          gnn_predictions_count, error
        """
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
            # ── Guard: already processed ─────────────────────
            if self.state_tracker.is_processed(issue_key):
                result["error"] = "Ticket already processed"
                return result

            # ── Step 1: Fetch from JIRA ───────────────────────
            logger.info(f"[Enhanced] Fetching {issue_key} from JIRA")
            issue_data = self.jira_client.get_issue(issue_key)
            fields = issue_data.get("fields", {})
            ticket_text = _build_ticket_text(fields)

            # ── Step 2: Index into graph (before LLM — so new  ─
            #            ticket is in graph for self-referential  ─
            #            GNN patterns in future runs)             ─
            if self.enable_gnn and self._graph is not None:
                self._index_into_graph(issue_key, fields, issue_data)

            # ── Step 3: Build base analysis prompt ───────────
            base_prompt = self._build_base_prompt(issue_key, fields)

            # ── Step 4: RARA — augment with retrieved evidence ─
            if self.enable_rara and self._rara is not None:
                augmented_prompt = self._rara.build_augmented_prompt(
                    issue_key=issue_key,
                    ticket_text=ticket_text,
                    base_analysis_prompt=base_prompt,
                )
                # Count how many evidence tickets were injected
                result["rara_evidence_count"] = augmented_prompt.count(
                    "### Evidence ["
                )
            else:
                augmented_prompt = base_prompt

            # ── Step 5: LLM analysis ──────────────────────────
            logger.info(f"[Enhanced] Invoking LLM for {issue_key}")
            llm_analysis = self.llm.invoke(
                prompt=augmented_prompt,
                system_prompt=Prompts.SYSTEM_PROMPT,
                max_tokens=3500,
                temperature=0.7,
            )

            # ── Step 6: GNN dependency gap section ───────────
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

            # ── Step 7: Compose final comment ─────────────────
            formatted_comment = self._compose_final_comment(
                issue_key=issue_key,
                llm_analysis=llm_analysis,
                timestamp=result["timestamp"],
                gnn_section=gnn_section,
                rara_evidence_count=result["rara_evidence_count"],
            )

            # ── Step 8: Post to JIRA ──────────────────────────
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
            result["success"] = True

            # ── Step 9: Index into RARA store (post-analysis) ─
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

            # ── Step 10: Mark completed ───────────────────────
            self.state_tracker.mark_completed(
                issue_key=issue_key,
                metadata={
                    "jira_comment_id": result["jira_comment_id"],
                    "rara_evidence_count": result["rara_evidence_count"],
                    "gnn_predictions_count": result["gnn_predictions_count"],
                },
            )
            logger.info(f"[Enhanced] Analysis complete for {issue_key}")

        except Exception as exc:
            msg = f"Enhanced analysis failed: {exc}"
            logger.error(msg, exc_info=True)
            result["error"] = msg
            try:
                self.state_tracker.mark_failed(issue_key, str(exc))
            except Exception:
                pass

        return result

    # ── Internal helpers ──────────────────────────────────────

    def _index_into_graph(
        self,
        issue_key: str,
        fields: Dict[str, Any],
        issue_data: Dict[str, Any],
    ) -> None:
        """Index ticket into the requirements dependency graph."""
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
        """Build the base (non-augmented) LLM analysis prompt."""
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

    def _compose_final_comment(
        self,
        issue_key: str,
        llm_analysis: str,
        timestamp: str,
        gnn_section: str,
        rara_evidence_count: int,
    ) -> str:
        """
        Compose the final JIRA comment from LLM output + GNN section.

        Appends a methodology footnote crediting both research components.
        """
        formatted_llm = Prompts.format_output(
            issue_key=issue_key,
            analysis_text=llm_analysis,
            timestamp=timestamp,
        )
        # Append GNN section if present
        if gnn_section:
            formatted_llm = formatted_llm + "\n" + gnn_section

        # Append methodology metadata
        methodology_note = (
            f"\n\n---\n"
            f"*🔬 Analysis methodology:*\n"
            f"- **LLM** (Llama 3.3 70B via Groq) — semantic gap analysis\n"
        )
        if rara_evidence_count > 0:
            methodology_note += (
                f"- **RARA** (Hybrid Dense+BM25 Retrieval + Online LTR) — "
                f"{rara_evidence_count} historical evidence ticket(s) retrieved  \n"
                f"  *(Lewis et al., NeurIPS 2020; Cormack et al., SIGIR 2009)*\n"
            )
        if gnn_section:
            methodology_note += (
                f"- **VGAE** (Variational Graph Autoencoder) — "
                f"structural dependency gap prediction  \n"
                f"  *(Kipf & Welling, NIPS Workshop 2016)*\n"
            )

        return formatted_llm + methodology_note


# ── Singleton ──────────────────────────────────────────────────

_enhanced_gap_analyzer: Optional[EnhancedGapAnalyzer] = None


def get_enhanced_gap_analyzer() -> EnhancedGapAnalyzer:
    global _enhanced_gap_analyzer
    if _enhanced_gap_analyzer is None:
        _enhanced_gap_analyzer = EnhancedGapAnalyzer()
    return _enhanced_gap_analyzer
