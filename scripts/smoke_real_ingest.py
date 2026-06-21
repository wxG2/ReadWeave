"""Manual smoke test: ingest a real WeChat article URL.

Usage:
    uv run python scripts/smoke_real_ingest.py "https://mp.weixin.qq.com/s/..."

This is NOT part of the automated test suite. It requires:
- A valid DASHSCOPE_API_KEY in .env
- Network access
- sentence-transformers model downloaded
"""

from __future__ import annotations

import json
import sys


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python scripts/smoke_real_ingest.py <url>")
        sys.exit(1)

    url = sys.argv[1]

    from readweave.adapters.networkx_graph import NetworkxGraph
    from readweave.adapters.qwen_client import QwenClient
    from readweave.adapters.trafilatura_fetcher import TrafilaturaFetcher
    from readweave.config import settings
    from readweave.ingest.pipeline import IngestPipeline
    from readweave.store.repository import SQLiteArticleRepository

    try:
        from readweave.adapters.st_embedder import StEmbedder

        embedder = StEmbedder(settings.embedding_model)
    except Exception as e:
        print(f"Warning: Could not load StEmbedder ({e}), using fake")
        from tests.fakes.fake_embedder import FakeEmbedder

        embedder = FakeEmbedder()  # type: ignore[assignment]

    try:
        from readweave.adapters.chroma_index import ChromaIndex

        vector_index = ChromaIndex(settings.chroma_path)
    except Exception as e:
        print(f"Warning: Could not load ChromaIndex ({e}), using fake")
        from tests.fakes.fake_vector_index import FakeVectorIndex

        vector_index = FakeVectorIndex()  # type: ignore[assignment]

    repo = SQLiteArticleRepository(settings.db_path)
    graph = NetworkxGraph(settings.graph_path)

    try:
        from readweave.adapters.playwright_fetcher import CompositeFetcher, PlaywrightFetcher

        fetcher = CompositeFetcher(TrafilaturaFetcher(), PlaywrightFetcher())
    except Exception:
        fetcher = TrafilaturaFetcher()  # type: ignore[assignment]

    llm = QwenClient(
        api_key=settings.dashscope_api_key,
        model=settings.dashscope_llm_model,
    )

    pipeline = IngestPipeline(
        fetcher=fetcher,
        llm_client=llm,
        embedder=embedder,
        vector_index=vector_index,
        graph_store=graph,
        repository=repo,
        raw_articles_path=settings.raw_articles_path,
        wiki_path=settings.wiki_path,
        graph_path=settings.graph_path,
    )

    print(f"Ingesting: {url}")
    result = pipeline.run(url)
    print(json.dumps(result.model_dump(), ensure_ascii=False, indent=2))
    print("\nDone!")


if __name__ == "__main__":
    main()
