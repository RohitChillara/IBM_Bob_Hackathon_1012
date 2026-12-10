"""
POST /api/refresh — trigger an immediate collection run across all sources.
Owner: Narasimha
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from ibm_bob_hackathon_1012.collectors import scheduler

router = APIRouter()


@router.post("/refresh", summary="Trigger an immediate collection run")
def refresh() -> JSONResponse:
    """
    Runs all three collectors (arXiv, NewsAPI, HackerNews) immediately
    without waiting for the scheduled interval. The run is dispatched in a
    background thread so the endpoint returns instantly.
    """
    import asyncio
    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, scheduler.run_now)
    return JSONResponse({"status": "refresh started"})
