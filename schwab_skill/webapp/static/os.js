const $ = (id) => document.getElementById(id);

async function getJson(url) {
  const res = await fetch(url);
  const body = await res.json();
  if (!body.ok) throw new Error(body.error || "request failed");
  return body.data;
}

function fmt(value, suffix = "") {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "number") return `${value.toFixed(2)}${suffix}`;
  return `${value}${suffix}`;
}

function drawCurve(el, curve) {
  el.innerHTML = "";
  if (!curve || curve.length < 2) {
    el.textContent = "No equity curve yet.";
    return;
  }
  const values = curve.map((p) => Number(p.equity)).filter((n) => Number.isFinite(n));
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
  el.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Equity curve"><polyline fill="none" stroke="#1a3a2e" stroke-width="2" points="${pts}" /></svg>`;
}

function metricList(metrics, summary) {
  const rows = [
    ["Win rate", fmt(metrics.win_rate_pct, "%")],
    ["Average R", fmt(metrics.avg_r)],
    ["Expectancy", fmt(metrics.expectancy_pct, "%")],
    ["Max drawdown", `${fmt(metrics.max_drawdown_pct, "%")} vs ${fmt(summary.drawdown_limit_pct, "%")} limit`],
    ["Bootstrap p95 DD", `${fmt(metrics.bootstrap_p95_drawdown_pct, "%")} vs ${fmt(summary.drawdown_limit_pct, "%")} limit`],
    ["Profit factor", metrics.no_losing_trades ? "no losing trades" : fmt(metrics.profit_factor)],
    ["Trades", metrics.n_trades ?? "—"],
    ["Passed bar", summary.passed ? "yes" : "no"],
    ["Ready for small live", summary.ready_for_small_live ? "yes" : "no"],
  ];
  return rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("");
}

async function loadHome() {
  const data = await getJson("/api/os/home");
  const trading = data.streams.trading;
  const latest = trading.latest;
  $("tradingRelevance").textContent = trading.relevance;
  $("tradingNext").textContent = trading.next_step;
  const loop = data.loop || {};
  $("loopStatus").textContent = `Loop: ${loop.status || "stopped"} · queued ${loop.queued || 0} · done ${loop.done || 0}`;
  if (!latest) {
    $("tradingMetrics").innerHTML = "";
    $("tradingChart").textContent = "No runs in the library yet.";
    return;
  }
  $("tradingMetrics").innerHTML = metricList(latest.metrics || {}, latest.summary || {});
  drawCurve($("tradingChart"), latest.equity_curve || []);
}

function runCard(run) {
  const summary = run.summary || {};
  const metrics = run.metrics || {};
  const cls = run.passed_bar ? "pass" : "fail";
  const wrap = document.createElement("article");
  wrap.className = `os-run ${cls}`;
  wrap.innerHTML = `
    <h3>${run.strategy} · ${run.run_date} · ${run.id}</h3>
    <p class="os-muted">${summary.relevance || ""}</p>
    <dl class="os-metrics">${metricList(metrics, summary)}</dl>
    <div class="os-chart" data-chart></div>
    <p><strong>Next:</strong> ${summary.next_step || "—"}</p>
  `;
  drawCurve(wrap.querySelector("[data-chart]"), run.equity_curve || []);
  return wrap;
}

async function loadLibrary(params = {}) {
  const query = new URLSearchParams();
  if (params.strategy) query.set("strategy", params.strategy);
  if (params.run_date) query.set("run_date", params.run_date);
  if (params.passed_only) query.set("passed_only", "true");
  const data = await getJson(`/api/os/runs?${query.toString()}`);
  const select = $("filterStrategy");
  const current = select.value;
  select.innerHTML = `<option value="">All</option>` + (data.strategies || []).map((s) => `<option value="${s}">${s}</option>`).join("");
  select.value = current;
  const list = $("libraryList");
  list.innerHTML = "";
  if (!data.runs.length) {
    $("libraryStatus").textContent = "No runs match these filters.";
    return;
  }
  $("libraryStatus").textContent = `${data.runs.length} run(s)`;
  data.runs.forEach((run) => list.appendChild(runCard(run)));
}

$("libraryFilters").addEventListener("submit", (event) => {
  event.preventDefault();
  loadLibrary({
    strategy: $("filterStrategy").value,
    run_date: $("filterDate").value,
    passed_only: $("filterPassed").checked,
  }).catch((err) => {
    $("libraryStatus").textContent = err.message;
  });
});

Promise.all([loadHome(), loadLibrary()]).catch((err) => {
  $("tradingRelevance").textContent = err.message;
  $("libraryStatus").textContent = err.message;
});
