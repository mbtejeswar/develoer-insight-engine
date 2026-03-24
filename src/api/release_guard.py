"""
ReleaseGuard API — /release-guard/* endpoints
"""

from typing import Optional
from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel

from agent.release_guard import get_release_guard
from config.settings import get_settings
from graph.sdlc_knowledge_graph import get_sdlc_knowledge_graph
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/release-guard", tags=["ReleaseGuard"])


class ValidateRequest(BaseModel):
    issue_key: str
    async_mode: bool = False


class ValidateResponse(BaseModel):
    success: bool
    issue_key: str
    verdict: Optional[str] = None
    final_score: Optional[float] = None
    deterministic_score: Optional[float] = None
    gnn_score: Optional[float] = None
    timestamp: Optional[str] = None
    error: Optional[str] = None
    message: Optional[str] = None


@router.post("/validate", response_model=ValidateResponse)
async def validate_endpoint(
    request: ValidateRequest,
    background_tasks: BackgroundTasks,
):
    """
    Run ReleaseGuard validation for a JIRA ticket.

    Executes the 5-dimension audit + SDLC Graph GNN classifier.
    Posts a detailed readiness report as a JIRA comment.

    - **async_mode=false** (default): runs synchronously, returns verdict
    - **async_mode=true**: queues as background task, returns immediately
    """
    agent = get_release_guard()

    if request.async_mode:
        background_tasks.add_task(agent.validate, request.issue_key)
        return ValidateResponse(
            success=True,
            issue_key=request.issue_key,
            message="Release validation queued — result will appear as JIRA comment",
        )

    result = agent.validate(request.issue_key)
    return ValidateResponse(
        success=result.get("success", False),
        issue_key=request.issue_key,
        verdict=result.get("verdict"),
        final_score=result.get("final_score"),
        deterministic_score=result.get("deterministic_score"),
        gnn_score=result.get("gnn_score"),
        timestamp=result.get("timestamp"),
        error=result.get("error"),
    )


@router.get("/stats")
async def stats_endpoint():
    """Return ReleaseGuard agent statistics and SDLC graph release history."""
    settings = get_settings()
    sdlc_graph = get_sdlc_knowledge_graph()
    graph_stats = sdlc_graph.get_stats()

    return {
        "agent": "ReleaseGuard",
        "enabled": settings.enable_release_guard,
        "trigger_status": settings.release_guard_trigger_status,
        "thresholds": {
            "green": settings.release_guard_green_threshold,
            "amber": settings.release_guard_amber_threshold,
            "red": f"< {settings.release_guard_amber_threshold}",
        },
        "tickets_validated": graph_stats.get("tickets_with_release", 0),
        "verdicts": graph_stats.get("release_verdicts", {}),
        "algorithms": [
            "5-dimension weighted audit scorecard",
            "Bitbucket PR audit (merged, branch naming, open comments)",
            "SDLC Knowledge Graph cross-phase subgraph extraction",
            "SDLCGraphClassifier GNN (3-class: GREEN/AMBER/RED)",
            "GNN attention explainability (per-phase risk attribution)",
            "LLM 2-pass security review (self-reflection)",
        ],
        "gnn_training_samples": len(sdlc_graph.to_training_dataset(min_phases=3)),
        "sdlc_graph_stats": graph_stats,
    }


@router.post("/retrain-gnn")
async def retrain_gnn_endpoint():
    """
    Manually trigger retraining of the SDLCGraphClassifier.

    The classifier is also automatically retrained after each GREEN/AMBER/RED
    verdict when >= 10 labelled tickets are available.
    """
    try:
        from graph.gnn_models import SDLCGraphClassifier, SDLCClassifierTrainer
        from graph.sdlc_knowledge_graph import get_sdlc_knowledge_graph

        sdlc_graph = get_sdlc_knowledge_graph()
        training_data = sdlc_graph.to_training_dataset(min_phases=3)

        if len(training_data) < 5:
            return {
                "success": False,
                "message": (
                    f"Insufficient training data: {len(training_data)} samples "
                    "(need at least 5 tickets with complete SDLC lifecycles)"
                ),
            }

        model = SDLCGraphClassifier(in_channels=8)
        trainer = SDLCClassifierTrainer(
            model=model, persist_dir="state/sdlc_knowledge_graph"
        )
        history = trainer.train(training_data)

        return {
            "success": True,
            "training_samples": len(training_data),
            "final_accuracy": (
                history.get("accuracy", [0])[-1] if history.get("accuracy") else 0
            ),
            "message": "SDLCGraphClassifier retrained and saved",
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}
