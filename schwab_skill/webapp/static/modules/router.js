/**
 * Tiny client-side router for the dashboard.
 *
 * The dashboard is a single HTML page with anchored sections rather than a
 * full SPA, so the "router" surface is small:
 *
 *   1. `handleRouteHash`              — react to ``window.location.hash`` by
 *                                       opening any ancestor <details> and
 *                                       smooth-scrolling the target into view.
 *   2. `applyQuerySectionDeepLink`    — translate ``?section=foo`` (the
 *                                       human-friendly query param links we
 *                                       hand out in emails / docs) into the
 *                                       canonical ``#fooSection`` hash via
 *                                       ``history.replaceState`` so refresh /
 *                                       back-button keep working.
 *   3. `clearOAuthQueryParams`        — strip the Schwab OAuth callback
 *                                       params off the URL once we've consumed
 *                                       them, again via ``replaceState`` so
 *                                       no history entry is added.
 *   4. `canonicalizeResearchDeepLink` — rewrite explicitly known Research
 *                                       section ids / aliases to
 *                                       ``?screen=research#canonicalId``
 *                                       before ``app.js`` infers the screen.
 *   5. `installRouter`                — wire the ``hashchange`` listener and
 *                                       run the initial pass. Returns an
 *                                       uninstall fn for tests / hot-reload.
 *
 * Pulled out of ``app.js`` so the entry point is shorter and the alias map
 * is easy to unit-test in isolation. See [[static-module-layout]] in the
 * wiki for the broader breakup.
 */

import { activateResearchTabForSection } from "./researchTabs.js";

/**
 * True when the URL hash carries Supabase OAuth / magic-link tokens.
 * The deep-link rewriter must not replace this hash or sign-in from email links fails.
 */
export function isSupabaseAuthCallbackHash(hash = "") {
  const raw = String(hash || "").replace(/^#/, "").trim();
  if (!raw) return false;
  try {
    const params = new URLSearchParams(raw);
    return (
      params.has("access_token") ||
      params.has("refresh_token") ||
      params.get("type") === "magiclink" ||
      params.get("type") === "signup" ||
      params.has("error_description")
    );
  } catch {
    return raw.includes("access_token=") || raw.includes("error_description=");
  }
}

/**
 * Default short-form ``?section=…`` aliases. Keep keys lowercase; values are
 * the actual element ``id`` to anchor to. New aliases land here so docs /
 * emails can keep using friendly names without callers having to know the
 * DOM id.
 */
export const SECTION_ALIASES = Object.freeze({
  backtest: "backtestSection",
  "three-minds-paper": "threeMindsPaperSection",
  paper: "threeMindsPaperSection",
  backtests: "backtestSection",
  lab: "backtestSummaryLanding",
  "signal-lab": "signalLabSection",
  signallab: "signalLabSection",
  os: "osHome",
  "os-library": "osLibrary",
  library: "osLibrary",
  "os-journal": "osJournal",
  "os-risk": "osRiskCheck",
  "os-health": "osDataHealth",
  "os-drift": "osDrift",
  leaderboard: "backtestLeaderboard",
  btmonitor: "backtestLiveMonitor",
  "backtest-monitor": "backtestLiveMonitor",
  pending: "pendingSection",
  inbox: "decisionInboxSection",
  "decision-inbox": "decisionInboxSection",
  queue: "pendingSection",
  approvals: "pendingSection",
  trades: "pendingSection",
  scan: "scanSection",
  candidates: "scanSection",
  scanstudio: "scanStudioPanel",
  "scan-studio": "scanStudioPanel",
  desk: "operatorAgentsSection",
  "operator-desk": "operatorAgentsSection",
  grok: "grokReviewSection",
  "grok-review": "grokReviewSection",
  todayagent: "todayTabAgent",
  "today-agent": "todayTabAgent",
  debateagent: "debateTabAgent",
  "debate-agent": "debateTabAgent",
  tabagents: "tabAgentsSection",
  "tab-agents": "tabAgentsSection",
  monitor: "agentMonitorSection",
  "agent-monitor": "agentMonitorSection",
  peadcanary: "peadCanarySection",
  canary: "peadCanarySection",
  "pead-canary": "peadCanarySection",
  scorecard: "catalystScorecardSection",
  "catalyst-scorecard": "catalystScorecardSection",
  "stage2-forward": "stage2ForwardScorecardSection",
  "forward-paper": "stage2ForwardScorecardSection",
  "ready-bench": "readyBenchSection",
  bench: "readyBenchSection",
  iwm: "iwmGateSection",
  "iwm-gate": "iwmGateSection",
  retest: "retestStatusSection",
  "retest-status": "retestStatusSection",
  lessons: "settledLessonsSection",
  "settled-lessons": "settledLessonsSection",
  workflow: "workflowPrimary",
  connect: "onboardingSection",
  onboarding: "onboardingSection",
  setup: "onboardingSection",
  settings: "settingsWorkspaceIntro",
  diagnostics: "diagnosticsWorkspaceIntro",
  intel: "positionIntelSection",
  positionintel: "positionIntelSection",
  health: "healthRibbon",
  government: "governmentNewsSection",
  "government-news": "governmentNewsSection",
  heartbeat: "jobHeartbeatSection",
  "job-heartbeat": "jobHeartbeatSection",
  "data-health": "dataStreamsHealth",
  "data-streams": "dataStreamsHealth",
  datastreams: "dataStreamsHealth",
  datahealth: "dataStreamsHealth",
  operations: "operationsWorkspaceIntro",
  sectors: "researchSectorsSection",
  brief: "researchBriefSection",
  "research-brief": "researchBriefSection",
  "research-briefs": "researchBriefsSection",
  "one-page-briefs": "researchBriefsSection",
  "log-call": "catalystJournalEntrySection",
  "journal-entry": "catalystJournalEntrySection",
  "catalyst-journal": "catalystJournalEntrySection",
  "research-map": "researchMapSection",
  map: "researchMapSection",
  "research-sectors": "researchSectorsSection",
  earnings: "researchEarningsSection",
  catalysts: "catalystCalendarSection",
  "catalyst-calendar": "catalystCalendarSection",
  impact: "catalystImpactSection",
  "catalyst-impact": "catalystImpactSection",
  financing: "researchFinancingSection",
  company: "researchCompanySection",
  personality: "stockPersonalitySection",
  "stock-personality": "stockPersonalitySection",
  screener: "researchScreenerSection",
  flow: "capitalFlowScannerSection",
  "flow-scan": "capitalFlowScannerSection",
  "capital-flow": "capitalFlowScannerSection",
  "capital-flow-scanner": "capitalFlowScannerSection",
  pillars: "fourPillarScreenerSection",
  "four-pillar": "fourPillarScreenerSection",
  "four-pillar-screen": "fourPillarScreenerSection",
  "four-pillar-screener": "fourPillarScreenerSection",
  "4-pillar": "fourPillarScreenerSection",
  "bench-health": "benchHealthSection",
  "bench-health-panel": "benchHealthSection",
  "research-notes": "researchNotesSection",
  "research-library": "researchLibrarySection",
  following: "researchFollowingSection",
  "research-guide": "researchGuideSection",
  edge: "researchEdgeSection",
  "research-edge": "researchEdgeSection",
  drivers: "researchDriverStudiesSection",
  "driver-studies": "researchDriverStudiesSection",
  "research-drivers": "researchDriverStudiesSection",
  "research-driver-studies": "researchDriverStudiesSection",
  foundations: "researchFoundationsSection",
  "research-foundations": "researchFoundationsSection",
  sources: "researchSourceCoverageSection",
  "source-coverage": "researchSourceCoverageSection",
  "data-sources": "researchSourceCoverageSection",
  terrain: "researchMarketTerrainSection",
  "market-sandbox": "researchMarketTerrainSection",
  "research-terrain": "researchMarketTerrainSection",
  valuation: "researchValuationWorkbookSection",
  "valuation-workbooks": "researchValuationWorkbookSection",
  "research-valuation": "researchValuationWorkbookSection",
  themes: "themeStage2Section",
  "theme-stage2": "themeStage2Section",
  movers: "researchScreenerSection",
  research: "researchWorkspaceIntro",
  cockpit: "cockpitWorkspaceIntro",
  sec: "secCompareSection",
  seccompare: "secCompareSection",
  filings: "filingIntelSection",
  "filing-intel": "filingIntelSection",
  secdata: "secDataSection",
  "sec-data": "secDataSection",
  "event-risk": "eventProbabilitySection",
  eventrisk: "eventProbabilitySection",
  "event-probability": "eventProbabilitySection",
  liquid: "liquidPositioningSection",
  "liquid-positioning": "liquidPositioningSection",
  positioning: "liquidPositioningSection",
  pricing: "pricingModelSection",
  "pricing-model": "pricingModelSection",
  companyfacts: "pricingModelSection",
  sharadar: "sharadarBundleSection",
  "sharadar-bundle": "sharadarBundleSection",
  pit: "sharadarBundleSection",
  "sharadar-compare": "sharadarCompareSection",
  "bundle-compare": "sharadarCompareSection",
  calibration: "calibrationSection",
  shadow: "shadowScoreboardSection",
  shadowscoreboard: "shadowScoreboardSection",
  "shadow-workbench": "shadowScoreboardSection",
  workbench: "shadowScoreboardSection",
  decide: "systemDecisionPanel",
  promote: "systemDecisionPanel",
  decision: "systemDecisionPanel",
  bookwidth: "decisionBookWidth",
  "book-width": "decisionBookWidth",
  ready: "systemSummaryLanding",
  review: "reviewLoopSection",
  reviewloop: "reviewLoopSection",
  advanced: "statusDetailsPanel",
  status: "statusDetailsPanel",
  portfolio: "portfolioSection",
  "weekly-monitor": "weeklyHoldingsSection",
  "holdings-monitor": "weeklyHoldingsSection",
  risk: "portfolioPanelRisk",
  portfoliorisk: "portfolioPanelRisk",
  book: "portfolioPanelBook",
  "book-calendar": "book-calendar",
  "book-tax": "book-tax",
  "book-journal": "book-journal",
  ticker: "tickerHubSection",
  "ticker-hub": "tickerHubSection",
  hub: "tickerHubSection",
  synapses: "synapsesSection",
  "refresh-status": "platformRefreshSection",
  "platform-refresh": "platformRefreshSection",
});

/**
 * Explicit Research hosts whose cold deep links must land on ``?screen=research``.
 * ``app.js`` ``SCREEN_SECTIONS`` is operator-owned and currently omits Edge,
 * Drivers, Foundations, and Data Sources; this map is the router-owned
 * guarantee for those ids and the other frozen Research aliases.
 */
export const RESEARCH_CANONICAL_SECTION_IDS = Object.freeze([
  "researchTabNav",
  "researchBriefSection",
  "researchBriefsSection",
  "catalystJournalEntrySection",
  "researchMapSection",
  "researchSectorsSection",
  "researchEarningsSection",
  "catalystCalendarSection",
  "catalystImpactSection",
  "researchFinancingSection",
  "researchCompanySection",
  "stockPersonalitySection",
  "researchScreenerSection",
  "capitalFlowScannerSection",
  "fourPillarScreenerSection",
  "benchHealthSection",
  "researchNotesSection",
  "researchLibrarySection",
  "researchFollowingSection",
  "researchEdgeSection",
  "researchDriverStudiesSection",
  "researchFoundationsSection",
  "researchSourceCoverageSection",
  "researchGuideSection",
  "researchMarketTerrainSection",
  "researchValuationWorkbookSection",
  "researchSummaryLanding",
  "researchCheckPanel",
  "researchPortfolioPrimary",
  "researchPortfolioSecondary",
  "quickCheckSection",
  "eventProbabilitySection",
  "liquidPositioningSection",
  "pricingModelSection",
  "sharadarBundleSection",
  "sectorsSection",
  "themeStage2Section",
  "moversSection",
  "reportSectionCard",
  "filingIntelSection",
  "secDataSection",
  "secCompareSection",
  "sharadarCompareSection",
  "portfolioSection",
  "weeklyHoldingsSection",
  "portfolioPanelRisk",
  "portfolioPanelBook",
  "performanceSection",
  "cockpitMergedPanel",
  "cockpitSection",
  "recoverySection",
  "learningSection",
  "researchWorkspaceIntro",
  "cockpitWorkspaceIntro",
  "portfolioPanelPositions",
  "book-calendar",
  "book-tax",
  "book-journal",
]);

const RESEARCH_CANONICAL_SECTION_SET = new Set(RESEARCH_CANONICAL_SECTION_IDS);

let researchScreenSwitching = false;

/**
 * Resolve a hash or ``?section=`` value to a canonical Research element id.
 * Unknown ids and unrelated aliases return ``""``.
 */
export function resolveResearchCanonicalId(value, aliases = SECTION_ALIASES) {
  const raw = String(value || "")
    .replace(/^#/, "")
    .trim();
  if (!raw) return "";
  if (RESEARCH_CANONICAL_SECTION_SET.has(raw)) return raw;
  const aliased = aliases[raw.toLowerCase()];
  if (aliased && RESEARCH_CANONICAL_SECTION_SET.has(aliased)) return aliased;
  return "";
}

function researchScreenActive() {
  return Boolean(window.document?.body?.classList?.contains("ui-screen-research"));
}

function screenModeApplied() {
  const body = window.document?.body;
  if (!body?.classList) return false;
  return ["operations", "research", "intel", "diagnostics", "backtest"].some((mode) =>
    body.classList.contains(`ui-screen-${mode}`),
  );
}

function writeCanonicalResearchUrl(id) {
  const u = new URL(window.location.href);
  u.searchParams.delete("section");
  u.searchParams.set("screen", "research");
  const q = u.searchParams.toString();
  const next = `${u.pathname}${q ? `?${q}` : ""}#${id}`;
  const currentUrl = new URL(window.location.href);
  const current = `${currentUrl.pathname}${currentUrl.search}${currentUrl.hash}`;
  if (next !== current) {
    window.history.replaceState({}, "", next);
  }
  return next;
}

/**
 * If the URL names an explicitly known Research section or alias, rewrite it
 * to ``?screen=research#canonicalId`` via ``replaceState``. Other query
 * parameters stay. OAuth / magic-link hashes are left untouched.
 */
export function canonicalizeResearchDeepLink(aliases = SECTION_ALIASES) {
  if (typeof window === "undefined" || !window.location) return "";
  try {
    const u = new URL(window.location.href);
    if (isSupabaseAuthCallbackHash(u.hash)) return "";
    const sectionRaw = (u.searchParams.get("section") || "").trim();
    const hashRaw = String(u.hash || "")
      .replace(/^#/, "")
      .trim();
    const id = resolveResearchCanonicalId(sectionRaw || hashRaw, aliases);
    if (!id) return "";
    if (window.document?.getElementById && !window.document.getElementById(id)) return "";
    writeCanonicalResearchUrl(id);
    return id;
  } catch (_err) {
    return "";
  }
}

function dispatchSafeResearchScreenShortcut() {
  const doc = window.document;
  if (!doc || typeof doc.dispatchEvent !== "function") return false;
  let event;
  try {
    event = new KeyboardEvent("keydown", {
      key: "2",
      code: "Digit2",
      ctrlKey: true,
      bubbles: true,
    });
  } catch (_err) {
    event = {
      type: "keydown",
      key: "2",
      ctrlKey: true,
      metaKey: false,
      bubbles: true,
      preventDefault() {},
    };
  }
  doc.dispatchEvent(event);
  return researchScreenActive();
}

function clickResearchScreenButtonKeepingHash(id) {
  const btn = window.document?.querySelector?.('.screen-switch-btn[data-screen-mode="research"]');
  if (!btn || typeof btn.click !== "function") return false;
  btn.click();
  writeCanonicalResearchUrl(id);
  return researchScreenActive();
}

/**
 * After boot, a Research hash that ``app.js`` cannot infer still needs the
 * Research screen. Prefer the Ctrl+2 path (``applyScreenMode`` without
 * ``resetHash``). Fall back to the Research tab button and restore the
 * canonical hash if that click cleared it.
 */
function ensureResearchScreenForDeepLink(id) {
  if (!resolveResearchCanonicalId(id)) return;
  if (!screenModeApplied()) return;
  if (researchScreenActive()) return;
  if (researchScreenSwitching) return;
  researchScreenSwitching = true;
  try {
    writeCanonicalResearchUrl(id);
    if (dispatchSafeResearchScreenShortcut()) return;
    clickResearchScreenButtonKeepingHash(id);
  } finally {
    researchScreenSwitching = false;
  }
}

/**
 * Walk up from ``el`` and force-open any ancestor ``<details>``. Without
 * this, deep-linking into a collapsed section would scroll to a hidden
 * element and the user would just see whitespace.
 */
function openAncestorDetails(el) {
  let node = el?.parentElement || null;
  while (node) {
    if (node.tagName === "DETAILS") {
      node.open = true;
    }
    node = node.parentElement;
  }
}

/** Open the target when it is a disclosure, plus one direct child disclosure. */
function openRouteDetails(el) {
  if (!el) return;
  if (el.tagName === "DETAILS") el.open = true;
  const nested = typeof el.querySelector === "function" ? el.querySelector(":scope > details") : null;
  if (nested) nested.open = true;
  openAncestorDetails(el);
}

function scrollRouteTarget(el, behavior) {
  const rect = typeof el.getBoundingClientRect === "function" ? el.getBoundingClientRect() : null;
  if (!rect || typeof window.scrollTo !== "function") {
    if (typeof el.scrollIntoView === "function") {
      el.scrollIntoView({ behavior, block: "start" });
    }
    return;
  }
  const top = rect.top + (window.scrollY || window.pageYOffset || 0) - 76;
  window.scrollTo({ top: Math.max(0, top), behavior });
}

function routeTargetMisaligned(el) {
  const rect = typeof el.getBoundingClientRect === "function" ? el.getBoundingClientRect() : null;
  if (!rect) return false;
  return rect.top < 48 || rect.top > 160;
}

/**
 * Resolve the current ``location.hash`` to an element and scroll to it.
 * No-op when:
 *   • there is no hash,
 *   • the target element does not exist (stale hash from a removed section),
 *   • the document doesn't have ``getElementById`` (jsdom-less test env).
 *
 * Smooth-scrolls in a ``requestAnimationFrame`` to ensure layout settles
 * after we open ancestor details, and to avoid jank on first paint.
 */
export function handleRouteHash() {
  if (typeof window === "undefined" || !window.document) return;
  const hash = window.location?.hash || "";
  // Magic-link / OAuth callback hashes are not section ids — leave them for Supabase.
  if (isSupabaseAuthCallbackHash(hash)) return;
  canonicalizeResearchDeepLink();
  const id = (window.location?.hash || "").slice(1);
  if (!id) return;
  const el = window.document.getElementById?.(id);
  if (!el) return;
  activateResearchTabForSection(id);
  ensureResearchScreenForDeepLink(id);
  // Panels with in-card sub-tabs (e.g. Portfolio → Risk) listen for this to
  // activate the right sub-tab. `replaceState` never fires `hashchange`, so
  // an explicit event is the only reliable signal on first load.
  window.dispatchEvent(new CustomEvent("route_hash_applied", { detail: { id } }));
  // The deep-link target itself may be a collapsed <details> (e.g. the
  // demoted sectors/movers disclosures) — open it before scrolling.
  openRouteDetails(el);
  const reduced =
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const raf = window.requestAnimationFrame || ((cb) => setTimeout(cb, 0));
  raf(() => {
    scrollRouteTarget(el, reduced ? "auto" : "smooth");
  });
  // Layout above the target can grow after the first frame (feed, studio, lessons).
  const later = window.setTimeout || setTimeout;
  later(() => {
    if (el.isConnected === false) return;
    if (!routeTargetMisaligned(el)) return;
    scrollRouteTarget(el, "auto");
  }, 480);
}

/**
 * Resolve a raw ``?section=value`` to a DOM ``id``, applying ``aliases``.
 * Exported separately from ``applyQuerySectionDeepLink`` so unit tests can
 * exercise the alias / passthrough rules without a window.
 */
export function resolveSectionAlias(value, aliases = SECTION_ALIASES) {
  const key = String(value || "").trim().toLowerCase();
  if (!key) return "";
  return aliases[key] || String(value).trim();
}

/**
 * If the current URL has ``?section=foo``, translate it to the canonical
 * ``#fooSection`` hash and rewrite the URL via ``history.replaceState`` so
 * the original query param doesn't linger in the address bar (and back-stack
 * stays clean — we replace, not push).
 *
 * Returns the resolved id (or ``""`` if nothing was rewritten) so callers /
 * tests can chain assertions.
 */
export function applyQuerySectionDeepLink(aliases = SECTION_ALIASES) {
  if (typeof window === "undefined" || !window.location) return "";
  try {
    const u = new URL(window.location.href);
    const raw = (u.searchParams.get("section") || "").trim();
    if (!raw) return "";
    const id = resolveSectionAlias(raw, aliases);
    if (!id) return "";
    if (!window.document?.getElementById?.(id)) return "";
    u.searchParams.delete("section");
    if (resolveResearchCanonicalId(id, aliases)) {
      u.searchParams.set("screen", "research");
    }
    const q = u.searchParams.toString();
    if (isSupabaseAuthCallbackHash(u.hash)) {
      // Preserve magic-link tokens; only strip the ?section= query param.
      window.history.replaceState({}, "", `${u.pathname}${q ? `?${q}` : ""}${u.hash}`);
      return "";
    }
    activateResearchTabForSection(id);
    window.history.replaceState({}, "", `${u.pathname}${q ? `?${q}` : ""}#${id}`);
    return id;
  } catch (_err) {
    // URL parsing or replaceState failed — be silent so a stale URL never
    // breaks page load. Leaving the param in place is acceptable degraded
    // behaviour.
    return "";
  }
}

/**
 * Drop the named query params from the current URL via
 * ``history.replaceState``. Used by the OAuth-callback cleanup path so we
 * remove ``?schwab_oauth=ok&message=…`` once we've shown the toast.
 *
 * Returns ``true`` when at least one param was removed.
 */
export function clearOAuthQueryParams(keys) {
  if (typeof window === "undefined" || !window.location) return false;
  const list = Array.isArray(keys) ? keys : [keys];
  try {
    const u = new URL(window.location.href);
    let removed = false;
    for (const k of list) {
      if (u.searchParams.has(k)) {
        u.searchParams.delete(k);
        removed = true;
      }
    }
    if (!removed) return false;
    const search = u.searchParams.toString();
    window.history.replaceState(
      {},
      "",
      `${u.pathname}${search ? `?${search}` : ""}${u.hash || ""}`,
    );
    return true;
  } catch (_err) {
    return false;
  }
}

/**
 * Wire the ``hashchange`` listener and run the initial deep-link pass.
 *
 * Called once from ``app.js`` during boot. The returned ``uninstall``
 * function detaches the listener — used by tests and any future hot-reload
 * setup; production code never calls it.
 */
export function installRouter({ aliases = SECTION_ALIASES } = {}) {
  if (typeof window === "undefined") {
    return () => {};
  }
  const onHashChange = () => handleRouteHash();
  window.addEventListener("hashchange", onHashChange);
  canonicalizeResearchDeepLink(aliases);
  applyQuerySectionDeepLink(aliases);
  handleRouteHash();
  return () => window.removeEventListener("hashchange", onHashChange);
}
