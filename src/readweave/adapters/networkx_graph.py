"""NetworkxGraph — NetworkX + JSON persistence GraphStore adapter."""

from __future__ import annotations

import json
import logging
from pathlib import Path  # noqa: TC003 — needed at runtime in __init__
from typing import Any

import networkx as nx

from readweave.exceptions import GraphStoreError

logger = logging.getLogger(__name__)


class NetworkxGraph:
    """GraphStore adapter backed by NetworkX with JSON persistence."""

    def __init__(self, graph_path: Path) -> None:
        self._graph_path = graph_path
        self._graph = nx.DiGraph()
        graph_path.parent.mkdir(parents=True, exist_ok=True)
        if graph_path.exists():
            self.load()

    def add_node(
        self,
        node_id: str,
        kind: str,
        label: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> None:
        attrs: dict[str, Any] = {"kind": kind, "label": label}
        if metadata:
            attrs.update(metadata)
        self._graph.add_node(node_id, **attrs)

    def add_edge(
        self,
        source: str,
        target: str,
        relation: str,
        weight: float = 1.0,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        attrs: dict[str, Any] = {"relation": relation, "weight": weight}
        if metadata:
            attrs.update(metadata)
        self._graph.add_edge(source, target, **attrs)

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        if node_id not in self._graph:
            return None
        data = dict(self._graph.nodes[node_id])
        data["id"] = node_id
        return data

    def neighbors(self, node_id: str, max_hops: int = 1) -> list[dict[str, Any]]:
        if node_id not in self._graph:
            return []
        visited: set[str] = set()
        frontier = {node_id}
        for _ in range(max_hops):
            next_frontier: set[str] = set()
            for n in frontier:
                for succ in self._graph.successors(n):
                    if succ not in visited and succ != node_id:
                        next_frontier.add(succ)
                for pred in self._graph.predecessors(n):
                    if pred not in visited and pred != node_id:
                        next_frontier.add(pred)
            visited.update(next_frontier)
            frontier = next_frontier

        result = []
        for nid in visited:
            data = dict(self._graph.nodes[nid])
            data["id"] = nid
            result.append(data)
        return result

    def nodes_of_kind(self, kind: str) -> list[dict[str, Any]]:
        result = []
        for nid, data in self._graph.nodes(data=True):
            if data.get("kind") == kind:
                entry = dict(data)
                entry["id"] = nid
                result.append(entry)
        return result

    def find_clusters_for_article(self, article_id: str) -> list[str]:
        """Find cluster IDs an article belongs to."""
        cluster_ids = []
        for _, target, data in self._graph.out_edges(article_id, data=True):
            if data.get("relation") == "BELONGS_TO":
                cluster_ids.append(target)
        return cluster_ids

    def find_articles_in_cluster(self, cluster_id: str) -> list[str]:
        """Find article IDs in a cluster."""
        article_ids = []
        for source, _, data in self._graph.in_edges(cluster_id, data=True):
            if data.get("relation") == "BELONGS_TO":
                article_ids.append(source)
        return article_ids

    def save(self) -> None:
        data = nx.node_link_data(self._graph)
        self._graph_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info("Graph saved to %s", self._graph_path)

    def load(self) -> None:
        try:
            raw = self._graph_path.read_text(encoding="utf-8")
            data = json.loads(raw)
            self._graph = nx.node_link_graph(data, directed=True)
            logger.info("Graph loaded from %s", self._graph_path)
        except (json.JSONDecodeError, KeyError) as e:
            raise GraphStoreError(f"Failed to load graph from {self._graph_path}: {e}") from e
