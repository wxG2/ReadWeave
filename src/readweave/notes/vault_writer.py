"""VaultWriter — write notes, cluster pages, index.md, and log.md."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path  # noqa: TC003 — needed at runtime in __init__
from typing import TYPE_CHECKING

from readweave.notes.article_renderer import ArticleNoteRenderer
from readweave.notes.cluster_renderer import ClusterPageRenderer
from readweave.notes.concept_renderer import ConceptPageRenderer

if TYPE_CHECKING:
    from readweave.models import (
        Article,
        GraphPlacementResult,
        KnowledgeCluster,
        NoteData,
        ReadStatusOverlay,
    )

logger = logging.getLogger(__name__)


def _slugify(text: str) -> str:
    return text.lower().replace(" ", "-").replace("/", "-").replace(".", "")[:80]


class VaultWriter:
    """Write generated Markdown files to the Obsidian vault."""

    def __init__(self, wiki_path: Path) -> None:
        self._wiki_path = wiki_path
        self._articles_path = wiki_path / "articles"
        self._clusters_path = wiki_path / "clusters"
        self._concepts_path = wiki_path / "concepts"
        self._article_renderer = ArticleNoteRenderer()
        self._cluster_renderer = ClusterPageRenderer()
        self._concept_renderer = ConceptPageRenderer()

    def write_article_note(
        self,
        article: Article,
        note_data: NoteData,
        placement: GraphPlacementResult,
    ) -> str:
        """Write an article note to vault/wiki/articles/. Returns file path."""
        self._articles_path.mkdir(parents=True, exist_ok=True)
        slug = _slugify(article.title) if article.title else article.id
        file_path = self._articles_path / f"{slug}.md"
        content = self._article_renderer.render(article, note_data, placement)
        file_path.write_text(content, encoding="utf-8")
        logger.info("Wrote article note: %s", file_path)
        return str(file_path)

    def write_cluster_page(
        self,
        cluster: KnowledgeCluster,
        overlay: ReadStatusOverlay,
        article_titles: dict[str, str],
    ) -> str:
        """Write a cluster page to vault/wiki/clusters/. Returns file path."""
        self._clusters_path.mkdir(parents=True, exist_ok=True)
        slug = _slugify(cluster.name)
        file_path = self._clusters_path / f"{slug}.md"
        content = self._cluster_renderer.render(cluster, overlay, article_titles)
        file_path.write_text(content, encoding="utf-8")
        logger.info("Wrote cluster page: %s", file_path)
        return str(file_path)

    def write_concept_page(
        self,
        concept_name: str,
        explanation: str,
        related_article_titles: dict[str, str],
        related_cluster_names: list[str] | None = None,
    ) -> str:
        """Write a concept page to vault/wiki/concepts/. Returns file path."""
        self._concepts_path.mkdir(parents=True, exist_ok=True)
        slug = _slugify(concept_name)
        file_path = self._concepts_path / f"{slug}.md"
        content = self._concept_renderer.render(
            concept_name, explanation, related_article_titles, related_cluster_names
        )
        file_path.write_text(content, encoding="utf-8")
        logger.info("Wrote concept page: %s", file_path)
        return str(file_path)

    def ensure_concept_stub(self, concept_name: str) -> str:
        """Create a stub concept page if it doesn't exist. Returns path."""
        self._concepts_path.mkdir(parents=True, exist_ok=True)
        slug = _slugify(concept_name)
        file_path = self._concepts_path / f"{slug}.md"
        if not file_path.exists():
            content = f'---\nname: "{concept_name}"\n---\n\n# {concept_name}\n\nStub page.\n'
            file_path.write_text(content, encoding="utf-8")
        return str(file_path)

    def regenerate_index(
        self,
        clusters: list[KnowledgeCluster],
        recent_articles: list[Article],
    ) -> str:
        """Regenerate vault/wiki/index.md from current state."""
        self._wiki_path.mkdir(parents=True, exist_ok=True)
        index_path = self._wiki_path / "index.md"

        lines: list[str] = []
        lines.append("# ReadWeave Knowledge Index")
        lines.append("")
        lines.append(f"*Last updated: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}*")
        lines.append("")

        if clusters:
            lines.append("## Knowledge Clusters")
            lines.append("")
            for cluster in clusters:
                slug = _slugify(cluster.name)
                count = len(cluster.article_ids)
                lines.append(f"- [[{slug}]] — {cluster.name} ({count} articles)")
            lines.append("")

        if recent_articles:
            lines.append("## Recent Articles")
            lines.append("")
            for article in recent_articles[:20]:
                slug = _slugify(article.title) if article.title else article.id
                lines.append(f"- [[{slug}]] — {article.title}")
            lines.append("")

        if not clusters and not recent_articles:
            lines.append("No articles ingested yet.")
            lines.append("")

        content = "\n".join(lines)
        index_path.write_text(content, encoding="utf-8")
        logger.info("Regenerated index.md")
        return str(index_path)

    def append_log(
        self,
        article: Article,
        cluster_ids: list[str],
        note_path: str,
    ) -> None:
        """Append an entry to vault/wiki/log.md."""
        self._wiki_path.mkdir(parents=True, exist_ok=True)
        log_path = self._wiki_path / "log.md"

        if not log_path.exists():
            log_path.write_text(
                "# ReadWeave Ingestion Log\n\nAppend-only log of all ingested articles.\n\n",
                encoding="utf-8",
            )

        now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
        entry = (
            f"- **{now}** — [{article.title}]({article.canonical_url}) "
            f"| id: `{article.id}` | note: `{note_path}` "
            f"| clusters: {cluster_ids}\n"
        )
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(entry)
        logger.info("Appended log entry for article %s", article.id)
