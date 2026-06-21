"""FastAPI application factory."""

from fastapi import FastAPI

from readweave.api.routers import articles, clusters, graph, ingest


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="ReadWeave",
        description="Local-first reading-ingestion agent for WeChat articles",
        version="0.1.0",
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(ingest.router)
    app.include_router(articles.router)
    app.include_router(clusters.router)
    app.include_router(graph.router)

    return app


app = create_app()
