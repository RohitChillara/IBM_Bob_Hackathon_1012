#!/usr/bin/env python
"""
Agentic AI Trends — MCP Server
Exposes the 4 research tools over the Model Context Protocol (stdio transport).

Run standalone (for testing):
    uv run python -m ibm_bob_hackathon_1012.mcp_server.server

The FastAPI agent spawns this as a subprocess via langchain-mcp.

Tools exposed:
  - search_arxiv     : fetch + extract + insert fresh arXiv papers
  - query_papers     : retrieve stored papers from DuckDB by topic
  - query_trends     : retrieve weekly topic frequency counts from DuckDB
  - query_mentions   : retrieve top mentioned entities from DuckDB
  - query_domains    : paper counts grouped by domain + subdomain
  - summarise_data   : LLM plain-English summary of DB stats
"""

import asyncio
import json
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import httpx

# Ensure the package is importable when run as __main__
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent, CallToolResult
from pydantic import BaseModel

from ibm_bob_hackathon_1012.storage.db import init_db
from ibm_bob_hackathon_1012.storage.queries import (
    get_papers_json,
    get_trends_json,
    get_mentions_json,
    get_domains_json,
    get_summarise_data,
)

# ---------------------------------------------------------------------------
# Tool input schemas (Pydantic, converted to JSON Schema for MCP)
# ---------------------------------------------------------------------------

class SearchArxivInput(BaseModel):
    query: str
    max_results: int = 3

class QueryPapersInput(BaseModel):
    topic: str = ""
    limit: int = 10

class QueryTrendsInput(BaseModel):
    topic: str = ""

class QueryMentionsInput(BaseModel):
    entity_type: str = ""
    limit: int = 15

class QueryDomainsInput(BaseModel):
    domain: str = ""

class SummariseDataInput(BaseModel):
    context: str = ""
    date_range_days: int = 7

# ---------------------------------------------------------------------------
# Tool implementations (pure Python, no LangChain dependency here)
# ---------------------------------------------------------------------------

_ARXIV_API = "https://export.arxiv.org/api/query"
_ARXIV_NS  = {
    "atom":   "http://www.w3.org/2005/Atom",
    "arxiv":  "http://arxiv.org/schemas/atom",
}


async def _search_arxiv(query: str, max_results: int = 10) -> str:
    max_results = min(max_results, 25)
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(_ARXIV_API, params=params)
            resp.raise_for_status()
    except httpx.HTTPError as e:
        return json.dumps({"error": f"arXiv request failed: {e}"})

    # Issue 3: guard against non-XML responses (rate-limit pages, HTML errors, etc.)
    try:
        root = ET.fromstring(resp.text)
    except ET.ParseError as e:
        return json.dumps({"error": f"arXiv response could not be parsed: {e}"})

    entries = root.findall("atom:entry", _ARXIV_NS)

    # Lazy imports to avoid circular dependency at module level
    from ibm_bob_hackathon_1012.extraction.chain import extract_insight
    from ibm_bob_hackathon_1012.storage.db import insert_article, article_exists
    from ibm_bob_hackathon_1012.models import Article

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

        if not title or not url:
            continue

        # Issue 1: article_exists is synchronous DuckDB I/O — run off the event loop
        if await asyncio.to_thread(article_exists, url):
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

        # Issue 1: extract_insight is a synchronous LLM HTTP call — run off the event loop
        article.insight = await asyncio.to_thread(extract_insight, article)
        if article.insight is None:
            continue

        # Issue 2: only guard insert_article; unexpected errors now surface instead of
        # being silently swallowed by a bare except Exception
        try:
            insert_article(article)
        except Exception as e:
            return json.dumps({"error": f"Database insert failed: {e}"})

        added.append({"title": title, "url": url})

    return json.dumps({"added": added, "count": len(added)})


def _query_papers(topic: str = "", limit: int = 10) -> str:
    # Delegates to shared query layer — same data as the dashboard
    return get_papers_json(topic=topic, limit=limit)


def _query_trends(topic: str = "") -> str:
    # Delegates to shared query layer — same data as the dashboard
    return get_trends_json(topic=topic)


def _query_mentions(entity_type: str = "", limit: int = 15) -> str:
    # Delegates to shared query layer — same data as the dashboard
    return get_mentions_json(entity_type=entity_type, limit=limit)


def _query_domains(domain: str = "") -> str:
    # Delegates to shared query layer — same data as the dashboard
    return get_domains_json(domain=domain)


def _summarise_data(context: str = "", date_range_days: int = 7) -> str:
    from ibm_bob_hackathon_1012.config import settings
    from langchain.chat_models import init_chat_model
    from langchain_core.messages import HumanMessage

    data = get_summarise_data(context=context, date_range_days=date_range_days)
    if data["total_papers"] == 0:
        return json.dumps({"summary": "No data found. Try refreshing first.", "data_points": data})

    context_clause = f" in the {context.replace('_', ' ')} domain" if context else ""
    prompt = (
        f"You are a business analyst. Summarise these Agentic AI stats from the past "
        f"{date_range_days} days{context_clause} in 2-3 plain-English sentences: "
        f"Total articles: {data['total_papers']}, "
        f"Most active domain: {data['top_domain'].replace('_', ' ').title()}, "
        f"Most active sub-area: {data['top_subdomain'].replace('_', ' ').title()}, "
        f"Average sentiment: {data['avg_sentiment']}. Focus on what is notable."
    )
    try:
        llm = init_chat_model(
            settings.llm_model,
            model_provider=settings.llm_provider,
            temperature=0.3,
        )
        # Synchronous call — this function is called from a thread via asyncio.to_thread
        response = llm.invoke([HumanMessage(content=prompt)])
        summary = response.content if hasattr(response, "content") else str(response)
    except Exception as e:
        summary = f"Summary unavailable: {e}"

    return json.dumps({"summary": summary, "data_points": data})


# ---------------------------------------------------------------------------
# MCP Server definition
# ---------------------------------------------------------------------------

TOOLS: list[Tool] = [
    Tool(
        name="search_arxiv",
        description=(
            "Search arXiv for papers matching a query, extract insights with the LLM, "
            "and store them in the database. Returns newly added paper titles and URLs. "
            "Use when the user asks about a topic that may have recent papers not yet in the DB."
        ),
        inputSchema=SearchArxivInput.model_json_schema(),
    ),
    Tool(
        name="query_papers",
        description=(
            "Query the database for papers matching a given topic label. "
            "Returns a JSON list of papers with title, URL, summary, and sentiment. "
            "Valid topics: agent_frameworks, multi_agent_systems, tool_use, "
            "planning_and_reasoning, memory_and_context, autonomous_coding, "
            "ai_safety_alignment, benchmarks_evals, industry_applications, other."
        ),
        inputSchema=QueryPapersInput.model_json_schema(),
    ),
    Tool(
        name="query_trends",
        description=(
            "Query weekly mention counts for one or all Agentic AI topics. "
            "Returns date labels and per-topic counts. "
            "Use when the user asks about trends, growth, or frequency over time."
        ),
        inputSchema=QueryTrendsInput.model_json_schema(),
    ),
    Tool(
        name="query_mentions",
        description=(
            "Query the top mentioned entities (frameworks, organisations, researchers, concepts). "
            "Returns a ranked list with mention counts. "
            "Use when asked 'what frameworks are most discussed?' or similar."
        ),
        inputSchema=QueryMentionsInput.model_json_schema(),
    ),
    Tool(
        name="query_domains",
        description=(
            "Query paper counts grouped by application domain and subdomain. "
            "Returns a breakdown showing which industries (healthcare, finance, software_engineering, etc.) "
            "are most represented in the data. "
            "Use when asked 'which industries are most discussed?' or domain-specific questions."
        ),
        inputSchema=QueryDomainsInput.model_json_schema(),
    ),
    Tool(
        name="summarise_data",
        description=(
            "Generate a plain-English summary of current Agentic AI trends from the database. "
            "Optionally scoped to a specific domain and time window. "
            "Use when the user asks for an overview, summary, or 'what is happening' style question."
        ),
        inputSchema=SummariseDataInput.model_json_schema(),
    ),
]


async def handle_call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Dispatch tool calls to the appropriate implementation."""
    try:
        if name == "search_arxiv":
            result = await _search_arxiv(
                query=arguments.get("query", ""),
                max_results=arguments.get("max_results", 10),
            )
        elif name == "query_papers":
            result = await asyncio.to_thread(
                _query_papers,
                topic=arguments.get("topic", ""),
                limit=arguments.get("limit", 10),
            )
        elif name == "query_trends":
            result = await asyncio.to_thread(
                _query_trends, topic=arguments.get("topic", "")
            )
        elif name == "query_mentions":
            result = await asyncio.to_thread(
                _query_mentions,
                entity_type=arguments.get("entity_type", ""),
                limit=arguments.get("limit", 15),
            )
        elif name == "query_domains":
            result = await asyncio.to_thread(
                _query_domains, domain=arguments.get("domain", "")
            )
        elif name == "summarise_data":
            # _summarise_data makes a synchronous LLM call — run off the event loop
            result = await asyncio.to_thread(
                _summarise_data,
                context=arguments.get("context", ""),
                date_range_days=arguments.get("date_range_days", 7),
            )
        else:
            result = json.dumps({"error": f"Unknown tool: {name}"})
    except Exception as e:
        return [TextContent(type="text", text=json.dumps({"error": str(e)}))]

    return [TextContent(type="text", text=result)]


async def main():
    # Ensure DB is initialised before serving any tool calls
    init_db()

    server = Server("agentic-ai-trends")

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        return TOOLS

    @server.call_tool()
    async def call_tool(name: str, arguments: dict) -> list[TextContent]:
        return await handle_call_tool(name, arguments)

    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
