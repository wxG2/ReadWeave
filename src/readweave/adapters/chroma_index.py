"""ChromaIndex — Chroma embedded vector store adapter."""

from __future__ import annotations

import logging
from pathlib import Path  # noqa: TC003 — needed at runtime in __init__
from typing import Any

import chromadb

logger = logging.getLogger(__name__)


class ChromaIndex:
    """VectorIndex adapter backed by Chroma embedded."""

    def __init__(self, persist_path: Path, collection_name: str = "articles") -> None:
        persist_path.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(persist_path))
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            "ChromaIndex initialized at %s (collection=%s)",
            persist_path,
            collection_name,
        )

    def upsert(self, doc_id: str, vector: list[float], metadata: dict[str, Any]) -> None:
        """Upsert a document vector with metadata."""
        str_metadata = {k: str(v) for k, v in metadata.items()}
        self._collection.upsert(
            ids=[doc_id],
            embeddings=[vector],  # type: ignore[arg-type]  # Chroma accepts list[list[float]]
            metadatas=[str_metadata],
        )

    def query(
        self,
        vector: list[float],
        top_k: int = 5,
        filter: dict[str, Any] | None = None,
    ) -> list[tuple[str, float]]:
        """Query for similar vectors. Returns list of (doc_id, score)."""
        where = None
        if filter:
            where = {k: str(v) for k, v in filter.items()}
        results = self._collection.query(
            query_embeddings=[vector],  # type: ignore[arg-type]  # Chroma accepts list[list[float]]
            n_results=top_k,
            where=where,  # type: ignore[arg-type]  # Chroma Where type mismatch
        )
        ids = results["ids"][0] if results["ids"] else []
        distances = results["distances"][0] if results["distances"] else []
        return list(zip(ids, [1.0 - d for d in distances], strict=False))

    def get(self, doc_id: str) -> dict[str, Any] | None:
        """Get a document's metadata by id."""
        results = self._collection.get(ids=[doc_id], include=["metadatas", "embeddings"])
        if not results["ids"]:
            return None
        meta = results["metadatas"][0] if results["metadatas"] else {}
        embedding = results["embeddings"][0] if results["embeddings"] else []
        return {"id": doc_id, "metadata": meta, "embedding": embedding}
