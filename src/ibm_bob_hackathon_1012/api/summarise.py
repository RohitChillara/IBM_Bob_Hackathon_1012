"""
POST /api/summarise — LLM-generated plain-English summary of current DB state.
Owner: Narasimha

Pulls aggregate stats from DuckDB, feeds them into Groq, and returns a
human-readable paragraph suitable for a business reader.
"""

from fastapi import APIRouter, HTTPException
from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage

from ibm_bob_hackathon_1012.models import (
    SummariseRequest,
    SummariseResponse,
    SummariseDataPoints,
)
from ibm_bob_hackathon_1012.storage.queries import get_summarise_data
from ibm_bob_hackathon_1012.config import settings

router = APIRouter()

_SUMMARY_PROMPT = """You are a business analyst summarising AI research trends for a non-technical audience.

Given the following statistics about Agentic AI articles collected over the past {date_range_days} days{context_clause}:

- Total articles: {total_papers}
- Most active domain: {top_domain}
- Most active sub-area: {top_subdomain}
- Average sentiment: {avg_sentiment} (scale: -1.0 negative to +1.0 positive)

Write a concise 2-3 sentence plain-English summary of what these numbers tell us about current trends.
Focus on what is notable, growing, or worth attention. Do not repeat the raw numbers verbatim.
Respond with only the summary paragraph — no headings, no bullet points."""


@router.post("/summarise", response_model=SummariseResponse)
async def summarise(request: SummariseRequest) -> SummariseResponse:
    """
    Generate a plain-English LLM summary of the current dashboard data.

    Optionally scope to a specific domain (e.g. `"software_engineering"`) and
    a date window (`date_range_days`, default 7). The LLM reads aggregate stats
    from the database and narrates them as a short business-readable paragraph.

    **Example request:**
    ```json
    { "context": "software_engineering", "date_range_days": 7 }
    ```
    """
    # 1. Pull stats from DB
    data = get_summarise_data(
        context=request.context,
        date_range_days=request.date_range_days,
    )

    if data["total_papers"] == 0:
        return SummariseResponse(
            summary="No articles found for the selected filters. Try clicking 'Refresh Data' to fetch the latest papers.",
            data_points=SummariseDataPoints(**data),
        )

    # 2. Build prompt
    context_clause = f" in the {request.context.replace('_', ' ')} domain" if request.context else ""
    prompt = _SUMMARY_PROMPT.format(
        date_range_days=request.date_range_days,
        context_clause=context_clause,
        total_papers=data["total_papers"],
        top_domain=data["top_domain"].replace("_", " ").title(),
        top_subdomain=data["top_subdomain"].replace("_", " ").title(),
        avg_sentiment=data["avg_sentiment"],
    )

    # 3. Call LLM via init_chat_model (provider resolved from settings)
    try:
        llm = init_chat_model(
            settings.llm_model,
            model_provider=settings.llm_provider,
            temperature=0.3,
        )
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        summary_text = response.content if hasattr(response, "content") else str(response)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM call failed: {e}")

    return SummariseResponse(
        summary=summary_text,
        data_points=SummariseDataPoints(**data),
    )
