/**
 * Read-only forward paper record for the locked three-minds book.
 */

import { api } from "../modules/api.js";
import { escapeHtml } from "../modules/format.js";

function fmtR(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return Number(value).toFixed(2);
}

function rowsHtml(rows, cols) {
  if (!rows.length) return `<p class="muted">None yet.</p>`;
  const head = cols.map((col) => `<th>${col.label}</th>`).join("");
  const body = rows
    .slice(0, 12)
    .map((row) => `<tr>${cols.map((col) => `<td>${escapeHtml(row[col.key] ?? "—")}</td>`).join("")}</tr>`)
    .join("");
  return `<table class="data-table"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
}

export async function refreshThreeMindsPaper() {
  const host = document.getElementById("threeMindsPaperBody");
  const section = document.getElementById("threeMindsPaperSection");
  if (!host) return;
  host.innerHTML = `<p class="muted">Loading the forward paper record.</p>`;
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get("/api/three-minds-paper");
  if (!envelope?.ok) {
    host.innerHTML = `<p class="muted">${escapeHtml(envelope?.error || "Paper record unavailable.")}</p>`;
    if (section) section.setAttribute("data-state", "error");
    return;
  }
  const data = envelope.data || {};
  const waiting = data.status !== "recording";
  host.innerHTML = `
    <p class="muted">${escapeHtml(data.reason || "Locked rules. Paper only. No orders.")}</p>
    <div class="today-summary-grid">
      <div class="today-summary-kpi"><span class="today-summary-label">Closed trades</span><strong>${escapeHtml(data.n_closed ?? "—")}</strong></div>
      <div class="today-summary-kpi"><span class="today-summary-label">Avg R</span><strong>${fmtR(data.expectancy_r)}</strong></div>
      <div class="today-summary-kpi"><span class="today-summary-label">Profit factor</span><strong>${fmtR(data.profit_factor)}</strong></div>
      <div class="today-summary-kpi"><span class="today-summary-label">Last bar</span><strong>${escapeHtml(data.last_bar || "—")}</strong></div>
    </div>
    <p class="muted">Forward start ${escapeHtml(data.forward_start || "—")}. ${waiting ? "No forward session recorded yet." : `${escapeHtml(data.signals ?? "—")} signals.`}</p>
    <h3>Open paper positions</h3>
    ${rowsHtml(data.open_positions || [], [
      { key: "symbol", label: "Ticker" },
      { key: "entry_date", label: "Entry" },
      { key: "r", label: "R" },
    ])}
    <h3>Closed paper trades</h3>
    ${rowsHtml(data.trades || [], [
      { key: "symbol", label: "Ticker" },
      { key: "exit_date", label: "Exit" },
      { key: "r", label: "R" },
      { key: "kind", label: "Exit" },
    ])}
  `;
  if (section) section.setAttribute("data-state", waiting ? "empty" : "ready");
}
