"""ReadWeave configuration — all env vars and file paths."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )

    # LLM
    dashscope_api_key: str = ""
    dashscope_llm_model: str = "qwen3.6-flash"
    dashscope_turbo_model: str = "qwen3.6-flash"

    # Embedding
    embedding_model: str = "BAAI/bge-small-zh-v1.5"

    # Retrieval
    top_k_similar: int = 5

    # Paths
    vault_path: Path = Path("./vault")
    data_path: Path = Path("./data")

    @property
    def raw_articles_path(self) -> Path:
        return self.vault_path / "raw" / "articles"

    @property
    def wiki_path(self) -> Path:
        return self.vault_path / "wiki"

    @property
    def wiki_articles_path(self) -> Path:
        return self.wiki_path / "articles"

    @property
    def wiki_clusters_path(self) -> Path:
        return self.wiki_path / "clusters"

    @property
    def wiki_concepts_path(self) -> Path:
        return self.wiki_path / "concepts"

    @property
    def db_path(self) -> Path:
        return self.data_path / "readweave.db"

    @property
    def chroma_path(self) -> Path:
        return self.data_path / "chroma"

    @property
    def graph_path(self) -> Path:
        return self.data_path / "graph.json"


settings = Settings()
