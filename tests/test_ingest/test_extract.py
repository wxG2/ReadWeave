"""Tests for ArticleExtractor."""

from datetime import UTC, datetime

from readweave.ingest.extract import ArticleExtractor
from readweave.models import FetchResult


def _make_fetch_result(
    url: str = "https://mp.weixin.qq.com/s?__biz=MzI5&mid=100&idx=1&sn=abc",
    title: str = "Test Article",
    author: str | None = "Author",
    clean_text: str = "Article body text here.",
) -> FetchResult:
    return FetchResult(
        original_url=url,
        canonical_url=url,
        status_code=200,
        raw_html="<html><body>raw</body></html>",
        clean_text=clean_text,
        title=title,
        author=author,
        account="TestAccount",
        fetched_at=datetime.now(UTC),
    )


class TestArticleExtractor:
    def test_extract_produces_article(self) -> None:
        extractor = ArticleExtractor()
        result = extractor.extract(_make_fetch_result())
        assert result.id is not None
        assert len(result.id) == 64
        assert result.title == "Test Article"
        assert result.author == "Author"
        assert result.status == "fetched"
        assert result.clean_text == "Article body text here."

    def test_canonical_url_strips_tracking(self) -> None:
        extractor = ArticleExtractor()
        result = extractor.extract(
            _make_fetch_result(
                url="https://mp.weixin.qq.com/s?__biz=MzI5&mid=100&idx=1&sn=abc&chksm=xyz"
            )
        )
        assert "sn=" not in result.canonical_url
        assert "chksm=" not in result.canonical_url
        assert "__biz=MzI5" in result.canonical_url

    def test_same_url_produces_same_id(self) -> None:
        extractor = ArticleExtractor()
        r1 = extractor.extract(_make_fetch_result(url="https://example.com/a?sn=x"))
        r2 = extractor.extract(_make_fetch_result(url="https://example.com/a?sn=y"))
        assert r1.id == r2.id

    def test_captured_at_set(self) -> None:
        extractor = ArticleExtractor()
        result = extractor.extract(_make_fetch_result())
        assert result.captured_at is not None

    def test_different_urls_produce_different_ids(self) -> None:
        extractor = ArticleExtractor()
        r1 = extractor.extract(_make_fetch_result(url="https://example.com/a"))
        r2 = extractor.extract(_make_fetch_result(url="https://example.com/b"))
        assert r1.id != r2.id
