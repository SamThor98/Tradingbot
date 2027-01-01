/**
 * Shared Terminal Pro shell: command palette, row keyboard nav, price flash.
 * Ideas / Screener opts in via data-nav-group="ideas". Does not place orders.
 */

import { api } from "../modules/api.js";

export const REDUCED_MOTION = (() => {
  try {
    return Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches);
  } catch {
    return false;
  }
})();

const TICKER_RE = /^[A-Z][A-Z0-9.\-]{0,9}$/;
const IDEAS_SECTIONS = [
  "fourPillarScreenerSection",
  "capitalFlowScannerSection",
  "researchScreenerSection",
];

const shell = {
  paletteOpen: false,
  paletteIdx: 0,
  selectedIdx: 0,
  rows: [],
  bound: false,
};

function $(id) {
  return document.getElementById(id);
}

function isIdeasPage() {
  return document.body?.dataset?.navGroup === "ideas";
}

function typingTarget(el) {
  if (!el) return false;
  const tag = String(el.tagName || "").toUpperCase();
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || el.isContentEditable;
}

export function flashPrice(el, prev, next) {
  if (!el) return;
  const a = Number(prev);
  const b = Number(next);
  if (!Number.isFinite(b)) return;
  el.textContent = Number.isFinite(b) ? b.toFixed(2) : "—";
  if (REDUCED_MOTION || !Number.isFinite(a) || a === b) return;
  el.classList.remove("tick-up", "tick-down");
  void el.offsetWidth;
  el.classList.add(b > a ? "tick-up" : "tick-down");
}

export function tickerHubUrl(symbol) {
  const ticker = String(symbol || "").trim().toUpperCase();
  if (!TICKER_RE.test(ticker)) return "/?screen=ticker#tickerHubSection";
  return `/?screen=ticker&symbol=${encodeURIComponent(ticker)}#tickerHubSection`;
}

export function openTickerHub(symbol) {
  const ticker = String(symbol || "").trim().toUpperCase();
  if (!TICKER_RE.test(ticker)) return false;
  window.location.assign(tickerHubUrl(ticker));
  return true;
}

function visibleRows() {
  const tableRows = Array.from(
    document.querySelectorAll("#fourPillarScreenerBody tr[data-ticker], #capitalFlowScannerBody tr[data-ticker]"),
  ).filter((tr) => tr.offsetParent !== null || window.innerWidth <= 768);
  const cardRows = Array.from(document.querySelectorAll(".term-card-row[data-ticker]"));
  const nodes = window.innerWidth <= 768 && cardRows.length ? cardRows : tableRows;
  return nodes;
}

function rowTicker(node) {
  return String(node?.dataset?.ticker || "").trim().toUpperCase();
}

function selectIndex(idx) {
  const nodes = visibleRows();
  if (!nodes.length) return;
  shell.selectedIdx = Math.max(0, Math.min(nodes.length - 1, idx));
  nodes.forEach((node, i) => node.classList.toggle("selected", i === shell.selectedIdx));
  const current = nodes[shell.selectedIdx];
  current?.scrollIntoView({ block: "nearest", behavior: REDUCED_MOTION ? "auto" : "smooth" });
  const ticker = rowTicker(current);
  window.dispatchEvent(new CustomEvent("ideas-row-select", { detail: { ticker, idx: shell.selectedIdx } }));
}

function moveSelection(delta) {
  const nodes = visibleRows();
  if (!nodes.length) return;
  const current = nodes.findIndex((n) => n.classList.contains("selected"));
  const start = current >= 0 ? current : shell.selectedIdx;
  selectIndex(start + delta);
}

function selectedTicker() {
  const nodes = visibleRows();
  const current = nodes[shell.selectedIdx] || nodes.find((n) => n.classList.contains("selected"));
  return rowTicker(current);
}

function paletteItems(query) {
  const q = String(query || "").trim().toLowerCase();
  const tickers = new Set();
  document.querySelectorAll("[data-ticker]").forEach((el) => {
    const t = String(el.getAttribute("data-ticker") || "").trim().toUpperCase();
    if (TICKER_RE.test(t)) tickers.add(t);
  });
  const pages = [
    { label: "Ideas / Scanner", sub: "Scan shortlist", run: () => jumpHash("scanSection", "operations") },
    { label: "Four-Pillar Screen", sub: "Ranked candidates", run: () => jumpHash("fourPillarScreenerSection", "research") },
    { label: "Capital-Flow Scan", sub: "Pillar 1 universe", run: () => jumpHash("capitalFlowScannerSection", "research") },
    { label: "Screener", sub: "Ready screens", run: () => jumpHash("researchScreenerSection", "research") },
    { label: "Ready Bench", sub: "Starter zones", run: () => jumpHash("readyBenchSection", "operations") },
    { label: "Review queue", sub: "Pending approvals", run: () => jumpHash("pendingSection", "operations") },
    { label: "Run Scan", sub: "Existing scan control", run: () => $("scanBtn")?.click() },
    { label: "Run Four-Pillar Screen", sub: "Read-only rank", run: () => $("fourPillarScreenRunBtn")?.click() },
    { label: "Run Capital-Flow Scan", sub: "Read-only rank", run: () => $("capitalFlowScanRunBtn")?.click() },
  ];
  const tickerItems = [...tickers].sort().map((t) => ({
    label: t,
    sub: "Open Ticker Hub",
    run: () => openTickerHub(t),
  }));
  const all = [...tickerItems, ...pages];
  if (!q) return all.slice(0, 40);
  return all.filter((item) => `${item.label} ${item.sub}`.toLowerCase().includes(q)).slice(0, 40);
}

function jumpHash(sectionId, screen) {
  try {
    const url = new URL(window.location.href);
    url.searchParams.set("screen", screen);
    url.hash = sectionId;
    window.history.replaceState({}, "", `${url.pathname}?${url.searchParams.toString()}#${sectionId}`);
  } catch {
    /* ignore */
  }
  document.getElementById(sectionId)?.scrollIntoView({ behavior: REDUCED_MOTION ? "auto" : "smooth", block: "start" });
}

function ensurePalette() {
  if ($("termPaletteModal")) return;
  const wrap = document.createElement("div");
  wrap.id = "termPaletteModal";
  wrap.className = "palette-backdrop";
  wrap.setAttribute("aria-hidden", "true");
  wrap.innerHTML = `<div class="palette-box" role="dialog" aria-label="Command Palette">
    <div class="palette-input-row">
      <span class="palette-ico">⌘</span>
      <input type="text" id="termPaletteInput" placeholder="Jump to ticker, page, or action…" autocomplete="off" />
      <kbd>Esc</kbd>
    </div>
    <div class="palette-list" id="termPaletteList"></div>
  </div>`;
  document.body.appendChild(wrap);
  wrap.addEventListener("click", (e) => {
    if (e.target === wrap) closePalette();
  });
  $("termPaletteInput")?.addEventListener("input", (e) => {
    shell.paletteIdx = 0;
    renderPalette(e.target.value);
  });
}

export function openPalette() {
  ensurePalette();
  shell.paletteOpen = true;
  shell.paletteIdx = 0;
  const modal = $("termPaletteModal");
  modal?.classList.add("open");
  modal?.setAttribute("aria-hidden", "false");
  const input = $("termPaletteInput");
  if (input) input.value = "";
  renderPalette("");
  setTimeout(() => input?.focus(), 20);
}

export function closePalette() {
  shell.paletteOpen = false;
  const modal = $("termPaletteModal");
  modal?.classList.remove("open");
  modal?.setAttribute("aria-hidden", "true");
}

function renderPalette(query) {
  const items = paletteItems(query);
  if (shell.paletteIdx >= items.length) shell.paletteIdx = 0;
  const list = $("termPaletteList");
  if (!list) return;
  list.innerHTML = items
    .map(
      (it, i) =>
        `<div class="pal-item ${i === shell.paletteIdx ? "active" : ""}" data-i="${i}"><strong>${escapeHtml(it.label)}</strong><span class="pal-sub">${escapeHtml(it.sub)}</span></div>`,
    )
    .join("");
  list.querySelectorAll(".pal-item").forEach((el) => {
    el.addEventListener("click", () => {
      items[Number(el.dataset.i)]?.run();
      closePalette();
    });
  });
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function setKpi(id, value, subId, sub) {
  const el = $(id);
  if (el) el.textContent = value;
  if (subId && $(subId) && sub) $(subId).textContent = sub;
}

function zoneId(row) {
  const z = row?.zone_status;
  if (z && typeof z === "object") return String(z.id || "");
  return String(z || "");
}

async function hydrateIdeasKpis() {
  if (!isIdeasPage() && !$("ideasKpiStrip")) return;
  const [flow, pillars, bench, iwm] = await Promise.all([
    api.get("/api/capital-flow-scanner?limit=50", { timeoutMs: 20000 }),
    api.get("/api/four-pillar-screener", { timeoutMs: 20000 }),
    api.get("/api/ready-bench", { timeoutMs: 20000 }),
    api.get("/api/iwm-gate?history_days=60", { timeoutMs: 20000 }),
  ]);

  const flowData = flow?.ok ? flow.data || {} : {};
  const pillarData = pillars?.ok ? pillars.data || {} : {};
  const benchData = bench?.ok ? bench.data || {} : {};
  const iwmData = iwm?.ok ? iwm.data || {} : {};

  const universe = Number(flowData.universe_count);
  const universeAlt = Number(pillarData.universe_count);
  if (Number.isFinite(universe) && universe > 0) {
    setKpi("ideasKpiUniverse", String(universe), "ideasKpiUniverseSub", "Capital-flow universe");
  } else if (Number.isFinite(universeAlt) && universeAlt > 0) {
    setKpi("ideasKpiUniverse", String(universeAlt), "ideasKpiUniverseSub", "Four-pillar universe");
  } else {
    setKpi("ideasKpiUniverse", "—", "ideasKpiUniverseSub", flow?.ok === false ? "Universe unavailable" : "No scan on file");
  }

  const pillarRows = Array.isArray(pillarData.rows) ? pillarData.rows : [];
  if (pillars?.ok && pillarData.status !== "unrun") {
    const passers = pillarRows.filter((r) => Number(r?.pillars_passed) === 4).length;
    setKpi("ideasKpiPillars", String(passers), "ideasKpiPillarsSub", `${pillarRows.length} ranked names`);
  } else {
    setKpi("ideasKpiPillars", "—", "ideasKpiPillarsSub", "Screen not run");
  }

  const flowRows = Array.isArray(flowData.rows) ? flowData.rows : [];
  if (flow?.ok && flowData.status !== "unrun") {
    const breakouts = flowRows.filter((r) => {
      const ratio = Number(r?.up_down_vol_ratio_20d);
      const score = Number(r?.pillar1_score);
      return (Number.isFinite(ratio) && ratio >= 1.5) || (Number.isFinite(score) && score >= 4);
    }).length;
    setKpi("ideasKpiFlow", String(breakouts), "ideasKpiFlowSub", `${flowRows.length} ranked flow names`);
  } else {
    setKpi("ideasKpiFlow", "—", "ideasKpiFlowSub", "Flow scan not run");
  }

  const benchRows = Array.isArray(benchData.rows) ? benchData.rows : [];
  if (bench?.ok) {
    const buy = benchRows.filter((r) => zoneId(r) === "in_starter_zone").length;
    setKpi("ideasKpiBuy", String(buy), "ideasKpiBuySub", `${benchRows.length} bench names`);
  } else {
    setKpi("ideasKpiBuy", "—", "ideasKpiBuySub", "Bench unavailable");
  }

  const pill = $("ideasIwmGatePill");
  if (pill) {
    const open = iwmData.gate_open === true;
    pill.classList.toggle("open", open);
    const stateEl = $("ideasIwmGateState");
    const metaEl = $("ideasIwmGateMeta");
    if (stateEl) stateEl.textContent = iwm?.ok ? `IWM ${iwmData.state || (open ? "OPEN" : "CASH")}` : "IWM GATE";
    if (metaEl) {
      const close = Number(iwmData.close ?? iwmData.last_close);
      const sma = Number(iwmData.sma200 ?? iwmData.sma_200);
      metaEl.textContent =
        Number.isFinite(close) && Number.isFinite(sma)
          ? `${close.toFixed(2)} vs ${sma.toFixed(2)}`
          : iwm?.ok
            ? "Gate loaded"
            : "Gate unavailable";
    }
  }
}

function revealIdeasSections() {
  const ideas = isIdeasPage();
  document.body.classList.toggle("ideas-terminal", ideas);
  const chrome = $("ideasWorkspaceChrome");
  if (chrome) chrome.hidden = !ideas;
  if (!ideas) return;
  IDEAS_SECTIONS.forEach((id) => {
    const el = $(id);
    if (!el) return;
    el.classList.remove("research-tab-hidden");
  });
}

async function loadIdeasPanels() {
  if (!isIdeasPage()) return;
  revealIdeasSections();
  try {
    const flow = await import("../panels/capitalFlowScanner.js");
    flow.bindCapitalFlowScanner?.();
    await flow.refreshCapitalFlowScanner?.();
  } catch {
    /* panel stays idle */
  }
  try {
    const pillars = await import("../panels/fourPillarScreener.js");
    pillars.bindFourPillarScreener?.();
    await pillars.refreshFourPillarScreener?.();
  } catch {
    /* panel stays idle */
  }
  await hydrateIdeasKpis();
}

function bindToolbar() {
  const chrome = $("ideasWorkspaceChrome");
  if (!chrome || chrome.dataset.wired === "1") return;
  chrome.dataset.wired = "1";
  chrome.querySelectorAll("[data-ideas-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      chrome.querySelectorAll("[data-ideas-filter]").forEach((x) => x.classList.toggle("active", x === btn));
      window.dispatchEvent(new CustomEvent("ideas-filter", { detail: { filter: btn.dataset.ideasFilter } }));
    });
  });
  $("ideasFilterSearch")?.addEventListener("input", (e) => {
    window.dispatchEvent(new CustomEvent("ideas-search", { detail: { q: e.target.value } }));
  });
  chrome.querySelectorAll("[data-ideas-sort]").forEach((btn) => {
    btn.addEventListener("click", () => {
      chrome.querySelectorAll("[data-ideas-sort]").forEach((x) => x.classList.toggle("active", x === btn));
      window.dispatchEvent(new CustomEvent("ideas-sort", { detail: { key: btn.dataset.ideasSort } }));
    });
  });
  $("ideasRunScanBtn")?.addEventListener("click", () => $("scanBtn")?.click());
  $("ideasRunScreenBtn")?.addEventListener("click", () => $("fourPillarScreenRunBtn")?.click());
  $("ideasRunFlowBtn")?.addEventListener("click", () => $("capitalFlowScanRunBtn")?.click());
  $("ideasPreviewOpenBtn")?.addEventListener("click", () => {
    const ticker = $("ideasPrevTicker")?.textContent?.trim();
    if (ticker) openTickerHub(ticker);
  });
}

function onKeydown(e) {
  if ((e.ctrlKey || e.metaKey) && String(e.key || "").toLowerCase() === "k") {
    if (!isIdeasPage()) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    shell.paletteOpen ? closePalette() : openPalette();
    return;
  }
  if (shell.paletteOpen) {
    const items = paletteItems($("termPaletteInput")?.value || "");
    if (e.key === "Escape") {
      e.preventDefault();
      closePalette();
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      shell.paletteIdx = (shell.paletteIdx + 1) % Math.max(1, items.length);
      renderPalette($("termPaletteInput")?.value || "");
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      shell.paletteIdx = (shell.paletteIdx - 1 + items.length) % Math.max(1, items.length);
      renderPalette($("termPaletteInput")?.value || "");
    } else if (e.key === "Enter" && items[shell.paletteIdx]) {
      e.preventDefault();
      items[shell.paletteIdx].run();
      closePalette();
    }
    return;
  }
  if (!isIdeasPage()) return;
  if (e.key === "/" && !typingTarget(e.target)) {
    e.preventDefault();
    openPalette();
    return;
  }
  if (typingTarget(e.target) && e.key !== "Escape") return;
  if (e.key === "f" || e.key === "F") {
    e.preventDefault();
    $("ideasFilterSearch")?.focus();
    return;
  }
  if (e.key === "Escape") {
    const search = $("ideasFilterSearch");
    if (search && search.value) {
      search.value = "";
      window.dispatchEvent(new CustomEvent("ideas-search", { detail: { q: "" } }));
    }
    closePalette();
    return;
  }
  if (e.key === "j" || e.key === "ArrowDown") {
    e.preventDefault();
    moveSelection(1);
  } else if (e.key === "k" || e.key === "ArrowUp") {
    e.preventDefault();
    moveSelection(-1);
  } else if (e.key === "Enter") {
    const ticker = selectedTicker();
    if (ticker) {
      e.preventDefault();
      openTickerHub(ticker);
    }
  }
}

function watchNavGroup() {
  const apply = () => {
    revealIdeasSections();
    if (isIdeasPage()) {
      bindToolbar();
      void loadIdeasPanels();
    }
  };
  const obs = new MutationObserver(apply);
  obs.observe(document.body, { attributes: true, attributeFilter: ["data-nav-group"] });
  window.addEventListener("hashchange", apply);
  apply();
}

export function installTerminalShell() {
  if (shell.bound || typeof document === "undefined") return;
  shell.bound = true;
  ensurePalette();
  bindToolbar();
  document.addEventListener("keydown", onKeydown, true);
  watchNavGroup();
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => installTerminalShell());
  } else {
    installTerminalShell();
  }
}
