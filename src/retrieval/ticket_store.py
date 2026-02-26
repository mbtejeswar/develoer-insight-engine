"""
Hybrid Ticket Store: ChromaDB Dense Retrieval + BM25 Sparse Retrieval
======================================================================

Implements a persistent vector store for historical JIRA tickets combining:
  1. Dense retrieval  — Sentence-BERT embeddings in ChromaDB [1]
  2. Sparse retrieval — BM25 over tokenised ticket text [2]
  3. Hybrid fusion   — Reciprocal Rank Fusion (RRF) [3]

The hybrid approach is motivated by the observation in [4] that dense models
excel at semantic matching while BM25 captures exact keyword overlap (e.g.,
API names, module names in JIRA tickets). RRF fusion is parameter-free and
empirically robust across retrieval tasks [3].

Mathematical Formulation
------------------------
Given a query q and a corpus of N tickets {d_1, ..., d_N}:

  rank_dense(d_i)  = rank of d_i under cosine_sim(enc(q), enc(d_i))
  rank_bm25(d_i)   = rank of d_i under BM25(q, d_i)

  RRF_score(d_i)   = 1/(k + rank_dense(d_i)) + 1/(k + rank_bm25(d_i))

where k=60 is the standard smoothing constant from Cormack et al. [3].

Academic References
-------------------
[1] Johnson, J., Douze, M., & Jégou, H. (2019). Billion-scale similarity
    search with GPUs. IEEE Transactions on Big Data.
    https://arxiv.org/abs/1702.08734  — ChromaDB uses HNSW from FAISS family.

[2] Robertson, S., & Zaragoza, H. (2009). The probabilistic relevance
    framework: BM25 and beyond. Foundations and Trends in Information
    Retrieval, 3(4), 333-389.
    BM25 parameters: k1=1.5, b=0.75 (TREC-proven defaults).

[3] Cormack, G. V., Clarke, C. L., & Buettcher, S. (2009). Reciprocal rank
    fusion outperforms condorcet and individual rank learning methods. In
    Proceedings of SIGIR 2009. https://dl.acm.org/doi/10.1145/1571941.1572114

[4] Ma, X., et al. (2022). Hybrid list-wise ranking with cascade reward for
    customer service question retrieval. arXiv:2205.03966.
    Shows hybrid >> either individual retriever on domain-specific corpora.

Author: Research Enhancement Layer — M.Tech Project
"""

from __future__ import annotations

import json
import logging
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from retrieval.embeddings import encode

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
#  Constants
# ─────────────────────────────────────────────────────────────
RRF_K: int = 60           # Smoothing constant from Cormack et al. [3]
BM25_K1: float = 1.5      # Term frequency saturation (TREC default)
BM25_B: float = 0.75      # Length normalisation (TREC default)
CHROMA_COLLECTION: str = "jira_tickets"


# ─────────────────────────────────────────────────────────────
#  BM25 Implementation
# ─────────────────────────────────────────────────────────────

def _tokenise(text: str) -> List[str]:
    """
    Lightweight whitespace + punctuation tokeniser.
    Lowercases and strips non-alphanumeric chars (preserves hyphens
    so ticket keys like 'KAN-1' survive as tokens).
    """
    text = text.lower()
    tokens = re.findall(r"[a-z0-9][a-z0-9\-]*", text)
    return tokens


class BM25Index:
    """
    In-memory BM25 index (Okapi BM25, Robertson & Zaragoza 2009) [2].

    Stores a serialisable representation so it can be persisted alongside
    the ChromaDB collection without a separate process.

    Attributes
    ----------
    k1, b : float
        BM25 hyperparameters.
    df : Counter[str, int]
        Document frequency per term.
    idf : Dict[str, float]
        Inverse document frequency (log-smoothed).
    docs : List[List[str]]
        Tokenised documents in insertion order.
    doc_ids : List[str]
        Corresponding document IDs (JIRA keys).
    avgdl : float
        Average document length in tokens.
    """

    def __init__(self, k1: float = BM25_K1, b: float = BM25_B) -> None:
        self.k1 = k1
        self.b = b
        self.df: Counter = Counter()
        self.idf: Dict[str, float] = {}
        self.docs: List[List[str]] = []
        self.doc_ids: List[str] = []
        self.avgdl: float = 0.0
        self._n: int = 0  # number of indexed documents

    # ── Indexing ─────────────────────────────────────────────

    def add(self, doc_id: str, text: str) -> None:
        """Add a single document to the index and recompute IDF."""
        tokens = _tokenise(text)
        self.docs.append(tokens)
        self.doc_ids.append(doc_id)
        self._n += 1
        # Update document frequencies
        for term in set(tokens):
            self.df[term] += 1
        # Recompute average document length
        total_len = sum(len(d) for d in self.docs)
        self.avgdl = total_len / self._n if self._n else 0.0
        # Recompute IDF for all touched terms
        self._update_idf()

    def _update_idf(self) -> None:
        """
        Log-smoothed IDF from Robertson & Zaragoza [2]:
            idf(t) = log( (N - df(t) + 0.5) / (df(t) + 0.5) + 1 )
        The +1 inside the log ensures IDF ≥ 0 for all terms.
        """
        N = self._n
        for term, df in self.df.items():
            self.idf[term] = math.log((N - df + 0.5) / (df + 0.5) + 1)

    # ── Retrieval ────────────────────────────────────────────

    def score(self, query: str) -> List[Tuple[str, float]]:
        """
        Score all indexed documents against a query.

        BM25 TF component:
            tf(t, d) = f(t,d) * (k1+1) / (f(t,d) + k1*(1-b+b*|d|/avgdl))

        Parameters
        ----------
        query : str
            Raw query text.

        Returns
        -------
        List[(doc_id, score)]
            Sorted descending by BM25 score; length == N indexed documents.
        """
        if self._n == 0:
            return []
        q_tokens = _tokenise(query)
        scores: List[float] = [0.0] * self._n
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

        ranked = sorted(
            zip(self.doc_ids, scores), key=lambda x: x[1], reverse=True
        )
        return ranked

    # ── Serialisation ────────────────────────────────────────

    def to_dict(self) -> Dict[str, Any]:
        return {
            "k1": self.k1,
            "b": self.b,
            "df": dict(self.df),
            "idf": self.idf,
            "docs": self.docs,
            "doc_ids": self.doc_ids,
            "avgdl": self.avgdl,
            "n": self._n,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BM25Index":
        obj = cls(k1=data["k1"], b=data["b"])
        obj.df = Counter(data["df"])
        obj.idf = data["idf"]
        obj.docs = data["docs"]
        obj.doc_ids = data["doc_ids"]
        obj.avgdl = data["avgdl"]
        obj._n = data["n"]
        return obj


# ─────────────────────────────────────────────────────────────
#  Ticket Store
# ─────────────────────────────────────────────────────────────

class TicketStore:
    """
    Persistent hybrid ticket store combining ChromaDB (dense) and BM25 (sparse).

    Lifecycle
    ---------
    1. ``upsert(ticket)`` — add / update a JIRA ticket in both indices.
    2. ``retrieve(query, top_k)`` — hybrid RRF retrieval.
    3. ``save_bm25()`` / ``load_bm25()`` — persist the BM25 index to JSON
       alongside the ChromaDB persist directory so both indices stay in sync.

    Parameters
    ----------
    persist_dir : str | Path
        Directory for ChromaDB + BM25 index files.
    """

    def __init__(self, persist_dir: str | Path = "state/ticket_store") -> None:
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self._bm25_path = self.persist_dir / "bm25_index.json"

        # ── ChromaDB (dense) ─────────────────────────────────
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings
            self._chroma_client = chromadb.PersistentClient(
                path=str(self.persist_dir / "chroma"),
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            self._collection = self._chroma_client.get_or_create_collection(
                name=CHROMA_COLLECTION,
                metadata={"hnsw:space": "cosine"},  # cosine distance metric
            )
            logger.info(
                f"ChromaDB collection '{CHROMA_COLLECTION}' "
                f"loaded ({self._collection.count()} docs)"
            )
        except ImportError as exc:
            raise ImportError(
                "chromadb is required. Install via: pip install chromadb"
            ) from exc

        # ── BM25 (sparse) ────────────────────────────────────
        self._bm25 = self._load_bm25()

    # ── Public API ───────────────────────────────────────────

    def upsert(
        self,
        issue_key: str,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Add or update a ticket in both the dense and sparse indices.

        Parameters
        ----------
        issue_key : str
            JIRA issue key (used as document ID).
        text : str
            Concatenated ticket text (summary + description + labels).
        metadata : dict, optional
            Arbitrary key→value metadata stored alongside the vector
            (e.g., priority, components, validated_gaps list).
        """
        metadata = metadata or {}
        embedding = encode(text).tolist()

        # ChromaDB upsert (creates or replaces)
        self._collection.upsert(
            ids=[issue_key],
            embeddings=[embedding],
            documents=[text],
            metadatas=[{k: str(v) for k, v in metadata.items()}],
        )

        # BM25 — rebuild if doc already exists, else add
        if issue_key in self._bm25.doc_ids:
            self._rebuild_bm25()
        else:
            self._bm25.add(issue_key, text)

        self._save_bm25()
        logger.debug(f"Upserted ticket {issue_key} into hybrid store.")

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Hybrid retrieval: dense + sparse fused via Reciprocal Rank Fusion.

        Algorithm
        ---------
        1. Dense retrieval: query ChromaDB for top-(2*top_k) results by cosine
           similarity (HNSW approximate search, O(log N) per query).
        2. Sparse retrieval: score all N docs with BM25, take top-(2*top_k).
        3. Assign RRF rank to each candidate in each list.
        4. Sum RRF scores across lists; return top_k by combined score.

        Parameters
        ----------
        query : str
            Raw query text (e.g., new ticket summary + description).
        top_k : int
            Number of results to return.

        Returns
        -------
        List[dict]
            Each dict contains: issue_key, text, metadata, dense_score,
            bm25_score, rrf_score.
        """
        if self._collection.count() == 0:
            logger.warning("Ticket store is empty — no retrieval possible.")
            return []

        fetch_k = min(max(2 * top_k, 10), self._collection.count())

        # ── Dense retrieval ──────────────────────────────────
        q_emb = encode(query).tolist()
        dense_results = self._collection.query(
            query_embeddings=[q_emb],
            n_results=fetch_k,
            include=["documents", "metadatas", "distances"],
        )
        # ChromaDB returns cosine distances [0,2]; convert to similarity [0,1]
        dense_ids: List[str] = dense_results["ids"][0]
        dense_sims: List[float] = [
            1.0 - d for d in dense_results["distances"][0]
        ]
        dense_texts: List[str] = dense_results["documents"][0]
        dense_metas: List[Dict] = dense_results["metadatas"][0]

        # ── Sparse retrieval (BM25) ───────────────────────────
        bm25_ranked = self._bm25.score(query)[:fetch_k]
        bm25_scores_map = {doc_id: score for doc_id, score in bm25_ranked}

        # ── RRF Fusion ───────────────────────────────────────
        # rank_dense: position (0-indexed) in dense list
        dense_rank_map = {doc_id: rank for rank, doc_id in enumerate(dense_ids)}
        # rank_bm25: position in bm25 list
        bm25_rank_map = {doc_id: rank for rank, (doc_id, _) in enumerate(bm25_ranked)}

        candidate_ids = set(dense_ids) | {doc_id for doc_id, _ in bm25_ranked}
        rrf_scores: Dict[str, float] = {}
        for doc_id in candidate_ids:
            r_d = dense_rank_map.get(doc_id, fetch_k + RRF_K)
            r_b = bm25_rank_map.get(doc_id, fetch_k + RRF_K)
            rrf_scores[doc_id] = 1 / (RRF_K + r_d) + 1 / (RRF_K + r_b)

        # Sort by RRF score
        sorted_ids = sorted(rrf_scores, key=rrf_scores.__getitem__, reverse=True)[:top_k]

        # ── Build result dicts ────────────────────────────────
        results: List[Dict[str, Any]] = []
        dense_meta_map = dict(zip(dense_ids, dense_metas))
        dense_text_map = dict(zip(dense_ids, dense_texts))

        for doc_id in sorted_ids:
            # Fetch from ChromaDB if not in dense top-k
            if doc_id not in dense_meta_map:
                fetched = self._collection.get(
                    ids=[doc_id],
                    include=["documents", "metadatas"],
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

        logger.info(f"Hybrid retrieval returned {len(results)} results for query.")
        return results

    def count(self) -> int:
        """Return number of indexed tickets."""
        return self._collection.count()

    # ── Internal helpers ──────────────────────────────────────

    def _save_bm25(self) -> None:
        with open(self._bm25_path, "w", encoding="utf-8") as f:
            json.dump(self._bm25.to_dict(), f)

    def _load_bm25(self) -> BM25Index:
        if self._bm25_path.exists():
            with open(self._bm25_path, "r", encoding="utf-8") as f:
                return BM25Index.from_dict(json.load(f))
        return BM25Index()

    def _rebuild_bm25(self) -> None:
        """Rebuild BM25 index from ChromaDB documents (for upsert of existing docs)."""
        all_docs = self._collection.get(include=["documents"])
        new_index = BM25Index()
        for doc_id, text in zip(all_docs["ids"], all_docs["documents"]):
            new_index.add(doc_id, text or "")
        self._bm25 = new_index


# ─────────────────────────────────────────────────────────────
#  Singleton factory
# ─────────────────────────────────────────────────────────────
_ticket_store: Optional[TicketStore] = None


def get_ticket_store(persist_dir: str = "state/ticket_store") -> TicketStore:
    """Return the global TicketStore singleton, initialising it on first call."""
    global _ticket_store
    if _ticket_store is None:
        _ticket_store = TicketStore(persist_dir=persist_dir)
    return _ticket_store
