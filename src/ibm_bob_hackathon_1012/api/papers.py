"""
GET /api/papers — latest articles with LLM-generated summaries.
Owner: Narasimha

Delegates to storage/queries.py — the single source of truth for analytics SQL.
To update the query logic, edit storage/queries.get_papers() only.
"""

import asyncio
from functools import partial

from fastapi import APIRouter, Query
from ibm_bob_hackathon_1012.models import PapersResponse
from ibm_bob_hackathon_1012.storage.queries import get_papers

router = APIRouter()


@router.get("/papers", response_model=PapersResponse)
async def get_papers_endpoint(
    topic: str = Query(default="", description="Filter by topic label"),
    domain: str = Query(default="", description="Filter by domain label (e.g. software_engineering)"),
    subdomain: str = Query(default="", description="Filter by subdomain label (e.g. code_generation)"),
    limit: int = Query(default=20, ge=1, le=100),
) -> PapersResponse:
    """
    Returns the latest papers/articles with LLM-generated summaries,
    including domain and subdomain classification for each paper.
    Query logic lives in storage/queries.get_papers().
    DuckDB is synchronous — the call is offloaded to a thread so the event loop stays free.
    """
    return await asyncio.to_thread(partial(get_papers, topic=topic, domain=domain, subdomain=subdomain, limit=limit))
