# ReadWeave — Product Specification

## Problem

The user regularly reads WeChat 公众号 articles, saving interesting links by forwarding them
to WeChat's "文件传输助手" or bookmarking them — then forgets to return to them. Unread
articles accumulate with no summary, no connection to each other, and no way to quickly
assess whether a new article relates to something already queued. The information dies in
the inbox.

## Target User

A single user (private tool): a technically-capable individual who reads Chinese-language
WeChat articles on topics that cluster thematically (technology, AI, science, etc.), values
a fully local and auditable system, and wants their reading intake to compound over time
rather than evaporate.

## Goals

1. **Zero-effort capture** — submit a URL; get a structured note in Obsidian within seconds.
2. **Structured recall** — every saved article has a title, summary, tags, key points, and
   source metadata — no more blank-title bookmarks.
3. **Knowledge graph placement** — when a new article arrives, automatically place it into
   one or more existing knowledge clusters based on topics, concepts, entities, arguments,
   and semantic similarity. The user sees *where* the article fits in their growing
   knowledge map, not just a flat list of similar items.
4. **Read-status overlay** — every node in the knowledge graph carries a read status
   (unread / read / archived). Within any cluster, the user can immediately distinguish
   unread articles, read articles, generated notes, and concept nodes — enabling informed
   reading prioritisation without a separate triage step.
5. **Local-first and auditable** — all data lives on disk as plain Markdown + SQLite +
   JSON; no cloud lock-in; grep works; nothing is hidden.
6. **Incrementally improving** — the knowledge graph grows richer with each article;
   clusters emerge, merge, and refine over time. The system is more useful at 500 articles
   than at 5.

## User Stories (MVP)

| ID | Story |
|----|-------|
| US-01 | As a user, I can POST a WeChat article URL and receive a structured Markdown note saved to my Obsidian vault. |
| US-02 | As a user, the note includes: title, author, publish date, source URL, 3-sentence summary, key points (bullet list), tags/topics, and extracted named entities. |
| US-03 | As a user, each new article is automatically placed into one or more knowledge clusters in the graph, based on topics, concepts, entities, and semantic similarity. |
| US-04 | As a user, the generated note contains `[[wikilinks]]` to the cluster(s) the article was placed in, plus links to the top related articles within those clusters — with a one-sentence connection reason for each. |
| US-05 | As a user, I can query `GET /clusters` to list all knowledge clusters with their article counts and read-status breakdown (unread / read / archived). |
| US-06 | As a user, I can query `GET /clusters/{id}` to see a cluster-level knowledge map: all member articles, concept nodes, edges, and a read-status overlay distinguishing unread, read, and concept entries. |
| US-07 | As a user, I can query `GET /articles/{id}/placement` to see which clusters an article belongs to and its nearest neighbours within each cluster. |
| US-08 | As a user, the vault's `wiki/index.md` is auto-updated with each new article (title + date + tags + cluster links). |
| US-09 | As a user, the vault's `wiki/log.md` records every ingest event with timestamp, URL, note path, and assigned cluster(s). |
| US-10 | As a user, I can call `GET /articles` to list all ingested articles (with metadata, read status, and cluster membership). |

> **Note on top-N related articles.** A flat ranked list of related articles is *not* a
> core goal. It appears only as an auxiliary section on a cluster page (and as the optional
> compatibility endpoint `GET /related/{id}`). The product surface is the cluster and its
> read-status overlay — see `docs/DECISIONS.md` ADR-013.

## Success Criteria (MVP)

- A fresh WeChat article URL → full Markdown note in vault in < 30 s end-to-end.
- Note passes Pydantic schema validation (no missing required fields).
- Every article is placed into ≥ 1 knowledge cluster after ingest. A new cluster is
  created only when no existing cluster exceeds the similarity threshold.
- `[[wikilinks]]` in notes are valid (point to existing note files or cluster pages).
- `GET /clusters/{id}` returns a cluster-level knowledge map with a correct read-status
  overlay (every node's status matches SQLite).
- `index.md` and `log.md` are updated after every ingest.
- All data survives a process restart (persisted in SQLite + Chroma + graph.json + vault).
- 100% of unit tests pass with fake adapters (no network required).

## Non-Goals (MVP)

- No batch import / RSS / scheduled crawl.
- No web UI — API + Obsidian vault is the interface.
- No multi-user or auth.
- No Neo4j (NetworkX + JSON only).
- No Qdrant (Chroma only).
- No LangGraph orchestration.
- No WeChat login / cookie management — user provides a public-accessible URL.
  (If the URL redirects to a login wall, the fetch step returns a graceful error.)
- No image or attachment handling in v1.

## Extension Directions (post-MVP)

- **v2 Graph** — swap NetworkX → Neo4j; expose Cypher queries; cluster-level visualisation
  with interactive read-status overlay.
- **v2 Vector** — swap Chroma → Qdrant for higher-volume or filtered search.
- **Batch import** — accept a list of URLs or a WeChat export file.
- **Scheduled re-crawl** — detect if a saved URL expires and re-fetch.
- **Web UI** — minimal read/unread triage interface.
- **Wiki Lint** — scheduled health-check: broken `[[links]]`, orphaned notes, stale claims.
- **Multi-source** — support non-WeChat URLs (any article).
- **Local LLM** — swap Qwen API → Ollama for fully offline operation.

## Constraints

- Python 3.11+ · `uv` for dependency management.
- All external services accessed through abstract interfaces; concrete adapters swappable.
- All LLM JSON output validated through Pydantic before use.
- `ruff` for linting and formatting; `mypy` for type checking.
- No source code in this document phase; implementation begins only after all docs approved.
