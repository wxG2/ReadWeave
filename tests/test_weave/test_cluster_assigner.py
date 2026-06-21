"""Tests for ClusterAssigner."""

from readweave.adapters.networkx_graph import NetworkxGraph
from readweave.models import (
    Article,
    Concept,
    EntityGraph,
    NoteData,
    RelatedArticle,
)
from readweave.weave.cluster_assigner import ClusterAssigner


def _make_article(article_id: str = "a1") -> Article:
    return Article(
        id=article_id,
        canonical_url=f"https://example.com/{article_id}",
        original_url=f"https://example.com/{article_id}",
        title="Test Article",
        clean_text="Article about AI.",
        status="fetched",
    )


def _make_note_data(
    topics: list[str] | None = None,
    concepts: list[Concept] | None = None,
) -> NoteData:
    return NoteData(
        summary="A summary.",
        key_points=["Point 1"],
        topics=topics or ["AI", "Technology"],
        concepts=concepts or [Concept(name="GPT-4", explanation="A large language model")],
        entities=["OpenAI"],
    )


def _make_entity_graph() -> EntityGraph:
    return EntityGraph()


class TestClusterAssigner:
    def test_creates_new_cluster_when_empty(self, tmp_path) -> None:
        graph = NetworkxGraph(tmp_path / "graph.json")
        assigner = ClusterAssigner(graph)
        result = assigner.assign(_make_article(), _make_note_data(), _make_entity_graph(), [])
        assert len(result.assigned_clusters) == 1
        assert result.assigned_clusters[0].confidence == 1.0
        assert "created new cluster" in result.assigned_clusters[0].reasons[0]

    def test_assigns_to_existing_cluster_by_topic_overlap(self, tmp_path) -> None:
        graph = NetworkxGraph(tmp_path / "graph.json")
        graph.add_node(
            "cluster_1",
            kind="cluster",
            label="AI Cluster",
            metadata={"topics": ["AI", "ML"], "concepts": ["GPT-4"]},
        )
        assigner = ClusterAssigner(graph)
        result = assigner.assign(
            _make_article(),
            _make_note_data(topics=["AI", "ML"]),
            _make_entity_graph(),
            [],
        )
        assert len(result.assigned_clusters) >= 1
        assert result.assigned_clusters[0].cluster_id == "cluster_1"

    def test_inherits_cluster_from_similar_article(self, tmp_path) -> None:
        graph = NetworkxGraph(tmp_path / "graph.json")
        graph.add_node(
            "cluster_1",
            kind="cluster",
            label="AI Cluster",
            metadata={"topics": [], "concepts": []},
        )
        graph.add_node("a_old", kind="article", label="Old Article")
        graph.add_edge("a_old", "cluster_1", relation="BELONGS_TO")

        assigner = ClusterAssigner(graph)
        similar = [
            RelatedArticle(
                id="a_old",
                title="Old Article",
                status="indexed",
                score=0.9,
                connection_reason="semantic similarity",
            )
        ]
        result = assigner.assign(
            _make_article(),
            _make_note_data(topics=["unique_topic"], concepts=[]),
            _make_entity_graph(),
            similar,
        )
        assert len(result.assigned_clusters) >= 1
        assert result.assigned_clusters[0].cluster_id == "cluster_1"

    def test_new_concepts_identified(self, tmp_path) -> None:
        graph = NetworkxGraph(tmp_path / "graph.json")
        assigner = ClusterAssigner(graph)
        result = assigner.assign(
            _make_article(),
            _make_note_data(
                concepts=[
                    Concept(name="NewConcept", explanation="Brand new"),
                ]
            ),
            _make_entity_graph(),
            [],
        )
        assert "NewConcept" in result.new_concepts

    def test_updated_concepts_identified(self, tmp_path) -> None:
        graph = NetworkxGraph(tmp_path / "graph.json")
        graph.add_node("concept_existing", kind="concept", label="Existing")
        assigner = ClusterAssigner(graph)
        result = assigner.assign(
            _make_article(),
            _make_note_data(
                concepts=[
                    Concept(name="Existing", explanation="Already known"),
                ]
            ),
            _make_entity_graph(),
            [],
        )
        assert "Existing" in result.updated_concepts
