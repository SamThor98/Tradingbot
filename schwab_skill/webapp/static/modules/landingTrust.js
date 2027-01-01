/**
 * Shared trust chips for the tab landing frame.
 *
 * Every screen's chips must answer three operator questions:
 *   1. What needs action?
 *   2. Can I trust this screen's data?
 *   3. Is anything blocking work?
 *
 * Labels stay short. Tones: healthy | attention | blocked | neutral.
 */

import { safeText, safeNum, formatCount } from "./format.js";
import { humanizeKey } from "./humanize.js";
import { connectionSurface, queueSurface } from "./todayBoot.js";

const VALID_TONES = new Set(["healthy", "attention", "blocked", "neutral"]);
const LANDING_SOURCES = ["/api/position-intel", "/api/pending-trades", "/api/scan"];
void LANDING_SOURCES;

/** Empty-safe string. `safeText(null)` is "-", which must not count as a ticker. */
function raw(value) {
  if (value === null || value === undefined) return "";
  const s = String(value).trim();
  if (!s || s === "-" || s === "—" || s === "\u2014" || s === "null" || s === "undefined") return "";
  return s;
}

export function dataQualityTone(dq) {
  const v = raw(dq).toLowerCase();
  if (["ok", "fresh", "healthy", "good"].includes(v)) return "healthy";
  if (["stale", "conflict", "blocked", "failed", "fail"].includes(v)) return "blocked";
  if (["degraded", "partial", "unknown", "warning", "warn"].includes(v)) return "attention";
  return "neutral";
}

/** Ordinary Stage A/B filters. They stay on the scan funnel, not the P2 banner. */
const SCAN_FUNNEL_BANNER_KEYS = new Set([
  "stage2_fail",
  "vcp_fail",
  "breakout_not_confirmed",
  "pead_primary_fail",
  "quality_gates_filtered",
  "pts_52w_cap_blocked",
  "entry_timing_blocked",
  "forensic_filtered",
]);

/** Missing or thin history. A handful of names is normal on a 1,500-name book. */
const PRICE_HISTORY_GAPS = {
  df_empty: "had no price history",
  too_few_candles: "had too little price history",
  bars_stale: "had stale price bars",
};

const HARD_SCAN_FAILURES = new Set([
  "exceptions",
  "stage_a_timeouts",
  "stage_a_task_exceptions",
  "stage_b_exceptions",
  "stage_b_timeouts",
]);

const MATERIAL_GAP_SHARE = 0.05;

function dataQualityHealthy(dq) {
  const v = raw(dq).toLowerCase();
  return !v || ["ok", "fresh", "healthy", "good"].includes(v);
}

/**
 * Action-center copy for the last scan.
 * Returns null when the diagnostic is funnel noise on a finished scan.
 * A few empty price frames must not read as "the scan was blocked."
 */
export function selectScanBlockerBanner(input = {}) {
  const blockers = Array.isArray(input.blockers) ? input.blockers : [];
  const headline = raw(input.headline);
  const scanBlocked = Boolean(input.scanBlocked);
  const signals = safeNum(input.signalsFound, 0);
  const watch = safeNum(input.watchlistSize, 0);
  if (scanBlocked) {
    return {
      title: "P2: Scan Blocked",
      message: headline || "The last scan was blocked before it finished.",
      severity: "warn",
    };
  }

  for (const row of blockers) {
    const key = raw(row?.key);
    if (!key || SCAN_FUNNEL_BANNER_KEYS.has(key) || /_ms$|scan_stage_/i.test(key)) continue;
    const count = safeNum(row?.value, 0);
    if (count <= 0) continue;

    if (Object.prototype.hasOwnProperty.call(PRICE_HISTORY_GAPS, key)) {
      continue;
    }

    if (HARD_SCAN_FAILURES.has(key)) {
      const label = humanizeKey(key);
      const finished =
        signals > 0
          ? ` The scan still finished with ${signals} signals.`
          : " The scan finished with no signals.";
      return {
        title: "P2: Scan Blocker Identified",
        message: `${label}: ${count}.${finished}`,
        severity: row?.severity === "error" ? "error" : "warn",
      };
    }
  }
  return null;
}

export function scanQualityFromDiagnostics(diag = {}) {
  const dq = raw(diag?.data_quality).toLowerCase();
  const reasons = Array.isArray(diag?.data_quality_reasons)
    ? diag.data_quality_reasons.map((r) => safeText(r)).filter(Boolean)
    : [];
  const fallback = safeNum(diag?.data_provider_fallback_count, 0);
  const primary = safeNum(diag?.data_provider_primary_count, 0);
  return { dq, reasons, fallback, primary };
}

export function relativeAgeLabel(iso) {
  if (!iso) return "";
  const ts = Date.parse(iso);
  if (!Number.isFinite(ts)) return "";
  const mins = Math.max(0, Math.round((Date.now() - ts) / 60000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 48) return `${hrs}h ago`;
  return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function chip(label, tone, title = "", retry = false) {
  const t = VALID_TONES.has(tone) ? tone : "neutral";
  const shownLabel = safeText(label);
  const shownTitle = safeText(title);
  return {
    label: !shownLabel || shownLabel === "-" || shownLabel === "\u2014" ? "" : shownLabel,
    tone: t,
    title: !shownTitle || shownTitle === "-" || shownTitle === "\u2014" ? "" : shownTitle,
    retry: Boolean(retry),
  };
}

function authChip(health = {}, connectionPhase) {
  const auth = raw(health.authState).toLowerCase();
  let phase = connectionPhase;
  if (!phase) {
    if (health.probeFailed) phase = "error";
    else if (auth === "connected" || auth === "disconnected" || auth === "unverified") phase = "ready";
    else phase = "checking";
  }
  const surface = connectionSurface({
    phase,
    authState: auth || "unknown",
    probeFailed: Boolean(health.probeFailed),
    probeError: raw(health.probeError),
  });
  return chip(surface.label, surface.tone, surface.detail, surface.retry);
}

function operationsChips(ctx) {
  const pending = ctx.pending;
  const pendingError = raw(ctx.pendingError);
  const scanAt = ctx.lastScanAt;
  const queue = queueSurface({
    phase: ctx.queuePhase || (pending === null && !pendingError ? "checking" : "ready"),
    pending,
    pendingError,
  });
  const pendingChip = chip(queue.label, queue.tone, "", queue.retry);

  let scanChip;
  const scanPhase = ctx.scanPhase || (scanAt ? "ready" : "checking");
  const scanError = raw(ctx.scanError);
  if (scanPhase === "timed_out") {
    scanChip = chip("Scan status timed out", "blocked", "", true);
  } else if (scanPhase === "error" || scanError) {
    scanChip = chip("Scan status failed", "blocked", scanError, true);
  } else if (ctx.scanRunning) {
    scanChip = chip("Scan running", "neutral", "");
  } else if (scanPhase !== "ready" || !scanAt) {
    scanChip =
      scanPhase === "ready"
        ? chip("No scan yet", "neutral", "")
        : chip("Checking last scan", "neutral", "");
  } else if (safeNum(ctx.lastScanDiagnostics?.scan_blocked, 0) > 0) {
    const reason = raw(ctx.lastScanDiagnostics?.scan_blocked_reason).replace(/[_-]+/g, " ");
    scanChip = chip(
      "Scan blocked",
      "blocked",
      reason
        ? `The last scan was blocked: ${reason}.`
        : "The last scan was blocked before it finished.",
    );
  } else {
    scanChip = chip("Last scan", "neutral", "");
  }

  return [pendingChip, scanChip, authChip(ctx.health, ctx.connectionPhase)];
}

function researchChips(ctx) {
  const pdata = ctx.portfolio;
  let positionCount = null;
  if (pdata && typeof pdata.positions_count === "number") {
    positionCount = pdata.positions_count;
  } else if (Array.isArray(pdata?.positions)) {
    positionCount = pdata.positions.length;
  }

  const bookChip =
    positionCount === null
      ? chip("No book yet", "neutral", "")
      : positionCount === 0
        ? chip("No positions", "neutral", "")
        : chip(`${formatCount(positionCount)} positions`, "healthy", "");

  const ticker = raw(ctx.quickCheckTicker).toUpperCase();
  const checkChip = ticker ? chip(`Checked ${ticker}`, "healthy", "") : chip("No check yet", "neutral", "");

  return [bookChip, checkChip];
}

function intelChips(ctx) {
  const intel = ctx.intel || {};
  const summary = intel.summary || {};
  const err = raw(intel.error);
  const at = intel.at;
  const positions =
    typeof summary.positions === "number"
      ? summary.positions
      : typeof intel.positions === "number"
        ? intel.positions
        : null;

  if (err && positions === null && !at) {
    return [chip("Intel unavailable", "blocked", err)];
  }

  const posChip =
    positions === null
      ? chip("No intel yet", "neutral", "")
      : positions === 0
        ? chip("No positions", "neutral", "")
        : chip(`${formatCount(positions)} scored`, "healthy", "");

  return [posChip];
}

/** Reasons System health is degraded without a hard trading blocker. */
export function systemHealthWarnings(health = {}) {
  const warnings = [];
  const validation = health.validation;
  if (validation && validation.exists && validation.passed === false) {
    warnings.push("The last validation run failed. Review it before relying on new risk.");
  }
  if (health.probeFailed) warnings.push(raw(health.probeError) || "Health check did not load.");
  else if (!health.deepPending && health.deepReachable === false) warnings.push("Deep health probe unreachable.");
  return warnings;
}

function systemChips(ctx) {
  const blockers = Array.isArray(ctx.blockers) ? ctx.blockers : [];
  const blocked = blockers.length > 0;
  const health = ctx.health || {};
  const quoteOk = health.quoteOk;
  const errRate = typeof health.errRate === "number" ? health.errRate : null;
  const auth = raw(health.authState).toLowerCase();
  const warnings = health.deepPending ? [] : systemHealthWarnings(health);
  const tradeChip = health.probeFailed
    ? chip("Health failed", "blocked", health.probeError || "Health check did not load.")
    : blocked
      ? chip("Cannot trade", "blocked", blockers[0] || "Fix blockers on System before staging")
      : warnings.length && auth !== "disconnected"
        ? chip("Health degraded", "attention", warnings[0])
        : auth === "connected" && quoteOk !== false
        ? chip("Can trade", "healthy", "")
        : auth === "disconnected"
          ? chip("Cannot trade", "blocked", "Schwab is disconnected")
          : chip("Checking safety", "neutral", "");

  const quoteChip = health.probeFailed
    ? chip("Quotes failed", "blocked", "")
    : quoteOk === false
      ? chip("Quotes degraded", "attention", "Fail closed for new risk")
      : quoteOk === true
        ? chip("Quotes live", "healthy", "")
        : chip("Checking quotes", "neutral", "");

  let apiChip;
  if (health.probeFailed) {
    apiChip = chip("API failed", "blocked", "");
  } else if (errRate === null) {
    apiChip = chip("Checking API", "neutral", "");
  } else if (errRate >= 8) {
    apiChip = chip(`API ${errRate.toFixed(1)}%`, "blocked", "");
  } else if (errRate >= 2) {
    apiChip = chip(`API ${errRate.toFixed(1)}%`, "attention", "");
  } else {
    apiChip = chip(`API ${errRate.toFixed(1)}%`, "healthy", "");
  }

  return [tradeChip, quoteChip, apiChip];
}

/**
 * @param {string} mode
 * @param {object} ctx
 * @returns {{subtitle:string,ctaLabel:string,ctaHref:string,altCtaLabel:string,altCtaHref:string,altCta2Label:string,altCta2Href:string,chips:Array<{label:string,tone:string,title?:string}>}}
 */
export function resolveLandingFrameState(mode, ctx = {}) {
  const cfg = ctx.cfg || {};
  const pending =
    ctx.pending === null || ctx.pending === undefined ? null : Number(ctx.pending) || 0;
  const bag = { ...ctx, pending };

  if (mode === "operations") {
    const hasPending = pending !== null && pending > 0;
    return {
      subtitle: cfg.subtitle || "",
      // Topbar Run Scan is the one primary. Landing CTA is Review pending
      // when the queue has work; otherwise a secondary table jump.
      ctaLabel: hasPending ? "Review pending" : "",
      ctaHref: hasPending ? "#pendingSection" : "#scanSection",
      altCtaLabel: "Open scan table",
      altCtaHref: "#scanSection",
      altCta2Label: "",
      altCta2Href: "",
      chips: operationsChips(bag),
    };
  }

  if (mode === "research") {
    return {
      subtitle: cfg.subtitle || "",
      ctaLabel: "Open Portfolio",
      ctaHref: "#portfolioSection",
      altCtaLabel: "Quick check",
      altCtaHref: "#quickCheckSection",
      altCta2Label: "Backtest",
      altCta2Href: "#backtestSummaryLanding",
      chips: researchChips(bag),
    };
  }

  if (mode === "backtest") {
    const running = Number(ctx.backtestRunning || 0);
    const queued = Number(ctx.backtestQueued || 0);
    const queueChip = running
      ? chip("Run in progress", "attention", "")
      : queued
        ? chip(`${queued} queued`, "attention", "")
        : chip("Queue idle", "healthy", "");
    return {
      subtitle: cfg.subtitle || "",
      ctaLabel: cfg.ctaLabel || "Queue a backtest",
      ctaHref: cfg.ctaHref || "#backtestSection",
      altCtaLabel: cfg.altCtaLabel || "Recent runs",
      altCtaHref: cfg.altCtaHref || "#backtestQueuePanel",
      altCta2Label: cfg.altCta2Label || "Related evidence",
      altCta2Href: cfg.altCta2Href || "#backtestRelatedPanel",
      chips: [queueChip, chip("One at a time", "neutral", ""), authChip(ctx.health)],
    };
  }

  if (mode === "intel") {
    return {
      subtitle: cfg.subtitle || "",
      ctaLabel: "Look up ticker",
      ctaHref: "#intelTickerInput",
      altCtaLabel: "Open tables",
      altCtaHref: "#positionIntelSection",
      altCta2Label: "",
      altCta2Href: "",
      chips: intelChips(bag),
    };
  }

  if (mode === "diagnostics") {
    const blockers = Array.isArray(ctx.blockers) ? ctx.blockers : [];
    const blocked = blockers.length > 0;
    return {
      subtitle: cfg.subtitle || "",
      ctaLabel: blocked ? "View blockers" : "Health summary",
      ctaHref: blocked ? "#systemZoneBlockers" : "#systemSummaryLanding",
      altCtaLabel: "Connect Schwab",
      altCtaHref: "#onboardingSection",
      altCta2Label: "",
      altCta2Href: "",
      chips: systemChips({ ...bag, blockers }),
    };
  }

  return {
    subtitle: cfg.subtitle || "",
    ctaLabel: cfg.ctaLabel || "",
    ctaHref: cfg.ctaHref || "#",
    altCtaLabel: cfg.altCtaLabel || "",
    altCtaHref: cfg.altCtaHref || "#",
    altCta2Label: cfg.altCta2Label || "",
    altCta2Href: cfg.altCta2Href || "",
    chips: [],
  };
}
