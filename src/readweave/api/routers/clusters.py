"""GET /clusters — list knowledge clusters and cluster detail."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException

from readweave.api.deps import get_graph, get_overlay, get_repository

logger = logging.getLogger(__name__)

router = APIRouter(tags=["clusters"])


@router.get("/clusters")
def list_clusters() -> list[dict[str, Any]]:
    """List all knowledge clusters with read-status breakdown."""
    graph = get_graph()
    overlay_svc = get_overlay()
    cluster_nodes = graph.nodes_of_kind("cluster")

    result = []
    for node in cluster_nodes:
        cid = node["id"]
        article_ids = graph.find_articles_in_cluster(cid)
        overlay = overlay_svc.compute(cid)
        result.append(
            {
                "id": cid,
                "name": node.get("label", cid),
                "summary": node.get("summary", ""),
                "unread_count": len(overlay.unread_article_ids),
                "reading_count": len(overlay.reading_article_ids),
                "read_count": len(overlay.read_article_ids),
                "article_count": len(article_ids),
            }
        )
    return result


@router.get("/clusters/{cluster_id}")
def get_cluster(cluster_id: str) -> dict[str, Any]:
    """Get a cluster-level knowledge map with read-status overlay."""
    graph = get_graph()
    node = graph.get_node(cluster_id)
    if node is None or node.get("kind") != "cluster":
        raise HTTPException(status_code=404, detail="Cluster not found")

    article_ids = graph.find_articles_in_cluster(cluster_id)
    overlay = get_overlay().compute(cluster_id)

    repo = get_repository()
    article_titles = {}
    for aid in article_ids:
        art = repo.get(aid)
        if art:
            article_titles[aid] = art.title

    return {
        "id": cluster_id,
        "name": node.get("label", cluster_id),
        "summary": node.get("summary", ""),
        "topics": node.get("topics", []),
        "concepts": node.get("concepts", []),
        "article_count": len(article_ids),
        "overlay": overlay.model_dump(),
        "article_titles": article_titles,
    }
