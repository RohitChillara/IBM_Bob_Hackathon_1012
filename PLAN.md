# Agentic AI Trends Dashboard — Technical Plan

> **Project:** IBM Bob Hackathon  
> **Topic Focus:** Agentic AI  
> **Goal:** Collect data from online sources, extract structured insights using an LLM, store in a local database, and display trend analysis on an interactive dashboard.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                      Data Collection                        │
│   arXiv API       NewsAPI        HackerNews Algolia         │
└──────────────────────┬──────────────────────────────────────┘
                       │  raw text (title + abstract/body)
                       ▼
┌─────────────────────────────────────────────────────────────┐
│                  LangChain Extraction Chain                  │
│   LangChain chain → Groq (Llama 3.3 70B) → Pydantic parser │
└──────────────────────┬──────────────────────────────────────┘
                       │  ArticleInsight (validated)
                       ▼
┌─────────────────────────────────────────────────────────────┐
│                     DuckDB Storage                          │
│   articles · article_topics · mentions · metrics ·          │
│   article_insights                                          │
└──────────────┬───────────────────────────────┬──────────────┘
               │  REST queries                 │  MCP tool calls
               ▼                               ▼
┌──────────────────────────┐   ┌───────────────────────────────┐
│   FastAPI + uvicorn      │   │   MCP Server (stdio)          │
│   /api/trends            │   │   mcp_server/server.py        │
│   /api/papers            │   │   tools: search_arxiv,        │
│   /api/refresh           │   │          query_papers,        │
│   /api/chat ─────────────┼──▶│          query_trends,        │
│                          │   │          query_mentions       │
└──────────┬───────────────┘   └──────────────┬────────────────┘
           │                                  │
           │  LangChain ReAct Agent           │  tool results
           │  (MultiServerMCPClient) ◀────────┘
           │
           │  JSON (fetch API)
           ▼
┌─────────────────────────────────────────────────────────────┐
│                  HTML / CSS / JS Frontend                    │
│   Trend Timeline · Papers Feed · Chat Assistant Panel       │
└─────────────────────────────────────────────────────────────┘
```

### Key design decision — why MCP for tool calling

The 4 research tools (`search_arxiv`, `query_papers`, `query_trends`, `query_mentions`) are
implemented as an **MCP server** (`mcp_server/server.py`) rather than inline LangChain `@tool`
functions. This means:

- **Decoupled** — the tools are independent of the LangChain agent and can be called by any
  MCP-compatible client (Bob, another agent, a test harness)
- **Reusable** — the same MCP server can be registered in Bob's `mcp.json` to give Bob direct
  access to the same research tools
- **Standard protocol** — tool discovery, input validation, and error reporting follow the MCP spec
- **Transport** — stdio (subprocess); the FastAPI process spawns `server.py` on each chat turn
  via `langchain-mcp-adapters`'s `MultiServerMCPClient`

---

## Tech Stack

| Layer | Technology | Notes |
|---|---|---|
| Language | Python ≥ 3.14 | Backend |
| **Backend framework** | `fastapi` + `uvicorn` | REST API server |
| **Frontend** | HTML + CSS + vanilla JS | Static files served by FastAPI |
| **Charts** | `Chart.js` (CDN) | Rendered in browser from API JSON |
| LLM orchestration | `langchain`, `langchain-groq` | Extraction chain + ReAct agent |
| LLM provider | Groq API (Llama 3.3 70B) | — |
| **Tool protocol** | `mcp` + `langchain-mcp-adapters` | MCP server + client |
| Agent framework | `langgraph` | ReAct agent loop |
| Data validation | `pydantic` | v2 — models + API response schemas |
| HTTP client | `httpx` | Collector requests |
| Storage | `duckdb` | Embedded analytics DB |
| Scheduling | `apscheduler` | Background collector refresh |
| Config | `pydantic-settings` | `.env` loading |

---

## Project Structure

```
src/ibm_bob_hackathon_1012/
├── __init__.py
├── main.py                  # FastAPI app entry point (uvicorn)
├── config.py                # Pydantic settings (API keys via .env)
├── models.py                # Pydantic data models (Article, ArticleInsight)
├── collectors/
│   ├── __init__.py
│   ├── arxiv.py             # arXiv API collector
│   ├── news.py              # NewsAPI collector
│   ├── hackernews.py        # HackerNews Algolia collector
│   └── scheduler.py         # APScheduler background refresh
├── storage/
│   ├── __init__.py
│   ├── schema.py            # DuckDB table definitions (DDL)
│   └── db.py                # Query helpers + insert_article()
├── extraction/
│   ├── __init__.py
│   └── chain.py             # LangChain chain → Groq → Pydantic
├── api/
│   ├── __init__.py
│   ├── trends.py            # GET /api/trends  — topic frequency over time
│   ├── sentiment.py         # GET /api/sentiment — sentiment over time
│   ├── mentions.py          # GET /api/mentions — top entities
│   ├── papers.py            # GET /api/papers  — latest articles + summaries
│   └── chat.py              # POST /api/chat   — chat assistant endpoint
├── agent/
│   ├── __init__.py
│   ├── tools.py             # LangChain tools (search_arxiv, query_trends, query_papers)
│   └── assistant.py         # LangChain agent — orchestrates tools + reasoning
└── frontend/
    ├── index.html           # Main dashboard page + chat panel
    ├── style.css            # Styles
    └── app.js               # fetch() calls → Chart.js rendering + chat UI
```

---

## Data Models (`models.py`)

### Controlled vocabulary

#### `TopicLabel` — Agentic AI sub-topics
```python
TopicLabel = Literal[
    "agent_frameworks",        # LangChain, AutoGen, CrewAI, etc.
    "multi_agent_systems",     # multiple agents collaborating
    "tool_use",                # agents calling external tools/APIs
    "planning_and_reasoning",  # chain-of-thought, ReAct, reflection
    "memory_and_context",      # long-term memory, vector stores
    "autonomous_coding",       # Devin, SWE-agent, OpenHands
    "ai_safety_alignment",     # alignment in agentic contexts
    "benchmarks_evals",        # agent evaluation frameworks
    "industry_applications",   # enterprise / real-world deployments
    "other",
]
```

#### `DomainLabel` — application domains
```python
DomainLabel = Literal[
    "healthcare",           # clinical decision support, medical research
    "finance",              # trading, risk analysis, fraud detection
    "legal",                # contract review, case research
    "software_engineering", # coding assistants, automated testing, DevOps
    "customer_service",     # support bots, virtual assistants
    "scientific_research",  # lab automation, literature review
    "education",            # tutoring, personalised learning
    "cybersecurity",        # threat detection, vulnerability analysis
    "manufacturing",        # process optimisation, predictive maintenance
    "general_research",     # cross-domain / academic AI research
    "other",
]
```

#### `SubDomainLabel` — per-domain sub-areas (`DOMAIN_SUBDOMAIN_MAP`)
| Domain | Sub-domains |
|---|---|
| `healthcare` | `clinical_decision_support`, `drug_discovery`, `medical_imaging`, `patient_monitoring`, `administrative_automation` |
| `finance` | `algorithmic_trading`, `fraud_detection`, `risk_assessment`, `regulatory_compliance`, `wealth_management` |
| `legal` | `contract_review`, `legal_research`, `compliance_monitoring`, `litigation_support` |
| `software_engineering` | `code_generation`, `automated_testing`, `devops_automation`, `code_review`, `documentation` |
| `customer_service` | `conversational_agents`, `ticket_routing`, `sentiment_analysis`, `self_service_automation` |
| `scientific_research` | `literature_review`, `hypothesis_generation`, `lab_automation`, `data_analysis` |
| `education` | `personalised_tutoring`, `assessment_generation`, `student_support`, `curriculum_design` |
| `cybersecurity` | `threat_detection`, `vulnerability_analysis`, `incident_response`, `phishing_simulation` |
| `manufacturing` | `predictive_maintenance`, `process_optimisation`, `quality_control`, `supply_chain_planning` |
| `general_research` | `systematic_review`, `knowledge_graph_construction`, `experimental_design`, `benchmarking` |
| `other` | `other` |

Each `ArticleInsight` carries **one `domain`** and **one `subdomain`** assigned by the LLM during extraction. The frontend can use these to filter and group papers.

### Core models
```python
class Mention(BaseModel):
    entity: str
    entity_type: Literal["FRAMEWORK", "ORGANISATION", "RESEARCHER", "CONCEPT"]

class Metric(BaseModel):
    metric_name: str    # e.g. "task_success_rate", "steps_to_completion"
    value: float
    unit: str

class ArticleInsight(BaseModel):
    topics: list[TopicLabel]
    sentiment: float            # -1.0 to +1.0
    mentions: list[Mention]
    metrics: list[Metric]
    summary: str                # max 2 sentences

class Article(BaseModel):
    id: UUID
    source: Literal["arxiv", "newsapi", "hackernews"]
    title: str
    url: str
    published_at: datetime
    fetched_at: datetime
    raw_text: str
    insight: ArticleInsight | None = None
```

---

## LangChain Extraction Chain (`extraction/chain.py`)

```
Article.raw_text
      │
      ▼
ChatPromptTemplate  (system: role + JSON schema instruction)
      │
      ▼
ChatGroq(model="llama-3.3-70b-versatile", temperature=0)
      │  response_format={"type": "json_object"}
      ▼
PydanticOutputParser(pydantic_object=ArticleInsight)
      │
      ▼
ArticleInsight (validated Pydantic object)
```

The chain is a simple `prompt | llm | parser` pipeline. If Pydantic validation fails (bad LLM output), the article is flagged and skipped — it does not enter the database.

---

## DuckDB Schema (`storage/schema.py`)

```sql
CREATE TABLE IF NOT EXISTS articles (
    id           VARCHAR PRIMARY KEY,
    source       VARCHAR,
    title        VARCHAR,
    url          VARCHAR,
    published_at TIMESTAMP,
    fetched_at   TIMESTAMP,
    raw_text     VARCHAR
);

CREATE TABLE IF NOT EXISTS article_insights (
    article_id  VARCHAR PRIMARY KEY,
    sentiment   DOUBLE,
    summary     VARCHAR
);

CREATE TABLE IF NOT EXISTS article_topics (
    article_id  VARCHAR,
    topic       VARCHAR
);

CREATE TABLE IF NOT EXISTS mentions (
    id          VARCHAR PRIMARY KEY,
    article_id  VARCHAR,
    entity      VARCHAR,
    entity_type VARCHAR
);

CREATE TABLE IF NOT EXISTS metrics (
    id          VARCHAR PRIMARY KEY,
    article_id  VARCHAR,
    metric_name VARCHAR,
    value       DOUBLE,
    unit        VARCHAR
);
```

---

## Data Sources & Collection

### arXiv (`collectors/arxiv.py`)
- **API:** `http://export.arxiv.org/api/query`
- **Query:** `ti:agentic+AI OR abs:agentic+agent`
- **Fields used:** title, abstract (= raw_text), published date, URL
- **No API key required**
- **Rate limit:** 1 request per 3 seconds

### NewsAPI (`collectors/news.py`)
- **API:** `https://newsapi.org/v2/everything`
- **Query:** `"agentic AI" OR "AI agents"`
- **Fields used:** title + description (= raw_text), publishedAt, URL
- **API key required** — free tier: 100 requests/day
- Fallback: HackerNews Algolia (no key needed)

### HackerNews (`collectors/hackernews.py`)
- **API:** `https://hn.algolia.com/api/v1/search`
- **Query:** `agentic AI`
- **Fields used:** title + story_text, created_at, URL
- **No API key required**

### Scheduler (`collectors/scheduler.py`)
- APScheduler `BackgroundScheduler`
- Runs all three collectors every **6 hours**
- Deduplicates by URL before inserting

---

## API Endpoints (`api/`)

| Method | Path | Returns | Source file |
|---|---|---|---|
| `GET` | `/api/trends` | Topic mention counts grouped by day/week | `api/trends.py` |
| `GET` | `/api/sentiment` | Rolling avg sentiment per topic over time | `api/sentiment.py` |
| `GET` | `/api/mentions` | Top N entities ranked by frequency | `api/mentions.py` |
| `GET` | `/api/papers` | Latest articles with LLM summaries, **domain + subdomain fields** | `api/papers.py` |
| `GET` | `/api/domains` | Paper counts grouped by domain + subdomain | `api/domains.py` |
| `POST` | `/api/summarise` | LLM natural-language summary of current dashboard data | `api/summarise.py` |
| `POST` | `/api/refresh` | Triggers an immediate collector run | `main.py` |
| `POST` | `/api/chat` | Chat turn — returns assistant reply + sources | `api/chat.py` |

All endpoints return **JSON** and are documented automatically via FastAPI's `/docs` (Swagger UI).

### `GET /api/domains` — domain breakdown
```json
{
  "domains": [
    {
      "domain": "software_engineering",
      "count": 34,
      "subdomains": [
        { "subdomain": "code_generation", "count": 18 },
        { "subdomain": "automated_testing", "count": 9 }
      ]
    }
  ]
}
```
Used by the frontend Domain Breakdown chart and domain filter bar.

### `GET /api/papers` — updated shape
`domain` and `subdomain` are now included on every paper object:
```json
{
  "papers": [
    {
      "title": "...", "url": "...", "published_at": "...",
      "summary": "...", "topics": [...], "sentiment": 0.4,
      "domain": "software_engineering",
      "subdomain": "code_generation"
    }
  ]
}
```

### `POST /api/summarise` — natural language summary
Accepts an optional `context` describing which slice of data to summarise (e.g. a specific domain, date range, or topic). The LLM reads the current DB state and returns a human-readable paragraph.
```json
// Request:
{ "context": "software_engineering", "date_range_days": 7 }

// Response:
{
  "summary": "Over the past week, Software Engineering dominated Agentic AI coverage with 34 papers. Code generation was the most active sub-area...",
  "data_points": {
    "total_papers": 34,
    "top_subdomain": "code_generation",
    "avg_sentiment": 0.61
  }
}
```

---

## Chat Assistant (`agent/`)

### What it does
The chat assistant is a **LangChain ReAct agent** backed by Groq. When a user types a question in the dashboard chat panel, the agent:

1. **Decides which tools to call** based on the user's intent
2. **Fetches fresh data** from arXiv if the query is about a topic not yet in the DB
3. **Runs the extraction pipeline** on any new articles
4. **Queries DuckDB** for structured trend data
5. **Reasons over all results** and returns a natural-language answer with cited sources

### Flow
```
User: "What are the latest benchmarks for multi-agent systems?"
         │
         ▼
   LangChain ReAct Agent  (Groq Llama 3.3 70B)
         │
         ├─ tool: search_arxiv("multi-agent benchmarks")
         │        → fetches + extracts + inserts new papers
         │
         ├─ tool: query_papers(topic="benchmarks_evals")
         │        → returns matching papers from DuckDB
         │
         ├─ tool: query_trends(topic="benchmarks_evals")
         │        → returns trend counts from DuckDB
         │
         └─ Final answer: synthesised natural language response
                          + list of source URLs
```

### Tools (`agent/tools.py`)

| Tool name | Input | Action | Returns |
|---|---|---|---|
| `search_arxiv` | `query: str` | Fetches arXiv papers, runs extraction, inserts into DB | List of new paper titles |
| `query_papers` | `topic: str, domain: str, limit: int` | SELECT from DuckDB articles + insights, filterable by domain | JSON list of papers |
| `query_trends` | `topic: str` | SELECT topic frequency over time from DuckDB | JSON trend data |
| `query_mentions` | `entity: str` | SELECT mentions matching entity name | JSON mention counts |
| `query_domains` | `domain: str \| None` | SELECT paper counts grouped by domain + subdomain | JSON domain breakdown |
| `summarise_data` | `context: str, date_range_days: int` | Pulls stats from DB, asks LLM to narrate them in plain English | Natural-language summary string |

### API request/response (`api/chat.py`)

```json
// POST /api/chat
// Request:
{ "message": "What is trending in agentic AI this week?", "history": [] }

// Response:
{
  "reply": "This week the dominant themes are...",
  "sources": [
    { "title": "AutoGen v2...", "url": "https://arxiv.org/..." }
  ],
  "tool_calls": ["search_arxiv", "query_trends"]
}
```

### Pydantic models

```python
class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str

class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] = []

class SourceRef(BaseModel):
    title: str
    url: str

class ChatResponse(BaseModel):
    reply: str
    sources: list[SourceRef] = []
    tool_calls: list[str] = []

# --- Natural language summarise endpoint ---

class SummariseRequest(BaseModel):
    context: str = ""           # e.g. domain name, topic, or free-text slice
    date_range_days: int = 7    # how many days of data to summarise

class SummariseDataPoints(BaseModel):
    total_papers: int
    top_subdomain: str
    avg_sentiment: float

class SummariseResponse(BaseModel):
    summary: str                # human-readable paragraph from the LLM
    data_points: SummariseDataPoints

# --- Domain breakdown endpoint ---

class SubDomainCount(BaseModel):
    subdomain: str
    count: int

class DomainCount(BaseModel):
    domain: str
    count: int
    subdomains: list[SubDomainCount]

class DomainsResponse(BaseModel):
    domains: list[DomainCount]
```

> **Note for `PaperItem`** — add `domain: str` and `subdomain: str` fields so the frontend receives them on every card.

---

## Frontend Pages (`frontend/`)

### `index.html` — single-page dashboard
Five sections, all populated by `fetch()` calls to the API:

| Section | Visualisation | API endpoint |
|---|---|---|
| Trend Timeline | Line chart (Chart.js) | `GET /api/trends` |
| Topic Heatmap | Grid heatmap (CSS grid + JS) | `GET /api/trends` |
| Sentiment Over Time | Line chart (Chart.js) | `GET /api/sentiment` |
| **Domain Breakdown** | **Donut/bar chart (Chart.js)** | **`GET /api/papers`** |
| Hot Papers Feed | Card list with domain + subdomain badges | `GET /api/papers` |

No framework — vanilla JS with the browser `fetch` API. Chart.js loaded from CDN.

---

### Domain & Subdomain data — what the frontend receives

Every paper card in the `GET /api/papers` response has `domain` and `subdomain` fields (snake_case strings from the controlled vocabulary above).

**How to render them:**

1. **Domain filter bar** — a row of pill/tab buttons, one per domain. Clicking a domain filters the papers feed and updates the subdomain dropdown. "All" is the default.

2. **Subdomain dropdown** — populated dynamically from `DOMAIN_SUBDOMAIN_MAP` based on the active domain. Only show subdomains that have at least one paper in the current result set.

3. **Paper cards** — display domain + subdomain as small colour-coded badges beneath the title. Convert snake_case → Title Case for display (e.g. `software_engineering` → `Software Engineering`, `code_generation` → `Code Generation`).

4. **Domain Breakdown chart** — count papers per domain and render as a donut or horizontal bar chart. Gives an at-a-glance view of which industries are driving Agentic AI coverage.

**Domain → display label mapping** (use this for button/badge text):
| Key | Display |
|---|---|
| `healthcare` | Healthcare |
| `finance` | Finance |
| `legal` | Legal |
| `software_engineering` | Software Engineering |
| `customer_service` | Customer Service |
| `scientific_research` | Scientific Research |
| `education` | Education |
| `cybersecurity` | Cybersecurity |
| `manufacturing` | Manufacturing |
| `general_research` | General Research |
| `other` | Other |

**Suggested colour palette for domain pills/badges** (one accent colour per domain):
| Domain | Colour |
|---|---|
| `healthcare` | `#3b9e77` (teal-green) |
| `finance` | `#1f7bbf` (blue) |
| `legal` | `#7c5cd8` (purple) |
| `software_engineering` | `#e07b30` (orange) |
| `customer_service` | `#c94f7c` (pink) |
| `scientific_research` | `#56a0d3` (sky) |
| `education` | `#4caf50` (green) |
| `cybersecurity` | `#e53935` (red) |
| `manufacturing` | `#8d6e63` (brown) |
| `general_research` | `#607d8b` (slate) |
| `other` | `#9e9e9e` (grey) |

---

## Configuration (`.env`)

```env
API_KEY=                     # your LLM provider key (Groq, OpenAI, Anthropic, etc.)
NEWS_API_KEY=...           # optional — HN is the free fallback
DB_PATH=./data/trends.db
REFRESH_INTERVAL_HOURS=6
```

### `config.py` — pydantic-settings

All env vars are loaded via `pydantic_settings.BaseSettings` in [`config.py`](src/ibm_bob_hackathon_1012/config.py).

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", ...)

    api_key: str = ""               # set API_KEY in .env — LangChain picks the provider
    news_api_key: str = ""          # optional — HackerNews used as fallback
    db_path: str = "./data/trends.db"
    refresh_interval_hours: int = 6

settings = Settings()               # single shared instance — import this everywhere
```

**Key points:**
- `env_file=".env"` in `SettingsConfigDict` is what instructs pydantic-settings to read the `.env` file on startup.
- All fields carry a default of `""` or a sensible value so static type checkers (basedpyright / mypy) accept `Settings()` with no arguments.  pydantic-settings overrides each default with the matching environment variable at runtime.
- Import the shared singleton: `from ibm_bob_hackathon_1012.config import settings`.

---

## Work Segments (4-Hour Sprint)

> **Total time: 4 hours.** The goal is a working prototype — not production code.
> Scope is intentionally cut: **1 collector (arXiv only)**, **2 API endpoints**, **1 dashboard page**.
> Everything else is post-prototype scope.

### Prototype Scope (what we build today)
| Full plan | Prototype cut |
|---|---|
| 3 collectors (arXiv, NewsAPI, HackerNews) | ✅ arXiv only |
| Full extraction (topics, sentiment, mentions, metrics) | ✅ topics + sentiment + summary only |
| 5 API endpoints | ✅ `/api/trends` + `/api/papers` only |
| 4 dashboard views | ✅ Trend timeline + Papers feed only |
| Background scheduler | ❌ Manual refresh button instead |
| NewsAPI key setup | ❌ Not needed |

---

### Hour-by-Hour Timeline

```
H+0:00 ── H+0:30   ALL    Kickoff: agree JSON contract, clone repo, install deps
H+0:30 ── H+2:00   ROHIT  Segments A + B + C (models, DB, arXiv collector + extraction)
H+0:30 ── H+2:00   NARASIMHA  Segment E (FastAPI skeleton + mock data endpoints)
H+0:30 ── H+2:00   SOHAN  Segment F with mock JSON (HTML/CSS/JS layout + charts)
H+2:00 ── H+2:30   ALL    Integration checkpoint — merge branches, fix blockers
H+2:30 ── H+3:30   ROHIT  Seed DB with real arXiv data, verify insert pipeline
                   NARASIMHA  Replace mock queries with real DuckDB queries
                   SOHAN  Wire frontend fetch() to live API, polish UI
H+3:30 ── H+4:00   ALL    End-to-end demo run, fix critical bugs, prep presentation
```

---

### Task Assignments

| Segment | Owner | Deliverable by H+2 | Files |
|---|---|---|---|
| **A — Models & Config** | **Rohit** | `Article`, `ArticleInsight` Pydantic models + `.env` config | `models.py`, `config.py` |
| **B — Storage** | **Rohit** | DuckDB schema created, `insert_article()` working | `storage/schema.py`, `storage/db.py` |
| **C — Collector + Extraction** | **Rohit** | arXiv fetch → Groq extraction → DB insert working end-to-end | `collectors/arxiv.py`, `extraction/chain.py` |
| **E — API Layer** | **Narasimha** | `/api/trends`, `/api/papers` **(+ domain/subdomain)**, `/api/domains` returning real JSON | `api/trends.py`, `api/papers.py`, `api/domains.py`, `main.py` |
| **E2 — Chat Agent** | **Narasimha** | `POST /api/chat` working with tool calls + reasoning, `query_domains` tool added | `agent/tools.py`, `agent/assistant.py`, `api/chat.py` |
| **E3 — Summarise Endpoint** | **Narasimha** | `POST /api/summarise` returning LLM-generated plain-English summary | `api/summarise.py`, `agent/tools.py` |
| **F — Frontend** | **Sohan** | Dashboard with trend chart, domain breakdown chart, papers feed with badges | `frontend/index.html`, `frontend/style.css`, `frontend/app.js` |
| **F2 — Chat + Summarise UI** | **Sohan** | Chat panel + "Summarise this view" button that calls `POST /api/summarise` | `frontend/index.html`, `frontend/app.js` |

---

### Rohit — Data Extraction, Database Design & Ingestion
**Goal by H+2:00:** arXiv papers on "agentic AI" fetched, extracted, and inserted into DuckDB.

**H+0:30 → H+1:00 — Segment A (Models & Config)**
- Write `models.py`: `Mention`, `Metric`, `ArticleInsight`, `Article` Pydantic models
- Write `config.py`: load `API_KEY`, `DB_PATH` from `.env`
- **Share `models.py` with the team immediately** — this is the shared contract

**H+1:00 → H+1:20 — Segment B (Storage)**
- Write `storage/schema.py`: CREATE TABLE statements for all 5 tables
- Write `storage/db.py`: `get_connection()`, `init_db()`, `insert_article()`

**H+1:20 → H+2:00 — Segment C (Collector + Extraction)**
- Write `collectors/arxiv.py`: fetch last 30 days of arXiv papers matching "agentic agent"
- Write `extraction/chain.py`: LangChain `prompt | ChatGroq | PydanticOutputParser` chain
- Run end-to-end: fetch → extract → insert → verify rows in DuckDB

**H+2:00 → H+3:30 — Seed & verify**
- Run collector to seed DB with ~50–100 real papers
- Fix any extraction failures, verify DuckDB row counts
- Support Narasimha by confirming query results look correct

---

### Narasimha — Trend Analysis & API
**Goal by H+2:00:** FastAPI server running with `/api/trends`, `/api/papers`, and `/api/domains` returning correctly shaped JSON (mock data first, real data after integration). By H+3:30: add `/api/summarise` for the natural language query feature.

**H+0:30 → H+1:00 — FastAPI skeleton**
- Set up `main.py`: FastAPI app, mount `frontend/` as static files, include routers
- Define and document the **JSON response shapes** (share with Sohan immediately):
```json
// GET /api/trends
{ "labels": ["2024-11-01", ...], "datasets": [{ "topic": "agent_frameworks", "counts": [3, 5, ...] }] }

// GET /api/papers  (domain + subdomain now included)
{ "papers": [{ "title": "...", "url": "...", "published_at": "...", "summary": "...",
               "topics": [...], "sentiment": 0.4,
               "domain": "software_engineering", "subdomain": "code_generation" }] }

// GET /api/domains
{ "domains": [{ "domain": "software_engineering", "count": 34,
                "subdomains": [{ "subdomain": "code_generation", "count": 18 }] }] }
```

**H+1:00 → H+2:00 — API endpoints with mock data**
- Write `api/trends.py`: return hardcoded mock JSON matching the shape above
- Write `api/papers.py`: return hardcoded mock papers **including `domain` + `subdomain` fields**
- Write `api/domains.py`: return hardcoded mock domain counts
- Confirm server runs: `uv run uvicorn ibm_bob_hackathon_1012.main:app --reload`

**H+2:00 → H+3:00 — Replace mocks with real DuckDB queries**
- `GET /api/trends`: `SELECT topic, date_trunc('day', published_at), COUNT(*) FROM article_topics JOIN articles ...`
- `GET /api/papers`: `SELECT a.title, a.url, a.published_at, i.summary, i.domain, i.subdomain, i.sentiment FROM articles a JOIN article_insights i ...`
- `GET /api/domains`: `SELECT i.domain, i.subdomain, COUNT(*) FROM article_insights i GROUP BY i.domain, i.subdomain ORDER BY COUNT(*) DESC`
- Add `POST /api/refresh` endpoint that triggers `arxiv.py` collector manually

**H+3:00 → H+3:30 — Natural language summarise endpoint**
- Write `api/summarise.py`: `POST /api/summarise`
  1. Query DuckDB for aggregate stats matching the requested `context` + `date_range_days`
  2. Build a prompt: *"Given these stats: {data}, write a 2–3 sentence plain English summary for a business reader."*
  3. Call the LLM via `init_chat_model` (key comes from `API_KEY` in `.env`) and stream the response back
  4. Return `SummariseResponse(summary=..., data_points=...)`
- Wire the `summarise_data` agent tool to call this logic directly (no HTTP round-trip)

---

### Sohan — Frontend
**Goal by H+2:00:** Dashboard page fully laid out and rendering charts from mock JSON. By H+3:30: wired to the live API.

**H+0:30 → H+1:00 — Layout**
- Build `frontend/index.html`: header, two-section layout (Trend Timeline, Papers Feed)
- Write `frontend/style.css`: clean dark or light theme, responsive grid

**H+1:00 → H+2:00 — Charts with mock data**
- Write `frontend/app.js`:
  - Hardcode the mock JSON shapes (from Narasimha's contract above)
  - Render a Chart.js line chart for the trend timeline
  - Render a card list for the papers feed
- Do **not** wait for the real API — use the hardcoded mock shapes

**H+2:00 → H+3:30 — Wire to live API**
- Replace hardcoded mock data with `fetch('/api/trends')` and `fetch('/api/papers')`
- Add a "Refresh Data" button that calls `POST /api/refresh`
- Polish: loading states, error handling, label formatting

---

### Kickoff Checklist (H+0:00 — H+0:30, all together)
- [ ] Clone repo and run `uv sync` on all machines
- [ ] Run `uv add fastapi uvicorn langchain langchain-groq pydantic pydantic-settings httpx duckdb`
- [ ] Rohit creates `.env.example`, everyone copies to `.env` and fills in `API_KEY`
- [ ] Agree and write down the two JSON response shapes (trends + papers) — Narasimha leads this
- [ ] Each person creates their own git branch: `rohit/data-pipeline`, `narasimha/api`, `sohan/frontend`
- [ ] Integration merge point agreed: **H+2:00 into `main`**

---

## Getting Started

```bash
# Install dependencies
uv add fastapi uvicorn langchain langchain-groq \
       pydantic pydantic-settings httpx duckdb apscheduler

# Copy and fill in secrets
cp .env.example .env

# Run the server (serves API + frontend)
uv run uvicorn ibm_bob_hackathon_1012.main:app --reload

# Open in browser
# http://localhost:8000          → dashboard
# http://localhost:8000/docs     → Swagger API explorer
```

---

## Open Questions

1. **NewsAPI key** — do we have one, or rely solely on arXiv + HackerNews?
2. **Refresh cadence** — 6 hours suitable, or do we want on-demand refresh button in the UI?
3. **Historical backfill** — arXiv allows querying past dates; do we want to seed the DB with 90 days of history on first run?
4. **Deployment** — local only for the hackathon, or do we want to containerise with Docker?
