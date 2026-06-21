"""IngestPipeline — orchestrates fetch -> extract -> summarise -> weave -> write."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from readweave.ingest.extract import ArticleExtractor
from readweave.ingest.raw_writer import RawSourceWriter
from readweave.ingest.summarize import Summarizer
from readweave.ingest.url_utils import canonicalize_url, make_article_id
from readweave.models import IngestResult, KnowledgeCluster
from readweave.notes.vault_writer import VaultWriter
from readweave.weave.cluster_assigner import ClusterAssigner
from readweave.weave.entity_extract import EntityExtractor
from readweave.weave.graph_builder import GraphBuilder
from readweave.weave.read_overlay import ReadOverlay
from readweave.weave.similarity import VectorSimilarity

if TYPE_CHECKING:
    from pathlib import Path

    from readweave.interfaces.embedder import Embedder
    from readweave.interfaces.fetcher import Fetcher
    from readweave.interfaces.graph_store import GraphStore
    from readweave.interfaces.llm_client import LLMClient
    from readweave.interfaces.vector_index import VectorIndex
    from readweave.store.repository import SQLiteArticleRepository

logger = logging.getLogger(__name__)


class IngestPipeline:
    """Orchestrate the full ingest flow for a single URL.

    This is the sole module permitted to call across ingest/, weave/, and notes/.
    It contains orchestration only — no business logic.
    """

    def __init__(
        self,
        fetcher: Fetcher,
        llm_client: LLMClient,
        embedder: Embedder,
        vector_index: VectorIndex,
        graph_store: GraphStore,
        repository: SQLiteArticleRepository,
        raw_articles_path: Path,
        wiki_path: Path,
        graph_path: Path,
    ) -> None:
        self._fetcher = fetcher
        self._repository = repository
        self._raw_writer = RawSourceWriter(raw_articles_path)
        self._extractor = ArticleExtractor()
        self._summarizer = Summarizer(llm_client)
        self._entity_extractor = EntityExtractor(llm_client)
        self._similarity = VectorSimilarity(embedder, vector_index, repository)
        self._cluster_assigner = ClusterAssigner(graph_store)
        self._graph_builder = GraphBuilder(graph_store)
        self._read_overlay = ReadOverlay(graph_store, repository)
        self._vault_writer = VaultWriter(wiki_path)
        self._graph_store = graph_store
        self._graph_path = graph_path

    def run(self, url: str) -> IngestResult:
        """Run the full ingest pipeline for a single URL."""
        canonical = canonicalize_url(url)
        article_id = make_article_id(canonical)

        existing = self._repository.get_by_canonical_url(canonical)
        if existing and existing.status not in ("failed", "inbox"):
            logger.info("Article already exists: %s (status=%s)", article_id, existing.status)
            return IngestResult(
                article_id=existing.id,
                status=existing.status,
                article_note_path=existing.note_path or "",
                assigned_clusters=[],
                is_duplicate=True,
            )

        try:
            fetch_result = self._fetcher.fetch(url)
        except Exception as e:
            self._ensure_article_exists(article_id, canonical, url)
            self._repository.mark_failed(article_id, "fetch", str(e))
            raise

        article = self._extractor.extract(fetch_result)

        if existing and existing.status == "failed":
            self._repository.upsert(article)
        else:
            self._repository.insert(article)

        try:
            raw_path = self._raw_writer.write(article.id, fetch_result.raw_html)
            self._repository.update_paths(article.id, raw_path=raw_path)
        except Exception as e:
            self._repository.mark_failed(article.id, "raw_save", str(e))
            raise

        try:
            note_data = self._summarizer.summarize(article)
            self._repository.update_status(article.id, "noted")
        except Exception as e:
            self._repository.mark_failed(article.id, "summarize", str(e))
            raise

        try:
            entity_graph = self._entity_extractor.extract(article)
        except Exception as e:
            self._repository.mark_failed(article.id, "entity_extract", str(e))
            raise

        try:
            vector = self._similarity.index_article(article)
            similar = self._similarity.find_similar(article, vector)
        except Exception as e:
            self._repository.mark_failed(article.id, "vector_index", str(e))
            raise

        try:
            placement = self._cluster_assigner.assign(article, note_data, entity_graph, similar)
        except Exception as e:
            self._repository.mark_failed(article.id, "cluster_assign", str(e))
            raise

        try:
            self._graph_builder.upsert(article, note_data, entity_graph, placement)
        except Exception as e:
            self._repository.mark_failed(article.id, "graph_build", str(e))
            raise

        cluster_ids = [a.cluster_id for a in placement.assigned_clusters]
        self._repository.update_status(article.id, "indexed")
        self._repository.update_cluster_ids(article.id, cluster_ids)

        try:
            note_path = self._vault_writer.write_article_note(article, note_data, placement)
            self._repository.update_paths(article.id, note_path=note_path)
        except Exception as e:
            self._repository.mark_failed(article.id, "write_note", str(e))
            raise

        cluster_page_paths: list[str] = []
        concept_page_paths: list[str] = []

        try:
            for assignment in placement.assigned_clusters:
                cluster = self._build_cluster(assignment.cluster_id, assignment.cluster_name)
                overlay = self._read_overlay.compute(assignment.cluster_id)
                article_titles = self._get_article_titles(cluster.article_ids + [article.id])
                cpath = self._vault_writer.write_cluster_page(cluster, overlay, article_titles)
                cluster_page_paths.append(cpath)

            for concept in note_data.concepts:
                related_titles = {article.id: article.title}
                cluster_names = [a.cluster_name for a in placement.assigned_clusters]
                cpath = self._vault_writer.write_concept_page(
                    concept.name, concept.explanation, related_titles, cluster_names
                )
                concept_page_paths.append(cpath)
        except Exception as e:
            self._repository.mark_failed(article.id, "write_pages", str(e))
            raise

        try:
            all_clusters = self._get_all_clusters()
            recent = self._repository.list_articles()[:20]
            self._vault_writer.regenerate_index(all_clusters, recent)
            self._vault_writer.append_log(article, cluster_ids, note_path)
        except Exception as e:
            self._repository.mark_failed(article.id, "update_index", str(e))
            raise

        return IngestResult(
            article_id=article.id,
            status="indexed",
            article_note_path=note_path,
            assigned_clusters=placement.assigned_clusters,
            cluster_page_paths=cluster_page_paths,
            concept_page_paths=concept_page_paths,
            graph_path=str(self._graph_path),
            is_duplicate=False,
        )

    def _ensure_article_exists(self, article_id: str, canonical: str, url: str) -> None:
        """Create a minimal article record if it doesn't exist yet."""
        if self._repository.get(article_id) is None:
            from readweave.models import Article

            self._repository.insert(
                Article(
                    id=article_id,
                    canonical_url=canonical,
                    original_url=url,
                    status="inbox",
                )
            )

    def _build_cluster(self, cluster_id: str, cluster_name: str) -> KnowledgeCluster:
        node = self._graph_store.get_node(cluster_id)
        article_ids = self._graph_store.find_articles_in_cluster(cluster_id)
        return KnowledgeCluster(
            id=cluster_id,
            name=cluster_name,
            summary=node.get("summary", "") if node else "",
            topics=node.get("topics", []) if node else [],
            concepts=node.get("concepts", []) if node else [],
            article_ids=article_ids,
        )

    def _get_article_titles(self, article_ids: list[str]) -> dict[str, str]:
        titles: dict[str, str] = {}
        for aid in set(article_ids):
            art = self._repository.get(aid)
            if art:
                titles[aid] = art.title
        return titles

    def _get_all_clusters(self) -> list[KnowledgeCluster]:
        cluster_nodes = self._graph_store.nodes_of_kind("cluster")
        clusters = []
        for node in cluster_nodes:
            cid = node["id"]
            clusters.append(
                KnowledgeCluster(
                    id=cid,
                    name=node.get("label", cid),
                    article_ids=self._graph_store.find_articles_in_cluster(cid),
                )
            )
        return clusters
