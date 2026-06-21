# ReadWeave — Project Instructions for Codex

This file tells Codex how this project works. Read it before touching any code.

---

## What This Project Is

A local-first reading-ingestion agent. The user submits a WeChat 公众号 article URL via
`POST /ingest`; the system fetches the article, generates a structured Markdown note,
saves it to a local Obsidian vault, and weaves the article into a vector + knowledge graph
so related unread articles are surfaced automatically.

Detailed design: see `docs/ARCHITECTURE.md`. Product requirements: `docs/PRODUCT_SPEC.md`.
Tech decisions: `docs/DECISIONS.md`.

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

- **Python 3.11+** — use `match` statements, `type X = ...` aliases, `tomllib`.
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
- `vault/wiki/{slug}.md` — generated note; overwrite is allowed on re-ingest.
- `vault/wiki/index.md` — **regenerated** (not appended) after every ingest.
- `vault/wiki/log.md` — **append-only**. Never truncate.
- `[[wikilinks]]` in notes must point to a file that actually exists in `vault/wiki/`.
  `VaultWriter` must verify this before writing.

---

## Pydantic Schemas (all in `models.py`)

- `Article` — domain model; stored in SQLite.
- `FetchResult` — output of any `Fetcher`.
- `NoteData` — LLM output for summarisation; validated before use.
- `EntityGraph` — LLM output for entity extraction; validated before use.
- `RelatedArticle` — returned in API responses.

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
DASHSCOPE_LLM_MODEL     # default: qwen-max
DASHSCOPE_TURBO_MODEL   # default: qwen-turbo (for entity extraction)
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
