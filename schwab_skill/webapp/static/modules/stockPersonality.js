/**
 * Read-only stock personality cards. Daily-bar stats, never an order.
 */

import { escapeHtml, formatDecimal, htmlText, safeText } from "./format.js";

export const BENCH_TICKERS = Object.freeze(["NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM"]);
export const INTRADAY_TODO = "TODO: wire read-only intraday/minute bar history when available";

function finiteNumber(value) {
  if (value === null || value === undefined || value === "") return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function pct(value, digits = 2) {
  const number = finiteNumber(value);
  if (number === null) return "—";
  return `${formatDecimal(number, digits)}%`;
}

function rate(value) {
  const number = finiteNumber(value);
  if (number === null) return "—";
  return `${formatDecimal(number * 100, 1)}%`;
}

function clv(value) {
  const number = finiteNumber(value);
  if (number === null) return "—";
  return formatDecimal(number, 3);
}

function smaPair(fast, slow) {
  const left = finiteNumber(fast);
  const right = finiteNumber(slow);
  const leftText = left === null ? "—" : formatDecimal(left, 2);
  const rightText = right === null ? "—" : formatDecimal(right, 2);
  return `${leftText} / ${rightText}`;
}

function windowBlock(map, key) {
  const block = map && typeof map === "object" ? map[key] : null;
  return block && typeof block === "object" ? block : {};
}

export function stockPersonalityView(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      headline: "Personality stats unavailable.",
      detail: safeText(envelope?.error || "Could not read local daily bars."),
      retry: true,
      data: null,
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  if (data.status === "invalid") {
    return {
      state: "error",
      headline: "Ticker is not valid.",
      detail: "Use a plain symbol such as PLAB.",
      retry: false,
      data,
    };
  }
  if (data.status && data.status !== "ok") {
    return {
      state: "empty",
      headline: `No local daily bars for ${data.ticker || "this ticker"}.`,
      detail: safeText(data.personality_summary || data.reason || "Cache miss stays empty."),
      retry: true,
      data,
    };
  }
  if (!data.ticker) {
    return {
      state: "empty",
      headline: "Enter a ticker to load personality stats.",
      detail: "Read only. Local daily bars. Nothing is ordered.",
      retry: false,
      data,
    };
  }
  return {
    state: "success",
    headline: `${data.ticker} personality`,
    detail: safeText(data.personality_summary || "Measured from local daily bars."),
    retry: false,
    data,
  };
}

function metric(label, value) {
  return `<div class="stock-personality-metric"><span>${escapeHtml(label)}</span><strong class="mono-nums">${escapeHtml(value)}</strong></div>`;
}

function card(title, body) {
  return `<article class="stock-personality-card"><h3>${escapeHtml(title)}</h3>${body}</article>`;
}

function cardsHtml(data) {
  const levels = windowBlock(data.level_behavior, "20d");
  const levels60 = windowBlock(data.level_behavior, "60d");
  const pull = windowBlock(data.pullback_depth, "20d");
  const pull60 = windowBlock(data.pullback_depth, "60d");
  const gaps = windowBlock(data.gap_behavior, "20d");
  const gaps60 = windowBlock(data.gap_behavior, "60d");
  const clv20 = windowBlock(data.close_location, "20d");
  const clv60 = windowBlock(data.close_location, "60d");
  return `<div class="stock-personality-grid">
    ${card(
      "Level Behavior",
      `${metric("20d follow-through", rate(levels.breakout_follow_through_rate))}
       ${metric("20d rejection", rate(levels.rejection_rate))}
       ${metric("20d post-touch return", pct(levels.avg_post_touch_return_pct))}
       ${metric("60d follow-through", rate(levels60.breakout_follow_through_rate))}
       ${metric("SMA 20 / 50", smaPair(levels.sma_20, levels.sma_50))}`,
    )}
    ${card(
      "Pullback Depth",
      `${metric("Class", safeText(pull.classification || "—"))}
       ${metric("Typical range", pct(pull.typical_range_pct))}
       ${metric("Median pullback", pct(pull.median_pullback_pct))}
       ${metric("P75 pullback", pct(pull.p75_pullback_pct))}
       ${metric("60d median", pct(pull60.median_pullback_pct))}`,
    )}
    ${card(
      "Gap Behavior",
      `${metric("Avg abs gap", pct(gaps.avg_abs_gap_pct))}
       ${metric("Gap-up frequency", rate(gaps.gap_up_frequency))}
       ${metric("Gap-and-go", rate(gaps.gap_and_go_rate))}
       ${metric("Gap-fade", rate(gaps.gap_fade_rate))}
       ${metric("60d gap-and-go", rate(gaps60.gap_and_go_rate))}`,
    )}
    ${card(
      "Close Location in Range",
      `${metric("Mean CLV 20d", clv(clv20.mean_clv))}
       ${metric("Mean CLV 60d", clv(clv60.mean_clv))}
       ${metric("Top quartile", pct(clv20.top_quartile_pct, 1))}
       ${metric("Bottom quartile", pct(clv20.bottom_quartile_pct, 1))}
       ${metric("Up-day vs down-day CLV", `${clv(clv20.up_day_mean_clv)} / ${clv(clv20.down_day_mean_clv)}`)}`,
    )}
  </div>`;
}

export function stockPersonalityHtml(view) {
  const alertTone = view.state === "error" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-stock-personality-retry>Retry</button>`
    : "";
  const data = view.data && typeof view.data === "object" ? view.data : {};
  const fallback = data.intraday_source === "daily_fallback" || Boolean(data.intraday_todo);
  const badge = fallback
    ? `<p class="stock-personality-todo" data-intraday-todo="true">${htmlText(data.intraday_todo || INTRADAY_TODO)}</p>`
    : "";
  const summary =
    view.state === "success"
      ? `<p class="stock-personality-summary">${htmlText(data.personality_summary)}</p>`
      : "";
  const cards = view.state === "success" ? cardsHtml(data) : "";
  return `<div class="operator-alert operator-alert--${alertTone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      <p class="operator-alert__detail">${escapeHtml(view.detail)}</p>
    </div>
    ${retry}
  </div>${badge}${summary}${cards}`;
}

export function benchButtonsHtml(tickers = BENCH_TICKERS) {
  return tickers
    .map(
      (ticker) =>
        `<button type="button" class="btn small secondary" data-stock-personality-bench="${escapeHtml(ticker)}">${escapeHtml(ticker)}</button>`,
    )
    .join("");
}
