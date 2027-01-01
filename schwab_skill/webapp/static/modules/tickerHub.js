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

export const TICKER_HUB_PANELS = Object.freeze([
  { id: "insiders", num: "1", label: "Insiders", sections: ["insiders"] },
  { id: "fundamentals", num: "2", label: "Fundamentals", sections: ["xbrl_inflection", "earnings"] },
  { id: "institutions", num: "3", label: "Institutions", sections: ["institutions", "short_interest"] },
  { id: "profile", num: "4", label: "Profile", sections: ["sic_profile", "company_history", "peers", "capital_flow"] },
  { id: "filings", num: "5", label: "Filings", sections: ["filing_intel"] },
  { id: "catalysts", num: "6", label: "Catalysts", sections: ["catalysts", "journal", "bench", "synapses"] },
]);

const SECTION_PANEL = {};
for (const panel of TICKER_HUB_PANELS) {
  for (const id of panel.sections) SECTION_PANEL[id] = panel.id;
}

const TICKER_RE = /^[A-Z][A-Z0-9.\-]{0,9}$/;
const PILLAR_LABELS = {
  capital_flows: "P1 Capital Flows In",
  p1_flow: "P1 Capital Flows In",
  price_action_confirms: "P2 Price Action Confirms",
  p2_price: "P2 Price Action Confirms",
  catalyst_significance: "P3 Catalyst Significance",
  p3_catalyst: "P3 Catalyst Significance",
  business_inflection: "P4 Business Inflection",
  business_about_to_inflect: "P4 Business Inflection",
  quality_growth_business: "P4 Business Inflection",
  p4_inflect: "P4 Business Inflection",
};

const chartState = {
  bars: [],
  days: 126,
  levels: {},
  lastClose: null,
  chart: null,
};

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

function fmtInt(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return Math.round(number).toLocaleString("en-US");
}

function fmtUsd(value, digits = 2) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return `$${number.toFixed(digits)}`;
}

function fmtPct(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return `${(number * 100).toFixed(1)}%`;
}

function fmtPctPoints(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return `${number.toFixed(1)}%`;
}

function kpi(label, value, tone) {
  return `<div class="term-kpi ticker-hub-kpi${tone ? ` kpi-${tone}` : ""}"><dt>${escapeHtml(label)}</dt><dd>${escapeHtml(value)}</dd></div>`;
}

function evidenceLines(evidence) {
  if (evidence == null || evidence === "") return [];
  if (typeof evidence === "string") return [evidence];
  if (Array.isArray(evidence)) return evidence.map((item) => (typeof item === "string" ? item : JSON.stringify(item)));
  if (typeof evidence === "object") {
    return Object.entries(evidence)
      .filter(([, value]) => value != null && value !== "")
      .slice(0, 8)
      .map(([key, value]) => `${key.replace(/_/g, " ")}: ${typeof value === "object" ? JSON.stringify(value) : value}`);
  }
  return [String(evidence)];
}

function pillarState(pillar) {
  if (pillar?.passed === true || pillar?.pass === true) return "pass";
  if (pillar?.passed === false || pillar?.pass === false) return "fail";
  const score = Number(pillar?.score);
  if (Number.isFinite(score)) return score >= 3 ? "pass" : "fail";
  return "unmeasured";
}

function pillarRadarSvg(pillars, size = 168) {
  const rows = Array.isArray(pillars) ? pillars.slice(0, 4) : [];
  while (rows.length < 4) rows.push({});
  const cx = size / 2;
  const cy = size / 2;
  const r = size * 0.36;
  const vals = rows.map((pillar) => {
    const score = Number(pillar.score);
    if (Number.isFinite(score)) return Math.max(0.12, Math.min(1, score / 5));
    const state = pillarState(pillar);
    return state === "pass" ? 1 : state === "fail" ? 0.3 : 0.12;
  });
  const dirs = [
    [0, -1],
    [1, 0],
    [0, 1],
    [-1, 0],
  ];
  const poly = vals.map((v, i) => `${(cx + dirs[i][0] * r * v).toFixed(1)},${(cy + dirs[i][1] * r * v).toFixed(1)}`).join(" ");
  const outer = dirs.map(([dx, dy]) => `${(cx + dx * r).toFixed(1)},${(cy + dy * r).toFixed(1)}`).join(" ");
  const mid = dirs.map(([dx, dy]) => `${(cx + dx * r * 0.5).toFixed(1)},${(cy + dy * r * 0.5).toFixed(1)}`).join(" ");
  const labels = ["P1", "P2", "P3", "P4"];
  const labelPos = [
    [cx, 12],
    [size - 10, cy + 3],
    [cx, size - 4],
    [10, cy + 3],
  ];
  return `<svg class="ticker-hub-radar" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true">
    <polygon points="${outer}" fill="none" stroke="rgba(148,163,184,0.22)" stroke-width="1"/>
    <polygon points="${mid}" fill="none" stroke="rgba(148,163,184,0.12)" stroke-dasharray="2 2"/>
    <line x1="${cx}" y1="${cy - r}" x2="${cx}" y2="${cy + r}" stroke="rgba(148,163,184,0.12)"/>
    <line x1="${cx - r}" y1="${cy}" x2="${cx + r}" y2="${cy}" stroke="rgba(148,163,184,0.12)"/>
    <polygon points="${poly}" fill="rgba(0,208,156,0.24)" stroke="#00D09C" stroke-width="1.8"/>
    ${vals
      .map((v, i) => {
        const px = cx + dirs[i][0] * r * v;
        const py = cy + dirs[i][1] * r * v;
        const state = pillarState(rows[i]);
        const color = state === "pass" ? "#00D09C" : state === "fail" ? "#FF4757" : "#64748B";
        return `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="3.2" fill="${color}"/>`;
      })
      .join("")}
    ${labels.map((label, i) => `<text x="${labelPos[i][0]}" y="${labelPos[i][1]}" text-anchor="middle" fill="#8FA1BC" font-size="9" font-family="monospace">${label}</text>`).join("")}
  </svg>`;
}

function renderPrice(section) {
  const data = section.data || {};
  const levels = data.levels || {};
  return `
    <dl class="ticker-hub-kpis">
      ${kpi("Last close", fmtNum(data.last_close), "emerald")}
      ${kpi("50-day", fmtNum(data.sma50), "cyan")}
      ${kpi("200-day", fmtNum(data.sma200))}
      ${kpi("1 month", fmtPct(data.return_1m), "amber")}
    </dl>
    <div class="ticker-hub-chart-toolbar">
      <span class="kicker">CANDLES + STOP / BUY / TRIM</span>
      <div class="term-tf-group" id="tickerHubTfGroup" role="tablist" aria-label="Chart timeframe">
        <button type="button" class="term-tf-btn" data-days="21">1M</button>
        <button type="button" class="term-tf-btn" data-days="63">3M</button>
        <button type="button" class="term-tf-btn active" data-days="126">6M</button>
        <button type="button" class="term-tf-btn" data-days="252">1Y</button>
      </div>
    </div>
    <div class="ohlc-bar mono" id="tickerHubOhlc">Hover chart for OHLC · Stop / Buy Zone / Trim levels plotted</div>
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
      ${kpi("Up/down volume", fmtNum(data.up_down_volume_ratio, 2), "emerald")}
      ${kpi("Accumulation days", data.accumulation_days ?? "—", "cyan")}
    </dl>
    <p>${escapeHtml(personality.summary || personality.personality_summary || "Personality is unmeasured.")}</p>`;
}

function renderPillars(section) {
  const data = section.data || {};
  const pillars = Array.isArray(data.pillars) ? data.pillars : [];
  const derived = String(section.source || data.source_module || "").includes("derived");
  const cards = pillars
    .map((pillar) => {
      const name = PILLAR_LABELS[pillar.id] || pillar.label || pillar.id || pillar.name || "Pillar";
      const state = pillarState(pillar);
      const score = pillar.score ?? "—";
      const lines = evidenceLines(pillar.evidence || pillar.summary || "");
      const badge = state === "pass" ? "PASS" : state === "fail" ? "FAIL" : "UNMEASURED";
      return `<details class="pillar-card ${state}" ${state === "pass" ? "open" : ""}>
        <summary>
          <strong>${escapeHtml(name)}</strong>
          <span class="term-pill ${state === "pass" ? "pass" : state === "fail" ? "fail" : ""}">${escapeHtml(badge)} · ${escapeHtml(score)}</span>
          ${derived ? '<span class="term-badge derived">DERIVED</span>' : ""}
        </summary>
        ${lines.length ? `<ul class="evidence-list">${lines.map((line) => `<li>${escapeHtml(line)}</li>`).join("")}</ul>` : `<p class="muted">No stored evidence yet.</p>`}
      </details>`;
    })
    .join("");
  return `<div class="ticker-hub-scorecard">
    <div class="radar-hero">${pillarRadarSvg(pillars)}</div>
    <p class="pillar-score mono">Composite score ${escapeHtml(data.score ?? "—")}</p>
    <div class="pillar-list">${cards}</div>
  </div>`;
}

function renderCatalysts(section) {
  const items = Array.isArray(section.data?.items) ? section.data.items : [];
  if (!items.length) return emptyState(section);
  const rows = items
    .map(
      (item) =>
        `<tr><td><span class="term-pill warn ticker-hub-tier">${escapeHtml(item.tier_label || "Unclassified")}</span></td><td class="mono">${escapeHtml(item.date || "Unknown date")}</td><td>${escapeHtml(item.title || "")}</td></tr>`,
    )
    .join("");
  return `<div class="term-table-wrap"><table class="term-table ticker-hub-table"><thead><tr><th>Tier</th><th>Date</th><th>Event</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderFilings(section) {
  const events = Array.isArray(section.data?.events) ? section.data.events : [];
  const filings = Array.isArray(section.data?.filings) ? section.data.filings : [];
  if (!events.length && !filings.length) return emptyState(section);
  const eventRows = events
    .map((event) => {
      const ai = event.llm_used ? "AI summary" : "Stored excerpt";
      return `<tr><td class="mono">${escapeHtml(event.event_date || "Unknown date")}</td><td>${escapeHtml(ai)}</td><td>${escapeHtml(event.summary || "")}</td></tr>`;
    })
    .join("");
  const filingRows = filings
    .map(
      (row) =>
        `<tr><td class="mono">${escapeHtml(row.filing_date || "—")}</td><td>${escapeHtml(row.form || "—")}</td><td class="mono">${escapeHtml(row.accession || "—")}</td></tr>`,
    )
    .join("");
  return `${eventRows ? `<div class="term-table-wrap"><table class="term-table ticker-hub-table"><thead><tr><th>Date</th><th>Kind</th><th>Filing Intel</th></tr></thead><tbody>${eventRows}</tbody></table></div>` : ""}
    ${filingRows ? `<div class="term-table-wrap"><table class="term-table ticker-hub-table"><thead><tr><th>Filed</th><th>Form</th><th>Accession</th></tr></thead><tbody>${filingRows}</tbody></table></div>` : ""}`;
}

function renderXbrl(section) {
  const data = section.data || {};
  const snap = data.snapshot || {};
  const trend = data.trend || {};
  const quarters = Array.isArray(data.quarters) ? data.quarters : [];
  const shares = Number(snap.shares_diluted);
  const qRows = quarters
    .map((row) => {
      const ni = Number(row.net_income);
      const eps = Number.isFinite(ni) && Number.isFinite(shares) && shares !== 0 ? ni / shares : row.eps;
      return `<tr>
        <td class="mono">${escapeHtml(row.period_end || "—")}</td>
        <td class="num mono">${escapeHtml(fmtInt(row.revenue))}</td>
        <td class="num mono">${escapeHtml(fmtNum(eps, 2))}</td>
        <td class="num mono">${escapeHtml(fmtPctPoints(row.gross_margin))}</td>
        <td class="num mono">${escapeHtml(fmtPctPoints(row.operating_margin))}</td>
        <td class="num mono">${escapeHtml(fmtInt(row.net_income))}</td>
        <td class="num mono">${escapeHtml(fmtInt(row.cash ?? row.cash_and_equivalents))}</td>
        <td class="num mono">${escapeHtml(fmtInt(row.debt ?? row.total_debt))}</td>
      </tr>`;
    })
    .join("");
  return `
    <dl class="ticker-hub-kpis">
      ${kpi("TTM revenue", fmtInt(snap.ttm_revenue), "cyan")}
      ${kpi("Revenue YoY", snap.revenue_yoy_pct == null ? "—" : `${fmtNum(snap.revenue_yoy_pct, 1)}%`, "emerald")}
      ${kpi("Gross margin", snap.gross_margin_pct == null ? "—" : `${fmtNum(snap.gross_margin_pct, 1)}%`)}
      ${kpi("Op. margin", snap.operating_margin_pct == null ? "—" : `${fmtNum(snap.operating_margin_pct, 1)}%`, "amber")}
    </dl>
    <p>Revenue accelerating: ${escapeHtml(String(trend.revenue_accelerating ?? "Unknown"))}. Margins turning up: ${escapeHtml(String(trend.margins_turning_up ?? "Unknown"))}.</p>
    ${
      qRows
        ? `<div class="term-table-wrap"><table class="term-table ticker-hub-table"><caption class="visually-hidden">Quarterly XBRL trend</caption><thead><tr><th>Period</th><th class="num">Revenue</th><th class="num">EPS</th><th class="num">Gross mgn</th><th class="num">Op mgn</th><th class="num">Net income</th><th class="num">Cash</th><th class="num">Debt</th></tr></thead><tbody>${qRows}</tbody></table></div>`
        : ""
    }`;
}

function insiderSide(row) {
  const code = String(row.code || row.transaction_code || "").toUpperCase();
  if (code === "P" || code === "A") return "buy";
  if (code === "S" || code === "D") return "sell";
  return "";
}

function renderInsiders(section) {
  const rows = Array.isArray(section.data?.transactions) ? section.data.transactions : [];
  if (!rows.length) return emptyState(section);
  const cluster = section.data?.cluster_buy
    ? `<p>Cluster buy detected in the stored Form 4 window.</p>`
    : `<p class="muted">No cluster buy is stored for this window.</p>`;
  const body = rows
    .map((row) => {
      const side = insiderSide(row);
      const pill = side === "buy" ? "buy" : side === "sell" ? "sell" : "";
      const label = side === "buy" ? "BUY" : side === "sell" ? "SELL" : escapeHtml(row.code || row.transaction_code || "—");
      return `<tr>
        <td class="mono">${escapeHtml(row.transaction_date || row.filing_date || row.date || "Unknown date")}</td>
        <td>${escapeHtml(row.owner_name || row.insider || row.owner || row.reporting_owner || "—")}</td>
        <td><span class="term-pill ${pill}">${label}</span></td>
        <td class="num mono">${escapeHtml(fmtInt(row.shares))}</td>
        <td class="num mono">${escapeHtml(fmtUsd(row.price))}</td>
        <td class="num mono">${escapeHtml(fmtUsd(row.value_usd ?? row.value, 0))}</td>
      </tr>`;
    })
    .join("");
  return `${cluster}<div class="term-table-wrap"><table class="term-table ticker-hub-table"><thead><tr><th>Date</th><th>Insider</th><th>Side</th><th class="num">Shares</th><th class="num">Price</th><th class="num">Value</th></tr></thead><tbody>${body}</tbody></table></div>`;
}

function holderChangePct(row, changes) {
  if (row.pct_change != null) return Number(row.pct_change);
  if (row.shares_change_pct != null) return Number(row.shares_change_pct);
  const name = String(row.manager || row.name || "");
  const pools = [...(changes?.increased || []), ...(changes?.decreased || [])];
  const hit = pools.find((item) => String(item.manager || "") === name);
  if (hit && Number(row.shares) && Number(hit.shares_change) && Number(row.shares) !== Number(hit.shares_change)) {
    const prior = Number(row.shares) - Number(hit.shares_change);
    if (prior) return (Number(hit.shares_change) / prior) * 100;
  }
  return null;
}

function renderInstitutions(section) {
  const data = section.data || {};
  const holders = Array.isArray(data.holders) ? data.holders : [];
  const changes = data.changes || {};
  const holderRows = holders
    .map((row) => {
      const pct = holderChangePct(row, changes);
      return `<tr>
        <td>${escapeHtml(row.manager || row.name || "Unknown holder")}</td>
        <td class="num mono">${escapeHtml(fmtInt(row.shares))}</td>
        <td class="num mono">${pct == null || !Number.isFinite(pct) ? "—" : `${pct > 0 ? "+" : ""}${pct.toFixed(1)}%`}</td>
        <td class="mono">${escapeHtml(row.filing_date || row.report_date || data.period || "—")}</td>
      </tr>`;
    })
    .join("");
  return `
    <dl class="ticker-hub-kpis">
      ${kpi("Period", data.period || "Unknown")}
      ${kpi("Holders", data.holder_count ?? "—", "cyan")}
      ${kpi("Holder change", data.holder_count_change ?? "—")}
      ${kpi("Share change", fmtInt(data.shares_change), "amber")}
    </dl>
    ${
      holderRows
        ? `<div class="term-table-wrap"><table class="term-table ticker-hub-table"><thead><tr><th>Holder</th><th class="num">Shares</th><th class="num">% change</th><th>Report date</th></tr></thead><tbody>${holderRows}</tbody></table></div>`
        : emptyState(section)
    }`;
}

function renderShortInterest(section) {
  const data = section.data || {};
  return `
    <dl class="ticker-hub-kpis">
      ${kpi("Settlement", data.settlement_date || "Unknown")}
      ${kpi("Shares short", fmtInt(data.shares_short), "crimson")}
      ${kpi("Days to cover", fmtNum(data.days_to_cover, 2), "amber")}
      ${kpi("Change", data.change_pct == null ? "—" : `${fmtNum(data.change_pct, 1)}%`)}
    </dl>`;
}

function renderEarnings(section) {
  const data = section.data || {};
  const history = Array.isArray(data.history) ? data.history : [];
  const rows = history
    .map((row) => `<tr><td class="mono">${escapeHtml(row.date || "Unknown date")}</td><td>${escapeHtml(row.status || "confirmed")}</td><td>${escapeHtml(row.form || "8-K")}</td></tr>`)
    .join("");
  return `
    <p>Next earnings: ${escapeHtml(data.next_earnings_label || data.next_earnings_date || "Unknown")} (${escapeHtml(data.next_earnings_status || "unmeasured")}).</p>
    ${rows ? `<div class="term-table-wrap"><table class="term-table ticker-hub-table"><thead><tr><th>Date</th><th>Status</th><th>Form</th></tr></thead><tbody>${rows}</tbody></table></div>` : emptyState(section)}`;
}

function renderSicProfile(section) {
  const data = section.data || {};
  return `
    <dl class="ticker-hub-kpis">
      ${kpi("SIC", data.sic || "Unknown")}
      ${kpi("Industry", data.sic_description || "Unknown", "cyan")}
      ${kpi("Division", data.sic_division || "Unknown")}
      ${kpi("Name", data.name || "Unknown", "emerald")}
    </dl>`;
}

function renderSynapses(section) {
  const findings = Array.isArray(section.data?.findings) ? section.data.findings : [];
  if (!findings.length) return emptyState(section);
  const honesty = section.data?.honesty_notice ? `<p class="muted">${escapeHtml(section.data.honesty_notice)}</p>` : "";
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
  const rows = entries
    .map(
      (row) =>
        `<tr><td class="mono">${escapeHtml(row.decision_date || "")}</td><td>${escapeHtml(row.decision || "")}</td><td>${escapeHtml(row.reason || "")}</td></tr>`,
    )
    .join("");
  return `<div class="term-table-wrap"><table class="term-table ticker-hub-table"><thead><tr><th>Date</th><th>Decision</th><th>Reason</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function renderBench(section) {
  const data = section.data || {};
  return `
    <dl class="ticker-hub-kpis">
      ${kpi("Role", data.role || "none")}
      ${kpi("Screen tier", data.tier || "—", "cyan")}
      ${kpi("Starter", `${fmtNum(data.starter_low)} – ${fmtNum(data.starter_high)}`, "emerald")}
      ${kpi("Stop", fmtNum(data.stop_price), "crimson")}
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
  const panel = SECTION_PANEL[section.id] || "";
  const featured = section.id === "price_action" || section.id === "four_pillar_brief" ? " is-featured" : "";
  return `<article class="ticker-hub-card term-card${featured}" id="tickerHub-${escapeHtml(section.id)}" data-ticker-hub-section="${escapeHtml(section.id)}" data-hub-panel="${escapeHtml(panel)}" data-state="${escapeHtml(section.status || "no_data")}">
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
  const tabs = TICKER_HUB_PANELS.map(
    (panel, idx) =>
      `<button type="button" class="ticker-hub-tab${idx === 0 ? " active" : ""}" data-hub-panel-btn="${panel.num}" data-hub-panel="${escapeHtml(panel.id)}" role="tab" aria-selected="${idx === 0 ? "true" : "false"}">${escapeHtml(panel.label)} <kbd>${panel.num}</kbd></button>`,
  ).join("");
  const cards = TICKER_HUB_SECTION_ORDER.map((id) => renderTickerHubSection(payload.sections?.[id])).join("");
  return `
    <div class="ticker-hub-hero">
      <h2 id="tickerHubHeading">${escapeHtml(payload.ticker)}</h2>
      <p class="muted">Read-only research hub. As of ${escapeHtml(payload.as_of || "Unknown")}. ${escapeHtml(String(completeness.measured ?? 0))} of ${escapeHtml(String(completeness.total ?? TICKER_HUB_SECTION_ORDER.length))} streams have stored data.</p>
    </div>
    <nav class="ticker-hub-jump" aria-label="Ticker hub sections">${tabs}</nav>
    <div class="ticker-hub-grid" data-term-kb-root data-active-panel="insiders">${cards}</div>`;
}

function sliceBars(bars, days) {
  const rows = Array.isArray(bars) ? bars : [];
  if (!days || rows.length <= days) return rows;
  return rows.slice(-days);
}

function smaSeries(bars, window) {
  const closes = bars.map((row) => Number(row.close)).filter((value) => Number.isFinite(value));
  const out = [];
  for (let i = window - 1; i < bars.length; i += 1) {
    const slice = closes.slice(i - window + 1, i + 1);
    if (slice.length < window) continue;
    const avg = slice.reduce((sum, value) => sum + value, 0) / window;
    if (bars[i]?.date) out.push({ time: bars[i].date, value: avg });
  }
  return out;
}

export function setTickerHubChartDays(days) {
  const next = Number(days);
  if (Number.isFinite(next) && next > 0) chartState.days = next;
}

export function setTickerHubChartLevels(levels) {
  chartState.levels = levels || {};
}

export function drawTickerHubChart(payload) {
  const host = document.getElementById("tickerHubChart");
  const data = payload?.sections?.price_action?.data || {};
  const bars = data.bars;
  if (Array.isArray(bars) && bars.length) chartState.bars = bars;
  if (data.last_close != null) chartState.lastClose = data.last_close;
  if (payload?.levels) chartState.levels = { ...chartState.levels, ...payload.levels };
  if (!host || !Array.isArray(chartState.bars) || !chartState.bars.length) return;
  const lib = window.LightweightCharts;
  if (!lib?.createChart) {
    host.innerHTML = `<p class="muted">Chart library unavailable. Last close ${escapeHtml(fmtNum(chartState.lastClose))}.</p>`;
    return;
  }
  if (chartState.chart) {
    try {
      chartState.chart.remove();
    } catch {
      /* previous chart node already gone */
    }
    chartState.chart = null;
  }
  host.innerHTML = "";
  const height = window.innerWidth <= 768 ? 300 : 420;
  const chart = lib.createChart(host, {
    width: host.clientWidth || 720,
    height,
    layout: {
      background: { type: "solid", color: "#0B0F17" },
      textColor: "#94A3B8",
      fontFamily: "'JetBrains Mono', 'Cascadia Code', ui-monospace, monospace",
      fontSize: 11,
    },
    grid: {
      vertLines: { color: "rgba(148, 163, 184, 0.06)" },
      horzLines: { color: "rgba(148, 163, 184, 0.07)" },
    },
    rightPriceScale: { borderColor: "rgba(148, 163, 184, 0.14)" },
    timeScale: { borderColor: "rgba(148, 163, 184, 0.14)", timeVisible: false },
  });
  chartState.chart = chart;
  const candles = chart.addCandlestickSeries({
    upColor: "#00D09C",
    downColor: "#FF4757",
    borderUpColor: "#00D09C",
    borderDownColor: "#FF4757",
    wickUpColor: "#00D09C",
    wickDownColor: "#FF4757",
  });
  const visible = sliceBars(chartState.bars, chartState.days).filter((row) => row.date && row.close != null);
  candles.setData(
    visible.map((row) => ({
      time: row.date,
      open: row.open ?? row.close,
      high: row.high ?? row.close,
      low: row.low ?? row.close,
      close: row.close,
    })),
  );
  const volSeries = chart.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "" });
  volSeries.priceScale().applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
  volSeries.setData(
    visible.map((row) => ({
      time: row.date,
      value: Number(row.volume || 0),
      color: Number(row.close) >= Number(row.open ?? row.close) ? "rgba(0, 208, 156, 0.28)" : "rgba(255, 71, 87, 0.28)",
    })),
  );
  if (visible.length >= 50) {
    const sma50 = chart.addLineSeries({ color: "#38BDF8", lineWidth: 2, title: "50-day" });
    sma50.setData(smaSeries(visible, 50));
  }
  if (visible.length >= 200) {
    const sma200 = chart.addLineSeries({ color: "#A78BFA", lineWidth: 2, title: "200-day" });
    sma200.setData(smaSeries(visible, 200));
  }
  const levels = chartState.levels || {};
  if (Number.isFinite(Number(levels.stop))) {
    candles.createPriceLine({ price: Number(levels.stop), color: "#FF4757", lineWidth: 1.5, lineStyle: 2, axisLabelVisible: true, title: "STOP" });
  }
  if (Number.isFinite(Number(levels.buyLow))) {
    candles.createPriceLine({ price: Number(levels.buyLow), color: "#00D09C", lineWidth: 1.5, lineStyle: 0, axisLabelVisible: true, title: "BUY" });
  }
  if (Number.isFinite(Number(levels.buyHigh))) {
    candles.createPriceLine({ price: Number(levels.buyHigh), color: "#00D09C", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "BUY HIGH" });
  }
  if (Number.isFinite(Number(levels.trim))) {
    candles.createPriceLine({ price: Number(levels.trim), color: "#FFB020", lineWidth: 1.5, lineStyle: 2, axisLabelVisible: true, title: "TRIM" });
  }
  chart.subscribeCrosshairMove((param) => {
    const bar = $ohlc();
    const point = param?.seriesData ? param.seriesData.get(candles) : null;
    if (!bar || !point) return;
    const t = param.time && typeof param.time === "object" ? `${param.time.year}-${String(param.time.month).padStart(2, "0")}-${String(param.time.day).padStart(2, "0")}` : param.time || "";
    bar.textContent = `${t}  O ${fmtNum(point.open)}  H ${fmtNum(point.high)}  L ${fmtNum(point.low)}  C ${fmtNum(point.close)}`;
  });
  chart.timeScale().fitContent();
  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(() => {
      if (host.clientWidth > 0) chart.applyOptions({ width: host.clientWidth });
    });
    ro.observe(host);
  }
}

function $ohlc() {
  return document.getElementById("tickerHubOhlc");
}

export function bindTickerHubChartControls(rootEl) {
  const root = rootEl || document;
  root.querySelectorAll("#tickerHubTfGroup .term-tf-btn").forEach((btn) => {
    if (btn.dataset.tfWired === "1") return;
    btn.dataset.tfWired = "1";
    btn.addEventListener("click", () => {
      root.querySelectorAll("#tickerHubTfGroup .term-tf-btn").forEach((node) => node.classList.remove("active"));
      btn.classList.add("active");
      setTickerHubChartDays(btn.getAttribute("data-days"));
      drawTickerHubChart({});
    });
  });
}

export function bindTickerHubPanels(rootEl) {
  const root = rootEl || document;
  const grid = root.querySelector(".ticker-hub-grid");
  const buttons = root.querySelectorAll("[data-hub-panel-btn]");
  if (!grid || !buttons.length) return;
  const apply = (panelId) => {
    grid.setAttribute("data-active-panel", panelId);
    buttons.forEach((btn) => {
      const on = btn.getAttribute("data-hub-panel") === panelId;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-selected", on ? "true" : "false");
    });
  };
  buttons.forEach((btn) => {
    if (btn.dataset.hubPanelWired === "1") return;
    btn.dataset.hubPanelWired = "1";
    btn.addEventListener("click", () => apply(btn.getAttribute("data-hub-panel")));
  });
  apply(grid.getAttribute("data-active-panel") || "insiders");
}

export function zoneBarHtml(row) {
  const stop = Number(row?.stop);
  const buyLow = Number(row?.buyLow);
  const buyHigh = Number(row?.buyHigh);
  const trim = Number(row?.trim);
  const last = Number(row?.last);
  if (![stop, buyLow, buyHigh, trim].some((value) => Number.isFinite(value))) {
    return `<div class="term-zone-bar ticker-hub-zone"><div class="zone-meta-row"><span class="term-pill">ZONE PENDING</span></div></div>`;
  }
  const lo = Math.min(...[stop, buyLow, last].filter(Number.isFinite)) * 0.94;
  const hi = Math.max(...[trim, buyHigh, last].filter(Number.isFinite)) * 1.05;
  const span = Math.max(0.01, hi - lo);
  const clamp = (value) => (Number.isFinite(value) ? Math.max(2, Math.min(98, ((value - lo) / span) * 100)) : null);
  const pct = (target) => (Number.isFinite(last) && Number.isFinite(target) && last ? (((target - last) / last) * 100).toFixed(1) + "%" : "—");
  return `<div class="term-zone-bar ticker-hub-zone">
    <div class="zone-track">
      ${clamp(buyLow) != null && clamp(buyHigh) != null ? `<div class="zone-buy-band" style="left:${clamp(buyLow)}%;width:${Math.max(4, clamp(buyHigh) - clamp(buyLow))}%"></div>` : ""}
      ${clamp(stop) != null ? `<div class="zone-mark stop" style="left:${clamp(stop)}%" title="Stop ${fmtUsd(stop)}"></div>` : ""}
      ${clamp(trim) != null ? `<div class="zone-mark trim" style="left:${clamp(trim)}%" title="Trim ${fmtUsd(trim)}"></div>` : ""}
      ${clamp(last) != null ? `<div class="zone-price-dot" style="left:${clamp(last)}%"></div>` : ""}
    </div>
    <div class="zone-meta-row">
      <span>S ${fmtUsd(stop)} (${pct(stop)})</span>
      <span>B ${fmtUsd(buyLow)}–${fmtUsd(buyHigh)}</span>
      <span>T ${fmtUsd(trim)} (${pct(trim)})</span>
    </div>
  </div>`;
}
