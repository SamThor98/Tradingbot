/**
 * APEX research source coverage panel.
 * Pure HTML plus an event binder. No fetch, no live check, no fabricated coverage.
 *
 * Root integration (do not edit consumers here):
 *   import { researchSourceCoverageHtml, bindResearchSourceCoverage } from "./modules/researchSourceCoverage.js";
 *   host.innerHTML = researchSourceCoverageHtml(payload, uiState);
 *   bindResearchSourceCoverage(host, handlers);
 * Load `/static/researchSourceCoverage.css` after readability.css.
 */

import { escapeHtml, safeHttpUrl } from "./format.js";
import { displayReason, humanizeKey } from "./humanize.js";

export const RESEARCH_SOURCE_COVERAGE_CSS_HREF = "/static/researchSourceCoverage.css";
export const RESEARCH_SOURCE_COVERAGE_HEADING = "Research inputs";
export const RESEARCH_SOURCE_SECTIONS = Object.freeze([
  { id: "price_cache", label: "Price and cache" },
  { id: "pit_membership", label: "Point-in-time membership" },
  { id: "sec_filing", label: "SEC and filing availability" },
  { id: "earnings_expectations", label: "Earnings expectations" },
  { id: "driver_sources", label: "Driver sources" },
  { id: "benchmark_basis", label: "Benchmark return basis" },
]);
export const RESEARCH_SOURCE_SORT_KEYS = Object.freeze(["label", "status", "coverage", "last_success", "section"]);
export const RESEARCH_SOURCE_STATUS_FILTERS = Object.freeze([
  "all",
  "ok",
  "partial",
  "stale",
  "missing",
  "unavailable",
  "unchecked",
]);

const SECTION_IDS = new Set(RESEARCH_SOURCE_SECTIONS.map((row) => row.id));
const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const ISO_RE =
  /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})$/;

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function listRows(value) {
  return Array.isArray(value) ? value.filter((row) => isPlainObject(row)) : [];
}

function displayText(value, fallback = "") {
  if (value === null || value === undefined) return fallback;
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (typeof value !== "string") return fallback;
  const raw = value.trim();
  return raw ? raw : fallback;
}

function html(value, fallback = "") {
  return escapeHtml(displayText(value, fallback));
}

/** Finite measured numbers only. Booleans and blanks stay unmeasured. */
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

export function formatCoverageCount(value) {
  const number = measuredInteger(value);
  return number == null ? "" : String(number);
}

export function measuredClock(value) {
  if (typeof value !== "string") return "";
  const raw = value.trim();
  if (DATE_RE.test(raw) || ISO_RE.test(raw)) return raw;
  return "";
}

export function classifyCoverageStatus(payload) {
  if (!isPlainObject(payload)) return "unknown";
  const status = typeof payload.status === "string" ? payload.status.trim().toLowerCase() : "";
  if (status === "error" || status === "failed" || status === "invalid") return "error";
  if (status === "loading" || payload.loading === true) return "loading";
  if (payload.stale === true || status === "stale") return "stale";
  if (status === "empty") return "empty";
  if (payload.ok === false || payload.authorized === false) return "unavailable";
  if (status === "unknown" || status === "unavailable") return "unavailable";
  if (status === "partial" || status === "missing" || status === "unchecked") return status;
  if (status === "ok" || status === "complete") return "ok";
  return status || "unknown";
}

function coverageScore(source) {
  const coverage = isPlainObject(source?.coverage) ? source.coverage : {};
  const present = measuredInteger(coverage.present ?? coverage.files ?? coverage.eod_files ?? coverage.rows ?? coverage.tickers);
  const requested = measuredInteger(coverage.requested ?? coverage.universe_size ?? coverage.rows);
  if (present == null) return null;
  if (requested == null || requested === 0) return present;
  return present / requested;
}

function coverageLabel(source) {
  const coverage = isPlainObject(source?.coverage) ? source.coverage : {};
  const present = measuredInteger(
    coverage.present ?? coverage.files ?? coverage.eod_files ?? coverage.with_cik ?? coverage.tickers ?? coverage.rows,
  );
  const requested = measuredInteger(
    coverage.requested ?? coverage.universe_size ?? coverage.rows ?? coverage.allowlist,
  );
  if (present == null && requested == null) return "";
  if (present != null && requested != null) return `${present} / ${requested}`;
  if (present != null) return String(present);
  return "";
}

export function filterAndSortSources(sources, uiState = {}) {
  const section = SECTION_IDS.has(uiState.section) ? uiState.section : "all";
  const status = RESEARCH_SOURCE_STATUS_FILTERS.includes(uiState.statusFilter) ? uiState.statusFilter : "all";
  const query = typeof uiState.query === "string" ? uiState.query.trim().toLowerCase() : "";
  const sortKey = RESEARCH_SOURCE_SORT_KEYS.includes(uiState.sortKey) ? uiState.sortKey : "section";
  const sortDir = uiState.sortDir === "desc" ? "desc" : "asc";
  let rows = listRows(sources);
  if (section !== "all") rows = rows.filter((row) => row.section === section);
  if (status !== "all") rows = rows.filter((row) => String(row.status || "").toLowerCase() === status);
  if (query) {
    rows = rows.filter((row) => {
      const hay = [row.id, row.label, row.role, row.section, row.status, row.notes]
        .map((item) => displayText(item, ""))
        .join(" ")
        .toLowerCase();
      return hay.includes(query);
    });
  }
  const ranked = rows.slice().sort((left, right) => {
    let cmp = 0;
    if (sortKey === "coverage") {
      const a = coverageScore(left);
      const b = coverageScore(right);
      if (a == null && b == null) cmp = 0;
      else if (a == null) cmp = 1;
      else if (b == null) cmp = -1;
      else cmp = a - b;
      if (a == null || b == null) {
        if (cmp === 0) cmp = String(left.id || "").localeCompare(String(right.id || ""));
        return cmp;
      }
    } else if (sortKey === "last_success") {
      cmp = String(left.last_success || left.last_bar || "").localeCompare(String(right.last_success || right.last_bar || ""));
    } else {
      cmp = String(left[sortKey] || "").localeCompare(String(right[sortKey] || ""));
    }
    if (cmp === 0) cmp = String(left.id || "").localeCompare(String(right.id || ""));
    return sortDir === "desc" ? -cmp : cmp;
  });
  return ranked;
}

function clockHtml(value) {
  const clock = measuredClock(value);
  if (!clock) return `<span class="rsc-unknown"></span>`;
  return `<time datetime="${escapeHtml(clock)}">${escapeHtml(clock)}</time>`;
}

function linkHtml(url, label) {
  const safe = safeHttpUrl(url);
  if (!safe || !safe.startsWith("https://")) return `<span class="rsc-unknown"></span>`;
  return `<a href="${escapeHtml(safe)}" rel="noopener noreferrer">${html(label || "Source")}</a>`;
}

function kpiHtml(label, value) {
  return `<article class="rsc-kpi"><span>${html(label)}</span><strong class="mono-nums">${html(value)}</strong></article>`;
}

function overviewCount(payloadPresent, counts, key, fallback) {
  if (!payloadPresent) return "";
  if (counts[key] !== undefined) return formatCoverageCount(counts[key]);
  if (fallback !== undefined) return formatCoverageCount(fallback);
  return "";
}

function sourceCardHtml(source) {
  const status = displayText(source.status, "");
  const coverage = isPlainObject(source.coverage) ? source.coverage : {};
  const sector = isPlainObject(source.sector_coverage) ? source.sector_coverage : null;
  const coverageBits = Object.keys(coverage)
    .slice(0, 8)
    .map((key) => {
      const value = coverage[key];
      if (value === null || value === undefined) return "";
      if (typeof value === "number") return `<li><span>${html(humanizeKey(key))}</span> <strong class="mono-nums">${html(value)}</strong></li>`;
      if (typeof value === "boolean") return `<li><span>${html(humanizeKey(key))}</span> <strong>${value ? "yes" : "no"}</strong></li>`;
      if (typeof value === "string") return `<li><span>${html(humanizeKey(key))}</span> <strong>${html(value)}</strong></li>`;
      if (Array.isArray(value)) return `<li><span>${html(humanizeKey(key))}</span> <strong class="mono-nums">${html(value.length)}</strong></li>`;
      return "";
    })
    .join("");
  const sectorBits = sector
    ? Object.keys(sector)
        .slice(0, 12)
        .map((key) => `<li><span>${html(humanizeKey(key))}</span> <strong class="mono-nums">${html(formatCoverageCount(sector[key]))}</strong></li>`)
        .join("")
    : "";
  return `<article class="rsc-card" data-source-id="${html(source.id, "")}" data-source-status="${html(status)}" data-source-section="${html(source.section, "")}">
    <header>
      <p class="rsc-kicker">${html(source.role, "source")}</p>
      <h3>${html(source.label)}</h3>
      <p class="rsc-flag" data-source-state="${html(status)}" hidden></p>
    </header>
    <dl class="rsc-meta">
      <div><dt>Last check</dt><dd>${clockHtml(source.last_check)}</dd></div>
      <div><dt>Last success</dt><dd>${clockHtml(source.last_success)}</dd></div>
      <div><dt>Last bar / filed</dt><dd>${clockHtml(source.last_bar)}</dd></div>
      <div><dt>Coverage</dt><dd class="mono-nums">${html(coverageLabel(source))}</dd></div>
    </dl>
    <p class="rsc-link">${linkHtml(source.original_url, "Source")}</p>
    ${coverageBits ? `<ul class="rsc-coverage">${coverageBits}</ul>` : `<p class="rsc-unknown"></p>`}
    ${sectorBits ? `<div class="rsc-sectors"><h4>Sector coverage</h4><ul>${sectorBits}</ul></div>` : ""}
    ${source.price_basis ? `<p class="rsc-basis">${html(displayReason(source.price_basis) || source.price_basis)}</p>` : ""}
  </article>`;
}

function tableHtml(rows, uiState) {
  const sortKey = RESEARCH_SOURCE_SORT_KEYS.includes(uiState.sortKey) ? uiState.sortKey : "section";
  const sortDir = uiState.sortDir === "desc" ? "descending" : "ascending";
  const body = rows
    .map((row) => {
      return `<tr data-source-status="${html(row.status, "")}">
        <th scope="row">${html(row.label)}</th>
        <td>${html(humanizeKey(row.section) || row.section)}</td>
        <td>${html(row.role)}</td>
        <td>${row.checked === true ? "checked" : ""}</td>
        <td></td>
        <td class="mono-nums">${html(coverageLabel(row))}</td>
        <td>${clockHtml(row.last_success || row.last_bar)}</td>
      </tr>`;
    })
    .join("");
  return `<p class="rsc-scroll-hint"></p>
  <div class="rsc-table-wrap" tabindex="0" role="region" aria-label="Source coverage">
    <table class="rsc-table">
      <caption>Coverage</caption>
      <thead>
        <tr>
          <th scope="col" aria-sort="${sortKey === "label" ? sortDir : "none"}"><button type="button" data-rsc-sort="label">Source</button></th>
          <th scope="col" aria-sort="${sortKey === "section" ? sortDir : "none"}"><button type="button" data-rsc-sort="section">Section</button></th>
          <th scope="col">Role</th>
          <th scope="col">Checked</th>
          <th scope="col" aria-sort="${sortKey === "status" ? sortDir : "none"}"><button type="button" data-rsc-sort="status">Status</button></th>
          <th scope="col" aria-sort="${sortKey === "coverage" ? sortDir : "none"}"><button type="button" data-rsc-sort="coverage">Coverage</button></th>
          <th scope="col" aria-sort="${sortKey === "last_success" ? sortDir : "none"}"><button type="button" data-rsc-sort="last_success">Last success</button></th>
        </tr>
      </thead>
      <tbody>${body || `<tr><td colspan="7"></td></tr>`}</tbody>
    </table>
  </div>`;
}

function controlsHtml(uiState) {
  const section = SECTION_IDS.has(uiState.section) ? uiState.section : "all";
  const status = RESEARCH_SOURCE_STATUS_FILTERS.includes(uiState.statusFilter) ? uiState.statusFilter : "all";
  const query = typeof uiState.query === "string" ? uiState.query : "";
  const sectionOptions = [`<option value="all"${section === "all" ? " selected" : ""}>All sections</option>`]
    .concat(
      RESEARCH_SOURCE_SECTIONS.map(
        (row) => `<option value="${escapeHtml(row.id)}"${section === row.id ? " selected" : ""}>${html(row.label)}</option>`,
      ),
    )
    .join("");
  const statusOptions = RESEARCH_SOURCE_STATUS_FILTERS.map(
    (id) => `<option value="${escapeHtml(id)}"${status === id ? " selected" : ""}>${html(id === "all" ? "All" : humanizeKey(id) || id)}</option>`,
  ).join("");
  return `<form class="rsc-controls" data-rsc-controls="1">
    <label>Section
      <select name="section" data-rsc-filter="section">${sectionOptions}</select>
    </label>
    <label hidden>Status
      <select name="status" data-rsc-filter="status">${statusOptions}</select>
    </label>
    <label>Search
      <input type="search" name="query" data-rsc-filter="query" value="${escapeHtml(query)}" maxlength="80" />
    </label>
  </form>`;
}

function uncoveredHtml(rows) {
  if (!rows.length) return `<p class="rsc-unknown"></p>`;
  return `<ul class="rsc-uncovered">${rows
    .map((row) => {
      return `<li data-uncovered-id="${html(row.id, "")}"><strong>${html(humanizeKey(row.id) || row.id)}</strong> ${html(displayReason(row.reason) || row.reason)} ${html(humanizeKey(row.section) || row.section)}</li>`;
    })
    .join("")}</ul>`;
}

function docsHtml(payload, uiState) {
  const docs = isPlainObject(payload.documentation) ? payload.documentation : {};
  const caveats = Array.isArray(payload.caveats) ? payload.caveats : Array.isArray(docs.limits) ? docs.limits : [];
  const open = uiState.docsOpen === true ? " open" : "";
  return `<details class="rsc-docs"${open}>
    <summary>Documentation</summary>
    ${docs.summary ? `<p>${html(docs.summary)}</p>` : ""}
    <ul>${caveats.map((item) => `<li>${html(item)}</li>`).join("")}</ul>
  </details>`;
}

export function researchSourceCoverageHtml(payload, uiState = {}) {
  const payloadPresent = isPlainObject(payload);
  const data = payloadPresent ? payload : {};
  const status = classifyCoverageStatus(data);
  const sources = listRows(data.sources);
  const visible = filterAndSortSources(sources, uiState);
  const counts = isPlainObject(data.counts) ? data.counts : {};
  const expectedSession = measuredClock(data.expected_latest_completed_session);
  const banner =
    status === "unavailable"
      ? html(displayReason(data.reason || data.error || "") || data.reason || data.error || "")
      : data.calendar_clarification
        ? html(data.calendar_clarification)
        : "";
  const sectionBlocks = RESEARCH_SOURCE_SECTIONS.map((section) => {
    const rows = visible.filter((row) => row.section === section.id);
    if ((uiState.section && uiState.section !== "all" && uiState.section !== section.id) || (!rows.length && uiState.section && uiState.section !== "all")) {
      return "";
    }
    if (!rows.length && (uiState.statusFilter && uiState.statusFilter !== "all" || uiState.query)) return "";
    return `<section class="rsc-section" data-rsc-section="${escapeHtml(section.id)}" aria-labelledby="rsc-${escapeHtml(section.id)}">
      <h3 id="rsc-${escapeHtml(section.id)}">${html(section.label)}</h3>
      <div class="rsc-cards">${rows.map(sourceCardHtml).join("") || `<p class="rsc-unknown"></p>`}</div>
    </section>`;
  }).join("");

  return `<div class="research-source-coverage" data-rsc-status="${escapeHtml(status)}">
    <header class="rsc-hero">
      <p class="rsc-kicker">Data</p>
      <h2>${html(RESEARCH_SOURCE_COVERAGE_HEADING)}</h2>
      <p class="rsc-lead"></p>
      <p class="rsc-banner" data-rsc-banner="${escapeHtml(status)}">${banner}</p>
      <p class="rsc-asof">${expectedSession ? clockHtml(expectedSession) : ""}</p>
    </header>
    <div class="rsc-kpis">
      ${kpiHtml("Sources", overviewCount(payloadPresent, counts, "sources", Array.isArray(data.sources) ? sources.length : undefined))}
    </div>
    ${controlsHtml(uiState)}
    ${tableHtml(visible, uiState)}
    ${sectionBlocks}
    <section class="rsc-section" aria-labelledby="rsc-uncovered" hidden>
      <h3 id="rsc-uncovered">Uncovered sources</h3>
      ${uncoveredHtml([])}
    </section>
    ${docsHtml(data, uiState)}
  </div>`;
}

function closestAttr(target, attr) {
  if (!target || typeof target.closest !== "function") return null;
  return target.closest(`[${attr}]`);
}

export function bindResearchSourceCoverage(root, handlers = {}) {
  if (!root || typeof root.addEventListener !== "function") return () => {};
  if (typeof root._researchSourceCoverageUnbind === "function") root._researchSourceCoverageUnbind();

  const emitFilter = () => {
    const form = root.querySelector?.("[data-rsc-controls]");
    if (!form) return;
    const section = form.querySelector?.("[data-rsc-filter='section']")?.value || "all";
    const statusFilter = form.querySelector?.("[data-rsc-filter='status']")?.value || "all";
    const query = form.querySelector?.("[data-rsc-filter='query']")?.value || "";
    handlers.onFilterChange?.({ section, statusFilter, query });
  };

  const onChange = (event) => {
    const field = closestAttr(event.target, "data-rsc-filter");
    if (!field) return;
    emitFilter();
  };

  const onInput = (event) => {
    const field = closestAttr(event.target, "data-rsc-filter");
    if (!field || field.getAttribute("data-rsc-filter") !== "query") return;
    emitFilter();
  };

  const onClick = (event) => {
    const sort = closestAttr(event.target, "data-rsc-sort");
    if (!sort) return;
    handlers.onSortChange?.(sort.getAttribute("data-rsc-sort"));
  };

  const onToggle = (event) => {
    const docs = event.target;
    if (!docs || docs.tagName !== "DETAILS" || !docs.classList?.contains("rsc-docs")) return;
    handlers.onDocsToggle?.(Boolean(docs.open));
  };

  root.addEventListener("change", onChange);
  root.addEventListener("input", onInput);
  root.addEventListener("click", onClick);
  root.addEventListener("toggle", onToggle, true);
  const unbind = () => {
    root.removeEventListener?.("change", onChange);
    root.removeEventListener?.("input", onInput);
    root.removeEventListener?.("click", onClick);
    root.removeEventListener?.("toggle", onToggle, true);
    if (root._researchSourceCoverageUnbind === unbind) root._researchSourceCoverageUnbind = null;
  };
  root._researchSourceCoverageUnbind = unbind;
  return unbind;
}
