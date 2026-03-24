from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from graph.requirement_graph import get_requirement_graph, RequirementGraph
from graph.gnn_models import VGAELinkPredictor, VGAETrainer

logger = logging.getLogger(__name__)

DEFAULT_THRESHOLD: float = 0.5
MIN_NODES_FOR_GNN: int = 5
MIN_EDGES_FOR_GNN: int = 3
TOP_K_PREDICTIONS: int = 10

GNN_IN_CHANNELS: int = 384
GNN_HIDDEN: int = 128
GNN_LATENT: int = 64


class GNNGapPredictor:
    def __init__(
        self,
        persist_dir: str | Path = "state/requirement_graph",
        threshold: float = DEFAULT_THRESHOLD,
    ) -> None:
        self.persist_dir = Path(persist_dir)
        self.threshold = threshold
        self._model: Optional[VGAELinkPredictor] = None
        self._model_trained: bool = False
        self._calibration_params: Dict[str, float] = {"a": 1.0, "b": 0.0}
        self._load_calibration()

    def ensure_model_trained(
        self, force_retrain: bool = False
    ) -> bool:
        graph = get_requirement_graph()

        if graph.node_count() < MIN_NODES_FOR_GNN:
            logger.info(
                f"[GNN] Graph has {graph.node_count()} nodes < {MIN_NODES_FOR_GNN}. "
                "Using heuristic link prediction."
            )
            return False

        if graph.edge_count() < MIN_EDGES_FOR_GNN:
            logger.info(
                f"[GNN] Graph has {graph.edge_count()} edges < {MIN_EDGES_FOR_GNN}. "
                "VGAE requires edges to learn from. Skipping training."
            )
            return False

        checkpoint_path = self.persist_dir / "vgae_best.pt"

        if checkpoint_path.exists() and not force_retrain:
            self._load_model(graph)
            return True

        logger.info("[GNN] Training VGAE on current requirement graph...")
        try:
            import torch
            data = graph.to_pyg_data()

            self._model = VGAELinkPredictor(
                in_channels=data.x.shape[1],
                hidden_channels=GNN_HIDDEN,
                latent_dim=GNN_LATENT,
            )
            trainer = VGAETrainer(
                model=self._model,
                persist_dir=str(self.persist_dir),
            )
            history = trainer.train(data)
            self._model_trained = True
            logger.info(
                f"[GNN] Training complete. "
                f"Best val_auc={max(history.get('val_auc', [0.0])):.4f}"
            )
            return True

        except Exception as exc:
            logger.error(f"[GNN] Training failed: {exc}", exc_info=True)
            return False

    def predict_missing_links(
        self, issue_key: str
    ) -> List[Dict[str, Any]]:
        graph = get_requirement_graph()

        if not graph.has_node(issue_key):
            logger.warning(f"[GNN] Node {issue_key} not in graph — cannot predict links.")
            return []

        gnn_ready = self.ensure_model_trained()

        if gnn_ready and self._model is not None:
            return self._gnn_predict(issue_key, graph)
        else:
            return self._heuristic_predict(issue_key, graph)

    def format_gap_report(self, issue_key: str) -> str:
        predictions = self.predict_missing_links(issue_key)
        if not predictions:
            return ""

        lines = []
        for pred in predictions:
            conf_pct = round(pred["confidence"] * 100, 1)
            lines.append(
                f"- {pred['target_key']} -- {pred['edge_type_hint']} ({conf_pct}% confidence)\n"
            )

        return ''.join(lines)

    def _gnn_predict(
        self, issue_key: str, graph: RequirementGraph
    ) -> List[Dict[str, Any]]:
        import torch
        self._model.eval()

        try:
            data = graph.to_pyg_data()
            node_ids = data.node_ids
            if issue_key not in node_ids:
                return []
            query_idx = node_ids.index(issue_key)

            with torch.no_grad():
                z = self._model.encode(data.x, data.edge_index)
                query_z = z[query_idx]
                all_probs = (z * query_z).sum(dim=-1).sigmoid()

            existing_neighbours = set(
                data.edge_index[1][data.edge_index[0] == query_idx].tolist()
            )
            existing_neighbours.add(query_idx)

            all_probs_np = all_probs.cpu().numpy()
            predictions = []
            for i, prob in enumerate(all_probs_np):
                if i in existing_neighbours:
                    continue
                if prob >= self.threshold:
                    calib = self._platt_calibrate(float(prob))
                    predictions.append({
                        "target_key": node_ids[i],
                        "edge_prob": round(float(prob), 4),
                        "confidence": round(calib, 4),
                        "edge_type_hint": self._structural_reason(
                            query_idx, i, data
                        ),
                    })

            predictions.sort(key=lambda x: x["confidence"], reverse=True)
            return predictions[:TOP_K_PREDICTIONS]

        except Exception as exc:
            logger.error(f"[GNN] Inference failed: {exc}", exc_info=True)
            return self._heuristic_predict(issue_key, graph)

    def _structural_reason(
        self, src: int, dst: int, data: Any
    ) -> str:
        try:
            import torch
            src_nbrs = set(
                data.edge_index[1][data.edge_index[0] == src].tolist()
            )
            dst_nbrs = set(
                data.edge_index[1][data.edge_index[0] == dst].tolist()
            )
            common = src_nbrs & dst_nbrs
            if len(common) >= 2:
                return f"transitive via {len(common)} common dependencies"
            elif len(common) == 1:
                node_ids = data.node_ids
                common_key = node_ids[list(common)[0]]
                return f"shares dependency on {common_key}"
            else:
                return "latent structural similarity (GNN embedding space)"
        except Exception:
            return "structural similarity"

    def _heuristic_predict(
        self, issue_key: str, graph: RequirementGraph
    ) -> List[Dict[str, Any]]:
        neighbours_q = set(graph.get_neighbours(issue_key))
        if not neighbours_q:
            return []

        predictions = []
        all_nodes = [
            k for k in graph._nodes.keys()
            if k != issue_key and k not in neighbours_q
        ]

        for candidate in all_nodes:
            neighbours_c = set(graph.get_neighbours(candidate))
            common = neighbours_q & neighbours_c
            if not common:
                continue

            union = neighbours_q | neighbours_c
            jaccard = len(common) / max(len(union), 1)

            adamic_adar = sum(
                1.0 / math.log(max(len(graph.get_neighbours(z)), 2))
                for z in common
            )

            score = 0.5 * jaccard + 0.5 * min(adamic_adar / 5.0, 1.0)

            if score >= 0.1:
                predictions.append({
                    "target_key": candidate,
                    "edge_prob": round(score, 4),
                    "confidence": round(score, 4),
                    "edge_type_hint": (
                        f"Jaccard={jaccard:.2f}, "
                        f"Adamic-Adar={adamic_adar:.2f} "
                        f"(heuristic, {len(common)} common deps)"
                    ),
                })

        predictions.sort(key=lambda x: x["confidence"], reverse=True)
        return predictions[:TOP_K_PREDICTIONS]

    def _platt_calibrate(self, raw_prob: float) -> float:
        if raw_prob <= 0:
            return 0.0
        if raw_prob >= 1:
            return 1.0
        log_odds = np.log(raw_prob / (1 - raw_prob))
        calibrated = 1.0 / (1.0 + np.exp(-(self._calibration_params["a"] * log_odds
                                           + self._calibration_params["b"])))
        return float(calibrated)

    def _load_calibration(self) -> None:
        calib_path = self.persist_dir / "platt_params.json"
        if calib_path.exists():
            with open(calib_path) as f:
                self._calibration_params = json.load(f)
            logger.debug(f"[GNN] Loaded Platt params: {self._calibration_params}")

    def _load_model(self, graph: RequirementGraph) -> None:
        import torch
        checkpoint_path = self.persist_dir / "vgae_best.pt"
        try:
            data = graph.to_pyg_data()
            self._model = VGAELinkPredictor(
                in_channels=data.x.shape[1],
                hidden_channels=GNN_HIDDEN,
                latent_dim=GNN_LATENT,
            )
            device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            self._model.load_state_dict(
                torch.load(checkpoint_path, map_location=device)
            )
            self._model.eval()
            self._model_trained = True
            logger.info("[GNN] Loaded VGAE checkpoint.")
        except Exception as exc:
            logger.warning(f"[GNN] Failed to load checkpoint: {exc}")
            self._model = None

    def predict_with_attention(
        self,
        issue_key: str,
        top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Predict dependencies with attention weights for explainability.

        Args:
            issue_key: Source ticket ID
            top_k: Number of predictions to return

        Returns:
            List of predictions with attention weights explaining importance
        """
        graph = get_requirement_graph()

        if not graph.has_node(issue_key):
            logger.warning(f"[GNN] Node {issue_key} not in graph — cannot predict with attention.")
            return []

        gnn_ready = self.ensure_model_trained()

        if gnn_ready and self._model is not None:
            return self._gnn_predict_with_attention(issue_key, graph, top_k)
        else:
            # Fallback to heuristic with explanation
            return self._heuristic_predict_with_explanation(issue_key, graph, top_k)

    def _gnn_predict_with_attention(
        self,
        issue_key: str,
        graph: RequirementGraph,
        top_k: int
    ) -> List[Dict[str, Any]]:
        """
        GNN prediction with attention-based explanations.
        """
        import torch

        self._model.eval()

        try:
            data = graph.to_pyg_data()
            node_ids = data.node_ids

            if issue_key not in node_ids:
                return []

            query_idx = node_ids.index(issue_key)

            with torch.no_grad():
                z = self._model.encode(data.x, data.edge_index)
                query_z = z[query_idx]

                # Compute attention-weighted similarities
                attention_scores = {}

                for i, other_id in enumerate(node_ids):
                    if i == query_idx:
                        continue

                    other_z = z[i]

                    # Attention mechanism: feature-wise attention
                    attention = self._compute_attention(query_z, other_z)

                    # Inner product for similarity
                    similarity = torch.dot(query_z, other_z).item()

                    attention_scores[other_id] = {
                        'similarity': similarity,
                        'attention': attention,
                        'attention_weighted_similarity': similarity * attention.mean().item()
                    }

            # Filter existing neighbors
            existing_neighbours = set(
                data.edge_index[1][data.edge_index[0] == query_idx].tolist()
            )
            existing_neighbours.add(query_idx)

            # Sort by attention-weighted similarity
            sorted_predictions = sorted(
                attention_scores.items(),
                key=lambda x: x[1]['attention_weighted_similarity'],
                reverse=True
            )

            # Format results with explanations
            results = []
            for target_id, scores in sorted_predictions[:top_k]:
                if target_id in existing_neighbours:
                    continue

                # Apply calibration
                prob = torch.sigmoid(torch.tensor(scores['similarity'])).item()
                calib = self._platt_calibrate(prob)

                if calib < self.threshold:
                    continue

                target_node = graph.get_node(target_id)

                explanation = self._explain_attention(
                    issue_key,
                    target_id,
                    scores['attention'],
                    graph.get_node(issue_key),
                    target_node
                )

                results.append({
                    'target_key': target_id,
                    'probability': calib,
                    'attention_weights': scores['attention'].tolist()[:10],  # Top 10 dimensions
                    'explanation': explanation,
                    'edge_type_hint': explanation.split(';')[0].strip()
                })

            return results

        except Exception as exc:
            logger.error(f"[GNN] Attention-based inference failed: {exc}", exc_info=True)
            return self._heuristic_predict_with_explanation(issue_key, graph, top_k)

    def _compute_attention(
        self,
        emb1: torch.Tensor,
        emb2: torch.Tensor
    ) -> torch.Tensor:
        """
        Compute attention weights between two embeddings.

        Uses softmax over absolute differences in each dimension.
        Higher attention = more similar in that dimension.
        """
        # Absolute difference per dimension
        diff = torch.abs(emb1 - emb2)

        # Convert to attention (lower diff = higher attention)
        # Use inverse with temperature scaling
        temperature = 1.0
        attention = torch.softmax(-diff / temperature, dim=0)

        return attention

    def _explain_attention(
        self,
        node1_id: str,
        node2_id: str,
        attention: torch.Tensor,
        node1: dict,
        node2: dict
    ) -> str:
        """
        Generate human-readable explanation from attention weights.
        """
        # Get top attended dimensions
        top_dims = torch.topk(attention, k=min(5, len(attention))).indices

        explanations = []

        # Add semantic explanation based on node content
        if node1 and node2:
            summary1 = node1.get('summary', '')[:50]
            summary2 = node2.get('summary', '')[:50]

            # Check for keyword overlap
            words1 = set(summary1.lower().split())
            words2 = set(summary2.lower().split())
            overlap = words1 & words2

            if overlap and len(overlap) >= 2:
                explanations.append(f"Shared keywords: {', '.join(list(overlap)[:3])}")

            # Check attention distribution
            attention_variance = attention.var().item()
            if attention_variance > 0.01:
                explanations.append(
                    f"Strong latent similarity (attention variance: {attention_variance:.3f})"
                )
            else:
                explanations.append("Distributed similarity across multiple features")

        # Add attention weight info
        if len(top_dims) > 0:
            top_attention_values = attention[top_dims].tolist()
            max_attention = max(top_attention_values)
            if max_attention > 0.7:
                explanations.append(f"Focused similarity (max attention: {max_attention:.2f})")

        # Add structural info
        try:
            graph = get_requirement_graph()
            neighbors1 = graph.get_neighbours(node1_id)
            neighbors2 = graph.get_neighbours(node2_id)

            common = set([n['target'] for n in neighbors1]) & set([n['target'] for n in neighbors2])
            if len(common) > 0:
                explanations.append(f"Connected via {len(common)} common neighbor(s)")
        except:
            pass

        if explanations:
            base = f"Related to {node2_id}"
            return base + "; " + "; ".join(explanations)
        else:
            return f"Related to {node2_id} (latent similarity in embedding space)"

    def _heuristic_predict_with_explanation(
        self,
        issue_key: str,
        graph: RequirementGraph,
        top_k: int
    ) -> List[Dict[str, Any]]:
        """
        Heuristic prediction with detailed explanations.
        """
        neighbours_q = set(graph.get_neighbours(issue_key))
        if not neighbours_q:
            return []

        predictions = []
        all_nodes = [
            k for k in graph._nodes.keys()
            if k != issue_key and k not in neighbours_q
        ]

        for candidate in all_nodes[:top_k * 2]:  # Get more candidates
            neighbours_c = set(graph.get_neighbours(candidate))
            common = neighbours_q & neighbours_c
            if not common:
                continue

            union = neighbours_q | neighbours_c
            jaccard = len(common) / max(len(union), 1)

            adamic_adar = sum(
                1.0 / math.log(max(len(graph.get_neighbours(z)), 2))
                for z in common
            )

            score = 0.5 * jaccard + 0.5 * min(adamic_adar / 5.0, 1.0)

            if score >= 0.1:
                # Build explanation
                explanations = []
                explanations.append(f"Jaccard similarity: {jaccard:.3f}")
                explanations.append(f"Adamic-Adar: {adamic_adar:.3f}")
                explanations.append(f"Common dependencies: {len(common)}")

                # List common dependencies
                if len(common) <= 3:
                    explanations.append(f"Shared: {', '.join(list(common))}")

                predictions.append({
                    'target_key': candidate,
                    'probability': round(score, 4),
                    'explanation': '; '.join(explanations),
                    'edge_type_hint': f"heuristic via {len(common)} common deps",
                    'attention_weights': []  # Empty for heuristic
                })

        predictions.sort(key=lambda x: x['probability'], reverse=True)
        return predictions[:top_k]

    def compute_feature_importance(
        self,
        issue_key: str,
        top_k: int = 5
    ) -> Dict[str, float]:
        """
        Compute which embedding features are most important for a node's predictions.

        Args:
            issue_key: Node to analyze
            top_k: Top K features to return

        Returns:
            Dict mapping feature_name -> importance_score
        """
        graph = get_requirement_graph()

        if not graph.has_node(issue_key):
            return {}

        gnn_ready = self.ensure_model_trained()

        if not gnn_ready or self._model is None:
            logger.info(f"Model not available for feature importance analysis of {issue_key}")
            return {}

        try:
            import torch

            data = graph.to_pyg_data()
            node_ids = data.node_ids

            if issue_key not in node_ids:
                return {}

            query_idx = node_ids.index(issue_key)

            with torch.no_grad():
                z = self._model.encode(data.x, data.edge_index)
                query_z = z[query_idx]

                # Feature importance based on embedding magnitude
                importance = {}
                for i, val in enumerate(query_z.cpu().numpy()):
                    importance[f'dim_{i}'] = abs(val)

                # Sort and return top K
                sorted_importance = sorted(
                    importance.items(),
                    key=lambda x: x[1],
                    reverse=True
                )[:top_k]

                logger.info(
                    f"Feature importance for {issue_key}: "
                    f"top feature is dim_{sorted_importance[0][0]} "
                    f"with score {sorted_importance[0][1]:.4f}"
                )

                return dict(sorted_importance)

        except Exception as e:
            logger.error(f"Feature importance computation failed: {e}")
            return {}

    def visualize_prediction(
        self,
        issue_key: str,
        target_id: str,
        save_path: Optional[str] = None
    ) -> str:
        """
        Create visual explanation of a prediction.

        Args:
            issue_key: Source ticket
            target_id: Target ticket
            save_path: Optional path to save visualization

        Returns:
            Text-based visualization
        """
        predictions = self.predict_with_attention(issue_key, top_k=10)

        # Find the target
        target_pred = None
        for pred in predictions:
            if pred['target_key'] == target_id:
                target_pred = pred
                break

        if not target_pred:
            return f"No prediction found for {target_id} from {issue_key}"

        # Create visualization
        viz_lines = []
        viz_lines.append("=" * 80)
        viz_lines.append(f"PREDICTION EXPLANATION: {issue_key} → {target_id}")
        viz_lines.append("=" * 80)
        viz_lines.append("")

        # Probability
        prob_pct = target_pred['probability'] * 100
        viz_lines.append(f"**Probability:** {prob_pct:.1f}%")
        viz_lines.append("")

        # Attention weights visualization
        attention_weights = target_pred.get('attention_weights', [])
        if attention_weights:
            viz_lines.append("**Top Attention Dimensions:**")
            for i, weight in enumerate(attention_weights[:10], 1):
                bar_length = int(weight * 40)
                bar = '█' * bar_length
                viz_lines.append(f"  Dim {i}: {bar} {weight:.3f}")
            viz_lines.append("")

        # Explanation
        viz_lines.append("**Explanation:**")
        viz_lines.append(f"  {target_pred['explanation']}")
        viz_lines.append("")

        # Additional info
        viz_lines.append("**Prediction Type:**")
        if target_pred['attention_weights']:
            viz_lines.append("  GNN-based with attention mechanism")
        else:
            viz_lines.append("  Heuristic-based (common neighbors)")
        viz_lines.append("")

        visualization = "\n".join(viz_lines)

        if save_path:
            with open(save_path, 'w') as f:
                f.write(visualization)
            logger.info(f"Prediction visualization saved to {save_path}")

        return visualization


_gnn_gap_predictor: Optional[GNNGapPredictor] = None


def get_gnn_gap_predictor() -> GNNGapPredictor:
    global _gnn_gap_predictor
    if _gnn_gap_predictor is None:
        _gnn_gap_predictor = GNNGapPredictor()
    return _gnn_gap_predictor
