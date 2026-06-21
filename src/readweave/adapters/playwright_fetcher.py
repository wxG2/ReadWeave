"""PlaywrightFetcher — headless browser fallback for JS-rendered pages."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from readweave.exceptions import FetchError
from readweave.models import FetchResult

if TYPE_CHECKING:
    from readweave.interfaces.fetcher import Fetcher

logger = logging.getLogger(__name__)


class PlaywrightFetcher:
    """Fetch article content using Playwright headless browser."""

    def __init__(self, timeout: int = 30000) -> None:
        self._timeout = timeout

    def fetch(self, url: str) -> FetchResult:
        """Fetch URL using Playwright headless Chromium."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as e:
            raise FetchError(
                "Playwright is not installed. "
                "Install with: uv add playwright && uv run playwright install chromium"
            ) from e

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page()
                page.goto(url, timeout=self._timeout, wait_until="networkidle")
                raw_html = page.content()
                title = page.title()
                browser.close()
        except Exception as e:
            raise FetchError(f"Playwright fetch failed for {url}: {e}") from e

        import trafilatura

        clean_text = trafilatura.extract(raw_html) or ""
        if not clean_text:
            raise FetchError(f"Playwright fetched but trafilatura extracted empty text from {url}")

        return FetchResult(
            original_url=url,
            canonical_url=url,
            status_code=200,
            raw_html=raw_html,
            clean_text=clean_text,
            title=title,
            fetched_at=datetime.now(UTC),
        )


class CompositeFetcher:
    """Try TrafilaturaFetcher first, fall back to PlaywrightFetcher."""

    def __init__(
        self,
        primary: Fetcher,
        fallback: Fetcher,
    ) -> None:
        self._primary = primary
        self._fallback = fallback

    def fetch(self, url: str) -> FetchResult:
        """Fetch using primary, fall back to secondary on failure."""
        try:
            return self._primary.fetch(url)
        except FetchError:
            logger.info("Primary fetcher failed for %s, trying fallback", url)
        try:
            return self._fallback.fetch(url)
        except FetchError:
            raise
        except Exception as e:
            raise FetchError(f"All fetchers failed for {url}") from e
