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
const KPI_ID = "dataStreamsHealthKpiStrip";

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

const SEC_STREAM_IDS = new Set(["filing_intel", "xbrl_fundamentals", "form4_insiders", "form13f_holdings"]);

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

function secCoveragePercent(streams) {
  const secRows = (Array.isArray(streams) ? streams : []).filter((r) => SEC_STREAM_IDS.has(r?.id));
  if (!secRows.length) return 0;
  const live = secRows.filter((r) => r.status === "live").length;
  return Math.round((live / secRows.length) * 100);
}

function filingIntelAnalyzed(streams) {
  const row = (Array.isArray(streams) ? streams : []).find((r) => r?.id === "filing_intel");
  return Number(row?.coverage_count) || 0;
}

function freshnessPct(status) {
  if (status === "live") return 100;
  if (status === "stale") return 48;
  if (status === "uncached") return 0;
  if (status === "fail_closed") return 12;
  return 0;
}

function freshnessBarClass(status) {
  const s = safeText(status);
  if (s === "live") return "term-zone-bar--live";
  if (s === "stale") return "term-zone-bar--stale";
  if (s === "fail_closed") return "term-zone-bar--fail";
  return "term-zone-bar--uncached";
}

function statusBadgeClass(status) {
  const s = safeText(status);
  if (s === "live") return "term-badge--live";
  if (s === "stale") return "term-badge--stale";
  if (s === "fail_closed") return "term-badge--fail";
  return "term-badge--uncached";
}

function errorSummary(row) {
  const status = safeText(row?.status);
  if (status === "live") return "—";
  if (status === "stale") return safeText(row?.next_action) || "Cache older than policy";
  if (status === "uncached") return safeText(row?.next_action) || "No local cache yet";
  return safeText(row?.next_action) || "Fail closed — unusable stamp";
}

export function filterStreams(streams, filterId) {
  const rows = Array.isArray(streams) ? streams : [];
  if (!filterId || filterId === "all") return rows;
  return rows.filter((row) => row && row.status === filterId);
}

function badge(text, kind) {
  return `<span class="dsh-badge term-badge" data-kind="${escapeHtml(kind)}">${escapeHtml(text)}</span>`;
}

function streamRow(row) {
  const status = safeText(row.status);
  const feeds = Array.isArray(row.feeds) ? row.feeds.map((item) => safeText(item)).join(", ") : "—";
  const pit = row.pit_safe ? "PIT safe" : "Not PIT";
  const pct = freshnessPct(status);
  return `<tr data-stream="${escapeHtml(safeText(row.id))}" data-status="${escapeHtml(status)}" tabindex="0">
    <th scope="row">
      <strong>${escapeHtml(safeText(row.name))}</strong>
      <div class="dsh-muted">${escapeHtml(safeText(row.category))}</div>
    </th>
    <td><span class="term-badge ${statusBadgeClass(status)}" data-status="${escapeHtml(status)}">${escapeHtml(statusLabel(status))}</span></td>
    <td class="dsh-freshness">
      <div class="term-zone-bar ${freshnessBarClass(status)}" aria-hidden="true"><span style="width:${pct}%"></span></div>
      <span class="dsh-muted dsh-nums">${pct}%</span>
    </td>
    <td class="dsh-nums">${escapeHtml(String(row.coverage_count ?? 0))}</td>
    <td class="dsh-nums">${escapeHtml(safeText(row.as_of))}</td>
    <td class="dsh-error">${escapeHtml(errorSummary(row))}</td>
    <td>${badge(pit, row.pit_safe ? "pit" : "warn")} ${badge("$0", "cost")}</td>
    <td class="dsh-feeds">${escapeHtml(feeds)}</td>
    <td>
      <details class="dsh-detail">
        <summary>Why / next</summary>
        <p>${escapeHtml(safeText(row.why_it_matters))}</p>
        <p class="dsh-muted">${escapeHtml(safeText(row.next_action))}</p>
      </details>
    </td>
  </tr>`;
}

function streamCard(row) {
  const status = safeText(row.status);
  const feeds = Array.isArray(row.feeds) ? row.feeds.map((item) => safeText(item)).join(", ") : "—";
  const pct = freshnessPct(status);
  return `<article class="term-mobile-card dsh-card" data-stream="${escapeHtml(safeText(row.id))}" data-status="${escapeHtml(status)}" tabindex="0">
    <header class="dsh-card-head">
      <h3>${escapeHtml(safeText(row.name))}</h3>
      <span class="term-badge ${statusBadgeClass(status)}">${escapeHtml(statusLabel(status))}</span>
    </header>
    <div class="term-zone-bar ${freshnessBarClass(status)}"><span style="width:${pct}%"></span></div>
    <p class="dsh-muted">${escapeHtml(safeText(row.category))} · as of ${escapeHtml(safeText(row.as_of))} · coverage ${escapeHtml(String(row.coverage_count ?? 0))}</p>
    <p class="dsh-error">${escapeHtml(errorSummary(row))}</p>
    <p>${badge(row.pit_safe ? "PIT safe" : "Not PIT", row.pit_safe ? "pit" : "warn")} ${badge("$0", "cost")}</p>
    <p><strong>Feeds:</strong> ${escapeHtml(feeds)}</p>
    <p>${escapeHtml(safeText(row.why_it_matters))}</p>
    <p class="dsh-muted">${escapeHtml(safeText(row.next_action))}</p>
  </article>`;
}

export function renderDataStreamsHealthKpiHtml(payload) {
  const data = payload && typeof payload === "object" ? payload : {};
  const summary = data.summary || {};
  const streams = Array.isArray(data.streams) ? data.streams : [];
  const healthy = Number(summary.live) || 0;
  const degraded = (Number(summary.uncached) || 0) + (Number(summary.fail_closed) || 0);
  const stale = Number(summary.stale) || 0;
  const secPct = secCoveragePercent(streams);
  const analyzed = filingIntelAnalyzed(streams);
  const syncAt = safeText(data.generated_at || data.as_of || "—");
  return `<div id="${KPI_ID}" class="term-kpi-strip" aria-label="Stream health summary">
    <article class="term-kpi term-kpi-emerald">
      <span class="term-kpi-lbl"><span class="term-status-dot term-status-dot--healthy" aria-hidden="true"></span>Healthy</span>
      <strong class="term-kpi-val" id="dataStreamsHealthKpiHealthy">${escapeHtml(String(healthy))}</strong>
      <small class="term-kpi-sub">live streams</small>
    </article>
    <article class="term-kpi term-kpi-amber">
      <span class="term-kpi-lbl"><span class="term-status-dot term-status-dot--degraded" aria-hidden="true"></span>Degraded</span>
      <strong class="term-kpi-val" id="dataStreamsHealthKpiDegraded">${escapeHtml(String(degraded))}</strong>
      <small class="term-kpi-sub">uncached or fail closed</small>
    </article>
    <article class="term-kpi term-kpi-crimson">
      <span class="term-kpi-lbl"><span class="term-status-dot term-status-dot--stale" aria-hidden="true"></span>Stale</span>
      <strong class="term-kpi-val" id="dataStreamsHealthKpiStale">${escapeHtml(String(stale))}</strong>
      <small class="term-kpi-sub">older than policy</small>
    </article>
    <article class="term-kpi term-kpi-cyan">
      <span class="term-kpi-lbl">SEC store</span>
      <strong class="term-kpi-val" id="dataStreamsHealthKpiSecPct">${escapeHtml(String(secPct))}%</strong>
      <small class="term-kpi-sub">EDGAR cache lanes live</small>
    </article>
    <article class="term-kpi">
      <span class="term-kpi-lbl">Filing intel</span>
      <strong class="term-kpi-val" id="dataStreamsHealthKpiFilings">${escapeHtml(String(analyzed))}</strong>
      <small class="term-kpi-sub">analyzed in store</small>
    </article>
    <article class="term-kpi term-kpi-cyan">
      <span class="term-kpi-lbl">Last sync</span>
      <strong class="term-kpi-val dsh-sync-clock" id="dataStreamsHealthKpiSync">${escapeHtml(syncAt)}</strong>
      <small class="term-kpi-sub">inspector generated_at</small>
    </article>
  </div>`;
}

export function renderDataStreamsHealthHtml(payload, filterId = "all") {
  const data = payload && typeof payload === "object" ? payload : {};
  const streams = Array.isArray(data.streams) ? data.streams : [];
  if (!streams.length) {
    return `${renderDataStreamsHealthKpiHtml(data)}${buildOperatorAlertHtml({
      tone: "neutral",
      headline: "No data streams to show.",
      detail: "The completeness inspector returned an empty list.",
    })}`;
  }
  const summary = data.summary || {};
  const visible = filterStreams(streams, filterId);
  const pct = completenessPercent(summary);
  const pills = FILTERS.map((item) => {
    const pressed = item.id === filterId ? "true" : "false";
    return `<button type="button" class="dsh-pill term-pill" data-dsh-filter="${escapeHtml(item.id)}" aria-pressed="${pressed}">${escapeHtml(item.label)}</button>`;
  }).join("");
  const rows = visible.map(streamRow).join("");
  const cards = visible.map(streamCard).join("");
  const emptyFilter = visible.length
    ? ""
    : `<p class="dsh-empty" role="status">No streams match this filter.</p>`;
  return `${renderDataStreamsHealthKpiHtml(data)}
    <div class="dsh-toolbar term-toolbar">
      <div class="dsh-pills" role="toolbar" aria-label="Filter streams by status">${pills}</div>
      <div class="dsh-toolbar-actions">
        <button type="button" class="btn small secondary" id="dataStreamsHealthRefresh" data-dsh-refresh="1">Refresh</button>
        <p class="dsh-summary" id="dataStreamsHealthSummary">
          ${escapeHtml(String(summary.live ?? 0))} live ·
          ${escapeHtml(String(summary.stale ?? 0))} stale ·
          ${escapeHtml(String(summary.uncached ?? 0))} uncached ·
          ${escapeHtml(String(summary.fail_closed ?? 0))} fail closed
        </p>
      </div>
    </div>
    <div class="dsh-progress-wrap">
      <label for="dataStreamsHealthProgress">Completeness</label>
      <progress id="dataStreamsHealthProgress" max="100" value="${pct}">${pct}%</progress>
      <span class="dsh-nums">${pct}% live</span>
    </div>
    <p class="dsh-help">${escapeHtml(safeText(data.help))}</p>
    ${emptyFilter}
    <div class="dsh-table-wrap term-table-wrap">
      <table class="dsh-table term-table">
        <caption>Platform data streams, freshness, coverage, and dependent features</caption>
        <thead>
          <tr>
            <th scope="col">Stream</th>
            <th scope="col">Status</th>
            <th scope="col">Freshness</th>
            <th scope="col">Rows / tickers</th>
            <th scope="col">Last update</th>
            <th scope="col">Error / action</th>
            <th scope="col">Trust</th>
            <th scope="col">Feeds</th>
            <th scope="col">Detail</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    <div class="dsh-cards term-mobile-cards">${cards}</div>`;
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
  host.classList.add("data-intel-terminal", "term-card", "dsh-panel");
  if (!document.getElementById(BODY_ID)) {
    const head = host.querySelector(".dsh-head") || host;
    const title = host.querySelector("h2");
    if (title && !host.querySelector(".dsh-head")) {
      const wrap = document.createElement("div");
      wrap.className = "dsh-head term-toolbar";
      title.classList.add("dsh-title");
      const lead = host.querySelector(".dsh-lead");
      wrap.append(title, lead || "");
      host.prepend(wrap);
    }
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
      const refresh = target.closest("[data-dsh-refresh]");
      if (refresh) {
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