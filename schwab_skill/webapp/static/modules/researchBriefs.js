/**
 * Pure renderer for on-demand one-page research briefs.
 * Missing numbers stay Unmeasured. Display only.
 */

import { escapeHtml, htmlText, safeText } from "./format.js";

export const RESEARCH_BRIEF_TICKER_RE = /^[A-Z][A-Z0-9.-]{0,9}$/;
export const BENCH_TICKERS = Object.freeze(["NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM"]);
export const CRITERIA_ORDER = Object.freeze([
  "sector_tailwind",
  "tech_level_and_moat",
  "fundamentals_vs_peers",
  "technical_alignment",
  "price_action",
]);
export const CRITERIA_TITLES = Object.freeze({
  sector_tailwind: "Sector Tailwind",
  tech_level_and_moat: "Tech Level & Moat",
  fundamentals_vs_peers: "Fundamentals vs Peers",
  technical_alignment: "Technical Alignment",
  price_action: "Price Action",
});

function text(value, fallback = "Unmeasured") {
  const raw = safeText(value);
  return raw && raw !== "—" ? raw : fallback;
}

function num(value, digits = 2) {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "Unmeasured";
}

function pct(value) {
  return typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(2)}%` : "Unmeasured";
}

export function normalizeBriefTicker(value) {
  const ticker = String(value || "")
    .trim()
    .toUpperCase();
  return RESEARCH_BRIEF_TICKER_RE.test(ticker) ? ticker : "";
}

function ruleLabel(rule) {
  const id = String(rule?.id || "");
  const status = String(rule?.status || "unmeasured");
  const detail = text(rule?.detail, status);
  return `${id}: ${status} — ${detail}`;
}

export function instantPassBannerHtml(brief) {
  const reasons = Array.isArray(brief?.instant_pass_reasons) ? brief.instant_pass_reasons : [];
  const rules = Array.isArray(brief?.instant_pass_rules) ? brief.instant_pass_rules : [];
  const triggered = rules.filter((rule) => rule && rule.triggered);
  if (brief?.verdict === "INSTANT_PASS" || triggered.length) {
    const items = (triggered.length ? triggered : reasons.map((id) => ({ id, detail: id })))
      .map((rule) => `<li>${escapeHtml(ruleLabel(rule))}</li>`)
      .join("");
    return `<div class="rb-banner rb-banner--pass" role="status">
      <strong>INSTANT PASS</strong>
      <p>Triggered rules</p>
      <ul>${items}</ul>
    </div>`;
  }
  if (brief?.verdict === "INCOMPLETE_DATA") {
    return `<div class="rb-banner rb-banner--incomplete" role="status">
      <strong>INCOMPLETE DATA</strong>
      <p>Key inputs are unmeasured. Missing numbers were not filled in.</p>
    </div>`;
  }
  return `<div class="rb-banner rb-banner--clear" role="status">
    <strong>0 instant-pass flags</strong>
    <p>Verdict ${htmlText(brief?.verdict || "REVIEW")}. Display only.</p>
  </div>`;
}

function fieldRows(criterion) {
  const skip = new Set(["id", "order", "title", "status", "reason", "note", "filings", "events", "highlights", "peers"]);
  return Object.entries(criterion || {})
    .filter(([key, value]) => !skip.has(key) && (value === null || ["string", "number", "boolean"].includes(typeof value)))
    .map(([key, value]) => {
      const shown =
        value === null || value === undefined
          ? "Unmeasured"
          : typeof value === "number"
            ? num(value, 4)
            : String(value);
      return `<div class="rb-field"><span>${escapeHtml(key)}</span><strong>${escapeHtml(shown)}</strong></div>`;
    })
    .join("");
}

function moatHtml(criterion) {
  if (criterion?.status !== "measured") {
    return `<p class="rb-unmeasured">no filing intel yet</p>`;
  }
  const highlights = Array.isArray(criterion.highlights) ? criterion.highlights : [];
  if (!highlights.length) {
    const filings = Array.isArray(criterion.filings) ? criterion.filings : [];
    if (!filings.length) return `<p class="rb-unmeasured">no filing intel yet</p>`;
    return `<ul>${filings
      .map((row) => `<li>${htmlText(row.form)} · ${htmlText(row.filing_date)}</li>`)
      .join("")}</ul>`;
  }
  return `<ul>${highlights
    .map((row) => `<li>${htmlText(row.date)} · ${htmlText(row.change_type)} · ${htmlText(row.summary)}</li>`)
    .join("")}</ul>`;
}

export function criterionCardHtml(criterion, index) {
  const id = CRITERIA_ORDER[index] || criterion?.id || "";
  const title = CRITERIA_TITLES[id] || criterion?.title || id;
  const status = criterion?.status === "measured" ? "measured" : "unmeasured";
  const body =
    id === "tech_level_and_moat"
      ? moatHtml(criterion)
      : criterion?.status === "measured"
        ? fieldRows(criterion)
        : `<p class="rb-unmeasured">${htmlText(criterion?.reason || "Unmeasured")}</p>`;
  return `<article class="rb-card" data-criterion="${escapeHtml(id)}" data-order="${index + 1}">
    <p class="rb-kicker">${index + 1}. ${escapeHtml(title)}</p>
    <p class="rb-status">${escapeHtml(status)}</p>
    ${body}
    ${criterion?.note ? `<p class="rb-note">${htmlText(criterion.note)}</p>` : ""}
  </article>`;
}

export function researchBriefHtml(brief) {
  if (!brief || typeof brief !== "object") {
    return `<p class="muted">No brief yet.</p>`;
  }
  const criteria = Array.isArray(brief.criteria) ? brief.criteria : [];
  const ordered = CRITERIA_ORDER.map((id, index) => {
    const found = criteria.find((row) => row && row.id === id) || { id, status: "unmeasured", reason: "Unmeasured" };
    return criterionCardHtml(found, index);
  });
  return `<div class="rb-brief" data-ticker="${htmlText(brief.ticker)}" data-verdict="${htmlText(brief.verdict)}">
    <header class="rb-brief-head">
      <p class="rb-kicker">One-page research brief</p>
      <h3>${htmlText(brief.ticker)} · ${htmlText(brief.verdict)}</h3>
      <p class="muted">As of ${htmlText(brief.as_of)} · LLM spend $${num(brief.llm_spend_usd ?? 0, 2)} · display only</p>
    </header>
    ${instantPassBannerHtml(brief)}
    <div class="rb-cards">${ordered.join("")}</div>
  </div>`;
}

export function researchBriefMarkdown(brief) {
  if (!brief || typeof brief !== "object") return "";
  const lines = [
    `# ${text(brief.ticker, "TICKER")} one-page research brief`,
    "",
    `Verdict: ${text(brief.verdict)}`,
    `As of: ${text(brief.as_of)}`,
    `LLM spend USD: ${typeof brief.llm_spend_usd === "number" ? brief.llm_spend_usd : 0}`,
    "Display only. Execution disabled.",
    "",
  ];
  const reasons = Array.isArray(brief.instant_pass_reasons) ? brief.instant_pass_reasons : [];
  lines.push(reasons.length ? `Instant-pass: ${reasons.join(", ")}` : "Instant-pass flags: 0");
  lines.push("");
  const criteria = Array.isArray(brief.criteria) ? brief.criteria : [];
  CRITERIA_ORDER.forEach((id, index) => {
    const row = criteria.find((item) => item && item.id === id) || {};
    lines.push(`## ${index + 1}. ${CRITERIA_TITLES[id]}`);
    lines.push(`Status: ${text(row.status)}`);
    if (row.reason) lines.push(`Reason: ${row.reason}`);
    Object.entries(row).forEach(([key, value]) => {
      if (["id", "order", "title", "status", "reason", "note", "filings", "events", "highlights", "peers"].includes(key)) {
        return;
      }
      if (value === null || ["string", "number", "boolean"].includes(typeof value)) {
        lines.push(`- ${key}: ${value === null ? "Unmeasured" : value}`);
      }
    });
    lines.push("");
  });
  return lines.join("\n");
}

export function researchBriefsShellHtml() {
  const chips = BENCH_TICKERS.map(
    (ticker) =>
      `<button type="button" class="rb-chip" data-brief-ticker="${ticker}">${ticker}</button>`,
  ).join("");
  return `<div class="rb-shell">
    <p class="rb-kicker">Research briefs</p>
    <h2>One-page briefs for bench and scanner names</h2>
    <p class="muted">Deterministic synthesis from cached Filing Intel, fundamentals, and bars. Missing inputs stay unmeasured. $0 default spend. Display only.</p>
    <form id="researchBriefsForm" class="rb-form">
      <label for="researchBriefsTicker">Ticker</label>
      <input id="researchBriefsTicker" maxlength="10" autocomplete="off" spellcheck="false" placeholder="NTCT" />
      <button type="submit" class="btn" id="researchBriefsGenerate">Generate 1-Page Brief</button>
      <button type="button" class="btn secondary" id="researchBriefsExport">Print / Copy Markdown</button>
    </form>
    <div class="rb-chips" role="group" aria-label="Bench names">${chips}</div>
    <div id="researchBriefsList" class="rb-list" aria-live="polite"></div>
    <div id="researchBriefsResult" class="rb-result" aria-live="polite">
      <p class="muted">Pick a bench name or enter a ticker, then generate the brief.</p>
    </div>
  </div>`;
}

export function researchBriefListHtml(payload) {
  const rows = Array.isArray(payload?.rows) ? payload.rows : [];
  if (!rows.length) return `<p class="muted">No bench or scanner names available.</p>`;
  return `<ul class="rb-badge-list">${rows
    .map((row) => {
      const verdict = text(row.verdict, "INCOMPLETE_DATA");
      const tone = verdict === "INSTANT_PASS" ? "pass" : verdict === "REVIEW" ? "clear" : "incomplete";
      return `<li><button type="button" class="rb-chip" data-brief-ticker="${htmlText(row.ticker)}">${htmlText(
        row.ticker,
      )}</button> <span class="rb-badge rb-badge--${tone}">${htmlText(verdict)}</span></li>`;
    })
    .join("")}</ul>`;
}
