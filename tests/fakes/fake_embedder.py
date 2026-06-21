"""FakeEmbedder — returns stable vectors for testing."""

from __future__ import annotations

import hashlib


class FakeEmbedder:
    """Returns deterministic vectors based on text hash."""

    def __init__(self, dim: int = 64) -> None:
        self._dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed texts into stable deterministic vectors."""
        return [self._hash_to_vector(t) for t in texts]

    def _hash_to_vector(self, text: str) -> list[float]:
        h = hashlib.sha256(text.encode()).digest()
        values = []
        for i in range(self._dim):
            byte_idx = i % len(h)
            values.append((h[byte_idx] / 255.0) * 2 - 1)
        norm = sum(v * v for v in values) ** 0.5
        if norm > 0:
            values = [v / norm for v in values]
        return values
