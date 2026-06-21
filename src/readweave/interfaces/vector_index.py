"""VectorIndex interface — vector storage and similarity search."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class VectorIndex(Protocol):
    """Upsert and query dense vectors with metadata."""

    def upsert(self, doc_id: str, vector: list[float], metadata: dict[str, Any]) -> None: ...

    def query(
        self,
        vector: list[float],
        top_k: int = 5,
        filter: dict[str, Any] | None = None,
    ) -> list[tuple[str, float]]: ...

    def get(self, doc_id: str) -> dict[str, Any] | None: ...
