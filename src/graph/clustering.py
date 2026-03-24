"""
GNN Clustering Module - Community Detection for Requirements

Implements Louvain community detection algorithm to group requirements
into natural clusters based on graph structure.
"""

import logging
from typing import Dict, List, Any, Optional
import numpy as np

logger = logging.getLogger(__name__)


class RequirementClusterer:
    """
    Cluster requirements into natural groups using community detection.

    Uses the Louvain algorithm to detect communities in the requirement graph,
    enabling better retrieval by grouping related tickets.
    """

    def __init__(self, requirement_graph):
        """
        Initialize clusterer.

        Args:
            requirement_graph: RequirementGraph instance
        """
        self.graph = requirement_graph
        logger.info("RequirementClusterer initialized")

    def detect_communities(
        self,
        resolution: float = 1.0,
        edge_types: Optional[List[str]] = None
    ) -> Dict[str, int]:
        """
        Detect communities using Louvain algorithm.

        Args:
            resolution: Community resolution (higher = fewer, larger communities)
            edge_types: Edge types to consider (None = all)

        Returns:
            Dict mapping node_id -> community_id
        """
        try:
            import community as community_louvain
            import networkx as nx
        except ImportError:
            logger.error(
                "python-louvain or networkx not installed. "
                "Install via: pip install python-louvain networkx"
            )
            return {}

        # Convert to NetworkX graph
        nx_graph = self._to_networkx(edge_types)

        if nx_graph.number_of_nodes() < 2:
            logger.warning(f"Graph has only {nx_graph.number_of_nodes()} nodes, skipping clustering")
            return {}

        # Apply Louvain clustering
        partition = community_louvain.best_partition(nx_graph, resolution=resolution)

        num_communities = len(set(partition.values()))
        logger.info(f"Detected {num_communities} communities using Louvain algorithm")

        # Log community sizes
        community_sizes = {}
        for comm_id in partition.values():
            community_sizes[comm_id] = community_sizes.get(comm_id, 0) + 1

        logger.info(f"Community sizes: {dict(sorted(community_sizes.items()))}")

        return partition

    def get_cluster_evidence(
        self,
        ticket_id: str,
        partition: Dict[str, int],
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Get evidence from the same cluster as a ticket.

        Args:
            ticket_id: Target ticket ID
            partition: Community partition from detect_communities()
            top_k: Number of cluster members to return

        Returns:
            List of tickets from the same cluster
        """
        # Get community for this ticket
        community_id = partition.get(ticket_id)

        if community_id is None:
            logger.warning(f"Ticket {ticket_id} not in partition")
            return []

        # Get all tickets in same community
        cluster_members = [
            node_id for node_id, comm_id in partition.items()
            if comm_id == community_id and node_id != ticket_id
        ]

        logger.info(
            f"Found {len(cluster_members)} tickets in same cluster (#{community_id}) "
            f"as {ticket_id}"
        )

        # Get ticket details
        evidence = []
        for member_id in cluster_members[:top_k]:
            node = self.graph.get_node(member_id)
            if node:
                evidence.append({
                    'issue_key': member_id,
                    'summary': node.get('summary', ''),
                    'description': node.get('description', ''),
                    'cluster_id': community_id
                })

        return evidence

    def get_cluster_keywords(
        self,
        partition: Dict[str, int],
        top_n: int = 5
    ) -> Dict[int, List[str]]:
        """
        Extract keywords for each cluster using TF-IDF.

        Args:
            partition: Community partition
            top_n: Top N keywords per cluster

        Returns:
            Dict mapping community_id -> [keywords]
        """
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
        except ImportError:
            logger.error("scikit-learn not installed. Install via: pip install scikit-learn")
            return {}

        cluster_texts = {comm_id: [] for comm_id in set(partition.values())}

        # Group texts by cluster
        for node_id, comm_id in partition.items():
            node = self.graph.get_node(node_id)
            if node:
                text = f"{node.get('summary', '')} {node.get('description', '')}"
                cluster_texts[comm_id].append(text)

        # Extract keywords for each cluster
        cluster_keywords = {}

        for comm_id, texts in cluster_texts.items():
            if not texts or len(texts) < 2:
                continue

            try:
                # TF-IDF to find important terms
                vectorizer = TfidfVectorizer(
                    max_features=100,
                    stop_words='english',
                    min_df=1,
                    max_df=0.9
                )
                tfidf_matrix = vectorizer.fit_transform(texts)

                # Get mean TF-IDF scores
                mean_scores = np.array(tfidf_matrix.mean(axis=0))[0]
                top_indices = mean_scores.argsort()[-top_n:][::-1]

                keywords = [vectorizer.get_feature_names_out()[i] for i in top_indices]
                cluster_keywords[comm_id] = keywords

                logger.info(f"Cluster #{comm_id} keywords: {', '.join(keywords)}")

            except Exception as e:
                logger.warning(f"Failed to extract keywords for cluster {comm_id}: {e}")
                continue

        return cluster_keywords

    def get_cluster_statistics(
        self,
        partition: Dict[str, int]
    ) -> Dict[str, Any]:
        """
        Get statistics about the clustering.

        Args:
            partition: Community partition

        Returns:
            Dict with clustering statistics
        """
        if not partition:
            return {}

        community_sizes = {}
        for comm_id in partition.values():
            community_sizes[comm_id] = community_sizes.get(comm_id, 0) + 1

        sizes = list(community_sizes.values())

        stats = {
            'num_communities': len(community_sizes),
            'num_nodes': len(partition),
            'min_cluster_size': min(sizes) if sizes else 0,
            'max_cluster_size': max(sizes) if sizes else 0,
            'avg_cluster_size': np.mean(sizes) if sizes else 0,
            'median_cluster_size': np.median(sizes) if sizes else 0,
            'community_sizes': community_sizes
        }

        logger.info(
            f"Clustering statistics: {stats['num_communities']} communities, "
            f"avg size {stats['avg_cluster_size']:.1f}"
        )

        return stats

    def _to_networkx(
        self,
        edge_types: Optional[List[str]] = None
    ):
        """
        Convert RequirementGraph to NetworkX graph.

        Args:
            edge_types: Edge types to include (None = all)

        Returns:
            NetworkX Graph object
        """
        import networkx as nx

        nx_graph = nx.Graph()

        # Add nodes
        for node_id in self.graph.get_all_nodes():
            node = self.graph.get_node(node_id)
            if node:
                nx_graph.add_node(node_id, **node)

        # Add edges
        if edge_types is None:
            edge_types = ['depends_on', 'relates_to', 'text_similar', 'blocks']

        for node_id in self.graph.get_all_nodes():
            neighbors = self.graph.get_neighbors(node_id, edge_types=edge_types)
            for neighbor in neighbors:
                nx_graph.add_edge(
                    node_id,
                    neighbor['target'],
                    edge_type=neighbor['edge_type']
                )

        logger.info(
            f"Converted to NetworkX: {nx_graph.number_of_nodes()} nodes, "
            f"{nx_graph.number_of_edges()} edges"
        )

        return nx_graph

    def visualize_clusters(
        self,
        partition: Dict[str, int],
        save_path: Optional[str] = None
    ) -> str:
        """
        Create a text-based visualization of clusters.

        Args:
            partition: Community partition
            save_path: Optional path to save visualization

        Returns:
            Text visualization
        """
        if not partition:
            return "No clusters to visualize"

        # Group by community
        communities = {}
        for node_id, comm_id in partition.items():
            if comm_id not in communities:
                communities[comm_id] = []
            communities[comm_id].append(node_id)

        # Sort by community ID
        sorted_communities = sorted(communities.items())

        # Build visualization
        lines = []
        lines.append("=" * 80)
        lines.append("REQUIREMENT CLUSTERS VISUALIZATION")
        lines.append("=" * 80)
        lines.append("")

        for comm_id, members in sorted_communities:
            lines.append(f"Cluster #{comm_id} ({len(members)} members)")
            lines.append("-" * 80)
            for member in members[:10]:  # Show first 10
                node = self.graph.get_node(member)
                if node:
                    summary = node.get('summary', '')[:60]
                    lines.append(f"  • {member}: {summary}...")
            if len(members) > 10:
                lines.append(f"  ... and {len(members) - 10} more")
            lines.append("")

        visualization = "\n".join(lines)

        if save_path:
            with open(save_path, 'w') as f:
                f.write(visualization)
            logger.info(f"Cluster visualization saved to {save_path}")

        return visualization
