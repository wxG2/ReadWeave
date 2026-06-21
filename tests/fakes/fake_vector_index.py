"""FakeVectorIndex — in-memory vector index for testing."""

from __future__ import annotations

import math
from typing import Any


class FakeVectorIndex:
    """In-memory VectorIndex implementation for testing."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[list[float], dict[str, Any]]] = {}

    def upsert(self, doc_id: str, vector: list[float], metadata: dict[str, Any]) -> None:
        self._store[doc_id] = (vector, metadata)

    def query(
        self,
        vector: list[float],
        top_k: int = 5,
        filter: dict[str, Any] | None = None,
    ) -> list[tuple[str, float]]:
        results: list[tuple[str, float]] = []
        for doc_id, (stored_vec, metadata) in self._store.items():
            if filter:
                skip = False
                for k, v in filter.items():
                    if str(metadata.get(k)) != str(v):
                        skip = True
                        break
                if skip:
                    continue
            score = self._cosine_similarity(vector, stored_vec)
            results.append((doc_id, score))
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]

    def get(self, doc_id: str) -> dict[str, Any] | None:
        if doc_id not in self._store:
            return None
        vec, meta = self._store[doc_id]
        return {"id": doc_id, "metadata": meta, "embedding": vec}

    @staticmethod
    def _cosine_similarity(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b, strict=False))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)
