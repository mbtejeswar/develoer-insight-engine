"""
Historical Data Ingestion Script
=================================

Seeds the RARA ticket store, requirements dependency graph, and JiraMatch
knowledge base with all existing JIRA tickets so the system has project
history from day one.

Run this ONCE before starting the server for the first time:

    cd developer-insight-engine
    source venv/bin/activate
    python scripts/ingest_historical_data.py

What it does
------------
1. Fetches ALL tickets from your JIRA project (paginated, handles large projects).
2. For each ticket:
   a. Upserts into RARA hybrid store (ChromaDB + BM25) so future tickets
      can retrieve similar historical examples.
   b. Adds as a node in the requirements dependency graph with JIRA link edges.
   c. If RESOLVED: upserts into JiraMatch knowledge base with resolution text.
3. After all nodes are loaded, trains the VGAE on the full graph.
4. Prints a summary report.

Re-running is safe: ChromaDB.upsert() is idempotent.

Options
-------
--project     JIRA project key (default: from .env)
--max-results Maximum tickets to ingest (default: 500; set 0 for all)
--skip-gnn    Skip VGAE training (faster, useful if graph < 10 nodes)
--dry-run     Print what would be ingested without writing anything

Example
-------
    # Ingest up to 200 tickets, skip GNN training
    python scripts/ingest_historical_data.py --max-results 200 --skip-gnn

    # Full ingest
    python scripts/ingest_historical_data.py
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

# ── Make src/ importable ────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent.parent
SRC_DIR = PROJECT_ROOT / "src"
sys.path.insert(0, str(SRC_DIR))

from config.settings import get_settings
from jira_integration.client import get_jira_client
from retrieval.rara_engine import get_rara_engine
from graph.requirement_graph import get_requirement_graph
from graph.gap_predictor import get_gnn_gap_predictor
from services.jira_match_service import get_jira_match_service
from utils.logger import setup_logging, get_logger

setup_logging()
logger = get_logger("ingest")

# Resolved statuses for JiraMatch filtering
RESOLVED_STATUSES = {"Done", "Resolved", "Closed", "Won't Fix"}


# ─────────────────────────────────────────────────────────────
#  JIRA fetcher (paginated)
# ─────────────────────────────────────────────────────────────

def fetch_all_tickets(
    project_key: str,
    max_results: int = 500,
) -> List[Dict[str, Any]]:
    """
    Fetch all tickets from a JIRA project using JQL + pagination.

    Uses the JIRA REST API search endpoint with nextPageToken pagination.
    Returns at most max_results tickets (0 = no limit, fetches all).

    Parameters
    ----------
    project_key : str
        JIRA project key (e.g. "KAN").
    max_results : int
        Maximum number of tickets to fetch. 0 = fetch all.

    Returns
    -------
    List[dict]
        Raw JIRA issue dictionaries (full field set).
    """
    client = get_jira_client()
    settings = get_settings()

    jql = f"project = {project_key} ORDER BY created ASC"
    page_size = 50        # JIRA Cloud max per request
    next_page_token = None
    all_issues: List[Dict[str, Any]] = []

    logger.info(f"Fetching tickets from project {project_key} (JQL: {jql})")

    while True:
        try:
            # Use the new search_issues method with nextPageToken pagination
            result = client.search_issues(
                jql=jql,
                fields="summary,description,status,priority,labels,components,reporter,assignee,issuelinks,issuetype,created,resolution,resolutiondate,comment",
                max_results=page_size,
                next_page_token=next_page_token
            )
        except Exception as exc:
            logger.error(f"JIRA search failed at page {len(all_issues)}: {exc}")
            break

        issues = result.get("issues", [])
        all_issues.extend(issues)

        fetched = len(all_issues)
        is_last = result.get("isLast", False)
        logger.info(f"  Fetched {fetched} tickets so far... (last page: {is_last})")

        # Stop if we've hit the user-specified max
        if max_results > 0 and fetched >= max_results:
            all_issues = all_issues[:max_results]
            logger.info(f"  Reached --max-results limit ({max_results})")
            break

        # Stop if JIRA has no more pages
        if is_last:
            break

        # Get token for next page
        next_page_token = result.get("nextPageToken")
        if not next_page_token:
            logger.warning("  No nextPageToken returned, stopping pagination")
            break

        time.sleep(0.3)     # polite rate limiting

    logger.info(f"Total tickets fetched: {len(all_issues)}")
    return all_issues


# ─────────────────────────────────────────────────────────────
#  Text builder (same logic as gap_analyzer_enhanced.py)
# ─────────────────────────────────────────────────────────────

def build_ticket_text(fields: Dict[str, Any]) -> str:
    """Concatenate JIRA fields into a single embeddable string."""
    # Safely extract each field with type checking
    summary = fields.get("summary", "")
    if not isinstance(summary, str):
        summary = str(summary) if summary else ""

    description = fields.get("description")
    if description:
        if not isinstance(description, str):
            description = str(description)
    else:
        description = ""

    # Handle labels - ensure all are strings
    labels = fields.get("labels", [])
    if isinstance(labels, list):
        labels_text = " ".join(str(l) for l in labels if l)
    else:
        labels_text = str(labels) if labels else ""

    # Handle components - extract names from dicts
    components = fields.get("components", [])
    if isinstance(components, list):
        component_names = [c.get("name", "") for c in components if isinstance(c, dict)]
        components_text = " ".join(str(n) for n in component_names if n)
    else:
        components_text = str(components) if components else ""

    parts = [
        summary,
        description,
        labels_text,
        components_text,
    ]
    return " ".join(p for p in parts if p).strip()


# ─────────────────────────────────────────────────────────────
#  Ingestor
# ─────────────────────────────────────────────────────────────

def ingest_into_rara(
    issue_key: str,
    fields: Dict[str, Any],
    rara,
    dry_run: bool = False,
) -> None:
    """Upsert one ticket into the RARA hybrid store."""
    ticket_text = build_ticket_text(fields)
    if not ticket_text.strip():
        logger.warning(f"  Skipping {issue_key} — empty text")
        return

    # Build metadata with explicit type conversion
    priority_obj = fields.get("priority")
    priority_val = ""
    if priority_obj and isinstance(priority_obj, dict):
        priority_val = str(priority_obj.get("name", ""))
    elif priority_obj:
        priority_val = str(priority_obj)

    status_obj = fields.get("status")
    status_val = ""
    if status_obj and isinstance(status_obj, dict):
        status_val = str(status_obj.get("name", ""))
    elif status_obj:
        status_val = str(status_obj)

    labels_list = fields.get("labels", [])
    labels_val = ""
    if isinstance(labels_list, list):
        labels_val = ", ".join(str(l) for l in labels_list)
    else:
        labels_val = str(labels_list)

    components_list = fields.get("components", [])
    components_val = ""
    if isinstance(components_list, list):
        component_names = [c.get("name", "") for c in components_list if isinstance(c, dict)]
        components_val = ", ".join(str(n) for n in component_names if n)
    else:
        components_val = str(components_list)

    metadata = {
        "priority": priority_val,
        "status": status_val,
        "labels": labels_val,
        "components": components_val,
    }

    logger.debug(f"Metadata for {issue_key}: {metadata}")

    if not dry_run:
        try:
            logger.debug(f"About to upsert {issue_key} with ticket_text type: {type(ticket_text)}")
            logger.debug(f"Metadata: {metadata}")
            rara.store.upsert(issue_key, ticket_text, metadata)
            logger.debug(f"Upsert successful for {issue_key}")
        except Exception as e:
            logger.error(f"Error during upsert for {issue_key}: {e}")
            logger.error(f"ticket_text: {repr(ticket_text[:200] if ticket_text else 'EMPTY')}")
            logger.error(f"metadata: {metadata}")
            raise


def ingest_into_graph(
    issue_key: str,
    fields: Dict[str, Any],
    graph,
    dry_run: bool = False,
) -> None:
    """Add one ticket node + its JIRA link edges into the requirement graph."""
    jira_links = fields.get("issuelinks", [])
    status_obj = fields.get("status", {})
    metadata = {
        "status": status_obj.get("name", "") if isinstance(status_obj, dict) else "",
        "priority": (fields.get("priority") or {}).get("name", ""),
    }

    if not dry_run:
        graph.add_ticket(
            issue_key=issue_key,
            summary=fields.get("summary", ""),
            description=fields.get("description"),
            metadata=metadata,
            jira_links=jira_links,
        )


def ingest_into_jira_match(
    issue_key: str,
    fields: Dict[str, Any],
    jira_match_service,
    dry_run: bool = False,
) -> bool:
    """
    Upsert a RESOLVED ticket into the JiraMatch knowledge base.

    Returns True if ticket was ingested (i.e., it's resolved), False otherwise.
    """
    # Check if ticket is resolved
    status_obj = fields.get("status", {})
    status_name = status_obj.get("name", "") if isinstance(status_obj, dict) else ""

    if status_name not in RESOLVED_STATUSES:
        return False  # Not resolved, skip JiraMatch ingestion

    # Extract resolution information
    resolution_obj = fields.get("resolution") or {}
    resolution_text = resolution_obj.get("name", "") if isinstance(resolution_obj, dict) else ""
    resolution_date = fields.get("resolutiondate", "")

    # Extract last 3-5 comments as solution text
    comments = fields.get("comment", {}).get("comments", [])
    if isinstance(comments, list):
        # Get last 3 comments
        recent_comments = comments[-3:] if len(comments) >= 3 else comments
        comments_text = " ".join([
            c.get("body", "") for c in recent_comments
            if isinstance(c, dict)
        ])
    else:
        comments_text = ""

    if not dry_run:
        try:
            jira_match_service.index_resolved_ticket(
                issue_key=issue_key,
                fields=fields,
                resolution_text=resolution_text,
                resolution_date=str(resolution_date) if resolution_date else "",
                comments_text=comments_text,
            )
            return True
        except Exception as e:
            logger.error(f"JiraMatch ingest failed for {issue_key}: {e}")
            return False

    return True


# ─────────────────────────────────────────────────────────────
#  Main
# ─────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed RARA ticket store + requirement graph + JiraMatch from JIRA history"
    )
    parser.add_argument(
        "--project",
        default=None,
        help="JIRA project key (default: JIRA_PROJECT_KEY from .env)",
    )
    parser.add_argument(
        "--max-results",
        type=int,
        default=500,
        help="Max tickets to fetch (0 = all). Default: 500",
    )
    parser.add_argument(
        "--skip-gnn",
        action="store_true",
        help="Skip VGAE training after graph is built",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and print tickets without writing to DB",
    )
    args = parser.parse_args()

    settings = get_settings()
    project_key = args.project or settings.jira_project_key

    print("\n" + "=" * 60)
    print("  ReqClarify Historical Data Ingestion")
    print("=" * 60)
    print(f"  Project:     {project_key}")
    print(f"  Max results: {args.max_results or 'ALL'}")
    print(f"  Skip GNN:    {args.skip_gnn}")
    print(f"  Dry run:     {args.dry_run}")
    print("=" * 60 + "\n")

    # ── Fetch from JIRA ──────────────────────────────────────
    issues = fetch_all_tickets(project_key, max_results=args.max_results)

    if not issues:
        print("❌ No tickets found. Check JIRA credentials and project key.")
        return

    if args.dry_run:
        print(f"\n🔍 Dry run — would ingest {len(issues)} tickets:")
        for issue in issues[:10]:
            key = issue.get("key")
            summary = issue.get("fields", {}).get("summary", "")
            print(f"  {key}: {summary[:60]}")
        if len(issues) > 10:
            print(f"  ... and {len(issues) - 10} more")
        return

    # ── Initialise stores ────────────────────────────────────
    rara = get_rara_engine()
    graph = get_requirement_graph()
    jira_match = get_jira_match_service()

    # ── Ingest tickets ───────────────────────────────────────
    rara_ok = 0
    graph_ok = 0
    jira_match_ok = 0
    errors = 0

    print(f"Ingesting {len(issues)} tickets...\n")
    for i, issue in enumerate(issues, 1):
        key = issue.get("key", "UNKNOWN")
        fields = issue.get("fields", {})
        summary = fields.get("summary", "")[:50]

        try:
            ingest_into_rara(key, fields, rara, dry_run=args.dry_run)
            rara_ok += 1
        except Exception as exc:
            logger.error(f"RARA ingest failed for {key}: {exc}")
            errors += 1

        try:
            ingest_into_graph(key, fields, graph, dry_run=args.dry_run)
            graph_ok += 1
        except Exception as exc:
            logger.error(f"Graph ingest failed for {key}: {exc}")
            errors += 1

        try:
            ingested = ingest_into_jira_match(key, fields, jira_match, dry_run=args.dry_run)
            if ingested:
                jira_match_ok += 1
        except Exception as exc:
            logger.error(f"JiraMatch ingest failed for {key}: {exc}")
            # Don't count as error since not all tickets are resolved
            pass

        if i % 10 == 0 or i == len(issues):
            print(f"  [{i:4d}/{len(issues)}] {key}: {summary}")

    # ── Train VGAE ───────────────────────────────────────────
    gnn_status = "skipped"
    if not args.skip_gnn and graph.node_count() >= 5:
        print(f"\nTraining VGAE on graph ({graph.node_count()} nodes, {graph.edge_count()} edges)...")
        predictor = get_gnn_gap_predictor()
        success = predictor.ensure_model_trained(force_retrain=True)
        gnn_status = "trained" if success else "failed (graph too small or error)"
    elif graph.node_count() < 5:
        gnn_status = f"skipped (only {graph.node_count()} nodes, need ≥ 5)"

    # ── Summary ──────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  Ingestion Complete")
    print("=" * 60)
    print(f"  Tickets fetched:          {len(issues)}")
    print(f"  RARA store (upserted):    {rara_ok}")
    print(f"  Graph nodes:              {graph.node_count()}")
    print(f"  Graph edges:              {graph.edge_count()}")
    print(f"  JiraMatch (resolved):     {jira_match_ok}")
    print(f"  VGAE:                     {gnn_status}")
    print(f"  Errors:                   {errors}")
    print("=" * 60)
    print("\n✅ Ready! Start the server with: python src/main.py\n")
    print(f"📊 JiraMatch: {jira_match_ok} resolved tickets available for search")
    print(f"   Test with: curl -X POST http://localhost:8000/jira-match/search \\")
    print(f"              -H 'Content-Type: application/json' \\")
    print(f"              -d '{{\"query_text\": \"test\", \"top_k\": 3}}'\n")


if __name__ == "__main__":
    main()
