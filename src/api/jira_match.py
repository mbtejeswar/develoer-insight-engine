"""
JiraMatch API — Knowledge Reuse Assistant Endpoints
====================================================

REST endpoints for Module 3 (JiraMatch) of the Developer Insight Engine.

Endpoints
---------
POST /jira-match/search
    Main endpoint: find similar resolved tickets for an issue or free text.

GET  /jira-match/stats
    Knowledge base statistics (how many resolved tickets indexed).

POST /jira-match/index-resolved
    Manually index a resolved ticket (triggered by webhook or admin).

Author: Developer Insight Engine — M.Tech Project
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from services.jira_match_service import get_jira_match_service
from retrieval.jira_match_store import get_jira_match_store
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/jira-match", tags=["jira-match"])


# ─────────────────────────────────────────────────────────────
#  Request / Response schemas
# ─────────────────────────────────────────────────────────────

class JiraMatchSearchRequest(BaseModel):
    """
    Request payload for finding similar resolved tickets.

    Provide either issue_key (preferred — fetches context from JIRA)
    or query_text (direct free-text search). issue_key takes priority.
    """
    issue_key: Optional[str] = Field(
        None,
        description="JIRA issue key to find similar resolved tickets for (e.g. 'KAN-5')",
        examples=["KAN-5"],
    )
    query_text: Optional[str] = Field(
        None,
        description="Free-text query if no issue key (e.g. 'payment gateway timeout handling')",
        examples=["payment gateway timeout handling"],
    )
    top_k: int = Field(
        5,
        ge=1,
        le=20,
        description="Number of similar tickets to return",
    )
    summarize: bool = Field(
        True,
        description=(
            "Generate LLM solution summaries. Set False for faster "
            "responses without LLM calls."
        ),
    )


class JiraMatchResult(BaseModel):
    issue_key: str
    summary: str
    similarity_score: float
    status: str
    resolution_text: str
    solution_summary: str
    priority: str
    components: str
    labels: str
    created_date: str
    resolution_date: str


class JiraMatchSearchResponse(BaseModel):
    query_issue_key: str
    query_text: str
    total_found: int
    results: List[Dict[str, Any]]
    pattern_summary: str
    error: Optional[str] = None


class IndexResolvedRequest(BaseModel):
    issue_key: str = Field(..., description="Resolved JIRA ticket key to index")
    resolution_text: Optional[str] = Field("", description="Resolution description")
    resolution_date: Optional[str] = Field("", description="ISO resolution timestamp")
    comments_text: Optional[str] = Field("", description="Concatenated comment text")


# ─────────────────────────────────────────────────────────────
#  Endpoints
# ─────────────────────────────────────────────────────────────

@router.post("/search", response_model=JiraMatchSearchResponse)
async def search_similar_tickets(
    payload: JiraMatchSearchRequest,
) -> JiraMatchSearchResponse:
    """
    Find historically similar resolved JIRA tickets.

    Given a current ticket (by issue_key) or free-text description, returns
    the most semantically similar past resolved tickets with solution summaries.

    This is the developer-facing endpoint for knowledge reuse — use it when
    starting a new ticket to see how similar past issues were solved.

    Example usage
    -------------
    ```json
    POST /jira-match/search
    {
      "issue_key": "KAN-5",
      "top_k": 5,
      "summarize": true
    }
    ```

    Response includes:
    - List of similar resolved tickets ranked by relevance
    - How each was solved (resolution_text + LLM-generated solution_summary)
    - A cross-cutting pattern_summary identifying common approaches
    """
    if not payload.issue_key and not payload.query_text:
        raise HTTPException(
            status_code=400,
            detail="Provide either issue_key or query_text",
        )

    logger.info(
        f"JiraMatch search: issue_key={payload.issue_key}, "
        f"query_text={payload.query_text and payload.query_text[:50]}, "
        f"top_k={payload.top_k}"
    )

    try:
        service = get_jira_match_service()
        result = service.find_similar(
            issue_key=payload.issue_key,
            query_text=payload.query_text,
            top_k=payload.top_k,
            summarize=payload.summarize,
        )
        return JiraMatchSearchResponse(**result)

    except Exception as exc:
        logger.error(f"JiraMatch search failed: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"JiraMatch search failed: {exc}")


@router.get("/stats")
async def get_jira_match_stats() -> Dict[str, Any]:
    """
    Return statistics about the JiraMatch knowledge base.

    Shows how many resolved tickets are indexed and available for retrieval.
    If count is 0, run: python scripts/ingest_historical_data.py
    """
    try:
        store = get_jira_match_store()
        return {
            "status": "ok",
            "knowledge_base": {
                "resolved_tickets_indexed": store.count_resolved(),
                "collection_name": "jira_resolved_tickets",
                "note": (
                    "Run scripts/ingest_historical_data.py to seed "
                    "if count is 0"
                ),
            },
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/index-resolved")
async def index_resolved_ticket(
    payload: IndexResolvedRequest,
) -> Dict[str, Any]:
    """
    Manually index a resolved ticket into the JiraMatch knowledge base.

    Useful when:
    - A ticket was just resolved and you want to add it immediately
    - You want to add tickets from a different project
    - Testing the system with specific known-good examples

    For bulk ingestion of all historical tickets, use:
        python scripts/ingest_historical_data.py
    """
    try:
        service = get_jira_match_service()

        # Fetch ticket details from JIRA
        from jira_integration.client import get_jira_client
        client = get_jira_client()
        issue_data = client.get_issue(payload.issue_key)
        fields = issue_data.get("fields", {})

        service.index_resolved_ticket(
            issue_key=payload.issue_key,
            fields=fields,
            resolution_text=payload.resolution_text or "",
            resolution_date=payload.resolution_date or "",
            comments_text=payload.comments_text or "",
        )

        return {
            "status": "indexed",
            "issue_key": payload.issue_key,
            "knowledge_base_size": get_jira_match_store().count_resolved(),
        }

    except Exception as exc:
        logger.error(f"Failed to index {payload.issue_key}: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))
