"""
RARA Engine: Retrieval-Augmented Requirements Analysis
======================================================

The RARA engine (Retrieval-Augmented Requirements Analysis) enriches the
LLM gap-analysis prompt with similar historical tickets retrieved from the
hybrid ticket store.  This grounds the LLM's analysis in project-specific
evidence rather than relying solely on parametric knowledge.

Design follows the RAG pattern of Lewis et al. [1] but adapted for the
software requirements domain:

  1. Encode incoming ticket as a dense query vector.
  2. Retrieve K most similar historical tickets (hybrid RRF, see ticket_store).
  3. Rerank using learned LTR weights + ticket priors (see feedback_reranker).
  4. Format retrieved evidence into the LLM prompt as few-shot examples.
  5. After analysis, index the new ticket into the store for future retrieval.

The evidence-augmented prompt construction is inspired by the In-Context
Learning (ICL) paradigm [2], where retrieved examples serve as implicit
demonstrations for the LLM, improving both quality and calibration of
gap identification.

Academic References
-------------------
[1] Lewis, P., et al. (2020). Retrieval-augmented generation for
    knowledge-intensive NLP tasks. NeurIPS 2020.
    https://arxiv.org/abs/2005.11401

[2] Dong, Q., et al. (2022). A survey for in-context learning.
    arXiv:2301.00234. https://arxiv.org/abs/2301.00234

[3] Shi, F., et al. (2023). Large language models can be easily distracted
    by irrelevant context. ICML 2023. https://arxiv.org/abs/2302.00093
    → Motivates retrieving only high-confidence examples (rrf_score threshold).

[4] Guu, K., et al. (2020). REALM: Retrieval-augmented language model
    pre-training. ICML 2020. https://arxiv.org/abs/2002.08909
    Conceptual grounding for retrieval as a latent variable over evidence.

Author: Research Enhancement Layer — M.Tech Project
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from retrieval.ticket_store import get_ticket_store
from retrieval.feedback_reranker import get_feedback_manager

logger = logging.getLogger(__name__)

# Minimum RRF score threshold — prevents injecting noisy/irrelevant
# evidence into the prompt (motivated by Shi et al. [3]).
MIN_RRF_SCORE: float = 0.005
MAX_EVIDENCE_TICKETS: int = 3          # Top-K examples injected into prompt
MAX_EVIDENCE_TEXT_LEN: int = 400       # Truncate each evidence snippet


class RARAEngine:
    """
    Retrieval-Augmented Requirements Analysis engine.

    Responsibilities
    ----------------
    1. Retrieve similar historical tickets as evidence.
    2. Rerank evidence using feedback-learned weights.
    3. Augment LLM analysis prompts with retrieved evidence.
    4. Index analysed tickets after processing.
    5. Accept validated gap metadata for indexing.

    Parameters
    ----------
    top_k : int
        Number of evidence tickets to inject into the prompt.
    min_rrf_score : float
        Minimum RRF score below which evidence is not injected [3].
    """

    def __init__(
        self,
        top_k: int = MAX_EVIDENCE_TICKETS,
        min_rrf_score: float = MIN_RRF_SCORE,
    ) -> None:
        self.top_k = top_k
        self.min_rrf_score = min_rrf_score
        self.store = get_ticket_store()
        self.feedback = get_feedback_manager()
        logger.info(
            f"RARAEngine initialised — store has {self.store.count()} tickets, "
            f"top_k={top_k}, min_rrf={min_rrf_score}"
        )

    # ── Main API ─────────────────────────────────────────────

    def build_augmented_prompt(
        self,
        issue_key: str,
        ticket_text: str,
        base_analysis_prompt: str,
    ) -> str:
        """
        Augment the base LLM analysis prompt with retrieved evidence.

        If no relevant historical tickets exist (cold start or new project),
        falls back gracefully to the original prompt unchanged.

        Parameters
        ----------
        issue_key : str
            JIRA key of the ticket being analysed.
        ticket_text : str
            Concatenated text representation of the incoming ticket.
        base_analysis_prompt : str
            The prompt produced by Prompts.format_gap_analysis(...).

        Returns
        -------
        str
            Augmented prompt string with evidence section prepended, or
            the original prompt if no evidence is available.
        """
        if self.store.count() == 0:
            logger.info(f"[RARA] No historical tickets — using base prompt for {issue_key}.")
            return base_analysis_prompt

        # Retrieve and rerank evidence
        candidates = self.store.retrieve(ticket_text, top_k=self.top_k * 2)
        # Remove the query ticket itself if it's in the store
        candidates = [c for c in candidates if c["issue_key"] != issue_key]

        if not candidates:
            return base_analysis_prompt

        # Apply feedback-learned reranking
        ranked = self.feedback.rerank(candidates)

        # Filter by minimum relevance score (Shi et al. [3])
        evidence_tickets = [
            c for c in ranked
            if c["rrf_score"] >= self.min_rrf_score
        ][: self.top_k]

        if not evidence_tickets:
            logger.info(f"[RARA] All candidates below min_rrf threshold for {issue_key}.")
            return base_analysis_prompt

        evidence_block = self._format_evidence_block(evidence_tickets)
        augmented = f"{evidence_block}\n\n---\n\n{base_analysis_prompt}"

        logger.info(
            f"[RARA] Augmented prompt with {len(evidence_tickets)} evidence "
            f"tickets for {issue_key}."
        )
        return augmented

    def index_ticket(
        self,
        issue_key: str,
        ticket_text: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Index a processed ticket into the hybrid store for future retrieval.

        Should be called after successful gap analysis, passing the
        analysis metadata (e.g., gap categories found, validated status).

        Parameters
        ----------
        issue_key : str
            JIRA ticket key.
        ticket_text : str
            Full text representation of the ticket.
        metadata : dict, optional
            Metadata to store (e.g., gap_categories, validated, priority).
        """
        self.store.upsert(
            issue_key=issue_key,
            text=ticket_text,
            metadata=metadata or {},
        )
        logger.info(f"[RARA] Indexed ticket {issue_key} into hybrid store.")

    def get_evidence_for_ticket(
        self,
        ticket_text: str,
        issue_key: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Return raw ranked evidence list without prompt augmentation.
        Useful for API inspection and debugging.
        """
        candidates = self.store.retrieve(ticket_text, top_k=self.top_k * 2)
        if issue_key:
            candidates = [c for c in candidates if c["issue_key"] != issue_key]
        return self.feedback.rerank(candidates)[: self.top_k]

    # ── Internal helpers ──────────────────────────────────────

    def _format_evidence_block(
        self, evidence_tickets: List[Dict[str, Any]]
    ) -> str:
        """
        Format retrieved evidence tickets as a structured few-shot block
        to be prepended to the LLM analysis prompt.

        The block explicitly labels each example as *historical evidence*
        so the LLM can calibrate its analysis accordingly (ICL framing [2]).
        """
        lines = [
            "## 📚 RARA — Retrieved Historical Evidence\n",
            "The following similar historical tickets have been retrieved from your "
            "project's knowledge base. These are **real past tickets** where requirement "
            "gaps were identified. Use them to calibrate your analysis of the current ticket.\n",
        ]

        for rank, ticket in enumerate(evidence_tickets, start=1):
            meta = ticket.get("metadata", {})
            text_preview = ticket["text"][:MAX_EVIDENCE_TEXT_LEN]
            if len(ticket["text"]) > MAX_EVIDENCE_TEXT_LEN:
                text_preview += "..."

            validated_gaps = meta.get("validated_gaps", "Not available")
            sim_pct = round(ticket.get("reranked_score", ticket.get("rrf_score", 0)) * 100, 1)

            lines.append(
                f"### Evidence [{rank}] — {ticket['issue_key']}  "
                f"*(relevance: {sim_pct}%)*\n"
                f"**Ticket text**: {text_preview}\n"
                f"**Known gaps in this ticket**: {validated_gaps}\n"
            )

        lines.append(
            "\n> ⚠️ Use the above only as *context clues* — do NOT copy gaps "
            "verbatim. Identify gaps specific to the current ticket below.\n"
        )
        return "\n".join(lines)


# ── Singleton ─────────────────────────────────────────────────

_rara_engine: Optional[RARAEngine] = None


def get_rara_engine() -> RARAEngine:
    global _rara_engine
    if _rara_engine is None:
        _rara_engine = RARAEngine()
    return _rara_engine
