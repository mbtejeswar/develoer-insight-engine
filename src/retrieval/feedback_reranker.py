"""
Feedback-Driven Reranker: Online Learning-to-Rank from BA/Dev Feedback
=======================================================================

Implements an online Learning-to-Rank (LTR) model that learns to reweight
the dense (semantic similarity) and sparse (BM25) retrieval scores based
on relevance feedback from Business Analysts and Developers.

Architecture
------------
Score(d | q) = σ( w₁·s_dense(d,q) + w₂·s_bm25(d,q) + w₃·s_prior(d) )

where:
  - s_dense  : cosine similarity from Sentence-BERT embeddings (∈ [0,1])
  - s_bm25   : BM25 score, min-max normalised (∈ [0,1])
  - s_prior  : validation rate of ticket d (fraction of gaps marked valid)
  - w₁,w₂,w₃: learnable weights, updated online via SGD on cross-entropy loss

The formulation is a simplified pointwise LTR model. For a POC this is
preferred over pairwise/listwise LTR since it requires far fewer labelled
pairs and converges quickly on small corpora (< 1000 tickets).

Online Update Rule (Stochastic Gradient Descent)
-------------------------------------------------
  L  = -[ y·log(ŷ) + (1-y)·log(1-ŷ) ]   (binary cross-entropy)
  ŷ  = σ(w · f)                            (logistic prediction)
  w  ← w - η · (ŷ - y) · f               (SGD step)

where y ∈ {0,1} is the binary relevance label from feedback and f = [s_dense,
s_bm25, s_prior] is the feature vector.

Academic References
-------------------
[1] Liu, T.-Y. (2009). Learning to rank for information retrieval.
    Foundations and Trends in Information Retrieval, 3(3), 225-331.
    https://dl.acm.org/doi/10.1561/1500000016

[2] Joachims, T. (2002). Optimizing search engines using clickthrough data.
    In Proceedings of KDD 2002. https://dl.acm.org/doi/10.1145/775047.775067
    Implicit feedback model basis for binary relevance from BA actions.

[3] Christiano, P., et al. (2017). Deep reinforcement learning from human
    preferences. NeurIPS 2017. https://arxiv.org/abs/1706.03741
    Conceptual basis for incorporating human preference signals into ranking.

[4] Schuth, A., et al. (2016). Multileave gradient descent for fast online
    learning to rank. In WSDM 2016. https://dl.acm.org/doi/10.1145/2835776.2835804

Author: Research Enhancement Layer — M.Tech Project
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
#  Data structures
# ─────────────────────────────────────────────────────────────

@dataclass
class FeedbackRecord:
    """
    A single feedback signal from a BA or developer.

    Attributes
    ----------
    issue_key : str
        The JIRA ticket that was analysed.
    gap_category : str
        One of: functional, technical, data, edge_cases, security,
        dependencies, testing.
    relevant : bool
        True = gap was a real, valid finding; False = false positive.
    retrieved_by : str
        Which retrieved example inspired this gap detection
        ('dense', 'bm25', 'hybrid', 'direct'). Used to attribute credit.
    source_ticket : str, optional
        The retrieved example ticket that contributed to the gap.
    """
    issue_key: str
    gap_category: str
    relevant: bool
    retrieved_by: str = "direct"
    source_ticket: Optional[str] = None


# ─────────────────────────────────────────────────────────────
#  Per-ticket prior: validation rate
# ─────────────────────────────────────────────────────────────

class TicketPrior:
    """
    Maintains a running relevance prior per source ticket.

    prior(d) = (# times d's retrieved gaps were validated) /
               (# times d was retrieved + α)     [Laplace-smoothed]

    This models the historical usefulness of each past ticket as a
    retrieval example — tickets that consistently produce valid gaps
    get boosted in the feature vector.

    Parameters
    ----------
    alpha : float
        Laplace smoothing constant (default 1.0 = uniform prior).
    persist_path : Path
        JSON file to persist counts between restarts.
    """

    def __init__(
        self,
        alpha: float = 1.0,
        persist_path: Path = Path("state/ticket_priors.json"),
    ) -> None:
        self.alpha = alpha
        self.persist_path = persist_path
        # counts[ticket_id] = {"valid": int, "invalid": int}
        self.counts: Dict[str, Dict[str, int]] = {}
        self._load()

    def update(self, source_ticket: str, relevant: bool) -> None:
        if source_ticket not in self.counts:
            self.counts[source_ticket] = {"valid": 0, "invalid": 0}
        key = "valid" if relevant else "invalid"
        self.counts[source_ticket][key] += 1
        self._save()

    def score(self, ticket_id: str) -> float:
        """
        Return Laplace-smoothed relevance probability for ticket_id.
        Score ∈ (0, 1); defaults to 0.5 (uniform prior) if unseen.
        """
        if ticket_id not in self.counts:
            return 0.5  # uninformative prior
        c = self.counts[ticket_id]
        valid = c.get("valid", 0)
        total = valid + c.get("invalid", 0)
        return (valid + self.alpha) / (total + 2 * self.alpha)

    def _save(self) -> None:
        self.persist_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.persist_path, "w") as f:
            json.dump(self.counts, f, indent=2)

    def _load(self) -> None:
        if self.persist_path.exists():
            with open(self.persist_path) as f:
                self.counts = json.load(f)


# ─────────────────────────────────────────────────────────────
#  Online LTR Weight Learner
# ─────────────────────────────────────────────────────────────

class OnlineLTRWeights:
    """
    Learns reranking weights online via SGD on binary cross-entropy.

    State
    -----
    w : np.ndarray shape (3,)
        [w_dense, w_bm25, w_prior] — initialised to uniform 1/3.
    n_updates : int
        Total number of weight updates applied.

    The learning rate follows a decaying schedule η_t = η₀ / (1 + β·t)
    to satisfy Robbins-Monro convergence conditions [1].

    Reference [1]: Robbins, H., & Monro, S. (1951). A stochastic
    approximation method. Annals of Mathematical Statistics, 22(3), 400-407.
    """

    N_FEATURES = 3  # [dense_score, bm25_score, prior_score]

    def __init__(
        self,
        eta0: float = 0.1,
        decay: float = 0.01,
        persist_path: Path = Path("state/ltr_weights.json"),
    ) -> None:
        self.eta0 = eta0
        self.decay = decay
        self.persist_path = persist_path
        self.w = np.ones(self.N_FEATURES) / self.N_FEATURES
        self.n_updates: int = 0
        self._load()

    def update(self, features: np.ndarray, label: int) -> None:
        """
        Single SGD step.

        Parameters
        ----------
        features : np.ndarray shape (3,)
            [s_dense, s_bm25, s_prior] for one (query, doc) pair.
        label : int
            1 if relevant, 0 if not relevant.
        """
        y_hat = self._sigmoid(np.dot(self.w, features))
        eta_t = self.eta0 / (1 + self.decay * self.n_updates)
        gradient = (y_hat - label) * features
        self.w -= eta_t * gradient
        # Project onto probability simplex (w ≥ 0, sum ≤ 3 — soft constraint)
        self.w = np.clip(self.w, 0.01, None)
        self.n_updates += 1
        self._save()
        logger.debug(
            f"LTR weights updated (n={self.n_updates}): "
            f"w_dense={self.w[0]:.3f}, w_bm25={self.w[1]:.3f}, "
            f"w_prior={self.w[2]:.3f}"
        )

    def rerank(
        self,
        candidates: List[Dict[str, Any]],
        ticket_prior: TicketPrior,
    ) -> List[Dict[str, Any]]:
        """
        Rerank retrieval candidates using learned weights.

        Adds a 'reranked_score' field to each candidate dict.

        Parameters
        ----------
        candidates : list of dicts
            Output of TicketStore.retrieve(). Must contain dense_score,
            bm25_score, and issue_key.
        ticket_prior : TicketPrior
            For fetching per-ticket prior scores.

        Returns
        -------
        List[dict]
            Sorted descending by reranked_score.
        """
        # Normalise BM25 scores to [0,1] within this result set
        bm25_vals = np.array([c["bm25_score"] for c in candidates])
        bm25_max = bm25_vals.max() if bm25_vals.max() > 0 else 1.0
        bm25_norm = bm25_vals / bm25_max

        for i, candidate in enumerate(candidates):
            f = np.array([
                float(candidate["dense_score"]),
                float(bm25_norm[i]),
                ticket_prior.score(candidate["issue_key"]),
            ])
            score = self._sigmoid(np.dot(self.w, f))
            candidate["reranked_score"] = float(score)
            candidate["ltr_features"] = f.tolist()

        return sorted(candidates, key=lambda c: c["reranked_score"], reverse=True)

    @staticmethod
    def _sigmoid(x: float) -> float:
        return 1.0 / (1.0 + np.exp(-x))

    def _save(self) -> None:
        self.persist_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.persist_path, "w") as f:
            json.dump({
                "w": self.w.tolist(),
                "n_updates": self.n_updates,
                "eta0": self.eta0,
                "decay": self.decay,
            }, f, indent=2)

    def _load(self) -> None:
        if self.persist_path.exists():
            with open(self.persist_path) as f:
                data = json.load(f)
            self.w = np.array(data["w"])
            self.n_updates = data.get("n_updates", 0)
            logger.info(
                f"Loaded LTR weights (n_updates={self.n_updates}): {self.w}"
            )


# ─────────────────────────────────────────────────────────────
#  Feedback Manager (orchestrates all above components)
# ─────────────────────────────────────────────────────────────

class FeedbackManager:
    """
    Accepts feedback from BAs/developers and propagates it to:
      1. TicketPrior — updates per-source-ticket relevance rate.
      2. OnlineLTRWeights — updates reranking weights via SGD.
      3. Feedback log — persists all signals for offline re-training.

    Usage
    -----
    ``submit_feedback(record)`` is called by the /feedback API endpoint.
    ``rerank(candidates)`` is called during retrieval in RARA engine.
    """

    def __init__(
        self,
        persist_dir: str | Path = "state/feedback",
    ) -> None:
        persist_dir = Path(persist_dir)
        persist_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = persist_dir / "feedback_log.jsonl"
        self.prior = TicketPrior(
            persist_path=persist_dir / "ticket_priors.json"
        )
        self.ltr = OnlineLTRWeights(
            persist_path=persist_dir / "ltr_weights.json"
        )

    def submit_feedback(
        self,
        record: FeedbackRecord,
        dense_score: float = 0.5,
        bm25_score: float = 0.5,
    ) -> None:
        """
        Process a feedback record and update all downstream components.

        Parameters
        ----------
        record : FeedbackRecord
            Feedback from BA or developer.
        dense_score : float
            Dense similarity score of the source ticket at retrieval time.
        bm25_score : float
            BM25 score of the source ticket at retrieval time.
        """
        label = int(record.relevant)

        # Update prior for source ticket (if attribution exists)
        if record.source_ticket:
            self.prior.update(record.source_ticket, record.relevant)
            prior_score = self.prior.score(record.source_ticket)
        else:
            prior_score = 0.5

        # Update LTR weights
        features = np.array([dense_score, bm25_score, prior_score])
        self.ltr.update(features, label)

        # Append to persistent log (JSONL for easy offline processing)
        log_entry = {
            "issue_key": record.issue_key,
            "gap_category": record.gap_category,
            "relevant": record.relevant,
            "retrieved_by": record.retrieved_by,
            "source_ticket": record.source_ticket,
            "dense_score": dense_score,
            "bm25_score": bm25_score,
            "prior_score": prior_score,
            "ltr_weights": self.ltr.w.tolist(),
        }
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(log_entry) + "\n")

        logger.info(
            f"Feedback processed — issue={record.issue_key}, "
            f"category={record.gap_category}, relevant={record.relevant}"
        )

    def rerank(self, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Rerank retrieval candidates using learned weights + ticket priors."""
        return self.ltr.rerank(candidates, self.prior)

    def get_learning_stats(self) -> Dict[str, Any]:
        """Return diagnostics on the feedback learning system."""
        return {
            "n_feedback_updates": self.ltr.n_updates,
            "current_weights": {
                "w_dense": round(float(self.ltr.w[0]), 4),
                "w_bm25": round(float(self.ltr.w[1]), 4),
                "w_prior": round(float(self.ltr.w[2]), 4),
            },
            "n_tickets_with_prior": len(self.prior.counts),
        }


# ── Singleton ─────────────────────────────────────────────────

_feedback_manager: Optional[FeedbackManager] = None


def get_feedback_manager() -> FeedbackManager:
    global _feedback_manager
    if _feedback_manager is None:
        _feedback_manager = FeedbackManager()
    return _feedback_manager
