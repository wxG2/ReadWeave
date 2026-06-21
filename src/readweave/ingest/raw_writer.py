"""RawSourceWriter — write-once raw HTML storage."""

from __future__ import annotations

import logging
from pathlib import Path  # noqa: TC003 — needed at runtime in __init__

logger = logging.getLogger(__name__)


class RawSourceWriter:
    """Save raw HTML to vault/raw/articles/{article_id}.html (write-once)."""

    def __init__(self, raw_articles_path: Path) -> None:
        self._raw_articles_path = raw_articles_path

    def write(self, article_id: str, raw_html: str) -> str:
        """Write raw HTML if not already present. Returns the file path."""
        self._raw_articles_path.mkdir(parents=True, exist_ok=True)
        file_path = self._raw_articles_path / f"{article_id}.html"

        if file_path.exists():
            logger.debug("Raw file already exists: %s", file_path)
            return str(file_path)

        file_path.write_text(raw_html, encoding="utf-8")
        logger.info("Wrote raw source: %s", file_path)
        return str(file_path)
