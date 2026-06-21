"""VectorSimilarity — find semantically similar articles via vector index.

This is a placement signal for ClusterAssigner, not the core product surface.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from readweave.models import RelatedArticle

if TYPE_CHECKING:
    from readweave.interfaces.embedder import Embedder
    from readweave.interfaces.repository import ArticleRepository
    from readweave.interfaces.vector_index import VectorIndex
    from readweave.models import Article

logger = logging.getLogger(__name__)


class VectorSimilarity:
    """Query the vector index for similar articles as ClusterAssigner input."""

    def __init__(
        self,
        embedder: Embedder,
        vector_index: VectorIndex,
        repository: ArticleRepository,
        top_k: int = 5,
    ) -> None:
        self._embedder = embedder
        self._index = vector_index
        self._repo = repository
        self._top_k = top_k

    def index_article(self, article: Article) -> list[float]:
        """Embed and upsert an article into the vector index. Returns embedding."""
        vectors = self._embedder.embed([article.clean_text])
        vector = vectors[0]
        self._index.upsert(
            doc_id=article.id,
            vector=vector,
            metadata={
                "title": article.title,
                "status": article.status,
            },
        )
        logger.info("Indexed article %s in vector store", article.id)
        return vector

    def find_similar(
        self, article: Article, vector: list[float] | None = None
    ) -> list[RelatedArticle]:
        """Find similar articles. Returns metadata, not prioritized by status."""
        if vector is None:
            vectors = self._embedder.embed([article.clean_text])
            vector = vectors[0]

        results = self._index.query(vector=vector, top_k=self._top_k + 1)

        related: list[RelatedArticle] = []
        for doc_id, score in results:
            if doc_id == article.id:
                continue
            stored = self._repo.get(doc_id)
            if stored is None:
                continue
            related.append(
                RelatedArticle(
                    id=stored.id,
                    title=stored.title,
                    status=stored.status,
                    score=round(score, 4),
                    connection_reason="semantic similarity",
                )
            )
            if len(related) >= self._top_k:
                break

        return related
