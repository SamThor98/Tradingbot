/**
 * Pure Ready-Bench renderer. Display only. Rails and names come from the API.
 */

import { escapeHtml, formatDecimal, safeText } from "./format.js";
import { tickerHubAnchor } from "./tickerHub.js";

const ZONE_COLORS = new Set(["red", "amber", "green", "blue", "teal", "muted"]);
const SAFE_HREF_RE = /^(#\/?|\/\?|\/api\/|\?)[^\s<>"'\\]*$/;

function money(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return formatDecimal(number, 2);
}

function pct(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}%`;
}

function daysLabel(block) {
  if (!block || block.calendar_days === null || block.calendar_days === undefined) return "—";
  const calendar = Number(block.calendar_days);
  const trading = Number(block.trading_days);
  const urgent = block.urgent ? " · urgent" : "";
  const tradingText = Number.isFinite(trading) ? ` / ${trading} trading` : "";
  return `${calendar} calendar${tradingText}${urgent}`;
}

function safeDeskHref(value) {
  const raw = String(value || "").trim();
  if (!raw) return "#filingIntelSection";
  const lowered = raw.toLowerCase();
  if (lowered.includes("javascript:") || lowered.includes("data:") || raw.startsWith("//")) {
    return "#filingIntelSection";
  }
  if (raw.startsWith("#") && /^#[A-Za-z][\w:-]*$/.test(raw)) return raw;
  if (SAFE_HREF_RE.test(raw)) return raw;
  return "#filingIntelSection";
}

function zoneBadge(zone) {
  const id = safeText(zone?.id || "unavailable");
  const label = safeText(zone?.label || "Unavailable");
  const rawColor = safeText(zone?.color || "muted");
  const color = ZONE_COLORS.has(rawColor) ? rawColor : "muted";
  return `<span class="ready-bench-zone ready-bench-zone--${escapeHtml(color)}" data-zone="${escapeHtml(id)}" aria-label="${escapeHtml(label)}">${escapeHtml(label)}</span>`;
}

function tagHtml(row) {
  const tags = Array.isArray(row?.tags) ? row.tags : [];
  if (!tags.length) return "";
  return tags
    .map((tag) => {
      const text = safeText(tag);
      const extra = text === "Cyclical exception" ? " ready-bench-tag--cyclical" : "";
      return `<span class="ready-bench-tag${extra}">${escapeHtml(text)}</span>`;
    })
    .join("");
}

function levelsHtml(row) {
  const floor =
    row.floor != null
      ? money(row.floor)
      : row.floor_low != null
        ? `${money(row.floor_low)}–${money(row.floor_high)}`
        : "—";
  const stop =
    row.stop != null
      ? money(row.stop)
      : row.stop_low != null
        ? `${money(row.stop_low)}–${money(row.stop_high)}`
        : row.stop_derived
          ? `${money(row.stop_used)} derived`
          : "—";
  const adds = Array.isArray(row.adds) && row.adds.length
    ? row.adds.map(money).join(", ")
    : Array.isArray(row.adds_zone) && row.adds_zone.length
      ? `${money(row.adds_zone[0])}–${money(row.adds_zone[row.adds_zone.length - 1])}`
      : "—";
  return `<div class="ready-bench-levels">
    <div><span>Floor</span> <strong class="mono-nums">${escapeHtml(floor)}</strong></div>
    <div><span>Starter</span> <strong class="mono-nums">${escapeHtml(money(row.starter_low))}–${escapeHtml(money(row.starter_high))}</strong></div>
    <div><span>Stop</span> <strong class="mono-nums">${escapeHtml(stop)}</strong></div>
    <div><span>Adds</span> <strong class="mono-nums">${escapeHtml(adds)}</strong></div>
  </div>`;
}

function sizingHtml(plan) {
  if (!plan || typeof plan !== "object") return "—";
  const adds = Array.isArray(plan.adds) ? plan.adds : [];
  const railBits = adds
    .map((item) => {
      const mark = item.within_add_rail ? "within +20% rail" : "outside +20% rail";
      return `${money(item.level)} ${mark}`;
    })
    .join("; ");
  return `<div class="ready-bench-sizing">
    <div>Risk/share <strong class="mono-nums">${escapeHtml(money(plan.risk_per_share))}</strong></div>
    <div>1/2 starter <strong class="mono-nums">${escapeHtml(String(plan.starter_risk_r ?? "—"))}R</strong></div>
    <div>+1/4 add <strong class="mono-nums">${escapeHtml(String(plan.add_risk_r ?? "—"))}R</strong></div>
    <div>Stop <strong class="mono-nums">${escapeHtml(
      typeof plan.hard_stop_pct === "number" ? `${plan.hard_stop_pct.toFixed(0)}%` : "—",
    )}</strong></div>
    <div>Size <strong class="mono-nums">${escapeHtml(
      typeof plan.size_scale_vs_normal === "number" ? `${plan.size_scale_vs_normal.toFixed(2)}x` : "—",
    )} normal starter</strong></div>
    <div class="ready-bench-rail">${escapeHtml(railBits || "No add rail")}</div>
  </div>`;
}

function filingHtml(row) {
  const intel = row?.filing_intel && typeof row.filing_intel === "object" ? row.filing_intel : {};
  const count = Number(intel.event_count) || 0;
  const href = safeDeskHref(intel.ui_href || intel.ui_anchor || "#filingIntelSection");
  const apiHref = safeText(intel.api_href || "");
  const latest = intel.latest_headline ? " · " + safeText(intel.latest_headline) : "";
  const date = intel.latest_event_date ? " " + safeText(intel.latest_event_date) : "";
  const visible = `${String(count)} events${date}${latest}`;
  return `<a class="ready-bench-filing" href="${escapeHtml(href)}" aria-label="${escapeHtml(visible)}. Filing Intel for ${escapeHtml(safeText(row.ticker))}">
    ${escapeHtml(visible)}
  </a>
  <div class="muted ready-bench-api">${escapeHtml(apiHref)}</div>`;
}

export function readyBenchView(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      headline: "Ready bench unavailable.",
      detail: safeText(envelope?.error || envelope?.user_message || "Could not read the ready bench."),
      retry: true,
      data: {},
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  if (data.config_error) {
    return {
      state: "error",
      headline: "Ready bench config could not be read.",
      detail: safeText(data.config_error),
      retry: true,
      data,
    };
  }
  const rows = Array.isArray(data.rows) ? data.rows : [];
  if (!rows.length) {
    return {
      state: "empty",
      headline: "No bench names on file.",
      detail: "This desk stays empty until the versioned ready-bench config is available. Display only.",
      retry: false,
      data,
    };
  }
  return {
    state: "success",
    headline: data.iwm_gate?.state === "CASH" ? "CASH" : "RISK_ON",
    detail: "Display only. Nothing here places or prepares an order.",
    retry: false,
    data,
  };
}

function railsStrip(rails) {
  if (!rails || typeof rails !== "object") return "";
  return `<dl class="ready-bench-rails" aria-label="B0 IWM rails">
    <div><dt>System</dt><dd>${escapeHtml(safeText(rails.system))}</dd></div>
    <div><dt>Direction</dt><dd>${escapeHtml(safeText(rails.direction))}</dd></div>
    <div><dt>Slots</dt><dd>${escapeHtml(safeText(rails.max_slots_label || `${rails.min_slots}-${rails.max_slots}`))}</dd></div>
    <div><dt>Hard stop</dt><dd>${escapeHtml(pct(rails.default_hard_stop_pct ?? rails.hard_stop_pct))}</dd></div>
    <div><dt>Tier 1 stop</dt><dd>${escapeHtml(pct(rails.tier1_hard_stop_pct ?? -25))}</dd></div>
    <div><dt>Tier 1 size</dt><dd>${escapeHtml(
      typeof rails.tier1_size_scale === "number" ? `${rails.tier1_size_scale.toFixed(2)}x` : "0.48x",
    )}</dd></div>
    <div><dt>Risk / trade</dt><dd>${escapeHtml(pct(rails.risk_per_trade_pct ?? 2))}</dd></div>
    <div><dt>Max position</dt><dd>${escapeHtml(pct(rails.max_position_pct))}</dd></div>
    <div><dt>Add rail</dt><dd>+${escapeHtml(safeText(rails.add_max_above_entry_pct))}%</dd></div>
    <div><dt>Pre-earnings trim</dt><dd>${rails.pre_earnings_trim ? "Yes" : "No"}</dd></div>
    <div class="ready-bench-rails-plan"><dt>Sizing</dt><dd>${escapeHtml(safeText(rails.sizing_plan))}</dd></div>
    <div class="ready-bench-rails-plan"><dt>Tier stops</dt><dd>${escapeHtml(
      safeText(
        rails.rails_note ||
          "Tier 1: -25% hard stop and 0.48x starter size so dollar risk matches a -12% stop at normal size (2% risk rule). Tiers 2-4: -12% and 1.0x. Display & planning only — no order execution.",
      ),
    )}</dd></div>
  </dl>`;
}

function gateHtml(gate, banner) {
  const state = safeText(gate?.state || "CASH");
  const tone = gate?.gate_open ? "ok" : "bad";
  const cash = banner
    ? `<div class="ready-bench-banner" role="alert">${escapeHtml(safeText(banner))}</div>`
    : "";
  return `${cash}<p class="ready-bench-gate">
    <span class="ready-bench-pill ready-bench-pill--${tone}" aria-label="IWM gate ${escapeHtml(state)}">${escapeHtml(state)}</span>
    IWM <strong class="mono-nums">${escapeHtml(money(gate?.last_close))}</strong>
    vs 200-day SMA <strong class="mono-nums">${escapeHtml(money(gate?.sma200))}</strong>
    (${escapeHtml(pct(gate?.pct_gap))})
    as of ${escapeHtml(safeText(gate?.as_of))}
  </p>`;
}

function candidatesHtml(data) {
  const rows = Array.isArray(data?.four_pillar_candidates) ? data.four_pillar_candidates : [];
  const label = safeText(data?.pillar_4_label || "Business about to inflect");
  if (!rows.length) {
    return `<section class="ready-bench-candidates" aria-label="Four-pillar candidates">
      <h3>Four-pillar candidates</h3>
      <p class="muted">No ranked four-pillar candidates on file. Display only. Ready Bench config is not rewritten.</p>
    </section>`;
  }
  const body = rows
    .map((row) => {
      const briefUrl = String(row?.brief_url || "").trim();
      const briefCell = briefUrl
        ? `<a href="${escapeHtml(safeDeskHref(briefUrl))}">Brief</a>`
        : "—";
      return `<tr data-candidate="${escapeHtml(safeText(row.ticker))}">
        <th scope="row">${escapeHtml(safeText(row.ticker))}${row.bench_member ? " · bench" : ""}</th>
        <td class="mono-nums">${escapeHtml(safeText(row.rank ?? "—"))}</td>
        <td class="mono-nums">${escapeHtml(safeText(row.pillars_passed ?? "—"))}/4</td>
        <td>${escapeHtml(safeText(row.catalyst_tier ?? "—"))}</td>
        <td class="mono-nums">${escapeHtml(safeText(row.flow_score ?? "—"))}</td>
        <td>${escapeHtml(safeText(row.summary))}</td>
        <td>${briefCell}</td>
      </tr>`;
    })
    .join("");
  return `<section class="ready-bench-candidates" aria-label="Four-pillar candidates">
    <h3>Four-pillar candidates</h3>
    <p class="muted">Ranked for this desk from the latest four-pillar screen. Pillar 4: ${escapeHtml(label)}. Display only.</p>
    <div class="ready-bench-table-wrap">
      <table class="ready-bench-table ready-bench-candidates-table">
        <caption class="visually-hidden">Four-pillar candidates for the Ready Bench desk</caption>
        <thead>
          <tr>
            <th scope="col">Ticker</th>
            <th scope="col">Rank</th>
            <th scope="col">Pillars</th>
            <th scope="col">Tier</th>
            <th scope="col">Flow</th>
            <th scope="col">Summary</th>
            <th scope="col">Brief</th>
          </tr>
        </thead>
        <tbody>${body}</tbody>
      </table>
    </div>
  </section>`;
}

function tableHtml(rows) {
  const body = rows
    .map((row) => {
      const dist = row.distances || {};
      return `<tr data-ticker="${escapeHtml(safeText(row.ticker))}" tabindex="0">
        <th scope="row">${tickerHubAnchor(row.ticker, safeText(row.ticker))} ${tagHtml(row)}</th>
        <td class="mono-nums">${escapeHtml(money(row.last_close))}<div class="muted">${escapeHtml(safeText(row.last_date))}${row.stale ? " · stale" : ""}</div></td>
        <td>${levelsHtml(row)}<div class="muted">Stop ${escapeHtml(
          typeof row.hard_stop_pct === "number" ? `${row.hard_stop_pct.toFixed(0)}%` : "—",
        )} · ${escapeHtml(
          typeof row.size_scale_vs_normal === "number" ? `${row.size_scale_vs_normal.toFixed(2)}x` : "1.00x",
        )} starter</div></td>
        <td>${zoneBadge(row.zone_status)}</td>
        <td class="mono-nums">${escapeHtml(pct(dist.floor_pct))} / ${escapeHtml(pct(dist.starter_pct))} / ${escapeHtml(pct(dist.stop_pct))} / ${escapeHtml(pct(dist.next_add_pct))}</td>
        <td>${escapeHtml(safeText(row.action_label))}<div class="muted">${escapeHtml(daysLabel(row.days_to_trim))}</div></td>
        <td>${sizingHtml(row.sizing_plan_r)}</td>
        <td>${filingHtml(row)}</td>
      </tr>`;
    })
    .join("");
  return `<div class="ready-bench-table-wrap">
    <table class="ready-bench-table">
      <caption class="visually-hidden">Ready bench names, display only</caption>
      <thead>
        <tr>
          <th scope="col">Ticker</th>
          <th scope="col">Last close</th>
          <th scope="col">Floor / starter / stop / adds</th>
          <th scope="col">Zone</th>
          <th scope="col">Distance % floor / starter / stop / add</th>
          <th scope="col">Earnings / trim</th>
          <th scope="col">1/2 + 1/4 R plan</th>
          <th scope="col">Filing Intel</th>
        </tr>
      </thead>
      <tbody>${body}</tbody>
    </table>
  </div>`;
}

export function readyBenchHtml(view) {
  const tone = view.state === "error" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-ready-bench-retry>Retry</button>`
    : "";
  const data = view.data || {};
  const body =
    view.state === "success"
      ? `${gateHtml(data.iwm_gate, data.cash_banner)}${railsStrip(data.rails)}${tableHtml(data.rows || [])}${candidatesHtml(data)}`
      : view.state === "empty"
        ? candidatesHtml(data)
        : "";
  return `<div class="operator-alert operator-alert--${tone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      <p class="operator-alert__detail">${escapeHtml(view.detail)}</p>
    </div>
    ${retry}
  </div>
  <p class="ready-bench-display-flag">Display only · execution disabled</p>
  ${body}`;
}
