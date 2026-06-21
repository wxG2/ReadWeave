"""Tests for VaultWriter."""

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
from readweave.notes.vault_writer import VaultWriter


def _make_article(article_id: str = "abc123", title: str = "Test Article") -> Article:
    return Article(
        id=article_id,
        canonical_url="https://example.com/article",
        original_url="https://example.com/article",
        title=title,
        captured_at=datetime.now(UTC),
        status="indexed",
    )


def _make_note_data() -> NoteData:
    return NoteData(
        summary="Summary.",
        key_points=["Point 1"],
        concepts=[Concept(name="LLM", explanation="Large language model")],
        topics=["AI"],
    )


def _make_placement(article_id: str = "abc123") -> GraphPlacementResult:
    return GraphPlacementResult(
        article_id=article_id,
        assigned_clusters=[
            ClusterAssignment(
                article_id=article_id,
                cluster_id="c1",
                cluster_name="AI Cluster",
                confidence=0.9,
                reasons=["overlap"],
            )
        ],
    )


class TestWriteArticleNote:
    def test_creates_file(self, tmp_path) -> None:
        writer = VaultWriter(tmp_path / "wiki")
        path = writer.write_article_note(_make_article(), _make_note_data(), _make_placement())
        assert (tmp_path / "wiki" / "articles" / "test-article.md").exists()
        assert "test-article.md" in path

    def test_file_contains_content(self, tmp_path) -> None:
        writer = VaultWriter(tmp_path / "wiki")
        path = writer.write_article_note(_make_article(), _make_note_data(), _make_placement())
        from pathlib import Path

        content = Path(path).read_text()
        assert "Summary" in content
        assert "abc123" in content


class TestWriteClusterPage:
    def test_creates_cluster_file(self, tmp_path) -> None:
        writer = VaultWriter(tmp_path / "wiki")
        cluster = KnowledgeCluster(id="c1", name="AI Cluster", article_ids=["a1"])
        overlay = ReadStatusOverlay(cluster_id="c1", unread_article_ids=["a1"])
        path = writer.write_cluster_page(cluster, overlay, {"a1": "Article One"})
        assert (tmp_path / "wiki" / "clusters" / "ai-cluster.md").exists()
        assert "ai-cluster.md" in path


class TestWriteConceptPage:
    def test_creates_concept_file(self, tmp_path) -> None:
        writer = VaultWriter(tmp_path / "wiki")
        path = writer.write_concept_page("LLM", "Large language model", {})
        assert (tmp_path / "wiki" / "concepts" / "llm.md").exists()
        assert "llm.md" in path


class TestRegenerateIndex:
    def test_regenerates_not_appends(self, tmp_path) -> None:
        writer = VaultWriter(tmp_path / "wiki")
        clusters = [
            KnowledgeCluster(id="c1", name="Cluster A", article_ids=["a1"]),
        ]
        articles = [_make_article()]

        writer.regenerate_index(clusters, articles)
        writer.regenerate_index(clusters, articles)

        index = (tmp_path / "wiki" / "index.md").read_text()
        assert index.count("Cluster A") == 1

    def test_index_contains_clusters(self, tmp_path) -> None:
        writer = VaultWriter(tmp_path / "wiki")
        clusters = [
            KnowledgeCluster(id="c1", name="AI Research", article_ids=["a1", "a2"]),
        ]
        writer.regenerate_index(clusters, [])
        index = (tmp_path / "wiki" / "index.md").read_text()
        assert "AI Research" in index
        assert "2 articles" in index

    def test_empty_index(self, tmp_path) -> None:
        writer = VaultWriter(tmp_path / "wiki")
        writer.regenerate_index([], [])
        index = (tmp_path / "wiki" / "index.md").read_text()
        assert "No articles ingested yet" in index


class TestAppendLog:
    def test_append_creates_log(self, tmp_path) -> None:
        writer = VaultWriter(tmp_path / "wiki")
        writer.append_log(_make_article(), ["c1"], "vault/wiki/articles/test.md")
        log_path = tmp_path / "wiki" / "log.md"
        assert log_path.exists()
        content = log_path.read_text()
        assert "abc123" in content

    def test_append_does_not_truncate(self, tmp_path) -> None:
        writer = VaultWriter(tmp_path / "wiki")
        writer.append_log(_make_article("a1", "Article One"), ["c1"], "path1.md")
        writer.append_log(_make_article("a2", "Article Two"), ["c2"], "path2.md")
        content = (tmp_path / "wiki" / "log.md").read_text()
        assert "Article One" in content
        assert "Article Two" in content


class TestEnsureConceptStub:
    def test_creates_stub(self, tmp_path) -> None:
        writer = VaultWriter(tmp_path / "wiki")
        path = writer.ensure_concept_stub("New Concept")
        from pathlib import Path

        assert Path(path).exists()
        content = Path(path).read_text()
        assert "New Concept" in content

    def test_does_not_overwrite_existing(self, tmp_path) -> None:
        writer = VaultWriter(tmp_path / "wiki")
        writer.write_concept_page("LLM", "Full explanation", {})
        writer.ensure_concept_stub("LLM")
        from pathlib import Path

        content = Path(tmp_path / "wiki" / "concepts" / "llm.md").read_text()
        assert "Full explanation" in content
