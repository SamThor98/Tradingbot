/**
 * Plain-language platform help: glossary, contextual popovers, thesis
 * onboarding drawer, and screen-purpose banners.
 *
 * Standalone ES module with no imports. Safe to load before other dashboard
 * modules. Never claims a proven edge. Research and display only.
 */

export const ONBOARDING_STORAGE_KEY = "tradingbot.platformHelp.onboardingDismissed";
export const FEATURE_GUIDE_SEEN_KEY = "tradingbot.ui.feature_guide_seen";
export const HELP_POPOVER_CLASS = "platform-help-popover";
export const HELP_DRAWER_ID = "platformHelpOnboardingDrawer";
export const HELP_BACKDROP_ID = "platformHelpOnboardingBackdrop";

export const REQUIRED_GLOSSARY_KEYS = Object.freeze([
  "four_pillars",
  "catalyst_tiers",
  "capital_flow_accumulation",
  "stock_personality",
  "business_about_to_inflect",
  "dilution_warning",
  "point_in_time",
  "holdout_seal_2020",
  "multiple_testing_bonferroni",
  "top5_removed_robustness",
  "form4_cluster_buy",
  "institutional_13f_flow",
  "finra_days_to_cover",
  "iwm_200_day_gate",
  "ready_bench_zones",
]);

/**
 * @typedef {{ key: string, term: string, summary: string, whyItMatters: string, aliases?: readonly string[] }} GlossaryEntry
 */

/** @type {Readonly<Record<string, GlossaryEntry>>} */
export const PLATFORM_GLOSSARY = Object.freeze({
  four_pillars: Object.freeze({
    key: "four_pillars",
    term: "Four Pillars",
    summary:
      "A thesis checklist: capital flowing in, price action confirming, a meaningful catalyst, and a business that is about to inflect.",
    whyItMatters:
      "Use the four pillars to see whether independent facts agree. One strong chart or one headline is not a thesis by itself.",
    aliases: Object.freeze(["Four Pillars", "four pillars", "pillars"]),
  }),
  catalyst_tiers: Object.freeze({
    key: "catalyst_tiers",
    term: "Catalyst Tiers (1 Binary / 2 Major / 3 Minor / 4 Noise)",
    summary:
      "Tier 1 is binary (FDA/PDUFA, buyout, revenue-moving contract). Tier 2 is major (earnings, guidance, big customer, Phase 2). Tier 3 is minor (investor day). Tier 4 is noise (price-target change).",
    whyItMatters:
      "Pillar 3 only counts Tier 1 or Tier 2 events. A Tier 4 headline can move a quote without changing the business, so it should not carry a thesis.",
    aliases: Object.freeze(["Catalyst Tiers", "catalyst tiers", "Tier 1", "Tier 2"]),
  }),
  capital_flow_accumulation: Object.freeze({
    key: "capital_flow_accumulation",
    term: "Capital Flow & Accumulation",
    summary:
      "Evidence that buyers are absorbing supply: heavy up-day volume, key levels eaten with ease, and more accumulation days than distribution days.",
    whyItMatters:
      "Pillar 1 asks whether capital is actually arriving. A rising price on thin volume is weaker thesis evidence than a name that soaks up supply.",
    aliases: Object.freeze(["Capital Flow", "Accumulation", "capital flow"]),
  }),
  stock_personality: Object.freeze({
    key: "stock_personality",
    term: "Stock Personality",
    summary:
      "How this name usually behaves around levels, pullbacks, gaps, and closes, measured from its own recent bars rather than a generic story.",
    whyItMatters:
      "Personality tells you whether a setup matches how the stock actually trades. A thesis that ignores the name's usual pullback depth is easier to shake out.",
    aliases: Object.freeze(["Stock Personality", "personality"]),
  }),
  business_about_to_inflect: Object.freeze({
    key: "business_about_to_inflect",
    term: "Business About to Inflect",
    summary:
      "Pillar 4: revenue accelerating, margins turning up, or losses narrowing, using figures that were knowable on the as-of date.",
    whyItMatters:
      "An inflection is the business catching up to the story. Without it, a catalyst or a chart can still be a trade idea, but it is a thinner investment thesis.",
    aliases: Object.freeze(["Business About to Inflect", "inflection", "Pillar 4"]),
  }),
  dilution_warning: Object.freeze({
    key: "dilution_warning",
    term: "Dilution Warning",
    summary:
      "Share count is rising through offerings, ATM sales, convertibles, or stock compensation, so each share owns less of the business.",
    whyItMatters:
      "Price can rise while ownership is being diluted. A breakout plus heavy dilution is a conflict to resolve before you trust the thesis.",
    aliases: Object.freeze(["Dilution Warning", "dilution"]),
  }),
  point_in_time: Object.freeze({
    key: "point_in_time",
    term: "Point-in-Time (PIT)",
    summary:
      "A fact is used only after it was knowable: filing or publication time, never a later restatement or a period-end date treated as if it were already public.",
    whyItMatters:
      "Lookahead makes a backtest look smarter than a live thesis. If a number was not public yet, it cannot support the decision you are studying.",
    aliases: Object.freeze(["Point-in-Time", "PIT", "point-in-time"]),
  }),
  holdout_seal_2020: Object.freeze({
    key: "holdout_seal_2020",
    term: "2020+ Holdout Seal",
    summary:
      "Development work uses earlier years. Returns from 2020 onward stay sealed until a locked check, so later history is not used to retune the idea.",
    whyItMatters:
      "If you keep peeking at 2020+ results, the holdout is spent and a later 'pass' is no longer independent evidence for the thesis.",
    aliases: Object.freeze(["2020+ Holdout Seal", "holdout seal", "holdout"]),
  }),
  multiple_testing_bonferroni: Object.freeze({
    key: "multiple_testing_bonferroni",
    term: "Multiple-Testing / Bonferroni Warning",
    summary:
      "Trying many signals raises the chance that one looks good by luck. A Bonferroni haircut divides the usual 0.05 threshold by the number of tests tried.",
    whyItMatters:
      "A pretty chart after the twentieth variation is weaker evidence than the first pre-registered test. Count the tries before you trust a candidate.",
    aliases: Object.freeze(["Multiple-Testing", "Bonferroni", "multiple testing"]),
  }),
  top5_removed_robustness: Object.freeze({
    key: "top5_removed_robustness",
    term: "Top-5-Removed Robustness",
    summary:
      "Recompute the result after dropping the five best winners. If the edge disappears, a few lottery tickets were carrying the average.",
    whyItMatters:
      "A thesis that only works because of five outliers is fragile. Robustness asks whether the typical event still helps after those names are gone.",
    aliases: Object.freeze(["Top-5-Removed Robustness", "top-5-removed", "top 5 removed"]),
  }),
  form4_cluster_buy: Object.freeze({
    key: "form4_cluster_buy",
    term: "Form 4 Cluster Buy",
    summary:
      "Several insiders report open-market purchases on SEC Form 4 inside a short window, counted only after those filings were public.",
    whyItMatters:
      "A cluster can support Pillar 1, but insider buying is usually low weight and often noise. Treat it as a clue to inspect, not a standalone buy signal.",
    aliases: Object.freeze(["Form 4 Cluster Buy", "Form 4", "cluster buy"]),
  }),
  institutional_13f_flow: Object.freeze({
    key: "institutional_13f_flow",
    term: "13F Institutional Flow",
    summary:
      "Quarterly 13F filings show which institutions reported holding the stock. They arrive late and describe the prior quarter, not today's tape.",
    whyItMatters:
      "13F flow can show whether large holders were adding or leaving, but the lag means it confirms a slower ownership story rather than a same-day entry.",
    aliases: Object.freeze(["13F Institutional Flow", "13F", "institutional flow"]),
  }),
  finra_days_to_cover: Object.freeze({
    key: "finra_days_to_cover",
    term: "FINRA Days-to-Cover",
    summary:
      "Short interest divided by average daily volume: how many typical sessions it would take short sellers to buy back the reported short shares.",
    whyItMatters:
      "High days-to-cover can mean a crowded short. A drop in short interest with accumulation is a different story from a squeeze headline with no volume.",
    aliases: Object.freeze(["FINRA Days-to-Cover", "days-to-cover", "days to cover"]),
  }),
  iwm_200_day_gate: Object.freeze({
    key: "iwm_200_day_gate",
    term: "IWM 200-Day Gate",
    summary:
      "A small-cap regime check: IWM versus its 200-day average. Below that line, the small-cap tape is treated as risk-off for new thesis work.",
    whyItMatters:
      "Start here. A strong single-name story in a risk-off small-cap tape deserves a smaller, more skeptical thesis until the gate reopens.",
    aliases: Object.freeze(["IWM 200-Day Gate", "IWM gate", "IWM 200"]),
  }),
  ready_bench_zones: Object.freeze({
    key: "ready_bench_zones",
    term: "Ready-Bench Zones & Wider Tier-1 Stop",
    summary:
      "Ready Bench is the short watch list. Zones are the price areas where the thesis is still intact. A Tier 1 binary event can gap, so the research stop is wider than a noise-day stop.",
    whyItMatters:
      "Zones keep you from rewriting the thesis on every tick. A wider Tier 1 stop is a risk note for gap-prone catalysts, not an instruction to place an order.",
    aliases: Object.freeze(["Ready-Bench", "Ready Bench", "Tier-1 Stop"]),
  }),
});

export const ONBOARDING_STEPS = Object.freeze([
  Object.freeze({
    id: "macro_iwm",
    title: "Check macro and the IWM gate",
    body: "Open Market Terrain and the IWM 200-day gate. If small caps are below the 200-day average, treat new ideas as research-only until the tape improves.",
  }),
  Object.freeze({
    id: "candidates",
    title: "Spot candidates via Idea, Bench, and Synapses",
    body: "Use the scanner, Ready Bench, and cross-stream synapse findings as a starting list. A candidate is a question, not a proven edge.",
  }),
  Object.freeze({
    id: "ticker_hub",
    title: "Deep-dive in Ticker Hub",
    body: "Open one ticker and read every stream together: price, capital flow, personality, filings, catalysts, dilution, insiders, and 13F. Look for agreement and for conflicts.",
  }),
  Object.freeze({
    id: "signal_lab",
    title: "Stress-test the signal in Signal Lab",
    body: "Run the idea with point-in-time dates, the 2020+ holdout seal, the multiple-testing counter, and the top-5-removed check. A candidate still needs a forward test.",
  }),
  Object.freeze({
    id: "journal",
    title: "Log conviction and the four-pillar score",
    body: "Write Took or Passed, the four-pillar score, and why. The journal is how you learn whether the thesis process is honest over time.",
  }),
]);

export const SCREEN_PURPOSES = Object.freeze({
  operations: Object.freeze({
    key: "operations",
    title: "Today",
    purpose: "See what changed, what is waiting on you, and whether the tape and data are healthy enough to research.",
    thesisUse: "Start the session here, then move a name into Research or Ticker Hub only after the blockers and clocks are visible.",
  }),
  today: Object.freeze({
    key: "today",
    title: "Today",
    purpose: "See what changed, what is waiting on you, and whether the tape and data are healthy enough to research.",
    thesisUse: "Start the session here, then move a name into Research or Ticker Hub only after the blockers and clocks are visible.",
  }),
  research: Object.freeze({
    key: "research",
    title: "Research",
    purpose: "Inspect portfolio, company files, filings, map, edge evidence, and valuation without placing an order.",
    thesisUse: "Use Research to gather the facts behind a name. Missing data stays blank; do not fill gaps with a story.",
  }),
  intel: Object.freeze({
    key: "intel",
    title: "Intel",
    purpose: "Read conviction, volatility, and options context for names already on the desk.",
    thesisUse: "Use Intel as a risk and positioning check after the equity thesis, not as a substitute for the four pillars.",
  }),
  diagnostics: Object.freeze({
    key: "diagnostics",
    title: "System",
    purpose: "Check health, calibration, job heartbeat, and settings, including Schwab connect.",
    thesisUse: "If System shows stale or degraded data, pause thesis work. A broken clock is not a market signal.",
  }),
  system: Object.freeze({
    key: "system",
    title: "System",
    purpose: "Check health, calibration, job heartbeat, and settings, including Schwab connect.",
    thesisUse: "If System shows stale or degraded data, pause thesis work. A broken clock is not a market signal.",
  }),
  backtest: Object.freeze({
    key: "backtest",
    title: "Backtest",
    purpose: "Review historical studies, the research OS, and the catalyst journal. This screen never places an order.",
    thesisUse: "Use Backtest to see whether a rule survived honest history. A pretty equity curve is not live proof.",
  }),
  ticker: Object.freeze({
    key: "ticker",
    title: "Ticker Hub",
    purpose: "Join every cached stream for one ticker on a single page, each with an as-of stamp.",
    thesisUse: "This is the deep-dive step: look for streams that agree and for warnings such as dilution against a breakout.",
  }),
  "ticker-hub": Object.freeze({
    key: "ticker-hub",
    title: "Ticker Hub",
    purpose: "Join every cached stream for one ticker on a single page, each with an as-of stamp.",
    thesisUse: "This is the deep-dive step: look for streams that agree and for warnings such as dilution against a breakout.",
  }),
  ideas: Object.freeze({
    key: "ideas",
    title: "Ideas",
    purpose: "Collect scanner, Ready Bench, pillar, catalyst, and synapse candidates in one place.",
    thesisUse: "Treat every row as a research lead. Rank is not a recommendation and not proven alpha.",
  }),
  "signal-lab": Object.freeze({
    key: "signal-lab",
    title: "Signal Lab",
    purpose: "Measure forward returns for a signal or a combination of signals against SPY, IWM, and RSP.",
    thesisUse: "Read sample size, holdout seal, multiple-testing, and top-5-removed before you keep the idea.",
  }),
  lab: Object.freeze({
    key: "lab",
    title: "Signal Lab",
    purpose: "Measure forward returns for a signal or a combination of signals against SPY, IWM, and RSP.",
    thesisUse: "Read sample size, holdout seal, multiple-testing, and top-5-removed before you keep the idea.",
  }),
  journal: Object.freeze({
    key: "journal",
    title: "Catalyst Journal",
    purpose: "Record Took or Passed, the reason, and later the four-pillar score for each catalyst call.",
    thesisUse: "The journal is the scoreboard for your process. Log the call before the outcome is known.",
  }),
  home: Object.freeze({
    key: "home",
    title: "Home",
    purpose: "Land on the research desk, see the decision inbox, and choose the next thesis step.",
    thesisUse: "Home is orientation. It does not replace Ticker Hub, Signal Lab, or the journal.",
  }),
});

const HELP_KEY_LOOKUP = buildHelpKeyLookup();

let popoverSeq = 0;
let activePopover = null;
let boundDocument = null;
let lastTrigger = null;
let drawerReturnFocus = null;

function buildHelpKeyLookup() {
  /** @type {Record<string, string>} */
  const map = {};
  for (const entry of Object.values(PLATFORM_GLOSSARY)) {
    map[normalizeHelpKey(entry.key)] = entry.key;
    map[normalizeHelpKey(entry.term)] = entry.key;
    for (const alias of entry.aliases || []) {
      map[normalizeHelpKey(alias)] = entry.key;
    }
  }
  return Object.freeze(map);
}

export function normalizeHelpKey(value) {
  return String(value || "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
}

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function lookupGlossary(helpKey) {
  const resolved = HELP_KEY_LOOKUP[normalizeHelpKey(helpKey)];
  return resolved ? PLATFORM_GLOSSARY[resolved] : null;
}

export function glossaryIsComplete() {
  return REQUIRED_GLOSSARY_KEYS.every((key) => {
    const entry = PLATFORM_GLOSSARY[key];
    return Boolean(entry && entry.summary && entry.whyItMatters && entry.term);
  });
}

function storageOrNull(storage) {
  if (storage) return storage;
  try {
    return globalThis.localStorage || null;
  } catch {
    return null;
  }
}

export function shouldShowOnboarding(storage) {
  const store = storageOrNull(storage);
  if (!store || typeof store.getItem !== "function") return true;
  try {
    if (store.getItem(ONBOARDING_STORAGE_KEY) === "1") return false;
    // Existing dashboard tests and returning operators already dismissed the
    // older first-run guide. Do not cover the desk with a second modal.
    if (store.getItem(FEATURE_GUIDE_SEEN_KEY) === "1") return false;
    return true;
  } catch {
    return true;
  }
}

export function dismissOnboarding(storage) {
  const store = storageOrNull(storage);
  if (!store || typeof store.setItem !== "function") return;
  try {
    store.setItem(ONBOARDING_STORAGE_KEY, "1");
    store.setItem(FEATURE_GUIDE_SEEN_KEY, "1");
  } catch {
    // Private-mode storage failures should not block dismiss for this page view.
  }
}

export function resetOnboarding(storage) {
  const store = storageOrNull(storage);
  if (!store || typeof store.removeItem !== "function") return;
  try {
    store.removeItem(ONBOARDING_STORAGE_KEY);
    store.removeItem(FEATURE_GUIDE_SEEN_KEY);
  } catch {
    // Ignore storage failures.
  }
}

export function renderPurposeBanner(screenKey) {
  const entry = SCREEN_PURPOSES[String(screenKey || "").trim().toLowerCase()];
  if (!entry) return "";
  return (
    `<aside class="platform-help-banner" data-purpose-screen="${escapeHtml(entry.key)}" role="note">` +
    `<p class="platform-help-banner-kicker">${escapeHtml(entry.title)}</p>` +
    `<p class="platform-help-banner-purpose"><strong>What this tells you.</strong> ${escapeHtml(entry.purpose)}</p>` +
    `<p class="platform-help-banner-use"><strong>How to use it for a thesis.</strong> ${escapeHtml(entry.thesisUse)}</p>` +
    `</aside>`
  );
}

export function renderGlossaryEntryHtml(entry) {
  if (!entry) {
    return (
      `<p class="platform-help-popover-term">Help unavailable</p>` +
      `<p class="platform-help-popover-summary">No plain-language note is stored for this control.</p>`
    );
  }
  return (
    `<p class="platform-help-popover-term">${escapeHtml(entry.term)}</p>` +
    `<p class="platform-help-popover-summary">${escapeHtml(entry.summary)}</p>` +
    `<p class="platform-help-popover-why"><strong>Why it matters for your thesis.</strong> ${escapeHtml(entry.whyItMatters)}</p>`
  );
}

export function renderOnboardingGuideHtml() {
  const steps = ONBOARDING_STEPS.map((step, index) => {
    return (
      `<li class="platform-help-step">` +
      `<p class="platform-help-step-index">Step ${index + 1}</p>` +
      `<h3 class="platform-help-step-title">${escapeHtml(step.title)}</h3>` +
      `<p class="platform-help-step-body">${escapeHtml(step.body)}</p>` +
      `</li>`
    );
  }).join("");
  return (
    `<div class="platform-help-drawer-header">` +
    `<h2 id="platformHelpOnboardingTitle">How to uncover alpha here (3-minute thesis workflow)</h2>` +
    `<button type="button" class="platform-help-drawer-close" data-platform-help-dismiss="1">Close</button>` +
    `</div>` +
    `<p class="platform-help-drawer-lead">This platform is a research desk. Nothing here is proven live alpha, and nothing here places an order.</p>` +
    `<ol class="platform-help-steps">${steps}</ol>` +
    `<div class="platform-help-drawer-actions">` +
    `<button type="button" class="platform-help-drawer-dismiss" data-platform-help-dismiss="1">Dismiss and remember</button>` +
    `</div>`
  );
}

function doc() {
  return globalThis.document || null;
}

function win() {
  return globalThis.window || globalThis;
}

function setAttr(el, name, value) {
  if (!el) return;
  if (typeof el.setAttribute === "function") el.setAttribute(name, value);
  else el[name] = value;
}

function getAttr(el, name) {
  if (!el) return "";
  if (typeof el.getAttribute === "function") return el.getAttribute(name) || "";
  return el[name] || "";
}

function addClass(el, name) {
  if (!el) return;
  if (el.classList && typeof el.classList.add === "function") el.classList.add(name);
  else el.className = `${el.className || ""} ${name}`.trim();
}

function queryAll(root, selector) {
  if (!root || typeof root.querySelectorAll !== "function") return [];
  return Array.from(root.querySelectorAll(selector));
}

function closeActivePopover({ restoreFocus = false } = {}) {
  if (!activePopover) return;
  const { popover, trigger } = activePopover;
  if (popover && popover.parentNode && typeof popover.parentNode.removeChild === "function") {
    popover.parentNode.removeChild(popover);
  } else if (popover && typeof popover.remove === "function") {
    popover.remove();
  }
  if (trigger) {
    setAttr(trigger, "aria-expanded", "false");
    if (typeof trigger.removeAttribute === "function") trigger.removeAttribute("aria-describedby");
  }
  activePopover = null;
  if (restoreFocus && trigger && typeof trigger.focus === "function") trigger.focus();
}

function ensureDocumentListeners() {
  const documentRef = doc();
  if (!documentRef) return;
  if (boundDocument === documentRef) return;
  if (boundDocument && typeof boundDocument.removeEventListener === "function") {
    boundDocument.removeEventListener("keydown", onDocumentKeydown);
    boundDocument.removeEventListener("click", onDocumentClick, true);
  }
  boundDocument = documentRef;
  documentRef.addEventListener("keydown", onDocumentKeydown);
  documentRef.addEventListener("click", onDocumentClick, true);
}

function onDocumentKeydown(event) {
  if (!event) return;
  if (event.key === "Escape") {
    if (activePopover) {
      event.preventDefault?.();
      closeActivePopover({ restoreFocus: true });
      return;
    }
    const drawer = doc()?.getElementById?.(HELP_DRAWER_ID);
    if (drawer && !drawer.hidden) {
      event.preventDefault?.();
      closeOnboardingGuide({ persist: false });
    }
  }
}

function onDocumentClick(event) {
  if (!activePopover || !event) return;
  const target = event.target;
  const { popover, trigger } = activePopover;
  if (trigger && (target === trigger || trigger.contains?.(target))) return;
  if (popover && (target === popover || popover.contains?.(target))) return;
  closeActivePopover({ restoreFocus: false });
}

function openPopover(trigger) {
  const documentRef = doc();
  if (!documentRef || !trigger) return;
  const helpKey = getAttr(trigger, "data-help-key");
  const entry = lookupGlossary(helpKey);
  if (activePopover && activePopover.trigger === trigger) {
    closeActivePopover({ restoreFocus: true });
    return;
  }
  closeActivePopover();
  popoverSeq += 1;
  const popover = documentRef.createElement("div");
  const popoverId = `platformHelpPopover${popoverSeq}`;
  popover.id = popoverId;
  addClass(popover, HELP_POPOVER_CLASS);
  setAttr(popover, "role", "tooltip");
  popover.innerHTML = renderGlossaryEntryHtml(entry);
  const host = trigger.parentNode || documentRef.body;
  if (host && typeof host.appendChild === "function") host.appendChild(popover);
  else if (documentRef.body) documentRef.body.appendChild(popover);
  setAttr(trigger, "aria-expanded", "true");
  setAttr(trigger, "aria-describedby", popoverId);
  if (!getAttr(trigger, "aria-controls")) setAttr(trigger, "aria-controls", popoverId);
  activePopover = { popover, trigger };
  lastTrigger = trigger;
}

function onTriggerClick(event) {
  const trigger = event?.currentTarget || event?.target;
  if (!trigger) return;
  event.preventDefault?.();
  openPopover(trigger);
}

function onTriggerKeydown(event) {
  if (!event) return;
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault?.();
    openPopover(event.currentTarget || event.target);
  }
}

/**
 * Enhance `[data-help-key]` buttons under rootEl.
 * Enter/Space toggle, Escape and click-outside close. Tab is never trapped.
 *
 * @param {ParentNode | Document | null | undefined} rootEl
 * @returns {() => void} uninstall
 */
export function installHelpPopovers(rootEl) {
  const documentRef = doc();
  const root = rootEl || documentRef;
  if (!root) return () => {};
  ensureDocumentListeners();
  const triggers = queryAll(root, "[data-help-key]");
  for (const trigger of triggers) {
    if (getAttr(trigger, "data-help-bound") === "1") continue;
    setAttr(trigger, "data-help-bound", "1");
    if (!getAttr(trigger, "aria-expanded")) setAttr(trigger, "aria-expanded", "false");
    if (trigger.tagName !== "BUTTON" && !getAttr(trigger, "role")) setAttr(trigger, "role", "button");
    if (trigger.tagName !== "BUTTON" && trigger.tabIndex < 0) trigger.tabIndex = 0;
    trigger.addEventListener("click", onTriggerClick);
    trigger.addEventListener("keydown", onTriggerKeydown);
  }
  return function uninstallHelpPopovers() {
    closeActivePopover();
    for (const trigger of triggers) {
      trigger.removeEventListener?.("click", onTriggerClick);
      trigger.removeEventListener?.("keydown", onTriggerKeydown);
      if (typeof trigger.removeAttribute === "function") trigger.removeAttribute("data-help-bound");
    }
  };
}

function ensureDrawer() {
  const documentRef = doc();
  if (!documentRef) return null;
  let backdrop = documentRef.getElementById(HELP_BACKDROP_ID);
  let drawer = documentRef.getElementById(HELP_DRAWER_ID);
  if (!backdrop) {
    backdrop = documentRef.createElement("div");
    backdrop.id = HELP_BACKDROP_ID;
    addClass(backdrop, "platform-help-backdrop");
    backdrop.hidden = true;
    documentRef.body.appendChild(backdrop);
  }
  if (!drawer) {
    drawer = documentRef.createElement("div");
    drawer.id = HELP_DRAWER_ID;
    addClass(drawer, "platform-help-drawer");
    setAttr(drawer, "role", "dialog");
    setAttr(drawer, "aria-modal", "true");
    setAttr(drawer, "aria-labelledby", "platformHelpOnboardingTitle");
    drawer.hidden = true;
    documentRef.body.appendChild(drawer);
  }
  drawer.innerHTML = renderOnboardingGuideHtml();
  const dismissButtons = queryAll(drawer, "[data-platform-help-dismiss]");
  for (const button of dismissButtons) {
    button.addEventListener("click", () => closeOnboardingGuide({ persist: true }));
  }
  backdrop.addEventListener("click", () => closeOnboardingGuide({ persist: true }));
  return { drawer, backdrop };
}

export function openOnboardingGuide() {
  const documentRef = doc();
  if (!documentRef) return null;
  ensureDocumentListeners();
  const parts = ensureDrawer();
  if (!parts) return null;
  drawerReturnFocus = documentRef.activeElement || lastTrigger;
  parts.backdrop.hidden = false;
  parts.drawer.hidden = false;
  addClass(documentRef.body, "platform-help-drawer-open");
  const closeBtn = parts.drawer.querySelector?.("[data-platform-help-dismiss]");
  if (closeBtn && typeof closeBtn.focus === "function") closeBtn.focus();
  return parts.drawer;
}

export function closeOnboardingGuide({ persist = true } = {}) {
  const documentRef = doc();
  if (!documentRef) return;
  const drawer = documentRef.getElementById(HELP_DRAWER_ID);
  const backdrop = documentRef.getElementById(HELP_BACKDROP_ID);
  if (drawer) drawer.hidden = true;
  if (backdrop) backdrop.hidden = true;
  documentRef.body?.classList?.remove?.("platform-help-drawer-open");
  if (persist) dismissOnboarding();
  if (drawerReturnFocus && typeof drawerReturnFocus.focus === "function") {
    drawerReturnFocus.focus();
  }
  drawerReturnFocus = null;
}

export function installPurposeBanners(rootEl) {
  const root = rootEl || doc();
  if (!root) return;
  const hosts = queryAll(root, "[data-purpose-screen]");
  for (const host of hosts) {
    const key = getAttr(host, "data-purpose-screen");
    const html = renderPurposeBanner(key);
    if (html) host.innerHTML = html;
  }
}

/**
 * One-call installer for dashboard integration.
 *
 * @param {ParentNode | Document | null | undefined} rootEl
 * @param {{ showOnboarding?: boolean }} [options]
 */
export function ensureScrollableRegionsFocusable(rootEl) {
  const root = rootEl || doc();
  if (!root || typeof root.querySelectorAll !== "function") return;
  if (typeof globalThis.getComputedStyle !== "function") return;
  const scope = root.querySelector?.("main") || root;
  const nodes = scope.querySelectorAll?.("table, [class*='table'], [class*='scroll'], [class*='wrap']") || [];
  for (const el of nodes) {
    if (!el || typeof el.getAttribute !== "function") continue;
    let style;
    try {
      style = globalThis.getComputedStyle(el);
    } catch {
      continue;
    }
    if (!style) continue;
    const overflowX = style.overflowX;
    const overflowY = style.overflowY;
    const canScroll =
      overflowX === "auto" || overflowX === "scroll" || overflowY === "auto" || overflowY === "scroll";
    if (!canScroll) continue;
    const overflows = el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1;
    if (!overflows) continue;
    const tabIndex = Number(el.tabIndex);
    if (Number.isFinite(tabIndex) && tabIndex >= 0) continue;
    el.setAttribute("tabindex", "0");
  }
}

export function installPlatformHelp(rootEl, options = {}) {
  const uninstall = installHelpPopovers(rootEl);
  installPurposeBanners(rootEl);
  ensureScrollableRegionsFocusable(rootEl);
  const documentRef = doc();
  documentRef?.getElementById?.("platformHelpBtn")?.addEventListener?.("click", () => {
    openOnboardingGuide();
  });
  if (documentRef && typeof MutationObserver === "function") {
    let timer = 0;
    const observer = new MutationObserver(() => {
      if (timer) globalThis.clearTimeout?.(timer);
      timer = globalThis.setTimeout?.(() => ensureScrollableRegionsFocusable(documentRef), 120) || 0;
    });
    observer.observe(documentRef.body || documentRef, { childList: true, subtree: true });
  }
  if (options.showOnboarding !== false && shouldShowOnboarding()) {
    openOnboardingGuide();
  }
  return uninstall;
}

export function getActiveHelpTrigger() {
  return activePopover ? activePopover.trigger : null;
}

export function closeHelpPopovers() {
  closeActivePopover({ restoreFocus: false });
}
