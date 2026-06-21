"""GET /articles, PATCH /articles/{id}/status — article management."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from readweave.api.deps import get_repository
from readweave.exceptions import RepositoryError
from readweave.models import ArticleStatus  # noqa: TC001 — needed at runtime by FastAPI + Pydantic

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
    """Update an article's read status (reading / read / archived)."""
    repo = get_repository()
    try:
        repo.update_status(article_id, body.status)
    except RepositoryError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    article = repo.get(article_id)
    return article.model_dump() if article else {}
