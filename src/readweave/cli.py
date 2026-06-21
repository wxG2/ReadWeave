"""ReadWeave CLI — convenience wrapper for common operations."""

from __future__ import annotations

import argparse
import json
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import httpx


def main() -> None:
    """Entry point for the ReadWeave CLI."""
    parser = argparse.ArgumentParser(
        prog="readweave",
        description="ReadWeave — local-first reading-ingestion agent",
    )
    subparsers = parser.add_subparsers(dest="command")

    ingest_parser = subparsers.add_parser("ingest", help="Ingest a WeChat article URL")
    ingest_parser.add_argument("url", help="Article URL to ingest")

    articles_parser = subparsers.add_parser("articles", help="List ingested articles")
    articles_parser.add_argument("--status", default=None, help="Filter by status")

    subparsers.add_parser("clusters", help="List knowledge clusters")

    mark_read_parser = subparsers.add_parser("mark-read", help="Mark article as read")
    mark_read_parser.add_argument("article_id", help="Article ID")

    graph_parser = subparsers.add_parser("graph", help="Show article graph placement")
    graph_parser.add_argument("article_id", help="Article ID")

    subparsers.add_parser("lint-vault", help="Check vault for broken wikilinks and orphan notes")

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(1)

    import httpx

    base = "http://127.0.0.1:8000"

    match args.command:
        case "ingest":
            resp = httpx.post(f"{base}/ingest", json={"url": args.url}, timeout=120)
            _print_json(resp)
        case "articles":
            params = {}
            if args.status:
                params["status"] = args.status
            resp = httpx.get(f"{base}/articles", params=params, timeout=30)
            _print_json(resp)
        case "clusters":
            resp = httpx.get(f"{base}/clusters", timeout=30)
            _print_json(resp)
        case "mark-read":
            resp = httpx.patch(
                f"{base}/articles/{args.article_id}/status",
                json={"status": "read"},
                timeout=30,
            )
            _print_json(resp)
        case "graph":
            resp = httpx.get(f"{base}/graph/article/{args.article_id}", timeout=30)
            _print_json(resp)
        case "lint-vault":
            _lint_vault()
        case _:
            parser.print_help()
            sys.exit(1)


def _print_json(resp: httpx.Response) -> None:
    """Pretty-print an HTTP response as JSON."""
    try:
        data = resp.json()
        print(json.dumps(data, ensure_ascii=False, indent=2))
    except Exception:
        print(f"Status: {resp.status_code}")
        print(resp.text)
    if resp.status_code >= 400:
        sys.exit(1)


def _lint_vault() -> None:
    """Check vault for broken wikilinks and orphan notes."""
    import re

    from readweave.config import settings

    wiki_path = settings.wiki_path
    if not wiki_path.exists():
        print("Vault wiki path does not exist.")
        sys.exit(1)

    all_md_files = list(wiki_path.rglob("*.md"))
    all_slugs = {f.stem for f in all_md_files}

    wikilink_pattern = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")
    broken_links: list[tuple[str, str]] = []

    for md_file in all_md_files:
        content = md_file.read_text(encoding="utf-8")
        for match in wikilink_pattern.finditer(content):
            target = match.group(1).strip()
            if target not in all_slugs:
                broken_links.append((str(md_file.relative_to(wiki_path)), target))

    if broken_links:
        print(f"Broken wikilinks ({len(broken_links)}):")
        for source, target in broken_links:
            print(f"  {source} -> [[{target}]]")
    else:
        print("No broken wikilinks found.")

    graph_path = settings.graph_path
    if graph_path.exists():
        import json as _json

        data = _json.loads(graph_path.read_text())
        article_nodes = [n for n in data.get("nodes", []) if n.get("kind") == "article"]
        orphans = []
        for node in article_nodes:
            node_id = node.get("id", "")
            has_note = (
                any(
                    f.stem == node_id or node_id in f.stem
                    for f in (wiki_path / "articles").glob("*.md")
                )
                if (wiki_path / "articles").exists()
                else False
            )
            if not has_note:
                orphans.append(node_id)
        if orphans:
            print(f"\nOrphan article nodes ({len(orphans)}):")
            for o in orphans:
                print(f"  {o}")
        else:
            print("\nNo orphan article nodes.")

    print("\nLint complete.")


if __name__ == "__main__":
    main()
