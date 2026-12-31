/**
 * Data Streams & Freshness panel. Read-only. Does not fetch vendor data.
 *
 * Shows every platform stream, how fresh it is, universe coverage,
 * point-in-time safety, $0 cost, and which features depend on it.
 */

import { api } from "../modules/api.js";
import { buildOperatorAlertHtml } from "../modules/asyncState.js";
import { escapeHtml, safeText } from "../modules/format.js";

export const DATA_STREAMS_HEALTH_CSS_HREF = "/static/dataStreamsHealth.css";
export const DATA_STREAMS_HEALTH_PATH = "/api/platform/data-health";
const HOST_ID = "dataStreamsHealth";
const BODY_ID = "dataStreamsHealthBody";

const STATUS_LABEL = {
  live: "Live",
  stale: "Stale",
  uncached: "Uncached",
  fail_closed: "Fail closed",
};

const FILTERS = [
  { id: "all", label: "All" },
  { id: "live", label: "Live" },
  { id: "stale", label: "Stale" },
  { id: "uncached", label: "Uncached" },
  { id: "fail_closed", label: "Fail closed" },
];

let bound = false;
let currentFilter = "all";
let latestPayload = null;

function statusLabel(status) {
  return STATUS_LABEL[status] || safeText(status);
}

function completenessPercent(summary) {
  const total = Number(summary?.total) || 0;
  const live = Number(summary?.live) || 0;
  if (!total) return 0;
  return Math.round((live / total) * 100);
}

export function filterStreams(streams, filterId) {
  const rows = Array.isArray(streams) ? streams : [];
  if (!filterId || filterId === "all") return rows;
  return rows.filter((row) => row && row.status === filterId);
}

function badge(text, kind) {
  return `<span class="dsh-badge" data-kind="${escapeHtml(kind)}">${escapeHtml(text)}</span>`;
}

function streamRow(row) {
  const status = safeText(row.status);
  const feeds = Array.isArray(row.feeds) ? row.feeds.map((item) => safeText(item)).join(", ") : "—";
  const pit = row.pit_safe ? "PIT safe" : "Not PIT";
  return `<tr data-stream="${escapeHtml(safeText(row.id))}" data-status="${escapeHtml(status)}">
    <th scope="row">
      <strong>${escapeHtml(safeText(row.name))}</strong>
      <div class="dsh-muted">${escapeHtml(safeText(row.category))}</div>
    </th>
    <td><span class="dsh-status" data-status="${escapeHtml(status)}">${escapeHtml(statusLabel(status))}</span></td>
    <td class="dsh-nums">${escapeHtml(safeText(row.as_of))}</td>
    <td class="dsh-nums">${escapeHtml(String(row.coverage_count ?? 0))}</td>
    <td>${badge(pit, row.pit_safe ? "pit" : "warn")} ${badge("$0", "cost")}</td>
    <td>${escapeHtml(feeds)}</td>
    <td>
      <p>${escapeHtml(safeText(row.why_it_matters))}</p>
      <p class="dsh-muted">${escapeHtml(safeText(row.next_action))}</p>
    </td>
  </tr>`;
}

function streamCard(row) {
  const status = safeText(row.status);
  const feeds = Array.isArray(row.feeds) ? row.feeds.map((item) => safeText(item)).join(", ") : "—";
  return `<article class="dsh-card" data-stream="${escapeHtml(safeText(row.id))}" data-status="${escapeHtml(status)}">
    <header>
      <h3>${escapeHtml(safeText(row.name))}</h3>
      <span class="dsh-status" data-status="${escapeHtml(status)}">${escapeHtml(statusLabel(status))}</span>
    </header>
    <p class="dsh-muted">${escapeHtml(safeText(row.category))} · as of ${escapeHtml(safeText(row.as_of))} · coverage ${escapeHtml(String(row.coverage_count ?? 0))}</p>
    <p>${badge(row.pit_safe ? "PIT safe" : "Not PIT", row.pit_safe ? "pit" : "warn")} ${badge("$0", "cost")}</p>
    <p><strong>Feeds:</strong> ${escapeHtml(feeds)}</p>
    <p>${escapeHtml(safeText(row.why_it_matters))}</p>
    <p class="dsh-muted">${escapeHtml(safeText(row.next_action))}</p>
  </article>`;
}

export function renderDataStreamsHealthHtml(payload, filterId = "all") {
  const data = payload && typeof payload === "object" ? payload : {};
  const streams = Array.isArray(data.streams) ? data.streams : [];
  if (!streams.length) {
    return buildOperatorAlertHtml({
      tone: "neutral",
      headline: "No data streams to show.",
      detail: "The completeness inspector returned an empty list.",
    });
  }
  const summary = data.summary || {};
  const visible = filterStreams(streams, filterId);
  const pct = completenessPercent(summary);
  const pills = FILTERS.map((item) => {
    const pressed = item.id === filterId ? "true" : "false";
    return `<button type="button" class="dsh-pill" data-dsh-filter="${escapeHtml(item.id)}" aria-pressed="${pressed}">${escapeHtml(item.label)}</button>`;
  }).join("");
  const rows = visible.map(streamRow).join("");
  const cards = visible.map(streamCard).join("");
  const emptyFilter = visible.length
    ? ""
    : `<p class="dsh-empty" role="status">No streams match this filter.</p>`;
  return `<div class="dsh-toolbar">
      <div class="dsh-pills" role="toolbar" aria-label="Filter streams by status">${pills}</div>
      <p class="dsh-summary" id="dataStreamsHealthSummary">
        ${escapeHtml(String(summary.live ?? 0))} live ·
        ${escapeHtml(String(summary.stale ?? 0))} stale ·
        ${escapeHtml(String(summary.uncached ?? 0))} uncached ·
        ${escapeHtml(String(summary.fail_closed ?? 0))} fail closed
      </p>
    </div>
    <div class="dsh-progress-wrap">
      <label for="dataStreamsHealthProgress">Completeness</label>
      <progress id="dataStreamsHealthProgress" max="100" value="${pct}">${pct}%</progress>
      <span class="dsh-nums">${pct}% live</span>
    </div>
    <p class="dsh-help">${escapeHtml(safeText(data.help))}</p>
    ${emptyFilter}
    <div class="dsh-table-wrap">
      <table class="dsh-table">
        <caption>Platform data streams, freshness, coverage, and dependent features</caption>
        <thead>
          <tr>
            <th scope="col">Stream</th>
            <th scope="col">Status</th>
            <th scope="col">As of</th>
            <th scope="col">Coverage</th>
            <th scope="col">Trust</th>
            <th scope="col">Feeds</th>
            <th scope="col">Why it matters / next action</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    <div class="dsh-cards">${cards}</div>`;
}

function ensureCss() {
  if (typeof document === "undefined") return;
  if (document.querySelector('link[data-data-streams-health-css="1"]')) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = DATA_STREAMS_HEALTH_CSS_HREF;
  link.setAttribute("data-data-streams-health-css", "1");
  document.head?.appendChild(link);
}

function paint(payload, filterId) {
  const body = document.getElementById(BODY_ID);
  if (!body) return;
  body.setAttribute("data-async-state", "success");
  body.innerHTML = renderDataStreamsHealthHtml(payload, filterId);
}

export async function refreshDataStreamsHealth() {
  const body = document.getElementById(BODY_ID);
  if (!body) return;
  body.setAttribute("data-async-state", "loading");
  body.innerHTML = `<p class="dsh-muted" role="status">Reading local data-stream caches…</p>`;
  const out = await api.get(DATA_STREAMS_HEALTH_PATH);
  if (!out?.ok) {
    body.setAttribute("data-async-state", "error");
    body.innerHTML = buildOperatorAlertHtml({
      headline: "Data streams did not load.",
      detail: safeText(out?.error || out?.user_message || "Request failed."),
      retry: true,
      retryAttr: "data-dsh-retry",
    });
    return;
  }
  latestPayload = out.data || {};
  const streams = Array.isArray(latestPayload.streams) ? latestPayload.streams : [];
  if (!streams.length) {
    body.setAttribute("data-async-state", "empty");
    body.innerHTML = renderDataStreamsHealthHtml(latestPayload, currentFilter);
    return;
  }
  paint(latestPayload, currentFilter);
}

export function mountDataStreamsHealth() {
  if (typeof document === "undefined") return;
  const host = document.getElementById(HOST_ID);
  if (!host) return;
  ensureCss();
  if (!document.getElementById(BODY_ID)) {
    host.insertAdjacentHTML(
      "beforeend",
      `<div id="${BODY_ID}" class="dsh-body" aria-live="polite"></div>`,
    );
  }
  if (!bound) {
    bound = true;
    host.addEventListener("click", (event) => {
      const target = event.target;
      if (!target || !target.closest) return;
      const retry = target.closest("[data-dsh-retry]");
      if (retry) {
        void refreshDataStreamsHealth();
        return;
      }
      const pill = target.closest("[data-dsh-filter]");
      if (pill) {
        currentFilter = pill.getAttribute("data-dsh-filter") || "all";
        if (latestPayload) paint(latestPayload, currentFilter);
      }
    });
  }
  void refreshDataStreamsHealth();
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mountDataStreamsHealth);
  } else {
    mountDataStreamsHealth();
  }
}
