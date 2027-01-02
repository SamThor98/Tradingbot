/**
 * Pure IWM gate renderer. Missing numbers stay hidden.
 */

import { escapeHtml, safeText } from "./format.js";

export const IWM_GATE_RULE = "Long-only when IWM is at or above the 200-day SMA";

function finiteNumber(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function money(value) {
  const number = finiteNumber(value);
  return number == null ? "" : number.toFixed(2);
}

function signedPct(value) {
  const number = finiteNumber(value);
  if (number == null) return "";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}%`;
}

function signedMoney(value) {
  const number = finiteNumber(value);
  if (number == null) return "";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}`;
}

export function iwmGateView(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      badge: "Cash — regime closed",
      headline: "IWM gate unavailable.",
      detail: "",
      retry: true,
      payload: null,
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  const status = safeText(data.status);
  if (status === "unavailable") {
    return {
      state: "empty",
      badge: "Cash — regime closed",
      headline: "IWM cache unavailable.",
      detail: "",
      retry: true,
      payload: data,
    };
  }
  if (status === "insufficient_history") {
    return {
      state: "partial",
      badge: "Need 200 sessions",
      headline: "Need 200 IWM sessions for the 200-day SMA.",
      detail: finiteNumber(data.bars) == null ? "" : `Bars on file: ${String(data.bars)}.`,
      retry: false,
      payload: data,
    };
  }
  if (status !== "ok") {
    return {
      state: "error",
      badge: "Cash — regime closed",
      headline: "IWM gate unavailable.",
      detail: "",
      retry: true,
      payload: data,
    };
  }
  const open = data.gate_open === true;
  const close = money(data.close);
  const sma = money(data.sma200);
  const gap = signedPct(data.gap_pct);
  const headline = close && sma ? `${close} vs ${sma}${gap ? ` (${gap})` : ""}` : close || sma || "";
  return {
    state: open ? "success" : "blocked",
    badge: open ? "Risk on" : "Cash — IWM below 200d",
    headline,
    detail: "",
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
  const days = finiteNumber(payload.days_in_current_state);
  const spark = iwmSparklineSvg(payload.history);
  const gap = signedMoney(payload.gap_dollars);
  const asOf = safeText(payload.as_of);
  const metrics =
    payload.status === "ok"
      ? `<dl class="iwm-gate-metrics">` +
        `<div><dt>Close vs SMA200</dt><dd>${escapeHtml(view.headline)}</dd></div>` +
        (gap ? `<div><dt>Dollar gap</dt><dd>${escapeHtml(gap)}</dd></div>` : "") +
        (days == null ? "" : `<div><dt>Days in state</dt><dd>${escapeHtml(String(days))}</dd></div>`) +
        (asOf ? `<div><dt>As of</dt><dd>${escapeHtml(asOf)}</dd></div>` : "") +
        `</dl>`
      : view.detail
        ? `<p class="muted">${escapeHtml(view.detail)}</p>`
        : "";
  return (
    `<div class="iwm-gate-head">` +
    `<p class="iwm-gate-kicker">IWM gate</p>` +
    `<span class="${badgeClass}">${escapeHtml(view.badge)}</span>` +
    `</div>` +
    `<h2 class="iwm-gate-headline">${escapeHtml(view.headline)}</h2>` +
    metrics +
    (spark ? `<div class="iwm-gate-spark-wrap">${spark}</div>` : "") +
    retry
  );
}

export function iwmGateLoadingHtml() {
  return `<p class="muted">Loading.</p>`;
}
