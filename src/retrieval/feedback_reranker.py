from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class FeedbackRecord:
    issue_key: str
    gap_category: str
    relevant: bool
    retrieved_by: str = "direct"
    source_ticket: Optional[str] = None


class TicketPrior:
    def __init__(
        self,
        alpha: float = 1.0,
        persist_path: Path = Path("state/ticket_priors.json"),
    ) -> None:
        self.alpha = alpha
        self.persist_path = persist_path
        self.counts: Dict[str, Dict[str, int]] = {}
        self._load()

    def update(self, source_ticket: str, relevant: bool) -> None:
        if source_ticket not in self.counts:
            self.counts[source_ticket] = {"valid": 0, "invalid": 0}
        key = "valid" if relevant else "invalid"
        self.counts[source_ticket][key] += 1
        self._save()

    def score(self, ticket_id: str) -> float:
        if ticket_id not in self.counts:
            return 0.5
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


class OnlineLTRWeights:
    N_FEATURES = 3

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
        y_hat = self._sigmoid(np.dot(self.w, features))
        eta_t = self.eta0 / (1 + self.decay * self.n_updates)
        gradient = (y_hat - label) * features
        self.w -= eta_t * gradient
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


class FeedbackManager:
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
        label = int(record.relevant)

        if record.source_ticket:
            self.prior.update(record.source_ticket, record.relevant)
            prior_score = self.prior.score(record.source_ticket)
        else:
            prior_score = 0.5

        features = np.array([dense_score, bm25_score, prior_score])
        self.ltr.update(features, label)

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
        return self.ltr.rerank(candidates, self.prior)

    def get_learning_stats(self) -> Dict[str, Any]:
        return {
            "n_feedback_updates": self.ltr.n_updates,
            "current_weights": {
                "w_dense": round(float(self.ltr.w[0]), 4),
                "w_bm25": round(float(self.ltr.w[1]), 4),
                "w_prior": round(float(self.ltr.w[2]), 4),
            },
            "n_tickets_with_prior": len(self.prior.counts),
        }


_feedback_manager: Optional[FeedbackManager] = None


def get_feedback_manager() -> FeedbackManager:
    global _feedback_manager
    if _feedback_manager is None:
        _feedback_manager = FeedbackManager()
    return _feedback_manager
