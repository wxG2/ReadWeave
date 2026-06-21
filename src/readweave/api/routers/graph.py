"""GET /graph/article/{id} — article placement in the knowledge graph."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException

from readweave.api.deps import get_graph, get_repository
from readweave.models import RelatedArticle

logger = logging.getLogger(__name__)

router = APIRouter(tags=["graph"])


@router.get("/graph/article/{article_id}")
def get_article_placement(article_id: str) -> dict[str, Any]:
    """Return the graph placement for an article."""
    graph = get_graph()
    repo = get_repository()

    node = graph.get_node(article_id)
    if node is None:
        raise HTTPException(status_code=404, detail="Article not found in graph")

    cluster_ids = graph.find_clusters_for_article(article_id)
    clusters = []
    for cid in cluster_ids:
        cnode = graph.get_node(cid)
        if cnode:
            clusters.append(
                {
                    "id": cid,
                    "name": cnode.get("label", cid),
                }
            )

    neighbors = graph.neighbors(article_id, max_hops=1)
    concepts = [n for n in neighbors if n.get("kind") == "concept"]
    entities = [n for n in neighbors if n.get("kind") in ("entity", "technology", "person", "org")]
    related_articles = [n for n in neighbors if n.get("kind") == "article"]

    related = []
    for r in related_articles:
        art = repo.get(r["id"])
        if art:
            related.append(
                RelatedArticle(
                    id=art.id,
                    title=art.title,
                    status=art.status,
                    score=0.0,
                    connection_reason="graph neighbor",
                ).model_dump()
            )

    return {
        "article_id": article_id,
        "title": node.get("label", ""),
        "clusters": clusters,
        "concepts": [{"id": c["id"], "name": c.get("label", "")} for c in concepts],
        "entities": [{"id": e["id"], "name": e.get("label", "")} for e in entities],
        "related_articles": related,
    }


@router.get("/related/{article_id}")
def get_related(article_id: str) -> list[dict[str, Any]]:
    """Compatibility endpoint: flat list of related articles."""
    graph = get_graph()
    repo = get_repository()

    if graph.get_node(article_id) is None:
        raise HTTPException(status_code=404, detail="Article not found")

    neighbors = graph.neighbors(article_id, max_hops=2)
    related = []
    for n in neighbors:
        if n.get("kind") == "article":
            art = repo.get(n["id"])
            if art:
                related.append(
                    RelatedArticle(
                        id=art.id,
                        title=art.title,
                        status=art.status,
                        score=0.0,
                        connection_reason="graph neighbor",
                    ).model_dump()
                )
    return related
