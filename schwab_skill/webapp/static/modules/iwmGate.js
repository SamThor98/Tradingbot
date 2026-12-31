/**
 * Pure IWM gate renderer. Missing numbers stay Unknown. Display only.
 */

import { escapeHtml, safeText } from "./format.js";

export const IWM_GATE_RULE = "B0_IWM: Long-only when IWM >= 200-day SMA; 100% cash below";

function finiteNumber(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function money(value) {
  const number = finiteNumber(value);
  return number == null ? "Unknown" : number.toFixed(2);
}

function signedPct(value) {
  const number = finiteNumber(value);
  if (number == null) return "Unknown";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}%`;
}

function signedMoney(value) {
  const number = finiteNumber(value);
  if (number == null) return "Unknown";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}`;
}

export function iwmGateView(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      badge: "UNAVAILABLE",
      headline: "IWM gate unavailable.",
      detail: safeText(envelope?.error || envelope?.user_message || "Could not read the IWM cache."),
      retry: true,
      payload: null,
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  const status = safeText(data.status);
  if (status === "unavailable") {
    return {
      state: "empty",
      badge: "UNAVAILABLE",
      headline: "IWM cache unavailable.",
      detail: "No local IWM parquet or CSV was readable. Missing stays unknown.",
      retry: true,
      payload: data,
    };
  }
  if (status === "insufficient_history") {
    return {
      state: "partial",
      badge: "INSUFFICIENT HISTORY",
      headline: "Need 200 IWM sessions for the 200-day SMA.",
      detail: `Bars on file: ${finiteNumber(data.bars) == null ? "Unknown" : String(data.bars)}.`,
      retry: false,
      payload: data,
    };
  }
  if (status !== "ok") {
    return {
      state: "error",
      badge: "UNAVAILABLE",
      headline: "IWM gate status is unknown.",
      detail: safeText(data.reason || "Unexpected IWM gate payload."),
      retry: true,
      payload: data,
    };
  }
  const open = data.gate_open === true;
  return {
    state: open ? "success" : "blocked",
    badge: open ? "RISK ON" : "CASH — GATE CLOSED",
    headline: `${money(data.close)} vs ${money(data.sma200)} (${signedPct(data.gap_pct)})`,
    detail: IWM_GATE_RULE,
    retry: false,
    payload: data,
  };
}

export function iwmSparklineSvg(history) {
  const rows = Array.isArray(history)
    ? history.filter((row) => finiteNumber(row?.close) != null && finiteNumber(row?.sma200) != null)
    : [];
  if (rows.length < 2) return "";
  const width = 320;
  const height = 72;
  const pad = 6;
  const values = rows.flatMap((row) => [row.close, row.sma200]);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const xAt = (index) => pad + (index * (width - pad * 2)) / (rows.length - 1);
  const yAt = (value) => pad + (1 - (value - min) / span) * (height - pad * 2);
  const closePoints = rows.map((row, index) => `${xAt(index).toFixed(2)},${yAt(row.close).toFixed(2)}`).join(" ");
  const smaPoints = rows.map((row, index) => `${xAt(index).toFixed(2)},${yAt(row.sma200).toFixed(2)}`).join(" ");
  const label = `IWM close versus 200-day SMA over ${rows.length} sessions`;
  return (
    `<svg class="iwm-gate-spark" viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(label)}">` +
    `<title>${escapeHtml(label)}</title>` +
    `<polyline class="iwm-gate-sma" fill="none" points="${smaPoints}"></polyline>` +
    `<polyline class="iwm-gate-close" fill="none" points="${closePoints}"></polyline>` +
    `</svg>`
  );
}

export function iwmGateHtml(view) {
  const payload = view?.payload && typeof view.payload === "object" ? view.payload : {};
  const badgeClass = view?.state === "success" ? "iwm-gate-badge iwm-gate-badge--on" : "iwm-gate-badge iwm-gate-badge--cash";
  const retry = view?.retry
    ? `<button type="button" class="btn small secondary" data-iwm-gate-retry>Retry</button>`
    : "";
  const asOf = payload.as_of ? escapeHtml(payload.as_of) : "Unknown";
  const days = finiteNumber(payload.days_in_current_state);
  const daysText = days == null ? "Unknown" : String(days);
  const spark = iwmSparklineSvg(payload.history);
  const metrics =
    payload.status === "ok"
      ? `<dl class="iwm-gate-metrics">` +
        `<div><dt>Close vs SMA200</dt><dd>${escapeHtml(view.headline)}</dd></div>` +
        `<div><dt>Dollar gap</dt><dd>${escapeHtml(signedMoney(payload.gap_dollars))}</dd></div>` +
        `<div><dt>As of</dt><dd>${asOf}</dd></div>` +
        `<div><dt>Days in state</dt><dd>${escapeHtml(daysText)}</dd></div>` +
        `</dl>`
      : `<p class="muted">${escapeHtml(view.detail)}</p>`;
  return (
    `<div class="iwm-gate-head">` +
    `<p class="iwm-gate-kicker">IWM gate</p>` +
    `<span class="${badgeClass}">${escapeHtml(view.badge)}</span>` +
    `</div>` +
    `<h2 class="iwm-gate-headline">${escapeHtml(view.headline)}</h2>` +
    metrics +
    (spark ? `<div class="iwm-gate-spark-wrap">${spark}</div>` : "") +
    `<p class="muted iwm-gate-rule">${escapeHtml(payload.rule_label || IWM_GATE_RULE)}</p>` +
    `<p class="muted">Display only. This tile does not place or prepare an order.</p>` +
    retry
  );
}

export function iwmGateLoadingHtml() {
  return `<p class="muted">Reading cached IWM closes versus the 200-day SMA.</p>`;
}
