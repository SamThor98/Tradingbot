/**
 * TradingBot OS operator tools: journal, risk check, data health, drift.
 * Advisory only. Does not place orders.
 */

import { api } from "../modules/api.js";
import { escapeHtml, safeHttpUrl } from "../modules/format.js";
import { tickerHubAnchor } from "../modules/tickerHub.js";

const $ = (id) => document.getElementById(id);

let bound = false;

function pending(value, fallback = "Pending") {
  if (value === null || value === undefined || value === "") return fallback;
  return String(value);
}

function renderHealth(data) {
  const banner = $("osDataHealth");
  const levelEl = $("osHealthLevel");
  const detail = $("osHealthDetail");
  if (!banner || !data) return;
  const level = data.level || "unknown";
  banner.dataset.level = level;
  if (levelEl) levelEl.textContent = level && level !== "unknown" ? `Health: ${level}` : "";
  const auth = data.auth || {};
  const bars = data.bars || {};
  const refresh = data.last_successful_market_refresh_at || "Pending";
  const reauth = safeHttpUrl(data.reauth_url) || "https://127.0.0.1:8182/api/oauth/schwab/market/start";
  if (detail) {
    detail.innerHTML = [
      `Last market refresh: ${escapeHtml(refresh)}`,
      `Bars: ${escapeHtml(bars.label || "Pending")}`,
      auth.status ? `Schwab market auth: ${escapeHtml(auth.status)}` : "",
      auth.usable ? "" : `<a href="${escapeHtml(reauth)}">Reconnect market data</a>`,
    ]
      .filter(Boolean)
      .join(" · ");
  }
}

function journalRow(entry) {
  const wrap = document.createElement("div");
  wrap.className = "os-journal-row";
  wrap.innerHTML = `
    <strong>${tickerHubAnchor(entry.ticker, entry.ticker || "")}</strong>
    · ${escapeHtml(entry.decision || "")}
    · ${escapeHtml(entry.decision_date || "")}
    <div class="os-muted">${escapeHtml(entry.catalyst_type || "—")} — ${escapeHtml(entry.reason || "")}</div>
    <div>10d ${escapeHtml(pending(entry.ret_10d_display))} · 30d ${escapeHtml(pending(entry.ret_30d_display))} · below 10w SMA ${escapeHtml(pending(entry.below_10w_sma_display))}</div>
  `;
  return wrap;
}

async function loadJournal() {
  const status = $("osJournalStatus");
  const list = $("osJournalList");
  const out = await api.get("/api/os/journal");
  if (!out.ok) {
    if (status) status.textContent = out.error || "Journal unavailable.";
    return;
  }
  const entries = (out.data || {}).entries || [];
  if (status) status.textContent = entries.length ? `${entries.length} decision(s)` : "No decisions yet.";
  if (!list) return;
  list.innerHTML = "";
  entries.slice(0, 12).forEach((entry) => list.appendChild(journalRow(entry)));
}

async function submitJournal(decision) {
  const ticker = $("osJournalTicker")?.value || "";
  const reason = $("osJournalReason")?.value || "";
  const catalyst = $("osJournalCatalyst")?.value || "";
  const entry = $("osJournalEntry")?.value || "";
  const status = $("osJournalStatus");
  const body = {
    ticker,
    decision,
    reason,
    catalyst_type: catalyst,
  };
  if (entry) body.entry_price = Number(entry);
  const out = await api.post("/api/os/journal", body);
  if (!out.ok) {
    if (status) status.textContent = out.error || "Could not save decision.";
    return;
  }
  if ($("osJournalTicker")) $("osJournalTicker").value = "";
  if ($("osJournalReason")) $("osJournalReason").value = "";
  if ($("osJournalCatalyst")) $("osJournalCatalyst").value = "";
  if ($("osJournalEntry")) $("osJournalEntry").value = "";
  await loadJournal();
}

function metricRows(rows) {
  return rows.map(([k, v]) => `<div><dt>${escapeHtml(k)}</dt><dd>${escapeHtml(String(v))}</dd></div>`).join("");
}

async function runRiskCheck(event) {
  event.preventDefault();
  const ticker = $("osRiskTicker")?.value || "";
  const slots = $("osRiskSlots")?.value || "5";
  const gap = $("osRiskGap")?.value || "";
  const status = $("osRiskStatus");
  const metrics = $("osRiskMetrics");
  const query = new URLSearchParams({ ticker, slots });
  if (gap) query.set("gap_pct", gap);
  const out = await api.get(`/api/os/risk-check?${query.toString()}`);
  if (!out.ok) {
    if (status) status.textContent = out.error || "Risk check unavailable.";
    if (metrics) metrics.innerHTML = "";
    return;
  }
  const data = out.data || {};
  const book = data.book || {};
  const overlap = data.overlap || {};
  const wide = data.wide_gap || {};
  const gapDd = data.gap_drawdown || {};
  const openRisk = data.open_risk || {};
  if (status) {
    status.textContent = book.available
      ? `Snapshot ${book.as_of || ""} · ${book.open_positions || 0} open name(s)`
      : book.reason || "No local portfolio snapshot yet.";
  }
  if (metrics) {
    metrics.innerHTML = metricRows([
      ["Open slots", `${openRisk.slots_used ?? "—"} / ${openRisk.slots ?? "—"}`],
      ["Slot weight", `${openRisk.slot_weight_pct ?? "—"}%`],
      ["Theme / sector overlap", overlap.has_overlap ? "yes" : "no"],
      ["Wide-gap risk", wide.display || "Pending"],
      ["2.0% cap", wide.ok === null || wide.ok === undefined ? "Pending" : wide.ok ? "inside cap" : "over cap"],
      ["Gap-down DD", gapDd.display || "Pending"],
      ["30% pain limit", gapDd.ok === null || gapDd.ok === undefined ? "Pending" : gapDd.ok ? "inside limit" : "through limit"],
    ]);
  }
}

async function loadHealth() {
  const out = await api.get("/api/os/data-health");
  if (!out.ok) {
    const detail = $("osHealthDetail");
    if (detail) detail.textContent = out.error || "Data health unavailable.";
    return;
  }
  renderHealth(out.data || {});
}

async function loadDrift() {
  const why = $("osDriftWhy");
  const next = $("osDriftNext");
  const metrics = $("osDriftMetrics");
  const card = $("osDrift");
  const out = await api.get("/api/os/drift");
  if (!out.ok) {
    if (why) why.textContent = out.error || "Drift monitor unavailable.";
    return;
  }
  const data = out.data || {};
  if (card) card.dataset.level = data.status || "insufficient";
  if (why) why.textContent = data.why || "—";
  if (next) next.textContent = data.next_step || "—";
  if (metrics) {
    metrics.innerHTML = metricRows([
      ["Status", data.status || "insufficient"],
      ["Drawdown", data.drawdown_display || "Pending"],
      ["Cumulative R", data.cumulative_r_display || "Pending"],
      ["Forward trades", data.n_trades ?? 0],
    ]);
  }
}

export function bindOsTools() {
  if (bound) return;
  if (!$("osJournalForm") && !$("osRiskForm")) return;
  bound = true;
  $("osJournalForm")?.addEventListener("submit", (event) => {
    event.preventDefault();
    submitJournal("took").catch((err) => {
      const status = $("osJournalStatus");
      if (status) status.textContent = err.message;
    });
  });
  $("osJournalPassed")?.addEventListener("click", () => {
    submitJournal("passed").catch((err) => {
      const status = $("osJournalStatus");
      if (status) status.textContent = err.message;
    });
  });
  $("osRiskForm")?.addEventListener("submit", (event) => {
    runRiskCheck(event).catch((err) => {
      const status = $("osRiskStatus");
      if (status) status.textContent = err.message;
    });
  });
}

export async function refreshOsTools() {
  if (!$("osHome")) return;
  bindOsTools();
  await Promise.all([loadHealth(), loadJournal(), loadDrift()]);
}
