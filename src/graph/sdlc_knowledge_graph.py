"""
SDLC Knowledge Graph — Unified Cross-Phase Graph
==================================================
Novel Component: A single directed graph that accumulates nodes and edges
across the full AXONIQ ticket lifecycle:

  REQUIREMENT → BRD_SECTION → CODE_ENTITY → TEST_CASE → RELEASE

Each agent in the pipeline adds its own nodes/edges.  ReleaseGuard reads
the complete subgraph for a ticket and runs a GNN classifier to predict
release risk, using cross-phase signals unavailable to any single-phase check.

Node Types:
  - REQUIREMENT   : ReqClarify output (gap analysis results)
  - BRD_SECTION   : BRDArchitect output (document sections)
  - CODE_ENTITY   : CodeGuard output (classes/functions from AST)
  - TEST_CASE     : UnitTestGen / FunctionalTestGen output
  - RELEASE       : ReleaseGuard final verdict

Edge Types:
  - produces      : REQUIREMENT → BRD_SECTION
  - implements    : CODE_ENTITY → REQUIREMENT / BRD_SECTION
  - covers        : TEST_CASE → REQUIREMENT / CODE_ENTITY
  - validates     : RELEASE → TEST_CASE
  - gates         : RELEASE → REQUIREMENT (release closes requirement loop)
  - similar_to    : cross-ticket similarity (for GNN training signal)

Persistence: state/sdlc_knowledge_graph/
  - sdlc_nodes.json
  - sdlc_edges.json
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from utils.logger import get_logger

logger = get_logger(__name__)

# ── Node and edge type constants ───────────────────────────────────────────

NODE_TYPES = {
    "REQUIREMENT": 0,
    "BRD_SECTION": 1,
    "CODE_ENTITY": 2,
    "TEST_CASE": 3,
    "RELEASE": 4,
}

EDGE_TYPES = {
    "produces": 0,
    "implements": 1,
    "covers": 2,
    "validates": 3,
    "gates": 4,
    "similar_to": 5,
    "depends_on": 6,
}

# Feature dimensionality (must match SDLCGraphClassifier input)
NODE_FEATURE_DIM = 8


class SDLCKnowledgeGraph:
    """
    Unified cross-phase knowledge graph for the full AXONIQ pipeline.

    Designed for:
    1. Incremental growth as agents execute (add_*_node methods)
    2. Ticket-level subgraph extraction for ReleaseGuard inference
    3. Export to PyTorch Geometric for GNN training / inference
    """

    def __init__(
        self, persist_dir: str = "state/sdlc_knowledge_graph"
    ) -> None:
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        # {node_id: node_dict}
        self._nodes: Dict[str, Dict[str, Any]] = {}
        # [(src_id, dst_id, edge_type)]
        self._edges: List[Tuple[str, str, str]] = []

        self._load()

    # ── Node addition API ──────────────────────────────────────────────────

    def add_requirement_node(
        self,
        issue_key: str,
        summary: str,
        gap_count: int = 0,
        severity: str = "MINOR",
        embedding: Optional[List[float]] = None,
    ) -> str:
        """Called by ReqClarify after gap analysis."""
        node_id = f"REQ:{issue_key}"
        self._nodes[node_id] = {
            "id": node_id,
            "node_type": "REQUIREMENT",
            "issue_key": issue_key,
            "summary": summary[:200],
            "gap_count": gap_count,
            "severity": severity,
            "embedding": embedding,
            "created_at": datetime.now().isoformat(),
        }
        self._save()
        logger.info(f"[SDLC-Graph] Added REQUIREMENT node: {node_id}")
        return node_id

    def add_brd_node(
        self,
        issue_key: str,
        clarity_score: float = 0.0,
        verdict: str = "UNKNOWN",
        section_count: int = 0,
    ) -> str:
        """Called by BRDArchitect after BRD generation."""
        node_id = f"BRD:{issue_key}"
        req_node_id = f"REQ:{issue_key}"

        self._nodes[node_id] = {
            "id": node_id,
            "node_type": "BRD_SECTION",
            "issue_key": issue_key,
            "clarity_score": clarity_score,
            "verdict": verdict,
            "section_count": section_count,
            "created_at": datetime.now().isoformat(),
        }

        # Edge: REQUIREMENT produces BRD
        if req_node_id in self._nodes:
            self._add_edge(req_node_id, node_id, "produces")

        self._save()
        logger.info(f"[SDLC-Graph] Added BRD_SECTION node: {node_id}")
        return node_id

    def add_code_entity_node(
        self,
        issue_key: str,
        entity_count: int = 0,
        violation_count: int = 0,
        undocumented_count: int = 0,
        avg_complexity: float = 1.0,
        review_verdict: str = "UNKNOWN",
        pr_id: Optional[int] = None,
    ) -> str:
        """Called by CodeGuard after code review."""
        node_id = f"CODE:{issue_key}"
        req_node_id = f"REQ:{issue_key}"
        brd_node_id = f"BRD:{issue_key}"

        self._nodes[node_id] = {
            "id": node_id,
            "node_type": "CODE_ENTITY",
            "issue_key": issue_key,
            "entity_count": entity_count,
            "violation_count": violation_count,
            "undocumented_count": undocumented_count,
            "avg_complexity": avg_complexity,
            "review_verdict": review_verdict,
            "pr_id": pr_id,
            "created_at": datetime.now().isoformat(),
        }

        # Edges: CODE_ENTITY implements REQUIREMENT and BRD
        for parent_id in (req_node_id, brd_node_id):
            if parent_id in self._nodes:
                self._add_edge(node_id, parent_id, "implements")

        self._save()
        logger.info(f"[SDLC-Graph] Added CODE_ENTITY node: {node_id}")
        return node_id

    def add_test_node(
        self,
        issue_key: str,
        test_type: str,  # "unit" or "functional"
        test_count: int = 0,
        coverage_gaps_found: int = 0,
        confidence_avg: float = 0.0,
        framework: str = "unknown",
    ) -> str:
        """Called by UnitTestGen or FunctionalTestGen."""
        node_id = f"TEST:{test_type.upper()}:{issue_key}"
        req_node_id = f"REQ:{issue_key}"
        code_node_id = f"CODE:{issue_key}"

        self._nodes[node_id] = {
            "id": node_id,
            "node_type": "TEST_CASE",
            "issue_key": issue_key,
            "test_type": test_type,
            "test_count": test_count,
            "coverage_gaps_found": coverage_gaps_found,
            "confidence_avg": confidence_avg,
            "framework": framework,
            "created_at": datetime.now().isoformat(),
        }

        # Edges: TEST_CASE covers REQUIREMENT and CODE_ENTITY
        for parent_id in (req_node_id, code_node_id):
            if parent_id in self._nodes:
                self._add_edge(node_id, parent_id, "covers")

        self._save()
        logger.info(f"[SDLC-Graph] Added TEST_CASE ({test_type}) node: {node_id}")
        return node_id

    def add_release_node(
        self,
        issue_key: str,
        verdict: str,
        deterministic_score: float,
        gnn_score: Optional[float] = None,
        final_score: float = 0.0,
        audit_results: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Called by ReleaseGuard after validation. Closes the lifecycle loop."""
        node_id = f"RELEASE:{issue_key}"

        self._nodes[node_id] = {
            "id": node_id,
            "node_type": "RELEASE",
            "issue_key": issue_key,
            "verdict": verdict,
            "deterministic_score": deterministic_score,
            "gnn_score": gnn_score,
            "final_score": final_score,
            "audit_results": audit_results or {},
            "created_at": datetime.now().isoformat(),
        }

        # Edges: RELEASE validates TEST nodes, gates on REQUIREMENT
        for nid in list(self._nodes.keys()):
            n = self._nodes[nid]
            if n["issue_key"] == issue_key:
                if n["node_type"] == "TEST_CASE":
                    self._add_edge(node_id, nid, "validates")
                elif n["node_type"] == "REQUIREMENT":
                    self._add_edge(node_id, nid, "gates")

        self._save()
        logger.info(f"[SDLC-Graph] Added RELEASE node: {node_id} ({verdict})")
        return node_id

    # ── Subgraph extraction ────────────────────────────────────────────────

    def get_subgraph_for_ticket(
        self, issue_key: str
    ) -> Tuple[List[Dict], List[Tuple]]:
        """
        Extract all nodes and edges for a specific ticket.

        Returns (nodes_list, edges_list) for GNN inference.
        """
        ticket_node_ids = {
            nid for nid, n in self._nodes.items()
            if n.get("issue_key") == issue_key
        }

        if not ticket_node_ids:
            return [], []

        # Include edges where both endpoints are in this ticket's nodes
        ticket_edges = [
            e for e in self._edges
            if e[0] in ticket_node_ids and e[1] in ticket_node_ids
        ]

        nodes = [self._nodes[nid] for nid in ticket_node_ids]
        logger.info(
            f"[SDLC-Graph] Subgraph for {issue_key}: "
            f"{len(nodes)} nodes, {len(ticket_edges)} edges"
        )
        return nodes, ticket_edges

    def get_lifecycle_summary(self, issue_key: str) -> Dict[str, Any]:
        """
        Return a human-readable lifecycle summary for a ticket,
        indicating which phases have been completed.
        """
        nodes, _ = self.get_subgraph_for_ticket(issue_key)
        node_types = {n["node_type"] for n in nodes}

        phases = {
            "requirement_analyzed": "REQUIREMENT" in node_types,
            "brd_generated": "BRD_SECTION" in node_types,
            "code_reviewed": "CODE_ENTITY" in node_types,
            "tests_generated": "TEST_CASE" in node_types,
            "release_validated": "RELEASE" in node_types,
        }

        # Extract key metrics
        summary = {"issue_key": issue_key, "phases": phases, "nodes": []}
        for node in nodes:
            entry = {
                "type": node["node_type"],
                "created_at": node.get("created_at", ""),
            }
            if node["node_type"] == "REQUIREMENT":
                entry["gap_count"] = node.get("gap_count", 0)
                entry["severity"] = node.get("severity", "")
            elif node["node_type"] == "BRD_SECTION":
                entry["clarity_score"] = node.get("clarity_score", 0)
                entry["verdict"] = node.get("verdict", "")
            elif node["node_type"] == "CODE_ENTITY":
                entry["violations"] = node.get("violation_count", 0)
                entry["review"] = node.get("review_verdict", "")
            elif node["node_type"] == "TEST_CASE":
                entry["test_type"] = node.get("test_type", "")
                entry["test_count"] = node.get("test_count", 0)
            elif node["node_type"] == "RELEASE":
                entry["verdict"] = node.get("verdict", "")
                entry["score"] = node.get("final_score", 0)
            summary["nodes"].append(entry)

        return summary

    # ── PyTorch Geometric export ───────────────────────────────────────────

    def to_pyg_data_for_ticket(self, issue_key: str):
        """
        Export the ticket subgraph as a PyTorch Geometric Data object
        for ReleaseGuard GNN inference.

        Node features (NODE_FEATURE_DIM = 8):
          [node_type_onehot(5), completion_signal, quality_score, risk_flag]
        """
        try:
            import torch
            from torch_geometric.data import Data
        except ImportError:
            return None

        import numpy as np

        nodes, edges = self.get_subgraph_for_ticket(issue_key)
        if len(nodes) < 2:
            return None

        node_ids = [n["id"] for n in nodes]
        node_idx = {nid: i for i, nid in enumerate(node_ids)}

        # Build feature matrix
        features = []
        for node in nodes:
            nt = NODE_TYPES.get(node["node_type"], 0)
            onehot = [0.0] * len(NODE_TYPES)
            onehot[nt] = 1.0

            # completion_signal: 1.0 if this node was successfully produced
            completion = 1.0

            # quality_score: normalised quality indicator per node type
            quality = 0.5
            if node["node_type"] == "BRD_SECTION":
                quality = node.get("clarity_score", 50) / 100.0
            elif node["node_type"] == "CODE_ENTITY":
                violations = node.get("violation_count", 0)
                quality = max(0.0, 1.0 - violations / max(node.get("entity_count", 1), 1))
            elif node["node_type"] == "TEST_CASE":
                quality = node.get("confidence_avg", 0.5)
            elif node["node_type"] == "RELEASE":
                quality = node.get("final_score", 0.5)

            # risk_flag: 1.0 if there are known issues
            risk = 0.0
            if node["node_type"] == "REQUIREMENT":
                risk = min(node.get("gap_count", 0) / 5.0, 1.0)
            elif node["node_type"] == "CODE_ENTITY":
                risk = min(node.get("violation_count", 0) / 10.0, 1.0)

            features.append(onehot + [completion, quality, risk])

        x = torch.tensor(np.array(features, dtype=np.float32), dtype=torch.float)

        # Build edge index
        src_list, dst_list = [], []
        for src_id, dst_id, _ in edges:
            s = node_idx.get(src_id)
            d = node_idx.get(dst_id)
            if s is not None and d is not None:
                src_list.append(s)
                dst_list.append(d)

        if src_list:
            edge_index = torch.tensor([src_list, dst_list], dtype=torch.long)
        else:
            n = len(nodes)
            edge_index = torch.zeros((2, 0), dtype=torch.long)

        data = Data(x=x, edge_index=edge_index)
        data.num_nodes = len(nodes)
        return data

    # ── Global graph for training ──────────────────────────────────────────

    def to_training_dataset(self, min_phases: int = 3):
        """
        Build a list of (pyg_data, label) pairs for supervised training
        of SDLCGraphClassifier.

        Tickets are labelled by their RELEASE node verdict:
          GREEN→0, AMBER→1, RED→2

        Only includes tickets with >= min_phases phase nodes.

        Returns list of (Data, int) tuples.
        """
        try:
            import torch
        except ImportError:
            return []

        label_map = {"GREEN": 0, "AMBER": 1, "RED": 2}
        dataset = []

        # Find all tickets that have release nodes
        released_keys = {
            n["issue_key"]
            for n in self._nodes.values()
            if n["node_type"] == "RELEASE"
        }

        for issue_key in released_keys:
            nodes, edges = self.get_subgraph_for_ticket(issue_key)
            node_types = {n["node_type"] for n in nodes}
            if len(node_types) < min_phases:
                continue

            release_node = next(
                (n for n in nodes if n["node_type"] == "RELEASE"), None
            )
            if release_node is None:
                continue

            verdict = release_node.get("verdict", "RED")
            label = label_map.get(verdict, 2)

            pyg_data = self.to_pyg_data_for_ticket(issue_key)
            if pyg_data is not None:
                pyg_data.y = torch.tensor([label], dtype=torch.long)
                dataset.append((pyg_data, label))

        logger.info(f"[SDLC-Graph] Training dataset: {len(dataset)} labelled tickets")
        return dataset

    # ── Statistics ────────────────────────────────────────────────────────

    def get_stats(self) -> Dict[str, Any]:
        type_counts: Dict[str, int] = {}
        for node in self._nodes.values():
            nt = node.get("node_type", "UNKNOWN")
            type_counts[nt] = type_counts.get(nt, 0) + 1

        released = sum(
            1 for n in self._nodes.values() if n.get("node_type") == "RELEASE"
        )
        verdicts = {
            v: sum(
                1 for n in self._nodes.values()
                if n.get("node_type") == "RELEASE" and n.get("verdict") == v
            )
            for v in ("GREEN", "AMBER", "RED")
        }

        return {
            "total_nodes": len(self._nodes),
            "total_edges": len(self._edges),
            "node_type_distribution": type_counts,
            "tickets_with_release": released,
            "release_verdicts": verdicts,
        }

    # ── Persistence ────────────────────────────────────────────────────────

    def _add_edge(self, src: str, dst: str, edge_type: str) -> None:
        triple = (src, dst, edge_type)
        if triple not in self._edges:
            self._edges.append(triple)

    def _save(self) -> None:
        with open(self.persist_dir / "sdlc_nodes.json", "w") as f:
            json.dump(self._nodes, f, default=str)
        with open(self.persist_dir / "sdlc_edges.json", "w") as f:
            json.dump(self._edges, f)

    def _load(self) -> None:
        nodes_path = self.persist_dir / "sdlc_nodes.json"
        edges_path = self.persist_dir / "sdlc_edges.json"
        if nodes_path.exists():
            with open(nodes_path) as f:
                self._nodes = json.load(f)
        if edges_path.exists():
            with open(edges_path) as f:
                raw = json.load(f)
                self._edges = [tuple(e) for e in raw]
        logger.info(
            f"[SDLC-Graph] Loaded: {len(self._nodes)} nodes, {len(self._edges)} edges"
        )


# ── Singleton ──────────────────────────────────────────────────────────────
_sdlc_graph: Optional[SDLCKnowledgeGraph] = None


def get_sdlc_knowledge_graph() -> SDLCKnowledgeGraph:
    """Return (or create) the global SDLCKnowledgeGraph singleton."""
    global _sdlc_graph
    if _sdlc_graph is None:
        _sdlc_graph = SDLCKnowledgeGraph()
    return _sdlc_graph
