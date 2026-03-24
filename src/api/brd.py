"""
BRD Generation API Endpoints
FastAPI endpoints for BRDArchitect
"""

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any

from agent.brd_architect import get_brd_architect
from config.settings import get_settings
from utils.logger import get_logger


logger = get_logger(__name__)

router = APIRouter(prefix="/brd", tags=["BRD Generation"])


class BRDRequest(BaseModel):
    """Request model for BRD generation"""
    issue_key: str


class BRDResponse(BaseModel):
    """Response model for BRD generation"""
    success: bool
    issue_key: str
    docx_path: Optional[str] = None
    jira_attachment_id: Optional[str] = None
    confluence_url: Optional[str] = None
    clarity_score: Optional[float] = None
    verdict: Optional[str] = None
    clarity_details: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


@router.post("/generate", response_model=BRDResponse)
async def generate_brd(
    request: BRDRequest,
    background_tasks: BackgroundTasks,
):
    """
    Generate BRD for a Jira ticket.

    Triggered when ticket has label 'generate-brd' (configurable via BRD_TRIGGER_LABEL env var)

    This endpoint:
    1. Collects multi-source Jira data (ticket fields, comments, linked issues)
    2. Fetches built-in BRD template
    3. Generates BRD content using LLM (Groq Llama 3.3 70B)
    4. Renders BRD to DOCX format
    5. Attaches DOCX to Jira ticket
    6. Posts summary comment to Jira ticket

    Args:
        request: BRD generation request with issue_key
        background_tasks: FastAPI background tasks (for future async processing)

    Returns:
        BRD generation result with success status and attachment details
    """
    logger.info(f"[API] BRD generation requested for {request.issue_key}")

    # Check if BRDArchitect is enabled
    settings = get_settings()
    if not settings.enable_brd_architect:
        logger.warning("[API] BRDArchitect is disabled in settings")
        raise HTTPException(
            status_code=503,
            detail="BRDArchitect is disabled. Enable via ENABLE_BRD_ARCHITECT=true"
        )

    try:
        brd_architect = get_brd_architect()
        result = brd_architect.generate_brd(request.issue_key)

        logger.info(
            f"[API] BRD generation completed for {request.issue_key}: "
            f"success={result['success']}"
        )

        return BRDResponse(**result)

    except Exception as exc:
        logger.error(f"[API] BRD generation failed for {request.issue_key}: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"BRD generation failed: {str(exc)}"
        )


@router.get("/stats")
async def get_brd_stats():
    """
    Get BRD generation statistics.

    Returns:
        BRD architect configuration and statistics
    """
    settings = get_settings()

    return {
        "status": "enabled" if settings.enable_brd_architect else "disabled",
        "trigger_label": settings.brd_trigger_label,
        "output_dir": settings.brd_output_dir,
        "total_generated": 0,  # TODO: Track in state tracker in future enhancement
    }
