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

# ---------------------------------------------------------------------------
# Controlled vocabulary — application domains for Agentic AI
# ---------------------------------------------------------------------------

DomainLabel = Literal[
    "healthcare",             # clinical decision support, medical research
    "finance",                # trading, risk analysis, fraud detection
    "legal",                  # contract review, case research
    "software_engineering",   # coding assistants, automated testing, DevOps
    "customer_service",       # support bots, virtual assistants
    "scientific_research",    # lab automation, literature review, hypothesis gen
    "education",              # tutoring, personalised learning
    "cybersecurity",          # threat detection, vulnerability analysis
    "manufacturing",          # process optimisation, predictive maintenance
    "general_research",       # cross-domain / academic AI research
    "other",
]

# ---------------------------------------------------------------------------
# Controlled vocabulary — sub-domains per industry domain
# Valid pairings are documented in DOMAIN_SUBDOMAIN_MAP below.
# ---------------------------------------------------------------------------

SubDomainLabel = Literal[
    # healthcare
    "clinical_decision_support",
    "drug_discovery",
    "medical_imaging",
    "patient_monitoring",
    "administrative_automation",
    # finance
    "algorithmic_trading",
    "fraud_detection",
    "risk_assessment",
    "regulatory_compliance",
    "wealth_management",
    # legal
    "contract_review",
    "legal_research",
    "compliance_monitoring",
    "litigation_support",
    # software_engineering
    "code_generation",
    "automated_testing",
    "devops_automation",
    "code_review",
    "documentation",
    # customer_service
    "conversational_agents",
    "ticket_routing",
    "sentiment_analysis",
    "self_service_automation",
    # scientific_research
    "literature_review",
    "hypothesis_generation",
    "lab_automation",
    "data_analysis",
    # education
    "personalised_tutoring",
    "assessment_generation",
    "student_support",
    "curriculum_design",
    # cybersecurity
    "threat_detection",
    "vulnerability_analysis",
    "incident_response",
    "phishing_simulation",
    # manufacturing
    "predictive_maintenance",
    "process_optimisation",
    "quality_control",
    "supply_chain_planning",
    # general_research
    "systematic_review",
    "knowledge_graph_construction",
    "experimental_design",
    "benchmarking",
    # other
    "other",
]

# Map used in LLM prompts to constrain subdomain choices per domain.
DOMAIN_SUBDOMAIN_MAP: dict[str, list[str]] = {
    "healthcare":          ["clinical_decision_support", "drug_discovery", "medical_imaging", "patient_monitoring", "administrative_automation"],
    "finance":             ["algorithmic_trading", "fraud_detection", "risk_assessment", "regulatory_compliance", "wealth_management"],
    "legal":               ["contract_review", "legal_research", "compliance_monitoring", "litigation_support"],
    "software_engineering":["code_generation", "automated_testing", "devops_automation", "code_review", "documentation"],
    "customer_service":    ["conversational_agents", "ticket_routing", "sentiment_analysis", "self_service_automation"],
    "scientific_research": ["literature_review", "hypothesis_generation", "lab_automation", "data_analysis"],
    "education":           ["personalised_tutoring", "assessment_generation", "student_support", "curriculum_design"],
    "cybersecurity":       ["threat_detection", "vulnerability_analysis", "incident_response", "phishing_simulation"],
    "manufacturing":       ["predictive_maintenance", "process_optimisation", "quality_control", "supply_chain_planning"],
    "general_research":    ["systematic_review", "knowledge_graph_construction", "experimental_design", "benchmarking"],
    "other":               ["other"],
}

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
    domain: DomainLabel = "other"               # primary application domain
    subdomain: SubDomainLabel = "other"         # specific area within that domain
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
    domain: str = "other"        # DomainLabel value — used by frontend filter + badges
    subdomain: str = "other"     # SubDomainLabel value — used by frontend badges
    source: str = "arxiv"        # arxiv | newsapi | hackernews


class PapersResponse(BaseModel):
    """Response shape for GET /api/papers"""
    papers: list[PaperItem]


class SubdomainCount(BaseModel):
    """Subdomain count within a domain."""
    subdomain: str
    count: int


class DomainCount(BaseModel):
    """Domain count with nested subdomain breakdown."""
    domain: str
    count: int
    subdomains: list[SubdomainCount]


class DomainsResponse(BaseModel):
    """Response shape for GET /api/domains"""
    domains: list[DomainCount]


class SentimentDataset(BaseModel):
    """One topic's weekly average sentiment time-series."""
    topic: str
    sentiments: list[float]


class SentimentResponse(BaseModel):
    """Response shape for GET /api/sentiment"""
    labels: list[str]            # week strings e.g. ["2024-50", ...]
    datasets: list[SentimentDataset]


class SummariseRequest(BaseModel):
    """Request body for POST /api/summarise"""
    context: str = ""            # domain label or free-text context
    date_range_days: int = Field(default=7, ge=1, le=90)


class SummariseDataPoints(BaseModel):
    """Key stats extracted from the DB for the summary."""
    total_papers: int
    top_domain: str
    top_subdomain: str
    avg_sentiment: float


class SummariseResponse(BaseModel):
    """Response body for POST /api/summarise"""
    summary: str
    data_points: SummariseDataPoints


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


class AgentStep(BaseModel):
    """One intermediate step in the agent's reasoning trace."""
    type: Literal["thinking", "tool_call", "tool_result"]
    tool: str = ""        # tool name, for tool_call and tool_result
    content: str = ""     # reasoning text or tool output summary


class ChatResponse(BaseModel):
    """Response body for POST /api/chat"""
    reply: str
    sources: list[SourceRef] = Field(default_factory=list)
    tool_calls: list[str] = Field(default_factory=list)   # names of tools the agent invoked
    steps: list[AgentStep] = Field(default_factory=list)  # intermediate reasoning trace
