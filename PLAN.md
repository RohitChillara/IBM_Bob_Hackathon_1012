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
| `GET` | `/api/papers` | Latest articles with LLM summaries | `api/papers.py` |
| `POST` | `/api/refresh` | Triggers an immediate collector run | `main.py` |
| `POST` | `/api/chat` | Chat turn — returns assistant reply + sources | `api/chat.py` |

All endpoints return **JSON** and are documented automatically via FastAPI's `/docs` (Swagger UI).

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
| `query_papers` | `topic: str, limit: int` | SELECT from DuckDB articles + insights | JSON list of papers |
| `query_trends` | `topic: str` | SELECT topic frequency over time from DuckDB | JSON trend data |
| `query_mentions` | `entity: str` | SELECT mentions matching entity name | JSON mention counts |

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
```

---

## Frontend Pages (`frontend/`)

### `index.html` — single-page dashboard
Four sections, all populated by `fetch()` calls to the API above:

| Section | Chart type | API endpoint |
|---|---|---|
| Trend Timeline | Line chart (Chart.js) | `GET /api/trends` |
| Topic Heatmap | Grid heatmap (CSS grid + JS) | `GET /api/trends` |
| Sentiment Over Time | Line chart (Chart.js) | `GET /api/sentiment` |
| Hot Papers Feed | Card list | `GET /api/papers` |

No framework — vanilla JS with the browser `fetch` API. Chart.js loaded from CDN.

---

## Configuration (`.env`)

```env
GROQ_API_KEY=gsk_...
NEWS_API_KEY=...           # optional — HN is the free fallback
DB_PATH=./data/trends.db
REFRESH_INTERVAL_HOURS=6
```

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
| **E — API Layer** | **Narasimha** | `/api/trends` and `/api/papers` returning real JSON | `api/trends.py`, `api/papers.py`, `main.py` |
| **E2 — Chat Agent** | **Narasimha** | `POST /api/chat` working with tool calls + reasoning | `agent/tools.py`, `agent/assistant.py`, `api/chat.py` |
| **F — Frontend** | **Sohan** | Dashboard page with trend chart + papers feed, wired to API | `frontend/index.html`, `frontend/style.css`, `frontend/app.js` |
| **F2 — Chat UI** | **Sohan** | Chat panel rendering assistant replies + source links | `frontend/index.html`, `frontend/app.js` |

---

### Rohit — Data Extraction, Database Design & Ingestion
**Goal by H+2:00:** arXiv papers on "agentic AI" fetched, extracted, and inserted into DuckDB.

**H+0:30 → H+1:00 — Segment A (Models & Config)**
- Write `models.py`: `Mention`, `Metric`, `ArticleInsight`, `Article` Pydantic models
- Write `config.py`: load `GROQ_API_KEY`, `DB_PATH` from `.env`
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
**Goal by H+2:00:** FastAPI server running with `/api/trends` and `/api/papers` returning correctly shaped JSON (mock data first, real data after integration).

**H+0:30 → H+1:00 — FastAPI skeleton**
- Set up `main.py`: FastAPI app, mount `frontend/` as static files, include routers
- Define and document the **JSON response shapes** (share with Sohan immediately):
```json
// GET /api/trends
{ "labels": ["2024-11-01", ...], "datasets": [{ "topic": "agent_frameworks", "counts": [3, 5, ...] }] }

// GET /api/papers
{ "papers": [{ "title": "...", "url": "...", "published_at": "...", "summary": "...", "topics": [...] }] }
```

**H+1:00 → H+2:00 — API endpoints with mock data**
- Write `api/trends.py`: return hardcoded mock JSON matching the shape above
- Write `api/papers.py`: return hardcoded mock papers
- Confirm server runs: `uv run uvicorn ibm_bob_hackathon_1012.main:app --reload`

**H+2:00 → H+3:30 — Replace mocks with real DuckDB queries**
- `GET /api/trends`: `SELECT topic, date_trunc('day', published_at), COUNT(*) FROM article_topics JOIN articles ...`
- `GET /api/papers`: `SELECT a.title, a.url, a.published_at, i.summary, ... FROM articles a JOIN article_insights i ...`
- Add `POST /api/refresh` endpoint that triggers `arxiv.py` collector manually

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
- [ ] Rohit creates `.env.example`, everyone copies to `.env` and fills in `GROQ_API_KEY`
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
