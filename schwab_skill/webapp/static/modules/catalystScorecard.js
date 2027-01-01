/**
 * Read-only view of the catalyst-call scorecard.
 * The main number is mean excess return over SPY for the 20 sessions
 * after each event, and it appears only once 24 calls have resolved.
 * Brier score is secondary. Theme-watch rows stay off the score.
 * Pillar scores, Sam confidence, and Pillar 1 sub-items are optional.
 */

import { escapeHtml, safeText } from "./format.js";
import { tickerHubAnchor } from "./tickerHub.js";

export const FIRST_READ_RESOLVED = 24;
export const BRIER_COIN_FLIP = 0.25;

function formatExcess(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  const pct = number * 100;
  const sign = pct > 0 ? "+" : "";
  return `${sign}${pct.toFixed(2)}%`;
}

function formatPctPoints(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}%`;
}

function formatBrier(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return number.toFixed(3);
}

function formatMark(value) {
  if (value == null || value === "") return "—";
  if (typeof value === "boolean") return value ? "yes" : "no";
  return String(value);
}

function emptySplitBucket() {
  return {
    count: 0,
    resolved_count: 0,
    mean_excess_20d_vs_spy_pct: null,
    brier: null,
    brier_count: 0,
  };
}

function splitFromData(data) {
  const split = data?.all_four_high_split;
  if (!split || typeof split !== "object") {
    return { all_four_high: emptySplitBucket(), not_all_four_high: emptySplitBucket() };
  }
  return {
    all_four_high: split.all_four_high && typeof split.all_four_high === "object"
      ? split.all_four_high
      : emptySplitBucket(),
    not_all_four_high: split.not_all_four_high && typeof split.not_all_four_high === "object"
      ? split.not_all_four_high
      : emptySplitBucket(),
  };
}

function themeWatchEntries(data) {
  const block = data?.theme_watches;
  if (Array.isArray(block)) return block;
  if (block && Array.isArray(block.entries)) return block.entries;
  return [];
}

function progressCopy(resolved, firstReadAt) {
  return `${resolved} / ${firstReadAt} resolved — first read at ${firstReadAt}`;
}

export function scorecardView(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      headline: "Scorecard unavailable.",
      detail: safeText(envelope?.error || envelope?.user_message || "Could not read the catalyst journal."),
      retry: true,
      mean: null,
      calls: [],
      entries: [],
      themeWatches: [],
      brier: null,
      brierCount: 0,
      allFourHighSplit: splitFromData({}),
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  if (data.error) {
    return {
      state: "error",
      headline: "Scorecard file could not be read.",
      detail: safeText(data.error),
      retry: true,
      mean: null,
      calls: [],
      entries: [],
      themeWatches: [],
      brier: null,
      brierCount: 0,
      allFourHighSplit: splitFromData({}),
    };
  }
  const calls = Array.isArray(data.calls) ? data.calls : [];
  const entries = Array.isArray(data.entries) ? data.entries : [];
  const themeWatches = themeWatchEntries(data);
  const firstReadAt = Number(data.first_read_threshold || data.first_read_at) || FIRST_READ_RESOLVED;
  const resolved = Number(data.resolved_count) || 0;
  const brier = data.brier == null ? null : Number(data.brier);
  const brierCount = Number(data.brier_count) || 0;
  const remaining = Number.isFinite(Number(data.remaining_for_first_read))
    ? Number(data.remaining_for_first_read)
    : Math.max(0, firstReadAt - resolved);
  if (!data.call_count && !themeWatches.length) {
    return {
      state: "empty",
      headline: "No catalyst journal on file.",
      detail:
        "This panel stays empty until a scorecard or journal file is available. It is read only and does not place trades.",
      retry: false,
      mean: null,
      calls: [],
      entries: [],
      themeWatches: [],
      resolved: 0,
      firstReadAt,
      remaining,
      brier: null,
      brierCount: 0,
      progress: progressCopy(0, firstReadAt),
      allFourHighSplit: splitFromData({}),
    };
  }
  const shared = {
    retry: false,
    calls,
    entries,
    themeWatches,
    resolved,
    firstReadAt,
    remaining,
    brier: Number.isFinite(brier) ? brier : null,
    brierCount,
    progress: progressCopy(resolved, firstReadAt),
    preFirstRead: !data.ready,
    allFourHighSplit: splitFromData(data),
  };
  if (!data.ready) {
    return {
      ...shared,
      state: "partial",
      headline: `${resolved} of ${firstReadAt} resolved calls.`,
      detail:
        "The first read of excess return over SPY waits for 24 resolved calls. A call resolves after the 20 sessions that follow the event. Sample is pre-first-read.",
      mean: null,
    };
  }
  return {
    ...shared,
    state: "success",
    headline: formatExcess(data.mean_excess_return_20d),
    detail: `Mean excess return over SPY across the 20 sessions after each event. ${resolved} resolved calls.`,
    mean: Number(data.mean_excess_return_20d),
  };
}

function callRows(calls) {
  if (!calls.length) return "";
  const rows = calls
    .map((row) => {
      const excess = row?.resolved ? formatExcess(row.excess_return_20d) : "Not resolved";
      return `<tr>
        <td>${tickerHubAnchor(row?.ticker, safeText(row?.ticker || "—"))}</td>
        <td>${escapeHtml(safeText(row?.event_date || "—"))}</td>
        <td>${escapeHtml(safeText(row?.event || "—"))}</td>
        <td class="mono-nums">${escapeHtml(excess)}</td>
      </tr>`;
    })
    .join("");
  return `<div class="catalyst-journal-scroll" role="region" tabindex="0" aria-label="Catalyst calls table">
    <table class="catalyst-scorecard-table">
    <caption class="visually-hidden">Catalyst calls, read only</caption>
    <thead><tr><th scope="col">Ticker</th><th scope="col">Event</th><th scope="col">What</th><th scope="col">Excess vs SPY, 20 sessions</th></tr></thead>
    <tbody>${rows}</tbody>
  </table>
  </div>`;
}

const TIER_BADGE_LABELS = Object.freeze({
  1: "T1 Binary",
  2: "T2 Major",
  3: "T3 Minor",
  4: "T4 Noise — dip buy banned",
});

function catalystTierCell(row) {
  const tier = Number(row?.catalyst_tier);
  if (![1, 2, 3, 4].includes(tier)) {
    return "—";
  }
  const label = row?.catalyst_tier_label || TIER_BADGE_LABELS[tier];
  const badge = `<span class="catalyst-tier-badge catalyst-tier-${tier}" data-catalyst-tier="${tier}">${escapeHtml(label)}</span>`;
  if (tier === 4 || row?.dip_buy_banned) {
    return `${badge} <span class="catalyst-tier-noise">noise / dip buy banned</span>`;
  }
  return badge;
}

function entryRows(entries) {
  if (!entries.length) return "";
  const rows = entries
    .map((row) => {
      const excess = row?.resolved ? formatPctPoints(row.excess_20d_vs_spy_pct) : "Pending";
      const odds = row?.odds_bullish_pct == null || row?.odds_bullish_pct === ""
        ? "—"
        : `${escapeHtml(safeText(row.odds_bullish_pct))}%`;
      const badge = row?.all_four_high
        ? `<span class="catalyst-all-four-high-badge">All-4-High</span>`
        : "—";
      return `<tr>
        <td>${escapeHtml(safeText(row?.ticker || "—"))}</td>
        <td>${escapeHtml(safeText(row?.date_logged || "—"))}</td>
        <td>${escapeHtml(safeText(row?.catalyst_type || row?.entry_type || "—"))}</td>
        <td>${catalystTierCell(row)}</td>
        <td>${escapeHtml(safeText(row?.catalyst_detail || "—"))}</td>
        <td class="mono-nums">${odds}</td>
        <td>${escapeHtml(safeText(row?.outcome || (row?.resolved ? "Resolved" : "Pending")))}</td>
        <td class="mono-nums">${escapeHtml(excess)}</td>
        <td class="mono-nums">${escapeHtml(formatMark(row?.pillar_capital_flows))}</td>
        <td class="mono-nums">${escapeHtml(formatMark(row?.pillar_price_action))}</td>
        <td class="mono-nums">${escapeHtml(formatMark(row?.pillar_catalyst_significance))}</td>
        <td class="mono-nums">${escapeHtml(formatMark(row?.pillar_business_inflection ?? row?.pillar_quality_growth))}</td>
        <td>${escapeHtml(formatMark(row?.sam_confidence))}</td>
        <td>${badge}</td>
        <td class="mono-nums">${escapeHtml(formatMark(row?.p1_heavy_up_volume))}</td>
        <td>${escapeHtml(formatMark(row?.p1_key_levels_eaten))}</td>
        <td class="mono-nums">${escapeHtml(formatMark(row?.p1_insider_form4))}</td>
        <td>${escapeHtml(formatMark(row?.p1_stock_personality))}</td>
      </tr>`;
    })
    .join("");
  return `<div class="catalyst-journal-scroll" role="region" tabindex="0" aria-label="Catalyst calls table">
    <table class="catalyst-scorecard-table catalyst-journal-table">
    <caption class="visually-hidden">Scored and pending catalyst calls, read only</caption>
    <thead><tr>
      <th scope="col">Ticker</th><th scope="col">Logged</th><th scope="col">Type</th><th scope="col">Catalyst Tier</th><th scope="col">Detail</th><th scope="col">Odds</th><th scope="col">Outcome</th><th scope="col">Excess vs SPY, 20 sessions</th>
      <th scope="col">P1 Flows</th><th scope="col">P2 Price</th><th scope="col">P3 Catalyst</th><th scope="col">P4 Inflection</th>
      <th scope="col">Sam Confidence</th><th scope="col">All-4-High</th>
      <th scope="col">(a) Up-Day Vol</th><th scope="col">(b) Levels Eaten</th>
      <th scope="col" title="Form 4 insider buying is usually noise">(c) Form 4 <span class="catalyst-form4-noise">usually noise</span></th>
      <th scope="col">(d) Personality</th>
    </tr></thead>
    <tbody>${rows}</tbody>
  </table>
  </div>`;
}

function themeWatchBlock(themeWatches) {
  if (!themeWatches.length) return "";
  const rows = themeWatches
    .map((row) => {
      return `<tr>
        <td>${escapeHtml(safeText(row?.ticker || "—"))}</td>
        <td>${escapeHtml(safeText(row?.date_logged || "—"))}</td>
        <td>${escapeHtml(safeText(row?.catalyst_type || "theme_watch"))}</td>
        <td>${escapeHtml(safeText(row?.catalyst_detail || "—"))}</td>
        <td>${escapeHtml(safeText(row?.expected_date_or_window || "—"))}</td>
      </tr>`;
    })
    .join("");
  return `<details class="catalyst-theme-watch">
    <summary>Theme Watch (excluded from scoring) · ${themeWatches.length}</summary>
    <p class="muted">These rows are tracked separately and do not enter excess return, hit rate, resolved count, or Brier score.</p>
    <div class="catalyst-journal-scroll" role="region" tabindex="0" aria-label="Theme watch rows excluded from scoring">
    <table class="catalyst-scorecard-table">
      <caption class="visually-hidden">Theme watch rows excluded from scoring</caption>
      <thead><tr><th scope="col">Ticker</th><th scope="col">Logged</th><th scope="col">Type</th><th scope="col">Detail</th><th scope="col">Window</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>
    </div>
  </details>`;
}

function kpiStrip(view) {
  if (view.state === "error" || view.state === "empty") return "";
  const excessLabel = view.mean == null ? "—" : formatExcess(view.mean);
  const brierLabel = view.brier == null ? "—" : formatBrier(view.brier);
  const firstReadNote = view.preFirstRead ? "Pre-first-read sample" : "First read ready";
  return `<div class="catalyst-scorecard-kpis">
    <div class="kpi-tile catalyst-scorecard-kpi">
      <div class="health-label">20-session excess vs SPY</div>
      <div class="health-value mono-nums">${escapeHtml(excessLabel)}</div>
      <div class="muted">${escapeHtml(firstReadNote)}</div>
    </div>
    <div class="kpi-tile catalyst-scorecard-kpi">
      <div class="health-label">Brier score</div>
      <div class="health-value mono-nums">${escapeHtml(brierLabel)}</div>
      <div class="muted">${escapeHtml(String(view.brierCount || 0))} resolved · ${BRIER_COIN_FLIP} = coin flip · lower is better</div>
    </div>
  </div>
  <p class="catalyst-scorecard-progress" data-first-read-progress>${escapeHtml(view.progress || "")}</p>`;
}

function splitBucketHtml(label, bucket) {
  const resolved = Number(bucket?.resolved_count) || 0;
  const count = Number(bucket?.count) || 0;
  const mean = bucket?.mean_excess_20d_vs_spy_pct == null
    ? "—"
    : formatPctPoints(bucket.mean_excess_20d_vs_spy_pct);
  const brier = bucket?.brier == null ? "—" : formatBrier(bucket.brier);
  const brierCount = Number(bucket?.brier_count) || 0;
  return `<div class="kpi-tile catalyst-scorecard-kpi">
      <div class="health-label">${escapeHtml(label)}</div>
      <div class="health-value mono-nums">${escapeHtml(mean)}</div>
      <div class="muted">${escapeHtml(String(resolved))} resolved of ${escapeHtml(String(count))} · Brier ${escapeHtml(brier)} (${escapeHtml(String(brierCount))})</div>
    </div>`;
}

function splitStrip(view) {
  if (view.state === "error" || view.state === "empty") return "";
  const split = view.allFourHighSplit || splitFromData({});
  return `<div class="catalyst-all-four-split" data-all-four-high-split>
    <div class="catalyst-all-four-split__title">All-Four-High vs Other</div>
    <div class="catalyst-scorecard-kpis catalyst-all-four-split__grid">
      ${splitBucketHtml("All-Four-High", split.all_four_high)}
      ${splitBucketHtml("Other", split.not_all_four_high)}
    </div>
  </div>`;
}

export function scorecardHtml(view) {
  const tone = view.state === "error" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-scorecard-retry>Retry</button>`
    : "";
  const table = (view.entries && view.entries.length)
    ? entryRows(view.entries)
    : callRows(view.calls || []);
  return `<div class="operator-alert operator-alert--${tone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      <p class="operator-alert__detail">${escapeHtml(view.detail)}</p>
    </div>
    ${retry}
  </div>${kpiStrip(view)}${splitStrip(view)}${table}${themeWatchBlock(view.themeWatches || [])}`;
}

function journalEntries(view) {
  if (Array.isArray(view?.entries) && view.entries.length) return view.entries;
  if (Array.isArray(view?.calls) && view.calls.length) {
    return view.calls.map((row) => ({
      ticker: row?.ticker,
      date_logged: row?.event_date,
      catalyst_type: row?.event,
      catalyst_detail: row?.event,
      resolved: Boolean(row?.resolved),
      excess_20d_vs_spy_pct:
        row?.excess_return_20d == null ? null : Number(row.excess_return_20d) * 100,
      outcome: row?.resolved ? "resolved" : "pending",
    }));
  }
  return [];
}

function outcomePill(row) {
  const excess = Number(row?.excess_20d_vs_spy_pct);
  const raw = String(row?.outcome || "").toLowerCase();
  if (!row?.resolved) {
    return `<span class="term-badge term-badge-scratch">OPEN</span>`;
  }
  if (raw.includes("win") || raw === "up" || (Number.isFinite(excess) && excess > 0.5)) {
    return `<span class="term-badge term-badge-win">WIN</span>`;
  }
  if (raw.includes("loss") || raw === "down" || (Number.isFinite(excess) && excess < -0.5)) {
    return `<span class="term-badge term-badge-loss">LOSS</span>`;
  }
  return `<span class="term-badge term-badge-scratch">SCRATCH</span>`;
}

function pillarBadges(row) {
  const p1 = formatMark(row?.pillar_capital_flows);
  const p2 = formatMark(row?.pillar_price_action);
  const p3 = formatMark(row?.pillar_catalyst_significance);
  const p4 = formatMark(row?.pillar_business_inflection ?? row?.pillar_quality_growth);
  const led = (label, mark) => {
    const pass = String(mark).toLowerCase() === "yes" || (Number(mark) >= 4 && Number.isFinite(Number(mark)));
    return `<span class="term-pled${pass ? " pass" : ""}" title="Pillar ${label}">${escapeHtml(label)}</span>`;
  };
  return `<span class="term-pillar-leds">${led("P1", p1)}${led("P2", p2)}${led("P3", p3)}${led("P4", p4)}</span>`;
}

function zoneStatusCell(row) {
  const entry = Number(row?.entry_price ?? row?.plan_entry);
  const stop = Number(row?.stop_price ?? row?.plan_stop);
  const last = Number(row?.reference_close ?? row?.last_price);
  let pill = "zone-muted";
  let label = "—";
  if (Number.isFinite(entry) && Number.isFinite(last)) {
    if (Number.isFinite(stop) && last <= stop) {
      pill = "zone-stop";
      label = "STOP";
    } else if (last < entry * 0.99) {
      pill = "zone-warn";
      label = "BELOW";
    } else if (last > entry * 1.02) {
      pill = "zone-above";
      label = "ABOVE";
    } else {
      pill = "zone-buy";
      label = "IN ZONE";
    }
  }
  const left = Number.isFinite(entry) && Number.isFinite(stop) ? Math.min(entry, stop) : entry;
  const right = Number.isFinite(entry) && Number.isFinite(stop) ? Math.max(entry, stop) : entry * 1.08;
  const dot =
    Number.isFinite(entry) && Number.isFinite(last) && right > left
      ? Math.max(4, Math.min(96, ((last - left) / (right - left)) * 100))
      : 50;
  const bandLeft = Number.isFinite(entry) && Number.isFinite(stop) ? (Math.min(entry, stop) - left) / (right - left) : 0;
  const bandWidth = Number.isFinite(entry) && Number.isFinite(stop) ? Math.abs(entry - stop) / (right - left) : 0.35;
  return `<div class="term-zone-bar">
    <div class="term-zone-track">
      <div class="term-zone-buy-band" style="left:${Math.max(0, bandLeft * 100).toFixed(1)}%;width:${Math.max(8, bandWidth * 100).toFixed(1)}%"></div>
      <div class="term-zone-price-dot" style="left:${dot.toFixed(1)}%"></div>
    </div>
    <span class="term-badge ${escapeHtml(pill)}">${escapeHtml(label)}</span>
  </div>`;
}

function catalystCountdownCell(row) {
  const days = row?.days_until_catalyst ?? row?.catalyst_days ?? row?.trim_days;
  const n = Number(days);
  if (Number.isFinite(n)) {
    const cls = n <= 7 ? "term-tl-days soon" : "term-tl-days";
    return `<span class="${cls} mono">${escapeHtml(String(n))}d</span>`;
  }
  const win = row?.expected_date_or_window || row?.trim_date || "—";
  return `<span class="muted">${escapeHtml(safeText(win))}</span>`;
}

export function journalMetricsFromView(view, { upcoming14d = null } = {}) {
  const rows = journalEntries(view);
  const active = rows.filter((row) => !row?.resolved).length;
  const resolved = Number(view?.resolved) || rows.filter((row) => row?.resolved).length;
  const wins = rows.filter((row) => {
    if (!row?.resolved) return false;
    const excess = Number(row?.excess_20d_vs_spy_pct);
    const raw = String(row?.outcome || "").toLowerCase();
    return raw.includes("win") || raw === "up" || (Number.isFinite(excess) && excess > 0.5);
  }).length;
  const hitRate = resolved > 0 ? Math.round((wins / resolved) * 1000) / 10 : null;
  const avgBench =
    view?.mean == null
      ? view?.preFirstRead
        ? null
        : null
      : Number(view.mean);
  return {
    active,
    resolved,
    hitRate,
    avgBench,
    avgBenchLabel: view?.mean == null ? "—" : formatExcess(view.mean),
    upcoming14d: upcoming14d == null ? "—" : String(upcoming14d),
    progress: view?.progress || "",
  };
}

export function journalTerminalKpiHtml(metrics) {
  const hit = metrics.hitRate == null ? "—" : `${metrics.hitRate.toFixed(1)}%`;
  return `<div class="term-kpi-strip" id="journalTerminalKpis" role="group" aria-label="Journal KPIs">
    <div class="term-kpi term-kpi-cyan">
      <span class="term-kpi-lbl">Active calls</span>
      <span class="term-kpi-val" id="journalKpiActive">${escapeHtml(String(metrics.active))}</span>
      <span class="term-kpi-sub">Open catalyst positions</span>
    </div>
    <div class="term-kpi term-kpi-emerald">
      <span class="term-kpi-lbl">Resolved calls</span>
      <span class="term-kpi-val" id="journalKpiResolved">${escapeHtml(String(metrics.resolved))}</span>
      <span class="term-kpi-sub">${escapeHtml(metrics.progress || "20-session window")}</span>
    </div>
    <div class="term-kpi term-kpi-amber">
      <span class="term-kpi-lbl">Hit rate</span>
      <span class="term-kpi-val" id="journalKpiHitRate">${escapeHtml(hit)}</span>
      <span class="term-kpi-sub">WIN vs resolved</span>
    </div>
    <div class="term-kpi term-kpi-cyan">
      <span class="term-kpi-lbl">Avg return vs SPY</span>
      <span class="term-kpi-val" id="journalKpiAvgBench">${escapeHtml(metrics.avgBenchLabel)}</span>
      <span class="term-kpi-sub">20-session excess</span>
    </div>
    <div class="term-kpi term-kpi-amber">
      <span class="term-kpi-lbl">Upcoming catalysts</span>
      <span class="term-kpi-val" id="journalKpiUpcoming">${escapeHtml(metrics.upcoming14d)}</span>
      <span class="term-kpi-sub">Next 14 days · Tier 1–2</span>
    </div>
  </div>`;
}

export function journalActiveTableHtml(entries) {
  const rows = (Array.isArray(entries) ? entries : []).filter((row) => !row?.resolved);
  if (!rows.length) {
    return `<p class="muted journal-terminal-empty">No active catalyst calls. Log a new entry with <kbd>n</kbd>.</p>`;
  }
  const body = rows
    .map((row) => {
      const ticker = safeText(row?.ticker || "—");
      const entryPx = row?.entry_price ?? row?.plan_entry ?? row?.reference_close;
      const lastPx = row?.last_price ?? row?.reference_close ?? "—";
      return `<tr data-journal-row data-ticker="${escapeHtml(ticker)}" tabindex="-1">
        <td><strong class="mono">${escapeHtml(ticker)}</strong> ${catalystTierCell(row)}</td>
        <td class="mono-nums">${catalystCountdownCell(row)}</td>
        <td class="mono-nums num">${escapeHtml(formatMark(entryPx))} → ${escapeHtml(formatMark(lastPx))}</td>
        <td>${zoneStatusCell(row)}</td>
        <td>${pillarBadges(row)}</td>
      </tr>`;
    })
    .join("");
  return `<div class="term-table-wrap" role="region" aria-label="Active catalyst calls">
    <table class="term-table journal-active-table">
      <thead><tr>
        <th scope="col">Ticker</th><th scope="col">Catalyst</th><th scope="col" class="num">Entry → Last</th>
        <th scope="col">Zone</th><th scope="col">P1–P4</th>
      </tr></thead>
      <tbody>${body}</tbody>
    </table>
  </div>`;
}

export function journalResolvedTableHtml(entries) {
  const rows = (Array.isArray(entries) ? entries : []).filter((row) => row?.resolved);
  if (!rows.length) {
    return `<p class="muted journal-terminal-empty">No resolved calls yet. First read waits for 24 resolved names.</p>`;
  }
  const body = rows
    .map((row) => {
      const ticker = safeText(row?.ticker || "—");
      const excess = formatPctPoints(row?.excess_20d_vs_spy_pct);
      const lesson = safeText(row?.catalyst_detail || row?.notes || row?.lesson || "—");
      return `<tr data-journal-row data-ticker="${escapeHtml(ticker)}" tabindex="-1">
        <td><strong class="mono">${escapeHtml(ticker)}</strong></td>
        <td>${outcomePill(row)}</td>
        <td class="mono-nums num">${escapeHtml(excess)}</td>
        <td class="mono-nums num">${escapeHtml(excess)}</td>
        <td>${escapeHtml(lesson)}</td>
      </tr>`;
    })
    .join("");
  return `<div class="term-table-wrap" role="region" aria-label="Resolved catalyst calls">
    <table class="term-table journal-resolved-table">
      <thead><tr>
        <th scope="col">Ticker</th><th scope="col">Outcome</th><th scope="col" class="num">Return</th>
        <th scope="col" class="num">Excess vs SPY</th><th scope="col">Lesson</th>
      </tr></thead>
      <tbody>${body}</tbody>
    </table>
  </div>`;
}

export function journalTerminalPanelsHtml(view) {
  const entries = journalEntries(view);
  return `${journalActiveTableHtml(entries)}${journalResolvedTableHtml(entries)}`;
}
