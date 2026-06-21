"""ClusterPageRenderer — render a cluster page with read-status overlay."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from readweave.models import KnowledgeCluster, ReadStatusOverlay

logger = logging.getLogger(__name__)


def _slugify(text: str) -> str:
    return text.lower().replace(" ", "-").replace("/", "-").replace(".", "")[:80]


class ClusterPageRenderer:
    """Render a knowledge cluster page as Markdown for vault/wiki/clusters/."""

    def render(
        self,
        cluster: KnowledgeCluster,
        overlay: ReadStatusOverlay,
        article_titles: dict[str, str],
    ) -> str:
        """Produce a Markdown string for a cluster page with overlay."""
        lines: list[str] = []
        lines.append("---")
        lines.append(f"id: {cluster.id}")
        lines.append(f'name: "{cluster.name}"')
        lines.append(f"article_count: {len(cluster.article_ids)}")
        lines.append("---")
        lines.append("")
        lines.append(f"# {cluster.name}")
        lines.append("")

        if cluster.summary:
            lines.append(cluster.summary)
            lines.append("")

        if overlay.unread_article_ids:
            lines.append("## Unread Articles")
            lines.append("")
            for aid in overlay.unread_article_ids:
                title = article_titles.get(aid, aid)
                slug = _slugify(title)
                lines.append(f"- 🟡 [[{slug}]] — {title}")
            lines.append("")

        if overlay.reading_article_ids:
            lines.append("## Reading Articles")
            lines.append("")
            for aid in overlay.reading_article_ids:
                title = article_titles.get(aid, aid)
                slug = _slugify(title)
                lines.append(f"- 🔵 [[{slug}]] — {title}")
            lines.append("")

        if overlay.read_article_ids:
            lines.append("## Read Articles")
            lines.append("")
            for aid in overlay.read_article_ids:
                title = article_titles.get(aid, aid)
                slug = _slugify(title)
                lines.append(f"- ✅ [[{slug}]] — {title}")
            lines.append("")

        if overlay.generated_note_paths:
            lines.append("## Generated Notes")
            lines.append("")
            for path in overlay.generated_note_paths:
                lines.append(f"- 📝 {path}")
            lines.append("")

        if cluster.concepts:
            lines.append("## Core Concepts")
            lines.append("")
            for concept in cluster.concepts:
                concept_slug = _slugify(concept)
                lines.append(f"- [[{concept_slug}]] — {concept}")
            lines.append("")

        if cluster.topics:
            lines.append("## Topics")
            lines.append("")
            for topic in cluster.topics:
                lines.append(f"- {topic}")
            lines.append("")

        return "\n".join(lines)
