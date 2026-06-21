# ReadWeave

A local-first reading-ingestion agent for WeChat articles. Submit a URL, get a structured Markdown note in your Obsidian vault, and automatically weave it into a knowledge graph that surfaces connections between articles.

## Features

- **Zero-effort capture** — submit a WeChat article URL; get a structured note within seconds
- **Structured recall** — every article gets a title, summary, key points, topics, and source metadata
- **Knowledge graph placement** — new articles are placed into knowledge clusters by topics, concepts, entities, and semantic similarity
- **Read-status overlay** — track unread/reading/read/archived status across your knowledge map
- **Local-first** — all data stays on your machine (SQLite + Chroma + NetworkX)

## Architecture

```
URL → Fetch (trafilatura/Playwright) → Summarize (Qwen LLM) → Embed → Graph Placement → Vault Write
```

Key components:
- `ingest/` — URL fetching and article extraction
- `weave/` — embedding, clustering, and knowledge graph construction
- `notes/` — Markdown note generation and vault management
- `store/` — SQLite metadata persistence
- `api/` — FastAPI endpoints

## Quick Start

```bash
# Install dependencies
uv sync

# Set required environment variables
export DASHSCOPE_API_KEY=your_key_here

# Run the server
uv run uvicorn readweave.api.app:app --reload

# Ingest an article
curl -X POST http://localhost:8000/ingest -H "Content-Type: application/json" \
  -d '{"url": "https://mp.weixin.qq.com/s/..."}'
```

## Requirements

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) package manager

## Development

```bash
# Run tests
uv run pytest

# Lint and format
uv run ruff check . && uv run ruff format .

# Type check
uv run mypy src/
```

## Tech Stack

- **Web framework**: FastAPI
- **LLM**: Qwen (via DashScope/OpenAI-compatible API)
- **Embedding**: BGE-small-zh-v1.5
- **Vector store**: ChromaDB
- **Knowledge graph**: NetworkX
- **Article extraction**: trafilatura + Playwright fallback
- **Database**: SQLite
- **Note format**: Obsidian-compatible Markdown with wikilinks

## License

Private project.
