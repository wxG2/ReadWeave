# ReadWeave — Architectural Decision Records (ADR)

Each decision is recorded in the format:
**Status** · **Context** · **Decision** · **Consequences** · **Alternatives considered**

---

## ADR-001 — Python 3.11+ with uv

**Status**: Accepted  
**Date**: 2026-06-17

**Context**: Project needs a modern, well-typed Python ecosystem with fast dependency
management. The user is a single developer working locally on macOS.

**Decision**: Use Python 3.11+ for `match` statements, better `TypeVar`, and improved
`tomllib`. Use `uv` for dependency management and virtual env creation — it is 10-100×
faster than pip and supports lockfiles.

**Consequences**: Requires `uv` to be installed (`brew install uv`). All contributors must
use Python ≥ 3.11.

**Alternatives**: `poetry` (slower, heavier), `pip + venv` (no lockfile by default).

---

## ADR-002 — FastAPI for HTTP API

**Status**: Accepted  
**Date**: 2026-06-17

**Context**: The project needs a lightweight HTTP API to accept ingest requests and serve
query results. The schemas are Pydantic-based throughout.

**Decision**: Use FastAPI. It is Pydantic-native (v2 compatible), has automatic OpenAPI
docs, is async-first, and adds minimal overhead for a single-user local service.

**Consequences**: Adds `fastapi`, `uvicorn` dependencies.

**Alternatives**: Flask (not Pydantic-native, no async), Django (too heavy for a local
tool).

---

## ADR-003 — Adapter pattern for all external services

**Status**: Accepted  
**Date**: 2026-06-17

**Context**: The project's expected evolution involves swapping: Chroma → Qdrant, NetworkX
→ Neo4j, Qwen → Ollama. Writing direct calls to these libraries throughout the codebase
would make each swap a large-scale refactor.

**Decision**: Every external service is accessed through a `typing.Protocol` interface in
`src/readweave/interfaces/`. Concrete implementations live in `src/readweave/adapters/`.
The rest of the codebase imports only from `interfaces/` and `models.py`.

**Consequences**: Slightly more boilerplate per service. Every adapter must be independently
testable with fakes. This is the single most important structural rule in the project.

**Alternatives**: Direct calls to libraries (fast to write, expensive to swap). Dependency
injection framework (over-engineering for a single-user tool).

---

## ADR-004 — Pydantic v2 validation on all LLM outputs

**Status**: Accepted  
**Date**: 2026-06-17

**Context**: LLM outputs are non-deterministic and may fail to conform to expected JSON
schemas. Using unvalidated LLM output in downstream code causes silent data corruption.

**Decision**: Every LLM call has a target Pydantic `BaseModel` schema. The `LLMClient`
interface signature is `complete(prompt: str, response_schema: type[T]) -> T`. The adapter
instructs the LLM to respond in JSON mode and parses/validates the response against the
schema. If validation fails, the adapter retries once, then raises `LLMOutputError`.

**Consequences**: Every LLM schema must be declared in `models.py`. Adds retry logic to
`LLMClient`. Raw LLM responses are logged for debugging.

**Alternatives**: Parse JSON manually (fragile), trust LLM output without validation
(silent failures).

---

## ADR-005 — Qwen API (DashScope) as the primary LLM

**Status**: Accepted  
**Date**: 2026-06-17

**Context**: The primary use case is Chinese-language WeChat articles. The LLM must produce
high-quality Chinese summaries, entity extraction, and relation descriptions. The user
confirmed this preference.

**Decision**: Use Qwen via DashScope's OpenAI-compatible API (base URL:
`https://dashscope.aliyuncs.com/compatible-mode/v1`). Recommended model:
`qwen-max` for summarisation, `qwen-turbo` for entity extraction (cost/speed trade-off
configurable via `config.py`). The `QwenClient` adapter implements `LLMClient`.

**Consequences**: Requires `DASHSCOPE_API_KEY` env var. Internet required for LLM calls.
Since the adapter uses the OpenAI SDK (compatible mode), swapping to another OpenAI-compat
API (Ollama, OpenAI, Claude via bedrock) requires only a new adapter class and config.

**Alternatives**: Claude API (strong but less Chinese-focused for this use case), Ollama
(fully local but requires local GPU; weaker Chinese structured output in small models).

---

## ADR-006 — trafilatura-first, Playwright fallback for article fetching

**Status**: Accepted  
**Date**: 2026-06-17

**Context**: WeChat public article URLs (`mp.weixin.qq.com/s/...`) may require JavaScript
rendering to display the body (JS-rendered content, WeChat anti-scrape checks). However,
many URLs are publicly accessible via a simple HTTP GET.

**Decision**: `IngestPipeline` tries `TrafilaturaFetcher` first. If it returns an empty
body or a non-200 status, it falls back to `PlaywrightFetcher` (headless Chromium). Both
implement the same `Fetcher` interface. If both fail, raise `FetchError` with the URL —
the article is stored with `status=error` in SQLite.

**Consequences**: Playwright adds a ~150 MB dependency (Chromium). A `pyproject.toml`
optional-dep group `[fetch-full]` includes Playwright so that users who only encounter
publicly-accessible articles can skip the install.

**Alternatives**: Playwright-only (reliable but always heavy), trafilatura-only (fast but
fails on JS-heavy or cookie-walled pages), manual cookie injection (fragile, requires user
to extract cookies).

---

## ADR-007 — Local sentence-transformers for embeddings

**Status**: Accepted  
**Date**: 2026-06-17

**Context**: Embeddings are generated for every article and queried on every ingest. Using
a cloud embedding API adds latency, cost, and a privacy surface for every document. The
user confirmed preference for local embeddings.

**Decision**: Use `sentence-transformers` with `BAAI/bge-small-zh-v1.5` as the default
model (78 MB, strong Chinese retrieval, runs on CPU). Implement `StEmbedder` behind the
`Embedder` interface. Model is downloaded once, cached in `~/.cache/huggingface/`.

**Consequences**: First run downloads ~78 MB. CPU inference per article is ~100–500 ms
(acceptable for a single-user tool). Swap to a larger model or cloud API by changing
`EMBEDDING_MODEL` in config and using a different `Embedder` adapter.

**Alternatives**: OpenAI `text-embedding-3-small` (cloud, cost, privacy), Voyage AI
(cloud, strong Chinese), local `m3e-base` (alternative Chinese model, similar size).

---

## ADR-008 — Chroma (embedded) for vector storage

**Status**: Accepted  
**Date**: 2026-06-17

**Context**: Vector storage must be local, zero-configuration, and easy to use from Python.
Expected corpus size is hundreds to low-thousands of articles (far below 10M vector
threshold).

**Decision**: Use Chroma in embedded mode (in-process, persistent directory at
`data/chroma/`). The `ChromaIndex` adapter implements `VectorIndex`. No separate server
process required.

**Consequences**: Chroma embedded is not suitable for concurrent multi-process access; this
is acceptable for a single-user tool. Swap to Qdrant (local server or cloud) by writing a
`QdrantIndex` adapter and changing `VECTOR_STORE` config.

**Alternatives**: Qdrant (requires a server process or Docker, better for 1M+ vectors),
FAISS (no metadata filtering, harder persistence), SQLite-vec (simpler but less feature-rich).

---

## ADR-009 — NetworkX + JSON as the knowledge graph backend (v1)

**Status**: Accepted  
**Date**: 2026-06-17

**Context**: The knowledge graph connects articles, entities, and relations. In v1 the
corpus is small (<1000 nodes); the graph fits in memory. Neo4j adds Docker / process
management overhead that is unjustified at this scale.

**Decision**: Use NetworkX in memory, serialised to `data/graph.json` (node-link format)
on every write. The `NetworkxGraph` adapter implements `GraphStore`. Node types:
`article`, `entity`. Edge types: `similar_to` (score), `contains` (article → entity),
`related_to` (entity → entity, with relation label).

**Consequences**: Graph is loaded fully into memory on startup (~milliseconds for <10K
nodes). JSON serialisation is human-readable and grep-able. At ~5K articles / ~50K nodes,
consider swapping to Neo4j.

**Alternatives**: Neo4j (powerful, but requires a running server; swap is easy via the
`GraphStore` interface), TinyDB (JSON-only, no graph traversal), raw dict (harder to query
multi-hop paths).

---

## ADR-010 — SQLite for article metadata

**Status**: Accepted  
**Date**: 2026-06-17

**Context**: Each article has metadata (id, canonical_url, title, author, date, status,
cluster_ids, note_path, failed_step, last_error) that needs to persist, be queryable
(filter by status / cluster), and
survive process restarts. This is relational data, not graph or vector.

**Decision**: Use SQLite via Python stdlib `sqlite3` (or `aiosqlite` for async). Schema
managed with a simple migration module in `store/`. No ORM in v1 (avoid SQLAlchemy/SQLModel
overhead for five tables); add if complexity grows.

**Consequences**: Zero external dependency. DB file at `data/readweave.db`. Type safety
enforced by mapping rows to Pydantic `Article` model in the repository layer.

**Alternatives**: SQLModel (adds SQLAlchemy, over-engineering for v1), PostgreSQL (no
local setup needed for a single-user tool), plain JSON file (no query capabilities).

---

## ADR-011 — Plain Python pipeline, no LangGraph in v1

**Status**: Accepted  
**Date**: 2026-06-17

**Context**: The ingest pipeline is a linear sequence: fetch → extract → summarise →
embed → weave → write. There are no conditional branches, loops, or human-in-the-loop
steps in v1.

**Decision**: Implement `IngestPipeline.run()` as a straightforward function that calls
each step sequentially. No orchestration framework.

**Consequences**: Easy to debug (plain stack traces), fast to understand, no framework
version-churn. If the pipeline grows to need branching (e.g., "if article is a thread,
decompose and process each tweet separately"), LangGraph becomes an appropriate swap —
just refactor `IngestPipeline` and leave all other modules unchanged.

**Alternatives**: LangGraph (overkill for linear flow; adds ~200 KB + state machine
complexity), Prefect/Airflow (task scheduling, not needed for on-demand single runs),
Celery (async task queue, needed only if moving to a background-worker model).

---

## ADR-012 — Karpathy vault structure (raw/ immutable, wiki/ generated)

**Status**: Accepted  
**Date**: 2026-06-17

**Context**: The vault serves two purposes: a permanent archive of source material and a
generated, interconnected knowledge layer. Conflating them makes it hard to audit what the
system generated vs. what is original source material.

**Decision**: Adopt the Karpathy two-layer vault pattern:
- `vault/raw/articles/` — immutable; fetched HTML/text is written once, never modified.
- `vault/wiki/` — generated; split into `articles/` (one note per source article),
  `clusters/` (topic-level synthesis pages), `concepts/` (concept pages), plus `index.md`
  and `log.md`. (See ADR-014 for the article-note + cluster-page split.)

The `VaultWriter` only writes to `vault/wiki/`. No code ever modifies `vault/raw/`.
`index.md` is regenerated (not appended) on every ingest to stay consistent.
`log.md` is append-only.

**Consequences**: Raw sources are always recoverable for re-processing if the note
generation logic changes. The wiki is clearly the AI-generated layer. `index.md` grows
linearly but stays human-readable at hundreds of articles.

**Alternatives**: Single flat vault (no audit trail), database-only (no Obsidian graph
view), generated notes only without raw (loses source fidelity).

---

## ADR-013 — Knowledge cluster placement over top-N recommendation

**Status**: Accepted  
**Date**: 2026-06-19  
**Supersedes**: the original "surface top-N related unread articles" framing in
PRODUCT_SPEC.md Goal 3.

**Context**: The first product framing treated weaving as "return the top-N related unread
articles for a new article." In use, a flat ranked list does not tell the user *where* a
new article fits in their accumulating knowledge, conflates the retrieval mechanism
(vector similarity) with the product goal, and treats "unread" as a special retrieval
target rather than a property of the knowledge structure.

**Decision**: The core weave operation is **knowledge graph placement**. On ingest, each
article is assigned into one or more **knowledge clusters** based on topics, concepts,
entities, arguments, and semantic similarity (`ClusterAssigner` → `ClusterAssignment`). An
existing cluster is reused when it exceeds a similarity threshold; a new cluster is created
only when none match. Vector similarity (`VectorSimilarity`) is one *signal* feeding
placement, not the deliverable. Read status (`unread` / `reading` / `read` / `archived`) is
a **read-status overlay** on graph nodes (`ReadStatusOverlay`), computed per cluster for
display — not a separate query target. A flat "related articles" list survives only as an
auxiliary section on a cluster page.

**Consequences**: Adds `weave/cluster_assigner.py` and `weave/read_overlay.py`, the
`KnowledgeCluster` / `ClusterAssignment` / `ReadStatusOverlay` / `GraphPlacementResult`
schemas, and `GET /clusters`, `GET /clusters/{id}`, `GET /graph/article/{id}` endpoints.
`GET /related/{id}` is demoted to an optional compatibility endpoint. Clustering quality
now matters (threshold tuning, cluster drift) — addressed by cluster refinement in Phase 2.

**Alternatives**: Pure top-N similarity (rejected — see Context); fully algorithmic
community detection only (deferred to Phase 3 — needs a populated graph to be meaningful;
v1 uses centroid + topic/entity overlap which works from the first article); manual
user-defined clusters (defeats the zero-effort goal).

---

## ADR-014 — Article notes plus generated cluster/concept pages (hybrid structure)

**Status**: Accepted  
**Date**: 2026-06-19

**Context**: Karpathy's LLM-Wiki pattern collapses multiple sources into topic pages,
which loses one-to-one source traceability. A pure article-per-note vault (the original
plan) preserves traceability but offers no topic-level synthesis or reading-state overview
— which ADR-013's cluster placement now requires.

**Decision**: Use a **hybrid vault structure** under `vault/wiki/`:
- `articles/{slug}.md` — one note per source article. Preserves source traceability
  (frontmatter `id`, `url`, raw-file linkage) and links to the cluster(s) it belongs to.
- `clusters/{slug}.md` — system-generated cluster page: topic-level synthesis, the
  read-status overlay (unread / read / generated notes / concept nodes), and an auxiliary
  related-articles section. Regenerated when cluster membership changes.
- `concepts/{slug}.md` — concept pages for significant recurring entities/concepts.

`NoteRenderer` produces article notes; `ClusterPageRenderer` produces cluster pages. MVP
ships **lightweight** cluster pages (synthesis paragraph + member list + overlay) — not the
deep multi-source synthesis deferred to later phases.

**Consequences**: Adds `notes/cluster_renderer.py` and the `vault/wiki/{articles,clusters,
concepts}/` layout. Cluster pages must be regenerated (not appended) on membership change,
mirroring the `index.md` regeneration rule. Article notes and cluster pages reference each
other via `[[wikilinks]]`; `VaultWriter` verifies link targets exist before writing.

**Alternatives**: Topic-only pages (loses traceability — rejected); article-only notes
(no synthesis/overview — rejected); deferring cluster pages to post-MVP (rejected — the
cluster page is where the read-status overlay lives, which is a core MVP goal).
