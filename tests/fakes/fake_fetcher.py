"""FakeFetcher — returns fixed FetchResult for testing."""

from __future__ import annotations

from datetime import UTC, datetime

from readweave.exceptions import FetchError
from readweave.models import FetchResult


class FakeFetcher:
    """Returns a predetermined FetchResult."""

    def __init__(
        self,
        raw_html: str = "<html><body><p>Test content</p></body></html>",
        clean_text: str = "Test content for the article body.",
        title: str = "Test Article Title",
        author: str | None = "Test Author",
        account: str | None = "TestAccount",
        should_fail: bool = False,
    ) -> None:
        self._raw_html = raw_html
        self._clean_text = clean_text
        self._title = title
        self._author = author
        self._account = account
        self._should_fail = should_fail

    def fetch(self, url: str) -> FetchResult:
        if self._should_fail:
            raise FetchError(f"Fake fetch failed for {url}")
        return FetchResult(
            original_url=url,
            canonical_url=url,
            status_code=200,
            raw_html=self._raw_html,
            clean_text=self._clean_text,
            title=self._title,
            author=self._author,
            account=self._account,
            fetched_at=datetime.now(UTC),
        )
