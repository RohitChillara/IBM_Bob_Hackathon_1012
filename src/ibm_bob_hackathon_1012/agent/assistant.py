"""
LangChain ReAct agent — uses MCP tools via langchain-mcp.
Owner: Narasimha

The agent spawns the MCP server as a subprocess (stdio transport),
discovers the tools it exposes, and uses them in a ReAct loop.
"""

from __future__ import annotations

import sys
import json
from pathlib import Path

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.prebuilt import create_react_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

from ibm_bob_hackathon_1012.config import settings
from ibm_bob_hackathon_1012.models import ChatMessage, ChatResponse, SourceRef

# ---------------------------------------------------------------------------
# Path to the MCP server entry point
# ---------------------------------------------------------------------------

_MCP_SERVER_PATH = str(
    Path(__file__).parent.parent / "mcp_server" / "server.py"
)

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """You are an expert research assistant specialising in Agentic AI trends.
You have access to tools that let you:
  - Search arXiv for the latest papers on any topic
  - Query a database of already-processed papers and their insights
  - Retrieve topic trend data over time
  - Find the most-mentioned entities (frameworks, organisations, researchers)

When answering:
1. Always use at least one tool to ground your answer in real data.
2. If the user asks about a topic, search for fresh papers first, then query the database.
3. Cite your sources — include paper titles and URLs in your answer.
4. Be concise but specific. Quote actual paper titles or statistics where available.
5. If the database has no data yet, tell the user to click "Refresh Data" first.

Focus exclusively on Agentic AI — autonomous agents, multi-agent systems, tool use,
planning, memory, autonomous coding, safety, benchmarks, and industry applications.
"""

# ---------------------------------------------------------------------------
# MCP client config — stdio transport, spawns server.py as a subprocess
# ---------------------------------------------------------------------------

def _mcp_server_config() -> dict:
    """Return the MultiServerMCPClient connection config for our MCP server."""
    return {
        "agentic-ai-trends": {
            "command": sys.executable,          # same Python interpreter as the app
            "args": [_MCP_SERVER_PATH],
            "transport": "stdio",
        }
    }

# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

def _to_lc_messages(history: list[ChatMessage]):
    """Convert Pydantic ChatMessage history to LangChain message objects."""
    result = []
    for msg in history:
        if msg.role == "user":
            result.append(HumanMessage(content=msg.content))
        else:
            result.append(AIMessage(content=msg.content))
    return result


def _extract_sources(messages: list) -> list[SourceRef]:
    """
    Walk the agent message list and extract paper title+URL pairs
    from tool output JSON strings.
    """
    sources: list[SourceRef] = []
    seen_urls: set[str] = set()

    for msg in messages:
        # Only look at ToolMessages (they carry tool output)
        if not hasattr(msg, "tool_call_id"):
            continue
        content = getattr(msg, "content", "")
        if not isinstance(content, str):
            continue
        try:
            data = json.loads(content)
        except (json.JSONDecodeError, TypeError):
            continue

        for item in data.get("added", []):       # search_arxiv output
            url = item.get("url", "")
            if url and url not in seen_urls:
                sources.append(SourceRef(title=item.get("title", url), url=url))
                seen_urls.add(url)

        for item in data.get("papers", []):      # query_papers output
            url = item.get("url", "")
            if url and url not in seen_urls:
                sources.append(SourceRef(title=item.get("title", url), url=url))
                seen_urls.add(url)

    return sources[:10]


async def run_chat_async(message: str, history: list[ChatMessage]) -> ChatResponse:
    """
    Async version — run one chat turn through the MCP-backed ReAct agent.
    """
    llm = ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=0,
        api_key=settings.groq_api_key,
    )

    async with MultiServerMCPClient(_mcp_server_config()) as mcp_client:
        tools = mcp_client.get_tools()
        agent = create_react_agent(llm, tools)

        lc_history = _to_lc_messages(history)
        lc_history.append(HumanMessage(content=message))
        input_messages = [SystemMessage(content=_SYSTEM_PROMPT)] + lc_history

        result = await agent.ainvoke({"messages": input_messages})

    # Final AI reply
    final_msg = result["messages"][-1]
    reply_text = final_msg.content if hasattr(final_msg, "content") else str(final_msg)

    # Collect tool names and sources
    tool_names_used: list[str] = []
    for msg in result["messages"]:
        name = getattr(msg, "name", None)
        if name and name not in tool_names_used:
            tool_names_used.append(name)

    sources = _extract_sources(result["messages"])

    return ChatResponse(
        reply=reply_text,
        sources=sources,
        tool_calls=tool_names_used,
    )


def run_chat(message: str, history: list[ChatMessage]) -> ChatResponse:
    """
    Sync wrapper around run_chat_async — called from the FastAPI endpoint.
    FastAPI runs in an event loop so we use asyncio.run() only when there
    is no running loop; otherwise we rely on the caller being async.
    """
    import asyncio
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        # We're inside FastAPI's event loop — schedule as a coroutine task
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(asyncio.run, run_chat_async(message, history))
            return future.result()
    else:
        return asyncio.run(run_chat_async(message, history))
