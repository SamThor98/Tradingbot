/**
 * Isolated AMD tagged cumulative cash-scope renderer. File-only. No fetch.
 * Descriptive tagged view. Not official candidate operating cash flow.
 * Canonical authority is the imported frozen reviewed snapshot only.
 */

import {
  AMD_CASH_CANONICAL,
  AMD_CASH_DIGEST,
  AMD_CASH_SHA256,
} from "./amdTaggedCashScopesCanonical.js";

export const AMD_CASH_SCHEMA = "amd_tagged_cash_scopes_v1";
export const AMD_CASH_AS_OF = "2026-12-29";
export const AMD_CASH_TICKER = "AMD";
export const AMD_CASH_CIK = "0000002488";

const UNKNOWN = "Unknown";
const REVIEWED = AMD_CASH_CANONICAL;
const EXPECTED_ENDS = Object.freeze([
  "2025-03-29",
  "2025-06-28",
  "2025-09-27",
  "2025-12-27",
]);
const EXPECTED_LABELS = Object.freeze([
  "Q1 YTD cumulative",
  "H1 YTD cumulative",
  "9-month YTD cumulative",
  "FY annual cumulative",
]);
const SCOPE_KEYS = Object.freeze(["total", "continuing", "discontinued"]);

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object") {
    return `{${Object.keys(value)
      .sort()
      .map((key) => `${JSON.stringify(key)}:${canonical(value[key])}`)
      .join(",")}}`;
  }
  return JSON.stringify(value);
}

function deepFreeze(value) {
  if (value === null || typeof value !== "object") return value;
  for (const item of Object.values(value)) deepFreeze(item);
  if (!Object.isFrozen(value)) Object.freeze(value);
  return value;
}

function rotr(value, bits) {
  return (value >>> bits) | (value << (32 - bits));
}

function sha256Hex(text) {
  const bytes = new TextEncoder().encode(text);
  const bitLen = bytes.length * 8;
  const withPad = new Uint8Array(((bytes.length + 9 + 63) >> 6) << 6);
  withPad.set(bytes);
  withPad[bytes.length] = 0x80;
  const view = new DataView(withPad.buffer);
  view.setUint32(withPad.length - 4, bitLen >>> 0);
  view.setUint32(withPad.length - 8, Math.floor(bitLen / 0x100000000));
  const k = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1,
    0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
    0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786,
    0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147,
    0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
    0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b,
    0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a,
    0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
  ];
  let h0 = 0x6a09e667;
  let h1 = 0xbb67ae85;
  let h2 = 0x3c6ef372;
  let h3 = 0xa54ff53a;
  let h4 = 0x510e527f;
  let h5 = 0x9b05688c;
  let h6 = 0x1f83d9ab;
  let h7 = 0x5be0cd19;
  const w = new Uint32Array(64);
  for (let offset = 0; offset < withPad.length; offset += 64) {
    for (let i = 0; i < 16; i += 1) w[i] = view.getUint32(offset + i * 4);
    for (let i = 16; i < 64; i += 1) {
      const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
      const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }
    let a = h0;
    let b = h1;
    let c = h2;
    let d = h3;
    let e = h4;
    let f = h5;
    let g = h6;
    let h = h7;
    for (let i = 0; i < 64; i += 1) {
      const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const temp1 = (h + S1 + ch + k[i] + w[i]) >>> 0;
      const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (S0 + maj) >>> 0;
      h = g;
      g = f;
      f = e;
      e = (d + temp1) >>> 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) >>> 0;
    }
    h0 = (h0 + a) >>> 0;
    h1 = (h1 + b) >>> 0;
    h2 = (h2 + c) >>> 0;
    h3 = (h3 + d) >>> 0;
    h4 = (h4 + e) >>> 0;
    h5 = (h5 + f) >>> 0;
    h6 = (h6 + g) >>> 0;
    h7 = (h7 + h) >>> 0;
  }
  return [h0, h1, h2, h3, h4, h5, h6, h7]
    .map((word) => word.toString(16).padStart(8, "0"))
    .join("");
}

function payloadDigest(payload) {
  const body = {};
  for (const key of Object.keys(payload)) {
    if (key !== "payload_digest") body[key] = payload[key];
  }
  return sha256Hex(canonical(body));
}

function signedRaw(raw) {
  if (raw === 0) return "0";
  return raw > 0 ? `+${raw}` : String(raw);
}

function signedMillions(raw) {
  const millions = raw / 1_000_000;
  if (millions === 0) return "0";
  return millions > 0 ? `+${millions}` : String(millions);
}

export function scopeCell(scope) {
  if (
    !scope ||
    scope.status !== "measured" ||
    scope.raw === null ||
    typeof scope.raw !== "number" ||
    !Number.isFinite(scope.raw)
  ) {
    return UNKNOWN;
  }
  if (scope.raw === 0) return "0m";
  if (typeof scope.signed_millions === "string" && scope.signed_millions.length) {
    return `${scope.signed_millions}m`;
  }
  return `${signedMillions(scope.raw)}m`;
}

function elapsedDays(start, end) {
  const startMs = Date.parse(`${start}T00:00:00Z`);
  const endMs = Date.parse(`${end}T00:00:00Z`);
  if (!Number.isFinite(startMs) || !Number.isFinite(endMs) || endMs < startMs) {
    return null;
  }
  return Math.round((endMs - startMs) / 86400000);
}

function periodWindow(period) {
  const elapsed = elapsedDays(period.start, period.end);
  const days =
    elapsed === null
      ? UNKNOWN
      : `${elapsed} elapsed days (end − start)`;
  return `Start ${period.start} – end ${period.end} · ${days}`;
}

export function chartBarGeometry(rawMillions, maxAbs, baselineY, plotH) {
  if (
    rawMillions === null ||
    typeof rawMillions !== "number" ||
    !Number.isFinite(rawMillions)
  ) {
    return { kind: "unknown", y: null, height: 0, signedMillions: null };
  }
  if (rawMillions === 0) {
    return { kind: "zero", y: baselineY, height: 0, signedMillions: 0 };
  }
  const magnitude = rawMillions < 0 ? -rawMillions : rawMillions;
  const height = Math.max(2, (magnitude / maxAbs) * plotH);
  if (rawMillions > 0) {
    return {
      kind: "positive",
      y: baselineY - height,
      height,
      signedMillions: rawMillions,
    };
  }
  return {
    kind: "negative",
    y: baselineY,
    height,
    signedMillions: rawMillions,
  };
}

function nestedScopeOk(scope, expected) {
  if (!scope || typeof scope !== "object" || !expected) return false;
  if (canonical(scope) !== canonical(expected)) return false;
  if (scope.status === "unknown") {
    return scope.raw === null && scope.signed_raw === null;
  }
  if (scope.status !== "measured" || typeof scope.raw !== "number") return false;
  if (scope.signed_raw !== signedRaw(scope.raw)) return false;
  if (scope.signed_millions !== signedMillions(scope.raw)) return false;
  if (scope.single_quarter !== false || scope.ttm !== false) return false;
  if (scope.cumulative !== true) return false;
  return true;
}

function nestedPayloadOk(payload) {
  if (!payload || typeof payload !== "object") return "unavailable";
  if (payload.schema_id !== AMD_CASH_SCHEMA || payload.as_of !== AMD_CASH_AS_OF) {
    return "schema_or_cutoff";
  }
  if (payload.ticker !== AMD_CASH_TICKER || payload.cik !== AMD_CASH_CIK) {
    return "identity_mismatch";
  }
  const identity = payload.identity;
  if (
    !identity ||
    identity.ticker !== AMD_CASH_TICKER ||
    identity.cik !== AMD_CASH_CIK ||
    identity.sec_name !== "ADVANCED MICRO DEVICES INC" ||
    identity.facts_entity !== "ADVANCED MICRO DEVICES INC" ||
    identity.historical_pit !== false
  ) {
    return "identity_mismatch";
  }
  if (
    payload.status !== "descriptive" ||
    payload.official_reconciliation !== false ||
    payload.lane !== "tagged_cumulative_cash_scopes"
  ) {
    return "descriptive_status_mismatch";
  }
  if (
    payload.official_candidate_ocf !== null ||
    payload.official_candidate_ocf_status !== "unknown" ||
    payload.chosen_alias !== null
  ) {
    return "official_or_alias_claimed";
  }
  if (
    payload.face_captions_present !== false ||
    payload.conventional_fcf !== null
  ) {
    return "face_or_fcf_claimed";
  }
  if (
    payload.pit_certified !== false ||
    payload.pit_eligible !== false ||
    payload.backtest_eligible !== false ||
    payload.promotion !== false ||
    payload.alpha !== null
  ) {
    return "eligibility_mismatch";
  }
  if (!Array.isArray(payload.periods) || payload.periods.length !== 4) {
    return "period_count_mismatch";
  }
  const ends = payload.periods.map((period) => period && period.end);
  if (new Set(ends).size !== 4) return "duplicate_period_rows";
  if (ends.join("|") !== EXPECTED_ENDS.join("|")) return "period_scope_mismatch";
  const q1 = payload.periods[0];
  if (
    !q1 ||
    !q1.scopes ||
    q1.scopes.continuing.raw !== null ||
    q1.scopes.discontinued.raw !== null ||
    q1.scopes.continuing.status !== "unknown" ||
    q1.scopes.discontinued.status !== "unknown"
  ) {
    return "q1_scope_inferred";
  }
  for (let index = 0; index < 4; index += 1) {
    const period = payload.periods[index];
    const reviewed = REVIEWED.periods[index];
    if (!period || period.label !== EXPECTED_LABELS[index]) {
      return "period_scope_mismatch";
    }
    if (period.single_quarter !== false || period.ttm !== false) {
      return "interval_or_ttm_claimed";
    }
    if (period.official_candidate_ocf !== null) return "official_value_claimed";
    if (!period.scopes || typeof period.scopes !== "object") {
      return "missing_scope_rows";
    }
    for (const key of SCOPE_KEYS) {
      if (!nestedScopeOk(period.scopes[key], reviewed.scopes[key])) {
        return "nested_scope_mismatch";
      }
    }
  }
  return null;
}

export function classifyAmdTaggedCashScopes(payload, ...callerAuthority) {
  if (callerAuthority.length > 0) {
    return { ok: false, reason: "caller_canonical_rejected" };
  }
  if (!REVIEWED || typeof REVIEWED !== "object" || !Object.isFrozen(REVIEWED)) {
    return { ok: false, reason: "pinned_canonical_missing" };
  }
  if (!payload || typeof payload !== "object") {
    return { ok: false, reason: "unavailable" };
  }
  if (payload.payload_digest !== AMD_CASH_DIGEST) {
    return { ok: false, reason: "digest_mismatch" };
  }
  if (payloadDigest(payload) !== AMD_CASH_DIGEST) {
    return { ok: false, reason: "digest_mismatch" };
  }
  if (canonical(payload) !== canonical(REVIEWED)) {
    return { ok: false, reason: "canonical_mismatch" };
  }
  const nested = nestedPayloadOk(payload);
  if (nested) return { ok: false, reason: nested };
  if (AMD_CASH_SHA256 !== "e4427a5beeb43c7d0bf63067156b88358b23d5f9aa3fd0e735057bd06ba585ec") {
    return { ok: false, reason: "pinned_canonical_missing" };
  }
  return { ok: true, data: deepFreeze(JSON.parse(JSON.stringify(REVIEWED))) };
}

export function researchAmdTaggedCashScopesHtml(payload, ...callerAuthority) {
  const classified = classifyAmdTaggedCashScopes(payload, ...callerAuthority);
  if (!classified.ok) {
    return `<section class="atc-root" data-atc-status="unknown"><h2>AMD tagged cash scopes</h2><p class="atc-unknown">${UNKNOWN}</p><p>${escapeHtml(classified.reason)}</p></section>`;
  }
  const data = classified.data;
  const rows = data.periods
    .map((period) => {
      const identity =
        period.scope_identity && period.scope_identity.exact
          ? "exact"
          : UNKNOWN;
      const elapsed = elapsedDays(period.start, period.end);
      return `<tr>
        <td>${escapeHtml(period.label)}</td>
        <td>${escapeHtml(period.start)}</td>
        <td>${escapeHtml(period.end)}</td>
        <td>${escapeHtml(elapsed === null ? UNKNOWN : `${elapsed} (end − start)`)}</td>
        <td>${escapeHtml(scopeCell(period.scopes.total))}</td>
        <td>${escapeHtml(scopeCell(period.scopes.continuing))}</td>
        <td>${escapeHtml(scopeCell(period.scopes.discontinued))}</td>
        <td>${escapeHtml(identity)}</td>
        <td>${escapeHtml(period.accn)}</td>
        <td>${escapeHtml(period.filed)}</td>
        <td>${escapeHtml(period.accepted_at)}</td>
      </tr>`;
    })
    .join("");
  const cards = data.periods
    .map((period) => {
      const identity =
        period.scope_identity && period.scope_identity.exact
          ? "exact"
          : UNKNOWN;
      return `<article class="atc-card">
        <h3>${escapeHtml(period.label)}</h3>
        <p>${escapeHtml(periodWindow(period))}</p>
        <p>Total ${escapeHtml(scopeCell(period.scopes.total))} · Continuing ${escapeHtml(scopeCell(period.scopes.continuing))} · Discontinued ${escapeHtml(scopeCell(period.scopes.discontinued))}</p>
        <p>C+D vs total ${escapeHtml(identity)}</p>
        <p>${escapeHtml(period.accn)} · filed ${escapeHtml(period.filed)} · accepted ${escapeHtml(period.accepted_at)}</p>
      </article>`;
    })
    .join("");
  const tags = Object.entries(data.scope_tags)
    .map(
      ([scope, tag]) =>
        `<li><strong>${escapeHtml(scope)}</strong> ${escapeHtml(tag)} · taxonomy label ${escapeHtml(data.scope_labels[scope])} · face caption ${UNKNOWN}</li>`,
    )
    .join("");
  return `<section class="atc-root" data-atc-status="descriptive">
    <p class="atc-kicker">Isolated tagged cash-scope view. Later integration only. Not official reconciliation.</p>
    <h2>AMD tagged cumulative cash scopes</h2>
    <p class="atc-lead">CIK ${escapeHtml(data.cik)}. Cutoff ${escapeHtml(data.as_of)}. Official candidate operating cash flow remains ${UNKNOWN}. No alias chosen.</p>
    <dl class="atc-id">
      <dt>Lane</dt><dd>Original tagged cumulative total vs continuing vs discontinued cash USD</dd>
      <dt>Face captions</dt><dd>${UNKNOWN} · local 10-K/10-Q HTML absent</dd>
      <dt>Official candidate OCF</dt><dd>${UNKNOWN}</dd>
      <dt>PIT eligibility</dt><dd>false</dd>
      <dt>Conventional FCF</dt><dd>${UNKNOWN}</dd>
    </dl>
    <div class="atc-cards">${cards}</div>
    <div class="atc-table-wrap">
      <table class="atc-table">
        <thead>
          <tr>
            <th>Cumulative period</th>
            <th>Start</th>
            <th>End</th>
            <th>Elapsed days</th>
            <th>Total</th>
            <th>Continuing</th>
            <th>Discontinued</th>
            <th>C+D vs total</th>
            <th>Accession</th>
            <th>Filed</th>
            <th>Accepted</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    <p class="atc-legend">Amounts are signed USD millions from original tagged cumulative prints. Missing is not zero.</p>
    <ul class="atc-tags">${tags}</ul>
    <p class="atc-note">Q1 YTD equals the first-quarter interval. This view is not a derived standalone quarter series. Q1 continuing and discontinued stay ${UNKNOWN}. H1, 9-month, and FY amounts are cumulative YTD/FY, not single quarters and not TTM.</p>
  </section>`;
}
