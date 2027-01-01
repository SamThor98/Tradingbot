/**
 * Plain-English labels for code-adjacent UI copy (snake_case keys, API paths, env names).
 */

import { safeText } from "./format.js";

const API_SOURCE_LABELS = {
  "/api/me": "account check",
  "/api/status": "connection status",
  "/api/health/deep": "quote health",
  "/api/decision-dashboard": "decision summary",
  "/api/pending-trades": "pending trades",
  "/api/scan": "last scan",
  "/api/auth/session": "sign-in status",
  "/api/ablation/status": "strategy test status",
  "/api/portfolio": "portfolio",
  "/api/position-intel": "position intel",
  "/api/check": "quick check",
};

const KEY_LABELS = {
  stage_2: "In uptrend",
  is_stage_2: "In uptrend",
  vcp: "Volatility pattern",
  vcp_detected: "Volatility pattern",
  signal_score: "Signal score",
  score: "Score",
  sector: "Sector",
  sector_etf: "Sector fund",
  price: "Price",
  current_price: "Price",
  last_price: "Price",
  ticker: "Ticker",
  title: "Title",
  description: "Description",
  timestamp: "Updated",
  schwab_auth: "Schwab login",
  market_data: "Market data",
  execution: "Order execution",
  skip_mirofish: "Skip AI sentiment",
  skip_edgar: "Skip SEC filing analysis",
  ticker_over_time: "One company over time",
  ticker_vs_ticker: "Compare two companies",
  auto_detect: "Auto-detect",
  early_growth: "Early growth",
  scaled_growth: "Scaled growth",
  mature_compounder: "Mature compounder",
  cyclical: "Cyclical",
  tech: "Technical analysis",
  dcf: "Valuation (DCF)",
  sec_edgar: "SEC EDGAR",
  comps: "Peer comparison",
  health: "Financial health",
  edgar: "SEC filings",
  mirofish: "AI sentiment",
  metadata_fallback: "Filing summary only",
  full_text: "Full filing text",
  long_only: "Long only",
  thesis_hold: "Thesis hold",
  challenger_better: "New settings look better",
  champion_better: "Current settings look better",
  stage2_fail: "Did not pass uptrend check",
  stage_a_candidates: "Passed quick filter",
  df_empty: "No price data",
  exceptions: "Processing errors",
  too_few_candles: "Insufficient history",
  bars_stale: "Stale price bars",
  SIGNAL_UNIVERSE_MODE: "Universe mode",
  TOP_N: "Rank limit",
  SIGNAL_TOP_N: "Rank limit",
  validation_status_generated_at: "validation run",
  "validation_status.generated_at": "validation run",
};

const ENV_PARAM_LABELS = {
  SIGNAL_UNIVERSE_MODE: "Universe mode",
  SIGNAL_TOP_N: "Rank limit",
  QUALITY_GATES_MODE: "Quality filters",
  VCP_GATE_MODE: "Pattern gate",
  SECTOR_GATE_MODE: "Sector gate",
  REGIME_V2_MODE: "Market regime filter",
  EXIT_MANAGER_MODE: "Exit rules",
  CORRELATION_GUARD_MODE: "Correlation guard",
  PEAD_MODE: "Earnings drift filter",
};

const ROLLOUT_MODE_LABELS = {
  off: "Off",
  shadow: "Observe only",
  live: "Enforced",
  soft: "Soft enforce",
  hard: "Hard enforce",
};

const SCAN_STAGE_LABELS = {
  stage2: "Passed uptrend check",
  stage_a: "Passed quick filter",
};

/**
 * Turn snake_case / env keys into readable labels.
 * @param {string} key
 * @returns {string}
 */
export function humanizeKey(key) {
  const raw = safeText(key).trim();
  if (!raw) return "";
  if (KEY_LABELS[raw]) return KEY_LABELS[raw];
  if (ENV_PARAM_LABELS[raw]) return ENV_PARAM_LABELS[raw];
  return raw
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase())
    .replace(/\bApi\b/g, "API")
    .replace(/\bEtf\b/g, "ETF")
    .replace(/\bSec\b/g, "SEC")
    .replace(/\bDcf\b/g, "DCF");
}

/** Humanize snake_case reasons; leave already-written sentences unchanged. */
export function displayReason(reason) {
  const raw = safeText(reason).trim();
  if (!raw) return "";
  if (KEY_LABELS[raw]) return KEY_LABELS[raw];
  if (/^[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+$/.test(raw)) return humanizeKey(raw);
  return raw;
}

/**
 * Friendly label for API endpoint provenance strings.
 * @param {string} source
 * @returns {string}
 */
export function humanizeApiSource(source) {
  const raw = safeText(source).trim();
  if (!raw) return "";
  if (API_SOURCE_LABELS[raw]) return API_SOURCE_LABELS[raw];
  const apiPath = raw.startsWith("/api/") ? raw.split(/\s+/)[0] : "";
  if (apiPath && API_SOURCE_LABELS[apiPath]) return API_SOURCE_LABELS[apiPath];
  if (raw.startsWith("/api/")) {
    const tail = apiPath.replace(/^\/api\//, "").replace(/\//g, " · ");
    return humanizeKey(tail.replace(/-/g, "_"));
  }
  if (/^[A-Za-z][A-Za-z0-9_.]+$/.test(raw) && /[._]/.test(raw)) {
    return humanizeKey(raw.replace(/\./g, "_"));
  }
  return raw;
}

/**
 * Plugin rollout mode (off / shadow / live).
 * @param {string} mode
 * @returns {string}
 */
export function humanizeRolloutMode(mode) {
  const m = String(mode || "off").toLowerCase();
  return ROLLOUT_MODE_LABELS[m] || humanizeKey(m);
}

/**
 * Challenger / ablation verdict codes.
 * @param {string} verdict
 * @returns {string}
 */
export function humanizeVerdict(verdict) {
  const v = safeText(verdict).trim().toLowerCase();
  if (KEY_LABELS[v]) return KEY_LABELS[v];
  return humanizeKey(v);
}

/**
 * SEC compare / analysis mode ids.
 * @param {string} mode
 * @returns {string}
 */
export function humanizeAnalysisMode(mode) {
  const m = safeText(mode).trim();
  if (KEY_LABELS[m]) return KEY_LABELS[m];
  return humanizeKey(m);
}

/**
 * Scan funnel stage keys.
 * @param {string} key
 * @param {string} [fallbackLabel]
 * @returns {string}
 */
export function humanizeScanStageLabel(key, fallbackLabel = "") {
  const k = safeText(key).trim();
  if (SCAN_STAGE_LABELS[k]) return SCAN_STAGE_LABELS[k];
  if (fallbackLabel) return fallbackLabel;
  return humanizeKey(k);
}

/**
 * Known quick-check / signal field labels.
 * @param {string} key
 * @returns {string}
 */
export function humanizeFieldLabel(key) {
  return humanizeKey(key);
}

/**
 * Environment override key for performance / challenger panels.
 * @param {string} envKey
 * @returns {string}
 */
export function humanizeEnvParam(envKey) {
  const k = safeText(envKey).trim();
  return ENV_PARAM_LABELS[k] || humanizeKey(k);
}

/**
 * Surface data_quality verbatim in plain English (never `data_quality=`).
 * @param {string} value
 * @returns {string}
 */
export function humanizeDataQualityLabel(value) {
  const raw = safeText(value).trim();
  if (!raw) return "";
  return raw;
}

/**
 * Rewrite producer provenance lines that still use assignment syntax.
 * @param {string} line
 * @returns {string}
 */
export function humanizeProvenanceLine(line) {
  const raw = safeText(line).trim();
  if (!raw) return "";
  return raw
    .replace(/\s*[·|]\s*data_quality\s*=\s*\S+/gi, "")
    .replace(/data_quality\s*=\s*\S+/gi, "")
    .replace(/\s*[·|]\s*$/g, "")
    .trim();
}
