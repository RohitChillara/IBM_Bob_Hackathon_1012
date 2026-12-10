"""
NewsAPI collector — fetches recent Agentic AI news articles, extracts insights, inserts into DuckDB.
Owner: Rohit

Requires NEWS_API_KEY in .env (free tier: 100 req/day).
Falls back gracefully if the key is missing — returns [] with a warning.

Usage (seed the DB manually):
    uv run python -m ibm_bob_hackathon_1012.collectors.news
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta

import httpx

from ibm_bob_hackathon_1012.config import settings
from ibm_bob_hackathon_1012.extraction.chain import extract_insight
from ibm_bob_hackathon_1012.models import Article
from ibm_bob_hackathon_1012.storage.db import article_exists, init_db, insert_article

logger = logging.getLogger(__name__)

_NEWS_API_URL  = "https://newsapi.org/v2/everything"
_DEFAULT_QUERY = '"agentic AI" OR "AI agents" OR "autonomous agents"'
_DEFAULT_MAX   = 50


def fetch_and_insert(query: str = _DEFAULT_QUERY, max_results: int = _DEFAULT_MAX) -> list[str]:
    """
    Fetch up to `max_results` articles from NewsAPI matching `query`, run LLM
    extraction on each, and insert new ones into DuckDB.

    Returns a list of titles successfully added.
    Skips silently if NEWS_API_KEY is not configured.
    """
    if not settings.news_api_key:
        logger.warning("NEWS_API_KEY not set — skipping NewsAPI collector")
        return []

    max_results = min(max_results, 100)
    from_date   = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%d")

    params = {
        "q":        query,
        "from":     from_date,
        "sortBy":   "publishedAt",
        "pageSize": max_results,
        "language": "en",
        "apiKey":   settings.news_api_key,
    }

    logger.info("Fetching NewsAPI articles: query=%r max=%d", query, max_results)
    try:
        resp = httpx.get(_NEWS_API_URL, params=params, timeout=20.0)
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        logger.error("NewsAPI request failed: %s", exc)
        return []

    data     = resp.json()
    articles = data.get("articles", [])
    logger.info("NewsAPI returned %d articles", len(articles))

    added: list[str] = []

    for item in articles:
        title       = (item.get("title") or "").strip()
        description = (item.get("description") or "").strip()
        content     = (item.get("content") or "").strip()
        url         = (item.get("url") or "").strip()
        published_str = item.get("publishedAt") or ""

        if not title or not url:
            continue
        if article_exists(url):
            logger.debug("Skipping duplicate: %s", url)
            continue

        # Compose raw_text: title + description + partial content (NewsAPI truncates at 200 chars)
        raw_text = title
        if description:
            raw_text += f"\n\n{description}"
        if content and content not in description:
            raw_text += f"\n\n{content}"

        try:
            published_at = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
        except ValueError:
            published_at = datetime.now(timezone.utc)

        article = Article(
            source="newsapi",
            title=title,
            url=url,
            published_at=published_at,
            raw_text=raw_text,
        )

        insight = extract_insight(article)
        if insight is None:
            logger.warning("Extraction failed, skipping: %s", title[:80])
            continue

        article.insight = insight
        insert_article(article)
        added.append(title)
        logger.info("Inserted: %s", title[:80])

    logger.info("Done — %d new articles inserted", len(added))
    return added


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    init_db()
    titles = fetch_and_insert()
    print(f"\n✅ Inserted {len(titles)} articles")
    for t in titles:
        print(f"  · {t[:100]}")
