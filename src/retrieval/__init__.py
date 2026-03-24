"""
Retrieval Package

Provides retrieval-augmented components:
- RARA: Hybrid retrieval (dense + sparse + RRF fusion)
- Ticket Store: Vector database for all tickets
- JiraMatch Store: Vector database for resolved tickets only
- Feedback Reranker: Online LTR system
- BRD Historian: Historical BRD pattern retrieval (Phase 4)
"""

from retrieval.rara_engine import RARAEngine
from retrieval.ticket_store import get_ticket_store
from retrieval.jira_match_store import get_jira_match_store
from retrieval.feedback_reranker import get_feedback_manager
from retrieval.brd_historian import get_brd_historian, BRDHistorian

__all__ = [
    "RARAEngine",
    "get_ticket_store",
    "get_jira_match_store",
    "get_feedback_manager",
    "get_brd_historian",
    "BRDHistorian",
]
