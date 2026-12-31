/**
 * Ready Bench health cards. Read-only research. XSS-safe.
 */

import { escapeHtml, safeText } from "./format.js";

const PILLAR_ORDER = Object.freeze(["p1_flow", "p2_price", "p3_catalyst", "p4_inflect"]);
const DEFAULT_P4_LABEL = "Business about to inflect";

function fmtNum(value, digits = 2) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return number.toFixed(digits);
}

function fmtPct(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}%`;
}

function pillarLabel(key, labels) {
  const map = labels && typeof labels === "object" ? labels : {};
  if (key === "p4_inflect") return safeText(map.p4_inflect || DEFAULT_P4_LABEL);
  if (key === "p1_flow") return safeText(map.p1_flow || "Capital flows in");
  if (key === "p2_price") return safeText(map.p2_price || "Price action confirms");
  if (key === "p3_catalyst") return safeText(map.p3_catalyst || "Catalyst significance");
  return safeText(map[key] || key);
}

function chipState(row, key) {
  const states = row?.pillar_states && typeof row.pillar_states === "object" ? row.pillar_states : {};
  const item = states[key];
  if (item && typeof item === "object") return String(item.state || "unmeasured");
  if (typeof item === "string") return item;
  return "unmeasured";
}

export function zoneStatusLabel(status) {
  const key = String(status || "unmeasured");
  const labels = {
    in_buy_zone: "In buy zone",
    above_buy_zone: "Above buy zone",
    below_stop: "Below stop",
    near_stop: "Near stop",
    at_trim_target: "At trim target",
    unmeasured: "Unmeasured",
  };
  return labels[key] || key;
}

export function countdownLabel(row) {
  const state = String(row?.countdown_state || "unscheduled");
  const calendar = row?.calendar_days_to_trim;
  const trading = row?.trading_days_to_trim;
  if (state === "unscheduled" || calendar === null || calendar === undefined) {
    return "Trim unscheduled";
  }
  const calText = Number.isFinite(Number(calendar)) ? `${calendar}d` : "—";
  const sesText = Number.isFinite(Number(trading)) ? `${trading} sess` : "—";
  if (state === "overdue") return `Overdue ${calText} / ${sesText}`;
  if (state === "urgent_le_5d") return `Urgent ${calText} / ${sesText}`;
  return `${calText} / ${sesText} to trim`;
}

export function zoneBarHtml(row) {
  const status = String(row?.zone_status || "unmeasured");
  const close = fmtNum(row?.last_close, 2);
  const stop = fmtNum(row?.stop_price, 2);
  const low = fmtNum(row?.entry_zone_low ?? row?.entry_zone?.low, 2);
  const high = fmtNum(row?.entry_zone_high ?? row?.entry_zone?.high, 2);
  const trim = fmtNum(row?.trim_target ?? row?.target_price, 2);
  return `<div class="bench-health-zone" data-zone-status="${escapeHtml(status)}">
    <div class="bench-health-zone-track" aria-hidden="true">
      <span class="bench-health-zone-mark bench-health-zone-mark--stop">Stop ${escapeHtml(stop)}</span>
      <span class="bench-health-zone-mark bench-health-zone-mark--buy">Buy ${escapeHtml(low)}–${escapeHtml(high)}</span>
      <span class="bench-health-zone-mark bench-health-zone-mark--trim">Trim ${escapeHtml(trim)}</span>
    </div>
    <div class="bench-health-zone-meta">
      <span class="bench-health-badge bench-health-badge--${escapeHtml(status)}">${escapeHtml(zoneStatusLabel(status))}</span>
      <span class="mono-nums">Last ${escapeHtml(close)}</span>
      <span class="mono-nums">to stop ${escapeHtml(fmtPct(row?.pct_to_stop))}</span>
      <span class="mono-nums">to buy ${escapeHtml(fmtPct(row?.pct_to_buy_low))}</span>
      <span class="mono-nums">to trim ${escapeHtml(fmtPct(row?.pct_to_trim_target))}</span>
    </div>
  </div>`;
}

export function pillarChipsHtml(row, labels) {
  return PILLAR_ORDER.map((key) => {
    const state = chipState(row, key);
    const tone = state === "pass" ? "pass" : state === "fail" ? "fail" : "unmeasured";
    const short = key === "p1_flow" ? "P1" : key === "p2_price" ? "P2" : key === "p3_catalyst" ? "P3" : "P4";
    const label = pillarLabel(key, labels);
    return `<span class="bench-health-chip bench-health-chip--${escapeHtml(tone)}" data-pillar="${escapeHtml(key)}" data-state="${escapeHtml(state)}" title="${escapeHtml(label)}">${escapeHtml(short)} ${escapeHtml(label)} ${escapeHtml(state)}</span>`;
  }).join("");
}

export function flipBannerHtml(row) {
  if (!row?.any_pillar_flipped) return "";
  const flips = Array.isArray(row.pillar_flips) ? row.pillar_flips : [];
  const bits = flips.map((flip) => {
    const key = String(flip?.pillar_key || "");
    const short = key === "p1_flow" ? "P1" : key === "p2_price" ? "P2" : key === "p3_catalyst" ? "P3" : "P4";
    const previous = safeText(flip?.previous || "unmeasured");
    const current = safeText(flip?.current || "unmeasured");
    const label = safeText(flip?.pillar_label || "");
    return `${short}${label ? ` ${label}` : ""}: ${previous} -> ${current}`;
  });
  const compared = row?.compared_to_date ? ` since ${safeText(row.compared_to_date)}` : "";
  return `<div class="bench-health-flip" role="status" data-flipped="true">Pillar flip${escapeHtml(compared)}: ${escapeHtml(bits.join("; "))}</div>`;
}

export function renderBenchHealthCard(row, labels) {
  const ticker = safeText(row?.ticker || "—");
  const countdownState = String(row?.countdown_state || "unscheduled");
  return `<article class="bench-health-card" data-ticker="${escapeHtml(ticker)}" data-zone-status="${escapeHtml(row?.zone_status || "unmeasured")}" data-countdown="${escapeHtml(countdownState)}">
    ${flipBannerHtml(row)}
    <header class="bench-health-card-head">
      <strong class="bench-health-ticker">${escapeHtml(ticker)}</strong>
      <span class="mono-nums">${escapeHtml(fmtNum(row?.last_close, 2))}</span>
      <span class="muted">${escapeHtml(safeText(row?.last_bar_date || "no bar"))}</span>
      <span class="bench-health-badge bench-health-badge--${escapeHtml(countdownState)}">${escapeHtml(countdownLabel(row))}</span>
    </header>
    ${zoneBarHtml(row)}
    <div class="bench-health-chips">${pillarChipsHtml(row, labels)}</div>
  </article>`;
}

export function benchHealthView(envelope) {
  if (!envelope || envelope.ok === false) {
    const detail = safeText(envelope?.error || envelope?.detail || envelope?.user_message || "Could not read bench health.");
    return {
      state: "error",
      headline: "Bench health unavailable.",
      detail,
      retry: true,
      items: [],
      summary: { total: 0, flipped_count: 0, near_stop_count: 0, urgent_trim_count: 0 },
      labels: {},
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  const items = Array.isArray(data.items) ? data.items : [];
  const summary = data.summary && typeof data.summary === "object" ? data.summary : {};
  const labels = data.pillar_labels && typeof data.pillar_labels === "object" ? data.pillar_labels : {};
  if (!items.length) {
    return {
      state: "empty",
      headline: "No Ready Bench names to show.",
      detail: "Missing bars and zones stay unmeasured. This panel is read only.",
      retry: false,
      items: [],
      summary,
      labels,
      asOf: data.as_of || null,
      caveats: Array.isArray(data.caveats) ? data.caveats : [],
    };
  }
  return {
    state: "success",
    headline: `${items.length} Ready Bench names`,
    detail: `Last close versus configured zones, days-to-trim, and pillar flips. As of ${safeText(data.as_of || "—")}.`,
    retry: false,
    items,
    summary,
    labels,
    asOf: data.as_of || null,
    caveats: Array.isArray(data.caveats) ? data.caveats : [],
  };
}

export function benchHealthHtml(view) {
  const tone = view.state === "error" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-bench-health-retry>Retry</button>`
    : "";
  const summary = view.summary || {};
  const cards = (view.items || []).map((row) => renderBenchHealthCard(row, view.labels)).join("");
  const caveats = (view.caveats || []).map((line) => `<li>${escapeHtml(safeText(line))}</li>`).join("");
  return `<div class="bench-health-status">
    <span class="mono-nums">${escapeHtml(safeText(summary.total ?? view.items?.length ?? 0))} names</span>
    <span class="mono-nums">${escapeHtml(safeText(summary.flipped_count ?? 0))} flipped</span>
    <span class="mono-nums">${escapeHtml(safeText(summary.near_stop_count ?? 0))} near stop</span>
    <span class="mono-nums">${escapeHtml(safeText(summary.urgent_trim_count ?? 0))} urgent trim</span>
  </div>
  <div class="operator-alert operator-alert--${tone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      <p class="operator-alert__detail">${escapeHtml(view.detail)}</p>
    </div>
    ${retry}
  </div>
  <div class="bench-health-cards">${cards}</div>
  ${caveats ? `<ul class="bench-health-caveats muted">${caveats}</ul>` : ""}`;
}
