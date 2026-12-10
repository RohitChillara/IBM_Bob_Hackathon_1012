"""
Background scheduler — runs all three collectors on a fixed interval.
Owner: Rohit

APScheduler BackgroundScheduler fires every REFRESH_INTERVAL_HOURS hours.
Called from main.py lifespan so it starts with the FastAPI server.

The scheduler is also exposed via POST /api/refresh for manual on-demand runs.
"""

from __future__ import annotations

import logging
from apscheduler.schedulers.background import BackgroundScheduler

from ibm_bob_hackathon_1012.config import settings
from ibm_bob_hackathon_1012.collectors import arxiv, news, hackernews

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def _run_all_collectors() -> None:
    """Run all three collectors sequentially. Errors in one do not stop the others."""
    logger.info("Scheduler: starting collection run")

    for collector, name in [
        (arxiv,       "arXiv"),
        (news,        "NewsAPI"),
        (hackernews,  "HackerNews"),
    ]:
        try:
            added = collector.fetch_and_insert()
            logger.info("Scheduler: %s added %d articles", name, len(added))
        except Exception as exc:
            logger.error("Scheduler: %s collector failed: %s", name, exc)

    logger.info("Scheduler: collection run complete")


def start() -> None:
    """Start the background scheduler. Safe to call multiple times — no-op if already running."""
    global _scheduler
    if _scheduler and _scheduler.running:
        return

    _scheduler = BackgroundScheduler()
    _scheduler.add_job(
        _run_all_collectors,
        trigger="interval",
        hours=settings.refresh_interval_hours,
        id="collect_all",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info(
        "Scheduler started — collecting every %d hour(s)",
        settings.refresh_interval_hours,
    )


def stop() -> None:
    """Gracefully shut down the scheduler. Called from FastAPI lifespan on shutdown."""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")


def run_now() -> None:
    """Trigger an immediate collection run outside the schedule (used by POST /api/refresh)."""
    logger.info("Manual refresh triggered")
    _run_all_collectors()
