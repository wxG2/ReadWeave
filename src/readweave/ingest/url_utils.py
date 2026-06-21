"""URL canonicalization and article ID generation."""

import hashlib
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

TRACKING_PARAMS: set[str] = {
    # Generic
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    # WeChat
    "sn",
    "chksm",
    "scene",
    "subscene",
    "sessionid",
    "key",
    "pass_ticket",
    "wx_header",
    "exportkey",
    "devicetype",
    "lang",
    "version",
    "nettype",
    "abtest_cookie",
    "clicktime",
    "enterid",
    "fasttmpl_type",
    "fasttmpl_fullversion",
    "fasttmpl_flag",
    # Common analytics
    "fbclid",
    "gclid",
    "ref",
    "source",
    "from",
}


def canonicalize_url(url: str) -> str:
    """Canonicalize a URL by stripping tracking params and normalizing."""
    parsed = urlparse(url)

    scheme = parsed.scheme.lower() or "https"
    netloc = parsed.netloc.lower()

    params = parse_qs(parsed.query, keep_blank_values=False)
    cleaned: dict[str, list[str]] = {}
    for key, values in sorted(params.items()):
        lower_key = key.lower()
        if lower_key in TRACKING_PARAMS or lower_key.startswith("utm_"):
            continue
        cleaned[key] = values

    query = urlencode(cleaned, doseq=True)

    return urlunparse((scheme, netloc, parsed.path, parsed.params, query, ""))


def make_article_id(canonical_url: str) -> str:
    """Generate a stable article ID from a canonical URL using SHA-256."""
    return hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()
