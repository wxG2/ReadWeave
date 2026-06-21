"""Tests for RawSourceWriter."""

from readweave.ingest.raw_writer import RawSourceWriter


class TestRawSourceWriter:
    def test_write_creates_file(self, tmp_path) -> None:
        writer = RawSourceWriter(tmp_path / "raw" / "articles")
        path = writer.write("abc123", "<html>content</html>")
        assert (tmp_path / "raw" / "articles" / "abc123.html").exists()
        assert (
            tmp_path / "raw" / "articles" / "abc123.html"
        ).read_text() == "<html>content</html>"
        assert "abc123.html" in path

    def test_write_once_does_not_overwrite(self, tmp_path) -> None:
        writer = RawSourceWriter(tmp_path / "raw" / "articles")
        writer.write("abc123", "<html>original</html>")
        writer.write("abc123", "<html>new content</html>")
        content = (tmp_path / "raw" / "articles" / "abc123.html").read_text()
        assert content == "<html>original</html>"

    def test_write_returns_path(self, tmp_path) -> None:
        writer = RawSourceWriter(tmp_path / "raw" / "articles")
        path = writer.write("abc123", "<html>content</html>")
        assert path.endswith("abc123.html")

    def test_creates_directory(self, tmp_path) -> None:
        writer = RawSourceWriter(tmp_path / "deep" / "nested" / "path")
        writer.write("abc123", "<html>content</html>")
        assert (tmp_path / "deep" / "nested" / "path" / "abc123.html").exists()
