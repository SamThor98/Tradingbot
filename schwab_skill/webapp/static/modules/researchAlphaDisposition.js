/**
 * Alpha disposition evidence card: what happened to each candidate, and why.
 *
 * Pure HTML from GET /api/research-desk/alpha-disposition-evidence. No fetch,
 * no ranking, no promotion, no orders. Every figure comes from the payload.
 */

import { htmlText } from "./format.js";

export const ALPHA_DISPOSITION_SCHEMA_ID = "alpha_disposition_evidence_v1";
export const ALPHA_DISPOSITION_PATH = "/api/research-desk/alpha-disposition-evidence";
export const ALPHA_DISPOSITION_CSS_HREF = "/static/researchAlphaDisposition.css";

const GROUPS = Object.freeze([
  ["rejected", "Rejected"],
  ["data_blocked", "Data-blocked"],
  ["future_unmeasured", "Future, unmeasured"],
  ["diagnostic_not_actionable", "Diagnostic, not actionable"],
  ["unknown", "Unknown"],
]);
const SOURCE_STATES = Object.freeze({
  unchanged: "Unchanged since review",
  changed_since_review: "Changed since review",
  not_present: "Not on this machine, not rechecked",
  unreadable: "Could not be read, not rechecked",
});
const REASONS = Object.freeze({
  evidence_file_missing: "The reviewed evidence file is not installed on this machine.",
  evidence_file_unreadable: "The reviewed evidence file could not be read.",
  evidence_pin_missing: "The evidence pin file is not installed on this machine.",
  evidence_pin_unreadable: "The evidence pin file could not be read.",
  evidence_pin_invalid: "The evidence pin file is malformed.",
  evidence_pin_mismatch: "The evidence pin does not match the envelope sources.",
  evidence_hash_mismatch: "The evidence file does not match the reviewed version.",
  evidence_malformed: "The evidence file is malformed.",
  evidence_contract_mismatch: "The evidence file does not follow the reviewed format.",
  evidence_after_as_of: "The evidence was reviewed after the requested as-of date.",
  invalid_as_of: "The as-of date is not valid.",
  unexpected_query_parameter: "The request carried an unsupported parameter.",
});

function isObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

export function alphaDispositionPath(asOf = "") {
  return asOf ? `${ALPHA_DISPOSITION_PATH}?as_of=${encodeURIComponent(asOf)}` : ALPHA_DISPOSITION_PATH;
}

/** Fail closed unless the payload is the research-only shape this card knows. */
export function classifyAlphaDispositionPayload(payload) {
  if (!isObject(payload)) return { ok: false, reason: "Response data was missing." };
  if (payload.schema_id !== ALPHA_DISPOSITION_SCHEMA_ID) {
    return { ok: false, reason: "The response format is not supported by this card." };
  }
  if (payload.ok !== true) {
    return { ok: false, reason: REASONS[payload.reason] || payload.reason || "No reason was given." };
  }
  const researchOnly =
    payload.research_only === true &&
    payload.read_only === true &&
    payload.promotion === false &&
    payload.alpha_claim === false &&
    payload.profitability_claim === false &&
    payload.cross_strategy_ranking === null;
  if (!researchOnly) return { ok: false, reason: "The response is not marked research-only." };
  const known = new Set(GROUPS.map(([key]) => key));
  const rowsOk =
    typeof payload.as_of === "string" &&
    isObject(payload.counts) &&
    Array.isArray(payload.sources) &&
    Array.isArray(payload.changed_source_ids) &&
    Array.isArray(payload.unverified_source_ids) &&
    Array.isArray(payload.items) &&
    payload.items.length > 0 &&
    payload.items.every(
      (item) => isObject(item) && known.has(item.disposition) && item.promotion === false && Array.isArray(item.source_ids),
    ) &&
    GROUPS.every(([key]) => payload.counts[key] === payload.items.filter((item) => item.disposition === key).length);
  if (!rowsOk) return { ok: false, reason: "The response rows and counts do not agree." };
  return { ok: true, reason: "" };
}

function label(key) {
  const text = String(key).replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function floorHtml(value) {
  return typeof value === "number" ? htmlText(value.toFixed(2)) : "Unknown";
}

/** Round for reading and keep the stored value in the title. */
function valueHtml(value) {
  if (value === null || value === undefined || value === "") return "Unknown";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number") {
    if (Number.isInteger(value)) return htmlText(value);
    return `<span title="${htmlText(value)}">${htmlText(Number(value.toPrecision(4)))}</span>`;
  }
  if (Array.isArray(value)) return value.map((entry) => valueHtml(entry)).join(", ");
  return htmlText(value);
}

function factsHtml(facts) {
  const rows = [];
  const nested = [];
  for (const [key, value] of Object.entries(facts)) {
    if (Array.isArray(value) && value.some(isObject)) nested.push([label(key), value.filter(isObject)]);
    else if (isObject(value)) nested.push([label(key), [value]]);
    else rows.push(`<div><dt>${htmlText(label(key))}</dt><dd>${valueHtml(value)}</dd></div>`);
  }
  const lists = nested
    .map(
      ([title, entries]) =>
        `<h6>${htmlText(title)}</h6>${entries.map((entry) => `<div class="rad-entry">${factsHtml(entry)}</div>`).join("")}`,
    )
    .join("");
  return `${rows.length ? `<dl class="rad-facts">${rows.join("")}</dl>` : ""}${lists}`;
}

function sourceHtml(source) {
  const state = SOURCE_STATES[source.current_state] || "Unknown";
  return `<li data-rad-source-state="${htmlText(source.current_state)}">
    <strong>${htmlText(source.id)}</strong> <code>${htmlText(source.relpath)}</code>
    <span>${htmlText(label(source.source_clock_kind || "clock"))}: ${htmlText(source.source_clock)}</span>
    <span>SHA-256 <code title="${htmlText(source.sha256)}">${htmlText(String(source.sha256).slice(0, 12))}</code></span>
    <span class="rad-source-state">${htmlText(state)}</span>
  </li>`;
}

function itemHtml(item, sourcesById) {
  const changed = Array.isArray(item.changed_source_ids) ? item.changed_source_ids : [];
  const unverified = Array.isArray(item.unverified_source_ids) ? item.unverified_source_ids : [];
  const sources = item.source_ids.map((id) => sourcesById.get(id)).filter(Boolean);
  return `<article class="rad-item" data-rad-id="${htmlText(item.id)}">
    <h5>${htmlText(item.id)}</h5>
    <p>${htmlText(item.why)}</p>
    ${changed.length ? `<p class="rad-warn">Evidence changed since this review: ${htmlText(changed.join(", "))}. The figures below are from the review, not current.</p>` : ""}
    ${unverified.length ? `<p class="rad-warn">Evidence not rechecked since this review: ${htmlText(unverified.join(", "))}.</p>` : ""}
    <p><strong>What would change this:</strong> ${htmlText(item.actionable_when || "Not stored")}</p>
    <details>
      <summary>Evidence and sources</summary>
      <p>Stored result: ${htmlText(item.source_result || "Unknown")}. Holdout: ${htmlText(item.holdout_status || "Unknown")}.</p>
      ${item.prereg_text ? `<p>Preregistered as: ${htmlText(item.prereg_text)}</p>` : ""}
      ${item.unknown_reason ? `<p>Unknown because: ${htmlText(item.unknown_reason)}</p>` : ""}
      <h6>Measured</h6>
      ${isObject(item.measured) ? factsHtml(item.measured) : "<p>No measured result is stored. That is not a zero.</p>"}
      ${isObject(item.scope) ? `<h6>Study scope</h6>${factsHtml(item.scope)}` : ""}
      <h6>Sources</h6>
      <ul class="rad-sources">${sources.map(sourceHtml).join("")}</ul>
    </details>
  </article>`;
}

export function alphaDispositionUnavailableHtml(reason) {
  return `<section class="rad" data-rad-status="unavailable">
    <p class="rad-banner" role="status">Unavailable. ${htmlText(reason || "No reason was given.")}</p>
    <p>No candidate dispositions are shown, and none should be assumed.</p>
  </section>`;
}

export function researchAlphaDispositionHtml(payload) {
  const gate = classifyAlphaDispositionPayload(payload);
  if (!gate.ok) return alphaDispositionUnavailableHtml(gate.reason);
  const sourcesById = new Map(payload.sources.map((source) => [source.id, source]));
  const changed = payload.changed_source_ids;
  const unverified = payload.unverified_source_ids;
  const floors = isObject(payload.gate)
    ? `<p>Promotion floors: mean profit factor ${floorHtml(payload.gate.pf_mean)}, worst-era profit factor ${floorHtml(payload.gate.worst_era_pf)}. Clearing them is necessary but does not promote anything.</p>`
    : "";
  const tiles = GROUPS.map(
    ([key, title]) => `<div class="rad-kpi"><span>${title}</span><strong>${htmlText(payload.counts[key])}</strong></div>`,
  ).join("");
  const groups = GROUPS.map(([key, title]) => {
    const rows = payload.items.filter((item) => item.disposition === key);
    if (!rows.length) return "";
    return `<section class="rad-group" data-rad-group="${key}">
      <h4>${title} (${rows.length})</h4>
      ${rows.map((item) => itemHtml(item, sourcesById)).join("")}
    </section>`;
  }).join("");
  return `<section class="rad" data-rad-status="${htmlText(payload.status)}">
    <p class="rad-banner">Research only. No candidate here is promoted or tradeable.</p>
    <p>Evidence as of ${htmlText(payload.as_of)} (New York date). Candidates are grouped by outcome, not ranked, and figures from different studies are not comparable.</p>
    ${changed.length ? `<p class="rad-warn" role="status">Source files changed since this review: ${htmlText(changed.join(", "))}. Candidates that cite them are marked.</p>` : ""}
    ${unverified.length ? `<p class="rad-warn" role="status">${unverified.length} of ${payload.sources.length} source files could not be rechecked on this machine. Candidates that cite them are marked.</p>` : ""}
    <div class="rad-kpis">${tiles}</div>
    ${floors}
    ${groups}
  </section>`;
}
