"""End-to-end test: fixture HTML -> fake adapters -> full pipeline."""

from pathlib import Path

import pytest

from readweave.adapters.networkx_graph import NetworkxGraph
from readweave.ingest.pipeline import IngestPipeline
from readweave.store.repository import SQLiteArticleRepository
from tests.fakes.fake_embedder import FakeEmbedder
from tests.fakes.fake_fetcher import FakeFetcher
from tests.fakes.fake_llm_client import FakeLLMClient
from tests.fakes.fake_vector_index import FakeVectorIndex

_FIXTURE_HTML = """
<html>
<head><title>测试文章：大语言模型的未来</title></head>
<body>
<h1>大语言模型的未来</h1>
<p>近年来，大语言模型（LLM）技术取得了显著进展。GPT-4、Qwen 等模型在自然语言处理领域表现出色。</p>
<p>本文探讨了 LLM 在知识管理、信息检索和个人助手方面的应用前景。</p>
</body>
</html>
"""


@pytest.fixture()
def pipeline_env(tmp_path):
    """Set up a complete pipeline environment with fakes."""
    db_path = tmp_path / "data" / "test.db"
    graph_path = tmp_path / "data" / "graph.json"
    raw_path = tmp_path / "vault" / "raw" / "articles"
    wiki_path = tmp_path / "vault" / "wiki"

    repo = SQLiteArticleRepository(db_path)
    graph = NetworkxGraph(graph_path)
    fetcher = FakeFetcher(
        raw_html=_FIXTURE_HTML,
        clean_text="大语言模型技术取得了显著进展。GPT-4、Qwen等模型表现出色。",
        title="大语言模型的未来",
        author="测试作者",
        account="TestAccount",
    )
    llm = FakeLLMClient()
    embedder = FakeEmbedder()
    vector_index = FakeVectorIndex()

    pipeline = IngestPipeline(
        fetcher=fetcher,
        llm_client=llm,
        embedder=embedder,
        vector_index=vector_index,
        graph_store=graph,
        repository=repo,
        raw_articles_path=raw_path,
        wiki_path=wiki_path,
        graph_path=graph_path,
    )
    return {
        "pipeline": pipeline,
        "repo": repo,
        "graph": graph,
        "tmp_path": tmp_path,
        "raw_path": raw_path,
        "wiki_path": wiki_path,
        "graph_path": graph_path,
    }


class TestE2EPipeline:
    def test_full_ingest(self, pipeline_env) -> None:
        env = pipeline_env
        result = env["pipeline"].run("https://mp.weixin.qq.com/s/test123")

        assert not result.is_duplicate
        assert result.status == "indexed"
        assert result.article_note_path != ""

        raw_files = list(env["raw_path"].glob("*.html"))
        assert len(raw_files) == 1

        assert Path(result.article_note_path).exists()

        assert len(result.assigned_clusters) >= 1
        assert len(result.cluster_page_paths) >= 1

        index_md = env["wiki_path"] / "index.md"
        assert index_md.exists()
        index_content = index_md.read_text()
        assert "Knowledge Clusters" in index_content or "Recent Articles" in index_content

        log_md = env["wiki_path"] / "log.md"
        assert log_md.exists()
        log_content = log_md.read_text()
        assert result.article_id in log_content

        assert env["graph_path"].exists()

        article = env["repo"].get(result.article_id)
        assert article is not None
        assert article.status == "indexed"

    def test_duplicate_ingest_returns_existing(self, pipeline_env) -> None:
        env = pipeline_env
        url = "https://mp.weixin.qq.com/s/test123"
        result1 = env["pipeline"].run(url)
        result2 = env["pipeline"].run(url)

        assert result2.is_duplicate
        assert result2.article_id == result1.article_id

    def test_concept_pages_created(self, pipeline_env) -> None:
        env = pipeline_env
        result = env["pipeline"].run("https://mp.weixin.qq.com/s/test123")
        assert len(result.concept_page_paths) >= 1
        for path in result.concept_page_paths:
            assert Path(path).exists()

    def test_cluster_page_has_overlay(self, pipeline_env) -> None:
        env = pipeline_env
        result = env["pipeline"].run("https://mp.weixin.qq.com/s/test123")
        for path in result.cluster_page_paths:
            content = Path(path).read_text()
            assert "Unread Articles" in content or "article_count" in content
