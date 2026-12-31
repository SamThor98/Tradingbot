/**
 * Pure helpers for the ~30-second catalyst journal entry form.
 * Display and research logging only. Never places orders.
 */

import { escapeHtml, htmlText, safeText } from "./format.js";

export const JOURNAL_TICKER_RE = /^[A-Z][A-Z0-9.-]{0,9}$/;
export const PILLAR_ORDER = Object.freeze([
  "capital_flows",
  "price_action_confirms",
  "catalyst_significance",
  "quality_growth_business",
]);
export const PILLAR_TITLES = Object.freeze({
  capital_flows: "1. Capital flows",
  price_action_confirms: "2. Price action",
  catalyst_significance: "3. Catalyst significance",
  quality_growth_business: "4. Quality growth",
});
export const TIER_OPTIONS = Object.freeze([
  { tier: 1, label: "1 Binary" },
  { tier: 2, label: "2 Major" },
  { tier: 3, label: "3 Minor" },
  { tier: 4, label: "4 Noise" },
]);
export const CONFIDENCE_OPTIONS = Object.freeze(["high", "medium", "low"]);

export function normalizeJournalTicker(value) {
  const ticker = String(value || "")
    .trim()
    .toUpperCase();
  return JOURNAL_TICKER_RE.test(ticker) ? ticker : "";
}

export function suggestedStopPrice(entryPrice) {
  const price = Number(entryPrice);
  if (!Number.isFinite(price) || price <= 0) return "";
  return (Math.round(price * 0.88 * 100) / 100).toFixed(2);
}

export function tierNeedsWarning(tier) {
  const value = Number(tier);
  return value === 3 || value === 4;
}

export function emptyJournalForm() {
  return {
    ticker: "",
    catalyst: "",
    catalyst_tier: "",
    pillars: PILLAR_ORDER.map((id) => ({
      id,
      score: "",
      passed: false,
      evidence: "",
    })),
    sam_confidence: "",
    entry_price: "",
    stop_price: "",
    target_price: "",
    trim_date: "",
    notes: "",
    row_type: "call",
  };
}

export function formFromPrefill(prefill) {
  const form = emptyJournalForm();
  if (!prefill || typeof prefill !== "object") return form;
  form.ticker = normalizeJournalTicker(prefill.ticker) || "";
  form.catalyst = String(prefill.catalyst || "");
  form.catalyst_tier = prefill.catalyst_tier == null ? "" : String(prefill.catalyst_tier);
  const byId = {};
  (Array.isArray(prefill.pillars) ? prefill.pillars : []).forEach((row) => {
    if (row && row.id) byId[row.id] = row;
  });
  form.pillars = PILLAR_ORDER.map((id) => {
    const row = byId[id] || {};
    return {
      id,
      score: row.score == null ? "" : String(row.score),
      passed: Boolean(row.passed),
      evidence: String(row.evidence || ""),
    };
  });
  if (prefill.suggested_entry != null && prefill.suggested_entry !== "") {
    form.entry_price = String(prefill.suggested_entry);
  } else if (prefill.reference_close != null && prefill.reference_close !== "") {
    form.entry_price = String(prefill.reference_close);
  }
  if (prefill.suggested_stop != null && prefill.suggested_stop !== "") {
    form.stop_price = String(prefill.suggested_stop);
  } else {
    form.stop_price = suggestedStopPrice(form.entry_price);
  }
  return form;
}

export function payloadFromForm(form) {
  const pillars = (form.pillars || []).map((row) => ({
    id: row.id,
    score: row.score === "" || row.score == null ? null : Number(row.score),
    passed: Boolean(row.passed),
    evidence: String(row.evidence || ""),
  }));
  return {
    ticker: normalizeJournalTicker(form.ticker),
    catalyst: String(form.catalyst || "").trim(),
    catalyst_tier: form.catalyst_tier === "" ? null : Number(form.catalyst_tier),
    pillars,
    sam_confidence: String(form.sam_confidence || "").trim().toLowerCase(),
    entry_price: form.entry_price === "" ? null : form.entry_price,
    stop_price: form.stop_price === "" ? null : form.stop_price,
    target_price: form.target_price === "" ? null : form.target_price,
    trim_date: String(form.trim_date || "").trim() || null,
    notes: String(form.notes || ""),
    row_type: form.row_type || "call",
  };
}

export function tierWarningHtml(tier) {
  if (!tierNeedsWarning(tier)) return "";
  const label = Number(tier) === 4 ? "Tier 4 Noise — dip buy banned" : "Tier 3 Minor — Pillar 3 cannot pass";
  return `<p class="cje-tier-warning" data-tier-warning="${escapeHtml(String(tier))}" role="status">${escapeHtml(label)}</p>`;
}

export function pillarCardsHtml(pillars) {
  const rows = Array.isArray(pillars) ? pillars : [];
  return `<div class="cje-pillars">${PILLAR_ORDER.map((id, index) => {
    const row = rows.find((item) => item && item.id === id) || rows[index] || {};
    const score = row.score == null ? "" : String(row.score);
    const passed = Boolean(row.passed);
    return `<article class="cje-pillar" data-pillar="${escapeHtml(id)}">
      <p class="cje-kicker">${escapeHtml(PILLAR_TITLES[id] || id)}</p>
      <label>Score
        <input data-pillar-score="${escapeHtml(id)}" type="number" min="1" max="5" step="1" value="${escapeHtml(score)}" />
      </label>
      <label class="cje-pass">
        <input data-pillar-pass="${escapeHtml(id)}" type="checkbox" ${passed ? "checked" : ""} />
        Pass
      </label>
      <p class="cje-evidence" data-pillar-evidence="${escapeHtml(id)}">${htmlText(row.evidence || "Unmeasured")}</p>
    </article>`;
  }).join("")}</div>`;
}

export function confidenceToggleHtml(selected) {
  const current = String(selected || "").toLowerCase();
  return `<div class="cje-confidence" role="group" aria-label="Sam confidence">${CONFIDENCE_OPTIONS.map((value) => {
    const active = current === value;
    return `<button type="button" class="btn small${active ? "" : " secondary"}" data-confidence="${value}" aria-pressed="${
      active ? "true" : "false"
    }">${escapeHtml(value[0].toUpperCase() + value.slice(1))}</button>`;
  }).join("")}</div>`;
}

export function recentEntriesHtml(entries) {
  const rows = Array.isArray(entries) ? entries : [];
  if (!rows.length) {
    return `<p class="muted">No catalyst calls logged yet.</p>`;
  }
  const body = rows
    .map((row) => {
      const tier = row?.catalyst_tier == null ? "—" : String(row.catalyst_tier);
      return `<tr>
        <td>${htmlText(row?.logged_at)}</td>
        <td>${htmlText(row?.ticker)}</td>
        <td>${htmlText(row?.catalyst)}</td>
        <td>${htmlText(tier)}</td>
        <td>${htmlText(row?.sam_confidence)}</td>
        <td>${htmlText(row?.pillars_passed)}</td>
      </tr>`;
    })
    .join("");
  return `<table class="cje-recent">
    <thead><tr><th>Logged</th><th>Ticker</th><th>Catalyst</th><th>Tier</th><th>Confidence</th><th>Pillars</th></tr></thead>
    <tbody>${body}</tbody>
  </table>`;
}

export function journalShellHtml() {
  const tiers = TIER_OPTIONS.map(
    (row) => `<option value="${row.tier}">${escapeHtml(row.label)}</option>`,
  ).join("");
  return `<div class="cje-shell">
    <p class="cje-kicker">Catalyst journal</p>
    <h2>Log a catalyst call</h2>
    <p class="muted">Pre-fill from the cached research brief, set confidence and plan levels, then log. Display and research only. No orders.</p>
    <form id="catalystJournalForm" class="cje-form">
      <div class="cje-row">
        <label for="catalystJournalTicker">Ticker
          <input id="catalystJournalTicker" maxlength="10" autocomplete="off" spellcheck="false" placeholder="NTCT" />
        </label>
        <button type="button" class="btn" id="catalystJournalPrefill">Pre-fill from Brief</button>
      </div>
      <label for="catalystJournalCatalyst">Catalyst description
        <textarea id="catalystJournalCatalyst" rows="2" maxlength="500" placeholder="What is the catalyst?"></textarea>
      </label>
      <label for="catalystJournalTier">Catalyst tier
        <select id="catalystJournalTier">
          <option value="">Select tier</option>
          ${tiers}
        </select>
      </label>
      <div id="catalystJournalTierWarning"></div>
      <div id="catalystJournalPillars">${pillarCardsHtml(emptyJournalForm().pillars)}</div>
      <div>
        <p class="cje-kicker">Sam's confidence</p>
        <div id="catalystJournalConfidence">${confidenceToggleHtml("")}</div>
      </div>
      <div class="cje-levels">
        <label for="catalystJournalEntry">Entry
          <input id="catalystJournalEntry" inputmode="decimal" />
        </label>
        <label for="catalystJournalStop">Stop
          <input id="catalystJournalStop" inputmode="decimal" />
        </label>
        <button type="button" class="btn small secondary" id="catalystJournalStopHelper">-12% stop</button>
        <label for="catalystJournalTarget">Target
          <input id="catalystJournalTarget" inputmode="decimal" />
        </label>
        <label for="catalystJournalTrim">Trim date
          <input id="catalystJournalTrim" type="date" />
        </label>
      </div>
      <label for="catalystJournalNotes">Notes
        <textarea id="catalystJournalNotes" rows="2" maxlength="1000"></textarea>
      </label>
      <button type="submit" class="btn" id="catalystJournalSubmit">Log Call</button>
    </form>
    <p id="catalystJournalFeedback" class="cje-feedback" aria-live="polite"></p>
    <div id="catalystJournalRecent" class="cje-recent-wrap" aria-live="polite">
      <p class="muted">Recent calls load after the form is ready.</p>
    </div>
  </div>`;
}

export function feedbackHtml(kind, message) {
  const cls = kind === "error" ? "cje-feedback--error" : kind === "ok" ? "cje-feedback--ok" : "";
  return `<span class="${cls}">${htmlText(message || safeText(""))}</span>`;
}
