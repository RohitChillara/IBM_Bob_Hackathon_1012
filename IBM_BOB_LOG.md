# IBM Bob Hackathon — Frontend Change Log

A running record of significant frontend changes made to the Agentic AI Trends Dashboard.

---

## 2024-12-10 — Initial Dashboard Build

**Files:** `frontend/index.html`, `frontend/style.css`, `frontend/app.js`

Created the initial three-panel dashboard:

- **Header** with Mock/Live data toggle, last-updated timestamp, and Refresh Data button.
- **Trend Timeline** rendering a Chart.js line chart from `GET /api/trends` → `{ labels, datasets[{ topic, counts }] }`.
- **Hot Papers Feed** rendering card list from `GET /api/papers` with topic filter, sentiment badges, and topic tags.
- **Chat Assistant** (inline card) sending `{ message, history }` to `POST /api/chat` and displaying `reply`, `sources`, and `tool_calls`.
- Hardcoded `MOCK_TRENDS` and `MOCK_PAPERS` with 10 realistic arXiv papers and 10-week weekly counts for all 9 topic labels.
- Single `USE_MOCK` flag + runtime header toggle so the team can demo without a running backend.

---

## 2024-12-10 — Multi-View Representation + Floating Chat Drawer

**Files:** `frontend/index.html`, `frontend/style.css`, `frontend/app.js`

### 1. Multi-view representation switcher for Trend Timeline

Added a **segmented "Line / Bar / Table" button group** directly above the trends visualisation area.
All three views share the exact same `currentTrendsData` object — switching between them never triggers a network request.

| View | Rendering |
|---|---|
| **Line** | Chart.js line chart (previous default) |
| **Bar** | Chart.js stacked bar chart — same data, same colour palette |
| **Table** | HTML `<table>` with sticky first column (topic name with coloured left border), one row per topic, one column per date label; horizontally scrollable on narrow screens |

Key implementation notes:
- `currentTrendsData` is set once on `loadTrends()` and reused on every view switch.
- `destroyChart()` is always called before creating a new Chart.js instance to prevent canvas reuse errors.
- The `<canvas>` and `<div id="trends-table-wrap">` are toggled via `.hidden` class.
- The active view button gets the `.active` class (accent background) for clear visual state.

### 2. Floating / docked chat drawer

Replaced the inline chat `<section>` card (which required scrolling to the bottom of the page) with a **floating UI pattern**:

- **FAB pill button** (`#chat-fab`) fixed at bottom-right: `✦ Ask AI`. Clicking it opens or closes the drawer.
- **Sliding drawer** (`#chat-drawer`) docks to the bottom-right corner, slides in from the right via a CSS `transform` transition. It never overlaps the sticky header.
- **Close (×) button** in the drawer header plus:
  - Backdrop click closes on mobile (backdrop shown via `#chat-backdrop`).
  - `Escape` key closes the drawer.
  - `aria-hidden` toggled correctly for accessibility.
- Drawer height is `calc(100vh - 5rem)` capped at `680px` so the header and page content remain visible and usable while chatting.
- On viewports ≤ 600 px the drawer goes full-width with a dimming backdrop, matching mobile drawer conventions.
- All `reply`, `sources`, and `tool_calls` rendering logic is **unchanged** — only the DOM container moved.

---

## 2024-12-10 — Pie Chart View + AI Trend Summary Block

**Files:** `frontend/index.html`, `frontend/style.css`, `frontend/app.js`

### 1. Pie chart view added to view switcher

Extended the **Line / Bar / Table** segmented button group with a **Pie** option (now: Line / Bar / Pie / Table). All four views still share the exact same `currentTrendsData` cache — no re-fetch on switch.

**`renderPieChart(data)`** (new function in app.js):
- Chart.js `doughnut` type (cleaner readability than `pie` for many segments).
- Each slice = one topic; value = sum of all weekly counts for that topic (`counts.reduce`).
- Topic colours from the existing `TOPIC_COLOURS` palette with `d0` alpha for fill, full colour for border.
- Tooltip shows `topic: N mentions (X.X%)` using a custom `label` callback.
- Legend positioned `"right"` for a clean horizontal layout.
- Canvas container gets a `.pie-view` modifier class (centred flex, `max-height: 420px`, `maintainAspectRatio: true`) so the doughnut stays circular. The modifier is removed when switching to any other view.

### 2. AI Trend Summary block below the visualisation

Added `#trend-ai-summary` — a styled panel that appears directly beneath the chart/table inside the trends card. It is hidden until `loadTrends()` finishes, then populated automatically.

**`generateMockTrendSummary(data)`** (new function, pure JS — no network):
- Ranks all topics by total weekly mention count.
- Identifies the fastest-growing topic (most recent 2 weeks vs prior 2 weeks, % change).
- Generates a 3-paragraph plain-English summary with bolded topic names, top-topic share %, growth %, and date range derived directly from `currentTrendsData`.
- Output renders `**bold**` markers as `<strong>` tags for inline emphasis.

**`loadTrendSummary()`** (called from `loadTrends()` after `renderCurrentView()`):
- In mock mode: calls `generateMockTrendSummary()` synchronously.
- In live mode: currently falls back to `generateMockTrendSummary()` as well.
- Ready-to-activate hook for `GET /api/trend-summary → { summary, source }` is included as a commented block — no existing routes (`/api/trends`, `/api/papers`, `/api/refresh`, `/api/chat`) are touched.
- Status label shows `· mock` or `· local` (or `· groq` once the endpoint is live).

---

## 2024-12-10 — Domain Filtering, Domain Breakdown Chart, Paper Badges & Summarise View

**Files:** `frontend/index.html`, `frontend/style.css`, `frontend/app.js`

### 1. Controlled domain & subdomain vocabulary (app.js)

Added `DOMAIN_LABELS` (11-item ordered list matching `models.py DomainLabel`), `DOMAIN_SUBDOMAIN_MAP` (per-domain sub-areas matching the plan), `DOMAIN_COLOURS` (11 distinct hex accents), and a shared `titleCase()` helper. `topicLabel()` now delegates to `titleCase()`.

### 2. Domain Breakdown chart (new section in index.html + app.js)

Added a new `#section-domains` card between the Trends and Papers sections. `loadDomains()` calls `GET /api/domains` in live mode or uses `MOCK_DOMAINS` in mock mode. `renderDomainChart()` draws a Chart.js horizontal bar chart (`indexAxis: "y"`) coloured by domain accent. `destroyDomainChart()` mirrors `destroyChart()` for clean instance management. The chart is included in Refresh and mock-toggle reloads.

### 3. Domain filter pill bar (index.html + app.js + style.css)

Added `#domain-filter-bar` with `#domain-pills` above the papers filter row. `buildDomainPills()` renders "All" plus one pill per `DOMAIN_LABELS` entry; pills for domains with no papers in the current result set are `disabled` (opacity 0.3). Clicking an enabled pill sets `activeDomain`, re-renders pills, repopulates the subdomain dropdown, and re-filters papers — no re-fetch in mock mode.

### 4. Subdomain dropdown (index.html + app.js)

Added `#subdomain-filter` select. `updateSubdomainDropdown()` populates it with only the subdomains present in papers for the active domain, ordered by `DOMAIN_SUBDOMAIN_MAP`, in Title Case. Previous selection is restored if still valid. Filter is reset to "All subdomains" when the active domain changes.

### 5. Paper cards with domain & subdomain badges (app.js + style.css)

`renderPaperCard()` now injects `.paper-badges` containing a `.domain-badge` and (if present) a `.subdomain-badge`, both styled with the domain accent colour and displayed above the paper-meta row. Badge text is Title Case. Added `.paper-badges`, `.domain-badge`, and `.subdomain-badge` rules to style.css.

`MOCK_PAPERS` extended with two additional papers (clinical AI / healthcare, LegalBench / legal) and all 12 papers now carry `domain` and `subdomain` fields covering 8 of 11 domains.

### 6. "Summarise this view" (index.html + app.js + style.css)

Added `#summarise-section` beneath the papers list with a `.btn-summarise` outline button. On click:
- **Mock mode**: `generateMockViewSummary()` derives `total_papers`, `top_subdomain`, and `avg_sentiment` from the currently filtered paper set, composes a 1-paragraph summary with `**bold**` markers, and shows three `.datapoint` chips after a 500 ms delay.
- **Live mode**: POSTs `{ context, date_range_days: 7 }` to `POST /api/summarise` where context is derived from the active domain / subdomain / topic filters. Response `{ summary, data_points }` is rendered identically to mock output.

Styles added: `.summarise-section`, `.btn-summarise`, `.summarise-box`, `.summarise-header / -icon / -label / -status / -text`, `.summarise-datapoints`, `.datapoint / -label / -value`.

### 7. Mock data additions

Added `MOCK_DOMAINS` constant matching `GET /api/domains` shape (8 domains with subdomain breakdowns derived from `MOCK_PAPERS`). `loadDomains()` uses it when `USE_MOCK = true`.

### 8. Existing integrations preserved

`USE_MOCK` toggle, `/api/trends`, `/api/papers`, `/api/refresh`, `/api/chat`, the Line/Bar/Pie/Table view switcher, the AI Trend Summary block, and the floating chat drawer all remain fully operational and unchanged in behaviour.

---

## 2024-12-10 — Production Cleanup: Mock Scaffolding Removed, Live FastAPI Endpoints Wired

**Files:** `frontend/index.html`, `frontend/style.css`, `frontend/app.js`

All temporary mock scaffolding removed. The frontend now communicates exclusively with the live FastAPI backend.

### Removed

| Item | Location |
|---|---|
| `USE_MOCK` flag and all `if (USE_MOCK)` branches | app.js |
| `MOCK_TRENDS`, `MOCK_PAPERS`, `MOCK_DOMAINS` constants | app.js |
| `getMockChatReply()` | app.js |
| `generateMockTrendSummary()` / `generateMockViewSummary()` | app.js |
| Mock-toggle `<label>` / `<input type="checkbox">` | index.html |
| `.mock-toggle`, `.mock-toggle input`, `.mock-toggle-label` CSS rules | style.css |
| Mock-related comments and stale section numbering | app.js |

### Live endpoint wiring

| Endpoint | Triggered by |
|---|---|
| `GET /api/trends` | Initial load, Refresh |
| `GET /api/domains` | Initial load, Refresh |
| `GET /api/papers?domain=&subdomain=&topic=` | Initial load, Refresh, domain pill click, subdomain/topic filter change |
| `POST /api/refresh` | Refresh button |
| `POST /api/summarise` | "Summarise this view" button (sends `{ context, date_range_days: 7 }`) |
| `POST /api/chat` | Chat drawer form submit (sends `{ message, history }`) |

### Empty / loading / error states

Every data-loading function now handles three states explicitly:

- **Loading** — inline spinner text shown immediately.
- **Empty** — polite message directing the user to click ↻ Refresh Data (trends, domains, papers).
  - Domain Breakdown: `#domain-empty` block with dashed border shown; chart canvas hidden.
  - Trends: descriptive text in `#trends-error` with chart/table hidden.
  - Papers: "No papers found" message in `#papers-list`.
- **Error** — `.error` element shown with the HTTP status or network error message.

### AI Trend Summary

`generateMockTrendSummary()` replaced by `computeTrendSummary()`, which derives the same plain-English summary directly from the already-fetched `currentTrendsData` with no additional network call. Status label now reads `· live`.

### Minor cleanups

- `setLastUpdated()` no longer appends `· mock` / `· live` (always live now).
- `renderPaperCard()` escapes `<` / `>` in title and summary to prevent XSS from API data.
- `paper.topics` and `paper.summary` access guarded with `?? []` / `?? ""` for defensive null handling.
- `id="domain-chart-wrap"` added to the domain chart `<div>` in index.html so `loadDomains()` can toggle it.
- `.empty-state` utility class added to style.css (dashed border, centered, muted text).

---

## 2024-12-10 — Final Production Hardening: Contract Verification, Null Safety & Auto-Refresh

**Files:** `frontend/index.html`, `frontend/app.js`

This pass confirmed the previous cleanup was complete (zero mock references remain) and applied targeted hardening for the live backend integration.

### Changes in `frontend/app.js`

#### 1. `renderPaperCard` — full null-safety on all paper fields
Every field that the backend may return as `null` or omit entirely is now guarded before use:

| Field | Guard |
|---|---|
| `paper.sentiment` | `?? 0` — feeds both `sentimentClass()` and `sentimentLabel()` via local `sentiment` variable |
| `paper.title` | `?? "Untitled"` — prevents `.replace()` throwing on null |
| `paper.summary` | already `?? ""` — preserved |
| `paper.url` | `?? "#"` — prevents broken `href` |
| `paper.published_at` | `?? ""` — preserved |
| `paper.topics` | already `?? []` — preserved |
| `<div class="topic-tags">` | conditionally rendered only when `tags` is non-empty |

#### 2. `updateSubdomainDropdown` — guard on `domainEntry.subdomains`
`(domainEntry.subdomains ?? []).map(...)` prevents a `TypeError` when the backend returns a domain entry with a missing/null `subdomains` array.

#### 3. `loadTrends` — proper empty state via dedicated `#trends-empty` element
Replaced the approach of reusing `#trends-error` (red text, error styling) for the "no data yet" case with a dedicated `<div id="trends-empty" class="empty-state">` element (muted dashed border, same style as `#domain-empty`). Error element is now strictly for real HTTP/network errors; empty state is visually neutral.

#### 4. `loadPapers` — empty state uses `.empty-state` class
Papers list "no results" message changed from `<div class="loading">` to `<div class="empty-state">` for semantic/visual consistency.

#### 5. `POST /api/summarise` — guard on `result.summary`
`result.summary ?? "No summary returned by the server."` prevents `.replace()` throwing if the backend returns a partial or unexpected response body.

#### 6. `POST /api/chat` — `search_arxiv` automatic dashboard refresh
After a successful chat response, if `data.tool_calls` includes `"search_arxiv"`, the dashboard automatically reloads trends, domains, and papers (parallel `Promise.all`) and rebuilds the domain pills and subdomain dropdown. This ensures newly ingested papers surfaced by the agent appear on the dashboard immediately without a manual ↻ Refresh.

### Changes in `frontend/index.html`

Added `<div id="trends-empty" class="empty-state hidden">` above `#trends-error` in the Trends section — mirrors the pattern already established in the Domain Breakdown section.

### No changes required

- **`style.css`** — no dead selectors, no mock CSS remaining. All existing rules are referenced by current HTML.
- **`index.html`** — mock toggle already absent; no other cleanup needed beyond the `#trends-empty` addition.

---
