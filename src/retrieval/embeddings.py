"""
Sentence Embedding Module for RARA (Retrieval-Augmented Requirements Analysis)
==============================================================================

Wraps Sentence-BERT (Reimers & Gurevych, 2019) for producing dense semantic
representations of JIRA ticket text. These embeddings form the basis for the
dense retrieval component in the hybrid RARA pipeline.

Academic References
-------------------
[1] Reimers, N., & Gurevych, I. (2019). Sentence-BERT: Sentence embeddings
    using siamese BERT-networks. In Proceedings of EMNLP-IJCNLP 2019.
    https://arxiv.org/abs/1908.10084

[2] Wang, W., et al. (2020). MiniLM: Deep self-attention distillation for
    task-agnostic compression of pre-trained transformers. NeurIPS 2020.
    https://arxiv.org/abs/2002.10957

[3] Muennighoff, N., et al. (2022). MTEB: Massive text embedding benchmark.
    EACL 2023. https://arxiv.org/abs/2210.07316
    Justification for model choice: all-MiniLM-L6-v2 achieves strong MTEB
    scores with low latency, suitable for online inference in a JIRA pipeline.

Design Notes
------------
- Model: all-MiniLM-L6-v2 (384-dim, 22M params) — best latency/quality tradeoff
  per MTEB leaderboard for semantic similarity tasks [3].
- Embeddings are L2-normalized to make cosine similarity = dot product,
  enabling efficient FAISS inner-product search.
- A lightweight in-process cache prevents redundant encoding of repeated text.

Author: Research Enhancement Layer — M.Tech Project
"""

from __future__ import annotations

import hashlib
import logging
from functools import lru_cache
from typing import List, Optional, Union

import numpy as np

logger = logging.getLogger(__name__)

# Lazy-loaded to avoid import overhead at module load time
_model = None

# Default model: strong MTEB performance, fits within 512-token context,
# 384-dim output — compact enough for in-memory ChromaDB at POC scale.
DEFAULT_MODEL_NAME = "all-MiniLM-L6-v2"


def _get_model(model_name: str = DEFAULT_MODEL_NAME):
    """
    Lazy-load SentenceTransformer model (singleton per process).

    Parameters
    ----------
    model_name : str
        HuggingFace model identifier.

    Returns
    -------
    SentenceTransformer
        Loaded model instance.
    """
    global _model
    if _model is None:
        try:
            from sentence_transformers import SentenceTransformer
            logger.info(f"Loading embedding model: {model_name}")
            _model = SentenceTransformer(model_name)
            logger.info(
                f"Embedding model loaded — dim={_model.get_sentence_embedding_dimension()}"
            )
        except ImportError as exc:
            raise ImportError(
                "sentence-transformers is required. Install via: "
                "pip install sentence-transformers"
            ) from exc
    return _model


def _text_hash(text: str) -> str:
    """SHA-256 hash of input text used as cache key."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# LRU cache over text hashes prevents re-encoding identical strings.
# maxsize=512 covers a typical sprint of tickets with room for history.
@lru_cache(maxsize=512)
def _cached_encode(text_hash: str, text: str) -> bytes:
    """
    Encode a single text string and cache the result.
    The text_hash parameter is the cache key; text is the actual input.

    Returns numpy array serialised as bytes for hashability.
    """
    model = _get_model()
    embedding = model.encode(text, normalize_embeddings=True)
    return embedding.tobytes()


def encode(
    texts: Union[str, List[str]],
    batch_size: int = 32,
    show_progress: bool = False,
) -> np.ndarray:
    """
    Encode one or more texts into L2-normalised dense vectors.

    Normalisation ensures:  sim(a, b) = dot(a, b)  ∈ [-1, 1]
    which allows cosine similarity to be computed via FAISS dot-product
    index (IndexFlatIP) without a separate normalisation step.

    Parameters
    ----------
    texts : str or List[str]
        Input text(s) to embed.
    batch_size : int
        Batch size for encoding multiple texts.
    show_progress : bool
        Show tqdm progress bar for large batches.

    Returns
    -------
    np.ndarray
        Shape (N, D) float32 array, L2-normalised along axis=1.

    Notes
    -----
    Single-string inputs bypass batching to leverage the LRU cache.
    For production workloads, batch encoding is significantly faster.
    """
    if isinstance(texts, str):
        h = _text_hash(texts)
        raw = _cached_encode(h, texts)
        return np.frombuffer(raw, dtype=np.float32).copy()

    model = _get_model()
    embeddings = model.encode(
        texts,
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=show_progress,
    )
    return embeddings.astype(np.float32)


def embedding_dim() -> int:
    """Return dimensionality of the loaded embedding model."""
    return _get_model().get_sentence_embedding_dimension()


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """
    Cosine similarity between two L2-normalised vectors.

    For normalised vectors this reduces to dot product — O(D) time.

    Parameters
    ----------
    a, b : np.ndarray
        1-D float32 vectors of equal length.

    Returns
    -------
    float
        Similarity score in [-1, 1]; 1 = identical direction.
    """
    assert a.shape == b.shape, "Vectors must have equal dimension."
    return float(np.dot(a, b))
