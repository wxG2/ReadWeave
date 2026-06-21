"""Tests for EntityExtractor."""

from readweave.models import Article, EntityGraph
from readweave.weave.entity_extract import EntityExtractor
from tests.fakes.fake_llm_client import FakeLLMClient


def _make_article() -> Article:
    return Article(
        id="abc123",
        canonical_url="https://example.com/article",
        original_url="https://example.com/article",
        title="Test Article",
        clean_text="OpenAI released GPT-4 which represents a major advance.",
        status="fetched",
    )


class TestEntityExtractor:
    def test_extract_returns_entity_graph(self) -> None:
        llm = FakeLLMClient()
        extractor = EntityExtractor(llm)
        result = extractor.extract(_make_article())
        assert isinstance(result, EntityGraph)
        assert len(result.nodes) > 0
        assert len(result.edges) > 0

    def test_extract_calls_llm(self) -> None:
        llm = FakeLLMClient()
        extractor = EntityExtractor(llm)
        extractor.extract(_make_article())
        assert llm.call_count == 1

    def test_entity_nodes_have_types(self) -> None:
        llm = FakeLLMClient()
        extractor = EntityExtractor(llm)
        result = extractor.extract(_make_article())
        for node in result.nodes:
            assert node.type in (
                "article",
                "concept",
                "topic",
                "entity",
                "technology",
                "person",
                "org",
            )

    def test_extractor_does_not_import_openai(self) -> None:
        import ast
        from pathlib import Path

        source = Path("src/readweave/weave/entity_extract.py").read_text()
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("openai")
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("openai")

    def test_llm_failure_raises(self) -> None:
        import pytest

        from readweave.exceptions import LLMOutputError

        llm = FakeLLMClient(should_fail=True)
        extractor = EntityExtractor(llm)
        with pytest.raises(LLMOutputError):
            extractor.extract(_make_article())
