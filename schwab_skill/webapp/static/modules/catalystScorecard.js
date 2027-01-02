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

const CATALYST_TYPE_LABELS = Object.freeze({
  thesis_hold: "Thesis",
  pdufa: "PDUFA",
  earnings: "Earnings",
  phase3: "Phase 3",
  phase_3: "Phase 3",
  investor_day: "Investor day",
  price_target: "Price target",
  fda: "FDA",
  upgrade: "Upgrade",
  theme: "Theme",
  theme_watch: "Theme watch",
  product: "Product",
});

function humanizeCatalystType(value) {
  const raw = safeText(value).trim();
  if (!raw || raw === "—" || raw === "-") return "";
  const key = raw.toLowerCase().replace(/[\s-]+/g, "_");
  if (CATALYST_TYPE_LABELS[key]) return CATALYST_TYPE_LABELS[key];
  if (/^[a-z0-9]+(?:_[a-z0-9]+)+$/i.test(raw) || /^[A-Z0-9]+(?:_[A-Z0-9]+)+$/.test(raw)) {
    return key
      .split("_")
      .filter(Boolean)
      .map((part) => (part === "pdufa" || part === "fda" ? part.toUpperCase() : part.charAt(0).toUpperCase() + part.slice(1)))
      .join(" ");
  }
  return raw;
}

function truncateDetail(text, max = 48) {
  const clean = safeText(text).replace(/\s+/g, " ").trim();
  if (!clean || clean === "—") return "";
  if (clean.length <= max) return clean;
  const cut = clean.slice(0, Math.max(1, max - 1));
  const lastSpace = cut.lastIndexOf(" ");
  const base = lastSpace >= 20 ? cut.slice(0, lastSpace) : cut;
  return `${base.replace(/[.,;:]+$/, "")}…`;
}

function detailCell(value) {
  const full = safeText(value).replace(/\s+/g, " ").trim();
  if (!full || full === "—") return "";
  const short = truncateDetail(full);
  if (full.length <= 48) {
    return `<span class="catalyst-detail-short" title="${escapeHtml(full)}" style="white-space:normal">${escapeHtml(full)}</span>`;
  }
  return `<details class="catalyst-detail-details" title="${escapeHtml(full)}" style="white-space:normal;max-width:16rem">
    <summary>${escapeHtml(short)}</summary>
    <div class="catalyst-detail-full" style="white-space:normal;padding-top:4px;line-height:1.4">${escapeHtml(full)}</div>
  </details>`;
}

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
      detail: "",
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
      detail: "",
      mean: null,
    };
  }
  return {
    ...shared,
    state: "success",
    headline: formatExcess(data.mean_excess_return_20d),
    detail: `Mean excess return over SPY. ${resolved} resolved calls.`,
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
        <td>${escapeHtml(humanizeCatalystType(row?.event) || safeText(row?.event || ""))}</td>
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
        <td>${escapeHtml(humanizeCatalystType(row?.catalyst_type || row?.entry_type))}</td>
        <td>${catalystTierCell(row)}</td>
        <td style="white-space:normal;max-width:16rem">${detailCell(row?.catalyst_detail)}</td>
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
        <td>${escapeHtml(humanizeCatalystType(row?.catalyst_type || "theme_watch"))}</td>
        <td style="white-space:normal;max-width:16rem">${detailCell(row?.catalyst_detail)}</td>
        <td>${escapeHtml(safeText(row?.expected_date_or_window || "—"))}</td>
      </tr>`;
    })
    .join("");
  return `<details class="catalyst-theme-watch">
    <summary>Theme watch · ${themeWatches.length}</summary>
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
