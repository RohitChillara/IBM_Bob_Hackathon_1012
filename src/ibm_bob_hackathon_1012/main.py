"""
FastAPI application entry point.
Owner: Narasimha

Run with:
    uv run uvicorn ibm_bob_hackathon_1012.main:app --reload

Endpoints:
    GET  /api/trends    → topic frequency over time
    GET  /api/papers    → latest papers with summaries (domain/source filters)
    GET  /api/domains   → paper counts by domain + subdomain
    GET  /api/sentiment → weekly avg sentiment per topic
    POST /api/summarise → LLM plain-English summary of DB stats
    POST /api/chat      → chat assistant
    POST /api/refresh   → trigger an immediate collection run
    GET  /              → serves the frontend dashboard
    GET  /docs          → Swagger UI
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from ibm_bob_hackathon_1012.storage.db import init_db
from ibm_bob_hackathon_1012.collectors import scheduler
from ibm_bob_hackathon_1012.api.trends import router as trends_router
from ibm_bob_hackathon_1012.api.papers import router as papers_router
from ibm_bob_hackathon_1012.api.chat import router as chat_router
from ibm_bob_hackathon_1012.api.refresh import router as refresh_router
from ibm_bob_hackathon_1012.api.domains import router as domains_router
from ibm_bob_hackathon_1012.api.sentiment import router as sentiment_router
from ibm_bob_hackathon_1012.api.summarise import router as summarise_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise DB tables and start background scheduler on startup."""
    init_db()
    scheduler.start()
    yield
    scheduler.stop()


app = FastAPI(
    title="Agentic AI Trends Dashboard",
    description="Tracks trends in Agentic AI research and news.",
    version="0.1.0",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# API routers
# ---------------------------------------------------------------------------
app.include_router(trends_router,  prefix="/api")
app.include_router(papers_router,  prefix="/api")
app.include_router(chat_router,    prefix="/api")
app.include_router(refresh_router, prefix="/api")
app.include_router(domains_router, prefix="/api")
app.include_router(sentiment_router, prefix="/api")
app.include_router(summarise_router, prefix="/api")

# ---------------------------------------------------------------------------
# Serve the HTML/CSS/JS frontend as static files
# ---------------------------------------------------------------------------
_frontend_dir = Path(__file__).parent / "frontend"
if _frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(_frontend_dir), html=True), name="frontend")
