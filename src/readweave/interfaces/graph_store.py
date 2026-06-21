"""GraphStore interface — knowledge graph storage and traversal."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class GraphStore(Protocol):
    """Store and query a knowledge graph of articles, entities, and clusters."""

    def add_node(
        self,
        node_id: str,
        kind: str,
        label: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> None: ...

    def add_edge(
        self,
        source: str,
        target: str,
        relation: str,
        weight: float = 1.0,
        metadata: dict[str, Any] | None = None,
    ) -> None: ...

    def get_node(self, node_id: str) -> dict[str, Any] | None: ...

    def neighbors(self, node_id: str, max_hops: int = 1) -> list[dict[str, Any]]: ...

    def nodes_of_kind(self, kind: str) -> list[dict[str, Any]]: ...

    def find_clusters_for_article(self, article_id: str) -> list[str]: ...

    def find_articles_in_cluster(self, cluster_id: str) -> list[str]: ...

    def save(self) -> None: ...

    def load(self) -> None: ...
