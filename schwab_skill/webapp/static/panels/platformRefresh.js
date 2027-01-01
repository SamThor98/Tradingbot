/**
 * Read-only refresh-status panel.
 */

import { api } from "../modules/api.js";

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function refreshStatusHtml(envelope) {
  if (!envelope || envelope.ok !== true) {
    return `<p class="muted" role="status">${escapeHtml(envelope?.error || "")}</p>`;
  }
  const data = envelope.data || {};
  if (data.available === false) {
    return `<p class="muted" role="status"></p>`;
  }
  const streams = data.streams && typeof data.streams === "object" ? data.streams : {};
  const rows = Object.entries(streams)
    .map(([name, row]) => {
      const item = row && typeof row === "object" ? row : {};
      const status = item.status ? String(item.status).replace(/_/g, " ") : "";
      const reason = item.reason || "";
      return `<tr><th scope="row">${escapeHtml(name)}</th><td>${escapeHtml(status)}</td><td>${escapeHtml(reason)}</td></tr>`;
    })
    .join("");
  return `
    <p class="muted">Cost $${escapeHtml(data.cost_usd ?? 0)}.</p>
    <table class="ticker-hub-table">
      <caption class="visually-hidden">Platform stream refresh status</caption>
      <thead><tr><th>Stream</th><th>Status</th><th>Reason</th></tr></thead>
      <tbody>${rows || `<tr><td colspan="3">—</td></tr>`}</tbody>
    </table>`;
}

export async function refreshPlatformRefreshStatus() {
  const status = document.getElementById("platformRefreshStatus");
  const body = document.getElementById("platformRefreshBody");
  if (!body) return;
  if (status) status.textContent = "Checking refresh.";
  const envelope = await api.get("/api/platform/refresh/status", { timeoutMs: 15000 });
  body.innerHTML = refreshStatusHtml(envelope);
  if (status) {
    status.textContent = envelope?.ok
      ? envelope.data?.available === false
        ? ""
        : "Refresh status loaded."
      : envelope?.error || "";
  }
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => {
      void refreshPlatformRefreshStatus();
    });
  } else {
    void refreshPlatformRefreshStatus();
  }
}
