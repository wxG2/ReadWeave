"""Embedder interface — generate vector embeddings from text."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class Embedder(Protocol):
    """Embed a list of texts into dense vectors."""

    def embed(self, texts: list[str]) -> list[list[float]]: ...
