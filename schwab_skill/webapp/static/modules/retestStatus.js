/**
 * Read-only retest table. Status text comes from the server.
 */

import { escapeHtml, formatDecimal, safeText } from "./format.js";

function shown(value) {
  if (value === null || value === undefined) return "";
  const text = String(value).trim();
  if (!text || text === "-" || text === "\u2014") return "";
  if (/\bunknown\b/i.test(text)) return "";
  return text;
}

function level(value) {
  const number = Number(value);
  if (!Number.isFinite(number) || number <= 0) return "";
  return formatDecimal(number, 2);
}


function shortRetest(label) {
  const text = String(label || "").trim();
  if (/^failed retest/i.test(text)) return "Failed";
  if (/^no retest/i.test(text)) return "None yet";
  if (/^bounce/i.test(text)) return "Bounce";
  return text.replace(/\s*\([^)]*\)\s*$/, "");
}

function tone(status) {
  if (status === "bounce") return "good";
  if (status === "failed retest") return "bad";
  return "neutral";
}

function sourceLabel(row) {
  const sources = Array.isArray(row?.sources) ? row.sources : [];
  const labels = sources
    .map((item) => {
      const raw = safeText(item).toLowerCase();
      if (raw === "scan") return "Scan";
      if (raw === "holding" || raw === "holdings") return "Holding";
      return raw ? raw.replace(/_/g, " ") : "";
    })
    .filter(Boolean);
  return labels.join(", ");
}

export function retestStatusView(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      headline: "Retest status unavailable.",
      detail: safeText(envelope?.error || ""),
      retry: true,
      rows: [],
      bandPct: null,
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  const rows = Array.isArray(data.rows) ? data.rows : [];
  const bandPct = Number(data.band_pct);
  if (data.freshness === "pending") {
    return {
      state: "loading",
      headline: "Retest check running.",
      detail: "",
      retry: false,
      rows: [],
      bandPct: Number.isFinite(bandPct) ? bandPct : 0.03,
    };
  }
  if (data.freshness === "error" || data.source === "error") {
    return {
      state: "error",
      headline: "Retest refresh failed.",
      detail: safeText(data.error || ""),
      retry: true,
      rows: [],
      bandPct: Number.isFinite(bandPct) ? bandPct : 0.03,
    };
  }
  if (!rows.length) {
    return {
      state: "empty",
      headline: "",
      detail: "",
      retry: false,
      rows: [],
      bandPct: Number.isFinite(bandPct) ? bandPct : null,
    };
  }
  return {
    state: data.freshness === "stale" || data.freshness === "cached" ? "partial" : "success",
    headline: "Retest",
    detail: "",
    retry: false,
    rows,
    bandPct: Number.isFinite(bandPct) ? bandPct : 0.03,
  };
}

export function retestStatusHtml(view) {
  const alertTone = view.state === "error" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-retest-retry>Retry</button>`
    : "";
  const table = view.rows?.length
    ? `<table class="retest-status-table">
        <caption class="visually-hidden">Retest status</caption>
        <thead><tr><th>Symbol</th><th>Book</th><th>Breakout</th><th>Status</th></tr></thead>
        <tbody>${view.rows
          .map((row) => {
            const sources = sourceLabel(row);
            const px = level(row?.breakout_level);
            const label = shortRetest(shown(row?.label || ""));
            return `<tr>
              <td>${escapeHtml(shown(row?.symbol || ""))}</td>
              <td>${escapeHtml(sources)}</td>
              <td class="mono-nums">${escapeHtml(px)}</td>
              <td>${label ? `<span class="pill ${tone(row?.status)}">${escapeHtml(label)}</span>` : ""}</td>
            </tr>`;
          })
          .join("")}</tbody>
      </table>`
    : "";
  if (view.state === "empty" && !table) return "";
  const detail = view.detail
    ? `<p class="operator-alert__detail">${escapeHtml(view.detail)}</p>`
    : "";
  const alert =
    view.headline || retry
      ? `<div class="operator-alert operator-alert--${alertTone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      ${detail}
    </div>
    ${retry}
  </div>`
      : "";
  return `${alert}${table}`;
}
