# Karpathy LLM-Wiki Pattern — Research Notes

> These are distilled notes from research conducted on 2026-06-17.
> They inform ReadWeave's vault design and the Karpathy-inspired patterns adopted in this project.

---

## Sources

- [Step-by-Step Guide: Build Your Own AI Second Brain with Obsidian and Karpathy's LLM Wiki Pattern](https://www.thetoolnerd.com/p/step-by-step-guide-build-your-own-second-brain-obsidian-kaparthy) — most detailed breakdown
- [How I Took Karpathy's LLM Wiki and Built an AI-Powered Second Brain in Obsidian](https://aimaker.substack.com/p/llm-wiki-obsidian-knowledge-base-andrej-karphaty) — implementation notes
- [Andrej Karpathy Uses Obsidian and Codex for His AI Research](https://codeculture.store/blogs/developer-culture/andrej-karpathy-obsidian-codex-setup) — philosophy and tool choice
- [Andrej Karpathy's LLM Wiki: Build a Personal Knowledge Base with Obsidian and Claude Code](https://www.mindstudio.ai/blog/andrej-karpathy-llm-wiki-obsidian-codeex-second-brain) — recent adaptation with Claude Code

---

## Core Idea

Instead of asking an LLM questions about your documents every time (and having it rediscover
the same insights from scratch), **let the LLM maintain a persistent wiki that improves
incrementally**. The human inputs source material; the LLM synthesises, links, and
maintains the knowledge layer; the human reads and asks questions of the *already-synthesised*
wiki rather than raw documents.

The model transitions from "question answerer" to "knowledge maintainer."

---

## The Four-Step Workflow

### 1. Collect
Raw source material (articles, PDFs, transcripts, notes) lands in a `raw/` folder.
It is **never modified**. This is the audit trail and source of truth.

### 2. Compile
An LLM agent reads new raw sources and:
- Creates new wiki pages as Markdown files in `wiki/`
- Updates existing pages with new information or connections
- Adds cross-references (`[[wikilinks]]`) between related pages
- Refreshes `index.md` (content map of all pages)
- Appends to `log.md` (chronological change record)

The model does not rewrite raw sources — it only modifies the `wiki/` layer.

### 3. View
The user browses the wiki through Obsidian's graph view and index. They see clusters,
hubs, and isolated pages rather than a pile of unread bookmarks. The backlinks and graph
view reveal emergent connections the user never explicitly made.

### 4. Ask
When the user has a question, they ask it against the wiki (which already contains
synthesised, interconnected knowledge) rather than against raw files. Answers are faster
and better grounded.

---

## Vault Structure (canonical Karpathy layout)

```
vault/
├── raw/
│   ├── articles/          ← web articles, one file each (immutable)
│   └── transcripts/       ← other raw inputs (immutable)
├── wiki/
│   ├── index.md           ← content map: what pages exist + their purpose
│   ├── log.md             ← timeline of all ingest/update events
│   └── <topic>.md         ← synthesised, interconnected wiki pages
└── CLAUDE.md              ← operating rules for the LLM agent
```

---

## Key Files and Their Roles

### `index.md`
A structured content map. Tells the LLM (and the human) what pages exist and what they
cover. At moderate scale (<500 pages) this works as a simple lookup without vector search.
It prevents duplicate page creation and helps the agent decide which existing pages to
update vs. creating a new one.

Example entry:
```markdown
- [[llm-scaling-laws]] — foundational paper notes; covers Chinchilla, compute-optimal training
```

### `log.md`
An append-only chronological record. Every ingest adds:
```
2026-06-17T14:32:00 | INGEST | https://mp.weixin.qq.com/s/... | → wiki/llm-agents.md (updated)
```
This gives both the human and the LLM a clear history of what changed and when. It also
helps the lint step detect stale pages.

### `CLAUDE.md` (in the vault)
Operating rules for the LLM:
- What schemas pages follow
- What `[[link]]` conventions to use
- What never to write (personal data, speculative claims without attribution)
- How to handle contradictions (flag vs. overwrite)

---

## Three Core Operations

### Ingest
New source arrives → LLM reads it → creates/updates wiki pages → updates index + log.

### Query
Human asks a synthesised question → LLM reads relevant wiki pages (already cross-linked)
→ answers with citations to wiki pages, not raw files.

### Lint
Scheduled health-check:
- Broken `[[wikilinks]]` (target page doesn't exist)
- Orphaned pages (no incoming links)
- Contradictions (two pages disagree on a fact)
- Stale claims (page references a "current" fact that may be outdated)
- Missing connections (two pages discuss the same entity but aren't linked)

---

## Karpathy's Design Principles

1. **Local-first**: vault = ordinary files on disk; grep works; no cloud service required.
2. **Plain text / Markdown**: human-readable, versionable with git, no vendor lock-in.
3. **Auditable**: raw sources are immutable; the wiki layer clearly shows what the AI made.
4. **Grep-able**: Karpathy explicitly values this — all knowledge must be searchable with
   standard Unix tools, not just through a proprietary interface.
5. **Start small**: begin with 10 sources; expand schema when needed; don't import your
   entire digital life on day one.
6. **Avoid over-engineering**: a simple `index.md` file works surprisingly well at moderate
   scale — you don't need vector search to navigate 100 pages.
7. **Compound value**: the wiki becomes richer with every addition; maintenance (the boring
   task humans avoid) becomes the LLM's job.

---

## How ReadWeave Adapts This Pattern

ReadWeave is a *programmatic* version of the Karpathy pattern — rather than having the
user manually run Claude Code to compile the wiki, ReadWeave is a FastAPI service that
ingests articles on demand via HTTP.

| Karpathy pattern | ReadWeave adaptation |
|------------------|----------------------|
| Manual run of LLM agent | `POST /ingest` triggers `IngestPipeline.run()` |
| LLM decides which pages to update | Structured summarisation → one note per article |
| `[[wikilinks]]` added by LLM | `ClusterAssigner` places the article into clusters; renderers insert cluster/article links |
| `index.md` maintained by LLM | `VaultWriter.update_index()` regenerates after each ingest |
| `log.md` maintained by LLM | `VaultWriter.append_log()` writes structured log entry (incl. cluster ids) |
| `raw/articles/` — immutable | `vault/raw/articles/{id}.html` — never modified after write |
| Wiki pages = topic-centric | **Hybrid**: `wiki/articles/` (per-source) + `wiki/clusters/` + `wiki/concepts/` |
| LLM does cross-page synthesis | `ClusterPageRenderer` writes lightweight cluster synthesis + read-status overlay |
| `index.md` as navigation at small scale | `index.md` + cluster pages + Chroma vector index (complementary) |
| Lint = manual LLM task | Future: scheduled `GET /vault/lint` endpoint |

### Key divergence: hybrid structure (article notes + cluster/concept pages)
Karpathy's wiki collapses multiple sources into topic pages (e.g., one page for "LLM
scaling laws" synthesising five papers), which loses one-to-one source traceability. A
pure article-per-note vault preserves traceability but offers no topic-level view.

ReadWeave uses a **hybrid structure** (see DECISIONS ADR-014):

- **Article notes** (`wiki/articles/{slug}.md`) preserve source traceability — one note per
  source article, linked to its raw file and to the clusters it belongs to.
- **Cluster pages** (`wiki/clusters/{slug}.md`) provide topic-level synthesis and a
  reading-state overview — the read-status overlay distinguishing unread / read / generated
  notes / concept nodes within the cluster.
- **Concept pages** (`wiki/concepts/{slug}.md`) collect significant recurring entities.

This keeps the "which page does this update?" ambiguity manageable: a new article always
gets its own note (unambiguous), and cluster pages are *regenerated* from current
membership rather than hand-edited. **Cluster pages are part of the MVP** — they are
deliberately *lightweight* (a synthesis paragraph, member list, and overlay), with deeper
multi-source synthesis deferred to later phases.

---

## Tooling Notes

- **Obsidian Web Clipper** (browser extension): Karpathy uses this to save articles as
  Markdown to `raw/`. ReadWeave replaces this with `TrafilaturaFetcher` / `PlaywrightFetcher`.
- **Obsidian Graph View**: free, reads the `[[wikilinks]]` in generated notes automatically.
  No plugin needed.
- **Dataview plugin** (Obsidian): generates dynamic tables from front-matter metadata.
  Useful in a future phase to query the read-status overlay from front-matter (tags, dates,
  `status`, `cluster_ids`).
- **Obsidian Sync / iCloud**: Karpathy uses local + Obsidian Sync. ReadWeave keeps vault
  at a configurable path; user can point it at any iCloud/Dropbox-synced folder.
