"""
Feedback API Endpoints
======================

Provides REST endpoints for BAs and developers to submit relevance feedback
on gap analysis results.  Feedback signals are consumed by the Online LTR
reranker (FeedbackManager) to progressively improve retrieval quality.

The feedback loop implements a lightweight RLHF-style signal pipeline [1]:
  Human label → FeedbackRecord → Online SGD weight update → Better retrieval

Endpoints
---------
POST /feedback/gap
    Submit relevance feedback for a specific gap finding.

GET /feedback/stats
    Return current learning statistics (weights, n_updates, etc.).

POST /feedback/retrain-gnn
    Trigger GNN retraining with updated graph (admin endpoint).

GET /feedback/graph-stats
    Return requirement graph statistics.

Academic Reference
------------------
[1] Christiano, P., et al. (2017). Deep reinforcement learning from human
    preferences. NeurIPS 2017. https://arxiv.org/abs/1706.03741

Author: Research Enhancement Layer — M.Tech Project
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from retrieval.feedback_reranker import FeedbackRecord, get_feedback_manager
from graph.gap_predictor import get_gnn_gap_predictor
from graph.requirement_graph import get_requirement_graph
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/feedback", tags=["feedback"])


# ─────────────────────────────────────────────────────────────
#  Request / Response schemas
# ─────────────────────────────────────────────────────────────

class GapFeedbackRequest(BaseModel):
    """
    Feedback payload for a single gap finding.

    Fields
    ------
    issue_key : str
        The JIRA ticket that was analysed.
    gap_category : str
        Category of the gap (functional / technical / data /
        edge_cases / security / dependencies / testing).
    relevant : bool
        True = gap is valid and actionable; False = false positive.
    source_ticket : str, optional
        If the gap was inspired by a retrieved historical ticket, provide
        its key here.  This enables per-source attribution in the prior.
    retrieved_by : str
        Retrieval method that surfaced the source ticket
        ('dense', 'bm25', 'hybrid', 'gnn', 'direct').
    dense_score : float
        Dense similarity score of source ticket at retrieval time (0-1).
    bm25_score : float
        BM25 score of source ticket at retrieval time (0-1, normalised).
    """
    issue_key: str = Field(..., description="JIRA ticket key")
    gap_category: str = Field(..., description="Gap category")
    relevant: bool = Field(..., description="Is this gap valid?")
    source_ticket: Optional[str] = Field(None, description="Retrieved source ticket")
    retrieved_by: str = Field("direct", description="Retrieval method")
    dense_score: float = Field(0.5, ge=0.0, le=1.0)
    bm25_score: float = Field(0.5, ge=0.0, le=1.0)


class GapFeedbackResponse(BaseModel):
    status: str
    issue_key: str
    message: str
    learning_stats: Dict[str, Any]


class GNNRetrainRequest(BaseModel):
    force: bool = Field(False, description="Force retrain even if checkpoint exists")


# ─────────────────────────────────────────────────────────────
#  Endpoints
# ─────────────────────────────────────────────────────────────

@router.post("/gap", response_model=GapFeedbackResponse)
async def submit_gap_feedback(payload: GapFeedbackRequest) -> GapFeedbackResponse:
    """
    Submit relevance feedback for a gap analysis finding.

    This endpoint triggers an online SGD weight update in the LTR reranker,
    improving future retrieval quality for similar tickets.

    The update is O(1) — synchronous, no background task needed.
    """
    logger.info(
        f"Feedback received: issue={payload.issue_key}, "
        f"category={payload.gap_category}, relevant={payload.relevant}"
    )

    try:
        feedback_mgr = get_feedback_manager()

        record = FeedbackRecord(
            issue_key=payload.issue_key,
            gap_category=payload.gap_category,
            relevant=payload.relevant,
            retrieved_by=payload.retrieved_by,
            source_ticket=payload.source_ticket,
        )

        feedback_mgr.submit_feedback(
            record=record,
            dense_score=payload.dense_score,
            bm25_score=payload.bm25_score,
        )

        stats = feedback_mgr.get_learning_stats()

        return GapFeedbackResponse(
            status="accepted",
            issue_key=payload.issue_key,
            message=(
                f"Feedback recorded. LTR model updated "
                f"(n_updates={stats['n_feedback_updates']})."
            ),
            learning_stats=stats,
        )

    except Exception as exc:
        logger.error(f"Feedback submission failed: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Feedback failed: {exc}")


@router.get("/stats")
async def get_feedback_stats() -> Dict[str, Any]:
    """
    Return current learning statistics for the LTR feedback system.

    Useful for monitoring convergence of the online reranker and for
    ablation analysis in research evaluations.
    """
    try:
        feedback_mgr = get_feedback_manager()
        stats = feedback_mgr.get_learning_stats()
        return {
            "status": "ok",
            "rara_learning_stats": stats,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/retrain-gnn")
async def retrain_gnn(
    payload: GNNRetrainRequest,
    background_tasks: BackgroundTasks,
) -> Dict[str, Any]:
    """
    Trigger VGAE retraining on the current requirements graph.

    Retraining runs as a background task to avoid blocking the response.
    Check /feedback/graph-stats for training status.

    Note: Only necessary when a significant number of new tickets have
    been added to the graph since the last training run.
    """
    graph = get_requirement_graph()
    n_nodes = graph.node_count()

    if n_nodes < 5:
        return {
            "status": "skipped",
            "reason": f"Graph has only {n_nodes} nodes (minimum 5 required for GNN).",
            "n_nodes": n_nodes,
        }

    predictor = get_gnn_gap_predictor()

    background_tasks.add_task(
        predictor.ensure_model_trained,
        force_retrain=payload.force,
    )

    return {
        "status": "training_started",
        "message": "VGAE retraining started in background.",
        "n_nodes": n_nodes,
        "n_edges": graph.edge_count(),
    }


@router.get("/graph-stats")
async def get_graph_stats() -> Dict[str, Any]:
    """
    Return statistics about the requirements dependency graph.

    Includes node count, edge count, and model training status.
    """
    try:
        graph = get_requirement_graph()
        predictor = get_gnn_gap_predictor()
        checkpoint_exists = (
            predictor.persist_dir / "vgae_best.pt"
        ).exists()

        return {
            "status": "ok",
            "graph": {
                "n_nodes": graph.node_count(),
                "n_edges": graph.edge_count(),
            },
            "gnn": {
                "model_trained": checkpoint_exists,
                "min_nodes_for_gnn": 5,
                "mode": "gnn" if checkpoint_exists else "heuristic_fallback",
            },
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
