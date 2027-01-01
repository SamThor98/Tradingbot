/**
 * Ticker Hub client helpers: deep links, HTML rendering, and list enhancers.
 * Read-only research display. Missing streams stay "No data yet".
 */

export const TICKER_HUB_SECTION_ORDER = Object.freeze([
  "price_action",
  "capital_flow",
  "four_pillar_brief",
  "catalysts",
  "filing_intel",
  "xbrl_inflection",
  "insiders",
  "institutions",
  "short_interest",
  "earnings",
  "sic_profile",
  "company_history",
  "journal",
  "bench",
  "peers",
  "synapses",
]);

const TICKER_RE = /^[A-Z][A-Z0-9.\-]{0,9}$/;

export function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function normalizeTicker(value) {
  const symbol = String(value || "")
    .trim()
    .toUpperCase();
  return TICKER_RE.test(symbol) ? symbol : "";
}

export function buildTickerHubUrl(symbol) {
  const ticker = normalizeTicker(symbol);
  if (!ticker) return "/?screen=ticker#tickerHubSection";
  return `/?screen=ticker&symbol=${encodeURIComponent(ticker)}#tickerHubSection`;
}

export function tickerHubAnchor(symbol, label) {
  const ticker = normalizeTicker(symbol);
  if (!ticker) return escapeHtml(label || symbol || "");
  const text = escapeHtml(label || ticker);
  return `<a class="ticker-hub-link" href="${escapeHtml(buildTickerHubUrl(ticker))}" data-ticker="${escapeHtml(ticker)}">${text}</a>`;
}

export function attachTickerDeepLinks(rootEl) {
  const root = rootEl || document;
  root.querySelectorAll("a.ticker-hub-link[data-ticker]").forEach((node) => {
    const ticker = normalizeTicker(node.getAttribute("data-ticker"));
    if (ticker) node.setAttribute("href", buildTickerHubUrl(ticker));
  });
}

function stampLine(section) {
  const asOf = section?.as_of ? escapeHtml(section.as_of) : "Unknown";
  const source = section?.source ? escapeHtml(section.source) : "Unknown";
  return `<p class="ticker-hub-stamp">As of ${asOf} · Source ${source}</p>`;
}

function emptyState(section) {
  const detail = String(section?.message || "").trim();
  const text = !detail || detail === "No data yet" ? "No data yet" : `No data yet. ${detail}`;
  return `<p class="ticker-hub-empty" role="status">${escapeHtml(text)}</p>`;
}

function fmtNum(value, digits = 2) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return number.toFixed(digits);
}

function fmtPct(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return `${(number * 100).toFixed(1)}%`;
}

function renderPrice(section) {
  const data = section.data || {};
  const levels = data.levels || {};
  return `
    <dl class="ticker-hub-kpis">
      <div><dt>Last close</dt><dd>${escapeHtml(fmtNum(data.last_close))}</dd></div>
      <div><dt>50-day</dt><dd>${escapeHtml(fmtNum(data.sma50))}</dd></div>
      <div><dt>200-day</dt><dd>${escapeHtml(fmtNum(data.sma200))}</dd></div>
      <div><dt>1 month</dt><dd>${escapeHtml(fmtPct(data.return_1m))}</dd></div>
    </dl>
    <div id="tickerHubChart" class="ticker-hub-chart" role="img" aria-label="Price chart with 50-day and 200-day lines"></div>
    <ul class="ticker-hub-levels">
      <li>20-day high ${escapeHtml(fmtNum(levels.high_20d))} · low ${escapeHtml(fmtNum(levels.low_20d))}</li>
      <li>52-week high ${escapeHtml(fmtNum(levels.high_52w))} · low ${escapeHtml(fmtNum(levels.low_52w))}</li>
    </ul>`;
}

function renderFlow(section) {
  const data = section.data || {};
  const personality = data.personality || {};
  return `
    <dl class="ticker-hub-kpis">
      <div><dt>Up/down volume</dt><dd>${escapeHtml(fmtNum(data.up_down_volume_ratio, 2))}</dd></div>
      <div><dt>Accumulation days</dt><dd>${escapeHtml(data.accumulation_days ?? "—")}</dd></div>
    </dl>
    <p>${escapeHtml(personality.summary || personality.personality_summary || "Personality is unmeasured.")}</p>`;
}

function renderPillars(section) {
  const data = section.data || {};
  const pillars = Array.isArray(data.pillars) ? data.pillars : [];
  const rows = pillars
    .map((pillar) => {
      const name = pillar.label || pillar.id || pillar.name || "Pillar";
      const score = pillar.score ?? "—";
      const evidence = pillar.evidence || pillar.summary || "";
      return `<li><strong>${escapeHtml(name)}</strong> · score ${escapeHtml(score)}<div class="muted">${escapeHtml(evidence)}</div></li>`;
    })
    .join("");
  return `<p>Composite score ${escapeHtml(data.score ?? "—")}</p><ul class="ticker-hub-list">${rows}</ul>`;
}

function countdownBadge(item) {
  const days = Number(item.days_until);
  if (item.days_until == null || !Number.isFinite(days)) return "";
  const urgency = days < 0 ? "past" : days <= 7 ? "red" : days <= 30 ? "amber" : "normal";
  const label = days < 0 ? `${Math.abs(days)}d ago` : days === 0 ? "TODAY" : `T-${days}d`;
  return `<span class="cd-chip cd-${urgency}" title="${escapeHtml(days + " days to event")}">${escapeHtml(label)}</span> `;
}

function renderCatalysts(section) {
  const items = Array.isArray(section.data?.items) ? section.data.items : [];
  if (!items.length) return emptyState(section);
  const scheduled = items.filter((item) => item.scheduled || item.source === "dated_catalysts");
  const history = items.filter((item) => !(item.scheduled || item.source === "dated_catalysts"));
  const rows = history
    .map(
      (item) =>
        `<li><span class="ticker-hub-tier">${escapeHtml(item.tier_label || "Unclassified")}</span> ${escapeHtml(item.date || "Unknown date")} · ${escapeHtml(item.title || "")}</li>`,
    )
    .join("");
  let timeline = "";
  if (scheduled.length) {
    const nodes = scheduled
      .map((item) => {
        const days = Number(item.days_until);
        const urgency = item.days_until == null || !Number.isFinite(days) ? "none" : days < 0 ? "past" : days <= 7 ? "red" : days <= 30 ? "amber" : "normal";
        const unverified = item.verified === false && !item.estimated;
        const type = String(item.event_type || "catalyst").toUpperCase();
        const src = item.source_url
          ? ` · <a class="cd-src" href="${escapeHtml(item.source_url)}" target="_blank" rel="noopener noreferrer">source</a>`
          : "";
        return `<li class="cd-tl-item cd-${urgency}${unverified ? " cd-is-unverified" : ""}">${countdownBadge(item)}<span class="ticker-hub-tier">${escapeHtml(item.tier_label || "")}</span> <strong>${escapeHtml(type)}</strong> · ${escapeHtml(item.date || "")} · ${escapeHtml(item.title || "")}${unverified ? ' <span class="cd-flag cd-unverified">UNVERIFIED</span>' : ""}${src}${item.note ? `<div class="muted cd-note">${escapeHtml(item.note)}</div>` : ""}</li>`;
      })
      .join("");
    timeline = `<div class="cd-ticker-timeline"><div class="cd-next-head"><span class="kicker">CATALYST COUNTDOWN</span><span class="muted">red ≤7d · amber ≤30d</span></div><ol class="ticker-hub-list cd-timeline">${nodes}</ol></div>`;
  }
  const hist = rows ? `<ul class="ticker-hub-list">${rows}</ul>` : "";
  return timeline + hist;
}

function renderFilings(section) {
  const events = Array.isArray(section.data?.events) ? section.data.events : [];
  if (!events.length) return emptyState(section);
  const rows = events
    .map((event) => {
      const ai = event.llm_used ? "AI summary" : "Stored excerpt";
      return `<li>${escapeHtml(event.event_date || "Unknown date")} · ${escapeHtml(ai)} · ${escapeHtml(event.summary || "")}</li>`;
    })
    .join("");
  return `<ul class="ticker-hub-list">${rows}</ul>`;
}

function renderXbrl(section) {
  const data = section.data || {};
  const snap = data.snapshot || {};
  const trend = data.trend || {};
  const quarters = Array.isArray(data.quarters) ? data.quarters : [];
  const qRows = quarters
    .map(
      (row) =>
        `<tr><td>${escapeHtml(row.period_end || "—")}</td><td>${escapeHtml(fmtNum(row.revenue, 0))}</td><td>${escapeHtml(fmtNum(row.gross_margin))}</td><td>${escapeHtml(fmtNum(row.net_income, 0))}</td></tr>`,
    )
    .join("");
  return `
    <dl class="ticker-hub-kpis">
      <div><dt>TTM revenue</dt><dd>${escapeHtml(fmtNum(snap.ttm_revenue, 0))}</dd></div>
      <div><dt>Revenue YoY</dt><dd>${escapeHtml(snap.revenue_yoy_pct == null ? "—" : `${fmtNum(snap.revenue_yoy_pct, 1)}%`)}</dd></div>
      <div><dt>Gross margin</dt><dd>${escapeHtml(snap.gross_margin_pct == null ? "—" : `${fmtNum(snap.gross_margin_pct, 1)}%`)}</dd></div>
    </dl>
    <p>Revenue accelerating: ${escapeHtml(String(trend.revenue_accelerating ?? "Unknown"))}. Margins turning up: ${escapeHtml(String(trend.margins_turning_up ?? "Unknown"))}.</p>
    ${qRows ? `<table class="ticker-hub-table"><caption class="visually-hidden">Quarterly XBRL trend</caption><thead><tr><th>Period</th><th>Revenue</th><th>Gross margin</th><th>Net income</th></tr></thead><tbody>${qRows}</tbody></table>` : ""}`;
}

function renderInsiders(section) {
  const rows = Array.isArray(section.data?.transactions) ? section.data.transactions : [];
  if (!rows.length) return emptyState(section);
  const cluster = section.data?.cluster_buy
    ? `<p>Cluster buy detected in the stored Form 4 window.</p>`
    : `<p class="muted">No cluster buy is stored for this window.</p>`;
  return `${cluster}<ul class="ticker-hub-list">${rows
    .map((row) => `<li>${escapeHtml(row.filing_date || row.date || "Unknown date")} · ${escapeHtml(row.code || row.transaction_code || "")} · ${escapeHtml(row.insider || row.owner || row.reporting_owner || "")}</li>`)
    .join("")}</ul>`;
}

function renderInstitutions(section) {
  const data = section.data || {};
  const holders = Array.isArray(data.holders) ? data.holders : [];
  const holderRows = holders
    .map((row) => `<li>${escapeHtml(row.manager || row.name || "Unknown holder")} · ${escapeHtml(fmtNum(row.shares, 0))} shares</li>`)
    .join("");
  return `
    <dl class="ticker-hub-kpis">
      <div><dt>Period</dt><dd>${escapeHtml(data.period || "Unknown")}</dd></div>
      <div><dt>Holders</dt><dd>${escapeHtml(data.holder_count ?? "—")}</dd></div>
      <div><dt>Holder change</dt><dd>${escapeHtml(data.holder_count_change ?? "—")}</dd></div>
      <div><dt>Share change</dt><dd>${escapeHtml(fmtNum(data.shares_change, 0))}</dd></div>
    </dl>
    ${holderRows ? `<ul class="ticker-hub-list">${holderRows}</ul>` : emptyState(section)}`;
}

function renderShortInterest(section) {
  const data = section.data || {};
  return `
    <dl class="ticker-hub-kpis">
      <div><dt>Settlement</dt><dd>${escapeHtml(data.settlement_date || "Unknown")}</dd></div>
      <div><dt>Shares short</dt><dd>${escapeHtml(fmtNum(data.shares_short, 0))}</dd></div>
      <div><dt>Days to cover</dt><dd>${escapeHtml(fmtNum(data.days_to_cover, 2))}</dd></div>
      <div><dt>Change</dt><dd>${escapeHtml(data.change_pct == null ? "—" : `${fmtNum(data.change_pct, 1)}%`)}</dd></div>
    </dl>`;
}

function renderEarnings(section) {
  const data = section.data || {};
  const history = Array.isArray(data.history) ? data.history : [];
  const rows = history
    .map((row) => `<li>${escapeHtml(row.date || "Unknown date")} · ${escapeHtml(row.status || "confirmed")} · ${escapeHtml(row.form || "8-K")}</li>`)
    .join("");
  return `
    <p>Next earnings: ${escapeHtml(data.next_earnings_label || data.next_earnings_date || "Unknown")} (${escapeHtml(data.next_earnings_status || "unmeasured")}).</p>
    ${rows ? `<ul class="ticker-hub-list">${rows}</ul>` : emptyState(section)}`;
}

function renderSicProfile(section) {
  const data = section.data || {};
  return `
    <dl class="ticker-hub-kpis">
      <div><dt>SIC</dt><dd>${escapeHtml(data.sic || "Unknown")}</dd></div>
      <div><dt>Industry</dt><dd>${escapeHtml(data.sic_description || "Unknown")}</dd></div>
      <div><dt>Division</dt><dd>${escapeHtml(data.sic_division || "Unknown")}</dd></div>
      <div><dt>Name</dt><dd>${escapeHtml(data.name || "Unknown")}</dd></div>
    </dl>`;
}

function renderSynapses(section) {
  const findings = Array.isArray(section.data?.findings) ? section.data.findings : [];
  if (!findings.length) return emptyState(section);
  const honesty = section.data?.honesty_notice
    ? `<p class="muted">${escapeHtml(section.data.honesty_notice)}</p>`
    : "";
  const rows = findings
    .map((row) => `<li><strong>${escapeHtml(row.kind || "finding")}</strong> · ${escapeHtml(row.title || row.rule || row.summary || "")}</li>`)
    .join("");
  return `${honesty}<ul class="ticker-hub-list">${rows}</ul>`;
}

function renderHistory(section) {
  const data = section.data || {};
  const theses = Array.isArray(data.theses) ? data.theses : [];
  const thesisHtml = theses.length
    ? `<ul class="ticker-hub-list">${theses.map((row) => `<li>${escapeHtml(row.body || "")}</li>`).join("")}</ul>`
    : `<p class="muted">No recorded thesis for this ticker.</p>`;
  return `<p>${escapeHtml(data.name || "Name unknown")} · SIC ${escapeHtml(data.sic || "Unknown")}</p>${thesisHtml}`;
}

function renderJournal(section) {
  const entries = Array.isArray(section.data?.entries) ? section.data.entries : [];
  if (!entries.length) return emptyState(section);
  return `<ul class="ticker-hub-list">${entries
    .map((row) => `<li>${escapeHtml(row.decision_date || "")} · ${escapeHtml(row.decision || "")} · ${escapeHtml(row.reason || "")}</li>`)
    .join("")}</ul>`;
}

function renderBench(section) {
  const data = section.data || {};
  return `
    <dl class="ticker-hub-kpis">
      <div><dt>Role</dt><dd>${escapeHtml(data.role || "none")}</dd></div>
      <div><dt>Screen tier</dt><dd>${escapeHtml(data.tier || "—")}</dd></div>
      <div><dt>Starter</dt><dd>${escapeHtml(fmtNum(data.starter_low))} – ${escapeHtml(fmtNum(data.starter_high))}</dd></div>
      <div><dt>Stop</dt><dd>${escapeHtml(fmtNum(data.stop_price))}</dd></div>
    </dl>
    <p>Add trigger ${escapeHtml(fmtNum(data.add_trigger))}. Trim date ${escapeHtml(data.pre_earnings_trim_date || "Unknown")}.</p>`;
}

function renderPeers(section) {
  const peers = Array.isArray(section.data?.peers) ? section.data.peers : [];
  const sic = section.data?.sic || "Unknown";
  if (!peers.length) {
    return `<p>SIC ${escapeHtml(sic)}</p>${emptyState(section)}`;
  }
  return `<p>SIC ${escapeHtml(sic)}</p><ul class="ticker-hub-peers">${peers
    .map((row) => `<li>${tickerHubAnchor(row.ticker, `${row.ticker} ${row.name || ""}`.trim())}</li>`)
    .join("")}</ul>`;
}

const RENDERERS = {
  price_action: renderPrice,
  capital_flow: renderFlow,
  four_pillar_brief: renderPillars,
  catalysts: renderCatalysts,
  filing_intel: renderFilings,
  xbrl_inflection: renderXbrl,
  insiders: renderInsiders,
  institutions: renderInstitutions,
  short_interest: renderShortInterest,
  earnings: renderEarnings,
  sic_profile: renderSicProfile,
  company_history: renderHistory,
  journal: renderJournal,
  bench: renderBench,
  peers: renderPeers,
  synapses: renderSynapses,
};

export function renderTickerHubSection(section) {
  if (!section) return "";
  const body =
    section.status === "loading"
      ? `<p class="ticker-hub-empty" role="status">Loading…</p>`
      : section.status === "no_data" || !section.data
        ? emptyState(section)
        : (RENDERERS[section.id] || (() => emptyState(section)))(section);
  return `<article class="ticker-hub-card" id="tickerHub-${escapeHtml(section.id)}" data-ticker-hub-section="${escapeHtml(section.id)}" data-state="${escapeHtml(section.status || "no_data")}">
    <header>
      <h3>${escapeHtml(section.title || section.id)}</h3>
      <p class="ticker-hub-why">${escapeHtml(section.why || "")}</p>
      ${stampLine(section)}
    </header>
    <div class="ticker-hub-card-body">${body}</div>
  </article>`;
}

export function renderTickerHubSkeleton(ticker) {
  const sections = {};
  for (const id of TICKER_HUB_SECTION_ORDER) {
    sections[id] = {
      id,
      title: id,
      why: "Loading this stream.",
      status: "loading",
      as_of: null,
      source: null,
      message: "Loading…",
      data: null,
    };
  }
  return renderTickerHub({
    ticker,
    as_of: null,
    completeness: { measured: 0, total: TICKER_HUB_SECTION_ORDER.length },
    sections,
  });
}

export function renderTickerHub(payload) {
  if (!payload || !payload.ticker) {
    return `<p class="ticker-hub-empty" role="status">Search a ticker to open its hub.</p>`;
  }
  const completeness = payload.completeness || {};
  const nav = TICKER_HUB_SECTION_ORDER.map((id) => {
    const section = payload.sections?.[id];
    return `<a href="#tickerHub-${escapeHtml(id)}">${escapeHtml(section?.title || id)}</a>`;
  }).join("");
  const freshness = TICKER_HUB_SECTION_ORDER.map((id) => {
    const section = payload.sections?.[id] || {};
    return `<li><span>${escapeHtml(section.title || id)}</span> <strong>${escapeHtml(section.as_of || "No data yet")}</strong></li>`;
  }).join("");
  const cards = TICKER_HUB_SECTION_ORDER.map((id) => renderTickerHubSection(payload.sections?.[id])).join("");
  return `
    <div class="ticker-hub-hero">
      <h2 id="tickerHubHeading">${escapeHtml(payload.ticker)}</h2>
      <p class="muted">Read-only research hub. As of ${escapeHtml(payload.as_of || "Unknown")}. ${escapeHtml(String(completeness.measured ?? 0))} of ${escapeHtml(String(completeness.total ?? TICKER_HUB_SECTION_ORDER.length))} streams have stored data.</p>
    </div>
    <nav class="ticker-hub-jump" aria-label="Ticker hub sections">${nav}</nav>
    <section class="ticker-hub-freshness" aria-label="Stream freshness">
      <h3>Stream completeness</h3>
      <ul>${freshness}</ul>
    </section>
    <div class="ticker-hub-grid">${cards}</div>`;
}

export function drawTickerHubChart(payload) {
  const host = document.getElementById("tickerHubChart");
  const bars = payload?.sections?.price_action?.data?.bars;
  if (!host || !Array.isArray(bars) || !bars.length) return;
  const lib = window.LightweightCharts;
  if (!lib?.createChart) {
    host.innerHTML = `<p class="muted">Chart library unavailable. Last close ${escapeHtml(fmtNum(payload.sections.price_action.data.last_close))}.</p>`;
    return;
  }
  host.innerHTML = "";
  const dark = document.body?.dataset?.colorTheme === "dark";
  const chart = lib.createChart(host, {
    height: 280,
    layout: { background: { color: "transparent" }, textColor: dark ? "#ece7dc" : "#1a1a1a" },
    rightPriceScale: { borderVisible: false },
    timeScale: { borderVisible: false },
  });
  const candles = chart.addCandlestickSeries({
    upColor: "#2d5a4a",
    downColor: "#c94949",
    borderVisible: false,
    wickUpColor: "#2d5a4a",
    wickDownColor: "#c94949",
  });
  candles.setData(
    bars
      .filter((row) => row.date && row.close != null)
      .map((row) => ({
        time: row.date,
        open: row.open ?? row.close,
        high: row.high ?? row.close,
        low: row.low ?? row.close,
        close: row.close,
      })),
  );
  const closes = bars.map((row) => Number(row.close)).filter((value) => Number.isFinite(value));
  const smaSeries = (window) => {
    const out = [];
    for (let i = window - 1; i < bars.length; i += 1) {
      const slice = closes.slice(i - window + 1, i + 1);
      if (slice.length < window) continue;
      const avg = slice.reduce((sum, value) => sum + value, 0) / window;
      if (bars[i]?.date) out.push({ time: bars[i].date, value: avg });
    }
    return out;
  };
  if (closes.length >= 50) {
    const sma50 = chart.addLineSeries({ color: "#1a3a2e", lineWidth: 2, title: "50-day" });
    sma50.setData(smaSeries(50));
  }
  if (closes.length >= 200) {
    const sma200 = chart.addLineSeries({ color: "#c9a962", lineWidth: 2, title: "200-day" });
    sma200.setData(smaSeries(200));
  }
  chart.timeScale().fitContent();
}
