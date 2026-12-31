import { JOLTS_CANONICAL as PINNED } from "./joltsCanonical.js";

export const JOLTS_SCHEMA = "research_jolts_v1";
export const JOLTS_DIGEST = "30485e45326c7583fe03f843f42989960e38a5a3d26fb047a48bc59553583779";
export const JOLTS_AS_OF = "2026-12-29";

const esc = (value) =>
  String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");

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
  for (const key of Object.keys(value)) deepFreeze(value[key]);
  return Object.freeze(value);
}

deepFreeze(PINNED);

export function classifyJolts(payload, callerTrustedIgnored) {
  void callerTrustedIgnored;
  const incoming = payload?.data || payload;
  if (!incoming || canonical(incoming) !== canonical(PINNED)) return { ok: false, reason: "canonical_mismatch" };
  if (incoming.schema_id !== JOLTS_SCHEMA || incoming.as_of !== JOLTS_AS_OF) return { ok: false, reason: "scope_mismatch" };
  if (incoming.authorized !== true || incoming.audience !== "operator") return { ok: false, reason: "operator_required" };
  if (incoming.payload_digest !== JOLTS_DIGEST || incoming.raw_values !== 204 || incoming.derived_comparisons !== 330) {
    return { ok: false, reason: "pin_mismatch" };
  }
  if (incoming.promotion !== false || incoming.pit_certified !== false || incoming.alpha_claim !== false) {
    return { ok: false, reason: "flag_mismatch" };
  }
  if (!Array.isArray(incoming.series) || incoming.series.length !== 6) return { ok: false, reason: "series_mismatch" };
  if (!Array.isArray(incoming.catalog_warnings) || incoming.catalog_warnings.length !== 6) {
    return { ok: false, reason: "warning_mismatch" };
  }
  return { ok: true, data: PINNED };
}

function changeText(row) {
  if (row.kind === "level") {
    const mom = row.mom == null ? "Unknown" : `${row.mom} thousand`;
    const yoy = row.yoy == null ? "Unknown" : `${Number(row.yoy).toFixed(2)}%`;
    return `MoM ${mom}; YoY ${yoy}`;
  }
  const mom = row.mom == null ? "Unknown" : `${row.mom} pp`;
  const yoy = row.yoy == null ? "Unknown" : `${row.yoy} pp`;
  return `MoM ${mom}; YoY ${yoy}`;
}

function latestCard(row) {
  const unit = row.kind === "level" ? `${row.value} thousand` : `${row.value}%`;
  return `<article class="jolts-card" tabindex="0" aria-label="${esc(row.name)} ${esc(row.month)}">
    <h3>${esc(row.name)}</h3>
    <p class="jolts-muted">${esc(row.series_id)} · ${esc(row.timing)} · ${esc(row.unit)}</p>
    <p class="jolts-value">${esc(unit)}</p>
    <p>${esc(row.footnote_label)} · ${esc(row.month)}</p>
    <p>${esc(changeText(row))}</p>
  </article>`;
}

export function joltsHtml(payload) {
  const checked = classifyJolts(payload);
  if (!checked.ok) {
    return '<section class="jolts-panel"><h2>BLS JOLTS</h2><p class="jolts-unknown" role="status">Unknown: pinned JOLTS receipt unavailable.</p></section>';
  }
  const data = checked.data;
  const latest = Object.fromEntries(data.latest.map((row) => [row.series_id, row]));
  return `<section class="jolts-panel" aria-label="BLS JOLTS national nonfarm">
    <h2>BLS JOLTS · national total nonfarm, seasonally adjusted</h2>
    <p class="jolts-muted">Future-only research panel. Source cutoff Dec 29, 2026 (2026-12-29). Latest observation Oct 2026 (2026-10) within this pinned historical receipt, not latest-live. Openings are a stock on the last business day. Hires and quits are monthly flows. Quits are voluntary separations, not layoffs. Openings rate denominator is employment plus openings. Hires and quits rate denominators are employment. Level YoY is a percent change. Rate changes are percentage points. Latest vintage after the stated release, not PIT. API revision clock Unknown. No alpha.</p>
    <p>October 2026 preliminary observation: openings ${esc(latest.JTS000000000000000JOL.value)} thousand / ${esc(latest.JTS000000000000000JOR.value)}%; hires ${esc(latest.JTS000000000000000HIL.value)} thousand / ${esc(latest.JTS000000000000000HIR.value)}%; quits ${esc(latest.JTS000000000000000QUL.value)} thousand / ${esc(latest.JTS000000000000000QUR.value)}%.</p>
    <p class="jolts-muted">Retrieval ${esc(data.retrieval_utc_start)} to ${esc(data.retrieval_utc_end)}. Stated release ${esc(data.stated_release_id)} at ${esc(data.stated_release_time)}. Official series IDs confirmed by rendered release crosscheck. Catalog warnings remain. Historical receipt only.</p>
    <div class="jolts-grid">${data.latest.map(latestCard).join("")}</div>
    <h3>API catalog warnings</h3>
    <ul class="jolts-warnings">${data.catalog_warnings.map((item) => `<li>${esc(item)}</li>`).join("")}</ul>
    <p class="jolts-unknown"><strong>Unknown:</strong> point-in-time vintage and exact API revision clock. 204 raw values and 330 derived comparisons. Missing January 2024 month-over-month bases stay null.</p>
  </section>`;
}

export function renderJolts(host, payload) {
  const checked = classifyJolts(payload);
  if (host) host.innerHTML = joltsHtml(payload);
  return checked;
}

export function createJoltsRequestGate() {
  let generation = 0;
  let disposed = false;
  return Object.freeze({
    invalidate() {
      generation += 1;
    },
    dispose() {
      disposed = true;
      generation += 1;
    },
    async request(read, commit) {
      if (disposed) return false;
      const ticket = ++generation;
      try {
        const payload = await read();
        if (disposed || ticket !== generation) return false;
        const checked = classifyJolts(payload);
        if (disposed || ticket !== generation) return false;
        commit(checked.ok ? checked.data : null);
        return checked.ok;
      } catch {
        if (disposed || ticket !== generation) return false;
        commit(null);
        return false;
      }
    },
  });
}
