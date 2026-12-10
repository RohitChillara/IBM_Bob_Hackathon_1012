/**
 * app.js — Agentic AI Trends Dashboard
 * Owner: Sohan
 *
 * All data comes from the live FastAPI backend.
 * Endpoints:
 *   GET  /api/trends    → { labels: string[], datasets: [{ topic, counts[] }] }
 *   GET  /api/papers    → { papers: [{ title, url, published_at, summary, topics[], sentiment, domain, subdomain }] }
 *   GET  /api/domains   → { domains: [{ domain, count, subdomains: [{ subdomain, count }] }] }
 *   POST /api/refresh   → triggers a fresh crawl (non-fatal if fails)
 *   POST /api/chat      → { message, history } → { reply, sources[{ title, url }], tool_calls[] }
 *   POST /api/summarise → { context, date_range_days } → { summary, data_points: { total_papers, top_subdomain, avg_sentiment } }
 */

// ─────────────────────────────────────────────────────────────────────────────
// 1. Domain / subdomain controlled vocabulary & colour palette
// ─────────────────────────────────────────────────────────────────────────────

/** Ordered list matching models.py DomainLabel — drives pill bar order. */
const DOMAIN_LABELS = [
  "healthcare",
  "finance",
  "legal",
  "software_engineering",
  "customer_service",
  "scientific_research",
  "education",
  "cybersecurity",
  "manufacturing",
  "general_research",
  "other",
];

/** Per-domain sub-areas — matches models.py DOMAIN_SUBDOMAIN_MAP. */
const DOMAIN_SUBDOMAIN_MAP = {
  healthcare:           ["clinical_decision_support", "drug_discovery", "medical_imaging", "patient_monitoring", "administrative_automation"],
  finance:              ["algorithmic_trading", "fraud_detection", "risk_assessment", "regulatory_compliance", "wealth_management"],
  legal:                ["contract_review", "legal_research", "compliance_monitoring", "litigation_support"],
  software_engineering: ["code_generation", "automated_testing", "devops_automation", "code_review", "documentation"],
  customer_service:     ["conversational_agents", "ticket_routing", "sentiment_analysis", "self_service_automation"],
  scientific_research:  ["literature_review", "hypothesis_generation", "lab_automation", "data_analysis"],
  education:            ["personalised_tutoring", "assessment_generation", "student_support", "curriculum_design"],
  cybersecurity:        ["threat_detection", "vulnerability_analysis", "incident_response", "phishing_simulation"],
  manufacturing:        ["predictive_maintenance", "process_optimisation", "quality_control", "supply_chain_planning"],
  general_research:     ["systematic_review", "knowledge_graph_construction", "experimental_design", "benchmarking"],
  other:                ["other"],
};

/** Accent colours per domain. */
const DOMAIN_COLOURS = {
  healthcare:           "#0ea5e9",
  finance:              "#10b981",
  legal:                "#f59e0b",
  software_engineering: "#6366f1",
  customer_service:     "#8b5cf6",
  scientific_research:  "#06b6d4",
  education:            "#f97316",
  cybersecurity:        "#ef4444",
  manufacturing:        "#84cc16",
  general_research:     "#3b82f6",
  other:                "#6b7280",
};

/** "software_engineering" → "Software Engineering" */
function titleCase(str) {
  return str.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
}

function domainColour(domain) {
  return DOMAIN_COLOURS[domain] ?? "#6b7280";
}

// ─────────────────────────────────────────────────────────────────────────────
// 2. Topic colour palette & helpers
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
  return titleCase(topic);
}

function setLastUpdated() {
  const el = document.getElementById("last-updated");
  const now = new Date();
  const timeStr = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  el.textContent = `Updated ${timeStr}`;
}

// ─────────────────────────────────────────────────────────────────────────────
// 3. Trends chart + view switcher (Line / Bar / Pie / Table)
// ─────────────────────────────────────────────────────────────────────────────

let trendsChart = null;
let currentTrendsData = null;  // cached so view switches don't re-fetch
let currentView = "bar";       // "bar" | "pie" | "table"

/** Shared Chart.js scale/plugin options for Line and Bar. */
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
        grid:  { color: "#2a2d3a" },
      },
      y: {
        beginAtZero: true,
        ticks: { color: "#8892a4", font: { size: 11 }, stepSize: 5 },
        grid:  { color: "#2a2d3a" },
      },
    },
  };
}

function destroyChart() {
  if (trendsChart) { trendsChart.destroy(); trendsChart = null; }
}

function renderBarChart(data) {
  destroyChart();
  const wrap = document.getElementById("trends-chart-wrap");
  wrap.classList.remove("hidden");
  document.getElementById("trends-table-wrap").classList.add("hidden");

  requestAnimationFrame(() => {
    const opts = chartBaseOptions();
    // x-axis = time periods (human-readable from backend), one dataset per topic — no stacking
    opts.plugins.legend = {
      position: "bottom",
      labels: { color: "#8892a4", font: { size: 10.5 }, padding: 10,
                boxWidth: 10, boxHeight: 10, usePointStyle: true, pointStyle: "rect" },
    };
    opts.plugins.tooltip = {
      mode: "index",
      intersect: false,
      backgroundColor: "#1e2130",
      borderColor: "#2a2d3a",
      borderWidth: 1,
      titleColor: "#e2e8f0",
      bodyColor: "#8892a4",
      padding: 10,
    };
    opts.scales.x.ticks.maxRotation = 35;
    opts.scales.x.ticks.minRotation = 0;

    trendsChart = new Chart(
      document.getElementById("trends-chart").getContext("2d"),
      {
        type: "bar",
        data: {
          labels: data.labels,   // human-readable date strings from backend
          datasets: data.datasets.map(ds => ({
            label: topicLabel(ds.topic),
            data: ds.counts,
            backgroundColor: topicColour(ds.topic) + "cc",
            borderColor: topicColour(ds.topic),
            borderWidth: 1,
            borderRadius: 3,
          })),
        },
        options: opts,
      }
    );
  });
}

function renderTableView(data) {
  destroyChart();
  document.getElementById("trends-chart-wrap").classList.add("hidden");
  document.getElementById("trends-table-wrap").classList.remove("hidden");

  document.getElementById("trends-table-head").innerHTML =
    `<th class="topic-col">Topic</th>` +
    data.labels.map(l => `<th>${l}</th>`).join("");

  document.getElementById("trends-table-body").innerHTML =
    data.datasets.map(ds => {
      const cells = ds.counts.map(c => `<td>${c}</td>`).join("");
      return `<tr>
        <td class="topic-name" style="border-left: 3px solid ${topicColour(ds.topic)}">
          ${topicLabel(ds.topic)}
        </td>${cells}
      </tr>`;
    }).join("");
}

function renderPieChart(data) {
  destroyChart();
  const chartWrap = document.getElementById("trends-chart-wrap");
  chartWrap.classList.remove("hidden");
  chartWrap.classList.add("pie-view");
  document.getElementById("trends-table-wrap").classList.add("hidden");

  const labels  = data.datasets.map(ds => topicLabel(ds.topic));
  const totals  = data.datasets.map(ds => ds.counts.reduce((s, n) => s + n, 0));
  const colours = data.datasets.map(ds => topicColour(ds.topic));

  requestAnimationFrame(() => {
    trendsChart = new Chart(
      document.getElementById("trends-chart").getContext("2d"),
      {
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
              labels: { color: "#8892a4", font: { size: 11 }, padding: 14, boxWidth: 12, usePointStyle: true, pointStyle: "circle" },
            },
            tooltip: {
              backgroundColor: "#1e2130",
              borderColor: "#2a2d3a",
              borderWidth: 1,
              titleColor: "#e2e8f0",
              bodyColor: "#8892a4",
              padding: 10,
              callbacks: {
                label: ctx => {
                  const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
                  const pct = ((ctx.parsed / total) * 100).toFixed(1);
                  return ` ${ctx.label}: ${ctx.parsed} (${pct}%)`;
                },
              },
            },
          },
        },
      }
    );
  });
}

function renderCurrentView() {
  if (!currentTrendsData) return;
  if (currentView !== "pie") {
    document.getElementById("trends-chart-wrap").classList.remove("pie-view");
  }
  if      (currentView === "bar")   renderBarChart(currentTrendsData);
  else if (currentView === "pie")   renderPieChart(currentTrendsData);
  else                              renderTableView(currentTrendsData);
}

async function loadTrends() {
  const errorEl = document.getElementById("trends-error");
  const emptyEl = document.getElementById("trends-empty");
  errorEl.classList.add("hidden");
  emptyEl.classList.add("hidden");

  try {
    const res = await fetch("/api/trends");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    currentTrendsData = await res.json();

    if (!currentTrendsData.datasets?.length) {
      // No data yet — neutral empty state (not an error)
      destroyChart();
      document.getElementById("trends-chart-wrap").classList.add("hidden");
      document.getElementById("trends-table-wrap").classList.add("hidden");
      document.getElementById("trend-ai-summary").classList.add("hidden");
      emptyEl.classList.remove("hidden");
      return;
    }

    renderCurrentView();
    loadTrendSummary();
  } catch (err) {
    errorEl.textContent = `Could not load trends: ${err.message}`;
    errorEl.classList.remove("hidden");
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// 4. AI Trend Summary (computed locally from live trends data)
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Derives a plain-English summary from the live trend data already in
 * currentTrendsData — no additional network call required.
 */
function computeTrendSummary(data) {
  const totals = data.datasets
    .map(ds => ({ topic: ds.topic, total: ds.counts.reduce((s, n) => s + n, 0) }))
    .sort((a, b) => b.total - a.total);

  const top3 = totals.slice(0, 3).map(t => topicLabel(t.topic));
  const grandTotal = totals.reduce((s, t) => s + t.total, 0);
  if (grandTotal === 0) return null;
  const topShare = ((totals[0].total / grandTotal) * 100).toFixed(0);

  const growthRanked = data.datasets.map(ds => {
    const recent = ds.counts.slice(-2).reduce((s, v) => s + v, 0);
    const prior  = ds.counts.slice(-4, -2).reduce((s, v) => s + v, 0);
    return { topic: ds.topic, growth: prior > 0 ? ((recent - prior) / prior) * 100 : 0 };
  }).sort((a, b) => b.growth - a.growth);

  const fastest = growthRanked[0];
  const firstDate = data.labels[0];
  const lastDate  = data.labels[data.labels.length - 1];
  const weekCount = data.labels.length;

  return `Across ${weekCount} weeks (${firstDate} → ${lastDate}), the top-3 topics are **${top3[0]}**, **${top3[1]}**, and **${top3[2]}** — **${top3[0]}** leads with ${topShare}% of total mentions. The fastest-growing topic in the most recent two-week window is **${topicLabel(fastest.topic)}** (+${fastest.growth.toFixed(0)}% vs prior two weeks).`;
}

function loadTrendSummary() {
  if (!currentTrendsData) return;

  const summaryEl = document.getElementById("trend-ai-summary");
  const textEl    = document.getElementById("trend-ai-summary-text");
  const statusEl  = document.getElementById("trend-ai-summary-status");

  const summary = computeTrendSummary(currentTrendsData);
  if (!summary) { summaryEl.classList.add("hidden"); return; }

  summaryEl.classList.remove("hidden");
  textEl.innerHTML = summary.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  statusEl.textContent = "· live";
}

// ─────────────────────────────────────────────────────────────────────────────
// 5. Domain Breakdown chart
// ─────────────────────────────────────────────────────────────────────────────

let domainChart = null;
let currentDomainsData = null;

function destroyDomainChart() {
  if (domainChart) { domainChart.destroy(); domainChart = null; }
}

async function loadDomains() {
  const errorEl = document.getElementById("domain-error");
  const emptyEl = document.getElementById("domain-empty");
  errorEl.classList.add("hidden");
  emptyEl.classList.add("hidden");

  try {
    const res = await fetch("/api/domains");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    currentDomainsData = await res.json();

    if (!currentDomainsData.domains?.length) {
      destroyDomainChart();
      document.getElementById("domain-chart-wrap").classList.add("hidden");
      emptyEl.classList.remove("hidden");
      return;
    }

    document.getElementById("domain-chart-wrap").classList.remove("hidden");
    renderDomainChart(currentDomainsData);
  } catch (err) {
    errorEl.textContent = `Could not load domain data: ${err.message}`;
    errorEl.classList.remove("hidden");
  }
}

function renderDomainChart(data) {
  destroyDomainChart();

  const sorted  = [...data.domains].sort((a, b) => b.count - a.count);
  const labels  = sorted.map(d => titleCase(d.domain));
  const counts  = sorted.map(d => d.count);
  const colours = sorted.map(d => domainColour(d.domain));

  // Dynamically size the chart so every label gets ~28px of vertical room.
  const minHeight = Math.max(260, sorted.length * 38);
  const wrap = document.getElementById("domain-chart-wrap");
  wrap.style.height = minHeight + "px";

  requestAnimationFrame(() => {
    domainChart = new Chart(
      document.getElementById("domain-chart").getContext("2d"),
      {
        type: "bar",
        data: {
          labels,
          datasets: [{
            label: "Papers",
            data: counts,
            backgroundColor: colours.map(c => c + "cc"),
            borderColor: colours,
            borderWidth: 1,
            borderRadius: 4,
          }],
        },
        options: {
          indexAxis: "y",
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: "#1e2130",
              borderColor: "#2a2d3a",
              borderWidth: 1,
              titleColor: "#e2e8f0",
              bodyColor: "#8892a4",
              padding: 10,
              callbacks: {
                label: ctx => ` ${ctx.parsed.x} paper${ctx.parsed.x !== 1 ? "s" : ""}`,
              },
            },
          },
          scales: {
            x: {
              beginAtZero: true,
              ticks: { color: "#8892a4", font: { size: 11 }, precision: 0 },
              grid:  { color: "#2a2d3a" },
            },
            y: {
              ticks: { color: "#c8d0dc", font: { size: 12 } },
              grid:  { display: false },
            },
          },
        },
      }
    );
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// 6. Domain filter pill bar + subdomain dropdown
// ─────────────────────────────────────────────────────────────────────────────

let activeDomain = "";   // "" = All

/**
 * Render pill buttons for each domain present in currentDomainsData.
 * Domains not returned by the API are shown as disabled.
 */
function buildDomainPills() {
  const container = document.getElementById("domain-pills");

  const presentDomains = new Set(
    (currentDomainsData?.domains ?? []).map(d => d.domain)
  );

  const pills = [{ key: "", label: "All" }, ...DOMAIN_LABELS.map(d => ({ key: d, label: titleCase(d) }))];

  container.innerHTML = pills.map(({ key, label }) => {
    const isActive  = key === activeDomain;
    const isPresent = key === "" || presentDomains.has(key);
    const colour    = key ? domainColour(key) : "";
    const inlineStyle = isActive && colour ? `background:${colour};` : "";

    return `<button
      class="domain-pill${isActive ? " active" : ""}"
      data-domain="${key}"
      style="${inlineStyle}"
      ${!isPresent ? "disabled" : ""}
      title="${label}"
    >${label}</button>`;
  }).join("");

  container.querySelectorAll(".domain-pill:not([disabled])").forEach(btn => {
    btn.addEventListener("click", () => {
      activeDomain = btn.dataset.domain;
      buildDomainPills();
      updateSubdomainDropdown();
      loadPapers();
    });
  });
}

/**
 * Populate the subdomain dropdown from currentDomainsData for the active domain.
 * Only subdomains present in the API response are offered.
 */
function updateSubdomainDropdown() {
  const select   = document.getElementById("subdomain-filter");
  const previous = select.value;

  let available = [];
  if (activeDomain) {
    const domainEntry = (currentDomainsData?.domains ?? []).find(d => d.domain === activeDomain);
    if (domainEntry) {
      // Guard: subdomains may be null/missing in some backend responses
      const subdSet = new Set((domainEntry.subdomains ?? []).map(s => s.subdomain));
      available = (DOMAIN_SUBDOMAIN_MAP[activeDomain] ?? []).filter(s => subdSet.has(s));
    }
  }

  select.innerHTML = `<option value="">All subdomains</option>` +
    available.map(s => `<option value="${s}">${titleCase(s)}</option>`).join("");

  if (available.includes(previous)) select.value = previous;
}

// ─────────────────────────────────────────────────────────────────────────────
// 7. Papers feed
// ─────────────────────────────────────────────────────────────────────────────

function sentimentClass(score) {
  if (score > 0.1)  return "pos";
  if (score < -0.1) return "neg";
  return "neu";
}

function sentimentLabel(score) {
  if (score > 0.1)  return `▲ ${(score * 100).toFixed(0)}%`;
  if (score < -0.1) return `▼ ${(Math.abs(score) * 100).toFixed(0)}%`;
  return "neutral";
}

function renderPaperCard(paper) {
  // Defensive null handling — every field may be absent from the live API response
  const sentiment = paper.sentiment ?? 0;
  const sc        = sentimentClass(sentiment);
  const tags      = (paper.topics ?? [])
    .map(t => `<span class="tag">${topicLabel(t)}</span>`)
    .join("");

  let badges = "";
  if (paper.domain) {
    const col = domainColour(paper.domain);
    badges += `<span class="domain-badge" style="background:${col}">${titleCase(paper.domain)}</span>`;
  }
  if (paper.subdomain) {
    const col = domainColour(paper.domain || "other");
    badges += `<span class="subdomain-badge" style="background:${col}">${titleCase(paper.subdomain)}</span>`;
  }

  // Escape title/summary to prevent XSS from API data
  const safeTitle   = (paper.title   ?? "Untitled").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const safeSummary = (paper.summary ?? "").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const safeUrl     = paper.url ?? "#";
  const safeDate    = paper.published_at ?? "";

  return `
    <article class="paper-card">
      <h3><a href="${safeUrl}" target="_blank" rel="noopener">${safeTitle}</a></h3>
      ${badges ? `<div class="paper-badges">${badges}</div>` : ""}
      <div class="paper-meta">
        <span>${safeDate}</span>
        <span class="sentiment-badge ${sc}">${sentimentLabel(sentiment)}</span>
      </div>
      <p class="paper-summary">${safeSummary}</p>
      ${tags ? `<div class="topic-tags">${tags}</div>` : ""}
    </article>`;
}

/**
 * Fetches papers from GET /api/papers with domain, subdomain, and topic filters.
 * Query params: domain=, subdomain=, topic=
 */
async function loadPapers() {
  const listEl          = document.getElementById("papers-list");
  const errorEl         = document.getElementById("papers-error");
  const topicFilter     = document.getElementById("topic-filter").value;
  const subdomainFilter = document.getElementById("subdomain-filter").value;

  errorEl.classList.add("hidden");
  listEl.innerHTML = `<div class="loading">Loading papers…</div>`;

  try {
    const params = new URLSearchParams();
    if (activeDomain)    params.set("domain",    activeDomain);
    if (subdomainFilter) params.set("subdomain", subdomainFilter);
    if (topicFilter)     params.set("topic",     topicFilter);

    const res = await fetch(`/api/papers?${params.toString()}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    if (!data.papers?.length) {
      listEl.innerHTML = `<div class="empty-state">No papers found — try broadening the filters or click <strong>↻ Refresh Data</strong>.</div>`;
      return;
    }

    listEl.innerHTML = data.papers.map(renderPaperCard).join("");
  } catch (err) {
    listEl.innerHTML = "";
    errorEl.textContent = `Could not load papers: ${err.message}`;
    errorEl.classList.remove("hidden");
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// 8. Summarise This View  →  POST /api/summarise
// ─────────────────────────────────────────────────────────────────────────────

document.getElementById("summarise-btn").addEventListener("click", async () => {
  const btn       = document.getElementById("summarise-btn");
  const box       = document.getElementById("summarise-box");
  const textEl    = document.getElementById("summarise-text");
  const statusEl  = document.getElementById("summarise-status");
  const dpEl      = document.getElementById("summarise-datapoints");
  const errorEl   = document.getElementById("summarise-error");

  errorEl.classList.add("hidden");
  box.classList.remove("hidden");
  textEl.innerHTML = "Summarising…";
  dpEl.classList.add("hidden");
  btn.disabled = true;
  statusEl.textContent = "";

  try {
    const topicFilter     = document.getElementById("topic-filter").value;
    const subdomainFilter = document.getElementById("subdomain-filter").value;
    const contextParts    = [];
    if (activeDomain)    contextParts.push(activeDomain);
    if (subdomainFilter) contextParts.push(subdomainFilter);
    if (topicFilter)     contextParts.push(topicFilter);
    const context = contextParts.join(", ") || "all";

    const res = await fetch("/api/summarise", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ context, date_range_days: 7 }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const result = await res.json();

    // Guard: summary may be missing if the backend returns a partial response
    const summaryText = result.summary ?? "No summary returned by the server.";
    textEl.innerHTML = summaryText.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    statusEl.textContent = "· groq";

    const dp    = result.data_points ?? {};
    const chips = [
      { label: "Total papers",  value: dp.total_papers  ?? "—" },
      { label: "Top subdomain", value: dp.top_subdomain ?? "—" },
      {
        label: "Avg sentiment",
        value: dp.avg_sentiment != null ? `${(dp.avg_sentiment * 100).toFixed(0)}%` : "—",
      },
    ];

    dpEl.innerHTML = chips.map(c => `
      <div class="datapoint">
        <div class="datapoint-label">${c.label}</div>
        <div class="datapoint-value">${c.value}</div>
      </div>`).join("");
    dpEl.classList.remove("hidden");

  } catch (err) {
    textEl.textContent = "";
    errorEl.textContent = `Summarise failed: ${err.message}`;
    errorEl.classList.remove("hidden");
    box.classList.add("hidden");
  } finally {
    btn.disabled = false;
  }
});

// ─────────────────────────────────────────────────────────────────────────────
// 9. View switcher
// ─────────────────────────────────────────────────────────────────────────────

document.querySelectorAll(".view-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".view-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    currentView = btn.dataset.view;
    renderCurrentView();
  });
});

// ─────────────────────────────────────────────────────────────────────────────
// 10. Refresh button  →  POST /api/refresh
// ─────────────────────────────────────────────────────────────────────────────

document.getElementById("refresh-btn").addEventListener("click", async () => {
  const btn = document.getElementById("refresh-btn");
  btn.disabled = true;
  btn.textContent = "Refreshing…";

  try {
    await fetch("/api/refresh", { method: "POST" });
  } catch (_) {
    // non-fatal — still reload panels even if refresh POST fails
  }

  await Promise.all([loadTrends(), loadDomains(), loadPapers()]);
  buildDomainPills();
  updateSubdomainDropdown();
  setLastUpdated();
  btn.disabled = false;
  btn.textContent = "↻ Refresh Data";
});

// ─────────────────────────────────────────────────────────────────────────────
// 11. Filter change listeners
// ─────────────────────────────────────────────────────────────────────────────

document.getElementById("topic-filter").addEventListener("change", () => loadPapers());
document.getElementById("subdomain-filter").addEventListener("change", () => loadPapers());

// ─────────────────────────────────────────────────────────────────────────────
// 12. Floating chat drawer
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
chatBackdrop.addEventListener("click", closeChat);
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && chatDrawer.classList.contains("open")) closeChat();
});

// ─────────────────────────────────────────────────────────────────────────────
// 13. Chat assistant  →  POST /api/chat
// ─────────────────────────────────────────────────────────────────────────────

const chatHistory = [];

/**
 * Minimal markdown → HTML converter for assistant replies.
 * Handles: headings, **bold**, *italic*, `code`, bullet lists, newlines.
 * Input is escaped first so no raw HTML from the LLM can leak through.
 */
function markdownToHtml(text) {
  return text
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")  // escape HTML first
    .replace(/^#{1,3} (.+)$/gm,    "<strong>$1</strong>")                // # / ## / ### → bold
    .replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>")                // **bold**
    .replace(/\*([^*\n]+)\*/g,     "<em>$1</em>")                        // *italic*
    .replace(/`([^`\n]+)`/g,       "<code>$1</code>")                    // `code`
    .replace(/^[ \t]*[-*] (.+)$/gm,"• $1")                               // - item → • item
    .replace(/\n/g,                "<br>");                               // newlines → <br>
}

function appendBubble(role, content, sources = [], toolCalls = []) {
  const container = document.getElementById("chat-messages");
  const bubble    = document.createElement("div");
  bubble.className = `chat-bubble ${role}`;

  // Assistant replies may contain markdown — render it safely.
  // All other roles (user, thinking) use plain text.
  if (role === "assistant") {
    bubble.innerHTML = markdownToHtml(content);
  } else {
    bubble.textContent = content;
  }

  if (sources.length > 0) {
    const sourcesEl = document.createElement("div");
    sourcesEl.className = "chat-sources";
    sourcesEl.innerHTML =
      "<strong>Sources:</strong><br>" +
      sources.map(s => `<a href="${s.url}" target="_blank" rel="noopener">${s.title}</a>`).join("");
    bubble.appendChild(sourcesEl);
  }

  if (toolCalls.length > 0) {
    const toolsEl = document.createElement("div");
    toolsEl.className = "chat-tools";
    toolsEl.innerHTML =
      `<span class="chat-tools-label">Tools called:</span>` +
      toolCalls.map(t => `<span class="chat-tool-pill">${t.replace(/_/g, " ")}</span>`).join("");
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
 * Render the agent's intermediate reasoning trace as a collapsible <details> block.
 * steps: Array of { type: "thinking"|"tool_call"|"tool_result", tool, content }
 */
function appendStepsTrace(steps) {
  const container = document.getElementById("chat-messages");

  const wrap = document.createElement("div");
  wrap.className = "agent-trace";

  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.className = "agent-trace-summary";

  // Count tool calls for the summary label
  const toolCalls = steps.filter(s => s.type === "tool_call");
  const toolNames = [...new Set(toolCalls.map(s => s.tool.replace(/_/g, " ")))];
  summary.innerHTML =
    `<span class="agent-trace-icon">⚙</span> ` +
    `Reasoning trace · ${steps.length} steps` +
    (toolNames.length ? ` · <span class="agent-trace-tools">${toolNames.join(", ")}</span>` : "");

  details.appendChild(summary);

  steps.forEach(step => {
    const row = document.createElement("div");
    row.className = `agent-step agent-step-${step.type}`;

    if (step.type === "thinking") {
      row.innerHTML =
        `<span class="agent-step-label">💭 Thinking</span>` +
        `<div class="agent-step-content">${markdownToHtml(step.content)}</div>`;

    } else if (step.type === "tool_call") {
      const toolLabel = step.tool.replace(/_/g, " ");
      const argsHtml  = step.content
        ? `<code class="agent-step-args">${step.content.replace(/</g,"&lt;")}</code>`
        : "";
      row.innerHTML =
        `<span class="agent-step-label">🔧 Calling <strong>${toolLabel}</strong></span>` +
        (argsHtml ? `<div class="agent-step-content">${argsHtml}</div>` : "");

    } else if (step.type === "tool_result") {
      const toolLabel = step.tool.replace(/_/g, " ");
      row.innerHTML =
        `<span class="agent-step-label">📄 Result from <strong>${toolLabel}</strong></span>` +
        `<div class="agent-step-content agent-step-result">${step.content.replace(/</g,"&lt;")}</div>`;
    }

    details.appendChild(row);
  });

  wrap.appendChild(details);
  container.appendChild(wrap);
  container.scrollTop = container.scrollHeight;
}

document.getElementById("chat-form").addEventListener("submit", async e => {
  e.preventDefault();

  const input   = document.getElementById("chat-input");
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

  // Live step trace — built incrementally as SSE events arrive
  let traceSteps  = [];
  let traceWrap   = null;    // .agent-trace DOM node, created on first step
  let traceDetails = null;
  let traceSummary = null;

  // Streaming reply bubble — created on first token
  let replyBubble  = null;
  let replyText    = "";

  function ensureTrace() {
    if (traceWrap) return;
    const container = document.getElementById("chat-messages");
    traceWrap    = document.createElement("div");
    traceWrap.className = "agent-trace";
    traceDetails = document.createElement("details");
    traceDetails.open = true;   // expanded while streaming, collapsed when done
    traceSummary = document.createElement("summary");
    traceSummary.className = "agent-trace-summary";
    traceSummary.innerHTML = `<span class="agent-trace-icon">⚙</span> Reasoning…`;
    traceDetails.appendChild(traceSummary);
    traceWrap.appendChild(traceDetails);
    container.appendChild(traceWrap);
    container.scrollTop = container.scrollHeight;
  }

  function appendTraceStep(step) {
    ensureTrace();
    traceSteps.push(step);
    const row = document.createElement("div");
    row.className = `agent-step agent-step-${step.step_type}`;
    if (step.step_type === "tool_call") {
      const label = step.tool.replace(/_/g, " ");
      const args  = step.content
        ? `<div class="agent-step-content"><code class="agent-step-args">${step.content.replace(/</g,"&lt;")}</code></div>`
        : "";
      row.innerHTML = `<span class="agent-step-label">🔧 Calling <strong>${label}</strong></span>${args}`;
    } else {
      const label = step.tool.replace(/_/g, " ");
      row.innerHTML =
        `<span class="agent-step-label">📄 Result from <strong>${label}</strong></span>` +
        `<div class="agent-step-content agent-step-result">${step.content.replace(/</g,"&lt;")}</div>`;
    }
    traceDetails.appendChild(row);
    document.getElementById("chat-messages").scrollTop = 99999;
  }

  function finaliseTrace(toolCalls) {
    if (!traceSummary) return;
    const names = [...new Set(traceSteps.filter(s => s.step_type === "tool_call").map(s => s.tool.replace(/_/g," ")))];
    traceSummary.innerHTML =
      `<span class="agent-trace-icon">⚙</span> ` +
      `Reasoning trace · ${traceSteps.length} steps` +
      (names.length ? ` · <span class="agent-trace-tools">${names.join(", ")}</span>` : "");
    traceDetails.open = false;   // collapse once answer arrives
  }

  function ensureReplyBubble() {
    if (replyBubble) return;
    const container = document.getElementById("chat-messages");
    replyBubble = document.createElement("div");
    replyBubble.className = "chat-bubble assistant";
    container.appendChild(replyBubble);
    container.scrollTop = container.scrollHeight;
  }

  try {
    const res = await fetch("/api/chat/stream", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ message, history: chatHistory.slice(0, -1) }),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }

    thinkingBubble.remove();

    // Read the SSE stream line-by-line
    const reader  = res.body.getReader();
    const decoder = new TextDecoder();
    let   buf     = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });

      // SSE events are separated by double newlines
      const parts = buf.split("\n\n");
      buf = parts.pop();   // keep the incomplete last chunk

      for (const part of parts) {
        const line = part.trim();
        if (!line.startsWith("data:")) continue;
        let evt;
        try { evt = JSON.parse(line.slice(5).trim()); } catch { continue; }

        if (evt.type === "step") {
          appendTraceStep(evt);

        } else if (evt.type === "token") {
          ensureReplyBubble();
          replyText += evt.token;
          replyBubble.innerHTML = markdownToHtml(replyText);
          document.getElementById("chat-messages").scrollTop = 99999;

        } else if (evt.type === "done") {
          finaliseTrace(evt.tool_calls ?? []);

          // Attach sources and tool-call pills to the reply bubble
          const sources   = evt.sources   ?? [];
          const toolCalls = evt.tool_calls ?? [];
          if (sources.length) {
            const sourcesEl = document.createElement("div");
            sourcesEl.className = "chat-sources";
            sourcesEl.innerHTML =
              "<strong>Sources:</strong><br>" +
              sources.map(s => `<a href="${s.url}" target="_blank" rel="noopener">${s.title}</a>`).join("");
            replyBubble.appendChild(sourcesEl);
          }
          if (toolCalls.length) {
            const toolsEl = document.createElement("div");
            toolsEl.className = "chat-tools";
            toolsEl.innerHTML =
              `<span class="chat-tools-label">Tools called:</span>` +
              toolCalls.map(t => `<span class="chat-tool-pill">${t.replace(/_/g," ")}</span>`).join("");
            replyBubble.appendChild(toolsEl);
          }

          chatHistory.push({ role: "assistant", content: replyText });

          if (toolCalls.includes("search_arxiv")) {
            await Promise.all([loadTrends(), loadDomains(), loadPapers()]);
            buildDomainPills();
            updateSubdomainDropdown();
            setLastUpdated();
          }

        } else if (evt.type === "error") {
          throw new Error(evt.message);
        }
      }
    }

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
// 14. Initial load
// ─────────────────────────────────────────────────────────────────────────────

(async () => {
  await Promise.all([loadTrends(), loadDomains(), loadPapers()]);
  buildDomainPills();
  updateSubdomainDropdown();
  setLastUpdated();
})();
