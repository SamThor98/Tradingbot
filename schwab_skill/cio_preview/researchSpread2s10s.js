/**
 * Compact signed 2s10s Market Terrain card.
 * Unknown stays Unknown. Not TLT. Latest vintage, not PIT.
 */

const SCHEMA_ID = "research_spread_2s10s_v1";
const CUTOFF = "2026-12-29";
const DATE_DIGEST = "03b1a321c006b6e423353dae0c95470438544ff34b5b67ec094326b567bb94a0";
const DGS2_SHA = "821b8e86cb4a40ae6f56c2febf0936bd6d34ff76f518370389c21bf398cba2f7";
const DGS10_SHA = "015e86dde480d11c47e969556da4707e626f0f81b47e75a96b80008bc17b6531";

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function validateSpread2s10sPayload(payload) {
  if (!isPlainObject(payload)) return { ok: false };
  if (payload.schema_id !== SCHEMA_ID || payload.status !== "ok" || payload.authorized !== true) return { ok: false };
  if (payload.as_of !== CUTOFF || payload.promotion !== false || payload.tlt_proxy !== false) return { ok: false };
  if (payload.forward_fill !== false || payload.latest_vintage_not_pit !== true) return { ok: false };
  if (payload.h15_expected_through_cutoff !== 81 || payload.paired_valid !== 80) return { ok: false };
  if (payload.consecutive_changes !== 79 || payload.date_digest !== DATE_DIGEST) return { ok: false };
  if (payload.latest_date !== "2026-12-28" || payload.prior_date !== "2026-12-24") return { ok: false };
  if (payload.dgs10 !== 5.04 || payload.dgs2 !== 4.85 || payload.spread_bp !== 19) return { ok: false };
  if (payload.prior_spread_bp !== 19 || payload.change_bp !== 0) return { ok: false };
  if (payload.signed_spread !== "+19 bp" || payload.missing_cutoff_print !== true) return { ok: false };
  if (payload.first_spread_bp !== 40 || payload.min_spread_bp !== 14 || payload.max_spread_bp !== 51) return { ok: false };
  if (!Array.isArray(payload.min_dates) || payload.min_dates.join(",") !== "2026-12-09,2026-12-11,2026-12-14") {
    return { ok: false };
  }
  if (!Array.isArray(payload.max_dates) || payload.max_dates.join(",") !== "2026-10-07") return { ok: false };
  const sources = payload.sources;
  if (!isPlainObject(sources) || sources.dgs2?.sha256 !== DGS2_SHA || sources.dgs10?.sha256 !== DGS10_SHA) {
    return { ok: false };
  }
  if (sources.dgs2?.bytes !== 1362 || sources.dgs10?.bytes !== 1363) return { ok: false };
  if (sources.dgs2?.retrieved_at !== "2026-12-30T03:36:55.587210Z") return { ok: false };
  if (sources.dgs10?.retrieved_at !== "2026-12-30T03:36:54.940318Z") return { ok: false };
  return { ok: true };
}

export function researchSpread2s10sHtml(payload) {
  const checked = validateSpread2s10sPayload(payload);
  if (!checked.ok) {
    return `<article class="cio-preview-macro-card" data-spread-2s10s="unknown"><strong>2s10s</strong><span class="mono-nums">Unknown</span><small>Signed DGS10 minus DGS2. Missing stays Unknown. Not TLT. Latest vintage, not PIT.</small></article>`;
  }
  return `<article class="cio-preview-macro-card" data-spread-2s10s="ok"><strong>2s10s</strong><span class="mono-nums">${escapeHtml(payload.signed_spread)}</span><small>Dec 28 ${escapeHtml(String(payload.dgs10))}% − ${escapeHtml(String(payload.dgs2))}% · prior Dec 24 +19 bp flat · no Dec 29 · first +40 · min +14 · max +51 · 80 paired · not PIT · not TLT</small></article>`;
}
