"""
POST /api/chat        — batch response (kept for backward compat / Swagger testing)
POST /api/chat/stream — Server-Sent Events stream (used by the frontend)
Owner: Narasimha
"""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from ibm_bob_hackathon_1012.models import ChatRequest, ChatResponse
from ibm_bob_hackathon_1012.agent.assistant import run_chat_async, stream_chat_async

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """
    Batch chat endpoint — waits for the full agent loop then returns everything at once.
    Kept for Swagger UI testing and backward compatibility.
    """
    try:
        return await run_chat_async(message=request.message, history=request.history)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest) -> StreamingResponse:
    """
    Streaming chat endpoint — returns Server-Sent Events.

    The client opens this with `fetch` + `ReadableStream`.  Each SSE event is:
        data: {"type": "step"|"token"|"done"|"error", ...}

    Event shapes:
        step  → {type, step_type: "tool_call"|"tool_result", tool, content}
        token → {type, token}
        done  → {type, sources: [{title, url}], tool_calls: [str]}
        error → {type, message}
    """
    return StreamingResponse(
        stream_chat_async(
            message=request.message,
            history=request.history,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",   # disable nginx buffering if behind a proxy
        },
    )
