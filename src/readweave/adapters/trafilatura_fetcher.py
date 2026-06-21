"""TrafilaturaFetcher — httpx + trafilatura article extraction."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import httpx
import trafilatura

from readweave.exceptions import FetchError
from readweave.models import FetchResult

logger = logging.getLogger(__name__)


class TrafilaturaFetcher:
    """Fetch article content using httpx and extract with trafilatura."""

    def __init__(self, timeout: float = 30.0) -> None:
        self._timeout = timeout

    def fetch(self, url: str) -> FetchResult:
        """Fetch URL and extract clean text with trafilatura."""
        try:
            response = httpx.get(
                url,
                timeout=self._timeout,
                follow_redirects=True,
                headers={"User-Agent": "Mozilla/5.0 (compatible; ReadWeave/1.0)"},
            )
            response.raise_for_status()
        except httpx.HTTPError as e:
            raise FetchError(f"HTTP request failed for {url}: {e}") from e

        raw_html = response.text
        status_code = response.status_code

        clean_text = trafilatura.extract(raw_html) or ""
        if not clean_text:
            raise FetchError(f"trafilatura extracted empty text from {url}")

        metadata = trafilatura.extract(raw_html, output_format="json", include_comments=False)
        title = ""
        author = None
        if metadata:
            import json

            try:
                meta_dict = json.loads(metadata) if isinstance(metadata, str) else {}
                title = meta_dict.get("title", "")
                author = meta_dict.get("author") or None
            except (json.JSONDecodeError, AttributeError):
                pass

        return FetchResult(
            original_url=url,
            canonical_url=url,
            status_code=status_code,
            raw_html=raw_html,
            clean_text=clean_text,
            title=title,
            author=author,
            fetched_at=datetime.now(UTC),
        )
