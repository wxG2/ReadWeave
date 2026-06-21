"""Tests for graph API endpoints."""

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
    app = create_app()
    yield TestClient(app)
    deps.reset_singletons()


def _setup_graph() -> None:
    repo = deps.get_repository()
    graph = deps.get_graph()

    repo.insert(
        Article(
            id="a1",
            canonical_url="https://example.com/a1",
            original_url="https://example.com/a1",
            title="Article One",
            status="indexed",
        )
    )
    graph.add_node("a1", kind="article", label="Article One")
    graph.add_node("cluster_1", kind="cluster", label="AI Cluster")
    graph.add_node("concept_llm", kind="concept", label="LLM")
    graph.add_edge("a1", "cluster_1", relation="BELONGS_TO")
    graph.add_edge("a1", "concept_llm", relation="EXPLAINS")


class TestGetArticlePlacement:
    def test_existing(self, client: TestClient) -> None:
        _setup_graph()
        resp = client.get("/graph/article/a1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["article_id"] == "a1"
        assert len(data["clusters"]) == 1
        assert len(data["concepts"]) == 1

    def test_nonexistent(self, client: TestClient) -> None:
        resp = client.get("/graph/article/nonexistent")
        assert resp.status_code == 404


class TestGetRelated:
    def test_related(self, client: TestClient) -> None:
        _setup_graph()
        resp = client.get("/related/a1")
        assert resp.status_code == 200

    def test_related_nonexistent(self, client: TestClient) -> None:
        resp = client.get("/related/nonexistent")
        assert resp.status_code == 404
