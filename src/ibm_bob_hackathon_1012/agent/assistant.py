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
from typing import AsyncGenerator

import warnings
from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    from langgraph.prebuilt import create_react_agent

from ibm_bob_hackathon_1012.config import settings
from ibm_bob_hackathon_1012.models import ChatMessage, ChatResponse, SourceRef, AgentStep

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

## Tools available
- search_arxiv          — fetch fresh papers from arXiv and store them
- query_papers          — retrieve stored papers filtered by topic, domain, or subdomain
- query_trends          — weekly mention counts per topic over time
- query_mentions        — top mentioned frameworks, organisations, researchers
- query_domains         — paper counts by application domain and subdomain
- summarise_data        — LLM summary of aggregate DB stats for a domain/time window
- reason_on_papers      — retrieve papers for a domain/subdomain and REASON over them to answer a specific question

## Routing rules (follow these strictly)
1. For HOW / WHY / "explain" / "what research" / "what techniques" questions about a domain or subdomain:
   → Use `reason_on_papers` with the matching domain and/or subdomain.
   → Example: "How is Agentic AI used in software engineering?" → reason_on_papers(domain="software_engineering", question="...")
   → Example: "What research is being done on code generation?" → reason_on_papers(subdomain="code_generation", question="...")
   → Example: "Explain autonomous coding research" → reason_on_papers(subdomain="code_generation", topic="autonomous_coding", question="...")

2. For "latest papers", "find papers", "search for" requests:
   → Use `search_arxiv` first (to ingest fresh papers), then `reason_on_papers` or `query_papers`.

3. For trend / frequency / growth questions:
   → Use `query_trends`.

4. For "which domains", "industry breakdown", "what fields":
   → Use `query_domains`.

5. Always cite sources — include paper titles and URLs in your answer.

## Key vocabulary
- `topic` values (agent-level): agent_frameworks, multi_agent_systems, tool_use, planning_and_reasoning,
  memory_and_context, autonomous_coding, ai_safety_alignment, benchmarks_evals, industry_applications, other.
- `domain` values (industry): healthcare, finance, legal, software_engineering, customer_service,
  scientific_research, education, cybersecurity, manufacturing, general_research, other.
- `subdomain` values are sub-areas WITHIN a domain, e.g. software_engineering → code_generation,
  automated_testing, devops_automation, code_review, documentation.
  Do NOT use subdomain values as topic values — they are separate filters.

If the database has no relevant papers, tell the user to click "Refresh Data" or use search_arxiv first.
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


def _unwrap_exception(exc: BaseException) -> BaseException:
    """Unwrap the first sub-exception from an ExceptionGroup/BaseExceptionGroup."""
    if isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        return _unwrap_exception(exc.exceptions[0])
    return exc


async def run_chat_async(message: str, history: list[ChatMessage]) -> ChatResponse:
    """
    Async version — run one chat turn through the MCP-backed ReAct agent.
    """
    try:
        llm = init_chat_model(
            settings.llm_model,
            model_provider=settings.llm_provider,
            temperature=0,
        )

        mcp_client = MultiServerMCPClient(_mcp_server_config())
        tools = await mcp_client.get_tools()
        agent = create_react_agent(llm, tools)

        lc_history = _to_lc_messages(history[-3:])
        lc_history.append(HumanMessage(content=message))
        input_messages = [SystemMessage(content=_SYSTEM_PROMPT)] + lc_history

        result = await agent.ainvoke({"messages": input_messages})
    except Exception as exc:
        root = _unwrap_exception(exc)
        raise RuntimeError(str(root)) from root

    # Final AI reply (last message in the trace)
    final_msg = result["messages"][-1]
    reply_text = final_msg.content if hasattr(final_msg, "content") else str(final_msg)

    # Walk the message trace to collect tool names, sources, and intermediate steps
    tool_names_used: list[str] = []
    steps: list[AgentStep] = []

    for msg in result["messages"]:
        msg_type = type(msg).__name__  # AIMessage, ToolMessage, HumanMessage, SystemMessage

        if msg_type == "AIMessage":
            # AIMessage before a tool call = reasoning text; at the end = final reply (skip)
            if msg is final_msg:
                continue
            # May contain reasoning text and/or tool_calls list
            thinking = (getattr(msg, "content", "") or "").strip()
            tool_calls_on_msg = getattr(msg, "tool_calls", []) or []

            if thinking:
                steps.append(AgentStep(type="thinking", content=thinking))

            for tc in tool_calls_on_msg:
                tool_name = tc.get("name", "") if isinstance(tc, dict) else getattr(tc, "name", "")
                args = tc.get("args", {}) if isinstance(tc, dict) else getattr(tc, "args", {})
                # Summarise args into a readable string
                args_str = ", ".join(f"{k}={repr(v)}" for k, v in args.items()) if args else ""
                steps.append(AgentStep(
                    type="tool_call",
                    tool=tool_name,
                    content=args_str,
                ))
                if tool_name and tool_name not in tool_names_used:
                    tool_names_used.append(tool_name)

        elif msg_type == "ToolMessage":
            tool_name = getattr(msg, "name", "") or ""
            content = getattr(msg, "content", "")
            # content may be a str or a list of content blocks (newer LangChain)
            if isinstance(content, list):
                raw = " ".join(
                    b.get("text", "") if isinstance(b, dict) else str(b)
                    for b in content
                ).strip()
            else:
                raw = (content or "").strip()
            # Summarise tool output: show first 300 chars to keep UI readable
            summary = raw[:300] + ("…" if len(raw) > 300 else "")
            steps.append(AgentStep(type="tool_result", tool=tool_name, content=summary))

    # Fallback: collect any tool names missed above
    for msg in result["messages"]:
        name = getattr(msg, "name", None)
        if name and name not in tool_names_used:
            tool_names_used.append(name)

    sources = _extract_sources(result["messages"])

    return ChatResponse(
        reply=reply_text,
        sources=sources,
        tool_calls=tool_names_used,
        steps=steps,
    )



async def stream_chat_async(
    message: str,
    history: list[ChatMessage],
) -> AsyncGenerator[str, None]:
    """
    Stream one chat turn as Server-Sent Events (SSE).

    Yields newline-delimited SSE lines.  Each line is:
        data: <json>\\n\\n

    Event types (field "type" in the JSON):
        step      — intermediate reasoning step  {type, step_type, tool, content}
        token     — one streamed reply token     {type, token}
        done      — final metadata              {type, sources, tool_calls}
        error     — fatal error                 {type, message}
    """
    def _sse(obj: dict) -> str:
        return f"data: {json.dumps(obj)}\n\n"

    try:
        llm = init_chat_model(
            settings.llm_model,
            model_provider=settings.llm_provider,
            temperature=0,
        )
        mcp_client = MultiServerMCPClient(_mcp_server_config())
        tools = await mcp_client.get_tools()
        agent = create_react_agent(llm, tools)

        lc_history = _to_lc_messages(history[-3:])
        lc_history.append(HumanMessage(content=message))
        input_messages = [SystemMessage(content=_SYSTEM_PROMPT)] + lc_history

        tool_names_used: list[str] = []
        all_messages: list = []

        # astream_events v2 yields typed events as the agent runs
        async for event in agent.astream_events(
            {"messages": input_messages},
            version="v2",
        ):
            kind = event.get("event", "")
            name = event.get("name", "")
            data = event.get("data", {})

            # ── Tool call start: agent decided to call a tool ──────────────
            if kind == "on_tool_start":
                tool_name = name or ""
                args = data.get("input", {}) or {}
                args_str = ", ".join(
                    f"{k}={repr(v)}" for k, v in args.items()
                ) if args else ""
                if tool_name and tool_name not in tool_names_used:
                    tool_names_used.append(tool_name)
                yield _sse({
                    "type": "step",
                    "step_type": "tool_call",
                    "tool": tool_name,
                    "content": args_str,
                })

            # ── Tool call end: tool returned a result ──────────────────────
            elif kind == "on_tool_end":
                tool_name = name or ""
                raw = ""
                output = data.get("output", "")
                if isinstance(output, str):
                    raw = output
                elif hasattr(output, "content"):
                    oc = output.content or ""
                    if isinstance(oc, list):
                        raw = " ".join(
                            b.get("text", "") if isinstance(b, dict) else str(b)
                            for b in oc
                        )
                    else:
                        raw = oc
                summary = raw[:300] + ("…" if len(raw) > 300 else "")
                yield _sse({
                    "type": "step",
                    "step_type": "tool_result",
                    "tool": tool_name,
                    "content": summary,
                })

            # ── LLM token: stream final reply token-by-token ──────────────
            elif kind == "on_chat_model_stream":
                chunk = data.get("chunk")
                token = ""
                if chunk is not None:
                    if hasattr(chunk, "content"):
                        token = chunk.content or ""
                    elif isinstance(chunk, str):
                        token = chunk
                # Only stream tokens that are NOT part of a tool-calling turn
                # (tool-calling AIMessages have empty content)
                if token:
                    yield _sse({"type": "token", "token": token})

            # ── Collect full messages for source extraction ────────────────
            elif kind == "on_chain_end" and name == "LangGraph":
                output = data.get("output", {})
                msgs = output.get("messages", []) if isinstance(output, dict) else []
                all_messages = msgs

        # Extract sources from collected messages
        sources = _extract_sources(all_messages)
        yield _sse({
            "type": "done",
            "sources": [s.model_dump() for s in sources],
            "tool_calls": tool_names_used,
        })

    except Exception as exc:
        root = _unwrap_exception(exc)
        yield _sse({"type": "error", "message": str(root)})
