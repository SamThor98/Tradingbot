/**
 * Pure CIO relationship-study renderer.
 * No fetch, no ranking, no hedge or trade recommendation.
 *
 * Root integration later:
 *   import { researchRelationshipStudyHtml, bindResearchRelationshipStudy } from "./modules/researchRelationshipStudy.js";
 *
 * Expected payload schema_id: research_relationship_study_v1.
 * Reviewed names only: AAPL NVDA CVX CAT WMT SPY. Further names are unavailable.
 * Missing, constant, near-constant residual, and insufficient-sample stay distinct from measured zero.
 */

import { escapeHtml } from "./format.js";

export const RESEARCH_RELATIONSHIP_STUDY_SCHEMA_ID = "research_relationship_study_v1";
export const RESEARCH_RELATIONSHIP_STUDY_CSS_HREF = "/static/researchRelationshipStudy.css";
export const RESEARCH_RELATIONSHIP_FIXED_AS_OF = "2026-12-29";
export const RESEARCH_RELATIONSHIP_REVIEWED_NAMES = Object.freeze(["AAPL", "NVDA", "CVX", "CAT", "WMT", "SPY"]);
export const RESEARCH_RELATIONSHIP_METRICS = Object.freeze([
  ["raw", "Raw Pearson"],
  ["residual", "OLS residual"],
  ["down_market", "SPY-down Pearson"],
]);

const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const TICKER_RE = /^[A-Z][A-Z0-9.-]{0,9}$/;
const ABS_PATH_RE = /(?:[A-Za-z]:[\\/]|\\\\|\/(?:Users|home|tmp|var|opt|TradingBot)\/)/i;
const SHA_RE = /^[0-9a-f]{64}$/;
const RELPATH_RE = /^(?:eod|eod_extra)\/[A-Z0-9.-]+\.parquet$/;
const REVIEWED = new Set(RESEARCH_RELATIONSHIP_REVIEWED_NAMES);
const MEASURED = "measured";
const UNKNOWN = "unknown";
const LOCAL_SOURCE = "eodhd_compact_local";
const RECOGNIZED_STATUS = new Set(["measured", "unmeasured", "insufficient_sample", "constant_series", "unavailable"]);
const METRIC_FLOOR = Object.freeze({ raw: 60, residual: 60, down_market: 20 });

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function realDate(value) {
  if (typeof value !== "string") return "";
  const raw = value.trim();
  const match = DATE_RE.exec(raw);
  if (!match) return "";
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const stamp = new Date(Date.UTC(year, month - 1, day));
  if (stamp.getUTCFullYear() !== year || stamp.getUTCMonth() !== month - 1 || stamp.getUTCDate() !== day) return "";
  return raw;
}

function finiteNumber(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function ticker(value) {
  return typeof value === "string" && TICKER_RE.test(value) ? value : "";
}

function safeText(value, fallback = UNKNOWN) {
  if (value === null || value === undefined) return fallback;
  const text = String(value);
  if (!text.trim() || ABS_PATH_RE.test(text)) return fallback;
  return text;
}

function html(value, fallback = UNKNOWN) {
  return escapeHtml(safeText(value, fallback));
}

function signedCoeff(value) {
  const number = finiteNumber(value);
  if (number == null) return UNKNOWN;
  const text = number.toFixed(6);
  return number > 0 ? `+${text}` : text;
}

function closedHtml(reason, status) {
  const safeStatus = safeText(status, "unavailable").toLowerCase();
  return `<section class="research-relationship-study" data-rrs-status="${escapeHtml(safeStatus)}" aria-labelledby="rrs-heading">
    <header class="rrs-hero">
      <p class="rrs-kicker">CIO Relationships</p>
      <h2 id="rrs-heading">Pairwise return relationships</h2>
      <p class="rrs-banner" role="status">${html(reason, "Relationship study is unavailable.")}</p>
    </header>
  </section>`;
}

function uniqueTickers(values) {
  if (!Array.isArray(values) || values.length < 2) return null;
  const out = [];
  const seen = new Set();
  for (const item of values) {
    const symbol = ticker(item);
    if (!symbol || seen.has(symbol)) return null;
    seen.add(symbol);
    out.push(symbol);
  }
  return out;
}

function reviewedTickers(values) {
  const tickers = uniqueTickers(values);
  if (!tickers) return { tickers: null, reason: "duplicate_or_invalid_tickers" };
  if (tickers.some((symbol) => !REVIEWED.has(symbol))) {
    return { tickers: null, reason: "names_unavailable" };
  }
  return { tickers, reason: "" };
}

function matrixShapeOk(matrix, n) {
  const keys = ["raw", "residual", "down_market", "raw_n", "residual_n", "down_market_n", "raw_status", "residual_status", "down_market_status"];
  for (const key of keys) {
    const grid = matrix[key];
    if (!Array.isArray(grid) || grid.length !== n) return false;
    for (const row of grid) {
      if (!Array.isArray(row) || row.length !== n) return false;
    }
  }
  return true;
}

function sameCell(left, right) {
  return left === right;
}

function cellAgrees(metric, value, status, n, slots, diagonal, spyResidual) {
  if (!RECOGNIZED_STATUS.has(status)) return false;
  if (!Number.isInteger(n) || n < 0 || n > slots) return false;
  if (spyResidual) return status === "constant_series" && value == null;
  if (status === MEASURED) {
    if (finiteNumber(value) == null || Math.abs(value) > 1) return false;
    if (n < METRIC_FLOOR[metric]) return false;
    if (diagonal && value !== 1) return false;
    return true;
  }
  if (value != null) return false;
  if (status === "insufficient_sample" && n >= METRIC_FLOOR[metric]) return false;
  if (diagonal && status === MEASURED) return false;
  return true;
}

function expectedRelpath(symbol) {
  return symbol === "SPY" ? "eod_extra/SPY.parquet" : `eod/${symbol}.parquet`;
}

function provenanceOk(prov, symbol) {
  if (!isPlainObject(prov)) return false;
  if (prov.abspath_omitted !== true) return false;
  if (prov.source !== LOCAL_SOURCE) return false;
  if (typeof prov.relpath !== "string" || !RELPATH_RE.test(prov.relpath) || ABS_PATH_RE.test(prov.relpath)) return false;
  if (prov.relpath !== expectedRelpath(symbol)) return false;
  if (typeof prov.sha256 !== "string" || !SHA_RE.test(prov.sha256)) return false;
  if (prov.field !== "close" || prov.price_basis !== "split_adjusted_close") return false;
  return true;
}

function universeOk(universe) {
  if (!isPlainObject(universe)) return false;
  if (!Array.isArray(universe.accepted_universe)) return false;
  if (universe.accepted_universe.join() !== RESEARCH_RELATIONSHIP_REVIEWED_NAMES.join()) return false;
  if (universe.benchmark !== "SPY") return false;
  return true;
}

function pairKey(left, right) {
  return left < right ? `${left}|${right}` : `${right}|${left}`;
}

function metricAgrees(pairMetric, value, status, n) {
  if (!isPlainObject(pairMetric)) return false;
  if (pairMetric.status !== status || pairMetric.n !== n) return false;
  return sameCell(pairMetric.value, value);
}

function pairsOk(payload, tickers, matrix) {
  if (!Array.isArray(payload.pairs)) return "pairs_missing";
  const expected = (tickers.length * (tickers.length - 1)) / 2;
  if (payload.pairs.length !== expected) return "pair_count_mismatch";
  const seen = new Set();
  const index = new Map(tickers.map((symbol, i) => [symbol, i]));
  for (const pair of payload.pairs) {
    if (!isPlainObject(pair)) return "pair_shape_invalid";
    const left = ticker(pair.left);
    const right = ticker(pair.right);
    if (!left || !right || left === right || !index.has(left) || !index.has(right)) return "pair_tickers_invalid";
    const key = pairKey(left, right);
    if (seen.has(key)) return "duplicate_pair";
    seen.add(key);
    const i = index.get(left);
    const j = index.get(right);
    for (const metric of ["raw", "residual", "down_market"]) {
      if (!metricAgrees(pair[metric], matrix[metric][i][j], matrix[`${metric}_status`][i][j], matrix[`${metric}_n`][i][j])) {
        return "pair_matrix_mismatch";
      }
      if (!metricAgrees(pair[metric], matrix[metric][j][i], matrix[`${metric}_status`][j][i], matrix[`${metric}_n`][j][i])) {
        return "pair_matrix_mismatch";
      }
    }
  }
  if (seen.size !== expected) return "pair_count_mismatch";
  return "";
}

export function validateRelationshipStudyPayload(payload) {
  if (!isPlainObject(payload)) return { ok: false, reason: "payload_required", status: "unavailable" };
  if (payload.schema_id !== RESEARCH_RELATIONSHIP_STUDY_SCHEMA_ID) {
    return { ok: false, reason: "invalid_schema", status: "invalid" };
  }
  if (payload.promotion !== false || payload.trade_rank !== false || payload.causal_claim !== false) {
    return { ok: false, reason: "dishonest_claim_flags", status: "rejected" };
  }
  if (payload.audience !== "operator" || payload.authorized !== true) {
    return { ok: false, reason: payload.reason || "unauthorized", status: "unavailable" };
  }
  if (payload.status !== "ok" && payload.status !== "partial") {
    if (payload.pin_state === "data_refreshed_reverify_required") {
      return {
        ok: false,
        reason: payload.pin_notice || "Data refreshed — re-verify the price-pin manifest before trusting this study.",
        status: "data_refreshed_reverify_required",
      };
    }
    return { ok: false, reason: payload.reason || String(payload.status || "unavailable"), status: String(payload.status || "unavailable") };
  }
  if (payload.abspath_omitted !== true || payload.forward_fill !== false || payload.fabricated_zero !== false) {
    return { ok: false, reason: "invalid_envelope", status: "invalid" };
  }
  if (payload.price_field !== "close" || payload.price_basis !== "split_adjusted_close") {
    return { ok: false, reason: "invalid_price_basis", status: "invalid" };
  }
  const asOf = realDate(payload.as_of);
  if (!asOf) return { ok: false, reason: "invalid_as_of", status: "invalid" };
  if (asOf !== RESEARCH_RELATIONSHIP_FIXED_AS_OF) return { ok: false, reason: "forged_or_unsupported_as_of", status: "invalid" };
  if (!universeOk(payload.universe)) return { ok: false, reason: "malformed_universe", status: "invalid" };
  const reviewed = reviewedTickers(payload.tickers);
  if (!reviewed.tickers) return { ok: false, reason: reviewed.reason, status: "invalid" };
  const tickers = reviewed.tickers;
  const matrix = isPlainObject(payload.matrix) ? payload.matrix : null;
  if (!matrix || !matrixShapeOk(matrix, tickers.length)) {
    return { ok: false, reason: "matrix_shape_invalid", status: "invalid" };
  }
  const matrixReviewed = reviewedTickers(matrix.tickers);
  if (!matrixReviewed.tickers || matrixReviewed.tickers.join() !== tickers.join()) {
    return { ok: false, reason: matrixReviewed.reason || "duplicate_or_invalid_tickers", status: "invalid" };
  }
  const window = isPlainObject(payload.window) ? payload.window : {};
  if (!realDate(window.window_start) || !realDate(window.window_end) || window.window_end !== asOf) {
    return { ok: false, reason: "invalid_window_dates", status: "invalid" };
  }
  if (window.window_start > window.window_end) return { ok: false, reason: "forged_window_dates", status: "invalid" };
  const slots = Number.isInteger(window.spy_return_slots) ? window.spy_return_slots : null;
  if (slots == null || slots < 1) return { ok: false, reason: "invalid_available_slots", status: "invalid" };
  const benchmark = isPlainObject(payload.benchmark) ? payload.benchmark : null;
  if (!benchmark || benchmark.ticker !== "SPY" || !realDate(benchmark.close_date) || benchmark.close_date > asOf) {
    return { ok: false, reason: "invalid_benchmark_date", status: "invalid" };
  }
  if (benchmark.close_date !== asOf || benchmark.stale === true) {
    return { ok: false, reason: "stale_or_mismatched_benchmark", status: "invalid" };
  }
  if (!provenanceOk(benchmark.provenance, "SPY")) {
    return { ok: false, reason: "invalid_scope_or_provenance", status: "invalid" };
  }
  const masters = isPlainObject(payload.masters) ? payload.masters : null;
  if (!masters || !SHA_RE.test(String(masters.flagged_sha256 || "")) || !SHA_RE.test(String(masters.cik_map_sha256 || ""))) {
    return { ok: false, reason: "invalid_master_hashes", status: "invalid" };
  }
  if (!Array.isArray(payload.series) || payload.series.length !== tickers.length) {
    return { ok: false, reason: "series_shape_invalid", status: "invalid" };
  }
  for (let i = 0; i < tickers.length; i += 1) {
    const row = payload.series[i];
    if (!isPlainObject(row) || ticker(row.ticker) !== tickers[i]) {
      return { ok: false, reason: "series_shape_invalid", status: "invalid" };
    }
    if (!realDate(row.close_date) || row.close_date > asOf) {
      return { ok: false, reason: "forged_or_missing_series_date", status: "invalid" };
    }
    if (row.stale !== true && row.close_date !== benchmark.close_date) {
      return { ok: false, reason: "fresh_close_date_mismatch", status: "invalid" };
    }
    if (row.stale === true && payload.status === "ok") {
      return { ok: false, reason: "stale_series_marked_ok", status: "invalid" };
    }
    if (!provenanceOk(row.provenance, tickers[i])) {
      return { ok: false, reason: "invalid_scope_or_provenance", status: "invalid" };
    }
    for (let j = 0; j < tickers.length; j += 1) {
      const spyResidual = tickers[i] === "SPY" || tickers[j] === "SPY";
      if (!cellAgrees("raw", matrix.raw[i][j], matrix.raw_status[i][j], matrix.raw_n[i][j], slots, i === j, false)) {
        return { ok: false, reason: "nonfinite_or_forged_raw_cell", status: "invalid" };
      }
      if (!cellAgrees("residual", matrix.residual[i][j], matrix.residual_status[i][j], matrix.residual_n[i][j], slots, i === j, spyResidual)) {
        return { ok: false, reason: "nonfinite_or_forged_residual_cell", status: "invalid" };
      }
      if (!cellAgrees("down_market", matrix.down_market[i][j], matrix.down_market_status[i][j], matrix.down_market_n[i][j], slots, i === j, false)) {
        return { ok: false, reason: "nonfinite_or_forged_down_market_cell", status: "invalid" };
      }
      if (
        !sameCell(matrix.raw[i][j], matrix.raw[j][i]) ||
        matrix.raw_status[i][j] !== matrix.raw_status[j][i] ||
        matrix.raw_n[i][j] !== matrix.raw_n[j][i] ||
        !sameCell(matrix.residual[i][j], matrix.residual[j][i]) ||
        matrix.residual_status[i][j] !== matrix.residual_status[j][i] ||
        matrix.residual_n[i][j] !== matrix.residual_n[j][i] ||
        !sameCell(matrix.down_market[i][j], matrix.down_market[j][i]) ||
        matrix.down_market_status[i][j] !== matrix.down_market_status[j][i] ||
        matrix.down_market_n[i][j] !== matrix.down_market_n[j][i]
      ) {
        return { ok: false, reason: "asymmetric_matrix", status: "invalid" };
      }
    }
  }
  const pairError = pairsOk(payload, tickers, matrix);
  if (pairError) return { ok: false, reason: pairError, status: "invalid" };
  return { ok: true, reason: "", status: payload.status, tickers, asOf };
}

function pairRecord(payload, left, right) {
  const pairs = Array.isArray(payload.pairs) ? payload.pairs : [];
  return (
    pairs.find((row) => isPlainObject(row) && ((row.left === left && row.right === right) || (row.left === right && row.right === left))) ||
    null
  );
}

function seriesRecord(payload, symbol) {
  return (Array.isArray(payload.series) ? payload.series : []).find((row) => isPlainObject(row) && row.ticker === symbol) || null;
}

function matrixIndex(tickers, symbol) {
  return tickers.indexOf(symbol);
}

function matrixCell(payload, metric, left, right) {
  const tickers = payload.matrix.tickers;
  const i = matrixIndex(tickers, left);
  const j = matrixIndex(tickers, right);
  if (i < 0 || j < 0) return null;
  return {
    value: payload.matrix[metric][i][j],
    status: payload.matrix[`${metric}_status`][i][j],
    n: payload.matrix[`${metric}_n`][i][j],
  };
}

function cellReason(payload, metric, left, right, status) {
  const pair = pairRecord(payload, left, right);
  const metricRow = pair && isPlainObject(pair[metric]) ? pair[metric] : null;
  if (metricRow && metricRow.reason) return String(metricRow.reason);
  if (metric === "residual" && status === "constant_series" && (left === "SPY" || right === "SPY")) {
    return "near_constant_residual";
  }
  return status;
}

function heatAttrs(value, status) {
  if (status !== MEASURED || finiteNumber(value) == null) {
    return { sign: "null", bin: "null" };
  }
  const sign = value > 0 ? "pos" : value < 0 ? "neg" : "zero";
  const mag = Math.abs(value);
  const bin = mag < 0.2 ? "weak" : mag < 0.4 ? "mild" : mag < 0.6 ? "moderate" : mag < 0.8 ? "strong" : "very_strong";
  return { sign, bin };
}

function cellDisplay(payload, metric, left, right, value, status) {
  if (status === MEASURED && finiteNumber(value) != null) {
    return { text: signedCoeff(value), status: MEASURED, measured: true, reason: "" };
  }
  const reason = safeText(cellReason(payload, metric, left, right, status), UNKNOWN);
  return { text: reason, status: safeText(status, UNKNOWN), measured: false, reason };
}

function matrixHtml(payload, metric, tickers) {
  const matrix = payload.matrix;
  const values = matrix[metric];
  const statuses = matrix[`${metric}_status`];
  const counts = matrix[`${metric}_n`];
  const head = tickers.map((symbol) => `<th scope="col">${html(symbol)}</th>`).join("");
  const body = tickers
    .map((left, i) => {
      const cells = tickers
        .map((right, j) => {
          const shown = cellDisplay(payload, metric, left, right, values[i][j], statuses[i][j]);
          const heat = heatAttrs(values[i][j], statuses[i][j]);
          const n = Number.isInteger(counts[i][j]) ? counts[i][j] : 0;
          const diag = i === j ? " diagonal" : "";
          const diagNote = i === j ? (shown.measured ? " diagonal self" : " diagonal null") : "";
          const label = `${left} ${right} ${metric} ${shown.text} n ${n}${diagNote}`;
          return `<td class="rrs-cell${diag}" data-rrs-status="${escapeHtml(shown.status)}" data-rrs-reason="${escapeHtml(shown.reason || shown.status)}" data-rrs-sign="${heat.sign}" data-rrs-bin="${heat.bin}">
            <button type="button" class="rrs-cell-btn" data-rrs-left="${escapeHtml(left)}" data-rrs-right="${escapeHtml(right)}" data-rrs-metric="${escapeHtml(metric)}" aria-label="${escapeHtml(label)}">
              <span class="rrs-coeff">${escapeHtml(shown.text)}</span>
              <span class="rrs-n">n=${escapeHtml(String(n))}</span>
              ${i === j ? `<span class="rrs-diag">${shown.measured ? "diagonal" : "diagonal null"}</span>` : ""}
            </button>
          </td>`;
        })
        .join("");
      return `<tr><th scope="row">${html(left)}</th>${cells}</tr>`;
    })
    .join("");
  const metricLabel = RESEARCH_RELATIONSHIP_METRICS.find(([id]) => id === metric)?.[1] || metric;
  return `<div class="rrs-scroll" tabindex="0" role="region" aria-label="${escapeHtml(metricLabel)} matrix, internally scrollable">
    <table class="rrs-matrix">
      <caption>${html(metricLabel)} coefficients with sample size n. Measured diagonal self-correlation stays signed. Null diagonal and SPY residual near-constant stay labeled, not zero.</caption>
      <thead><tr><th scope="col">Ticker</th>${head}</tr></thead>
      <tbody>${body}</tbody>
    </table>
  </div>`;
}

function provenanceLine(row) {
  const symbol = isPlainObject(row) ? ticker(row.ticker) : "";
  const prov = isPlainObject(row) && isPlainObject(row.provenance) ? row.provenance : null;
  if (!symbol || !provenanceOk(prov, symbol)) return "provenance unavailable";
  return `${prov.relpath} sha256 ${prov.sha256} field ${prov.field} basis ${prov.price_basis}`;
}

function freshnessLine(row, benchmarkDate) {
  if (!isPlainObject(row)) return UNKNOWN;
  const fresh = row.stale !== true && row.close_date === benchmarkDate;
  return `${safeText(row.ticker)} close ${safeText(row.close_date)} ${fresh ? "fresh" : "stale"}`;
}

function detailHtml(payload, left, right, metric) {
  if (!left || !right) {
    return `<aside class="rrs-detail" id="rrs-pair-detail" tabindex="-1" aria-live="polite">
      <h3>Pair detail</h3>
      <p>Select a matrix cell to inspect sample coverage and provenance. Selection is descriptive only.</p>
    </aside>`;
  }
  const cell = matrixCell(payload, metric, left, right);
  const rawCell = matrixCell(payload, "raw", left, right);
  const residualCell = matrixCell(payload, "residual", left, right);
  const downCell = matrixCell(payload, "down_market", left, right);
  const leftSeries = seriesRecord(payload, left);
  const rightSeries = seriesRecord(payload, right);
  const shown = cell ? cellDisplay(payload, metric, left, right, cell.value, cell.status) : { text: UNKNOWN, status: UNKNOWN };
  const sampleN = cell && Number.isInteger(cell.n) ? String(cell.n) : UNKNOWN;
  const pairwise = rawCell && Number.isInteger(rawCell.n) ? String(rawCell.n) : UNKNOWN;
  const matchedSpy = residualCell && Number.isInteger(residualCell.n) ? String(residualCell.n) : UNKNOWN;
  const downMatched = downCell && Number.isInteger(downCell.n) ? String(downCell.n) : UNKNOWN;
  const benchmarkDate = payload.benchmark && payload.benchmark.close_date;
  return `<aside class="rrs-detail" id="rrs-pair-detail" tabindex="-1" aria-live="polite">
    <h3>Pair detail: ${html(left)} / ${html(right)}</h3>
    <dl>
      <div><dt>Metric</dt><dd>${html(metric)}</dd></div>
      <div><dt>Coefficient</dt><dd data-rrs-status="${escapeHtml(shown.status)}">${html(shown.text)}</dd></div>
      <div><dt>Sample n</dt><dd>${html(sampleN)}</dd></div>
      <div><dt>Pairwise matched returns</dt><dd>${html(pairwise)}</dd></div>
      <div><dt>Matched with SPY</dt><dd>${html(matchedSpy)}</dd></div>
      <div><dt>Down-market matched SPY&lt;0</dt><dd>${html(downMatched)}</dd></div>
      <div><dt>${html(left)} freshness</dt><dd>${html(freshnessLine(leftSeries, benchmarkDate))}</dd></div>
      <div><dt>${html(right)} freshness</dt><dd>${html(freshnessLine(rightSeries, benchmarkDate))}</dd></div>
      <div><dt>${html(left)} provenance</dt><dd>${html(provenanceLine(leftSeries))}</dd></div>
      <div><dt>${html(right)} provenance</dt><dd>${html(provenanceLine(rightSeries))}</dd></div>
    </dl>
    <p>Descriptive contemporaneous sample only. Not a hedge ratio, ranking, or trade recommendation.</p>
  </aside>`;
}

function scaleHtml() {
  return `<section class="rrs-scale" aria-labelledby="rrs-scale-heading">
    <h3 id="rrs-scale-heading">Signed coefficient scale</h3>
    <p>Signs stay visible. Color is secondary. Null and near-constant cells are not zero.</p>
    <ol>
      <li data-rrs-sign="neg" data-rrs-bin="very_strong">−1.00 to −0.80 very strong negative</li>
      <li data-rrs-sign="neg" data-rrs-bin="strong">−0.80 to −0.60 strong negative</li>
      <li data-rrs-sign="neg" data-rrs-bin="moderate">−0.60 to −0.40 moderate negative</li>
      <li data-rrs-sign="neg" data-rrs-bin="mild">−0.40 to −0.20 mild negative</li>
      <li data-rrs-sign="neg" data-rrs-bin="weak">−0.20 to 0 weak negative</li>
      <li data-rrs-sign="zero" data-rrs-bin="weak">0.00 measured zero</li>
      <li data-rrs-sign="pos" data-rrs-bin="weak">0 to +0.20 weak positive</li>
      <li data-rrs-sign="pos" data-rrs-bin="mild">+0.20 to +0.40 mild positive</li>
      <li data-rrs-sign="pos" data-rrs-bin="moderate">+0.40 to +0.60 moderate positive</li>
      <li data-rrs-sign="pos" data-rrs-bin="strong">+0.60 to +0.80 strong positive</li>
      <li data-rrs-sign="pos" data-rrs-bin="very_strong">+0.80 to +1.00 very strong positive</li>
      <li data-rrs-sign="null" data-rrs-bin="null">null / constant / near-constant / insufficient sample</li>
    </ol>
  </section>`;
}

function legendHtml(payload) {
  const coverage = isPlainObject(payload.coverage) ? payload.coverage : {};
  const window = isPlainObject(payload.window) ? payload.window : {};
  const universe = isPlainObject(payload.universe) ? payload.universe : {};
  const benchmark = isPlainObject(payload.benchmark) ? payload.benchmark : {};
  const masters = isPlainObject(payload.masters) ? payload.masters : {};
  const series = Array.isArray(payload.series) ? payload.series : [];
  const freshness = series.map((row) => freshnessLine(row, benchmark.close_date)).join("; ");
  const sources = series
    .map((row) => {
      const prov = isPlainObject(row) && isPlainObject(row.provenance) ? row.provenance : {};
      return `${safeText(row.ticker)} ${safeText(prov.relpath)} sha256 ${safeText(prov.sha256)}`;
    })
    .join("; ");
  return `<section class="rrs-legend" aria-labelledby="rrs-legend-heading">
    <h3 id="rrs-legend-heading">Source, window, and definitions</h3>
    <ul>
      <li>Cutoff as-of ${html(payload.as_of)}. Window ${html(window.window_start)} to ${html(window.window_end)}. Return start ${html(window.return_start)}.</li>
      <li>Price basis ${html(payload.price_basis, "split_adjusted_close")}; field ${html(payload.price_field, "close")}. Not certified total return.</li>
      <li>Benchmark SPY close date ${html(benchmark.close_date)}. SPY-down uses SPY daily return strictly less than zero.</li>
      <li>Lookback ${html(window.lookback_sessions_requested)} SPY return slots. Measured SPY returns ${html(coverage.spy_returns_measured)} of ${html(coverage.spy_return_slots)} slots.</li>
      <li>Coverage pairs ${html(coverage.pair_count)}. Raw measured ${html(coverage.pairs_raw_measured)}. Residual measured ${html(coverage.pairs_residual_measured)}. SPY-down measured ${html(coverage.pairs_down_market_measured)}.</li>
      <li>Reviewed names ${html(universe.accepted_universe.join(", "))}. Further names are unavailable. Latest-known identity, not historical qualification.</li>
      <li>Source freshness: ${html(freshness)}. Benchmark stale ${html(String(benchmark.stale === true))}.</li>
      <li>Sources: ${html(sources)}.</li>
      <li>Flag file sha256 ${html(masters.flagged_sha256)}. CIK map sha256 ${html(masters.cik_map_sha256)}.</li>
      <li>External source scope: local compact cache only. No paid, global catalog, holdings, or live quote.</li>
      <li>Measured zero stays 0. Null, constant, near-constant residual, and insufficient sample stay labeled and are not shown as zero.</li>
    </ul>
  </section>`;
}

function resolveTheme(options, root) {
  if (options.theme === "dark" || options.theme === "light") return options.theme;
  if (!root || typeof root.closest !== "function") return "";
  const host =
    root.closest("[data-rrs-theme]") ||
    root.closest("[data-color-theme]") ||
    root.closest("[data-theme]");
  if (!host) return "";
  const value = host.getAttribute("data-rrs-theme") || host.getAttribute("data-color-theme") || host.getAttribute("data-theme") || "";
  return value === "dark" || value === "light" ? value : "";
}

export function researchRelationshipStudyHtml(payload, options = {}) {
  const gate = validateRelationshipStudyPayload(payload);
  if (!gate.ok) return closedHtml(gate.reason, gate.status);
  const metric = RESEARCH_RELATIONSHIP_METRICS.some(([id]) => id === options.metric) ? options.metric : "raw";
  const left = ticker(options.left);
  const right = ticker(options.right);
  const tabs = RESEARCH_RELATIONSHIP_METRICS.map(([id, label]) => {
    const selected = id === metric;
    return `<button type="button" role="tab" id="rrs-tab-${id}" aria-controls="rrs-panel-${id}" aria-selected="${selected ? "true" : "false"}" tabindex="${selected ? "0" : "-1"}" data-rrs-metric="${id}">${escapeHtml(label)}</button>`;
  }).join("");
  const panels = RESEARCH_RELATIONSHIP_METRICS.map(([id]) => {
    const hidden = id === metric ? "" : " hidden";
    return `<div class="rrs-panel" role="tabpanel" id="rrs-panel-${id}" aria-labelledby="rrs-tab-${id}"${hidden}>${matrixHtml(payload, id, gate.tickers)}</div>`;
  }).join("");
  const theme = options.theme === "dark" || options.theme === "light" ? ` data-rrs-theme="${options.theme}"` : "";
  return `<section class="research-relationship-study" data-rrs-status="${escapeHtml(gate.status)}"${theme} aria-labelledby="rrs-heading">
    <header class="rrs-hero">
      <p class="rrs-kicker">CIO Relationships</p>
      <h2 id="rrs-heading">Pairwise return relationships</h2>
      <p class="rrs-lead">Descriptive raw Pearson, OLS residual, and SPY-down correlations on matched consecutive sessions. Not a ranking, hedge, or trade recommendation.</p>
      <p class="rrs-banner" role="status">Status ${html(gate.status)}. As-of ${html(gate.asOf)}. Basis ${html(payload.price_basis)}. Reviewed names AAPL, NVDA, CVX, CAT, WMT, SPY.</p>
    </header>
    ${legendHtml(payload)}
    ${scaleHtml()}
    <div class="rrs-tabs" role="tablist" aria-label="Correlation metric">${tabs}</div>
    ${panels}
    ${detailHtml(payload, left, right, metric)}
  </section>`;
}

export function bindResearchRelationshipStudy(root, payload, state) {
  if (!root || typeof root.querySelector !== "function") return;
  const current = state && typeof state === "object" ? state : { metric: "raw", left: "", right: "" };
  if (!current.metric) current.metric = "raw";
  if (!current.theme) current.theme = resolveTheme(current, root);
  const render = (focusSelector, revealDetail) => {
    const panel = root.querySelector(`#rrs-panel-${current.metric} .rrs-scroll`);
    const scrollLeft = panel && Number.isFinite(panel.scrollLeft) ? panel.scrollLeft : 0;
    root.innerHTML = researchRelationshipStudyHtml(payload, current);
    bindResearchRelationshipStudy(root, payload, current);
    const nextPanel = root.querySelector(`#rrs-panel-${current.metric} .rrs-scroll`);
    if (nextPanel && Number.isFinite(scrollLeft)) nextPanel.scrollLeft = scrollLeft;
    if (focusSelector) {
      const focusEl = root.querySelector(focusSelector);
      if (focusEl && typeof focusEl.focus === "function") focusEl.focus();
    }
    if (revealDetail) {
      const detail = root.querySelector("#rrs-pair-detail");
      if (detail && typeof detail.scrollIntoView === "function") detail.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
  };
  root.querySelectorAll("[data-rrs-metric][role='tab']").forEach((tab) => {
    tab.addEventListener("click", () => {
      current.metric = tab.getAttribute("data-rrs-metric") || "raw";
      render(`[data-rrs-metric="${current.metric}"][role='tab']`);
    });
    tab.addEventListener("keydown", (event) => {
      const tabs = [...root.querySelectorAll("[role='tab']")];
      const idx = tabs.indexOf(tab);
      let next = idx;
      if (event.key === "ArrowRight") next = (idx + 1) % tabs.length;
      else if (event.key === "ArrowLeft") next = (idx - 1 + tabs.length) % tabs.length;
      else if (event.key === "Home") next = 0;
      else if (event.key === "End") next = tabs.length - 1;
      else return;
      event.preventDefault();
      current.metric = tabs[next].getAttribute("data-rrs-metric") || "raw";
      render(`[data-rrs-metric="${current.metric}"][role='tab']`);
    });
  });
  root.querySelectorAll(".rrs-cell-btn").forEach((button) => {
    button.addEventListener("click", () => {
      current.left = button.getAttribute("data-rrs-left") || "";
      current.right = button.getAttribute("data-rrs-right") || "";
      current.metric = button.getAttribute("data-rrs-metric") || current.metric;
      render(`.rrs-cell-btn[data-rrs-left="${current.left}"][data-rrs-right="${current.right}"][data-rrs-metric="${current.metric}"]`, true);
    });
    button.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      button.click();
    });
  });
}
