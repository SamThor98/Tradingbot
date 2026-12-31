/**
 * CIO Brain earnings calendar panel.
 * Read-only. Receipt-verified stored rows only. Estimated vendor dates are not
 * verified issuer clocks. Provisional snapshots stay aggregate counts.
 *
 * Version: cio_earnings_calendar_ui_v1
 */

export const EARNINGS_CALENDAR_VERSION = "cio_earnings_calendar_ui_v2";
export const EARNINGS_CALENDAR_PATH = "/api/research-desk/earnings-calendar";
export const EARNINGS_CALENDAR_CSS_HREF = "/researchEarningsCalendar.css";
export const EARNINGS_CALENDAR_HEADING = "Earnings calendar";

const UNKNOWN = "Unknown";
const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const ISO_RE = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,9})?Z$/;
const SHA_RE = /^[0-9a-fA-F]{64}$/;
const STATUSES = new Set(["ok", "partial", "unavailable", "invalid"]);
const COUNT_KEYS = [
  "total_snapshots",
  "receipt_verified",
  "provisional",
  "malformed",
  "upcoming_unique",
  "events",
];

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function finiteNumber(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function nullableInt(value) {
  if (value === null) return { ok: true, value: null };
  if (typeof value === "boolean" || typeof value !== "number" || !Number.isSafeInteger(value) || value < 0) {
    return { ok: false, value: null };
  }
  return { ok: true, value };
}

function gregorianUtc(year, month, day, hour = 0, minute = 0, second = 0) {
  if (month < 1 || month > 12 || day < 1 || day > 31) return null;
  if (hour > 23 || minute > 59 || second > 59) return null;
  const stamp = new Date(Date.UTC(year, month - 1, day, hour, minute, second));
  if (
    stamp.getUTCFullYear() !== year ||
    stamp.getUTCMonth() !== month - 1 ||
    stamp.getUTCDate() !== day ||
    stamp.getUTCHours() !== hour ||
    stamp.getUTCMinutes() !== minute ||
    stamp.getUTCSeconds() !== second
  ) {
    return null;
  }
  return stamp;
}

function parseDateOnly(value) {
  if (typeof value !== "string") return null;
  const match = DATE_RE.exec(value);
  if (!match) return null;
  return gregorianUtc(Number(match[1]), Number(match[2]), Number(match[3])) ? value : null;
}

function parseIso(value) {
  if (typeof value !== "string") return null;
  const match = ISO_RE.exec(value);
  if (!match) return null;
  const stamp = gregorianUtc(
    Number(match[1]),
    Number(match[2]),
    Number(match[3]),
    Number(match[4]),
    Number(match[5]),
    Number(match[6]),
  );
  if (!stamp) return null;
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

function resolveNow(now) {
  if (now instanceof Date && !Number.isNaN(now.getTime())) return now;
  if (typeof now === "string") {
    const parsed = parseIso(now);
    if (parsed) return parsed;
  }
  return new Date();
}

function unwrapPayload(payload) {
  if (!isPlainObject(payload)) return payload;
  if (payload.ok === true && isPlainObject(payload.data) && "read_only" in payload.data) {
    return payload.data;
  }
  if (payload.ok === false) {
    return {
      read_only: true,
      research_only: true,
      promotion: false,
      qualification: false,
      status: "unavailable",
      as_of: null,
      capture_at: null,
      ledger_sha256: null,
      counts: {
        total_snapshots: null,
        receipt_verified: null,
        provisional: null,
        malformed: null,
        upcoming_unique: null,
        events: null,
      },
      rows: [],
      reason: typeof payload.error === "string" && payload.error.trim() ? payload.error : "unavailable",
    };
  }
  return payload;
}

function fail(reason, extra = {}) {
  return {
    ok: false,
    status: extra.status || "invalid",
    reason,
    as_of: extra.as_of ?? null,
    capture_at: extra.capture_at ?? null,
    ledger_sha256: extra.ledger_sha256 ?? null,
    counts: extra.counts || null,
    rows: [],
  };
}

function classifyRow(row, captureAt, asOf, now) {
  if (!isPlainObject(row)) return { ok: false, reason: "row_not_object" };
  const ticker = typeof row.ticker === "string" ? row.ticker.trim().toUpperCase() : "";
  const period = typeof row.fiscal_period === "string" ? row.fiscal_period.trim() : "";
  const earningsDate = parseDateOnly(row.earnings_date);
  const receiptAt = parseIso(row.receipt_at);
  if (!ticker || !period || !earningsDate || !receiptAt) return { ok: false, reason: "row_identity_invalid" };
  if (row.receipt_verified !== true) return { ok: false, reason: "row_not_receipt_verified" };
  if (row.calendar_date_only !== true) return { ok: false, reason: "row_not_calendar_date_only" };
  if (row.vendor_hour !== null && typeof row.vendor_hour !== "string") {
    return { ok: false, reason: "vendor_hour_invalid" };
  }
  if (row.estimate_eps !== null && finiteNumber(row.estimate_eps) == null) {
    return { ok: false, reason: "estimate_eps_invalid" };
  }
  if (row.estimate_revenue !== null && finiteNumber(row.estimate_revenue) == null) {
    return { ok: false, reason: "estimate_revenue_invalid" };
  }
  if (typeof row.eps_basis !== "string" || !row.eps_basis.trim()) {
    return { ok: false, reason: "eps_basis_invalid" };
  }
  if (receiptAt.getTime() > now.getTime()) {
    return { ok: false, reason: "future_receipt" };
  }
  if (captureAt && receiptAt.getTime() > captureAt.getTime()) {
    return { ok: false, reason: "receipt_after_capture" };
  }
  if (asOf && earningsDate < asOf) {
    return { ok: false, reason: "row_not_upcoming" };
  }
  return {
    ok: true,
    row: {
      ticker,
      fiscal_period: period,
      earnings_date: earningsDate,
      vendor_hour: row.vendor_hour === null || !String(row.vendor_hour).trim() ? null : String(row.vendor_hour).trim(),
      estimate_eps: row.estimate_eps === null ? null : finiteNumber(row.estimate_eps),
      estimate_revenue: row.estimate_revenue === null ? null : finiteNumber(row.estimate_revenue),
      receipt_at: row.receipt_at,
      receipt_verified: true,
      eps_basis: row.eps_basis.trim(),
      calendar_date_only: true,
    },
  };
}

export function classifyEarningsCalendarPayload(payload, { now } = {}) {
  const data = unwrapPayload(payload);
  const clock = resolveNow(now);
  if (data == null) return fail("missing_payload", { status: "unavailable" });
  if (!isPlainObject(data)) return fail("payload_not_object");
  if (data.read_only !== true || data.research_only !== true) return fail("flags_not_read_only");
  if (data.promotion !== false || data.qualification !== false) return fail("promotion_or_qualification");
  if (!STATUSES.has(data.status)) return fail("bad_status");
  if (data.as_of !== null && !parseDateOnly(data.as_of)) return fail("as_of_invalid");
  if (data.capture_at !== null && !parseIso(data.capture_at)) return fail("capture_at_invalid");
  if (data.ledger_sha256 !== null && (typeof data.ledger_sha256 !== "string" || !SHA_RE.test(data.ledger_sha256))) {
    return fail("ledger_sha_invalid");
  }
  if (!isPlainObject(data.counts)) return fail("counts_missing");
  const counts = {};
  for (const key of COUNT_KEYS) {
    if (!(key in data.counts)) return fail(`count_missing_${key}`);
    const parsed = nullableInt(data.counts[key]);
    if (!parsed.ok) return fail(`count_invalid_${key}`);
    counts[key] = parsed.value;
  }
  if (!Array.isArray(data.rows)) return fail("rows_not_array");
  if (data.reason !== null && typeof data.reason !== "string") return fail("reason_invalid");

  const asOf = data.as_of;
  const captureAt = data.capture_at ? parseIso(data.capture_at) : null;
  if (data.status === "unavailable" || data.status === "invalid") {
    return {
      ok: false,
      status: data.status,
      reason: data.reason || data.status,
      as_of: asOf,
      capture_at: data.capture_at,
      ledger_sha256: data.ledger_sha256,
      counts,
      rows: [],
    };
  }

  if (data.rows.length > 0) {
    if (!parseDateOnly(data.as_of) || !parseIso(data.capture_at) || typeof data.ledger_sha256 !== "string" || !SHA_RE.test(data.ledger_sha256)) {
      return fail("ok_rows_require_clocks_and_sha");
    }
  }
  if (captureAt && captureAt.getTime() > clock.getTime()) {
    return fail("future_capture");
  }
  for (const key of COUNT_KEYS) {
    if (counts[key] == null) return fail(`count_missing_${key}`);
  }
  if (counts.total_snapshots !== counts.receipt_verified + counts.provisional + counts.malformed) {
    return fail("count_partition_mismatch");
  }
  if (counts.receipt_verified > counts.total_snapshots) {
    return fail("receipt_verified_exceeds_total");
  }
  if (counts.upcoming_unique !== data.rows.length) {
    return fail("upcoming_unique_mismatch");
  }
  if (counts.upcoming_unique > counts.receipt_verified) {
    return fail("upcoming_unique_exceeds_verified");
  }

  const rows = [];
  const identities = new Set();
  for (const raw of data.rows) {
    const classified = classifyRow(raw, captureAt, asOf, clock);
    if (!classified.ok) {
      return fail(classified.reason, {
        as_of: asOf,
        capture_at: data.capture_at,
        ledger_sha256: data.ledger_sha256,
        counts,
      });
    }
    const identity = `${classified.row.ticker}|${classified.row.fiscal_period}`;
    if (identities.has(identity)) {
      return fail("duplicate_ticker_period", {
        as_of: asOf,
        capture_at: data.capture_at,
        ledger_sha256: data.ledger_sha256,
        counts,
      });
    }
    identities.add(identity);
    rows.push(classified.row);
  }
  rows.sort((a, b) => a.earnings_date.localeCompare(b.earnings_date) || a.ticker.localeCompare(b.ticker));
  return {
    ok: true,
    status: data.status,
    reason: data.reason,
    as_of: asOf,
    capture_at: data.capture_at,
    ledger_sha256: data.ledger_sha256,
    counts,
    rows,
  };
}

export function defaultEarningsCalendarUiState(classified) {
  return {
    ticker: "",
    dateFrom: classified?.as_of || "",
    dateTo: "",
  };
}

export function filterEarningsCalendarRows(rows, uiState = {}) {
  const ticker = String(uiState.ticker || "").trim().toUpperCase();
  const dateFrom = parseDateOnly(uiState.dateFrom) || "";
  const dateTo = parseDateOnly(uiState.dateTo) || "";
  return (Array.isArray(rows) ? rows : []).filter((row) => {
    if (ticker && !row.ticker.includes(ticker)) return false;
    if (dateFrom && row.earnings_date < dateFrom) return false;
    if (dateTo && row.earnings_date > dateTo) return false;
    return true;
  });
}

export function groupEarningsCalendarRows(rows) {
  const groups = [];
  const index = new Map();
  for (const row of rows) {
    if (!index.has(row.earnings_date)) {
      const group = { earnings_date: row.earnings_date, rows: [] };
      index.set(row.earnings_date, group);
      groups.push(group);
    }
    index.get(row.earnings_date).rows.push(row);
  }
  return groups;
}

function displayCount(value) {
  return value == null ? UNKNOWN : String(value);
}

function displayStamp(value) {
  return typeof value === "string" && value.trim() ? value : UNKNOWN;
}

function formatAmount(value) {
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 4 }).format(value);
}

function formatEps(value) {
  if (value == null) return { text: UNKNOWN, kind: "unknown" };
  if (value === 0) return { text: "0 USD/share · zero", kind: "zero" };
  if (value < 0) return { text: `${formatAmount(value)} USD/share · negative`, kind: "negative" };
  return { text: `${formatAmount(value)} USD/share · positive`, kind: "positive" };
}

function formatRevenue(value) {
  if (value == null) return { text: UNKNOWN, kind: "unknown" };
  if (value === 0) return { text: "0 USD · zero", kind: "zero" };
  if (value < 0) return { text: `${formatAmount(value)} USD · negative`, kind: "negative" };
  return { text: `${formatAmount(value)} USD · positive`, kind: "positive" };
}

function kpi(label, value, note) {
  return `<div class="rec-kpi"><dt>${escapeHtml(label)}</dt><dd>${escapeHtml(value)}</dd><p>${escapeHtml(note)}</p></div>`;
}

function failClosedHtml(classified) {
  const reason = classified?.reason || classified?.status || "invalid";
  return `<section class="rec-root" data-rec-status="${escapeHtml(classified?.status || "invalid")}" data-rec-version="${EARNINGS_CALENDAR_VERSION}">
    <header class="rec-header">
      <p class="rec-kicker">CIO Brain · read-only research</p>
      <h2 id="researchEarningsCalendarHeading" tabindex="-1">${EARNINGS_CALENDAR_HEADING}</h2>
      <p class="rec-banner" role="status">Earnings calendar failed closed. ${escapeHtml(reason)}. Missing metrics stay ${UNKNOWN}.</p>
      <p><button type="button" data-rec-return="true">Return to previous section</button></p>
    </header>
    <p class="rec-limits">Not qualification. Not promotion. Not an issuer clock. No events, returns, alerts, or alpha.</p>
  </section>`;
}

function rowCells(row, asOf) {
  const eps = formatEps(row.estimate_eps);
  const revenue = formatRevenue(row.estimate_revenue);
  const upcoming = asOf && row.earnings_date >= asOf ? "Upcoming estimated date" : "Stored estimated date";
  return {
    ticker: row.ticker,
    period: row.fiscal_period,
    date: row.earnings_date,
    upcoming,
    hour: row.vendor_hour || UNKNOWN,
    eps,
    revenue,
    receipt: row.receipt_at,
    basis: row.eps_basis,
  };
}

export function earningsCalendarHtml(payload, uiState = {}) {
  const classified = payload && payload.ok !== undefined && payload.rows ? payload : classifyEarningsCalendarPayload(payload);
  if (!classified.ok) return failClosedHtml(classified);
  const state = { ...defaultEarningsCalendarUiState(classified), ...uiState };
  const visible = filterEarningsCalendarRows(classified.rows, state);
  const groups = groupEarningsCalendarRows(visible);
  const counts = classified.counts || {};
  const groupHtml = groups.length
    ? groups
        .map((group) => {
          const body = group.rows
            .map((row) => {
              const cells = rowCells(row, classified.as_of);
              return `<tr data-rec-ticker="${escapeHtml(cells.ticker)}" data-rec-date="${escapeHtml(cells.date)}">
                <th scope="row">${escapeHtml(cells.ticker)}</th>
                <td>${escapeHtml(cells.period)}</td>
                <td><span class="rec-date">${escapeHtml(cells.date)}</span><span class="rec-note">${escapeHtml(cells.upcoming)}</span></td>
                <td>${escapeHtml(cells.hour)}</td>
                <td data-rec-eps="${escapeHtml(cells.eps.kind)}">${escapeHtml(cells.eps.text)}</td>
                <td data-rec-revenue="${escapeHtml(cells.revenue.kind)}">${escapeHtml(cells.revenue.text)}</td>
                <td>${escapeHtml(cells.receipt)}</td>
                <td>${escapeHtml(cells.basis)} · vendor basis, not issuer reconciliation</td>
              </tr>`;
            })
            .join("");
          const cards = group.rows
            .map((row) => {
              const cells = rowCells(row, classified.as_of);
              return `<article class="rec-card" data-rec-ticker="${escapeHtml(cells.ticker)}">
                <h4>${escapeHtml(cells.ticker)} · ${escapeHtml(cells.period)}</h4>
                <dl>
                  <div><dt>Estimated earnings date</dt><dd>${escapeHtml(cells.date)} · ${escapeHtml(cells.upcoming)}</dd></div>
                  <div><dt>Vendor hour</dt><dd>${escapeHtml(cells.hour)}</dd></div>
                  <div><dt>EPS estimate</dt><dd data-rec-eps="${escapeHtml(cells.eps.kind)}">${escapeHtml(cells.eps.text)}</dd></div>
                  <div><dt>Revenue estimate</dt><dd data-rec-revenue="${escapeHtml(cells.revenue.kind)}">${escapeHtml(cells.revenue.text)}</dd></div>
                  <div><dt>Receipt capture</dt><dd>${escapeHtml(cells.receipt)}</dd></div>
                  <div><dt>Vendor EPS basis</dt><dd>${escapeHtml(cells.basis)} · not issuer reconciliation</dd></div>
                </dl>
              </article>`;
            })
            .join("");
          return `<section class="rec-group" data-rec-group="${escapeHtml(group.earnings_date)}" aria-labelledby="recGroup${escapeHtml(group.earnings_date)}">
            <h3 id="recGroup${escapeHtml(group.earnings_date)}">${escapeHtml(group.earnings_date)} · estimated vendor date · not a verified issuer clock</h3>
            <div class="rec-table-wrap" tabindex="0" role="region" aria-label="Receipt-verified earnings rows for ${escapeHtml(group.earnings_date)}">
              <table class="rec-table">
                <caption>Receipt-verified stored rows only. Provisional snapshots are not listed.</caption>
                <thead>
                  <tr>
                    <th scope="col">Ticker</th>
                    <th scope="col">Fiscal period</th>
                    <th scope="col">Estimated date</th>
                    <th scope="col">Vendor hour</th>
                    <th scope="col">EPS estimate</th>
                    <th scope="col">Revenue estimate</th>
                    <th scope="col">Receipt capture</th>
                    <th scope="col">Vendor basis</th>
                  </tr>
                </thead>
                <tbody>${body}</tbody>
              </table>
            </div>
            <div class="rec-cards">${cards}</div>
          </section>`;
        })
        .join("")
    : `<p class="rec-empty" role="status">No receipt-verified rows match this filter. Empty stays empty. ${UNKNOWN} stays ${UNKNOWN}.</p>`;

  return `<section class="rec-root" data-rec-status="${escapeHtml(classified.status)}" data-rec-version="${EARNINGS_CALENDAR_VERSION}" data-rec-visible="${visible.length}">
    <header class="rec-header">
      <p class="rec-kicker">CIO Brain · read-only research</p>
      <h2 id="researchEarningsCalendarHeading" tabindex="-1">${EARNINGS_CALENDAR_HEADING}</h2>
      <p class="rec-lead">Stored receipt-verified consensus rows grouped by estimated vendor earnings date. These dates are calendar estimates, not verified issuer release clocks.</p>
      <p class="rec-banner" role="status">${
        classified.status === "partial"
          ? "Partial stored calendar. Missing fields stay Unknown."
          : "Receipt-verified rows only. Provisional snapshots stay aggregate counts."
      }</p>
    </header>
    <dl class="rec-kpis">
      ${kpi("Receipt-verified snapshots", displayCount(counts.receipt_verified), "Historical stored verified total")}
      ${kpi("Upcoming unique identities", displayCount(counts.upcoming_unique), "Newest receipt-verified upcoming rows")}
      ${kpi("Provisional snapshots", displayCount(counts.provisional), "Aggregate only; not shown as rows")}
      ${kpi("Malformed snapshots", displayCount(counts.malformed), "Excluded from this calendar")}
      ${kpi("Total snapshots", displayCount(counts.total_snapshots), "Historical stored snapshot total")}
      ${kpi("Events", displayCount(counts.events), "No event rows on this panel")}
    </dl>
    <dl class="rec-meta">
      <div><dt>As of</dt><dd>${escapeHtml(displayStamp(classified.as_of))}</dd></div>
      <div><dt>Capture</dt><dd>${escapeHtml(displayStamp(classified.capture_at))}</dd></div>
      <div><dt>Ledger SHA-256</dt><dd>${escapeHtml(displayStamp(classified.ledger_sha256))}</dd></div>
    </dl>
    <form class="rec-filters" data-rec-filters="true">
      <label for="recTickerFilter">Ticker filter
        <input id="recTickerFilter" name="ticker" type="search" autocomplete="off" spellcheck="false" value="${escapeHtml(state.ticker)}" />
      </label>
      <label for="recDateFrom">Estimated date from
        <input id="recDateFrom" name="dateFrom" type="date" value="${escapeHtml(state.dateFrom)}" />
      </label>
      <label for="recDateTo">Estimated date to
        <input id="recDateTo" name="dateTo" type="date" value="${escapeHtml(state.dateTo)}" />
      </label>
      <div class="rec-filter-actions">
        <button type="submit">Apply filters</button>
        <button type="button" data-rec-reset="true">Reset filters</button>
        <button type="button" data-rec-retry="true">Reload stored calendar</button>
        <button type="button" data-rec-return="true">Return to previous section</button>
      </div>
    </form>
    <p class="rec-live" role="status" aria-live="polite">${visible.length} receipt-verified row${visible.length === 1 ? "" : "s"} visible.</p>
    ${groupHtml}
    <p class="rec-limits">Research-only. No orders, holdings, events, returns, alerts, alpha, qualification, or promotion. Vendor hour and estimated date stay separate from receipt capture.</p>
  </section>`;
}

export function bindEarningsCalendar(host, handlers = {}) {
  if (!host) return null;
  const form = host.querySelector("[data-rec-filters]");
  form?.addEventListener("submit", (event) => {
    event.preventDefault();
    handlers.onFilter?.({
      ticker: host.querySelector("#recTickerFilter")?.value || "",
      dateFrom: host.querySelector("#recDateFrom")?.value || "",
      dateTo: host.querySelector("#recDateTo")?.value || "",
    });
  });
  host.querySelector("[data-rec-reset]")?.addEventListener("click", () => handlers.onReset?.());
  host.querySelector("[data-rec-retry]")?.addEventListener("click", () => handlers.onRetry?.());
  host.querySelector("[data-rec-return]")?.addEventListener("click", () => handlers.onReturn?.());
  host.querySelector("#recTickerFilter")?.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      form?.requestSubmit();
    }
  });
  return host;
}

export function createEarningsCalendarSession({ fetchJson } = {}) {
  let generation = 0;
  let abort = null;
  let classified = classifyEarningsCalendarPayload(null);
  let uiState = defaultEarningsCalendarUiState(classified);

  async function load() {
    const token = ++generation;
    abort?.abort();
    abort = typeof AbortController === "function" ? new AbortController() : null;
    try {
      const payload = await fetchJson(EARNINGS_CALENDAR_PATH, abort ? { signal: abort.signal } : {});
      if (token !== generation) return { stale: true, classified, uiState };
      classified = classifyEarningsCalendarPayload(payload);
      uiState = defaultEarningsCalendarUiState(classified);
      return { stale: false, classified, uiState };
    } catch (error) {
      if (token !== generation || error?.name === "AbortError") {
        return { stale: true, classified, uiState };
      }
      classified = fail("unavailable", { status: "unavailable" });
      uiState = defaultEarningsCalendarUiState(classified);
      return { stale: false, classified, uiState };
    }
  }

  return {
    load,
    getClassified: () => classified,
    getUiState: () => uiState,
    setUiState: (next) => {
      uiState = { ...uiState, ...next };
      return uiState;
    },
    resetUiState: () => {
      uiState = defaultEarningsCalendarUiState(classified);
      return uiState;
    },
    html: () => earningsCalendarHtml(classified, uiState),
  };
}
