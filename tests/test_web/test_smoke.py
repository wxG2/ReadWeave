"""Smoke test for Web UI."""

from fastapi.testclient import TestClient

from readweave.api.app import app

client = TestClient(app)


class TestWebSmoke:
    def test_home_returns_200(self) -> None:
        resp = client.get("/ui/")
        assert resp.status_code == 200
        assert "ReadWeave" in resp.text

    def test_home_has_htmx(self) -> None:
        resp = client.get("/ui/")
        assert "htmx.org" in resp.text

    def test_home_has_pico_css(self) -> None:
        resp = client.get("/ui/")
        assert "picocss" in resp.text
