"""
Developer Insight Engine — FastAPI Application Entry Point
==========================================================

v2.0-research: adds RARA retrieval + VGAE dependency gap detection
"""

import sys
from pathlib import Path

# Ensure src/ is on the Python path regardless of where uvicorn is run from
sys.path.insert(0, str(Path(__file__).parent))

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config.settings import get_settings
from utils.logger import setup_logging, get_logger
from api.webhooks import router as webhook_router
from api.feedback import router as feedback_router   # ← research layer
from api.jira_match import router as jira_match_router   # ← Module 3: JiraMatch

setup_logging()
logger = get_logger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title="Developer Insight Engine — ReqClarify Agent",
        description=(
            "Automated requirement gap analysis with RARA (hybrid retrieval + "
            "online LTR feedback) and VGAE dependency gap prediction."
        ),
        version="2.0.0-research",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(webhook_router)
    app.include_router(feedback_router)   # registers /feedback/* endpoints
    app.include_router(jira_match_router)  # registers /jira-match/* endpoints (Module 3)

    @app.on_event("startup")
    async def startup_event():
        settings = get_settings()
        logger.info("=" * 60)
        logger.info("ReqClarify Agent v2.0 — Research Enhanced")
        logger.info("=" * 60)
        logger.info(f"JIRA:          {settings.jira_instance}")
        logger.info(f"Project:       {settings.jira_project_key}")
        logger.info(f"Trigger:       {settings.trigger_status}")
        logger.info(f"Model:         {settings.groq_model}")
        logger.info("Research:      RARA (ChromaDB+BM25+LTR) + VGAE (link prediction)")
        logger.info("Module 3:      JiraMatch (resolved ticket knowledge base)")
        logger.info("=" * 60)

    @app.get("/")
    async def root():
        return {
            "service": "ReqClarify Agent",
            "version": "2.0.0-research",
            "status": "running",
            "modules": {
                "module_1": "ReqClarify (RARA + VGAE gap analysis)",
                "module_2": "Feedback & Learning (LTR reranking)",
                "module_3": "JiraMatch (resolved ticket knowledge base)",
            },
            "endpoints": {
                "webhook":         "POST /webhook/jira",
                "manual_analyze":  "POST /analyze",
                "health":          "GET  /health",
                "feedback":        "POST /feedback/gap",
                "feedback_stats":  "GET  /feedback/stats",
                "graph_stats":     "GET  /feedback/graph-stats",
                "retrain_gnn":     "POST /feedback/retrain-gnn",
                "jira_match":      "POST /jira-match/search",
                "jira_match_stats": "GET  /jira-match/stats",
                "docs":            "GET  /docs",
            },
        }

    return app


app = create_app()


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        reload=False,       # set True only in local dev
        log_level=settings.log_level.lower(),
        access_log=True,
    )