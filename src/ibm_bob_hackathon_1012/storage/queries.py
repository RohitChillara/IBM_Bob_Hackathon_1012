"""
Shared analytics query functions — single source of truth for all DuckDB reads.

Used by BOTH:
  - api/trends.py, api/papers.py  (REST endpoints → dashboard)
  - mcp_server/server.py          (MCP tools → chat assistant)

Narasimha: replace the mock implementations below with real DuckDB queries
after the H+2:00 integration merge. Only this file needs to change — both
surfaces update automatically.
"""

from __future__ import annotations

import json
from ibm_bob_hackathon_1012.models import TrendsResponse, TopicDataset, PapersResponse, PaperItem
from ibm_bob_hackathon_1012.storage.db import get_connection

# ---------------------------------------------------------------------------
# MOCK DATA — replace with real queries after integration (Narasimha, H+2:00)
# ---------------------------------------------------------------------------

_MOCK_LABELS = [
    "2024-11-04", "2024-11-11", "2024-11-18", "2024-11-25",
    "2024-12-02", "2024-12-09",
]

_MOCK_DATASETS = [
    TopicDataset(topic="agent_frameworks",       counts=[4, 6, 5, 8, 11, 14]),
    TopicDataset(topic="multi_agent_systems",    counts=[2, 3, 4, 6,  8,  9]),
    TopicDataset(topic="tool_use",               counts=[1, 2, 3, 3,  5,  7]),
    TopicDataset(topic="planning_and_reasoning", counts=[3, 4, 4, 5,  6,  8]),
    TopicDataset(topic="autonomous_coding",      counts=[1, 1, 2, 4,  5,  6]),
]

_MOCK_PAPERS = [
    PaperItem(
        title="AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation",
        url="https://arxiv.org/abs/2308.08155",
        published_at="2024-12-05",
        summary="AutoGen is a framework that enables LLM applications using multi-agent conversations.",
        topics=["agent_frameworks", "multi_agent_systems"],
        sentiment=0.85,
    ),
    PaperItem(
        title="ReAct: Synergizing Reasoning and Acting in Language Models",
        url="https://arxiv.org/abs/2210.03629",
        published_at="2024-12-03",
        summary="ReAct prompts LLMs to generate both reasoning traces and task-specific actions.",
        topics=["planning_and_reasoning", "tool_use"],
        sentiment=0.78,
    ),
    PaperItem(
        title="SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering",
        url="https://arxiv.org/abs/2405.15793",
        published_at="2024-12-01",
        summary="SWE-agent introduces a specialised agent-computer interface for autonomous bug fixing.",
        topics=["autonomous_coding", "benchmarks_evals"],
        sentiment=0.90,
    ),
]

# ---------------------------------------------------------------------------
# Public query functions
# ---------------------------------------------------------------------------

def get_trends(granularity: str = "week") -> TrendsResponse:
    """
    Return topic mention counts over time, grouped by week (default) or day.

    TODO (Narasimha, H+2:00): replace mock with real DuckDB query:

        date_trunc = "week" if granularity == "week" else "day"
        rows = conn.execute(f'''
            SELECT t.topic,
                   strftime(a.published_at, '%Y-%m-%d') AS period,
                   COUNT(*) AS cnt
            FROM article_topics t
            JOIN articles a ON a.id = t.article_id
            GROUP BY t.topic, period
            ORDER BY period
        ''').fetchall()

        # Pivot: collect all unique periods as labels, then align counts per topic
        ...
        return TrendsResponse(labels=labels, datasets=datasets)
    """
    # ── MOCK ──
    return TrendsResponse(labels=_MOCK_LABELS, datasets=_MOCK_DATASETS)


def get_trends_json(topic: str = "") -> str:
    """
    Return trends as a raw JSON string — used by the MCP tool.
    Optionally filter to a single topic.

    TODO (Narasimha, H+2:00): replace mock with real DuckDB query (same as get_trends
    but filtered and returned as JSON string for the MCP tool protocol).
    """
    # ── MOCK ──
    if topic:
        ds = next((d for d in _MOCK_DATASETS if d.topic == topic), None)
        if ds:
            result = {
                "topic": topic,
                "weekly_counts": [
                    {"week": lbl, "count": cnt}
                    for lbl, cnt in zip(_MOCK_LABELS, ds.counts)
                ],
            }
        else:
            result = {"topic": topic, "weekly_counts": []}
    else:
        all_topics = {}
        for ds in _MOCK_DATASETS:
            all_topics[ds.topic] = [
                {"week": lbl, "count": cnt}
                for lbl, cnt in zip(_MOCK_LABELS, ds.counts)
            ]
        result = {"all_topics": all_topics}

    return json.dumps(result)


def get_papers(topic: str = "", limit: int = 20) -> PapersResponse:
    """
    Return the latest papers with LLM summaries, optionally filtered by topic.

    TODO (Narasimha, H+2:00): replace mock with real DuckDB query:

        rows = conn.execute('''
            SELECT a.title, a.url,
                   strftime(a.published_at, '%Y-%m-%d') AS published_at,
                   i.summary, i.sentiment,
                   list(t.topic) AS topics
            FROM articles a
            JOIN article_insights i ON i.article_id = a.id
            JOIN article_topics   t ON t.article_id = a.id
            {where_clause}
            GROUP BY a.id, a.title, a.url, a.published_at, i.summary, i.sentiment
            ORDER BY a.published_at DESC
            LIMIT ?
        ''', params).fetchall()

        papers = [PaperItem(title=r[0], url=r[1], ...) for r in rows]
        return PapersResponse(papers=papers)
    """
    # ── MOCK ──
    papers = _MOCK_PAPERS
    if topic:
        papers = [p for p in papers if topic in p.topics]
    return PapersResponse(papers=papers[:limit])


def get_papers_json(topic: str = "", limit: int = 10) -> str:
    """
    Return papers as a raw JSON string — used by the MCP tool.
    """
    response = get_papers(topic=topic, limit=limit)
    return json.dumps({
        "papers": [p.model_dump() for p in response.papers],
        "count": len(response.papers),
    })


def get_mentions_json(entity_type: str = "", limit: int = 15) -> str:
    """
    Return top mentioned entities as a raw JSON string — used by the MCP tool.

    TODO (Narasimha, H+2:00): replace mock with real DuckDB query:

        rows = conn.execute('''
            SELECT entity, entity_type, COUNT(*) AS cnt
            FROM mentions
            {where_clause}
            GROUP BY entity, entity_type
            ORDER BY cnt DESC
            LIMIT ?
        ''', params).fetchall()
    """
    # ── MOCK ──
    mock_mentions = [
        {"entity": "LangChain",  "entity_type": "FRAMEWORK",    "count": 42},
        {"entity": "AutoGen",    "entity_type": "FRAMEWORK",    "count": 38},
        {"entity": "OpenAI",     "entity_type": "ORGANISATION", "count": 31},
        {"entity": "CrewAI",     "entity_type": "FRAMEWORK",    "count": 27},
        {"entity": "ReAct",      "entity_type": "CONCEPT",      "count": 25},
    ]
    if entity_type:
        mock_mentions = [m for m in mock_mentions if m["entity_type"] == entity_type.upper()]

    return json.dumps({"mentions": mock_mentions[:limit], "count": len(mock_mentions[:limit])})
