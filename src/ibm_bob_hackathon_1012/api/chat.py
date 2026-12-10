"""
POST /api/chat — chat assistant endpoint.
Owner: Narasimha

Accepts a user message + conversation history,
runs the LangChain ReAct agent, and returns the reply.
"""

from fastapi import APIRouter, HTTPException

from ibm_bob_hackathon_1012.models import ChatRequest, ChatResponse
from ibm_bob_hackathon_1012.agent.assistant import run_chat_async

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """
    Send a message to the Agentic AI research assistant.

    The assistant spawns the MCP server, discovers its tools, runs a
    ReAct loop, and returns a cited natural-language answer.

    **Example request:**
    ```json
    {
      "message": "What are the latest benchmarks for multi-agent systems?",
      "history": []
    }
    ```
    """
    try:
        return await run_chat_async(message=request.message, history=request.history)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
