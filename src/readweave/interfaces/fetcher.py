"""Fetcher interface — fetch article content from a URL."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from readweave.models import FetchResult


@runtime_checkable
class Fetcher(Protocol):
    """Fetch article HTML and extract clean text from a URL."""

    def fetch(self, url: str) -> FetchResult: ...
