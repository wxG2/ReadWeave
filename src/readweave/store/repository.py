"""ArticleRepository — SQLite CRUD for article metadata."""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import UTC, datetime
from pathlib import Path  # noqa: TC003 — needed at runtime in __init__

from readweave.exceptions import RepositoryError
from readweave.models import Article, ArticleStatus

logger = logging.getLogger(__name__)

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS articles (
    id              TEXT PRIMARY KEY,
    canonical_url   TEXT UNIQUE NOT NULL,
    original_url    TEXT NOT NULL,
    title           TEXT NOT NULL DEFAULT '',
    author          TEXT,
    account         TEXT,
    publish_date    TEXT,
    captured_at     TEXT,
    updated_at      TEXT,
    clean_text      TEXT NOT NULL DEFAULT '',
    raw_path        TEXT,
    note_path       TEXT,
    status          TEXT NOT NULL DEFAULT 'inbox',
    cluster_ids     TEXT NOT NULL DEFAULT '[]',
    failed_step     TEXT,
    last_error      TEXT
);
"""

_CREATE_VERSION_TABLE = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY
);
"""


def _row_to_article(row: sqlite3.Row) -> Article:
    """Convert a sqlite3.Row to an Article model."""
    d = dict(row)
    d["cluster_ids"] = json.loads(d["cluster_ids"]) if d["cluster_ids"] else []
    return Article.model_validate(d)


class SQLiteArticleRepository:
    """SQLite-backed storage for Article metadata."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self.init_db()

    def init_db(self) -> None:
        """Create tables if they don't exist."""
        with self._conn:
            self._conn.execute(_CREATE_TABLE)
            self._conn.execute(_CREATE_VERSION_TABLE)
            cur = self._conn.execute("SELECT version FROM schema_version")
            if cur.fetchone() is None:
                self._conn.execute("INSERT INTO schema_version (version) VALUES (1)")
        logger.debug("Database initialized at %s", self._db_path)

    def insert(self, article: Article) -> None:
        """Insert a new article. Raises RepositoryError on duplicate."""
        try:
            with self._conn:
                self._conn.execute(
                    """INSERT INTO articles
                    (id, canonical_url, original_url, title, author, account,
                     publish_date, captured_at, updated_at, clean_text,
                     raw_path, note_path, status, cluster_ids, failed_step, last_error)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        article.id,
                        article.canonical_url,
                        article.original_url,
                        article.title,
                        article.author,
                        article.account,
                        str(article.publish_date) if article.publish_date else None,
                        article.captured_at.isoformat() if article.captured_at else None,
                        article.updated_at.isoformat() if article.updated_at else None,
                        article.clean_text,
                        article.raw_path,
                        article.note_path,
                        article.status,
                        json.dumps(article.cluster_ids),
                        article.failed_step,
                        article.last_error,
                    ),
                )
        except sqlite3.IntegrityError as e:
            raise RepositoryError(f"Article already exists: {article.id}") from e

    def upsert(self, article: Article) -> None:
        """Insert or fully replace an article."""
        now = datetime.now(UTC).isoformat()
        with self._conn:
            self._conn.execute(
                """INSERT OR REPLACE INTO articles
                (id, canonical_url, original_url, title, author, account,
                 publish_date, captured_at, updated_at, clean_text,
                 raw_path, note_path, status, cluster_ids, failed_step, last_error)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    article.id,
                    article.canonical_url,
                    article.original_url,
                    article.title,
                    article.author,
                    article.account,
                    str(article.publish_date) if article.publish_date else None,
                    article.captured_at.isoformat() if article.captured_at else None,
                    now,
                    article.clean_text,
                    article.raw_path,
                    article.note_path,
                    article.status,
                    json.dumps(article.cluster_ids),
                    article.failed_step,
                    article.last_error,
                ),
            )

    def get(self, article_id: str) -> Article | None:
        """Get an article by id."""
        cur = self._conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,))
        row = cur.fetchone()
        return _row_to_article(row) if row else None

    def get_by_canonical_url(self, canonical_url: str) -> Article | None:
        """Get an article by canonical URL."""
        cur = self._conn.execute(
            "SELECT * FROM articles WHERE canonical_url = ?", (canonical_url,)
        )
        row = cur.fetchone()
        return _row_to_article(row) if row else None

    def list_articles(
        self,
        status: ArticleStatus | None = None,
        cluster_id: str | None = None,
    ) -> list[Article]:
        """List articles, optionally filtered by status and/or cluster."""
        query = "SELECT * FROM articles"
        params: list[str] = []
        conditions: list[str] = []

        if status is not None:
            conditions.append("status = ?")
            params.append(status)
        if cluster_id is not None:
            conditions.append("cluster_ids LIKE ?")
            params.append(f'%"{cluster_id}"%')

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY updated_at DESC"
        cur = self._conn.execute(query, params)
        return [_row_to_article(row) for row in cur.fetchall()]

    def update_status(self, article_id: str, status: ArticleStatus) -> None:
        """Update an article's status."""
        now = datetime.now(UTC).isoformat()
        with self._conn:
            cur = self._conn.execute(
                "UPDATE articles SET status = ?, updated_at = ? WHERE id = ?",
                (status, now, article_id),
            )
            if cur.rowcount == 0:
                raise RepositoryError(f"Article not found: {article_id}")

    def update_paths(
        self,
        article_id: str,
        raw_path: str | None = None,
        note_path: str | None = None,
    ) -> None:
        """Update raw_path and/or note_path without overwriting existing raw_path."""
        existing = self.get(article_id)
        if existing is None:
            raise RepositoryError(f"Article not found: {article_id}")

        now = datetime.now(UTC).isoformat()
        new_raw = existing.raw_path if existing.raw_path else raw_path
        new_note = note_path if note_path is not None else existing.note_path

        with self._conn:
            self._conn.execute(
                "UPDATE articles SET raw_path = ?, note_path = ?, updated_at = ? WHERE id = ?",
                (new_raw, new_note, now, article_id),
            )

    def update_cluster_ids(self, article_id: str, cluster_ids: list[str]) -> None:
        """Update the cluster_ids for an article."""
        now = datetime.now(UTC).isoformat()
        with self._conn:
            cur = self._conn.execute(
                "UPDATE articles SET cluster_ids = ?, updated_at = ? WHERE id = ?",
                (json.dumps(cluster_ids), now, article_id),
            )
            if cur.rowcount == 0:
                raise RepositoryError(f"Article not found: {article_id}")

    def mark_failed(
        self,
        article_id: str,
        failed_step: str,
        last_error: str,
    ) -> None:
        """Mark an article as failed with step and error info."""
        now = datetime.now(UTC).isoformat()
        with self._conn:
            cur = self._conn.execute(
                """UPDATE articles
                SET status = 'failed', failed_step = ?, last_error = ?, updated_at = ?
                WHERE id = ?""",
                (failed_step, last_error, now, article_id),
            )
            if cur.rowcount == 0:
                raise RepositoryError(f"Article not found: {article_id}")

    def close(self) -> None:
        """Close the database connection."""
        self._conn.close()
