from __future__ import annotations

import hashlib
import logging
from functools import lru_cache
from typing import List, Optional, Union

import numpy as np

logger = logging.getLogger(__name__)

_model = None
DEFAULT_MODEL_NAME = "all-MiniLM-L6-v2"


def _get_model(model_name: str = DEFAULT_MODEL_NAME):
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
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@lru_cache(maxsize=512)
def _cached_encode(text_hash: str, text: str) -> bytes:
    model = _get_model()
    embedding = model.encode(text, normalize_embeddings=True)
    return embedding.tobytes()


def encode(
    texts: Union[str, List[str]],
    batch_size: int = 32,
    show_progress: bool = False,
) -> np.ndarray:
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
    return _get_model().get_sentence_embedding_dimension()


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    assert a.shape == b.shape, "Vectors must have equal dimension."
    return float(np.dot(a, b))
