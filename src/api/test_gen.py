"""
TestGen API — /test-gen/* endpoints
Serves both UnitTestGen and FunctionalTestGen agents.
"""

from typing import Optional
from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel

from agent.unit_test_gen import get_unit_test_gen
from agent.functional_test_gen import get_functional_test_gen
from config.settings import get_settings
from graph.sdlc_knowledge_graph import get_sdlc_knowledge_graph
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/test-gen", tags=["TestGen"])


class TestGenRequest(BaseModel):
    issue_key: str
    async_mode: bool = False


class TestGenResponse(BaseModel):
    success: bool
    issue_key: str
    unit_test_count: Optional[int] = None
    scenario_count: Optional[int] = None
    coverage_gaps: Optional[int] = None
    timestamp: Optional[str] = None
    error: Optional[str] = None
    message: Optional[str] = None


@router.post("/unit", response_model=TestGenResponse)
async def unit_test_endpoint(
    request: TestGenRequest,
    background_tasks: BackgroundTasks,
):
    """
    Generate unit tests for a JIRA ticket.

    Uses AC-Code Bipartite Graph + VGAE coverage gap prediction.
    Posts test cases as a JIRA comment and attaches the test file.
    """
    agent = get_unit_test_gen()
    if request.async_mode:
        background_tasks.add_task(agent.generate, request.issue_key)
        return TestGenResponse(
            success=True,
            issue_key=request.issue_key,
            message="Unit test generation queued",
        )
    result = agent.generate(request.issue_key)
    return TestGenResponse(
        success=result.get("success", False),
        issue_key=request.issue_key,
        unit_test_count=len(result.get("test_cases", [])),
        coverage_gaps=len(result.get("coverage_gaps", [])),
        timestamp=result.get("timestamp"),
        error=result.get("error"),
    )


@router.post("/functional", response_model=TestGenResponse)
async def functional_test_endpoint(
    request: TestGenRequest,
    background_tasks: BackgroundTasks,
):
    """
    Generate BDD functional test scenarios for a JIRA ticket.

    Uses Scenario Prerequisite DAG + VGAE regression risk ranking.
    Creates a QA subtask with Gherkin scenarios attached.
    """
    agent = get_functional_test_gen()
    if request.async_mode:
        background_tasks.add_task(agent.generate, request.issue_key)
        return TestGenResponse(
            success=True,
            issue_key=request.issue_key,
            message="Functional test generation queued",
        )
    result = agent.generate(request.issue_key)
    return TestGenResponse(
        success=result.get("success", False),
        issue_key=request.issue_key,
        scenario_count=len(result.get("scenarios", [])),
        timestamp=result.get("timestamp"),
        error=result.get("error"),
    )


@router.post("/both", response_model=TestGenResponse)
async def both_tests_endpoint(
    request: TestGenRequest,
    background_tasks: BackgroundTasks,
):
    """
    Trigger both UnitTestGen and FunctionalTestGen in parallel.

    Both agents fire simultaneously as background tasks —
    this is the same behaviour as when the JIRA webhook triggers them.
    Returns immediately; results appear as JIRA comments.
    """
    unit_agent = get_unit_test_gen()
    func_agent = get_functional_test_gen()

    # Queue both — FastAPI runs background tasks concurrently
    background_tasks.add_task(unit_agent.generate, request.issue_key)
    background_tasks.add_task(func_agent.generate, request.issue_key)

    return TestGenResponse(
        success=True,
        issue_key=request.issue_key,
        message=(
            "Both UnitTestGen and FunctionalTestGen queued in parallel — "
            "results will appear as JIRA comments"
        ),
    )


@router.get("/stats")
async def stats_endpoint():
    """Return TestGen agent statistics."""
    settings = get_settings()
    sdlc_graph = get_sdlc_knowledge_graph()
    graph_stats = sdlc_graph.get_stats()
    test_nodes = graph_stats.get("node_type_distribution", {}).get("TEST_CASE", 0)

    return {
        "agents": ["UnitTestGen", "FunctionalTestGen"],
        "enabled": {
            "unit_test_gen": settings.enable_unit_test_gen,
            "functional_test_gen": settings.enable_functional_test_gen,
        },
        "trigger_status": settings.test_gen_trigger_status,
        "execution_mode": "parallel (both fire on same status change)",
        "tickets_with_tests": test_nodes,
        "algorithms": {
            "UnitTestGen": [
                "AC statement parsing (regex + NLP)",
                "AST code entity extraction (Bitbucket + ASTGraphBuilder)",
                "AC-Code bipartite graph (Sentence-BERT cosine similarity)",
                "VGAE link prediction for coverage gap detection",
                "LLM test generation (pytest/JUnit/Jest/NUnit)",
            ],
            "FunctionalTestGen": [
                "Scenario prerequisite DAG construction",
                "Topological sort for test execution ordering",
                "RARA retrieval for regression risk (similar failing tickets)",
                "VGAE embedding similarity for risk scoring",
                "LLM BDD scenario generation (Gherkin)",
                "Traceability matrix generation",
            ],
        },
        "sdlc_graph_test_nodes": test_nodes,
    }
