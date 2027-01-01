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

export function pillar4LabelFrom(source) {
  const data = source && typeof source === "object" ? source : {};
  const labels = data.pillar_labels && typeof data.pillar_labels === "object" ? data.pillar_labels : {};
  const raw = data.pillar_4_label || labels.pillar_4 || labels.business_about_to_inflect || labels.quality_growth_business;
  const text = String(raw || "").trim();
  return text || "P4";
}

function fmtNum(value, digits = 1) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return number.toFixed(digits);
}

function fmtPrice(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return number.toFixed(2);
}

function finite(value) {
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function chipState(row, key) {
  const states = row?.pillar_states && typeof row.pillar_states === "object" ? row.pillar_states : {};
  const item = states[key];
  if (item && typeof item === "object") return String(item.state || "unmeasured");
  if (typeof item === "string") return item;
  return "unmeasured";
}

export function pillarChipsHtml(row, pillar4Label = "") {
  const p4 = String(pillar4Label || row?.pillar_4_label || "").trim();
  return PILLAR_CHIPS.map(([key, shortLabel]) => {
    const state = chipState(row, key);
    const tone = state === "pass" ? "pass" : state === "fail" ? "fail" : "unmeasured";
    const label = key === "p4_quality" && p4 ? `P4 ${p4}` : shortLabel;
    return `<span class="four-pillar-chip four-pillar-chip--${escapeHtml(tone)} pled ${escapeHtml(tone)}" data-pillar="${escapeHtml(key)}" data-state="${escapeHtml(state)}" title="${escapeHtml(label)}">${escapeHtml(label)} ${escapeHtml(state)}</span>`;
  }).join("");
}

export function catalystTierBadgeHtml(row) {
  const tier = row?.catalyst_tier;
  const label = safeText(row?.catalyst_tier_label || (tier ? `T${tier}` : "Unclassified"));
  const tone = tier === 1 || tier === 2 ? "eligible" : tier === 4 ? "noise" : "other";
  return `<span class="four-pillar-tier four-pillar-tier--${escapeHtml(tone)} term-badge ${tier === 1 ? "t1" : ""}" data-tier="${escapeHtml(safeText(tier ?? "none"))}">${escapeHtml(label)}</span>`;
}

function lastPrice(row) {
  return finite(row?.last_close ?? row?.last ?? row?.price);
}

function stopPrice(row) {
  return finite(row?.stop_used ?? row?.stop);
}

function buyLow(row) {
  return finite(row?.starter_low ?? row?.buy_low ?? row?.buyLow);
}

function buyHigh(row) {
  return finite(row?.starter_high ?? row?.buy_high ?? row?.buyHigh);
}

function trimPrice(row) {
  const adds = Array.isArray(row?.adds) ? row.adds : [];
  return finite(row?.trim ?? adds[0]);
}

function zoneId(row) {
  const z = row?.zone_status;
  if (z && typeof z === "object") return String(z.id || "");
  return String(z || "");
}

function zoneLabel(row) {
  const z = row?.zone_status;
  if (z && typeof z === "object") return String(z.label || z.id || "—");
  if (zoneId(row) === "in_starter_zone") return "In buy zone";
  return zoneId(row) || "—";
}

function zoneClass(row) {
  const id = zoneId(row);
  if (id === "in_starter_zone") return "zone-buy";
  if (id === "below_stop") return "zone-stop";
  if (id === "at_add") return "zone-trim";
  if (id === "below_floor" || id === "below_starter") return "zone-warn";
  return "zone-muted";
}

function pctOnScale(value, lo, hi) {
  if (value === null || lo === null || hi === null || hi <= lo) return null;
  return Math.max(0, Math.min(100, ((value - lo) / (hi - lo)) * 100));
}

export function renderZoneBar(row) {
  const last = lastPrice(row);
  const stop = stopPrice(row);
  const bLo = buyLow(row);
  const bHi = buyHigh(row);
  const trim = trimPrice(row);
  const marks = [stop, bLo, bHi, trim, last].filter((v) => v !== null);
  if (!marks.length) {
    return `<div class="term-zone-bar zone-cell"><span class="muted">Zone levels unavailable</span></div>`;
  }
  const lo = Math.min(...marks) * 0.98;
  const hi = Math.max(...marks) * 1.02;
  const buyLowPct = pctOnScale(bLo, lo, hi);
  const buyHighPct = pctOnScale(bHi, lo, hi);
  const stopPct = pctOnScale(stop, lo, hi);
  const trimPct = pctOnScale(trim, lo, hi);
  const pricePct = pctOnScale(last, lo, hi);
  const bandLeft = buyLowPct ?? 0;
  const bandWidth = buyLowPct !== null && buyHighPct !== null ? Math.max(4, buyHighPct - buyLowPct) : 0;
  return `<div class="term-zone-bar zone-cell">
    <div class="zone-track">
      ${bandWidth ? `<div class="zone-buy-band" style="left:${bandLeft}%;width:${bandWidth}%"></div>` : ""}
      ${stopPct !== null ? `<div class="zone-mark stop" style="left:${stopPct}%" title="Stop ${escapeHtml(fmtPrice(stop))}"></div>` : ""}
      ${trimPct !== null ? `<div class="zone-mark trim" style="left:${trimPct}%" title="Trim ${escapeHtml(fmtPrice(trim))}"></div>` : ""}
      ${pricePct !== null ? `<div class="zone-price-dot" style="left:${pricePct}%"></div>` : ""}
    </div>
    <div class="zone-meta-row">
      <span class="zone-pill ${zoneClass(row)}">${escapeHtml(zoneLabel(row))}</span>
      <span>S ${escapeHtml(fmtPrice(stop))}</span>
      <span>B ${escapeHtml(fmtPrice(bLo))}–${escapeHtml(fmtPrice(bHi))}</span>
      <span>T ${escapeHtml(fmtPrice(trim))}</span>
    </div>
  </div>`;
}

function catalystDays(row) {
  const block = row?.days_to_trim;
  if (block && typeof block === "object" && block.calendar_days !== null && block.calendar_days !== undefined) {
    const n = Number(block.calendar_days);
    return Number.isFinite(n) ? n : null;
  }
  const direct = Number(row?.calDays ?? row?.days_to_catalyst);
  return Number.isFinite(direct) ? direct : null;
}

function tickerHubHref(ticker) {
  const raw = encodeURIComponent(String(ticker || "").trim().toUpperCase());
  return raw ? `/?screen=ticker&amp;symbol=${raw}` : "/?screen=ticker";
}

function tickerCell(row) {
  const ticker = safeText(row?.ticker || "—");
  const symbol = escapeHtml(ticker);
  const raw = encodeURIComponent(String(row?.ticker || "").trim().toUpperCase());
  const bench = row?.bench_member ? `<span class="four-pillar-bench-badge">Bench</span>` : "";
  if (!raw) return `${symbol}${bench}`;
  return `<a class="sym-name mono" href="${tickerHubHref(row?.ticker)}">${symbol}</a>${bench}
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
      pillar4Label: "P4",
      pillarLabels: {},
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  const rows = Array.isArray(data.rows) ? data.rows : Array.isArray(data.candidates) ? data.candidates : [];
  const discordEnabled = data.discord_hook_enabled === true;
  const pillar4Label = pillar4LabelFrom(data);
  const pillarLabels = data.pillar_labels && typeof data.pillar_labels === "object" ? data.pillar_labels : {};
  if (data.status === "unrun" || (!rows.length && data.status !== "ok" && data.status !== "empty" && data.status !== "running")) {
    return {
      state: "empty",
      headline: "No four-pillar screen on file.",
      detail: "Run Screen Now to rank flow-scan names, the Ready Bench, and optional tickers. This panel is read only.",
      retry: false,
      rows: [],
      asOf: data.as_of || null,
      discordEnabled,
      pillar4Label,
      pillarLabels,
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
      pillar4Label,
      pillarLabels,
    };
  }
  return {
    state: "success",
    headline: `${rows.length} ranked names`,
    detail: `Four-pillar candidates from local briefs, flow scan, and catalyst tiers. Pillar 4: ${safeText(pillar4Label)}. As of ${safeText(data.as_of || "—")}.`,
    retry: false,
    rows,
    asOf: data.as_of || null,
    discordEnabled,
    benchFeed: Array.isArray(data.bench_feed) ? data.bench_feed : [],
    pillar4Label,
    pillarLabels,
    universeCount: data.universe_count,
  };
}

export function mergeBenchOntoRows(rows, benchRows) {
  const map = new Map();
  (Array.isArray(benchRows) ? benchRows : []).forEach((row) => {
    const ticker = String(row?.ticker || "").trim().toUpperCase();
    if (ticker) map.set(ticker, row);
  });
  return (Array.isArray(rows) ? rows : []).map((row) => {
    const ticker = String(row?.ticker || "").trim().toUpperCase();
    const bench = map.get(ticker);
    if (!bench) return { ...row };
    return {
      ...row,
      last_close: bench.last_close ?? row.last_close,
      last_date: bench.last_date ?? row.last_date,
      stop: bench.stop_used ?? bench.stop ?? row.stop,
      stop_used: bench.stop_used ?? row.stop_used,
      starter_low: bench.starter_low ?? row.starter_low,
      starter_high: bench.starter_high ?? row.starter_high,
      adds: Array.isArray(bench.adds) ? bench.adds : row.adds,
      zone_status: bench.zone_status ?? row.zone_status,
      days_to_trim: bench.days_to_trim ?? row.days_to_trim,
      sector: bench.sector ?? row.sector,
    };
  });
}

export function renderFourPillarTable(rows, pillar4Label = "") {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) return "";
  const p4 = String(pillar4Label || "").trim();
  const body = list
    .map((row, idx) => {
      const instant = row?.instant_pass_failed
        ? `<span class="four-pillar-instant">Instant-pass${Array.isArray(row?.instant_pass_reasons) && row.instant_pass_reasons.length ? `: ${escapeHtml(row.instant_pass_reasons.join(", "))}` : ""}</span>`
        : `<span class="muted">—</span>`;
      const days = catalystDays(row);
      const daysTxt = days !== null ? `${days}d` : "—";
      const ticker = escapeHtml(safeText(row?.ticker || ""));
      return `<tr data-ticker="${ticker}" data-idx="${idx}" data-pillars="${escapeHtml(safeText(row?.pillars_passed ?? 0))}" data-tier="${escapeHtml(safeText(row?.catalyst_tier ?? ""))}" data-zone="${escapeHtml(zoneId(row))}" data-vol="${escapeHtml(fmtNum(row?.up_down_volume_ratio, 2))}" data-days="${days !== null ? days : ""}">
        <td class="mono-nums">${escapeHtml(safeText(row?.rank ?? idx + 1))}</td>
        <td>${tickerCell(row)}<span class="sector-sub">${escapeHtml(safeText(row?.sector || ""))}</span></td>
        <td class="num mono-nums"><strong>${escapeHtml(fmtPrice(lastPrice(row)))}</strong></td>
        <td>${renderZoneBar(row)}</td>
        <td>
          <div class="mono-nums">${escapeHtml(safeText(row?.pillars_passed ?? 0))}/4</div>
          <div class="four-pillar-chips pillar-leds">${pillarChipsHtml(row, p4 || row?.pillar_4_label)}</div>
        </td>
        <td>${catalystTierBadgeHtml(row)}</td>
        <td class="mono-nums">${escapeHtml(fmtNum(row?.flow_score ?? row?.flow_composite_score))}</td>
        <td class="mono-nums">${escapeHtml(fmtNum(row?.up_down_volume_ratio, 2))}</td>
        <td class="cat-cell"><span class="cat-days ${days !== null && days <= 35 ? "soon" : ""}">${escapeHtml(daysTxt)}</span></td>
        <td>${instant}</td>
      </tr>`;
    })
    .join("");
  const p4Header = p4 ? `P4 ${escapeHtml(p4)}` : "P4";
  return `<div class="term-table-wrap matrix-wrap"><table class="four-pillar-table term-table">
    <caption class="visually-hidden">Ranked four-pillar candidates, read only</caption>
    <thead>
      <tr>
        <th>Rank</th>
        <th>Ticker</th>
        <th class="num">Last</th>
        <th>Price vs stop / buy / trim zone</th>
        <th>Pillars Passed</th>
        <th data-pillar4-label="${escapeHtml(p4 || "P4")}">${p4Header}</th>
        <th>Catalyst Tier</th>
        <th>Flow Score</th>
        <th>Up/Down Vol</th>
        <th>Next Catalyst</th>
        <th>Instant-Pass</th>
      </tr>
    </thead>
    <tbody>${body}</tbody>
  </table></div>${renderFourPillarCards(list, p4)}`;
}

export function renderFourPillarCards(rows, pillar4Label = "") {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) return "";
  return `<div class="term-cards four-pillar-cards" aria-label="Four-pillar conviction cards">${list
    .map((row, idx) => {
      const ticker = escapeHtml(safeText(row?.ticker || ""));
      const days = catalystDays(row);
      return `<article class="term-card-row bench-card" data-ticker="${ticker}" data-idx="${idx}">
        <div class="bc-top">
          <div class="bc-sym"><span class="sym-name mono">${ticker}</span>${catalystTierBadgeHtml(row)}</div>
          <div class="bc-px mono"><strong>${escapeHtml(fmtPrice(lastPrice(row)))}</strong></div>
        </div>
        ${renderZoneBar(row)}
        <div class="pillar-leds">${pillarChipsHtml(row, pillar4Label || row?.pillar_4_label)}</div>
        <div class="bc-bottom mono-nums">${escapeHtml(safeText(row?.pillars_passed ?? 0))}/4 · Flow ${escapeHtml(fmtNum(row?.flow_score ?? row?.flow_composite_score))} · Vol ${escapeHtml(fmtNum(row?.up_down_volume_ratio, 2))} · ${days !== null ? `${days}d` : "—"}</div>
      </article>`;
    })
    .join("")}</div>`;
}

export function fourPillarPreviewHtml(row, pillar4Label = "") {
  if (!row) {
    return `<p class="muted">Select a ranked name to preview the four-pillar breakdown.</p>`;
  }
  const ticker = safeText(row.ticker || "—");
  const href = tickerHubHref(row.ticker);
  const pillarsHtml = PILLAR_CHIPS.map(([key, shortLabel]) => {
    const state = chipState(row, key);
    const name = key === "p4_quality" && pillar4Label ? pillar4Label : shortLabel;
    return `<div class="prev-pillar-row"><span>${escapeHtml(shortLabel)} ${escapeHtml(name)}</span><span class="pled ${escapeHtml(state)}">${escapeHtml(state)}</span></div>`;
  }).join("");
  const days = catalystDays(row);
  return `<div class="prev-grid mono">
      <div class="prev-stat"><span>LAST PRICE</span><strong>${escapeHtml(fmtPrice(lastPrice(row)))}</strong></div>
      <div class="prev-stat"><span>STOP</span><strong style="color:var(--crimson)">${escapeHtml(fmtPrice(stopPrice(row)))}</strong></div>
      <div class="prev-stat"><span>BUY ZONE</span><strong style="color:var(--emerald)">${escapeHtml(fmtPrice(buyLow(row)))}–${escapeHtml(fmtPrice(buyHigh(row)))}</strong></div>
      <div class="prev-stat"><span>TRIM</span><strong style="color:var(--amber)">${escapeHtml(fmtPrice(trimPrice(row)))}</strong></div>
    </div>
    <div class="prev-block"><h4>4-Pillar Scorecard</h4>${pillarsHtml}</div>
    <div class="prev-block"><h4>Flow / catalyst</h4><p class="stream-txt">Flow ${escapeHtml(fmtNum(row.flow_score ?? row.flow_composite_score))} · Up/Down ${escapeHtml(fmtNum(row.up_down_volume_ratio, 2))} · ${days !== null ? `${days}d` : "catalyst date unavailable"}</p></div>
    <p><a class="term-btn-primary" href="${href}">Open Ticker Hub</a></p>
    <p class="muted">${escapeHtml(ticker)} · ${escapeHtml(safeText(row.summary || ""))}</p>`;
}

export function fourPillarScreenerHtml(view) {
  const tone = view.state === "error" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-four-pillar-retry>Retry</button>`
    : "";
  const p4 = safeText(view.pillar4Label || "P4");
  return `<div class="four-pillar-status">
    ${discordHookBadgeHtml(view.discordEnabled)}
    <span class="four-pillar-p4-label" data-pillar4-label="${escapeHtml(p4)}">Pillar 4: ${escapeHtml(p4)}</span>
  </div>
  <div class="operator-alert operator-alert--${tone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      <p class="operator-alert__detail">${escapeHtml(view.detail)}</p>
    </div>
    ${retry}
  </div>${renderFourPillarTable(view.rows || [], view.pillar4Label || "")}`;
}
