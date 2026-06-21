"""ArticleExtractor — parse metadata from FetchResult into an Article."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from readweave.ingest.url_utils import canonicalize_url, make_article_id
from readweave.models import Article, FetchResult

logger = logging.getLogger(__name__)


class ArticleExtractor:
    """Extract structured article metadata from a FetchResult."""

    def extract(self, fetch_result: FetchResult) -> Article:
        """Build an Article from a FetchResult with canonical URL and id."""
        canonical = canonicalize_url(fetch_result.original_url)
        article_id = make_article_id(canonical)

        return Article(
            id=article_id,
            canonical_url=canonical,
            original_url=fetch_result.original_url,
            title=fetch_result.title,
            author=fetch_result.author,
            account=fetch_result.account,
            publish_date=fetch_result.publish_date,
            captured_at=fetch_result.fetched_at or datetime.now(UTC),
            updated_at=datetime.now(UTC),
            clean_text=fetch_result.clean_text,
            status="fetched",
        )
