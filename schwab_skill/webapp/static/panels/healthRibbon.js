/**
 * Health ribbon rendering (Diagnostics screen) — badge/tile states, the
 * plain-language summary line, and the action-center escalation derived
 * from broker/market/validation health.
 *
 * Extracted from app.js per the module decomposition policy in
 * docs/FRONTEND_DESIGN_SYSTEM.md ("Next Planned Splits").
 */

import { safeText, safeNum } from "../modules/format.js";
import {
  applyFreshness,
  markUnavailable,
  clearUnavailable,
  FRESHNESS_BUDGETS_SEC,
  applyObservation,
  clockObservation,
  dailyBarObservation,
  observationLabel,
  provenanceOf,
  quoteObservation,
  regimeCutoffFrom,
  scanAsOfFrom,
} from "../modules/freshness.js";
import { updateActionCenter } from "../modules/logger.js";
import { selectScanBlockerBanner } from "../modules/landingTrust.js";
import { isPriorityFeedActive, removePriorityItem } from "../modules/priorityFeed.js";
import { setSystemStatusStrip } from "../modules/systemStatus.js";
import { paintSystemPanelSnapshot, syncSystemSectionState } from "../modules/systemPanelContract.js";

function paintHealthSnapshot(stateName, opts = {}) {
  const {
    authLabel = "—",
    quotesLabel = "—",
    apiLabel = "—",
    title = "",
    detail = "",
  } = opts;
  paintSystemPanelSnapshot("healthSnapshot", "healthRibbon", stateName, {
    hint: "Probes: sign-in · quotes · API errors · validation",
    kpis: [
      {
        label: "SIGN-IN",
        sub: "broker session",
        value: authLabel,
        tone: stateName === "error" ? "bad" : stateName === "partial" ? "warn" : "success",
      },
      {
        label: "QUOTES",
        sub: "market data",
        value: quotesLabel,
        tone:
          quotesLabel === "live" || quotesLabel === "closed"
            ? "success"
            : stateName === "loading"
              ? "loading"
              : "warn",
      },
      {
        label: "API",
        sub: "error rate",
        value: apiLabel,
        tone:
          stateName === "error"
            ? "bad"
            : (() => {
                const n = parseFloat(String(apiLabel));
                if (!Number.isFinite(n)) return "neutral";
                if (n >= 8) return "bad";
                if (n >= 2) return "warn";
                return "success";
              })(),
      },
    ],
    lines: [title, detail].filter(Boolean),
  });
}

export function setHealthRibbonUnavailable(reason) {
  const rawReason = safeText(reason || "").trim();
  const lower = rawReason.toLowerCase();
  let uiReason = rawReason;
  if (
    lower.includes("missing authentication") ||
    lower.includes("authorization: bearer") ||
    lower.includes("auth session cookie")
  ) {
    uiReason = "Verify your email session, then connect Schwab to unlock live health checks.";
  } else if (lower.includes("expired") && lower.includes("token")) {
    uiReason = "Session expired. Sign in again to restore health checks.";
  }
  if (!uiReason) uiReason = "status fetch failed";

  watchQuoteHint("market data unknown");
  const ribbon = document.getElementById("healthRibbon");
  if (ribbon) ribbon.setAttribute("data-async-state", "error");
  syncSystemSectionState("healthRibbon", "error");
  setSystemStatusStrip(
    "healthStatusStrip",
    "error",
    "Health check unavailable.",
    uiReason,
  );
  paintHealthSnapshot("error", {
    authLabel: "—",
    quotesLabel: "—",
    apiLabel: "—",
    title: "Health check unavailable.",
    detail: uiReason,
  });
  const strip = document.getElementById("healthStatusStrip");
  if (strip && !strip.querySelector("[data-health-retry]")) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn small secondary";
    btn.setAttribute("data-health-retry", "");
    btn.textContent = "Retry";
    btn.addEventListener("click", () => {
      document.getElementById("refreshBtn")?.click();
    });
    strip.appendChild(btn);
  }
  ["ribbonAuth", "ribbonQuotes", "ribbonApiErrorRate", "ribbonValidation"].forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.className = "health-badge bg-slate-900";
    el.textContent = "Unknown";
    markUnavailable(el, uiReason);
  });
  ["healthTileAuth", "healthTileQuotes", "healthTileApi", "healthTileValidation"].forEach((id) => {
    const tile = document.getElementById(id);
    if (!tile) return;
    tile.dataset.state = "unknown";
    tile.style.setProperty("--gauge", "0");
  });
  ["ribbonAuthFresh", "ribbonQuotesFresh", "ribbonApiErrorRateFresh", "ribbonValidationFresh"].forEach((id) => {
    applyFreshness(document.getElementById(id), {
      asOf: null,
      source: "/api/status",
      surface: "health_ribbon",
      unavailable: `unavailable: ${uiReason}`,
    });
  });
}

export function setHealthRibbonTiles(authState, quoteOk, errRate, validation, deepPending = false) {
  const setTile = (id, stateName, gauge) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.dataset.state = stateName;
    el.style.setProperty("--gauge", String(gauge));
  };
  // authState may be a tri-state string ("connected"/"unverified"/"disconnected")
  // or a legacy boolean. Map to the tile's good/warn/bad states.
  const authTileState =
    authState === "connected" || authState === true
      ? "good"
      : authState === "unverified"
        ? "warn"
        : "bad";
  const authGauge = authTileState === "good" ? 1 : authTileState === "warn" ? 0.55 : 0;
  setTile("healthTileAuth", authTileState, authGauge);
  if (deepPending || quoteOk == null) {
    setTile("healthTileQuotes", "neutral", 0.35);
  } else {
    setTile("healthTileQuotes", quoteOk ? "good" : "bad", quoteOk ? 1 : 0);
  }
  if (deepPending || errRate == null) {
    setTile("healthTileApi", "neutral", 0.35);
  } else {
    const er = safeNum(errRate, 0);
    const apiGaugeHealth = Math.max(0, Math.min(1, 1 - er / 18));
    const apiState = er < 2 ? "good" : er < 8 ? "warn" : "bad";
    setTile("healthTileApi", apiState, apiGaugeHealth);
  }
  const apiTile = document.getElementById("healthTileApi");
  if (apiTile) {
    // Keep the accessible name from visible tile text (WCAG 2.5.3). Title
    // still explains the ring; an aria-label that omitted "Request errors"
    // and the live rate failed label-content-name-mismatch.
    apiTile.removeAttribute("aria-label");
    if (deepPending || errRate == null) {
      apiTile.title = "API error rate is unverified until the deep health probe finishes.";
    } else {
      const erShown = safeNum(errRate, 0);
      apiTile.title = `Request error rate ${erShown.toFixed(1)}% (lower is better). Ring fills as errors fall, not a health percent.`;
    }
  }

  const v = validation || {};
  const runStatus = safeText(v.run_status || "").toLowerCase();
  let vState = "neutral";
  let vGauge = 0.35;
  if (v.exists && v.passed === true) {
    vState = "good";
    vGauge = 1;
  } else if (v.exists && v.passed === false) {
    vState = "bad";
    vGauge = 0.12;
  } else if (runStatus === "running") {
    vState = "warn";
    const pct = safeNum(v.progress_pct, 0);
    vGauge = Math.max(0.25, Math.min(0.92, pct > 0 ? pct / 100 : 0.55));
  } else if (v.exists) {
    vState = "warn";
    vGauge = 0.55;
  }
  setTile("healthTileValidation", vState, vGauge);
}

/** Quote-probe verdict from the quote's own trade clock. */
export function healthQuoteView({ quoteOk, deepReachable, deepPending = false, quoteHealth = null, now = Date.now() }) {
  if (deepPending) return { summary: "market data checking", label: "checking", obs: null };
  if (!deepReachable) return { summary: "market data unknown", label: "unknown", obs: null };
  if (!quoteOk) return { summary: "market data degraded", label: "degraded", obs: null };
  const qh = quoteHealth && typeof quoteHealth === "object" ? quoteHealth : {};
  const obs = quoteObservation(qh.as_of || null, { name: "quote_probe", source: "schwab quote AAPL", now });
  if (qh.price_basis === "prior_close" || qh.fallback === "prior_close") {
    return { summary: "quote probe on prior close", label: "prior close", obs: { ...obs, live: false } };
  }
  if (obs.live) return { summary: "market data live", label: "live", obs };
  if (obs.state === "stale") return { summary: "quote probe stale", label: "stale", obs };
  if (obs.state === "fresh") return { summary: "quote probe current for closed market", label: "closed", obs };
  return { summary: "quote probe answered, quote time unknown", label: "time unknown", obs };
}

/** Scan completion and regime cutoff for the System summary. */
export function healthScanView(lastScan, now = Date.now()) {
  const scan = clockObservation("scan_completed_at", scanAsOfFrom(lastScan), {
    name: "scan",
    source: "last_scan",
    budgetSec: FRESHNESS_BUDGETS_SEC.scan_results,
    now,
  });
  const diag = lastScan && typeof lastScan.diagnostics === "object" ? lastScan.diagnostics : null;
  const regime = diag
    ? dailyBarObservation(regimeCutoffFrom(diag), { name: "regime", capturedAt: scan.sourceAt, now })
    : null;
  return { scan, regime };
}

function paintedQuoteHealth() {
  return provenanceOf(document.getElementById("ribbonQuotesProvenance"));
}

let _quoteHint = "";
let _quoteHintObserver = null;

function syncQuoteHint() {
  const hint = document.getElementById("systemSummaryQuotesHint");
  if (hint && _quoteHint && hint.textContent === "live market data") hint.textContent = _quoteHint;
}

function watchQuoteHint(text) {
  _quoteHint = text;
  const hint = document.getElementById("systemSummaryQuotesHint");
  if (!hint) return;
  if (!_quoteHintObserver && typeof MutationObserver !== "undefined") {
    _quoteHintObserver = new MutationObserver(syncQuoteHint);
    _quoteHintObserver.observe(hint, { childList: true, characterData: true, subtree: true });
  }
  syncQuoteHint();
}

// Plain-language one-liner rolling up the broker, market data, and scan state.
// Keeps the diagnostics page understandable at a glance without reading tiles.
export function renderHealthRibbonSummary({
  authState,
  quoteOk,
  deepReachable,
  lastScan,
  errRate,
  deepPending = false,
  validation = null,
  quoteHealth = null,
}) {
  const el = document.getElementById("healthRibbonSummary");
  const compact = document.getElementById("systemStatusCompact");
  const broker =
    authState === "connected"
      ? "Broker connected"
      : authState === "unverified"
        ? "Broker verifying"
        : "Broker disconnected";
  const quoteView = healthQuoteView({
    quoteOk,
    deepReachable,
    deepPending,
    quoteHealth: quoteHealth || paintedQuoteHealth(),
  });
  const market = quoteView.summary;
  if (quoteView.obs) applyObservation(document.getElementById("ribbonQuotesFresh"), quoteView.obs);
  watchQuoteHint(quoteView.obs ? observationLabel(quoteView.obs) : quoteView.summary);
  const scanView = healthScanView(lastScan);
  let scan = "no scan yet this session";
  if (scanView.scan.sourceAt) {
    scan = observationLabel(scanView.scan).toLowerCase();
    if (scanView.regime) scan += `, regime ${observationLabel(scanView.regime).toLowerCase()}`;
  } else if (lastScan?.at) {
    scan = "scan completion unknown";
  }
  const apiLabel =
    typeof errRate === "number" && Number.isFinite(errRate) ? `${errRate.toFixed(1)}%` : "—";
  const validationFailed = Boolean(validation && validation.exists && validation.passed === false);
  const validationBit = validationFailed ? ", validation failed" : "";
  const line = `System status: ${broker}, ${market}, API ${apiLabel}, ${scan}${validationBit}.`;
  const state = deepPending
    ? "loading"
    : validationFailed
      ? "partial"
      : authState === "connected" && quoteOk
        ? "success"
        : authState === "disconnected" || (!deepReachable && !quoteOk)
          ? "error"
          : "partial";
  setSystemStatusStrip("healthStatusStrip", state, "System health summary ready.", line);
  syncSystemSectionState("healthRibbon", state);
  paintHealthSnapshot(state, {
    authLabel:
      authState === "connected" ? "ok" : authState === "unverified" ? "check" : "off",
    quotesLabel: quoteView.label,
    apiLabel,
    title: "System health.",
    detail: line,
  });
  if (el) {
    clearUnavailable(el);
    el.textContent = line;
  }
  if (compact) {
    compact.textContent = line;
    compact.classList.remove("hidden");
  }
}

const SCAN_NOTICE_KEYS = {
  "P2: Scan Blocker Identified": "p2_scan_blocker_identified",
  "P2: Price history gap": "p2_price_history_gap",
  "P2: Scan Blocked": "p2_scan_blocked",
};

function dismissScanNotices(exceptTitle = "") {
  for (const [title, key] of Object.entries(SCAN_NOTICE_KEYS)) {
    if (title === exceptTitle) continue;
    removePriorityItem(key);
  }
  if (isPriorityFeedActive() || typeof document === "undefined") return;
  const titleEl = document.getElementById("actionCenterTitle");
  if (!titleEl) return;
  const current = safeText(titleEl.textContent).trim();
  if (SCAN_NOTICE_KEYS[current] && current !== exceptTitle) {
    updateActionCenter({ title: "Next Action", message: "Ready.", severity: "info" });
  }
}

export function prioritizeActionCenterFromHealth({
  authState,
  quoteOk,
  errRate,
  validation,
  quoteHealth,
  scanNotice,
  deepPending = false,
}) {
  const runStatus = safeText(validation?.run_status || "").toLowerCase();
  if (authState === "disconnected") {
    updateActionCenter({
      title: "P0: Broker Authentication Blocked",
      message: "Reconnect Schwab account and market sessions before running scans or approving orders.",
      severity: "error",
    });
    return;
  }
  if (authState === "unverified" && !deepPending) {
    updateActionCenter({
      title: "P1: Broker Connection Unverified",
      message:
        "Schwab tokens are saved but the live API hasn't confirmed a response yet. Run a quick health check, and reconnect if this persists.",
      severity: "warn",
    });
    return;
  }
  if (deepPending) {
    updateActionCenter({
      title: "P2: Health Check Running",
      message: "Deep health probe is still running. Quote and API tiles stay unverified until it finishes.",
      severity: "info",
    });
    return;
  }
  if (!quoteOk || errRate >= 3.0) {
    const qh = quoteHealth && typeof quoteHealth === "object" ? quoteHealth : {};
    const quoteReason = safeText(qh.reason || "").trim();
    const quoteHint = safeText(qh.operator_hint || "").trim();
    const quoteMsg = quoteOk
      ? ""
      : `Quotes unhealthy${quoteReason ? ` (${quoteReason})` : ""}${quoteHint ? `: ${quoteHint}` : "."}`;
    const apiMsg = `API server error rate is ${errRate.toFixed(1)}%.`;
    const message =
      !quoteOk && errRate >= 3.0
        ? `${quoteMsg} ${apiMsg} Check provider status and fallback readiness.`
        : !quoteOk
          ? `${quoteMsg} Check provider status and fallback readiness.`
          : `${apiMsg} Check provider status and fallback readiness.`;
    updateActionCenter({
      title: "P1: Market Data Reliability Degraded",
      message,
      severity: "warn",
    });
    return;
  }
  if (runStatus === "running") {
    updateActionCenter({
      title: "P2: Validation In Progress",
      message: "Validation pipeline is running; monitor progress before trusting new model outputs.",
      severity: "info",
    });
    return;
  }
  const notice = scanNotice && typeof scanNotice === "object" ? scanNotice : null;
  const banner = notice ? selectScanBlockerBanner(notice) : null;
  if (!banner) {
    dismissScanNotices();
    return;
  }
  dismissScanNotices(banner.title);
  updateActionCenter(banner);
}
