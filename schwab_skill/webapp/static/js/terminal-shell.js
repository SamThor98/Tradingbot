/**
 * Shared Terminal Pro keyboard, palette, and motion helpers.
 * Uses the existing dashboard command palette when it is on the page.
 */

import { closeCommandPalette, openCommandPalette } from "../modules/commandPalette.js";
import { applyResearchTab } from "../modules/researchTabs.js";

const REDUCED_MOTION = typeof window !== "undefined"
  && window.matchMedia
  && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const LAB_PANES = Object.freeze([
  { key: "1", pane: "briefs", tab: "brief", section: "researchBriefsSection", screen: "research", group: "research" },
  { key: "2", pane: "signal", tab: null, section: "signalLabSection", screen: "backtest", group: "lab" },
  { key: "3", pane: "terrain", tab: "terrain", section: "researchMarketTerrainSection", screen: "research", group: "research" },
  { key: "4", pane: "evidence", tab: "edge", section: "researchEdgeSection", screen: "research", group: "research" },
  { key: "5", pane: "map", tab: "map", section: "researchMapSection", screen: "research", group: "research" },
  { key: "6", pane: "foundations", tab: "foundations", section: "researchFoundationsSection", screen: "research", group: "research" },
]);

let selectedIdx = 0;

export function prefersReducedMotion() {
  return REDUCED_MOTION;
}

export function flashPrice(el, direction) {
  if (!el || REDUCED_MOTION) return;
  el.classList.remove("tick-up", "tick-down");
  void el.offsetWidth;
  el.classList.add(direction === "down" ? "tick-down" : "tick-up");
}

function typingTarget(target) {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable;
}

function paletteOpen() {
  return Boolean(document.getElementById("cmdPaletteDialog")?.classList.contains("open"));
}

function labContextActive() {
  const body = document.body;
  if (!body) return false;
  if (body.classList.contains("ui-screen-research")) return true;
  if (!body.classList.contains("ui-screen-backtest")) return false;
  const lab = document.getElementById("signalLabSection");
  if (!lab) return false;
  const style = window.getComputedStyle(lab);
  return style.display !== "none" && style.visibility !== "hidden";
}

function jumpGroup(group) {
  document.querySelector(`.screen-switch-btn[data-nav-group="${group}"]`)?.click();
}

function revealSection(sectionId) {
  const el = document.getElementById(sectionId);
  if (!el) return;
  el.classList.remove("research-tab-hidden");
  el.scrollIntoView({ block: "start", behavior: REDUCED_MOTION ? "auto" : "smooth" });
}

export function activateLabPane(pane) {
  const spec = LAB_PANES.find((row) => row.pane === pane);
  if (!spec) return;
  jumpGroup(spec.group);
  window.setTimeout(() => {
    if (spec.tab) applyResearchTab(spec.tab);
    if (pane === "briefs") {
      revealSection("researchBriefSection");
      revealSection("researchBriefsSection");
    }
    if (pane === "map") {
      revealSection("researchMapSection");
      revealSection("researchSectorsSection");
    }
    if (pane === "foundations") {
      revealSection("researchFoundationsSection");
      revealSection("researchLibrarySection");
    }
    revealSection(spec.section);
    syncLabNav(pane);
  }, 40);
}

function syncLabNav(pane) {
  document.querySelectorAll("[data-research-lab-pane]").forEach((btn) => {
    const active = btn.getAttribute("data-research-lab-pane") === pane;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", active ? "true" : "false");
  });
}

function labRows() {
  const briefs = document.getElementById("researchBriefsSection");
  const briefsVisible = briefs && !briefs.classList.contains("research-tab-hidden")
    && document.body.classList.contains("ui-screen-research");
  if (briefsVisible) {
    return Array.from(briefs.querySelectorAll("[data-lab-row]"));
  }
  const lab = document.getElementById("signalLabSection");
  if (lab && document.body.classList.contains("ui-screen-backtest")) {
    const rows = Array.from(lab.querySelectorAll("[data-lab-row], .signal-lab-table tbody tr, .signal-lab-signal"));
    if (rows.length) return rows;
  }
  const visible = document.querySelector(".research-desk-panel:not(.research-tab-hidden) [data-lab-row], .research-desk-panel:not(.research-tab-hidden) tbody tr");
  if (visible) {
    const host = visible.closest(".research-desk-panel") || document;
    return Array.from(host.querySelectorAll("[data-lab-row], tbody tr"));
  }
  return [];
}

function paintSelection(rows) {
  rows.forEach((row, idx) => {
    row.classList.toggle("selected", idx === selectedIdx);
    if (row.matches("tr")) row.setAttribute("aria-selected", idx === selectedIdx ? "true" : "false");
  });
  rows[selectedIdx]?.scrollIntoView({ block: "nearest" });
}

function openSelected(rows) {
  const row = rows[selectedIdx];
  if (!row) return;
  const ticker = row.getAttribute("data-brief-ticker")
    || row.getAttribute("data-ticker")
    || row.querySelector("[data-brief-ticker]")?.getAttribute("data-brief-ticker");
  if (ticker) {
    row.querySelector("[data-brief-ticker]")?.click();
    if (!row.querySelector("[data-brief-ticker]") && row.hasAttribute("data-brief-ticker")) row.click();
    const hub = row.querySelector("a.ticker-hub-link");
    if (!row.hasAttribute("data-brief-ticker") && hub) hub.click();
    return;
  }
  const openBtn = row.querySelector("button, a");
  if (openBtn) openBtn.click();
  else row.click();
}

function closeDrawers() {
  if (paletteOpen()) {
    closeCommandPalette();
    return true;
  }
  const detail = document.getElementById("researchBriefsResult");
  if (detail?.dataset.open === "1") {
    detail.dataset.open = "0";
    return true;
  }
  const activity = document.getElementById("activityDrawer");
  if (activity?.classList.contains("open")) {
    document.getElementById("activityDrawerToggle")?.click();
    return true;
  }
  return false;
}

function bindLabNav() {
  document.querySelectorAll("[data-research-lab-pane]").forEach((btn) => {
    if (btn.dataset.wired) return;
    btn.dataset.wired = "1";
    btn.addEventListener("click", () => activateLabPane(btn.getAttribute("data-research-lab-pane")));
  });
}

function onKeydown(event) {
  if ((event.ctrlKey || event.metaKey) && String(event.key || "").toLowerCase() === "k") {
    event.preventDefault();
    event.stopImmediatePropagation();
    if (paletteOpen()) closeCommandPalette();
    else openCommandPalette();
    return;
  }

  if (event.key === "Escape") {
    if (closeDrawers()) {
      event.preventDefault();
      event.stopImmediatePropagation();
    }
    return;
  }

  if (typingTarget(event.target)) return;
  if (event.ctrlKey || event.metaKey || event.altKey) return;

  if (event.key === "/" && labContextActive()) {
    event.preventDefault();
    event.stopImmediatePropagation();
    openCommandPalette();
    return;
  }

  if (!labContextActive()) return;

  const pane = LAB_PANES.find((row) => row.key === event.key);
  if (pane) {
    event.preventDefault();
    event.stopImmediatePropagation();
    activateLabPane(pane.pane);
    return;
  }

  const rows = labRows();
  if (!rows.length) return;
  if (selectedIdx >= rows.length) selectedIdx = Math.max(0, rows.length - 1);

  if (event.key === "j" || event.key === "ArrowDown") {
    event.preventDefault();
    selectedIdx = Math.min(rows.length - 1, selectedIdx + 1);
    paintSelection(rows);
  } else if (event.key === "k" || event.key === "ArrowUp") {
    event.preventDefault();
    selectedIdx = Math.max(0, selectedIdx - 1);
    paintSelection(rows);
  } else if (event.key === "Enter") {
    event.preventDefault();
    openSelected(rows);
  }
}

export function bootTerminalShell() {
  if (document.documentElement.dataset.terminalShell === "1") return;
  document.documentElement.dataset.terminalShell = "1";
  bindLabNav();
  document.addEventListener("keydown", onKeydown, true);
  window.flashPrice = flashPrice;
  window.activateLabPane = activateLabPane;
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootTerminalShell);
  } else {
    bootTerminalShell();
  }
}
