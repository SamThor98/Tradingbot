/* Intel live tape -- read-only Terminal Pro client. No order or execution calls. */
import {
  BENCH_SEED,
  fmtPct,
  fmtPrice,
  readCache as readHomeCache,
  renderSvgSparkline,
} from "/static/terminal/data.js";
import { SNAPSHOT } from "/static/terminal/snapshot.js";

import { mountHeader as mountKitHeader } from "/static/proto/terminal/kit.js";
mountKitHeader({ activePage: "intel", bindPalette: false });

const CACHE_PREFIX = "ol_intel_cache_v1:";
const TIMEOUT_MS = 12000;
const STREAMS = ["all", "filings", "insiders", "inst", "catalysts", "news"];
const STREAM_ALIASES = {
  all: "all",
  filings: "filings",
  insiders: "insiders",
  inst: "inst",
  catalysts: "catalysts",
  news: "news",
  "sec-filings": "filings",
  "form-4": "insiders",
  "13f": "inst",
};
const PAGES = [
  { href: "/", label: "Home", sub: "Ready Bench" },
  { href: "/ticker", label: "Ticker", sub: "Ticker hub" },
  { href: "/research", label: "Research", sub: "Research desk" },
  { href: "/ideas", label: "Ideas", sub: "Idea book" },
  { href: "/journal", label: "Journal", sub: "Trade journal" },
  { href: "/intel", label: "Intel", sub: "Tape" },
  { href: "/lab", label: "Lab", sub: "Backtest lab" },
  { href: "/system", label: "System", sub: "Diagnostics" },
  { href: "/classic", label: "Classic", sub: "Previous dashboard" },
];

const $ = (id) => (document.getElementById(id) || (id === "syncPill" ? document.getElementById("liveStatus") : null));
const REDUCED = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

const state = {
  stream: "all",
  benchOnly: false,
  highMat: false,
  query: "",
  live: true,
  selectedIdx: 0,
  expanded: false,
  drawerOpen: false,
  paletteOpen: false,
  paletteIdx: 0,
  iwm: SNAPSHOT?.iwm || null,
  bench: new Set(BENCH_SEED.map((r) => r.ticker)),
  filings: [],
  filingStatus: null,
  watchlist: null,
  clusters: [],
  catalysts: [],
  impacts: [],
  news: [],
  newsMeta: {},
  instByTicker: {},
  instPending: new Set(),
  tape: [],
  source: "seed",
  lastKpi: {},
};

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[c]));
}

function isBlank(v) {
  if (v == null) return true;
  const s = String(v).trim();
  if (!s) return true;
  const low = s.toLowerCase();
  return low === "-" || low === "--" || low === "unknown" || low === "missing" || low === "n/a" || low === "null" || low === "undefined" || low === "unmeasured";
}

function shown(v) {
  return isBlank(v) ? "" : String(v);
}

function stripNewsSource(headline, outlet) {
  let s = String(headline || "").trim();
  const src = String(outlet || "").trim();
  if (src) {
    const escaped = src.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    s = s.replace(new RegExp("\\s+[-–—|]\\s+" + escaped + "\\s*$", "i"), "");
  }
  return s.replace(/\s+[-–—]\s+(Reuters|AP|AFP|Bloomberg|CNBC|WSJ|NYT|BBC|CNN|Politico)\s*$/i, "").trim();
}

function shortHeadline(text, maxWords = 6) {
  let s = String(text || "").trim();
  if (!s) return "";
  s = s.split(";")[0].trim();
  const words = s.split(/\s+/).filter(Boolean);
  if (words.length > maxWords) s = words.slice(0, maxWords).join(" ");
  return s;
}

function detailChip(row) {
  const chip = shown(row.chip);
  if (!chip) return "";
  if (/[\d$%+]/.test(chip) || /^T\d/i.test(chip) || /^(material|transformative)$/i.test(chip)) return chip;
  const head = String(row.headlineFull || row.headline || "").toLowerCase();
  const c = chip.toLowerCase();
  if (head.includes(c) || c === String(row.badge || "").toLowerCase()) return "";
  if (row.stream === "news") return "";
  return chip;
}

function safeHttpUrl(value) {
  const raw = String(value || "").trim();
  if (!raw) return "";
  try {
    const parsed = new URL(raw, window.location.origin);
    if (parsed.protocol === "http:" || parsed.protocol === "https:") return parsed.href;
  } catch {
    return "";
  }
  return "";
}

function readCache(path) {
  try {
    const raw = window.localStorage?.getItem(CACHE_PREFIX + path);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && parsed.data !== undefined) return parsed;
    }
  } catch {
    /* ignore quota / parse */
  }
  return readHomeCache(path);
}

function writeCache(path, out) {
  try {
    window.localStorage?.setItem(
      CACHE_PREFIX + path,
      JSON.stringify({ ok: out.ok, status: out.status, data: out.data, saved_at: Date.now() }),
    );
  } catch {
    /* ignore quota */
  }
}

async function intelGet(path) {
  const cached = readCache(path);
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  try {
    const headers = { Accept: "application/json" };
    const savedKey = window.localStorage?.getItem("tradingbot.api_key") || window.localStorage?.getItem("tb_operator_key");
    if (savedKey) headers["X-API-Key"] = savedKey;
    const res = await fetch(path, { credentials: "same-origin", headers, signal: ctrl.signal });
    if (res.status === 401) {
      return cached?.data ? { ok: true, status: 401, data: cached.data, fromCache: true } : { ok: false, status: 401, data: null };
    }
    if (!res.ok) {
      return cached?.data ? { ok: true, status: res.status, data: cached.data, fromCache: true } : { ok: false, status: res.status, data: null };
    }
    const json = await res.json();
    const out = { ok: Boolean(json?.ok ?? true), status: res.status, data: json?.data ?? json };
    if (out.ok) writeCache(path, out);
    return out;
  } catch (err) {
    if (cached?.data) return { ok: true, status: 0, data: cached.data, fromCache: true, error: String(err?.name || err) };
    return { ok: false, status: 0, error: String(err?.name || err), data: null };
  } finally {
    clearTimeout(timer);
  }
}

function fmtUsd(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return "";
  const sign = n < 0 ? "-" : "";
  const abs = Math.abs(n);
  if (abs >= 1e9) return `${sign}$${(abs / 1e9).toFixed(2)}B`;
  if (abs >= 1e6) return `${sign}$${(abs / 1e6).toFixed(2)}M`;
  if (abs >= 1e3) return `${sign}$${(abs / 1e3).toFixed(1)}K`;
  return `${sign}$${abs.toFixed(0)}`;
}

function fmtShares(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return "";
  const sign = n > 0 ? "+" : "";
  if (Math.abs(n) >= 1e6) return `${sign}${(n / 1e6).toFixed(2)}M sh`;
  if (Math.abs(n) >= 1e3) return `${sign}${(n / 1e3).toFixed(1)}K sh`;
  return `${sign}${n.toFixed(0)} sh`;
}

function displayTime(value) {
 if (isBlank(value)) return "";
 const raw = String(value);
 if (raw.length <= 10) return raw;
 if (!/(Z|[+-]\d{2}:?\d{2})$/i.test(raw)) return raw.replace("T", " ").slice(0, 16);
 const d = new Date(raw);
 if (!Number.isFinite(d.getTime())) return "";
 return new Intl.DateTimeFormat("en-US", {
   timeZone: "America/Chicago", month: "short", day: "numeric",
   hour: "numeric", minute: "2-digit"
 }).format(d) + " CT";
}

function ageLabel(iso) {
  if (!iso) return "";
  const t = Date.parse(iso.length <= 10 ? `${iso}T00:00:00` : iso);
  if (!Number.isFinite(t)) return String(iso).slice(0, 16);
  const delta = Date.now() - t;
  const abs = Math.abs(delta);
  const mins = Math.round(abs / 60000);
  if (mins < 60) return delta >= 0 ? `${mins}m` : `in ${mins}m`;
  const hrs = Math.round(mins / 60);
  if (hrs < 48) return delta >= 0 ? `${hrs}h` : `in ${hrs}h`;
  const days = Math.round(hrs / 24);
  return delta >= 0 ? `${days}d` : `in ${days}d`;
}

const TYPE_LABELS = {
  buyback: "Buyback",
  guidance_up: "Guidance up",
  guidance_down: "Guidance down",
  guidance_withdrawn: "Guidance withdrawn",
  demand_slowdown: "Demand slowdown",
  demand_recovery: "Demand recovery",
  margin_pressure: "Margin pressure",
  margin_recovery: "Margin recovery",
  liquidity_strengthened: "Liquidity up",
  liquidity_weakened: "Liquidity down",
  debt_increase: "Debt up",
  debt_repaid: "Debt repaid",
  dilution_or_offering: "Offering",
  going_concern: "Going concern",
  restatement_or_controls: "Restatement",
  legal_or_regulatory: "Legal",
  customer_concentration: "Customer concentration",
  impairment_or_restructuring: "Restructuring",
  merger_or_termination: "Merger",
  management_change: "Management change",
  accounting_change: "Accounting change",
  risk_factor_added: "Risk added",
  risk_factor_removed: "Risk removed",
  insider_buy: "Insider buy",
  material_agreement: "Material agreement",
  earnings_release: "Earnings",
  earnings: "Earnings",
  pdufa: "PDUFA",
  phase3: "Phase 3",
  investor_day: "Investor day",
  price_target: "Price target",
  thesis_hold: "Thesis",
  transformative: "Transformative",
  material: "Material",
  cluster: "Cluster",
  new: "New",
  add: "Add",
  trim: "Trim",
  exit: "Exit",
  buy: "Buy",
  sell: "Sell",
  up: "Up",
  down: "Down",
  neutral: "Neutral",
  filings: "Filing",
  insiders: "Insider",
  inst: "13F",
  catalysts: "Catalyst",
  news: "News",
};

function humanizeType(value) {
  const raw = String(value || "").trim();
  if (!raw) return "";
  const key = raw.toLowerCase().replace(/\s+/g, "_");
  if (["unknown", "missing", "other", "unclassified", "n/a", "none", "null"].includes(key)) return "";
  if (TYPE_LABELS[key]) return TYPE_LABELS[key];
  if (raw.includes("_") || /^[A-Z0-9]+(?:_[A-Z0-9]+)+$/.test(raw) || raw === raw.toUpperCase() && raw.length > 3 && !/^\d/.test(raw) && !["PDUFA", "NYSE", "SEC"].includes(raw)) {
    return raw.replace(/[_-]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  }
  return raw;
}

function formBadge(event) {
  const src = String(event?.source || event?.form || event?.form_type || "").toLowerCase();
  if (src.includes("form4") || src === "4") return "Form 4";
  if (src.includes("10-k") || src === "10k") return "10-K";
  if (src.includes("10-q") || src === "10q") return "10-Q";
  if (src.includes("8") || src === "8k") return "8-K";
  if (src.includes("shelf")) return "Shelf";
  if (src.includes("diff")) return "Diff";
  const label = humanizeType(event?.source || "SEC");
  return label || "SEC";
}

function filingUrl(event) {
  const direct = safeHttpUrl(event?.url || event?.filing_url || event?.source_url);
  if (direct) return direct;
  const cik = String(event?.cik || "").replace(/^0+/, "");
  const acc = String(event?.accession || "").trim();
  if (!cik || !acc) return "";
  return `https://www.sec.gov/Archives/edgar/data/${encodeURIComponent(cik)}/${encodeURIComponent(acc.replace(/-/g, ""))}/${encodeURIComponent(acc)}-index.html`;
}

function dirClass(direction) {
  const d = String(direction || "").toLowerCase();
  if (["up", "buy", "positive", "add", "new", "in"].includes(d)) return "dir-up";
  if (["down", "sell", "negative", "trim", "exit", "out"].includes(d)) return "dir-down";
  return "dir-flat";
}

function dirGlyph(direction) {
  const cls = dirClass(direction);
  if (cls === "dir-up") return "+";
  if (cls === "dir-down") return "-";
  return "o";
}

function isHighMat(item) {
  if (item.stream === "filings") return Number(item.severity) >= 4 || [1, 2].includes(Number(item.tier));
  if (item.stream === "insiders") return Number(item.raw?.insider_count) >= 2 || Number(item.raw?.value_usd) >= 100000;
  if (item.stream === "inst") return Math.abs(Number(item.raw?.shares_change || item.raw?.shares || 0)) > 0;
  if (item.stream === "catalysts") {
    const band = String(item.materiality || "").toLowerCase();
    return ["transformative", "material"].includes(band) || Number(item.tier) === 1;
  }
  if (item.stream === "news") return (item.raw?.subjects || []).length > 0;
  return false;
}

function impactFor(event) {
  const ticker = String(event.ticker || "").toUpperCase();
  const date = String(event.event_date || "");
  const title = String(event.title || "");
  return state.impacts.find((row) =>
    String(row.ticker || "").toUpperCase() === ticker
    && (!date || String(row.event_date || "") === date)
    && (!title || String(row.title || "") === title),
  ) || state.impacts.find((row) => String(row.ticker || "").toUpperCase() === ticker && String(row.event_date || "") === date);
}

function instTapeRows() {
  const rows = [];
  for (const [ticker, payload] of Object.entries(state.instByTicker)) {
    if (!payload || payload.status === "no_data_yet") continue;
    const changes = payload.changes || {};
    const period = payload.period || "";
    const push = (kind, holder, direction) => {
      rows.push({
        id: `inst:${ticker}:${kind}:${holder.manager || ""}:${period}`,
        stream: "inst",
        ts: holder.filing_date || payload.accepted_at || period,
        ticker,
        badge: "13F",
        headline: `${humanizeType(kind) || kind} ${holder.manager || "Holder"}`,
        chip: holder.shares_change != null ? fmtShares(holder.shares_change) : fmtUsd(holder.value_usd) || fmtShares(holder.shares),
        direction,
        severity: 3,
        tier: null,
        materiality: humanizeType(kind) || kind,
        url: "",
        raw: { ...holder, period, prior_period: payload.prior_period, kind, symbol: ticker },
      });
    };
    for (const h of changes.new_holders || []) push("NEW", h, "new");
    for (const h of changes.increased || []) push("ADD", h, "add");
    for (const h of changes.decreased || []) push("TRIM", h, "trim");
    for (const h of changes.exited_holders || []) push("EXIT", h, "exit");
  }
  return rows;
}

function buildTape() {
  const rows = [];
  for (const ev of state.filings) {
    const ticker = String(ev.ticker || "").toUpperCase();
    rows.push({
      id: `fil:${ev.event_key || ev.id || ticker + ev.event_date + ev.summary}`,
      stream: "filings",
      ts: ev.event_date || ev.created_at,
      ticker,
      badge: formBadge(ev),
      headline: shortHeadline(ev.summary || humanizeType(ev.change_type) || "Filing"),
      headlineFull: ev.summary || humanizeType(ev.change_type) || "Filing",
      chip: ev.amount_usd != null ? fmtUsd(ev.amount_usd) : (humanizeType(ev.catalyst_tier_label) || (ev.catalyst_tier != null ? "T" + ev.catalyst_tier : "")),
      direction: ev.direction,
      severity: ev.severity,
      tier: ev.catalyst_tier,
      materiality: ev.catalyst_tier_label,
      url: filingUrl(ev),
      raw: ev,
    });
  }
  for (const row of state.clusters) {
    const ticker = String(row.symbol || row.ticker || "").toUpperCase();
    const count = row.insider_count;
    rows.push({
      id: `ins:${ticker}:${row.window_start || ""}:${row.accepted_at || ""}`,
      stream: "insiders",
      ts: row.accepted_at || row.as_of || row.window_end,
      ticker,
      badge: "Form 4",
      headline: `Cluster buy${count ? ` · ${count}` : ""}`,
      chip: fmtUsd(row.value_usd) || (count ? `${count} buyers` : ""),
      direction: "buy",
      severity: 4,
      tier: null,
      materiality: "cluster",
      url: "",
      raw: row,
    });
  }
  rows.push(...instTapeRows());
  for (const ev of state.catalysts) {
    const days = Number(ev.days_until);
    if (Number.isFinite(days) && days > 30) continue;
    const impact = impactFor(ev);
    const ticker = String(ev.ticker || "").toUpperCase();
    rows.push({
      id: `cat:${ticker}:${ev.event_date || ""}:${ev.title || ""}`,
      stream: "catalysts",
      ts: ev.event_date,
      ticker,
      badge: "Catalyst",
      headline: shortHeadline(ev.title || ev.short_label || "Catalyst"),
      headlineFull: ev.title || ev.short_label || "Catalyst",
      chip: humanizeType(impact?.materiality_band) || (ev.tier != null ? `T${ev.tier}` : "") || humanizeType(ev.tier_label) || "",
      direction: Number(ev.tier) === 1 ? "up" : "neutral",
      severity: Number(ev.tier) === 1 ? 5 : 3,
      tier: ev.tier,
      materiality: humanizeType(impact?.materiality_band) || "",
      url: safeHttpUrl(ev.source_url),
      raw: { ...ev, impact },
    });
  }
  for (const item of state.news) {
    rows.push({
      id: `news:${item.id || item.headline}`,
      stream: "news",
      ts: item.published_at,
      ticker: (item.sectors && item.sectors[0]?.etf) || "",
      badge: "News",
      headline: shortHeadline(stripNewsSource(item.headline || "Headline", item.outlet), 6),
      headlineFull: item.headline || "Headline",
      chip: (item.subjects && item.subjects[0]?.label) || "",
      direction: "neutral",
      severity: 2,
      tier: null,
      materiality: "",
      url: safeHttpUrl(item.url),
      raw: item,
    });
  }
  rows.sort((a, b) => String(b.ts || "").localeCompare(String(a.ts || "")));
  state.tape = rows;
}

function filteredTape() {
  const q = state.query.trim().toUpperCase();
  return state.tape.filter((row) => {
    if (state.stream !== "all" && row.stream !== state.stream) return false;
    if (state.benchOnly && row.ticker && !state.bench.has(row.ticker)) return false;
    if (state.benchOnly && !row.ticker) return false;
    if (state.highMat && !isHighMat(row)) return false;
    if (q) {
      const blob = `${row.ticker} ${row.headline} ${row.headlineFull || ""} ${row.badge}`.toUpperCase();
      if (!blob.includes(q)) return false;
    }
    return true;
  });
}

function flashKpi(id, value) {
  const el = $(id);
  if (!el) return;
  const next = String(value);
  const prev = state.lastKpi[id];
  el.textContent = next;
  if (prev !== undefined && prev !== next && !REDUCED) {
    el.classList.remove("flash");
    void el.offsetWidth;
    el.classList.add("flash");
  }
  state.lastKpi[id] = next;
}

function renderRegime() {
  const g = state.iwm;
  const pill = $("regimePill");
  if (!g || g.close == null) {
    if ($("regimeState")) $("regimeState").textContent = "IWM";
    if ($("regimeMeta")) $("regimeMeta").textContent = "";
    if ($("regimeSpark")) $("regimeSpark").innerHTML = renderSvgSparkline([], { width: 64, height: 20, fill: false });
    return;
  }
  const isOpen = Boolean(g.gate_open);
  if (pill) pill.classList.toggle("open", isOpen);
  $("regimeState").textContent = `IWM ${humanizeType(g.state) || (isOpen ? "Open" : "Cash")}`;
  $("regimeMeta").textContent = `${fmtPrice(g.close)} vs ${fmtPrice(g.sma200)} (${fmtPct(g.gap_pct)})`;
  const closes = (g.history || []).map((h) => Number(h.close)).filter(Number.isFinite);
  $("regimeSpark").innerHTML = renderSvgSparkline(closes, {
    width: 64,
    height: 20,
    color: isOpen ? "#00D09C" : "#FFB020",
    fill: false,
  });
}

function renderKpis() {
  const latestForm = state.filings[0] ? formBadge(state.filings[0]) : "";
  flashKpi("kpiFilings", state.filings.length);
  $("kpiFilingsSub").textContent = latestForm ? `Latest ${latestForm}` : "";

  flashKpi("kpiInsiders", state.clusters.length);
  const topCluster = state.clusters[0];
  $("kpiInsidersSub").textContent = topCluster
    ? `${topCluster.symbol}${topCluster.insider_count ? " " + topCluster.insider_count : ""}`
    : "";

  const instCount = Object.values(state.instByTicker).filter((p) => p && p.status === "ok").length;
  const shiftCount = instTapeRows().length;
  flashKpi("kpiInst", instCount ? shiftCount : "");
  $("kpiInstSub").textContent = instCount ? `${instCount} names` : "";

  const soon = state.catalysts.filter((e) => {
    const d = Number(e.days_until);
    return !Number.isFinite(d) || (d >= 0 && d <= 30);
  });
  flashKpi("kpiCat", soon.length);
  $("kpiCatSub").textContent = soon[0] ? `${soon[0].ticker} ${soon[0].event_date || ""}`.trim() : "";

  flashKpi("kpiNews", state.news.length);
  $("kpiNewsSub").textContent = state.news[0]?.outlet || "";
  if ($("kpiNewsSub")) $("kpiNewsSub").title = state.news[0]?.headline || "";
}

function hideSyncChrome() {
  const pill = document.getElementById("liveStatus") || document.getElementById("syncPill");
  if (pill) {
    pill.hidden = true;
    pill.setAttribute("aria-hidden", "true");
    pill.textContent = "";
  }
}

function setSync(_label) {
  hideSyncChrome();
}

function setBadge(kind, copy) {
  const badge = $("streamBadge");
  if (badge) {
    badge.className = `status-badge ${kind}`;
    badge.textContent = "";
  }
  const status = $("streamStatus");
  if (status) status.textContent = "";
}

function tickerHtml(ticker) {
  if (!ticker) return "";
  const bench = state.bench.has(ticker);
  return `<span class="ticker-badge${bench ? " bench" : ""}">${escapeHtml(ticker)}${bench ? `<span class="bench-ring">Bench</span>` : ""}</span>`;
}

const INTEL_PAGE_SIZE = 20;
function renderTape() {
  const rows = filteredTape();
  if (state.selectedIdx >= rows.length) state.selectedIdx = Math.max(0, rows.length - 1);
  const tbody = $("tapeTbody");
  const cards = $("tapeCards");
  if (!rows.length) {
    tbody.innerHTML = "";
    cards.innerHTML = "";
    renderPreview(null);
    return;
  }
  const pageRows = rows.slice(0, INTEL_PAGE_SIZE);
  tbody.innerHTML = pageRows.map((row, i) => `
    <tr class="${i === state.selectedIdx ? "selected" : ""}" data-idx="${i}">
      <td class="tape-time mono">${escapeHtml(ageLabel(row.ts))}${row.ts ? `<span class="sector-sub">${escapeHtml(displayTime(row.ts))}</span>` : ""}</td>
      <td><span class="stream-badge ${escapeHtml(row.stream)}">${escapeHtml(row.badge)}</span></td>
      <td>${tickerHtml(row.ticker)}</td>
      <td class="tape-head" title="${escapeHtml(row.headlineFull || row.headline)}">${escapeHtml(row.headline)}</td>
      <td>${detailChip(row) ? `<span class="tape-chip">${escapeHtml(detailChip(row))}</span>` : ""}</td>
      <td class="${dirClass(row.direction)}">${dirGlyph(row.direction)}</td>
    </tr>`).join("");
  cards.innerHTML = rows.slice(0, INTEL_PAGE_SIZE).map((row, i) => `
    <article class="intel-card${i === state.selectedIdx ? " selected" : ""}" data-idx="${i}">
      <div class="ic-top">
        <span class="stream-badge ${escapeHtml(row.stream)}">${escapeHtml(row.badge)}</span>
        ${tickerHtml(row.ticker)}
        <span class="tape-time mono">${escapeHtml(ageLabel(row.ts))}</span>
      </div>
      <div class="ic-head" title="${escapeHtml(row.headlineFull || row.headline)}">${escapeHtml(row.headline)}</div>
      <div class="ic-bot">
        ${detailChip(row) ? `<span class="tape-chip">${escapeHtml(detailChip(row))}</span>` : ""}
        <span class="${dirClass(row.direction)}">${dirGlyph(row.direction)}</span>
      </div>
    </article>`).join("");
  tbody.querySelectorAll("tr[data-idx]").forEach((tr) => {
    tr.addEventListener("click", () => selectIdx(Number(tr.dataset.idx), false));
    tr.addEventListener("dblclick", () => selectIdx(Number(tr.dataset.idx), true));
  });
  cards.querySelectorAll(".intel-card").forEach((card) => {
    card.addEventListener("click", () => selectIdx(Number(card.dataset.idx), true));
  });
  renderPreview(rows[state.selectedIdx] || null);
}

function instBlock(ticker) {
  if (!ticker) return "";
  const payload = state.instByTicker[ticker];
  if (!payload || payload.status === "no_data_yet") return "";
  const ch = payload.changes || {};
  const line = (label, list, key) => {
    const rows = (list || []).slice(0, 5).map((h) => {
      const val = h[key] != null ? fmtShares(h[key]) : fmtUsd(h.value_usd) || fmtShares(h.shares);
      return `<div class="inst-row"><span>${escapeHtml(h.manager || "Holder")}</span>${val ? `<span class="mono">${escapeHtml(val)}</span>` : ""}</div>`;
    }).join("");
    return rows ? `<div class="prev-block"><h4>${escapeHtml(label)}</h4><div class="inst-list">${rows}</div></div>` : "";
  };
  const meta = [];
  if (payload.period) meta.push(payload.period);
  if (payload.prior_period) meta.push("vs " + payload.prior_period);
  if (payload.holder_count != null) meta.push(payload.holder_count + " holders");
  return `
    <div class="prev-block">
      <h4>13F</h4>
      ${meta.length ? `<p class="stream-txt">${escapeHtml(meta.join(" "))}</p>` : ""}
    </div>
    ${line("New", ch.new_holders, "shares")}
    ${line("Adds", ch.increased, "shares_change")}
    ${line("Trims", ch.decreased, "shares_change")}
    ${line("Exits", ch.exited_holders, "shares")}`;
}

function previewHtml(row) {
  if (!row) return "";
  const href = safeHttpUrl(row.url);
  const hub = row.ticker
    ? `/ticker/${encodeURIComponent(row.ticker)}`
    : "/ticker";
  const raw = row.raw || {};
  const impact = raw.impact || {};
  const when = displayTime(row.ts);
  const mat = humanizeType(row.materiality);
  const chip = detailChip(row);
  const headLow = String(row.headline || "").toLowerCase();
  const metaBits = [
    when,
    mat && !headLow.includes(mat.toLowerCase()) ? mat : "",
    chip && chip !== mat ? chip : "",
  ].filter((x) => !isBlank(x));
  let extra = "";
  if (row.stream === "filings") {
    const full = raw.summary || row.headlineFull || "";
    const bits = [humanizeType(raw.change_type), humanizeType(raw.catalyst_tier_label)].filter((x) => !isBlank(x) && !String(full).toLowerCase().includes(String(x).toLowerCase()));
    extra = `<div class="prev-block">${full && full !== row.headline ? `<p class="stream-txt">${escapeHtml(full)}</p>` : ""}${bits.length ? `<p class="stream-txt">${escapeHtml(bits.join(" · "))}</p>` : ""}${raw.amount_usd != null ? `<p class="stream-txt">${escapeHtml(fmtUsd(raw.amount_usd))}</p>` : ""}</div>`;
  } else if (row.stream === "insiders") {
    const owners = (raw.owners || []).join(", ");
    const win = [raw.window_start, raw.window_end].filter(Boolean).join(" to ");
    extra = `<div class="prev-block">${owners ? `<p class="stream-txt">${escapeHtml(owners)}</p>` : ""}${win || raw.value_usd != null ? `<p class="stream-txt">${escapeHtml([win, fmtUsd(raw.value_usd)].filter(Boolean).join(" "))}</p>` : ""}</div>`;
  } else if (row.stream === "inst") {
    extra = `<div class="prev-block"><p class="stream-txt">${escapeHtml([humanizeType(raw.kind) || raw.kind, raw.manager].filter(Boolean).join(" "))}</p><p class="stream-txt">${escapeHtml([fmtShares(raw.shares), raw.shares_change != null ? fmtShares(raw.shares_change) : "", fmtUsd(raw.value_usd)].filter(Boolean).join(" "))}</p>${raw.period ? `<p class="stream-txt">${escapeHtml(raw.period)}${raw.prior_period ? " vs " + raw.prior_period : ""}</p>` : ""}</div>`;
  } else if (row.stream === "catalysts") {
    const full = raw.title || row.headlineFull || row.headline;
    const bits = [humanizeType(raw.tier_label || raw.short_label), humanizeType(impact.materiality_band)].filter((x) => !isBlank(x));
    extra = `<div class="prev-block">${full && full !== row.headline ? `<p class="stream-txt">${escapeHtml(full)}</p>` : ""}${bits.length ? `<p class="stream-txt">${escapeHtml(bits.join(" · "))}</p>` : ""}${impact.notes || raw.event_type ? `<p class="stream-txt">${escapeHtml(impact.notes || humanizeType(raw.event_type))}</p>` : ""}</div>`;
  } else if (row.stream === "news") {
    const full = stripNewsSource(raw.headline || row.headlineFull || "", raw.outlet);
    const summaryKey = (s) => stripNewsSource(String(s || "").replace(/\s+(Reuters|AP|AFP|Bloomberg|CNBC|WSJ|NYT|BBC|CNN|Politico)\s*$/i, ""), raw.outlet).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
    const summary = raw.summary && summaryKey(raw.summary) !== summaryKey(full) && summaryKey(raw.summary) !== summaryKey(row.headline) ? raw.summary : "";
    extra = `<div class="prev-block">${full && full !== row.headline ? `<p class="stream-txt">${escapeHtml(full)}</p>` : ""}${summary ? `<p class="stream-txt">${escapeHtml(summary)}</p>` : ""}<p class="stream-txt">${escapeHtml([raw.outlet, ...(raw.subjects || []).map((s) => s.label)].filter(Boolean).join(", "))}</p></div>`;
  }
  return `
    ${metaBits.length ? `<p class="stream-txt preview-meta-line">${escapeHtml(metaBits.join(" · "))}</p>` : ""}
    ${extra}
    ${row.ticker ? instBlock(row.ticker) : ""}
    <div class="prev-block">
      ${href ? `<a class="preview-link" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">Open</a> ` : ""}
      <a class="preview-link" href="${escapeHtml(hub)}">${escapeHtml(row.ticker || "Ticker")}</a>
    </div>`;
}

function renderPreview(row) {
  const rail = $("previewRail");
  rail.classList.add("updating");
  $("prevTicker").textContent = row?.ticker || row?.badge || "TAPE";
  const hub = $("prevHubBtn");
  hub.href = row?.ticker ? `/ticker/${encodeURIComponent(row.ticker)}` : "/ticker";
  const html = previewHtml(row);
  $("previewBody").innerHTML = html;
  if (state.drawerOpen) {
    $("drawerTitle").textContent = row?.ticker || row?.badge || "Preview";
    $("drawerBody").innerHTML = html;
  }
  requestAnimationFrame(() => rail.classList.remove("updating"));
  if (row?.ticker) void loadInstitutions(row.ticker);
}

function selectIdx(idx, open) {
  const rows = filteredTape();
  if (!rows.length) return;
  state.selectedIdx = Math.max(0, Math.min(rows.length - 1, idx));
  if (open) {
    state.expanded = true;
    if (window.matchMedia("(max-width: 768px)").matches) openDrawer();
  }
  renderTape();
  const selected = document.querySelector(".intel-tape tbody tr.selected, .intel-card.selected");
  selected?.scrollIntoView({ block: "nearest" });
}

function openDrawer() {
  state.drawerOpen = true;
  $("detailDrawer").classList.add("open");
  $("detailDrawer").setAttribute("aria-hidden", "false");
  const rows = filteredTape();
  renderPreview(rows[state.selectedIdx] || null);
}

function closeDrawer() {
  state.drawerOpen = false;
  $("detailDrawer").classList.remove("open");
  $("detailDrawer").setAttribute("aria-hidden", "true");
}

function applyCached() {
  const filings = readCache("/api/filing-intel/events?min_severity=1&limit=120");
  if (filings?.data?.events) state.filings = filings.data.events;
  const status = readCache("/api/filing-intel/status");
  if (status?.data) state.filingStatus = status.data;
  const watch = readCache("/api/filing-intel/watchlist");
  if (watch?.data) applyWatchlist(watch.data);
  const clusters = readCache("/api/data/insiders/cluster-buys");
  if (clusters?.data?.items) state.clusters = clusters.data.items;
  const cal = readCache("/api/catalyst-calendar?days_ahead=30");
  if (cal?.data?.events) state.catalysts = cal.data.events;
  const impact = readCache("/api/catalyst-impact");
  if (impact?.data?.items) state.impacts = impact.data.items;
  const news = readCache("/api/government-news");
  if (news?.data) {
    state.news = news.data.items || [];
    state.newsMeta = news.data;
  }
  const bench = readCache("/api/ready-bench");
  if (bench?.data) applyBench(bench.data);
  const iwm = readCache("/api/iwm-gate");
  if (iwm?.data?.close != null) state.iwm = iwm.data;
  for (const ticker of state.bench) {
    const inst = readCache(`/api/data/institutions/${ticker}`);
    if (inst?.data) state.instByTicker[ticker] = inst.data;
  }
  const hadCache = Boolean(filings || clusters || cal || news || bench);
  state.source = hadCache ? "cached" : "seed";
  buildTape();
  renderAll();
  setBadge(hadCache ? "cached" : "seed", "");
  setSync(hadCache ? "CACHED" : "SEED");
}

function applyWatchlist(data) {
  state.watchlist = data;
  for (const row of [...(data.bench || []), ...(data.watch || [])]) {
    if (row?.ticker) state.bench.add(String(row.ticker).toUpperCase());
  }
}

function applyBench(data) {
  const rows = data.rows || data.bench || [];
  for (const row of rows) {
    const t = String(row.ticker || "").toUpperCase();
    if (t) state.bench.add(t);
  }
  if (data.iwm_gate?.close != null && !state.iwm?.close) {
    state.iwm = { ...data.iwm_gate, close: data.iwm_gate.close ?? data.iwm_gate.last_close, gap_pct: data.iwm_gate.gap_pct ?? data.iwm_gate.pct_gap };
  }
}

function renderAll() {
  renderRegime();
  renderKpis();
  renderTape();
}

async function loadInstitutions(ticker) {
  const symbol = String(ticker || "").toUpperCase();
  if (!symbol || state.instByTicker[symbol] || state.instPending.has(symbol)) return;
  state.instPending.add(symbol);
  const cached = readCache(`/api/data/institutions/${symbol}`);
  if (cached?.data) {
    state.instByTicker[symbol] = cached.data;
    buildTape();
    renderKpis();
    const rows = filteredTape();
    if (rows[state.selectedIdx]?.ticker === symbol) renderPreview(rows[state.selectedIdx]);
  }
  const res = await intelGet(`/api/data/institutions/${encodeURIComponent(symbol)}`);
  state.instPending.delete(symbol);
  if (res.ok && res.data) {
    state.instByTicker[symbol] = res.data;
    buildTape();
    renderKpis();
    renderTape();
  }
}

async function loadBenchInstitutions() {
  const names = [...state.bench].slice(0, 10);
  for (const ticker of names) {
    await loadInstitutions(ticker);
  }
}

async function refreshLive({ force = false } = {}) {
  if (!state.live && !force) return;
  const paths = {
    filings: "/api/filing-intel/events?min_severity=1&limit=120",
    status: "/api/filing-intel/status",
    watch: "/api/filing-intel/watchlist",
    clusters: "/api/data/insiders/cluster-buys",
    cal: "/api/catalyst-calendar?days_ahead=30",
    impact: "/api/catalyst-impact",
    news: "/api/government-news",
    bench: "/api/ready-bench",
    iwm: "/api/iwm-gate",
  };
  const results = await Promise.allSettled(Object.values(paths).map((p) => intelGet(p)));
  const got = {};
  Object.keys(paths).forEach((k, i) => {
    got[k] = results[i].status === "fulfilled" ? results[i].value : { ok: false, status: 0 };
  });

  let liveHits = 0;
  let authFail = false;
  let timeout = false;
  for (const res of Object.values(got)) {
    if (res.ok) liveHits += 1;
    if (res.status === 401) authFail = true;
    if (res.status === 0) timeout = true;
  }

  if (got.filings.ok) state.filings = got.filings.data?.events || [];
  if (got.status.ok) state.filingStatus = got.status.data;
  if (got.watch.ok) applyWatchlist(got.watch.data || {});
  if (got.clusters.ok) state.clusters = got.clusters.data?.items || [];
  if (got.cal.ok) state.catalysts = got.cal.data?.events || [];
  if (got.impact.ok) state.impacts = got.impact.data?.items || [];
  if (got.news.ok) {
    state.news = got.news.data?.items || [];
    state.newsMeta = got.news.data || {};
  }
  if (got.bench.ok) applyBench(got.bench.data || {});
  if (got.iwm.ok && got.iwm.data) state.iwm = got.iwm.data;

  buildTape();
  renderAll();

  if (liveHits) {
    state.source = "live";
    setSync(state.live ? "LIVE" : "PAUSED");
    setBadge("live", "");
  } else if (state.source === "cached" || state.tape.length) {
    setSync(authFail || timeout ? "OFFLINE" : "CACHED");
    setBadge(authFail || timeout ? "offline" : "cached", "");
  } else {
    setSync("OFFLINE");
    setBadge("offline", "");
  }
  void loadBenchInstitutions();
}

function resolveStream(raw) {
  const key = String(raw || "").replace(/^#/, "").toLowerCase();
  return STREAM_ALIASES[key] || "";
}

function setStream(stream) {
  state.stream = STREAMS.includes(stream) ? stream : (resolveStream(stream) || "all");
  $("streamTabs").querySelectorAll(".chip").forEach((c) => c.classList.toggle("active", c.dataset.stream === state.stream));
  state.selectedIdx = 0;
  if (state.stream === "inst") void loadBenchInstitutions();
  renderTape();
}

function paletteItems(q) {
  const s = q.trim().toLowerCase();
  const items = [
    ...[...state.bench].map((t) => ({
      label: t,
      sub: "Bench",
      run: () => { state.query = t; $("tickerSearch").value = t; renderTape(); },
    })),
    ...PAGES.map((p) => ({ label: p.label, sub: p.sub, run: () => { window.location.href = p.href; } })),
    { label: "All tape", sub: "Every stream", run: () => setStream("all") },
    { label: "Filings", sub: "SEC", run: () => setStream("filings") },
    { label: "Insiders", sub: "Form 4", run: () => setStream("insiders") },
    { label: "13F", sub: "Holders", run: () => setStream("inst") },
    { label: "Catalysts", sub: "Upcoming", run: () => setStream("catalysts") },
    { label: "News", sub: "Macro", run: () => setStream("news") },
    { label: "Bench only", sub: "Filter", run: () => { state.benchOnly = !state.benchOnly; $("benchOnlyBtn").classList.toggle("active", state.benchOnly); renderTape(); } },
    { label: "High materiality", sub: "Filter", run: () => { state.highMat = !state.highMat; $("highMatBtn").classList.toggle("active", state.highMat); renderTape(); } },
    { label: "Refresh", sub: "Tape", run: () => { void refreshLive({ force: true }); } },
  ];
  return s ? items.filter((x) => `${x.label} ${x.sub}`.toLowerCase().includes(s)) : items;
}

function openPalette() {
  state.paletteOpen = true;
  state.paletteIdx = 0;
  $("paletteModal").classList.add("open");
  $("paletteModal").setAttribute("aria-hidden", "false");
  $("paletteInput").value = "";
  renderPalette("");
  setTimeout(() => $("paletteInput").focus(), 20);
}

function closePalette() {
  state.paletteOpen = false;
  $("paletteModal").classList.remove("open");
  $("paletteModal").setAttribute("aria-hidden", "true");
}

function renderPalette(q) {
  const items = paletteItems(q);
  if (state.paletteIdx >= items.length) state.paletteIdx = 0;
  $("paletteList").innerHTML = items.map((it, i) =>
    `<div class="pal-item ${i === state.paletteIdx ? "active" : ""}" data-i="${i}"><strong>${escapeHtml(it.label)}</strong><span class="pal-sub">${escapeHtml(it.sub)}</span></div>`,
  ).join("") || `<div class="pal-item"><strong>No matches</strong></div>`;
  $("paletteList").querySelectorAll(".pal-item[data-i]").forEach((el) => {
    el.addEventListener("click", () => { items[Number(el.dataset.i)].run(); closePalette(); });
  });
}

function typingTarget(el) {
  const tag = String(el?.tagName || "").toLowerCase();
  return tag === "input" || tag === "textarea" || el?.isContentEditable;
}

function bind() {
  $("brandHome").addEventListener("click", () => { window.location.href = "/"; });
  $("paletteTrigger").addEventListener("click", openPalette);
  $("paletteModal").addEventListener("click", (e) => { if (e.target === $("paletteModal")) closePalette(); });
  $("paletteInput").addEventListener("input", (e) => { state.paletteIdx = 0; renderPalette(e.target.value); });
  $("streamTabs").querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => setStream(c.dataset.stream)));
  $("benchOnlyBtn").addEventListener("click", () => {
    state.benchOnly = !state.benchOnly;
    $("benchOnlyBtn").classList.toggle("active", state.benchOnly);
    renderTape();
  });
  $("highMatBtn").addEventListener("click", () => {
    state.highMat = !state.highMat;
    $("highMatBtn").classList.toggle("active", state.highMat);
    renderTape();
  });
  $("tickerSearch").addEventListener("input", (e) => { state.query = e.target.value; state.selectedIdx = 0; renderTape(); });
  $("tapeLiveBtn").addEventListener("click", () => {
    state.live = !state.live;
    $("tapeLiveBtn").setAttribute("aria-pressed", state.live ? "true" : "false");
    $("tapeLiveBtn").textContent = state.live ? "Live" : "Paused";
    setSync(state.live ? (state.source === "live" ? "LIVE" : state.source.toUpperCase()) : "PAUSED");
    if (state.live) void refreshLive({ force: true });
  });
  $("drawerClose").addEventListener("click", closeDrawer);
  $("detailDrawer").addEventListener("click", (e) => { if (e.target === $("detailDrawer")) closeDrawer(); });

  window.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      state.paletteOpen ? closePalette() : openPalette();
      return;
    }
    if (state.paletteOpen) {
      const items = paletteItems($("paletteInput").value);
      if (e.key === "Escape") closePalette();
      else if (e.key === "ArrowDown") { e.preventDefault(); state.paletteIdx = (state.paletteIdx + 1) % Math.max(1, items.length); renderPalette($("paletteInput").value); }
      else if (e.key === "ArrowUp") { e.preventDefault(); state.paletteIdx = (state.paletteIdx - 1 + items.length) % Math.max(1, items.length); renderPalette($("paletteInput").value); }
      else if (e.key === "Enter" && items[state.paletteIdx]) { e.preventDefault(); items[state.paletteIdx].run(); closePalette(); }
      return;
    }
    if (typingTarget(e.target) && e.key !== "Escape") return;
    if (e.key === "/") { e.preventDefault(); openPalette(); }
    else if (e.key === "Escape") { closePalette(); closeDrawer(); }
    else if (e.key === "r") { void refreshLive({ force: true }); }
    else if (e.key >= "1" && e.key <= "6") setStream(STREAMS[Number(e.key) - 1]);
    else if (e.key === "j" || e.key === "ArrowDown") { e.preventDefault(); selectIdx(state.selectedIdx + 1, false); }
    else if (e.key === "k" || e.key === "ArrowUp") { e.preventDefault(); selectIdx(state.selectedIdx - 1, false); }
    else if (e.key === "Enter") { e.preventDefault(); selectIdx(state.selectedIdx, true); $("previewRail")?.focus?.(); }
  });
}

function boot() {
  hideSyncChrome();
  const params = new URLSearchParams(window.location.search);
  const fromUrl = resolveStream(params.get("stream") || params.get("tab") || window.location.hash);
  if (fromUrl) state.stream = fromUrl;
  bind();
  renderRegime();
  applyCached();
  if (fromUrl) setStream(fromUrl);
  void refreshLive();
  setInterval(() => { if (state.live) void refreshLive(); }, 45000);
}

boot();
