"""
GET /api/trends — topic mention frequency over time.
Owner: Narasimha

Delegates to storage/queries.py — the single source of truth for analytics SQL.
To update the query logic, edit storage/queries.get_trends() only.
"""

import asyncio

from fastapi import APIRouter
from ibm_bob_hackathon_1012.models import TrendsResponse
from ibm_bob_hackathon_1012.storage.queries import get_trends

router = APIRouter()


@router.get("/trends", response_model=TrendsResponse)
async def get_trends_endpoint() -> TrendsResponse:
    """
    Returns weekly topic mention counts for the trend timeline chart.
    Query logic lives in storage/queries.get_trends().
    DuckDB is synchronous — the call is offloaded to a thread so the event loop stays free.
    """
    return await asyncio.to_thread(get_trends)
