/**
 * app.js — Agentic AI Trends Dashboard
 * Owner: Sohan
 *
 * Data sources
 * ────────────
 * When USE_MOCK = true  → hardcoded MOCK_* objects are used (no network calls).
 * When USE_MOCK = false → live API endpoints are called:
 *   GET  /api/trends   → TrendsResponse  { labels, datasets[{ topic, counts }] }
 *   GET  /api/papers   → PapersResponse  { papers[{ title, url, published_at, summary, topics, sentiment }] }
 *   POST /api/refresh  → triggers a fresh crawl; non-fatal if it fails
 *   POST /api/chat     → ChatRequest { message, history }
 *                      → ChatResponse { reply, sources[{ title, url }], tool_calls }
 *
 * To switch to live data, either:
 *   1. Flip the toggle in the header (runtime), or
 *   2. Set USE_MOCK = false here (compile-time default).
 */

// ─────────────────────────────────────────────────────────────────────────────
// 1. Configuration
// ─────────────────────────────────────────────────────────────────────────────

// Set to false here to default to live API instead of mock data.
let USE_MOCK = true;

// ─────────────────────────────────────────────────────────────────────────────
// 2. Realistic mock data
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Mock payload matching GET /api/trends → TrendsResponse
 * Shape: { labels: string[], datasets: Array<{ topic: string, counts: number[] }> }
 */
const MOCK_TRENDS = {
  labels: [
    "2024-10-07", "2024-10-14", "2024-10-21", "2024-10-28",
    "2024-11-04", "2024-11-11", "2024-11-18", "2024-11-25",
    "2024-12-02", "2024-12-09",
  ],
  datasets: [
    { topic: "agent_frameworks",       counts: [12, 15, 18, 22, 19, 25, 30, 28, 35, 38] },
    { topic: "multi_agent_systems",    counts: [8,  10, 12, 11, 14, 17, 20, 22, 26, 29] },
    { topic: "tool_use",               counts: [6,  9,  11, 13, 16, 14, 18, 21, 24, 27] },
    { topic: "planning_and_reasoning", counts: [10, 11, 14, 16, 15, 19, 22, 25, 28, 31] },
    { topic: "memory_and_context",     counts: [4,  5,  7,  8,  9,  11, 13, 12, 15, 17] },
    { topic: "autonomous_coding",      counts: [7,  9,  10, 14, 18, 23, 21, 27, 30, 33] },
    { topic: "ai_safety_alignment",    counts: [3,  4,  5,  6,  7,  8,  9,  10, 11, 13] },
    { topic: "benchmarks_evals",       counts: [5,  6,  8,  9,  11, 13, 14, 16, 18, 20] },
    { topic: "industry_applications",  counts: [2,  3,  4,  5,  6,  7,  9,  8,  11, 13] },
  ],
};

/**
 * Mock payload matching GET /api/papers → PapersResponse
 * Shape: { papers: PaperItem[] }
 * PaperItem: { title, url, published_at, summary, topics: string[], sentiment: number }
 */
const MOCK_PAPERS = {
  papers: [
    {
      title: "AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation",
      url: "https://arxiv.org/abs/2308.08155",
      published_at: "2024-12-05",
      summary: "AutoGen introduces a framework where multiple LLM-powered agents collaborate through structured conversations to solve complex tasks, achieving state-of-the-art results on coding and math benchmarks.",
      topics: ["agent_frameworks", "multi_agent_systems"],
      sentiment: 0.78,
    },
    {
      title: "OpenHands: An Open Platform for AI Software Developers as Generalist Agents",
      url: "https://arxiv.org/abs/2407.16741",
      published_at: "2024-12-03",
      summary: "OpenHands (formerly OpenDevin) presents a platform enabling AI agents to interact with software environments like humans — writing code, browsing the web, and running terminal commands.",
      topics: ["autonomous_coding", "agent_frameworks", "tool_use"],
      sentiment: 0.85,
    },
    {
      title: "ReAct: Synergizing Reasoning and Acting in Language Models",
      url: "https://arxiv.org/abs/2210.03629",
      published_at: "2024-11-28",
      summary: "ReAct proposes a paradigm that interleaves chain-of-thought reasoning with action steps, enabling LLMs to interact with external environments and significantly reduce hallucinations in agentic settings.",
      topics: ["planning_and_reasoning", "tool_use"],
      sentiment: 0.72,
    },
    {
      title: "MemGPT: Towards LLMs as Operating Systems",
      url: "https://arxiv.org/abs/2310.08560",
      published_at: "2024-11-25",
      summary: "MemGPT introduces a hierarchical memory system inspired by OS virtual memory, allowing LLMs to maintain extended context and long-term knowledge across conversations.",
      topics: ["memory_and_context", "agent_frameworks"],
      sentiment: 0.65,
    },
    {
      title: "AgentBench: Evaluating LLMs as Agents",
      url: "https://arxiv.org/abs/2308.03688",
      published_at: "2024-11-21",
      summary: "AgentBench provides a comprehensive multi-environment benchmark for evaluating agent capabilities across web browsing, database management, and coding tasks, exposing significant performance gaps in current models.",
      topics: ["benchmarks_evals", "multi_agent_systems"],
      sentiment: 0.45,
    },
    {
      title: "Constitutional AI: Harmlessness from AI Feedback",
      url: "https://arxiv.org/abs/2212.08073",
      published_at: "2024-11-18",
      summary: "Anthropic presents Constitutional AI, a method for training helpful and harmless AI systems using a set of principles, reducing reliance on human feedback for safety evaluation.",
      topics: ["ai_safety_alignment"],
      sentiment: 0.60,
    },
    {
      title: "Toolformer: Language Models Can Teach Themselves to Use Tools",
      url: "https://arxiv.org/abs/2302.04761",
      published_at: "2024-11-14",
      summary: "Toolformer demonstrates that LLMs can self-supervise the learning of when and how to call external APIs, achieving strong zero-shot performance on a diverse set of downstream tasks.",
      topics: ["tool_use", "planning_and_reasoning"],
      sentiment: 0.70,
    },
    {
      title: "Generative Agents: Interactive Simulacra of Human Behavior",
      url: "https://arxiv.org/abs/2304.03442",
      published_at: "2024-11-11",
      summary: "Introduces computational software agents that simulate believable human behavior in a virtual town, demonstrating emergent social dynamics through memory, reflection, and planning modules.",
      topics: ["multi_agent_systems", "memory_and_context", "planning_and_reasoning"],
      sentiment: 0.80,
    },
    {
      title: "Enterprise LLM Deployment Patterns: A Survey of Agentic AI in Production",
      url: "https://arxiv.org/abs/2411.09000",
      published_at: "2024-12-01",
      summary: "A practitioner-focused survey examining how Fortune 500 companies are deploying agentic AI systems, highlighting challenges around reliability, cost, latency, and governance.",
      topics: ["industry_applications", "agent_frameworks"],
      sentiment: 0.35,
    },
    {
      title: "SWE-bench: Can Language Models Resolve Real-World GitHub Issues?",
      url: "https://arxiv.org/abs/2310.06770",
      published_at: "2024-11-08",
      summary: "SWE-bench evaluates LLMs on 2,294 real GitHub issues, finding that even the best models resolve fewer than 20% of tasks, highlighting the difficulty of autonomous software engineering.",
      topics: ["benchmarks_evals", "autonomous_coding"],
      sentiment: 0.20,
    },
  ],
};

/**
 * Mock response for POST /api/chat → ChatResponse
 * Shape: { reply: string, sources: Array<{title,url}>, tool_calls: string[] }
 */
function getMockChatReply(message) {
  const lower = message.toLowerCase();
  if (lower.includes("benchmark") || lower.includes("eval")) {
    return {
      reply: "The main benchmarks for agentic AI systems include **AgentBench** (multi-environment tasks), **SWE-bench** (real GitHub issues), **WebArena** (web navigation), and **GAIA** (general AI assistants). AgentBench covers OS, database, and web tasks. SWE-bench is particularly challenging — the best models resolve only ~20% of issues.",
      sources: [
        { title: "AgentBench: Evaluating LLMs as Agents", url: "https://arxiv.org/abs/2308.03688" },
        { title: "SWE-bench: Can Language Models Resolve Real-World GitHub Issues?", url: "https://arxiv.org/abs/2310.06770" },
      ],
      tool_calls: ["search_arxiv", "get_paper_summary"],
    };
  }
  if (lower.includes("memory") || lower.includes("context")) {
    return {
      reply: "Long-term memory in agents is typically handled via vector stores (e.g. Chroma, Pinecone) or hierarchical memory systems like **MemGPT**, which treats the context window as RAM and uses external storage as disk. Retrieval-Augmented Generation (RAG) is the most common production pattern.",
      sources: [
        { title: "MemGPT: Towards LLMs as Operating Systems", url: "https://arxiv.org/abs/2310.08560" },
      ],
      tool_calls: ["search_arxiv"],
    };
  }
  if (lower.includes("framework") || lower.includes("langchain") || lower.includes("autogen")) {
    return {
      reply: "The most widely-adopted agent frameworks are **LangChain** (modular chain/tool composition), **AutoGen** (multi-agent conversations), **CrewAI** (role-based agent teams), and **LlamaIndex** (data-focused agents). AutoGen is particularly strong for multi-agent collaboration tasks.",
      sources: [
        { title: "AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation", url: "https://arxiv.org/abs/2308.08155" },
      ],
      tool_calls: ["search_arxiv", "list_trending_topics"],
    };
  }
  return {
    reply: `I searched the latest Agentic AI research for "${message}". The most relevant recent work covers agent frameworks (LangChain, AutoGen), multi-agent collaboration, and tool-use paradigms like ReAct. Try asking about benchmarks, memory systems, or specific frameworks for a more targeted answer.`,
    sources: [
      { title: "ReAct: Synergizing Reasoning and Acting in Language Models", url: "https://arxiv.org/abs/2210.03629" },
    ],
    tool_calls: ["search_arxiv"],
  };
}

// ─────────────────────────────────────────────────────────────────────────────
// 3. Utility helpers
// ─────────────────────────────────────────────────────────────────────────────

const TOPIC_COLOURS = {
  agent_frameworks:       "#6366f1",
  multi_agent_systems:    "#8b5cf6",
  tool_use:               "#06b6d4",
  planning_and_reasoning: "#f59e0b",
  memory_and_context:     "#10b981",
  autonomous_coding:      "#f97316",
  ai_safety_alignment:    "#ef4444",
  benchmarks_evals:       "#3b82f6",
  industry_applications:  "#84cc16",
  other:                  "#6b7280",
};

function topicColour(topic) {
  return TOPIC_COLOURS[topic] ?? "#6b7280";
}

function topicLabel(topic) {
  return topic.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
}

function setLastUpdated() {
  const el = document.getElementById("last-updated");
  const now = new Date();
  const timeStr = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const source = USE_MOCK ? "mock" : "live";
  el.textContent = `Updated ${timeStr} · ${source} data`;
}

// ─────────────────────────────────────────────────────────────────────────────
// 4. Trends chart + view switcher (Line / Bar / Pie / Table)
// ─────────────────────────────────────────────────────────────────────────────

let trendsChart = null;
let currentTrendsData = null;  // cached after fetch so view switches don't re-fetch
let currentView = "line";      // "line" | "bar" | "pie" | "table"

/** Shared Chart.js scale/plugin options used by both Line and Bar. */
function chartBaseOptions() {
  return {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: "index", intersect: false },
    plugins: {
      legend: { labels: { color: "#8892a4", font: { size: 12 } } },
    },
    scales: {
      x: {
        ticks: { color: "#8892a4", font: { size: 11 } },
        grid: { color: "#2a2d3a" },
      },
      y: {
        beginAtZero: true,
        ticks: { color: "#8892a4", font: { size: 11 }, stepSize: 5 },
        grid: { color: "#2a2d3a" },
      },
    },
  };
}

/** Destroy the current Chart.js instance if it exists. */
function destroyChart() {
  if (trendsChart) {
    trendsChart.destroy();
    trendsChart = null;
  }
}

/** Render the Line chart from cached data. */
function renderLineChart(data) {
  destroyChart();
  const chartWrap = document.getElementById("trends-chart-wrap");
  const tableWrap = document.getElementById("trends-table-wrap");
  chartWrap.classList.remove("hidden");
  tableWrap.classList.add("hidden");

  const ctx = document.getElementById("trends-chart").getContext("2d");
  trendsChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: data.labels,
      datasets: data.datasets.map(ds => ({
        label: topicLabel(ds.topic),
        data: ds.counts,
        borderColor: topicColour(ds.topic),
        backgroundColor: topicColour(ds.topic) + "22",
        borderWidth: 2,
        pointRadius: 3,
        tension: 0.3,
        fill: false,
      })),
    },
    options: chartBaseOptions(),
  });
}

/** Render the Bar chart from cached data. */
function renderBarChart(data) {
  destroyChart();
  const chartWrap = document.getElementById("trends-chart-wrap");
  const tableWrap = document.getElementById("trends-table-wrap");
  chartWrap.classList.remove("hidden");
  tableWrap.classList.add("hidden");

  const ctx = document.getElementById("trends-chart").getContext("2d");
  const opts = chartBaseOptions();
  // Stacked bar: each dataset stacks on top of the previous
  opts.scales.x.stacked = true;
  opts.scales.y.stacked = true;

  trendsChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels: data.labels,
      datasets: data.datasets.map(ds => ({
        label: topicLabel(ds.topic),
        data: ds.counts,
        backgroundColor: topicColour(ds.topic) + "cc",
        borderColor: topicColour(ds.topic),
        borderWidth: 1,
        borderRadius: 2,
      })),
    },
    options: opts,
  });
}

/**
 * Render the Table view from cached data.
 * Rows = topics, Columns = date labels.
 * First column is sticky so users can scroll wide tables horizontally.
 */
function renderTableView(data) {
  destroyChart();
  const chartWrap = document.getElementById("trends-chart-wrap");
  const tableWrap = document.getElementById("trends-table-wrap");
  chartWrap.classList.add("hidden");
  tableWrap.classList.remove("hidden");

  // Build header row: "Topic" + each date label
  const thead = document.getElementById("trends-table-head");
  thead.innerHTML =
    `<th class="topic-col">Topic</th>` +
    data.labels.map(l => `<th>${l}</th>`).join("");

  // Build one row per topic dataset
  const tbody = document.getElementById("trends-table-body");
  tbody.innerHTML = data.datasets.map(ds => {
    const cells = ds.counts.map(c => `<td>${c}</td>`).join("");
    return `<tr>
      <td class="topic-name" style="border-left: 3px solid ${topicColour(ds.topic)}">
        ${topicLabel(ds.topic)}
      </td>${cells}
    </tr>`;
  }).join("");
}

/**
 * Render the Pie (doughnut) chart from cached data.
 * Each slice = one topic; value = sum of all weekly counts for that topic.
 */
function renderPieChart(data) {
  destroyChart();
  const chartWrap = document.getElementById("trends-chart-wrap");
  const tableWrap = document.getElementById("trends-table-wrap");
  chartWrap.classList.remove("hidden");
  chartWrap.classList.add("pie-view");
  tableWrap.classList.add("hidden");

  // Sum each topic's counts across the entire period
  const labels = data.datasets.map(ds => topicLabel(ds.topic));
  const totals = data.datasets.map(ds => ds.counts.reduce((s, n) => s + n, 0));
  const colours = data.datasets.map(ds => topicColour(ds.topic));

  const ctx = document.getElementById("trends-chart").getContext("2d");
  trendsChart = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels,
      datasets: [{
        data: totals,
        backgroundColor: colours.map(c => c + "d0"),
        borderColor: colours,
        borderWidth: 2,
        hoverOffset: 10,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      plugins: {
        legend: {
          position: "right",
          labels: {
            color: "#8892a4",
            font: { size: 12 },
            padding: 14,
            boxWidth: 14,
          },
        },
        tooltip: {
          callbacks: {
            label: (ctx) => {
              const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
              const pct = ((ctx.parsed / total) * 100).toFixed(1);
              return ` ${ctx.label}: ${ctx.parsed} mentions (${pct}%)`;
            },
          },
        },
      },
    },
  });
}

/** Re-render the current view from cached data (called by view switcher). */
function renderCurrentView() {
  if (!currentTrendsData) return;
  // Remove pie-view modifier class when switching away from Pie
  if (currentView !== "pie") {
    document.getElementById("trends-chart-wrap").classList.remove("pie-view");
  }
  if (currentView === "line") renderLineChart(currentTrendsData);
  else if (currentView === "bar") renderBarChart(currentTrendsData);
  else if (currentView === "pie") renderPieChart(currentTrendsData);
  else renderTableView(currentTrendsData);
}

/**
 * Fetches trend data and renders using the current view type.
 * Expects: { labels: string[], datasets: Array<{ topic: string, counts: number[] }> }
 *
 * To switch to live data: set USE_MOCK = false (or toggle the header switch).
 * Live endpoint: GET /api/trends
 */
async function loadTrends() {
  const errorEl = document.getElementById("trends-error");
  errorEl.classList.add("hidden");

  try {
    // ── Data source ──────────────────────────────────────────────────────
    // USE_MOCK = true  → MOCK_TRENDS (no network)
    // USE_MOCK = false → fetch("/api/trends")
    if (USE_MOCK) {
      currentTrendsData = MOCK_TRENDS;
    } else {
      const res = await fetch("/api/trends");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      currentTrendsData = await res.json();
    }
    // ────────────────────────────────────────────────────────────────────

    renderCurrentView();
    loadTrendSummary();   // update plain-English summary below chart
  } catch (err) {
    errorEl.textContent = `Failed to load trends: ${err.message}`;
    errorEl.classList.remove("hidden");
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// 5. AI Trend Summary
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Generates a plain-English summary from cached trend data.
 * Used in mock mode — no LLM call needed.
 *
 * Logic:
 *  - Rank topics by total mentions (sum of all weekly counts).
 *  - Find the fastest-growing topic (last 2 weeks vs previous 2 weeks).
 *  - Compose a short paragraph noting the top-3 topics and the momentum story.
 */
function generateMockTrendSummary(data) {
  // 1. Compute totals per topic
  const totals = data.datasets.map(ds => ({
    topic: ds.topic,
    total: ds.counts.reduce((s, n) => s + n, 0),
    counts: ds.counts,
  }));
  totals.sort((a, b) => b.total - a.total);

  const top3 = totals.slice(0, 3).map(t => topicLabel(t.topic));
  const grandTotal = totals.reduce((s, t) => s + t.total, 0);
  const topShare = ((totals[0].total / grandTotal) * 100).toFixed(0);

  // 2. Find fastest-growing topic (recent 2 weeks vs prior 2 weeks)
  const growthRanked = data.datasets.map(ds => {
    const n = ds.counts.length;
    const recent = ds.counts.slice(-2).reduce((s, v) => s + v, 0);
    const prior  = ds.counts.slice(-4, -2).reduce((s, v) => s + v, 0);
    const growth = prior > 0 ? ((recent - prior) / prior) * 100 : 0;
    return { topic: ds.topic, growth };
  });
  growthRanked.sort((a, b) => b.growth - a.growth);
  const fastest = growthRanked[0];
  const fastestLabel = topicLabel(fastest.topic);
  const fastestGrowth = fastest.growth.toFixed(0);

  // 3. Date range
  const firstDate = data.labels[0];
  const lastDate  = data.labels[data.labels.length - 1];
  const weekCount = data.labels.length;

  return `Across ${weekCount} weeks (${firstDate} → ${lastDate}), the top-3 most-discussed topics are **${top3[0]}**, **${top3[1]}**, and **${top3[2]}** — together accounting for the majority of research activity. **${top3[0]}** leads overall with ${topShare}% of total weekly mentions.\n\nThe fastest-growing topic over the most recent two-week window is **${fastestLabel}** (+${fastestGrowth}% vs the prior two weeks), suggesting increasing community interest and a likely surge in preprints or news coverage in the near term.\n\nOverall activity is trending upward across all categories, reflecting the rapid acceleration of Agentic AI research heading into Q1 2025.`;
}

/**
 * Loads and renders the AI Trend Summary block beneath the visualisation.
 *
 * ── Hook for live backend ──────────────────────────────────────────────────
 * To fetch a Groq-generated summary from the backend, implement:
 *   GET /api/trend-summary  →  { summary: string, source: "groq" | "mock" }
 *
 * Then uncomment the live fetch block inside the `else` branch below.
 * The fallback to local generation is automatic if the endpoint is unavailable.
 * Existing /api/trends, /api/papers, /api/refresh, /api/chat are unaffected.
 * ──────────────────────────────────────────────────────────────────────────
 */
async function loadTrendSummary() {
  if (!currentTrendsData) return;

  const summaryEl = document.getElementById("trend-ai-summary");
  const textEl    = document.getElementById("trend-ai-summary-text");
  const statusEl  = document.getElementById("trend-ai-summary-status");

  summaryEl.classList.remove("hidden");
  textEl.textContent = "Analysing trends…";
  statusEl.textContent = "";

  try {
    // ── Data source ──────────────────────────────────────────────────────
    // USE_MOCK = true  → generateMockTrendSummary() (no network)
    // USE_MOCK = false → try GET /api/trend-summary, fall back to local text
    // ────────────────────────────────────────────────────────────────────
    let summary, source;

    if (USE_MOCK) {
      summary = generateMockTrendSummary(currentTrendsData);
      source  = "mock";
    } else {
      // ── Live path: uncomment once /api/trend-summary is implemented ───
      // try {
      //   const res = await fetch("/api/trend-summary");
      //   if (!res.ok) throw new Error("unavailable");
      //   const json = await res.json();
      //   summary = json.summary;
      //   source  = json.source ?? "groq";
      // } catch (_) {
      //   summary = generateMockTrendSummary(currentTrendsData);
      //   source  = "local fallback";
      // }
      // ── Until endpoint exists: generate locally ───────────────────────
      summary = generateMockTrendSummary(currentTrendsData);
      source  = "local";
    }

    // Replace **bold** markers with <strong> for readability
    textEl.innerHTML = summary.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    statusEl.textContent = `· ${source}`;

  } catch (err) {
    textEl.textContent = "Summary unavailable.";
    statusEl.textContent = "";
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// 6. Papers feed
// ─────────────────────────────────────────────────────────────────────────────

function sentimentClass(score) {
  if (score > 0.1) return "pos";
  if (score < -0.1) return "neg";
  return "neu";
}

function sentimentLabel(score) {
  if (score > 0.1) return `▲ ${(score * 100).toFixed(0)}%`;
  if (score < -0.1) return `▼ ${(Math.abs(score) * 100).toFixed(0)}%`;
  return "neutral";
}

function renderPaperCard(paper) {
  const sc = sentimentClass(paper.sentiment);
  const tags = paper.topics
    .map(t => `<span class="tag">${topicLabel(t)}</span>`)
    .join("");

  return `
    <article class="paper-card">
      <h3><a href="${paper.url}" target="_blank" rel="noopener">${paper.title}</a></h3>
      <div class="paper-meta">
        <span>${paper.published_at}</span>
        <span class="sentiment-badge ${sc}">${sentimentLabel(paper.sentiment)}</span>
      </div>
      <p class="paper-summary">${paper.summary}</p>
      <div class="topic-tags">${tags}</div>
    </article>`;
}

/**
 * Fetches papers and renders the feed.
 * Expects: { papers: PaperItem[] }
 * PaperItem: { title, url, published_at, summary, topics: string[], sentiment: number }
 *
 * To switch to live data: set USE_MOCK = false (or toggle the header switch).
 * Live endpoint: GET /api/papers?topic=<filter>&limit=20
 */
async function loadPapers() {
  const listEl = document.getElementById("papers-list");
  const errorEl = document.getElementById("papers-error");
  const topicFilter = document.getElementById("topic-filter").value;

  errorEl.classList.add("hidden");
  listEl.innerHTML = `<div class="loading">Loading papers…</div>`;

  try {
    // ── Data source ──────────────────────────────────────────────────────
    // USE_MOCK = true  → MOCK_PAPERS (filtered in-memory)
    // USE_MOCK = false → fetch("/api/papers?topic=<filter>")
    let data;
    if (USE_MOCK) {
      let papers = MOCK_PAPERS.papers;
      if (topicFilter) {
        papers = papers.filter(p => p.topics.includes(topicFilter));
      }
      data = { papers };
    } else {
      const params = new URLSearchParams();
      if (topicFilter) params.set("topic", topicFilter);
      const res = await fetch(`/api/papers?${params.toString()}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      data = await res.json();
    }
    // ────────────────────────────────────────────────────────────────────

    if (data.papers.length === 0) {
      listEl.innerHTML = `<div class="loading">No papers found — try a different filter or refresh.</div>`;
      return;
    }

    listEl.innerHTML = data.papers.map(renderPaperCard).join("");
  } catch (err) {
    listEl.innerHTML = "";
    errorEl.textContent = `Failed to load papers: ${err.message}`;
    errorEl.classList.remove("hidden");
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// 7. View switcher event listeners
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Clicking a view button updates the active state and re-renders
 * from currentTrendsData — no network call needed.
 */
document.querySelectorAll(".view-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".view-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    currentView = btn.dataset.view;
    renderCurrentView();
  });
});

// ─────────────────────────────────────────────────────────────────────────────
// 8. Refresh button
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Calls POST /api/refresh (non-fatal if fails) then reloads both panels.
 * In mock mode the POST is skipped — data is re-rendered from MOCK_* objects.
 */
document.getElementById("refresh-btn").addEventListener("click", async () => {
  const btn = document.getElementById("refresh-btn");
  btn.disabled = true;
  btn.textContent = "Refreshing…";

  if (!USE_MOCK) {
    try {
      await fetch("/api/refresh", { method: "POST" });
    } catch (_) {
      // non-fatal — still reload the data panels
    }
  }

  await Promise.all([loadTrends(), loadPapers()]);
  setLastUpdated();
  btn.disabled = false;
  btn.textContent = "↻ Refresh Data";
});

// ─────────────────────────────────────────────────────────────────────────────
// 9. Topic filter (papers)
// ─────────────────────────────────────────────────────────────────────────────

document.getElementById("topic-filter").addEventListener("change", () => {
  loadPapers();
});

// ─────────────────────────────────────────────────────────────────────────────
// 9. Mock/Live toggle
// ─────────────────────────────────────────────────────────────────────────────

document.getElementById("mock-toggle").addEventListener("change", async (e) => {
  USE_MOCK = e.target.checked;
  const label = document.querySelector(".mock-toggle-label");
  label.textContent = USE_MOCK ? "Mock data" : "Live API";
  await Promise.all([loadTrends(), loadPapers()]);
  setLastUpdated();
});

// ─────────────────────────────────────────────────────────────────────────────
// 10. Floating chat drawer
// ─────────────────────────────────────────────────────────────────────────────

const chatDrawer   = document.getElementById("chat-drawer");
const chatBackdrop = document.getElementById("chat-backdrop");
const chatFab      = document.getElementById("chat-fab");

function openChat() {
  chatDrawer.classList.add("open");
  chatDrawer.setAttribute("aria-hidden", "false");
  chatBackdrop.classList.remove("hidden");
  chatFab.setAttribute("aria-label", "Close AI assistant");
  document.getElementById("chat-input").focus();
}

function closeChat() {
  chatDrawer.classList.remove("open");
  chatDrawer.setAttribute("aria-hidden", "true");
  chatBackdrop.classList.add("hidden");
  chatFab.setAttribute("aria-label", "Open AI assistant");
  chatFab.focus();
}

chatFab.addEventListener("click", () => {
  chatDrawer.classList.contains("open") ? closeChat() : openChat();
});

document.getElementById("chat-close").addEventListener("click", closeChat);

// Close on backdrop click (mobile)
chatBackdrop.addEventListener("click", closeChat);

// Close on Escape key
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && chatDrawer.classList.contains("open")) closeChat();
});

// ─────────────────────────────────────────────────────────────────────────────
// 11. Chat assistant
// ─────────────────────────────────────────────────────────────────────────────

/** In-memory conversation history sent with each request. */
const chatHistory = [];

function appendBubble(role, content, sources = [], toolCalls = []) {
  const container = document.getElementById("chat-messages");

  const bubble = document.createElement("div");
  bubble.className = `chat-bubble ${role}`;
  bubble.textContent = content;

  if (sources.length > 0) {
    const sourcesEl = document.createElement("div");
    sourcesEl.className = "chat-sources";
    sourcesEl.innerHTML =
      "<strong>Sources:</strong><br>" +
      sources
        .map(s => `<a href="${s.url}" target="_blank" rel="noopener">${s.title}</a>`)
        .join("");
    bubble.appendChild(sourcesEl);
  }

  if (toolCalls.length > 0) {
    const toolsEl = document.createElement("div");
    toolsEl.className = "chat-tools";
    toolsEl.textContent = `Tools used: ${toolCalls.join(", ")}`;
    bubble.appendChild(toolsEl);
  }

  container.appendChild(bubble);
  container.scrollTop = container.scrollHeight;
  return bubble;
}

function appendThinking() {
  return appendBubble("thinking", "Searching and reasoning…");
}

/**
 * Sends { message, history } to POST /api/chat and displays the response.
 * Response shape: { reply: string, sources: [{title,url}], tool_calls: string[] }
 *
 * In mock mode a canned reply is returned immediately (no network call).
 * In live mode the request is forwarded to POST /api/chat.
 */
document.getElementById("chat-form").addEventListener("submit", async (e) => {
  e.preventDefault();

  const input = document.getElementById("chat-input");
  const sendBtn = document.getElementById("chat-send");
  const errorEl = document.getElementById("chat-error");
  const message = input.value.trim();

  if (!message) return;

  errorEl.classList.add("hidden");
  input.value = "";
  sendBtn.disabled = true;

  appendBubble("user", message);
  chatHistory.push({ role: "user", content: message });

  const thinkingBubble = appendThinking();

  try {
    // ── Data source ──────────────────────────────────────────────────────
    // USE_MOCK = true  → getMockChatReply() — instant, no network
    // USE_MOCK = false → POST /api/chat with { message, history }
    let data;
    if (USE_MOCK) {
      // Simulate a small async delay so the thinking indicator is visible
      await new Promise(r => setTimeout(r, 600));
      data = getMockChatReply(message);
    } else {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, history: chatHistory.slice(0, -1) }),
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
        throw new Error(err.detail || `HTTP ${res.status}`);
      }

      data = await res.json();
    }
    // ────────────────────────────────────────────────────────────────────

    thinkingBubble.remove();
    appendBubble("assistant", data.reply, data.sources ?? [], data.tool_calls ?? []);
    chatHistory.push({ role: "assistant", content: data.reply });

  } catch (err) {
    thinkingBubble.remove();
    errorEl.textContent = `Assistant error: ${err.message}`;
    errorEl.classList.remove("hidden");
    chatHistory.pop();
  } finally {
    sendBtn.disabled = false;
    input.focus();
  }
});

// ─────────────────────────────────────────────────────────────────────────────
// 12. Initial load
// ─────────────────────────────────────────────────────────────────────────────

(async () => {
  await Promise.all([loadTrends(), loadPapers()]);
  setLastUpdated();
})();
