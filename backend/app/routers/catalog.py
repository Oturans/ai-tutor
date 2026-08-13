from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Query

from app.catalog.topics import get_topics

router = APIRouter()


@router.get("/catalog")
async def list_catalog(mode: str | None = Query(default=None)) -> dict:
    topics = get_topics(mode)
    return {"topics": [asdict(t) for t in topics]}
