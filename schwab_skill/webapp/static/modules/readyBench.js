/**
 * Pure Ready-Bench renderer. Rails and names come from the API.
 */

import { escapeHtml, formatDecimal } from "./format.js";
import { displayReason } from "./humanize.js";
import { tickerHubAnchor } from "./tickerHub.js";

const ZONE_COLORS = new Set(["red", "amber", "green", "blue", "teal", "muted"]);
const SAFE_HREF_RE = /^(#\/?|\/\?|\/api\/|\?)[^\s<>"'\\]*$/;
const HEADLINE_MAX = 48;
const ZONE_SHORT = {
  between_starter_and_stop: "Near stop",
  "between starter and stop": "Near stop",
  in_buy_zone: "Buy zone",
  "in buy zone": "Buy zone",
  in_starter_zone: "Buy zone",
  "in starter zone": "Buy zone",
  above_buy_zone: "Above buy",
  "above buy zone": "Above buy",
  between_starter_and_add: "Above buy",
  "between starter and add": "Above buy",
  below_stop: "Below stop",
  "below stop": "Below stop",
  at_floor: "At floor",
  "at floor": "At floor",
  below_floor: "Below floor",
  "below floor": "Below floor",
  below_starter: "Below buy",
  "below starter": "Below buy",
  at_or_above_add: "At add",
  "at or above add": "At add",
  at_trim_target: "At trim",
  extended: "Extended",
  pullback: "Pullback",
  near_stop: "Near stop",
  "near stop": "Near stop",
};

function shown(value) {
  if (value === null || value === undefined) return "";
  const text = String(value).trim();
  if (!text || text === "-" || text === "\u2014") return "";
  return text;
}

function money(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "";
  return formatDecimal(number, 2);
}

function pct(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}%`;
}

function daysLabel(block) {
  if (!block || block.calendar_days === null || block.calendar_days === undefined) return "";
  const calendar = Number(block.calendar_days);
  const trading = Number(block.trading_days);
  const urgent = block.urgent ? " | urgent" : "";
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

function stripDisplayCopy(text) {
  return shown(text)
    .replace(/\s*Display\s*&\s*planning only[^.]*\.?/gi, "")
    .replace(/\s*Display only\.?/gi, "")
    .replace(/\s*B0_IWM rails\.?/gi, "")
    .replace(/\s+/g, " ")
    .trim();
}

function stripBrackets(text) {
  return shown(text)
    .replace(/\[([^[\]]*)\]/g, "$1")
    .replace(/[\[\]]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

function truncateHeadline(text, max = HEADLINE_MAX) {
  const clean = stripBrackets(text);
  if (!clean) return "";
  if (clean.length <= max) return clean;
  const cut = clean.slice(0, Math.max(1, max - 1));
  const lastSpace = cut.lastIndexOf(" ");
  const base = lastSpace >= 20 ? cut.slice(0, lastSpace) : cut;
  return `${base.replace(/[.,;:]+$/, "")}…`;
}

function zoneShortLabel(zone) {
  const id = shown(zone?.id || "").toLowerCase();
  const label = shown(zone?.label || "");
  if (!id && !label) return "";
  if (id === "unavailable" || id === "unmeasured" || id === "unknown") return "";
  if (/^(unavailable|unmeasured|unknown|missing)$/i.test(label)) return "";
  if (ZONE_SHORT[id]) return ZONE_SHORT[id];
  const labelKey = label.toLowerCase();
  if (ZONE_SHORT[labelKey]) return ZONE_SHORT[labelKey];
  if (label.length <= 16) return label;
  return truncateHeadline(label, 16);
}

function zoneBadge(zone) {
  const id = shown(zone?.id || "");
  const label = zoneShortLabel(zone);
  if (!label) return "";
  const rawColor = shown(zone?.color || "muted") || "muted";
  const color = ZONE_COLORS.has(rawColor) ? rawColor : "muted";
  return `<span class="ready-bench-zone ready-bench-zone--${escapeHtml(color)}" data-zone="${escapeHtml(id)}" aria-label="${escapeHtml(label)}">${escapeHtml(label)}</span>`;
}

function tagHtml(row) {
  const tags = Array.isArray(row?.tags) ? row.tags : [];
  if (!tags.length) return "";
  return tags
    .map((tag) => {
      const text = shown(tag);
      if (!text) return "";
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
        ? `${money(row.floor_low)}-${money(row.floor_high)}`
        : "";
  const stop =
    row.stop != null
      ? money(row.stop)
      : row.stop_low != null
        ? `${money(row.stop_low)}-${money(row.stop_high)}`
        : row.stop_derived
          ? `${money(row.stop_used)} derived`
          : "";
  const adds = Array.isArray(row.adds) && row.adds.length
    ? row.adds.map(money).join(", ")
    : Array.isArray(row.adds_zone) && row.adds_zone.length
      ? `${money(row.adds_zone[0])}-${money(row.adds_zone[row.adds_zone.length - 1])}`
      : "";
  const starter =
    money(row.starter_low) && money(row.starter_high)
      ? `${money(row.starter_low)}-${money(row.starter_high)}`
      : "";
  return `<div class="ready-bench-levels">
    ${floor ? `<div><span>Floor</span> <strong class="mono-nums">${escapeHtml(floor)}</strong></div>` : ""}
    ${starter ? `<div><span>Starter</span> <strong class="mono-nums">${escapeHtml(starter)}</strong></div>` : ""}
    ${stop ? `<div><span>Stop</span> <strong class="mono-nums">${escapeHtml(stop)}</strong></div>` : ""}
    ${adds ? `<div><span>Adds</span> <strong class="mono-nums">${escapeHtml(adds)}</strong></div>` : ""}
  </div>`;
}

function sizingHtml(plan) {
  if (!plan || typeof plan !== "object") return "";
  const adds = Array.isArray(plan.adds) ? plan.adds : [];
  const railBits = adds
    .map((item) => {
      const mark = item.within_add_rail ? "within +20% rail" : "outside +20% rail";
      return `${money(item.level)} ${mark}`;
    })
    .join("; ");
  const risk = money(plan.risk_per_share);
  const starterR = plan.starter_risk_r != null ? String(plan.starter_risk_r) : "";
  const addR = plan.add_risk_r != null ? String(plan.add_risk_r) : "";
  const stop = typeof plan.hard_stop_pct === "number" ? `${plan.hard_stop_pct.toFixed(0)}%` : "";
  const size = typeof plan.size_scale_vs_normal === "number" ? `${plan.size_scale_vs_normal.toFixed(2)}x` : "";
  return `<div class="ready-bench-sizing">
    ${risk ? `<div>Risk/share <strong class="mono-nums">${escapeHtml(risk)}</strong></div>` : ""}
    ${starterR ? `<div>1/2 starter <strong class="mono-nums">${escapeHtml(starterR)}R</strong></div>` : ""}
    ${addR ? `<div>+1/4 add <strong class="mono-nums">${escapeHtml(addR)}R</strong></div>` : ""}
    ${stop ? `<div>Stop <strong class="mono-nums">${escapeHtml(stop)}</strong></div>` : ""}
    ${size ? `<div>Size <strong class="mono-nums">${escapeHtml(size)} normal starter</strong></div>` : ""}
    ${railBits ? `<div class="ready-bench-rail">${escapeHtml(railBits)}</div>` : ""}
  </div>`;
}

function filingHtml(row) {
  const intel = row?.filing_intel && typeof row.filing_intel === "object" ? row.filing_intel : {};
  const count = Number(intel.event_count) || 0;
  const href = safeDeskHref(intel.ui_href || intel.ui_anchor || "#filingIntelSection");
  const apiHref = shown(intel.api_href || "");
  const full = stripBrackets(intel.latest_headline);
  const short = truncateHeadline(full);
  const countLabel = count ? `${String(count)} event${count === 1 ? "" : "s"}` : "";
  const summary = [countLabel, short].filter(Boolean).join(" · ");
  if (!summary && !apiHref) return "";
  const title = full || summary || "Filings";
  const details = summary
    ? `<details class="rb-filing-details" title="${escapeHtml(title)}">
        <summary>${escapeHtml(summary)}</summary>
        ${full ? `<div class="rb-filing-full">${escapeHtml(full)}</div>` : ""}
      </details>`
    : "";
  const apiAttr = apiHref ? ` data-api-href="${escapeHtml(apiHref)}"` : "";
  return `${details}<a class="ready-bench-filing" href="${escapeHtml(href)}"${apiAttr} title="${escapeHtml(title)}" aria-label="${escapeHtml(summary || "Filings")}. Filing Intel for ${escapeHtml(shown(row.ticker))}">
    Filings
  </a>`;
}

function cashBannerLine(banner, gate) {
  const raw = shown(banner);
  if (!raw) return "";
  const lowered = raw.toLowerCase();
  if (lowered.includes("unavailable") || lowered.includes("unknown") || lowered.includes("missing")) {
    return "Cash — regime closed";
  }
  if (lowered.includes("iwm") || shown(gate?.state).toUpperCase() === "CASH") {
    return "Cash — IWM below 200d";
  }
  return "Cash — regime closed";
}

export function readyBenchView(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      headline: "Ready bench unavailable.",
      detail: shown(envelope?.error || envelope?.user_message || ""),
      retry: true,
      data: {},
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  if (data.config_error) {
    return {
      state: "error",
      headline: "Ready bench config could not be read.",
      detail: shown(data.config_error),
      retry: true,
      data,
    };
  }
  const rows = Array.isArray(data.rows) ? data.rows : [];
  if (!rows.length) {
    return {
      state: "empty",
      headline: "No bench names.",
      detail: "",
      retry: false,
      data,
    };
  }
  return {
    state: "success",
    headline: data.iwm_gate?.state === "CASH" ? "CASH" : "RISK_ON",
    detail: "",
    retry: false,
    data,
  };
}

function railsStrip(rails) {
  if (!rails || typeof rails !== "object") return "";
  return `<dl class="ready-bench-rails" aria-label="B0 IWM rails">
    ${shown(rails.system) ? `<div><dt>System</dt><dd>${escapeHtml(shown(rails.system))}</dd></div>` : ""}
    ${shown(rails.direction) ? `<div><dt>Direction</dt><dd>${escapeHtml(displayReason(shown(rails.direction)) || shown(rails.direction))}</dd></div>` : ""}
    <div><dt>Slots</dt><dd>${escapeHtml(shown(rails.max_slots_label || `${rails.min_slots}-${rails.max_slots}`))}</dd></div>
    <div><dt>Hard stop</dt><dd>${escapeHtml(pct(rails.default_hard_stop_pct ?? rails.hard_stop_pct))}</dd></div>
    <div><dt>Tier 1 stop</dt><dd>${escapeHtml(pct(rails.tier1_hard_stop_pct ?? -25))}</dd></div>
    <div><dt>Tier 1 size</dt><dd>${escapeHtml(
      typeof rails.tier1_size_scale === "number" ? `${rails.tier1_size_scale.toFixed(2)}x` : "0.48x",
    )}</dd></div>
    <div><dt>Risk / trade</dt><dd>${escapeHtml(pct(rails.risk_per_trade_pct ?? 2))}</dd></div>
    ${pct(rails.max_position_pct) ? `<div><dt>Max position</dt><dd>${escapeHtml(pct(rails.max_position_pct))}</dd></div>` : ""}
    ${rails.add_max_above_entry_pct != null ? `<div><dt>Add rail</dt><dd>+${escapeHtml(shown(rails.add_max_above_entry_pct))}%</dd></div>` : ""}
    <div><dt>Pre-earnings trim</dt><dd>${rails.pre_earnings_trim ? "Yes" : "No"}</dd></div>
  </dl>`;
}

function rulesDetailsHtml(rails) {
  if (!rails || typeof rails !== "object") return "";
  const sizing = stripDisplayCopy(rails.sizing_plan);
  const note = stripDisplayCopy(
    rails.rails_note ||
      rails.note ||
      "Tier 1: -25% stop, 0.48x size. Tiers 2-4: -12%, 1.0x.",
  );
  const cashNote = stripDisplayCopy(rails.cash_note);
  const bits = [sizing, note, cashNote].filter(Boolean);
  if (!bits.length) return "";
  return `<details class="rb-rules-details">
    <summary>Sizing rules</summary>
    ${bits.map((bit) => `<p>${escapeHtml(bit)}</p>`).join("")}
  </details>`;
}

function gateHtml(gate, banner) {
  const state = shown(gate?.state || "CASH") || "CASH";
  const tone = gate?.gate_open ? "ok" : "bad";
  const cashLine = cashBannerLine(banner, gate);
  const cash = cashLine
    ? `<div class="ready-bench-banner" role="alert">${escapeHtml(cashLine)}</div>`
    : "";
  const close = money(gate?.last_close);
  const sma = money(gate?.sma200);
  const gap = pct(gate?.pct_gap);
  return `${cash}<p class="ready-bench-gate">
    <span class="ready-bench-pill ready-bench-pill--${tone}" aria-label="IWM gate ${escapeHtml(state)}">${escapeHtml(state)}</span>
    ${close ? `IWM <strong class="mono-nums">${escapeHtml(close)}</strong>` : ""}
    ${sma ? `vs 200-day SMA <strong class="mono-nums">${escapeHtml(sma)}</strong>` : ""}
    ${gap ? `(${escapeHtml(gap)})` : ""}
  </p>`;
}

function candidatesHtml(data) {
  const rows = Array.isArray(data?.four_pillar_candidates) ? data.four_pillar_candidates : [];
  const label = shown(data?.pillar_4_label || "Business about to inflect");
  if (!rows.length) {
    return `<section class="ready-bench-candidates" aria-label="Four-pillar candidates">
      <h3>Four-pillar candidates</h3>
    </section>`;
  }
  const body = rows
    .map((row) => {
      const briefUrl = String(row?.brief_url || "").trim();
      const briefCell = briefUrl
        ? `<a href="${escapeHtml(safeDeskHref(briefUrl))}">Brief</a>`
        : "";
      return `<tr data-candidate="${escapeHtml(shown(row.ticker))}">
        <th scope="row">${escapeHtml(shown(row.ticker))}${row.bench_member ? " | bench" : ""}</th>
        <td class="mono-nums">${escapeHtml(shown(row.rank ?? ""))}</td>
        <td class="mono-nums">${row.pillars_passed != null ? `${escapeHtml(shown(row.pillars_passed))}/4` : ""}</td>
        <td>${escapeHtml(shown(row.catalyst_tier ?? ""))}</td>
        <td class="mono-nums">${escapeHtml(shown(row.flow_score ?? ""))}</td>
        <td>${escapeHtml(shown(row.summary))}</td>
        <td>${briefCell}</td>
      </tr>`;
    })
    .join("");
  return `<section class="ready-bench-candidates" aria-label="Four-pillar candidates">
    <h3>Four-pillar candidates</h3>
    <p class="muted">Pillar 4: ${escapeHtml(label)}</p>
    <div class="ready-bench-table-wrap">
      <table class="ready-bench-table ready-bench-candidates-table">
        <caption class="visually-hidden">Four-pillar candidates</caption>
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
      const close = money(row.last_close);
      const date = shown(row.last_date);
      void date;
      const stopPct = typeof row.hard_stop_pct === "number" ? `${row.hard_stop_pct.toFixed(0)}%` : "";
      const size = typeof row.size_scale_vs_normal === "number" ? `${row.size_scale_vs_normal.toFixed(2)}x` : "1.00x";
      const days = daysLabel(row.days_to_trim);
      return `<tr data-ticker="${escapeHtml(shown(row.ticker))}" tabindex="0">
        <th scope="row">${tickerHubAnchor(row.ticker, shown(row.ticker))} ${tagHtml(row)}</th>
        <td class="mono-nums">${escapeHtml(close)}</td>
        <td>${levelsHtml(row)}${stopPct ? `<div class="muted">Stop ${escapeHtml(stopPct)} | ${escapeHtml(size)} starter</div>` : ""}</td>
        <td>${zoneBadge(row.zone_status)}</td>
        <td class="mono-nums">${[pct(dist.floor_pct), pct(dist.starter_pct), pct(dist.stop_pct), pct(dist.next_add_pct)].filter(Boolean).join(" / ")}</td>
        <td>${escapeHtml(shown(row.action_label))}${days ? `<div class="muted">${escapeHtml(days)}</div>` : ""}</td>
        <td>${sizingHtml(row.sizing_plan_r)}</td>
        <td class="ready-bench-filing-cell">${filingHtml(row)}</td>
      </tr>`;
    })
    .join("");
  return `<div class="ready-bench-table-wrap">
    <table class="ready-bench-table">
      <caption class="visually-hidden">Ready bench names</caption>
      <thead>
        <tr>
          <th scope="col">Ticker</th>
          <th scope="col">Last close</th>
          <th scope="col">Floor / starter / stop / adds</th>
          <th scope="col">Zone</th>
          <th scope="col">Distance %</th>
          <th scope="col">Earnings / trim</th>
          <th scope="col">R plan</th>
          <th scope="col">Filings</th>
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
      ? `${gateHtml(data.iwm_gate, data.cash_banner)}${railsStrip(data.rails)}${rulesDetailsHtml(data.rails)}${tableHtml(data.rows || [])}${candidatesHtml(data)}`
      : view.state === "empty"
        ? candidatesHtml(data)
        : "";
  const detail = view.detail
    ? `<p class="operator-alert__detail">${escapeHtml(view.detail)}</p>`
    : `<p class="operator-alert__detail"></p>`;
  return `<div class="operator-alert operator-alert--${tone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      ${detail}
    </div>
    ${retry}
  </div>
  ${body}`;
}
