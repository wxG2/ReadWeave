"""Test articles list UI."""

from unittest.mock import patch

from fastapi.testclient import TestClient

from readweave.api.app import app
from readweave.models import Article

client = TestClient(app)


def _make_article(id: str, title: str, status: str) -> Article:
    return Article(
        id=id,
        canonical_url=f"https://example.com/{id}",
        original_url=f"https://example.com/{id}",
        title=title,
        status=status,
    )


class TestArticlesUI:
    def test_articles_page_returns_200(self) -> None:
        with patch("readweave.web.router.get_repository") as mock_repo:
            mock_repo.return_value.list_articles.return_value = []
            resp = client.get("/ui/articles")
        assert resp.status_code == 200
        assert "文章" in resp.text

    def test_articles_shows_titles(self) -> None:
        articles = [_make_article("1", "AI Article", "indexed")]
        with patch("readweave.web.router.get_repository") as mock_repo:
            mock_repo.return_value.list_articles.return_value = articles
            resp = client.get("/ui/articles")
        assert "AI Article" in resp.text

    def test_articles_filter_by_status(self) -> None:
        with patch("readweave.web.router.get_repository") as mock_repo:
            mock_repo.return_value.list_articles.return_value = []
            resp = client.get("/ui/articles?status=read")
        assert resp.status_code == 200
        mock_repo.return_value.list_articles.assert_called_with(
            status="read", cluster_id=None
        )
