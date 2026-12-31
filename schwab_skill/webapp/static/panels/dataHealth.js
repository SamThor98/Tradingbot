/**
 * Research data-stream health. Read-only.
 *
 * Shows last refresh, row counts, cadence staleness, last error, and next run.
 */

import { buildOperatorAlertHtml } from "../modules/asyncState.js";
import { escapeHtml, safeText } from "../modules/format.js";

const BODY_ID = "dataHealthBody";
const SUMMARY_ID = "dataHealthSummary";

const FRESHNESS_LABEL = {
  fresh: "Current",
  aging: "Aging",
  stale: "Stale",
  no_data: "No data yet",
  error: "Error",
};

function formatWhen(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return safeText(value);
  const formatted = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/Chicago",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
  return `${formatted} CT`;
}

function formatCount(value) {
  if (value === null || value === undefined || value === "") return "—";
  const num = Number(value);
  if (!Number.isFinite(num)) return safeText(value);
  return String(num);
}

/**
 * @param {object} payload API data object
 * @returns {string}
 */
export function renderDataHealthHtml(payload) {
  const data = payload && typeof payload === "object" ? payload : {};
  const streams = Array.isArray(data.streams) ? data.streams : [];
  if (!streams.length) {
    return buildOperatorAlertHtml({
      tone: "neutral",
      headline: "No data streams to show.",
      detail: "The health list was empty.",
    });
  }
  const rows = streams
    .map((row) => {
      const tone = safeText(row.tone || "neutral");
      const freshness = FRESHNESS_LABEL[row.freshness] || safeText(row.freshness);
      const enabled =
        row.enabled === true ? "On" : row.enabled === false ? "Off" : "Existing";
      return `<tr data-stream="${escapeHtml(safeText(row.id))}" data-freshness="${escapeHtml(safeText(row.freshness))}">
        <td><strong>${escapeHtml(safeText(row.label))}</strong><div class="muted">${escapeHtml(safeText(row.expected || ""))}</div></td>
        <td class="mono-nums">${escapeHtml(formatWhen(row.last_refresh))}</td>
        <td class="mono-nums">${escapeHtml(formatCount(row.row_count))}</td>
        <td data-tone="${escapeHtml(tone)}">${escapeHtml(freshness)}</td>
        <td>${escapeHtml(safeText(row.last_error || "—"))}</td>
        <td class="mono-nums">${escapeHtml(formatWhen(row.next_run))}</td>
        <td>${escapeHtml(enabled)}</td>
      </tr>`;
    })
    .join("");
  return `<div class="table-wrap"><table class="data-health-table">
    <thead><tr><th>Stream</th><th>Last refresh</th><th>Rows</th><th>Cadence</th><th>Last error</th><th>Next run</th><th>Job</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>`;
}

function paintSummary(data) {
  const el = document.getElementById(SUMMARY_ID);
  if (!el) return;
  const counts = data.counts && typeof data.counts === "object" ? data.counts : {};
  const parts = [
    `${Number(counts.fresh) || 0} current`,
    `${Number(counts.aging) || 0} aging`,
    `${Number(counts.stale) || 0} stale`,
    `${Number(counts.no_data) || 0} no data yet`,
    `${Number(counts.error) || 0} error`,
  ];
  el.textContent = [parts.join(" · "), data.note].filter(Boolean).join(" ");
}

export async function refreshDataHealth() {
  const body = document.getElementById(BODY_ID);
  if (!body) return;
  const prior = body.getAttribute("data-state");
  if (prior === "success" || prior === "empty") {
    body.setAttribute("data-refreshing", "true");
  } else {
    body.setAttribute("data-state", "loading");
    body.innerHTML = "<p class=\"muted\">Reading data-stream health…</p>";
  }
  const { api } = await import("../modules/api.js");
  const out = await api.get("/api/data/health");
  body.removeAttribute("data-refreshing");
  if (!out?.ok) {
    body.setAttribute("data-state", "error");
    body.innerHTML = buildOperatorAlertHtml({
      headline: "Data health did not load.",
      detail: safeText(out?.error || "Request failed."),
      retry: true,
      retryAttr: "data-data-health-retry",
    });
    return;
  }
  const data = out.data || {};
  paintSummary(data);
  const streams = Array.isArray(data.streams) ? data.streams : [];
  body.setAttribute("data-state", streams.length ? "success" : "empty");
  body.innerHTML = renderDataHealthHtml(data);
}

export function mountDataHealth() {
  const refresh = document.getElementById("dataHealthRefresh");
  if (refresh && refresh.dataset.bound !== "true") {
    refresh.dataset.bound = "true";
    refresh.addEventListener("click", () => {
      void refreshDataHealth();
    });
  }
  const body = document.getElementById(BODY_ID);
  if (body && body.dataset.bound !== "true") {
    body.dataset.bound = "true";
    body.addEventListener("click", (event) => {
      const target = event.target;
      if (target && target.closest && target.closest("[data-data-health-retry]")) {
        void refreshDataHealth();
      }
    });
  }
  if (document.body.classList.contains("ui-screen-diagnostics")) {
    void refreshDataHealth();
  }
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mountDataHealth);
  } else {
    mountDataHealth();
  }
}
