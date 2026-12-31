/**
 * Public FRED macro-source renderer.
 * Pure HTML plus an event binder. No fetch, no fabricated prints, no orders.
 *
 * Root integration (do not edit consumers in this file):
 *   import { researchMacroSourcesHtml, bindResearchMacroSources } from "./modules/researchMacroSources.js";
 *   host.innerHTML = researchMacroSourcesHtml(payload, uiState);
 *   bindResearchMacroSources(host, handlers);
 *
 * Expected payload schema_id: research_macro_sources_v1.
 * Missing numbers stay Unknown. A stored zero stays zero.
 * Unauthorized, wrong-schema, promoted, or malformed mixed payloads stay unavailable.
 */

import { escapeHtml, safeHttpUrl } from "./format.js";

export const RESEARCH_MACRO_SOURCES_HEADING = "What did rates, oil, and the dollar actually print?";
export const RESEARCH_MACRO_SOURCES_SCHEMA_ID = "research_macro_sources_v1";
export const RESEARCH_MACRO_SERIES = Object.freeze(["DGS10", "DGS2", "DCOILWTICO", "DTWEXBGS"]);
export const RESEARCH_MACRO_HORIZONS = Object.freeze([1, 5, 20]);
export const UNKNOWN = "Unknown";
export const RESEARCH_MACRO_BASIS = Object.freeze({
  DGS10: "basis_points",
  DGS2: "basis_points",
  DCOILWTICO: "percent",
  DTWEXBGS: "percent",
});

const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const ISO_RE =
  /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})$/;

const STANDING_LIMITS = Object.freeze([
  "Latest-vintage FRED prints are not a point-in-time reconstruction.",
  "Observation date is the dated print. Retrieval date is when the CSV bytes were saved.",
  "Missing dates stay missing. They are not imputed.",
  "Rate changes are basis points. Oil and the broad dollar change in percent over observed sessions.",
  "WTI Cushing spot is not USO. DGS10 is not TLT. The broad dollar index is not UUP.",
  "No alpha, causal forecast, trading decision, or promotion.",
]);

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function listRows(value) {
  return Array.isArray(value) ? value.filter((row) => isPlainObject(row)) : [];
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

export function measuredNumber(value) {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value !== "string") return null;
  const raw = value.trim();
  if (!raw || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(raw)) return null;
  const number = Number(raw);
  return Number.isFinite(number) ? number : null;
}

export function formatMeasured(value, digits = 4) {
  const number = measuredNumber(value);
  if (number == null) return UNKNOWN;
  if (Number.isInteger(number)) return String(number);
  return String(Number(number.toFixed(digits)));
}

function realCalendarDate(year, month, day) {
  const stamp = new Date(Date.UTC(year, month - 1, day));
  return stamp.getUTCFullYear() === year && stamp.getUTCMonth() === month - 1 && stamp.getUTCDate() === day;
}

export function measuredDate(value) {
  if (typeof value !== "string") return "";
  const raw = value.trim();
  const match = DATE_RE.exec(raw);
  if (!match) return "";
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  return realCalendarDate(year, month, day) ? raw : "";
}

export function measuredAwareClock(value) {
  if (typeof value !== "string") return "";
  const raw = value.trim();
  const match = ISO_RE.exec(raw);
  if (!match) return "";
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  if (!realCalendarDate(year, month, day)) return "";
  const hour = Number(match[4]);
  const minute = Number(match[5]);
  const second = Number(match[6]);
  if (hour > 23 || minute > 59 || second > 59) return "";
  return raw;
}

export function measuredClock(value) {
  return measuredDate(value) || measuredAwareClock(value);
}

function expectedBasis(seriesId) {
  return RESEARCH_MACRO_BASIS[seriesId] || "";
}

const MALICIOUS_RE = /<\s*script|javascript:|onerror\s*=|onload\s*=|<\s*iframe/i;

function textMalicious(value) {
  return typeof value === "string" && MALICIOUS_RE.test(value);
}

function seriesMalformed(series) {
  if (!isPlainObject(series)) return true;
  const seriesId = typeof series.id === "string" ? series.id.trim() : "";
  if (!RESEARCH_MACRO_SERIES.includes(seriesId)) return true;
  if (series.change_basis !== expectedBasis(seriesId)) return true;
  if ([series.label, series.citation, series.source_url, series.csv_url, series.license_tag, series.kind, series.unit].some(textMalicious)) {
    return true;
  }
  if (series.observation_date != null && series.observation_date !== "" && !measuredDate(series.observation_date)) {
    return true;
  }
  if (series.retrieval_date != null && series.retrieval_date !== "" && !measuredDate(series.retrieval_date)) {
    return true;
  }
  if (series.retrieved_at != null && series.retrieved_at !== "" && !measuredAwareClock(series.retrieved_at)) {
    return true;
  }
  if (series.level != null && measuredNumber(series.level) == null) return true;
  return false;
}

function payloadGate(payload) {
  if (!isPlainObject(payload)) return { ok: false, reason: "Macro sources are unavailable.", status: "unavailable" };
  if (payload.schema_id !== RESEARCH_MACRO_SOURCES_SCHEMA_ID) {
    return { ok: false, reason: "invalid_schema", status: "invalid" };
  }
  if (payload.promotion !== false) {
    return { ok: false, reason: "promotion_forbidden", status: "rejected" };
  }
  if (payload.audience !== "operator" || payload.authorized !== true) {
    return {
      ok: false,
      reason: payload.reason || "unauthorized",
      status: payload.status === "invalid" ? "invalid" : "unavailable",
    };
  }
  if (payload.status === "unavailable" || payload.status === "invalid" || payload.status === "rejected") {
    return { ok: false, reason: payload.reason || String(payload.status), status: String(payload.status) };
  }
  if (!measuredDate(payload.as_of)) return { ok: false, reason: "invalid_as_of", status: "invalid" };
  if (payload.retrieved_at != null && payload.retrieved_at !== "" && !measuredAwareClock(payload.retrieved_at)) {
    return { ok: false, reason: "invalid_retrieval_clock", status: "invalid" };
  }
  const series = Array.isArray(payload.series) ? payload.series : [];
  if (series.some((row) => seriesMalformed(row))) {
    return { ok: false, reason: "malformed_macro_series", status: "unavailable" };
  }
  return { ok: true, reason: "", status: displayText(payload.status, "unknown").toLowerCase() };
}

function clockHtml(value, kind = "any") {
  const clock = kind === "date" ? measuredDate(value) : kind === "aware" ? measuredAwareClock(value) : measuredClock(value);
  if (!clock) return `<span class="rms-unknown">${UNKNOWN}</span>`;
  return `<time datetime="${escapeHtml(clock)}" title="${escapeHtml(clock)}">${escapeHtml(clock)}</time>`;
}

function linkHtml(url, label) {
  const safe = safeHttpUrl(url);
  if (!safe || !safe.startsWith("https://fred.stlouisfed.org/")) {
    return `<span class="rms-unknown">No original FRED link</span>`;
  }
  return `<a href="${escapeHtml(safe)}" rel="noopener noreferrer">${html(label || "FRED series")}</a>`;
}

function kpiHtml(label, value, hint) {
  return `<article class="rms-kpi"><span>${html(label)}</span><strong class="mono-nums">${html(value)}</strong><small>${html(hint)}</small></article>`;
}

function changeLabel(horizon, series) {
  const row = isPlainObject(series?.horizons) ? series.horizons[String(horizon)] : null;
  if (!isPlainObject(row) || row.status !== "ok") return UNKNOWN;
  const basis = expectedBasis(series.id);
  if (!basis || series.change_basis !== basis) return UNKNOWN;
  if (basis === "basis_points") {
    const bp = measuredNumber(row.change_bp);
    return bp == null ? UNKNOWN : `${formatMeasured(bp, 2)} bp`;
  }
  if (basis === "percent") {
    const pct = measuredNumber(row.change_pct);
    return pct == null ? UNKNOWN : `${formatMeasured(pct, 4)}%`;
  }
  return UNKNOWN;
}

function seriesCardHtml(series, horizon) {
  const status = displayText(series.status, "unavailable");
  const notEq = Array.isArray(series.not_equivalent_to) ? series.not_equivalent_to.filter(Boolean) : [];
  const missing = Array.isArray(series.missing_dates) ? series.missing_dates.filter(Boolean) : [];
  const caveats = [];
  if (series.stale === true) caveats.push("Latest observation is before the as-of cutoff.");
  if (series.missing_imputed === true) caveats.push("Imputation flag is set; this renderer still does not fill gaps.");
  return `<article class="rms-card" data-series-id="${html(series.id, "")}" data-series-status="${html(status)}">
    <header>
      <p class="rms-kicker">${html(series.kind, "series")} · ${html(series.id, "")}</p>
      <h3>${html(series.label)}</h3>
      <p class="rms-flag" data-series-state="${html(status)}">${html(status)}</p>
    </header>
    <dl class="rms-meta">
      <div><dt>Level</dt><dd class="mono-nums">${html(formatMeasured(series.level))} ${html(series.unit, "")}</dd></div>
      <div><dt>Observation date</dt><dd>${clockHtml(series.observation_date, "date")}</dd></div>
      <div><dt>Retrieval date</dt><dd>${clockHtml(series.retrieval_date, "date")}</dd></div>
      <div><dt>Retrieved at</dt><dd>${clockHtml(series.retrieved_at, "aware")}</dd></div>
      <div><dt>${html(String(horizon))}-session change</dt><dd class="mono-nums">${html(changeLabel(horizon, series))}</dd></div>
      <div><dt>Observed / missing</dt><dd class="mono-nums">${html(formatMeasured(series.n_observed, 0))} / ${html(formatMeasured(series.n_missing, 0))}</dd></div>
    </dl>
    <p class="rms-link">${linkHtml(series.source_url, "FRED series page")}</p>
    <p class="rms-citation">${html(series.citation)}</p>
    <p class="rms-license">${html(series.license_tag, "public domain: citation requested")}</p>
    ${notEq.length ? `<p class="rms-not-eq">Not equivalent to ${html(notEq.join(", "))}</p>` : ""}
    ${missing.length ? `<p class="rms-missing">Missing dates not imputed: ${html(missing.join(", "))}</p>` : `<p class="rms-missing">Missing dates not imputed: none listed</p>`}
    ${series.reason ? `<p class="rms-reason">${html(series.reason)}</p>` : ""}
    ${caveats.map((item) => `<p class="rms-notes">${html(item)}</p>`).join("")}
  </article>`;
}

function tableHtml(rows, horizon) {
  const body = rows
    .map((row) => {
      return `<tr data-series-id="${html(row.id, "")}">
        <th scope="row">${html(row.id)}</th>
        <td>${html(row.label)}</td>
        <td class="mono-nums">${html(formatMeasured(row.level))}</td>
        <td>${clockHtml(row.observation_date, "date")}</td>
        <td>${clockHtml(row.retrieval_date, "date")}</td>
        <td class="mono-nums">${html(changeLabel(horizon, row))}</td>
        <td>${html(row.change_basis)}</td>
        <td>${html(row.status)}</td>
      </tr>`;
    })
    .join("");
  return `<p class="rms-scroll-hint">Scroll sideways to see all columns.</p>
  <div class="rms-table-wrap" tabindex="0" role="region" aria-label="FRED macro sources">
    <table class="rms-table">
      <caption>Dated FRED prints. Observation date is not the retrieval clock. Missing dates are not imputed.</caption>
      <thead>
        <tr>
          <th scope="col">Series</th>
          <th scope="col">Label</th>
          <th scope="col">Level</th>
          <th scope="col">Observation date</th>
          <th scope="col">Retrieval date</th>
          <th scope="col">${html(String(horizon))}-session change</th>
          <th scope="col">Change basis</th>
          <th scope="col">Status</th>
        </tr>
      </thead>
      <tbody>${body || `<tr><td colspan="8">No macro series in this payload.</td></tr>`}</tbody>
    </table>
  </div>`;
}

function controlsHtml(uiState) {
  const horizon = RESEARCH_MACRO_HORIZONS.includes(Number(uiState.horizon)) ? Number(uiState.horizon) : 1;
  const options = RESEARCH_MACRO_HORIZONS.map(
    (value) =>
      `<label><input type="radio" name="rms-horizon" value="${value}" data-rms-horizon="${value}"${
        horizon === value ? " checked" : ""
      } /> ${value} observed session${value === 1 ? "" : "s"}</label>`,
  ).join("");
  return `<form class="rms-controls" data-rms-controls="1">${options}</form>`;
}

function docsHtml(payload) {
  const caveats = Array.isArray(payload.caveats) && payload.caveats.length ? payload.caveats : STANDING_LIMITS;
  return `<details class="rms-docs">
    <summary>Sources, vintage, and limits</summary>
    <p>${html(payload.observation_vs_retrieval, STANDING_LIMITS[0])}</p>
    <ul>${caveats.map((item) => `<li>${html(item)}</li>`).join("")}</ul>
    <p>License: ${html(payload.license_tag, "public domain: citation requested")}.</p>
  </details>`;
}

function closedHtml(reason, status) {
  const safeStatus = displayText(status, "unavailable").toLowerCase();
  return `<div class="research-macro-sources" data-rms-status="${escapeHtml(safeStatus)}">
    <header class="rms-hero">
      <p class="rms-kicker">APEX Macro Sources</p>
      <h2>${html(RESEARCH_MACRO_SOURCES_HEADING)}</h2>
      <p class="rms-lead">Rates, WTI Cushing spot, and the nominal broad dollar index from public FRED CSVs.</p>
      <p class="rms-banner" data-rms-banner="${escapeHtml(safeStatus)}">${html(reason || "Macro sources are unavailable.")}</p>
      <p class="rms-asof">As of ${clockHtml(null, "date")} · retrieved ${clockHtml(null, "aware")} · vintage ${html("latest_vintage_non_pit")}</p>
    </header>
    <div class="rms-kpis">
      ${kpiHtml("Measured series", UNKNOWN, "dated prints")}
      ${kpiHtml("As-of cutoff", UNKNOWN, "strict calendar date")}
      ${kpiHtml("Retrieval clock", UNKNOWN, "download time, not observation")}
      ${kpiHtml("Vintage", UNKNOWN, "latest vintage, not PIT")}
    </div>
    ${tableHtml([], 1)}
    <section class="rms-section" aria-labelledby="rms-series">
      <h3 id="rms-series">Series sources and caveats</h3>
      <div class="rms-cards"><p class="rms-unknown">No series rows.</p></div>
    </section>
    ${docsHtml({})}
  </div>`;
}

export function researchMacroSourcesHtml(payload, uiState = {}) {
  const gate = payloadGate(payload);
  if (!gate.ok) return closedHtml(gate.reason, gate.status);
  const data = payload;
  const status = displayText(data.status, "unknown").toLowerCase();
  const horizon = RESEARCH_MACRO_HORIZONS.includes(Number(uiState.horizon)) ? Number(uiState.horizon) : 1;
  const series = listRows(data.series);
  const measured = measuredNumber(data.measured_count);
  const banner = "Latest-vintage public FRED context. Not a forecast, not USO/TLT/UUP, and not a trade.";
  return `<div class="research-macro-sources" data-rms-status="${escapeHtml(status)}">
    <header class="rms-hero">
      <p class="rms-kicker">APEX Macro Sources</p>
      <h2>${html(RESEARCH_MACRO_SOURCES_HEADING)}</h2>
      <p class="rms-lead">Rates, WTI Cushing spot, and the nominal broad dollar index from public FRED CSVs.</p>
      <p class="rms-banner" data-rms-banner="${escapeHtml(status)}">${banner}</p>
      <p class="rms-asof">As of ${clockHtml(data.as_of, "date")} · retrieved ${clockHtml(data.retrieved_at, "aware")} · vintage ${html(data.vintage, "latest_vintage_non_pit")}</p>
    </header>
    <div class="rms-kpis">
      ${kpiHtml("Measured series", formatMeasured(measured ?? series.filter((row) => measuredNumber(row.level) != null).length, 0), "dated prints")}
      ${kpiHtml("As-of cutoff", measuredDate(data.as_of) || UNKNOWN, "strict calendar date")}
      ${kpiHtml("Retrieval clock", measuredAwareClock(data.retrieved_at) || UNKNOWN, "download time, not observation")}
      ${kpiHtml("Vintage", displayText(data.vintage, UNKNOWN), "latest vintage, not PIT")}
    </div>
    ${controlsHtml({ horizon })}
    ${tableHtml(series, horizon)}
    <section class="rms-section" aria-labelledby="rms-series">
      <h3 id="rms-series">Series sources and caveats</h3>
      <div class="rms-cards">${series.map((row) => seriesCardHtml(row, horizon)).join("") || `<p class="rms-unknown">No series rows.</p>`}</div>
    </section>
    ${docsHtml(data)}
    ${supplementalHtml(data.supplemental)}
  </div>`;
}

function supplementalHtml(supplemental) {
  if (!isPlainObject(supplemental)) return "";
  const rows = listRows(supplemental.series);
  const status = displayText(supplemental.status, "no_data_yet").toLowerCase();
  if (!rows.length) {
    return `<section class="rms-section" aria-labelledby="rms-supplement">
      <h3 id="rms-supplement">Yield curve, credit, activity, claims, and the dollar</h3>
      <p class="rms-unknown">no data yet</p>
    </section>`;
  }
  const body = rows
    .map((row) => {
      const level = row.level == null ? UNKNOWN : formatMeasured(row.level);
      const day = measuredDate(row.observation_date) || UNKNOWN;
      return `<tr>
        <td>${html(row.label || row.id)}</td>
        <td class="mono-nums">${html(row.id)}</td>
        <td class="mono-nums">${html(level)}</td>
        <td>${html(day)}</td>
        <td>${html(row.status, UNKNOWN)}</td>
      </tr>`;
    })
    .join("");
  return `<section class="rms-section" aria-labelledby="rms-supplement">
    <h3 id="rms-supplement">Yield curve, credit, activity, claims, and the dollar</h3>
    <p class="rms-lead">Public FRED prints that sit beside the pinned rates, oil, and dollar receipts. Latest vintage, not a forecast.</p>
    <p class="rms-asof">Supplement as of ${clockHtml(supplemental.as_of, "date")} · status ${html(status)}</p>
    <div class="rms-table-wrap" tabindex="0" role="region" aria-label="Supplemental FRED macro series">
      <table>
        <caption>Extra FRED series. Missing prints stay Unknown. Canonical BEA, BLS, and Fed releases stay on the macro brief.</caption>
        <thead><tr><th>Series</th><th>Id</th><th>Level</th><th>Observation</th><th>Status</th></tr></thead>
        <tbody>${body}</tbody>
      </table>
    </div>
  </section>`;
}

function closestAttr(target, attr) {
  if (!target || typeof target.closest !== "function") return null;
  return target.closest(`[${attr}]`);
}

export function bindResearchMacroSources(root, handlers = {}) {
  if (!root || typeof root.addEventListener !== "function") return () => {};
  if (typeof root._researchMacroSourcesUnbind === "function") root._researchMacroSourcesUnbind();

  const onChange = (event) => {
    const field = closestAttr(event.target, "data-rms-horizon");
    if (!field) return;
    const horizon = Number(field.getAttribute("data-rms-horizon"));
    if (!RESEARCH_MACRO_HORIZONS.includes(horizon)) return;
    handlers.onHorizonChange?.(horizon);
  };

  root.addEventListener("change", onChange);
  const unbind = () => {
    root.removeEventListener?.("change", onChange);
    if (root._researchMacroSourcesUnbind === unbind) root._researchMacroSourcesUnbind = null;
  };
  root._researchMacroSourcesUnbind = unbind;
  return unbind;
}
