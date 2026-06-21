"""StEmbedder — sentence-transformers embedding adapter."""

from __future__ import annotations

import logging

from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)


class StEmbedder:
    """Embed texts using a local sentence-transformers model."""

    def __init__(self, model_name: str = "BAAI/bge-small-zh-v1.5") -> None:
        logger.info("Loading embedding model: %s", model_name)
        self._model = SentenceTransformer(model_name)

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of texts into dense vectors."""
        embeddings = self._model.encode(texts, normalize_embeddings=True)
        return [e.tolist() for e in embeddings]
