"""
arXiv collector — fetches recent Agentic AI papers, extracts insights, and inserts into DuckDB.
Owner: Rohit

Usage (seed the DB manually):
    uv run python -m ibm_bob_hackathon_1012.collectors.arxiv

The same fetch+extract+insert logic is also embedded in the MCP server's search_arxiv tool
so the chat assistant can trigger fresh fetches on demand.
"""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import httpx

from ibm_bob_hackathon_1012.extraction.chain import extract_insight
from ibm_bob_hackathon_1012.models import Article
from ibm_bob_hackathon_1012.storage.db import article_exists, init_db, insert_article

logger = logging.getLogger(__name__)

_ARXIV_API = "https://export.arxiv.org/api/query"
_ARXIV_NS = {
    "atom":  "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}

_DEFAULT_QUERY = "ti:agentic+agent OR abs:agentic+AI OR abs:autonomous+agent"
_DEFAULT_MAX   = 3


def fetch_and_insert(query: str = _DEFAULT_QUERY, max_results: int = _DEFAULT_MAX) -> list[str]:
    """
    Fetch up to `max_results` arXiv papers matching `query`, run LLM extraction
    on each, and insert new ones into DuckDB.

    Returns a list of titles that were successfully added (skips duplicates and
    extraction failures).
    """
    max_results = min(max_results, 100)
    params = {
        "search_query": query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }

    logger.info("Fetching arXiv papers: query=%r max=%d", query, max_results)
    try:
        resp = httpx.get(_ARXIV_API, params=params, timeout=20.0, follow_redirects=True)
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        logger.error("arXiv request failed: %s", exc)
        return []

    root    = ET.fromstring(resp.text)
    entries = root.findall("atom:entry", _ARXIV_NS)
    logger.info("arXiv returned %d entries", len(entries))

    added: list[str] = []

    for entry in entries:
        title    = (entry.findtext("atom:title",   "", _ARXIV_NS) or "").strip().replace("\n", " ")
        abstract = (entry.findtext("atom:summary", "", _ARXIV_NS) or "").strip()
        url      = ""
        for link in entry.findall("atom:link", _ARXIV_NS):
            if link.attrib.get("type") == "text/html":
                url = link.attrib.get("href", "")
                break

        published_str = entry.findtext("atom:published", "", _ARXIV_NS) or ""

        if not title or not url:
            continue
        if article_exists(url):
            logger.debug("Skipping duplicate: %s", url)
            continue

        try:
            published_at = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
        except ValueError:
            published_at = datetime.now(timezone.utc)

        article = Article(
            source="arxiv",
            title=title,
            url=url,
            published_at=published_at,
            raw_text=f"{title}\n\n{abstract}",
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
    print(f"\nInserted {len(titles)} articles")
    for t in titles:
        print(f"  - {t[:100]}")
