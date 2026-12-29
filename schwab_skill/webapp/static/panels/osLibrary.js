/**
 * TradingBot OS home and backtest library on the Backtest tab.
 * Read-only. Uses the shared API client. Does not place orders.
 */

import { api } from "../modules/api.js";
import { escapeHtml } from "../modules/format.js";
import { refreshOsTools } from "./osTools.js";

const $ = (id) => document.getElementById(id);

let bound = false;

function fmt(value, suffix = "") {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "number") return `${value.toFixed(2)}${suffix}`;
  return `${escapeHtml(String(value))}${suffix}`;
}

function drawCurve(el, curve) {
  if (!el) return;
  el.innerHTML = "";
  if (!curve || curve.length < 2) {
    el.textContent = "No equity curve yet.";
    return;
  }
  const values = curve.map((p) => Number(p.equity)).filter((n) => Number.isFinite(n));
  if (values.length < 2) {
    el.textContent = "No equity curve yet.";
    return;
  }
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const w = 600;
  const h = 140;
  const pts = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * w;
      const y = h - ((v - min) / span) * (h - 8) - 4;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  el.innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="140" preserveAspectRatio="none" role="img" aria-label="${el.id === "tradingChart" ? "Latest equity curve" : "Equity curve"}, ${values.length} points"><polyline fill="none" stroke="currentColor" stroke-width="2" points="${pts}" /></svg>`;
}

function metricList(metrics, summary) {
  const rows = [
    ["Win rate", fmt(metrics.win_rate_pct, "%")],
    ["Average R", fmt(metrics.avg_r)],
    ["Expectancy", fmt(metrics.expectancy_pct, "%")],
    ["Max drawdown", `${fmt(metrics.max_drawdown_pct, "%")} vs ${fmt(summary.drawdown_limit_pct, "%")} limit`],
    ["Bootstrap p95 DD", `${fmt(metrics.bootstrap_p95_drawdown_pct, "%")} vs ${fmt(summary.drawdown_limit_pct, "%")} limit`],
    ["Profit factor", metrics.no_losing_trades ? "no losing trades" : fmt(metrics.profit_factor)],
    ["Trades", metrics.n_trades == null || metrics.n_trades === "" ? "—" : escapeHtml(String(metrics.n_trades))],
    ["Passed bar", summary.passed ? "yes" : "no"],
    ["Ready for small live", summary.ready_for_small_live ? "yes" : "no"],
  ];
  return rows.map(([k, v]) => `<div><dt>${escapeHtml(k)}</dt><dd>${v}</dd></div>`).join("");
}

function hideOsPanels() {
  $("osHome")?.classList.add("hidden");
  $("osLibrary")?.classList.add("hidden");
}

async function loadHome() {
  const out = await api.get("/api/os/home");
  if (!out.ok) {
    if (out.status === 404) {
      hideOsPanels();
      return;
    }
    const relevance = $("tradingRelevance");
    if (relevance) relevance.textContent = out.error || "OS catalog unavailable.";
    return;
  }
  const data = out.data || {};
  const trading = (data.streams || {}).trading || {};
  const latest = trading.latest;
  const relevance = $("tradingRelevance");
  const next = $("tradingNext");
  const loopStatus = $("loopStatus");
  if (relevance) relevance.textContent = trading.relevance || "No OS runs yet.";
  if (next) next.textContent = trading.next_step || "—";
  const loop = data.loop || {};
  if (loopStatus) {
    loopStatus.textContent = `Loop: ${loop.status || "stopped"} · queued ${loop.queued || 0} · done ${loop.done || 0}`;
  }
  if (!latest) {
    const metrics = $("tradingMetrics");
    const chart = $("tradingChart");
    if (metrics) metrics.innerHTML = "";
    if (chart) chart.textContent = "No runs in the library yet.";
    return;
  }
  const metrics = $("tradingMetrics");
  if (metrics) metrics.innerHTML = metricList(latest.metrics || {}, latest.summary || {});
  drawCurve($("tradingChart"), latest.equity_curve || []);
}

function runCard(run) {
  const summary = run.summary || {};
  const metrics = run.metrics || {};
  const cls = run.passed_bar ? "pass" : "fail";
  const wrap = document.createElement("article");
  wrap.className = `os-run ${cls}`;
  wrap.innerHTML = `
    <h3>${escapeHtml(run.strategy || "")} · ${escapeHtml(run.run_date || "")} · ${escapeHtml(run.id || "")}</h3>
    <p class="os-muted">${escapeHtml(summary.relevance || "")}</p>
    <dl class="os-metrics">${metricList(metrics, summary)}</dl>
    <div class="os-chart" data-chart></div>
    <p><strong>Next:</strong> ${escapeHtml(summary.next_step || "—")}</p>
  `;
  drawCurve(wrap.querySelector("[data-chart]"), run.equity_curve || []);
  return wrap;
}

async function loadLibrary(params = {}) {
  const query = new URLSearchParams();
  if (params.strategy) query.set("strategy", params.strategy);
  if (params.run_date) query.set("run_date", params.run_date);
  if (params.passed_only) query.set("passed_only", "true");
  const out = await api.get(`/api/os/runs?${query.toString()}`);
  const status = $("libraryStatus");
  const list = $("libraryList");
  if (!out.ok) {
    if (out.status === 404) {
      hideOsPanels();
      return;
    }
    if (status) status.textContent = out.error || "OS library unavailable.";
    return;
  }
  const data = out.data || {};
  const select = $("filterStrategy");
  if (select) {
    const current = select.value;
    select.innerHTML =
      `<option value="">All</option>` +
      (data.strategies || []).map((s) => `<option value="${escapeHtml(s)}">${escapeHtml(s)}</option>`).join("");
    select.value = current;
  }
  if (!list) return;
  list.innerHTML = "";
  const runs = data.runs || [];
  if (!runs.length) {
    if (status) status.textContent = "No runs match these filters.";
    return;
  }
  if (status) status.textContent = `${runs.length} run(s)`;
  runs.forEach((run) => list.appendChild(runCard(run)));
}

export function bindOsLibrary() {
  if (bound) return;
  const form = $("libraryFilters");
  if (!form) return;
  bound = true;
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    loadLibrary({
      strategy: $("filterStrategy")?.value || "",
      run_date: $("filterDate")?.value || "",
      passed_only: Boolean($("filterPassed")?.checked),
    }).catch((err) => {
      const status = $("libraryStatus");
      if (status) status.textContent = err.message;
    });
  });
}

export async function refreshOsLibrary() {
  if (!$("osHome") && !$("osLibrary")) return;
  bindOsLibrary();
  await Promise.all([loadHome(), loadLibrary(), refreshOsTools()]);
}
