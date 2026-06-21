"""Tests for articles API endpoints."""

import pytest
from fastapi.testclient import TestClient

from readweave.api import deps
from readweave.api.app import create_app
from readweave.models import Article
from readweave.store.repository import SQLiteArticleRepository


@pytest.fixture()
def client(tmp_path):
    deps.reset_singletons()
    repo = SQLiteArticleRepository(tmp_path / "test.db")
    deps._repo = repo
    app = create_app()
    yield TestClient(app)
    deps.reset_singletons()


def _insert_article(article_id: str = "abc123", status: str = "indexed") -> None:
    repo = deps.get_repository()
    repo.insert(
        Article(
            id=article_id,
            canonical_url=f"https://example.com/{article_id}",
            original_url=f"https://example.com/{article_id}",
            title=f"Article {article_id}",
            status=status,
        )
    )


class TestListArticles:
    def test_empty_list(self, client: TestClient) -> None:
        resp = client.get("/articles")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_returns_articles(self, client: TestClient) -> None:
        _insert_article("a1")
        resp = client.get("/articles")
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_filter_by_status(self, client: TestClient) -> None:
        _insert_article("a1", "indexed")
        _insert_article("a2", "read")
        resp = client.get("/articles?status=indexed")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["id"] == "a1"


class TestGetArticle:
    def test_get_existing(self, client: TestClient) -> None:
        _insert_article("a1")
        resp = client.get("/articles/a1")
        assert resp.status_code == 200
        assert resp.json()["id"] == "a1"

    def test_get_nonexistent(self, client: TestClient) -> None:
        resp = client.get("/articles/nonexistent")
        assert resp.status_code == 404


class TestUpdateStatus:
    def test_update_to_read(self, client: TestClient) -> None:
        _insert_article("a1", "indexed")
        resp = client.patch("/articles/a1/status", json={"status": "read"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "read"

    def test_update_nonexistent(self, client: TestClient) -> None:
        resp = client.patch("/articles/nonexistent/status", json={"status": "read"})
        assert resp.status_code == 404
