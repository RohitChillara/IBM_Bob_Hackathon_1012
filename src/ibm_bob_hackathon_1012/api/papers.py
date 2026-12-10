"""
GET /api/papers — latest articles with LLM-generated summaries.
Owner: Narasimha

Delegates to storage/queries.py — the single source of truth for analytics SQL.
To update the query logic, edit storage/queries.get_papers() only.
"""

from fastapi import APIRouter, Query
from ibm_bob_hackathon_1012.models import PapersResponse
from ibm_bob_hackathon_1012.storage.queries import get_papers

router = APIRouter()


@router.get("/papers", response_model=PapersResponse)
def get_papers_endpoint(
    topic: str = Query(default="", description="Filter by topic label"),
    limit: int = Query(default=20, ge=1, le=100),
) -> PapersResponse:
    """
    Returns the latest papers/articles with LLM-generated summaries.
    Query logic lives in storage/queries.get_papers().
    """
    return get_papers(topic=topic, limit=limit)
