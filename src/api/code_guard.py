"""
CodeGuard API — /code-guard/* endpoints
"""

from typing import Optional
from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel

from agent.code_guard import get_code_guard
from config.settings import get_settings
from utils.logger import get_logger
from graph.sdlc_knowledge_graph import get_sdlc_knowledge_graph

logger = get_logger(__name__)
router = APIRouter(prefix="/code-guard", tags=["CodeGuard"])


class ReviewRequest(BaseModel):
    issue_key: str
    async_mode: bool = False


class ReviewResponse(BaseModel):
    success: bool
    issue_key: str
    verdict: Optional[str] = None
    violation_ratio: Optional[float] = None
    issues_count: Optional[int] = None
    timestamp: Optional[str] = None
    error: Optional[str] = None
    message: Optional[str] = None


@router.post("/review", response_model=ReviewResponse)
async def review_endpoint(
    request: ReviewRequest,
    background_tasks: BackgroundTasks,
):
    """
    Trigger CodeGuard code review for a JIRA ticket.

    Runs the AST-GNN three-tier review pipeline and posts the result
    as a JIRA comment.

    - **async_mode=false** (default): runs synchronously, returns full result
    - **async_mode=true**: queues as background task, returns immediately
    """
    agent = get_code_guard()

    if request.async_mode:
        background_tasks.add_task(agent.review, request.issue_key)
        return ReviewResponse(
            success=True,
            issue_key=request.issue_key,
            message="Code review queued — result will appear as JIRA comment",
        )

    result = agent.review(request.issue_key)
    return ReviewResponse(
        success=result.get("success", False),
        issue_key=request.issue_key,
        verdict=result.get("verdict"),
        violation_ratio=result.get("violation_ratio"),
        issues_count=len(result.get("issues", [])),
        timestamp=result.get("timestamp"),
        error=result.get("error"),
    )


@router.get("/stats")
async def stats_endpoint():
    """Return CodeGuard agent statistics."""
    settings = get_settings()
    sdlc_graph = get_sdlc_knowledge_graph()

    # Count code review nodes in SDLC graph
    graph_stats = sdlc_graph.get_stats()
    code_nodes = graph_stats.get("node_type_distribution", {}).get("CODE_ENTITY", 0)

    return {
        "agent": "CodeGuard",
        "enabled": settings.enable_code_guard,
        "trigger_status": settings.code_guard_trigger_status,
        "sla_hours": settings.code_guard_sla_hours,
        "bitbucket_enabled": bool(settings.bitbucket_workspace),
        "tickets_reviewed": code_nodes,
        "algorithms": [
            "Tier 1: AST-based Code Entity Graph construction",
            "Tier 2: CodeEntityGNN node-level anomaly detection",
            "Tier 3: BRDHistorian NAMING_PATTERN retrieval",
            "Tier 4: LLM self-reflection (2-pass) review",
        ],
        "sdlc_graph_nodes": graph_stats.get("total_nodes", 0),
    }
