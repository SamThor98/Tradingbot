/**
 * Ticker Hub client helpers: deep links, HTML rendering, and list enhancers.
 * Read-only research display.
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

const SECTION_TITLES = Object.freeze({
  price_action: "Price action",
  capital_flow: "Capital flow",
  four_pillar_brief: "Four-pillar brief",
  catalysts: "Catalysts",
  filing_intel: "Filing intel",
  xbrl_inflection: "XBRL inflection",
  insiders: "Insiders",
  institutions: "Institutions",
  short_interest: "Short interest",
  earnings: "Earnings",
  sic_profile: "SIC profile",
  company_history: "Company history",
  journal: "Journal",
  bench: "Bench",
  peers: "Peers",
  synapses: "Synapses",
});

function sectionTitle(section) {
  const id = section?.id || "";
  const title = String(section?.title || "").trim();
  if (title && title !== id && !title.includes("_")) return title;
  return SECTION_TITLES[id] || title.replace(/_/g, " ") || "";
}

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
  const asOf = shown(section?.as_of);
  if (!asOf) return `<p class="ticker-hub-stamp" hidden></p>`;
  return `<p class="ticker-hub-stamp">As of ${escapeHtml(asOf)}</p>`;
}

function emptyState() {
  return `<p class="ticker-hub-empty" role="status"></p>`;
}

function kpi(label, value) {
  const text = value == null ? "" : String(value).trim();
  if (!text || text === "-" || text === "Unknown") return "";
  return `<div><dt>${escapeHtml(label)}</dt><dd>${escapeHtml(text)}</dd></div>`;
}

function shown(value) {
  const text = value == null ? "" : String(value).trim();
  if (!text || text === "-" || text === "Unknown" || text === "Unknown date") return "";
  return text;
}

function fmtNum(value, digits = 2) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "";
  return number.toFixed(digits);
}

function fmtPct(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "";
  return `${(number * 100).toFixed(1)}%`;
}

function renderPrice(section) {
  const data = section.data || {};
  const levels = data.levels || {};
  const last = fmtNum(data.last_close);
  const sma50 = fmtNum(data.sma50);
  const sma200 = fmtNum(data.sma200);
  const ret = fmtPct(data.return_1m);
  const high20 = fmtNum(levels.high_20d);
  const low20 = fmtNum(levels.low_20d);
  const high52 = fmtNum(levels.high_52w);
  const low52 = fmtNum(levels.low_52w);
  return `
    <dl class="ticker-hub-kpis">
      ${kpi("Last close", last)}
      ${kpi("50-day", sma50)}
      ${kpi("200-day", sma200)}
      ${kpi("1 month", ret)}
    </dl>
    <div id="tickerHubChart" class="ticker-hub-chart" role="img" aria-label="Price chart with 50-day and 200-day lines"></div>
    <ul class="ticker-hub-levels">
      ${high20 || low20 ? `<li>20-day high ${escapeHtml(high20)} low ${escapeHtml(low20)}</li>` : ""}
      ${high52 || low52 ? `<li>52-week high ${escapeHtml(high52)} low ${escapeHtml(low52)}</li>` : ""}
    </ul>`;
}

function renderFlow(section) {
  const data = section.data || {};
  const personality = data.personality || {};
  const ratio = fmtNum(data.up_down_volume_ratio, 2);
  const summary = personality.summary || personality.personality_summary || "";
  return `
    <dl class="ticker-hub-kpis">
      ${kpi("Up/down volume", ratio)}
      ${kpi("Accumulation days", data.accumulation_days == null ? "" : data.accumulation_days)}
    </dl>
    ${summary ? `<p>${escapeHtml(summary)}</p>` : ""}`;
}

function renderPillars(section) {
  const data = section.data || {};
  const pillars = Array.isArray(data.pillars) ? data.pillars : [];
  const rows = pillars
    .map((pillar) => {
      const name = pillar.label || pillar.name || String(pillar.id || "Pillar").replace(/_/g, " ");
      const score = pillar.score == null ? "" : String(pillar.score);
      const evidence = pillar.evidence || pillar.summary || "";
      return `<li><strong>${escapeHtml(name)}</strong>${score ? ` score ${escapeHtml(score)}` : ""}${evidence ? `<div class="muted">${escapeHtml(evidence)}</div>` : ""}</li>`;
    })
    .join("");
  return `${data.score == null ? "" : `<p>Composite score ${escapeHtml(data.score)}</p>`}<ul class="ticker-hub-list">${rows}</ul>`;
}

function countdownBadge(item) {
  const days = Number(item.days_until);
  if (item.days_until == null || !Number.isFinite(days)) return "";
  const urgency = days < 0 ? "past" : days <= 7 ? "red" : days <= 30 ? "amber" : "normal";
  const label = days < 0 ? `${Math.abs(days)}d ago` : days === 0 ? "TODAY" : `T-${days}d`;
  return `<span class="cd-chip cd-${urgency}">${escapeHtml(label)}</span> `;
}

function renderCatalysts(section) {
  const items = Array.isArray(section.data?.items) ? section.data.items : [];
  if (!items.length) return emptyState(section);
  const scheduled = items.filter((item) => item.scheduled || item.source === "dated_catalysts");
  const history = items.filter((item) => !(item.scheduled || item.source === "dated_catalysts"));
  const rows = history
    .map(
      (item) =>
        `<li><span class="ticker-hub-tier">${escapeHtml(item.tier_label || "")}</span> ${escapeHtml(shown(item.date))} ${escapeHtml(item.title || "")}</li>`,
    )
    .join("");
  let timeline = "";
  if (scheduled.length) {
    const nodes = scheduled
      .map((item) => {
        const days = Number(item.days_until);
        const urgency = item.days_until == null || !Number.isFinite(days) ? "none" : days < 0 ? "past" : days <= 7 ? "red" : days <= 30 ? "amber" : "normal";
        const unverified = item.verified === false && !item.estimated;
        const type = String(item.event_type || "catalyst").replace(/_/g, " ");
        const src = item.source_url
          ? ` <a class="cd-src" href="${escapeHtml(item.source_url)}" target="_blank" rel="noopener noreferrer">filing</a>`
          : "";
        return `<li class="cd-tl-item cd-${urgency}${unverified ? " cd-is-unverified" : ""}">${countdownBadge(item)}<span class="ticker-hub-tier">${escapeHtml(item.tier_label || "")}</span> <strong>${escapeHtml(type)}</strong> ${escapeHtml(item.date || "")} ${escapeHtml(item.title || "")}${unverified ? ' <span class="cd-flag cd-unverified">Unverified</span>' : ""}${src}${item.note ? `<div class="muted cd-note">${escapeHtml(item.note)}</div>` : ""}</li>`;
      })
      .join("");
    timeline = `<div class="cd-ticker-timeline"><div class="cd-next-head"><span class="kicker">Catalyst countdown</span></div><ol class="ticker-hub-list cd-timeline">${nodes}</ol></div>`;
  }
  const hist = rows ? `<ul class="ticker-hub-list">${rows}</ul>` : "";
  return timeline + hist;
}

function renderFilings(section) {
  const events = Array.isArray(section.data?.events) ? section.data.events : [];
  if (!events.length) return emptyState(section);
  const rows = events
    .map((event) => {
      return `<li>${escapeHtml(shown(event.event_date))} ${escapeHtml(event.summary || "")}</li>`;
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
        `<tr><td>${escapeHtml(shown(row.period_end))}</td><td>${escapeHtml(fmtNum(row.revenue, 0))}</td><td>${escapeHtml(fmtNum(row.gross_margin))}</td><td>${escapeHtml(fmtNum(row.net_income, 0))}</td></tr>`,
    )
    .join("");
  const ttm = fmtNum(snap.ttm_revenue, 0);
  const yoy = snap.revenue_yoy_pct == null ? "" : `${fmtNum(snap.revenue_yoy_pct, 1)}%`;
  const gm = snap.gross_margin_pct == null ? "" : `${fmtNum(snap.gross_margin_pct, 1)}%`;
  const trendBits = [];
  if (trend.revenue_accelerating === true || trend.revenue_accelerating === false) {
    trendBits.push(`Revenue accelerating: ${trend.revenue_accelerating ? "yes" : "no"}`);
  }
  if (trend.margins_turning_up === true || trend.margins_turning_up === false) {
    trendBits.push(`Margins turning up: ${trend.margins_turning_up ? "yes" : "no"}`);
  }
  return `
    <dl class="ticker-hub-kpis">
      ${kpi("TTM revenue", ttm)}
      ${kpi("Revenue YoY", yoy)}
      ${kpi("Gross margin", gm)}
    </dl>
    ${trendBits.length ? `<p>${escapeHtml(trendBits.join(". "))}.</p>` : ""}
    ${qRows ? `<table class="ticker-hub-table"><caption class="visually-hidden">Quarterly XBRL trend</caption><thead><tr><th>Period</th><th>Revenue</th><th>Gross margin</th><th>Net income</th></tr></thead><tbody>${qRows}</tbody></table>` : ""}`;
}

function renderInsiders(section) {
  const rows = Array.isArray(section.data?.transactions) ? section.data.transactions : [];
  if (!rows.length) return emptyState(section);
  const cluster = section.data?.cluster_buy
    ? `<p>Cluster buy detected.</p>`
    : "";
  return `${cluster}<ul class="ticker-hub-list">${rows
    .map((row) => `<li>${escapeHtml(shown(row.filing_date || row.date))} ${escapeHtml(row.code || row.transaction_code || "")} ${escapeHtml(row.insider || row.owner || row.reporting_owner || "")}</li>`)
    .join("")}</ul>`;
}

function renderInstitutions(section) {
  const data = section.data || {};
  const holders = Array.isArray(data.holders) ? data.holders : [];
  const holderRows = holders
    .map((row) => {
      const name = row.manager || row.name || "";
      const shares = fmtNum(row.shares, 0);
      return `<li>${escapeHtml(name)}${shares ? ` ${escapeHtml(shares)} shares` : ""}</li>`;
    })
    .join("");
  const sharesChange = fmtNum(data.shares_change, 0);
  return `
    <dl class="ticker-hub-kpis">
      ${kpi("Period", data.period)}
      ${kpi("Holders", data.holder_count)}
      ${kpi("Holder change", data.holder_count_change)}
      ${kpi("Share change", sharesChange)}
    </dl>
    ${holderRows ? `<ul class="ticker-hub-list">${holderRows}</ul>` : emptyState(section)}`;
}

function renderShortInterest(section) {
  const data = section.data || {};
  const shares = fmtNum(data.shares_short, 0);
  const dtc = fmtNum(data.days_to_cover, 2);
  return `
    <dl class="ticker-hub-kpis">
      ${kpi("Settlement", data.settlement_date)}
      ${kpi("Shares short", shares)}
      ${kpi("Days to cover", dtc)}
      ${kpi("Change", data.change_pct == null ? "" : `${fmtNum(data.change_pct, 1)}%`)}
    </dl>`;
}

function renderEarnings(section) {
  const data = section.data || {};
  const history = Array.isArray(data.history) ? data.history : [];
  const rows = history
    .map((row) => `<li>${escapeHtml(shown(row.date))} ${escapeHtml(row.status || "")} ${escapeHtml(row.form || "")}</li>`)
    .join("");
  const next = data.next_earnings_label || data.next_earnings_date || "";
  return `
    ${next ? `<p>Next earnings: ${escapeHtml(next)}</p>` : ""}
    ${rows ? `<ul class="ticker-hub-list">${rows}</ul>` : emptyState(section)}`;
}

function renderSicProfile(section) {
  const data = section.data || {};
  return `
    <dl class="ticker-hub-kpis">
      ${kpi("SIC", data.sic)}
      ${kpi("Industry", data.sic_description)}
      ${kpi("Division", data.sic_division)}
      ${kpi("Name", data.name)}
    </dl>`;
}

function renderSynapses(section) {
  const findings = Array.isArray(section.data?.findings) ? section.data.findings : [];
  if (!findings.length) return emptyState(section);
  const rows = findings
    .map((row) => `<li><strong>${escapeHtml(row.kind || "")}</strong> ${escapeHtml(row.title || row.rule || row.summary || "")}</li>`)
    .join("");
  return `<ul class="ticker-hub-list">${rows}</ul>`;
}

function renderHistory(section) {
  const data = section.data || {};
  const theses = Array.isArray(data.theses) ? data.theses : [];
  const thesisHtml = theses.length
    ? `<ul class="ticker-hub-list">${theses.map((row) => `<li>${escapeHtml(row.body || "")}</li>`).join("")}</ul>`
    : "";
  const bits = [data.name, data.sic ? `SIC ${data.sic}` : ""].filter(Boolean);
  return `${bits.length ? `<p>${escapeHtml(bits.join(" | "))}</p>` : ""}${thesisHtml}`;
}

function renderJournal(section) {
  const entries = Array.isArray(section.data?.entries) ? section.data.entries : [];
  if (!entries.length) return emptyState(section);
  return `<ul class="ticker-hub-list">${entries
    .map((row) => `<li>${escapeHtml(row.decision_date || "")} ${escapeHtml(row.decision || "")} ${escapeHtml(row.reason || "")}</li>`)
    .join("")}</ul>`;
}

function renderBench(section) {
  const data = section.data || {};
  const starterLow = fmtNum(data.starter_low);
  const starterHigh = fmtNum(data.starter_high);
  const stop = fmtNum(data.stop_price);
  const add = fmtNum(data.add_trigger);
  const starter = !starterLow && !starterHigh ? "" : `${starterLow} - ${starterHigh}`;
  return `
    <dl class="ticker-hub-kpis">
      ${kpi("Role", data.role)}
      ${kpi("Screen tier", data.tier)}
      ${kpi("Starter", starter)}
      ${kpi("Stop", stop)}
    </dl>
    ${!add && !data.pre_earnings_trim_date ? "" : `<p>${add ? `Add trigger ${escapeHtml(add)}. ` : ""}${data.pre_earnings_trim_date ? `Trim date ${escapeHtml(data.pre_earnings_trim_date)}.` : ""}</p>`}`;
}

function renderPeers(section) {
  const peers = Array.isArray(section.data?.peers) ? section.data.peers : [];
  const sic = section.data?.sic || "";
  if (!peers.length) {
    return `${sic ? `<p>SIC ${escapeHtml(sic)}</p>` : ""}${emptyState(section)}`;
  }
  return `${sic ? `<p>SIC ${escapeHtml(sic)}</p>` : ""}<ul class="ticker-hub-peers">${peers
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
      ? `<p class="ticker-hub-empty" role="status"></p>`
      : section.status === "no_data" || !section.data
        ? emptyState(section)
        : (RENDERERS[section.id] || (() => emptyState(section)))(section);
  return `<article class="ticker-hub-card" id="tickerHub-${escapeHtml(section.id)}" data-ticker-hub-section="${escapeHtml(section.id)}" data-state="${escapeHtml(section.status || "no_data")}">
    <header>
      <h3>${escapeHtml(sectionTitle(section))}</h3>
      <p class="ticker-hub-why" hidden></p>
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
      title: SECTION_TITLES[id] || id.replace(/_/g, " "),
      why: "",
      status: "loading",
      as_of: null,
      source: null,
      message: "Loading...",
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
    return `<p class="ticker-hub-empty" role="status"></p>`;
  }
  const nav = TICKER_HUB_SECTION_ORDER.map((id) => {
    const section = payload.sections?.[id];
    return `<a href="#tickerHub-${escapeHtml(id)}">${escapeHtml(sectionTitle(section || { id }))}</a>`;
  }).join("");
  const cards = TICKER_HUB_SECTION_ORDER.map((id) => renderTickerHubSection(payload.sections?.[id])).join("");
  return `
    <div class="ticker-hub-hero">
      <h2 id="tickerHubHeading">${escapeHtml(payload.ticker)}</h2>
      <p class="muted" hidden></p>
    </div>
    <nav class="ticker-hub-jump" aria-label="Ticker hub sections">${nav}</nav>
    <section class="ticker-hub-freshness" aria-label="" hidden>
      <h3></h3>
      <ul></ul>
    </section>
    <div class="ticker-hub-grid">${cards}</div>`;
}

export function drawTickerHubChart(payload) {
  const host = document.getElementById("tickerHubChart");
  const bars = payload?.sections?.price_action?.data?.bars;
  if (!host || !Array.isArray(bars) || !bars.length) return;
  const lib = window.LightweightCharts;
  if (!lib?.createChart) {
    host.innerHTML = `<p class="muted">Last close ${escapeHtml(fmtNum(payload.sections.price_action.data.last_close))}.</p>`;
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
