"""GET /articles, PATCH /articles/{id}/status — article management."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from readweave.api.deps import get_graph, get_overlay, get_repository
from readweave.config import settings
from readweave.exceptions import RepositoryError
from readweave.models import (  # noqa: TC001 — needed at runtime by FastAPI + Pydantic
    ArticleStatus,
    KnowledgeCluster,
)
from readweave.notes.vault_writer import VaultWriter

logger = logging.getLogger(__name__)

router = APIRouter(tags=["articles"])


class StatusUpdate(BaseModel):
    status: ArticleStatus


@router.get("/articles")
def list_articles(
    status: ArticleStatus | None = None,
    cluster_id: str | None = None,
) -> list[dict[str, Any]]:
    """List all ingested articles with metadata and status."""
    repo = get_repository()
    articles = repo.list_articles(status=status, cluster_id=cluster_id)
    return [a.model_dump() for a in articles]


@router.get("/articles/{article_id}")
def get_article(article_id: str) -> dict[str, Any]:
    """Get a single article by id."""
    repo = get_repository()
    article = repo.get(article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")
    return article.model_dump()


@router.patch("/articles/{article_id}/status")
def update_article_status(article_id: str, body: StatusUpdate) -> dict[str, Any]:
    """Update an article's read status and regenerate affected cluster pages."""
    repo = get_repository()
    try:
        repo.update_status(article_id, body.status)
    except RepositoryError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    _regenerate_cluster_pages_for(article_id)

    article = repo.get(article_id)
    return article.model_dump() if article else {}


def _regenerate_cluster_pages_for(article_id: str) -> None:
    """Re-render cluster pages that contain this article."""
    graph = get_graph()
    overlay_svc = get_overlay()
    repo = get_repository()
    writer = VaultWriter(settings.wiki_path)

    cluster_ids = graph.find_clusters_for_article(article_id)
    for cid in cluster_ids:
        node = graph.get_node(cid)
        if node is None:
            continue
        article_ids = graph.find_articles_in_cluster(cid)
        cluster = KnowledgeCluster(
            id=cid,
            name=node.get("label", cid),
            summary=node.get("summary", ""),
            topics=node.get("topics", []),
            concepts=node.get("concepts", []),
            article_ids=article_ids,
        )
        overlay = overlay_svc.compute(cid)
        article_titles = {}
        for aid in article_ids:
            art = repo.get(aid)
            if art:
                article_titles[aid] = art.title
        writer.write_cluster_page(cluster, overlay, article_titles)
