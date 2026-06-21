"""Tests for VectorSimilarity."""

from readweave.models import Article
from readweave.store.repository import SQLiteArticleRepository
from readweave.weave.similarity import VectorSimilarity
from tests.fakes.fake_embedder import FakeEmbedder
from tests.fakes.fake_vector_index import FakeVectorIndex


def _make_article(
    article_id: str = "a1",
    title: str = "Test Article",
    text: str = "Article about AI and machine learning.",
    canonical_url: str | None = None,
    status: str = "indexed",
) -> Article:
    return Article(
        id=article_id,
        canonical_url=canonical_url or f"https://example.com/{article_id}",
        original_url=f"https://example.com/{article_id}",
        title=title,
        clean_text=text,
        status=status,
    )


class TestVectorSimilarity:
    def test_index_and_find_similar(self, tmp_path) -> None:
        embedder = FakeEmbedder()
        index = FakeVectorIndex()
        repo = SQLiteArticleRepository(tmp_path / "test.db")

        art1 = _make_article("a1", text="AI and deep learning technology")
        art2 = _make_article("a2", text="AI and deep learning technology")
        repo.insert(art1)
        repo.insert(art2)

        sim = VectorSimilarity(embedder, index, repo, top_k=5)
        sim.index_article(art1)
        sim.index_article(art2)

        related = sim.find_similar(art1)
        assert len(related) >= 1
        assert related[0].id == "a2"

    def test_empty_index_returns_empty(self, tmp_path) -> None:
        embedder = FakeEmbedder()
        index = FakeVectorIndex()
        repo = SQLiteArticleRepository(tmp_path / "test.db")

        art = _make_article("a1")
        repo.insert(art)

        sim = VectorSimilarity(embedder, index, repo, top_k=5)
        related = sim.find_similar(art)
        assert related == []

    def test_does_not_return_self(self, tmp_path) -> None:
        embedder = FakeEmbedder()
        index = FakeVectorIndex()
        repo = SQLiteArticleRepository(tmp_path / "test.db")

        art = _make_article("a1")
        repo.insert(art)

        sim = VectorSimilarity(embedder, index, repo, top_k=5)
        sim.index_article(art)
        related = sim.find_similar(art)
        assert all(r.id != "a1" for r in related)

    def test_returns_status_metadata(self, tmp_path) -> None:
        embedder = FakeEmbedder()
        index = FakeVectorIndex()
        repo = SQLiteArticleRepository(tmp_path / "test.db")

        art1 = _make_article("a1", text="Same topic content", status="indexed")
        art2 = _make_article("a2", text="Same topic content", status="read")
        repo.insert(art1)
        repo.insert(art2)

        sim = VectorSimilarity(embedder, index, repo, top_k=5)
        sim.index_article(art1)
        sim.index_article(art2)

        related = sim.find_similar(art1)
        assert len(related) == 1
        assert related[0].status == "read"

    def test_similarity_does_not_import_external(self) -> None:
        import ast
        from pathlib import Path

        source = Path("src/readweave/weave/similarity.py").read_text()
        tree = ast.parse(source)
        external = {"chromadb", "sentence_transformers"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in external
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in external
