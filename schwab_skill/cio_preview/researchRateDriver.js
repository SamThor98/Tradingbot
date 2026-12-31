/**
 * Pure Treasury yield-change driver renderer.
 * No fetch. Not TLT. Unknown stays Unknown. No causal, predictive, or alpha claim.
 * Measured display requires exact reviewed pins, not a caller authorized flag.
 */

const SCHEMA_ID = "research_rate_driver_v1";
const FIXED_AS_OF = "2026-12-29";
const WINDOW_START = "2026-09-01";
const WINDOW_END = "2026-12-29";
const SOURCE_CLOCK = "2026-12-30T03:36:54.940318Z";
const PAIR_SHA = "9f32722d65d02b8f4147294fa545e8208b7e59875be4f731876508c64867a622";
const MODEL = "stock_return_pct = intercept + spy_return_pct + dgs10_change_bp";
const FRED_SHA = "015e86dde480d11c47e969556da4707e626f0f81b47e75a96b80008bc17b6531";
const FRED_BYTES = 1363;
const META_SHA = "3138a78f0c034c40c6d36ace6526d676acf890c75047a3ed7cbb4fc5a73f9285";
const META_BYTES = 5647;
const CAL_SHA = "7c274411714d4e448908d3200e4d0ccf429eb27946003166accf4f96bbebe9de";
const CAL_BYTES = 1977;
const README_SHA = "0d572187ccce545c74ce456843af5f261403c48e27a4f1e52c4dc06b45a8be4a";
const README_BYTES = 1438;
const BUILD_SHA = "7c0b40a3f63b1b5c0907a4d99690af0bbe2d3885ad5c6946583b0232baef0c7d";
const BUILD_BYTES = 7293;
const FLAG_SHA = "f743bdee9a8f4ac13b4775e98e2ca621779a9f9ebfc43e47776337655eb200b9";
const FLAG_BYTES = 277;
const CIK_SHA = "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953";
const CIK_BYTES = 246697;
const NAMES = Object.freeze(["AAPL", "NVDA", "CVX", "CAT", "WMT"]);
const MISSING = Object.freeze(["2026-10-12", "2026-11-11", "2026-12-29"]);
const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const CLOCK_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$/;
const SHA_RE = /^[0-9a-f]{64}$/;
const ABS_PATH_RE = /(?:[A-Za-z]:[\\/]|\\\\|\/(?:Users|home|tmp|var|opt|TradingBot)\/)/i;
const ZERO_SHA = "0".repeat(64);

const PINNED_CIK = Object.freeze({
  AAPL: "0000320193",
  NVDA: "0001045810",
  CVX: "0000093410",
  CAT: "0000018230",
  WMT: "0000104169",
});
const PINNED_PRICES = Object.freeze({
  AAPL: Object.freeze({ sha256: "314922553aa73c3bc084f4342b89ba8724b08ff634d6d092586c791b1c527f93", bytes: 248554, relpath: "eod/AAPL.parquet" }),
  NVDA: Object.freeze({ sha256: "8b2f2c10db9651d4e7f20621cb6bd7ed7f2bf825d9e472180572d2cd2291d4d7", bytes: 231807, relpath: "eod/NVDA.parquet" }),
  CVX: Object.freeze({ sha256: "e1a734e06668c323ec7d6ad64752633d630a955d846b8966743df37e77c40cb7", bytes: 174602, relpath: "eod/CVX.parquet" }),
  CAT: Object.freeze({ sha256: "c9ccbb878df2b90307e639df36fff903357505de39c18540d0e07c5a346ceaa8", bytes: 188439, relpath: "eod/CAT.parquet" }),
  WMT: Object.freeze({ sha256: "c853356e138cb868644aa8ec2a33c897f314da5ee0ce1a56506afa3e3159c01f", bytes: 231606, relpath: "eod/WMT.parquet" }),
  SPY: Object.freeze({ sha256: "f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94", bytes: 184996, relpath: "eod_extra/SPY.parquet" }),
});
const PINNED_METRICS = Object.freeze({
  AAPL: Object.freeze({
    beta_per_bp: -0.041383938706588505,
    ci95_low_per_bp: -0.0940769968736162,
    ci95_high_per_bp: 0.0113091194604392,
    beta_per_10bp: -0.4138393870658851,
    ci95_low_per_10bp: -0.940769968736162,
    ci95_high_per_10bp: 0.113091194604392,
  }),
  NVDA: Object.freeze({
    beta_per_bp: 0.04075531622091721,
    ci95_low_per_bp: -0.09985088074947324,
    ci95_high_per_bp: 0.18136151319130767,
    beta_per_10bp: 0.4075531622091721,
    ci95_low_per_10bp: -0.9985088074947324,
    ci95_high_per_10bp: 1.8136151319130767,
  }),
  CVX: Object.freeze({
    beta_per_bp: 0.0677226026167362,
    ci95_low_per_bp: -0.0025761018519231266,
    ci95_high_per_bp: 0.1380213070853955,
    beta_per_10bp: 0.6772260261673619,
    ci95_low_per_10bp: -0.025761018519231266,
    ci95_high_per_10bp: 1.380213070853955,
  }),
  CAT: Object.freeze({
    beta_per_bp: 0.08668367950117413,
    ci95_low_per_bp: 0.0003281047672928916,
    ci95_high_per_bp: 0.17303925423505537,
    beta_per_10bp: 0.8668367950117413,
    ci95_low_per_10bp: 0.003281047672928916,
    ci95_high_per_10bp: 1.7303925423505537,
  }),
  WMT: Object.freeze({
    beta_per_bp: -0.10320759677352079,
    ci95_low_per_bp: -0.15987010045611327,
    ci95_high_per_bp: -0.04654509309092831,
    beta_per_10bp: -1.0320759677352078,
    ci95_low_per_10bp: -1.5987010045611327,
    ci95_high_per_10bp: -0.4654509309092831,
  }),
});

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function realDate(value) {
  if (typeof value !== "string") return "";
  const match = DATE_RE.exec(value);
  if (!match) return "";
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const stamp = new Date(Date.UTC(year, month - 1, day));
  if (stamp.getUTCFullYear() !== year || stamp.getUTCMonth() !== month - 1 || stamp.getUTCDate() !== day) return "";
  return value;
}

function finiteNumber(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function exactNumber(actual, expected) {
  return finiteNumber(actual) != null && actual === expected;
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function safeText(value, fallback = "Unknown") {
  if (value === null || value === undefined) return fallback;
  const text = String(value);
  if (!text.trim() || ABS_PATH_RE.test(text)) return fallback;
  return text;
}

function signed(value, digits = 6) {
  const number = finiteNumber(value);
  if (number == null) return "Unknown";
  const text = number.toFixed(digits);
  return number > 0 ? `+${text}` : text;
}

function pinOk(row, sha, bytes) {
  return isPlainObject(row) && row.sha256 === sha && row.bytes === bytes && row.sha256 !== ZERO_SHA;
}

function closedHtml(reason) {
  return `<article class="rrd-root" data-rate-driver-status="unknown">
    <h3>Treasury yield-change driver</h3>
    <p class="rrd-unknown">Unknown</p>
    <p class="rrd-muted">${escapeHtml(safeText(reason, "Rate-driver evidence is unavailable."))}</p>
    <p class="rrd-muted">DGS10 only. Not TLT. Missing stays missing. No promotion.</p>
  </article>`;
}

function sourcesOk(sources) {
  if (!isPlainObject(sources)) return false;
  if (!pinOk(sources.fred_csv, FRED_SHA, FRED_BYTES) || sources.fred_csv.series !== "DGS10") return false;
  if (!pinOk(sources.fred_metadata, META_SHA, META_BYTES)) return false;
  if (!pinOk(sources.calendar, CAL_SHA, CAL_BYTES)) return false;
  if (!pinOk(sources.compact_readme, README_SHA, README_BYTES)) return false;
  if (!pinOk(sources.compact_build_summary, BUILD_SHA, BUILD_BYTES)) return false;
  if (!pinOk(sources.flagged, FLAG_SHA, FLAG_BYTES)) return false;
  if (!pinOk(sources.cik_map, CIK_SHA, CIK_BYTES)) return false;
  const prices = sources.prices;
  if (!isPlainObject(prices)) return false;
  for (const ticker of [...NAMES, "SPY"]) {
    const row = prices[ticker];
    const pin = PINNED_PRICES[ticker];
    if (!isPlainObject(row) || row.sha256 !== pin.sha256 || row.bytes !== pin.bytes || row.relpath !== pin.relpath) {
      return false;
    }
    if (row.sha256 === ZERO_SHA) return false;
  }
  return true;
}

export function validateRateDriverPayload(payload) {
  if (!isPlainObject(payload)) return { ok: false, reason: "payload_not_object" };
  if (payload.schema_id !== SCHEMA_ID) return { ok: false, reason: "schema_mismatch" };
  if (payload.authorized !== true) return { ok: false, reason: "unauthorized" };
  if (payload.promotion !== false || payload.tlt_proxy !== false) return { ok: false, reason: "claim_or_proxy" };
  if (payload.causal_claim !== false || payload.predictive_claim !== false || payload.alpha_claim !== false) {
    return { ok: false, reason: "forbidden_claim" };
  }
  if (payload.hac !== false || payload.multiple_test_adjusted !== false) return { ok: false, reason: "interval_claim" };
  if (payload.interval !== "ordinary_95_t") return { ok: false, reason: "interval_mismatch" };
  if (payload.forward_fill !== false) return { ok: false, reason: "forward_fill" };
  if (payload.driver !== "DGS10") return { ok: false, reason: "driver_not_dgs10" };
  if (payload.model !== MODEL) return { ok: false, reason: "model_mismatch" };
  if (payload.price_basis !== "split_adjusted_close" || payload.price_field !== "close") {
    return { ok: false, reason: "basis_mismatch" };
  }
  if (payload.source_clock_kind !== "latest_vintage_non_pit") return { ok: false, reason: "pit_clock" };
  if (payload.status !== "ok") return { ok: false, reason: safeText(payload.reason, "unavailable") };
  if (payload.as_of !== FIXED_AS_OF || payload.window_start !== WINDOW_START || payload.window_end !== WINDOW_END) {
    return { ok: false, reason: "window_mismatch" };
  }
  if (payload.source_clock !== SOURCE_CLOCK || !CLOCK_RE.test(String(payload.source_clock || ""))) {
    return { ok: false, reason: "source_clock_mismatch" };
  }
  if (payload.pair_end_sha256 !== PAIR_SHA || !SHA_RE.test(String(payload.pair_end_sha256 || ""))) {
    return { ok: false, reason: "pair_sha_mismatch" };
  }
  if (payload.n !== 77 || payload.rank !== 3 || payload.df !== 74) return { ok: false, reason: "sample_mismatch" };
  if (payload.official_sessions !== 83 || payload.numeric_yields !== 80) return { ok: false, reason: "coverage_mismatch" };
  const coverage = payload.etf_coverage_unchanged;
  if (!isPlainObject(coverage) || coverage.allowlist_present !== 22 || coverage.allowlist_requested !== 28) {
    return { ok: false, reason: "etf_coverage_mismatch" };
  }
  if (!sourcesOk(payload.sources)) return { ok: false, reason: "source_pin_mismatch" };
  if (!Array.isArray(payload.missing_yield_dates) || payload.missing_yield_dates.length !== 3) {
    return { ok: false, reason: "missing_dates_shape" };
  }
  for (let i = 0; i < MISSING.length; i += 1) {
    if (payload.missing_yield_dates[i] !== MISSING[i] || !realDate(payload.missing_yield_dates[i])) {
      return { ok: false, reason: "missing_dates_mismatch" };
    }
  }
  if (!Array.isArray(payload.names) || payload.names.length !== NAMES.length) {
    return { ok: false, reason: "names_shape" };
  }
  for (let i = 0; i < NAMES.length; i += 1) {
    const row = payload.names[i];
    const ticker = NAMES[i];
    const pinned = PINNED_METRICS[ticker];
    if (!isPlainObject(row) || row.ticker !== ticker || row.status !== "measured") {
      return { ok: false, reason: "name_row_invalid" };
    }
    if (row.cik !== PINNED_CIK[ticker]) return { ok: false, reason: "cik_mismatch" };
    const fields = [
      "beta_per_bp",
      "ci95_low_per_bp",
      "ci95_high_per_bp",
      "beta_per_10bp",
      "ci95_low_per_10bp",
      "ci95_high_per_10bp",
    ];
    for (const field of fields) {
      if (!exactNumber(row[field], pinned[field])) return { ok: false, reason: "coefficient_mismatch" };
    }
    if (!(row.ci95_low_per_bp <= row.beta_per_bp && row.beta_per_bp <= row.ci95_high_per_bp)) {
      return { ok: false, reason: "ci_order" };
    }
    if (!(row.ci95_low_per_10bp <= row.beta_per_10bp && row.beta_per_10bp <= row.ci95_high_per_10bp)) {
      return { ok: false, reason: "ci_order" };
    }
    if (row.beta_per_10bp !== row.beta_per_bp * 10) return { ok: false, reason: "per_10bp_mismatch" };
    if (row.ci95_low_per_10bp !== row.ci95_low_per_bp * 10) return { ok: false, reason: "per_10bp_mismatch" };
    if (row.ci95_high_per_10bp !== row.ci95_high_per_bp * 10) return { ok: false, reason: "per_10bp_mismatch" };
    if (row.n !== 77 || row.rank !== 3 || row.df !== 74) return { ok: false, reason: "row_sample_mismatch" };
  }
  return { ok: true, reason: null };
}

export function researchRateDriverHtml(payload) {
  const checked = validateRateDriverPayload(payload);
  if (!checked.ok) return closedHtml(checked.reason);
  const rows = payload.names
    .map((row) => {
      const beta = signed(row.beta_per_10bp);
      const lo = signed(row.ci95_low_per_10bp);
      const hi = signed(row.ci95_high_per_10bp);
      return `<tr>
        <th scope="row">${escapeHtml(row.ticker)}</th>
        <td>${escapeHtml(beta)}</td>
        <td>[${escapeHtml(lo)}, ${escapeHtml(hi)}]</td>
        <td>${escapeHtml(String(row.n))}</td>
      </tr>`;
    })
    .join("");
  return `<article class="rrd-root" data-rate-driver-status="ok">
    <h3>Treasury yield-change driver</h3>
    <p class="rrd-lead">Daily split-adjusted return versus SPY and DGS10 change. Signed coefficient is percent per 10 bp. Ordinary 95% t interval. Not HAC. Not multiple-test adjusted. Not causal, predictive, or alpha. Not TLT.</p>
    <dl class="rrd-meta">
      <div><dt>Window</dt><dd>${WINDOW_START} to ${WINDOW_END}</dd></div>
      <div><dt>Sample</dt><dd>n=${payload.n} · rank ${payload.rank} · df ${payload.df}</dd></div>
      <div><dt>Sessions / yields</dt><dd>${payload.official_sessions} official · ${payload.numeric_yields} numeric</dd></div>
      <div><dt>Missing yields</dt><dd>${payload.missing_yield_dates.map((stamp) => escapeHtml(stamp)).join(", ")}</dd></div>
      <div><dt>Source clock</dt><dd>${escapeHtml(payload.source_clock)}</dd></div>
      <div><dt>Pair-date SHA</dt><dd>${escapeHtml(payload.pair_end_sha256)}</dd></div>
      <div><dt>ETF coverage</dt><dd>22/28 unchanged</dd></div>
    </dl>
    <div class="rrd-table-wrap" tabindex="0">
      <table class="rrd-table">
        <caption>Stock return percent per 10 bp DGS10 change, with ordinary 95% interval</caption>
        <thead>
          <tr>
            <th scope="col">Name</th>
            <th scope="col">Per 10 bp</th>
            <th scope="col">95% interval</th>
            <th scope="col">n</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    <p class="rrd-muted">Latest-vintage public FRED, not point-in-time. Adjacent official sessions only. No forward fill. Descriptive only. ETF coverage stays 22/28. Unknown stays Unknown. No promotion.</p>
  </article>`;
}

export const RESEARCH_RATE_DRIVER_SCHEMA_ID = SCHEMA_ID;
export const RESEARCH_RATE_DRIVER_FIXED_AS_OF = FIXED_AS_OF;
export const RESEARCH_RATE_DRIVER_PINNED_METRICS = PINNED_METRICS;
