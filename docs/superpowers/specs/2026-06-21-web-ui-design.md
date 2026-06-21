# ReadWeave Web UI — Design Spec

## Overview

A lightweight local Web UI for ReadWeave, built with FastAPI Jinja2 templates + htmx + Pico CSS. Provides a browser-based interface for article ingestion, browsing, and knowledge cluster exploration.

## Decisions

- **Framework**: FastAPI Jinja2Templates (server-side rendering)
- **Interactivity**: htmx (CDN) for partial page updates, form submission, polling
- **Styling**: Pico CSS (CDN) — semantic HTML, no custom CSS files needed
- **Routing prefix**: `/ui/` — coexists with existing JSON API at root
- **Data access**: Direct service-layer calls (same process), not HTTP loopback
- **No "reading" status in UI**: Bottom layer retains `reading` for compatibility, but UI only shows unread/read/archived

## File Structure

```
src/readweave/web/
  __init__.py
  router.py              ← All UI view functions, mounted at /ui/
  templates/
    base.html            ← Shared layout (Pico CSS + htmx CDN + nav)
    home.html            ← Home: submit URL + recent articles + clusters
    articles.html        ← Article list with status filter tabs
    article_detail.html  ← Single article: content + graph + actions
    clusters.html        ← Cluster list with counts
    cluster_detail.html  ← Cluster detail: overlay + articles + concepts
    partials/
      ingest_status.html ← htmx polling fragment for ingest progress
      article_row.html   ← Reusable article row fragment
```

## Pages

### Home (`/ui/`)

| Section | Content |
|---------|---------|
| Submit | URL input + submit button |
| Ingest feedback | htmx polling partial (processing → result card) |
| Recent articles | Last 10 articles (title, status emoji, time) |
| Clusters | Cluster name + unread count |

### Articles (`/ui/articles`)

- **Filter tabs**: All / Unread / Read / Archived (htmx swap, no full reload)
- **Article rows**: Title, source/account, captured_at, status emoji, cluster links
- **Click** → article detail

### Article Detail (`/ui/articles/{id}`)

- **Content sections**: Summary, Key Points, Concepts, Why It Matters, Questions to Explore
- **Graph placement**: Assigned clusters (links), related concepts/entities, related articles
- **Status actions**: "Mark Read" / "Archive" buttons (htmx PATCH, partial refresh)

### Clusters (`/ui/clusters`)

- **Table/list**: Cluster name, total articles, unread count, read count
- **Click** → cluster detail

### Cluster Detail (`/ui/clusters/{id}`)

- **Summary** + **Core Concepts** (links to concept pages or inline)
- **Articles grouped by status**:
  - Unread (🟡) — links to article detail
  - Read (✅) — links to article detail
- **Generated Notes** list

## Ingest Async Polling Flow

1. User submits URL → `POST /ui/ingest`
2. View creates article in `inbox` status, spawns `threading.Thread` to run pipeline
3. Returns partial HTML with `hx-get="/ui/ingest-status/{article_id}" hx-trigger="every 2s"`
4. Polling endpoint checks article status:
   - Still processing → return spinner partial (polling continues)
   - `indexed` → return success card with article link (polling stops)
   - `failed` → return error message (polling stops)

## Template Inheritance

```
base.html
├─ <head>: Pico CSS CDN, htmx CDN, viewport meta, charset UTF-8
├─ <nav>: ReadWeave brand / Home / Articles / Clusters
├─ <main>: {% block content %}{% endblock %}
└─ <footer>: "ReadWeave v0.1.0"
```

## Data Flow

- Web router functions import and call `deps.get_repository()`, `deps.get_graph()`, `deps.get_overlay()`, `deps.get_pipeline()` directly
- No HTTP self-calls — same process, shared singletons
- htmx requests to `/ui/` endpoints return HTML fragments (partials) or full pages

## Dependencies

- `jinja2` — add to pyproject.toml (FastAPI needs it for Jinja2Templates)
- htmx 2.x via CDN (`https://unpkg.com/htmx.org@2`)
- Pico CSS via CDN (`https://cdn.jsdelivr.net/npm/@picocss/pico@2/css/pico.min.css`)

## Integration with app.py

```python
from readweave.web.router import router as web_router
app.include_router(web_router, prefix="/ui")
```

## Testing Strategy

- Test view functions return 200 with expected content fragments
- Use FastAPI TestClient with fake deps (same as API tests)
- No browser/Selenium tests needed for MVP
- Verify htmx attributes are present in rendered HTML

## Out of Scope

- User authentication
- Multi-user
- Complex graph visualization (D3, force-directed, etc.)
- React/Next.js or any JS build step
- WebSocket (htmx polling is sufficient)
- Mobile-optimized responsive layout (Pico gives basic responsiveness for free)
