/**
 * Research-only Signal Lab view helpers.
 * Honesty copy is rendered from the API payload. Nothing here is an order ticket.
 */

import { escapeHtml, safeText } from "./format.js";

export const DEFAULT_START = "2012-01-01";
export const DEFAULT_END = "2019-12-31";

function pct(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  const points = number * 100;
  const sign = points > 0 ? "+" : "";
  return `${sign}${points.toFixed(2)}%`;
}

function num(value, digits = 0) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return number.toFixed(digits);
}

export function signalLabView(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      headline: "Signal Lab unavailable.",
      detail: safeText(envelope?.error || envelope?.user_message || "Could not run the event study."),
      retry: true,
      data: null,
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  if (data.status === "no data yet" || data.status === "timeout") {
    return {
      state: data.status === "timeout" ? "error" : "empty",
      headline: data.status === "timeout" ? "Signal Lab timed out." : "No data yet.",
      detail: safeText(data.reason || "No data yet."),
      retry: true,
      data,
    };
  }
  if (data.status && data.status !== "ok") {
    return {
      state: "empty",
      headline: "No data yet.",
      detail: safeText(data.reason || data.status),
      retry: true,
      data,
    };
  }
  const signalLabel = safeText((data.signal_ids || []).join(" AND ") || "Signal");
  return {
    state: "success",
    headline: signalLabel + " · n=" + num(data.n_events),
    detail: safeText(data.return_basis_note || ""),
    retry: false,
    data,
  };
}

function metricCell(summary) {
  const row = summary && typeof summary === "object" ? summary : {};
  const ci = row.ci95 || {};
  return `<td>${pct(row.mean)}</td><td>${pct(row.median)}</td><td>${pct(row.hit_rate)}</td><td>${num(row.n)}</td><td>${pct(ci.lo)} to ${pct(ci.hi)}</td>`;
}

function horizonTable(horizons) {
  const keys = ["5", "20", "60"];
  const rows = keys
    .map((horizon) => {
      const block = (horizons || {})[horizon] || {};
      return `<tr>
        <th scope="row">${escapeHtml(horizon)} sessions</th>
        ${metricCell(block.raw)}
      </tr>
      <tr>
        <th scope="row">Excess vs SPY · ${escapeHtml(horizon)}</th>
        ${metricCell(block.excess_spy)}
      </tr>
      <tr>
        <th scope="row">Excess vs IWM · ${escapeHtml(horizon)}</th>
        ${metricCell(block.excess_iwm)}
      </tr>
      <tr>
        <th scope="row">Excess vs RSP · ${escapeHtml(horizon)}</th>
        ${metricCell(block.excess_rsp)}
      </tr>`;
    })
    .join("");
  return `<table class="signal-lab-table">
    <thead><tr><th>Window</th><th>Mean</th><th>Median</th><th>Hit rate</th><th>n</th><th>Bootstrap 95% CI</th></tr></thead>
    <tbody>${rows}</tbody>
  </table>`;
}

function yearTable(horizons) {
  const years = (((horizons || {})["20"] || {}).year_by_year_excess_spy) || [];
  if (!years.length) return `<p class="muted">No year-by-year rows in this window.</p>`;
  const body = years
    .map(
      (row) => `<tr>
        <th scope="row">${escapeHtml(row.year)}</th>
        <td>${num(row.n)}</td>
        <td>${pct(row.mean)}</td>
        <td>${pct(row.median)}</td>
        <td>${pct(row.hit_rate)}</td>
      </tr>`,
    )
    .join("");
  return `<table class="signal-lab-table">
    <thead><tr><th>Year</th><th>n</th><th>Mean excess vs SPY · 20</th><th>Median</th><th>Hit rate</th></tr></thead>
    <tbody>${body}</tbody>
  </table>`;
}

export function signalLabHtml(view) {
  if (!view || view.state === "error" || view.state === "empty") {
    const retry = view?.retry ? `<button type="button" class="btn small secondary" data-signal-lab-retry>Retry</button>` : "";
    return `<p class="muted">${escapeHtml(view?.headline || "No data yet.")}</p>
      <p class="muted small">${escapeHtml(view?.detail || "")}</p>${retry}`;
  }
  const data = view.data || {};
  const honesty = data.honesty || {};
  const warnings = Array.isArray(honesty.warnings) ? honesty.warnings : [];
  const warnHtml = warnings.map((line) => `<li>${escapeHtml(line)}</li>`).join("");
  const verdict = honesty.verdict === "candidate" ? "candidate" : "inconclusive";
  const provenance = data.provenance || {};
  const holdoutStart = honesty.holdout_window?.start || "2020-01-01";
  const missingBench = Array.isArray(data.missing_benchmarks) ? data.missing_benchmarks.filter(Boolean) : [];
  const benchNote = missingBench.length
    ? `<p class="muted small">Missing benchmarks: ${escapeHtml(missingBench.join(", "))}. Excess vs those indexes is omitted.</p>`
    : "";
  return `
    <p class="signal-lab-verdict" data-verdict="${escapeHtml(verdict)}">Verdict: ${escapeHtml(verdict)}. Not labeled edge.</p>
    <p class="muted small">${escapeHtml(view.headline)} · ${escapeHtml(data.return_basis || "price_only")} · window ${escapeHtml(honesty.window_label || "")}</p>
    <p class="muted small">Dev 2012-2019 · holdout starts ${escapeHtml(holdoutStart)}. Session tests ${escapeHtml(String(honesty.session_tests || 1))}. Bonferroni alpha ${escapeHtml(String(honesty.bonferroni_alpha ?? ""))}.</p>
    <p class="muted small">${escapeHtml(honesty.bh_note || "Benjamini-Hochberg is less conservative than Bonferroni; neither test is a promotion.")}</p>
    <p class="muted small">${escapeHtml(data.return_basis_note || view.detail || "")}</p>
    <p class="muted small">Source ${escapeHtml(provenance.source || "local_bar_cache")} · as-of ${escapeHtml(provenance.as_of || "unknown")} · ${escapeHtml(data.entry_rule || "next_open_after_event_close")}</p>
    ${benchNote}
    <ul class="signal-lab-warnings">${warnHtml}</ul>
    ${horizonTable(data.horizons)}
    <h3>Year by year · 20-session excess vs SPY</h3>
    ${yearTable(data.horizons)}
    <p class="muted small">Dev split n=${num(data.splits?.dev?.n)} · Holdout split n=${num(data.splits?.holdout?.n)}. Research only. No orders.</p>
  `;
}

export function registryHtml(signals) {
  const rows = Array.isArray(signals) ? signals : [];
  if (!rows.length) return `<p class="muted">No data yet.</p>`;
  return rows
    .map((row) => {
      const disabled = row.available ? "" : "disabled";
      const reason = row.available ? "" : ` · ${escapeHtml(row.reason || "no data yet")}`;
      return `<label class="signal-lab-signal">
        <input type="checkbox" name="signalLabSignal" value="${escapeHtml(row.id)}" ${disabled} />
        <span>${escapeHtml(row.label)}${reason}</span>
      </label>`;
    })
    .join("");
}
