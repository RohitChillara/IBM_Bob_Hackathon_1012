"""
POST /api/refresh — trigger an immediate arXiv collection run.
Owner: Narasimha

Calls the same _search_arxiv function used by the MCP server so the
dashboard "Refresh Data" button seeds the DB with the latest papers.
"""

from fastapi import APIRouter
from pydantic import BaseModel

from ibm_bob_hackathon_1012.mcp_server.server import _search_arxiv
import json
import asyncio

router = APIRouter()

# Default queries to run on a manual refresh — covers all major sub-topics
_REFRESH_QUERIES = [
    "agentic AI agent",
    "multi-agent systems LLM",
    "autonomous coding agent",
    "LLM planning reasoning",
    "AI agent tool use",
]


class RefreshResponse(BaseModel):
    status: str
    added: int


@router.post("/refresh", response_model=RefreshResponse)
async def refresh() -> RefreshResponse:
    """
    Trigger an immediate arXiv collection run across key Agentic AI sub-topics.

    Fetches up to 10 papers per query, runs LLM extraction, and inserts new
    articles into DuckDB. Already-stored articles are skipped (deduplication
    is handled by URL).

    Returns the total number of **newly added** papers across all queries.
    """
    total_added = 0
    for query in _REFRESH_QUERIES:
        result_json = await _search_arxiv(query=query, max_results=10)
        try:
            data = json.loads(result_json)
            total_added += data.get("count", 0)
        except (json.JSONDecodeError, TypeError):
            continue

    return RefreshResponse(status="ok", added=total_added)
