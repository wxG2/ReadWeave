"""Tests for clusters API endpoints."""

import pytest
from fastapi.testclient import TestClient

from readweave.adapters.networkx_graph import NetworkxGraph
from readweave.api import deps
from readweave.api.app import create_app
from readweave.models import Article
from readweave.store.repository import SQLiteArticleRepository


@pytest.fixture()
def client(tmp_path):
    deps.reset_singletons()
    repo = SQLiteArticleRepository(tmp_path / "test.db")
    graph = NetworkxGraph(tmp_path / "graph.json")
    deps._repo = repo
    deps._graph = graph
    deps._overlay = None
    app = create_app()
    yield TestClient(app)
    deps.reset_singletons()


def _setup_cluster_with_articles(status: str = "indexed") -> None:
    repo = deps.get_repository()
    graph = deps.get_graph()

    graph.add_node(
        "cluster_1",
        kind="cluster",
        label="AI Cluster",
        metadata={"topics": ["AI"], "concepts": ["LLM"]},
    )
    repo.insert(
        Article(
            id="a1",
            canonical_url="https://example.com/a1",
            original_url="https://example.com/a1",
            title="Article One",
            status=status,
        )
    )
    graph.add_node("a1", kind="article", label="Article One")
    graph.add_edge("a1", "cluster_1", relation="BELONGS_TO")


class TestListClusters:
    def test_empty(self, client: TestClient) -> None:
        resp = client.get("/clusters")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_returns_clusters(self, client: TestClient) -> None:
        _setup_cluster_with_articles()
        resp = client.get("/clusters")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["name"] == "AI Cluster"
        assert data[0]["unread_count"] == 1


class TestGetCluster:
    def test_get_existing(self, client: TestClient) -> None:
        _setup_cluster_with_articles()
        resp = client.get("/clusters/cluster_1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "AI Cluster"
        assert "overlay" in data

    def test_get_nonexistent(self, client: TestClient) -> None:
        resp = client.get("/clusters/nonexistent")
        assert resp.status_code == 404
