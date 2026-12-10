"""
GET /api/domains — paper counts grouped by domain and subdomain.
Owner: Narasimha

Powers the Domain Breakdown chart and domain filter bar on the dashboard.
"""

import asyncio

from fastapi import APIRouter
from ibm_bob_hackathon_1012.models import DomainsResponse
from ibm_bob_hackathon_1012.storage.queries import get_domains

router = APIRouter()


@router.get("/domains", response_model=DomainsResponse)
async def get_domains_endpoint() -> DomainsResponse:
    """
    Returns paper counts grouped by domain and subdomain.

    Use this to power the Domain Breakdown donut/bar chart and the domain
    filter bar. Each domain entry includes a nested list of subdomain counts.

    Returns empty list when the database has no data yet.
    DuckDB is synchronous — the call is offloaded to a thread so the event loop stays free.
    """
    return await asyncio.to_thread(get_domains)
