"""
GNN Models for Requirements Dependency Link Prediction

Implements a Variational Graph Autoencoder (VGAE) for predicting missing
dependency edges in the requirements graph.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F

logger = logging.getLogger(__name__)


class GCNEncoder(nn.Module):
    """
    Two-layer GCN encoder producing mean and log variance for VGAE.

    Parameters
    ----------
    in_channels : int
        Input feature dimension (Sentence-BERT: 384).
    hidden_channels : int
        Hidden layer dimension.
    out_channels : int
        Latent space dimension.
    """

    def __init__(
        self,
        in_channels: int,
        hidden_channels: int = 128,
        out_channels: int = 64,
    ) -> None:
        super().__init__()
        try:
            from torch_geometric.nn import GCNConv
        except ImportError as exc:
            raise ImportError(
                "torch_geometric is required: pip install torch_geometric"
            ) from exc

        self.conv1 = GCNConv(in_channels, hidden_channels, cached=True)
        self.conv_mu = GCNConv(hidden_channels, out_channels, cached=True)
        self.conv_logstd = GCNConv(hidden_channels, out_channels, cached=True)

    def forward(
        self, x: torch.Tensor, edge_index: torch.Tensor
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        h = self.conv1(x, edge_index).relu()
        h = F.dropout(h, p=0.5, training=self.training)
        mu = self.conv_mu(h, edge_index)
        logstd = self.conv_logstd(h, edge_index)
        return mu, logstd


class VGAELinkPredictor(nn.Module):
    """
    Variational Graph Autoencoder for requirements link prediction.

    Wraps VGAE with GCN encoder, inner-product decoder, and ELBO training objective.
    """

    def __init__(
        self,
        in_channels: int,
        hidden_channels: int = 128,
        latent_dim: int = 64,
    ) -> None:
        super().__init__()
        self.encoder = GCNEncoder(in_channels, hidden_channels, latent_dim)
        self.mu: Optional[torch.Tensor] = None
        self.logstd: Optional[torch.Tensor] = None
        self.z: Optional[torch.Tensor] = None

    def encode(
        self, x: torch.Tensor, edge_index: torch.Tensor
    ) -> torch.Tensor:
        """Encode graph into latent space and sample Z."""
        self.mu, self.logstd = self.encoder(x, edge_index)
        self.logstd = self.logstd.clamp(max=10)

        if self.training:
            std = self.logstd.exp()
            eps = torch.randn_like(std)
            self.z = self.mu + eps * std
        else:
            self.z = self.mu

        return self.z

    def decode(
        self,
        z: torch.Tensor,
        edge_index: torch.Tensor,
    ) -> torch.Tensor:
        """Inner-product decoder for edge probabilities."""
        row, col = edge_index
        return (z[row] * z[col]).sum(dim=-1).sigmoid()

    def decode_all(self, z: torch.Tensor) -> torch.Tensor:
        """Decode all N×N node pairs (for inference on small graphs)."""
        return torch.sigmoid(torch.mm(z, z.t()))

    def kl_loss(self) -> torch.Tensor:
        """KL divergence from standard normal prior."""
        return -0.5 * torch.mean(
            1 + 2 * self.logstd - self.mu.pow(2) - (2 * self.logstd).exp()
        )

    def recon_loss(
        self,
        z: torch.Tensor,
        pos_edge_index: torch.Tensor,
        neg_edge_index: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        """Binary cross-entropy reconstruction loss with positive-edge reweighting."""
        N = z.size(0)
        E_pos = pos_edge_index.size(1)
        pos_weight = float(N * N - E_pos) / max(E_pos, 1)

        pos_pred = self.decode(z, pos_edge_index)
        pos_loss = F.binary_cross_entropy(
            pos_pred,
            torch.ones_like(pos_pred),
            weight=torch.tensor(pos_weight).to(z.device)
        )

        if neg_edge_index is None:
            neg_edge_index = self._sample_negative_edges(pos_edge_index, N)

        neg_pred = self.decode(z, neg_edge_index)
        neg_loss = F.binary_cross_entropy(
            neg_pred,
            torch.zeros_like(neg_pred)
        )

        return pos_loss + neg_loss

    def elbo_loss(
        self,
        z: torch.Tensor,
        pos_edge_index: torch.Tensor,
        neg_edge_index: Optional[torch.Tensor] = None,
        kl_weight: float = 1.0,
    ) -> torch.Tensor:
        """Full ELBO loss: reconstruction + KL divergence."""
        return self.recon_loss(z, pos_edge_index, neg_edge_index) + \
               kl_weight * self.kl_loss()

    @staticmethod
    def _sample_negative_edges(
        pos_edge_index: torch.Tensor,
        num_nodes: int,
        num_neg: Optional[int] = None,
    ) -> torch.Tensor:
        """Randomly sample negative (absent) edges."""
        if num_neg is None:
            num_neg = pos_edge_index.size(1)

        pos_set = set(
            zip(pos_edge_index[0].tolist(), pos_edge_index[1].tolist())
        )
        neg_edges = []
        max_attempts = num_neg * 10
        attempts = 0
        while len(neg_edges) < num_neg and attempts < max_attempts:
            i = torch.randint(num_nodes, (1,)).item()
            j = torch.randint(num_nodes, (1,)).item()
            if i != j and (i, j) not in pos_set:
                neg_edges.append([i, j])
                pos_set.add((i, j))
            attempts += 1

        if not neg_edges:
            return torch.zeros((2, 0), dtype=torch.long)

        return torch.tensor(neg_edges, dtype=torch.long).t()


class CodeEntityGNN(nn.Module):
    """
    GNN for per-node code anomaly detection (used by CodeGuard).

    Novel contribution: Performs node-level binary classification on the
    Code Entity Graph (CEG) built from AST analysis to detect naming
    violations, missing documentation, and structural anomalies.

    Architecture: 2-layer GCN → sigmoid per node
    Input:  node features from ASTGraphBuilder (6 dims)
    Output: per-node anomaly score ∈ [0, 1]  (0=compliant, 1=violation)

    The model is used in two modes:
    1. Heuristic mode (untrained): uses rule-based thresholds on raw features
    2. Trained mode: learns violation patterns from historical code reviews
       (feedback when developers accept/reject CodeGuard suggestions)
    """

    CODE_FEATURE_DIM = 6  # must match ASTGraphBuilder.to_feature_matrix()

    def __init__(
        self,
        in_channels: int = 6,
        hidden_channels: int = 32,
    ) -> None:
        super().__init__()
        try:
            from torch_geometric.nn import GCNConv
        except ImportError as exc:
            raise ImportError(
                "torch_geometric is required: pip install torch_geometric"
            ) from exc

        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, 1)

    def forward(
        self, x: torch.Tensor, edge_index: torch.Tensor
    ) -> torch.Tensor:
        """
        Forward pass.

        Returns:
            Tensor of shape [N] with per-node anomaly probabilities.
        """
        h = self.conv1(x, edge_index).relu()
        h = F.dropout(h, p=0.3, training=self.training)
        out = self.conv2(h, edge_index).squeeze(-1).sigmoid()
        return out

    @torch.no_grad()
    def score_nodes(
        self,
        x: torch.Tensor,
        edge_index: torch.Tensor,
    ) -> torch.Tensor:
        """Inference-mode anomaly scoring."""
        self.eval()
        return self.forward(x, edge_index)

    @staticmethod
    def heuristic_score(node_features) -> "torch.Tensor":
        """
        Rule-based anomaly scoring when model is not trained.

        Features (idx): 0=name_len, 1=has_docstring, 2=complexity,
                         3=naming_score, 4=is_public, 5=is_class

        Violation if: naming_score < 0.5  OR
                      (is_public AND NOT has_docstring AND complexity > 0.25)
        """
        import torch as _torch
        x = _torch.tensor(node_features, dtype=_torch.float)
        naming_violation = (x[:, 3] < 0.5).float()
        doc_violation = (
            (x[:, 4] > 0.5) & (x[:, 1] < 0.5) & (x[:, 2] > 0.25)
        ).float()
        score = (naming_violation + doc_violation).clamp(max=1.0)
        return score


class SDLCGraphClassifier(nn.Module):
    """
    GNN classifier for release risk prediction (used by ReleaseGuard).

    Novel contribution: Cross-phase message passing over the SDLC Knowledge
    Graph enables release risk prediction using signals from ALL prior phases
    (requirements, BRD quality, code review, test coverage) rather than
    only release-time checklist results.

    Architecture:
      3-layer GCN encoder → global attention pooling → 3-class MLP head
      Output: P(GREEN), P(AMBER), P(RED)

    Node features: 8-dim (from SDLCKnowledgeGraph.to_pyg_data_for_ticket):
      [node_type_onehot(5), completion, quality_score, risk_flag]

    Training: Supervised on historical tickets with known release verdicts.
    Cold-start: Falls back to deterministic audit score when < 10 labelled
    examples are available (ensures system works from day one).

    Explainability: Attention weights from the pooling layer identify which
    phase (node type) most strongly influenced the prediction — supporting
    the "explainable predictions" research theme.
    """

    SDLC_FEATURE_DIM = 8  # must match SDLCKnowledgeGraph.NODE_FEATURE_DIM

    def __init__(
        self,
        in_channels: int = 8,
        hidden_channels: int = 64,
        num_classes: int = 3,
    ) -> None:
        super().__init__()
        try:
            from torch_geometric.nn import GCNConv, global_add_pool
        except ImportError as exc:
            raise ImportError(
                "torch_geometric is required: pip install torch_geometric"
            ) from exc

        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, hidden_channels)
        self.conv3 = GCNConv(hidden_channels, hidden_channels // 2)

        # Attention pooling: learn which phase nodes matter most
        self.attention = nn.Linear(hidden_channels // 2, 1)

        # Classification head
        self.classifier = nn.Sequential(
            nn.Linear(hidden_channels // 2, 32),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(32, num_classes),
        )

    def forward(
        self,
        x: torch.Tensor,
        edge_index: torch.Tensor,
        batch: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Forward pass.

        Args:
            x:          Node feature matrix [N, in_channels]
            edge_index: Edge index [2, E]
            batch:      Batch assignment for graph-level pooling [N]
                        (None = single graph)

        Returns:
            (logits, attention_weights)
            logits:            [B, 3]  class logits
            attention_weights: [N, 1]  per-node attention scores
        """
        try:
            from torch_geometric.nn import global_add_pool
        except ImportError:
            pass

        h = self.conv1(x, edge_index).relu()
        h = F.dropout(h, p=0.3, training=self.training)
        h = self.conv2(h, edge_index).relu()
        h = self.conv3(h, edge_index).relu()

        # Attention-based graph pooling
        attn = torch.sigmoid(self.attention(h))  # [N, 1]
        h_weighted = h * attn                     # [N, hidden//2]

        # Sum-pool over all nodes (batch support)
        if batch is None:
            graph_repr = h_weighted.sum(dim=0, keepdim=True)  # [1, hidden//2]
        else:
            from torch_scatter import scatter_add
            graph_repr = scatter_add(h_weighted, batch, dim=0)

        logits = self.classifier(graph_repr)  # [B, 3]
        return logits, attn

    @torch.no_grad()
    def predict(
        self,
        x: torch.Tensor,
        edge_index: torch.Tensor,
    ) -> Dict[str, Any]:
        """
        Inference: predict release risk with attention explanation.

        Returns:
            {
              'probabilities': {'GREEN': float, 'AMBER': float, 'RED': float},
              'predicted_verdict': str,
              'attention_weights': list[float],
              'risk_score': float   (1.0 = RED, 0.0 = GREEN)
            }
        """
        self.eval()
        logits, attn = self.forward(x, edge_index)
        probs = F.softmax(logits, dim=-1).squeeze(0)

        labels = ["GREEN", "AMBER", "RED"]
        pred_idx = int(probs.argmax().item())

        risk_score = probs[2].item() + 0.5 * probs[1].item()  # weighted toward RED

        return {
            "probabilities": {
                lab: float(probs[i].item()) for i, lab in enumerate(labels)
            },
            "predicted_verdict": labels[pred_idx],
            "attention_weights": attn.squeeze(-1).tolist(),
            "risk_score": float(risk_score),
        }


class SDLCClassifierTrainer:
    """
    Trains SDLCGraphClassifier on historical ticket lifecycle data.

    Triggered by ReleaseGuard when enough labelled tickets accumulate
    (configurable threshold, default 10).
    """

    def __init__(
        self,
        model: SDLCGraphClassifier,
        persist_dir: str = "state/sdlc_knowledge_graph",
        lr: float = 0.005,
        epochs: int = 100,
    ) -> None:
        self.model = model
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.lr = lr
        self.epochs = epochs
        self.optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    def train(self, dataset: List[Tuple[Any, int]]) -> Dict[str, Any]:
        """
        Train on a list of (pyg_data, label) pairs.

        Returns training history dict.
        """
        if not dataset:
            logger.warning("[SDLCClassifier] Empty dataset — skipping training")
            return {}

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = self.model.to(device)

        history = {"loss": [], "accuracy": []}

        for epoch in range(1, self.epochs + 1):
            self.model.train()
            epoch_loss = 0.0
            correct = 0

            for data, label in dataset:
                data = data.to(device)
                self.optimizer.zero_grad()
                logits, _ = self.model(data.x, data.edge_index)
                target = torch.tensor([label], dtype=torch.long, device=device)
                loss = F.cross_entropy(logits, target)
                loss.backward()
                self.optimizer.step()
                epoch_loss += float(loss)
                pred = int(logits.argmax(dim=-1).item())
                correct += int(pred == label)

            acc = correct / max(len(dataset), 1)
            history["loss"].append(epoch_loss / max(len(dataset), 1))
            history["accuracy"].append(acc)

            if epoch % 20 == 0:
                logger.info(
                    f"[SDLCClassifier] Epoch {epoch:3d} | "
                    f"loss={epoch_loss/len(dataset):.4f} | acc={acc:.3f}"
                )

        torch.save(
            self.model.state_dict(),
            self.persist_dir / "sdlc_classifier.pt",
        )
        logger.info(
            f"[SDLCClassifier] Training complete. "
            f"Final acc={history['accuracy'][-1]:.3f}"
        )
        return history


class VGAETrainer:
    """
    Trains the VGAE on the requirement graph using ELBO.

    Parameters
    ----------
    model : VGAELinkPredictor
    persist_dir : Path
        Directory for saving model checkpoints.
    lr : float
        Adam learning rate.
    epochs : int
        Maximum training epochs.
    warmup_epochs : int
        KL annealing warmup period.
    patience : int
        Early stopping patience.
    """

    def __init__(
        self,
        model: VGAELinkPredictor,
        persist_dir: str = "state/requirement_graph",
        lr: float = 0.01,
        epochs: int = 300,
        warmup_epochs: int = 50,
        patience: int = 30,
    ) -> None:
        self.model = model
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.lr = lr
        self.epochs = epochs
        self.warmup_epochs = warmup_epochs
        self.patience = patience
        self.optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    def train(self, data: Any) -> Dict[str, List[float]]:
        """Full training loop on PyG Data object."""
        try:
            from torch_geometric.utils import (
                train_test_split_edges,
                negative_sampling,
            )
            from sklearn.metrics import roc_auc_score
        except ImportError as exc:
            raise ImportError(
                "torch_geometric and scikit-learn are required for training."
            ) from exc

        data = train_test_split_edges(data, val_ratio=0.1, test_ratio=0.1)
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = self.model.to(device)
        data = data.to(device)

        history: Dict[str, List[float]] = {"train_loss": [], "val_auc": []}
        best_val_auc = 0.0
        patience_counter = 0

        for epoch in range(1, self.epochs + 1):
            kl_weight = min(1.0, epoch / max(self.warmup_epochs, 1))

            self.model.train()
            self.optimizer.zero_grad()
            z = self.model.encode(data.x, data.train_pos_edge_index)
            neg_edges = negative_sampling(
                edge_index=data.train_pos_edge_index,
                num_nodes=data.num_nodes,
                num_neg_samples=data.train_pos_edge_index.size(1),
            )
            loss = self.model.elbo_loss(
                z, data.train_pos_edge_index, neg_edges, kl_weight=kl_weight
            )
            loss.backward()
            self.optimizer.step()
            history["train_loss"].append(float(loss))

            if epoch % 10 == 0:
                self.model.eval()
                with torch.no_grad():
                    z = self.model.encode(data.x, data.train_pos_edge_index)
                    val_auc = self._compute_auc(
                        z,
                        data.val_pos_edge_index,
                        data.val_neg_edge_index,
                        roc_auc_score,
                    )
                history["val_auc"].append(val_auc)
                logger.info(
                    f"Epoch {epoch:3d} | loss={loss:.4f} | "
                    f"val_auc={val_auc:.4f} | beta={kl_weight:.3f}"
                )

                if val_auc > best_val_auc:
                    best_val_auc = val_auc
                    patience_counter = 0
                    torch.save(
                        self.model.state_dict(),
                        self.persist_dir / "vgae_best.pt",
                    )
                else:
                    patience_counter += 1
                    if patience_counter >= self.patience // 10:
                        logger.info(
                            f"Early stopping at epoch {epoch} "
                            f"(best val_auc={best_val_auc:.4f})"
                        )
                        break

        best_ckpt = self.persist_dir / "vgae_best.pt"
        if best_ckpt.exists():
            self.model.load_state_dict(torch.load(best_ckpt, map_location=device))
            logger.info(f"Loaded best checkpoint (val_auc={best_val_auc:.4f})")

        return history

    @staticmethod
    def _compute_auc(
        z: torch.Tensor,
        pos_edge_index: torch.Tensor,
        neg_edge_index: torch.Tensor,
        roc_auc_fn: Any,
    ) -> float:
        """Compute ROC-AUC on val/test edges."""
        if pos_edge_index is None or neg_edge_index is None:
            return 0.5
        pos_preds = (
            (z[pos_edge_index[0]] * z[pos_edge_index[1]])
            .sum(dim=-1).sigmoid().cpu().numpy()
        )
        neg_preds = (
            (z[neg_edge_index[0]] * z[neg_edge_index[1]])
            .sum(dim=-1).sigmoid().cpu().numpy()
        )
        import numpy as np
        y_true = np.concatenate([np.ones(len(pos_preds)), np.zeros(len(neg_preds))])
        y_pred = np.concatenate([pos_preds, neg_preds])
        try:
            return float(roc_auc_fn(y_true, y_pred))
        except Exception:
            return 0.5
