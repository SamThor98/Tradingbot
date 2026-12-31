/**
 * Research briefs panel. Loads the authenticated brief routes and paints the one-pager.
 */

import { api } from "../modules/api.js";
import {
  normalizeBriefTicker,
  researchBriefHtml,
  researchBriefListHtml,
  researchBriefMarkdown,
  researchBriefsShellHtml,
} from "../modules/researchBriefs.js";

let lastBrief = null;
let bound = false;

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

async function loadList() {
  const host = listHost();
  if (!host) return;
  const out = await api.get("/api/research-briefs");
  if (!out.ok) {
    host.innerHTML = `<p class="muted">${out.user_message || out.error || "Brief list unavailable."}</p>`;
    return;
  }
  host.innerHTML = researchBriefListHtml(out.data || {});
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
  const out = await api.get(`/api/research-briefs/${encodeURIComponent(symbol)}`);
  if (!out.ok) {
    lastBrief = null;
    host.innerHTML = `<p class="rb-banner rb-banner--incomplete">${out.user_message || out.error || "Brief unavailable."}</p>`;
    return;
  }
  lastBrief = out.data || null;
  host.innerHTML = researchBriefHtml(lastBrief);
}

async function exportBrief() {
  if (!lastBrief) return;
  const markdown = researchBriefMarkdown(lastBrief);
  try {
    if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(markdown);
  } catch {
    /* clipboard can be blocked; print still works */
  }
  window.print();
}

function onClick(event) {
  const chip = event.target.closest("[data-brief-ticker]");
  if (!chip) return;
  const ticker = chip.getAttribute("data-brief-ticker");
  setTicker(ticker);
  void generateResearchBrief(ticker);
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
