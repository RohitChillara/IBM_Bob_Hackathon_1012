"""
POST /api/refresh — trigger an immediate collection run across all sources.
Owner: Narasimha
"""

from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import JSONResponse

from ibm_bob_hackathon_1012.collectors import scheduler

router = APIRouter()


@router.post("/refresh", summary="Trigger an immediate collection run")
async def refresh(background_tasks: BackgroundTasks) -> JSONResponse:
    """
    Runs all three collectors (arXiv, NewsAPI, HackerNews) immediately
    without waiting for the scheduled interval. The run is dispatched as a
    FastAPI BackgroundTask so the endpoint returns instantly while collection
    continues in the background without blocking the event loop.
    """
    background_tasks.add_task(scheduler.run_now)
    return JSONResponse({"status": "refresh started"})
