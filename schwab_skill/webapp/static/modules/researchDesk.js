/**
 * Pure Research desk view helpers. No fetch, no DOM writes.
 */

import { escapeHtml, htmlText, safeHttpUrl } from "./format.js";
import { renderScreener } from "./researchScreener.js";
import { tickerHubAnchor } from "./tickerHub.js";

export function shouldMountCompanyChart(renderGen, currentGen) {
  return renderGen === currentGen;
}

export function shouldApplyDeskLoad(renderGen, currentGen) {
  return renderGen === currentGen;
}

function measuredNumber(value) {
  if (value === null || value === undefined || (typeof value === "string" && !value.trim())) return null;
  if (typeof value === "boolean" || typeof value === "object") return null;
  if (typeof value !== "number" && (typeof value !== "string" || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(value.trim()))) return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function measuredInteger(value) {
  if (typeof value === "boolean" || typeof value === "object") return null;
  if (typeof value === "string" && !/^-?\d+$/.test(value.trim())) return null;
  const number = measuredNumber(value);
  if (number == null || !Number.isSafeInteger(number)) return null;
  return number;
}

function daysInMonth(year, month) {
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  return [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1] || 0;
}

/** Timezone-aware ISO clocks only. Date-only, naive, impossible, and future values stay unmeasured. */
function measuredTimestampMs(value, nowMs = Date.now()) {
  if (typeof value !== "string") return null;
  const raw = value.trim();
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,9})?(Z|[+-]\d{2}:\d{2})$/.exec(raw);
  if (!match) return null;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const hour = Number(match[4]);
  const minute = Number(match[5]);
  const second = Number(match[6]);
  if (!year || month < 1 || month > 12 || day < 1 || day > daysInMonth(year, month)) return null;
  if (hour > 23 || minute > 59 || second > 59) return null;
  const offset = match[7];
  if (offset !== "Z") {
    const offsetHour = Number(offset.slice(1, 3));
    const offsetMinute = Number(offset.slice(4, 6));
    if (offsetHour > 23 || offsetMinute > 59) return null;
  }
  const parsed = Date.parse(raw);
  if (!Number.isFinite(parsed) || parsed > nowMs) return null;
  return parsed;
}

function measuredAgeSec(value) {
  const number = measuredNumber(value);
  if (number == null || number < 0) return null;
  return number;
}

function ageSecFromTimestamp(value, nowMs = Date.now()) {
  const parsed = measuredTimestampMs(value, nowMs);
  if (parsed == null) return null;
  return Math.floor((nowMs - parsed) / 1000);
}


function filingDocLink(url) {
  const href = safeHttpUrl(url);
  // This field is an SEC filing receipt; a different origin is not an SEC receipt.
  if (href) {
    const parsed = new URL(href);
    if (parsed.protocol === "https:" && ["sec.gov", "www.sec.gov"].includes(parsed.hostname)
      && !parsed.port && !parsed.username && !parsed.password && parsed.pathname.startsWith("/Archives/")) {
      return ` <a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">Full document</a>`;
    }
  }
  return ` <span class="muted">Full document unavailable</span>`;
}

function reportedLabel(value) {
  if (value === true) return "yes";
  if (value === false) return "no";
  return "—";
}


function signOf(value) {
  const n = measuredNumber(value);
  return n == null ? "unknown" : n > 0 ? "positive" : n < 0 ? "negative" : "zero";
}

export function fmtMaybePp(value) {
  const n = measuredNumber(value);
  return n == null ? "-" : `${n > 0 ? "+" : ""}${n.toFixed(2)} pp`;
}

function metricHtml(value, unit = "pct") {
  return `<span class="mono-nums research-desk-metric" data-sign="${signOf(value)}">${escapeHtml(
    measuredNumber(value) == null ? "—" : unit === "pp" ? fmtMaybePp(value) : fmtMaybePct(value),
  )}</span>`;
}

/** Common signed scale: equality sits at the center, missing is not equality. */
export function mapBarGeometry(value, scale) {
  const n = measuredNumber(value);
  const denominator = measuredNumber(scale);
  if (n == null || denominator == null || denominator <= 0) return null;
  const width = Math.min(50, 50 * Math.abs(n) / denominator);
  return { left: n < 0 ? 50 - width : 50, width, sign: signOf(n) };
}

function listRows(value) {
  return Array.isArray(value) ? value.filter((row) => row && typeof row === "object" && !Array.isArray(row)) : [];
}

function tickerSymbol(value) {
  return typeof value === "string" && /^[A-Z][A-Z0-9.-]{0,9}$/.test(value.trim().toUpperCase())
    ? value.trim().toUpperCase() : "";
}

function tickerList(value) {
  return Array.isArray(value) ? value.map(tickerSymbol).filter(Boolean) : [];
}

function sectorButton(row) {
  const etf = tickerSymbol(row.etf);
  const name = row.name || etf || "Unknown sector";
  return etf
    ? `<button type="button" class="research-desk-sector" data-research-sector="${escapeHtml(etf)}">${htmlText(name)}</button> <span class="muted">${htmlText(etf)}</span>`
    : htmlText(name);
}

/** A compact business date or measured source timestamp, never an invented price clock. */
function compactSourceDate(value) {
  if (typeof value !== "string") return "Unknown";
  const raw = value.trim();
  const businessDate = /^(\d{4})-(\d{2})-(\d{2})$/.exec(raw);
  if (businessDate) {
    const [, y, m, d] = businessDate;
    const year = Number(y), month = Number(m), day = Number(d);
    return year > 0 && month >= 1 && month <= 12 && day >= 1 && day <= daysInMonth(year, month)
      ? raw : "Unknown";
  }
  const parsed = measuredTimestampMs(raw);
  return parsed == null ? "Unknown" : new Date(parsed).toISOString().slice(0, 16).replace("T", " ") + " UTC";
}

function leadMeta(payload, clockLabel = "Source as of") {
  const cache = payload?.cache && typeof payload.cache === "object" ? payload.cache : {};
  const prov = payload?.provenance && typeof payload.provenance === "object" ? payload.provenance : {};
  const date = compactSourceDate(payload?.as_of || prov.as_of);
  const receipt = compactSourceDate(cache.last_success_at || cache.stored_at);
  const count = Array.isArray(payload?.source_gaps) ? listRows(payload.source_gaps).length : null;
  const state = payload?.stale === true || cache.stale === true || prov.stale === true ? "stale" :
    cache.refresh_in_progress === true ? "refreshing" : date === "Unknown" ? "unknown" : "dated";
  const label = {stale: "Stored data stale", refreshing: "Refreshing stored data", unknown: "Source date unknown", dated: "Dated evidence"}[state];
  return `<div class="research-desk-lead-meta"><span class="research-desk-flag" data-source-state="${state}">${htmlText(label)}</span>
    <span class="research-desk-source-note">${htmlText(clockLabel)}: ${htmlText(date)}</span>
    ${receipt !== "Unknown" ? `<span class="research-desk-source-note">Cache receipt: ${htmlText(receipt)}</span>` : ""}
    <span class="research-desk-source-note">${count == null ? "Source-gap register unavailable" : `${count} disclosed source gap${count === 1 ? "" : "s"}`}</span></div>`;
}

function editorialHeader(kicker, title, payload, description = "", clockLabel) {
  return `<header class="research-desk-editorial">
    <p class="research-desk-kicker">${htmlText(kicker)}</p>
    ${leadMeta(payload, clockLabel)}
    <h2 class="research-desk-headline">${htmlText(title)}</h2>
    ${description ? `<p class="muted">${htmlText(description)}</p>` : ""}
  </header>`;
}

function evidenceFooter(payload, includeCache = false) {
  return `<details class="research-desk-gaps-fold"><summary>Source dates and provenance</summary>
    ${includeCache ? cacheStatusHtml(payload) : ""}
    ${provenanceHtml(payload)}</details>
    ${sourceGapHtml(payload?.source_gaps)}`;
}

/** `numeric` lists the column indexes whose header lines up with right-aligned figures. */
function deskTable(label, headers, body, numeric = []) {
  return `<div class="research-desk-table-wrap term-card" role="region" aria-label="${escapeHtml(label)}" tabindex="0"><table class="research-desk-table term-table" aria-label="${escapeHtml(label)}"><thead><tr>${headers.map((h, i) => `<th scope="col"${numeric.includes(i) ? ' class="num"' : ""}>${htmlText(h)}</th>`).join("")}</tr></thead><tbody>${body}</tbody></table></div>`;
}

/** A citation chip repeats a stored receipt field. It never implies verification. */
function chipHtml(kind, value) {
  return `<span class="research-desk-chip" data-chip="${escapeHtml(kind)}">${htmlText(value)}</span>`;
}

/** Say what is missing, then repeat the disclosed gaps. No reason is inferred when none was supplied. */
function emptyStateHtml(message, gaps) {
  const rows = listRows(gaps).filter((gap) => gap.label || gap.id);
  const shown = rows.slice(0, 2).map((gap) => `<li>${htmlText(gap.label || gap.id)}${gap.reason ? `: ${htmlText(gap.reason)}` : ""}</li>`).join("");
  const why = shown ? `<p class="research-desk-source-note">Source gaps disclosed for this view</p><ul>${shown}</ul>`
    : gaps === undefined ? "" : `<p class="research-desk-source-note">No reason was supplied with this response.</p>`;
  return `<div class="research-desk-empty-state"><p class="muted">${htmlText(message)}</p>${why}</div>`;
}

function filterBar(kind, label, options, count) {
  return `<div class="research-desk-filterbar"><label>${htmlText(label)} <select data-desk-filter="${kind}">${options.map(([value, title]) => `<option value="${value}">${htmlText(title)}</option>`).join("")}</select></label>
    <span class="muted research-desk-source-note" data-desk-filter-count="${kind}" aria-live="polite">${count} of ${count} rows shown</span></div>`;
}

/** Local display filters only; all calculations stay in the existing measured payload. */
export function matchesDeskRow(kind, filter, state) {
  if (filter === "all") return true;
  if (kind === "sectors") return ["positive", "negative", "zero", "unknown"].includes(filter) && state?.move === filter;
  if (kind === "earnings") {
    if (filter === "reported") return state?.report === "reported";
    if (filter === "measured") return state?.report === "reported" && state?.reaction === "measured";
    if (filter === "unconfirmed") return state?.report !== "reported";
  }
  return false;
}

/** Prefer an explicit sectors ETF, else a pending Map/Sectors drill selection. */
export function sectorsDeskEtf(etf, pending) {
  return String(etf || pending || "").trim();
}

export function fmtMaybePct(value) {
  const number = measuredNumber(value);
  if (number == null) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}%`;
}

export function fmtMaybeUsd(value) {
  const number = measuredNumber(value);
  if (number == null) return "—";
  const sign = number < 0 ? "-" : "";
  const abs = Math.abs(number);
  if (abs >= 1e12) return `${sign}$${(abs / 1e12).toFixed(2)}T`;
  if (abs >= 1e9) return `${sign}$${(abs / 1e9).toFixed(2)}B`;
  if (abs >= 1e6) return `${sign}$${(abs / 1e6).toFixed(2)}M`;
  if (abs >= 1e3) return `${sign}$${(abs / 1e3).toFixed(1)}K`;
  return `${sign}$${abs.toFixed(2)}`;
}

export function fmtMaybeMultiple(value) {
  const number = measuredNumber(value);
  if (number == null) return "—";
  return `${number.toFixed(1)}x`;
}

export function fmtMaybeRatio(value) {
  const number = measuredNumber(value);
  if (number == null) return "—";
  const pct = Math.abs(number) <= 2 ? number * 100 : number;
  return `${pct.toFixed(1)}%`;
}

const RATIO_FIELDS = new Set(["fcf_yield", "grossmargin", "netmargin", "roe"]);
const MULTIPLE_FIELDS = new Set(["pe", "ps", "evebitda", "pb"]);
const USD_FIELDS = new Set(["revenue", "assets", "liabilities", "equity", "debt", "fcf", "netinc"]);

function fmtDeskValue(fieldId, value) {
  if (USD_FIELDS.has(fieldId)) return fmtMaybeUsd(value);
  if (RATIO_FIELDS.has(fieldId)) return fmtMaybeRatio(value);
  if (MULTIPLE_FIELDS.has(fieldId)) return fmtMaybeMultiple(value);
  return fmtMaybeNumber(value, 2);
}

export function deskLoadingHtml(label = "Loading measured rows…") {
  return `<div class="research-desk-skeleton" aria-busy="true" aria-live="polite">
    <span></span><span></span><span></span>
    <div class="research-desk-skeleton-tiles" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
    <div class="research-desk-skeleton-rows" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
    <p class="muted" data-research-desk-loading>${htmlText(label)}</p>
  </div>`;
}

export function fmtMaybeCount(value) {
  const number = measuredInteger(value);
  return number == null ? "—" : String(number);
}

export function cacheStatusHtml(payload) {
  const cache = payload?.cache && typeof payload.cache === "object" ? payload.cache : {};
  const provenance = payload?.provenance && typeof payload.provenance === "object" ? payload.provenance : {};
  const stale = payload?.stale === true || cache.stale === true || provenance.stale === true;
  const receipt = cache.last_success_at || cache.stored_at;
  const sourceAsOf = payload?.as_of || provenance.as_of;
  const bits = [];
  if (receipt) bits.push(`Last successful data ${receipt}`);
  else bits.push("Last successful data Unknown");
  const measuredAge = measuredAgeSec(cache.age_sec);
  const timestampAge = receipt ? ageSecFromTimestamp(receipt) : null;
  if (measuredAge != null) bits.push(`cache age ${measuredAge}s`);
  else if (timestampAge != null) bits.push(`cache age ${timestampAge}s`);
  else bits.push("cache age Unknown");
  if (sourceAsOf) {
    const sourceAge = ageSecFromTimestamp(sourceAsOf);
    bits.push(`source as-of ${sourceAsOf}`);
    bits.push(`source age ${sourceAge == null ? "Unknown" : `${sourceAge}s`}`);
  }
  if (stale) bits.push("stale cache");
  if (cache.refresh_in_progress) bits.push("refresh in progress");
  if (cache.last_error) bits.push(`refresh failed: ${cache.last_error}`);
  return `<p class="muted research-desk-cache" data-cache-stale="${stale ? "true" : "false"}">${htmlText(bits.join(" · "))}</p>`;
}

export function provenanceHtml(payload) {
  const provenance = payload?.provenance && typeof payload.provenance === "object" ? payload.provenance : null;
  if (!provenance) {
    return `<p class="muted research-desk-provenance">Provenance Unknown.</p>`;
  }
  const asOfAge = ageSecFromTimestamp(provenance.as_of);
  const stale =
    provenance.stale === true ? "stale" : provenance.stale === false ? "not marked stale" : "Unknown";
  const bits = [
    `Provenance source ${provenance.source || "Unknown"}`,
    `as-of ${provenance.as_of || "Unknown"}`,
    `as-of age ${asOfAge == null ? "Unknown" : `${asOfAge}s`}`,
    `stale ${stale}`,
  ];
  if (provenance.kind) bits.push(`kind ${provenance.kind}`);
  if (provenance.note) bits.push(String(provenance.note));
  return `<p class="muted research-desk-provenance">${htmlText(bits.join(" · "))}</p>`;
}

export function sourceGapHtml(gaps) {
  const rows = listRows(gaps);
  if (!rows.length) return "";
  return `<details class="research-desk-gaps-fold"><summary>Source gaps (${rows.length})</summary><ul class="research-desk-gaps">${rows
    .map(
      (gap) =>
        `<li><strong>${htmlText(gap.label || gap.id)}</strong> <span class="muted">${htmlText(gap.reason || "")}</span></li>`,
    )
    .join("")}</ul></details>`;
}


export function kpiStripHtml(kpis) {
  const rows = listRows(kpis);
  return `<div class="research-desk-kpis kpi-strip">${rows.map((kpi) => {
      const unit = kpi.unit === "pct" ? fmtMaybePct(kpi.value)
        : kpi.unit === "pp" ? (measuredNumber(kpi.value) == null ? "—" : fmtMaybePp(kpi.value))
        : kpi.unit === "price" ? fmtMaybeUsd(kpi.value)
        : kpi.unit === "multiple" ? fmtMaybeMultiple(kpi.value)
        : fmtMaybeCount(kpi.value);
      const signed = ["pct", "pp"].includes(kpi.unit);
      const klass = signed ? "mono-nums research-desk-metric" : "mono-nums";
      const attrs = signed ? ` data-sign="${signOf(kpi.value)}"` : "";
      return `<div class="research-desk-kpi term-kpi"><span class="term-kpi-lbl">${htmlText(kpi.label)}</span>
        <strong class="${klass} term-kpi-val"${attrs}>${escapeHtml(unit)}</strong><small class="muted term-kpi-sub">${htmlText(kpi.hint || "")}</small></div>`;
    }).join("")}</div>`;
}

export function tickerLink(ticker) {
  const symbol = tickerSymbol(ticker);
  if (!symbol) return htmlText(ticker || "-");
  return `<span class="ticker-with-hub"><button type="button" class="research-desk-ticker" data-research-ticker="${escapeHtml(symbol)}">${escapeHtml(symbol)}</button>${tickerHubAnchor(symbol, "Hub")}</span>`;
}


export function briefHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const standouts = listRows(payload.standouts);
  const forYou = listRows(payload.for_you);
  const ranked = [...standouts].filter((row) => measuredNumber(row.vs_spy) != null)
    .sort((a, b) => measuredNumber(b.vs_spy) - measuredNumber(a.vs_spy));
  const leader = ranked[0];
  const lead = leader
    ? `${leader.name || leader.etf || "A sector"} has the highest relative return among shown sector ETFs at ${fmtMaybePp(leader.vs_spy)} vs SPY.`
    : payload.headline || "No measured brief yet.";
  return `
    ${editorialHeader("Daily brief", lead, payload,
      "Review the completed-session sector comparison, persisted scan, and book. This is a descriptive observation, not a forecast.")}
    ${kpiStripHtml(payload.kpis)}
    <div class="research-desk-lanes">
      <section class="research-desk-lane research-desk-panel">
        <h3>Sectors standing out</h3>
        <p class="research-desk-source-note muted">${standouts.length ? `${standouts.length} sector ETF rows shown. Relative return in percentage points over the same sector lookback.` : "No sector ETF rows supplied."}</p>
        ${standouts.length
          ? deskTable("Sector observations", ["Sector", "Return", "Vs SPY (pp)"],
              [...standouts].sort((a,b) => (measuredNumber(b.vs_spy) ?? -Infinity) - (measuredNumber(a.vs_spy) ?? -Infinity))
                .map((row) => `<tr><td>${sectorButton(row)}</td><td>${metricHtml(row.return_pct)}</td><td>${metricHtml(row.vs_spy, "pp")}</td></tr>`).join(""), [1, 2])
          : emptyStateHtml("Sector heatmap rows are not loaded.", payload.source_gaps)}
        <p><a class="btn small secondary" href="#researchMapSection" data-research-tab-link="map">Open measured map</a>
          <a class="btn small secondary" href="#researchSectorsSection" data-research-tab-link="sectors">All sector evidence</a></p>
      </section>
      <section class="research-desk-lane research-desk-panel">
        <h3>For you</h3>
        <p class="research-desk-source-note muted">Stored filing, holding and scan observations, not trade recommendations.</p>
        ${forYou.length
          ? `<ul class="research-desk-list">${forYou.map((row) => {
              const flags = Array.isArray(row.flags) ? row.flags : [];
              const date = compactSourceDate(row.as_of);
              return `<li class="research-desk-list-card"><div class="research-desk-pills">${tickerLink(row.ticker)}
                ${flags.map((flag) => `<span class="research-desk-flag">${htmlText(flag)}</span>`).join("")}</div>
                <p>${htmlText(row.headline || "Stored observation")}</p>
                <div class="research-desk-source-note"><span class="research-desk-chip" data-chip="source">${htmlText(row.source || "Source unknown")} &middot; Date ${htmlText(date)}</span>
                  &middot; 1 session ${metricHtml(row.ret_1s)} &middot; 5 sessions ${metricHtml(row.ret_5s)}</div></li>`;
            }).join("")}</ul>`
          : emptyStateHtml("No holdings, scan names, or filing events are on the desk yet.", payload.source_gaps)}
        <p><a class="btn small secondary" href="#researchFollowingSection" data-research-tab-link="following">Open Following</a></p>
      </section>
    </div>
    ${evidenceFooter(payload, true)}
  `;
}


export function sectorsHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const rows = listRows(payload.rows);
  const selected = payload.selected;
  const ranked = [...rows].sort((a,b) => (measuredNumber(b.vs_spy) ?? -Infinity) - (measuredNumber(a.vs_spy) ?? -Infinity));
  const table = rows.length ? deskTable("Sector ETF evidence", ["Sector", "Why it stands out", "Return", "Vs SPY (pp)", "Tagged names", "Lagging / leading"],
    ranked.map((row) => {
      const leaders = tickerList(row.leaders).map(tickerLink).join(" ");
      const laggards = tickerList(row.laggards).map(tickerLink).join(" ");
      const n = measuredNumber(row.vs_spy);
      const why = n == null ? "SPY comparison is unavailable." :
        n > 0 ? "Ahead of SPY over the stored lookback." : n < 0 ? "Behind SPY over the stored lookback." : "In line with SPY over the stored lookback.";
      return `<tr data-desk-row="sectors" data-move="${signOf(row.vs_spy)}"><td>${sectorButton(row)}</td>
        <td>${htmlText(why)}</td><td>${metricHtml(row.return_pct)}</td><td>${metricHtml(row.vs_spy, "pp")}</td>
        <td class="mono-nums">${escapeHtml(fmtMaybeCount(row.name_count))}</td>
        <td><div class="research-desk-pills"><span class="muted">Lagging</span> ${laggards || "—"}</div>
        <div class="research-desk-pills"><span class="muted">Leading</span> ${leaders || "—"}</div></td></tr>`;
    }).join("") + `<tr data-desk-filter-empty="sectors" hidden><td colspan="6">No rows match this filter.</td></tr>`, [2, 3, 4])
    : emptyStateHtml("Sector heatmap rows are not loaded.", payload.source_gaps);
  let drill = "";
  if (selected && typeof selected === "object") {
    const names = listRows(selected.names);
    drill = `<section class="research-desk-panel"><h3>${htmlText(selected.etf || "Selected sector")} tagged names</h3>
      <p class="research-desk-source-note muted">Last scan and holdings; this is not a constituent-universe ranking.</p>${names.length
      ? deskTable("Selected sector name evidence", ["Ticker", "1 session", "5 sessions", "20 sessions", "Above 50-day"],
        names.map((row) => `<tr><td>${tickerLink(row.ticker)}</td><td>${metricHtml(row.ret_1s)}</td><td>${metricHtml(row.ret_5s)}</td><td>${metricHtml(row.ret_20s)}</td><td>${row.above_50d === true ? "Yes" : row.above_50d === false ? "No" : "—"}</td></tr>`).join(""), [1, 2, 3])
      : `<p class="muted">${htmlText(selected.empty_reason || "No last-scan names for this sector.")}</p>`}</section>`;
  }
  return `${editorialHeader("Sector evidence", payload.headline || "Which sectors are leading, and why.", payload,
      "Sector ETFs, not industry breadth. SPY comparison and tagged scan/holding names use stored inputs. Constituent dispersion, subsector earnings and filing counts are not measured here.")}
    <section class="research-desk-panel"><h3>Relative strength table</h3>
      <p class="research-desk-source-note muted">SPY over the sector lookback: ${metricHtml(payload.spy_return)}. Leadership lists cover tagged names, not every constituent.</p>
      ${rows.length ? filterBar("sectors", "Show", [["all","All sector rows"],["positive","Ahead of SPY"],["negative","Behind SPY"],["zero","In line"],["unknown","Comparison missing"]], rows.length) : ""}
      ${table}
    </section>${drill}${evidenceFooter(payload, true)}`;
}


export function screenerHtml(data, state = {}) {
  return renderScreener(data, state, { leadMeta, tickerLink, deskTable, evidenceFooter });
}


function fmtMaybeNumber(value, digits = 2) {
  const number = measuredNumber(value);
  if (number == null) return "—";
  return number.toFixed(digits);
}

function financialsTableHtml(financials) {
  const fields = Array.isArray(financials?.fields) ? financials.fields : [];
  const rows = Array.isArray(financials?.rows) ? financials.rows : [];
  if (!fields.length || !rows.length) {
    return emptyStateHtml("Sharadar ART history is not loaded for this ticker.");
  }
  return deskTable("Stored financial history", ["Period", ...fields.map((field) => field.label)], rows
    .map(
      (row) =>
        `<tr><td>${htmlText(row.period || "—")}</td>${fields
          .map((field) => `<td class="mono-nums">${escapeHtml(fmtDeskValue(field.id, row[field.id]))}</td>`)
          .join("")}</tr>`,
    )
    .join(""), fields.map((_, i) => i + 1));
}


function valuationHtml(payload) {
  const valuation = payload.valuation && typeof payload.valuation === "object" ? payload.valuation : {};
  const comparison = payload.sector_comparison && typeof payload.sector_comparison === "object" ? payload.sector_comparison : {};
  const pricing = payload.pricing && typeof payload.pricing === "object" ? payload.pricing : {};
  const fields = [
    ["pe", "P/E"], ["ps", "P/S"], ["evebitda", "EV/EBITDA"], ["pb", "P/B"],
    ["fcf_yield", "FCF yield"], ["grossmargin", "Gross margin"], ["netmargin", "Net margin"], ["roe", "ROE"],
  ];
  const median = comparison.available === true ? comparison.median || {} : null;
  return `${deskTable("Company valuation versus cached sector peers", ["Metric", "Company", "Sector median"],
      fields.map(([key, label]) =>
        `<tr><td>${htmlText(label)}</td><td class="mono-nums">${escapeHtml(fmtDeskValue(key, valuation[key]))}</td><td class="mono-nums">${median ? escapeHtml(fmtDeskValue(key, median[key])) : "—"}</td></tr>`
      ).join(""), [1, 2])}
    <p class="research-desk-source-note muted">${htmlText(comparison.available === true
      ? `Median across ${fmtMaybeCount(comparison.peer_count)} cached peer snapshots. Not a full-sector valuation universe.`
      : comparison.reason || "Sector median is unavailable.")}</p>
    <p>Companyfacts DCF: <strong>${escapeHtml(fmtMaybeUsd(pricing.intrinsic_value))}</strong>
      <span class="muted">${htmlText(pricing.note || "Separate from Sharadar multiples; not a target price.")}</span></p>`;
}

function filingDate(row) {
  const date = compactSourceDate(row?.event_date);
  return date === "Unknown" ? "Unknown date" : date;
}

function filingEventHtml(row) {
  return `<p class="research-desk-chips">${chipHtml("date", filingDate(row))}${chipHtml("source", row.source || "filing_intel")}${
      row.accession ? chipHtml("accession", `Accession ${row.accession}`) : ""}</p>
    <p>${htmlText(row.summary || row.change_type || "No stored summary")}</p>
    <p class="research-desk-doc">${filingDocLink(row.sec_url)}</p>
    ${row.excerpt ? `<details class="filing-intel-evidence"><summary>Stored excerpt</summary><p class="muted">${htmlText(row.excerpt)}</p></details>` : ""}`;
}


export function companyHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const symbol = tickerSymbol(payload.ticker);
  if (!symbol) {
    return `<div class="research-desk-empty"><p class="research-desk-kicker">Company</p>
      <h2 class="research-desk-headline">Open a company file.</h2>
      <p class="muted">Search a ticker above. The file uses Sharadar, daily bars, and stored filings. Missing fields stay blank.</p></div>`;
  }
  const scan = payload.scan || {};
  const filing = payload.filing || {};
  const identity = payload.identity || {};
  const events = listRows(filing.events);
  // Order comparable business dates; retain undated observations without calling them latest.
  const datedEvents = [...events].sort((a,b) => {
    const ad = compactSourceDate(a.event_date), bd = compactSourceDate(b.event_date);
    return (bd === "Unknown" ? "" : bd).localeCompare(ad === "Unknown" ? "" : ad);
  });
  const lead = datedEvents[0];
  const related = tickerList(payload.related);
  const title = identity.name || symbol;
  const valuationDate = compactSourceDate(payload.sharadar?.as_of);
  return `
    <header class="research-desk-editorial research-desk-filehead">
      <div class="research-desk-lead-meta"><span class="research-desk-flag">${htmlText(symbol)}</span>
        ${tickerHubAnchor(symbol, "Open ticker hub")}
        <span class="research-desk-source-note">Sharadar snapshot: ${htmlText(valuationDate)}</span>
        <span class="research-desk-source-note">${Array.isArray(payload.source_gaps) ? `${payload.source_gaps.length} disclosed source gaps` : "Source-gap register unavailable"}</span></div>
      <div class="research-desk-fileidentity">
        <div><h2 class="research-desk-headline">${htmlText(title)}</h2>
        <p class="muted">${htmlText([identity.sector, identity.industry, identity.exchange].filter(Boolean).join(" / ") || "Identity is blank until Sharadar returns a profile.")}</p></div>
        <div class="research-desk-pricehead"><strong class="mono-nums">${escapeHtml(fmtMaybeUsd(payload.last_close))}</strong>
          <span class="research-desk-source-note muted">Last daily close &middot; close date not supplied</span></div>
      </div>
    </header>
    ${payload.found === true ? "" : emptyStateHtml("No scan, filing, bars, Sharadar, or chart facts are loaded for this ticker yet.", payload.source_gaps)}
    ${kpiStripHtml([
      { label: "1 session", value: payload.returns?.ret_1s, unit: "pct", hint: "Daily closes" },
      { label: "5 sessions", value: payload.returns?.ret_5s, unit: "pct", hint: "Daily closes" },
      { label: "20 sessions", value: payload.returns?.ret_20s, unit: "pct", hint: "Daily closes" },
      { label: "Cached P/E", value: payload.valuation?.pe, unit: "multiple", hint: "Sharadar snapshot" },
    ])}
    <div class="research-desk-lanes">
      <section class="research-desk-lane research-desk-panel research-desk-finding">
        <h3>Stored filing finding</h3>
        ${lead ? filingEventHtml(lead) : emptyStateHtml("No stored filing events for this ticker.")}
        <p class="research-desk-source-note muted">This is stored filing evidence. The desk payload does not attest to an AI-reviewed finding or independently verify the economic mechanism.</p>
        <h4>Next evidence</h4>
        <p>Read the full filing and compare the stated change with the period financials. The mechanism and next-event hypothesis have not been measured by this view.</p>
      </section>
      <section class="research-desk-lane research-desk-panel">
        <h3>Earnings and scan context</h3>
        <p>Next earnings: <strong>${htmlText(filing.next_earnings_date || "—")}</strong>${filing.next_earnings_estimated === true ? " (estimated)" : filing.next_earnings_estimated === false ? " (stored date)" : " (verification status unknown)"}</p>
        <p class="research-desk-filemeta">Scan: ${scan.present === true ? "on last scan" : scan.present === false ? "not on last scan" : "unknown"}. Stage 2: ${scan.stage2 === true ? "yes" : scan.stage2 === false ? "no" : "—"}. Family: ${htmlText(scan.entry_family || "—")}. Data quality: ${htmlText(scan.data_quality || "—")}.</p>
        <p class="research-desk-source-note muted">Market/sector-adjusted earnings reaction and verified surprise are not supplied on this company record.</p>
        <h3>Same-sector tagged peers</h3>
        ${related.length ? `<div class="research-desk-pills research-desk-peers">${related.map(tickerLink).join(" ")}</div>` : emptyStateHtml("No same-sector scan or holding peers are tagged yet.")}
        <p class="research-desk-source-note muted">Tagged peers are not measured raw, residual, or down-market correlations.</p>
        <p><a class="btn small secondary" href="#researchEarningsSection" data-research-tab-link="earnings">Open earnings desk</a></p>
      </section>
    </div>
    <section class="research-desk-panel"><h3>Daily price history</h3>
      <p class="research-desk-source-note muted">Chart values, if available, use the existing daily chart series. No benchmark series or forecast is implied.</p>
      <div id="researchCompanyChart" class="research-desk-chart" role="group" aria-label="Daily price chart"></div>
    </section>
    <div class="research-desk-lanes">
      <section class="research-desk-lane research-desk-panel"><h3>Valuation and quality</h3>${valuationHtml(payload)}</section>
      <section class="research-desk-lane research-desk-panel"><h3>Filing timeline</h3>
        ${datedEvents.length > 1 ? `<ul class="research-desk-list">${datedEvents.slice(1).map((row) =>
          `<li class="research-desk-list-card">${filingEventHtml(row)}</li>`).join("")}</ul>`
          : emptyStateHtml(lead ? "The single returned event is shown above." : "No other stored filing events.")}
      </section>
    </div>
    <section class="research-desk-panel"><h3>Financials</h3>${financialsTableHtml(payload.financials)}</section>
    <p class="research-desk-fileactions">
      <a class="btn small secondary" href="#quickCheckSection" data-research-tab-link="check">Open Quick check</a>
      <a class="btn small secondary" href="#sharadarBundleSection" data-research-tab-link="check" data-research-check-mode="deep">Sharadar bundle</a>
      <a class="btn small secondary" href="#pricingModelSection" data-research-tab-link="check" data-research-check-mode="deep">Pricing model</a>
      <a class="btn small secondary" href="#researchNotesSection" data-research-tab-link="notes">Notes</a>
    </p>
    ${evidenceFooter(payload)}
  `;
}


export function earningsHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const rows = listRows(payload.rows);
  const upcoming = listRows(payload.upcoming);
  return `${editorialHeader("Earnings evidence", payload.headline || "Earnings", payload,
    "Stored dates and retrieved EPS prints are separate from price response. Estimates are not a verified pre-release vintage, and returns are absolute daily close-to-close observations.")}
    ${kpiStripHtml(payload.kpis)}
    <section class="research-desk-panel"><h3>Report and price response</h3>
      <p class="research-desk-source-note muted">Reaction window: one session after the stored event date. Price windows are anchored to the stored date, not verified publication time. Missing bars and incomplete windows remain unmeasured. No matched SPY/sector reaction supplied.</p>
      ${rows.length ? filterBar("earnings", "Show", [["all","All records"],["reported","Reported prints"],["measured","Reported with measured reaction"],["unconfirmed","Unconfirmed or estimated"]], rows.length) : ""}
      ${rows.length ? deskTable("Stored earnings observations", ["Ticker", "Date / status", "Reported?", "1-session return", "Retrieved estimate / actual (EPS)"],
        rows.map((row) => {
          const report = row.reported === true ? "reported" : row.reported === false ? "unconfirmed" : "unknown";
          const reaction = measuredNumber(row.reaction_1s) == null || row.reported !== true ? "unknown" : "measured";
          const paired = measuredNumber(row.estimate) != null && measuredNumber(row.actual) != null;
          return `<tr data-desk-row="earnings" data-report="${report}" data-reaction="${reaction}"><td>${tickerLink(row.ticker)}</td>
            <td>${htmlText(row.earnings_date || "—")}${row.estimated === true ? ` <span class="muted">estimated</span>` : ""}</td>
            <td>${reportedLabel(row.reported)}</td><td>${metricHtml(reaction === "measured" ? row.reaction_1s : null)}</td>
            <td class="mono-nums">${paired ? `${escapeHtml(String(measuredNumber(row.estimate)))} / ${escapeHtml(String(measuredNumber(row.actual)))}` : "Unavailable"}</td></tr>`;
        }).join("") + `<tr data-desk-filter-empty="earnings" hidden><td colspan="5">No rows match this filter.</td></tr>`, [3, 4])
        : emptyStateHtml("No filing-intel earnings dates are stored.", payload.source_gaps)}
    </section>
    <section class="research-desk-panel"><h3>Upcoming dates</h3>
      ${upcoming.length ? `<ul class="research-desk-list">${upcoming.map((row) => `<li class="research-desk-list-card">${tickerLink(row.ticker)} ${htmlText(row.earnings_date || "—")}
        <span class="research-desk-source-note muted">${row.estimated === false ? "stored date" : "estimated"} &middot; ${htmlText(row.source || "Source unknown")}</span></li>`).join("")}</ul>`
        : emptyStateHtml("No upcoming dates returned.")}
    </section>
    ${sourceGapHtml(payload.source_gaps)}
  `;
}


export function financingHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const rows = listRows(payload.rows);
  return `${editorialHeader("Financing evidence", payload.headline || "Financing", payload,
    "Stored offering, ATM and dilution events. A disclosed amount is not cash proceeds, a proposal is not a completed sale, and price reaction does not prove causation.")}
    <section class="research-desk-panel"><h3>Instrument and pricing evidence</h3>
      <p class="research-desk-source-note muted">Offer terms and cash raised are unavailable unless explicitly measured. Five-session return uses dated local bars where supplied; benchmark adjustment and event timing are not verified.</p>
      ${rows.length ? deskTable("Stored financing events", ["Ticker / date", "Event and evidence", "Disclosed amount", "5-session return", "Offer / discount", "Cash received"],
        rows.map((row) => {
          const offer = measuredNumber(row.offer_price);
          const discount = measuredNumber(row.discount);
          return `<tr><td>${tickerLink(row.ticker)}<p class="research-desk-chips">${chipHtml("date", row.event_date || "Unknown date")}</p></td>
            <td>${htmlText(row.summary || row.change_type || "Stored event")}
              <p class="research-desk-chips">${chipHtml("source", row.source || "filing_intel")}${row.accession ? chipHtml("accession", `Accession ${row.accession}`) : ""}${filingDocLink(row.sec_url)}</p>
              ${row.excerpt ? `<details class="filing-intel-evidence"><summary>Stored excerpt</summary><p class="muted">${htmlText(row.excerpt)}</p></details>` : ""}</td>
            <td class="mono-nums">${escapeHtml(fmtMaybeUsd(row.amount_usd))}</td><td>${metricHtml(row.reaction_5s)}</td>
            <td class="num">${offer == null && discount == null ? "Unavailable" : `${escapeHtml(fmtMaybeUsd(offer))} / ${escapeHtml(fmtMaybePct(discount))}`}</td><td class="num muted">Unavailable</td></tr>`;
        }).join(""), [2, 3, 4, 5])
       : emptyStateHtml("No offering or dilution events are stored.", payload.source_gaps)}
    </section>${sourceGapHtml(payload.source_gaps)}`;
}


export function notesHtml(data) {
  const columns = data?.columns && typeof data.columns === "object" ? data.columns : {};
  const labels = {
    published: "Published view",
    observation: "Filing or expert observation",
    inside: "Inside view",
  };
  return `${editorialHeader("Research journal", "Distinguish the evidence from the view.", data,
      "Stored private notes and book journal excerpts. A note is not a verified publication, independent expert feed, or trade instruction.")}
    <div class="research-desk-notes">${Object.keys(labels).map((key) => {
      const rows = listRows(columns[key]);
      return `<section class="research-desk-panel"><h3>${labels[key]}</h3><p class="research-desk-source-note muted">${rows.length} returned note${rows.length === 1 ? "" : "s"}</p>
        ${rows.length ? `<ul class="research-desk-list">${rows.map((row) => `<li class="research-desk-list-card">
          ${row.ticker ? tickerLink(row.ticker) : ""} ${chipHtml("source", row.source || "Source unknown")}${chipHtml("date", compactSourceDate(row.created_at))}
          <p>${htmlText(row.body)}</p></li>`).join("")}</ul>`
          : emptyStateHtml("No notes in this column yet.")}</section>`;
    }).join("")}</div>${sourceGapHtml(data?.source_gaps)}`;
}


export function libraryHtml(data) {
  const rows = listRows(data?.rows);
  return `${editorialHeader("Local library", "Research files on this workspace.", data,
      "Only returned local filenames and stored text previews are shown. No shared research corpus, AI interpretation, or provenance verification is implied.")}
    <section class="research-desk-panel"><h3>${rows.length} file${rows.length === 1 ? "" : "s"} returned</h3>
      ${rows.length ? `<ul class="research-desk-list">${rows.map((row) =>
        `<li class="research-desk-list-card"><strong>${htmlText(row.name)}</strong>
          <span class="research-desk-source-note muted">${htmlText(row.suffix || "File type unknown")} &middot; ${escapeHtml(fmtMaybeCount(row.bytes))} bytes</span>
          <p>${row.preview ? htmlText(row.preview) : "No text preview supplied."}</p></li>`).join("")}</ul>`
        : emptyStateHtml("No local research files returned. Upload a PDF, text note, Markdown file, or CSV.")}
    </section>${sourceGapHtml(data?.source_gaps)}`;
}


export function followingHtml(data) {
  const rows = listRows(data?.rows);
  return `${editorialHeader("Following", "Watchlist, holdings, and last-scan names.", data,
    "The current desk coverage combines tagged roles, not the entire equity universe. Last close and daily move are available only when local daily bars exist; individual as-of dates are not supplied.")}
    <section class="research-desk-panel"><h3>${rows.length} tagged names returned</h3>
      ${rows.length ? deskTable("Following and holding tags", ["Ticker", "Last close", "1 session", "Roles", "Watchlist note"],
        rows.map((row) => `<tr><td>${tickerLink(row.ticker)}</td><td class="mono-nums">${escapeHtml(fmtMaybeUsd(row.last_close))}</td>
          <td>${metricHtml(row.ret_1s)}</td><td><div class="research-desk-pills">${(Array.isArray(row.roles) ? row.roles : []).map((role) => `<span class="research-desk-flag">${htmlText(role)}</span>`).join("") || "—"}</div></td>
          <td>${htmlText(row.note || "—")}</td></tr>`).join(""), [1, 2])
        : emptyStateHtml("Nothing is on the watchlist, book, or last scan yet.", data?.source_gaps)}
    </section>${sourceGapHtml(data?.source_gaps)}`;
}

export function mapHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const rows = listRows(payload.rows);
  const themes = listRows(payload.themes);
  const values = rows.map((row) => measuredNumber(row.vs_spy)).filter((n) => n != null);
  const scale = values.length ? Math.max(1, ...values.map(Math.abs)) : null;
  const ranked = [...rows].sort((a,b) => (measuredNumber(b.vs_spy) ?? -Infinity) - (measuredNumber(a.vs_spy) ?? -Infinity));
  return `
    ${editorialHeader("Relative market terrain", values.length ? `${ranked[0].name || ranked[0].etf || "A sector"} has the highest measured relative return: ${fmtMaybePp(ranked[0].vs_spy)} vs SPY.` : payload.headline || "Sectors ranked by measured return versus SPY.", payload,
      "Each row is a measured sector ETF comparison, not a stock-level heatmap or synthetic score. Zero means in line with SPY; missing comparisons have no bar.")}
    <section class="research-desk-panel"><h3>Sector move against SPY</h3>
      <p class="research-desk-source-note muted">${values.length} of ${rows.length} sector comparisons measured. ${scale == null ? "No measured scale." : `Shared scale: -${scale.toFixed(2)} pp to +${scale.toFixed(2)} pp. Center = 0 pp.`}</p>
      ${rows.length ? `<div class="research-desk-map">${ranked.map((row) => {
        const geom = mapBarGeometry(row.vs_spy, scale);
        const bar = geom == null ? `<span class="research-desk-map-bar" data-map-bar="unknown"></span>`
          : `<span class="research-desk-map-bar" data-map-bar="measured" data-sign="${geom.sign}" style="left:${geom.left.toFixed(4)}%;width:${geom.width.toFixed(4)}%"></span>`;
        const etf = tickerSymbol(row.etf);
        const stageNames = tickerList(row.stage2_names);
        const stageCopy = stageNames.length ? stageNames.slice(0,4).join(" ") :
          measuredInteger(row.stage2_count) === 0 ? "no Stage 2 scan names" : "Stage 2 names unavailable";
        const content = `<span>${htmlText(row.name || etf || "Unknown sector")} <span class="muted">${htmlText(etf)}</span></span>
          <span class="research-desk-map-track" aria-hidden="true">${bar}</span>
          ${metricHtml(row.vs_spy, "pp")}<span class="muted">${htmlText(stageCopy)}</span>`;
        return etf ? `<button type="button" class="research-desk-map-row" data-research-sector="${escapeHtml(etf)}">${content}</button>`
          : `<div class="research-desk-map-row">${content}</div>`;
      }).join("")}</div>` : emptyStateHtml("Sector heatmap rows are not loaded. The map stays empty.", payload.source_gaps)}
    </section>
    <section class="research-desk-panel"><h3>Theme Stage 2</h3>
      ${themes.length ? `<ul class="research-desk-list">${themes.map((row) =>
        `<li class="research-desk-list-card"><strong>${htmlText(row.name || row.id)}</strong> ${row.stage2 === true ? "Stage 2" : row.stage2 === false ? "not Stage 2" : htmlText(row.status || "unavailable")}
        <span class="research-desk-source-note muted">Count: ${escapeHtml(fmtMaybeCount(row.stage2_count))}</span>
        <div class="research-desk-pills">${tickerList(row.leaders).map(tickerLink).join(" ")}</div></li>`).join("")}</ul>`
        : emptyStateHtml("Theme Stage 2 rows are not loaded.")}
      ${payload.theme_cache ? cacheStatusHtml({ cache: payload.theme_cache, stale: payload.theme_cache.stale }) : ""}
    </section>
    ${evidenceFooter(payload, true)}
  `;
}

export function guideHtml(data) {
  const steps = Array.isArray(data?.steps) ? data.steps.filter((step) => step && typeof step === "object") : [];
  const edgeHref = "/?screen=research&section=edge";
  return `<ol class="research-desk-guide">${steps
    .map((step) => {
      const link = step.id === "edge" && step.href === edgeHref
        ? ` <a href="${escapeHtml(edgeHref)}">Open Edge evidence</a>` : "";
      return `<li><strong>${htmlText(step.title)}</strong> ${htmlText(step.body)}${link}</li>`;
    })
    .join("")}</ol>`;
}

export function edgeHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  if (tenantScopeGap(payload, ["edge_scope", "historical_scope", "historical_edge_scope"])) {
    return `
    <p class="research-desk-kicker">Edge</p>
    <h2 class="research-desk-headline">${htmlText(payload.headline || "Historical edge evidence is not authorized on this desk.")}</h2>
    <p class="muted">${htmlText(payload.holdout_note || "UNMEASURED is not a pass.")}</p>
    <div class="research-desk-kpis">
      <div class="research-desk-kpi"><span>Status</span><strong>unavailable</strong><small class="muted">Tenant historical evidence is not authorized</small></div>
      <div class="research-desk-kpi"><span>Verdict</span><strong>Unknown</strong><small class="muted">Operator dossier counts stay hidden</small></div>
      <div class="research-desk-kpi"><span>Strongest candidate</span><strong>Unknown</strong><small class="muted">Operator dossier counts stay hidden</small></div>
      <div class="research-desk-kpi"><span>Promotion</span><strong>${htmlText(payload.promotion === false ? "false" : "Unknown")}</strong><small class="muted">Stays false until a signed ledger</small></div>
    </div>
    <p class="muted">Coverage: tickers requested —, loaded —, panel rows —, weeks —.</p>
    <p class="muted">No stored hypothesis scores.</p>
    <p class="muted">Book-diagnosis highlights are not stored.</p>
    <p class="muted">Floors in the dossier: PF mean —, worst-era PF —.</p>
    ${sourceGapHtml(payload.source_gaps)}
  `;
  }
  const status = String(payload.status || "").trim();
  const verdict = payload.verdict == null || payload.verdict === "" ? "—" : String(payload.verdict);
  const noSurvivor =
    verdict === "no_survivor" || verdict === "no_credible_alpha" || status === "missing" || status === "unreadable";
  const candidate =
    noSurvivor || payload.strongest_candidate == null || payload.strongest_candidate === ""
      ? "none"
      : String(payload.strongest_candidate);
  const evidence = payload.candidate_evidence && typeof payload.candidate_evidence === "object" ? payload.candidate_evidence : {};
  const blockers = Array.isArray(payload.blockers) ? payload.blockers : [];
  const invalidation = Array.isArray(payload.invalidation) ? payload.invalidation : [];
  const diagnosis = payload.book_diagnosis && typeof payload.book_diagnosis === "object" ? payload.book_diagnosis : null;
  const floors = payload.floors && typeof payload.floors === "object" ? payload.floors : {};
  const coverage = payload.coverage && typeof payload.coverage === "object" ? payload.coverage : {};
  const hypothesisRows = Array.isArray(payload.hypothesis_rows) ? payload.hypothesis_rows : [];
  const requested = measuredInteger(coverage.tickers_requested);
  const sampleScope =
    payload.sample_scope == null || payload.sample_scope === ""
      ? requested == null
        ? "—"
        : requested < 2000
          ? "smoke"
          : "full_universe"
      : String(payload.sample_scope);
  const missingHeadline =
    status === "missing"
      ? "The edge-discovery dossier is not stored yet."
      : status === "unreadable"
        ? "The stored edge-discovery dossier could not be read."
        : payload.headline || "Edge discovery dossier";
  return `
    <p class="research-desk-kicker">Edge</p>
    <h2 class="research-desk-headline">${htmlText(missingHeadline)}</h2>
    <p class="muted">${htmlText(payload.holdout_note || "2020-2026 is examined evidence. It is not a holdout.")}</p>
    <div class="research-desk-kpis">
      <div class="research-desk-kpi"><span>Status</span><strong>${htmlText(status || "—")}</strong><small class="muted">Stored dossier status</small></div>
      <div class="research-desk-kpi"><span>Verdict</span><strong>${htmlText(verdict)}</strong><small class="muted">From the stored dossier only</small></div>
      <div class="research-desk-kpi"><span>Strongest candidate</span><strong>${htmlText(candidate)}</strong><small class="muted">${candidate === "none" ? "none" : "Stored id"}</small></div>
      <div class="research-desk-kpi"><span>Promotion</span><strong>${htmlText(payload.promotion === true ? "true" : payload.promotion === false ? "false" : "—")}</strong><small class="muted">Stays false until a signed ledger</small></div>
    </div>
    <p>Verdict: <strong>${htmlText(verdict)}</strong>. Strongest candidate: <strong>${htmlText(candidate)}</strong>.</p>
    <p class="muted">Universe: ${htmlText(payload.universe_classification || "not stored")}. This tab reports stored verdicts. It does not rank candidates.</p>
    <p class="muted">Study ${htmlText(payload.study_id || "—")} · cycle ${escapeHtml(fmtMaybeCount(payload.cycle))} · generated ${htmlText(payload.generated_at || "—")} · scope ${htmlText(sampleScope)}.</p>
    <p class="muted">Coverage: tickers requested ${escapeHtml(fmtMaybeCount(coverage.tickers_requested))}, loaded ${escapeHtml(fmtMaybeCount(coverage.tickers_loaded))}, panel rows ${escapeHtml(fmtMaybeCount(coverage.panel_rows))}, weeks ${escapeHtml(fmtMaybeCount(coverage.weeks))}.</p>
    <p class="muted">Preregistration ${htmlText(payload.preregistration_sha256 || "not stored")}. Amendment ${htmlText(payload.amendment_id || "none stored")}.</p>
    ${
      Array.isArray(payload.limitations) && payload.limitations.length
        ? `<h3>Limitations</h3><ul class="research-desk-list">${payload.limitations
            .map((item) => `<li>${htmlText(item)}</li>`)
            .join("")}</ul>`
        : ""
    }
    ${
      status === "loaded" && candidate !== "none"
        ? `<h3>Stored evidence</h3>
    ${deskTable("Stored candidate evidence", ["Window", "n", "Mean excess vs SPY", "CI low"], `<tr>
        <td>${htmlText(evidence.window || "—")}</td>
        <td class="mono-nums">${escapeHtml(fmtMaybeCount(evidence.n))}</td>
        <td class="mono-nums">${escapeHtml(fmtMaybeNumber(evidence.mean_excess_spy, 4))}</td>
        <td class="mono-nums">${escapeHtml(fmtMaybeNumber(evidence.week_block_ci95_lo, 4))}</td>
      </tr>`, [1, 2, 3])}`
        : `<p class="muted">No surviving candidate is inspectable from the stored dossier.</p>`
    }
    <h3>Stored hypotheses</h3>
    ${
      hypothesisRows.length
        ? `${deskTable("Stored hypothesis scores", ["Hypothesis", "Family", "Dev n", "Dev excess vs SPY", "Dev CI low", "Examined n", "Examined excess vs SPY"], hypothesisRows
          .map(
            (row) => `<tr>
          <td>${htmlText(row.id || "—")}</td>
          <td>${htmlText(row.family || "—")}</td>
          <td class="mono-nums">${escapeHtml(fmtMaybeCount(row.development_n))}</td>
          <td class="mono-nums">${escapeHtml(fmtMaybeNumber(row.development_mean_excess_spy, 4))}</td>
          <td class="mono-nums">${escapeHtml(fmtMaybeNumber(row.development_ci95_lo, 4))}</td>
          <td class="mono-nums">${escapeHtml(fmtMaybeCount(row.examined_n))}</td>
          <td class="mono-nums">${escapeHtml(fmtMaybeNumber(row.examined_mean_excess_spy, 4))}</td>
        </tr>`
          )
          .join(""), [2, 3, 4, 5, 6])}
      <p class="muted">Rows are stored scores. They are not a ranking and they are not a promotion.</p>`
        : `<p class="muted">No stored hypothesis scores.</p>`
    }
    <h3>Blockers</h3>
    ${
      blockers.length
        ? `<ul class="research-desk-list">${blockers
            .map((row) => `<li><strong>${htmlText(row.id)}</strong> <span class="muted">${htmlText(row.reason || "—")}</span></li>`)
            .join("")}</ul>`
        : `<p class="muted">No stored blockers.</p>`
    }
    <h3>Invalidation</h3>
    ${
      invalidation.length
        ? `<ul class="research-desk-list">${invalidation.map((item) => `<li>${htmlText(item)}</li>`).join("")}</ul>`
        : `<p class="muted">No stored invalidation criteria.</p>`
    }
    <h3>Book diagnosis</h3>
    ${
      diagnosis
        ? `${deskTable("Stored book diagnosis", ["Trades", "PF", "Expectancy", "Win rate"], `<tr>
              <td class="mono-nums">${escapeHtml(fmtMaybeCount(diagnosis.n_trades))}</td>
              <td class="mono-nums">${escapeHtml(fmtMaybeNumber(diagnosis.pf, 2))}</td>
              <td class="mono-nums">${escapeHtml(fmtMaybeNumber(diagnosis.expectancy, 4))}</td>
              <td class="mono-nums">${escapeHtml(fmtMaybeRatio(diagnosis.win_rate))}</td>
            </tr>`, [0, 1, 2, 3])}
          <p class="muted">${htmlText(diagnosis.note || "")}</p>`
        : `<p class="muted">Book-diagnosis highlights are not stored.</p>`
    }
    <p class="muted">Floors in the dossier: PF mean ${escapeHtml(fmtMaybeNumber(floors.pf_mean, 2))}, worst-era PF ${escapeHtml(fmtMaybeNumber(floors.worst_era_pf, 2))}.</p>
    ${sourceGapHtml(payload.source_gaps)}
  `;
}

// Evidence counters require observed nonnegative integer counts; unknown is not zero.
function evidenceCount(value) {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0 ? String(value) : "Unknown";
}

function evidenceKpi(label, value, note) {
  return '<div class="research-desk-kpi"><span>' + htmlText(label) + '</span><strong>' +
    htmlText(value) + '</strong><small class="muted">' + htmlText(note) + '</small></div>';
}

function publicArtifactLabel(value) {
  if (typeof value !== "string") return "Unknown";
  const text = value.trim();
  if (!text) return "Unknown";
  if (
    /^[A-Za-z]:[\\/]/.test(text) ||
    text.startsWith("\\\\") ||
    text.startsWith("file:") ||
    text.includes("..") ||
    /^\/(?:Users|home|tmp|var|opt|mnt|root)\b/.test(text)
  ) {
    return "stored artifacts";
  }
  return text;
}

function readinessObject(payload) {
  return payload.readiness && typeof payload.readiness === "object" && !Array.isArray(payload.readiness)
    ? payload.readiness
    : null;
}

function boundedTextList(value, limit = 8) {
  if (!Array.isArray(value)) return [];
  return value
    .slice(0, limit)
    .map((item) => (typeof item === "string" || typeof item === "number" ? String(item) : ""))
    .filter((item) => item);
}

function nonnegativeCount(value) {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0 ? value : null;
}

function hasOwnCount(counts, key) {
  return Boolean(counts && typeof counts === "object" && Object.prototype.hasOwnProperty.call(counts, key));
}

function fixtureRow(row) {
  if (!row || typeof row !== "object") return false;
  if (row.fixture === true || row.fixture_flag === "fixture" || row.peer_readiness_is_synthetic === true) return true;
  return false;
}

function malformedFixtureFlag(row) {
  if (!row || typeof row !== "object") return false;
  if (row.fixture_flag_malformed === true || row.fixture_flag === "malformed") return true;
  if (!Object.prototype.hasOwnProperty.call(row, "fixture")) return true;
  return row.fixture !== true && row.fixture !== false;
}

function fixtureContamination(counts, events) {
  const fixtureEvents = nonnegativeCount(counts?.fixture_events);
  if (fixtureEvents != null && fixtureEvents > 0) return true;
  if (!Array.isArray(events)) return false;
  return events.some((row) => fixtureRow(row) || malformedFixtureFlag(row));
}

function realOnlyReadinessCount(counts, readiness, aliasKey, mixedKey, contaminated) {
  if (hasOwnCount(counts, aliasKey)) return evidenceCount(counts[aliasKey]);
  if (readiness?.counts_are_real_only === true) return evidenceCount(counts?.[mixedKey]);
  if (contaminated) return "Unknown";
  return evidenceCount(counts?.[mixedKey]);
}

function tenantScopeGap(payload, gapIds) {
  if (!payload || typeof payload !== "object") return false;
  if (payload.status === "unavailable") return true;
  if (payload.authorization === "not_authorized") return true;
  if (payload.authorized === false) return true;
  const gaps = Array.isArray(payload.source_gaps) ? payload.source_gaps : [];
  return gaps.some((row) => row && typeof row === "object" && gapIds.includes(row.id));
}

function peerReadinessValue(readiness) {
  const counts = readiness?.counts && typeof readiness.counts === "object" ? readiness.counts : {};
  const countedAssessed = nonnegativeCount(counts.real_peer_assessed_events);
  const countedFeasible = nonnegativeCount(counts.real_peer_feasible_events);
  if (countedAssessed != null && countedAssessed > 0 && countedFeasible != null && countedFeasible <= countedAssessed) {
    return `${countedFeasible} feasible / ${countedAssessed} assessed`;
  }
  if (hasOwnCount(counts, "real_peer_assessed_events") || hasOwnCount(counts, "real_peer_feasible_events")) return "Unknown";
  const events = Array.isArray(readiness?.events) ? readiness.events : [];
  let feasible = 0;
  let assessed = 0;
  for (const row of events) {
    if (!row || typeof row !== "object") continue;
    if (fixtureRow(row) || malformedFixtureFlag(row)) continue;
    if (row.peer_feasible === true) {
      feasible += 1;
      assessed += 1;
    } else if (row.peer_feasible === false) {
      assessed += 1;
    }
  }
  if (!assessed) return "Unknown";
  return `${feasible} feasible / ${assessed} assessed`;
}

function readinessHtml(payload, enrollment, ledgerAvailable) {
  const tenantGap = tenantScopeGap(payload, ["prospective_scope"]);
  const readiness = tenantGap ? null : readinessObject(payload);
  const counts = readiness?.counts && typeof readiness.counts === "object" ? readiness.counts : {};
  const status = tenantGap
    ? "UNMEASURED"
    : readiness
      ? readiness.status || "UNMEASURED"
      : "UNMEASURED";
  const ledgerState = tenantGap ? "unavailable" : readiness?.ledger_state || "Unknown";
  const eligibility = ledgerAvailable ? evidenceCount(enrollment.eligible_events) : "Unknown";
  const genuineReceipts = readiness ? evidenceCount(counts.issuer_receipts_genuine_verified) : "Unknown";
  const fixtureReceipts = readiness ? evidenceCount(counts.issuer_receipts_fixture_verified) : "Unknown";
  const contaminated = readiness ? fixtureContamination(counts, readiness.events) : false;
  const matured = readiness ? realOnlyReadinessCount(counts, readiness, "real_matured_events", "matured_events", contaminated) : "Unknown";
  const measurable = readiness
    ? realOnlyReadinessCount(counts, readiness, "real_measurable_events", "measurable_events", contaminated)
    : "Unknown";
  const fixtureMatured = readiness ? evidenceCount(counts.fixture_matured_events) : "Unknown";
  const fixtureMeasurable = readiness ? evidenceCount(counts.fixture_measurable_events) : "Unknown";
  const realEvents = readiness ? evidenceCount(counts.real_events) : "Unknown";
  const fixtureEvents = readiness ? evidenceCount(counts.fixture_events) : "Unknown";
  const peerValue = readiness ? peerReadinessValue(readiness) : "Unknown";
  const deferred =
    readiness?.maturity_deferred === true ? "deferred" : readiness?.maturity_deferred === false ? "not deferred" : "Unknown";
  const missing = boundedTextList(readiness?.missing);
  const deferredReasons = boundedTextList(readiness?.maturity_deferred_reasons);
  const asOfAge = ageSecFromTimestamp(readiness?.as_of);
  const lockOk = readiness?.locks && typeof readiness.locks === "object" ? readiness.locks.ok : null;
  const lockLabel = lockOk === true ? "verified" : lockOk === false ? "failed" : "Unknown";
  const fixtureEventRows = Array.isArray(readiness?.events) ? readiness.events.some((row) => fixtureRow(row)) : false;
  const fixtureNote =
    (fixtureEvents !== "Unknown" && fixtureEvents !== "0") || fixtureEventRows
      ? `Fixture events ${htmlText(fixtureEvents)} are synthetic and are not live evidence.`
      : "Fixture verification is not genuine prospective evidence.";
  const fixtureMaturityNote =
    fixtureMeasurable !== "Unknown" || fixtureMatured !== "Unknown"
      ? ` Fixture measurable ${htmlText(fixtureMeasurable)}. Fixture matured ${htmlText(fixtureMatured)}. Fixture maturity is synthetic and is not live evidence.`
      : "";
  return `
    <h3>Readiness indicators</h3>
    <p class="muted">Readiness ${htmlText(status)}. Ledger state ${htmlText(ledgerState)}. Readiness is not measured alpha. UNMEASURED is not a pass.</p>
    <div class="research-desk-kpis">
      ${evidenceKpi("Eligibility readiness", eligibility, "Stored verified eligible count; not a return verdict")}
      ${evidenceKpi("Issuer receipt readiness", genuineReceipts, "Genuine verified receipts only; fixture counts stay separate")}
      ${evidenceKpi("Maturity readiness", matured, `Matured events; measurable ${measurable}; maturity ${deferred}`)}
      ${evidenceKpi("Peer readiness", peerValue, "Real observed peer feasibility only; fixture and unknown flags stay Unknown")}
    </div>
    <p class="muted">Real events ${htmlText(realEvents)}. Fixture issuer receipts ${htmlText(fixtureReceipts)}. ${fixtureNote}${fixtureMaturityNote}</p>
    <p class="muted">Readiness as-of ${htmlText(readiness?.as_of || "Unknown")}. Age ${htmlText(asOfAge == null ? "Unknown" : `${asOfAge}s`)}. Parent lock ${htmlText(readiness?.parent_locked_at || payload.parent_locked_at || "Unknown")}. Locked digests ${htmlText(lockLabel)}.</p>
    ${
      missing.length
        ? `<h3>Readiness blockers</h3><ul class="research-desk-list">${missing
            .map((item) => `<li>${htmlText(item)}</li>`)
            .join("")}</ul>`
        : `<p class="muted">${htmlText(tenantGap ? "Tenant prospective evidence is not authorized; readiness blockers stay Unknown." : readiness ? "No stored readiness blockers." : "Readiness summary is not stored.")}</p>`
    }
    ${
      deferredReasons.length
        ? `<ul class="research-desk-list">${deferredReasons
            .map((item) => `<li class="muted">${htmlText(item)}</li>`)
            .join("")}</ul>`
        : ""
    }
  `;
}

export function prospectiveHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const tenantGap = tenantScopeGap(payload, ["prospective_scope"]);
  const enrollment = tenantGap || payload.ledger_available === false || payload.status === "missing" || payload.status === "unavailable" ? {} :
    payload.enrollment && typeof payload.enrollment === "object" ? payload.enrollment : {};
  const cycle4 = payload.cycle4_diagnostic && typeof payload.cycle4_diagnostic === "object" ? payload.cycle4_diagnostic : {};
  const required = payload.required_fields && typeof payload.required_fields === "object" ? payload.required_fields : {};
  const missing = payload.missing_fields && typeof payload.missing_fields === "object" ? payload.missing_fields : {};
  const fixture = payload.fixture_protocol && typeof payload.fixture_protocol === "object" ? payload.fixture_protocol : null;
  const provenance = tenantGap ? {} : payload.provenance && typeof payload.provenance === "object" ? payload.provenance : {};
  const requiredRows = Object.entries(required);
  const missingRows = Object.entries(missing);
  const ledgerAvailable = !tenantGap && payload.ledger_available !== false && payload.status !== "missing" &&
    payload.status !== "unavailable" && payload.enrollment && typeof payload.enrollment === "object";
  const candidateCount = evidenceCount(enrollment.candidate_events);
  const missingText = !ledgerAvailable ? "Evidence ledger unavailable; event completeness is unknown." :
    candidateCount === "0" ? "No real event candidates recorded; completeness has not been tested." :
    "No missing-field counts stored. This is not proof that evidence is complete.";
  const captureNote = payload.capture_authorized === true ? "Authorized; not proof a collector is running" :
    payload.capture_authorized === false && ledgerAvailable ? "Operator authorization not recorded" : "Authorization unknown";
  const captureReport =
    payload.capture_report_available === true ? "stored" :
    payload.capture_report_available === false ? "not stored" : "Unknown";
  const clockLine = (label, value) => {
    const age = ageSecFromTimestamp(value);
    return `${label} ${htmlText(value || "Unknown")}. Age ${htmlText(age == null ? "Unknown" : `${age}s`)}`;
  };
  return `
    <h3>Prospective E1 / M1 evidence</h3>
    <p><strong>Research only. Promotion blocked.</strong></p>
    <p>${htmlText(payload.headline || "Prospective evidence is not stored yet.")}</p>
    <p class="muted">${htmlText(payload.holdout_note || "UNMEASURED is not a pass.")}</p>
    <div class="research-desk-kpis">
      ${evidenceKpi("Stored capture status", payload.capture_status || "Unknown", captureNote)}
      ${evidenceKpi("Genuine surprise", payload.genuine_surprise_status || "UNMEASURED", "Unmeasured is not a pass")}
      ${evidenceKpi("Verified eligible events", evidenceCount(enrollment.eligible_events), "Eligibility verified; not a return verdict")}
      ${evidenceKpi("Plugin LIVE", payload.plugin_live || "Unknown", "No promotion from this study")}
    </div>
    <p class="muted">Capture report ${htmlText(captureReport)}. Stored capture status is not proof a collector is running.</p>
    <h3>Evidence pipeline</h3>
    <div class="research-desk-kpis">
      ${evidenceKpi("Consensus snapshots", evidenceCount(enrollment.consensus_snapshots), "All recorded snapshots")}
      ${evidenceKpi("Verified receipts", evidenceCount(enrollment.receipt_verified_snapshots), "Verified normalized receipt, not issuer EPS comparability")}
      ${evidenceKpi("Provisional snapshots", evidenceCount(enrollment.provisional_snapshots), "Not verified pre-announcement evidence")}
      ${evidenceKpi("Event observations", evidenceCount(enrollment.event_observations), "Includes repeat observations")}
      ${evidenceKpi("Unique event candidates", candidateCount, "Real event identities, before eligibility")}
      ${evidenceKpi("Eligibility unverified", evidenceCount(enrollment.eligibility_unverified_events), "Not enrolled in verified eligibility")}
      ${evidenceKpi("Unmeasured events", evidenceCount(enrollment.unmeasured_events), "Missing verified surprise or event evidence")}
      ${evidenceKpi("Pending outcomes", evidenceCount(enrollment.pending_outcomes), "Candidate rows without outcomes")}
      ${evidenceKpi("Outcome records", evidenceCount(enrollment.completed_evidence), "Stored outcome rows, not a qualification result")}
    </div>
    <p class="muted">Stored evidence: ${htmlText(publicArtifactLabel(provenance.source))}. ${clockLine("Last capture", provenance.last_capture_at)}. ${clockLine("Ledger updated", provenance.ledger_updated_at)}. ${clockLine("Readiness audit", provenance.audit_at)}.</p>
    <p class="muted">Parent lock ${htmlText(payload.parent_locked_at || "Unknown")}. Amendment ${htmlText(payload.amendment_id || "not stored")}; locked ${htmlText(payload.amendment_locked_at || "Unknown")}. Cycle-2 dossier preserved: ${htmlText(payload.cycle2_dossier_preserved === true ? "true" : payload.cycle2_dossier_preserved === false ? "false" : "Unknown")}.</p>
    <p class="muted">Cycle 4 diagnostic verdict: ${htmlText(cycle4.verdict || "not stored")}. ${htmlText(cycle4.note || "Cycle 4 does not replace the frozen cycle-2 dossier.")}</p>
    ${readinessHtml(payload, enrollment, ledgerAvailable)}
    ${sourceGapHtml(payload.source_gaps)}
    <h3>Required fields</h3>
    ${
      requiredRows.length
        ? `<ul class="research-desk-list">${requiredRows
            .map(([key, row]) => `<li><strong>${htmlText(key)}</strong> <span class="muted">${htmlText((row && row.status) || "Unknown")} - ${htmlText((row && row.reason) || "")}</span></li>`)
            .join("")}</ul>`
        : `<p class="muted">Required-field audit is not stored.</p>`
    }
    <h3>Missing fields on candidate events</h3>
    ${
      missingRows.length
        ? `<ul class="research-desk-list">${missingRows
            .map(([key, n]) => `<li><strong>${htmlText(key)}</strong> <span class="muted">${htmlText(evidenceCount(n))}</span></li>`)
            .join("")}</ul>`
        : `<p class="muted">${htmlText(missingText)}</p>`
    }
    ${
      fixture
        ? `<p class="muted">Fixture protocol check: ${htmlText(evidenceCount(fixture.n_measured))} measured synthetic events. Fixture scores are not prospective evidence. Promotion verdict is blank.</p>`
        : `<p class="muted">Fixture protocol results are not stored.</p>`
    }
    <p class="muted">Primary endpoint is not shown. Confidence is not scored from incomplete prospective observations.</p>
    ${payload.primary_endpoint == null && payload.confidence_score == null ? "" : `<p class="muted">Stored endpoint and confidence values are withheld until prospective evidence is complete.</p>`}
  `;
}

/** Show each independently available source, even if the other fails. */
export function edgeDeskResult(edgeOut, prospectiveOut) {
  const edgeOk = edgeOut?.ok === true;
  const prospectiveOk = prospectiveOut?.ok === true;
  const failure = (title, result) => `<h3>${htmlText(title)}</h3><p role="status" class="muted">${htmlText(result?.user_message || result?.error || "Request failed.")}</p>`;
  const retry = edgeOk && prospectiveOk ? "" :
    '<button type="button" class="btn small secondary" data-research-desk-retry="researchEdgeSection">Retry evidence sources</button>';
  return {
    state: edgeOk || prospectiveOk ? "success" : "error",
    html: (prospectiveOk ? prospectiveHtml(prospectiveOut.data) : failure("Prospective evidence unavailable", prospectiveOut)) +
      (edgeOk ? edgeHtml(edgeOut.data) : failure("Historical edge dossier unavailable", edgeOut)) + retry,
  };
}
