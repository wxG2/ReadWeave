"""Tests for Pydantic model validation."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from readweave.models import (
    Article,
    ClusterAssignment,
    EntityGraph,
    EntityNode,
    GraphPlacementResult,
    KnowledgeCluster,
    NoteData,
    ReadStatusOverlay,
    RelatedArticle,
)


class TestArticleStatus:
    def test_valid_pipeline_statuses(self) -> None:
        for status in ("inbox", "fetched", "noted", "indexed", "failed"):
            article = Article(
                id="abc",
                canonical_url="https://example.com",
                original_url="https://example.com",
                status=status,
            )
            assert article.status == status

    def test_valid_user_statuses(self) -> None:
        for status in ("unread", "reading", "read", "archived"):
            article = Article(
                id="abc",
                canonical_url="https://example.com",
                original_url="https://example.com",
                status=status,
            )
            assert article.status == status

    def test_invalid_status_rejected(self) -> None:
        with pytest.raises(ValidationError):
            Article(
                id="abc",
                canonical_url="https://example.com",
                original_url="https://example.com",
                status="bogus",  # type: ignore[arg-type]
            )

    def test_default_status_is_inbox(self) -> None:
        article = Article(
            id="abc",
            canonical_url="https://example.com",
            original_url="https://example.com",
        )
        assert article.status == "inbox"


class TestArticle:
    def test_minimal_article(self) -> None:
        article = Article(
            id="abc123",
            canonical_url="https://example.com/article",
            original_url="https://example.com/article?utm_source=x",
        )
        assert article.id == "abc123"
        assert article.title == ""
        assert article.author is None
        assert article.cluster_ids == []
        assert article.failed_step is None

    def test_full_article(self) -> None:
        now = datetime.now(UTC)
        article = Article(
            id="abc123",
            canonical_url="https://example.com/article",
            original_url="https://example.com/article",
            title="Test Article",
            author="Author",
            account="TestAccount",
            captured_at=now,
            updated_at=now,
            status="indexed",
            cluster_ids=["c1", "c2"],
        )
        assert article.status == "indexed"
        assert len(article.cluster_ids) == 2

    def test_failed_article(self) -> None:
        article = Article(
            id="abc",
            canonical_url="https://example.com",
            original_url="https://example.com",
            status="failed",
            failed_step="summarize",
            last_error="LLM timeout",
        )
        assert article.failed_step == "summarize"
        assert article.last_error == "LLM timeout"


class TestKnowledgeCluster:
    def test_minimal_cluster(self) -> None:
        cluster = KnowledgeCluster(id="c1", name="AI Safety")
        assert cluster.name == "AI Safety"
        assert cluster.article_ids == []
        assert cluster.concepts == []

    def test_cluster_with_articles(self) -> None:
        now = datetime.now(UTC)
        cluster = KnowledgeCluster(
            id="c1",
            name="AI Safety",
            summary="Articles about AI alignment and safety.",
            topics=["ai", "safety"],
            concepts=["alignment", "reward hacking"],
            article_ids=["a1", "a2", "a3"],
            created_at=now,
            updated_at=now,
        )
        assert len(cluster.article_ids) == 3
        assert len(cluster.topics) == 2


class TestClusterAssignment:
    def test_valid_assignment(self) -> None:
        assignment = ClusterAssignment(
            article_id="a1",
            cluster_id="c1",
            cluster_name="AI Safety",
            confidence=0.85,
            reasons=["Discusses alignment", "Mentions reward shaping"],
        )
        assert assignment.confidence == 0.85
        assert len(assignment.reasons) == 2

    def test_confidence_accepts_zero(self) -> None:
        assignment = ClusterAssignment(
            article_id="a1",
            cluster_id="c1",
            cluster_name="Misc",
            confidence=0.0,
        )
        assert assignment.confidence == 0.0


class TestNoteData:
    def test_minimal_note_data(self) -> None:
        note = NoteData(summary="A summary.", key_points=["Point 1"])
        assert note.summary == "A summary."
        assert note.topics == []
        assert note.why_it_matters == ""

    def test_full_note_data(self) -> None:
        note = NoteData(
            summary="Summary of the article.",
            key_points=["Point 1", "Point 2", "Point 3"],
            concepts=[{"name": "RAG", "explanation": "Retrieval-augmented generation"}],
            topics=["AI", "NLP"],
            entities=["OpenAI", "GPT-4"],
            why_it_matters="Advances the field.",
            questions_to_explore=["What about cost?"],
        )
        assert len(note.key_points) == 3
        assert len(note.entities) == 2


class TestEntityGraph:
    def test_empty_graph(self) -> None:
        graph = EntityGraph()
        assert graph.nodes == []
        assert graph.edges == []

    def test_graph_with_nodes_and_edges(self) -> None:
        graph = EntityGraph(
            nodes=[
                EntityNode(id="n1", name="GPT-4", type="technology"),
                EntityNode(id="n2", name="OpenAI", type="org"),
            ],
            edges=[
                {"source": "n2", "target": "n1", "relation": "created"},
            ],
        )
        assert len(graph.nodes) == 2
        assert len(graph.edges) == 1


class TestReadStatusOverlay:
    def test_empty_overlay(self) -> None:
        overlay = ReadStatusOverlay(cluster_id="c1")
        assert overlay.unread_article_ids == []
        assert overlay.reading_article_ids == []
        assert overlay.read_article_ids == []
        assert overlay.archived_article_ids == []
        assert overlay.generated_note_paths == []

    def test_overlay_with_articles(self) -> None:
        overlay = ReadStatusOverlay(
            cluster_id="c1",
            unread_article_ids=["a1", "a2"],
            read_article_ids=["a3"],
            generated_note_paths=["vault/wiki/articles/a1.md"],
        )
        assert len(overlay.unread_article_ids) == 2


class TestGraphPlacementResult:
    def test_empty_placement(self) -> None:
        result = GraphPlacementResult(article_id="a1")
        assert result.assigned_clusters == []
        assert result.related_articles == []
        assert result.new_concepts == []

    def test_placement_with_clusters_and_related(self) -> None:
        result = GraphPlacementResult(
            article_id="a1",
            assigned_clusters=[
                ClusterAssignment(
                    article_id="a1",
                    cluster_id="c1",
                    cluster_name="AI",
                    confidence=0.9,
                    reasons=["topic overlap"],
                ),
            ],
            related_articles=[
                RelatedArticle(
                    id="a2",
                    title="Related Article",
                    status="indexed",
                    score=0.85,
                    connection_reason="Same topic",
                ),
            ],
            new_concepts=["alignment"],
            updated_concepts=["transformer"],
        )
        assert len(result.assigned_clusters) == 1
        assert result.assigned_clusters[0].confidence == 0.9
        assert len(result.related_articles) == 1
