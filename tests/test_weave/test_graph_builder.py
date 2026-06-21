"""Tests for GraphBuilder."""

from readweave.adapters.networkx_graph import NetworkxGraph
from readweave.models import (
    Article,
    ClusterAssignment,
    Concept,
    EntityEdge,
    EntityGraph,
    EntityNode,
    GraphPlacementResult,
    NoteData,
)
from readweave.weave.graph_builder import GraphBuilder


def _make_article() -> Article:
    return Article(
        id="a1",
        canonical_url="https://example.com/a1",
        original_url="https://example.com/a1",
        title="Test Article",
        clean_text="Body text.",
        status="fetched",
    )


def _make_note_data() -> NoteData:
    return NoteData(
        summary="Summary.",
        key_points=["Point"],
        topics=["AI"],
        concepts=[Concept(name="LLM", explanation="Large language model")],
        entities=["OpenAI"],
    )


def _make_entity_graph() -> EntityGraph:
    return EntityGraph(
        nodes=[
            EntityNode(id="n1", name="GPT-4", type="technology"),
            EntityNode(id="n2", name="OpenAI", type="org"),
        ],
        edges=[
            EntityEdge(source="n2", target="n1", relation="created", evidence="text"),
        ],
    )


def _make_placement() -> GraphPlacementResult:
    return GraphPlacementResult(
        article_id="a1",
        assigned_clusters=[
            ClusterAssignment(
                article_id="a1",
                cluster_id="cluster_1",
                cluster_name="AI Cluster",
                confidence=0.9,
                reasons=["overlap"],
            )
        ],
    )


class TestGraphBuilder:
    def test_upsert_creates_article_node(self, tmp_path) -> None:
        graph = NetworkxGraph(tmp_path / "graph.json")
        builder = GraphBuilder(graph)
        builder.upsert(_make_article(), _make_note_data(), _make_entity_graph(), _make_placement())
        node = graph.get_node("a1")
        assert node is not None
        assert node["kind"] == "article"

    def test_upsert_creates_entity_nodes(self, tmp_path) -> None:
        graph = NetworkxGraph(tmp_path / "graph.json")
        builder = GraphBuilder(graph)
        builder.upsert(_make_article(), _make_note_data(), _make_entity_graph(), _make_placement())
        assert graph.get_node("n1") is not None
        assert graph.get_node("n2") is not None

    def test_upsert_creates_cluster_node(self, tmp_path) -> None:
        graph = NetworkxGraph(tmp_path / "graph.json")
        builder = GraphBuilder(graph)
        builder.upsert(_make_article(), _make_note_data(), _make_entity_graph(), _make_placement())
        node = graph.get_node("cluster_1")
        assert node is not None
        assert node["kind"] == "cluster"

    def test_upsert_creates_belongs_to_edge(self, tmp_path) -> None:
        graph = NetworkxGraph(tmp_path / "graph.json")
        builder = GraphBuilder(graph)
        builder.upsert(_make_article(), _make_note_data(), _make_entity_graph(), _make_placement())
        clusters = graph.find_clusters_for_article("a1")
        assert "cluster_1" in clusters

    def test_upsert_creates_topic_node(self, tmp_path) -> None:
        graph = NetworkxGraph(tmp_path / "graph.json")
        builder = GraphBuilder(graph)
        builder.upsert(_make_article(), _make_note_data(), _make_entity_graph(), _make_placement())
        node = graph.get_node("topic_ai")
        assert node is not None
        assert node["kind"] == "topic"

    def test_saves_and_reloads(self, tmp_path) -> None:
        graph_path = tmp_path / "graph.json"
        graph = NetworkxGraph(graph_path)
        builder = GraphBuilder(graph)
        builder.upsert(_make_article(), _make_note_data(), _make_entity_graph(), _make_placement())

        graph2 = NetworkxGraph(graph_path)
        assert graph2.get_node("a1") is not None
        assert graph2.get_node("cluster_1") is not None

    def test_no_direct_networkx_import(self) -> None:
        import ast
        from pathlib import Path

        source = Path("src/readweave/weave/graph_builder.py").read_text()
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name != "networkx"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("networkx")
