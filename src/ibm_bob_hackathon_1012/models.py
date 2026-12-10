"""
Shared Pydantic data models — the contract between all team members.

  Rohit      → fills Article + ArticleInsight via collectors + extraction chain
  Narasimha  → reads these models to build API response shapes
  Sohan      → uses the JSON shapes derived from these models in the frontend
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Controlled vocabulary — Agentic AI sub-topics
# ---------------------------------------------------------------------------

TopicLabel = Literal[
    "agent_frameworks",       # LangChain, AutoGen, CrewAI, etc.
    "multi_agent_systems",    # multiple agents collaborating
    "tool_use",               # agents calling external tools / APIs
    "planning_and_reasoning", # chain-of-thought, ReAct, reflection
    "memory_and_context",     # long-term memory, vector stores
    "autonomous_coding",      # Devin, SWE-agent, OpenHands
    "ai_safety_alignment",    # alignment challenges in agentic contexts
    "benchmarks_evals",       # agent evaluation frameworks & benchmarks
    "industry_applications",  # enterprise / real-world deployments
    "other",
]

EntityType = Literal["FRAMEWORK", "ORGANISATION", "RESEARCHER", "CONCEPT"]

# ---------------------------------------------------------------------------
# Sub-models extracted from article text
# ---------------------------------------------------------------------------

class Mention(BaseModel):
    """A named entity extracted from an article."""
    entity: str
    entity_type: EntityType


class Metric(BaseModel):
    """A numeric claim extracted from an article (e.g. 'task success rate 87%')."""
    metric_name: str   # e.g. "task_success_rate", "steps_to_completion"
    value: float
    unit: str          # e.g. "%", "steps", "hours"


# ---------------------------------------------------------------------------
# LLM extraction result — produced by extraction/chain.py
# ---------------------------------------------------------------------------

class ArticleInsight(BaseModel):
    """Structured insight extracted from a single article by the LLM."""
    topics: list[TopicLabel]
    sentiment: float = Field(ge=-1.0, le=1.0)   # -1 = negative, +1 = positive
    mentions: list[Mention] = Field(default_factory=list)
    metrics: list[Metric] = Field(default_factory=list)
    summary: str = Field(max_length=500)         # 1-2 sentence LLM summary


# ---------------------------------------------------------------------------
# Top-level article record — produced by collectors
# ---------------------------------------------------------------------------

class Article(BaseModel):
    """A single article / paper record from any data source."""
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    source: Literal["arxiv", "newsapi", "hackernews"]
    title: str
    url: str
    published_at: datetime
    fetched_at: datetime = Field(default_factory=datetime.utcnow)
    raw_text: str                          # title + abstract/body — sent to LLM
    insight: ArticleInsight | None = None  # None until extraction/chain.py runs


# ---------------------------------------------------------------------------
# API response models — used by Narasimha in api/
# ---------------------------------------------------------------------------

class TopicDataset(BaseModel):
    """One topic's time-series count data for the trend chart."""
    topic: str
    counts: list[int]


class TrendsResponse(BaseModel):
    """Response shape for GET /api/trends"""
    labels: list[str]            # ISO date strings e.g. ["2024-11-01", ...]
    datasets: list[TopicDataset]


class PaperItem(BaseModel):
    """A single paper/article card for the papers feed."""
    title: str
    url: str
    published_at: str            # ISO date string
    summary: str
    topics: list[str]
    sentiment: float


class PapersResponse(BaseModel):
    """Response shape for GET /api/papers"""
    papers: list[PaperItem]


# ---------------------------------------------------------------------------
# Chat assistant models — used by Narasimha in api/chat.py
# ---------------------------------------------------------------------------

class ChatMessage(BaseModel):
    """A single turn in the conversation history."""
    role: Literal["user", "assistant"]
    content: str


class SourceRef(BaseModel):
    """A cited source returned alongside the assistant reply."""
    title: str
    url: str


class ChatRequest(BaseModel):
    """Request body for POST /api/chat"""
    message: str
    history: list[ChatMessage] = Field(default_factory=list)


class ChatResponse(BaseModel):
    """Response body for POST /api/chat"""
    reply: str
    sources: list[SourceRef] = Field(default_factory=list)
    tool_calls: list[str] = Field(default_factory=list)   # names of tools the agent invoked
