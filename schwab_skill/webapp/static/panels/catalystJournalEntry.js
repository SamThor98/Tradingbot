/**
 * Catalyst journal entry panel. Prefills from the research brief and appends one call.
 * Never places orders.
 */

import { api } from "../modules/api.js";
import { escapeHtml } from "../modules/format.js";
import {
  confidenceToggleHtml,
  emptyJournalForm,
  feedbackHtml,
  formFromPrefill,
  journalShellHtml,
  normalizeJournalTicker,
  payloadFromForm,
  pillarCardsHtml,
  recentEntriesHtml,
  suggestedStopPrice,
  tierWarningHtml,
} from "../modules/catalystJournalEntry.js";

let bound = false;
let formState = emptyJournalForm();
let pillarLabels = {};
let pillar4Inflection = null;

function section() {
  return document.getElementById("catalystJournalEntrySection");
}

function $(id) {
  return document.getElementById(id);
}

function setFeedback(kind, message) {
  const host = $("catalystJournalFeedback");
  if (host) host.innerHTML = feedbackHtml(kind, message);
}

function readFormFromDom() {
  formState.ticker = $("catalystJournalTicker")?.value || "";
  formState.catalyst = $("catalystJournalCatalyst")?.value || "";
  formState.catalyst_tier = $("catalystJournalTier")?.value || "";
  formState.entry_price = $("catalystJournalEntry")?.value || "";
  formState.stop_price = $("catalystJournalStop")?.value || "";
  formState.target_price = $("catalystJournalTarget")?.value || "";
  formState.trim_date = $("catalystJournalTrim")?.value || "";
  formState.notes = $("catalystJournalNotes")?.value || "";
  formState.pillars = (formState.pillars || []).map((row) => {
    const scoreEl = document.querySelector(`[data-pillar-score="${row.id}"]`);
    const passEl = document.querySelector(`[data-pillar-pass="${row.id}"]`);
    return {
      id: row.id,
      score: scoreEl ? scoreEl.value : row.score,
      passed: passEl ? Boolean(passEl.checked) : Boolean(row.passed),
      evidence: row.evidence,
    };
  });
  return formState;
}

function paintForm() {
  const ticker = $("catalystJournalTicker");
  if (ticker) ticker.value = formState.ticker || "";
  const catalyst = $("catalystJournalCatalyst");
  if (catalyst) catalyst.value = formState.catalyst || "";
  const tier = $("catalystJournalTier");
  if (tier) tier.value = formState.catalyst_tier || "";
  const warning = $("catalystJournalTierWarning");
  if (warning) warning.innerHTML = tierWarningHtml(formState.catalyst_tier);
  const pillars = $("catalystJournalPillars");
  if (pillars) pillars.innerHTML = pillarCardsHtml(formState.pillars, pillarLabels, pillar4Inflection);
  const confidence = $("catalystJournalConfidence");
  if (confidence) confidence.innerHTML = confidenceToggleHtml(formState.sam_confidence);
  const entry = $("catalystJournalEntry");
  if (entry) entry.value = formState.entry_price || "";
  const stop = $("catalystJournalStop");
  if (stop) stop.value = formState.stop_price || "";
  const target = $("catalystJournalTarget");
  if (target) target.value = formState.target_price || "";
  const trim = $("catalystJournalTrim");
  if (trim) trim.value = formState.trim_date || "";
  const notes = $("catalystJournalNotes");
  if (notes) notes.value = formState.notes || "";
}

async function loadRecent() {
  const host = $("catalystJournalRecent");
  if (!host) return;
  const out = await api.get("/api/catalyst-journal/entries?limit=20");
  if (!out.ok) {
    host.innerHTML = `<p class="muted">${escapeHtml(out.user_message || out.error || "Recent calls unavailable.")}</p>`;
    return;
  }
  if (out.data?.pillar_labels || out.data?.pillar_4_label) {
    pillarLabels = {
      ...(out.data.pillar_labels || {}),
      pillar_4_label: out.data.pillar_4_label || out.data.pillar_labels?.pillar_4 || "",
    };
  }
  host.innerHTML = recentEntriesHtml(out.data?.entries || []);
  paintHeading();
  paintForm();
}

function paintHeading() {
  const heading = section()?.querySelector("h2");
  if (!heading) return;
  const label = String(pillarLabels.pillar_4_label || pillarLabels.pillar_4 || "").trim();
  heading.textContent = label ? `Log a catalyst call · Pillar 4: ${label}` : "Log a catalyst call";
}

export async function prefillJournalFromBrief(ticker, catalyst) {
  const symbol = normalizeJournalTicker(ticker);
  if (!symbol) {
    setFeedback("error", "Enter a valid US ticker.");
    return;
  }
  setFeedback("", `Prefilling ${symbol} from the research brief…`);
  const query = catalyst ? `?catalyst=${encodeURIComponent(catalyst)}` : "";
  const out = await api.get(`/api/catalyst-journal/prefill/${encodeURIComponent(symbol)}${query}`);
  if (!out.ok) {
    setFeedback("error", out.user_message || out.error || "Prefill unavailable.");
    return;
  }
  const prefill = out.data || {};
  const next = formFromPrefill(prefill);
  next.sam_confidence = formState.sam_confidence;
  next.notes = formState.notes;
  next.target_price = formState.target_price;
  next.trim_date = formState.trim_date;
  formState = next;
  pillarLabels = {
    ...(prefill.pillar_labels || {}),
    pillar_4_label: prefill.pillar_4_label || prefill.pillar_labels?.pillar_4 || "",
  };
  pillar4Inflection = prefill.pillar4_inflection || null;
  paintHeading();
  paintForm();
  setFeedback("ok", `Prefilled ${symbol} from the cached brief.`);
}

async function submitCall(event) {
  event.preventDefault();
  readFormFromDom();
  const payload = payloadFromForm(formState);
  if (!payload.ticker) {
    setFeedback("error", "Enter a valid US ticker.");
    return;
  }
  setFeedback("", "Logging call…");
  const out = await api.post("/api/catalyst-journal/entries", payload);
  if (!out.ok) {
    setFeedback("error", out.user_message || out.error || "Could not log the call.");
    return;
  }
  const saved = out.data?.entry || out.data || {};
  setFeedback("ok", `Logged ${saved.ticker || payload.ticker} at ${saved.logged_at || "now"}.`);
  await loadRecent();
}

function onClick(event) {
  const confidence = event.target.closest("[data-confidence]");
  if (confidence) {
    formState.sam_confidence = confidence.getAttribute("data-confidence") || "";
    const host = $("catalystJournalConfidence");
    if (host) host.innerHTML = confidenceToggleHtml(formState.sam_confidence);
    return;
  }
  if (event.target.closest("#catalystJournalPrefill")) {
    const ticker = $("catalystJournalTicker")?.value || "";
    const catalyst = $("catalystJournalCatalyst")?.value || "";
    void prefillJournalFromBrief(ticker, catalyst);
    return;
  }
  if (event.target.closest("#catalystJournalStopHelper")) {
    readFormFromDom();
    const stop = suggestedStopPrice(formState.entry_price);
    formState.stop_price = stop;
    const input = $("catalystJournalStop");
    if (input) input.value = stop;
  }
}

function onTierChange() {
  formState.catalyst_tier = $("catalystJournalTier")?.value || "";
  const warning = $("catalystJournalTierWarning");
  if (warning) warning.innerHTML = tierWarningHtml(formState.catalyst_tier);
}

export function bindCatalystJournalEntry() {
  const root = section();
  if (!root || bound) return;
  bound = true;
  root.innerHTML = journalShellHtml(pillarLabels, pillar4Inflection);
  root.addEventListener("click", onClick);
  root.querySelector("#catalystJournalForm")?.addEventListener("submit", (event) => {
    void submitCall(event);
  });
  root.querySelector("#catalystJournalTier")?.addEventListener("change", onTierChange);
  root.querySelector("#catalystJournalTicker")?.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    const ticker = $("catalystJournalTicker")?.value || "";
    const catalyst = $("catalystJournalCatalyst")?.value || "";
    void prefillJournalFromBrief(ticker, catalyst);
  });
}

export async function refreshCatalystJournalEntry() {
  bindCatalystJournalEntry();
  if (!section()) return;
  await loadRecent();
}

export function bootCatalystJournalEntry() {
  if (!section()) return;
  bindCatalystJournalEntry();
  void refreshCatalystJournalEntry();
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootCatalystJournalEntry);
  } else {
    bootCatalystJournalEntry();
  }
}
