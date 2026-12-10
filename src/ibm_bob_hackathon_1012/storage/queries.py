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

def get_trends(granularity: str = "day") -> TrendsResponse:
    """
    Return topic mention counts over time, grouped by day (default) or week.
    Returns empty labels/datasets when the DB has no data.
    """
    # Use day-level grouping by default so single-session data still shows a
    # meaningful x-axis. Format labels as "Dec 09, 2026" for readability.
    if granularity == "week":
        date_fmt = "%Y-%W"
        label_fmt = "%Y-%W"
    else:
        date_fmt = "%Y-%m-%d"
        label_fmt = "%b %d, %Y"

    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT t.topic,
                   strftime(a.published_at, '{date_fmt}') AS period,
                   ANY_VALUE(strftime(a.published_at, '{label_fmt}')) AS label,
                   COUNT(*) AS cnt
            FROM article_topics t
            JOIN articles a ON a.id = t.article_id
            GROUP BY t.topic, period
            ORDER BY period
            """
        ).fetchall()

    if not rows:
        return TrendsResponse(labels=[], datasets=[])

    # Build ordered period list preserving sort order; map period key → display label
    seen: dict[str, str] = {}  # period_key → display_label, insertion-ordered
    for topic, period_key, display_label, cnt in rows:
        if period_key not in seen:
            seen[period_key] = display_label
    all_periods: list[str] = list(seen.keys())         # sort keys (already ordered)
    all_labels:  list[str] = [seen[p] for p in all_periods]  # human-readable labels

    # Group counts by topic
    topic_counts: dict[str, dict[str, int]] = {}
    for topic, period_key, display_label, cnt in rows:
        topic_counts.setdefault(topic, {})[period_key] = cnt

    datasets = [
        TopicDataset(
            topic=topic,
            counts=[period_map.get(p, 0) for p in all_periods],
        )
        for topic, period_map in sorted(topic_counts.items())
    ]

    return TrendsResponse(labels=all_labels, datasets=datasets)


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


def get_papers(topic: str = "", domain: str = "", subdomain: str = "", limit: int = 20) -> PapersResponse:
    """
    Return the latest papers with LLM summaries, optionally filtered by topic, domain, and/or subdomain.
    Returns empty list when the DB has no data.
    """
    limit = min(limit, 100)

    # Build WHERE clause dynamically
    conditions = []
    params: list = []
    if topic:
        conditions.append("t.topic = ?")
        params.append(topic)
    if domain:
        conditions.append("i.domain = ?")
        params.append(domain)
    if subdomain:
        conditions.append("i.subdomain = ?")
        params.append(subdomain)
    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    params.append(limit)

    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT a.title, a.url,
                   strftime(a.published_at, '%Y-%m-%d') AS published_at,
                   i.summary, i.sentiment,
                   list(t.topic) AS topics,
                   i.domain, i.subdomain, a.source
            FROM articles a
            JOIN article_insights i ON i.article_id = a.id
            JOIN article_topics   t ON t.article_id = a.id
            {where}
            GROUP BY a.id, a.title, a.url, a.published_at, i.summary,
                     i.sentiment, i.domain, i.subdomain, a.source
            ORDER BY a.published_at DESC
            LIMIT ?
            """,
            params,
        ).fetchall()

    def _to_list(value) -> list:
        """Coerce a DuckDB list() aggregate to a Python list regardless of return type."""
        if isinstance(value, list):
            return value
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
                return parsed if isinstance(parsed, list) else []
            except (json.JSONDecodeError, TypeError):
                return []
        return []

    papers = [
        PaperItem(
            title=r[0],
            url=r[1],
            published_at=r[2],
            summary=r[3],
            sentiment=r[4],
            topics=_to_list(r[5]),
            domain=r[6] or "other",
            subdomain=r[7] or "other",
            source=r[8] or "arxiv",
        )
        for r in rows
    ]
    return PapersResponse(papers=papers)


def get_papers_json(topic: str = "", domain: str = "", subdomain: str = "", limit: int = 10) -> str:
    """
    Return papers as a raw JSON string — used by the MCP query_papers tool.
    """
    response = get_papers(topic=topic, domain=domain, subdomain=subdomain, limit=limit)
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


def get_domains():
    """
    Return paper counts grouped by domain and subdomain.
    Returns empty list when the DB has no data.
    """
    from ibm_bob_hackathon_1012.models import DomainsResponse, DomainCount, SubdomainCount

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT domain, subdomain, COUNT(*) AS cnt
            FROM article_insights
            GROUP BY domain, subdomain
            ORDER BY domain, cnt DESC
            """
        ).fetchall()

    if not rows:
        return DomainsResponse(domains=[])

    # Aggregate: domain → {subdomain: count, ...}
    domain_map: dict[str, dict[str, int]] = {}
    for domain, subdomain, cnt in rows:
        domain_map.setdefault(domain, {})[subdomain] = cnt

    domains = [
        DomainCount(
            domain=domain,
            count=sum(subs.values()),
            subdomains=[
                SubdomainCount(subdomain=sd, count=c)
                for sd, c in sorted(subs.items(), key=lambda x: -x[1])
            ],
        )
        for domain, subs in sorted(domain_map.items(), key=lambda x: -sum(x[1].values()))
    ]
    return DomainsResponse(domains=domains)


def get_domains_json(domain: str = "") -> str:
    """
    Return domain breakdown as a raw JSON string — used by the MCP query_domains tool.
    """
    response = get_domains()
    if domain:
        filtered = [d for d in response.domains if d.domain == domain]
        return json.dumps({
            "domains": [d.model_dump() for d in filtered],
            "count": len(filtered),
        })
    return json.dumps({
        "domains": [d.model_dump() for d in response.domains],
        "count": len(response.domains),
    })


def get_sentiment():
    """
    Return rolling weekly average sentiment per topic.
    Returns empty labels/datasets when the DB has no data.
    """
    from ibm_bob_hackathon_1012.models import SentimentResponse, SentimentDataset

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT t.topic,
                   strftime(a.published_at, '%Y-%W') AS week,
                   AVG(i.sentiment) AS avg_sentiment
            FROM article_topics t
            JOIN articles a ON a.id = t.article_id
            JOIN article_insights i ON i.article_id = a.id
            GROUP BY t.topic, week
            ORDER BY week
            """
        ).fetchall()

    if not rows:
        return SentimentResponse(labels=[], datasets=[])

    all_weeks: list[str] = sorted({r[1] for r in rows})

    topic_sentiments: dict[str, dict[str, float]] = {}
    for topic, week, avg in rows:
        topic_sentiments.setdefault(topic, {})[week] = round(avg, 4)

    datasets = [
        SentimentDataset(
            topic=topic,
            sentiments=[week_map.get(w, 0.0) for w in all_weeks],
        )
        for topic, week_map in sorted(topic_sentiments.items())
    ]
    return SentimentResponse(labels=all_weeks, datasets=datasets)


def get_summarise_data(context: str = "", date_range_days: int = 7) -> dict:
    """
    Pull aggregate stats from DuckDB for the summarise endpoint.
    Returns a dict with total_papers, top_domain, top_subdomain, avg_sentiment.
    """
    # Build a fixed param list; each conn.execute gets its own copy
    # date_range_days is an int validated by Pydantic (ge=1, le=90) — safe to cast
    days = int(date_range_days)
    base_params: list = []
    conditions = []

    if context:
        conditions.append("i.domain = ?")
        base_params.append(context)

    conditions.append("a.published_at >= current_timestamp - INTERVAL (?) DAY")
    base_params.append(days)
    where = "WHERE " + " AND ".join(conditions)

    with get_connection() as conn:
        total_row = conn.execute(
            f"SELECT COUNT(*) FROM articles a JOIN article_insights i ON i.article_id = a.id {where}",
            list(base_params),
        ).fetchone()
        total = total_row[0] if total_row else 0

        avg_row = conn.execute(
            f"SELECT AVG(i.sentiment) FROM article_insights i JOIN articles a ON a.id = i.article_id {where}",
            list(base_params),
        ).fetchone()
        avg_sentiment = round((avg_row[0] if avg_row else None) or 0.0, 4)

        domain_row = conn.execute(
            f"""
            SELECT i.domain, COUNT(*) AS cnt
            FROM article_insights i JOIN articles a ON a.id = i.article_id {where}
            GROUP BY i.domain ORDER BY cnt DESC LIMIT 1
            """,
            list(base_params),
        ).fetchone()
        top_domain = domain_row[0] if domain_row else "other"

        subdomain_row = conn.execute(
            f"""
            SELECT i.subdomain, COUNT(*) AS cnt
            FROM article_insights i JOIN articles a ON a.id = i.article_id {where}
            GROUP BY i.subdomain ORDER BY cnt DESC LIMIT 1
            """,
            list(base_params),
        ).fetchone()
        top_subdomain = subdomain_row[0] if subdomain_row else "other"

    return {
        "total_papers": total,
        "top_domain": top_domain,
        "top_subdomain": top_subdomain,
        "avg_sentiment": avg_sentiment,
    }
