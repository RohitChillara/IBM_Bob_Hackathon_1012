"""
HackerNews collector — fetches recent Agentic AI posts via the Algolia HN Search API.
Owner: Rohit

No API key required. Free and unlimited.

Usage (seed the DB manually):
    uv run python -m ibm_bob_hackathon_1012.collectors.hackernews
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta

import httpx

from ibm_bob_hackathon_1012.extraction.chain import extract_insight
from ibm_bob_hackathon_1012.models import Article
from ibm_bob_hackathon_1012.storage.db import article_exists, init_db, insert_article

logger = logging.getLogger(__name__)

_HN_API_URL    = "https://hn.algolia.com/api/v1/search"
_DEFAULT_QUERY = "agentic AI OR autonomous agents OR LLM agents"
_DEFAULT_MAX   = 50


def fetch_and_insert(query: str = _DEFAULT_QUERY, max_results: int = _DEFAULT_MAX) -> list[str]:
    """
    Fetch up to `max_results` HackerNews stories matching `query` via the Algolia
    search API, run LLM extraction on each, and insert new ones into DuckDB.

    Returns a list of titles successfully added.
    """
    max_results  = min(max_results, 100)
    num_pages    = (max_results + 19) // 20   # Algolia returns 20 hits per page
    since_ts     = int((datetime.now(timezone.utc) - timedelta(days=30)).timestamp())

    added: list[str] = []

    for page in range(num_pages):
        params = {
            "query":           query,
            "tags":            "story",
            "numericFilters":  f"created_at_i>{since_ts}",
            "hitsPerPage":     20,
            "page":            page,
        }

        logger.info("Fetching HN page %d: query=%r", page, query)
        try:
            resp = httpx.get(_HN_API_URL, params=params, timeout=15.0)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            logger.error("HackerNews request failed (page %d): %s", page, exc)
            break

        hits = resp.json().get("hits", [])
        if not hits:
            break

        logger.info("HN page %d returned %d hits", page, len(hits))

        for hit in hits:
            title      = (hit.get("title") or "").strip()
            story_text = (hit.get("story_text") or "").strip()
            url        = (hit.get("url") or "").strip()
            object_id  = hit.get("objectID", "")

            # Some HN posts have no external URL — use the HN item URL as fallback
            if not url:
                url = f"https://news.ycombinator.com/item?id={object_id}"
            if not title:
                continue
            if article_exists(url):
                logger.debug("Skipping duplicate: %s", url)
                continue

            created_at_i = hit.get("created_at_i")
            if created_at_i:
                published_at = datetime.fromtimestamp(created_at_i, tz=timezone.utc)
            else:
                published_at = datetime.now(timezone.utc)

            raw_text = title
            if story_text:
                raw_text += f"\n\n{story_text}"

            article = Article(
                source="hackernews",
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

            if len(added) >= max_results:
                break

        if len(added) >= max_results:
            break

    logger.info("Done — %d new articles inserted", len(added))
    return added


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    init_db()
    titles = fetch_and_insert()
    print(f"\n✅ Inserted {len(titles)} articles")
    for t in titles:
        print(f"  · {t[:100]}")
