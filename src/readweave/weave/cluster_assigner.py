"""ClusterAssigner — place an article into knowledge clusters.

The core weave operation: assign article to existing clusters above a
similarity threshold, or create a new cluster when none match.
"""

from __future__ import annotations

import logging
import uuid
from typing import TYPE_CHECKING

from readweave.models import (
    ClusterAssignment,
    GraphPlacementResult,
    KnowledgeCluster,
)

if TYPE_CHECKING:
    from readweave.interfaces.graph_store import GraphStore
    from readweave.models import Article, EntityGraph, NoteData, RelatedArticle

logger = logging.getLogger(__name__)

_OVERLAP_THRESHOLD = 0.3
_INHERITANCE_THRESHOLD = 0.7


class ClusterAssigner:
    """Assign an article to one or more knowledge clusters."""

    def __init__(self, graph_store: GraphStore) -> None:
        self._graph = graph_store

    def assign(
        self,
        article: Article,
        note_data: NoteData,
        entity_graph: EntityGraph,
        similar_articles: list[RelatedArticle],
    ) -> GraphPlacementResult:
        """Assign article to existing clusters or create new ones."""
        existing_clusters = self._load_existing_clusters()
        article_topics = set(note_data.topics)
        article_concepts = {c.name for c in note_data.concepts}
        article_entities = set(note_data.entities)
        all_terms = article_topics | article_concepts | article_entities

        assignments: list[ClusterAssignment] = []

        for cluster in existing_clusters:
            cluster_terms = set(cluster.topics) | set(cluster.concepts)
            if not cluster_terms or not all_terms:
                continue
            overlap = len(all_terms & cluster_terms)
            total = len(all_terms | cluster_terms)
            score = overlap / total if total > 0 else 0.0

            if score >= _OVERLAP_THRESHOLD:
                reasons = [f"topic/concept overlap: {all_terms & cluster_terms}"]
                assignments.append(
                    ClusterAssignment(
                        article_id=article.id,
                        cluster_id=cluster.id,
                        cluster_name=cluster.name,
                        confidence=round(score, 3),
                        reasons=reasons,
                    )
                )

        if not assignments:
            for rel in similar_articles:
                if rel.score < _INHERITANCE_THRESHOLD:
                    continue
                inherited_clusters = self._graph.find_clusters_for_article(rel.id)
                for cid in inherited_clusters:
                    node = self._graph.get_node(cid)
                    if node is None:
                        continue
                    if any(a.cluster_id == cid for a in assignments):
                        continue
                    assignments.append(
                        ClusterAssignment(
                            article_id=article.id,
                            cluster_id=cid,
                            cluster_name=node.get("label", cid),
                            confidence=round(rel.score * 0.8, 3),
                            reasons=[
                                f"inherited from similar article {rel.id} (score={rel.score})"
                            ],
                        )
                    )

        if not assignments:
            cluster_name = self._generate_cluster_name(note_data)
            cluster_id = f"cluster_{uuid.uuid4().hex[:8]}"
            assignments.append(
                ClusterAssignment(
                    article_id=article.id,
                    cluster_id=cluster_id,
                    cluster_name=cluster_name,
                    confidence=1.0,
                    reasons=["no matching cluster found; created new cluster"],
                )
            )

        new_concepts = [c.name for c in note_data.concepts if not self._concept_exists(c.name)]
        updated_concepts = [c.name for c in note_data.concepts if self._concept_exists(c.name)]

        return GraphPlacementResult(
            article_id=article.id,
            assigned_clusters=assignments,
            related_articles=similar_articles,
            new_concepts=new_concepts,
            updated_concepts=updated_concepts,
        )

    def _load_existing_clusters(self) -> list[KnowledgeCluster]:
        """Load all cluster nodes from the graph."""
        cluster_nodes = self._graph.nodes_of_kind("cluster")
        clusters = []
        for node in cluster_nodes:
            clusters.append(
                KnowledgeCluster(
                    id=node["id"],
                    name=node.get("label", node["id"]),
                    summary=node.get("summary", ""),
                    topics=node.get("topics", []),
                    concepts=node.get("concepts", []),
                    article_ids=self._graph.find_articles_in_cluster(node["id"]),
                )
            )
        return clusters

    def _concept_exists(self, concept_name: str) -> bool:
        concept_id = f"concept_{concept_name.lower().replace(' ', '_')}"
        return self._graph.get_node(concept_id) is not None

    @staticmethod
    def _generate_cluster_name(note_data: NoteData) -> str:
        terms = note_data.topics[:2] + [c.name for c in note_data.concepts[:2]]
        if terms:
            return " / ".join(terms[:3])
        return "Uncategorized"
