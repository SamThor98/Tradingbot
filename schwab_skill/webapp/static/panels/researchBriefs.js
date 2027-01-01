/**
 * Research briefs panel. Loads the authenticated brief routes and paints the one-pager.
 */

import { api } from "../modules/api.js";
import { escapeHtml } from "../modules/format.js";
import {
  normalizeBriefTicker,
  researchBriefHtml,
  researchBriefListHtml,
  researchBriefMarkdown,
  researchBriefsShellHtml,
} from "../modules/researchBriefs.js";

let lastBrief = null;
let bound = false;
let listPayload = { rows: [] };
let briefCache = {};
let listFilter = "all";
let sortKey = "ticker";
let sortAsc = true;

function section() {
  return document.getElementById("researchBriefsSection");
}

function resultHost() {
  return document.getElementById("researchBriefsResult");
}

function listHost() {
  return document.getElementById("researchBriefsList");
}

function setTicker(ticker) {
  const input = document.getElementById("researchBriefsTicker");
  if (input) input.value = ticker;
}

function currentConfidence() {
  const select = document.getElementById("researchBriefsConfidence");
  const value = select ? String(select.value || "").trim() : "";
  return value || null;
}

function paintBrief() {
  const host = resultHost();
  if (!host) return;
  if (!lastBrief) {
    host.innerHTML = `<p class="muted">Pick a bench name or enter a ticker, then generate the brief.</p>`;
    return;
  }
  host.innerHTML = researchBriefHtml(lastBrief, currentConfidence());
}

function mergedRows() {
  const rows = Array.isArray(listPayload?.rows) ? listPayload.rows : [];
  return rows.map((row) => {
    const extra = briefCache[String(row.ticker || "").toUpperCase()];
    return extra ? { ...row, ...extra, ticker: row.ticker } : row;
  });
}

function visibleRows() {
  let rows = mergedRows();
  if (listFilter === "instant") rows = rows.filter((row) => row.verdict === "INSTANT_PASS" || (row.instant_pass_reasons || []).length);
  if (listFilter === "bench") rows = rows.filter((row) => row.source === "bench");
  rows = [...rows].sort((a, b) => {
    const pick = (row) => {
      if (sortKey === "thesis") return String(row.thesis || row.verdict || "");
      if (sortKey === "catalyst") return String(row.next_catalyst || row.as_of || "");
      return String(row.ticker || "");
    };
    const cmp = pick(a).localeCompare(pick(b));
    return sortAsc ? cmp : -cmp;
  });
  return rows;
}

function paintList() {
  const host = listHost();
  if (!host) return;
  host.innerHTML = researchBriefListHtml({ ...listPayload, rows: visibleRows() });
}

async function hydrateBriefRows(rows) {
  const queue = (Array.isArray(rows) ? rows : []).map((row) => String(row.ticker || "").toUpperCase()).filter(Boolean);
  const worker = async () => {
    while (queue.length) {
      const ticker = queue.shift();
      const out = await api.get(`/api/research-briefs/${encodeURIComponent(ticker)}`);
      if (out.ok && out.data) {
        briefCache[ticker] = out.data;
        paintList();
      }
    }
  };
  await Promise.all([worker(), worker()]);
}

async function loadList() {
  const host = listHost();
  if (!host) return;
  const out = await api.get("/api/research-briefs");
  if (!out.ok) {
    host.innerHTML = `<p class="muted">${escapeHtml(out.user_message || out.error || "Brief list unavailable.")}</p>`;
    return;
  }
  listPayload = out.data || { rows: [] };
  paintList();
  void hydrateBriefRows(listPayload.rows);
}

export async function generateResearchBrief(ticker) {
  const host = resultHost();
  const symbol = normalizeBriefTicker(ticker);
  if (!host) return;
  if (!symbol) {
    host.innerHTML = `<p class="rb-banner rb-banner--pass">Enter a valid US ticker.</p>`;
    return;
  }
  setTicker(symbol);
  host.innerHTML = `<p class="muted">Generating ${symbol} brief…</p>`;
  const confidence = currentConfidence();
  const query = confidence ? `?sam_confidence=${encodeURIComponent(confidence)}` : "";
  const out = await api.get(`/api/research-briefs/${encodeURIComponent(symbol)}${query}`);
  if (!out.ok) {
    lastBrief = null;
    host.innerHTML = `<p class="rb-banner rb-banner--incomplete">${escapeHtml(out.user_message || out.error || "Brief unavailable.")}</p>`;
    return;
  }
  lastBrief = out.data || null;
  if (lastBrief?.ticker) briefCache[String(lastBrief.ticker).toUpperCase()] = lastBrief;
  paintBrief();
  paintList();
  const result = resultHost();
  if (result) result.dataset.open = "1";
}

async function exportBrief() {
  if (!lastBrief) return;
  const markdown = researchBriefMarkdown(lastBrief, currentConfidence());
  try {
    if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(markdown);
  } catch {
    /* clipboard can be blocked; print still works */
  }
  window.print();
}

function onClick(event) {
  const filterBtn = event.target.closest("[data-brief-filter]");
  if (filterBtn) {
    listFilter = filterBtn.getAttribute("data-brief-filter") || "all";
    section()?.querySelectorAll("[data-brief-filter]").forEach((btn) => {
      const active = btn === filterBtn;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    });
    paintList();
    return;
  }
  const sortBtn = event.target.closest("[data-sort]");
  if (sortBtn && event.target.closest("#researchBriefsTable")) {
    const next = sortBtn.getAttribute("data-sort") || "ticker";
    if (sortKey === next) sortAsc = !sortAsc;
    else {
      sortKey = next;
      sortAsc = true;
    }
    paintList();
    return;
  }
  if (event.target.closest("a.ticker-hub-link")) return;
  const chip = event.target.closest("[data-brief-ticker]");
  if (!chip) return;
  const ticker = chip.getAttribute("data-brief-ticker");
  setTicker(ticker);
  void generateResearchBrief(ticker);
}

function onConfidenceChange() {
  if (lastBrief) paintBrief();
}

export function bindResearchBriefs() {
  const root = section();
  if (!root || bound) return;
  bound = true;
  root.innerHTML = researchBriefsShellHtml();
  root.addEventListener("click", onClick);
  root.querySelector("#researchBriefsForm")?.addEventListener("submit", (event) => {
    event.preventDefault();
    const ticker = document.getElementById("researchBriefsTicker")?.value || "";
    void generateResearchBrief(ticker);
  });
  root.querySelector("#researchBriefsExport")?.addEventListener("click", () => {
    void exportBrief();
  });
  root.querySelector("#researchBriefsConfidence")?.addEventListener("change", onConfidenceChange);
}

export async function refreshResearchBriefs() {
  bindResearchBriefs();
  if (!section()) return;
  await loadList();
}

export function bootResearchBriefs() {
  if (!section()) return;
  bindResearchBriefs();
  void refreshResearchBriefs();
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootResearchBriefs);
  } else {
    bootResearchBriefs();
  }
}
