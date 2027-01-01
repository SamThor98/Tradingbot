/**
 * Pure Research desk view helpers. No fetch, no DOM writes.
 */

import { escapeHtml, htmlText, safeHttpUrl } from "./format.js";
import { humanizeKey } from "./humanize.js";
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
  return "";
}

function reportedLabel(value) {
  if (value === true) return "yes";
  if (value === false) return "no";
  return "";
}


function signOf(value) {
  const n = measuredNumber(value);
  return n == null ? "unknown" : n > 0 ? "positive" : n < 0 ? "negative" : "zero";
}

export function fmtMaybePp(value) {
  const n = measuredNumber(value);
  return n == null ? "" : `${n > 0 ? "+" : ""}${n.toFixed(2)} pp`;
}

function metricHtml(value, unit = "pct") {
  const shown = measuredNumber(value) == null ? "" : unit === "pp" ? fmtMaybePp(value) : fmtMaybePct(value);
  return `<span class="mono-nums research-desk-metric" data-sign="${signOf(value)}">${escapeHtml(shown)}</span>`;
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
  const name = row.name || etf || "";
  return etf
    ? `<button type="button" class="research-desk-sector" data-research-sector="${escapeHtml(etf)}">${htmlText(name)}</button> <span class="muted">${htmlText(etf)}</span>`
    : htmlText(name);
}

/** A compact business date or measured source timestamp, never an invented price clock. */
function compactSourceDate(value) {
  if (typeof value !== "string") return "";
  const raw = value.trim();
  const businessDate = /^(\d{4})-(\d{2})-(\d{2})$/.exec(raw);
  if (businessDate) {
    const [, y, m, d] = businessDate;
    const year = Number(y), month = Number(m), day = Number(d);
    return year > 0 && month >= 1 && month <= 12 && day >= 1 && day <= daysInMonth(year, month)
      ? raw : "";
  }
  const parsed = measuredTimestampMs(raw);
  return parsed == null ? "" : new Date(parsed).toISOString().slice(0, 16).replace("T", " ") + " UTC";
}

function leadMeta() {
  return `<div class="research-desk-lead-meta" hidden></div>`;
}

function editorialHeader(kicker, title) {
  return `<header class="research-desk-editorial">
    <p class="research-desk-kicker">${htmlText(kicker)}</p>
    ${leadMeta()}
    <h2 class="research-desk-headline">${htmlText(title)}</h2>
  </header>`;
}

function evidenceFooter() {
  return "";
}

/** `numeric` lists the column indexes whose header lines up with right-aligned figures. */
function deskTable(label, headers, body, numeric = []) {
  return `<div class="research-desk-table-wrap" role="region" aria-label="${escapeHtml(label)}" tabindex="0"><table class="research-desk-table" aria-label="${escapeHtml(label)}"><thead><tr>${headers.map((h, i) => `<th scope="col"${numeric.includes(i) ? ' class="num"' : ""}>${htmlText(h)}</th>`).join("")}</tr></thead><tbody>${body}</tbody></table></div>`;
}

/** A citation chip repeats a stored receipt field. It never implies verification. */
function chipHtml(kind, value) {
  return `<span class="research-desk-chip" data-chip="${escapeHtml(kind)}">${htmlText(value)}</span>`;
}

/** Say what is missing, then repeat the disclosed gaps. No reason is inferred when none was supplied. */
function emptyStateHtml(message) {
  return `<div class="research-desk-empty-state"><p class="muted">${htmlText(message)}</p></div>`;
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
  if (number == null) return "";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}%`;
}

export function fmtMaybeUsd(value) {
  const number = measuredNumber(value);
  if (number == null) return "";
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
  if (number == null) return "";
  return `${number.toFixed(1)}x`;
}

export function fmtMaybeRatio(value) {
  const number = measuredNumber(value);
  if (number == null) return "";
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

export function deskLoadingHtml(label = "Loading...") {
  return `<div class="research-desk-skeleton" aria-busy="true" aria-live="polite">
    <span></span><span></span><span></span>
    <div class="research-desk-skeleton-tiles" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
    <div class="research-desk-skeleton-rows" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
    <p class="muted" data-research-desk-loading>${htmlText(label)}</p>
  </div>`;
}

export function fmtMaybeCount(value) {
  const number = measuredInteger(value);
  return number == null ? "" : String(number);
}

export function cacheStatusHtml(payload) {
  const cache = payload?.cache && typeof payload.cache === "object" ? payload.cache : {};
  const provenance = payload?.provenance && typeof payload.provenance === "object" ? payload.provenance : {};
  const stale = payload?.stale === true || cache.stale === true || provenance.stale === true;
  return `<p class="muted research-desk-cache" data-cache-stale="${stale ? "true" : "false"}" hidden></p>`;
}

export function provenanceHtml() {
  return `<p class="muted research-desk-provenance" hidden></p>`;
}

export function sourceGapHtml() {
  return "";
}


export function kpiStripHtml(kpis) {
  const rows = listRows(kpis);
  return `<div class="research-desk-kpis">${rows.map((kpi) => {
      const unit = kpi.unit === "pct" ? fmtMaybePct(kpi.value)
        : kpi.unit === "pp" ? (measuredNumber(kpi.value) == null ? "" : fmtMaybePp(kpi.value))
        : kpi.unit === "price" ? fmtMaybeUsd(kpi.value)
        : kpi.unit === "multiple" ? fmtMaybeMultiple(kpi.value)
        : fmtMaybeCount(kpi.value);
      if (!unit) return "";
      const signed = ["pct", "pp"].includes(kpi.unit);
      const klass = signed ? "mono-nums research-desk-metric" : "mono-nums";
      const attrs = signed ? ` data-sign="${signOf(kpi.value)}"` : "";
      return `<div class="research-desk-kpi"><span>${htmlText(kpi.label)}</span>
        <strong class="${klass}"${attrs}>${escapeHtml(unit)}</strong></div>`;
    }).join("")}</div>`;
}

export function tickerLink(ticker) {
  const symbol = tickerSymbol(ticker);
  if (!symbol) return htmlText(ticker || "");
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
    ? `${leader.name || leader.etf || "A sector"} ${fmtMaybePp(leader.vs_spy)} vs SPY.`
    : payload.headline || "Daily brief";
  return `
    ${editorialHeader("Daily brief", lead)}
    ${kpiStripHtml(payload.kpis)}
    <div class="research-desk-lanes">
      <section class="research-desk-lane research-desk-panel">
        <h3>Sectors standing out</h3>
        ${standouts.length
          ? deskTable("Sector observations", ["Sector", "Return", "Vs SPY (pp)"],
              [...standouts].sort((a,b) => (measuredNumber(b.vs_spy) ?? -Infinity) - (measuredNumber(a.vs_spy) ?? -Infinity))
                .map((row) => `<tr><td>${sectorButton(row)}</td><td>${metricHtml(row.return_pct)}</td><td>${metricHtml(row.vs_spy, "pp")}</td></tr>`).join(""), [1, 2])
          : emptyStateHtml("")}
        <p><a class="btn small secondary" href="#researchMapSection" data-research-tab-link="map">Map</a>
          <a class="btn small secondary" href="#researchSectorsSection" data-research-tab-link="sectors">Sectors</a></p>
      </section>
      <section class="research-desk-lane research-desk-panel">
        <h3>For you</h3>
        ${forYou.length
          ? `<ul class="research-desk-list">${forYou.map((row) => {
              const flags = Array.isArray(row.flags) ? row.flags : [];
              const date = compactSourceDate(row.as_of);
              return `<li class="research-desk-list-card"><div class="research-desk-pills">${tickerLink(row.ticker)}
                ${flags.map((flag) => `<span class="research-desk-flag">${htmlText(flag)}</span>`).join("")}</div>
                <p>${htmlText(row.headline || "")}</p>
                <div class="research-desk-source-note">${date ? `<span class="research-desk-chip" data-chip="date">${htmlText(date)}</span>` : ""}
                  ${measuredNumber(row.ret_1s) == null ? "" : `1 session ${metricHtml(row.ret_1s)}`}
                  ${measuredNumber(row.ret_5s) == null ? "" : `5 sessions ${metricHtml(row.ret_5s)}`}</div></li>`;
            }).join("")}</ul>`
          : emptyStateHtml("")}
        <p><a class="btn small secondary" href="#researchFollowingSection" data-research-tab-link="following">Following</a></p>
      </section>
    </div>
    ${evidenceFooter()}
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
      const why = n == null ? "" :
        n > 0 ? "Ahead of SPY" : n < 0 ? "Behind SPY" : "In line with SPY";
      return `<tr data-desk-row="sectors" data-move="${signOf(row.vs_spy)}"><td>${sectorButton(row)}</td>
        <td>${htmlText(why)}</td><td>${metricHtml(row.return_pct)}</td><td>${metricHtml(row.vs_spy, "pp")}</td>
        <td class="mono-nums">${escapeHtml(fmtMaybeCount(row.name_count))}</td>
        <td><div class="research-desk-pills"><span class="muted">Lagging</span> ${laggards}</div>
        <div class="research-desk-pills"><span class="muted">Leading</span> ${leaders}</div></td></tr>`;
    }).join("") + `<tr data-desk-filter-empty="sectors" hidden><td colspan="6"></td></tr>`, [2, 3, 4])
    : emptyStateHtml("");
  let drill = "";
  if (selected && typeof selected === "object") {
    const names = listRows(selected.names);
    drill = `<section class="research-desk-panel"><h3>${htmlText(selected.etf || "Selected sector")} tagged names</h3>
      ${names.length
      ? deskTable("Selected sector name evidence", ["Ticker", "1 session", "5 sessions", "20 sessions", "Above 50-day"],
        names.map((row) => `<tr><td>${tickerLink(row.ticker)}</td><td>${metricHtml(row.ret_1s)}</td><td>${metricHtml(row.ret_5s)}</td><td>${metricHtml(row.ret_20s)}</td><td>${row.above_50d === true ? "Yes" : row.above_50d === false ? "No" : ""}</td></tr>`).join(""), [1, 2, 3])
      : `<p class="muted">${htmlText(selected.empty_reason || "")}</p>`}</section>`;
  }
  return `${editorialHeader("Sector evidence", payload.headline || "Sectors vs SPY")}
    <section class="research-desk-panel"><h3>Relative strength table</h3>
      ${measuredNumber(payload.spy_return) == null ? "" : `<p class="research-desk-source-note muted">SPY ${metricHtml(payload.spy_return)}</p>`}
      ${rows.length ? filterBar("sectors", "Show", [["all","All"],["positive","Ahead of SPY"],["negative","Behind SPY"],["zero","In line"],["unknown","Unranked"]], rows.length) : ""}
      ${table}
    </section>${drill}${evidenceFooter()}`;
}


export function screenerHtml(data, state = {}) {
  return renderScreener(data, state, { leadMeta, tickerLink, deskTable, evidenceFooter });
}


function fmtMaybeNumber(value, digits = 2) {
  const number = measuredNumber(value);
  if (number == null) return "";
  return number.toFixed(digits);
}

function financialsTableHtml(financials) {
  const fields = Array.isArray(financials?.fields) ? financials.fields : [];
  const rows = Array.isArray(financials?.rows) ? financials.rows : [];
  if (!fields.length || !rows.length) {
    return emptyStateHtml("");
  }
  return deskTable("Stored financial history", ["Period", ...fields.map((field) => field.label)], rows
    .map(
      (row) =>
        `<tr><td>${htmlText(row.period || "")}</td>${fields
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
  return `${deskTable("Company valuation versus sector peers", ["Metric", "Company", "Sector median"],
      fields.map(([key, label]) =>
        `<tr><td>${htmlText(label)}</td><td class="mono-nums">${escapeHtml(fmtDeskValue(key, valuation[key]))}</td><td class="mono-nums">${median ? escapeHtml(fmtDeskValue(key, median[key])) : ""}</td></tr>`
      ).join(""), [1, 2])}
    ${measuredNumber(pricing.intrinsic_value) == null ? "" : `<p>DCF: <strong>${escapeHtml(fmtMaybeUsd(pricing.intrinsic_value))}</strong></p>`}`;
}

function filingDate(row) {
  return compactSourceDate(row?.event_date);
}

function filingEventHtml(row) {
  const date = filingDate(row);
  return `<p class="research-desk-chips">${date ? chipHtml("date", date) : ""}${
      row.accession ? chipHtml("accession", `Accession ${row.accession}`) : ""}</p>
    <p>${htmlText(row.summary || row.change_type || "")}</p>
    <p class="research-desk-doc">${filingDocLink(row.sec_url)}</p>
    ${row.excerpt ? `<details class="filing-intel-evidence"><summary>Excerpt</summary><p class="muted">${htmlText(row.excerpt)}</p></details>` : ""}`;
}


export function companyHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const symbol = tickerSymbol(payload.ticker);
  if (!symbol) {
    return `<div class="research-desk-empty"><p class="research-desk-kicker">Company</p>
      <h2 class="research-desk-headline"></h2></div>`;
  }
  const scan = payload.scan || {};
  const filing = payload.filing || {};
  const identity = payload.identity || {};
  const events = listRows(filing.events);
  const datedEvents = [...events].sort((a,b) => {
    const ad = compactSourceDate(a.event_date), bd = compactSourceDate(b.event_date);
    return bd.localeCompare(ad);
  });
  const lead = datedEvents[0];
  const related = tickerList(payload.related);
  const title = identity.name || symbol;
  const scanBits = [];
  if (scan.present === true) scanBits.push("on last scan");
  else if (scan.present === false) scanBits.push("not on last scan");
  if (scan.stage2 === true) scanBits.push("Stage 2");
  else if (scan.stage2 === false) scanBits.push("not Stage 2");
  if (scan.entry_family) scanBits.push(scan.entry_family);
  return `
    <header class="research-desk-editorial research-desk-filehead">
      <div class="research-desk-lead-meta"><span class="research-desk-flag">${htmlText(symbol)}</span>
        ${tickerHubAnchor(symbol, "Open ticker hub")}</div>
      <div class="research-desk-fileidentity">
        <div><h2 class="research-desk-headline">${htmlText(title)}</h2>
        <p class="muted">${htmlText([identity.sector, identity.industry, identity.exchange].filter(Boolean).join(" / "))}</p></div>
        <div class="research-desk-pricehead"><strong class="mono-nums">${escapeHtml(fmtMaybeUsd(payload.last_close))}</strong></div>
      </div>
    </header>
    ${payload.found === true ? "" : emptyStateHtml("")}
    ${kpiStripHtml([
      { label: "1 session", value: payload.returns?.ret_1s, unit: "pct" },
      { label: "5 sessions", value: payload.returns?.ret_5s, unit: "pct" },
      { label: "20 sessions", value: payload.returns?.ret_20s, unit: "pct" },
      { label: "P/E", value: payload.valuation?.pe, unit: "multiple" },
    ])}
    <div class="research-desk-lanes">
      <section class="research-desk-lane research-desk-panel research-desk-finding">
        <h3>Filing finding</h3>
        ${lead ? filingEventHtml(lead) : emptyStateHtml("")}
      </section>
      <section class="research-desk-lane research-desk-panel">
        <h3>Earnings and scan</h3>
        ${filing.next_earnings_date ? `<p>Next earnings: <strong>${htmlText(filing.next_earnings_date)}</strong>${filing.next_earnings_estimated === true ? " (estimated)" : ""}</p>` : ""}
        ${scanBits.length ? `<p class="research-desk-filemeta">${htmlText(scanBits.join(". "))}.</p>` : ""}
        <h3>Same-sector peers</h3>
        ${related.length ? `<div class="research-desk-pills research-desk-peers">${related.map(tickerLink).join(" ")}</div>` : emptyStateHtml("")}
        <p><a class="btn small secondary" href="#researchEarningsSection" data-research-tab-link="earnings">Earnings</a></p>
      </section>
    </div>
    <section class="research-desk-panel"><h3>Daily price history</h3>
      <div id="researchCompanyChart" class="research-desk-chart" role="group" aria-label="Daily price chart"></div>
    </section>
    <div class="research-desk-lanes">
      <section class="research-desk-lane research-desk-panel"><h3>Valuation and quality</h3>${valuationHtml(payload)}</section>
      <section class="research-desk-lane research-desk-panel"><h3>Filing timeline</h3>
        ${datedEvents.length > 1 ? `<ul class="research-desk-list">${datedEvents.slice(1).map((row) =>
          `<li class="research-desk-list-card">${filingEventHtml(row)}</li>`).join("")}</ul>`
          : emptyStateHtml("")}
      </section>
    </div>
    <section class="research-desk-panel"><h3>Financials</h3>${financialsTableHtml(payload.financials)}</section>
    <p class="research-desk-fileactions">
      <a class="btn small secondary" href="#quickCheckSection" data-research-tab-link="check">Quick check</a>
      <a class="btn small secondary" href="#sharadarBundleSection" data-research-tab-link="check" data-research-check-mode="deep">Sharadar</a>
      <a class="btn small secondary" href="#pricingModelSection" data-research-tab-link="check" data-research-check-mode="deep">Pricing</a>
      <a class="btn small secondary" href="#researchNotesSection" data-research-tab-link="notes">Notes</a>
    </p>
    ${evidenceFooter()}
  `;
}


export function earningsHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const rows = listRows(payload.rows);
  const upcoming = listRows(payload.upcoming);
  return `${editorialHeader("Earnings evidence", payload.headline || "Earnings")}
    <p class="muted">Estimates are not a verified pre-release vintage.</p>
    ${kpiStripHtml(payload.kpis)}
    <section class="research-desk-panel"><h3>Report and price response</h3>
      ${rows.length ? filterBar("earnings", "Show", [["all","All"],["reported","Reported"],["measured","Measured"],["unconfirmed","Unconfirmed"]], rows.length) : ""}
      ${rows.length ? deskTable("Stored earnings observations", ["Ticker", "Date / status", "Reported?", "1-session return", "Estimate / actual (EPS)"],
        rows.map((row) => {
          const report = row.reported === true ? "reported" : row.reported === false ? "unconfirmed" : "unknown";
          const reaction = measuredNumber(row.reaction_1s) == null || row.reported !== true ? "unknown" : "measured";
          const paired = measuredNumber(row.estimate) != null && measuredNumber(row.actual) != null;
          return `<tr data-desk-row="earnings" data-report="${report}" data-reaction="${reaction}"><td>${tickerLink(row.ticker)}</td>
            <td>${htmlText(row.earnings_date || "")}${row.estimated === true ? ` <span class="muted">estimated</span>` : ""}</td>
            <td>${reportedLabel(row.reported)}</td><td>${metricHtml(reaction === "measured" ? row.reaction_1s : null)}</td>
            <td class="mono-nums">${paired ? `${escapeHtml(String(measuredNumber(row.estimate)))} / ${escapeHtml(String(measuredNumber(row.actual)))}` : ""}</td></tr>`;
        }).join("") + `<tr data-desk-filter-empty="earnings" hidden><td colspan="5"></td></tr>`, [3, 4])
        : emptyStateHtml("")}
    </section>
    <section class="research-desk-panel"><h3>Upcoming dates</h3>
      ${upcoming.length ? `<ul class="research-desk-list">${upcoming.map((row) => `<li class="research-desk-list-card">${tickerLink(row.ticker)} ${htmlText(row.earnings_date || "")}
        ${row.estimated === true ? `<span class="research-desk-source-note muted">estimated</span>` : ""}</li>`).join("")}</ul>`
        : emptyStateHtml("")}
    </section>
    ${sourceGapHtml()}
  `;
}


export function financingHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const rows = listRows(payload.rows);
  return `${editorialHeader("Financing evidence", payload.headline || "Financing")}
    <p class="muted">A disclosed amount is not cash proceeds. A proposal is not a completed sale.</p>
    <section class="research-desk-panel"><h3>Instrument and pricing</h3>
      ${rows.length ? deskTable("Stored financing events", ["Ticker / date", "Event and evidence", "Disclosed amount", "5-session return", "Offer / discount", "Cash received"],
        rows.map((row) => {
          const offer = measuredNumber(row.offer_price);
          const discount = measuredNumber(row.discount);
          const date = compactSourceDate(row.event_date);
          return `<tr><td>${tickerLink(row.ticker)}${date ? `<p class="research-desk-chips">${chipHtml("date", date)}</p>` : ""}</td>
            <td>${htmlText(row.summary || row.change_type || "")}
              <p class="research-desk-chips">${row.accession ? chipHtml("accession", `Accession ${row.accession}`) : ""}${filingDocLink(row.sec_url)}</p>
              ${row.excerpt ? `<details class="filing-intel-evidence"><summary>Excerpt</summary><p class="muted">${htmlText(row.excerpt)}</p></details>` : ""}</td>
            <td class="mono-nums">${escapeHtml(fmtMaybeUsd(row.amount_usd))}</td><td>${metricHtml(row.reaction_5s)}</td>
            <td class="num">${offer == null && discount == null ? "" : `${escapeHtml(fmtMaybeUsd(offer))} / ${escapeHtml(fmtMaybePct(discount))}`}</td><td class="num muted"></td></tr>`;
        }).join(""), [2, 3, 4, 5])
       : emptyStateHtml("")}
    </section>${sourceGapHtml()}`;
}


export function notesHtml(data) {
  const columns = data?.columns && typeof data.columns === "object" ? data.columns : {};
  const labels = {
    published: "Published view",
    observation: "Filing or expert observation",
    inside: "Inside view",
  };
  return `${editorialHeader("Research journal", "Notes")}
    <div class="research-desk-notes">${Object.keys(labels).map((key) => {
      const rows = listRows(columns[key]);
      return `<section class="research-desk-panel"><h3>${labels[key]}</h3>
        ${rows.length ? `<ul class="research-desk-list">${rows.map((row) => {
          const date = compactSourceDate(row.created_at);
          return `<li class="research-desk-list-card">
          ${row.ticker ? tickerLink(row.ticker) : ""} ${date ? chipHtml("date", date) : ""}
          <p>${htmlText(row.body)}</p></li>`;
        }).join("")}</ul>`
          : emptyStateHtml("")}</section>`;
    }).join("")}</div>${sourceGapHtml()}`;
}


export function libraryHtml(data) {
  const rows = listRows(data?.rows);
  return `${editorialHeader("Local library", "Research files")}
    <section class="research-desk-panel"><h3>${rows.length} file${rows.length === 1 ? "" : "s"}</h3>
      ${rows.length ? `<ul class="research-desk-list">${rows.map((row) =>
        `<li class="research-desk-list-card"><strong>${htmlText(row.name)}</strong>
          <span class="research-desk-source-note muted">${htmlText(row.suffix || "")}${fmtMaybeCount(row.bytes) ? ` ${escapeHtml(fmtMaybeCount(row.bytes))} bytes` : ""}</span>
          <p>${row.preview ? htmlText(row.preview) : ""}</p></li>`).join("")}</ul>`
        : emptyStateHtml("")}
    </section>${sourceGapHtml()}`;
}


export function followingHtml(data) {
  const rows = listRows(data?.rows);
  return `${editorialHeader("Following", "Following")}
    <section class="research-desk-panel"><h3>${rows.length} names</h3>
      ${rows.length ? deskTable("Following and holding tags", ["Ticker", "Last close", "1 session", "Roles", "Watchlist note"],
        rows.map((row) => `<tr><td>${tickerLink(row.ticker)}</td><td class="mono-nums">${escapeHtml(fmtMaybeUsd(row.last_close))}</td>
          <td>${metricHtml(row.ret_1s)}</td><td><div class="research-desk-pills">${(Array.isArray(row.roles) ? row.roles : []).map((role) => `<span class="research-desk-flag">${htmlText(role)}</span>`).join("")}</div></td>
          <td>${htmlText(row.note || "")}</td></tr>`).join(""), [1, 2])
        : emptyStateHtml("")}
    </section>${sourceGapHtml()}`;
}

export function mapHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const rows = listRows(payload.rows);
  const themes = listRows(payload.themes);
  const values = rows.map((row) => measuredNumber(row.vs_spy)).filter((n) => n != null);
  const scale = values.length ? Math.max(1, ...values.map(Math.abs)) : null;
  const ranked = [...rows].sort((a,b) => (measuredNumber(b.vs_spy) ?? -Infinity) - (measuredNumber(a.vs_spy) ?? -Infinity));
  return `
    ${editorialHeader("Relative market terrain", values.length ? `${ranked[0].name || ranked[0].etf || "A sector"} ${fmtMaybePp(ranked[0].vs_spy)} vs SPY.` : payload.headline || "Sectors vs SPY")}
    <section class="research-desk-panel"><h3>Sector move against SPY</h3>
      ${rows.length ? `<div class="research-desk-map">${ranked.map((row) => {
        const geom = mapBarGeometry(row.vs_spy, scale);
        const bar = geom == null ? `<span class="research-desk-map-bar" data-map-bar="unknown"></span>`
          : `<span class="research-desk-map-bar" data-map-bar="measured" data-sign="${geom.sign}" style="left:${geom.left.toFixed(4)}%;width:${geom.width.toFixed(4)}%"></span>`;
        const etf = tickerSymbol(row.etf);
        const stageNames = tickerList(row.stage2_names);
        const stageCopy = stageNames.length ? stageNames.slice(0,4).join(" ") : "";
        const content = `<span>${htmlText(row.name || etf || "")} <span class="muted">${htmlText(etf)}</span></span>
          <span class="research-desk-map-track" aria-hidden="true">${bar}</span>
          ${metricHtml(row.vs_spy, "pp")}${stageCopy ? `<span class="muted">${htmlText(stageCopy)}</span>` : ""}`;
        return etf ? `<button type="button" class="research-desk-map-row" data-research-sector="${escapeHtml(etf)}">${content}</button>`
          : `<div class="research-desk-map-row">${content}</div>`;
      }).join("")}</div>` : emptyStateHtml("")}
    </section>
    <section class="research-desk-panel"><h3>Theme Stage 2</h3>
      ${themes.length ? `<ul class="research-desk-list">${themes.map((row) =>
        `<li class="research-desk-list-card"><strong>${htmlText(row.name || row.id)}</strong> ${row.stage2 === true ? "Stage 2" : row.stage2 === false ? "not Stage 2" : ""}
        ${fmtMaybeCount(row.stage2_count) ? `<span class="research-desk-source-note muted">${escapeHtml(fmtMaybeCount(row.stage2_count))}</span>` : ""}
        <div class="research-desk-pills">${tickerList(row.leaders).map(tickerLink).join(" ")}</div></li>`).join("")}</ul>`
        : emptyStateHtml("")}
      ${payload.theme_cache ? cacheStatusHtml({ cache: payload.theme_cache, stale: payload.theme_cache.stale }) : ""}
    </section>
    ${evidenceFooter()}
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
    <h2 class="research-desk-headline">${htmlText(payload.headline || "")}</h2>
    ${payload.holdout_note ? `<p class="muted">${htmlText(payload.holdout_note)}</p>` : ""}
    <div class="research-desk-kpis">
      <div class="research-desk-kpi"><span>Status</span><strong></strong></div>
      ${payload.promotion === false ? `<div class="research-desk-kpi"><span>Promotion</span><strong>false</strong></div>` : ""}
    </div>
    ${sourceGapHtml(payload.source_gaps)}
  `;
  }
  const status = String(payload.status || "").trim();
  const verdict = payload.verdict == null || payload.verdict === "" ? "" : String(payload.verdict);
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
  const loaded = measuredInteger(coverage.tickers_loaded);
  const panelRows = measuredInteger(coverage.panel_rows);
  const weeks = measuredInteger(coverage.weeks);
  const coverageBits = [
    requested != null ? `requested ${requested}` : "",
    loaded != null ? `loaded ${loaded}` : "",
    panelRows != null ? `panel rows ${panelRows}` : "",
    weeks != null ? `weeks ${weeks}` : "",
  ].filter(Boolean);
  const sampleScope =
    payload.sample_scope == null || payload.sample_scope === ""
      ? requested == null
        ? ""
        : requested < 2000
          ? "smoke"
          : "full_universe"
      : String(payload.sample_scope);
  const missingHeadline =
    status === "missing"
      ? ""
      : status === "unreadable"
        ? ""
        : payload.headline || "Edge";
  return `
    <p class="research-desk-kicker">Edge</p>
    <h2 class="research-desk-headline">${htmlText(missingHeadline)}</h2>
    <p class="muted">${htmlText(payload.holdout_note || "2020-2026 is examined evidence. It is not a holdout.")}</p>
    <div class="research-desk-kpis">
      ${status && status !== "missing" && status !== "unreadable" ? `<div class="research-desk-kpi"><span>Status</span><strong>${htmlText(humanizeKey(status))}</strong></div>` : ""}
      ${verdict ? `<div class="research-desk-kpi"><span>Verdict</span><strong>${htmlText(humanizeKey(verdict))}</strong></div>` : ""}
      <div class="research-desk-kpi"><span>Strongest candidate</span><strong>${htmlText(candidate)}</strong></div>
      ${payload.promotion === true || payload.promotion === false ? `<div class="research-desk-kpi"><span>Promotion</span><strong>${htmlText(payload.promotion === true ? "true" : "false")}</strong></div>` : ""}
    </div>
    ${payload.universe_classification ? `<p class="muted">Universe: ${htmlText(payload.universe_classification)}.</p>` : ""}
    ${payload.study_id || fmtMaybeCount(payload.cycle) || sampleScope ? `<p class="muted">${payload.study_id ? `Study ${htmlText(payload.study_id)}` : ""}${fmtMaybeCount(payload.cycle) ? ` cycle ${escapeHtml(fmtMaybeCount(payload.cycle))}` : ""}${sampleScope ? ` ${htmlText(humanizeKey(sampleScope))}` : ""}.</p>` : ""}
    ${coverageBits.length ? `<p class="muted">${htmlText(coverageBits.join(" | "))}</p>` : ""}
    <p class="muted" hidden></p>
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
        <td>${htmlText(evidence.window || "")}</td>
        <td class="mono-nums">${escapeHtml(fmtMaybeCount(evidence.n))}</td>
        <td class="mono-nums">${escapeHtml(fmtMaybeNumber(evidence.mean_excess_spy, 4))}</td>
        <td class="mono-nums">${escapeHtml(fmtMaybeNumber(evidence.week_block_ci95_lo, 4))}</td>
      </tr>`, [1, 2, 3])}`
        : `<p class="muted"></p>`
    }
    <h3>Stored hypotheses</h3>
    ${
      hypothesisRows.length
        ? `${deskTable("Stored hypothesis scores", ["Hypothesis", "Family", "Dev n", "Dev excess vs SPY", "Dev CI low", "Examined n", "Examined excess vs SPY"], hypothesisRows
          .map(
            (row) => `<tr>
          <td>${htmlText(humanizeKey(row.id) || row.id || "")}</td>
          <td>${htmlText(row.family || "")}</td>
          <td class="mono-nums">${escapeHtml(fmtMaybeCount(row.development_n))}</td>
          <td class="mono-nums">${escapeHtml(fmtMaybeNumber(row.development_mean_excess_spy, 4))}</td>
          <td class="mono-nums">${escapeHtml(fmtMaybeNumber(row.development_ci95_lo, 4))}</td>
          <td class="mono-nums">${escapeHtml(fmtMaybeCount(row.examined_n))}</td>
          <td class="mono-nums">${escapeHtml(fmtMaybeNumber(row.examined_mean_excess_spy, 4))}</td>
        </tr>`
          )
          .join(""), [2, 3, 4, 5, 6])}`
        : `<p class="muted"></p>`
    }
    <h3>Blockers</h3>
    ${
      blockers.length
        ? `<ul class="research-desk-list">${blockers
            .map((row) => `<li><strong>${htmlText(humanizeKey(row.id))}</strong>${row.reason ? ` <span class="muted">${htmlText(row.reason)}</span>` : ""}</li>`)
            .join("")}</ul>`
        : `<p class="muted"></p>`
    }
    <h3>Invalidation</h3>
    ${
      invalidation.length
        ? `<ul class="research-desk-list">${invalidation.map((item) => `<li>${htmlText(item)}</li>`).join("")}</ul>`
        : `<p class="muted"></p>`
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
        : `<p class="muted"></p>`
    }
    ${fmtMaybeNumber(floors.pf_mean, 2) || fmtMaybeNumber(floors.worst_era_pf, 2) ? `<p class="muted">Floors: PF mean ${escapeHtml(fmtMaybeNumber(floors.pf_mean, 2))}, worst-era PF ${escapeHtml(fmtMaybeNumber(floors.worst_era_pf, 2))}.</p>` : ""}
    ${sourceGapHtml()}
  `;
}

// Evidence counters require observed nonnegative integer counts; unknown is not zero.
function evidenceCount(value) {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0 ? String(value) : "";
}

function evidenceKpi(label, value) {
  if (!value) return "";
  return '<div class="research-desk-kpi"><span>' + htmlText(label) + '</span><strong>' +
    htmlText(value) + '</strong></div>';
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
  if (contaminated) return "";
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
  if (hasOwnCount(counts, "real_peer_assessed_events") || hasOwnCount(counts, "real_peer_feasible_events")) return "";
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
  if (!assessed) return "";
  return `${feasible} feasible / ${assessed} assessed`;
}

function readinessHtml(payload, enrollment, ledgerAvailable) {
  const tenantGap = tenantScopeGap(payload, ["prospective_scope"]);
  const readiness = tenantGap ? null : readinessObject(payload);
  const counts = readiness?.counts && typeof readiness.counts === "object" ? readiness.counts : {};
  const status = tenantGap ? "" : readiness ? readiness.status || "" : "";
  const ledgerState = tenantGap ? "" : readiness?.ledger_state || "";
  const eligibility = ledgerAvailable ? evidenceCount(enrollment.eligible_events) : "";
  const genuineReceipts = readiness ? evidenceCount(counts.issuer_receipts_genuine_verified) : "";
  const fixtureReceipts = readiness ? evidenceCount(counts.issuer_receipts_fixture_verified) : "";
  const contaminated = readiness ? fixtureContamination(counts, readiness.events) : false;
  const matured = readiness ? realOnlyReadinessCount(counts, readiness, "real_matured_events", "matured_events", contaminated) : "";
  const measurable = readiness
    ? realOnlyReadinessCount(counts, readiness, "real_measurable_events", "measurable_events", contaminated)
    : "";
  const fixtureMatured = readiness ? evidenceCount(counts.fixture_matured_events) : "";
  const fixtureMeasurable = readiness ? evidenceCount(counts.fixture_measurable_events) : "";
  const realEvents = readiness ? evidenceCount(counts.real_events) : "";
  const fixtureEvents = readiness ? evidenceCount(counts.fixture_events) : "";
  const peerValue = readiness ? peerReadinessValue(readiness) : "";
  const deferred =
    readiness?.maturity_deferred === true ? "deferred" : readiness?.maturity_deferred === false ? "not deferred" : "";
  const missing = boundedTextList(readiness?.missing);
  const deferredReasons = boundedTextList(readiness?.maturity_deferred_reasons);
  const lockOk = readiness?.locks && typeof readiness.locks === "object" ? readiness.locks.ok : null;
  const lockLabel = lockOk === true ? "verified" : lockOk === false ? "failed" : "";
  const fixtureEventRows = Array.isArray(readiness?.events) ? readiness.events.some((row) => fixtureRow(row)) : false;
  const fixtureNote =
    (fixtureEvents && fixtureEvents !== "0") || fixtureEventRows
      ? `Fixture events ${htmlText(fixtureEvents)} are synthetic and are not live evidence.`
      : "";
  const fixtureMaturityNote =
    fixtureMeasurable || fixtureMatured
      ? ` Fixture measurable ${htmlText(fixtureMeasurable)}. Fixture matured ${htmlText(fixtureMatured)}. Fixture maturity is synthetic and is not live evidence.`
      : "";
  const maturityBits = matured || measurable
    ? [matured, measurable ? `measurable ${measurable}` : "", deferred].filter(Boolean).join("; ")
    : "";
  return `
    <h3>Readiness indicators</h3>
    ${status || ledgerState ? `<p class="muted">${status ? `Readiness ${htmlText(status)}.` : ""}${ledgerState ? ` Ledger ${htmlText(ledgerState)}.` : ""}</p>` : ""}
    <div class="research-desk-kpis">
      ${evidenceKpi("Eligibility readiness", eligibility)}
      ${evidenceKpi("Issuer receipt readiness", genuineReceipts)}
      ${evidenceKpi("Maturity readiness", maturityBits)}
      ${evidenceKpi("Peer readiness", peerValue)}
    </div>
    ${realEvents || fixtureReceipts || fixtureNote || fixtureMaturityNote ? `<p class="muted">${realEvents ? `Real events ${htmlText(realEvents)}. ` : ""}${fixtureReceipts ? `Fixture issuer receipts ${htmlText(fixtureReceipts)}. ` : ""}${fixtureNote}${fixtureMaturityNote}</p>` : ""}
    ${lockLabel ? `<p class="muted">Locked digests ${htmlText(lockLabel)}.</p>` : ""}
    ${
      missing.length
        ? `<h3 hidden>Readiness blockers</h3><ul class="research-desk-list" hidden></ul>`
        : ""
    }
    ${
      deferredReasons.length
        ? `<ul class="research-desk-list">${deferredReasons
            .map((item) => `<li class="muted">${htmlText(humanizeKey(item))}</li>`)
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
  const fixture = payload.fixture_protocol && typeof payload.fixture_protocol === "object" ? payload.fixture_protocol : null;
  const ledgerAvailable = !tenantGap && payload.ledger_available !== false && payload.status !== "missing" &&
    payload.status !== "unavailable" && payload.enrollment && typeof payload.enrollment === "object";
  const candidateCount = evidenceCount(enrollment.candidate_events);
  return `
    <h3>Prospective E1 / M1 evidence</h3>
    <p><strong>Research only. Promotion blocked.</strong></p>
    <p>${htmlText(payload.headline || "")}</p>
    ${payload.holdout_note ? `<p class="muted">${htmlText(payload.holdout_note)}</p>` : ""}
    <div class="research-desk-kpis">
      ${evidenceKpi("Stored capture status", payload.capture_status ? humanizeKey(payload.capture_status) : "")}
      ${evidenceKpi("Genuine surprise", payload.genuine_surprise_status && payload.genuine_surprise_status !== "UNMEASURED" ? payload.genuine_surprise_status : "")}
      ${evidenceKpi("Verified eligible events", evidenceCount(enrollment.eligible_events))}
      ${evidenceKpi("Plugin LIVE", payload.plugin_live || "")}
    </div>
    <h3>Evidence pipeline</h3>
    <div class="research-desk-kpis">
      ${evidenceKpi("Consensus snapshots", evidenceCount(enrollment.consensus_snapshots))}
      ${evidenceKpi("Verified receipts", evidenceCount(enrollment.receipt_verified_snapshots))}
      ${evidenceKpi("Provisional snapshots", evidenceCount(enrollment.provisional_snapshots))}
      ${evidenceKpi("Event observations", evidenceCount(enrollment.event_observations))}
      ${evidenceKpi("Unique event candidates", candidateCount)}
      ${evidenceKpi("Eligibility unverified", evidenceCount(enrollment.eligibility_unverified_events))}
      ${evidenceKpi("Pending outcomes", evidenceCount(enrollment.pending_outcomes))}
      ${evidenceKpi("Outcome records", evidenceCount(enrollment.completed_evidence))}
    </div>
    ${cycle4.verdict ? `<p class="muted">Cycle 4 diagnostic verdict: ${htmlText(humanizeKey(cycle4.verdict))}.</p>` : ""}
    ${readinessHtml(payload, enrollment, ledgerAvailable)}
    ${sourceGapHtml()}
    ${
      fixture && evidenceCount(fixture.n_measured)
        ? `<p class="muted">Fixture protocol: ${htmlText(evidenceCount(fixture.n_measured))} synthetic events.</p>`
        : ""
    }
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
    html: (prospectiveOk ? prospectiveHtml(prospectiveOut.data) : failure("Prospective evidence", prospectiveOut)) +
      (edgeOk ? edgeHtml(edgeOut.data) : failure("Historical edge dossier", edgeOut)) + retry,
  };
}
