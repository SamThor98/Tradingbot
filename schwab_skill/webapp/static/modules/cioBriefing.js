/**
 * CIO briefing renderer. Uses measured payloads only. Missing fields stay Unknown.
 */

import { escapeHtml, htmlText, safeText } from "./format.js";
import { FRESHNESS_BUDGETS_SEC, classifyFreshness } from "./freshness.js";

function text(value, fallback = "Unknown") {
  const raw = safeText(value);
  return raw && raw !== "—" ? raw : fallback;
}

function count(value) {
  const number = Number(value);
  return Number.isFinite(number) ? String(number) : "Unknown";
}

function money(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "Unknown";
  return number.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
}

function firstTicker(scan) {
  const rows = []
    .concat(Array.isArray(scan?.signals) ? scan.signals : [])
    .concat(Array.isArray(scan?.shortlist_signals) ? scan.shortlist_signals : []);
  for (const row of rows) {
    const ticker = safeText(row?.ticker || row?.symbol).toUpperCase();
    if (ticker) return ticker;
  }
  return "";
}

function portfolioAsOfLabel(portfolio) {
  const provenance = portfolio?.provenance && typeof portfolio.provenance === "object" ? portfolio.provenance : null;
  if (!provenance) return "Unknown";
  if (provenance.as_of == null || provenance.as_of === "") return "null";
  return text(provenance.as_of);
}

/** Quote clock is quote as_of vs the quote budget. Health-deep cache freshness is a different clock. */
export function quoteClockVerdict(health = {}) {
  const payload = health && typeof health === "object" ? health : {};
  const qh = payload.quote_health && typeof payload.quote_health === "object" ? payload.quote_health : {};
  const prov = payload.provenance && typeof payload.provenance === "object" ? payload.provenance : {};
  const pending = payload.freshness === "pending" || prov.fallback === "health_deep_pending";
  const asOf = safeText(qh.as_of || prov.as_of || "");
  const budgetRaw = Number(prov.stale_after_sec);
  const budgetSec = Number.isFinite(budgetRaw) && budgetRaw > 0 ? budgetRaw : null;
  const cacheFreshness = safeText(payload.freshness || "");
  if (pending) {
    return {
      pending: true,
      stale: null,
      asOf: asOf || null,
      budgetSec,
      cacheFreshness: cacheFreshness || "pending",
      quoteOk: payload.quote_ok,
    };
  }
  if (payload.quote_ok === false) {
    return {
      pending: false,
      stale: true,
      asOf: asOf || null,
      budgetSec,
      cacheFreshness: cacheFreshness || null,
      quoteOk: false,
    };
  }
  if (asOf && budgetSec) {
    const cls = classifyFreshness(asOf, budgetSec);
    return {
      pending: false,
      stale: cls.state === "stale",
      asOf,
      budgetSec,
      cacheFreshness: cacheFreshness || null,
      quoteOk: payload.quote_ok,
      ageSec: cls.ageSec,
    };
  }
  return {
    pending: false,
    stale: null,
    asOf: asOf || null,
    budgetSec,
    cacheFreshness: cacheFreshness || null,
    quoteOk: payload.quote_ok,
  };
}

export function buildCioBriefing(input = {}) {
  const scanWrap = input.scan && typeof input.scan === "object" ? input.scan : {};
  const scan = scanWrap.last_scan && typeof scanWrap.last_scan === "object" ? scanWrap.last_scan : scanWrap;
  const scanProv = scanWrap.provenance && typeof scanWrap.provenance === "object" ? scanWrap.provenance : {};
  const portfolio = input.portfolio && typeof input.portfolio === "object" ? input.portfolio : {};
  const pending = Array.isArray(input.pending) ? input.pending : [];
  const health = input.health && typeof input.health === "object" ? input.health : {};
  const scanAt = text(scanProv.as_of || scan.at || scan.scan_completed_at, "");
  const scanBudget = Number(scanProv.stale_after_sec) > 0 ? Number(scanProv.stale_after_sec) : FRESHNESS_BUDGETS_SEC.scan_results;
  const signals = scan.signals_found ?? scan.signals_count;
  const lead = firstTicker(scan);
  const positions = portfolio.positions_count ?? (Array.isArray(portfolio.positions) ? portfolio.positions.length : null);
  const equity = portfolio.equity_count;
  const options = portfolio.option_count;
  const bookValue = portfolio.total_market_value;
  const asOfLabel = portfolioAsOfLabel(portfolio);
  const fetchedAt = portfolio.provenance?.fetched_at;
  const quote = quoteClockVerdict(health);
  const quoteStale = quote.stale === true;
  const healthState = text(health.connection_state || health.freshness, "Unknown");
  const scanFresh = classifyFreshness(scanAt || null, scanBudget);
  const scanStale = scanFresh.state === "stale";
  const validationPayload = input.validation && typeof input.validation === "object" ? input.validation : {};
  const validation =
    validationPayload.passed === false
      ? "failed"
      : validationPayload.passed === true
        ? "passed"
        : text(validationPayload.run_status || validationPayload.status || validationPayload.verdict, "");
  const pendingOpen = pending.filter((row) => {
    const status = safeText(row?.status || row?.state).toLowerCase();
    return !status || ["pending", "queued", "staged", "open"].includes(status);
  });
  const pendingFailed = pending.filter((row) => safeText(row?.status || row?.state).toLowerCase() === "failed");
  const pendingNames = pendingOpen
    .map((row) => safeText(row?.ticker || row?.symbol).toUpperCase())
    .filter(Boolean)
    .slice(0, 5);
  const failedNames = pendingFailed
    .map((row) => safeText(row?.ticker || row?.symbol).toUpperCase())
    .filter(Boolean)
    .slice(0, 5);

  const quoteLine = quote.pending
    ? "Quote probe is pending. Quote clock Unknown."
    : quoteStale
      ? `Quote clock ${text(quote.asOf)}. Quote stale vs ${quote.budgetSec || "Unknown"}s budget.`
      : quote.stale === false
        ? `Quote clock ${text(quote.asOf)}. Quote stale flag is not set (${quote.budgetSec || "Unknown"}s budget).`
        : "Quote clock Unknown. Quote stale flag is unset.";
  const cacheLine = quote.cacheFreshness
    ? `Health-deep cache freshness ${quote.cacheFreshness}. That cache clock is not the quote clock.`
    : "";

  const items = [
    {
      id: "changed",
      question: "What changed since the last review?",
      answer: scanAt
        ? `Last scan ${scanAt}. Qualified names: ${count(signals)}. Scan freshness budget ${scanBudget}s.${scanStale ? " Scan is older than the 3600s freshness budget." : ""}`
        : "Last scan time is Unknown. No scan clock is stored.",
      href: "/?screen=operations&section=scan",
      hrefLabel: "Open scan",
    },
    {
      id: "portfolio",
      question: "What matters to the portfolio today?",
      answer:
        positions == null
          ? "Portfolio coverage is Unknown. Holdings were not loaded."
          : `${count(positions)} positions` +
            (equity != null ? `, ${count(equity)} equities` : "") +
            (options != null ? `, ${count(options)} options` : "") +
            `. Book value ${money(bookValue)}. As-of ${asOfLabel}. Fetched ${text(fetchedAt)}.`,
      href: "/?screen=research&section=portfolio",
      hrefLabel: "Open portfolio",
    },
    {
      id: "hurt",
      question: "What could hurt the book, and through which holdings?",
      answer: quoteStale
        ? `Quote health is stale or failed (${healthState}). Position marks may lag. Review holdings before acting.`
        : scanStale
          ? `Scan is stale. Health probe ${healthState}. Review the last scan clock before new risk.`
          : `Health probe ${healthState}. No live order path is opened from this briefing.`,
      href: "/?screen=diagnostics&section=health",
      hrefLabel: "Open health",
    },
    {
      id: "opportunity",
      question: "Which opportunity deserves investigation?",
      answer: lead
        ? `${lead} is the first stored scan name. Rank is not a trade instruction. Open the company file for measured evidence.`
        : "No scan name is stored. Opportunity rank is Unknown.",
      href: lead ? `/?screen=research&section=company` : "/?screen=operations&section=scan",
      hrefLabel: lead ? "Open company desk" : "Open scan",
    },
    {
      id: "pending",
      question: "What decisions are pending?",
      answer: pendingOpen.length
        ? `${pendingOpen.length} pending item${pendingOpen.length === 1 ? "" : "s"} need review` +
          (pendingNames.length ? ` (${pendingNames.join(", ")})` : "") +
          ". Approval stays on the Today queue."
        : pendingFailed.length
          ? `No pending approvals are stored. ${pendingFailed.length} failed queue row${pendingFailed.length === 1 ? "" : "s"} remain` +
            (failedNames.length ? ` (${failedNames.join(", ")})` : "") +
            ". Failed rows are not open approvals."
          : "No pending approvals are stored.",
      href: "/?screen=operations&section=inbox",
      hrefLabel: "Open decision inbox",
    },
    {
      id: "trust",
      question: "What is stale, missing, or unverified?",
      answer: [
        scanAt ? `Scan clock ${scanAt}.` : "Scan clock Unknown.",
        scanAt ? `Scan freshness budget ${scanBudget}s.` : "",
        scanStale ? "Scan is stale." : "",
        asOfLabel === "Unknown" ? "Portfolio as-of Unknown." : `Portfolio as-of ${asOfLabel}.`,
        quoteLine,
        cacheLine,
        validation ? `Validation ${validation}.` : "",
        "Missing values stay Unknown. This briefing does not invent prices or scores.",
      ]
        .filter(Boolean)
        .join(" "),
      href: "/?screen=diagnostics&section=health",
      hrefLabel: "Open provenance",
    },
    {
      id: "system",
      question: "What changed in the system, and what remains blocked?",
      answer:
        "Plugin LIVE stays regime_v2_only. Promotion floors and Stage 2b remain operator decisions. Research claims stay blocked until those gates are signed.",
      href: "/?screen=diagnostics&section=decision",
      hrefLabel: "Open decision panel",
    },
  ];

  const headline = quoteStale
    ? "Health is degraded. Review stale marks and pending decisions before new risk."
    : scanStale
      ? "The last scan is stale. Confirm evidence clocks before any decision."
      : pendingOpen.length
      ? `${pendingOpen.length} pending decision${pendingOpen.length === 1 ? "" : "s"} and the last scan need review.`
      : lead
        ? `${lead} is the first stored scan name. Confirm evidence before any decision.`
        : "No measured scan name is stored. Start from health, holdings, and the last scan clock.";

  return { headline, items, lead };
}

export function cioBriefingHtml(brief) {
  const items = Array.isArray(brief?.items) ? brief.items : [];
  const rows = items
    .map(
      (item) => `<li class="cio-briefing-item" data-cio-item="${escapeHtml(item.id)}">
        <strong>${htmlText(item.question)}</strong>
        <p>${htmlText(item.answer)}</p>
        <a href="${escapeHtml(item.href)}">${htmlText(item.hrefLabel)}</a>
      </li>`,
    )
    .join("");
  return `<p class="cio-briefing-kicker">CIO briefing</p>
    <h2 class="cio-briefing-headline">${htmlText(brief?.headline || "Checking what matters today.")}</h2>
    <ol class="cio-briefing-list">${rows}</ol>
    <p class="muted cio-briefing-note">Decision support only. Nothing here places or prepares an order.</p>`;
}
