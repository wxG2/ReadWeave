"""POST /ingest — submit a URL for ingestion."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from readweave.api.deps import get_pipeline
from readweave.exceptions import ReadWeaveError

logger = logging.getLogger(__name__)

router = APIRouter(tags=["ingest"])


class IngestRequest(BaseModel):
    url: str


@router.post("/ingest")
def ingest_article(request: IngestRequest) -> dict[str, Any]:
    """Ingest a WeChat article by URL."""
    try:
        pipeline = get_pipeline()
        result = pipeline.run(request.url)
        return result.model_dump()
    except ReadWeaveError as e:
        logger.error("Ingest failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e)) from e
