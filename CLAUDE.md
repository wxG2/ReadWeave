# ReadWeave — Project Instructions for Claude Code

This file tells Claude Code how this project works. Read it before touching any code.

---

## What This Project Is

A local-first reading-ingestion agent. The user submits a WeChat 公众号 article URL via
`POST /ingest`; the system fetches the article, generates a structured Markdown note,
saves it to a local Obsidian vault, and weaves the article into a vector + knowledge graph
so related unread articles are surfaced automatically.

Detailed design: see `docs/ARCHITECTURE.md`. Product requirements: `docs/PRODUCT_SPEC.md`.
Tech decisions: `docs/DECISIONS.md`.

**Core principle (read this first):** ReadWeave's core is **knowledge graph placement**,
not top-N unread recommendation. On ingest, an article is *placed into one or more knowledge
clusters* (by topics, concepts, entities, semantic similarity); a new cluster is created
only when none match. `unread` / `reading` / `read` / `archived` is a **read-status overlay**
on graph nodes — a property of the structure, not a separate retrieval target. A flat
"related articles" list is only an auxiliary section on a cluster page; never build it as
the primary product surface. See `docs/DECISIONS.md` ADR-013 and ADR-014.

---

## MVP Scope

**In scope (v1):**
URL / CLI submission, article fetch (trafilatura + Playwright fallback), raw HTML save to
`vault/raw/`, structured Markdown note generation (Qwen), SQLite article metadata, Markdown
note write to `vault/wiki/`, local embedding + Chroma vector similarity, LLM entity/relation
extraction into NetworkX graph, `index.md` + `log.md` maintenance, basic `GET /articles`
and `GET /related/{id}` endpoints.

**Out of scope (do not implement in v1):**
Personal WeChat bot / 微信个人号机器人, Neo4j, Qdrant, LangGraph, Celery / background task
queues, complex frontend / SPA, multi-user auth, batch import, scheduled re-crawl, RSS
ingestion.

---

## Project Layout (critical paths)

```
src/readweave/
  interfaces/       ← abstract contracts (Protocol). Never import external libs here.
  adapters/         ← concrete impls of interfaces. The ONLY place for external libs.
  ingest/           ← URL → Article + NoteData (knows nothing about weave/ or notes/)
  weave/            ← Article → related articles + graph delta
  notes/            ← Article + NoteData → vault Markdown files
  store/            ← SQLite metadata (ArticleRepository)
  api/              ← FastAPI routers + app wiring
  config.py         ← all env vars and file paths (pydantic-settings)
  models.py         ← all Pydantic domain models + LLM output schemas

vault/
  raw/articles/     ← IMMUTABLE. Never modify files here after writing.
  wiki/             ← generated notes + index.md + log.md

data/               ← runtime data (gitignored): readweave.db, chroma/, graph.json
```

Full tree with descriptions: `docs/ARCHITECTURE.md § Directory Structure`.

---

## Language & Tools

- **Python 3.11+** — use `match` statements, `tomllib`. Do **not** use Python 3.12-only
  syntax (`type X = ...` aliases, `type` keyword for generics). Use `TypeAlias` from
  `typing` instead.
- **uv** — `uv add <pkg>` to add deps; `uv run pytest` to run tests; `uv run python -m
  readweave.api` to start the server.
- **ruff** — `uv run ruff check .` and `uv run ruff format .`. Run before every commit.
- **mypy** — `uv run mypy src/`. Fix type errors; do not use `# type: ignore` without a comment.
- **pytest** — `uv run pytest tests/`. All tests must pass before marking a task done.

---

## Naming Conventions

| Entity | Convention | Example |
|--------|-----------|---------|
| Package | snake_case | `readweave` |
| Module | snake_case | `trafilatura_fetcher.py` |
| Class | PascalCase | `TrafilaturaFetcher` |
| Interface | PascalCase (no `I` prefix) | `Fetcher`, `LLMClient` |
| Adapter | `<Tech><Interface>` | `ChromaIndex`, `QwenClient` |
| Function | snake_case, verb-first | `fetch_article()`, `build_graph()` |
| Pydantic model | PascalCase | `Article`, `NoteData`, `EntityGraph` |
| Constants | UPPER_SNAKE | `DEFAULT_TOP_K = 5` |
| Config fields | UPPER_SNAKE in env, snake_case in `Settings` | `DASHSCOPE_API_KEY` / `settings.dashscope_api_key` |

---

## Module Rules (enforce strictly)

1. `interfaces/` — **no external imports**. stdlib only. Defines `typing.Protocol` or ABC.
2. `adapters/` — implements interfaces. External libs imported here and nowhere else.
3. `ingest/` — imports from `interfaces/`, `models`, `store/`. Must NOT import `weave/` or `notes/`.
4. `weave/` — imports from `interfaces/`, `models`. No direct vault or DB access.
5. `notes/` — imports from `models`, `config`. No LLM or vector store calls.
6. `store/` — imports from `models`, `config`. No business logic.
7. `api/` — the wiring layer. May import from all modules. Compose in `api/app.py` only.
8. `IngestPipeline` in `ingest/pipeline.py` is the **sole exception** — it calls ingest,
   weave, and notes in sequence. Keep it thin (orchestration only, no logic).

---

## Interfaces (don't bypass them)

All external service calls go through these interfaces in `interfaces/`:

- `Fetcher.fetch(url: str) -> FetchResult`
- `LLMClient.complete(prompt: str, response_schema: type[T]) -> T`
- `Embedder.embed(texts: list[str]) -> list[list[float]]`
- `VectorIndex.upsert / query`
- `GraphStore.add_node / add_edge / neighbors / save`

If you need a new external service, create a new interface file first, then an adapter.
Never call `chromadb`, `networkx`, `openai`, `sentence_transformers`, etc. directly from
`ingest/`, `weave/`, or `notes/`.

---

## LLM Calls — Rules

- Every LLM call goes through `LLMClient.complete(prompt, ResponseSchema)`.
- `ResponseSchema` must be a Pydantic `BaseModel` declared in `models.py`.
- The adapter enables JSON mode and validates against the schema. If validation fails,
  it retries once. On second failure, it raises `LLMOutputError`.
- Log raw LLM responses at DEBUG level before parsing.
- Never pass unvalidated LLM JSON to any downstream function.

---

## Vault Rules

- `vault/raw/articles/` — write once, never modify. Filename: `{article_id}.html`.
- `vault/wiki/articles/{slug}.md` — generated article note; overwrite allowed on re-ingest.
- `vault/wiki/clusters/{slug}.md` — generated cluster page; **regenerated** when cluster
  membership changes (not hand-edited, not appended).
- `vault/wiki/concepts/{slug}.md` — generated concept page.
- `vault/wiki/index.md` — **regenerated** (not appended) after every ingest.
- `vault/wiki/log.md` — **append-only**. Never truncate.
- `[[wikilinks]]` (article↔cluster↔concept) must point to a file that actually exists under
  `vault/wiki/`. `VaultWriter` must verify this before writing.

---

## Knowledge Base Philosophy

ReadWeave follows a **source-to-wiki** knowledge construction model:

| Layer | Path | Mutability | Owner |
|-------|------|-----------|-------|
| **raw** | `vault/raw/articles/` | Immutable — write once, never modify | System (fetcher) |
| **wiki/articles** | `vault/wiki/articles/{slug}.md` | System-generated — overwrite on re-ingest | System (pipeline) |
| **wiki/clusters** | `vault/wiki/clusters/{slug}.md` | System-generated — regenerated on membership change | System (VaultWriter) |
| **wiki/concepts** | `vault/wiki/concepts/{slug}.md` | System-generated | System (VaultWriter) |
| **index** | `vault/wiki/index.md` | Auto-generated — regenerated after every ingest | System (VaultWriter) |
| **log** | `vault/wiki/log.md` | Append-only — never truncate | System (VaultWriter) |

User-written content and system-generated content must be **strictly separated**. The user
may create their own notes anywhere in `vault/` outside `vault/wiki/` and `vault/raw/`;
the system never reads or modifies user-created files.

---

## Article Status Lifecycle

```
             ┌─────────┐
  POST /ingest │  inbox  │  URL received, not yet fetched
             └────┬────┘
                  │ fetch success
             ┌────▼────┐
             │ fetched  │  raw HTML saved; metadata in SQLite
             └────┬────┘
                  │ LLM summary + note generated
             ┌────▼────┐
             │  noted   │  NoteData validated; wiki note written
             └────┬────┘
                  │ embedding + graph updated, index.md regenerated
             ┌────▼────┐
             │ indexed  │  fully processed → treated as "unread"
             └────┬────┘
                  │ user opens / begins reading
             ┌────▼────┐
             │ reading  │  (optional — user marks explicitly)
             └────┬────┘
                  │ user finishes
             ┌────▼────┐
             │  read    │  user marks explicitly
             └────┬────┘
                  │ user archives
             ┌────▼─────┐
             │ archived  │  hidden from default queries
             └──────────┘

  Any step can fail →  ┌────────┐
                       │ failed  │  records failed_step, last_error, updated_at
                       └────────┘
```

- After successful processing, the article status is `indexed` (semantically "unread").
- Only **explicit user action** transitions to `reading`, `read`, or `archived`.
- API queries default to showing `indexed` (unread) articles; `archived` is excluded unless
  requested.

---

## Idempotency and Failure Handling

- **No duplicate articles**: `article_id = sha256(canonical_url)`. If the same URL is
  submitted twice, return the existing article (do not re-create).
- **Canonical URL**: strip tracking params (`utm_*`, `sn`, `chksm`, etc.) before hashing.
- **Raw source immutability**: once `vault/raw/articles/{id}.html` is written, never
  overwrite. A re-ingest updates the wiki note but preserves the original raw file.
- **Step-level retryability**: the pipeline records progress per step. On failure, the
  article is marked `failed` with `failed_step` (e.g. `"summarize"`), `last_error`
  (exception message), and `updated_at`. A retry resumes from the failed step, not from
  scratch.
- **Failure safety**: a failed step must **never** delete an existing wiki note,
  `index.md` entry, or graph node. Partial progress is preserved.

---

## Markdown Note Template

Every generated article note in `vault/wiki/articles/{slug}.md` follows this structure:

```markdown
---
id: <article_id>
title: "<title>"
url: "<original_url>"
source: "wechat"
account: "<公众号名称>"
captured_at: "2026-06-17T14:32:00+08:00"
status: "indexed"
topics: ["topic1", "topic2"]
entities: ["entity1", "entity2"]
related:
  - id: "<related_id>"
    title: "<related_title>"
---

## Summary

<3-sentence summary>

## Key Points

- point 1
- point 2
- ...

## Concepts

- **Concept A**: one-line explanation
- ...

## Why It Matters

<1-2 sentences on significance or implication>

## Related Unread Articles

- [[related-slug]] — one-sentence connection reason
- ...

## Questions to Explore

- question 1
- question 2
```

`NoteRenderer` produces this format. All YAML frontmatter fields are required (use `null`
for genuinely unavailable values like `account`).

---

## Agent and Workflow Policy

v1 uses a **deterministic linear pipeline** — no agents, no LangGraph, no multi-step
reasoning loops. Each pipeline step is a plain function call.

Before introducing any of the following, you **must** first record the justification in
`docs/DECISIONS.md` as an ADR:

- LangGraph or any graph-based orchestration
- Multi-agent delegation (e.g. one agent for fetch, another for summarise)
- Celery / background task queues
- Autonomous retry loops with LLM-driven decisions

The bar: "the linear pipeline cannot express this workflow" — not "it would be elegant."

---

## Pydantic Schemas (all in `models.py`)

- `Article` — domain model; stored in SQLite (carries `status`, `cluster_ids`, failure fields).
- `FetchResult` — output of any `Fetcher`.
- `NoteData` — LLM output for summarisation (incl. `topics`); validated before use.
- `EntityGraph` — LLM output for entity extraction; validated before use.
- `KnowledgeCluster` — a knowledge cluster (label, summary, members, centroid, page path).
- `ClusterAssignment` — output of `ClusterAssigner`: which clusters an article joins/creates.
- `ReadStatusOverlay` — per-node read state for rendering a cluster knowledge map.
- `GraphPlacementResult` — returned by `POST /ingest` and `GET /graph/article/{id}`.
- `RelatedArticle` — auxiliary (cluster-page section / placement neighbours), not the core surface.

Add new schemas to `models.py`. Do not define Pydantic models inside adapters or routers.

---

## Testing Rules

- Unit tests: mock all interfaces with fakes. **No network calls, no disk I/O to real
  vault/data** in unit tests. Use `tmp_path` fixture for any disk writes.
- One E2E test in `tests/test_e2e.py`: uses a fixture HTML file, fake LLMClient, fake
  Embedder; verifies a note appears at the expected path and `index.md` is updated.
- Test files mirror `src/readweave/` structure:
  `tests/test_ingest/`, `tests/test_weave/`, `tests/test_notes/`, `tests/test_store/`,
  `tests/test_api/`.
- Minimum coverage target: 80% on `ingest/`, `weave/`, `notes/`, `store/`.
- Run `uv run pytest --cov=src/readweave` to check.

---

## Code Style

- Type hints on **every** function parameter and return value.
- Docstrings on every public class and function (one-line summary is enough; add
  `Args:` / `Returns:` for non-obvious signatures).
- Keep functions short (< ~40 lines). If a function grows large, extract a helper.
- No `print()` in library code — use `logging.getLogger(__name__)`.
- No `**kwargs` in public interfaces — be explicit.
- Prefer `pathlib.Path` over `str` for file paths throughout.
- `datetime` objects must be timezone-aware (`datetime.now(UTC)` not `datetime.utcnow()`).

---

## Configuration (`config.py`)

All tunable values live in `Settings` (pydantic-settings). Environment variables:

```
DASHSCOPE_API_KEY       # required
DASHSCOPE_LLM_MODEL     # default: qwen3.6-flash
DASHSCOPE_TURBO_MODEL   # default: qwen3.6-flash (for entity extraction)
EMBEDDING_MODEL         # default: BAAI/bge-small-zh-v1.5
TOP_K_SIMILAR           # default: 5
VAULT_PATH              # default: ./vault
DATA_PATH               # default: ./data
```

Never hardcode paths, model names, or API keys. Read them from `settings`.

---

## ADR Discipline

Every non-trivial design decision must be recorded in `docs/DECISIONS.md` **before**
implementing. Format: Status · Context · Decision · Consequences · Alternatives.

"Non-trivial" means: a choice between two viable alternatives, a new external dependency,
a change to module boundaries, or a change to a Pydantic schema that affects stored data.

---

## Anti-Patterns (never do these)

| Anti-pattern | Why |
|---|---|
| Direct import of `chromadb`, `networkx`, `openai` outside `adapters/` | Breaks the swap-ability guarantee |
| LLM output used without Pydantic validation | Silent data corruption |
| Writing to `vault/raw/` after initial write | Breaks immutability / audit trail |
| Appending to `index.md` without regenerating | Creates stale/duplicate entries |
| Giant functions that do fetch + summarise + write | Single-responsibility; test coverage |
| `# type: ignore` without explanation | Masks bugs |
| Hardcoded API keys or file paths | Use `config.py` |
| `import *` | Explicit imports only |
| Catching bare `except Exception:` and silencing it | Log and re-raise or handle specifically |
| Adding a new orchestration framework "just in case" | YAGNI; linear pipeline is fine |

---

## Common Commands

```bash
# Install deps
uv sync

# Run server (dev)
uv run uvicorn readweave.api.app:app --reload

# Run all tests
uv run pytest

# Run tests with coverage
uv run pytest --cov=src/readweave --cov-report=term-missing

# Lint and format
uv run ruff check . && uv run ruff format .

# Type check
uv run mypy src/

# Ingest an article (once CLI is wired)
uv run python -m readweave.cli ingest "https://mp.weixin.qq.com/s/..."
```

---

## Phase Checklist (before starting implementation)

- [ ] `docs/PRODUCT_SPEC.md` — read and understood
- [ ] `docs/ARCHITECTURE.md` — read and understood
- [ ] `docs/DECISIONS.md` — all ADRs noted
- [ ] `docs/ROADMAP.md` — current phase identified
- [ ] This file — read completely

Start at the top of the current roadmap phase. Complete phase milestone before moving on.
