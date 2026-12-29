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
 *   4. `installRouter`                — wire the ``hashchange`` listener and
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
  operations: "operationsWorkspaceIntro",
  sectors: "sectorsSection",
  brief: "researchBriefSection",
  "research-brief": "researchBriefSection",
  "research-map": "researchMapSection",
  map: "researchMapSection",
  "research-sectors": "researchSectorsSection",
  earnings: "researchEarningsSection",
  financing: "researchFinancingSection",
  company: "researchCompanySection",
  screener: "researchScreenerSection",
  "research-notes": "researchNotesSection",
  "research-library": "researchLibrarySection",
  following: "researchFollowingSection",
  "research-guide": "researchGuideSection",
  edge: "researchEdgeSection",
  "research-edge": "researchEdgeSection",
  themes: "themeStage2Section",
  "theme-stage2": "themeStage2Section",
  movers: "moversSection",
  research: "researchWorkspaceIntro",
  cockpit: "cockpitWorkspaceIntro",
  sec: "secCompareSection",
  seccompare: "secCompareSection",
  filings: "filingIntelSection",
  "filing-intel": "filingIntelSection",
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
});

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
  const id = hash.slice(1);
  if (!id) return;
  const el = window.document.getElementById?.(id);
  if (!el) return;
  activateResearchTabForSection(id);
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
  applyQuerySectionDeepLink(aliases);
  handleRouteHash();
  return () => window.removeEventListener("hashchange", onHashChange);
}
