// ─────────────────────────────────────────────────────────────
//  DecisionLog — frontend
//  All API calls go to the FastAPI backend at API_BASE.
// ─────────────────────────────────────────────────────────────

// Local dev: frontend :3000, backend :8000. Deployed (Render): same origin.
const API_BASE =
  window.location.hostname === "localhost" && window.location.port === "3000"
    ? "http://localhost:8000"
    : window.location.origin;

// ── State ─────────────────────────────────────────────────────
let currentChannelId = null;
let messages = [];           // [{author, content}]
let pendingDraftId = null;   // decision ID waiting for confirm/dismiss
let samples = [];            // loaded from conversations.json

// ── DOM refs ──────────────────────────────────────────────────
const channelSelect     = document.getElementById("channel-select");
const messageInput      = document.getElementById("message-input");
const authorInput       = document.getElementById("author-input");
const sendBtn           = document.getElementById("send-btn");
const messagesEl        = document.getElementById("messages");
const analysisStatus    = document.getElementById("analysis-status");
const decisionsListEl   = document.getElementById("decisions-list");
const searchInput       = document.getElementById("search-input");
const searchBtn         = document.getElementById("search-btn");
const clearSearchBtn    = document.getElementById("clear-search-btn");
const captureOverlay    = document.getElementById("capture-overlay");
const capDecision       = document.getElementById("cap-decision");
const capContext        = document.getElementById("cap-context");
const capAlternatives   = document.getElementById("cap-alternatives");
const capRationale      = document.getElementById("cap-rationale");
const capOwner          = document.getElementById("cap-owner");
const capConfidenceBadge = document.getElementById("capture-confidence-badge");
const capConfirmBtn     = document.getElementById("cap-confirm-btn");
const capDismissBtn     = document.getElementById("cap-dismiss-btn");
const surfacingBanner   = document.getElementById("surfacing-banner");
const surfacingText     = document.getElementById("surfacing-text");
const surfacingViewBtn  = document.getElementById("surfacing-view-btn");
const surfacingDismissBtn = document.getElementById("surfacing-dismiss-btn");
const sampleSelect      = document.getElementById("sample-select");
const loadSampleBtn     = document.getElementById("load-sample-btn");
const clearBtn          = document.getElementById("clear-btn");

// ── Init ──────────────────────────────────────────────────────
async function init() {
  await loadChannels();
  await loadSamples();
}

async function loadChannels() {
  try {
    const channels = await api("GET", "/channels");
    channelSelect.innerHTML = channels.length === 0
      ? '<option value="">No channels yet (run seed.py)</option>'
      : channels.map(c => `<option value="${c.id}">${c.name}</option>`).join("");

    if (channels.length > 0) {
      currentChannelId = channels[0].id;
      await refreshDecisions();
    }
  } catch {
    channelSelect.innerHTML = '<option value="">Backend offline</option>';
  }
}

async function loadSamples() {
  try {
    const res = await fetch("conversations.json");
    samples = await res.json();
    sampleSelect.innerHTML =
      '<option value="">— pick a conversation —</option>' +
      samples.map((s, i) => `<option value="${i}">${s.label}</option>`).join("");
  } catch {
    sampleSelect.innerHTML = '<option value="">Could not load samples</option>';
  }
}

// ── Channel switch ────────────────────────────────────────────
channelSelect.addEventListener("change", async () => {
  currentChannelId = channelSelect.value || null;
  messages = [];
  renderMessages();
  setStatus("");
  hideSurfacing();
  if (currentChannelId) await refreshDecisions();
});

// ── Send message ──────────────────────────────────────────────
sendBtn.addEventListener("click", sendMessage);
messageInput.addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
});

async function sendMessage() {
  const content = messageInput.value.trim();
  const author  = authorInput.value.trim() || "User";
  if (!content || !currentChannelId) return;

  messages.push({ author, content });
  renderMessages();
  messageInput.value = "";
  await analyzeConversation();
}

async function analyzeConversation() {
  setStatus("Analysing…", "detecting");
  sendBtn.disabled = true;

  try {
    const result = await api("POST", `/channels/${currentChannelId}/analyze`, messages.map(m => ({
      content: m.content,
      author:  m.author,
    })));

    const { detection, draft, related } = result;

    if (related) showSurfacing(related);

    if (draft) {
      setStatus(`Decision detected (${pct(detection.confidence)} confidence) — confirm below`, "detecting");
      showCapture(draft, detection.confidence);
    } else {
      setStatus(
        detection.detected
          ? `Signal detected but confidence too low (${pct(detection.confidence)})`
          : "No decision detected",
        "no-decision"
      );
    }
  } catch (err) {
    if (err.status === 501) {
      setStatus(`Not implemented yet: ${err.detail}`, "error");
    } else {
      setStatus("Error contacting backend — is it running?", "error");
    }
  } finally {
    sendBtn.disabled = false;
  }
}

// ── Capture modal ─────────────────────────────────────────────
function showCapture(draft, confidence) {
  pendingDraftId = draft.id;
  capDecision.value     = draft.decision_text || "";
  capContext.value      = draft.context       || "";
  capAlternatives.value = (draft.alternatives || []).join(", ");
  capRationale.value    = draft.rationale     || "";
  capOwner.value        = draft.owner         || "";
  capConfidenceBadge.textContent = pct(confidence);
  captureOverlay.classList.remove("hidden");
}

capConfirmBtn.addEventListener("click", async () => {
  if (!pendingDraftId) return;
  capConfirmBtn.disabled = true;

  const update = {
    decision_text: capDecision.value.trim(),
    context:       capContext.value.trim(),
    alternatives:  capAlternatives.value.split(",").map(s => s.trim()).filter(Boolean),
    rationale:     capRationale.value.trim(),
    owner:         capOwner.value.trim(),
  };

  try {
    await api("POST", `/decisions/${pendingDraftId}/confirm`, update);
    captureOverlay.classList.add("hidden");
    pendingDraftId = null;
    setStatus("Decision saved ✓", "no-decision");
    await refreshDecisions();
  } catch {
    setStatus("Failed to save decision", "error");
  } finally {
    capConfirmBtn.disabled = false;
  }
});

capDismissBtn.addEventListener("click", async () => {
  if (!pendingDraftId) return;
  await api("POST", `/decisions/${pendingDraftId}/dismiss`);
  captureOverlay.classList.add("hidden");
  pendingDraftId = null;
  setStatus("Dismissed", "no-decision");
});

// Close on backdrop click
captureOverlay.addEventListener("click", e => {
  if (e.target === captureOverlay) {
    captureOverlay.classList.add("hidden");
  }
});

// ── Surfacing banner ──────────────────────────────────────────
let surfacingDecisionId = null;

function showSurfacing(decision) {
  surfacingDecisionId = decision.id;
  surfacingText.textContent =
    `"${decision.decision_text}" — decided ${timeAgo(decision.created_at)}`;
  surfacingBanner.classList.remove("hidden");
}

function hideSurfacing() {
  surfacingBanner.classList.add("hidden");
  surfacingDecisionId = null;
}

surfacingDismissBtn.addEventListener("click", hideSurfacing);

surfacingViewBtn.addEventListener("click", () => {
  if (!surfacingDecisionId) return;
  const card = document.getElementById(`decision-${surfacingDecisionId}`);
  if (card) {
    card.scrollIntoView({ behavior: "smooth" });
    card.classList.add("expanded");
    renderDecisionCard(card.__decisionData, true);
  }
  hideSurfacing();
});

// ── Decision log ──────────────────────────────────────────────
let decisionData = [];

async function refreshDecisions() {
  if (!currentChannelId) return;
  try {
    decisionData = await api("GET", `/channels/${currentChannelId}/decisions`);
    renderDecisions(decisionData);
  } catch {
    decisionsListEl.innerHTML = '<div class="empty-state">Could not load decisions</div>';
  }
}

function renderDecisions(decisions) {
  if (decisions.length === 0) {
    decisionsListEl.innerHTML = '<div class="empty-state">No decisions yet.<br />Start a conversation on the left.</div>';
    return;
  }
  decisionsListEl.innerHTML = "";
  decisions.forEach(d => {
    const card = buildDecisionCard(d, false);
    decisionsListEl.appendChild(card);
  });
}

function buildDecisionCard(d, expanded) {
  const card = document.createElement("div");
  card.className = "decision-card" + (expanded ? " expanded" : "");
  card.id = `decision-${d.id}`;
  card.__decisionData = d;
  renderDecisionCard(d, expanded, card);
  card.addEventListener("click", () => {
    const isExpanded = card.classList.toggle("expanded");
    renderDecisionCard(d, isExpanded, card);
  });
  return card;
}

function renderDecisionCard(d, expanded, card) {
  const confClass = d.confidence >= 0.9 ? "conf-high" : d.confidence >= 0.75 ? "conf-medium" : "conf-low";
  const tags = (d.tags || []).map(t => `<span class="tag">${t}</span>`).join("");
  const alts = (d.alternatives || []).length > 0
    ? `<ul class="alternatives-list">${d.alternatives.map(a => `<li>${a}</li>`).join("")}</ul>`
    : "<span class='detail-value' style='color:#9ca3af'>None recorded</span>";

  card.innerHTML = `
    <div class="card-top">
      <div class="card-title">${esc(d.decision_text)}</div>
      <span class="confidence-badge ${confClass}">${pct(d.confidence)}</span>
    </div>
    <div class="card-meta">
      <span>👤 ${esc(d.owner || "Unknown")}</span>
      <span>🕐 ${timeAgo(d.confirmed_at || d.created_at)}</span>
    </div>
    ${tags ? `<div class="card-tags">${tags}</div>` : ""}
    ${expanded ? `
    <div class="card-details">
      <div class="detail-row">
        <div class="detail-label">Context</div>
        <div class="detail-value">${esc(d.context || "—")}</div>
      </div>
      <div class="detail-row">
        <div class="detail-label">Alternatives considered</div>
        ${alts}
      </div>
      <div class="detail-row">
        <div class="detail-label">Rationale</div>
        <div class="detail-value">${esc(d.rationale || "—")}</div>
      </div>
    </div>
    ` : ""}
  `;
}

// ── Search ────────────────────────────────────────────────────
searchBtn.addEventListener("click", runSearch);
searchInput.addEventListener("keydown", e => {
  if (e.key === "Enter") runSearch();
});

async function runSearch() {
  const q = searchInput.value.trim();
  if (!q || !currentChannelId) return;

  searchBtn.disabled = true;
  searchBtn.textContent = "…";

  try {
    const result = await api("GET", `/channels/${currentChannelId}/search?q=${encodeURIComponent(q)}`);
    if (result.results.length === 0) {
      decisionsListEl.innerHTML = `<div class="empty-state">No results for "${esc(q)}"</div>`;
    } else {
      renderDecisions(result.results);
    }
  } catch (err) {
    if (err.status === 501) {
      decisionsListEl.innerHTML = `<div class="empty-state" style="color:#ef4444">${esc(err.detail)}</div>`;
    } else {
      decisionsListEl.innerHTML = '<div class="empty-state" style="color:#ef4444">Search failed</div>';
    }
  } finally {
    searchBtn.disabled = false;
    searchBtn.textContent = "Search";
  }
}

clearSearchBtn.addEventListener("click", () => {
  searchInput.value = "";
  renderDecisions(decisionData);
});

// ── Sample loader ─────────────────────────────────────────────
loadSampleBtn.addEventListener("click", () => {
  const idx = sampleSelect.value;
  if (idx === "") return;
  const sample = samples[parseInt(idx)];
  if (!sample) return;

  messages = sample.messages.map(m => ({ author: m.author, content: m.content }));
  renderMessages();
  setStatus(`Loaded: ${sample.label}. Click Send (or press Enter in the input) to analyse.`, "no-decision");
});

clearBtn.addEventListener("click", () => {
  messages = [];
  renderMessages();
  setStatus("");
  hideSurfacing();
});

// ── Render helpers ────────────────────────────────────────────
function renderMessages() {
  if (messages.length === 0) {
    messagesEl.innerHTML = '<div style="color:#9ca3af;font-size:13px;padding:20px;text-align:center">No messages yet. Type below or load a sample.</div>';
    return;
  }
  messagesEl.innerHTML = messages.map(m => `
    <div class="message">
      <div class="avatar">${esc(m.author.slice(0, 2))}</div>
      <div class="message-body">
        <div class="message-author">${esc(m.author)}</div>
        <div class="message-content">${esc(m.content)}</div>
      </div>
    </div>
  `).join("");
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function setStatus(text, cls = "") {
  analysisStatus.textContent = text;
  analysisStatus.className = cls;
}

// ── API client ────────────────────────────────────────────────
async function api(method, path, body) {
  const opts = { method, headers: { "Content-Type": "application/json" } };
  if (body !== undefined) opts.body = JSON.stringify(body);
  const res = await fetch(API_BASE + path, opts);
  const json = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(json.detail || res.statusText);
    err.status = res.status;
    err.detail = json.detail || res.statusText;
    throw err;
  }
  return json;
}

// ── Utils ─────────────────────────────────────────────────────
function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function pct(n) { return Math.round((n || 0) * 100) + "%"; }

function timeAgo(iso) {
  if (!iso) return "unknown";
  const diff = (Date.now() - new Date(iso)) / 1000;
  if (diff < 60)   return "just now";
  if (diff < 3600) return Math.round(diff / 60) + "m ago";
  if (diff < 86400) return Math.round(diff / 3600) + "h ago";
  return Math.round(diff / 86400) + "d ago";
}

// ── Boot ──────────────────────────────────────────────────────
init();
