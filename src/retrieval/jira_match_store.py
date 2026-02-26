"""
JiraMatch Store — Resolved-Ticket Only Knowledge Base
=======================================================

A dedicated hybrid retrieval store for JiraMatch that differs from the
RARA TicketStore in one critical way:

  RARA TicketStore  → stores ALL tickets (open + closed) for LLM prompt evidence
  JiraMatchStore    → stores ONLY RESOLVED/DONE tickets + their resolution text

This separation matters because:
1. A developer searching for "how was this solved before" only cares about
   tickets that were actually resolved — open tickets have no solution.
2. The solution text (resolution + comments) is stored as metadata, allowing
   the API to return "how it was fixed" without a second JIRA API call.
3. Using a separate ChromaDB collection prevents RARA retrieval from being
   contaminated with "JiraMatch-only" signals.

The retrieval logic (BM25 + ChromaDB + RRF) is identical to TicketStore —
this class inherits the core algorithm and only changes the collection name
and adds resolved-specific methods.

Author: Developer Insight Engine — M.Tech Project
"""

from __future__ import annotations

import json
import logging
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from retrieval.embeddings import encode

logger = logging.getLogger(__name__)

# Separate ChromaDB collection from RARA
JIRA_MATCH_COLLECTION = "jira_resolved_tickets"
RRF_K = 60
BM25_K1 = 1.5
BM25_B = 0.75


def _tokenise(text: str) -> List[str]:
    """Same tokeniser as TicketStore for consistency."""
    return re.findall(r"[a-z0-9][a-z0-9\-]*", text.lower())


class JiraMatchBM25Index:
    """BM25 index for resolved tickets (identical to TicketStore's BM25Index)."""

    def __init__(self, k1: float = BM25_K1, b: float = BM25_B) -> None:
        self.k1 = k1
        self.b = b
        self.df: Counter = Counter()
        self.idf: Dict[str, float] = {}
        self.docs: List[List[str]] = []
        self.doc_ids: List[str] = []
        self.avgdl: float = 0.0
        self._n: int = 0

    def add(self, doc_id: str, text: str) -> None:
        tokens = _tokenise(text)
        self.docs.append(tokens)
        self.doc_ids.append(doc_id)
        self._n += 1
        for term in set(tokens):
            self.df[term] += 1
        self.avgdl = sum(len(d) for d in self.docs) / self._n
        N = self._n
        for term, df in self.df.items():
            self.idf[term] = math.log((N - df + 0.5) / (df + 0.5) + 1)

    def score(self, query: str) -> List[Tuple[str, float]]:
        if self._n == 0:
            return []
        q_tokens = _tokenise(query)
        scores = [0.0] * self._n
        for term in q_tokens:
            if term not in self.idf:
                continue
            idf_val = self.idf[term]
            for idx, doc_tokens in enumerate(self.docs):
                tf = doc_tokens.count(term)
                if tf == 0:
                    continue
                dl = len(doc_tokens)
                tf_norm = tf * (self.k1 + 1) / (
                    tf + self.k1 * (1 - self.b + self.b * dl / max(self.avgdl, 1))
                )
                scores[idx] += idf_val * tf_norm
        return sorted(zip(self.doc_ids, scores), key=lambda x: x[1], reverse=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "k1": self.k1, "b": self.b,
            "df": dict(self.df), "idf": self.idf,
            "docs": self.docs, "doc_ids": self.doc_ids,
            "avgdl": self.avgdl, "n": self._n,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "JiraMatchBM25Index":
        obj = cls(k1=data["k1"], b=data["b"])
        obj.df = Counter(data["df"])
        obj.idf = data["idf"]
        obj.docs = data["docs"]
        obj.doc_ids = data["doc_ids"]
        obj.avgdl = data["avgdl"]
        obj._n = data["n"]
        return obj


class JiraMatchStore:
    """
    Persistent hybrid store for resolved JIRA tickets.

    Uses a dedicated ChromaDB collection ('jira_resolved_tickets') so that
    JiraMatch retrieval is completely isolated from RARA's 'jira_tickets'
    collection.

    Parameters
    ----------
    persist_dir : Path
        Base directory. BM25 file saved as jira_match_bm25.json here.
        ChromaDB files saved in jira_match_chroma/ subdirectory.
    """

    def __init__(
        self,
        persist_dir: str | Path = "state/jira_match_store",
    ) -> None:
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self._bm25_path = self.persist_dir / "jira_match_bm25.json"

        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings
            self._chroma_client = chromadb.PersistentClient(
                path=str(self.persist_dir / "jira_match_chroma"),
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            self._collection = self._chroma_client.get_or_create_collection(
                name=JIRA_MATCH_COLLECTION,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info(
                f"JiraMatchStore ready — "
                f"{self._collection.count()} resolved tickets indexed"
            )
        except ImportError as exc:
            raise ImportError("pip install chromadb") from exc

        self._bm25 = self._load_bm25()

    # ── Public API ────────────────────────────────────────────

    def upsert_resolved(
        self,
        issue_key: str,
        query_text: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Add or update a resolved ticket in the store.

        Parameters
        ----------
        issue_key : str
            JIRA ticket key.
        query_text : str
            Embeddable text (summary + description). Used for retrieval.
        metadata : dict
            Resolved ticket metadata including resolution_text, status, etc.
            All values must be strings (ChromaDB requirement).
        """
        metadata = {k: str(v) for k, v in (metadata or {}).items()}
        embedding = encode(query_text).tolist()

        self._collection.upsert(
            ids=[issue_key],
            embeddings=[embedding],
            documents=[query_text],
            metadatas=[metadata],
        )

        if issue_key in self._bm25.doc_ids:
            self._rebuild_bm25()
        else:
            self._bm25.add(issue_key, query_text)

        self._save_bm25()
        logger.debug(f"[JiraMatchStore] Upserted resolved ticket {issue_key}")

    def retrieve(
        self,
        query: str,
        top_k: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Hybrid RRF retrieval from the resolved-ticket collection.

        Returns list of dicts with: issue_key, text, metadata,
        dense_score, bm25_score, rrf_score.
        """
        n = self._collection.count()
        if n == 0:
            return []

        fetch_k = min(max(2 * top_k, 10), n)
        q_emb = encode(query).tolist()

        # Dense retrieval
        dense_results = self._collection.query(
            query_embeddings=[q_emb],
            n_results=fetch_k,
            include=["documents", "metadatas", "distances"],
        )
        dense_ids = dense_results["ids"][0]
        dense_sims = [1.0 - d for d in dense_results["distances"][0]]
        dense_texts = dense_results["documents"][0]
        dense_metas = dense_results["metadatas"][0]

        # BM25 sparse retrieval
        bm25_ranked = self._bm25.score(query)[:fetch_k]
        bm25_scores_map = {doc_id: score for doc_id, score in bm25_ranked}

        # RRF fusion
        dense_rank_map = {doc_id: rank for rank, doc_id in enumerate(dense_ids)}
        bm25_rank_map = {
            doc_id: rank
            for rank, (doc_id, _) in enumerate(bm25_ranked)
        }
        candidate_ids = set(dense_ids) | set(bm25_scores_map)
        rrf_scores = {
            doc_id: (
                1 / (RRF_K + dense_rank_map.get(doc_id, fetch_k + RRF_K))
                + 1 / (RRF_K + bm25_rank_map.get(doc_id, fetch_k + RRF_K))
            )
            for doc_id in candidate_ids
        }
        sorted_ids = sorted(
            rrf_scores, key=rrf_scores.__getitem__, reverse=True
        )[:top_k]

        dense_meta_map = dict(zip(dense_ids, dense_metas))
        dense_text_map = dict(zip(dense_ids, dense_texts))

        results = []
        for doc_id in sorted_ids:
            if doc_id not in dense_meta_map:
                fetched = self._collection.get(
                    ids=[doc_id], include=["documents", "metadatas"]
                )
                text = fetched["documents"][0] if fetched["documents"] else ""
                meta = fetched["metadatas"][0] if fetched["metadatas"] else {}
            else:
                text = dense_text_map[doc_id]
                meta = dense_meta_map[doc_id]

            results.append({
                "issue_key": doc_id,
                "text": text,
                "metadata": meta,
                "dense_score": dense_sims[dense_ids.index(doc_id)]
                if doc_id in dense_ids else 0.0,
                "bm25_score": bm25_scores_map.get(doc_id, 0.0),
                "rrf_score": rrf_scores[doc_id],
            })

        return results

    def count_resolved(self) -> int:
        return self._collection.count()

    # ── Internal ──────────────────────────────────────────────

    def _save_bm25(self) -> None:
        with open(self._bm25_path, "w") as f:
            json.dump(self._bm25.to_dict(), f)

    def _load_bm25(self) -> JiraMatchBM25Index:
        if self._bm25_path.exists():
            with open(self._bm25_path) as f:
                return JiraMatchBM25Index.from_dict(json.load(f))
        return JiraMatchBM25Index()

    def _rebuild_bm25(self) -> None:
        all_docs = self._collection.get(include=["documents"])
        new_index = JiraMatchBM25Index()
        for doc_id, text in zip(all_docs["ids"], all_docs["documents"]):
            new_index.add(doc_id, text or "")
        self._bm25 = new_index


# ── Singleton ──────────────────────────────────────────────────

_jira_match_store: Optional[JiraMatchStore] = None


def get_jira_match_store() -> JiraMatchStore:
    global _jira_match_store
    if _jira_match_store is None:
        _jira_match_store = JiraMatchStore()
    return _jira_match_store
