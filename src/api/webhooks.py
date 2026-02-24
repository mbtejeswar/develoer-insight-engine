"""
API Endpoints for Webhooks and Health
FastAPI routes for JIRA webhook integration
"""

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Dict, Any

from config.settings import get_settings
from services.webhook_processor import get_webhook_processor
from utils.logger import get_logger


logger = get_logger(__name__)

# Create API router
router = APIRouter()

# Global webhook processor instance (initialized at startup)
webhook_processor = None


class WebhookPayload(BaseModel):
    """JIRA Webhook payload model"""
    webhookEvent: str = Field(..., alias="webhookEvent")
    timestamp: str | None = None
    user: Dict[str, Any] | None = None
    issue: Dict[str, Any]
    transition: Dict[str, Any] | None = None


@router.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    global webhook_processor
    webhook_processor = get_webhook_processor()
    logger.info("Webhook endpoints initialized")


@router.post("/webhook/jira")
async def jira_webhook(
    webhook_data: Dict[str, Any],
    request: Request,
    background_tasks: BackgroundTasks
):
    """
    Receive JIRA webhook events

    Triggers when JIRA ticket status changes to "To Do"
    """
    logger.info("POST /webhook/jira called")

    try:
        # Process webhook asynchronously
        result = webhook_processor.process_webhook_event(
            webhook_data=webhook_data,
            background_tasks=background_tasks
        )

        # Return immediately (JIRA expects 200 OK)
        return result

    except Exception as e:
        logger.error(f"Webhook processing error: {e}", exc_info=True)
        # Return success even on error to avoid JIRA retries
        # Error is logged and tracked internally
        return {
            "status": "accepted",
            "message": "Webhook received (error logged)"
        }


@router.get("/health")
async def health_check():
    """
    Health check endpoint

    Returns agent status and configuration
    """
    logger.debug("Health check requested")

    try:
        settings = get_settings()

        return {
            "status": "healthy",
            "service": "ReqClarify Agent",
            "version": "1.0.0",
            "environment": settings.environment,
            "jira_instance": settings.jira_instance,
            "jira_project": settings.jira_project_key,
            "trigger_status": settings.trigger_status,
            "groq_model": settings.groq_model
        }

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=500, detail="Health check failed")


@router.get("/")
async def root():
    """
    Root endpoint with service information
    """
    return {
        "service": "ReqClarify Agent",
        "description": "Automated requirement gap analysis for JIRA tickets",
        "version": "1.0.0",
        "docs": "https://github.com/your-org/reqclarify-agent",
        "endpoints": {
            "webhook": "/webhook/jira",
            "health": "/health",
            "analyze": "/analyze (manual trigger)"
        }
    }


@router.post("/analyze")
async def manual_analyze(request: Request) -> Dict[str, Any]:
    """
    Manual analysis endpoint

    Allows triggering analysis without webhook
    """
    logger.info("Manual analysis requested")

    try:
        # Get issue key from request body or query params
        if request.method == "POST":
            body = await request.json()
            issue_key = body.get("issue_key")
        else:
            issue_key = request.query_params.get("issue_key")

        if not issue_key:
            raise HTTPException(
                status_code=400,
                detail="issue_key required"
            )

        # Trigger analysis
        result = webhook_processor.agent.manual_analyze(issue_key)

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Manual analysis failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Analysis failed: {str(e)}"
        )
