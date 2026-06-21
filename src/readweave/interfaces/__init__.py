"""Abstract contracts — no external library imports allowed here."""

from readweave.interfaces.embedder import Embedder
from readweave.interfaces.fetcher import Fetcher
from readweave.interfaces.graph_store import GraphStore
from readweave.interfaces.llm_client import LLMClient
from readweave.interfaces.repository import ArticleRepository
from readweave.interfaces.vector_index import VectorIndex

__all__ = [
    "ArticleRepository",
    "Embedder",
    "Fetcher",
    "GraphStore",
    "LLMClient",
    "VectorIndex",
]
