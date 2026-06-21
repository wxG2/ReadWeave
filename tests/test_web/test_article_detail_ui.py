"""Test article detail UI."""

from unittest.mock import patch

from fastapi.testclient import TestClient

from readweave.api.app import app
from readweave.models import Article

client = TestClient(app)


def _mock_article() -> Article:
    return Article(
        id="abc123",
        canonical_url="https://example.com/abc",
        original_url="https://example.com/abc",
        title="Test Article Title",
        status="indexed",
        cluster_ids=["cluster-1"],
    )


class TestArticleDetailUI:
    def test_detail_returns_200(self) -> None:
        with (
            patch("readweave.web.router.get_repository") as mock_repo,
            patch("readweave.web.router.get_graph") as mock_graph,
        ):
            mock_repo.return_value.get.return_value = _mock_article()
            mock_graph.return_value.find_clusters_for_article.return_value = []
            mock_graph.return_value.neighbors.return_value = []
            mock_graph.return_value.get_node.return_value = None
            resp = client.get("/ui/articles/abc123")
        assert resp.status_code == 200
        assert "Test Article Title" in resp.text

    def test_detail_404_if_missing(self) -> None:
        with patch("readweave.web.router.get_repository") as mock_repo:
            mock_repo.return_value.get.return_value = None
            resp = client.get("/ui/articles/nonexistent")
        assert resp.status_code == 404

    def test_mark_read_updates_status(self) -> None:
        with (
            patch("readweave.web.router.get_repository") as mock_repo,
            patch("readweave.web.router._regenerate_cluster_pages"),
        ):
            mock_repo.return_value.get.return_value = _mock_article()
            resp = client.post("/ui/articles/abc123/mark-read")
        assert resp.status_code == 200
        mock_repo.return_value.update_status.assert_called_once_with("abc123", "read")

    def test_archive_updates_status(self) -> None:
        with (
            patch("readweave.web.router.get_repository") as mock_repo,
            patch("readweave.web.router._regenerate_cluster_pages"),
        ):
            mock_repo.return_value.get.return_value = _mock_article()
            resp = client.post("/ui/articles/abc123/archive")
        assert resp.status_code == 200
        mock_repo.return_value.update_status.assert_called_once_with("abc123", "archived")
