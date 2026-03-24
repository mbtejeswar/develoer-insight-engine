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

RRF_K: int = 60
BM25_K1: float = 1.5
BM25_B: float = 0.75
CHROMA_COLLECTION: str = "jira_tickets"


def _tokenise(text: str) -> List[str]:
    text = text.lower()
    tokens = re.findall(r"[a-z0-9][a-z0-9\-]*", text)
    return tokens


class BM25Index:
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
        total_len = sum(len(d) for d in self.docs)
        self.avgdl = total_len / self._n if self._n else 0.0
        self._update_idf()

    def _update_idf(self) -> None:
        N = self._n
        for term, df in self.df.items():
            self.idf[term] = math.log((N - df + 0.5) / (df + 0.5) + 1)

    def score(self, query: str) -> List[Tuple[str, float]]:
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


class TicketStore:
    def __init__(self, persist_dir: str | Path = "state/ticket_store") -> None:
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self._bm25_path = self.persist_dir / "bm25_index.json"

        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings
            self._chroma_client = chromadb.PersistentClient(
                path=str(self.persist_dir / "chroma"),
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            self._collection = self._chroma_client.get_or_create_collection(
                name=CHROMA_COLLECTION,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info(
                f"ChromaDB collection '{CHROMA_COLLECTION}' "
                f"loaded ({self._collection.count()} docs)"
            )
        except ImportError as exc:
            raise ImportError(
                "chromadb is required. Install via: pip install chromadb"
            ) from exc

        self._bm25 = self._load_bm25()

    def upsert(
        self,
        issue_key: str,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        metadata = metadata or {}
        embedding = encode(text).tolist()

        self._collection.upsert(
            ids=[issue_key],
            embeddings=[embedding],
            documents=[text],
            metadatas=[{k: str(v) for k, v in metadata.items()}],
        )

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
        if self._collection.count() == 0:
            logger.warning("Ticket store is empty — no retrieval possible.")
            return []

        fetch_k = min(max(2 * top_k, 10), self._collection.count())

        q_emb = encode(query).tolist()
        dense_results = self._collection.query(
            query_embeddings=[q_emb],
            n_results=fetch_k,
            include=["documents", "metadatas", "distances"],
        )
        dense_ids: List[str] = dense_results["ids"][0]
        dense_sims: List[float] = [
            1.0 - d for d in dense_results["distances"][0]
        ]
        dense_texts: List[str] = dense_results["documents"][0]
        dense_metas: List[Dict] = dense_results["metadatas"][0]

        bm25_ranked = self._bm25.score(query)[:fetch_k]
        bm25_scores_map = {doc_id: score for doc_id, score in bm25_ranked}

        dense_rank_map = {doc_id: rank for rank, doc_id in enumerate(dense_ids)}
        bm25_rank_map = {doc_id: rank for rank, (doc_id, _) in enumerate(bm25_ranked)}

        candidate_ids = set(dense_ids) | {doc_id for doc_id, _ in bm25_ranked}
        rrf_scores: Dict[str, float] = {}
        for doc_id in candidate_ids:
            r_d = dense_rank_map.get(doc_id, fetch_k + RRF_K)
            r_b = bm25_rank_map.get(doc_id, fetch_k + RRF_K)
            rrf_scores[doc_id] = 1 / (RRF_K + r_d) + 1 / (RRF_K + r_b)

        sorted_ids = sorted(rrf_scores, key=rrf_scores.__getitem__, reverse=True)[:top_k]

        results: List[Dict[str, Any]] = []
        dense_meta_map = dict(zip(dense_ids, dense_metas))
        dense_text_map = dict(zip(dense_ids, dense_texts))

        for doc_id in sorted_ids:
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

    def retrieve_by_type(
        self,
        query: str,
        query_type: str = None,
        top_k: int = 5,
        type_weight: float = 0.3
    ) -> List[Dict[str, Any]]:
        """
        Retrieve with type awareness (boost scores for matching ticket types).

        Args:
            query: Search query
            query_type: Type of query ticket (Bug, Story, Task, Epic, Sub-task)
            top_k: Number of results
            type_weight: Weight for type matching (0.0-1.0)

        Returns:
            List of tickets with adjusted scores
        """
        # Get all candidates
        all_results = self.retrieve(query, top_k=top_k * 3)

        if not query_type:
            return all_results[:top_k]

        # Define type matching rules
        type_matches = {
            'Bug': ['Bug'],
            'Story': ['Story', 'Feature'],
            'Task': ['Task', 'Sub-task'],
            'Sub-task': ['Task', 'Sub-task'],
            'Epic': ['Epic']
        }

        preferred_types = type_matches.get(query_type, [query_type])

        # Boost scores for matching types
        for result in all_results:
            result_type = result.get('metadata', {}).get('issue_type', 'Unknown')

            # Boost score if type matches
            if result_type in preferred_types:
                result['dense_score'] = result['dense_score'] * (1 + type_weight)
            elif result_type != 'Unknown':
                # Slight penalty for non-matching types
                result['dense_score'] = result['dense_score'] * (1 - type_weight * 0.5)

        # Re-sort by adjusted scores
        all_results.sort(key=lambda x: x['dense_score'], reverse=True)

        return all_results[:top_k]

    def count(self) -> int:
        return self._collection.count()

    def _save_bm25(self) -> None:
        with open(self._bm25_path, "w", encoding="utf-8") as f:
            json.dump(self._bm25.to_dict(), f)

    def _load_bm25(self) -> BM25Index:
        if self._bm25_path.exists():
            with open(self._bm25_path, "r", encoding="utf-8") as f:
                return BM25Index.from_dict(json.load(f))
        return BM25Index()

    def _rebuild_bm25(self) -> None:
        all_docs = self._collection.get(include=["documents"])
        new_index = BM25Index()
        for doc_id, text in zip(all_docs["ids"], all_docs["documents"]):
            new_index.add(doc_id, text or "")
        self._bm25 = new_index


_ticket_store: Optional[TicketStore] = None


def get_ticket_store(persist_dir: str = "state/ticket_store") -> TicketStore:
    global _ticket_store
    if _ticket_store is None:
        _ticket_store = TicketStore(persist_dir=persist_dir)
    return _ticket_store
