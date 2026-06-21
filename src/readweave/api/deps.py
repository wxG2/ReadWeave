"""Dependency wiring for the FastAPI app."""

from __future__ import annotations

from readweave.adapters.networkx_graph import NetworkxGraph
from readweave.config import settings
from readweave.ingest.pipeline import IngestPipeline
from readweave.store.repository import SQLiteArticleRepository
from readweave.weave.read_overlay import ReadOverlay

_repo: SQLiteArticleRepository | None = None
_graph: NetworkxGraph | None = None
_pipeline: IngestPipeline | None = None
_overlay: ReadOverlay | None = None


def get_repository() -> SQLiteArticleRepository:
    """Get or create the article repository singleton."""
    global _repo
    if _repo is None:
        _repo = SQLiteArticleRepository(settings.db_path)
    return _repo


def get_graph() -> NetworkxGraph:
    """Get or create the graph store singleton."""
    global _graph
    if _graph is None:
        _graph = NetworkxGraph(settings.graph_path)
    return _graph


def get_overlay() -> ReadOverlay:
    """Get or create the read overlay singleton."""
    global _overlay
    if _overlay is None:
        _overlay = ReadOverlay(get_graph(), get_repository())
    return _overlay


def get_pipeline() -> IngestPipeline:
    """Get or create the ingest pipeline singleton."""
    global _pipeline
    if _pipeline is None:
        from readweave.adapters.trafilatura_fetcher import TrafilaturaFetcher

        try:
            from readweave.adapters.st_embedder import StEmbedder

            embedder = StEmbedder(settings.embedding_model)
        except Exception:
            from tests.fakes.fake_embedder import FakeEmbedder

            embedder = FakeEmbedder()  # type: ignore[assignment]

        try:
            from readweave.adapters.chroma_index import ChromaIndex

            vector_index = ChromaIndex(settings.chroma_path)
        except Exception:
            from tests.fakes.fake_vector_index import FakeVectorIndex

            vector_index = FakeVectorIndex()  # type: ignore[assignment]

        from readweave.adapters.qwen_client import QwenClient

        llm_client = QwenClient(
            api_key=settings.dashscope_api_key,
            model=settings.dashscope_llm_model,
        )

        _pipeline = IngestPipeline(
            fetcher=TrafilaturaFetcher(),
            llm_client=llm_client,
            embedder=embedder,
            vector_index=vector_index,
            graph_store=get_graph(),
            repository=get_repository(),
            raw_articles_path=settings.raw_articles_path,
            wiki_path=settings.wiki_path,
            graph_path=settings.graph_path,
        )
    return _pipeline


def reset_singletons() -> None:
    """Reset all singletons (for testing)."""
    global _repo, _graph, _pipeline, _overlay
    _repo = None
    _graph = None
    _pipeline = None
    _overlay = None
