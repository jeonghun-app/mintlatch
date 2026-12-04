"use strict";

const dataUrl = "./data/cases.json";
const caseList = document.getElementById("case-list");
const caseDetail = document.getElementById("case-detail");
const caseCount = document.getElementById("case-count");
const captureTime = document.getElementById("capture-time");
const viewStatus = document.getElementById("view-status");
let cases = [];
let selectedIndex = -1;

function node(tag, className, value) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (value !== undefined && value !== null) item.textContent = String(value);
  return item;
}
function add(parent, ...children) {
  for (const child of children) parent.appendChild(child);
  return parent;
}
function valueOrDash(value) {
  return value === undefined || value === null || value === "" ? "Not recorded" : String(value);
}
function safeUrl(value) {
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : null;
  } catch {
    return null;
  }
}
function dateLabel(value) {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.valueOf())
    ? String(value)
    : new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }).format(date) + " UTC";
}
function verdictClass(verdict) {
  return {
    MATCH: "verdict-match",
    MISMATCH: "verdict-mismatch",
    INCONCLUSIVE: "verdict-inconclusive"
  }[verdict] || "verdict-inconclusive";
}
function makeBadge(verdict) {
  return node("span", "verdict-badge " + verdictClass(verdict), valueOrDash(verdict));
}
function section(title, extraClass) {
  const wrapper = node("section", "detail-card detail-section" + (extraClass ? " " + extraClass : ""));
  add(wrapper, node("h4", "", title));
  return wrapper;
}
function evidenceLink(sourceId, sourceMap) {
  if (!sourceId) return node("span", "source-meta", "No source reference recorded");
  const source = sourceMap.get(String(sourceId));
  if (!source) return node("span", "source-meta", "Source reference unavailable");
  const link = node("a", "evidence-link", "Jump to source: " + valueOrDash(source.label));
  link.href = "#source-" + source.index;
  return link;
}
function validCommand(coinId, mint) {
  // Reject shell metacharacters and require a base58 value that decodes to 32 bytes.
  if (!/^[a-z0-9][a-z0-9-]{0,127}$/.test(coinId) || !/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(mint)) return false;
  const alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
  let number = 0n;
  for (const character of mint) number = number * 58n + BigInt(alphabet.indexOf(character));
  let bytes = 0;
  while (number > 0n) { number >>= 8n; bytes++; }
  return mint.match(/^1*/)[0].length + bytes === 32;
}
async function copyText(value) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(value);
    return;
  }
  const input = document.createElement("textarea");
  input.value = value;
  input.setAttribute("readonly", "");
  input.style.position = "fixed";
  input.style.opacity = "0";
  document.body.appendChild(input);
  input.select();
  const copied = document.execCommand("copy");
  input.remove();
  if (!copied) throw new Error("Copy unavailable");
}
function buildClaim(record) {
  const claim = record.claim || {};
  const coinId = String(claim.coinId || "");
  const mint = String(claim.mint || "");
  const card = node("div", "detail-card claim-card");
  const content = node("div", "detail-section");
  add(content, node("h4", "", "Identity claim"));
  const pair = node("div", "claim-pair");
  for (const [label, value] of [["CoinGecko coin ID", coinId], ["Solana mint", mint]]) {
    const field = node("div");
    add(field, node("span", "field-label", label), node("code", "", valueOrDash(value)));
    pair.appendChild(field);
  }
  content.appendChild(pair);
  const row = node("div", "copy-row");
  const button = node("button", "copy-button", "Copy CLI check");
  button.type = "button";
  button.disabled = !validCommand(coinId, mint);
  button.setAttribute("aria-label", "Copy CLI check command for " + valueOrDash(coinId));
  const help = node("span", "copy-help", button.disabled ? "Command unavailable: input format is invalid." : "Run separately for current evidence.");
  button.addEventListener("click", async () => {
    if (button.disabled) return;
    const command = "python3 mintlatch.py check --coin-id " + coinId + " --mint " + mint;
    button.disabled = true;
    try {
      await copyText(command);
      help.textContent = "Command copied.";
      viewStatus.textContent = "CLI command copied.";
    } catch {
      help.textContent = "Copy failed. Select the coin ID and mint above to run a fresh check.";
      viewStatus.textContent = "Copy failed.";
    } finally {
      button.disabled = false;
    }
  });
  add(row, button, help);
  add(content, row);
  return add(card, content);
}
function buildFacts(record, sourceMap) {
  const card = section("Evidence for this claim");
  const items = node("ul", "fact-list");
  const facts = Array.isArray(record.facts) ? record.facts : [];
  if (!facts.length) {
    items.appendChild(node("li", "evidence-note", "No claim facts were recorded."));
  } else {
    for (const fact of facts) {
      const item = node("li");
      add(item, node("div", "fact-label", valueOrDash(fact.label)), node("span", "fact-value", valueOrDash(fact.value)), evidenceLink(fact.sourceId, sourceMap));
      items.appendChild(item);
    }
  }
  return add(card, items);
}
function buildTrace(record, sourceMap) {
  const card = section("Check trail");
  const list = node("ol", "trace-list");
  const trace = Array.isArray(record.trace) ? record.trace : [];
  if (!trace.length) {
    list.appendChild(node("li", "", "No tool steps were recorded."));
  } else {
    trace.forEach((step, index) => {
      const item = node("li");
      const body = node("div");
      const head = node("div", "trace-head");
      add(head, node("span", "trace-tool", valueOrDash(step.tool)), node("span", "trace-status", valueOrDash(step.status)));
      add(body, head, node("p", "trace-detail", valueOrDash(step.detail)), evidenceLink(step.sourceId, sourceMap));
      add(item, node("span", "trace-num", String(index + 1).padStart(2, "0")), body);
      list.appendChild(item);
    });
  }
  return add(card, list);
}
function buildActions(record) {
  const card = section("Reviewer next steps");
  const list = node("ul", "action-list");
  const actions = Array.isArray(record.actions) ? record.actions : [];
  if (!actions.length) list.appendChild(node("li", "", "No reviewer action was recorded."));
  for (const action of actions) list.appendChild(node("li", "", String(action)));
  return add(card, list);
}
function buildSources(record, sourceMap) {
  const card = section("Source register", "detail-card-wide");
  const list = node("ul", "source-list");
  const sources = Array.isArray(record.sources) ? record.sources : [];
  if (!sources.length) {
    list.appendChild(node("li", "source-meta", "No source links were recorded."));
  } else {
    sources.forEach((source, index) => {
      const item = node("li");
      item.id = "source-" + index;
      const safe = safeUrl(source.url);
      const label = valueOrDash(source.label);
      if (safe) {
        const link = node("a", "source-link", label + " ↗");
        link.href = safe;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        item.appendChild(link);
      } else {
        item.appendChild(node("span", "source-link", label + " (link unavailable)"));
      }
      const meta = [source.id, dateLabel(source.at)].filter(Boolean).join(" · ");
      if (meta) item.appendChild(node("span", "source-meta", meta));
      list.appendChild(item);
    });
  }
  add(card, list, node("p", "evidence-note", "Source links document the captured case. Re-run the CLI/MCP agent for current data."));
  return card;
}
function renderCase(record, index) {
  caseDetail.replaceChildren();
  const top = node("div", "detail-topline");
  const nav = node("div", "detail-nav");
  for (const [label, delta, symbol] of [["Previous case", -1, "←"], ["Next case", 1, "→"]]) {
    const button = node("button", "nav-button", symbol);
    button.type = "button";
    button.setAttribute("aria-label", label);
    button.disabled = index + delta < 0 || index + delta >= cases.length;
    button.addEventListener("click", () => selectCase(index + delta));
    nav.appendChild(button);
  }
  add(top, node("span", "detail-id", "CASE / " + valueOrDash(record.id)), nav);
  const line = node("div", "verdict-line");
  add(line, makeBadge(record.verdict), node("span", "reason-code", valueOrDash(record.reasonCode)));
  const grid = node("div", "detail-grid");
  const sourceMap = new Map((Array.isArray(record.sources) ? record.sources : []).map((source, i) => [String(source.id), { ...source, index: i }]));
  add(grid, buildClaim(record), buildFacts(record, sourceMap), buildTrace(record, sourceMap), buildActions(record), buildSources(record, sourceMap));
  add(caseDetail, top, node("h3", "detail-title", valueOrDash(record.title)), line, node("p", "summary", valueOrDash(record.summary)), grid);
  caseDetail.setAttribute("aria-busy", "false");
}
function updateList() {
  caseList.replaceChildren();
  cases.forEach((record, index) => {
    const button = node("button", "case-option");
    button.type = "button";
    button.dataset.index = String(index);
    button.setAttribute("aria-current", index === selectedIndex ? "true" : "false");
    add(button, node("span", "case-option-title", valueOrDash(record.title)));
    const meta = node("span", "case-option-meta");
    add(meta, node("span", "case-option-id", valueOrDash(record.id)), makeBadge(record.verdict));
    button.appendChild(meta);
    button.addEventListener("click", () => selectCase(index));
    caseList.appendChild(button);
  });
}
function selectCase(index, options = {}) {
  if (index < 0 || index >= cases.length) return;
  selectedIndex = index;
  updateList();
  renderCase(cases[index], index);
  if (!options.fromHistory) {
    const url = new URL(window.location.href);
    url.searchParams.set("case", String(cases[index].id));
    history.pushState({ case: cases[index].id }, "", url);
  }
  if (options.focusList) caseList.querySelector('[data-index="' + index + '"]')?.focus();
  viewStatus.textContent = "Selected case " + valueOrDash(cases[index].title) + ", " + valueOrDash(cases[index].verdict) + ".";
}
function showError(message) {
  caseDetail.setAttribute("aria-busy", "false");
  const state = node("div", "empty-state");
  add(state, node("h3", "", "Case evidence unavailable"), node("p", "", message));
  const retry = node("button", "button button-primary", "Retry loading cases");
  retry.type = "button";
  retry.addEventListener("click", loadCases);
  state.appendChild(retry);
  caseDetail.replaceChildren(state);
  viewStatus.textContent = message;
}
async function loadCases() {
  caseDetail.setAttribute("aria-busy", "true");
  caseDetail.replaceChildren(node("div", "loading-state", "Loading case evidence…"));
  try {
    const response = await fetch(dataUrl, { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const payload = await response.json();
    if (!payload || !Array.isArray(payload.cases)) throw new Error("Invalid case data");
    cases = payload.cases.filter((record) => record && typeof record.id === "string" && typeof record.title === "string");
    caseCount.textContent = "(" + cases.length + ")";
    captureTime.textContent = payload.capturedAt ? "Captured " + dateLabel(payload.capturedAt) + "." : "";
    if (!cases.length) {
      showError("No captured cases are available yet.");
      return;
    }
    const requested = new URL(window.location.href).searchParams.get("case");
    const index = Math.max(0, cases.findIndex((record) => record.id === requested));
    selectCase(index, { fromHistory: true });
  } catch {
    showError("The saved case file could not be loaded. Check the local site files and retry.");
  }
}
window.addEventListener("popstate", () => {
  if (!cases.length) return;
  const requested = new URL(window.location.href).searchParams.get("case");
  const index = Math.max(0, cases.findIndex((record) => record.id === requested));
  selectCase(index, { fromHistory: true });
});
document.addEventListener("keydown", (event) => {
  if (!cases.length || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  if (event.target.closest("input, textarea, select, [contenteditable]")) return;
  if (event.key === "j" || event.key === "J") {
    if (selectedIndex < cases.length - 1) { event.preventDefault(); selectCase(selectedIndex + 1, { focusList: true }); }
  } else if (event.key === "k" || event.key === "K") {
    if (selectedIndex > 0) { event.preventDefault(); selectCase(selectedIndex - 1, { focusList: true }); }
  }
});
loadCases();
