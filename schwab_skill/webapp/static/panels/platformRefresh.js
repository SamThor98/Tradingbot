/**
 * Read-only refresh-status panel. Missing manifests stay "No data yet".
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
    return `<p class="muted" role="status">${escapeHtml(envelope?.error || "No data yet")}</p>`;
  }
  const data = envelope.data || {};
  if (data.available === false) {
    return `<p class="muted" role="status">No data yet. ${escapeHtml(data.reason || "Refresh manifest is missing.")}</p>`;
  }
  const streams = data.streams && typeof data.streams === "object" ? data.streams : {};
  const rows = Object.entries(streams)
    .map(([name, row]) => {
      const item = row && typeof row === "object" ? row : {};
      return `<tr><th scope="row">${escapeHtml(name)}</th><td>${escapeHtml(item.status || "unknown")}</td><td>${escapeHtml(item.as_of || item.generated_at || "No data yet")}</td><td>${escapeHtml(item.reason || "—")}</td></tr>`;
    })
    .join("");
  return `
    <p class="muted">Generated ${escapeHtml(data.generated_at || "Unknown")}. Cost $${escapeHtml(data.cost_usd ?? 0)}.</p>
    <table class="ticker-hub-table">
      <caption class="visually-hidden">Platform stream refresh status</caption>
      <thead><tr><th>Stream</th><th>Status</th><th>As of</th><th>Reason</th></tr></thead>
      <tbody>${rows || `<tr><td colspan="4">No data yet</td></tr>`}</tbody>
    </table>`;
}

export async function refreshPlatformRefreshStatus() {
  const status = document.getElementById("platformRefreshStatus");
  const body = document.getElementById("platformRefreshBody");
  if (!body) return;
  if (status) status.textContent = "Checking refresh manifest…";
  const envelope = await api.get("/api/platform/refresh/status", { timeoutMs: 15000 });
  body.innerHTML = refreshStatusHtml(envelope);
  if (status) {
    status.textContent = envelope?.ok
      ? envelope.data?.available === false
        ? "No data yet"
        : "Refresh status loaded."
      : envelope?.error || "No data yet";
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
