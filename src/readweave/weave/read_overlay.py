"""ReadOverlay — compute read-status overlay for a cluster.

Read status is a property of graph nodes, not a retrieval target.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from readweave.models import ReadStatusOverlay

if TYPE_CHECKING:
    from readweave.interfaces.graph_store import GraphStore
    from readweave.interfaces.repository import ArticleRepository

logger = logging.getLogger(__name__)


class ReadOverlay:
    """Compute the ReadStatusOverlay for a given cluster."""

    def __init__(self, graph_store: GraphStore, repository: ArticleRepository) -> None:
        self._graph = graph_store
        self._repo = repository

    def compute(self, cluster_id: str) -> ReadStatusOverlay:
        """Build overlay grouping articles by read status within a cluster."""
        article_ids = self._graph.find_articles_in_cluster(cluster_id)

        unread: list[str] = []
        reading: list[str] = []
        read: list[str] = []
        archived: list[str] = []
        note_paths: list[str] = []

        for aid in article_ids:
            article = self._repo.get(aid)
            if article is None:
                continue

            match article.status:
                case "indexed" | "unread":
                    unread.append(aid)
                case "reading":
                    reading.append(aid)
                case "read":
                    read.append(aid)
                case "archived":
                    archived.append(aid)

            if article.note_path:
                note_paths.append(article.note_path)

        return ReadStatusOverlay(
            cluster_id=cluster_id,
            unread_article_ids=unread,
            reading_article_ids=reading,
            read_article_ids=read,
            archived_article_ids=archived,
            generated_note_paths=note_paths,
        )
