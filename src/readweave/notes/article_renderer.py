"""ArticleNoteRenderer — render Article + NoteData into Markdown."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from readweave.models import Article, GraphPlacementResult, NoteData

logger = logging.getLogger(__name__)


def _slugify(text: str) -> str:
    """Convert text to a URL/filename-friendly slug."""
    return text.lower().replace(" ", "-").replace("/", "-").replace(".", "")[:80]


class ArticleNoteRenderer:
    """Render an article note as Markdown for vault/wiki/articles/."""

    def render(
        self,
        article: Article,
        note_data: NoteData,
        placement: GraphPlacementResult,
    ) -> str:
        """Produce a Markdown string for an article note."""
        clusters = [a.cluster_name for a in placement.assigned_clusters]
        topics = note_data.topics
        concepts = [c.name for c in note_data.concepts]
        entities = note_data.entities

        lines: list[str] = []
        lines.append("---")
        lines.append(f"id: {article.id}")
        lines.append(f'title: "{article.title}"')
        lines.append(f'url: "{article.canonical_url}"')
        lines.append('source: "wechat"')
        lines.append(f"account: {_yaml_str(article.account)}")
        lines.append(f"author: {_yaml_str(article.author)}")
        pub_date = str(article.publish_date) if article.publish_date else None
        lines.append(f"publish_date: {_yaml_str(pub_date)}")
        lines.append(f'captured_at: "{article.captured_at}"')
        lines.append(f'status: "{article.status}"')
        lines.append(f"clusters: {_yaml_list(clusters)}")
        lines.append(f"topics: {_yaml_list(topics)}")
        lines.append(f"concepts: {_yaml_list(concepts)}")
        lines.append(f"entities: {_yaml_list(entities)}")
        lines.append("---")
        lines.append("")

        lines.append("## Summary")
        lines.append("")
        lines.append(note_data.summary)
        lines.append("")

        lines.append("## Key Points")
        lines.append("")
        for point in note_data.key_points:
            lines.append(f"- {point}")
        lines.append("")

        lines.append("## Concepts")
        lines.append("")
        for concept in note_data.concepts:
            lines.append(f"- **{concept.name}**: {concept.explanation}")
        lines.append("")

        lines.append("## Why It Matters")
        lines.append("")
        lines.append(note_data.why_it_matters or "N/A")
        lines.append("")

        lines.append("## Knowledge Cluster Placement")
        lines.append("")
        for assignment in placement.assigned_clusters:
            slug = _slugify(assignment.cluster_name)
            lines.append(
                f"- [[{slug}]] ({assignment.cluster_name}) — confidence: {assignment.confidence}"
            )
        lines.append("")

        lines.append("## Questions to Explore")
        lines.append("")
        for q in note_data.questions_to_explore:
            lines.append(f"- {q}")
        lines.append("")

        lines.append("## Source")
        lines.append("")
        lines.append(f"[Original Article]({article.canonical_url})")
        lines.append("")

        return "\n".join(lines)


def _yaml_str(value: str | None) -> str:
    if value is None:
        return "null"
    return f'"{value}"'


def _yaml_list(items: list[str]) -> str:
    if not items:
        return "[]"
    return "[" + ", ".join(f'"{item}"' for item in items) + "]"
