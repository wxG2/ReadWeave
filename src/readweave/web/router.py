"""Web UI routes — mounted at /ui/."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from readweave.api.deps import get_graph, get_overlay, get_pipeline, get_repository
from readweave.config import settings
from readweave.ingest.url_utils import canonicalize_url, make_article_id
from readweave.models import PIPELINE_STATUSES, Article, KnowledgeCluster
from readweave.notes.vault_writer import VaultWriter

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
    from readweave.models import ArticleStatus

    filter_status: ArticleStatus | None = (
        status if status in ("indexed", "read", "archived") else None  # type: ignore[assignment]
    )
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


# ---------------------------------------------------------------------------
# Article detail and status actions
# ---------------------------------------------------------------------------


def _regenerate_cluster_pages(article_id: str) -> None:
    """Re-render cluster pages containing this article."""
    graph = get_graph()
    overlay_svc = get_overlay()
    repo = get_repository()
    writer = VaultWriter(settings.wiki_path)

    cluster_ids = graph.find_clusters_for_article(article_id)
    for cid in cluster_ids:
        node = graph.get_node(cid)
        if node is None:
            continue
        article_ids = graph.find_articles_in_cluster(cid)
        cluster = KnowledgeCluster(
            id=cid,
            name=node.get("label", cid),
            summary=node.get("summary", ""),
            topics=node.get("topics", []),
            concepts=node.get("concepts", []),
            article_ids=article_ids,
        )
        overlay = overlay_svc.compute(cid)
        article_titles: dict[str, str] = {}
        for aid in article_ids:
            art = repo.get(aid)
            if art:
                article_titles[aid] = art.title
        writer.write_cluster_page(cluster, overlay, article_titles)


def _parse_note_sections(note_path: str | None) -> dict[str, str | list[str]]:
    """Parse a vault article note into display sections."""
    empty: dict[str, str | list[str]] = {
        "summary": "",
        "key_points": [],
        "concepts": [],
        "why_it_matters": "",
        "questions": [],
    }
    if not note_path:
        return empty

    file_path = Path(note_path)
    if not file_path.exists():
        return empty

    content = file_path.read_text(encoding="utf-8")

    # Strip YAML frontmatter
    if content.startswith("---"):
        end = content.find("---", 3)
        if end != -1:
            content = content[end + 3:].strip()

    sections: dict[str, str | list[str]] = dict(empty)
    current_section = ""
    current_lines: list[str] = []

    for line in content.split("\n"):
        if line.startswith("## "):
            if current_section and current_lines:
                sections = _assign_section(sections, current_section, current_lines)
            current_section = line[3:].strip()
            current_lines = []
        else:
            current_lines.append(line)

    if current_section and current_lines:
        sections = _assign_section(sections, current_section, current_lines)

    return sections


def _assign_section(
    sections: dict[str, str | list[str]], heading: str, lines: list[str]
) -> dict[str, str | list[str]]:
    """Map a markdown heading to a note section."""
    text = "\n".join(lines).strip()
    bullet_items = [l.lstrip("- ").strip() for l in lines if l.strip().startswith("- ")]

    match heading:
        case "Summary":
            sections["summary"] = text
        case "Key Points":
            sections["key_points"] = bullet_items
        case "Concepts":
            sections["concepts"] = bullet_items
        case "Why It Matters":
            sections["why_it_matters"] = text
        case "Questions to Explore":
            sections["questions"] = bullet_items

    return sections


@router.get("/articles/{article_id}", response_class=HTMLResponse)
def article_detail(request: Request, article_id: str) -> HTMLResponse:
    """Article detail page."""
    repo = get_repository()
    article = repo.get(article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")

    graph = get_graph()
    cluster_ids = graph.find_clusters_for_article(article_id)
    clusters: list[dict[str, str]] = []
    for cid in cluster_ids:
        cnode = graph.get_node(cid)
        if cnode:
            clusters.append({"id": cid, "name": cnode.get("label", cid)})

    neighbors = graph.neighbors(article_id, max_hops=1)
    concepts = [n for n in neighbors if n.get("kind") == "concept"]
    entities = [n for n in neighbors if n.get("kind") in ("entity", "technology", "person", "org")]
    related = [n for n in neighbors if n.get("kind") == "article"]

    note_sections = _parse_note_sections(article.note_path)

    return templates.TemplateResponse(
        request=request,
        name="article_detail.html",
        context={
            "article": article,
            "clusters": clusters,
            "concepts": concepts,
            "entities": entities,
            "related": related,
            "note": note_sections,
        },
    )


@router.post("/articles/{article_id}/mark-read", response_class=HTMLResponse)
def mark_read(request: Request, article_id: str) -> HTMLResponse:
    """Mark article as read via htmx."""
    repo = get_repository()
    repo.update_status(article_id, "read")
    _regenerate_cluster_pages(article_id)
    article = repo.get(article_id)
    return templates.TemplateResponse(
        request=request,
        name="partials/status_actions.html",
        context={"article": article},
    )


@router.post("/articles/{article_id}/archive", response_class=HTMLResponse)
def archive_article(request: Request, article_id: str) -> HTMLResponse:
    """Archive article via htmx."""
    repo = get_repository()
    repo.update_status(article_id, "archived")
    _regenerate_cluster_pages(article_id)
    article = repo.get(article_id)
    return templates.TemplateResponse(
        request=request,
        name="partials/status_actions.html",
        context={"article": article},
    )


# ---------------------------------------------------------------------------
# Clusters list and detail
# ---------------------------------------------------------------------------


@router.get("/clusters", response_class=HTMLResponse)
def clusters_list(request: Request) -> HTMLResponse:
    """Knowledge clusters list."""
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
                "read_count": len(overlay.read_article_ids),
            }
        )

    return templates.TemplateResponse(
        request=request,
        name="clusters.html",
        context={"clusters": clusters},
    )


@router.get("/clusters/{cluster_id}", response_class=HTMLResponse)
def cluster_detail(request: Request, cluster_id: str) -> HTMLResponse:
    """Cluster detail with read-status overlay."""
    graph = get_graph()
    node = graph.get_node(cluster_id)
    if node is None or node.get("kind") != "cluster":
        raise HTTPException(status_code=404, detail="Cluster not found")

    overlay_svc = get_overlay()
    repo = get_repository()

    article_ids = graph.find_articles_in_cluster(cluster_id)
    overlay = overlay_svc.compute(cluster_id)

    # Build article lookup
    def _get_articles(ids: list[str]) -> list[Article]:
        results = []
        for aid in ids:
            art = repo.get(aid)
            if art:
                results.append(art)
        return results

    unread_articles = _get_articles(overlay.unread_article_ids)
    read_articles = _get_articles(overlay.read_article_ids)

    return templates.TemplateResponse(
        request=request,
        name="cluster_detail.html",
        context={
            "cluster": {
                "id": cluster_id,
                "name": node.get("label", cluster_id),
                "summary": node.get("summary", ""),
                "concepts": node.get("concepts", []),
                "topics": node.get("topics", []),
            },
            "unread_articles": unread_articles,
            "read_articles": read_articles,
            "article_count": len(article_ids),
        },
    )
