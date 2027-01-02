/**
 * Compact four-question call form. Never prefills model scores.
 * Logging a call does not place an order.
 */

import { apiFetch, escapeHtml } from "./kit.js";

export const QUESTIONS = Object.freeze([
  { id: "capital_flows", label: "Capital in" },
  { id: "price_action", label: "Price confirms" },
  { id: "catalyst_significance", label: "Catalyst" },
  { id: "business_inflection", label: "Inflection" },
]);
export const STOP_TIERS = Object.freeze([
  { tier: 1, label: "T1 -25%" },
  { tier: 2, label: "T2 -12%" },
  { tier: 3, label: "T3 -12%" },
  { tier: 4, label: "T4 -12%" },
]);
export const CONFIDENCE = Object.freeze(["high", "medium", "low"]);
export const CATALYST_TYPES = Object.freeze([
  "PDUFA",
  "Earnings",
  "Phase 3",
  "Investor day",
  "Price target",
  "Thesis",
  "Other",
]);

const TYPE_LABELS = Object.freeze({
  thesis_hold: "Thesis",
  thesis: "Thesis",
  pdufa: "PDUFA",
  earnings: "Earnings",
  phase3: "Phase 3",
  phase_3: "Phase 3",
  investor_day: "Investor day",
  price_target: "Price target",
  other: "Other",
  trim: "Trim",
  eligibility: "Eligibility",
});

export function humanizeCatalystType(raw) {
  const text = String(raw ?? "").trim();
  if (!text) return "";
  if (/unclassified|unknown|missing/i.test(text)) return "";
  const key = text.toLowerCase().replace(/[\s-]+/g, "_");
  if (TYPE_LABELS[key]) return TYPE_LABELS[key];
  if (CATALYST_TYPES.includes(text)) return text;
  if (!/[_-]/.test(text) && text !== text.toLowerCase()) return text;
  return text
    .replace(/[_-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/\b\w/g, (ch) => ch.toUpperCase())
    .replace(/\bPdufa\b/g, "PDUFA");
}

const TICKER_RE = /^[A-Z][A-Z0-9.-]{0,9}$/;
const ERROR_COPY = Object.freeze({
  Ticker: "Ticker",
  Date: "Date",
  Stop: "Stop",
  Catalyst: "Catalyst",
  Entry: "Entry",
  Note: "Note",
  "Score and confidence": "Score and confidence",
  "Could not log": "Could not log",
});

export function chicagoToday(now = new Date()) {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/Chicago",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(now);
}

export function emptyCallForm(ticker = "") {
  return {
    ticker: String(ticker || "").trim().toUpperCase(),
    date: chicagoToday(),
    entry: "",
    stop_tier: "",
    catalyst_type: "",
    questions: QUESTIONS.map((row) => ({ id: row.id, score: "", confidence: "" })),
    note: "",
    client_token: "",
  };
}

export function formIsUntouched(form) {
  const state = form || emptyCallForm();
  if (String(state.entry || "").trim()) return false;
  if (String(state.note || "").trim()) return false;
  if (String(state.stop_tier || "").trim()) return false;
  if (String(state.catalyst_type || "").trim()) return false;
  return (state.questions || []).every((row) => !row.score && !row.confidence);
}

export function payloadFromCallForm(form) {
  const ticker = String(form.ticker || "").trim().toUpperCase();
  const stop = form.stop_tier === "" || form.stop_tier == null ? null : Number(form.stop_tier);
  return {
    ticker: TICKER_RE.test(ticker) ? ticker : "",
    date: String(form.date || chicagoToday()).slice(0, 10),
    entry: form.entry === "" || form.entry == null ? null : form.entry,
    stop_tier: Number.isInteger(stop) ? stop : null,
    catalyst_type: String(form.catalyst_type || "").trim(),
    questions: (form.questions || []).map((row) => ({
      id: row.id,
      score: row.score === "" || row.score == null ? null : Number(row.score),
      confidence: String(row.confidence || "").trim().toLowerCase() || null,
    })),
    note: String(form.note || ""),
    client_token: String(form.client_token || ""),
  };
}

export function plainCallError(res) {
  const detail = res && res.data && typeof res.data.detail === "string" ? res.data.detail : "";
  const raw = String(detail || (res && res.error) || "").trim();
  if (ERROR_COPY[raw]) return ERROR_COPY[raw];
  if (!raw || raw.startsWith("HTTP ") || raw.includes("_")) return "Could not log";
  return raw;
}

function scoreButtons(qid, selected) {
  return [1, 2, 3, 4, 5]
    .map((n) => {
      const active = Number(selected) === n;
      return `<button type="button" class="chip${active ? " active" : ""}" data-q="${escapeHtml(qid)}" data-score="${n}" aria-pressed="${active ? "true" : "false"}">${n}</button>`;
    })
    .join("");
}

function confidenceSelect(qid, selected) {
  const current = String(selected || "");
  const options = [`<option value="">Conf</option>`]
    .concat(
      CONFIDENCE.map((value) => {
        const label = value[0].toUpperCase() + value.slice(1);
        return `<option value="${value}"${current === value ? " selected" : ""}>${label}</option>`;
      }),
    )
    .join("");
  const label = (QUESTIONS.find((row) => row.id === qid) || {}).label || "Confidence";
  return `<select data-q-conf="${escapeHtml(qid)}" aria-label="${escapeHtml(label)} confidence">${options}</select>`;
}

export function callFormHtml(form, { formId = "discretionaryCallForm" } = {}) {
  const state = form || emptyCallForm();
  const selectedType = humanizeCatalystType(state.catalyst_type) || String(state.catalyst_type || "");
  const types = [`<option value="">Catalyst</option>`]
    .concat(
      CATALYST_TYPES.map(
        (value) => `<option value="${escapeHtml(value)}"${selectedType === value ? " selected" : ""}>${escapeHtml(value)}</option>`,
      ),
    )
    .join("");
  const tiers = STOP_TIERS.map((row) => {
    const active = Number(state.stop_tier) === row.tier;
    return `<button type="button" class="chip${active ? " active" : ""}" data-stop-tier="${row.tier}" aria-pressed="${active ? "true" : "false"}">${escapeHtml(row.label)}</button>`;
  }).join("");
  const rows = QUESTIONS.map((q, index) => {
    const row = (state.questions || [])[index] || { id: q.id, score: "", confidence: "" };
    return `<div class="dcf-q" data-question="${escapeHtml(q.id)}">
      <span class="dcf-q-label">${escapeHtml(q.label)}</span>
      <div class="dcf-scores" role="group" aria-label="${escapeHtml(q.label)} score">${scoreButtons(q.id, row.score)}</div>
      ${confidenceSelect(q.id, row.confidence)}
    </div>`;
  }).join("");
  return `<form id="${escapeHtml(formId)}" class="dcf-form" autocomplete="off">
    <div class="dcf-top">
      <label>Ticker
        <input name="ticker" class="mono" maxlength="10" value="${escapeHtml(state.ticker || "")}" />
      </label>
      <label>Date
        <input name="date" type="date" max="${escapeHtml(chicagoToday())}" value="${escapeHtml(state.date || chicagoToday())}" />
      </label>
      <label>Entry
        <input name="entry" class="mono" inputmode="decimal" placeholder="Next open" value="${escapeHtml(state.entry || "")}" />
      </label>
      <label>Catalyst
        <select name="catalyst_type">${types}</select>
      </label>
    </div>
    <div class="dcf-tiers" role="group" aria-label="Stop">${tiers}</div>
    <div class="dcf-questions">${rows}</div>
    <label class="dcf-note">Note
      <input name="note" maxlength="1000" value="${escapeHtml(state.note || "")}" />
    </label>
    <div class="dcf-actions">
      <span class="dcf-msg" data-dcf-msg></span>
      <button type="submit" class="btn-primary">Log call</button>
    </div>
  </form>`;
}

function readForm(root, state) {
  const form = root.querySelector(".dcf-form");
  if (!form) return state;
  state.ticker = form.elements.ticker?.value || "";
  state.date = form.elements.date?.value || chicagoToday();
  state.entry = form.elements.entry?.value || "";
  state.catalyst_type = form.elements.catalyst_type?.value || "";
  state.note = form.elements.note?.value || "";
  QUESTIONS.forEach((q, index) => {
    const conf = form.querySelector(`[data-q-conf="${q.id}"]`);
    state.questions[index].confidence = conf ? conf.value : state.questions[index].confidence;
  });
  return state;
}

function clearCallFields(state, ticker) {
  const keptDate = state.date || chicagoToday();
  const keptToken = state.client_token;
  Object.assign(state, emptyCallForm(ticker));
  state.date = keptDate;
  state.client_token = keptToken;
}

function setMsg(root, text, kind = "") {
  const el = root.querySelector("[data-dcf-msg]");
  if (!el) return;
  el.textContent = text || "";
  el.className = `dcf-msg ${kind}`.trim();
}

export function mountCallForm(host, { ticker = "", formId = "discretionaryCallForm", onLogged = null } = {}) {
  const root = typeof host === "string" ? document.getElementById(host) : host;
  if (!root) return null;
  const state = emptyCallForm(ticker);
  state.client_token = (crypto.randomUUID && crypto.randomUUID()) || `tok-${Date.now()}`;
  root.innerHTML = callFormHtml(state, { formId });
  root.dataset.dcfBound = "1";

  function paint() {
    const keepToken = state.client_token;
    root.innerHTML = callFormHtml(state, { formId });
    state.client_token = keepToken;
  }

  function applyTicker(next, { forceClear = false } = {}) {
    readForm(root, state);
    const symbol = String(next || "").trim().toUpperCase();
    const current = String(state.ticker || "").trim().toUpperCase();
    if (symbol !== current || forceClear) {
      if (symbol !== current) clearCallFields(state, symbol);
      else state.ticker = symbol;
    }
    paint();
  }

  root.addEventListener("click", (event) => {
    const scoreBtn = event.target.closest("[data-score]");
    if (scoreBtn && root.contains(scoreBtn)) {
      readForm(root, state);
      const qid = scoreBtn.getAttribute("data-q");
      const score = scoreBtn.getAttribute("data-score");
      const row = state.questions.find((item) => item.id === qid);
      if (row) row.score = score;
      paint();
      return;
    }
    const tierBtn = event.target.closest("[data-stop-tier]");
    if (tierBtn && root.contains(tierBtn)) {
      readForm(root, state);
      state.stop_tier = Number(tierBtn.getAttribute("data-stop-tier"));
      paint();
    }
  });

  root.addEventListener("change", (event) => {
    const input = event.target;
    if (!input || input.name !== "ticker" || !root.contains(input)) return;
    applyTicker(input.value);
  });

  root.addEventListener("submit", async (event) => {
    const form = event.target.closest(".dcf-form");
    if (!form || !root.contains(form)) return;
    event.preventDefault();
    readForm(root, state);
    const payload = payloadFromCallForm(state);
    if (!payload.ticker) {
      setMsg(root, "Ticker", "err");
      return;
    }
    if (!payload.catalyst_type) {
      setMsg(root, "Catalyst", "err");
      return;
    }
    if (payload.stop_tier == null) {
      setMsg(root, "Stop", "err");
      return;
    }
    if (payload.date > chicagoToday()) {
      setMsg(root, "Date", "err");
      return;
    }
    if (payload.questions.some((row) => row.score == null || !row.confidence)) {
      setMsg(root, "Score and confidence", "err");
      return;
    }
    setMsg(root, "");
    const submit = form.querySelector("[type=submit]");
    if (submit) submit.disabled = true;
    const res = await apiFetch("/api/catalyst-journal/calls", { method: "POST", body: payload, timeoutMs: 8000 });
    if (submit) submit.disabled = false;
    if (!res.ok) {
      setMsg(root, plainCallError(res), "err");
      return;
    }
    setMsg(root, `Logged ${payload.ticker}`, "ok");
    const keptTicker = state.ticker;
    Object.assign(state, emptyCallForm(keptTicker));
    state.client_token = (crypto.randomUUID && crypto.randomUUID()) || `tok-${Date.now()}`;
    paint();
    setMsg(root, `Logged ${payload.ticker}`, "ok");
    if (typeof onLogged === "function") onLogged(res.data);
  });

  return {
    setTicker(next) {
      applyTicker(next);
    },
    syncIfUntouched(next) {
      readForm(root, state);
      if (!formIsUntouched(state)) return;
      applyTicker(next);
    },
    isUntouched() {
      readForm(root, state);
      return formIsUntouched(state);
    },
    state,
  };
}

export function scorecardHtml(payload) {
  if (!payload || payload.ready !== true || !payload.scorecard) return "";
  const card = payload.scorecard;
  const early = card.label ? `<span class="dcf-early">${escapeHtml(card.label)}</span>` : "";
  const beat = card.beat || {};
  const beatAll = card.beat_all === true ? "Yes" : "No";
  const beatBits = ["spy", "iwm", "rsp"]
    .map((key) => {
      const row = beat[key] || {};
      if (row.mean_excess == null) return "";
      const pct = (Number(row.mean_excess) * 100).toFixed(2);
      const sign = Number(row.mean_excess) > 0 ? "+" : "";
      return `<div class="dcf-kpi"><span>${key.toUpperCase()}</span><strong>${sign}${pct}%</strong></div>`;
    })
    .join("");
  const questions = (card.questions || [])
    .map((row) => {
      if (row.enough === false) return "";
      const rho = row.rank_correlation == null ? "" : Number(row.rank_correlation).toFixed(2);
      if (!rho) return "";
      return `<div class="dcf-kpi"><span>${escapeHtml(row.label || "")}</span><strong>${escapeHtml(rho)}</strong></div>`;
    })
    .join("");
  return `<section class="dcf-scorecard" data-discretionary-scorecard="ready">
    <div class="dcf-score-head"><span>Calls vs benchmarks</span>${early}</div>
    <div class="dcf-kpis"><div class="dcf-kpi"><span>Beat SPY, IWM, RSP</span><strong>${beatAll}</strong></div>${beatBits}</div>
    <div class="dcf-score-head"><span>Predictive value</span></div>
    <div class="dcf-kpis">${questions}</div>
  </section>`;
}

export async function mountScorecard(host) {
  const root = typeof host === "string" ? document.getElementById(host) : host;
  if (!root) return;
  const res = await apiFetch("/api/catalyst-journal/discretionary-scorecard", { timeoutMs: 8000 });
  if (!res.ok || !res.data || res.data.ready !== true) {
    root.innerHTML = "";
    root.hidden = true;
    return;
  }
  root.hidden = false;
  root.innerHTML = scorecardHtml(res.data);
}
