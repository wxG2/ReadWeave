# ReadWeave — Architecture

## Philosophy

- **Local-first**: every byte lives on disk. Vault = plain Markdown. DB = SQLite. Graph =
  JSON + NetworkX. Vectors = Chroma embedded. Nothing requires a network after the initial
  fetch + LLM call.
- **Adapter pattern for every external service**: external libs live *only* in
  `adapters/`. The rest of the codebase programs against `interfaces/`. Swap Chroma →
  Qdrant, Qwen → Ollama, NetworkX → Neo4j by writing a new adapter and changing one config
  line.
- **One module, one purpose**: each subdirectory answers "what does it do, how do you use
  it, what does it depend on?" with a short answer.
- **No orchestration framework until it hurts**: the ingest pipeline is a linear function
  call sequence; plain Python is sufficient. LangGraph is noted for future use when
  branching / looping / HITL appears.
- **Karpathy vault discipline**: `vault/raw/` is immutable (fetched source never modified).
  `vault/wiki/` is the generated artefact layer, split into `articles/` (one note per
  source, preserving traceability), `clusters/` (topic-level synthesis pages), and
  `concepts/` (concept pages), plus `index.md` (content map) and `log.md` (change log).
- **Placement over recommendation**: the core job is *knowledge graph placement* — each
  article is assigned into one or more knowledge clusters by topics, concepts, entities and
  semantic similarity. A flat "top-N related articles" list is only an auxiliary section on
  a cluster page, never the primary product surface. Read status (unread / read / …) is a
  *read-status overlay* on graph nodes, not a separate retrieval target.

---

## Directory Structure

```
ReadWeave/
├── CLAUDE.md                      # Project operating instructions for Claude Code
├── pyproject.toml                 # uv-managed; all deps declared here
├── docs/                          # Design documents (this file lives here)
│   ├── PRODUCT_SPEC.md
│   ├── ARCHITECTURE.md
│   ├── ROADMAP.md
│   ├── DECISIONS.md
│   └── KARPATHY_KB_NOTES.md
│
├── src/
│   └── readweave/
│       ├── __init__.py
│       ├── config.py              # Settings (pydantic-settings); all paths + env vars
│       ├── models.py              # Pydantic domain models + all LLM output schemas
│       │
│       ├── interfaces/            # Abstract contracts — no concrete deps
│       │   ├── __init__.py
│       │   ├── fetcher.py         # Fetcher protocol: fetch(url) → FetchResult
│       │   ├── llm_client.py      # LLMClient protocol: complete(prompt, schema) → T
│       │   ├── embedder.py        # Embedder protocol: embed(texts) → list[list[float]]
│       │   ├── vector_index.py    # VectorIndex protocol: upsert / query
│       │   └── graph_store.py     # GraphStore protocol: add_node / add_edge / neighbors
│       │
│       ├── adapters/              # Concrete implementations — the only place for external libs
│       │   ├── __init__.py
│       │   ├── trafilatura_fetcher.py   # httpx + trafilatura extraction
│       │   ├── playwright_fetcher.py    # Playwright headless fallback
│       │   ├── qwen_client.py           # DashScope / OpenAI-compat Qwen LLM
│       │   ├── st_embedder.py           # sentence-transformers (bge-small-zh or similar)
│       │   ├── chroma_index.py          # Chroma embedded vector store
│       │   └── networkx_graph.py        # NetworkX graph + JSON persistence
│       │
│       ├── ingest/                # URL → structured article + summary
│       │   ├── __init__.py
│       │   ├── pipeline.py        # IngestPipeline: orchestrates fetch → extract → summarise
│       │   ├── extract.py         # ArticleExtractor: clean text, title, author, date
│       │   └── summarize.py       # Summarizer: call LLM → validate NoteSchema
│       │
│       ├── weave/                 # Place article into knowledge graph and clusters
│       │   ├── __init__.py
│       │   ├── similarity.py      # VectorSimilarity: Chroma top-k query (a signal, not the goal)
│       │   ├── entity_extract.py  # EntityExtractor: LLM → entities + relations (Pydantic)
│       │   ├── cluster_assigner.py # ClusterAssigner: choose/create clusters for an article
│       │   ├── read_overlay.py    # ReadOverlay: compute read-status overlay for a cluster
│       │   └── graph_builder.py   # GraphBuilder: upsert article/entity/cluster nodes + edges
│       │
│       ├── notes/                 # Render + write Markdown into vault
│       │   ├── __init__.py
│       │   ├── renderer.py        # NoteRenderer: Article + NoteData → article Markdown
│       │   ├── cluster_renderer.py # ClusterPageRenderer: cluster → cluster page with overlay
│       │   └── vault_writer.py    # VaultWriter: write notes/cluster pages, update index + log
│       │
│       ├── store/                 # SQLite metadata repository
│       │   ├── __init__.py
│       │   └── repository.py      # ArticleRepository: CRUD on articles table
│       │
│       └── api/                   # FastAPI application
│           ├── __init__.py
│           ├── app.py             # create_app() — wires deps, returns FastAPI instance
│           └── routers/
│               ├── ingest.py      # POST /ingest
│               ├── articles.py    # GET /articles
│               ├── clusters.py    # GET /clusters, GET /clusters/{id}
│               └── graph.py       # GET /graph/article/{id}  (placement; /related is compat)
│
├── vault/                         # Obsidian vault (gitignored)
│   ├── raw/
│   │   └── articles/              # Immutable: fetched HTML/text, named by article id
│   └── wiki/
│       ├── index.md               # Auto-maintained content map
│       ├── log.md                 # Auto-maintained change log
│       ├── articles/              # One generated note per source article (traceability)
│       │   └── <slug>.md
│       ├── clusters/              # Generated cluster pages (topic-level synthesis + overlay)
│       │   └── <cluster-slug>.md
│       └── concepts/              # Generated concept pages
│           └── <concept-slug>.md
│
├── data/                          # Runtime data (gitignored)
│   ├── readweave.db               # SQLite
│   ├── chroma/                    # Chroma persistent directory
│   └── graph.json                 # NetworkX serialised graph
│
└── tests/
    ├── conftest.py                # Shared fixtures: fake adapters, sample HTML
    ├── test_ingest/
    ├── test_weave/
    ├── test_notes/
    ├── test_store/
    ├── test_api/
    └── test_e2e.py                # One full pipeline test with fake LLM + embedder
```

---

## Module Boundaries

| Module | Does | Depends on |
|--------|------|-----------|
| `interfaces/` | Defines contracts (Protocol / ABC) | stdlib only |
| `adapters/` | Implements contracts against external libs | `interfaces/`, external libs |
| `models.py` | Pydantic domain + LLM output schemas | pydantic |
| `config.py` | All env vars, file paths, model names | pydantic-settings |
| `ingest/` | URL → `Article` + `NoteData` | `interfaces/`, `models`, `store/` |
| `weave/` | Place `Article` into knowledge graph + clusters; compute read overlay | `interfaces/`, `models` |
| `notes/` | `Article`/`KnowledgeCluster` → vault Markdown (article + cluster pages) | `models`, `config` |
| `store/` | `Article` CRUD in SQLite | `models`, `config` |
| `api/` | HTTP layer; wires everything together | all of the above |

**Rules:**
- `ingest/` must not import from `weave/` or `notes/`.
- `notes/` must not call LLM or vector store directly.
- `api/` is the *only* place that composes modules together (`pipeline.py` being the sole
  exception — it's permitted to call ingest, weave, and notes in sequence).

---

## Data Flow

```
POST /ingest { "url": "https://mp.weixin.qq.com/s/..." }
      │
      ▼
IngestPipeline.run(url)
  ├─ canonical_url = canonicalize(url); article_id = sha256(canonical_url)
  │    └─ if ArticleRepository.get(article_id) exists → return existing (idempotent)
  │
  ├─ Fetcher.fetch(url)                         → FetchResult(html, text, meta)
  │    ├─ TrafilaturaFetcher (try first)
  │    └─ PlaywrightFetcher (fallback on failure or empty)
  │
  ├─ ArticleExtractor.extract(fetch_result)     → Article(id, url, title, author,
  │                                                         publish_date, clean_text)
  ├─ VaultWriter.save_raw(article, raw_html)    → vault/raw/articles/{id}.html (write-once)
  ├─ ArticleRepository.insert(article)          → SQLite row (status=fetched)
  │
  ├─ Summarizer.summarize(article)              → NoteData (Pydantic-validated JSON)
  │    └─ LLMClient.complete(prompt, NoteSchema)             [status → noted]
  │
  ├─ Embedder.embed([article.clean_text])       → vector
  ├─ VectorIndex.upsert(article.id, vector)     → Chroma
  │
  │  ── WEAVE: knowledge graph placement (the core step) ──
  ├─ EntityExtractor.extract(article)           → EntityGraph (nodes + edges, Pydantic)
  │    └─ LLMClient.complete(prompt, EntitySchema)
  ├─ VectorSimilarity.query(vector, top_k)      → [(id, score), ...]  (a placement signal)
  ├─ ClusterAssigner.assign(article, note_data, → ClusterAssignment(cluster_ids,
  │     entity_graph, similar)                       new_clusters, reasons)
  │    └─ pick existing clusters above threshold; create a new cluster only if none match
  ├─ GraphBuilder.upsert(article, entity_graph, → graph.json updated (article/entity/
  │     assignment)                                  cluster nodes + edges)   [status → indexed]
  │
  │  ── WRITE: article note + affected cluster pages ──
  └─ VaultWriter.write(article, note_data, assignment)
       ├─ NoteRenderer.render(...)              → article note (links to its clusters)
       │     → vault/wiki/articles/{slug}.md
       ├─ for each affected cluster:
       │     ReadOverlay.compute(cluster)       → ReadStatusOverlay (per-node status)
       │     ClusterPageRenderer.render(...)    → cluster page (synthesis + overlay +
       │                                            auxiliary "related articles" section)
       │     → vault/wiki/clusters/{cluster-slug}.md
       ├─ update vault/wiki/index.md
       └─ append vault/wiki/log.md (url, note path, assigned cluster ids)

Response: GraphPlacementResult { article_id, note_path, clusters: [...], overlay summary }

GET /articles               → ArticleRepository.list() (metadata + status + cluster ids)
GET /clusters               → list clusters with counts + read-status breakdown
GET /clusters/{id}          → cluster-level knowledge map + ReadStatusOverlay
GET /graph/article/{id}     → GraphPlacementResult (clusters + in-cluster neighbours)
GET /related/{id}           → (compat) GraphStore.neighbors + VectorIndex.query — auxiliary
```

---

## Key Schemas (in `models.py`)

```python
# --- Status lifecycle (see CLAUDE.md § Article Status Lifecycle) ---
# Pipeline progression: inbox → fetched → noted → indexed; any step may → failed.
# Reading overlay (user-driven, on top of `indexed`): unread → reading → read → archived.
ArticleStatus: TypeAlias = Literal[
    "inbox", "fetched", "noted", "indexed",          # pipeline progression
    "unread", "reading", "read", "archived",         # read-status overlay
    "failed",                                         # error state
]

# Domain
class Article(BaseModel):
    id: str                    # sha256(canonical_url)
    url: str                   # original submitted url
    canonical_url: str         # tracking params stripped; basis for id
    title: str
    author: str | None
    publish_date: date | None
    clean_text: str
    fetched_at: datetime
    updated_at: datetime
    status: ArticleStatus = "inbox"
    cluster_ids: list[str] = []   # clusters this article was placed in
    note_path: str | None = None
    # failure bookkeeping (set only when status == "failed")
    failed_step: str | None = None
    last_error: str | None = None

# LLM output — NoteData (validated before use)
class NoteData(BaseModel):
    summary: str               # 3 sentences max
    key_points: list[str]      # 3-7 bullets
    tags: list[str]            # 3-8 tags
    topics: list[str]          # higher-level topics, used for clustering
    entities: list[str]        # named entities

# LLM output — EntityGraph (validated before use)
class EntityNode(BaseModel):
    name: str
    type: Literal["person", "org", "concept", "technology", "event", "other"]

class EntityEdge(BaseModel):
    source: str
    target: str
    relation: str              # e.g. "discusses", "critiques", "builds_on"

class EntityGraph(BaseModel):
    nodes: list[EntityNode]
    edges: list[EntityEdge]

# --- Knowledge clusters & placement ---
class KnowledgeCluster(BaseModel):
    id: str
    label: str                 # human-readable cluster name
    summary: str               # one-paragraph synthesis (LLM-maintained)
    topics: list[str]          # representative topics/concepts
    article_ids: list[str]
    centroid: list[float] | None = None  # mean embedding, for similarity matching
    page_path: str | None = None         # vault/wiki/clusters/{slug}.md

class ClusterAssignment(BaseModel):
    article_id: str
    cluster_ids: list[str]               # existing clusters the article joins
    new_clusters: list[KnowledgeCluster] # clusters created because none matched
    reasons: dict[str, str]              # cluster_id → one-sentence why it fits

class ReadStatusOverlay(BaseModel):
    """Per-node read state for rendering a cluster-level knowledge map."""
    cluster_id: str
    unread: list[str]          # article ids
    reading: list[str]
    read: list[str]
    archived: list[str]
    concepts: list[str]        # concept node ids (no read state)
    notes: list[str]           # generated note node ids

# Returned by POST /ingest and GET /graph/article/{id}
class GraphPlacementResult(BaseModel):
    article_id: str
    note_path: str
    clusters: list[KnowledgeCluster]
    overlay: dict[str, ReadStatusOverlay]   # cluster_id → overlay
    neighbours: list["RelatedArticle"]      # auxiliary, in-cluster nearest neighbours

# Auxiliary — only a section on cluster pages / placement responses, never the core surface
class RelatedArticle(BaseModel):
    id: str
    title: str
    status: ArticleStatus
    score: float
    connection_reason: str     # one sentence from LLM
```

---

## Interfaces (in `interfaces/`)

```python
# All interfaces are typing.Protocol or ABC; adapters implement them

class Fetcher(Protocol):
    def fetch(self, url: str) -> FetchResult: ...

class LLMClient(Protocol):
    def complete(self, prompt: str, response_schema: type[T]) -> T: ...

class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...

class VectorIndex(Protocol):
    def upsert(self, id: str, vector: list[float], metadata: dict) -> None: ...
    def query(self, vector: list[float], top_k: int, filter: dict | None) -> list[tuple[str, float]]: ...

class GraphStore(Protocol):
    def add_node(self, id: str, **attrs) -> None: ...     # node `kind`: article|entity|cluster|concept
    def add_edge(self, src: str, dst: str, **attrs) -> None: ...
    def neighbors(self, id: str, max_hops: int = 2) -> list[dict]: ...
    def nodes_of_kind(self, kind: str) -> list[dict]: ...  # e.g. all cluster nodes
    def save(self) -> None: ...
```

> **No new interface for clusters in v1.** Clusters and concepts are ordinary graph nodes
> distinguished by a `kind` attribute (`article` / `entity` / `cluster` / `concept`), so
> they persist through the existing `GraphStore` / `networkx_graph.py` adapter. A dedicated
> `ClusterStore` is deferred until the Neo4j migration (see DECISIONS ADR-009/013).

---

## Tech Selection

| Component | Choice | Rationale | Swap path |
|-----------|--------|-----------|-----------|
| Fetch (primary) | trafilatura + httpx | Best F1 on main-text extraction; lightweight | — |
| Fetch (fallback) | Playwright (chromium) | Handles WeChat JS-render & anti-scrape | — |
| LLM | Qwen API via DashScope (OpenAI-compat) | Strong Chinese; structured JSON output | Change `LLM_PROVIDER` → Ollama adapter |
| Embedding | sentence-transformers `bge-small-zh-v1.5` | Local, zero-cost, top Chinese retrieval | Change `EMBEDDING_MODEL` → cloud adapter |
| Vector store | Chroma (embedded) | Zero-config, embedded, easy Python API | Swap adapter → Qdrant |
| Knowledge graph | NetworkX + JSON | No infra, code-familiar, serialises trivially | Swap adapter → Neo4j |
| Metadata DB | SQLite (stdlib) | Local, zero-config, reliable | No swap planned |
| API | FastAPI | Async, Pydantic-native, lightweight | — |
| Deps | uv | Fast, reproducible | — |
| Lint/format | ruff | Fast, comprehensive | — |
| Type check | mypy | Catches interface violations early | — |

---

## Extension Points

1. **New Fetcher adapter** (e.g. RSS, PDF): implement `Fetcher` protocol, register in
   `config.py` `FETCHER` setting.
2. **New LLM**: implement `LLMClient`, set `LLM_PROVIDER`.
3. **New Embedder**: implement `Embedder`, set `EMBEDDING_PROVIDER`.
4. **New Vector store**: implement `VectorIndex`, set `VECTOR_STORE`.
5. **New Graph backend**: implement `GraphStore`, set `GRAPH_STORE`.
6. **New Note template**: modify `notes/renderer.py` (no other module changes).
7. **New API endpoint**: add router to `api/routers/`, mount in `api/app.py`.
