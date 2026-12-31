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

export function catalystTierBadgeHtml(event) {
  const tier = Number(event?.catalyst_tier);
  if (![1, 2, 3, 4].includes(tier)) {
    return "";
  }
  const label = event?.catalyst_tier_label || TIER_BADGE_LABELS[tier];
  return `<span class="catalyst-tier-badge catalyst-tier-${tier}" data-catalyst-tier="${tier}">${escapeHtml(label)}</span>`;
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
      const excerpt = evidence.length > 220 ? `${evidence.slice(0, 220)}…` : evidence;
      const source = event.source || "filing_intel";
      const cik = String(event.cik || "").replace(/^0+/, "");
      const accession = String(event.accession || "");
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
      return `<li>${badgeBit}<strong>${tickerHubAnchor(event.ticker, event.ticker)}</strong> · ${escapeHtml(event.event_date || "Unknown date")} · ${escapeHtml(source)} · sev ${escapeHtml(event.severity)} · ${escapeHtml(event.summary)}${accession ? ` · ${escapeHtml(accession)}` : ""}${doc}${detail}</li>`;
    })
    .join("");
  return `${header}
    <h4>Floor screen</h4>
    <table class="filing-intel-table"><thead><tr><th>Tier</th><th>Ticker</th><th>Hard floor</th><th>Chart weeks</th><th>TTM FCF</th><th>Through-cycle FCF</th><th>Action</th></tr></thead><tbody>${tableRows}</tbody></table>
    <h4>Filing changes</h4>
    <ul class="filing-intel-feed">${feed || "<li class='muted'>No filing changes stored.</li>"}</ul>
    ${askBoxHtml()}`;
}

export function askBoxHtml() {
  return `<form id="filingIntelAskForm"><label>Ask filings <input id="filingIntelAskInput" name="question" maxlength="500" placeholder="what did PLAB say about buybacks?"></label><button type="submit">Ask</button></form><div id="filingIntelAskResult" class="muted"></div>`;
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
