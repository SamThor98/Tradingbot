/**
 * Schwab market-data panel copy.
 *
 * The live quote probe and the last scan's data_quality flag are different
 * facts. This module says which one failed and the concrete next step.
 * It does not fetch.
 */

import { formatDataQualityReason } from "./filterReasons.js";

function text(value) {
  if (value === null || value === undefined) return "";
  return String(value).trim();
}

function count(value) {
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

function formatCount(n) {
  return n.toLocaleString("en-US");
}

function formatHourLimit(n) {
  if (!Number.isFinite(n)) return "";
  const rounded = Math.round(n * 10) / 10;
  return Math.abs(rounded - Math.round(rounded)) < 0.05 ? String(Math.round(rounded)) : String(rounded);
}

/**
 * @param {string} code
 * @returns {{ kind: "stale", age: number, limit: number } | { kind: "empty" } | null}
 */
export function parseSecCacheReason(code) {
  const raw = text(code);
  const stale = /sec_cache_stale_age_h_([0-9.]+)_gt_([0-9.]+)/i.exec(raw);
  if (stale) {
    const age = Number(stale[1]);
    const limit = Number(stale[2]);
    if (Number.isFinite(age) && Number.isFinite(limit)) return { kind: "stale", age, limit };
  }
  if (/sec_cache_empty|sec_cache_missing/i.test(raw)) return { kind: "empty" };
  if (/sec_cache/i.test(raw)) return { kind: "empty" };
  return null;
}

function secStaleSentence(age, limit) {
  const limitLabel = formatHourLimit(limit);
  const over = age - limit;
  if (!Number.isFinite(over) || over <= 0) {
    return `SEC cache · ${limitLabel}h`;
  }
  if (over < 1) {
    const mins = Math.max(1, Math.round(over * 60));
    const unit = mins === 1 ? "minute" : "minutes";
    return `SEC cache · ${mins}m past ${limitLabel}h`;
  }
  const hours = over >= 10 ? String(Math.round(over)) : String(Math.round(over * 10) / 10);
  const unit = hours === "1" ? "hour" : "hours";
  return `SEC cache · ${hours}h past ${limitLabel}h`;
}

function reasonList(diag) {
  const raw = Array.isArray(diag?.data_quality_reasons) ? diag.data_quality_reasons : [];
  return raw.map(text).filter(Boolean);
}

function schwabScanProof(diag) {
  const primary = count(diag?.data_provider_primary_count);
  const fallback = count(diag?.data_provider_fallback_count);
  const regime = text(diag?.regime_history_provider).toLowerCase();
  const sentences = [];
  if (primary !== null || fallback !== null) {
    const priced = primary === null ? "an uncounted set of" : formatCount(primary);
    const fell = fallback === null ? "an uncounted set of" : formatCount(fallback);
    sentences.push(`Schwab ${priced} · yfinance ${fell}`);
  }
  if (regime === "schwab") sentences.push("Regime Schwab");
  else if (regime) sentences.push(`Regime ${regime}`);
  return sentences.join(" ");
}

const REFRESH_STEP = {
  text: "",
  command: "python scripts/refresh_sec_cache.py",
  tail: "",
};

const RESCAN_STEPS = [];

function secCard({ quotesLive, proof, problem }) {
  void quotesLive;
  void proof;
  return {
    state: "fix",
    chip: { label: "SEC cache stale", tone: "warn", title: problem },
    blocker: problem,
    card: {
      decision: "fix",
      eyebrow: "Schwab market data",
      title: "SEC cache stale",
      status: "",
      marketState: "scan",
      why: "",
      steps: [REFRESH_STEP],
      ctaLabel: "Run a new scan",
      ctaHref: "#scanSection",
      ctaLane: "",
      ctaPrimary: true,
    },
  };
}

function quoteDownCard(quoteHint) {
  const hintRaw = text(quoteHint);
  const hint = hintRaw === "—" ? "" : hintRaw;
  const entitlement = /401|entitlement|market data production/i.test(hint);
  return {
    state: "down",
    chip: null,
    blocker: "",
    card: {
      decision: "fix",
      eyebrow: "Schwab market data",
      title: "Quotes down",
      status: "",
      marketState: "down",
      why: "",
      steps: entitlement ? ["Ready For Use"] : ["Connect Market Data"],
      ctaLabel: "Connect market data",
      ctaHref: "#onboardingSection",
      ctaLane: "connect",
      ctaPrimary: true,
    },
  };
}

function disconnectedCard() {
  return {
    state: "down",
    chip: null,
    blocker: "",
    card: {
      decision: "fix",
      eyebrow: "Schwab market data",
      title: "Schwab not connected",
      status: "",
      marketState: "down",
      why: "",
      steps: ["Connect Account", "Connect Market Data"],
      ctaLabel: "Connect market data",
      ctaHref: "#onboardingSection",
      ctaLane: "connect",
      ctaPrimary: true,
    },
  };
}

function genericScanCard({ dq, reasons, quotesLive, proof }) {
  const labels = reasons.map((code) => formatDataQualityReason(code)).filter(Boolean);
  const problem = labels.length ? labels.join(" · ") : dq;
  void quotesLive;
  void proof;
  return {
    state: "fix",
    chip: null,
    blocker: problem,
    card: {
      decision: "fix",
      eyebrow: "Schwab market data",
      title: "Scan data",
      status: "",
      marketState: "scan",
      why: problem,
      steps: [],
      ctaLabel: "Run a new scan",
      ctaHref: "#scanSection",
      ctaLane: "",
      ctaPrimary: true,
    },
  };
}

/**
 * @param {{ authState?: string, quoteOk?: boolean|null, quoteHint?: string, marketTokenOk?: boolean|null, diag?: object }} input
 */
export function buildMarketDataFix(input = {}) {
  const auth = text(input.authState).toLowerCase();
  const quoteOk = input.quoteOk;
  const quotesLive = quoteOk === true;
  const diag = input.diag && typeof input.diag === "object" ? input.diag : {};
  const dq = text(diag.data_quality).toLowerCase();
  const reasons = reasonList(diag);
  const proof = schwabScanProof(diag);

  if (auth === "disconnected" || (input.marketTokenOk === false && quoteOk !== true)) {
    return disconnectedCard();
  }
  if (quoteOk === false) {
    return quoteDownCard(input.quoteHint);
  }

  void dq;
  void reasons;
  void proof;
  void quotesLive;
  return { state: "ok", chip: null, blocker: "", card: null };
}

/**
 * One-line blocker for the last scan's data_quality flag.
 * Pass scan diagnostics only — the live quote probe has its own blocker.
 * @param {object|null|undefined} diag
 * @returns {string}
 */
export function scanQualityBlocker(diag) {
  const view = buildMarketDataFix({ diag, authState: "connected", quoteOk: true });
  return view.state === "fix" ? view.blocker : "";
}

/**
 * Chip that replaces the generic "Data degraded" pill when the cause is the SEC cache.
 * @param {object|null|undefined} diag
 */
export function dataQualityChip(diag) {
  const view = buildMarketDataFix({ diag, authState: "connected", quoteOk: true });
  return view.chip || null;
}

const HIGHER_PRIORITY_BLOCKER = /kill switch|trading pause|api error rate|deep health/i;

/**
 * Market-data card wins unless a higher-priority blocker is first.
 * @param {string[]} blockers
 * @param {{ state?: string, card?: object|null }} market
 */
export function marketDataCardOrNull(blockers, market) {
  if (!market || (market.state !== "down" && market.state !== "fix") || !market.card) return null;
  const first = Array.isArray(blockers) && blockers.length ? text(blockers[0]) : "";
  if (first && HIGHER_PRIORITY_BLOCKER.test(first)) return null;
  return market.card;
}
