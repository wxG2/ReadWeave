# ReadWeave — Roadmap

## Phases

### Phase 0 — Scaffold (current)
**Goal**: A working skeleton with no business logic.

- [x] Design documents (`docs/`)
- [x] `CLAUDE.md` (project operating instructions)
- [ ] `pyproject.toml` with all dependencies declared (`uv`)
- [ ] Directory structure created (`src/readweave/`, `tests/`, `vault/`, `data/`)
- [ ] `config.py` with all env vars and paths
- [ ] `models.py` with all Pydantic schemas
- [ ] Interface stubs in `interfaces/`
- [ ] Minimal FastAPI `app.py` that returns 200 on `GET /health`
- [ ] `pytest` wired up with a passing dummy test

**Milestone**: `uv run python -m readweave.api` starts; `uv run pytest` passes.

---

### Phase 1 — MVP (ingest → knowledge graph placement)
**Goal**: POST a WeChat URL → article note in vault + article placed into knowledge cluster(s).

Ordered tasks:

1. **URL canonicalisation + id** — `canonicalize(url)` (strip `utm_*`, `sn`, `chksm`, …) and
   `article_id = sha256(canonical_url)`. Used for deduplication from day one.
2. **ArticleRepository** — SQLite CRUD (insert / list / get / update_status); enforces
   uniqueness on `article_id`; stores `status`, `cluster_ids`, `failed_step`, `last_error`,
   `updated_at`. Re-submitting a known URL returns the existing article (no duplicate).
3. **TrafilaturaFetcher** — httpx GET + trafilatura extraction; save raw to `vault/raw/`
   (write-once).
4. **PlaywrightFetcher** — headless Chromium fallback; same `Fetcher` interface.
5. **ArticleExtractor** — parse title / author / publish_date from `FetchResult`.
6. **Summarizer** — Qwen prompt → `NoteData` (includes `topics`); Pydantic-validated.
7. **StEmbedder** — load `bge-small-zh-v1.5` locally; `embed()` implementation.
8. **ChromaIndex** — persistent Chroma client; `upsert` + `query`.
9. **EntityExtractor** — Qwen prompt → `EntityGraph` (Pydantic-validated).
10. **NetworkxGraph** — in-memory NetworkX + `graph.json`; nodes carry a `kind`
    (`article` / `entity` / `cluster` / `concept`); `nodes_of_kind()` helper.
11. **ClusterAssigner** — assign article to existing cluster(s) above a similarity threshold
    (centroid + topic/entity overlap); create a new cluster only when none match. Returns
    `ClusterAssignment`.
12. **GraphBuilder** — upsert article/entity/cluster nodes + edges from `EntityGraph` +
    `ClusterAssignment`; update cluster centroids and membership.
13. **ReadOverlay** — compute `ReadStatusOverlay` for a cluster (unread/reading/read/
    archived + concept/note nodes) from SQLite status.
14. **NoteRenderer** — article note Markdown → `vault/wiki/articles/{slug}.md`, linking to
    its cluster page(s).
15. **ClusterPageRenderer** — cluster page Markdown → `vault/wiki/clusters/{slug}.md`:
    synthesis + read-status overlay + an auxiliary "related articles" section.
16. **VaultWriter** — write article note + affected cluster pages; regenerate `index.md`;
    append `log.md` (url, note path, assigned cluster ids). Failure-safe (never deletes
    existing notes/pages/graph nodes on error).
17. **IngestPipeline** — wire steps 1–16; record `failed_step` + `last_error` on failure;
    each step resumable on retry.
18. **POST /ingest** router → returns `GraphPlacementResult`.
19. **GET /articles** router (metadata + status + cluster ids).
20. **GET /clusters** router (clusters + read-status breakdown).
21. **GET /clusters/{id}** router (cluster-level knowledge map + overlay).
22. **GET /graph/article/{id}** router (placement + in-cluster neighbours).
    *(`GET /related/{id}` is an optional compatibility endpoint — a flat neighbour list,
    not a core deliverable.)*
23. End-to-end test: fixture HTML + fake LLM + fake embedder → asserts article note written,
    article placed into ≥ 1 cluster, cluster page distinguishes unread/read/generated notes.

**Milestone**: submit a real WeChat article URL → an article note is generated **and the
article is placed into one or more knowledge clusters**; the cluster page distinguishes
`unread` / `read` / generated notes via the read-status overlay; `index.md` and `log.md`
updated; re-submitting the same URL does not create a duplicate.

---

### Phase 2 — Polish & Hardening
**Goal**: Reliable, tested, observable. (Basic dedup + `failed_step`/`last_error` already
land in Phase 1; this phase hardens around them.)

- Retry on `failed` articles: `POST /articles/{id}/retry` resumes from `failed_step`
- LLM timeout / transient-error retry (2×) inside `QwenClient`
- `GET /articles?status=unread` and `?cluster={id}` filters
- `PATCH /articles/{id}/status` (mark reading / read / archived — drives the overlay)
- Cluster refinement: merge near-duplicate clusters; split oversized clusters; relabel
- CLI convenience wrapper (`uv run readweave ingest <url>`)
- Better logging (structlog or stdlib `logging` with JSON output)
- `ruff` + `mypy` in CI (GitHub Actions or pre-commit)
- Unit-test coverage ≥ 80% on `ingest/`, `weave/`, `notes/`, `store/`
- Wiki Lint command: broken `[[wikilinks]]`, orphaned notes, clusters with no members

**Milestone**: 50-article vault, multiple coherent clusters, no broken links, all tests green.

---

### Phase 3 — Graph Upgrade (v2)
**Goal**: Richer, queryable knowledge graph.

- Swap `NetworkxGraph` adapter → `Neo4jGraph` adapter (same `GraphStore` interface);
  extract a dedicated `ClusterStore` if cluster queries outgrow node-attribute access
- Algorithmic community detection (e.g. Louvain) to complement LLM/centroid clustering
- Cypher query endpoint: `POST /graph/query { "cypher": "..." }`
- Cluster-level visualisation export (D3-compatible JSON) with interactive read-status overlay
- Entity disambiguation: merge "ChatGPT" + "GPT-4" → same node

---

### Phase 4 — Vector Upgrade (v2)
**Goal**: Production-grade retrieval.

- Swap `ChromaIndex` → `QdrantIndex` adapter (same `VectorIndex` interface)
- Filtered search: `query(vector, filter={"status": "unread"})`
- Hybrid search: combine BM25 keyword + dense vector scores

---

### Phase 5 — Scale & Sources
**Goal**: More input, more utility.

- Batch import: `POST /ingest/batch { "urls": [...] }` with progress tracking
- Scheduled re-crawl: detect expired WeChat links; re-fetch or flag
- Multi-source: any public article URL (not just WeChat)
- RSS feed ingestion

---

### Phase 6 — UI & Offline LLM (optional / future)
**Goal**: Fully local and user-friendly.

- Minimal web UI for read/unread triage (htmx or plain HTML)
- Swap Qwen → Ollama adapter for fully offline operation
- Obsidian plugin (long-term: direct vault integration without file I/O)

---

## Principles That Apply at Every Phase

- No phase introduces a new external service unless the previous adapter interface is in place and tested.
- Every non-trivial decision gets an ADR entry in `docs/DECISIONS.md` before implementation.
- Phases 3–6 only start when the current phase has passed its milestone.
- YAGNI: if a feature isn't needed for the current milestone, it doesn't get built.
