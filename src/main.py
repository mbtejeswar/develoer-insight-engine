"""
Developer Insight Engine — FastAPI Application Entry Point
==========================================================

v2.0: adds RARA retrieval + VGAE dependency gap detection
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
from api.feedback import router as feedback_router
from api.jira_match import router as jira_match_router   # ← Module 3: JiraMatch
from api.brd import router as brd_router   # ← Module 4: BRDArchitect
from api.code_guard import router as code_guard_router    # ← Module 5: CodeGuard
from api.test_gen import router as test_gen_router        # ← Module 6/7: TestGen (Unit + Functional)
from api.release_guard import router as release_guard_router  # ← Module 8: ReleaseGuard

setup_logging()
logger = get_logger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title="Developer Insight Engine — AXONIQ Multi-Agent Pipeline",
        description=(
            "Full SDLC automation via 7 intelligent agents: ReqClarify (RARA+VGAE), "
            "BRDArchitect, CodeGuard (AST-GNN), UnitTestGen (bipartite+VGAE), "
            "FunctionalTestGen (scenario DAG), ReleaseGuard (SDLC graph GNN). "
            "Graph Neural Networks for End-to-End SDLC Automation."
        ),
        version="3.0.0",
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
    app.include_router(feedback_router)        # registers /feedback/* endpoints
    app.include_router(jira_match_router)      # registers /jira-match/* endpoints (Module 3)
    app.include_router(brd_router)             # registers /brd/* endpoints (Module 4: BRDArchitect)
    app.include_router(code_guard_router)      # registers /code-guard/* endpoints (Module 5)
    app.include_router(test_gen_router)        # registers /test-gen/* endpoints (Module 6+7)
    app.include_router(release_guard_router)   # registers /release-guard/* endpoints (Module 8)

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
        logger.info("Module 4:      BRDArchitect (BRD generation)" if settings.enable_brd_architect else "Module 4:      BRDArchitect (disabled)")
        logger.info("Module 5:      CodeGuard (AST-GNN code review)" if settings.enable_code_guard else "Module 5:      CodeGuard (disabled)")
        logger.info("Module 6:      UnitTestGen (bipartite graph + VGAE)" if settings.enable_unit_test_gen else "Module 6:      UnitTestGen (disabled)")
        logger.info("Module 7:      FunctionalTestGen (scenario DAG + BDD)" if settings.enable_functional_test_gen else "Module 7:      FunctionalTestGen (disabled)")
        logger.info("Module 8:      ReleaseGuard (SDLC graph GNN classifier)" if settings.enable_release_guard else "Module 8:      ReleaseGuard (disabled)")
        logger.info("=" * 60)

    @app.get("/")
    async def root():
        modules_dict = {
            "module_1": "ReqClarify (RARA + VGAE gap analysis)",
            "module_2": "Feedback & Learning (LTR reranking)",
            "module_3": "JiraMatch (resolved ticket knowledge base)",
        }
        if settings.enable_brd_architect:
            modules_dict["module_4"] = "BRDArchitect (BRD generation)"
        if settings.enable_code_guard:
            modules_dict["module_5"] = "CodeGuard (AST-GNN code review)"
        if settings.enable_unit_test_gen:
            modules_dict["module_6"] = "UnitTestGen (AC-Code bipartite + VGAE)"
        if settings.enable_functional_test_gen:
            modules_dict["module_7"] = "FunctionalTestGen (scenario DAG + BDD)"
        if settings.enable_release_guard:
            modules_dict["module_8"] = "ReleaseGuard (SDLC graph GNN classifier)"

        endpoints_dict = {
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
        }
        if settings.enable_brd_architect:
            endpoints_dict["brd_generate"] = "POST /brd/generate"
            endpoints_dict["brd_stats"] = "GET  /brd/stats"
        if settings.enable_code_guard:
            endpoints_dict["code_guard_review"] = "POST /code-guard/review"
            endpoints_dict["code_guard_stats"] = "GET  /code-guard/stats"
        if settings.enable_unit_test_gen or settings.enable_functional_test_gen:
            endpoints_dict["test_gen_unit"] = "POST /test-gen/unit"
            endpoints_dict["test_gen_functional"] = "POST /test-gen/functional"
            endpoints_dict["test_gen_both"] = "POST /test-gen/both"
            endpoints_dict["test_gen_stats"] = "GET  /test-gen/stats"
        if settings.enable_release_guard:
            endpoints_dict["release_guard_validate"] = "POST /release-guard/validate"
            endpoints_dict["release_guard_retrain"] = "POST /release-guard/retrain-gnn"
            endpoints_dict["release_guard_stats"] = "GET  /release-guard/stats"

        return {
            "service": "ReqClarify Agent",
            "version": "2.0.0-research",
            "status": "running",
            "modules": modules_dict,
            "endpoints": endpoints_dict,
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