"""Tests for URL canonicalization and article ID generation."""

from readweave.ingest.url_utils import canonicalize_url, make_article_id


class TestCanonicalizeUrl:
    def test_strips_utm_params(self) -> None:
        url = "https://example.com/article?id=1&utm_source=twitter&utm_medium=social"
        result = canonicalize_url(url)
        assert "utm_source" not in result
        assert "utm_medium" not in result
        assert "id=1" in result

    def test_strips_wechat_tracking_params(self) -> None:
        url = "https://mp.weixin.qq.com/s?__biz=MzI5&mid=100&idx=1&sn=abc123&chksm=xyz789&scene=21"
        result = canonicalize_url(url)
        assert "sn=" not in result
        assert "chksm=" not in result
        assert "scene=" not in result
        assert "__biz=MzI5" in result
        assert "mid=100" in result
        assert "idx=1" in result

    def test_normalizes_scheme_and_host(self) -> None:
        url = "HTTP://MP.WEIXIN.QQ.COM/s/AbCdEf"
        result = canonicalize_url(url)
        assert result.startswith("http://mp.weixin.qq.com/")

    def test_removes_fragment(self) -> None:
        url = "https://example.com/article?id=1#section-2"
        result = canonicalize_url(url)
        assert "#" not in result

    def test_sorts_remaining_params(self) -> None:
        url = "https://example.com/article?idx=1&__biz=MzI5&mid=100"
        result = canonicalize_url(url)
        query_part = result.split("?")[1]
        params = query_part.split("&")
        keys = [p.split("=")[0] for p in params]
        assert keys == sorted(keys)

    def test_short_wechat_url_unchanged(self) -> None:
        url = "https://mp.weixin.qq.com/s/AbCdEfGhIjKl"
        result = canonicalize_url(url)
        assert result == "https://mp.weixin.qq.com/s/AbCdEfGhIjKl"

    def test_empty_query_no_question_mark(self) -> None:
        url = "https://example.com/article?utm_source=twitter"
        result = canonicalize_url(url)
        assert result == "https://example.com/article"

    def test_strips_all_utm_variants(self) -> None:
        url = "https://example.com/page?utm_foo=bar&utm_campaign=test&id=5"
        result = canonicalize_url(url)
        assert "utm_" not in result
        assert "id=5" in result


class TestMakeArticleId:
    def test_same_url_gives_same_id(self) -> None:
        url = "https://mp.weixin.qq.com/s/AbCdEf"
        assert make_article_id(url) == make_article_id(url)

    def test_different_urls_give_different_ids(self) -> None:
        id1 = make_article_id("https://example.com/a")
        id2 = make_article_id("https://example.com/b")
        assert id1 != id2

    def test_returns_hex_string(self) -> None:
        result = make_article_id("https://example.com/article")
        assert len(result) == 64
        assert all(c in "0123456789abcdef" for c in result)

    def test_deterministic_across_calls(self) -> None:
        url = "https://mp.weixin.qq.com/s?__biz=MzI5&mid=100&idx=1"
        results = [make_article_id(url) for _ in range(10)]
        assert len(set(results)) == 1


class TestIdempotency:
    """Verify that the same original URL always maps to the same article_id."""

    def test_same_url_with_different_tracking_params(self) -> None:
        url_a = "https://mp.weixin.qq.com/s?__biz=MzI5&mid=100&idx=1&sn=aaa"
        url_b = "https://mp.weixin.qq.com/s?__biz=MzI5&mid=100&idx=1&sn=bbb&chksm=xyz"
        canonical_a = canonicalize_url(url_a)
        canonical_b = canonicalize_url(url_b)
        assert canonical_a == canonical_b
        assert make_article_id(canonical_a) == make_article_id(canonical_b)

    def test_same_url_with_and_without_utm(self) -> None:
        url_a = "https://example.com/post/123"
        url_b = "https://example.com/post/123?utm_source=wechat&utm_medium=chat"
        canonical_a = canonicalize_url(url_a)
        canonical_b = canonicalize_url(url_b)
        assert canonical_a == canonical_b
        assert make_article_id(canonical_a) == make_article_id(canonical_b)
