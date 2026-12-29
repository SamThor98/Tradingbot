/**
 * Pure Research desk view helpers. No fetch, no DOM writes.
 */

import { escapeHtml, htmlText, safeText } from "./format.js";

export function shouldMountCompanyChart(renderGen, currentGen) {
  return renderGen === currentGen;
}

/** Prefer an explicit sectors ETF, else a pending Map/Sectors drill selection. */
export function sectorsDeskEtf(etf, pending) {
  return String(etf || pending || "").trim();
}

export function fmtMaybePct(value) {
  if (value === null || value === undefined || value === "") return "—";
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}%`;
}

export function fmtMaybeUsd(value) {
  if (value === null || value === undefined || value === "") return "—";
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  const sign = number < 0 ? "-" : "";
  const abs = Math.abs(number);
  if (abs >= 1e12) return `${sign}$${(abs / 1e12).toFixed(2)}T`;
  if (abs >= 1e9) return `${sign}$${(abs / 1e9).toFixed(2)}B`;
  if (abs >= 1e6) return `${sign}$${(abs / 1e6).toFixed(2)}M`;
  if (abs >= 1e3) return `${sign}$${(abs / 1e3).toFixed(1)}K`;
  return `${sign}$${abs.toFixed(2)}`;
}

export function fmtMaybeMultiple(value) {
  if (value === null || value === undefined || value === "") return "—";
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return `${number.toFixed(1)}x`;
}

export function fmtMaybeRatio(value) {
  if (value === null || value === undefined || value === "") return "—";
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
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
    <p class="muted" data-research-desk-loading>${htmlText(label)}</p>
  </div>`;
}

export function fmtMaybeCount(value) {
  if (value === null || value === undefined || value === "") return "—";
  const number = Number(value);
  return Number.isFinite(number) ? String(number) : "—";
}

export function cacheStatusHtml(payload) {
  const cache = payload?.cache && typeof payload.cache === "object" ? payload.cache : {};
  const stale = payload?.stale === true || cache.stale === true;
  const age = cache.age_sec;
  const stored = cache.last_success_at || cache.stored_at || payload?.as_of;
  const bits = [];
  if (stored) bits.push(`Last successful data ${stored}`);
  else bits.push("Last successful data Unknown");
  if (age == null || age === "") bits.push("cache age Unknown");
  else bits.push(`cache age ${age}s`);
  if (stale) bits.push("stale cache");
  if (cache.refresh_in_progress) bits.push("refresh in progress");
  if (cache.last_error) bits.push(`refresh failed: ${cache.last_error}`);
  return `<p class="muted research-desk-cache" data-cache-stale="${stale ? "true" : "false"}">${htmlText(bits.join(" · "))}</p>`;
}

export function sourceGapHtml(gaps) {
  const rows = Array.isArray(gaps) ? gaps : [];
  if (!rows.length) return "";
  return `<details class="research-desk-gaps-fold"><summary>Source gaps (${rows.length})</summary><ul class="research-desk-gaps">${rows
    .map(
      (gap) =>
        `<li><strong>${htmlText(gap.label || gap.id)}</strong> <span class="muted">${htmlText(gap.reason || "")}</span></li>`,
    )
    .join("")}</ul></details>`;
}

export function kpiStripHtml(kpis) {
  const rows = Array.isArray(kpis) ? kpis : [];
  return `<div class="research-desk-kpis">${rows
    .map((kpi) => {
      const unit =
        kpi.unit === "pct"
          ? fmtMaybePct(kpi.value)
          : kpi.unit === "price"
            ? kpi.value == null || kpi.value === ""
              ? "—"
              : `$${Number(kpi.value).toFixed(2)}`
            : fmtMaybeCount(kpi.value);
      return `<div class="research-desk-kpi"><span>${htmlText(kpi.label)}</span><strong class="mono-nums">${escapeHtml(unit)}</strong><small class="muted">${htmlText(kpi.hint || "")}</small></div>`;
    })
    .join("")}</div>`;
}

export function tickerLink(ticker) {
  const symbol = safeText(ticker);
  if (!symbol || symbol === "—") return "—";
  return `<button type="button" class="research-desk-ticker" data-research-ticker="${escapeHtml(symbol)}">${escapeHtml(symbol)}</button>`;
}

export function briefHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const standouts = Array.isArray(payload.standouts) ? payload.standouts : [];
  const forYou = Array.isArray(payload.for_you) ? payload.for_you : [];
  return `
    <p class="research-desk-kicker">Daily brief</p>
    <h2 class="research-desk-headline">${htmlText(payload.headline || "No measured brief yet.")}</h2>
    ${kpiStripHtml(payload.kpis)}
    <h3>Sectors standing out</h3>
    ${
      standouts.length
        ? `<table class="research-desk-table"><thead><tr><th>Sector</th><th>Return</th><th>Vs SPY</th></tr></thead><tbody>${standouts
            .map(
              (row) =>
                `<tr><td><button type="button" class="research-desk-sector" data-research-sector="${escapeHtml(row.etf || "")}">${htmlText(row.name)}</button> <span class="muted">${htmlText(row.etf)}</span></td><td class="mono-nums">${escapeHtml(fmtMaybePct(row.return_pct))}</td><td class="mono-nums">${escapeHtml(fmtMaybePct(row.vs_spy))}</td></tr>`,
            )
            .join("")}</tbody></table>`
        : `<p class="muted">Sector heatmap rows are not loaded.</p>`
    }
    <h3>For you</h3>
    ${
      forYou.length
        ? `<ul class="research-desk-list">${forYou
            .map((row) => {
              const flags = Array.isArray(row.flags) && row.flags.length ? ` <span class="research-desk-flag">${htmlText(row.flags.join(" · "))}</span>` : "";
              const ret = row.ret_1s == null ? "" : ` <span class="mono-nums">${escapeHtml(fmtMaybePct(row.ret_1s))}</span>`;
              return `<li class="research-desk-for-you">${tickerLink(row.ticker)} <span>${htmlText(row.headline)}</span>${flags}${ret}</li>`;
            })
            .join("")}</ul>`
        : `<p class="muted">No holdings, scan names, or filing events are on the desk yet.</p>`
    }
    ${cacheStatusHtml(payload)}
    ${sourceGapHtml(payload.source_gaps)}
  `;
}

export function sectorsHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const rows = Array.isArray(payload.rows) ? payload.rows : [];
  const selected = payload.selected;
  const heading = `<p class="research-desk-kicker">Sectors</p><h2 class="research-desk-headline">${htmlText(payload.headline || "Which sectors are leading, and why.")}</h2>`;
  const table = rows.length
    ? `<table class="research-desk-table"><thead><tr><th>Sector</th><th>Why it stands out</th><th>Vs SPY</th><th>Lagging / leading</th></tr></thead><tbody>${rows
        .map((row) => {
          const leaders = (row.leaders || []).map(tickerLink).join(" ");
          const laggards = (row.laggards || []).map(tickerLink).join(" ");
          return `<tr>
            <td><button type="button" class="research-desk-sector" data-research-sector="${escapeHtml(row.etf || "")}">${htmlText(row.name)}</button></td>
            <td>${htmlText(row.why)}</td>
            <td class="mono-nums">${escapeHtml(fmtMaybePct(row.vs_spy))}</td>
            <td>${laggards || "—"} / ${leaders || "—"}</td>
          </tr>`;
        })
        .join("")}</tbody></table>`
    : `<p class="muted">Sector heatmap rows are not loaded.</p>`;
  let drill = "";
  if (selected && typeof selected === "object") {
    const names = Array.isArray(selected.names) ? selected.names : [];
    drill = `<h3>${htmlText(selected.etf)} names from the last scan</h3>${
      names.length
        ? `<table class="research-desk-table"><thead><tr><th>Ticker</th><th>1 session</th><th>5 sessions</th><th>20 sessions</th><th>Above 50-day</th></tr></thead><tbody>${names
            .map(
              (row) =>
                `<tr><td>${tickerLink(row.ticker)}</td><td class="mono-nums">${escapeHtml(fmtMaybePct(row.ret_1s))}</td><td class="mono-nums">${escapeHtml(fmtMaybePct(row.ret_5s))}</td><td class="mono-nums">${escapeHtml(fmtMaybePct(row.ret_20s))}</td><td>${row.above_50d === true ? "Yes" : row.above_50d === false ? "No" : "—"}</td></tr>`,
            )
            .join("")}</tbody></table>`
        : `<p class="muted">${htmlText(selected.empty_reason || "No last-scan names for this sector.")}</p>`
    }`;
  }
  return `${heading}${table}${drill}${cacheStatusHtml(payload)}${sourceGapHtml(payload.source_gaps)}`;
}

export function screenerHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const screens = Array.isArray(payload.screens) ? payload.screens : [];
  return `<p class="research-desk-kicker">Screener</p><h2 class="research-desk-headline">${htmlText(payload.headline || "Ready screens, counted only from fields this desk can measure.")}</h2><div class="research-desk-screens">${screens
    .map((screen) => {
      const count = screen.available ? fmtMaybeCount(screen.count) : "—";
      const names = (screen.tickers || []).slice(0, 8).map(tickerLink).join(" ");
      return `<article class="research-desk-screen" data-available="${screen.available ? "true" : "false"}">
        <h3>${htmlText(screen.title)}</h3>
        <p>${htmlText(screen.sentence)}</p>
        <strong class="mono-nums">${escapeHtml(count)}</strong>
        <p class="muted">${htmlText(screen.available ? screen.source : screen.reason || "Unavailable")}</p>
        <div>${names}</div>
      </article>`;
    })
    .join("")}</div>${sourceGapHtml(payload.source_gaps)}`;
}

function fmtMaybeNumber(value, digits = 2) {
  if (value === null || value === undefined || value === "") return "—";
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return number.toFixed(digits);
}

function financialsTableHtml(financials) {
  const fields = Array.isArray(financials?.fields) ? financials.fields : [];
  const rows = Array.isArray(financials?.rows) ? financials.rows : [];
  if (!fields.length || !rows.length) {
    return `<p class="muted">Sharadar ART history is not loaded for this ticker.</p>`;
  }
  return `<div class="research-desk-table-wrap"><table class="research-desk-table"><thead><tr><th>Period</th>${fields
    .map((field) => `<th>${htmlText(field.label)}</th>`)
    .join("")}</tr></thead><tbody>${rows
    .map(
      (row) =>
        `<tr><td>${htmlText(row.period || "—")}</td>${fields
          .map((field) => `<td class="mono-nums">${escapeHtml(fmtDeskValue(field.id, row[field.id]))}</td>`)
          .join("")}</tr>`,
    )
    .join("")}</tbody></table></div>`;
}

function valuationHtml(payload) {
  const valuation = payload.valuation && typeof payload.valuation === "object" ? payload.valuation : {};
  const comparison = payload.sector_comparison && typeof payload.sector_comparison === "object" ? payload.sector_comparison : {};
  const pricing = payload.pricing && typeof payload.pricing === "object" ? payload.pricing : {};
  const fields = [
    ["pe", "P/E"],
    ["ps", "P/S"],
    ["evebitda", "EV/EBITDA"],
    ["pb", "P/B"],
    ["fcf_yield", "FCF yield"],
    ["grossmargin", "Gross margin"],
    ["netmargin", "Net margin"],
    ["roe", "ROE"],
  ];
  const median = comparison.available ? comparison.median || {} : null;
  return `
    <table class="research-desk-table"><thead><tr><th>Metric</th><th>Company</th><th>Sector median</th></tr></thead><tbody>
      ${fields
        .map(([key, label]) => {
          const company = valuation[key];
          const peer = median ? median[key] : null;
          return `<tr><td>${htmlText(label)}</td><td class="mono-nums">${escapeHtml(fmtDeskValue(key, company))}</td><td class="mono-nums">${median ? escapeHtml(fmtDeskValue(key, peer)) : "—"}</td></tr>`;
        })
        .join("")}
    </tbody></table>
    <p class="muted">${htmlText(comparison.available ? `Median across ${comparison.peer_count} cached peer snapshots.` : comparison.reason || "Sector median is unavailable.")}</p>
    <p>Companyfacts DCF: ${pricing.intrinsic_value == null ? "—" : escapeHtml(`$${fmtMaybeNumber(pricing.intrinsic_value, 2)}`)} <span class="muted">${htmlText(pricing.note || "Separate from Sharadar multiples.")}</span></p>
  `;
}

export function companyHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  if (!payload.ticker) {
    return `<div class="research-desk-empty">
      <p class="research-desk-kicker">Company</p>
      <h2 class="research-desk-headline">Open a company file.</h2>
      <p class="muted">Search a ticker above. The file uses Sharadar, daily bars, and stored filings. Missing fields stay blank.</p>
    </div>`;
  }
  const scan = payload.scan || {};
  const filing = payload.filing || {};
  const identity = payload.identity || {};
  const events = Array.isArray(filing.events) ? filing.events : [];
  const related = Array.isArray(payload.related) ? payload.related : [];
  const title = identity.name || payload.ticker;
  return `
    <header class="research-desk-filehead">
      <p class="research-desk-kicker">${htmlText(payload.ticker)}</p>
      <h2 class="research-desk-headline">${htmlText(title)}</h2>
      <p class="muted">${htmlText([identity.sector, identity.industry, identity.exchange].filter(Boolean).join(" · ") || "Identity is blank until Sharadar returns a profile.")}</p>
    </header>
    ${
      payload.found
        ? ""
        : `<p class="muted">No scan, filing, bars, Sharadar, or chart facts are loaded for this ticker yet.</p>`
    }
    ${kpiStripHtml([
      { label: "Last close", value: payload.last_close, unit: "price", hint: "Daily close" },
      { label: "1 session", value: payload.returns?.ret_1s, unit: "pct" },
      { label: "5 sessions", value: payload.returns?.ret_5s, unit: "pct" },
      { label: "20 sessions", value: payload.returns?.ret_20s, unit: "pct" },
    ])}
    <div id="researchCompanyChart" class="research-desk-chart" aria-label="Daily price chart"></div>
    <div class="research-desk-filegrid">
      <section>
        <h3>Valuation</h3>
        ${valuationHtml(payload)}
      </section>
      <section>
        <h3>Scan and filings</h3>
        <p class="research-desk-filemeta">Scan: ${scan.present ? "on last scan" : "not on last scan"}. Stage 2: ${scan.stage2 === true ? "yes" : scan.stage2 === false ? "no" : "—"}. Family: ${htmlText(scan.entry_family || "—")}. Data quality: ${htmlText(scan.data_quality || "—")}. Next earnings: ${htmlText(filing.next_earnings_date || "—")}${filing.next_earnings_estimated ? " (estimated)" : ""}.</p>
        <h3>Closest peers</h3>
        ${related.length ? `<p class="research-desk-peers">${related.map(tickerLink).join(" ")}</p>` : `<p class="muted">No same-sector scan or holding peers are tagged yet.</p>`}
      </section>
    </div>
    <h3>Financials</h3>
    ${financialsTableHtml(payload.financials)}
    <h3>Filing events</h3>
    ${
      events.length
        ? `<ul class="research-desk-list">${events
            .map((row) => {
              const link = row.sec_url ? ` <a href="${escapeHtml(row.sec_url)}" target="_blank" rel="noopener">Full document</a>` : "";
              const excerpt = row.excerpt
                ? `<details class="filing-intel-evidence"><summary>Stored excerpt</summary><p class="muted">${htmlText(row.excerpt)}</p></details>`
                : "";
              return `<li>${htmlText(row.event_date || "Unknown date")} · ${htmlText(row.source || "filing_intel")} · ${htmlText(row.summary || row.change_type)}${link}${excerpt}</li>`;
            })
            .join("")}</ul>`
        : `<p class="muted">No stored filing events for this ticker.</p>`
    }
    <p class="research-desk-fileactions">
      <a class="btn small secondary" href="#quickCheckSection" data-research-tab-link="check">Open Quick check</a>
      <a class="btn small secondary" href="#sharadarBundleSection" data-research-tab-link="check">Sharadar bundle</a>
      <a class="btn small secondary" href="#pricingModelSection" data-research-tab-link="check">Pricing model</a>
      <a class="btn small secondary" href="#researchNotesSection" data-research-tab-link="notes">Notes</a>
    </p>
    ${sourceGapHtml(payload.source_gaps)}
  `;
}

export function earningsHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const rows = Array.isArray(payload.rows) ? payload.rows : [];
  return `
    <h2 class="research-desk-headline">${htmlText(payload.headline || "Earnings")}</h2>
    ${kpiStripHtml(payload.kpis)}
    ${
      rows.length
        ? `<table class="research-desk-table"><thead><tr><th>Ticker</th><th>Date</th><th>Reported</th><th>1-session reaction</th><th>Estimate vs actual</th></tr></thead><tbody>${rows
            .map(
              (row) =>
                `<tr><td>${tickerLink(row.ticker)}</td><td>${htmlText(row.earnings_date || "—")}</td><td>${row.reported ? "yes" : "no"}</td><td class="mono-nums">${escapeHtml(fmtMaybePct(row.reaction_1s))}</td><td>${row.estimate != null && row.actual != null ? `${escapeHtml(String(row.estimate))} / ${escapeHtml(String(row.actual))}` : "Unavailable"}</td></tr>`,
            )
            .join("")}</tbody></table>`
        : `<p class="muted">No filing-intel earnings dates are stored.</p>`
    }
    ${
      Array.isArray(payload.upcoming) && payload.upcoming.length
        ? `<h3>Upcoming</h3><ul class="research-desk-list">${payload.upcoming
            .map((row) => `<li>${tickerLink(row.ticker)} ${htmlText(row.earnings_date)} <span class="muted">estimated</span></li>`)
            .join("")}</ul>`
        : ""
    }
    ${sourceGapHtml(payload.source_gaps)}
  `;
}

export function financingHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const rows = Array.isArray(payload.rows) ? payload.rows : [];
  return `
    <h2 class="research-desk-headline">${htmlText(payload.headline || "Financing")}</h2>
    ${
      rows.length
        ? `<table class="research-desk-table"><thead><tr><th>Ticker</th><th>Date</th><th>Event</th><th>Amount</th><th>5-session reaction</th><th>Offer / discount</th></tr></thead><tbody>${rows
            .map(
              (row) =>
                `<tr><td>${tickerLink(row.ticker)}</td><td>${htmlText(row.event_date || "—")}</td><td>${htmlText(row.source || "filing_intel")} · ${htmlText(row.summary || row.change_type)}${row.accession ? ` <span class="muted">${htmlText(row.accession)}</span>` : ""}${row.sec_url ? ` <a href="${escapeHtml(row.sec_url)}" target="_blank" rel="noopener">Full document</a>` : ""}</td><td class="mono-nums">${escapeHtml(fmtMaybeUsd(row.amount_usd))}</td><td class="mono-nums">${escapeHtml(fmtMaybePct(row.reaction_5s))}</td><td class="muted">Unavailable</td></tr>`,
            )
            .join("")}</tbody></table>`
        : `<p class="muted">No offering or dilution events are stored.</p>`
    }
    ${sourceGapHtml(payload.source_gaps)}
  `;
}

export function notesHtml(data) {
  const columns = data?.columns && typeof data.columns === "object" ? data.columns : {};
  const labels = {
    published: "Published view",
    observation: "Filing or expert observation",
    inside: "Inside view",
  };
  return `<div class="research-desk-notes">${Object.keys(labels)
    .map((key) => {
      const rows = Array.isArray(columns[key]) ? columns[key] : [];
      return `<section><h3>${labels[key]}</h3>${
        rows.length
          ? `<ul class="research-desk-list">${rows
              .map((row) => `<li>${row.ticker ? tickerLink(row.ticker) : ""} ${htmlText(row.body)}</li>`)
              .join("")}</ul>`
          : `<p class="muted">No notes in this column yet.</p>`
      }</section>`;
    })
    .join("")}</div>${sourceGapHtml(data?.source_gaps)}`;
}

export function libraryHtml(data) {
  const rows = Array.isArray(data?.rows) ? data.rows : [];
  return `
    ${
      rows.length
        ? `<ul class="research-desk-list">${rows
            .map((row) => `<li><strong>${htmlText(row.name)}</strong> <span class="muted">${htmlText(row.bytes)} bytes</span><p>${htmlText(row.preview || "")}</p></li>`)
            .join("")}</ul>`
        : `<p class="muted">No local research files yet. Upload a PDF, text note, Markdown file, or CSV.</p>`
    }
    ${sourceGapHtml(data?.source_gaps)}
  `;
}

export function followingHtml(data) {
  const rows = Array.isArray(data?.rows) ? data.rows : [];
  const heading = `<p class="research-desk-kicker">Following</p><h2 class="research-desk-headline">Watchlist, holdings, and last-scan names.</h2>`;
  return heading + (rows.length
    ? `<table class="research-desk-table"><thead><tr><th>Ticker</th><th>Last close</th><th>1 session</th><th>Roles</th></tr></thead><tbody>${rows
        .map(
          (row) =>
            `<tr><td>${tickerLink(row.ticker)}</td><td class="mono-nums">${row.last_close == null ? "—" : escapeHtml(`$${Number(row.last_close).toFixed(2)}`)}</td><td class="mono-nums">${escapeHtml(fmtMaybePct(row.ret_1s))}</td><td>${htmlText((row.roles || []).join(", "))}</td></tr>`,
        )
        .join("")}</tbody></table>`
    : `<p class="muted">Nothing is on the watchlist, book, or last scan yet.</p>`);
}

export function mapHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
  const rows = Array.isArray(payload.rows) ? payload.rows : [];
  const themes = Array.isArray(payload.themes) ? payload.themes : [];
  return `
    <p class="research-desk-kicker">Map</p>
    <h2 class="research-desk-headline">${htmlText(payload.headline || "Sectors ranked by measured return versus SPY.")}</h2>
    ${
      rows.length
        ? `<div class="research-desk-map">${rows
            .map((row) => {
              const width = Math.max(8, Math.min(100, 50 + (Number(row.vs_spy) || 0) * 8));
              return `<button type="button" class="research-desk-map-row" data-research-sector="${escapeHtml(row.etf || "")}">
                <span>${htmlText(row.name)} <span class="muted">${htmlText(row.etf)}</span></span>
                <span class="research-desk-map-bar" style="width:${width}%"></span>
                <span class="mono-nums">${escapeHtml(fmtMaybePct(row.vs_spy))}</span>
                <span class="muted">${htmlText((row.stage2_names || []).slice(0, 4).join(" ") || "no Stage 2 scan names")}</span>
              </button>`;
            })
            .join("")}</div>`
        : `<p class="muted">Sector heatmap rows are not loaded. The map stays empty.</p>`
    }
    <h3>Theme Stage 2</h3>
    ${
      themes.length
        ? `<ul class="research-desk-list">${themes
            .map(
              (row) =>
                `<li><strong>${htmlText(row.name || row.id)}</strong> ${row.stage2 === true ? "Stage 2" : row.stage2 === false ? "not Stage 2" : htmlText(row.status || "unavailable")} ${(row.leaders || []).map(tickerLink).join(" ")}</li>`,
            )
            .join("")}</ul>`
        : `<p class="muted">Theme Stage 2 rows are not loaded.</p>`
    }
    ${cacheStatusHtml(payload)}
    ${payload.theme_cache ? cacheStatusHtml({ cache: payload.theme_cache, stale: payload.theme_cache.stale }) : ""}
    ${sourceGapHtml(payload.source_gaps)}
  `;
}

export function guideHtml(data) {
  const steps = Array.isArray(data?.steps) ? data.steps : [];
  return `<ol class="research-desk-guide">${steps
    .map((step) => `<li><strong>${htmlText(step.title)}</strong> ${htmlText(step.body)}</li>`)
    .join("")}</ol>`;
}

export function edgeHtml(data) {
  const payload = data && typeof data === "object" ? data : {};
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
    <table class="research-desk-table"><thead><tr><th>Window</th><th>n</th><th>Mean excess vs SPY</th><th>CI low</th></tr></thead><tbody>
      <tr>
        <td>${htmlText(evidence.window || "—")}</td>
        <td class="mono-nums">${escapeHtml(fmtMaybeCount(evidence.n))}</td>
        <td class="mono-nums">${escapeHtml(fmtMaybeNumber(evidence.mean_excess_spy, 4))}</td>
        <td class="mono-nums">${escapeHtml(fmtMaybeNumber(evidence.week_block_ci95_lo, 4))}</td>
      </tr>
    </tbody></table>`
        : `<p class="muted">No surviving candidate is inspectable from the stored dossier.</p>`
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
        ? `<table class="research-desk-table"><thead><tr><th>Trades</th><th>PF</th><th>Expectancy</th><th>Win rate</th></tr></thead><tbody>
            <tr>
              <td class="mono-nums">${escapeHtml(fmtMaybeCount(diagnosis.n_trades))}</td>
              <td class="mono-nums">${escapeHtml(fmtMaybeNumber(diagnosis.pf, 2))}</td>
              <td class="mono-nums">${escapeHtml(fmtMaybeNumber(diagnosis.expectancy, 4))}</td>
              <td class="mono-nums">${escapeHtml(fmtMaybeRatio(diagnosis.win_rate))}</td>
            </tr>
          </tbody></table>
          <p class="muted">${htmlText(diagnosis.note || "")}</p>`
        : `<p class="muted">Book-diagnosis highlights are not stored.</p>`
    }
    <p class="muted">Floors in the dossier: PF mean ${escapeHtml(fmtMaybeNumber(floors.pf_mean, 2))}, worst-era PF ${escapeHtml(fmtMaybeNumber(floors.worst_era_pf, 2))}.</p>
    ${sourceGapHtml(payload.source_gaps)}
  `;
}
