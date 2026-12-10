"""
Shared analytics query functions — single source of truth for all DuckDB reads.

Used by BOTH:
  - api/trends.py, api/papers.py  (REST endpoints → dashboard)
  - mcp_server/server.py          (MCP tools → chat assistant)
"""

from __future__ import annotations

import json
from ibm_bob_hackathon_1012.models import TrendsResponse, TopicDataset, PapersResponse, PaperItem
from ibm_bob_hackathon_1012.storage.db import get_connection

# ---------------------------------------------------------------------------
# Public query functions
# ---------------------------------------------------------------------------

def get_trends(granularity: str = "week") -> TrendsResponse:
    """
    Return topic mention counts over time, grouped by week (default) or day.
    Returns empty labels/datasets when the DB has no data.
    """
    date_fmt = "%Y-%W" if granularity == "week" else "%Y-%m-%d"

    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT t.topic,
                   strftime(a.published_at, '{date_fmt}') AS period,
                   COUNT(*) AS cnt
            FROM article_topics t
            JOIN articles a ON a.id = t.article_id
            GROUP BY t.topic, period
            ORDER BY period
            """
        ).fetchall()

    if not rows:
        return TrendsResponse(labels=[], datasets=[])

    # Collect all unique periods (sorted) as the shared x-axis labels
    all_periods: list[str] = sorted({r[1] for r in rows})

    # Group counts by topic
    topic_counts: dict[str, dict[str, int]] = {}
    for topic, period, cnt in rows:
        topic_counts.setdefault(topic, {})[period] = cnt

    datasets = [
        TopicDataset(
            topic=topic,
            counts=[period_map.get(p, 0) for p in all_periods],
        )
        for topic, period_map in sorted(topic_counts.items())
    ]

    return TrendsResponse(labels=all_periods, datasets=datasets)


def get_trends_json(topic: str = "") -> str:
    """
    Return trends as a raw JSON string — used by the MCP query_trends tool.
    Optionally filter to a single topic.
    """
    with get_connection() as conn:
        if topic:
            rows = conn.execute(
                """
                SELECT strftime(a.published_at, '%Y-%W') AS week,
                       COUNT(*) AS cnt
                FROM article_topics t
                JOIN articles a ON a.id = t.article_id
                WHERE t.topic = ?
                GROUP BY week
                ORDER BY week
                """,
                [topic],
            ).fetchall()
            result = {
                "topic": topic,
                "weekly_counts": [{"week": r[0], "count": r[1]} for r in rows],
            }
        else:
            rows = conn.execute(
                """
                SELECT t.topic,
                       strftime(a.published_at, '%Y-%W') AS week,
                       COUNT(*) AS cnt
                FROM article_topics t
                JOIN articles a ON a.id = t.article_id
                GROUP BY t.topic, week
                ORDER BY t.topic, week
                """
            ).fetchall()
            all_topics: dict[str, list] = {}
            for t, week, cnt in rows:
                all_topics.setdefault(t, []).append({"week": week, "count": cnt})
            result = {"all_topics": all_topics}

    return json.dumps(result)


def get_papers(topic: str = "", limit: int = 20) -> PapersResponse:
    """
    Return the latest papers with LLM summaries, optionally filtered by topic.
    Returns empty list when the DB has no data.
    """
    limit = min(limit, 100)

    with get_connection() as conn:
        if topic:
            rows = conn.execute(
                """
                SELECT a.title, a.url,
                       strftime(a.published_at, '%Y-%m-%d') AS published_at,
                       i.summary, i.sentiment,
                       list(t.topic) AS topics
                FROM articles a
                JOIN article_insights i ON i.article_id = a.id
                JOIN article_topics   t ON t.article_id = a.id
                WHERE t.topic = ?
                GROUP BY a.id, a.title, a.url, a.published_at, i.summary, i.sentiment
                ORDER BY a.published_at DESC
                LIMIT ?
                """,
                [topic, limit],
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT a.title, a.url,
                       strftime(a.published_at, '%Y-%m-%d') AS published_at,
                       i.summary, i.sentiment,
                       list(t.topic) AS topics
                FROM articles a
                JOIN article_insights i ON i.article_id = a.id
                JOIN article_topics   t ON t.article_id = a.id
                GROUP BY a.id, a.title, a.url, a.published_at, i.summary, i.sentiment
                ORDER BY a.published_at DESC
                LIMIT ?
                """,
                [limit],
            ).fetchall()

    papers = [
        PaperItem(
            title=r[0],
            url=r[1],
            published_at=r[2],
            summary=r[3],
            sentiment=r[4],
            topics=r[5] if isinstance(r[5], list) else [],
        )
        for r in rows
    ]
    return PapersResponse(papers=papers)


def get_papers_json(topic: str = "", limit: int = 10) -> str:
    """
    Return papers as a raw JSON string — used by the MCP query_papers tool.
    """
    response = get_papers(topic=topic, limit=limit)
    return json.dumps({
        "papers": [p.model_dump() for p in response.papers],
        "count": len(response.papers),
    })


def get_mentions_json(entity_type: str = "", limit: int = 15) -> str:
    """
    Return top mentioned entities as a raw JSON string — used by the MCP query_mentions tool.
    """
    limit = min(limit, 50)

    with get_connection() as conn:
        if entity_type:
            rows = conn.execute(
                """
                SELECT entity, entity_type, COUNT(*) AS cnt
                FROM mentions
                WHERE entity_type = ?
                GROUP BY entity, entity_type
                ORDER BY cnt DESC
                LIMIT ?
                """,
                [entity_type.upper(), limit],
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT entity, entity_type, COUNT(*) AS cnt
                FROM mentions
                GROUP BY entity, entity_type
                ORDER BY cnt DESC
                LIMIT ?
                """,
                [limit],
            ).fetchall()

    mentions = [{"entity": r[0], "entity_type": r[1], "count": r[2]} for r in rows]
    return json.dumps({"mentions": mentions, "count": len(mentions)})
