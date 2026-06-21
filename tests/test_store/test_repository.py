"""Tests for SQLiteArticleRepository."""

from datetime import UTC, datetime

import pytest

from readweave.exceptions import RepositoryError
from readweave.models import Article
from readweave.store.repository import SQLiteArticleRepository


@pytest.fixture()
def repo(tmp_path):
    """Create a repository with a temporary database."""
    db_path = tmp_path / "test.db"
    r = SQLiteArticleRepository(db_path)
    yield r
    r.close()


def _make_article(
    article_id: str = "abc123",
    canonical_url: str = "https://example.com/article",
    original_url: str = "https://example.com/article?utm_source=x",
    status: str = "inbox",
    **kwargs,
) -> Article:
    return Article(
        id=article_id,
        canonical_url=canonical_url,
        original_url=original_url,
        status=status,
        **kwargs,
    )


class TestInsertAndGet:
    def test_insert_and_get(self, repo: SQLiteArticleRepository) -> None:
        article = _make_article(title="Test Article", author="Author")
        repo.insert(article)
        result = repo.get("abc123")
        assert result is not None
        assert result.id == "abc123"
        assert result.title == "Test Article"
        assert result.author == "Author"
        assert result.status == "inbox"

    def test_insert_duplicate_id_raises(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(_make_article())
        with pytest.raises(RepositoryError, match="already exists"):
            repo.insert(_make_article())

    def test_insert_duplicate_canonical_url_raises(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(_make_article(article_id="a1"))
        with pytest.raises(RepositoryError, match="already exists"):
            repo.insert(_make_article(article_id="a2"))

    def test_get_nonexistent_returns_none(self, repo: SQLiteArticleRepository) -> None:
        assert repo.get("nonexistent") is None


class TestGetByCanonicalUrl:
    def test_found(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(_make_article())
        result = repo.get_by_canonical_url("https://example.com/article")
        assert result is not None
        assert result.id == "abc123"

    def test_not_found(self, repo: SQLiteArticleRepository) -> None:
        assert repo.get_by_canonical_url("https://example.com/nope") is None


class TestListArticles:
    def test_list_all(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(_make_article(article_id="a1", canonical_url="https://example.com/1"))
        repo.insert(_make_article(article_id="a2", canonical_url="https://example.com/2"))
        result = repo.list_articles()
        assert len(result) == 2

    def test_list_by_status(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(
            _make_article(
                article_id="a1",
                canonical_url="https://example.com/1",
                status="inbox",
            )
        )
        repo.insert(
            _make_article(
                article_id="a2",
                canonical_url="https://example.com/2",
                status="indexed",
            )
        )
        inbox = repo.list_articles(status="inbox")
        assert len(inbox) == 1
        assert inbox[0].id == "a1"

        indexed = repo.list_articles(status="indexed")
        assert len(indexed) == 1
        assert indexed[0].id == "a2"

    def test_list_empty(self, repo: SQLiteArticleRepository) -> None:
        assert repo.list_articles() == []


class TestUpdateStatus:
    def test_update_status(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(_make_article())
        repo.update_status("abc123", "fetched")
        article = repo.get("abc123")
        assert article is not None
        assert article.status == "fetched"

    def test_update_status_nonexistent_raises(self, repo: SQLiteArticleRepository) -> None:
        with pytest.raises(RepositoryError, match="not found"):
            repo.update_status("nonexistent", "fetched")

    def test_status_to_indexed(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(_make_article())
        repo.update_status("abc123", "indexed")
        article = repo.get("abc123")
        assert article is not None
        assert article.status == "indexed"

    def test_user_status_transitions(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(_make_article(status="indexed"))
        for status in ("reading", "read", "archived"):
            repo.update_status("abc123", status)
            article = repo.get("abc123")
            assert article is not None
            assert article.status == status


class TestUpdatePaths:
    def test_update_raw_path(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(_make_article())
        repo.update_paths("abc123", raw_path="/vault/raw/articles/abc123.html")
        article = repo.get("abc123")
        assert article is not None
        assert article.raw_path == "/vault/raw/articles/abc123.html"

    def test_raw_path_not_overwritten(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(_make_article(raw_path="/original/path.html"))
        repo.update_paths("abc123", raw_path="/new/path.html")
        article = repo.get("abc123")
        assert article is not None
        assert article.raw_path == "/original/path.html"

    def test_update_note_path(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(_make_article())
        repo.update_paths("abc123", note_path="/vault/wiki/articles/test.md")
        article = repo.get("abc123")
        assert article is not None
        assert article.note_path == "/vault/wiki/articles/test.md"


class TestMarkFailed:
    def test_mark_failed(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(_make_article())
        repo.mark_failed("abc123", "summarize", "LLM timeout")
        article = repo.get("abc123")
        assert article is not None
        assert article.status == "failed"
        assert article.failed_step == "summarize"
        assert article.last_error == "LLM timeout"

    def test_mark_failed_nonexistent_raises(self, repo: SQLiteArticleRepository) -> None:
        with pytest.raises(RepositoryError, match="not found"):
            repo.mark_failed("nonexistent", "fetch", "error")


class TestUpsert:
    def test_upsert_new(self, repo: SQLiteArticleRepository) -> None:
        repo.upsert(_make_article(title="First"))
        article = repo.get("abc123")
        assert article is not None
        assert article.title == "First"

    def test_upsert_replaces(self, repo: SQLiteArticleRepository) -> None:
        repo.upsert(_make_article(title="First"))
        repo.upsert(_make_article(title="Second"))
        article = repo.get("abc123")
        assert article is not None
        assert article.title == "Second"


class TestUpdateClusterIds:
    def test_update_cluster_ids(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(_make_article())
        repo.update_cluster_ids("abc123", ["c1", "c2"])
        article = repo.get("abc123")
        assert article is not None
        assert article.cluster_ids == ["c1", "c2"]

    def test_list_by_cluster(self, repo: SQLiteArticleRepository) -> None:
        repo.insert(_make_article(article_id="a1", canonical_url="https://example.com/1"))
        repo.insert(_make_article(article_id="a2", canonical_url="https://example.com/2"))
        repo.update_cluster_ids("a1", ["c1", "c2"])
        repo.update_cluster_ids("a2", ["c2", "c3"])

        c1_articles = repo.list_articles(cluster_id="c1")
        assert len(c1_articles) == 1
        assert c1_articles[0].id == "a1"

        c2_articles = repo.list_articles(cluster_id="c2")
        assert len(c2_articles) == 2


class TestTimestamps:
    def test_captured_at_roundtrip(self, repo: SQLiteArticleRepository) -> None:
        now = datetime.now(UTC)
        repo.insert(_make_article(captured_at=now))
        article = repo.get("abc123")
        assert article is not None
        assert article.captured_at is not None
