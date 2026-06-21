"""GraphBuilder — upsert article/entity/cluster nodes and edges."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from readweave.interfaces.graph_store import GraphStore
    from readweave.models import Article, EntityGraph, GraphPlacementResult, NoteData

logger = logging.getLogger(__name__)


class GraphBuilder:
    """Update the knowledge graph with article, entity, and cluster data."""

    def __init__(self, graph_store: GraphStore) -> None:
        self._graph = graph_store

    def upsert(
        self,
        article: Article,
        note_data: NoteData,
        entity_graph: EntityGraph,
        placement: GraphPlacementResult,
    ) -> None:
        """Upsert nodes and edges from EntityGraph and ClusterAssignment."""
        self._upsert_article_node(article)
        self._upsert_entity_nodes(entity_graph, article)
        self._upsert_topic_nodes(note_data, article)
        self._upsert_concept_nodes(note_data, article)
        self._upsert_cluster_assignments(placement, note_data)
        self._graph.save()
        logger.info("Graph updated for article %s", article.id)

    def _upsert_article_node(self, article: Article) -> None:
        self._graph.add_node(
            node_id=article.id,
            kind="article",
            label=article.title,
            metadata={
                "url": article.canonical_url,
                "status": article.status,
            },
        )

    def _upsert_entity_nodes(self, entity_graph: EntityGraph, article: Article) -> None:
        for node in entity_graph.nodes:
            self._graph.add_node(
                node_id=node.id,
                kind=node.type,
                label=node.name,
                metadata={"aliases": node.aliases},
            )
            self._graph.add_edge(
                source=article.id,
                target=node.id,
                relation="MENTIONS",
            )
        for edge in entity_graph.edges:
            self._graph.add_edge(
                source=edge.source,
                target=edge.target,
                relation=edge.relation,
                metadata={"evidence": edge.evidence},
            )

    def _upsert_topic_nodes(self, note_data: NoteData, article: Article) -> None:
        for topic in note_data.topics:
            topic_id = f"topic_{topic.lower().replace(' ', '_')}"
            self._graph.add_node(node_id=topic_id, kind="topic", label=topic)
            self._graph.add_edge(
                source=article.id,
                target=topic_id,
                relation="ABOUT",
            )

    def _upsert_concept_nodes(self, note_data: NoteData, article: Article) -> None:
        for concept in note_data.concepts:
            concept_id = f"concept_{concept.name.lower().replace(' ', '_')}"
            self._graph.add_node(
                node_id=concept_id,
                kind="concept",
                label=concept.name,
                metadata={"explanation": concept.explanation},
            )
            self._graph.add_edge(
                source=article.id,
                target=concept_id,
                relation="EXPLAINS",
            )

    def _upsert_cluster_assignments(
        self, placement: GraphPlacementResult, note_data: NoteData
    ) -> None:
        for assignment in placement.assigned_clusters:
            existing = self._graph.get_node(assignment.cluster_id)
            topics = list(note_data.topics)
            concepts = [c.name for c in note_data.concepts]

            if existing is None:
                self._graph.add_node(
                    node_id=assignment.cluster_id,
                    kind="cluster",
                    label=assignment.cluster_name,
                    metadata={
                        "summary": "",
                        "topics": topics,
                        "concepts": concepts,
                    },
                )
            else:
                merged_topics = list(set(existing.get("topics", []) + topics))
                merged_concepts = list(set(existing.get("concepts", []) + concepts))
                self._graph.add_node(
                    node_id=assignment.cluster_id,
                    kind="cluster",
                    label=assignment.cluster_name,
                    metadata={
                        "summary": existing.get("summary", ""),
                        "topics": merged_topics,
                        "concepts": merged_concepts,
                    },
                )

            self._graph.add_edge(
                source=placement.article_id,
                target=assignment.cluster_id,
                relation="BELONGS_TO",
                metadata={
                    "confidence": assignment.confidence,
                    "reasons": assignment.reasons,
                },
            )

            for concept in note_data.concepts:
                concept_id = f"concept_{concept.name.lower().replace(' ', '_')}"
                self._graph.add_edge(
                    source=concept_id,
                    target=assignment.cluster_id,
                    relation="PART_OF",
                )
