/**
 * Research workspace sub-tabs — Portfolio, then the research desk loop,
 * then Quick check. Diligence (dossier / SEC) lives under Quick check Brief/Deep.
 * Backtest lives on its own top-level screen (Ctrl+5).
 *
 * Parked sections stay in the DOM for frozen ?section= aliases but are hidden
 * from the default workspace. Deep links call revealParkedSection().
 */

export const DEFAULT_RESEARCH_TAB = "portfolio";

const TAB_SECTIONS = Object.freeze({
  portfolio: [
    "researchSummaryLanding",
    "researchPortfolioPrimary",
    "portfolioSection",
    "weeklyHoldingsSection",
    "researchPortfolioSecondary",
    "themeStage2Section",
    "performanceSection",
    "cockpitMergedPanel",
    "cockpitSection",
  ],
  brief: ["researchBriefSection"],
  map: ["researchMapSection"],
  sectors: ["researchSectorsSection"],
  earnings: ["researchEarningsSection"],
  catalysts: ["catalystCalendarSection"],
  impact: ["catalystImpactSection"],
  financing: ["researchFinancingSection"],
  company: ["researchCompanySection", "stockPersonalitySection"],
  flow: ["capitalFlowScannerSection"],
  pillars: ["fourPillarScreenerSection"],
  bench: ["benchHealthSection"],
  screener: ["researchScreenerSection"],
  notes: ["researchNotesSection"],
  library: ["researchLibrarySection"],
  following: ["researchFollowingSection"],
  edge: ["researchEdgeSection"],
  drivers: ["researchDriverStudiesSection"],
  foundations: ["researchFoundationsSection"],
  sources: ["researchSourceCoverageSection"],
  guide: ["researchGuideSection"],
  terrain: ["researchMarketTerrainSection"],
  valuation: ["researchValuationWorkbookSection"],
  check: [
    "researchCheckPanel",
    "quickCheckSection",
    "eventProbabilitySection",
    "liquidPositioningSection",
    "pricingModelSection",
    "sharadarBundleSection",
    "reportSectionCard",
    "filingIntelSection",
    "secDataSection",
    "secCompareSection",
    "sharadarCompareSection",
  ],
});

/** Sections only visible when Quick check is in Deep mode. */
const CHECK_DEEP_SECTIONS = Object.freeze(["reportSectionCard", "secCompareSection", "sharadarCompareSection"]);

/**
 * Market color, recovery, and learning are not ticker diligence.
 * Hidden unless a frozen deep link asks for them.
 */
const PARKED_SECTIONS = Object.freeze([
  "researchAdvancedTools",
  "moversSection",
  "sectorsSection",
]);

const PARKED_REVEAL = Object.freeze({
  researchAdvancedTools: "researchAdvancedTools",
  recoverySection: "researchAdvancedTools",
  learningSection: "researchAdvancedTools",
  moversSection: "moversSection",
  sectorsSection: "sectorsSection",
});

/** Legacy stored tab keys from older layouts. */
const TAB_ALIASES = Object.freeze({
  advanced: "check",
  diligence: "check",
  "driver-studies": "drivers",
  "research-drivers": "drivers",
  "research-driver-studies": "drivers",
  "catalyst-impact": "impact",
  "research-impact": "impact",
  "research-foundations": "foundations",
  "source-coverage": "sources",
  "data-sources": "sources",
  "market-sandbox": "terrain",
  "research-terrain": "terrain",
  "valuation-workbooks": "valuation",
  "research-valuation": "valuation",
  "bench-health": "bench",
});

const SECTION_TO_TAB = Object.freeze({
  ...Object.entries(TAB_SECTIONS).reduce((acc, [tabKey, ids]) => {
    ids.forEach((id) => {
      acc[id] = tabKey;
    });
    return acc;
  }, {}),
  recoverySection: "check",
  learningSection: "check",
  researchAdvancedTools: "check",
  sectorsSection: "sectors",
  moversSection: "check",
  catalystJournalEntrySection: "brief",
  researchBriefsSection: "brief",
  // Portfolio sub-tab panels live inside portfolioSection.
  portfolioPanelRisk: "portfolio",
  portfolioPanelPositions: "portfolio",
  portfolioPanelBook: "portfolio",
  "book-calendar": "portfolio",
  "book-tax": "portfolio",
  "book-journal": "portfolio",
});

/** Sections that should open Quick check in Deep mode. */
const DEEP_SECTION_IDS = new Set(["reportSectionCard", "secCompareSection", "sharadarCompareSection"]);

const DENSITY_KEY = "tradingbot.ui.research_density";
const CHECK_MODE_KEY = "tradingbot.ui.research_check_mode";

export function researchTabForSection(sectionId) {
  return SECTION_TO_TAB[sectionId] || null;
}

export function normalizeResearchTab(tab) {
  const key = String(tab || DEFAULT_RESEARCH_TAB).trim().toLowerCase();
  const aliased = TAB_ALIASES[key] || key;
  return TAB_SECTIONS[aliased] ? aliased : DEFAULT_RESEARCH_TAB;
}

function normalizeCheckMode(mode) {
  const key = String(mode || "brief").trim().toLowerCase();
  return key === "deep" ? "deep" : "brief";
}

function normalizeDensity(density) {
  const key = String(density || "comfortable").trim().toLowerCase();
  return key === "dense" ? "dense" : "comfortable";
}

function applyCheckModeVisibility(tabKey, mode) {
  const deep = normalizeCheckMode(mode) === "deep";
  CHECK_DEEP_SECTIONS.forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    // Hidden unless Quick check tab is active AND Deep mode is on.
    const show = tabKey === "check" && deep;
    el.classList.toggle("research-tab-hidden", !show);
    el.classList.toggle("research-check-deep-only", true);
  });
  document.querySelectorAll("[data-research-check-mode-btn]").forEach((btn) => {
    const active = btn.getAttribute("data-research-check-mode-btn") === normalizeCheckMode(mode);
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", active ? "true" : "false");
  });
  const modeBar = document.getElementById("researchCheckModeBar");
  if (modeBar) {
    modeBar.hidden = tabKey !== "check";
    modeBar.setAttribute("aria-hidden", tabKey === "check" ? "false" : "true");
  }
  if (typeof document !== "undefined" && document.body) {
    document.body.dataset.researchCheckMode = normalizeCheckMode(mode);
  }
}

function readStoredCheckMode() {
  try {
    return normalizeCheckMode(localStorage.getItem(CHECK_MODE_KEY));
  } catch {
    return "brief";
  }
}

function writeStoredCheckMode(mode) {
  try {
    localStorage.setItem(CHECK_MODE_KEY, normalizeCheckMode(mode));
  } catch {
    /* ignore quota / private mode */
  }
}

export function applyResearchCheckMode(mode, { persist = true } = {}) {
  const next = normalizeCheckMode(mode);
  if (persist) writeStoredCheckMode(next);
  const activeTab =
    document.querySelector("[data-research-tab-btn].active")?.getAttribute("data-research-tab-btn") ||
    DEFAULT_RESEARCH_TAB;
  applyCheckModeVisibility(normalizeResearchTab(activeTab), next);
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("research_check_mode_change", { detail: { mode: next } }));
  }
}

function readStoredDensity() {
  try {
    return normalizeDensity(localStorage.getItem(DENSITY_KEY));
  } catch {
    return "comfortable";
  }
}

function writeStoredDensity(density) {
  try {
    localStorage.setItem(DENSITY_KEY, normalizeDensity(density));
  } catch {
    /* ignore */
  }
}

export function applyResearchDensity(density, { persist = true } = {}) {
  const next = normalizeDensity(density);
  if (persist) writeStoredDensity(next);
  // Global density belongs to deskPreferences.js (tradingbot.ui.density).
  if (typeof document !== "undefined" && document.body) {
    document.body.dataset.researchDensity = next;
  }
  document.querySelectorAll("[data-research-density-btn]").forEach((btn) => {
    const active = btn.getAttribute("data-research-density-btn") === next;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", active ? "true" : "false");
  });
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("research_density_change", { detail: { density: next } }));
  }
}

function hideParkedSections() {
  PARKED_SECTIONS.forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.classList.add("research-tab-hidden");
  });
}

function revealParkedSection(sectionId) {
  const parkedId = PARKED_REVEAL[sectionId];
  if (!parkedId) return;
  const el = document.getElementById(parkedId);
  if (!el) return;
  el.classList.remove("research-tab-hidden");
  if (el.tagName === "DETAILS") el.open = true;
}

/** Keep a ?section= / #id parked target visible after tab init re-hides it. */
function revealParkedFromUrl() {
  try {
    const id = String(window.location.hash || "").replace(/^#/, "");
    if (id && PARKED_REVEAL[id]) revealParkedSection(id);
  } catch {
    /* ignore */
  }
}

function setResearchTab(tab, { checkMode, syncUrl = true } = {}) {
  const key = normalizeResearchTab(tab);
  document.querySelectorAll("[data-research-tab-btn]").forEach((btn) => {
    const active = btn.getAttribute("data-research-tab-btn") === key;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", active ? "true" : "false");
    // Roving tabindex: only the active tab is a tab stop; arrows move focus.
    btn.tabIndex = active ? 0 : -1;
  });
  Object.entries(TAB_SECTIONS).forEach(([tabKey, ids]) => {
    ids.forEach((id) => {
      if (CHECK_DEEP_SECTIONS.includes(id)) return; // handled by check mode
      const el = document.getElementById(id);
      if (!el) return;
      el.classList.toggle("research-tab-hidden", tabKey !== key);
    });
  });
  hideParkedSections();
  revealParkedFromUrl();
  const briefsHost = document.getElementById("researchBriefsSection");
  if (briefsHost) briefsHost.classList.toggle("research-tab-hidden", key !== "brief");
  const journalHost = document.getElementById("catalystJournalEntrySection");
  if (journalHost) journalHost.classList.toggle("research-tab-hidden", key !== "brief");
  document.querySelectorAll("[data-research-lab-pane]").forEach((btn) => {
    const pane = btn.getAttribute("data-research-lab-pane");
    const active =
      (pane === "briefs" && key === "brief") ||
      (pane === "terrain" && key === "terrain") ||
      (pane === "evidence" && key === "edge") ||
      (pane === "map" && (key === "map" || key === "sectors")) ||
      (pane === "foundations" && (key === "foundations" || key === "library"));
    btn.classList.toggle("active", Boolean(active));
    btn.setAttribute("aria-selected", active ? "true" : "false");
  });
  const mode = checkMode != null ? normalizeCheckMode(checkMode) : readStoredCheckMode();
  applyCheckModeVisibility(key, mode);
  const sectionId = (TAB_SECTIONS[key] || [])[0];
  if (syncUrl && sectionId && typeof window !== "undefined" && window.history?.replaceState) {
    const url = new URL(window.location.href);
    url.hash = sectionId;
    window.history.replaceState(window.history.state, "", url);
  }
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("research_tab_change", { detail: { tab: key } }));
  }
}

/** Tie each tab to the sections it shows. Ids missing from this build are skipped. */
function linkTabsToPanels(nav) {
  nav.querySelectorAll("[data-research-tab-btn]").forEach((btn) => {
    const key = btn.getAttribute("data-research-tab-btn");
    const panels = (TAB_SECTIONS[key] || []).filter((id) => document.getElementById(id));
    if (!btn.id) btn.id = `researchTab-${key}`;
    if (panels.length) btn.setAttribute("aria-controls", panels.join(" "));
  });
}

const TAB_KEY_STEP = Object.freeze({ ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 });

export function initResearchTabs() {
  const nav = document.getElementById("researchTabNav");
  if (!nav || nav.dataset.wired) return;
  nav.dataset.wired = "1";

  applyResearchDensity(readStoredDensity(), { persist: false });
  linkTabsToPanels(nav);

  nav.querySelectorAll("[data-research-tab-btn]").forEach((btn) => {
    btn.addEventListener("click", () => {
      setResearchTab(btn.getAttribute("data-research-tab-btn") || DEFAULT_RESEARCH_TAB);
    });
  });
  // Arrow, Home and End navigation between tabs (same pattern as the topbar screen tabs).
  nav.addEventListener("keydown", (e) => {
    const delta = TAB_KEY_STEP[e.key];
    if (!delta && e.key !== "Home" && e.key !== "End") return;
    const btns = Array.from(nav.querySelectorAll("[data-research-tab-btn]"));
    const cur = btns.indexOf(document.activeElement);
    if (cur === -1) return;
    e.preventDefault();
    const target = e.key === "Home" ? 0 : e.key === "End" ? btns.length - 1 : cur + delta;
    const next = btns[(target + btns.length) % btns.length];
    setResearchTab(next.getAttribute("data-research-tab-btn") || DEFAULT_RESEARCH_TAB);
    next.focus();
  });
  document.querySelectorAll("[data-research-tab-link]").forEach((link) => {
    link.addEventListener("click", () => {
      const tab = link.getAttribute("data-research-tab-link");
      const mode = link.getAttribute("data-research-check-mode");
      if (tab === "diligence" || mode === "deep") {
        writeStoredCheckMode("deep");
        setResearchTab("check", { checkMode: "deep" });
        return;
      }
      if (tab) setResearchTab(tab);
    });
  });
  document.querySelectorAll("[data-research-density-btn]").forEach((btn) => {
    btn.addEventListener("click", () => {
      applyResearchDensity(btn.getAttribute("data-research-density-btn") || "comfortable");
    });
  });
  document.querySelectorAll("[data-research-check-mode-btn]").forEach((btn) => {
    btn.addEventListener("click", () => {
      applyResearchCheckMode(btn.getAttribute("data-research-check-mode-btn") || "brief");
    });
  });
  // Respect a tab already activated by a ?section= deep link during boot.
  const preselected = document
    .querySelector("[data-research-tab-btn].active")
    ?.getAttribute("data-research-tab-btn");
  // Leave the URL alone here. A Research hash written on every page load reads
  // as a deep link to the router, which then opens Research instead of Today.
  setResearchTab(preselected || DEFAULT_RESEARCH_TAB, { syncUrl: false });
}

export function applyResearchTab(tab) {
  const key = normalizeResearchTab(tab);
  if (key === "check" && (tab === "diligence" || String(tab).toLowerCase() === "diligence")) {
    writeStoredCheckMode("deep");
    setResearchTab("check", { checkMode: "deep" });
    return;
  }
  setResearchTab(key);
}

export function getActiveResearchTab() {
  const btn = document.querySelector("[data-research-tab-btn].active");
  return normalizeResearchTab(btn?.getAttribute("data-research-tab-btn"));
}

export function activateResearchTabForSection(sectionId) {
  const tab = researchTabForSection(sectionId);
  if (!tab) return;
  if (tab === "check" && DEEP_SECTION_IDS.has(sectionId)) {
    writeStoredCheckMode("deep");
    setResearchTab("check", { checkMode: "deep" });
    return;
  }
  applyResearchTab(tab);
  if (PARKED_REVEAL[sectionId]) revealParkedSection(sectionId);
}
