"""
GET /api/sentiment — rolling average sentiment per topic over time.
Owner: Narasimha

Powers the Sentiment Over Time line chart on the dashboard.
"""

import asyncio

from fastapi import APIRouter
from ibm_bob_hackathon_1012.models import SentimentResponse
from ibm_bob_hackathon_1012.storage.queries import get_sentiment

router = APIRouter()


@router.get("/sentiment", response_model=SentimentResponse)
async def get_sentiment_endpoint() -> SentimentResponse:
    """
    Returns weekly average sentiment scores per Agentic AI topic.

    Each dataset entry contains a topic label and a list of average sentiment
    values aligned to the shared week labels. Sentiment ranges from -1.0
    (negative/critical) to +1.0 (positive/optimistic).

    Returns empty labels/datasets when the database has no data yet.
    DuckDB is synchronous — the call is offloaded to a thread so the event loop stays free.
    """
    return await asyncio.to_thread(get_sentiment)
