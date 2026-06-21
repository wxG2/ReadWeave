"""ReadWeave domain exceptions."""


class ReadWeaveError(Exception):
    """Base exception for all ReadWeave errors."""


class FetchError(ReadWeaveError):
    """Raised when article fetching fails."""


class LLMOutputError(ReadWeaveError):
    """Raised when LLM output fails validation after retry."""


class VectorIndexError(ReadWeaveError):
    """Raised when vector store operations fail."""


class GraphStoreError(ReadWeaveError):
    """Raised when knowledge graph operations fail."""


class VaultWriteError(ReadWeaveError):
    """Raised when writing to the vault fails."""


class RepositoryError(ReadWeaveError):
    """Raised when database operations fail."""
