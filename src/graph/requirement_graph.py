from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)

EDGE_TYPES: Dict[str, int] = {
    "blocks": 0,
    "is_blocked_by": 1,
    "depends_on": 2,
    "is_required_by": 3,
    "relates_to": 4,
    "duplicates": 5,
    "clones": 6,
    "subtask_of": 7,
    "has_subtask": 8,
    "text_similar": 9,
}

EDGE_TYPE_INVERSES: Dict[str, str] = {
    "blocks": "is_blocked_by",
    "depends_on": "is_required_by",
    "duplicates": "duplicates",
    "clones": "clones",
    "subtask_of": "has_subtask",
    "relates_to": "relates_to",
    "text_similar": "text_similar",
}


class RequirementGraph:
    def __init__(
        self,
        persist_dir: str | Path = "state/requirement_graph",
        similarity_threshold: float = 0.75,
    ) -> None:
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.similarity_threshold = similarity_threshold

        self._nodes: Dict[str, Dict[str, Any]] = {}
        self._edges: List[Tuple[str, str, str]] = []
        self._load()

    def add_ticket(
        self,
        issue_key: str,
        summary: str,
        description: Optional[str],
        metadata: Optional[Dict[str, Any]] = None,
        jira_links: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        from retrieval.embeddings import encode
        text = f"{summary} {description or ''}".strip()
        embedding = encode(text).tolist()

        self._nodes[issue_key] = {
            "embedding": embedding,
            "summary": summary,
            "description": description or "",
            "metadata": metadata or {},
        }

        if jira_links:
            for link in jira_links:
                self._parse_jira_link(issue_key, link)

        self._add_similarity_edges(issue_key, embedding)

        self._save()
        logger.info(f"[Graph] Added node {issue_key} ({len(self._nodes)} total nodes).")

    def _parse_jira_link(
        self, source_key: str, link: Dict[str, Any]
    ) -> None:
        link_type_name = (
            link.get("type", {}).get("name", "relates_to").lower().replace(" ", "_")
        )
        edge_type = self._normalise_edge_type(link_type_name)

        if "outwardIssue" in link:
            target_key = link["outwardIssue"]["key"]
            self._add_edge(source_key, target_key, edge_type)
        if "inwardIssue" in link:
            target_key = link["inwardIssue"]["key"]
            inverse_type = EDGE_TYPE_INVERSES.get(edge_type, edge_type)
            self._add_edge(source_key, target_key, inverse_type)

    @staticmethod
    def _normalise_edge_type(raw: str) -> str:
        mapping = {
            "blocks": "blocks",
            "is_blocked_by": "is_blocked_by",
            "depends_on": "depends_on",
            "depends": "depends_on",
            "dependency": "depends_on",
            "relates_to": "relates_to",
            "duplicates": "duplicates",
            "clones": "clones",
            "is_clone_of": "clones",
            "subtask_of": "subtask_of",
        }
        for key, canonical in mapping.items():
            if key in raw:
                return canonical
        return "relates_to"

    def _add_edge(self, src: str, dst: str, edge_type: str) -> None:
        triple = (src, dst, edge_type)
        if triple not in self._edges:
            self._edges.append(triple)

    def _add_similarity_edges(
        self, new_key: str, new_emb: List[float]
    ) -> None:
        new_vec = np.array(new_emb, dtype=np.float32)
        for key, data in self._nodes.items():
            if key == new_key:
                continue
            existing_vec = np.array(data["embedding"], dtype=np.float32)
            sim = float(np.dot(new_vec, existing_vec))
            if sim >= self.similarity_threshold:
                self._add_edge(new_key, key, "text_similar")
                self._add_edge(key, new_key, "text_similar")
                logger.debug(f"[Graph] Synthetic edge: {new_key} ↔ {key} (sim={sim:.3f})")

    def to_pyg_data(self) -> Any:
        import torch
        try:
            from torch_geometric.data import Data
        except ImportError as exc:
            raise ImportError(
                "torch_geometric is required: pip install torch_geometric"
            ) from exc

        if len(self._nodes) < 2:
            raise RuntimeError(
                "Graph has fewer than 2 nodes — cannot build PyG Data. "
                "Index at least 2 tickets before running GNN."
            )

        node_ids = sorted(self._nodes.keys())
        node_idx = {key: i for i, key in enumerate(node_ids)}
        N = len(node_ids)
        D = len(next(iter(self._nodes.values()))["embedding"])

        X = np.zeros((N, D), dtype=np.float32)
        for key, data in self._nodes.items():
            X[node_idx[key]] = data["embedding"]

        src_list, dst_list, etype_list = [], [], []
        for src, dst, etype in self._edges:
            if src in node_idx and dst in node_idx:
                src_list.append(node_idx[src])
                dst_list.append(node_idx[dst])
                etype_list.append(EDGE_TYPES.get(etype, 4))

        edge_index = torch.tensor([src_list, dst_list], dtype=torch.long)
        edge_type = torch.tensor(etype_list, dtype=torch.long)
        x = torch.tensor(X, dtype=torch.float)

        data = Data(x=x, edge_index=edge_index, edge_type=edge_type)
        data.node_ids = node_ids
        data.num_nodes = N

        logger.info(
            f"[Graph] Exported PyG Data: {N} nodes, {edge_index.shape[1]} edges."
        )
        return data

    def _save(self) -> None:
        nodes_path = self.persist_dir / "rg_nodes.json"
        edges_path = self.persist_dir / "rg_edges.json"
        with open(nodes_path, "w") as f:
            json.dump(self._nodes, f)
        with open(edges_path, "w") as f:
            json.dump(self._edges, f)

    def _load(self) -> None:
        nodes_path = self.persist_dir / "rg_nodes.json"
        edges_path = self.persist_dir / "rg_edges.json"
        if nodes_path.exists():
            with open(nodes_path) as f:
                self._nodes = json.load(f)
        if edges_path.exists():
            with open(edges_path) as f:
                raw = json.load(f)
                self._edges = [tuple(e) for e in raw]
        logger.info(
            f"[Graph] Loaded graph: {len(self._nodes)} nodes, {len(self._edges)} edges."
        )

    def has_node(self, issue_key: str) -> bool:
        return issue_key in self._nodes

    def node_count(self) -> int:
        return len(self._nodes)

    def edge_count(self) -> int:
        return len(self._edges)

    def get_neighbours(self, issue_key: str) -> List[str]:
        return list({
            dst for src, dst, _ in self._edges if src == issue_key
        } | {
            src for src, dst, _ in self._edges if dst == issue_key
        })

    def get_edges_for_node(
        self, issue_key: str
    ) -> List[Tuple[str, str, str]]:
        return [
            (s, d, t) for s, d, t in self._edges
            if s == issue_key or d == issue_key
        ]

    def get_neighbors(
        self,
        node_id: str,
        edge_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Get neighbors for a node, optionally filtered by edge types.

        Args:
            node_id: Node ID
            edge_types: List of edge types to include (None = all)

        Returns:
            List of neighbor dicts with 'target' and 'edge_type' keys
        """
        neighbors = []

        for src, dst, etype in self._edges:
            if edge_types and etype not in edge_types:
                continue

            if src == node_id:
                neighbors.append({'target': dst, 'edge_type': etype, 'direction': 'out'})
            elif dst == node_id:
                neighbors.append({'target': src, 'edge_type': etype, 'direction': 'in'})

        return neighbors

    def get_dependency_closure(
        self,
        node_id: str,
        max_depth: int = 3,
        edge_types: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Get transitive closure of dependencies (full dependency chain).

        Args:
            node_id: Starting node ID
            max_depth: Maximum traversal depth
            edge_types: Edge types to follow (None = all)

        Returns:
            Dict with:
            - direct: List of direct dependencies
            - transitive: Dict of {depth: List of nodes at that depth}
            - paths: Dict of {target_node: [path_to_target]}
            - all_nodes: List of all dependency nodes
        """
        from collections import deque

        if edge_types is None:
            edge_types = ['depends_on', 'is_blocked_by', 'relates_to']

        visited = set()
        queue = deque([(node_id, 0)])  # (node, depth)
        paths = {node_id: [node_id]}
        result = {
            'direct': [],
            'transitive': {},
            'paths': {},
            'all_nodes': set()
        }

        while queue:
            current, depth = queue.popleft()

            if current in visited or depth > max_depth:
                continue

            # Get neighbors BEFORE marking as visited (for path tracking)
            neighbors = self.get_neighbors(current, edge_types=edge_types)

            # Mark as visited AFTER getting neighbors
            visited.add(current)
            result['all_nodes'].add(current)

            for neighbor in neighbors:
                neighbor_id = neighbor['target']

                if neighbor_id not in visited:
                    # Record path
                    paths[neighbor_id] = paths.get(current, [node_id]) + [neighbor_id]

                    if depth == 0:
                        result['direct'].append(neighbor_id)
                    else:
                        if depth not in result['transitive']:
                            result['transitive'][depth] = []
                        result['transitive'][depth].append(neighbor_id)

                    queue.append((neighbor_id, depth + 1))

        # Convert set to list for JSON serialization
        result['all_nodes'] = list(result['all_nodes'])
        result['paths'] = paths  # Assign paths to result

        if len(result['all_nodes']) > 1:
            logger.info(
                f"Dependency closure for {node_id}: "
                f"{len(result['direct'])} direct, "
                f"{sum(len(v) for v in result['transitive'].values())} transitive"
            )

        return result

    def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Get node data by ID."""
        return self._nodes.get(node_id)

    def get_all_nodes(self) -> List[str]:
        """Get all node IDs."""
        return list(self._nodes.keys())


_requirement_graph: Optional[RequirementGraph] = None


def get_requirement_graph() -> RequirementGraph:
    global _requirement_graph
    if _requirement_graph is None:
        _requirement_graph = RequirementGraph()
    return _requirement_graph
