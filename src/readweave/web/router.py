"""Web UI routes — mounted at /ui/."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from readweave.api.deps import get_graph, get_overlay, get_pipeline, get_repository
from readweave.ingest.url_utils import canonicalize_url, make_article_id
from readweave.models import PIPELINE_STATUSES

logger = logging.getLogger(__name__)

router = APIRouter()

_TEMPLATES_DIR = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))


@router.get("/", response_class=HTMLResponse)
def home(request: Request) -> HTMLResponse:
    """Home page with recent articles and clusters."""
    repo = get_repository()

    articles = repo.list_articles()
    recent = sorted(
        [a for a in articles if a.status not in ("inbox", "failed")],
        key=lambda a: a.captured_at or a.updated_at or "",
        reverse=True,
    )[:10]

    graph = get_graph()
    overlay_svc = get_overlay()
    cluster_nodes = graph.nodes_of_kind("cluster")
    clusters = []
    for node in cluster_nodes:
        cid = node["id"]
        article_ids = graph.find_articles_in_cluster(cid)
        overlay = overlay_svc.compute(cid)
        clusters.append(
            {
                "id": cid,
                "name": node.get("label", cid),
                "article_count": len(article_ids),
                "unread_count": len(overlay.unread_article_ids),
            }
        )

    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={"articles": recent, "clusters": clusters},
    )


@router.post("/ingest", response_class=HTMLResponse)
def ingest_submit(request: Request, url: str = Form(...)) -> HTMLResponse:
    """Submit a URL for ingestion, return polling partial."""
    pipeline = get_pipeline()

    canonical = canonicalize_url(url)
    article_id = make_article_id(canonical)

    def _run() -> None:
        try:
            pipeline.run(url)
        except Exception:
            logger.exception("Background ingest failed for %s", url)

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()

    return templates.TemplateResponse(
        request=request,
        name="partials/ingest_status.html",
        context={"article_id": article_id, "status": "processing"},
    )


@router.get("/ingest-status/{article_id}", response_class=HTMLResponse)
def ingest_status(request: Request, article_id: str) -> HTMLResponse:
    """Poll endpoint for ingest progress."""
    repo = get_repository()
    article = repo.get(article_id)

    if article is None:
        return templates.TemplateResponse(
            request=request,
            name="partials/ingest_status.html",
            context={"article_id": article_id, "status": "processing"},
        )

    if article.status == "failed":
        return templates.TemplateResponse(
            request=request,
            name="partials/ingest_status.html",
            context={
                "article_id": article_id,
                "status": "failed",
                "error": article.last_error or "Unknown error",
            },
        )

    if article.status in PIPELINE_STATUSES and article.status != "indexed":
        return templates.TemplateResponse(
            request=request,
            name="partials/ingest_status.html",
            context={"article_id": article_id, "status": "processing"},
        )

    # indexed or user status — done
    return templates.TemplateResponse(
        request=request,
        name="partials/ingest_status.html",
        context={
            "article_id": article_id,
            "status": "done",
            "article": article,
        },
    )


@router.get("/articles", response_class=HTMLResponse)
def articles_list(request: Request, status: str | None = None) -> HTMLResponse:
    """Articles list with optional status filter."""
    repo = get_repository()
    filter_status = status if status in ("indexed", "read", "archived") else None
    articles = repo.list_articles(status=filter_status, cluster_id=None)
    # Sort by captured_at descending
    articles.sort(key=lambda a: a.captured_at or a.updated_at or "", reverse=True)
    return templates.TemplateResponse(
        request=request,
        name="articles.html",
        context={
            "articles": articles,
            "current_status": status or "all",
        },
    )
