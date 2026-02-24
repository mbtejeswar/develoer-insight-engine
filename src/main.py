"""
ReqClarify Agent - Main FastAPI Application
Entry point for the webhook server
"""

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config.settings import get_settings
from utils.logger import setup_logging, get_logger
from api.webhooks import router as webhook_router


# Setup logging
setup_logging()
logger = get_logger(__name__)


# Create FastAPI application
app = FastAPI(
    title="ReqClarify Agent",
    description="Automated Requirement Gap Analysis for JIRA Tickets",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include webhook router
app.include_router(webhook_router)

# Startup event
@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    settings = get_settings()
    logger.info("=" * 60)
    logger.info(f"Starting ReqClarify Agent v{app.version}")
    logger.info("=" * 60)
    logger.info(f"Environment: {settings.environment}")
    logger.info(f"JIRA Instance: {settings.jira_instance}")
    logger.info(f"Project Key: {settings.jira_project_key}")
    logger.info(f"Trigger Status: {settings.trigger_status}")
    logger.info(f"Groq Model: {settings.groq_model}")
    logger.info(f"Server: {settings.host}:{settings.port}")
    logger.info("=" * 60)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "ReqClarify Agent",
        "status": "running",
        "version": "1.0.0",
        "message": "Use /webhook/jira for JIRA webhooks or /health for status"
    }


def main():
    """Run the FastAPI server"""
    settings = get_settings()

    logger.info(f"Starting server on {settings.host}:{settings.port}")

    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
        access_log=True
    )


if __name__ == "__main__":
    main()
