"""Tests for Summarizer."""

from readweave.ingest.summarize import Summarizer
from readweave.models import Article, NoteData
from tests.fakes.fake_llm_client import FakeLLMClient


def _make_article() -> Article:
    return Article(
        id="abc123",
        canonical_url="https://example.com/article",
        original_url="https://example.com/article",
        title="Test Article",
        clean_text="This is the body text of the article about AI and technology.",
        status="fetched",
    )


class TestSummarizer:
    def test_summarize_returns_note_data(self) -> None:
        llm = FakeLLMClient()
        summarizer = Summarizer(llm)
        result = summarizer.summarize(_make_article())
        assert isinstance(result, NoteData)
        assert result.summary != ""
        assert len(result.key_points) > 0

    def test_summarize_calls_llm(self) -> None:
        llm = FakeLLMClient()
        summarizer = Summarizer(llm)
        summarizer.summarize(_make_article())
        assert llm.call_count == 1

    def test_summarize_with_custom_response(self) -> None:
        llm = FakeLLMClient(
            responses={
                "NoteData": {
                    "summary": "Custom summary.",
                    "key_points": ["Custom point"],
                    "topics": ["custom"],
                    "entities": ["CustomEntity"],
                    "why_it_matters": "Custom importance.",
                    "questions_to_explore": ["Custom question?"],
                }
            }
        )
        summarizer = Summarizer(llm)
        result = summarizer.summarize(_make_article())
        assert result.summary == "Custom summary."

    def test_summarizer_does_not_import_openai(self) -> None:
        import ast
        from pathlib import Path

        source = Path("src/readweave/ingest/summarize.py").read_text()
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("openai")
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("openai")
