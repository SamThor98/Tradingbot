/** Render helpers for the Filings research panel. Evidence is escaped text. */

import { tickerHubAnchor } from "./tickerHub.js";

export function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const TIER_BADGE_LABELS = {
  1: "T1 Binary",
  2: "T2 Major",
  3: "T3 Minor",
  4: "T4 Noise — dip buy banned",
};

const FORM_FILTERS = ["10-K", "10-Q", "8-K", "Form 4", "13F"];

export function catalystTierBadgeHtml(event) {
  const tier = Number(event?.catalyst_tier);
  if (![1, 2, 3, 4].includes(tier)) {
    return "";
  }
  const label = event?.catalyst_tier_label || TIER_BADGE_LABELS[tier];
  return `<span class="catalyst-tier-badge catalyst-tier-${tier}" data-catalyst-tier="${tier}">${escapeHtml(label)}</span>`;
}

function severityBadge(sev) {
  const n = Number(sev);
  const cls = n >= 3 ? "fi-sev-3" : n === 2 ? "fi-sev-2" : "fi-sev-1";
  return `<span class="fi-sev ${cls}">sev ${escapeHtml(sev)}</span>`;
}

function formTypeFromEvent(event) {
  const source = String(event?.source || event?.form_type || "").toUpperCase();
  if (source.includes("10-K")) return "10-K";
  if (source.includes("10-Q")) return "10-Q";
  if (source.includes("8-K")) return "8-K";
  if (source.includes("4") || source.includes("FORM 4")) return "Form 4";
  if (source.includes("13F")) return "13F";
  return "other";
}

export function filingIntelView(statusEnv, screenEnv, eventsEnv) {
  const status = statusEnv?.data || {};
  const rows = screenEnv?.data?.rows || [];
  const events = eventsEnv?.data?.events || [];
  if (!statusEnv?.ok && !screenEnv?.ok) {
    return { state: "error", status, rows, events };
  }
  if (!rows.length && !events.length) {
    return { state: "empty", status, rows, events };
  }
  return { state: "ready", status, rows, events };
}

function filtersHtml() {
  const pills = FORM_FILTERS.map(
    (form) =>
      `<button type="button" class="term-pill fi-form-pill" data-fi-form-filter="${escapeHtml(form)}" aria-pressed="false">${escapeHtml(form)}</button>`,
  ).join("");
  return `<div class="filing-intel-filters" role="search">
    <label>Ticker filter
      <input id="filingIntelTickerFilter" type="search" maxlength="10" placeholder="All tickers" autocomplete="off" />
    </label>
    <div class="fi-form-pills" role="toolbar" aria-label="Form type filters">${pills}<button type="button" class="term-pill fi-form-pill active" data-fi-form-filter="all" aria-pressed="true">All</button></div>
  </div>`;
}

function excerptEvidence(evidence) {
  return evidence.length > 220 ? `${evidence.slice(0, 220)}…` : evidence;
}

export function filingIntelHtml(view) {
  const regime = view.status?.regime || {};
  const header = `<p class="muted">Regime ${regime.open ? "OPEN" : "CLOSED"} · IWM ${escapeHtml(regime.iwm_close ?? "—")} vs 200d ${escapeHtml(regime.iwm_sma200 ?? "—")} · LLM ${view.status?.llm_available ? "available" : "unavailable"}</p>`;
  if (view.state === "error") {
    return `${header}<p class="error">Filing Intelligence could not be loaded.</p>`;
  }
  if (view.state === "empty") {
    return `${header}<p class="muted">No floor-screen rows or filing events stored.</p>${askBoxHtml()}`;
  }
  const tableRows = view.rows
    .map((row) => {
      return `<tr data-ticker="${escapeHtml(row.ticker)}"><td>${escapeHtml(row.tier)}</td><td>${tickerHubAnchor(row.ticker, row.ticker)}</td><td>${escapeHtml(row.hard_floor ?? "—")}</td><td>${escapeHtml(row.chart_floor_weeks ?? "—")}</td><td>${escapeHtml(row.ttm_fcf ?? "—")}</td><td>${escapeHtml(row.through_cycle_fcf ?? "—")}</td><td>${escapeHtml(row.action ?? "—")}</td></tr>`;
    })
    .join("");
  const feed = view.events
    .map((event) => {
      const evidence = String(event.evidence || "").replace(/\s+/g, " ").trim();
      const excerpt = excerptEvidence(evidence);
      const source = event.source || "filing_intel";
      const cik = String(event.cik || "").replace(/^0+/, "");
      const accession = String(event.accession || "");
      const form = formTypeFromEvent(event);
      const secUrl =
        cik && accession
          ? `https://www.sec.gov/Archives/edgar/data/${encodeURIComponent(cik)}/${encodeURIComponent(accession.replace(/-/g, ""))}/${encodeURIComponent(accession)}-index.html`
          : "";
      const detail = evidence
        ? `<details class="filing-intel-evidence"><summary>Stored excerpt</summary><p class="muted">${escapeHtml(excerpt)}</p></details>`
        : "";
      const doc = secUrl
        ? ` · <a href="${escapeHtml(secUrl)}" target="_blank" rel="noopener">Full document</a>`
        : " · Full document Unknown";
      const badge = catalystTierBadgeHtml(event);
      const badgeBit = badge ? `${badge} · ` : "";
      return `<li class="filing-intel-row" data-fi-event="${escapeHtml(accession || event.ticker || "")}" data-fi-ticker="${escapeHtml(event.ticker || "")}" data-fi-form="${escapeHtml(form)}" tabindex="0">${badgeBit}<span class="fi-sev fi-sev-${escapeHtml(event.severity)}">sev ${escapeHtml(event.severity)}</span> · <strong>${tickerHubAnchor(event.ticker, event.ticker)}</strong> · ${escapeHtml(event.event_date || "Unknown date")} · ${escapeHtml(source)} · ${escapeHtml(event.summary)}${accession ? ` · ${escapeHtml(accession)}` : ""}${doc}${detail}</li>`;
    })
    .join("");
  return `${header}
    <h4>Floor screen</h4>
    <table class="filing-intel-table"><thead><tr><th>Tier</th><th>Ticker</th><th>Hard floor</th><th>Chart weeks</th><th>TTM FCF</th><th>Through-cycle FCF</th><th>Action</th></tr></thead><tbody>${tableRows}</tbody></table>
    <h4>Filing changes</h4>
    <ul class="filing-intel-feed">${feed || "<li class='muted'>No filing changes stored.</li>"}</ul>
    ${askBoxHtml()}`;
}

export function filingIntelWorkspaceChromeHtml() {
  return `${filtersHtml()}<aside id="filingIntelReadPane" class="filing-intel-read-pane" aria-live="polite"><h5>Filing brief</h5><p class="muted">Select a filing and press <kbd>Enter</kbd> to read here.</p></aside><div id="filingIntelDrawerBackdrop" class="term-drawer-backdrop" aria-hidden="true"></div><aside id="filingIntelDetailDrawer" class="term-drawer" aria-label="Filing detail" hidden></aside>`;
}

export function askBoxHtml() {
  return `<form id="filingIntelAskForm"><label>Ask filings <input id="filingIntelAskInput" name="question" maxlength="500" placeholder="what did PLAB say about buybacks?"></label><button type="submit">Ask</button></form><div id="filingIntelAskResult" class="muted"></div>`;
}

export function bindFilingIntelFilters(root) {
  if (!root || typeof root.addEventListener !== "function") return;
  const tickerInput = root.querySelector("#filingIntelTickerFilter");
  const apply = () => {
    const q = (tickerInput?.value || "").trim().toUpperCase();
    const activeForm =
      root.querySelector(".fi-form-pill[aria-pressed='true']")?.getAttribute("data-fi-form-filter") || "all";
    root.querySelectorAll("[data-fi-ticker]").forEach((row) => {
      const ticker = (row.getAttribute("data-fi-ticker") || "").toUpperCase();
      const form = row.getAttribute("data-fi-form") || "";
      const tickerOk = !q || ticker.includes(q);
      const formOk = activeForm === "all" || form === activeForm;
      row.style.display = tickerOk && formOk ? "" : "none";
    });
  };
  tickerInput?.addEventListener("input", apply);
  root.addEventListener("click", (event) => {
    const pill = event.target?.closest?.(".fi-form-pill");
    if (!pill) return;
    root.querySelectorAll(".fi-form-pill").forEach((btn) => {
      const on = btn === pill;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    apply();
  });
  const openBrief = (row) => {
    const pane = root.querySelector("#filingIntelReadPane");
    const excerpt =
      row.getAttribute("data-fi-excerpt") ||
      row.querySelector(".filing-intel-evidence-body")?.textContent ||
      row.textContent ||
      "";
    if (pane) {
      pane.innerHTML = `<h5>Filing brief</h5><p>${escapeHtml(excerpt.trim())}</p>`;
    }
    const backdrop = root.querySelector("#filingIntelDrawerBackdrop");
    const drawer = root.querySelector("#filingIntelDetailDrawer");
    if (drawer && window.matchMedia("(max-width: 768px)").matches) {
      drawer.hidden = false;
      drawer.classList.add("open");
      drawer.innerHTML = `<button type="button" class="term-pill" data-fi-close="1">Close</button><div class="term-drawer-body"><p>${escapeHtml(excerpt.trim())}</p></div>`;
      backdrop?.classList.add("open");
    }
  };
  root.addEventListener("tb:fi-expand", (event) => {
    const row = event.target?.closest?.("[data-fi-event]");
    if (row) openBrief(row);
  });
  root.addEventListener("click", (event) => {
    if (event.target?.closest?.("[data-fi-close]")) {
      root.querySelector("#filingIntelDetailDrawer")?.classList.remove("open");
      root.querySelector("#filingIntelDrawerBackdrop")?.classList.remove("open");
      return;
    }
    const row = event.target?.closest?.("[data-fi-event]");
    if (!row) return;
    root.querySelectorAll("[data-fi-event]").forEach((r) => r.classList.toggle("term-row-selected", r === row));
    openBrief(row);
  });
}

export function filingsBlockHtml(payload) {
  const block = payload?.filings_block;
  if (!block || !(block.events || []).length) {
    return `<h5 class="scan-brief-note-label">What changed in filings</h5><p class="muted">No filing changes stored.</p>`;
  }
  const items = (block.events || [])
    .slice(0, 3)
    .map((event) => {
      const badge = catalystTierBadgeHtml(event);
      const badgeBit = badge ? `${badge} · ` : "";
      return `<li>${badgeBit}sev ${escapeHtml(event.severity)} · ${escapeHtml(event.event_date)} · ${escapeHtml(event.summary)}</li>`;
    })
    .join("");
  const ticker = escapeHtml(payload.ticker || "");
  return `<h5 class="scan-brief-note-label">What changed in filings</h5><p>${escapeHtml(block.tier || "—")} · ${escapeHtml(block.plan_line || "")}</p><ul>${items}</ul><a href="?screen=research&section=filings&ticker=${ticker}">Open in Filings</a> · ${tickerHubAnchor(payload.ticker, "Open ticker hub")}`;
}