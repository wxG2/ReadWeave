"""ConceptPageRenderer — render a concept page."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def _slugify(text: str) -> str:
    return text.lower().replace(" ", "-").replace("/", "-").replace(".", "")[:80]


class ConceptPageRenderer:
    """Render a concept page as Markdown for vault/wiki/concepts/."""

    def render(
        self,
        concept_name: str,
        explanation: str,
        related_article_titles: dict[str, str],
        related_cluster_names: list[str] | None = None,
    ) -> str:
        """Produce a Markdown string for a concept page."""
        lines: list[str] = []
        lines.append("---")
        lines.append(f'name: "{concept_name}"')
        lines.append("---")
        lines.append("")
        lines.append(f"# {concept_name}")
        lines.append("")
        lines.append(explanation)
        lines.append("")

        if related_article_titles:
            lines.append("## Related Articles")
            lines.append("")
            for _aid, title in related_article_titles.items():
                slug = _slugify(title)
                lines.append(f"- [[{slug}]] — {title}")
            lines.append("")

        if related_cluster_names:
            lines.append("## Related Clusters")
            lines.append("")
            for cname in related_cluster_names:
                slug = _slugify(cname)
                lines.append(f"- [[{slug}]] — {cname}")
            lines.append("")

        return "\n".join(lines)
