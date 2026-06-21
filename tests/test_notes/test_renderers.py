"""Tests for ArticleNoteRenderer, ClusterPageRenderer, ConceptPageRenderer."""

from datetime import UTC, datetime

from readweave.models import (
    Article,
    ClusterAssignment,
    Concept,
    GraphPlacementResult,
    KnowledgeCluster,
    NoteData,
    ReadStatusOverlay,
)
from readweave.notes.article_renderer import ArticleNoteRenderer
from readweave.notes.cluster_renderer import ClusterPageRenderer
from readweave.notes.concept_renderer import ConceptPageRenderer


def _make_article() -> Article:
    return Article(
        id="abc123",
        canonical_url="https://example.com/article",
        original_url="https://example.com/article",
        title="Test Article Title",
        author="Author",
        account="TestAccount",
        captured_at=datetime.now(UTC),
        status="indexed",
    )


def _make_note_data() -> NoteData:
    return NoteData(
        summary="A test summary of the article.",
        key_points=["Point 1", "Point 2"],
        concepts=[Concept(name="LLM", explanation="Large language model")],
        topics=["AI", "NLP"],
        entities=["OpenAI"],
        why_it_matters="Advances AI research.",
        questions_to_explore=["What next?"],
    )


def _make_placement() -> GraphPlacementResult:
    return GraphPlacementResult(
        article_id="abc123",
        assigned_clusters=[
            ClusterAssignment(
                article_id="abc123",
                cluster_id="c1",
                cluster_name="AI Research",
                confidence=0.9,
                reasons=["topic overlap"],
            )
        ],
    )


class TestArticleNoteRenderer:
    def test_render_contains_frontmatter(self) -> None:
        renderer = ArticleNoteRenderer()
        md = renderer.render(_make_article(), _make_note_data(), _make_placement())
        assert "---" in md
        assert "id: abc123" in md
        assert 'title: "Test Article Title"' in md

    def test_render_contains_summary(self) -> None:
        renderer = ArticleNoteRenderer()
        md = renderer.render(_make_article(), _make_note_data(), _make_placement())
        assert "## Summary" in md
        assert "A test summary" in md

    def test_render_contains_key_points(self) -> None:
        renderer = ArticleNoteRenderer()
        md = renderer.render(_make_article(), _make_note_data(), _make_placement())
        assert "- Point 1" in md
        assert "- Point 2" in md

    def test_render_contains_cluster_placement(self) -> None:
        renderer = ArticleNoteRenderer()
        md = renderer.render(_make_article(), _make_note_data(), _make_placement())
        assert "Knowledge Cluster Placement" in md
        assert "AI Research" in md

    def test_render_contains_concepts(self) -> None:
        renderer = ArticleNoteRenderer()
        md = renderer.render(_make_article(), _make_note_data(), _make_placement())
        assert "**LLM**" in md

    def test_render_contains_source_link(self) -> None:
        renderer = ArticleNoteRenderer()
        md = renderer.render(_make_article(), _make_note_data(), _make_placement())
        assert "[Original Article]" in md


class TestClusterPageRenderer:
    def test_render_contains_name(self) -> None:
        renderer = ClusterPageRenderer()
        cluster = KnowledgeCluster(
            id="c1",
            name="AI Research",
            article_ids=["a1"],
            topics=["AI"],
            concepts=["LLM"],
        )
        overlay = ReadStatusOverlay(
            cluster_id="c1",
            unread_article_ids=["a1"],
        )
        md = renderer.render(cluster, overlay, {"a1": "Article One"})
        assert "# AI Research" in md

    def test_render_distinguishes_unread_read(self) -> None:
        renderer = ClusterPageRenderer()
        cluster = KnowledgeCluster(id="c1", name="Test", article_ids=["a1", "a2"])
        overlay = ReadStatusOverlay(
            cluster_id="c1",
            unread_article_ids=["a1"],
            read_article_ids=["a2"],
        )
        md = renderer.render(cluster, overlay, {"a1": "Unread Art", "a2": "Read Art"})
        assert "Unread Articles" in md
        assert "Read Articles" in md
        assert "🟡" in md
        assert "✅" in md

    def test_render_includes_concepts(self) -> None:
        renderer = ClusterPageRenderer()
        cluster = KnowledgeCluster(
            id="c1",
            name="Test",
            concepts=["LLM", "RAG"],
        )
        overlay = ReadStatusOverlay(cluster_id="c1")
        md = renderer.render(cluster, overlay, {})
        assert "Core Concepts" in md
        assert "LLM" in md


class TestConceptPageRenderer:
    def test_render_concept(self) -> None:
        renderer = ConceptPageRenderer()
        md = renderer.render(
            "LLM",
            "Large language model",
            {"a1": "Article About LLMs"},
            ["AI Research"],
        )
        assert "# LLM" in md
        assert "Large language model" in md
        assert "Related Articles" in md
        assert "Related Clusters" in md
