"""Test ingest UI endpoints."""

from unittest.mock import patch

from fastapi.testclient import TestClient

from readweave.api.app import app
from readweave.models import Article, IngestResult

client = TestClient(app)


class TestIngestUI:
    def test_post_ingest_returns_polling_partial(self) -> None:
        """POST /ui/ingest returns HTML with hx-get polling."""
        with patch("readweave.web.router.get_pipeline") as mock_pipe:
            mock_pipe.return_value.run.return_value = IngestResult(
                article_id="abc123", status="indexed"
            )
            resp = client.post("/ui/ingest", data={"url": "https://example.com/article"})
        assert resp.status_code == 200
        assert "hx-get" in resp.text or "abc123" in resp.text

    def test_ingest_status_indexed(self) -> None:
        """GET /ui/ingest-status returns success when article is indexed."""
        mock_article = Article(
            id="abc123",
            canonical_url="https://example.com/article",
            original_url="https://example.com/article",
            title="Test Article",
            status="indexed",
        )
        with patch("readweave.web.router.get_repository") as mock_repo:
            mock_repo.return_value.get.return_value = mock_article
            resp = client.get("/ui/ingest-status/abc123")
        assert resp.status_code == 200
        assert "Test Article" in resp.text

    def test_ingest_status_processing(self) -> None:
        """GET /ui/ingest-status returns spinner when still processing."""
        mock_article = Article(
            id="abc123",
            canonical_url="https://example.com/article",
            original_url="https://example.com/article",
            status="fetched",
        )
        with patch("readweave.web.router.get_repository") as mock_repo:
            mock_repo.return_value.get.return_value = mock_article
            resp = client.get("/ui/ingest-status/abc123")
        assert resp.status_code == 200
        assert "hx-get" in resp.text  # still polling

    def test_ingest_status_failed(self) -> None:
        """GET /ui/ingest-status shows error on failure."""
        mock_article = Article(
            id="abc123",
            canonical_url="https://example.com/article",
            original_url="https://example.com/article",
            status="failed",
            last_error="Connection timeout",
        )
        with patch("readweave.web.router.get_repository") as mock_repo:
            mock_repo.return_value.get.return_value = mock_article
            resp = client.get("/ui/ingest-status/abc123")
        assert resp.status_code == 200
        assert "Connection timeout" in resp.text
