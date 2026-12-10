# FastAPI Plan — Narasimha (Trend Analysis & API)

> **Owner:** Narasimha  
> **Branch:** `Narasimha/FastAPI`  
> **Goal:** Get the FastAPI server returning real DuckDB data instead of mock data, and add the `POST /api/refresh` endpoint.

---

## Top-Level Overview

The FastAPI skeleton, all three API endpoints (`/api/trends`, `/api/papers`, `/api/chat`), the
MCP server, the LangGraph agent, and all Pydantic models are **already written and wired together**.

The only remaining work is:

1. **Replace mock data** in `storage/queries.py` with real DuckDB queries for `get_trends`,
   `get_trends_json`, `get_papers`, `get_papers_json`, and `get_mentions_json`.
2. **Add `POST /api/refresh`** — a new endpoint in `main.py` that triggers a manual arXiv
   collection run (calls the `search_arxiv` logic directly so the frontend "Refresh Data" button works).

The extraction chain (`extraction/chain.py`) and arXiv collector are **Rohit's work** and are
treated as external dependencies here.

---

## Sub-Tasks

---

### Sub-Task 1 — Replace mock `get_trends` with a real DuckDB query

**Status:** `[ ] pending`

**Intent**
The `get_trends()` and `get_trends_json()` functions in `storage/queries.py` currently return
hardcoded weekly counts. Replace them with queries against the `article_topics` and `articles`
tables so the trend timeline chart reflects real inserted data.

**Expected Outcomes**
- `GET /api/trends` returns live weekly counts from DuckDB when papers exist in the DB.
- When the DB is empty it returns empty labels/datasets (not an error).
- `get_trends_json(topic="agent_frameworks")` returns filtered weekly counts for that topic.
- Both `api/trends.py` (REST endpoint) and `mcp_server/server.py` (`query_trends` tool) update
  automatically because they both delegate to `storage/queries.py`.

**Todo List**
1. Open `storage/queries.py` and locate `get_trends()` and `get_trends_json()`.
2. Write the SQL query:
   ```sql
   SELECT t.topic,
          strftime(a.published_at, '%Y-%m-%d') AS period,
          COUNT(*) AS cnt
   FROM article_topics t
   JOIN articles a ON a.id = t.article_id
   GROUP BY t.topic, period
   ORDER BY period
   ```
3. Pivot the flat rows into `TrendsResponse(labels=[...], datasets=[TopicDataset(...), ...])`:
   - Collect all unique period strings as `labels` (sorted).
   - For each topic, produce a `counts` list aligned to `labels` (fill 0 for missing weeks).
4. For `get_trends_json(topic)`, apply a `WHERE t.topic = ?` clause when `topic` is non-empty,
   then return the result as a JSON string in the `{"topic": ..., "weekly_counts": [...]}` shape.
5. Keep the `_MOCK_*` constants in the file but comment them out — they are useful during
   testing before Rohit's data pipeline is seeded.
6. Verify: start the server, hit `GET /api/trends` — empty DB returns `{"labels":[],"datasets":[]}`.

**Relevant Context**
- File to edit: [`storage/queries.py`](src/ibm_bob_hackathon_1012/storage/queries.py:67)
- DB helper: [`storage/db.py:get_connection()`](src/ibm_bob_hackathon_1012/storage/db.py:19)
- Response model: [`models.py:TrendsResponse`](src/ibm_bob_hackathon_1012/models.py:92)
- DuckDB schema: [`storage/schema.py`](src/ibm_bob_hackathon_1012/storage/schema.py) — tables `articles`, `article_topics`
- Called by: `api/trends.py` and `mcp_server/server.py` (`query_trends` tool)

---

### Sub-Task 2 — Replace mock `get_papers` with a real DuckDB query

**Status:** `[ ] pending`

**Intent**
The `get_papers()` and `get_papers_json()` functions return three hardcoded papers. Replace them
with a JOIN query across `articles`, `article_insights`, and `article_topics` so the papers feed
shows the real ingested papers.

**Expected Outcomes**
- `GET /api/papers` returns the latest N real papers with title, URL, published_at, summary,
  sentiment, and topics list.
- `GET /api/papers?topic=agent_frameworks&limit=10` filters to papers tagged with that topic.
- When the DB is empty it returns `{"papers": []}`.
- `get_papers_json(topic, limit)` returns the same data as a JSON string for the MCP tool.

**Todo List**
1. Open `storage/queries.py` and locate `get_papers()` and `get_papers_json()`.
2. Write the SQL query:
   ```sql
   SELECT a.title, a.url,
          strftime(a.published_at, '%Y-%m-%d') AS published_at,
          i.summary, i.sentiment,
          list(t.topic) AS topics
   FROM articles a
   JOIN article_insights i ON i.article_id = a.id
   JOIN article_topics   t ON t.article_id = a.id
   {where_clause}
   GROUP BY a.id, a.title, a.url, a.published_at, i.summary, i.sentiment
   ORDER BY a.published_at DESC
   LIMIT ?
   ```
3. When `topic` is non-empty add `WHERE t.topic = ?` and pass it as a query parameter.
4. Map rows to `PaperItem` objects and return `PapersResponse(papers=[...])`.
5. `get_papers_json` calls `get_papers` and serialises with `model_dump()` — no separate SQL needed.
6. Verify: start the server, hit `GET /api/papers` — empty DB returns `{"papers":[]}`.

**Relevant Context**
- File to edit: [`storage/queries.py`](src/ibm_bob_hackathon_1012/storage/queries.py:125)
- Response models: [`models.py:PaperItem`](src/ibm_bob_hackathon_1012/models.py:98), [`models.py:PapersResponse`](src/ibm_bob_hackathon_1012/models.py:108)
- DuckDB schema: tables `articles`, `article_insights`, `article_topics`
- Called by: `api/papers.py` and `mcp_server/server.py` (`query_papers` tool)

---

### Sub-Task 3 — Replace mock `get_mentions_json` with a real DuckDB query

**Status:** `[ ] pending`

**Intent**
The `get_mentions_json()` function returns five hardcoded entity counts. Replace it with a real
GROUP BY query on the `mentions` table so the MCP `query_mentions` tool returns real data.

**Expected Outcomes**
- `query_mentions` MCP tool returns real entity mention counts ranked by frequency.
- Optional `entity_type` filter works (`FRAMEWORK`, `ORGANISATION`, `RESEARCHER`, `CONCEPT`).
- Empty DB returns `{"mentions": [], "count": 0}`.

**Todo List**
1. Open `storage/queries.py` and locate `get_mentions_json()`.
2. Write the SQL query:
   ```sql
   SELECT entity, entity_type, COUNT(*) AS cnt
   FROM mentions
   {where_clause}
   GROUP BY entity, entity_type
   ORDER BY cnt DESC
   LIMIT ?
   ```
3. Apply `WHERE entity_type = ?` when `entity_type` is non-empty.
4. Return JSON in the existing shape: `{"mentions": [...], "count": N}`.
5. Verify: MCP tool call with no entity_type filter returns empty list when DB is empty.

**Relevant Context**
- File to edit: [`storage/queries.py`](src/ibm_bob_hackathon_1012/storage/queries.py:166)
- DuckDB schema: table `mentions`
- Called by: `mcp_server/server.py` (`query_mentions` tool)

---

### Sub-Task 4 — Add `POST /api/refresh` endpoint

**Status:** `[ ] pending`

**Intent**
The PLAN calls for a manual refresh button on the frontend. This requires a `POST /api/refresh`
endpoint that triggers an immediate arXiv search and ingestion for the default "agentic agent"
query. The endpoint is currently absent from both `main.py` and the `api/` folder.

**Expected Outcomes**
- `POST /api/refresh` returns `{"status": "ok", "added": N}` where N is the number of newly
  inserted papers.
- The endpoint is non-blocking enough for the prototype (can run synchronously in a background
  thread or directly in the endpoint — no job queue needed).
- The endpoint is included in the FastAPI Swagger docs at `/docs`.

**Todo List**
1. Create `api/refresh.py` with an `APIRouter` and a `POST /refresh` route.
2. The handler calls the same `_search_arxiv` logic already in `mcp_server/server.py` —
   import the shared search helper or call the MCP server's internal async function directly.
   Preferred approach: call `mcp_server.server._search_arxiv(query="agentic agent", max_results=25)`
   and parse the JSON result to get the count.
3. Use `asyncio` / `await` since `_search_arxiv` is an `async` function and FastAPI supports async endpoints.
4. Return a simple `RefreshResponse` Pydantic model: `{"status": "ok", "added": int}`.
5. Register the new router in `main.py`: `app.include_router(refresh_router, prefix="/api")`.
6. Verify: `POST /api/refresh` via Swagger returns a valid JSON response (count may be 0 if
   all papers are already in the DB).

**Relevant Context**
- New file to create: `api/refresh.py`
- File to edit: [`main.py`](src/ibm_bob_hackathon_1012/main.py:45) — add `include_router` call
- Reuse: [`mcp_server/server.py:_search_arxiv()`](src/ibm_bob_hackathon_1012/mcp_server/server.py:68)
- Note: `extraction/chain.py` must exist (Rohit's deliverable) for `_search_arxiv` to run; if
  it's absent, the refresh endpoint will raise an `ImportError` — that's acceptable until Rohit merges.

---

## Integration Notes

- Sub-tasks 1–3 are independent and can be done in any order, but doing them before Sub-task 4
  means that after a refresh the trends and papers endpoints will immediately show real data.
- After Rohit merges `extraction/chain.py` and seeds the DB, re-run `GET /api/trends` and
  `GET /api/papers` to confirm real rows appear.
- The frontend (`app.js`) already uses `fetch('/api/refresh')` as a POST button — no frontend
  change is needed after this plan is implemented.

---

## Validation Checklist

- [ ] `uv run uvicorn ibm_bob_hackathon_1012.main:app --reload` starts without errors
- [ ] `GET http://localhost:8000/api/trends` returns `{"labels":[],"datasets":[]}` on empty DB
- [ ] `GET http://localhost:8000/api/papers` returns `{"papers":[]}` on empty DB
- [ ] `POST http://localhost:8000/api/refresh` returns `{"status":"ok","added":N}`
- [ ] `GET http://localhost:8000/docs` shows all 4 endpoints
- [ ] After refresh + Rohit's pipeline, `GET /api/trends` shows real weekly counts
