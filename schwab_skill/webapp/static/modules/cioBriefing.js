/**
 * CIO briefing renderer. Uses measured payloads only. Missing fields stay hidden.
 */

import { escapeHtml, htmlText, safeText } from "./format.js";
import { FRESHNESS_BUDGETS_SEC, classifyFreshness } from "./freshness.js";

export const CIO_USER_RETRY_LIMIT = 3;
export const CIO_PROSPECTIVE_TIMEOUT_MS = 8000;
export const CIO_EDGE_HREF = "/?screen=research&section=edge";
export const CIO_TICKER_RE = /^[A-Z][A-Z0-9.\-]{0,9}$/;
export const CIO_COMPANY_HREF_PREFIX = "/?screen=research&section=company&ticker=";

const CIO_STATIC_HREFS = new Set([
  "/?screen=operations&section=scan",
  "/?screen=research&section=portfolio",
  "/?screen=diagnostics&section=health",
  "/?screen=operations&section=inbox",
  "/?screen=diagnostics&section=decision",
  CIO_EDGE_HREF,
]);

function text(value, fallback = "Unknown") {
  const raw = safeText(value);
  return raw && raw !== "-" && raw !== "\u2014" ? raw : fallback;
}

/** Observed nonnegative integer counts only. Unknown is not zero. */
export function measuredCount(value) {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0 ? value : null;
}

/** Finite measured amounts only. Booleans, blanks, and nonfinite values stay Unknown. */
export function measuredAmount(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function count(value) {
  const number = measuredCount(value);
  return number == null ? "Unknown" : String(number);
}

function money(value) {
  const number = measuredAmount(value);
  if (number == null) return "Unknown";
  return number.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
}

/** Backend company-ticker bound. Invalid values are not lead names. */
export function measuredTicker(value) {
  const ticker = safeText(value).trim().toUpperCase();
  return CIO_TICKER_RE.test(ticker) ? ticker : "";
}

function scanTickerRows(scan) {
  return []
    .concat(Array.isArray(scan?.signals) ? scan.signals : [])
    .concat(Array.isArray(scan?.shortlist_signals) ? scan.shortlist_signals : []);
}

function firstTicker(scan) {
  for (const row of scanTickerRows(scan)) {
    const ticker = measuredTicker(row?.ticker || row?.symbol);
    if (ticker) return ticker;
  }
  return "";
}

function firstRejectedTicker(scan) {
  for (const row of scanTickerRows(scan)) {
    const raw = safeText(row?.ticker || row?.symbol).trim().toUpperCase();
    if (raw && !measuredTicker(raw)) return raw;
  }
  return "";
}

function hasOwn(object, key) {
  return Boolean(object) && Object.prototype.hasOwnProperty.call(object, key);
}

function feedFailed(feeds, name) {
  const row = feeds && typeof feeds === "object" ? feeds[name] : null;
  return Boolean(row && typeof row === "object" && row.ok === false);
}

function selectedCount(primary, secondary) {
  if (primary.present) return measuredCount(primary.value);
  if (secondary.present) return measuredCount(secondary.value);
  return null;
}

/** Timezone-aware ISO clocks only. Date-only, naive, impossible, and malformed values stay Unknown. */
export function awareClockLabel(value) {
  if (typeof value !== "string") return "Unknown";
  const raw = value.trim();
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})$/.exec(raw);
  if (!match) return "Unknown";
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const hour = Number(match[4]);
  const minute = Number(match[5]);
  const second = Number(match[6]);
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  const days = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  if (!year || month < 1 || month > 12 || day < 1 || day > days[month - 1] || hour > 23 || minute > 59 || second > 59) {
    return "Unknown";
  }
  const stamp = Date.parse(raw);
  if (!Number.isFinite(stamp)) return "Unknown";
  return raw;
}

function awareClockOrEmpty(value) {
  const label = awareClockLabel(value);
  return label === "Unknown" ? "" : label;
}

function portfolioAsOfLabel(portfolio) {
  const provenance = portfolio?.provenance && typeof portfolio.provenance === "object" ? portfolio.provenance : null;
  if (!provenance) return "Unknown";
  if (!hasOwn(provenance, "as_of") || provenance.as_of === "") return "Unknown";
  if (provenance.as_of == null) return "null";
  return awareClockLabel(provenance.as_of);
}

function clockBudget(raw, fallback) {
  const budget = Number(raw);
  return Number.isFinite(budget) && budget > 0 ? budget : fallback;
}

function clockFreshness(asOf, budgetSec) {
  if (!asOf || awareClockLabel(asOf) === "Unknown") return { state: "unknown", ageSec: null };
  return classifyFreshness(asOf, budgetSec);
}

export function shouldApplyCioBriefingGen(renderGen, currentGen) {
  return renderGen === currentGen;
}

function countLabel(value) {
  const number = measuredCount(value);
  return number == null ? "Unknown" : String(number);
}

function asOfLabel(value) {
  return awareClockLabel(value);
}

/**
 * Exact same-origin CIO destinations only.
 * javascript:, data:, protocol-relative, off-origin, and unbound company tickers are rejected.
 */
export function allowCioHref(href) {
  if (typeof href !== "string") return "";
  if (CIO_STATIC_HREFS.has(href)) return href;
  if (!href.startsWith(CIO_COMPANY_HREF_PREFIX)) return "";
  const ticker = href.slice(CIO_COMPANY_HREF_PREFIX.length);
  if (!CIO_TICKER_RE.test(ticker)) return "";
  return href === `${CIO_COMPANY_HREF_PREFIX}${ticker}` ? href : "";
}

function cioHrefHtml(href, label, unavailableLabel = "Link unavailable") {
  const allowed = allowCioHref(href);
  if (!allowed) return `<span class="muted">${htmlText(unavailableLabel)}</span>`;
  return `<a href="${escapeHtml(allowed)}">${htmlText(label)}</a>`;
}

function tenantGap(payload) {
  if (!payload || typeof payload !== "object") return false;
  if (payload.status === "unavailable") return true;
  if (payload.authorization === "not_authorized") return true;
  if (payload.authorized === false && payload.enrollment == null) return true;
  const gaps = Array.isArray(payload.source_gaps) ? payload.source_gaps : [];
  return gaps.some((row) => row && typeof row === "object" && row.id === "prospective_scope");
}

function endpointUnavailable(feed) {
  const raw = safeText(feed?.error || feed?.user_message || "").toLowerCase();
  return /not found|404|unavailable|failed to fetch|network/.test(raw);
}

function ledgerCounts(enrollment) {
  const row = enrollment && typeof enrollment === "object" ? enrollment : {};
  return {
    consensus_snapshots: countLabel(row.consensus_snapshots),
    receipt_verified_snapshots: countLabel(row.receipt_verified_snapshots),
    provisional_snapshots: countLabel(row.provisional_snapshots),
    candidate_events: countLabel(row.candidate_events),
    eligible_events: countLabel(row.eligible_events),
  };
}

function unknownCounts() {
  return {
    consensus_snapshots: "Unknown",
    receipt_verified_snapshots: "Unknown",
    provisional_snapshots: "Unknown",
    candidate_events: "Unknown",
    eligible_events: "Unknown",
  };
}

function unknownReadinessCounts() {
  return {
    real_events: "Unknown",
    measurable_events: "Unknown",
    matured_events: "Unknown",
    fixture_events: "Unknown",
    fixture_measurable_events: "Unknown",
    fixture_matured_events: "Unknown",
  };
}

/**
 * Genuine measurable/matured counts only.
 * Prefer explicit real-only keys. Old mixed totals are rejected when fixture
 * events are present. Fixture maturity is never genuine readiness.
 */
function genuineReadinessCount(counts, realKey, mixedKey, fixtureKey) {
  const row = counts && typeof counts === "object" ? counts : {};
  if (hasOwn(row, realKey)) return measuredCount(row[realKey]);
  const fixtureEvents = measuredCount(row.fixture_events);
  const fixtureSpecific = measuredCount(row[fixtureKey]);
  if ((fixtureEvents != null && fixtureEvents > 0) || (fixtureSpecific != null && fixtureSpecific > 0)) {
    return null;
  }
  const mixed = measuredCount(row[mixedKey]);
  const realEvents = measuredCount(row.real_events);
  if (realEvents === 0 && mixed != null && mixed > 0) return null;
  return mixed;
}

function optionalCountLabel(counts, key) {
  if (!hasOwn(counts, key)) return null;
  return countLabel(counts[key]);
}

function readinessCounts(readiness) {
  const row = readiness && typeof readiness === "object" && readiness.counts && typeof readiness.counts === "object"
    ? readiness.counts
    : {};
  return {
    real_events: countLabel(row.real_events),
    measurable_events: countLabel(genuineReadinessCount(row, "real_measurable_events", "measurable_events", "fixture_measurable_events")),
    matured_events: countLabel(genuineReadinessCount(row, "real_matured_events", "matured_events", "fixture_matured_events")),
    fixture_events: optionalCountLabel(row, "fixture_events"),
    fixture_measurable_events: optionalCountLabel(row, "fixture_measurable_events"),
    fixture_matured_events: optionalCountLabel(row, "fixture_matured_events"),
  };
}

function fixtureCopy(extra) {
  const parts = [];
  if (extra.fixture_events != null) parts.push(`Fixture events ${extra.fixture_events}`);
  if (extra.fixture_measurable_events != null) parts.push(`Fixture measurable events ${extra.fixture_measurable_events}`);
  if (extra.fixture_matured_events != null) parts.push(`Fixture matured events ${extra.fixture_matured_events}`);
  if (!parts.length) return "";
  return ` ${parts.join(". ")}.`;
}

/**
 * Compact read-only prospective readiness for Today.
 * Missing and provisional stay Unknown/UNMEASURED. Zero is only a stored zero.
 * This summary never scores, promotes, or invents ledger counts.
 */
export function summarizeCioProspectiveReadiness(payload, feed = {}) {
  const href = CIO_EDGE_HREF;
  const hrefLabel = "Open Edge";
  if (feed && feed.checking === true) {
    return {
      state: "checking",
      statusLabel: "Checking",
      asOf: "Unknown",
      ledgerState: "Unknown",
      counts: unknownCounts(),
      readinessCounts: unknownReadinessCounts(),
      copy: "Checking prospective evidence.",
      href,
      hrefLabel,
    };
  }
  if (!feed || feed.ok !== true) {
    const reason = text(feed?.error || feed?.user_message, "request failed");
    const unavailable = endpointUnavailable(feed) || !feed;
    return {
      state: "unavailable",
      statusLabel: "Unavailable",
      asOf: "Unknown",
      ledgerState: "Unknown",
      counts: unknownCounts(),
      readinessCounts: unknownReadinessCounts(),
      copy: unavailable
        ? `Prospective evidence unavailable (${reason}).`
        : `Prospective evidence failed (${reason}).`,
      href,
      hrefLabel,
    };
  }
  const data = payload && typeof payload === "object" ? payload : null;
  if (!data) {
    return {
      state: "unavailable",
      statusLabel: "Unavailable",
      asOf: "Unknown",
      ledgerState: "Unknown",
      counts: unknownCounts(),
      readinessCounts: unknownReadinessCounts(),
      copy: "Prospective evidence absent.",
      href,
      hrefLabel,
    };
  }
  if (tenantGap(data)) {
    const reason = text(data.headline || data.provenance?.note, "Tenant desk is not authorized to read the operator ledger.");
    return {
      state: "tenant_gap",
      statusLabel: "Unavailable",
      asOf: "Unknown",
      ledgerState: "Unknown",
      counts: unknownCounts(),
      readinessCounts: unknownReadinessCounts(),
      copy: reason,
      href,
      hrefLabel,
    };
  }

  const enrollment = data.enrollment && typeof data.enrollment === "object" ? data.enrollment : null;
  const readiness = data.readiness && typeof data.readiness === "object" ? data.readiness : null;
  const provenance = data.provenance && typeof data.provenance === "object" ? data.provenance : {};
  const asOf = asOfLabel(readiness?.as_of || provenance.ledger_updated_at);
  const ledgerState = text(readiness?.ledger_state || data.status, "Unknown");
  const readinessStatus = text(readiness?.status, data.status === "missing" ? "UNMEASURED" : "Unknown");
  const counts = enrollment ? ledgerCounts(enrollment) : unknownCounts();
  const extra = readinessCounts(readiness);
  const ledgerMissing = data.ledger_available === false || data.status === "missing" || enrollment == null;
  const provisional =
    ledgerState === "provisional" ||
    (measuredCount(enrollment?.provisional_snapshots) != null && measuredCount(enrollment?.provisional_snapshots) > 0);
  const partial = Boolean(enrollment) && Object.values(counts).some((value) => value === "Unknown");
  const fixtures = fixtureCopy(extra);

  if (ledgerMissing) {
    return {
      state: "absent",
      statusLabel: readinessStatus === "Unknown" ? "UNMEASURED" : readinessStatus,
      asOf,
      ledgerState,
      counts: unknownCounts(),
      readinessCounts: extra,
      copy: "Prospective evidence ledger is absent.",
      href,
      hrefLabel,
    };
  }

  const statusLabel = readinessStatus === "Unknown" ? "UNMEASURED" : readinessStatus;
  const provisionalCopy = provisional ? " Provisional snapshots are not verified receipts." : "";
  const countBits = [
    counts.consensus_snapshots !== "Unknown" ? `Consensus ${counts.consensus_snapshots}` : "",
    counts.receipt_verified_snapshots !== "Unknown" ? `Verified ${counts.receipt_verified_snapshots}` : "",
    counts.provisional_snapshots !== "Unknown" ? `Provisional ${counts.provisional_snapshots}` : "",
    counts.candidate_events !== "Unknown" ? `Candidates ${counts.candidate_events}` : "",
    counts.eligible_events !== "Unknown" ? `Eligible ${counts.eligible_events}` : "",
    extra.real_events !== "Unknown" ? `Real ${extra.real_events}` : "",
    extra.measurable_events !== "Unknown" ? `Measurable ${extra.measurable_events}` : "",
    extra.matured_events !== "Unknown" ? `Matured ${extra.matured_events}` : "",
  ].filter(Boolean);
  return {
    state: partial ? "partial" : statusLabel === "UNMEASURED" || provisional ? "unmeasured" : "ready",
    statusLabel,
    asOf,
    ledgerState,
    counts,
    readinessCounts: extra,
    copy:
      `Prospective readiness ${statusLabel}.` +
      (ledgerState && ledgerState !== "Unknown" ? ` Ledger ${ledgerState}.` : "") +
      (countBits.length ? ` ${countBits.join(". ")}.` : "") +
      `${fixtures}${provisionalCopy} Not a trade instruction.`,
    href,
    hrefLabel,
  };
}

export function cioProspectiveReadinessHtml(summary) {
  const row = summary && typeof summary === "object" ? summary : summarizeCioProspectiveReadiness(null, { ok: false });
  const href = row.href == null || row.href === "" ? CIO_EDGE_HREF : row.href;
  return `<aside class="cio-briefing-readiness muted" data-cio-readiness="${escapeHtml(row.state || "unavailable")}" hidden>
    <p><strong>Edge</strong></p>
    <p>${cioEvidenceText(row.copy)}</p>
    ${cioHrefHtml(href, row.hrefLabel || "Open Edge", "Edge link unavailable")}
  </aside>`;
}

/** Quote clock is quote as_of vs the quote budget. Health-deep cache freshness is a different clock. */
export function quoteClockVerdict(health = {}) {
  const payload = health && typeof health === "object" ? health : {};
  const qh = payload.quote_health && typeof payload.quote_health === "object" ? payload.quote_health : {};
  const prov = payload.provenance && typeof payload.provenance === "object" ? payload.provenance : {};
  const pending = payload.freshness === "pending" || prov.fallback === "health_deep_pending";
  const asOf = awareClockOrEmpty(qh.as_of || prov.as_of || "");
  const budgetRaw = Number(prov.stale_after_sec);
  const budgetSec = Number.isFinite(budgetRaw) && budgetRaw > 0 ? budgetRaw : null;
  const cacheFreshness = safeText(payload.freshness || "");
  const failed = payload.quote_ok === false;
  if (pending) {
    return {
      pending: true,
      failed,
      stale: null,
      clockState: "pending",
      asOf: asOf || null,
      budgetSec,
      cacheFreshness: cacheFreshness || "pending",
      quoteOk: payload.quote_ok,
    };
  }
  if (asOf && budgetSec) {
    const cls = classifyFreshness(asOf, budgetSec);
    const clockState = cls.state === "stale" ? "stale" : cls.state === "fresh" ? "fresh" : "unknown";
    return {
      pending: false,
      failed,
      stale: clockState === "unknown" ? null : clockState === "stale",
      clockState,
      asOf,
      budgetSec,
      cacheFreshness: cacheFreshness || null,
      quoteOk: payload.quote_ok,
      ageSec: cls.ageSec,
    };
  }
  return {
    pending: false,
    failed,
    stale: null,
    clockState: asOf ? "unknown" : "unknown",
    asOf: asOf || null,
    budgetSec,
    cacheFreshness: cacheFreshness || null,
    quoteOk: payload.quote_ok,
  };
}

export function buildCioBriefing(input = {}) {
  const feeds = input.feeds && typeof input.feeds === "object" ? input.feeds : {};
  const scanFailed = feedFailed(feeds, "scan");
  const portfolioFailed = feedFailed(feeds, "portfolio");
  const pendingFailedFeed = feedFailed(feeds, "pending");
  const healthFailed = feedFailed(feeds, "health");
  const validationFailed = feedFailed(feeds, "validation");

  const scanWrap = !scanFailed && input.scan && typeof input.scan === "object" ? input.scan : {};
  const scan = scanWrap.last_scan && typeof scanWrap.last_scan === "object" ? scanWrap.last_scan : scanWrap;
  const scanProv = scanWrap.provenance && typeof scanWrap.provenance === "object" ? scanWrap.provenance : {};
  const portfolio = !portfolioFailed && input.portfolio && typeof input.portfolio === "object" ? input.portfolio : {};
  const pendingOk = !pendingFailedFeed && (input.pending == null || Array.isArray(input.pending));
  const pending = pendingOk && Array.isArray(input.pending) ? input.pending : [];
  const pendingMalformed = !pendingFailedFeed && input.pending != null && !Array.isArray(input.pending);
  const health = !healthFailed && input.health && typeof input.health === "object" ? input.health : {};
  const scanAt = scanFailed ? "" : awareClockOrEmpty(scanProv.as_of || scan.at || scan.scan_completed_at);
  const scanBudget = clockBudget(scanProv.stale_after_sec, FRESHNESS_BUDGETS_SEC.scan_results);
  const signals = selectedCount(
    { present: hasOwn(scan, "signals_found"), value: scan.signals_found },
    { present: hasOwn(scan, "signals_count"), value: scan.signals_count },
  );
  const lead = scanFailed ? "" : firstTicker(scan);
  const rejectedLead = scanFailed || lead ? "" : firstRejectedTicker(scan);
  const positions = portfolioFailed
    ? null
    : hasOwn(portfolio, "positions_count")
      ? measuredCount(portfolio.positions_count)
      : Array.isArray(portfolio.positions)
        ? portfolio.positions.length
        : null;
  const equity = measuredCount(portfolio.equity_count);
  const options = measuredCount(portfolio.option_count);
  const bookValue = portfolio.total_market_value;
  const asOfLabel = portfolioFailed ? "Unknown" : portfolioAsOfLabel(portfolio);
  const fetchedAt = portfolio.provenance?.fetched_at;
  const fetchedLabel = fetchedAt == null || fetchedAt === "" ? "Unknown" : awareClockLabel(fetchedAt);
  const portfolioBudget = clockBudget(portfolio.provenance?.stale_after_sec, FRESHNESS_BUDGETS_SEC.portfolio);
  const portfolioClock = portfolioFailed
    ? "unknown"
    : asOfLabel === "Unknown" || asOfLabel === "null"
      ? "unknown"
      : clockFreshness(portfolio.provenance?.as_of, portfolioBudget).state;
  const quote = healthFailed
    ? {
        pending: false,
        failed: true,
        stale: null,
        clockState: "unknown",
        asOf: null,
        budgetSec: null,
        cacheFreshness: null,
        quoteOk: null,
      }
    : quoteClockVerdict(health);
  const quoteStale = quote.stale === true;
  const quoteFailed = quote.failed === true || healthFailed;
  const healthState = healthFailed ? "unavailable" : text(health.connection_state || health.freshness, "Unknown");
  const scanFresh = scanFailed ? { state: "unknown", ageSec: null } : clockFreshness(scanAt || null, scanBudget);
  const scanStale = scanFresh.state === "stale";
  const validationPayload = !validationFailed && input.validation && typeof input.validation === "object" ? input.validation : {};
  const validation = validationFailed
    ? ""
    : validationPayload.passed === false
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
    .map((row) => measuredTicker(row?.ticker || row?.symbol))
    .filter(Boolean)
    .slice(0, 5);
  const failedNames = pendingFailed
    .map((row) => measuredTicker(row?.ticker || row?.symbol))
    .filter(Boolean)
    .slice(0, 5);

  const items = [
    {
      id: "changed",
      question: "What changed since the last review?",
      answer: scanFailed
        ? "Scan summary feed is unavailable."
        : [
            measuredCount(signals) != null ? `Qualified names: ${count(signals)}.` : "",
          ]
            .filter(Boolean)
            .join(" ") || "No scan stored.",
      href: "/?screen=operations&section=scan",
      hrefLabel: "Open scan",
    },
    {
      id: "portfolio",
      question: "What matters to the portfolio today?",
      answer: portfolioFailed
        ? "Portfolio feed is unavailable."
        : [
            positions == null ? "" : `${count(positions)} positions`,
            hasOwn(portfolio, "equity_count") && equity != null ? `${count(equity)} equities` : "",
            hasOwn(portfolio, "option_count") && options != null ? `${count(options)} options` : "",
            measuredAmount(bookValue) != null ? `Book value ${money(bookValue)}.` : "",
          ]
            .filter(Boolean)
            .join(" "),
      href: "/?screen=research&section=portfolio",
      hrefLabel: "Open portfolio",
    },
    {
      id: "hurt",
      question: "What could hurt the book, and through which holdings?",
      answer: healthFailed
        ? "Health feed is unavailable."
        : quoteFailed
          ? "Quote health failed. Position marks may lag. Review holdings before acting."
          : scanFailed
            ? "Scan summary feed is unavailable. Review health and holdings before new risk."
            : healthState && healthState !== "Unknown"
              ? `Health ${healthState}.`
              : "No live order path from this briefing.",
      href: "/?screen=diagnostics&section=health",
      hrefLabel: "Open health",
    },
    {
      id: "opportunity",
      question: "Which opportunity deserves investigation?",
      answer: scanFailed
        ? "Scan summary feed is unavailable."
        : lead
          ? `${lead} is the first stored scan name. Rank is not a trade instruction.`
          : rejectedLead
            ? `${rejectedLead} is not a valid company ticker.`
            : "No scan name is stored.",
      href: lead ? `${CIO_COMPANY_HREF_PREFIX}${encodeURIComponent(lead)}` : "/?screen=operations&section=scan",
      hrefLabel: lead ? "Open company desk" : "Open scan",
    },
    {
      id: "pending",
      question: "What decisions are pending?",
      answer: pendingFailedFeed || pendingMalformed
        ? "Pending queue feed is unavailable."
        : pendingOpen.length
          ? `${pendingOpen.length} pending` +
            (pendingNames.length ? ` (${pendingNames.join(", ")})` : "") +
            "."
          : pendingFailed.length
            ? `${pendingFailed.length} failed queue row${pendingFailed.length === 1 ? "" : "s"}` +
              (failedNames.length ? ` (${failedNames.join(", ")})` : "") +
              "."
            : "No pending approvals.",
      href: "/?screen=operations&section=inbox",
      hrefLabel: "Open decision inbox",
    },
    {
      id: "trust",
      question: "What needs attention?",
      answer: [
        scanFailed ? "Scan summary feed is unavailable." : "",
        portfolioFailed ? "Portfolio feed is unavailable." : "",
        healthFailed ? "Health feed is unavailable." : quoteFailed ? "Quote probe failed." : "",
        validationFailed ? "Validation feed is unavailable." : validation ? `Validation ${validation}.` : "",
      ]
        .filter(Boolean)
        .join(" "),
      href: "/?screen=diagnostics&section=health",
      hrefLabel: "Open health",
    },
    {
      id: "system",
      question: "What changed in the system, and what remains blocked?",
      answer:
        "Plugin LIVE stays Regime V2 only. Promotion floors and Stage 2b remain operator decisions." +
        (validationFailed ? " Validation feed unavailable." : validation ? ` Validation ${validation}.` : ""),
      href: "/?screen=diagnostics&section=decision",
      hrefLabel: "Open decision panel",
    },
  ];

  const anyFeedFailed = scanFailed || portfolioFailed || pendingFailedFeed || healthFailed || validationFailed;
  const headline = anyFeedFailed
    ? "Some briefing feeds failed."
    : quoteFailed
      ? "Health is degraded. Review pending decisions before new risk."
      : pendingOpen.length
        ? `${pendingOpen.length} pending decision${pendingOpen.length === 1 ? "" : "s"}.`
        : lead
          ? `${lead} is the first scan name.`
          : "No scan name stored.";

  // Same measured values as the detailed answers; missing is never zero.
  const metrics = [
    { id: "scan", label: "Qualified names", value: scanFailed ? "" : signals == null ? "" : String(signals),
      context: scanFailed ? "Scan feed failed" : "",
      tone: scanFailed ? "warning" : "neutral" },
    { id: "book", label: "Book value", value: portfolioFailed ? "" : money(bookValue) === "Unknown" ? "" : money(bookValue),
      context: portfolioFailed ? "Portfolio feed failed" : positions == null ? "" : `${positions} positions`,
      tone: portfolioFailed ? "warning" : "neutral" },
    { id: "decisions", label: "Pending decisions",
      value: pendingFailedFeed || pendingMalformed ? "" : Array.isArray(input.pending) ? String(pendingOpen.length) : "",
      context: pendingFailedFeed || pendingMalformed ? "Queue feed unavailable" : pendingFailed.length ? `${pendingFailed.length} failed rows` : "",
      tone: pendingFailedFeed || pendingMalformed || pendingFailed.length ? "warning" : "neutral" },
  ];
  const evidenceState = quoteFailed || validationFailed || validation === "failed" ? "Review" : "";
  return { headline, items, lead, metrics, evidenceState };
}

/** Human-readable UTC, with original source clock retained in time[datetime]. */
export function cioEvidenceText(value) {
  const raw = safeText(value);
  const clocks = /\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})/g;
  let rendered = "";
  let last = 0;
  for (const match of raw.matchAll(clocks)) {
    const stamp = match[0];
    const start = match.index;
    rendered += htmlText(raw.slice(last, start));
    if (awareClockLabel(stamp) === "Unknown") {
      rendered += htmlText(stamp);
    } else {
      const label = new Intl.DateTimeFormat("en-US", {
        timeZone: "UTC", year: "numeric", month: "short", day: "numeric",
        hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZoneName: "short",
      }).format(new Date(stamp));
      rendered += '<time datetime="' + escapeHtml(stamp) + '" title="' + escapeHtml(stamp) + '">' + htmlText(label) + '</time>';
    }
    last = start + stamp.length;
  }
  return rendered + htmlText(raw.slice(last));
}

function cioMetricsHtml(metrics) {
  if (!Array.isArray(metrics) || !metrics.length) return "";
  const rows = metrics.filter((metric) => metric && ((metric.value && metric.value !== "Unknown" && metric.value !== "Unavailable") || metric.context));
  if (!rows.length) return "";
  return '<dl class="cio-briefing-metrics" aria-label="Measured desk status">' + rows.map((metric) =>
    '<div class="cio-briefing-metric" data-cio-metric="' + escapeHtml(metric.id) + '" data-tone="' + (metric.tone === "warning" ? "warning" : "neutral") + '">' +
    '<dt class="cio-briefing-metric-label">' + htmlText(metric.label) + '</dt>' +
    '<dd class="cio-briefing-metric-value">' + htmlText(metric.value) + '</dd>' +
    (metric.context ? '<dd class="cio-briefing-metric-context">' + cioEvidenceText(metric.context) + '</dd>' : "") +
    "</div>"
  ).join("") + '</dl>';
}

export function cioBriefingLoadingHtml(label = "Loading.") {
  return `<div class="cio-briefing-loading" aria-busy="true" aria-live="polite">
    <p class="cio-briefing-kicker">CIO briefing</p>
    <h2 class="cio-briefing-headline">Loading.</h2>
    <p class="muted" data-cio-loading>${htmlText(label)}</p>
    <div class="cio-briefing-skeleton" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
  </div>`;
}

export function cioBriefingHtml(brief, options = {}) {
  const items = Array.isArray(brief?.items) ? brief.items.filter((item) => item && (item.answer || item.href)) : [];
  const rows = items
    .map(
      (item) => `<li class="cio-briefing-item" data-cio-item="${escapeHtml(item.id)}">
        <strong role="heading" aria-level="3">${htmlText(item.question)}</strong>
        <p>${cioEvidenceText(item.answer)}</p>
        ${cioHrefHtml(item.href, item.hrefLabel)}
      </li>`,
    )
    .join("");
  const state = safeText(options.state || "");
  const retry = options.retry === true;
  const retryDisabled = options.retryDisabled === true;
  const statusRole = state === "error" ? "alert" : state === "partial" || state === "loading" ? "status" : "";
  const statusCopy =
    state === "error"
      ? "Briefing feeds failed."
        : state === "partial"
        ? "Some briefing feeds failed."
        : state === "loading"
          ? "Refreshing."
          : "";
  const statusHtml = statusRole
    ? `<p class="muted cio-briefing-status" role="${statusRole}">${htmlText(statusCopy)}</p>`
    : "";
  const retryHtml = retry
    ? `<button type="button" class="btn small secondary" data-cio-retry${retryDisabled ? " disabled" : ""}>${
        retryDisabled ? "Retry limit reached" : "Retry briefing feeds"
      }</button>`
    : "";
  const limitHtml = "";
  const readinessHtml = options.readiness ? cioProspectiveReadinessHtml(options.readiness) : "";
  const metricsHtml = cioMetricsHtml(brief?.metrics);
  return `<header class="cio-briefing-header">
    <div class="cio-briefing-eyebrow"><p class="cio-briefing-kicker">CIO briefing</p>
      ${brief?.evidenceState ? cioHrefHtml("/?screen=diagnostics&section=health", brief.evidenceState) : ""}</div>
    <h2 class="cio-briefing-headline">${htmlText(brief?.headline || "Loading.")}</h2>
    <p class="muted cio-briefing-subtitle"></p>
    </header>
    ${statusHtml}
    ${metricsHtml}
    <ol class="cio-briefing-list">${rows}</ol>
    ${readinessHtml}
    ${retryHtml}
    ${limitHtml}
    <p class="muted cio-briefing-note">Decision support only. Nothing here places or prepares an order.</p>`;
}
