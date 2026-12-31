/**
 * Ranked four-pillar candidate table. Read-only research. XSS-safe.
 */

import { escapeHtml, safeText } from "./format.js";

const PILLAR_CHIPS = Object.freeze([
  ["p1_flow", "P1"],
  ["p2_price", "P2"],
  ["p3_catalyst", "P3"],
  ["p4_quality", "P4"],
]);

function fmtNum(value, digits = 1) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return number.toFixed(digits);
}

function chipState(row, key) {
  const states = row?.pillar_states && typeof row.pillar_states === "object" ? row.pillar_states : {};
  const item = states[key];
  if (item && typeof item === "object") return String(item.state || "unmeasured");
  if (typeof item === "string") return item;
  return "unmeasured";
}

export function pillarChipsHtml(row, labels) {
  const map = labels && typeof labels === "object" ? labels : {};
  return PILLAR_CHIPS.map(([key, short]) => {
    const state = chipState(row, key);
    const tone = state === "pass" ? "pass" : state === "fail" ? "fail" : "unmeasured";
    const full = key === "p4_quality" ? safeText(map.p4_quality || map.p4_inflect || "Business about to inflect") : short;
    const text = key === "p4_quality" ? `${short} ${full} ${state}` : `${short} ${state}`;
    return `<span class="four-pillar-chip four-pillar-chip--${escapeHtml(tone)}" data-pillar="${escapeHtml(key)}" data-state="${escapeHtml(state)}" title="${escapeHtml(full)}">${escapeHtml(text)}</span>`;
  }).join("");
}

export function catalystTierBadgeHtml(row) {
  const tier = row?.catalyst_tier;
  const label = safeText(row?.catalyst_tier_label || (tier ? `T${tier}` : "Unclassified"));
  const tone = tier === 1 || tier === 2 ? "eligible" : tier === 4 ? "noise" : "other";
  return `<span class="four-pillar-tier four-pillar-tier--${escapeHtml(tone)}" data-tier="${escapeHtml(safeText(tier ?? "none"))}">${escapeHtml(label)}</span>`;
}

function tickerCell(row) {
  const ticker = safeText(row?.ticker || "—");
  const symbol = escapeHtml(ticker);
  const raw = encodeURIComponent(String(row?.ticker || "").trim().toUpperCase());
  const bench = row?.bench_member ? `<span class="four-pillar-bench-badge">Bench</span>` : "";
  if (!raw) return `${symbol}${bench}`;
  return `<a href="?screen=research&amp;section=research-briefs&amp;ticker=${raw}">${symbol}</a>${bench}
    <span class="four-pillar-links">
      <a href="?screen=research&amp;section=research-briefs&amp;ticker=${raw}" data-research-tab-link="brief">Brief</a>
      <a href="?screen=research&amp;section=flow&amp;ticker=${raw}" data-research-tab-link="flow">Flow Scan</a>
    </span>`;
}

export function discordHookBadgeHtml(enabled) {
  const on = enabled === true;
  const label = on ? "Discord hook: enabled" : "Discord hook: disabled";
  const tone = on ? "on" : "off";
  return `<span class="four-pillar-discord four-pillar-discord--${tone}" data-discord-hook="${on ? "enabled" : "disabled"}">${escapeHtml(label)}</span>`;
}

export function fourPillarScreenerView(envelope) {
  if (!envelope || envelope.ok === false) {
    const detail = safeText(envelope?.error || envelope?.detail || envelope?.user_message || "Could not read the latest screen.");
    const blackout = String(detail).includes("close_blackout") || envelope?.status === 409;
    return {
      state: "error",
      headline: blackout ? "Four-pillar screen is in the close blackout." : "Four-pillar screen unavailable.",
      detail: blackout ? "Runs are blocked 3:00-4:45 PM CT. Nothing is traded." : detail,
      retry: true,
      rows: [],
      discordEnabled: false,
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  const rows = Array.isArray(data.rows) ? data.rows : Array.isArray(data.candidates) ? data.candidates : [];
  const discordEnabled = data.discord_hook_enabled === true;
  if (data.status === "unrun" || (!rows.length && data.status !== "ok" && data.status !== "empty" && data.status !== "running")) {
    return {
      state: "empty",
      headline: "No four-pillar screen on file.",
      detail: "Run Screen Now to rank flow-scan names, the Ready Bench, and optional tickers. This panel is read only.",
      retry: false,
      rows: [],
      asOf: data.as_of || null,
      discordEnabled,
    };
  }
  if (!rows.length) {
    return {
      state: "empty",
      headline: data.status === "running" ? "Screen already running." : "Screen finished with no ranked rows.",
      detail: "Missing inputs stay unmeasured. Discord stays silent.",
      retry: false,
      rows: [],
      asOf: data.as_of || null,
      discordEnabled,
    };
  }
  return {
    state: "success",
    headline: `${rows.length} ranked names`,
    detail: `Four-pillar candidates from local briefs, flow scan, and catalyst tiers. As of ${safeText(data.as_of || "—")}.`,
    retry: false,
    rows,
    asOf: data.as_of || null,
    discordEnabled,
    benchFeed: Array.isArray(data.bench_feed) ? data.bench_feed : [],
    labels: data.pillar_labels && typeof data.pillar_labels === "object" ? data.pillar_labels : {},
    pillar4Label: safeText(data.pillar4_label || data.pillar_labels?.p4_quality || "Business about to inflect"),
  };
}

export function renderBenchFeedHtml(feed) {
  const rows = Array.isArray(feed) ? feed : [];
  if (!rows.length) {
    return `<p class="muted four-pillar-bench-feed">No Ready Bench candidates from the latest screen. Display only.</p>`;
  }
  const items = rows
    .map((row) => {
      const ticker = safeText(row?.ticker || "—");
      const summary = safeText(row?.summary || "");
      return `<li data-ticker="${escapeHtml(ticker)}"><a href="?screen=operations&amp;section=ready-bench">${escapeHtml(ticker)}</a> ${escapeHtml(summary)}</li>`;
    })
    .join("");
  return `<div class="four-pillar-bench-feed" data-read-only="true">
    <p class="muted">Ready Bench candidates, read only. Config is not overwritten.</p>
    <ul>${items}</ul>
  </div>`;
}

export function renderFourPillarTable(rows, labels) {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) return "";
  const body = list
    .map((row) => {
      const instant = row?.instant_pass_failed
        ? `<span class="four-pillar-instant">Instant-pass${Array.isArray(row?.instant_pass_reasons) && row.instant_pass_reasons.length ? `: ${escapeHtml(row.instant_pass_reasons.join(", "))}` : ""}</span>`
        : `<span class="muted">—</span>`;
      return `<tr>
        <td class="mono-nums">${escapeHtml(safeText(row?.rank ?? "—"))}</td>
        <td>${tickerCell(row)}</td>
        <td>
          <div class="mono-nums">${escapeHtml(safeText(row?.pillars_passed ?? 0))}/4</div>
          <div class="four-pillar-chips">${pillarChipsHtml(row, labels)}</div>
        </td>
        <td>${catalystTierBadgeHtml(row)}</td>
        <td class="mono-nums">${escapeHtml(fmtNum(row?.flow_score ?? row?.flow_composite_score))}</td>
        <td>${instant}</td>
      </tr>`;
    })
    .join("");
  return `<table class="four-pillar-table">
    <caption class="visually-hidden">Ranked four-pillar candidates, read only</caption>
    <thead>
      <tr>
        <th>Rank</th>
        <th>Ticker</th>
        <th>Pillars Passed</th>
        <th>Catalyst Tier</th>
        <th>Flow Score</th>
        <th>Instant-Pass</th>
      </tr>
    </thead>
    <tbody>${body}</tbody>
  </table>`;
}

export function fourPillarScreenerHtml(view) {
  const tone = view.state === "error" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-four-pillar-retry>Retry</button>`
    : "";
  const pillar4 = safeText(view.pillar4Label || view.labels?.p4_quality || "Business about to inflect");
  const feed = view.state === "success" ? renderBenchFeedHtml(view.benchFeed || []) : "";
  return `<div class="four-pillar-status">
    ${discordHookBadgeHtml(view.discordEnabled)}
    <span class="four-pillar-p4-label" data-pillar4-label="${escapeHtml(pillar4)}">P4 ${escapeHtml(pillar4)}</span>
  </div>
  <div class="operator-alert operator-alert--${tone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      <p class="operator-alert__detail">${escapeHtml(view.detail)}</p>
    </div>
    ${retry}
  </div>${renderFourPillarTable(view.rows || [], view.labels)}${feed}`;
}
