/**
 * Market terrain research renderer.
 * Pure HTML plus an event binder. No fetch, no fabricated prices, no orders.
 *
 * Root integration (do not edit consumers in this file):
 *   import { marketTerrainHtml, bindMarketTerrain } from "./modules/marketTerrain.js";
 *   host.innerHTML = marketTerrainHtml(payload, uiState);
 *   bindMarketTerrain(host, handlers);
 * Load `/static/marketTerrain.css` after readability.css.
 *
 * Expected payload schema_id: market_terrain_v1. Field aliases are accepted
 * so a later core/market_terrain.py contract can land without inventing values.
 */

import { escapeHtml } from "./format.js";

export const MARKET_TERRAIN_CSS_HREF = "/static/marketTerrain.css";
export const MARKET_TERRAIN_HEADING = "Where did the sector ETFs sit versus SPY?";
export const MARKET_TERRAIN_SCHEMA_ID = "market_terrain_v1";
export const MARKET_TERRAIN_HORIZONS = Object.freeze([1, 5, 20]);
export const MARKET_TERRAIN_VIEWS = Object.freeze(["terrain", "bars"]);
export const MARKET_TERRAIN_MODES = Object.freeze(["measured", "sandbox"]);
export const MARKET_TERRAIN_FAMILIES = Object.freeze(["all", "sector", "theme"]);
export const MARKET_TERRAIN_SIGN_FILTERS = Object.freeze(["all", "positive", "negative", "flat", "unknown"]);
export const MARKET_TERRAIN_ALTITUDE_SCALE_PP = 5;
export const MARKET_TERRAIN_DISPLAY_SCALE_PP = Object.freeze({ 1: 2, 5: 5, 20: 10 });
export const MARKET_TERRAIN_BENCHMARK = "SPY";

export const MARKET_TERRAIN_SECTORS = Object.freeze([
  { ticker: "XLB", name: "Materials", family: "sector" },
  { ticker: "XLC", name: "Communication Services", family: "sector" },
  { ticker: "XLE", name: "Energy", family: "sector" },
  { ticker: "XLF", name: "Financials", family: "sector" },
  { ticker: "XLI", name: "Industrials", family: "sector" },
  { ticker: "XLK", name: "Technology", family: "sector" },
  { ticker: "XLP", name: "Consumer Staples", family: "sector" },
  { ticker: "XLRE", name: "Real Estate", family: "sector" },
  { ticker: "XLU", name: "Utilities", family: "sector" },
  { ticker: "XLV", name: "Health Care", family: "sector" },
  { ticker: "XLY", name: "Consumer Discretionary", family: "sector" },
]);

export const MARKET_TERRAIN_THEMES = Object.freeze([
  { ticker: "SMH", name: "Semiconductors", family: "theme" },
  { ticker: "SOXX", name: "Semiconductors", family: "theme" },
  { ticker: "XBI", name: "Biotech", family: "theme" },
  { ticker: "CIBR", name: "Cybersecurity", family: "theme" },
  { ticker: "HACK", name: "Cybersecurity", family: "theme" },
  { ticker: "ITA", name: "Aerospace and Defense", family: "theme" },
  { ticker: "QTUM", name: "Quantum computing", family: "theme" },
]);

export const MARKET_TERRAIN_MACRO_GAPS = Object.freeze([
  { id: "USO", label: "USO crude ETF proxy", reason: "USO is not in the local compact cache. XLE is an energy-equity proxy, not crude." },
  { id: "GLD", label: "GLD gold ETF proxy", reason: "GLD is not in the local compact cache. No gold ETF proxy is stored." },
  { id: "SLV", label: "SLV silver ETF proxy", reason: "SLV is not in the local compact cache." },
  { id: "TLT", label: "TLT Treasury ETF proxy", reason: "TLT is not in the local compact cache. No Treasury ETF proxy is stored." },
  { id: "HYG", label: "HYG credit ETF proxy", reason: "HYG is not in the local compact cache. No credit ETF proxy is stored." },
  { id: "UUP", label: "UUP dollar ETF proxy", reason: "UUP is not in the local compact cache. No dollar ETF proxy is stored." },
  { id: "DGS10", label: "10-year Treasury yield", reason: "The 10-year Treasury yield is not stored in the local compact cache." },
  { id: "RATES", label: "Policy and market rates", reason: "No local rates series is stored for this terrain snapshot. TLT, when absent, is not a yield substitute." },
]);

const TICKER_RE = /^[A-Z][A-Z0-9.\-]{0,9}$/;
const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const ISO_RE =
  /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})$/;
const UNKNOWN = "Unknown";
const SECTOR_BY_TICKER = new Map(MARKET_TERRAIN_SECTORS.map((row) => [row.ticker, row]));
const THEME_BY_TICKER = new Map(MARKET_TERRAIN_THEMES.map((row) => [row.ticker, row]));

const STANDING_LIMITS = Object.freeze([
  "Altitude is the matched SPY-relative return in percentage points from a dated price-only sample.",
  "Height is not a measure of importance, not a cause, and not a forecast.",
  "Split-adjusted close is not dividend total return.",
  "Missing values stay Unknown. A stored zero stays zero.",
  "Sandbox arithmetic is hypothetical stress, not a live print, forecast, trading decision, or allocation.",
  "Unspecified sandbox residuals stay Unknown. They are not filled with zero.",
]);

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function listRows(value) {
  return Array.isArray(value) ? value.filter((row) => isPlainObject(row)) : [];
}

function stringList(value) {
  if (!Array.isArray(value)) return [];
  return value
    .map((item) => (typeof item === "string" || typeof item === "number" ? String(item).trim() : ""))
    .filter(Boolean);
}

/** Finite measured numbers only. Booleans, blanks, and nonfinite values stay unmeasured. */
export function measuredNumber(value) {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value !== "string") return null;
  const raw = value.trim();
  if (!raw || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(raw)) return null;
  const number = Number(raw);
  return Number.isFinite(number) ? number : null;
}

export function measuredInteger(value) {
  if (typeof value === "boolean" || (value && typeof value === "object")) return null;
  if (typeof value === "string" && !/^-?\d+$/.test(value.trim())) return null;
  const number = measuredNumber(value);
  if (number == null || !Number.isSafeInteger(number)) return null;
  return number;
}

export function measuredTicker(value) {
  if (typeof value !== "string") return "";
  const ticker = value.trim().toUpperCase();
  return TICKER_RE.test(ticker) ? ticker : "";
}

function daysInMonth(year, month) {
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  return [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1] || 0;
}

export function measuredDate(value) {
  if (typeof value !== "string") return "";
  const raw = value.trim();
  const day = DATE_RE.exec(raw);
  if (day) {
    const year = Number(day[1]);
    const month = Number(day[2]);
    const date = Number(day[3]);
    return year > 0 && month >= 1 && month <= 12 && date >= 1 && date <= daysInMonth(year, month) ? raw : "";
  }
  const iso = ISO_RE.exec(raw);
  if (!iso) return "";
  const year = Number(iso[1]);
  const mon = Number(iso[2]);
  const date = Number(iso[3]);
  const hour = Number(iso[4]);
  const minute = Number(iso[5]);
  const second = Number(iso[6]);
  if (!year || mon < 1 || mon > 12 || date < 1 || date > daysInMonth(year, mon)) return "";
  if (hour > 23 || minute > 59 || second > 59) return "";
  return Number.isFinite(Date.parse(raw)) ? raw : "";
}

function displayText(value, fallback = UNKNOWN) {
  if (value === null || value === undefined) return fallback;
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (typeof value !== "string") return fallback;
  const raw = value.trim();
  return raw ? raw : fallback;
}

function html(value, fallback = UNKNOWN) {
  return escapeHtml(displayText(value, fallback));
}

function clockHtml(value) {
  const clock = measuredDate(value);
  if (!clock) return UNKNOWN;
  return `<time datetime="${escapeHtml(clock)}">${escapeHtml(clock)}</time>`;
}

export function formatSignedPct(value, digits = 2) {
  const number = measuredNumber(value);
  if (number == null) return UNKNOWN;
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(digits)}%`;
}

export function formatSignedPp(value, digits = 2) {
  const number = measuredNumber(value);
  if (number == null) return UNKNOWN;
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(digits)} pp`;
}

export function formatCount(value) {
  const number = measuredInteger(value);
  return number == null ? UNKNOWN : String(number);
}

function firstMeasured(...values) {
  for (const value of values) {
    const number = measuredNumber(value);
    if (number != null) return number;
  }
  return null;
}

function returnUnitOf(row, payload) {
  const unit = displayText(row?.return_unit ?? payload?.return_unit, "").toLowerCase();
  if (unit === "decimal" || unit === "ratio" || unit === "fraction") return "decimal";
  if (unit === "percent" || unit === "pct" || unit === "percentage") return "percent";
  return "";
}

function asPercent(value, unit) {
  const number = measuredNumber(value);
  if (number == null) return null;
  if (unit === "decimal") return number * 100;
  if (unit === "percent") return number;
  return null;
}

export function readReturnPct(row, payload) {
  if (!isPlainObject(row)) return null;
  const named = firstMeasured(row.return_pct, row.actual_return_pct, row.session_return_pct);
  if (named != null) return named;
  const unit = returnUnitOf(row, payload);
  if (!unit) return null;
  return asPercent(row.return ?? row.actual_return ?? row.session_return, unit);
}

export function readRelativePp(row, spyReturnPct, payload) {
  if (!isPlainObject(row)) return null;
  const named = firstMeasured(row.relative_pp, row.relative_return_pp, row.vs_spy_pp, row.excess_pp);
  if (named != null) return named;
  const unit = displayText(row.relative_unit ?? payload?.relative_unit, "").toLowerCase();
  if (unit === "decimal" || unit === "ratio") {
    const raw = measuredNumber(row.relative ?? row.relative_return ?? row.vs_spy);
    return raw == null ? null : raw * 100;
  }
  if (unit === "pp" || unit === "percent_points" || unit === "percentage_points") {
    return measuredNumber(row.relative ?? row.relative_return ?? row.vs_spy);
  }
  const sector = readReturnPct(row, payload);
  if (sector == null || spyReturnPct == null) return null;
  return sector - spyReturnPct;
}

export function classifyTerrainStatus(payload) {
  if (!isPlainObject(payload)) return "unknown";
  const status = typeof payload.status === "string" ? payload.status.trim().toLowerCase() : "";
  if (status === "error" || status === "failed" || status === "invalid") return "error";
  if (status === "loading" || payload.loading === true) return "loading";
  if (payload.stale === true || status === "stale") return "stale";
  if (status === "empty") return "empty";
  if (payload.ok === false || payload.authorized === false) return "unavailable";
  if (status === "unknown" || status === "unavailable") return status === "unknown" ? "unknown" : "unavailable";
  if (status === "partial" || status === "missing") return "partial";
  if (status === "ok" || status === "complete") return "ok";
  return status || "unknown";
}

function classifyRowStatus(row, payloadStatus) {
  if (!isPlainObject(row)) return "unknown";
  const status = typeof row.status === "string" ? row.status.trim().toLowerCase() : "";
  if (row.stale === true || status === "stale") return "stale";
  if (status === "partial") return "partial";
  if (status === "unknown") return "unknown";
  if (status === "unavailable" || status === "missing" || status === "rejected") return "unavailable";
  if (status === "error" || status === "failed" || status === "invalid") return "error";
  if (status === "ok" || status === "complete") return "ok";
  if (payloadStatus === "stale") return "stale";
  return status || "unknown";
}

function horizonKey(value) {
  const number = measuredInteger(value);
  return MARKET_TERRAIN_HORIZONS.includes(number) ? number : 1;
}

function horizonBlock(payload, horizon) {
  if (!isPlainObject(payload)) return {};
  const horizons = isPlainObject(payload.horizons)
    ? payload.horizons
    : isPlainObject(payload.by_horizon)
      ? payload.by_horizon
      : null;
  if (!horizons) return payload;
  const key = String(horizon);
  const block =
    horizons[key] ||
    horizons[`${horizon}d`] ||
    horizons[`d${horizon}`] ||
    horizons[horizon] ||
    null;
  return isPlainObject(block) ? { ...payload, ...block, horizons: payload.horizons } : payload;
}

function familyFromRole(role, familyHint) {
  const raw = displayText(role ?? familyHint, "").toLowerCase();
  if (raw === "theme" || raw === "theme_etf" || raw === "theme_proxy") return "theme";
  if (raw === "sector" || raw === "sector_etf") return "sector";
  return "";
}

function catalogFor(ticker, familyHint) {
  if (SECTOR_BY_TICKER.has(ticker)) return SECTOR_BY_TICKER.get(ticker);
  if (THEME_BY_TICKER.has(ticker)) return THEME_BY_TICKER.get(ticker);
  const family = familyFromRole(familyHint) || (familyHint === "theme" ? "theme" : familyHint === "sector" ? "sector" : "theme");
  return { ticker, name: ticker, family };
}

function normalizeInstrument(row, spyReturnPct, payload, payloadStatus, familyHint) {
  const ticker = measuredTicker(row?.ticker ?? row?.id ?? row?.symbol);
  if (!ticker) return null;
  const catalog = catalogFor(ticker, familyFromRole(row?.role, familyHint || row?.family || row?.kind) || familyHint);
  const returnPct = readReturnPct(row, payload);
  const relativePp = readRelativePp(row, spyReturnPct, payload);
  const status = classifyRowStatus(row, payloadStatus);
  return {
    ticker,
    name: displayText(row.label ?? row.name ?? catalog.name, catalog.name),
    family: catalog.family,
    returnPct,
    relativePp,
    startDate: measuredDate(row.window_start ?? row.start_date ?? row.start ?? row.from_date ?? row.session_start),
    endDate: measuredDate(row.window_end ?? row.end_date ?? row.end ?? row.to_date ?? row.session_end ?? row.as_of_bar ?? row.as_of),
    startClose: measuredNumber(row.start_close ?? row.open_close ?? row.from_close),
    endClose: measuredNumber(row.end_close ?? row.close ?? row.to_close),
    nMatchedDates: measuredInteger(row.n_matched_dates ?? row.n_dates ?? row.matched_dates),
    nSessions: measuredInteger(row.horizon_sessions ?? row.sessions),
    status: returnPct == null && relativePp == null && status === "ok" ? "unknown" : status,
    reason: displayText(row.reason ?? row.note, ""),
    stale: status === "stale" || row.stale === true,
  };
}

function fillCatalog(rows, catalog, spyReturnPct, payload, payloadStatus) {
  const byTicker = new Map(rows.map((row) => [row.ticker, row]));
  return catalog.map((item) => {
    const found = byTicker.get(item.ticker);
    if (found) return { ...found, name: found.name || item.name, family: item.family };
    return {
      ticker: item.ticker,
      name: item.name,
      family: item.family,
      returnPct: null,
      relativePp: null,
      startDate: "",
      endDate: "",
      startClose: null,
      endClose: null,
      nMatchedDates: null,
      nSessions: null,
      status: payloadStatus === "loading" ? "unknown" : "unavailable",
      reason: "No dated price-only sample was supplied for this ticker.",
      stale: false,
    };
  });
}

function altitudeScale(payload, horizon) {
  const display = isPlainObject(payload?.display) ? payload.display : {};
  const named = measuredNumber(
    display.scale_pp ?? payload?.altitude_scale_pp ?? payload?.scale_pp ?? payload?.fixed_scale_pp,
  );
  if (named != null && named > 0) return named;
  const byHorizon = MARKET_TERRAIN_DISPLAY_SCALE_PP[horizon];
  if (byHorizon) return byHorizon;
  return MARKET_TERRAIN_ALTITUDE_SCALE_PP;
}

/** Symmetric altitude on a fixed scale. Null stays unmeasured; zero stays on the plane. */
export function altitudeGeometry(relativePp, scalePp = MARKET_TERRAIN_ALTITUDE_SCALE_PP) {
  const scale = measuredNumber(scalePp);
  const safeScale = scale != null && scale > 0 ? scale : MARKET_TERRAIN_ALTITUDE_SCALE_PP;
  const value = measuredNumber(relativePp);
  if (value == null) {
    return { measured: false, value: null, height: 0, clipped: false, sign: "unknown", scale: safeScale };
  }
  const clipped = Math.abs(value) > safeScale;
  const clamped = Math.max(-safeScale, Math.min(safeScale, value));
  const sign = value > 0 ? "positive" : value < 0 ? "negative" : "flat";
  return { measured: true, value, height: clamped / safeScale, clipped, sign, scale: safeScale };
}

function measuredSign(value) {
  const number = measuredNumber(value);
  if (number == null) return "unknown";
  if (number > 0) return "positive";
  if (number < 0) return "negative";
  return "flat";
}

function breadthFrom(rows) {
  const measured = rows.filter((row) => row.relativePp != null);
  const positive = measured.filter((row) => row.relativePp > 0).length;
  const negative = measured.filter((row) => row.relativePp < 0).length;
  const flat = measured.filter((row) => row.relativePp === 0).length;
  return {
    measured: measured.length,
    positive,
    negative,
    flat,
    unknown: rows.length - measured.length,
  };
}

function dispersionFrom(rows) {
  const values = rows.map((row) => row.relativePp).filter((value) => value != null);
  if (values.length < 2) {
    return { n: values.length, stdevPp: null, rangePp: null, maxTicker: "", minTicker: "", maxPp: null, minPp: null };
  }
  const mean = values.reduce((sum, value) => sum + value, 0) / values.length;
  const variance = values.reduce((sum, value) => sum + (value - mean) ** 2, 0) / (values.length - 1);
  let maxRow = rows.find((row) => row.relativePp != null);
  let minRow = maxRow;
  for (const row of rows) {
    if (row.relativePp == null) continue;
    if (row.relativePp > maxRow.relativePp) maxRow = row;
    if (row.relativePp < minRow.relativePp) minRow = row;
  }
  return {
    n: values.length,
    stdevPp: Math.sqrt(variance),
    rangePp: maxRow.relativePp - minRow.relativePp,
    maxTicker: maxRow.ticker,
    minTicker: minRow.ticker,
    maxPp: maxRow.relativePp,
    minPp: minRow.relativePp,
  };
}

function readBenchmark(block, payload) {
  const window = isPlainObject(block.window) ? block.window : isPlainObject(payload.window) ? payload.window : {};
  const raw = isPlainObject(block.market)
    ? block.market
    : isPlainObject(payload.market)
      ? payload.market
      : isPlainObject(block.benchmark)
        ? block.benchmark
        : isPlainObject(block.spy)
          ? block.spy
          : isPlainObject(payload.benchmark)
            ? payload.benchmark
            : {};
  const ticker = measuredTicker(raw.ticker ?? raw.id) || MARKET_TERRAIN_BENCHMARK;
  const returnPct = readReturnPct(raw, payload) ?? firstMeasured(block.spy_return_pct, payload.spy_return_pct);
  return {
    ticker,
    returnPct,
    startDate: measuredDate(raw.window_start ?? raw.start_date ?? raw.start ?? window.start ?? block.session_start ?? payload.session_start),
    endDate: measuredDate(
      raw.window_end ?? raw.end_date ?? raw.end ?? window.end ?? block.session_end ?? payload.session_date ?? payload.as_of,
    ),
    startClose: measuredNumber(raw.start_close),
    endClose: measuredNumber(raw.end_close ?? raw.close),
    status: classifyRowStatus(raw, classifyTerrainStatus(payload)),
    stale: raw.stale === true,
  };
}

function macroRowFrom(row, fallbackId = "") {
  const id = displayText(row.id ?? row.ticker ?? row.symbol, fallbackId).toUpperCase();
  if (!id) return null;
  const value = firstMeasured(row.value, row.level, row.return_pct, row.close, row.level_change);
  const statusRaw = displayText(row.status, "").toLowerCase();
  let status = statusRaw || (value == null ? "unavailable" : "ok");
  if (row.stale === true) status = "stale";
  if (status === "unavailable" || status === "missing") status = "unavailable";
  return {
    id,
    label: displayText(row.label ?? row.name, id),
    status,
    value: status === "unavailable" ? null : value,
    unit: displayText(row.unit, id === "VIX" ? "index" : ""),
    asOf: measuredDate(row.as_of ?? row.end_date ?? row.window_end ?? row.session_date ?? row.end),
    reason: displayText(row.note ?? row.reason, ""),
    source: displayText(row.source, ""),
  };
}

function readMacro(payload) {
  const macro = payload?.macro ?? payload?.macro_evidence ?? payload?.cross_asset;
  const supplied = [];
  if (Array.isArray(macro)) {
    supplied.push(...listRows(macro));
  } else if (isPlainObject(macro)) {
    if (isPlainObject(macro.spy)) supplied.push({ ...macro.spy, id: macro.spy.ticker || "SPY", label: macro.spy.label || "SPY matched return" });
    if (isPlainObject(macro.vix)) {
      supplied.push({
        ...macro.vix,
        id: "VIX",
        value: macro.vix.level,
        unit: "index",
        label: macro.vix.label || "VIX index level",
      });
    }
    supplied.push(...listRows(macro.unavailable));
    supplied.push(...listRows(macro.rows));
  }
  const byId = new Map();
  for (const row of supplied) {
    const parsed = macroRowFrom(row);
    if (parsed) byId.set(parsed.id, parsed);
  }
  const rows = [];
  const seen = new Set();
  for (const gap of MARKET_TERRAIN_MACRO_GAPS) {
    const found = byId.get(gap.id);
    if (found) {
      rows.push(found);
    } else {
      rows.push({
        id: gap.id,
        label: gap.label,
        status: "unavailable",
        value: null,
        unit: "",
        asOf: "",
        reason: gap.reason,
        source: "",
      });
    }
    seen.add(gap.id);
  }
  for (const [id, row] of byId) {
    if (!seen.has(id)) rows.push(row);
  }
  return rows;
}

export function normalizeMarketTerrain(payload, uiState = {}) {
  const data = isPlainObject(payload) ? payload : {};
  const status = classifyTerrainStatus(data);
  const horizon = horizonKey(uiState.horizon ?? data.horizon_sessions ?? data.horizon);
  const block = horizonBlock(data, horizon);
  const benchmark = readBenchmark(block, data);
  const payloadStatus = status;
  const sectorRows = listRows(block.sectors ?? block.sector_etfs ?? data.sectors)
    .map((row) => normalizeInstrument(row, benchmark.returnPct, data, payloadStatus, "sector"))
    .filter(Boolean);
  const themeSource = listRows(block.themes ?? block.theme_proxies ?? data.themes ?? data.theme_proxies);
  const themeRows = themeSource
    .map((row) => normalizeInstrument(row, benchmark.returnPct, data, payloadStatus, "theme"))
    .filter(Boolean);
  const sectors = fillCatalog(sectorRows, MARKET_TERRAIN_SECTORS, benchmark.returnPct, data, payloadStatus);
  const themes = themeRows.length
    ? fillCatalog(
        themeRows,
        MARKET_TERRAIN_THEMES.filter((item) => themeRows.some((row) => row.ticker === item.ticker) || themeSource.length === 0),
        benchmark.returnPct,
        data,
        payloadStatus,
      ).concat(themeRows.filter((row) => !THEME_BY_TICKER.has(row.ticker)))
    : [];
  const uniqueThemes = [];
  const themeSeen = new Set();
  for (const row of themes) {
    if (themeSeen.has(row.ticker)) continue;
    themeSeen.add(row.ticker);
    uniqueThemes.push(row);
  }
  const scale = altitudeScale(data, horizon);
  const window = isPlainObject(block.window) ? block.window : isPlainObject(data.window) ? data.window : {};
  const breadthPayload = isPlainObject(block.breadth) ? block.breadth : isPlainObject(data.breadth) ? data.breadth : null;
  const dispersionPayload = isPlainObject(block.dispersion)
    ? block.dispersion
    : isPlainObject(data.dispersion)
      ? data.dispersion
      : null;
  const computedBreadth = breadthFrom(sectors);
  const computedDispersion = dispersionFrom(sectors);
  return {
    status,
    horizon,
    scale,
    asOf: measuredDate(data.as_of ?? data.checked_at),
    sessionDate: measuredDate(block.session_date ?? data.session_date ?? window.end ?? data.as_of),
    sessionStart: measuredDate(window.start ?? block.session_start ?? data.session_start ?? benchmark.startDate),
    sessionEnd: measuredDate(window.end ?? block.session_end ?? data.session_end ?? benchmark.endDate ?? data.session_date),
    priceOnly: data.price_only !== false,
    priceBasis: displayText(data.price_basis ?? data.price_field, "split_adjusted_close"),
    source: displayText(
      data.source?.name ?? data.source ?? data.market?.provenance?.source_id ?? data.provenance?.source,
      "",
    ),
    breadthBasis: displayText(breadthPayload?.basis, "simple_etf_return_pct"),
    benchmark,
    sectors,
    themes: uniqueThemes,
    breadth: {
      measured: measuredInteger(breadthPayload?.measured) ?? computedBreadth.measured,
      positive: measuredInteger(breadthPayload?.positive ?? breadthPayload?.up) ?? computedBreadth.positive,
      negative: measuredInteger(breadthPayload?.negative ?? breadthPayload?.down) ?? computedBreadth.negative,
      flat: measuredInteger(breadthPayload?.flat) ?? computedBreadth.flat,
      unknown: measuredInteger(breadthPayload?.unknown) ?? computedBreadth.unknown,
    },
    dispersion: {
      n: measuredInteger(dispersionPayload?.n) ?? computedDispersion.n,
      stdevPp:
        firstMeasured(dispersionPayload?.stdev_vs_spy_pp, dispersionPayload?.stdev_pp, dispersionPayload?.stdev) ??
        computedDispersion.stdevPp,
      rangePp: firstMeasured(dispersionPayload?.range_pp, dispersionPayload?.range) ?? computedDispersion.rangePp,
      maxTicker: measuredTicker(dispersionPayload?.max_ticker) || computedDispersion.maxTicker,
      minTicker: measuredTicker(dispersionPayload?.min_ticker) || computedDispersion.minTicker,
      maxPp: firstMeasured(dispersionPayload?.max_vs_spy_pp, dispersionPayload?.max_pp) ?? computedDispersion.maxPp,
      minPp: firstMeasured(dispersionPayload?.min_vs_spy_pp, dispersionPayload?.min_pp) ?? computedDispersion.minPp,
    },
    macro: readMacro(data),
    caveats: stringList(data.caveats).concat(STANDING_LIMITS),
    schemaId: displayText(data.schema_id, MARKET_TERRAIN_SCHEMA_ID),
  };
}

function parseShockInput(value) {
  if (value === null || value === undefined) return { entered: false, value: null };
  if (typeof value === "number") {
    return Number.isFinite(value) ? { entered: true, value } : { entered: false, value: null };
  }
  if (typeof value !== "string") return { entered: false, value: null };
  const raw = value.trim();
  if (!raw) return { entered: false, value: null };
  const number = measuredNumber(raw);
  return number == null ? { entered: false, value: null } : { entered: true, value: number };
}

/**
 * Hypothetical arithmetic stress matching core.market_terrain.apply_market_terrain_scenario.
 * hypothetical_return_pct = market_shock_pct + residual_pp.
 * Blank market shock stays blank. Unspecified residuals stay Unknown and are not filled with zero.
 */
export function applySandboxScenario(model, uiState = {}) {
  const market = parseShockInput(uiState.marketShock);
  const sectorShock = parseShockInput(uiState.sectorShock);
  const selected = measuredTicker(uiState.sandboxTicker ?? uiState.selectedTicker);
  if (!market.entered) {
    return {
      ready: false,
      marketShock: null,
      sectorShock: sectorShock.entered ? sectorShock.value : null,
      selectedTicker: selected,
      spyReturnPct: null,
      sectors: [],
      themes: [],
      note: "Enter a uniform market shock to compute the hypothetical arithmetic scenario. Blank is not a live zero.",
    };
  }
  const shockRow = (row) => {
    const residualEntered = sectorShock.entered && selected && row.ticker === selected;
    const residual = residualEntered ? sectorShock.value : null;
    const returnPct = residual == null ? null : market.value + residual;
    const relativePp = residual;
    return {
      ...row,
      measuredReturnPct: row.returnPct,
      measuredRelativePp: row.relativePp,
      returnPct,
      relativePp,
      hypothetical: true,
      residualPp: residual,
      reason: residual == null ? "residual_unspecified" : "",
      status: residual == null ? "unknown" : "ok",
      sectorShockApplied: residualEntered ? sectorShock.value : null,
    };
  };
  return {
    ready: true,
    marketShock: market.value,
    sectorShock: sectorShock.entered ? sectorShock.value : null,
    selectedTicker: selected,
    spyReturnPct: market.value,
    sectors: model.sectors.map(shockRow),
    themes: model.themes.map(shockRow),
    note: "HYPOTHETICAL arithmetic: return = market shock + residual. Unspecified residuals stay Unknown. Not a live print, not a forecast, not a trading decision, and not a portfolio allocation.",
  };
}

function filterRows(rows, uiState) {
  const family = MARKET_TERRAIN_FAMILIES.includes(uiState.family) ? uiState.family : "all";
  const sign = MARKET_TERRAIN_SIGN_FILTERS.includes(uiState.signFilter) ? uiState.signFilter : "all";
  return rows.filter((row) => {
    if (family !== "all" && row.family !== family) return false;
    if (sign === "all") return true;
    return measuredSign(row.relativePp) === sign;
  });
}

function visibleRows(model, uiState, sandbox) {
  const mode = MARKET_TERRAIN_MODES.includes(uiState.mode) ? uiState.mode : "measured";
  const sectors = mode === "sandbox" && sandbox.ready ? sandbox.sectors : model.sectors;
  const themes = mode === "sandbox" && sandbox.ready ? sandbox.themes : model.themes;
  const family = MARKET_TERRAIN_FAMILIES.includes(uiState.family) ? uiState.family : "all";
  let rows = [];
  if (family !== "theme") rows = rows.concat(sectors);
  if (family !== "sector") rows = rows.concat(themes);
  return filterRows(rows, { ...uiState, family: "all" });
}

function statusBanner(status) {
  if (status === "loading") return "Loading the dated sector ETF sample.";
  if (status === "error") return "The terrain payload failed. No substitute prices are shown.";
  if (status === "empty") return "No sector ETF sample is stored for this horizon.";
  if (status === "unavailable") return "Terrain data is unavailable.";
  if (status === "stale") return "The stored sample is stale. Measured values stay labeled stale.";
  if (status === "partial") return "Partial coverage. Missing sector ETFs stay Unknown.";
  if (status === "unknown") return "Terrain status is Unknown.";
  return "Measured price-only sample versus matched SPY. Not importance and not cause.";
}

function kpiHtml(label, value, hint) {
  return `<div class="mt-kpi"><dt>${escapeHtml(label)}</dt><dd><span class="mono-nums">${value}</span><p>${escapeHtml(hint)}</p></dd></div>`;
}

function flagHtml(status) {
  return `<span class="mt-flag" data-terrain-state="${escapeHtml(status)}">${escapeHtml(status)}</span>`;
}

function controlsHtml(uiState) {
  const horizon = horizonKey(uiState.horizon);
  const view = MARKET_TERRAIN_VIEWS.includes(uiState.view) ? uiState.view : "terrain";
  const mode = MARKET_TERRAIN_MODES.includes(uiState.mode) ? uiState.mode : "measured";
  const family = MARKET_TERRAIN_FAMILIES.includes(uiState.family) ? uiState.family : "all";
  const sign = MARKET_TERRAIN_SIGN_FILTERS.includes(uiState.signFilter) ? uiState.signFilter : "all";
  const horizonRadios = MARKET_TERRAIN_HORIZONS.map(
    (item) =>
      `<label class="mt-choice"><input type="radio" name="marketTerrainHorizon" value="${item}" data-mt-horizon="${item}"${
        horizon === item ? " checked" : ""
      } /> ${item} session${item === 1 ? "" : "s"}</label>`,
  ).join("");
  return `<form class="mt-controls" data-mt-controls>
    <fieldset>
      <legend>Horizon</legend>
      <div class="mt-choice-row" role="radiogroup" aria-label="Session horizon">${horizonRadios}</div>
    </fieldset>
    <label>Family
      <select name="family" data-mt-filter="family">
        <option value="all"${family === "all" ? " selected" : ""}>All families</option>
        <option value="sector"${family === "sector" ? " selected" : ""}>11 sector ETFs</option>
        <option value="theme"${family === "theme" ? " selected" : ""}>Theme proxies</option>
      </select>
    </label>
    <label>Relative sign
      <select name="signFilter" data-mt-filter="signFilter">
        <option value="all"${sign === "all" ? " selected" : ""}>All signs</option>
        <option value="positive"${sign === "positive" ? " selected" : ""}>Positive vs SPY</option>
        <option value="negative"${sign === "negative" ? " selected" : ""}>Negative vs SPY</option>
        <option value="flat"${sign === "flat" ? " selected" : ""}>Flat vs SPY</option>
        <option value="unknown"${sign === "unknown" ? " selected" : ""}>Unknown</option>
      </select>
    </label>
    <label>View
      <select name="view" data-mt-filter="view">
        <option value="terrain"${view === "terrain" ? " selected" : ""}>2.5D terrain</option>
        <option value="bars"${view === "bars" ? " selected" : ""}>2D diverging bars</option>
      </select>
    </label>
    <fieldset>
      <legend>Mode</legend>
      <div class="mt-choice-row" role="radiogroup" aria-label="Measured or sandbox mode">
        <label class="mt-choice"><input type="radio" name="marketTerrainMode" value="measured" data-mt-mode="measured"${
          mode === "measured" ? " checked" : ""
        } /> Measured sample</label>
        <label class="mt-choice"><input type="radio" name="marketTerrainMode" value="sandbox" data-mt-mode="sandbox"${
          mode === "sandbox" ? " checked" : ""
        } /> Hypothetical sandbox</label>
      </div>
    </fieldset>
  </form>`;
}

function isoPoint(x, y, z) {
  const ix = (x - y) * 0.866;
  const iy = (x + y) * 0.5 - z;
  return [ix, iy];
}

function expandBounds(bounds, point) {
  bounds.minX = Math.min(bounds.minX, point[0]);
  bounds.minY = Math.min(bounds.minY, point[1]);
  bounds.maxX = Math.max(bounds.maxX, point[0]);
  bounds.maxY = Math.max(bounds.maxY, point[1]);
}

function labelMetrics(ticker, relativePp) {
  const tickerText = String(ticker || "");
  const valueText = formatSignedPp(relativePp);
  const width = Math.max(tickerText.length * 7.4, valueText.length * 6.5, 28) + 8;
  return { width, height: 28, halfW: width / 2 };
}

function labelBox(x, y, metrics = { halfW: 22, height: 28 }) {
  return { minX: x - metrics.halfW, minY: y - 12, maxX: x + metrics.halfW, maxY: y + 16 };
}

function boxesOverlap(a, b) {
  return a.minX < b.maxX && a.maxX > b.minX && a.minY < b.maxY && a.maxY > b.minY;
}

function labelsCollide(a, b, minDistance = 16) {
  if (boxesOverlap(a, b)) return true;
  const ax = (a.minX + a.maxX) / 2;
  const ay = (a.minY + a.maxY) / 2;
  const bx = (b.minX + b.maxX) / 2;
  const by = (b.minY + b.maxY) / 2;
  return Math.hypot(ax - bx, ay - by) < minDistance;
}

const LABEL_NUDGES = Object.freeze([
  [0, 0],
  [0, -16],
  [0, 16],
  [-18, 0],
  [18, 0],
  [0, -32],
  [0, 32],
  [-18, -16],
  [18, -16],
  [-18, 16],
  [18, 16],
  [0, -48],
  [-28, -24],
  [28, -24],
  [-28, 24],
  [28, 24],
  [0, -64],
  [-36, 0],
  [36, 0],
]);

/** Project visible tiles and fit a viewBox to the actual isometric bounds. */
export function terrainLayout(rows, scalePp = MARKET_TERRAIN_ALTITUDE_SCALE_PP, selectedTicker = "") {
  const selected = measuredTicker(selectedTicker);
  const list = Array.isArray(rows) ? rows : [];
  const cols = 4;
  const tileW = 54;
  const tileD = 36;
  const gapX = 22;
  const gapY = 30;
  const maxH = 46;
  const tiles = list.map((row, index) => {
    const col = index % cols;
    const rank = Math.floor(index / cols);
    const geom = altitudeGeometry(row.relativePp, scalePp);
    const height = geom.measured ? geom.height * maxH : 0;
    const x = col * (tileW + gapX);
    const y = rank * (tileD + gapY);
    const z0 = 0;
    const z1 = height;
    const prism = prismPoints(x, y, tileW, tileD, Math.min(z0, z1), Math.max(z0, z1));
    const labelAt = isoPoint(x + tileW / 2, y + tileD / 2, Math.max(z1, 0) + 12);
    const metrics = labelMetrics(row.ticker, row.relativePp);
    return { row, geom, prism, labelAt, originLabelAt: labelAt.slice(), metrics, labelVisible: true, x, y, height };
  });
  const ranks = Math.max(1, Math.ceil(Math.max(list.length, 1) / cols));
  const gridW = cols * tileW + (cols - 1) * gapX;
  const gridD = ranks * tileD + (ranks - 1) * gapY;
  const plane = [
    isoPoint(-12, -12, 0),
    isoPoint(gridW + 12, -12, 0),
    isoPoint(gridW + 12, gridD + 12, 0),
    isoPoint(-12, gridD + 12, 0),
  ];
  const placedLabels = [];
  const order = tiles
    .map((tile, index) => ({ tile, index }))
    .sort((a, b) => {
      const aSel = selected && a.tile.row.ticker === selected ? 0 : 1;
      const bSel = selected && b.tile.row.ticker === selected ? 0 : 1;
      return aSel - bSel || a.index - b.index;
    });
  for (const { tile } of order) {
    const originX = tile.originLabelAt[0];
    const originY = tile.originLabelAt[1];
    let chosen = null;
    for (const [dx, dy] of LABEL_NUDGES) {
      const candidate = [originX + dx, originY + dy];
      const box = labelBox(candidate[0], candidate[1], tile.metrics);
      if (!placedLabels.some((other) => labelsCollide(box, other))) {
        chosen = candidate;
        tile.labelBox = box;
        break;
      }
    }
    if (chosen) {
      tile.labelAt = chosen;
      tile.labelVisible = true;
      placedLabels.push(tile.labelBox);
    } else {
      tile.labelAt = tile.originLabelAt.slice();
      tile.labelVisible = false;
      tile.labelBox = labelBox(tile.labelAt[0], tile.labelAt[1], tile.metrics);
    }
  }
  const hiddenLabelCount = tiles.filter((tile) => !tile.labelVisible).length;
  const bounds = { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity };
  for (const point of plane) expandBounds(bounds, point);
  for (const tile of tiles) {
    for (const point of [...tile.prism.top, ...tile.prism.left, ...tile.prism.right]) expandBounds(bounds, point);
    if (tile.labelVisible) {
      expandBounds(bounds, [tile.labelBox.minX, tile.labelBox.minY]);
      expandBounds(bounds, [tile.labelBox.maxX, tile.labelBox.maxY]);
    }
  }
  if (!Number.isFinite(bounds.minX)) {
    bounds.minX = -40;
    bounds.minY = -40;
    bounds.maxX = 40;
    bounds.maxY = 40;
  }
  const pad = 28;
  const viewX = bounds.minX - pad;
  const viewY = bounds.minY - pad - 28;
  const viewW = bounds.maxX - bounds.minX + pad * 2;
  const viewH = bounds.maxY - bounds.minY + pad * 2 + 28;
  return {
    tiles,
    plane,
    bounds,
    viewBox: { x: viewX, y: viewY, width: viewW, height: viewH },
    cols,
    hiddenLabelCount,
  };
}

function prismPoints(x, y, w, d, z0, z1) {
  const top = [
    isoPoint(x, y, z1),
    isoPoint(x + w, y, z1),
    isoPoint(x + w, y + d, z1),
    isoPoint(x, y + d, z1),
  ];
  const left = [isoPoint(x, y + d, z1), isoPoint(x + w, y + d, z1), isoPoint(x + w, y + d, z0), isoPoint(x, y + d, z0)];
  const right = [isoPoint(x + w, y, z1), isoPoint(x + w, y + d, z1), isoPoint(x + w, y + d, z0), isoPoint(x + w, y, z0)];
  return { top, left, right };
}

function pointsAttr(points) {
  return points.map((pair) => `${pair[0].toFixed(2)},${pair[1].toFixed(2)}`).join(" ");
}

function terrainSvg(rows, model, uiState, mode) {
  const selected = measuredTicker(uiState.selectedTicker);
  const layout = terrainLayout(rows, model.scale, selected);
  const hypo = mode === "sandbox";
  const returnLabel = hypo ? "Hypothetical" : "Actual";
  const tiles = layout.tiles
    .map((tile) => {
      const row = tile.row;
      const selectedAttr = selected === row.ticker ? "true" : "false";
      const title = `${row.ticker} ${row.name}. ${returnLabel} ${formatSignedPct(row.returnPct)}. Relative ${formatSignedPp(
        row.relativePp,
      )}. Status ${row.status}.`;
      return `<g class="mt-prism" data-mt-select="${escapeHtml(row.ticker)}" data-family="${escapeHtml(
        row.family,
      )}" data-sign="${escapeHtml(tile.geom.sign)}" data-status="${escapeHtml(row.status)}" data-selected="${selectedAttr}" data-mt-label="${
        tile.labelVisible ? "shown" : "hidden"
      }" tabindex="0" role="option" aria-selected="${selectedAttr}" aria-label="${escapeHtml(
        `${row.ticker} ${formatSignedPp(row.relativePp)}. ${title}`,
      )}">
        <title>${escapeHtml(title)}</title>
        <polygon class="mt-prism-left" points="${pointsAttr(tile.prism.left)}"></polygon>
        <polygon class="mt-prism-right" points="${pointsAttr(tile.prism.right)}"></polygon>
        <polygon class="mt-prism-top" data-ticker="${escapeHtml(row.ticker)}" points="${pointsAttr(tile.prism.top)}"></polygon>
        ${
          tile.labelVisible
            ? `<text class="mt-prism-label" x="${tile.labelAt[0].toFixed(2)}" y="${tile.labelAt[1].toFixed(
                2,
              )}" text-anchor="middle">${escapeHtml(row.ticker)}</text>
        <text class="mt-prism-value" x="${tile.labelAt[0].toFixed(2)}" y="${(tile.labelAt[1] + 12).toFixed(
          2,
        )}" text-anchor="middle">${escapeHtml(formatSignedPp(row.relativePp))}</text>`
            : ""
        }
      </g>`;
    })
    .join("");
  const vb = layout.viewBox;
  return `<div class="mt-chart-scroll" tabindex="0" aria-label="Terrain chart. Scroll horizontally if the map is wider than the panel.">
    <svg class="mt-terrain-svg" viewBox="${vb.x.toFixed(2)} ${vb.y.toFixed(2)} ${vb.width.toFixed(2)} ${vb.height.toFixed(
      2,
    )}" role="listbox" aria-label="Sector terrain versus SPY" focusable="false" data-mt-tile-count="${escapeHtml(
      String(rows.length),
    )}">
    <desc>Equal-footprint prisms. Height is matched SPY-relative return on a fixed symmetric ${escapeHtml(
      String(model.scale),
    )} pp scale. Color marks sector identity. This is not importance.</desc>
    <polygon class="mt-zero-plane" points="${pointsAttr(layout.plane)}"></polygon>
    <g class="mt-terrain-tiles">${tiles}</g>
    <text class="mt-scale-label" x="${(vb.x + 8).toFixed(2)}" y="${(vb.y + 16).toFixed(2)}">Fixed scale ±${escapeHtml(
      model.scale.toFixed(2),
    )} pp vs SPY</text>
    <text class="mt-scale-label" x="${(vb.x + 8).toFixed(2)}" y="${(vb.y + 32).toFixed(2)}">Zero plane = matched SPY</text>
  </svg>
  </div>${
    layout.hiddenLabelCount
      ? `<p class="mt-label-note">Some map labels are hidden to prevent overlap. Hidden labels are not missing data. Every sector remains in the bars and table, and each prism keeps its title.</p>`
      : ""
  }`;
}

function barsHtml(rows, model, uiState, extraClass = "") {
  const selected = measuredTicker(uiState.selectedTicker);
  const items = rows
    .map((row) => {
      const geom = altitudeGeometry(row.relativePp, model.scale);
      const width = geom.measured ? Math.abs(geom.height) * 50 : 0;
      const side = geom.sign === "negative" ? "neg" : geom.sign === "positive" ? "pos" : "flat";
      const selectedAttr = selected === row.ticker ? "true" : "false";
      return `<button type="button" class="mt-bar-tile" data-mt-select="${escapeHtml(row.ticker)}" data-family="${escapeHtml(
        row.family,
      )}" data-sign="${escapeHtml(geom.sign)}" data-status="${escapeHtml(row.status)}" data-selected="${selectedAttr}" aria-pressed="${selectedAttr}">
        <span class="mt-bar-id"><strong>${escapeHtml(row.ticker)}</strong> ${escapeHtml(row.name)}</span>
        <span class="mt-bar-track" aria-hidden="true">
          <span class="mt-bar-fill mt-bar-${side}" data-ticker="${escapeHtml(row.ticker)}" style="width:${width.toFixed(
            2,
          )}%"></span>
        </span>
        <span class="mt-bar-nums mono-nums">${escapeHtml(formatSignedPct(row.returnPct))} · ${escapeHtml(
          formatSignedPp(row.relativePp),
        )}</span>
        ${flagHtml(row.status)}
      </button>`;
    })
    .join("");
  return `<div class="mt-bars ${extraClass}" role="group" aria-label="Diverging sector bars versus SPY">${items}</div>`;
}

function detailHtml(row, model, sandbox, mode) {
  if (!row) {
    return `<aside class="mt-detail" aria-live="polite"><h3>Selected sample</h3><p>Select a sector ETF or theme proxy to read the dated price-only sample.</p></aside>`;
  }
  const geom = altitudeGeometry(row.relativePp, model.scale);
  const hypo = mode === "sandbox" && sandbox.ready;
  const returnLabel = hypo ? "Hypothetical return" : "Actual return";
  const relativeLabel = hypo ? "Hypothetical vs market" : "Relative vs SPY";
  const signLabel = hypo ? "Hypothetical sign" : "Measured sign";
  return `<aside class="mt-detail" aria-live="polite" data-mt-detail="${escapeHtml(row.ticker)}">
    <h3>${escapeHtml(row.ticker)} · ${escapeHtml(row.name)}</h3>
    <p>${flagHtml(row.status)} ${hypo ? '<span class="mt-flag" data-terrain-state="hypothetical">hypothetical</span>' : ""}</p>
    <dl class="mt-detail-grid">
      <div><dt>Family</dt><dd>${escapeHtml(row.family)}</dd></div>
      <div><dt>${returnLabel}</dt><dd class="mono-nums">${escapeHtml(formatSignedPct(row.returnPct))}</dd></div>
      <div><dt>${relativeLabel}</dt><dd class="mono-nums">${escapeHtml(formatSignedPp(row.relativePp))}</dd></div>
      <div><dt>${signLabel}</dt><dd>${escapeHtml(geom.sign)}</dd></div>
      <div><dt>Start date</dt><dd>${row.startDate ? clockHtml(row.startDate) : UNKNOWN}</dd></div>
      <div><dt>End date</dt><dd>${row.endDate ? clockHtml(row.endDate) : UNKNOWN}</dd></div>
      <div><dt>Start close</dt><dd class="mono-nums">${row.startClose == null ? UNKNOWN : escapeHtml(row.startClose.toFixed(4))}</dd></div>
      <div><dt>End close</dt><dd class="mono-nums">${row.endClose == null ? UNKNOWN : escapeHtml(row.endClose.toFixed(4))}</dd></div>
      <div><dt>Matched dates</dt><dd class="mono-nums">${escapeHtml(formatCount(row.nMatchedDates))}</dd></div>
      <div><dt>Horizon sessions</dt><dd class="mono-nums">${escapeHtml(formatCount(model.horizon))}</dd></div>
      <div><dt>Altitude clipped</dt><dd>${geom.clipped ? "yes, beyond fixed scale" : geom.measured ? "no" : UNKNOWN}</dd></div>
    </dl>
    <p class="mt-note">${escapeHtml(
      row.reason ||
        (hypo
          ? "Hypothetical arithmetic only. Not a live print, forecast, trading decision, or allocation."
          : "Dated price-only sample. Relative height is not importance or cause."),
    )}</p>
    <button type="button" class="mt-compare-add" data-mt-compare="${escapeHtml(row.ticker)}">Add to compare</button>
  </aside>`;
}

function compareHtml(rows, compareTickers, mode) {
  const hypo = mode === "sandbox";
  const actualHead = hypo ? "Hypothetical" : "Actual";
  const vsHead = hypo ? "Vs market" : "Vs SPY";
  const wanted = (Array.isArray(compareTickers) ? compareTickers : [])
    .map((item) => measuredTicker(item))
    .filter(Boolean);
  const selected = rows.filter((row) => wanted.includes(row.ticker));
  if (!selected.length) {
    return `<section class="mt-compare" aria-labelledby="mtCompareHeading"><h3 id="mtCompareHeading">Compare</h3><p>Add two or more selected samples to compare actual returns and SPY-relative percentage points.</p></section>`;
  }
  const body = selected
    .map(
      (row) => `<tr data-mt-select="${escapeHtml(row.ticker)}">
        <th scope="row">${escapeHtml(row.ticker)}</th>
        <td>${escapeHtml(row.name)}</td>
        <td class="mono-nums">${escapeHtml(formatSignedPct(row.returnPct))}</td>
        <td class="mono-nums">${escapeHtml(formatSignedPp(row.relativePp))}</td>
        <td>${escapeHtml(measuredSign(row.relativePp))}</td>
        <td>${row.startDate ? escapeHtml(row.startDate) : UNKNOWN} → ${row.endDate ? escapeHtml(row.endDate) : UNKNOWN}</td>
        <td>${flagHtml(row.status)}</td>
      </tr>`,
    )
    .join("");
  return `<section class="mt-compare" aria-labelledby="mtCompareHeading">
    <h3 id="mtCompareHeading">Compare</h3>
    <div class="mt-table-wrap" tabindex="0">
      <table class="mt-table">
        <caption>Selected samples. ${hypo ? "Hypothetical" : "Actual"} return is percent. Relative versus ${
          hypo ? "the hypothetical market" : "SPY"
        } is percentage points.</caption>
        <thead><tr><th scope="col">Ticker</th><th scope="col">Name</th><th scope="col">${actualHead}</th><th scope="col">${vsHead}</th><th scope="col">Sign</th><th scope="col">Dates</th><th scope="col">Status</th></tr></thead>
        <tbody>${body}</tbody>
      </table>
    </div>
  </section>`;
}

function tableHtml(rows, uiState) {
  const selected = measuredTicker(uiState.selectedTicker);
  const hypo = uiState.mode === "sandbox";
  const actualHead = hypo ? "Hypothetical" : "Actual";
  const vsHead = hypo ? "Vs market" : "Vs SPY";
  const signHead = hypo ? "Hypothetical sign" : "Measured sign";
  const body = rows
    .map((row) => {
      const current = selected === row.ticker ? "true" : "false";
      return `<tr data-mt-select="${escapeHtml(row.ticker)}" data-selected="${current}" tabindex="0">
        <th scope="row">${escapeHtml(row.ticker)}</th>
        <td>${escapeHtml(row.name)}</td>
        <td>${escapeHtml(row.family)}</td>
        <td class="mono-nums">${escapeHtml(formatSignedPct(row.returnPct))}</td>
        <td class="mono-nums">${escapeHtml(formatSignedPp(row.relativePp))}</td>
        <td>${escapeHtml(measuredSign(row.relativePp))}</td>
        <td>${row.startDate ? escapeHtml(row.startDate) : UNKNOWN}</td>
        <td>${row.endDate ? escapeHtml(row.endDate) : UNKNOWN}</td>
        <td>${flagHtml(row.status)}</td>
      </tr>`;
    })
    .join("");
  return `<section class="mt-table-section" aria-labelledby="mtTableHeading">
    <h3 id="mtTableHeading">Dated sample table</h3>
    <div class="mt-table-wrap" tabindex="0">
      <table class="mt-table">
        <caption>${
          hypo
            ? "Hypothetical arithmetic scenario. Unspecified residuals stay Unknown. Not a forecast."
            : "Exact dated price-only closes. Missing numbers stay Unknown. Zero stays zero."
        }</caption>
        <thead><tr><th scope="col">Ticker</th><th scope="col">Name</th><th scope="col">Family</th><th scope="col">${actualHead}</th><th scope="col">${vsHead}</th><th scope="col">${signHead}</th><th scope="col">Start</th><th scope="col">End</th><th scope="col">Status</th></tr></thead>
        <tbody>${body || `<tr><td colspan="9">No rows match the current filters.</td></tr>`}</tbody>
      </table>
    </div>
  </section>`;
}

function macroHtml(rows) {
  const items = rows
    .map((row) => {
      const value =
        row.value == null
          ? UNKNOWN
          : `${row.value}${row.unit ? ` ${row.unit}` : ""}`;
      return `<li class="mt-macro-item" data-terrain-state="${escapeHtml(row.status)}">
        <strong>${escapeHtml(row.id)}</strong>
        <span>${escapeHtml(row.label)}</span>
        <span class="mono-nums">${escapeHtml(row.status === "unavailable" || row.status === "unknown" ? "Unavailable" : value)}</span>
        <span>${row.asOf ? clockHtml(row.asOf) : ""}</span>
        <span class="mt-note">${escapeHtml(row.reason || (row.status === "unavailable" ? "Unavailable" : row.source || ""))}</span>
      </li>`;
    })
    .join("");
  return `<section class="mt-macro" aria-labelledby="mtMacroHeading">
    <h3 id="mtMacroHeading">Macro evidence</h3>
    <p class="mt-note">Only stored source fields are shown. Missing USO, GLD, rates, and related proxies stay Unavailable.</p>
    <ul class="mt-macro-list">${items}</ul>
  </section>`;
}

function sandboxHtml(uiState, sandbox, model) {
  const marketShock = typeof uiState.marketShock === "string" || typeof uiState.marketShock === "number" ? String(uiState.marketShock) : "";
  const sectorShock = typeof uiState.sectorShock === "string" || typeof uiState.sectorShock === "number" ? String(uiState.sectorShock) : "";
  const selected = measuredTicker(uiState.sandboxTicker ?? uiState.selectedTicker);
  const options = ['<option value="">No sector selected</option>']
    .concat(
      model.sectors.concat(model.themes).map((row) => {
        const sel = selected === row.ticker ? " selected" : "";
        return `<option value="${escapeHtml(row.ticker)}"${sel}>${escapeHtml(row.ticker)} · ${escapeHtml(row.name)}</option>`;
      }),
    )
    .join("");
  return `<section class="mt-sandbox" aria-labelledby="mtSandboxHeading" data-mt-sandbox="${sandbox.ready ? "ready" : "idle"}">
    <h3 id="mtSandboxHeading">Hypothetical sandbox</h3>
    <p class="mt-sandbox-banner">SANDBOX · hypothetical arithmetic stress · not live · not a forecast · not a trading decision · not a portfolio allocation</p>
    <form class="mt-sandbox-form" data-mt-sandbox-form>
      <label>Uniform market shock, percent
        <input type="text" inputmode="decimal" name="marketShock" data-mt-sandbox-field="marketShock" value="${escapeHtml(
          marketShock,
        )}" autocomplete="off" placeholder="Enter shock" />
      </label>
      <label>Selected sector
        <select name="sandboxTicker" data-mt-sandbox-field="sandboxTicker">${options}</select>
      </label>
      <label>Optional selected-sector relative shock, percentage points
        <input type="text" inputmode="decimal" name="sectorShock" data-mt-sandbox-field="sectorShock" value="${escapeHtml(
          sectorShock,
        )}" autocomplete="off" placeholder="Optional" />
      </label>
      <button type="submit">Apply hypothetical arithmetic</button>
    </form>
    <p class="mt-note">${escapeHtml(sandbox.note)}</p>
    ${
      sandbox.ready
        ? `<p class="mono-nums">Hypothetical market ${escapeHtml(formatSignedPct(sandbox.spyReturnPct))} from entered shock ${escapeHtml(
            formatSignedPct(sandbox.marketShock),
          )}. Formula: hypothetical return = market shock + residual. Unspecified residuals stay Unknown.</p>`
        : ""
    }
  </section>`;
}

function exportHtml() {
  return `<div class="mt-export">
    <button type="button" data-mt-export="measured">Export measured JSON</button>
    <button type="button" data-mt-export="hypothetical">Export hypothetical JSON</button>
  </div>`;
}

export function buildMarketTerrainExport(payload, uiState = {}) {
  const model = normalizeMarketTerrain(payload, uiState);
  const sandbox = applySandboxScenario(model, uiState);
  const kind = uiState.exportKind === "hypothetical" ? "hypothetical" : "measured";
  if (kind === "hypothetical") {
    return {
      kind: "hypothetical",
      schema_id: MARKET_TERRAIN_SCHEMA_ID,
      label: "HYPOTHETICAL arithmetic stress. Not live. Not a forecast. Not a trading decision. Not a portfolio allocation.",
      horizon_sessions: model.horizon,
      formula: "hypothetical_return_pct = market_shock_pct + residual_pp",
      market_shock_pct: sandbox.marketShock,
      residual_pp: sandbox.sectorShock,
      selected_ticker: sandbox.selectedTicker || null,
      ready: sandbox.ready,
      hypothetical_market_pct: sandbox.spyReturnPct,
      sectors: sandbox.sectors.map((row) => ({
        ticker: row.ticker,
        residual_pp: row.residualPp ?? null,
        hypothetical_return_pct: row.returnPct,
        hypothetical_vs_market_pp: row.relativePp,
        measured_return_pct: row.measuredReturnPct ?? null,
        measured_relative_pp: row.measuredRelativePp ?? null,
        reason: row.reason || null,
      })),
    };
  }
  return {
    kind: "measured",
    schema_id: model.schemaId,
    label: "Measured dated price-only sample versus matched SPY. Not importance. Not cause.",
    status: model.status,
    as_of: model.asOf || null,
    horizon_sessions: model.horizon,
    altitude_scale_pp: model.scale,
    price_only: model.priceOnly,
    price_basis: model.priceBasis,
    benchmark: {
      ticker: model.benchmark.ticker,
      return_pct: model.benchmark.returnPct,
      start_date: model.benchmark.startDate || null,
      end_date: model.benchmark.endDate || null,
    },
    sectors: model.sectors.map((row) => ({
      ticker: row.ticker,
      return_pct: row.returnPct,
      relative_pp: row.relativePp,
      start_date: row.startDate || null,
      end_date: row.endDate || null,
      status: row.status,
    })),
    themes: model.themes.map((row) => ({
      ticker: row.ticker,
      return_pct: row.returnPct,
      relative_pp: row.relativePp,
      status: row.status,
    })),
    breadth: model.breadth,
    dispersion: model.dispersion,
    macro: model.macro.map((row) => ({
      id: row.id,
      status: row.status,
      value: row.value,
      reason: row.reason || null,
    })),
  };
}

/**
 * Pure renderer. Missing numbers stay Unknown. Zero stays zero.
 */
export function marketTerrainHtml(payload, uiState = {}) {
  const model = normalizeMarketTerrain(payload, uiState);
  const sandbox = applySandboxScenario(model, uiState);
  const mode = MARKET_TERRAIN_MODES.includes(uiState.mode) ? uiState.mode : "measured";
  const view = MARKET_TERRAIN_VIEWS.includes(uiState.view) ? uiState.view : "terrain";
  const rows = visibleRows(model, uiState, sandbox);
  const selectedTicker = measuredTicker(uiState.selectedTicker);
  const detailSource =
    mode === "sandbox" && sandbox.ready ? sandbox.sectors.concat(sandbox.themes) : model.sectors.concat(model.themes);
  const selected = rows.find((row) => row.ticker === selectedTicker) || detailSource.find((row) => row.ticker === selectedTicker) || null;
  const spyReturn = mode === "sandbox" && sandbox.ready ? sandbox.spyReturnPct : model.benchmark.returnPct;
  const chart =
    view === "bars"
      ? barsHtml(rows, model, uiState)
      : `${terrainSvg(rows, model, uiState, mode)}<p class="mt-mobile-note">Narrow screens show diverging bars instead of the terrain map.</p>${barsHtml(
          rows,
          model,
          uiState,
          "mt-bars-fallback",
        )}`;
  return `<div class="market-terrain term-card" data-mt-status="${escapeHtml(model.status)}" data-mt-mode="${escapeHtml(
    mode,
  )}" data-mt-view="${escapeHtml(view)}" data-mt-horizon="${escapeHtml(String(model.horizon))}">
    <header class="mt-hero">
      <p class="mt-kicker">APEX Market Terrain</p>
      <h2>${html(MARKET_TERRAIN_HEADING)}</h2>
      <p class="mt-lead">Eleven equal sector ETF families, optional theme proxies, and a fixed symmetric altitude scale of matched SPY-relative return in percentage points. Height is the dated price-only sample, not importance and not cause.</p>
      <p class="mt-banner" data-terrain-state="${escapeHtml(model.status)}">${escapeHtml(statusBanner(model.status))}</p>
      <p class="mt-meta">As of ${clockHtml(model.asOf)} · session ${clockHtml(model.sessionDate)} · window ${
        model.sessionStart ? clockHtml(model.sessionStart) : UNKNOWN
      } → ${model.sessionEnd ? clockHtml(model.sessionEnd) : UNKNOWN} · ${escapeHtml(String(model.horizon))} session horizon · ${
        model.priceOnly ? "price-only" : UNKNOWN
      } · ${html(model.priceBasis)} · source ${html(model.source)}</p>
    </header>
    ${controlsHtml({ ...uiState, horizon: model.horizon })}
    <dl class="mt-kpis">
      ${kpiHtml(
        mode === "sandbox" ? "Hypothetical market" : "SPY actual",
        `<span class="mono-nums">${escapeHtml(formatSignedPct(spyReturn))}</span>`,
        mode === "sandbox" ? "Entered market shock, not a live print" : "Matched benchmark return",
      )}
      ${kpiHtml(
        mode === "sandbox" ? "Historical measured baseline breadth up" : "Breadth up",
        escapeHtml(formatCount(model.breadth.positive)),
        `${formatCount(model.breadth.measured)} measured · ${html(model.breadthBasis, "simple ETF return")}${
          mode === "sandbox" ? " · historical measured baseline, not the scenario" : ""
        }`,
      )}
      ${kpiHtml(
        mode === "sandbox" ? "Historical measured baseline breadth down" : "Breadth down",
        escapeHtml(formatCount(model.breadth.negative)),
        `${formatCount(model.breadth.unknown)} unknown${mode === "sandbox" ? " · historical measured baseline" : ""}`,
      )}
      ${kpiHtml(
        mode === "sandbox" ? "Historical measured baseline dispersion range" : "Dispersion range",
        escapeHtml(formatSignedPp(model.dispersion.rangePp)),
        `${html(model.dispersion.maxTicker, "—")} to ${html(model.dispersion.minTicker, "—")}${
          mode === "sandbox" ? " · historical measured baseline" : ""
        }`,
      )}
      ${kpiHtml(
        mode === "sandbox" ? "Historical measured baseline dispersion stdev" : "Dispersion stdev",
        escapeHtml(formatSignedPp(model.dispersion.stdevPp)),
        mode === "sandbox" ? "Historical measured baseline, not the scenario" : "Sample stdev of relative pp",
      )}
      ${kpiHtml("Scale", `±${escapeHtml(model.scale.toFixed(2))} pp`, "Fixed symmetric altitude")}
    </dl>
    ${mode === "sandbox" ? sandboxHtml(uiState, sandbox, model) : ""}
    <div class="mt-stage">
      <figure class="mt-chart">
        <figcaption>${
          mode === "sandbox"
            ? "Hypothetical terrain. Labels are arithmetic stress, not live prints."
            : "Measured terrain. Equal sector footprints. Color is identity. Height is relative pp versus SPY."
        }</figcaption>
        ${chart}
      </figure>
      ${detailHtml(selected, model, sandbox, mode)}
    </div>
    ${compareHtml(mode === "sandbox" && sandbox.ready ? sandbox.sectors.concat(sandbox.themes) : model.sectors.concat(model.themes), uiState.compareTickers, mode === "sandbox" && sandbox.ready ? "sandbox" : "measured")}
    ${tableHtml(rows, { ...uiState, mode: mode === "sandbox" && sandbox.ready ? "sandbox" : "measured" })}
    ${macroHtml(model.macro)}
    ${exportHtml()}
    <section class="mt-limits" aria-labelledby="mtLimitsHeading">
      <h3 id="mtLimitsHeading">Limits</h3>
      <ul>${model.caveats.map((item) => `<li>${html(item)}</li>`).join("")}</ul>
    </section>
  </div>`;
}

function closestAttr(node, attr) {
  if (!node || typeof node.closest !== "function") return null;
  return node.closest(`[${attr}]`);
}

function readControls(root) {
  const form = root.querySelector?.("[data-mt-controls]");
  if (!form) return {};
  const horizon = form.querySelector?.("[name='marketTerrainHorizon']:checked")?.value;
  const mode = form.querySelector?.("[name='marketTerrainMode']:checked")?.value;
  return {
    horizon: horizonKey(horizon),
    family: form.querySelector?.("[data-mt-filter='family']")?.value || "all",
    signFilter: form.querySelector?.("[data-mt-filter='signFilter']")?.value || "all",
    view: form.querySelector?.("[data-mt-filter='view']")?.value || "terrain",
    mode: MARKET_TERRAIN_MODES.includes(mode) ? mode : "measured",
  };
}

function readSandbox(root) {
  const form = root.querySelector?.("[data-mt-sandbox-form]");
  if (!form) return {};
  return {
    marketShock: form.querySelector?.("[data-mt-sandbox-field='marketShock']")?.value ?? "",
    sectorShock: form.querySelector?.("[data-mt-sandbox-field='sectorShock']")?.value ?? "",
    sandboxTicker: form.querySelector?.("[data-mt-sandbox-field='sandboxTicker']")?.value ?? "",
  };
}

/**
 * Bind native controls. Handlers are optional. The binder never fetches and never invents prices.
 * Export goes only through handlers.onExport(kind, json).
 */
export function bindMarketTerrain(root, handlers = {}) {
  if (!root || typeof root.addEventListener !== "function") return () => {};
  if (typeof root._marketTerrainUnbind === "function") root._marketTerrainUnbind();

  const emitFilter = () => {
    handlers.onFilterChange?.(readControls(root));
  };

  const onChange = (event) => {
    if (closestAttr(event.target, "data-mt-controls") || event.target?.name === "marketTerrainHorizon" || event.target?.name === "marketTerrainMode") {
      if (event.target?.name === "marketTerrainHorizon") {
        handlers.onHorizonChange?.(horizonKey(event.target.value));
      }
      if (event.target?.name === "marketTerrainMode") {
        handlers.onModeChange?.(event.target.value);
      }
      emitFilter();
    }
    if (closestAttr(event.target, "data-mt-sandbox-form")) {
      handlers.onSandboxChange?.(readSandbox(root));
    }
  };

  const onInput = (event) => {
    if (closestAttr(event.target, "data-mt-sandbox-form")) {
      handlers.onSandboxChange?.(readSandbox(root));
    }
  };

  const onClick = (event) => {
    const select = closestAttr(event.target, "data-mt-select");
    if (select) {
      handlers.onSelectTicker?.(select.getAttribute("data-mt-select"));
      return;
    }
    const compare = closestAttr(event.target, "data-mt-compare");
    if (compare) {
      handlers.onCompareToggle?.(compare.getAttribute("data-mt-compare"));
      return;
    }
    const exportBtn = closestAttr(event.target, "data-mt-export");
    if (exportBtn) {
      const kind = exportBtn.getAttribute("data-mt-export") === "hypothetical" ? "hypothetical" : "measured";
      handlers.onExport?.(kind);
    }
  };

  const onSubmit = (event) => {
    const form = event.target;
    if (!form || form.getAttribute?.("data-mt-sandbox-form") == null) return;
    event.preventDefault?.();
    handlers.onSandboxApply?.(readSandbox(root));
  };

  const onKey = (event) => {
    const key = event.key;
    const tile = closestAttr(event.target, "data-mt-select");
    if (!tile) return;
    if (key === "Enter" || key === " ") {
      handlers.onSelectTicker?.(tile.getAttribute("data-mt-select"));
      event.preventDefault?.();
      return;
    }
    if (key !== "ArrowRight" && key !== "ArrowLeft" && key !== "ArrowDown" && key !== "ArrowUp" && key !== "Home" && key !== "End") {
      return;
    }
    const group = [...(root.querySelectorAll?.("[data-mt-select][role='option'], .mt-bar-tile[data-mt-select], tr[data-mt-select]") || [])];
    const options = group.filter((node) => node.getAttribute?.("role") === "option" || node.classList?.contains("mt-bar-tile"));
    const list = options.length ? options : group;
    if (!list.length) return;
    const index = list.indexOf(tile);
    let next = index < 0 ? 0 : index;
    if (key === "ArrowRight" || key === "ArrowDown") next = (next + 1) % list.length;
    if (key === "ArrowLeft" || key === "ArrowUp") next = (next - 1 + list.length) % list.length;
    if (key === "Home") next = 0;
    if (key === "End") next = list.length - 1;
    list[next]?.focus?.();
    handlers.onSelectTicker?.(list[next]?.getAttribute?.("data-mt-select"));
    event.preventDefault?.();
  };

  root.addEventListener("change", onChange);
  root.addEventListener("input", onInput);
  root.addEventListener("click", onClick);
  root.addEventListener("submit", onSubmit);
  root.addEventListener("keydown", onKey);
  const unbind = () => {
    root.removeEventListener?.("change", onChange);
    root.removeEventListener?.("input", onInput);
    root.removeEventListener?.("click", onClick);
    root.removeEventListener?.("submit", onSubmit);
    root.removeEventListener?.("keydown", onKey);
    if (root._marketTerrainUnbind === unbind) root._marketTerrainUnbind = null;
  };
  root._marketTerrainUnbind = unbind;
  return unbind;
}
