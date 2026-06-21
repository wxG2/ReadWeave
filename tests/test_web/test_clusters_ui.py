"""Test clusters UI."""

from unittest.mock import patch

from fastapi.testclient import TestClient

from readweave.api.app import app
from readweave.models import Article, ReadStatusOverlay

client = TestClient(app)


class TestClustersUI:
    def test_clusters_list_returns_200(self) -> None:
        with (
            patch("readweave.web.router.get_graph") as mock_graph,
            patch("readweave.web.router.get_overlay") as mock_overlay,
        ):
            mock_graph.return_value.nodes_of_kind.return_value = [
                {"id": "c1", "label": "AI Cluster", "kind": "cluster"}
            ]
            mock_graph.return_value.find_articles_in_cluster.return_value = ["a1"]
            mock_overlay.return_value.compute.return_value = ReadStatusOverlay(
                cluster_id="c1", unread_article_ids=["a1"]
            )
            resp = client.get("/ui/clusters")
        assert resp.status_code == 200
        assert "AI Cluster" in resp.text

    def test_cluster_detail_returns_200(self) -> None:
        mock_article = Article(
            id="a1",
            canonical_url="https://example.com/a1",
            original_url="https://example.com/a1",
            title="Article One",
            status="indexed",
        )
        with (
            patch("readweave.web.router.get_graph") as mock_graph,
            patch("readweave.web.router.get_overlay") as mock_overlay,
            patch("readweave.web.router.get_repository") as mock_repo,
        ):
            mock_graph.return_value.get_node.return_value = {
                "id": "c1",
                "label": "AI Cluster",
                "kind": "cluster",
                "summary": "About AI",
                "topics": [],
                "concepts": ["LLM"],
            }
            mock_graph.return_value.find_articles_in_cluster.return_value = ["a1"]
            mock_overlay.return_value.compute.return_value = ReadStatusOverlay(
                cluster_id="c1", unread_article_ids=["a1"]
            )
            mock_repo.return_value.get.return_value = mock_article
            resp = client.get("/ui/clusters/c1")
        assert resp.status_code == 200
        assert "AI Cluster" in resp.text
        assert "Article One" in resp.text

    def test_cluster_detail_404(self) -> None:
        with patch("readweave.web.router.get_graph") as mock_graph:
            mock_graph.return_value.get_node.return_value = None
            resp = client.get("/ui/clusters/nonexistent")
        assert resp.status_code == 404
