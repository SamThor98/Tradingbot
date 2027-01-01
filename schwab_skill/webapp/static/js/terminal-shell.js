/**
 * Terminal shell utilities: data-intel keyboard nav, palette bridge, motion helpers.
 * Loaded on the main dashboard; cooperates with modules/commandPalette.js and shortcuts.js.
 */

const DATA_INTEL_PANELS = Object.freeze([
  { tab: 1, id: "dataStreamsHealth", screen: "diagnostics", lazy: null },
  { tab: 2, id: "filingIntelSection", screen: "research", lazy: null },
  { tab: 3, id: "researchSourceCoverageSection", screen: "research", lazy: "sources" },
]);

const DATA_INTEL_IDS = new Set(DATA_INTEL_PANELS.map((p) => p.id));

export const REDUCED_MOTION = (() => {
  try {
    return Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches);
  } catch {
    return false;
  }
})();

export function flashPrice(el, direction = "up") {
  if (!el || REDUCED_MOTION) return;
  const cls = direction === "down" ? "term-price-flash-down" : "term-price-flash-up";
  el.classList.remove("term-price-flash-up", "term-price-flash-down");
  void el.offsetWidth;
  el.classList.add(cls);
  const onEnd = () => {
    el.classList.remove(cls);
    el.removeEventListener("animationend", onEnd);
  };
  el.addEventListener("animationend", onEnd);
}

function isFormField(target) {
  const tag = target?.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target?.isContentEditable;
}

function isDataIntelActive() {
  if (typeof document === "undefined") return false;
  const hash = (window.location?.hash || "").replace(/^#/, "");
  if (hash && DATA_INTEL_IDS.has(hash)) return true;
  const section = new URL(window.location.href).searchParams.get("section") || "";
  const aliases = {
    "data-health": "dataStreamsHealth",
    "data-streams": "dataStreamsHealth",
    filings: "filingIntelSection",
    "filing-intel": "filingIntelSection",
    sources: "researchSourceCoverageSection",
    "data-sources": "researchSourceCoverageSection",
  };
  if (aliases[section.toLowerCase()]) return true;
  return Boolean(document.querySelector(".data-intel-terminal:not(.hidden)"));
}

function openCommandPalette() {
  const dialog = document.getElementById("cmdPaletteDialog");
  if (dialog?.classList.contains("open")) {
    dialog.classList.remove("open");
    return;
  }
  if (typeof window.__tbOpenCommandPalette === "function") {
    window.__tbOpenCommandPalette();
    return;
  }
  dialog?.classList.add("open");
  const input = document.getElementById("cmdPaletteInput");
  if (input) {
    input.value = "";
    input.focus();
  }
}

function closeDrawers() {
  document.querySelectorAll(".term-drawer.open").forEach((d) => d.classList.remove("open"));
  document.querySelectorAll(".term-drawer-backdrop.open").forEach((b) => b.classList.remove("open"));
  document.getElementById("filingIntelDetailDrawer")?.classList.remove("open");
  document.getElementById("filingIntelDrawerBackdrop")?.classList.remove("open");
}

const SECTION_BY_TAB = Object.freeze({
  1: { screen: "diagnostics", section: "data-health", hash: "dataStreamsHealth" },
  2: { screen: "research", section: "filings", hash: "filingIntelSection" },
  3: { screen: "research", section: "sources", hash: "researchSourceCoverageSection" },
});

async function jumpDataIntelTab(tabNum) {
  const route = SECTION_BY_TAB[tabNum];
  if (!route) return;
  const url = new URL(window.location.href);
  url.searchParams.set("screen", route.screen);
  url.searchParams.set("section", route.section);
  url.hash = route.hash;
  window.history.pushState({}, "", url);
  window.dispatchEvent(new HashChangeEvent("hashchange"));
  try {
    const mod = await import("../modules/researchTabs.js" + window.location.search);
    mod.activateResearchTabForSection?.(route.hash);
  } catch {
    /* optional */
  }
  if (typeof window.__tbApplyScreenMode === "function") {
    window.__tbApplyScreenMode(route.screen, { updateUrl: false });
  }
  const el = document.getElementById(route.hash);
  if (el) {
    if (el.tagName === "DETAILS") el.open = true;
    el.scrollIntoView({ behavior: REDUCED_MOTION ? "auto" : "smooth", block: "start" });
  }
  document.querySelectorAll("[data-data-intel-tab]").forEach((btn) => {
    const active = btn.getAttribute("data-data-intel-tab") === String(tabNum);
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", active ? "true" : "false");
  });
}

function selectableRows(root) {
  if (!root) return [];
  return [
    ...root.querySelectorAll(".term-table tbody tr[data-stream]"),
    ...root.querySelectorAll(".term-mobile-card[data-stream]"),
    ...root.querySelectorAll(".filing-intel-row[data-fi-event]"),
    ...root.querySelectorAll(".filing-intel-mobile-card[data-fi-event]"),
    ...root.querySelectorAll(".rsc-table tbody tr[data-source-status]"),
  ];
}

function moveRowSelection(delta) {
  const host =
    document.getElementById("dataStreamsHealthBody") ||
    document.getElementById("filingIntelBody") ||
    document.getElementById("researchSourceCoverageBody");
  const rows = selectableRows(host?.closest(".data-intel-terminal") || host);
  if (!rows.length) return;
  const current = rows.findIndex((r) => r.classList.contains("term-row-selected"));
  const next = current < 0 ? (delta > 0 ? 0 : rows.length - 1) : Math.max(0, Math.min(rows.length - 1, current + delta));
  rows.forEach((r, i) => r.classList.toggle("term-row-selected", i === next));
  rows[next]?.scrollIntoView({ block: "nearest", behavior: REDUCED_MOTION ? "auto" : "smooth" });
  return rows[next];
}

function expandSelectedRow() {
  const selected = document.querySelector(
    ".term-row-selected[data-fi-event], .filing-intel-row.term-row-selected, .filing-intel-mobile-card.term-row-selected",
  );
  if (selected) {
    selected.dispatchEvent(new CustomEvent("tb:fi-expand", { bubbles: true }));
    return;
  }
  const stream = document.querySelector(".term-row-selected[data-stream]");
  if (stream) {
    const detail = stream.querySelector("details");
    if (detail) detail.open = true;
  }
}

async function refreshDataStreams() {
  try {
    const mod = await import("../panels/dataStreamsHealth.js" + window.location.search);
    if (typeof mod.refreshDataStreamsHealth === "function") await mod.refreshDataStreamsHealth();
  } catch {
    document.querySelector("[data-dsh-retry]")?.click();
  }
}

function onKeyDown(e) {
  if ((e.ctrlKey || e.metaKey) && String(e.key || "").toLowerCase() === "k") {
    e.preventDefault();
    openCommandPalette();
    return;
  }

  if (e.key === "/" && !isFormField(e.target) && !e.ctrlKey && !e.metaKey && !e.altKey) {
    e.preventDefault();
    openCommandPalette();
    return;
  }

  if (!isDataIntelActive() || isFormField(e.target)) return;
  if (e.ctrlKey || e.metaKey || e.altKey) return;

  if (e.key === "Escape") {
    closeDrawers();
    const dialog = document.getElementById("cmdPaletteDialog");
    if (dialog?.classList.contains("open")) dialog.classList.remove("open");
    return;
  }

  if (["1", "2", "3"].includes(e.key)) {
    e.preventDefault();
    e.stopImmediatePropagation();
    void jumpDataIntelTab(Number(e.key));
    return;
  }

  if (e.key === "j" || e.key === "J") {
    e.preventDefault();
    e.stopImmediatePropagation();
    moveRowSelection(1);
    return;
  }

  if (e.key === "k" || e.key === "K") {
    e.preventDefault();
    e.stopImmediatePropagation();
    moveRowSelection(-1);
    return;
  }

  if (e.key === "Enter") {
    const sel = document.querySelector(".term-row-selected");
    if (!sel) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    expandSelectedRow();
    return;
  }

  if (e.key === "r" || e.key === "R") {
    e.preventDefault();
    e.stopImmediatePropagation();
    void refreshDataStreams();
  }
}

export function mountDataIntelCommandBar(host) {
  if (!host || host.querySelector("[data-data-intel-tab]")) return;
  const bar = document.createElement("div");
  bar.className = "term-cmd-bar";
  bar.setAttribute("role", "tablist");
  bar.setAttribute("aria-label", "Data and filing intelligence");
  bar.innerHTML = `
    <div class="term-cmd-tabs">
      <button type="button" class="term-cmd-tab active" data-data-intel-tab="1" role="tab" aria-selected="true">1 · Streams</button>
      <button type="button" class="term-cmd-tab" data-data-intel-tab="2" role="tab" aria-selected="false">2 · Filing Intel</button>
      <button type="button" class="term-cmd-tab" data-data-intel-tab="3" role="tab" aria-selected="false">3 · Source Coverage</button>
    </div>
    <p class="term-kbd-hints"><kbd>1</kbd><kbd>2</kbd><kbd>3</kbd> tabs · <kbd>j</kbd>/<kbd>k</kbd> rows · <kbd>Enter</kbd> detail · <kbd>r</kbd> refresh streams · <kbd>Ctrl+K</kbd> palette</p>
  `;
  host.prepend(bar);
  bar.addEventListener("click", (event) => {
    const btn = event.target?.closest?.("[data-data-intel-tab]");
    if (!btn) return;
    void jumpDataIntelTab(Number(btn.getAttribute("data-data-intel-tab")));
  });
}

export function installTerminalShell() {
  document.addEventListener("keydown", onKeyDown, true);
  const dsh = document.getElementById("dataStreamsHealth");
  if (dsh) mountDataIntelCommandBar(dsh);
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", installTerminalShell);
  } else {
    installTerminalShell();
  }
}