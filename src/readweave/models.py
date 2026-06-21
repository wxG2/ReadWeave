"""ReadWeave Pydantic domain models and LLM output schemas."""

from datetime import date, datetime
from typing import Literal, TypeAlias

from pydantic import BaseModel, Field, field_validator

# ---------------------------------------------------------------------------
# Article status lifecycle
# Pipeline: inbox → fetched → noted → indexed
# User-driven overlay: indexed(=unread) → reading → read → archived
# Any step may → failed
# ---------------------------------------------------------------------------

ArticleStatus: TypeAlias = Literal[
    "inbox",
    "fetched",
    "noted",
    "indexed",
    "unread",
    "reading",
    "read",
    "archived",
    "failed",
]

PIPELINE_STATUSES: set[ArticleStatus] = {"inbox", "fetched", "noted", "indexed", "failed"}
USER_STATUSES: set[ArticleStatus] = {"unread", "reading", "read", "archived"}


# ---------------------------------------------------------------------------
# Domain models
# ---------------------------------------------------------------------------


class Article(BaseModel):
    """Core domain model stored in SQLite."""

    id: str
    canonical_url: str
    original_url: str
    title: str = ""
    author: str | None = None
    account: str | None = None
    publish_date: date | None = None
    captured_at: datetime | None = None
    updated_at: datetime | None = None
    clean_text: str = ""
    raw_path: str | None = None
    note_path: str | None = None
    status: ArticleStatus = "inbox"
    cluster_ids: list[str] = Field(default_factory=list)
    failed_step: str | None = None
    last_error: str | None = None


class FetchResult(BaseModel):
    """Output of any Fetcher adapter."""

    original_url: str
    canonical_url: str
    status_code: int
    raw_html: str
    clean_text: str
    title: str = ""
    author: str | None = None
    account: str | None = None
    publish_date: date | None = None
    fetched_at: datetime | None = None


# ---------------------------------------------------------------------------
# LLM output schemas (validated before use)
# ---------------------------------------------------------------------------


class Concept(BaseModel):
    """A concept extracted by the LLM."""

    name: str
    explanation: str


class NoteData(BaseModel):
    """LLM output for article summarisation."""

    summary: str
    key_points: list[str]
    concepts: list[Concept] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    entities: list[str] = Field(default_factory=list)
    why_it_matters: str = ""
    questions_to_explore: list[str] = Field(default_factory=list)

    @field_validator("summary", "why_it_matters", mode="before")
    @classmethod
    def _coerce_list_to_str(cls, v: object) -> object:
        if isinstance(v, list):
            return "".join(str(item) for item in v)
        return v


class EntityNode(BaseModel):
    """A node in the LLM-extracted entity graph."""

    id: str
    name: str
    type: str
    aliases: list[str] = Field(default_factory=list)


class EntityEdge(BaseModel):
    """An edge in the LLM-extracted entity graph."""

    source: str
    target: str
    relation: str
    evidence: str = ""


class EntityGraph(BaseModel):
    """LLM output for entity/relation extraction."""

    nodes: list[EntityNode] = Field(default_factory=list)
    edges: list[EntityEdge] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Knowledge clusters and placement
# ---------------------------------------------------------------------------


class KnowledgeCluster(BaseModel):
    """A knowledge cluster grouping related articles."""

    id: str
    name: str
    summary: str = ""
    topics: list[str] = Field(default_factory=list)
    concepts: list[str] = Field(default_factory=list)
    article_ids: list[str] = Field(default_factory=list)
    centroid: list[float] | None = None
    page_path: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ClusterAssignment(BaseModel):
    """One article-to-cluster assignment with confidence."""

    article_id: str
    cluster_id: str
    cluster_name: str
    confidence: float
    reasons: list[str] = Field(default_factory=list)


class ReadStatusOverlay(BaseModel):
    """Per-cluster read state for rendering a knowledge map."""

    cluster_id: str
    unread_article_ids: list[str] = Field(default_factory=list)
    reading_article_ids: list[str] = Field(default_factory=list)
    read_article_ids: list[str] = Field(default_factory=list)
    archived_article_ids: list[str] = Field(default_factory=list)
    generated_note_paths: list[str] = Field(default_factory=list)


class RelatedArticle(BaseModel):
    """Auxiliary — only a section on cluster pages, never the core surface."""

    id: str
    title: str
    status: ArticleStatus
    score: float
    connection_reason: str = ""


class GraphPlacementResult(BaseModel):
    """Returned by POST /ingest and GET /graph/article/{id}."""

    article_id: str
    assigned_clusters: list[ClusterAssignment] = Field(default_factory=list)
    related_articles: list[RelatedArticle] = Field(default_factory=list)
    new_concepts: list[str] = Field(default_factory=list)
    updated_concepts: list[str] = Field(default_factory=list)


class IngestResult(BaseModel):
    """Returned by IngestPipeline.run()."""

    article_id: str
    status: ArticleStatus
    article_note_path: str = ""
    assigned_clusters: list[ClusterAssignment] = Field(default_factory=list)
    cluster_page_paths: list[str] = Field(default_factory=list)
    concept_page_paths: list[str] = Field(default_factory=list)
    graph_path: str = ""
    is_duplicate: bool = False
