"""ArticleRepository interface — article metadata storage."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from readweave.models import Article, ArticleStatus


@runtime_checkable
class ArticleRepository(Protocol):
    """CRUD operations for article metadata in a persistent store."""

    def init_db(self) -> None: ...

    def insert(self, article: Article) -> None: ...

    def get(self, article_id: str) -> Article | None: ...

    def get_by_canonical_url(self, canonical_url: str) -> Article | None: ...

    def list_articles(
        self,
        status: ArticleStatus | None = None,
        cluster_id: str | None = None,
    ) -> list[Article]: ...

    def update_status(self, article_id: str, status: ArticleStatus) -> None: ...

    def update_paths(
        self,
        article_id: str,
        raw_path: str | None = None,
        note_path: str | None = None,
    ) -> None: ...

    def mark_failed(
        self,
        article_id: str,
        failed_step: str,
        last_error: str,
    ) -> None: ...
