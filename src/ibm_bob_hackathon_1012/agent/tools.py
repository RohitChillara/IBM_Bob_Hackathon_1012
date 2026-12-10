"""
LangChain tools for the chat assistant agent.
Owner: Narasimha

Each tool is a @tool-decorated function the ReAct agent can call.
Tools bridge the agent to two data sources:
  1. Live arXiv (fetch → extract → insert fresh papers)
  2. DuckDB   (query already-stored structured data)
"""

from __future__ import annotations

import json
import httpx
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from langchain_core.tools import tool

from ibm_bob_hackathon_1012.storage.db import get_connection

# arXiv namespace used in Atom feed
_ARXIV_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}
_ARXIV_API = "http://export.arxiv.org/api/query"


# ---------------------------------------------------------------------------
# Tool 1 — search_arxiv
# Fetches fresh papers from arXiv, runs extraction, inserts into DB.
# ---------------------------------------------------------------------------

@tool
def search_arxiv(query: str, max_results: int = 10) -> str:
    """
    Search arXiv for papers matching the query, extract insights with the LLM,
    and store them in the database. Returns a JSON list of newly added paper titles and URLs.

    Use this when the user asks about a topic that may have recent papers not yet in the DB.

    Args:
        query: Free-text search query (e.g. "multi-agent planning benchmark").
        max_results: Maximum number of papers to fetch (default 10, max 25).
    """
    # Lazy import to avoid circular dependency with extraction chain
    from ibm_bob_hackathon_1012.extraction.chain import extract_insight
    from ibm_bob_hackathon_1012.storage.db import insert_article, article_exists
    from ibm_bob_hackathon_1012.models import Article

    max_results = min(max_results, 25)
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }

    try:
        resp = httpx.get(_ARXIV_API, params=params, timeout=15.0)
        resp.raise_for_status()
    except httpx.HTTPError as e:
        return json.dumps({"error": f"arXiv request failed: {e}"})

    root = ET.fromstring(resp.text)
    entries = root.findall("atom:entry", _ARXIV_NS)

    added = []
    for entry in entries:
        title = (entry.findtext("atom:title", "", _ARXIV_NS) or "").strip().replace("\n", " ")
        abstract = (entry.findtext("atom:summary", "", _ARXIV_NS) or "").strip()
        url = ""
        for link in entry.findall("atom:link", _ARXIV_NS):
            if link.attrib.get("type") == "text/html":
                url = link.attrib.get("href", "")
                break
        published_str = entry.findtext("atom:published", "", _ARXIV_NS) or ""

        if not title or not url or article_exists(url):
            continue

        try:
            published_at = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
        except ValueError:
            published_at = datetime.now(timezone.utc)

        raw_text = f"{title}\n\n{abstract}"
        article = Article(
            source="arxiv",
            title=title,
            url=url,
            published_at=published_at,
            raw_text=raw_text,
        )

        try:
            article.insight = extract_insight(article)
            if article.insight is None:
                continue
            insert_article(article)
            added.append({"title": title, "url": url})
        except Exception:
            # Skip articles where extraction or insert fails
            continue

    return json.dumps({"added": added, "count": len(added)})


# ---------------------------------------------------------------------------
# Tool 2 — query_papers
# Retrieves stored papers from DuckDB filtered by topic.
# ---------------------------------------------------------------------------

@tool
def query_papers(topic: str = "", limit: int = 10) -> str:
    """
    Query the database for papers matching a given topic label.
    Returns a JSON list of papers with title, URL, summary, and sentiment.

    Use this when the user wants to see papers on a specific Agentic AI sub-topic.

    Valid topic labels:
        agent_frameworks, multi_agent_systems, tool_use, planning_and_reasoning,
        memory_and_context, autonomous_coding, ai_safety_alignment,
        benchmarks_evals, industry_applications, other

    Args:
        topic: Topic label to filter by. Leave empty to return most recent papers across all topics.
        limit: Max number of papers to return (default 10).
    """
    limit = min(limit, 25)

    with get_connection() as conn:
        if topic:
            rows = conn.execute(
                """
                SELECT a.title, a.url,
                       strftime(a.published_at, '%Y-%m-%d') AS published_at,
                       i.summary, i.sentiment
                FROM articles a
                JOIN article_insights i ON i.article_id = a.id
                JOIN article_topics   t ON t.article_id = a.id
                WHERE t.topic = ?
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
                       i.summary, i.sentiment
                FROM articles a
                JOIN article_insights i ON i.article_id = a.id
                ORDER BY a.published_at DESC
                LIMIT ?
                """,
                [limit],
            ).fetchall()

    papers = [
        {"title": r[0], "url": r[1], "published_at": r[2], "summary": r[3], "sentiment": r[4]}
        for r in rows
    ]
    return json.dumps({"papers": papers, "count": len(papers)})


# ---------------------------------------------------------------------------
# Tool 3 — query_trends
# Returns weekly topic frequency counts from DuckDB.
# ---------------------------------------------------------------------------

@tool
def query_trends(topic: str = "") -> str:
    """
    Query weekly mention counts for one or all Agentic AI topics.
    Returns a JSON object with date labels and per-topic counts.

    Use this when the user asks about trends, growth, or frequency over time.

    Args:
        topic: Specific topic label to filter by. Leave empty to return all topics.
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
            result = {"topic": topic, "weekly_counts": [{"week": r[0], "count": r[1]} for r in rows]}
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
                """,
            ).fetchall()
            # Group by topic
            topics: dict[str, list] = {}
            for r in rows:
                topics.setdefault(r[0], []).append({"week": r[1], "count": r[2]})
            result = {"all_topics": topics}

    return json.dumps(result)


# ---------------------------------------------------------------------------
# Tool 4 — query_mentions
# Returns the most-mentioned entities from DuckDB.
# ---------------------------------------------------------------------------

@tool
def query_mentions(entity_type: str = "", limit: int = 15) -> str:
    """
    Query the top mentioned entities (frameworks, organisations, researchers, concepts).
    Returns a ranked JSON list of entities with mention counts.

    Use this when the user asks "what frameworks are most discussed?" or similar.

    Args:
        entity_type: Filter by type — FRAMEWORK | ORGANISATION | RESEARCHER | CONCEPT.
                     Leave empty to return all types.
        limit: Max number of entities to return (default 15).
    """
    limit = min(limit, 50)

    with get_connection() as conn:
        if entity_type:
            rows = conn.execute(
                """
                SELECT entity, COUNT(*) AS cnt
                FROM mentions
                WHERE entity_type = ?
                GROUP BY entity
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

    mentions = [{"entity": r[0], "entity_type": r[1] if len(r) > 2 else entity_type, "count": r[-1]} for r in rows]
    return json.dumps({"mentions": mentions, "count": len(mentions)})


# ---------------------------------------------------------------------------
# Tool 5 — query_domains
# Returns paper counts grouped by domain and subdomain.
# ---------------------------------------------------------------------------

@tool
def query_domains(domain: str = "") -> str:
    """
    Query paper counts grouped by application domain and subdomain.
    Returns a JSON breakdown of how many papers fall into each domain.

    Use this when the user asks "which industries are most discussed?" or
    "how many papers are about healthcare?" or similar domain questions.

    Args:
        domain: Optional domain label to filter to a single domain's subdomains.
                Leave empty to return all domains.
    """
    from ibm_bob_hackathon_1012.storage.queries import get_domains_json
    return get_domains_json(domain=domain)


# ---------------------------------------------------------------------------
# Tool 6 — summarise_data
# Pulls DB stats and asks the LLM to narrate them in plain English.
# ---------------------------------------------------------------------------

@tool
def summarise_data(context: str = "", date_range_days: int = 7) -> str:
    """
    Generate a plain-English summary of current Agentic AI trends from the database.

    Pulls aggregate statistics (paper counts, top domain, sentiment) for the
    specified context and time window, then asks the LLM to narrate them
    as a 2-3 sentence business-readable paragraph.

    Use this when the user asks for a summary, overview, or "what's happening"
    style question.

    Args:
        context: Optional domain label (e.g. "software_engineering") to scope
                 the summary. Leave empty for all domains.
        date_range_days: Number of past days to include (default 7, max 90).
    """
    from ibm_bob_hackathon_1012.storage.queries import get_summarise_data
    from ibm_bob_hackathon_1012.config import settings
    from pydantic import SecretStr
    from langchain_groq import ChatGroq
    from langchain_core.messages import HumanMessage

    data = get_summarise_data(context=context, date_range_days=date_range_days)

    if data["total_papers"] == 0:
        return json.dumps({"summary": "No data found for the selected filters. Try refreshing first."})

    context_clause = f" in the {context.replace('_', ' ')} domain" if context else ""
    prompt = (
        f"You are a business analyst. Summarise these Agentic AI stats from the past "
        f"{date_range_days} days{context_clause} in 2-3 plain-English sentences for a business reader: "
        f"Total articles: {data['total_papers']}, "
        f"Most active domain: {data['top_domain'].replace('_', ' ').title()}, "
        f"Most active sub-area: {data['top_subdomain'].replace('_', ' ').title()}, "
        f"Average sentiment: {data['avg_sentiment']} (-1 negative, +1 positive). "
        f"Focus on what is notable. Do not repeat the raw numbers verbatim."
    )

    try:
        llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0.3,
            api_key=SecretStr(settings.groq_api_key),
        )
        response = llm.invoke([HumanMessage(content=prompt)])
        summary = response.content if hasattr(response, "content") else str(response)
    except Exception as e:
        summary = f"Summary unavailable: {e}"

    return json.dumps({"summary": summary, "data_points": data})


# Collect all tools for export to the agent
ALL_TOOLS = [search_arxiv, query_papers, query_trends, query_mentions, query_domains, summarise_data]
