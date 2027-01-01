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
  "business_about_to_inflect",
]);
export const PILLAR4_IDS = Object.freeze(["quality_growth_business", "pillar_4", "business_about_to_inflect"]);
export const PILLAR_TITLES = Object.freeze({
  capital_flows: "1. Capital flows",
  price_action_confirms: "2. Price action",
  catalyst_significance: "3. Catalyst significance",
});
export const TIER1_SHRINKING_REVENUE_NOTE =
  "Shrinking revenue is allowed only when a Tier 1 (binary) catalyst is pending.";

export function isPillar4Id(id) {
  return PILLAR4_IDS.includes(String(id || ""));
}

export function pillar4LabelFrom(source) {
  if (!source || typeof source !== "object") return "";
  const labels = source.pillar_labels && typeof source.pillar_labels === "object" ? source.pillar_labels : source;
  const raw =
    source.pillar_4_label ||
    labels.pillar_4 ||
    labels.business_about_to_inflect ||
    labels.quality_growth_business ||
    "";
  return String(raw || "").trim();
}

export function pillarTitle(id, labels, index) {
  const n = Number.isInteger(index) ? index + 1 : PILLAR_ORDER.indexOf(id) + 1;
  if (isPillar4Id(id)) {
    const label = pillar4LabelFrom(labels) || "Pillar 4";
    return `${n || 4}. ${label}`;
  }
  return PILLAR_TITLES[id] || `${n || ""}. ${id}`.trim();
}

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

export function pillar4InflectionHtml(inflection) {
  const payload = inflection && typeof inflection === "object" ? inflection : {};
  const checks = payload.checks && typeof payload.checks === "object" ? payload.checks : {};
  const items = [
    ["accelerating_revenue_growth", "Accelerating revenue growth"],
    ["margins_inflecting_up", "Margins inflecting up"],
    ["losses_narrowing", "Losses narrowing toward profitability"],
    ["tier_1_2_catalyst_pending", "Tier 1-2 catalyst pending"],
  ]
    .map(([key, label]) => {
      const flag = checks[key];
      const state = flag === true ? "yes" : flag === false ? "no" : "unmeasured";
      return `<li data-inflection-check="${escapeHtml(key)}">${escapeHtml(label)}: ${escapeHtml(state)}</li>`;
    })
    .join("");
  const note = String(payload.shrinking_revenue_note || TIER1_SHRINKING_REVENUE_NOTE);
  const exception = payload.tier1_shrinking_revenue_exception
    ? `<p class="cje-p4-exception" data-tier1-exception="true">Tier 1 catalyst pending: shrinking revenue is allowed.</p>`
    : "";
  return `<div class="cje-p4-inflection" data-pillar4-inflection="true">
    <p class="cje-kicker">Inflection evidence</p>
    <ul class="cje-p4-checks">${items}</ul>
    <p class="cje-p4-note" data-shrinking-revenue-note="true">${htmlText(note)}</p>
    ${exception}
  </div>`;
}

export function pillarCardsHtml(pillars, labels, inflection) {
  const rows = Array.isArray(pillars) ? pillars : [];
  return `<div class="cje-pillars">${PILLAR_ORDER.map((id, index) => {
    const row =
      rows.find((item) => item && (item.id === id || (isPillar4Id(id) && isPillar4Id(item.id)))) || rows[index] || {};
    const score = row.score == null ? "" : String(row.score);
    const passed = Boolean(row.passed);
    const extra = isPillar4Id(id) ? pillar4InflectionHtml(inflection || row.inflection) : "";
    return `<article class="cje-pillar" data-pillar="${escapeHtml(id)}">
      <p class="cje-kicker">${escapeHtml(pillarTitle(id, labels, index))}</p>
      <label>Score
        <input data-pillar-score="${escapeHtml(id)}" type="number" min="1" max="5" step="1" value="${escapeHtml(score)}" />
      </label>
      <label class="cje-pass">
        <input data-pillar-pass="${escapeHtml(id)}" type="checkbox" ${passed ? "checked" : ""} />
        Pass
      </label>
      <p class="cje-evidence" data-pillar-evidence="${escapeHtml(id)}">${htmlText(row.evidence || "Unmeasured")}</p>
      ${extra}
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

export function journalShellHtml(labels, inflection) {
  const tiers = TIER_OPTIONS.map(
    (row) => `<option value="${row.tier}">${escapeHtml(row.label)}</option>`,
  ).join("");
  const pillar4 = pillar4LabelFrom(labels);
  const heading = pillar4 ? `Log a catalyst call · Pillar 4: ${pillar4}` : "Log a catalyst call";
  return `<div class="cje-shell journal-entry-drawer" data-journal-entry-shell>
    <p class="cje-kicker">Catalyst journal</p>
    <h2>${escapeHtml(heading)}</h2>
    <p class="muted cje-lede">Pre-fill from the cached research brief, set confidence and plan levels, then log. Display and research only. No orders.</p>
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
      <div id="catalystJournalPillars">${pillarCardsHtml(emptyJournalForm().pillars, labels, inflection)}</div>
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
