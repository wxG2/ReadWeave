"""Tests for ReadOverlay."""

from readweave.adapters.networkx_graph import NetworkxGraph
from readweave.models import Article
from readweave.store.repository import SQLiteArticleRepository
from readweave.weave.read_overlay import ReadOverlay


def _insert_article(
    repo: SQLiteArticleRepository,
    article_id: str,
    status: str = "indexed",
    note_path: str | None = None,
) -> None:
    article = Article(
        id=article_id,
        canonical_url=f"https://example.com/{article_id}",
        original_url=f"https://example.com/{article_id}",
        title=f"Article {article_id}",
        status=status,
        note_path=note_path,
    )
    repo.insert(article)


class TestReadOverlay:
    def test_groups_by_status(self, tmp_path) -> None:
        repo = SQLiteArticleRepository(tmp_path / "test.db")
        graph = NetworkxGraph(tmp_path / "graph.json")

        graph.add_node("cluster_1", kind="cluster", label="Test Cluster")
        for aid, status in [("a1", "indexed"), ("a2", "reading"), ("a3", "read")]:
            _insert_article(repo, aid, status)
            graph.add_node(aid, kind="article", label=f"Article {aid}")
            graph.add_edge(aid, "cluster_1", relation="BELONGS_TO")

        overlay = ReadOverlay(graph, repo)
        result = overlay.compute("cluster_1")

        assert result.cluster_id == "cluster_1"
        assert "a1" in result.unread_article_ids
        assert "a2" in result.reading_article_ids
        assert "a3" in result.read_article_ids

    def test_includes_note_paths(self, tmp_path) -> None:
        repo = SQLiteArticleRepository(tmp_path / "test.db")
        graph = NetworkxGraph(tmp_path / "graph.json")

        graph.add_node("cluster_1", kind="cluster", label="Test")
        _insert_article(repo, "a1", note_path="vault/wiki/articles/a1.md")
        graph.add_node("a1", kind="article", label="Article a1")
        graph.add_edge("a1", "cluster_1", relation="BELONGS_TO")

        overlay = ReadOverlay(graph, repo)
        result = overlay.compute("cluster_1")
        assert "vault/wiki/articles/a1.md" in result.generated_note_paths

    def test_empty_cluster(self, tmp_path) -> None:
        repo = SQLiteArticleRepository(tmp_path / "test.db")
        graph = NetworkxGraph(tmp_path / "graph.json")
        graph.add_node("cluster_1", kind="cluster", label="Empty")

        overlay = ReadOverlay(graph, repo)
        result = overlay.compute("cluster_1")
        assert result.unread_article_ids == []
        assert result.read_article_ids == []

    def test_archived_articles(self, tmp_path) -> None:
        repo = SQLiteArticleRepository(tmp_path / "test.db")
        graph = NetworkxGraph(tmp_path / "graph.json")
        graph.add_node("cluster_1", kind="cluster", label="Test")
        _insert_article(repo, "a1", "archived")
        graph.add_node("a1", kind="article", label="Article a1")
        graph.add_edge("a1", "cluster_1", relation="BELONGS_TO")

        overlay = ReadOverlay(graph, repo)
        result = overlay.compute("cluster_1")
        assert "a1" in result.archived_article_ids
