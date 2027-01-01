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
  return `<td class="num mono">${pct(row.mean)}</td><td class="num mono">${pct(row.median)}</td><td class="num mono">${pct(row.hit_rate)}</td><td class="num mono">${num(row.n)}</td><td class="num mono">${pct(ci.lo)} to ${pct(ci.hi)}</td>`;
}

function measuredOrDash(value, digits = 2) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return number.toFixed(digits);
}

function kpiStripHtml(data, verdict) {
  const h20 = (data.horizons || {})["20"] || {};
  const raw = h20.raw || {};
  const excess = h20.excess_spy || {};
  const pass = verdict === "candidate";
  return `<div class="kpi-strip signal-lab-kpis">
    <div class="term-kpi kpi-cyan"><span class="term-kpi-lbl kpi-lbl">EVENTS</span><strong class="term-kpi-val kpi-val mono">${num(data.n_events)}</strong><span class="term-kpi-sub kpi-sub">Selected window</span></div>
    <div class="term-kpi kpi-emerald"><span class="term-kpi-lbl kpi-lbl">HIT RATE · 20</span><strong class="term-kpi-val kpi-val mono">${pct(raw.hit_rate)}</strong><span class="term-kpi-sub kpi-sub">Raw forward window</span></div>
    <div class="term-kpi kpi-amber"><span class="term-kpi-lbl kpi-lbl">EXCESS VS SPY · 20</span><strong class="term-kpi-val kpi-val mono">${pct(excess.mean)}</strong><span class="term-kpi-sub kpi-sub">Price-only unless noted</span></div>
    <div class="term-kpi ${pass ? "kpi-emerald" : "kpi-crimson"}"><span class="term-kpi-lbl kpi-lbl">PASS / KILL</span><strong class="term-kpi-val kpi-val mono">${pass ? "PASS" : "KILL"}</strong><span class="term-kpi-sub kpi-sub">Honesty verdict ${escapeHtml(verdict)}</span></div>
    <div class="term-kpi"><span class="term-kpi-lbl kpi-lbl">CAGR / SHARPE / MAX DD</span><strong class="term-kpi-val kpi-val mono">${measuredOrDash(data.cagr)} / ${measuredOrDash(data.sharpe)} / ${measuredOrDash(data.max_drawdown)}</strong><span class="term-kpi-sub kpi-sub">Unmeasured unless the study stores them</span></div>
  </div>`;
}

function comparisonTableHtml(data, verdict) {
  const keys = ["5", "20", "60"];
  const pass = verdict === "candidate";
  const rows = keys.map((horizon) => {
    const block = (data.horizons || {})[horizon] || {};
    const raw = block.raw || {};
    return `<tr data-lab-row="signal" data-horizon="${escapeHtml(horizon)}" data-pass="${pass ? "1" : "0"}">
      <th scope="row">${escapeHtml(horizon)} sessions</th>
      <td class="num mono">${measuredOrDash(data.cagr)}</td>
      <td class="num mono">${measuredOrDash(data.sharpe)}</td>
      <td class="num mono">${measuredOrDash(data.max_drawdown)}</td>
      <td class="num mono">${pct((block.excess_spy || {}).mean)}</td>
      <td class="num mono">${pct((block.excess_rsp || {}).mean)}</td>
      <td class="num mono">${pct((block.excess_iwm || {}).mean)}</td>
      <td class="num mono">${pct(raw.hit_rate)}</td>
      <td><span class="term-badge ${pass ? "pass" : "kill"}">${pass ? "PASS" : "KILL"}</span></td>
    </tr>`;
  }).join("");
  return `<div class="signal-lab-filter-pills" role="group" aria-label="Signal Lab filters">
      <button type="button" class="term-pill active" data-signal-lab-filter="all" aria-pressed="true">All windows</button>
      <button type="button" class="term-pill" data-signal-lab-filter="5" aria-pressed="false">5 sessions</button>
      <button type="button" class="term-pill" data-signal-lab-filter="20" aria-pressed="false">20 sessions</button>
      <button type="button" class="term-pill" data-signal-lab-filter="60" aria-pressed="false">60 sessions</button>
    </div>
    <div class="signal-lab-table-wrap">
      <table class="term-table signal-lab-compare signal-lab-table">
        <thead><tr>
          <th>Window</th><th class="num">CAGR</th><th class="num">Sharpe</th><th class="num">Max DD</th>
          <th class="num">Excess vs SPY</th><th class="num">Excess vs RSP</th><th class="num">Excess vs IWM</th>
          <th class="num">Hit rate</th><th>Pass / kill</th>
        </tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>`;
}

function horizonChartHtml(data) {
  const keys = ["5", "20", "60"];
  const values = keys.map((horizon) => {
    const mean = Number((((data.horizons || {})[horizon] || {}).excess_spy || {}).mean);
    return Number.isFinite(mean) ? mean : null;
  });
  if (values.every((v) => v == null)) {
    return `<p class="muted small">Excess-vs-SPY chart stays empty until a horizon is measured.</p>`;
  }
  const width = 360;
  const height = 120;
  const maxAbs = Math.max(0.01, ...values.map((v) => (v == null ? 0 : Math.abs(v))));
  const bars = values.map((value, idx) => {
    const x = 28 + idx * 110;
    if (value == null) {
      return `<text x="${x + 24}" y="68" fill="#8B9BB4" font-size="11" font-family="monospace">—</text>`;
    }
    const h = Math.max(2, (Math.abs(value) / maxAbs) * 42);
    const y = value >= 0 ? 60 - h : 60;
    const color = value >= 0 ? "#00D09C" : "#FF4757";
    return `<rect x="${x}" y="${y}" width="48" height="${h}" rx="3" fill="${color}"></rect>
      <text x="${x + 24}" y="108" text-anchor="middle" fill="#8B9BB4" font-size="10" font-family="monospace">${keys[idx]}s</text>`;
  }).join("");
  return `<figure class="signal-lab-chart term-card">
    <figcaption class="muted small">20-session comparison uses measured excess vs SPY. Missing bars stay blank.</figcaption>
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Excess versus SPY by horizon" width="100%" height="120">
      <line x1="12" y1="60" x2="348" y2="60" stroke="rgba(148,163,184,0.28)" />
      ${bars}
    </svg>
  </figure>`;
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
    ${kpiStripHtml(data, verdict)}
    <p class="signal-lab-verdict" data-verdict="${escapeHtml(verdict)}">Verdict: ${escapeHtml(verdict)}. Not labeled edge.</p>
    <p class="muted small">${escapeHtml(view.headline)} · ${escapeHtml(data.return_basis || "price_only")} · window ${escapeHtml(honesty.window_label || "")}</p>
    <p class="muted small">Dev 2012-2019 · holdout starts ${escapeHtml(holdoutStart)}. Session tests ${escapeHtml(String(honesty.session_tests || 1))}. Bonferroni alpha ${escapeHtml(String(honesty.bonferroni_alpha ?? ""))}.</p>
    <p class="muted small">${escapeHtml(honesty.bh_note || "Benjamini-Hochberg is less conservative than Bonferroni; neither test is a promotion.")}</p>
    <p class="muted small">${escapeHtml(data.return_basis_note || view.detail || "")}</p>
    <p class="muted small">Source ${escapeHtml(provenance.source || "local_bar_cache")} · as-of ${escapeHtml(provenance.as_of || "unknown")} · ${escapeHtml(data.entry_rule || "next_open_after_event_close")}</p>
    ${benchNote}
    <ul class="signal-lab-warnings">${warnHtml}</ul>
    ${comparisonTableHtml(data, verdict)}
    ${horizonChartHtml(data)}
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
      return `<label class="signal-lab-signal term-pill" data-lab-row="registry">
        <input type="checkbox" name="signalLabSignal" value="${escapeHtml(row.id)}" ${disabled} />
        <span>${escapeHtml(row.label)}${reason}</span>
      </label>`;
    })
    .join("");
}
