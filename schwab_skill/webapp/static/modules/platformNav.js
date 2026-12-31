/**
 * WAVE 6 platform navigation.
 *
 * One grouped chrome over the existing five screen modes. Frozen
 * ``?screen=`` and ``?section=`` aliases stay valid. New group names
 * (home, ticker, ideas, journal, data, lab) alias onto those modes.
 */

import { activateResearchTabForSection } from "./researchTabs.js";

export const TICKER_RE = /^[A-Z][A-Z0-9.]{0,9}$/;

export const SCREEN_FOR_GROUP = Object.freeze({
  home: "operations",
  ticker: "ticker",
  research: "research",
  ideas: "operations",
  journal: "operations",
  data: "research",
  lab: "backtest",
  intel: "intel",
  system: "diagnostics",
});

export const GROUP_FOR_SCREEN = Object.freeze({
  operations: "home",
  research: "research",
  intel: "intel",
  diagnostics: "system",
  backtest: "lab",
  ticker: "ticker",
});

const NAV_GROUP_LIST = [
  {
    id: "home",
    label: "Home",
    hint: "Inbox, briefing, and OS home",
    screen: "operations",
    landing: "decisionInboxSection",
    destinations: [
      { id: "decisionInboxSection", label: "Decision inbox", screen: "operations" },
      { id: "cioBriefingSection", label: "CIO briefing", screen: "operations" },
      { id: "workflowPrimary", label: "Workflow", screen: "operations" },
      { id: "scanStudioPanel", label: "Scan studio", screen: "operations" },
      { id: "operatorAgentsSection", label: "Operator desk", screen: "operations" },
      { id: "peadCanarySection", label: "PEAD canary", screen: "operations" },
      { id: "osHome", label: "OS home", screen: "backtest" },
    ],
  },
  {
    id: "ticker",
    label: "Ticker",
    hint: "Ticker hub and company file",
    screen: "ticker",
    landing: "tickerHubSection",
    destinations: [
      { id: "tickerHubSection", label: "Ticker hub", screen: "ticker" },
      { id: "researchCompanySection", label: "Company file", screen: "research" },
      { id: "quickCheckSection", label: "Quick check", screen: "research" },
      { id: "researchValuationWorkbookSection", label: "Valuation workbook", screen: "research" },
      { id: "portfolioSection", label: "Portfolio", screen: "research" },
      { id: "positionIntelSection", label: "Position intel", screen: "intel" },
    ],
  },
  {
    id: "research",
    label: "Research Desk",
    hint: "Alpha, macro, evidence, history",
    screen: "research",
    landing: "researchBriefSection",
    destinations: [
      { id: "researchBriefSection", label: "Brief", screen: "research" },
      { id: "researchMapSection", label: "Market map", screen: "research" },
      { id: "researchSectorsSection", label: "Sectors", screen: "research" },
      { id: "researchEdgeSection", label: "Prospective evidence", screen: "research" },
      { id: "researchMarketTerrainSection", label: "Macro / terrain", screen: "research" },
      { id: "researchFoundationsSection", label: "Foundations", screen: "research" },
      { id: "researchNotesSection", label: "Notes", screen: "research" },
      { id: "researchLibrarySection", label: "Library", screen: "research" },
      { id: "researchFollowingSection", label: "Following", screen: "research" },
      { id: "researchSourceCoverageSection", label: "Readiness / sources", screen: "research" },
      { id: "researchGuideSection", label: "Guide", screen: "research" },
    ],
  },
  {
    id: "ideas",
    label: "Ideas",
    hint: "Scanner, screener, briefs",
    screen: "operations",
    landing: "scanSection",
    destinations: [
      { id: "scanSection", label: "Scanner", screen: "operations" },
      { id: "researchScreenerSection", label: "Screener", screen: "research" },
      { id: "researchDriverStudiesSection", label: "Driver studies", screen: "research" },
      { id: "researchEarningsSection", label: "Earnings calendar", screen: "research" },
      { id: "themeStage2Section", label: "Theme Stage 2", screen: "research" },
      { id: "pendingSection", label: "Review queue", screen: "operations" },
      { id: "synapsesSection", label: "Synapses", screen: "operations" },
      { id: "readyBenchSection", label: "Ready bench", screen: "operations" },
    ],
  },
  {
    id: "journal",
    label: "Journal",
    hint: "Catalyst journal and scorecards",
    screen: "operations",
    landing: "catalystScorecardSection",
    destinations: [
      { id: "catalystScorecardSection", label: "Catalyst scorecard", screen: "operations" },
      { id: "osJournal", label: "Catalyst journal", screen: "backtest" },
      { id: "settledLessonsSection", label: "Settled lessons", screen: "operations" },
      { id: "retestStatusSection", label: "Retest status", screen: "operations" },
    ],
  },
  {
    id: "data",
    label: "Data",
    hint: "Filings, fundamentals, coverage",
    screen: "research",
    landing: "researchSourceCoverageSection",
    destinations: [
      { id: "filingIntelSection", label: "Filing Intel", screen: "research" },
      { id: "secCompareSection", label: "SEC compare", screen: "research" },
      { id: "researchFinancingSection", label: "Financing / dilution", screen: "research" },
      { id: "sharadarBundleSection", label: "Fundamentals / insiders", screen: "research" },
      { id: "liquidPositioningSection", label: "Short interest / positioning", screen: "research" },
      { id: "researchSourceCoverageSection", label: "Data coverage", screen: "research" },
      { id: "dataStreamsHealth", label: "Data streams health", screen: "diagnostics" },
      { id: "platformRefreshSection", label: "Refresh status", screen: "diagnostics" },
    ],
  },
  {
    id: "intel",
    label: "Intel",
    hint: "Conviction, volatility, options",
    screen: "intel",
    landing: "positionIntelSection",
    destinations: [
      { id: "positionIntelSection", label: "Position intel", screen: "intel" },
      { id: "researchCompanySection", label: "Company file", screen: "research" },
    ],
  },
  {
    id: "lab",
    label: "Lab",
    hint: "Backtest OS and library",
    screen: "backtest",
    landing: "osHome",
    destinations: [
      { id: "osHome", label: "OS home", screen: "backtest" },
      { id: "osLibrary", label: "Library", screen: "backtest" },
      { id: "osRiskCheck", label: "Risk check", screen: "backtest" },
      { id: "osDataHealth", label: "Data health", screen: "backtest" },
      { id: "osDrift", label: "Drift", screen: "backtest" },
      { id: "backtestSection", label: "Backtest workspace", screen: "backtest" },
      { id: "backtestLeaderboard", label: "Leaderboard", screen: "backtest" },
      { id: "backtestLiveMonitor", label: "Live monitor", screen: "backtest" },
      { id: "threeMindsPaperSection", label: "Paper book", screen: "backtest" },
      { id: "signalLabSection", label: "Signal Lab", screen: "backtest" },
    ],
  },
  {
    id: "system",
    label: "System",
    hint: "Health, calibration, settings",
    screen: "diagnostics",
    landing: "healthRibbon",
    destinations: [
      { id: "healthRibbon", label: "Health", screen: "diagnostics" },
      { id: "governmentNewsSection", label: "Government news", screen: "diagnostics" },
      { id: "jobHeartbeatSection", label: "Job heartbeat", screen: "diagnostics" },
      { id: "dataStreamsHealth", label: "Data streams", screen: "diagnostics" },
      { id: "platformRefreshSection", label: "Refresh status", screen: "diagnostics" },
      { id: "synapsesSection", label: "Synapses", screen: "operations" },
      { id: "calibrationSection", label: "Calibration", screen: "diagnostics" },
      { id: "shadowScoreboardSection", label: "Shadow scoreboard", screen: "diagnostics" },
      { id: "reviewLoopSection", label: "Review loop", screen: "diagnostics" },
      { id: "onboardingSection", label: "Connect / settings", screen: "diagnostics" },
      { id: "settingsSection", label: "Risk presets", screen: "diagnostics" },
    ],
  },
];

export const NAV_GROUPS = Object.freeze(NAV_GROUP_LIST);

/** Old aliases that now land on the better of two overlapping panels. */
export const SECTION_REDIRECTS = Object.freeze({
  sectors: "researchSectorsSection",
  movers: "researchScreenerSection",
});

export const PANEL_HELP = Object.freeze({
  cioBriefingSection: "What changed on the desk today, and which facts are still unknown.",
  decisionInboxSection: "Human review records for candidates. Nothing here places an order.",
  workflowPrimary: "The scan, review, and approve path. Follow it before staging a name.",
  scanStudioPanel: "Which universe, strategy, and gates the next scan will use.",
  operatorAgentsSection: "Desk agents and their last work. Read-only unless you start a task.",
  grokReviewSection: "Stored Grok review notes for the current desk. Missing notes stay missing.",
  agentMonitorSection: "Read-only task, objective, last work, wait, and drift for tab agents.",
  peadCanarySection: "Post-earnings drift canary sleeve. A canary is not a trade instruction.",
  catalystScorecardSection: "How past catalyst calls resolved versus SPY after enough samples.",
  retestStatusSection: "Whether holdings and scan names still meet the original setup.",
  settledLessonsSection: "Closed calls and what they taught. Use them to challenge the next thesis.",
  scanSection: "Today's scan funnel: who passed, who is close, and why others failed.",
  pendingSection: "Staged ideas waiting for a typed-ticker approval. Research first.",
  researchBriefSection: "Daily measured brief: sector, scan, and book facts with as-of stamps.",
  researchMapSection: "Sector ETF moves versus SPY. Use it to see where capital is flowing.",
  researchSectorsSection: "Leadership board for sectors. Compare relative strength before a thesis.",
  researchEarningsSection: "Upcoming and recent earnings dates plus first-session reaction.",
  researchFinancingSection: "Offerings, ATM, and dilution events that can change share count.",
  researchCompanySection: "One ticker file: chart, filings, and stored company evidence.",
  researchScreenerSection: "Ready screens with live counts. A screen is not a trade signal.",
  researchNotesSection: "Published view, filing observation, and inside notes for a name.",
  researchLibrarySection: "Local research vault. Open a stored note without leaving the desk.",
  researchFollowingSection: "Watchlist, book, and scan names you asked the desk to keep in view.",
  researchEdgeSection: "Historical discovery dossier and prospective evidence. UNMEASURED is not a pass.",
  researchDriverStudiesSection: "Tests what actually moved the stock. Use it to challenge a story.",
  researchFoundationsSection: "Literature claims versus measured desk evidence.",
  researchSourceCoverageSection: "Which research inputs are present, partial, or missing.",
  researchGuideSection: "How the research loop works, including Edge evidence.",
  researchMarketTerrainSection: "Market terrain and macro context for the current tape.",
  researchValuationWorkbookSection: "Manual FCFF workbook. Prefill stays preview-only until you apply it.",
  quickCheckSection: "Brief or deep diligence on one ticker without leaving Research.",
  filingIntelSection: "Filing events and summaries. Missing filings stay missing.",
  secCompareSection: "Side-by-side SEC filing compare. Use it to check a catalyst claim.",
  sharadarBundleSection: "PIT fundamentals, 13F, and insiders when the bundle is enabled.",
  liquidPositioningSection: "Shadow perp funding and open interest. Positioning, not a signal.",
  themeStage2Section: "Theme and sector Stage 2 names. Confirm price action before a thesis.",
  portfolioSection: "Book, risk, and positions. Start here before adding a new name.",
  performanceSection: "Book performance history. Past results are not a live edge claim.",
  positionIntelSection: "Conviction, volatility, and option context for open positions.",
  healthRibbon: "Whether the desk can trust quotes, scans, and validation right now.",
  governmentNewsSection: "Official releases that can move a catalyst. Check the as-of stamp.",
  jobHeartbeatSection: "Whether background jobs last ran, failed, or are still waiting.",
  shadowScoreboardSection: "Shadow plugin scores versus the live book. Shadow is not LIVE.",
  reviewLoopSection: "Queued review items after scans and decisions.",
  settingsSection: "Risk presets and guardrails. Changing a preset does not place an order.",
  osHome: "TradingBot OS home: catalog, journal, risk, health, and drift. No orders.",
  osJournal: "Took or Passed, plus why. Outcomes stay pending until local bars exist.",
  osLibrary: "Stored OS backtest runs. Open a run to read the method and result.",
  osRiskCheck: "OS risk snapshot for the current book. Fail-closed when data is missing.",
  osDataHealth: "Whether OS inputs are fresh enough to trust a replay.",
  osDrift: "Whether live behavior has drifted from the signed book.",
  backtestSection: "Queue and read historical replays. A backtest is not live edge.",
  backtestLeaderboard: "Ranked historical runs. Rank is not a promotion.",
  backtestLiveMonitor: "Worker status for a running replay.",
  threeMindsPaperSection: "Paper book for the three-minds sleeve. No live orders.",
  calibrationSection: "Whether predicted probabilities match realized hit rates.",
  onboardingSection: "Connect Schwab market data and manage account settings.",
  tickerHubSection: "One ticker, every cached stream, each with an as-of stamp. Missing streams stay empty.",
  signalLabSection: "Forward-return study for a signal. Sample size and holdout checks come before any claim.",
  dataStreamsHealth: "Which research caches are present, stale, or missing. This panel does not fetch vendor data.",
  synapsesSection: "Named rules compare cached streams. A synapse is a research question, not proven alpha.",
  platformRefreshSection: "Last refresh clocks for free platform streams. A missing manifest stays No data yet.",
});

const GROUP_BY_ID = Object.freeze(Object.fromEntries(NAV_GROUPS.map((group) => [group.id, group])));

export function normalizeTicker(raw) {
  const ticker = String(raw || "")
    .trim()
    .toUpperCase();
  return TICKER_RE.test(ticker) ? ticker : "";
}

export function groupById(id) {
  return GROUP_BY_ID[String(id || "").toLowerCase()] || null;
}

export function inferGroupFromLocation({ screen = "", hash = "", researchTab = "", screenParam = "" } = {}) {
  const alias = String(screenParam || "")
    .trim()
    .toLowerCase();
  const id = String(hash || "").replace(/^#/, "");
  if (!id && ["home", "ticker", "ideas", "journal", "data", "lab"].includes(alias)) {
    return alias;
  }
  if (id === "osJournal" || id === "catalystScorecardSection" || id === "settledLessonsSection") {
    return "journal";
  }
  if (
    id === "osHome" ||
    id === "osLibrary" ||
    id === "osRiskCheck" ||
    id === "osDataHealth" ||
    id === "osDrift" ||
    id === "backtestSection" ||
    id === "backtestLeaderboard" ||
    id === "backtestLiveMonitor" ||
    id === "threeMindsPaperSection" ||
    screen === "backtest"
  ) {
    return "lab";
  }
  if (
    id === "researchCompanySection" ||
    id === "quickCheckSection" ||
    researchTab === "company" ||
    researchTab === "check"
  ) {
    return "ticker";
  }
  if (screen === "ticker" || id === "tickerHubSection" || screenParam === "ticker") {
    return "ticker";
  }
  if (screen === "intel" || id === "positionIntelSection") {
    return "intel";
  }
  if (
    id === "scanSection" ||
    id === "pendingSection" ||
    id === "researchScreenerSection" ||
    id === "researchDriverStudiesSection" ||
    id === "researchEarningsSection" ||
    id === "themeStage2Section" ||
    researchTab === "screener" ||
    researchTab === "drivers" ||
    researchTab === "earnings"
  ) {
    return "ideas";
  }
  if (
    id === "filingIntelSection" ||
    id === "secCompareSection" ||
    id === "researchFinancingSection" ||
    id === "sharadarBundleSection" ||
    id === "liquidPositioningSection" ||
    researchTab === "financing" ||
    researchTab === "sources"
  ) {
    return "data";
  }
  if (screen === "diagnostics") return "system";
  if (screen === "research") return "research";
  if (screen === "operations") {
    if (id === "scanSection" || id === "pendingSection") return "ideas";
    return "home";
  }
  return GROUP_FOR_SCREEN[screen] || "home";
}

export function redirectSectionAlias(alias) {
  const key = String(alias || "")
    .trim()
    .toLowerCase();
  return SECTION_REDIRECTS[key] || "";
}

function prefersReducedMotion() {
  try {
    return Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches);
  } catch {
    return false;
  }
}

function scrollToId(id) {
  const el = document.getElementById(id);
  if (!el) return;
  el.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
}

function currentResearchTab() {
  return (
    document.querySelector("[data-research-tab-btn].active")?.getAttribute("data-research-tab-btn") || ""
  );
}

export function renderDestinationStrip(groupId) {
  const host = document.getElementById("platformNavDestinations");
  const group = groupById(groupId);
  if (!host || !group) return;
  host.replaceChildren();
  const label = document.createElement("p");
  label.className = "platform-nav-dest-label";
  label.id = "platformNavDestLabel";
  label.textContent = `${group.label}: ${group.hint}`;
  host.appendChild(label);
  const list = document.createElement("ul");
  list.className = "platform-nav-dest-list";
  group.destinations.forEach((dest) => {
    const item = document.createElement("li");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "platform-nav-dest";
    btn.dataset.navDest = dest.id;
    btn.dataset.navScreen = dest.screen;
    btn.textContent = dest.label;
    item.appendChild(btn);
    list.appendChild(item);
  });
  host.appendChild(list);
}

export function syncPlatformNav(screenMode) {
  if (typeof document === "undefined") return;
  const hash = window.location?.hash || "";
  let screenParam = "";
  try {
    screenParam = new URL(window.location.href).searchParams.get("screen") || "";
  } catch {
    screenParam = "";
  }
  const groupId = inferGroupFromLocation({
    screen: screenMode,
    hash,
    researchTab: currentResearchTab(),
    screenParam,
  });
  document.body.dataset.navGroup = groupId;
  document.querySelectorAll(".screen-switch-btn[data-nav-group]").forEach((btn) => {
    const active = btn.getAttribute("data-nav-group") === groupId;
    btn.setAttribute("aria-selected", active ? "true" : "false");
    btn.setAttribute("tabindex", active ? "0" : "-1");
    btn.classList.toggle("active", active);
    if (active) {
      const label = document.getElementById("workspaceMenuLabel");
      const name = btn.querySelector(".tab-label")?.textContent || "";
      if (label && name) label.textContent = name;
    }
  });
  document.querySelectorAll("[data-mobile-nav-group]").forEach((btn) => {
    const active = btn.getAttribute("data-mobile-nav-group") === groupId;
    btn.classList.toggle("is-active", active);
    if (active) btn.setAttribute("aria-current", "page");
    else btn.removeAttribute("aria-current");
  });
  renderDestinationStrip(groupId);
}

function jumpToDestination(dest, applyScreenMode) {
  if (!dest) return;
  if (typeof applyScreenMode === "function") {
    applyScreenMode(dest.screen, { updateUrl: true });
  }
  activateResearchTabForSection(dest.id);
  const fold = document.getElementById(dest.id);
  if (fold && fold.tagName === "DETAILS") fold.open = true;
  scrollToId(dest.id);
  try {
    const url = new URL(window.location.href);
    url.searchParams.set("screen", dest.screen);
    url.hash = dest.id;
    window.history.replaceState({}, "", `${url.pathname}?${url.searchParams.toString()}#${dest.id}`);
  } catch {
    /* ignore */
  }
  syncPlatformNav(dest.screen);
}

export function openTickerFile(rawTicker, applyScreenMode) {
  const ticker = normalizeTicker(rawTicker);
  if (!ticker) return false;
  if (typeof applyScreenMode === "function") {
    applyScreenMode("ticker", { updateUrl: true });
  }
  try {
    const url = new URL(window.location.href);
    url.searchParams.set("screen", "ticker");
    url.searchParams.set("symbol", ticker);
    url.hash = "tickerHubSection";
    window.history.replaceState({}, "", `${url.pathname}?${url.searchParams.toString()}#tickerHubSection`);
  } catch {
    /* ignore */
  }
  const hubInput = document.getElementById("tickerHubSearchInput");
  if (hubInput) hubInput.value = ticker;
  scrollToId("tickerHubSection");
  syncPlatformNav("ticker");
  window.dispatchEvent(new CustomEvent("ticker-hub-open", { detail: { ticker } }));
  return true;
}

export function installPanelHelp(root = document) {
  Object.entries(PANEL_HELP).forEach(([sectionId, text]) => {
    const section = root.getElementById?.(sectionId) || document.getElementById(sectionId);
    if (!section || section.querySelector(":scope > .panel-help")) return;
    const wrap = document.createElement("div");
    wrap.className = "panel-help";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "panel-help-btn";
    btn.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-controls", `panelHelp-${sectionId}`);
    btn.setAttribute("aria-label", "What this panel tells you");
    btn.textContent = "i";
    const tip = document.createElement("p");
    tip.id = `panelHelp-${sectionId}`;
    tip.className = "panel-help-tip";
    tip.setAttribute("role", "note");
    tip.hidden = true;
    tip.textContent = text;
    btn.addEventListener("click", () => {
      const open = btn.getAttribute("aria-expanded") === "true";
      btn.setAttribute("aria-expanded", open ? "false" : "true");
      tip.hidden = open;
    });
    btn.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        btn.setAttribute("aria-expanded", "false");
        tip.hidden = true;
      }
    });
    wrap.append(btn, tip);
    if (section.tagName === "DETAILS") {
      const summary = section.querySelector(":scope > summary");
      if (summary) summary.after(wrap);
      else section.insertBefore(wrap, section.firstChild);
    } else {
      section.insertBefore(wrap, section.firstChild);
    }
  });
}

export function installPlatformNav({ applyScreenMode } = {}) {
  if (typeof document === "undefined") return () => {};

  const onGroupClick = (event) => {
    const btn = event.target?.closest?.("[data-nav-group], [data-mobile-nav-group]");
    if (!btn) return;
    const groupId = btn.getAttribute("data-nav-group") || btn.getAttribute("data-mobile-nav-group");
    if (groupId === "more") {
      const sheet = document.getElementById("platformNavMore");
      if (!sheet) return;
      const open = sheet.hidden;
      sheet.hidden = !open;
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      return;
    }
    const group = groupById(groupId);
    if (!group) return;
    event.preventDefault();
    jumpToDestination({ id: group.landing, screen: group.screen }, applyScreenMode);
    const sheet = document.getElementById("platformNavMore");
    if (sheet) sheet.hidden = true;
  };

  const onDestClick = (event) => {
    const btn = event.target?.closest?.("[data-nav-dest]");
    if (!btn) return;
    jumpToDestination(
      { id: btn.getAttribute("data-nav-dest"), screen: btn.getAttribute("data-nav-screen") },
      applyScreenMode,
    );
  };

  const onTickerSubmit = (event) => {
    event.preventDefault();
    const input = document.getElementById("platformTickerInput");
    const status = document.getElementById("platformTickerStatus");
    const ok = openTickerFile(input?.value, applyScreenMode);
    if (status) {
      status.textContent = ok
        ? `Opened ticker hub for ${normalizeTicker(input?.value)}.`
        : "Enter a ticker such as AAPL. Letters, digits, and dots only.";
    }
  };

  document.getElementById("workspaceTabs")?.addEventListener("click", onGroupClick);
  document.getElementById("platformNavDestinations")?.addEventListener("click", onDestClick);
  document.querySelector(".mobile-primary-dock")?.addEventListener("click", onGroupClick);
  document.getElementById("platformNavMore")?.addEventListener("click", onGroupClick);
  document.getElementById("platformTickerSearch")?.addEventListener("submit", onTickerSubmit);
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const sheet = document.getElementById("platformNavMore");
    const moreBtn = document.querySelector('[data-mobile-nav-group="more"]');
    if (!sheet || sheet.hidden) return;
    sheet.hidden = true;
    moreBtn?.setAttribute("aria-expanded", "false");
    moreBtn?.focus();
  });
  window.addEventListener("hashchange", () => {
    const screen = document.body.classList.contains("ui-screen-research")
      ? "research"
      : document.body.classList.contains("ui-screen-backtest")
        ? "backtest"
        : document.body.classList.contains("ui-screen-diagnostics")
          ? "diagnostics"
          : document.body.classList.contains("ui-screen-intel")
            ? "intel"
            : document.body.classList.contains("ui-screen-ticker")
              ? "ticker"
              : "operations";
    syncPlatformNav(screen);
  });

  installPanelHelp(document);
  const initialScreen =
    document.body.classList.contains("ui-screen-research")
      ? "research"
      : document.body.classList.contains("ui-screen-backtest")
        ? "backtest"
        : document.body.classList.contains("ui-screen-diagnostics")
          ? "diagnostics"
          : document.body.classList.contains("ui-screen-intel")
            ? "intel"
            : document.body.classList.contains("ui-screen-ticker")
              ? "ticker"
              : "operations";
  syncPlatformNav(initialScreen);

  return () => {
    document.getElementById("workspaceTabs")?.removeEventListener("click", onGroupClick);
  };
}
