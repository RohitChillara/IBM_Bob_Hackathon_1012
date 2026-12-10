/**
 * app.js — Agentic AI Trends Dashboard
 * Owner: Sohan
 *
 * Fetches data from the FastAPI backend and renders:
 *   - Trend timeline line chart  (Chart.js)  ← GET /api/trends
 *   - Papers feed card list                  ← GET /api/papers
 *
 * The Refresh button calls POST /api/refresh then re-renders both.
 */

// ── Colour palette for topics ─────────────────────────────────────────────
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

// ── Trends chart ──────────────────────────────────────────────────────────
let trendsChart = null;

async function loadTrends() {
  const errorEl = document.getElementById("trends-error");
  errorEl.classList.add("hidden");

  try {
    const res = await fetch("/api/trends");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    const ctx = document.getElementById("trends-chart").getContext("2d");

    if (trendsChart) trendsChart.destroy();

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
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            labels: { color: "#8892a4", font: { size: 12 } },
          },
        },
        scales: {
          x: {
            ticks: { color: "#8892a4", font: { size: 11 } },
            grid: { color: "#2a2d3a" },
          },
          y: {
            beginAtZero: true,
            ticks: { color: "#8892a4", font: { size: 11 }, stepSize: 1 },
            grid: { color: "#2a2d3a" },
          },
        },
      },
    });
  } catch (err) {
    errorEl.textContent = `Failed to load trends: ${err.message}`;
    errorEl.classList.remove("hidden");
  }
}

// ── Papers feed ───────────────────────────────────────────────────────────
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

async function loadPapers() {
  const listEl = document.getElementById("papers-list");
  const errorEl = document.getElementById("papers-error");
  errorEl.classList.add("hidden");
  listEl.innerHTML = `<div class="loading">Loading papers…</div>`;

  try {
    const res = await fetch("/api/papers");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    if (data.papers.length === 0) {
      listEl.innerHTML = `<div class="loading">No papers found — try refreshing.</div>`;
      return;
    }

    listEl.innerHTML = data.papers.map(renderPaperCard).join("");
  } catch (err) {
    listEl.innerHTML = "";
    errorEl.textContent = `Failed to load papers: ${err.message}`;
    errorEl.classList.remove("hidden");
  }
}

// ── Refresh button ────────────────────────────────────────────────────────
document.getElementById("refresh-btn").addEventListener("click", async () => {
  const btn = document.getElementById("refresh-btn");
  btn.disabled = true;
  btn.textContent = "Refreshing…";

  try {
    await fetch("/api/refresh", { method: "POST" });
  } catch (_) {
    // non-fatal — still reload the data
  }

  await Promise.all([loadTrends(), loadPapers()]);
  btn.disabled = false;
  btn.textContent = "↻ Refresh Data";
});

// ── Initial load ──────────────────────────────────────────────────────────
loadTrends();
loadPapers();

// ── Chat assistant ────────────────────────────────────────────────────────
const chatHistory = [];   // { role: "user"|"assistant", content: string }

function appendBubble(role, content, sources = [], toolCalls = []) {
  const container = document.getElementById("chat-messages");

  const bubble = document.createElement("div");
  bubble.className = `chat-bubble ${role}`;
  bubble.textContent = content;

  if (sources.length > 0) {
    const sourcesEl = document.createElement("div");
    sourcesEl.className = "chat-sources";
    sourcesEl.innerHTML = "<strong>Sources:</strong><br>" +
      sources.map(s => `<a href="${s.url}" target="_blank" rel="noopener">${s.title}</a>`).join("");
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

  // Show user bubble + add to history
  appendBubble("user", message);
  chatHistory.push({ role: "user", content: message });

  // Show thinking indicator
  const thinkingBubble = appendThinking();

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, history: chatHistory.slice(0, -1) }),
    });

    thinkingBubble.remove();

    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }

    const data = await res.json();
    appendBubble("assistant", data.reply, data.sources || [], data.tool_calls || []);
    chatHistory.push({ role: "assistant", content: data.reply });

  } catch (err) {
    thinkingBubble.remove();
    errorEl.textContent = `Assistant error: ${err.message}`;
    errorEl.classList.remove("hidden");
    // Remove last user message from history on error
    chatHistory.pop();
  } finally {
    sendBtn.disabled = false;
    input.focus();
  }
});
