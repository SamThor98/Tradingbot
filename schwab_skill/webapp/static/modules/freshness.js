/**
 * Provenance + freshness helpers for live UI surfaces.
 *
 * Every KPI, badge, and ribbon must answer three questions:
 *   1. Where did this number come from? (endpoint or source label)
 *   2. As of when? (`as_of` ISO timestamp from the API payload)
 *   3. Is it stale? (older than the surface's freshness budget)
 *
 * This module centralises that contract so panels stop re-implementing it
 * inline with subtly different rules and colours.
 */

import { safeText, timeAgo } from "./format.js";
import { humanizeApiSource } from "./humanize.js";

/** Default freshness budgets (in seconds) keyed by logical surface name.
 *  Override per-call by passing an explicit `budgetSec`. */
export const FRESHNESS_BUDGETS_SEC = {
  health_ribbon: 90,
  decision_dashboard: 600,
  scan_results: 3600,
  portfolio: 300,
  pending_queue: 60,
  performance: 1800,
  calibration: 86400,
  status_details: 120,
  intel: 300,
};

/** Three-state freshness verdict. `unknown` means we have no timestamp. */
export const FRESHNESS_FRESH = "fresh";
export const FRESHNESS_STALE = "stale";
export const FRESHNESS_UNKNOWN = "unknown";

/**
 * Classify a timestamp against a budget.
 * @param {string|null|undefined} iso
 * @param {number} budgetSec
 * @returns {{ state: string, ageSec: number|null }}
 */
export function classifyFreshness(iso, budgetSec) {
  if (!iso) return { state: FRESHNESS_UNKNOWN, ageSec: null };
  const ts = Date.parse(iso);
  if (!Number.isFinite(ts)) return { state: FRESHNESS_UNKNOWN, ageSec: null };
  const ageSec = Math.max(0, Math.floor((Date.now() - ts) / 1000));
  const budget = Number.isFinite(budgetSec) && budgetSec > 0 ? budgetSec : 60;
  return {
    state: ageSec > budget ? FRESHNESS_STALE : FRESHNESS_FRESH,
    ageSec,
  };
}

/**
 * Build a short human label like "12s ago • api/status" or
 * "2h ago — refreshing" suitable for putting under a KPI value.
 *
 * @param {object} opts
 * @param {string|null} opts.asOf       ISO timestamp (or null)
 * @param {string} opts.source          Endpoint or short label, e.g. "/api/status"
 * @param {number} [opts.budgetSec]     Freshness budget; if omitted, uses surface key.
 * @param {string} [opts.surface]       Logical surface name (key into FRESHNESS_BUDGETS_SEC).
 * @param {boolean} [opts.refreshing]   When true, append " — refreshing".
 * @param {string} [opts.unavailable]   Override label when no timestamp exists. Default "no data".
 */
export function freshnessLabel({
  asOf = null,
  source = "",
  budgetSec,
  surface = "",
  refreshing = false,
  unavailable = "no data",
  clock: clockArg = "",
} = {}) {
  const budget =
    Number.isFinite(budgetSec) && budgetSec > 0
      ? budgetSec
      : FRESHNESS_BUDGETS_SEC[surface] || 60;
  const cls = classifyForClock(asOf, budget, clockFor({ clock: clockArg, surface, source }));
  const src = humanizeApiSource(safeText(source).trim());
  if (cls.state === FRESHNESS_UNKNOWN) {
    const tail = src ? ` · ${src}` : "";
    return `${unavailable}${tail}`;
  }
  const clock = clockFor({ clock: clockArg, surface, source });
  const ageStr = `${CLOCK_PREFIX[clock]} ${timeAgo(asOf)}`.trim();
  const stale =
    cls.state === FRESHNESS_STALE ? " · stale" : clock === "market_observed_at" && !cls.live ? " · market closed" : "";
  const refreshStr = refreshing ? " — refreshing" : "";
  const tail = src && !(clock === "scan_completed_at" && /scan/i.test(src)) ? ` · ${src}` : "";
  return `${ageStr}${stale}${refreshStr}${tail}`;
}

/**
 * Apply a provenance label + state attribute to a DOM element.
 *
 * The element is expected to be a small "<small>" or "<span>" sibling of a
 * KPI value. We set `data-freshness="fresh|stale|unknown"` so CSS can colour
 * the label without each panel reinventing the colour palette.
 *
 * @param {HTMLElement|null} el
 * @param {object} opts  Same shape as `freshnessLabel`.
 */
function isDataOpsSurface(el) {
  return Boolean(
    el?.closest?.("#dataStreamsHealth, #researchSourceCoverageSection, #platformRefreshSection"),
  );
}

export function applyFreshness(el, opts = {}) {
  if (!el) return;
  if (!isDataOpsSurface(el)) {
    el.textContent = "";
    el.hidden = true;
    el.removeAttribute("title");
    return;
  }
  const budget =
    Number.isFinite(opts.budgetSec) && opts.budgetSec > 0
      ? opts.budgetSec
      : FRESHNESS_BUDGETS_SEC[opts.surface] || 60;
  const clock = clockFor(opts);
  const cls = classifyForClock(opts.asOf, budget, clock);
  el.textContent = freshnessLabel(opts);
  el.setAttribute("data-freshness", cls.state);
  el.setAttribute("data-clock", clock);
  el.setAttribute(
    "title",
    [
      opts.source ? `Source: ${humanizeApiSource(opts.source)}` : "",
      `${CLOCK_LABELS[clock]}: ${cls.ageSec === null ? "unknown" : opts.asOf}`,
      `Budget: ${budget}s`,
      `State: ${cls.state}`,
    ]
      .filter(Boolean)
      .join("\n"),
  );
}

/**
 * Mark a value element as "unavailable" when an upstream call failed or
 * returned no usable data. Centralises the "—" treatment so panels stop
 * silently rendering 0 or stale prior values.
 *
 * @param {HTMLElement|null} el
 * @param {string} reason A short reason that goes into the `title` tooltip.
 */
export function markUnavailable(el, reason = "") {
  if (!el) return;
  void reason;
  el.textContent = "";
  el.setAttribute("data-unavailable", "true");
  el.removeAttribute("title");
}

/**
 * Clear any prior "unavailable" treatment when a fresh value is about to be
 * written into the element.
 */
export function clearUnavailable(el) {
  if (!el) return;
  el.removeAttribute("data-unavailable");
  el.removeAttribute("title");
}

/** ISO timestamp from an API field. Page-fetch time is never a substitute. */
export function isoFromPayload(raw) {
  if (typeof raw !== "string" || !raw.trim()) return null;
  const ms = Date.parse(raw);
  if (!Number.isFinite(ms)) return null;
  return new Date(ms).toISOString();
}

/** Scan as-of: finished_at, then last_scan.at. */
export function scanAsOfFrom(payload) {
  if (!payload || typeof payload !== "object") return null;
  const lastScan = payload.last_scan && typeof payload.last_scan === "object" ? payload.last_scan : null;
  return isoFromPayload(payload.finished_at) || isoFromPayload(payload.at) || isoFromPayload(lastScan && lastScan.at);
}

/** Newest pending-row updated_at, else created_at. Empty queue has no as-of. */
export function pendingAsOfFrom(rows) {
  let bestMs = -Infinity;
  let best = null;
  for (const row of Array.isArray(rows) ? rows : []) {
    const raw = row && (row.updated_at || row.created_at);
    const ms = Date.parse(typeof raw === "string" ? raw : "");
    if (Number.isFinite(ms) && ms >= bestMs) {
      bestMs = ms;
      best = new Date(ms).toISOString();
    }
  }
  return best;
}

/** Operator badge labels. The kind string comes from the API `provenance` object. */
export const PROVENANCE_LABELS = Object.freeze({
  live: "Live",
  delayed: "Delayed",
  cached: "Cached",
  paper: "Paper",
  backtest: "Backtest",
  synthetic: "Synthetic",
  example: "Example",
  computed: "Computed",
  llm: "AI-generated",
  vendor: "Vendor",
  manual: "Manual",
  missing: "Missing",
});

/**
 * Read an API `provenance` object. Returns null when the kind is absent, so
 * the UI does not invent a Live badge.
 * @param {object|null|undefined} provenance
 */
export function readProvenance(provenance) {
  if (!provenance || typeof provenance !== "object") return null;
  let kind = String(provenance.kind || "").trim().toLowerCase();
  if (!Object.prototype.hasOwnProperty.call(PROVENANCE_LABELS, kind)) return null;
  const asOf = isoFromPayload(provenance.as_of);
  if (kind === "live" && !asOf) {
    kind = "missing";
  }
  const budgetRaw = Number(provenance.stale_after_sec);
  const budgetSec = Number.isFinite(budgetRaw) && budgetRaw > 0 ? budgetRaw : null;
  const serverStale = provenance.stale === true || provenance.is_stale === true;
  const basis = provenanceBasis(provenance);
  const notes = provenance.notes && typeof provenance.notes === "object" ? provenance.notes : {};
  let stale = serverStale;
  let state = serverStale ? FRESHNESS_STALE : asOf ? FRESHNESS_FRESH : FRESHNESS_UNKNOWN;
  let reason = "";
  let sourceAt = asOf;
  if (basis === "daily_bar") {
    sourceAt = sessionDate(provenance.bar_date || notes.regime_cutoff || provenance.as_of);
    const bar = dailyBarFreshness(sourceAt);
    state = bar.state;
    reason = bar.reason;
    stale = bar.state !== FRESHNESS_FRESH;
    if (kind === "live") kind = sourceAt ? "delayed" : "missing";
  } else if (basis === "quote" && asOf) {
    const quote = quoteFreshness(asOf);
    state = serverStale ? FRESHNESS_STALE : quote.state;
    reason = quote.reason;
    stale = state !== FRESHNESS_FRESH;
    if (kind === "live" && (stale || !quote.live)) kind = quote.state === FRESHNESS_UNKNOWN ? "missing" : "delayed";
  } else {
    if (!stale && asOf && budgetSec) {
      stale = classifyFreshness(asOf, budgetSec).state === FRESHNESS_STALE;
      if (stale) state = FRESHNESS_STALE;
    }
    if (kind === "live" && stale) kind = "delayed";
  }
  const fetchedAt = isoFromPayload(provenance.fetched_at);
  return {
    kind,
    label: kind === "missing" && !asOf ? "Unknown" : PROVENANCE_LABELS[kind],
    asOf,
    sourceAt,
    basis,
    clock: basis === "daily_bar" ? "market_cutoff" : basis === "quote" ? "market_observed_at" : clockFor({ source: provenance.source }),
    state,
    reason,
    fetchedAt,
    source: safeText(provenance.source || ""),
    note: safeText(provenance.note || provenance.stale_reason || ""),
    fallback: safeText(provenance.fallback || ""),
    stale,
    budgetSec,
  };
}

/**
 * Paint a provenance badge and a stale warning from backend fields.
 * @param {HTMLElement|null} el
 * @param {object|null|undefined} provenance
 */
const paintedProvenance = new WeakMap();

/** The provenance object last painted on ``el``. */
export function provenanceOf(el) {
  return el ? paintedProvenance.get(el) || null : null;
}

/** Detail lines shown when a provenance badge is expanded. */
export function provenanceDetails(prov) {
  if (!prov) return [];
  const bits = [`${CLOCK_LABELS[prov.clock] || CLOCK_LABELS.source_at}: ${prov.sourceAt || "unknown"}`];
  if (prov.fetchedAt && prov.fetchedAt !== prov.asOf) bits.push(`Payload built: ${prov.fetchedAt}`);
  if (prov.reason) bits.push(prov.reason);
  if (prov.source) bits.push(prov.source);
  if (prov.fallback) bits.push(`fallback: ${prov.fallback}`);
  if (prov.note) bits.push(prov.note);
  return bits;
}

/** Lead sentence for a stale warning. Only cites the budget when it was exceeded. */
export function staleLead(prov) {
  if (prov.reason && /behind|older|predates/.test(prov.reason)) return prov.reason;
  const when = prov.asOf ? `Data as of ${prov.asOf}` : "This panel";
  const overBudget =
    Boolean(prov.asOf && prov.budgetSec) && classifyFreshness(prov.asOf, prov.budgetSec).state === FRESHNESS_STALE;
  return `${when}${overBudget ? ` is older than ${prov.budgetSec}s` : " is marked stale"}.`;
}

let provenanceSeq = 0;

/** Make a provenance badge a keyboard-operable disclosure for its details. */
export function wireProvenanceDisclosure(badge, details, { open = false } = {}) {
  if (!badge || !details) return;
  const id = details.id || `provenanceDetails${(provenanceSeq += 1)}`;
  details.id = id;
  details.className = "provenance-details";
  const nestedInControl = Boolean(
    badge.closest?.("button, a[href], [role='button'], [role='link']") &&
      badge.closest("button, a[href], [role='button'], [role='link']") !== badge,
  );
  if (nestedInControl) {
    details.hidden = false;
    return;
  }
  badge.setAttribute("role", "button");
  badge.setAttribute("tabindex", "0");
  badge.setAttribute("aria-controls", id);
  badge.setAttribute("aria-describedby", id);
  const label = String(badge.textContent || "").replace(/\s+/g, " ").trim();
  badge.setAttribute("aria-label", `Provenance: ${label}`);
  const setOpen = (next) => {
    details.hidden = !next;
    badge.setAttribute("aria-expanded", next ? "true" : "false");
  };
  setOpen(open);
  if (typeof badge.addEventListener !== "function") return;
  const toggle = () => setOpen(details.hidden);
  badge.addEventListener("click", (event) => {
    event.stopPropagation();
    toggle();
  });
  badge.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      event.stopPropagation();
      toggle();
    } else if (event.key === "Escape" && !details.hidden) {
      event.stopPropagation();
      setOpen(false);
    }
  });
}

export function applyProvenance(el, provenance) {
  if (!el) return;
  paintedProvenance.set(el, provenance || null);
  if (!isDataOpsSurface(el)) {
    el.textContent = "";
    el.hidden = true;
    return;
  }
  const prov = readProvenance(provenance);
  if (!prov) {
    el.textContent = "";
    el.hidden = true;
    return;
  }
  el.hidden = false;
  const prior = typeof el.querySelector === "function" ? el.querySelector(".provenance-badge") : null;
  const wasOpen = prior?.getAttribute("aria-expanded") === "true";
  const hadFocus = Boolean(prior) && document.activeElement === prior;
  const badge = document.createElement("span");
  badge.className = `provenance-badge provenance-badge--${prov.kind}`;
  badge.textContent = prov.label;
  const bits = provenanceDetails(prov);
  badge.title = bits.join("\n");
  el.replaceChildren(badge);
  if (prov.stale) {
    const warn = document.createElement("p");
    warn.className = "stale-data-warning";
    warn.setAttribute("role", "status");
    const lead = staleLead(prov);
    warn.textContent = prov.note ? `${lead} ${prov.note}` : lead;
    el.appendChild(warn);
  } else if (prov.basis === "daily_bar") {
    const line = document.createElement("small");
    line.className = "muted";
    line.setAttribute("data-freshness", prov.state);
    line.textContent = ` ${observationLabel(dailyBarObservation(prov.sourceAt))}`;
    el.appendChild(line);
  }
  const details = document.createElement("span");
  details.textContent = bits.join("\n");
  wireProvenanceDisclosure(badge, details, { open: wasOpen });
  el.appendChild(details);
  if (hadFocus && typeof badge.focus === "function") badge.focus({ preventScroll: true });
  el.dataset.provenanceKind = prov.kind;
  el.dataset.freshness = prov.state;
  el.dataset.clock = prov.clock;
  el.dataset.sourceAt = prov.sourceAt || "";
  el.dataset.basis = prov.basis;
}

/* ---------------------------------------------------------------------------
 * Clock vocabulary. Mirrors core/providers/market_provider.py.
 * ------------------------------------------------------------------------- */

export const CLOCK_NAMES = Object.freeze([
  "market_observed_at",
  "last_completed_bar",
  "provider_retrieved_at",
  "scan_completed_at",
  "calculated_at",
  "snapshot_generated_at",
  "requested_at",
]);

export const CLOCK_LABELS = Object.freeze({
  market_observed_at: "Market observation",
  market_cutoff: "Market-data cutoff",
  last_completed_bar: "Last completed bar",
  provider_retrieved_at: "Provider retrieval",
  scan_completed_at: "Scan completed",
  calculated_at: "Calculated",
  snapshot_generated_at: "Snapshot generated",
  requested_at: "Requested",
  recorded_at: "Recorded",
  source_at: "Source time",
});

const CLOCK_PREFIX = Object.freeze({
  market_observed_at: "quote",
  market_cutoff: "bars",
  last_completed_bar: "bars",
  provider_retrieved_at: "fetched",
  scan_completed_at: "scan",
  calculated_at: "calculated",
  snapshot_generated_at: "snapshot",
  requested_at: "requested",
  recorded_at: "recorded",
  source_at: "",
});

const SURFACE_CLOCKS = Object.freeze({
  scan_results: "scan_completed_at",
  portfolio: "market_observed_at",
  intel: "calculated_at",
  pending_queue: "recorded_at",
  status_details: "snapshot_generated_at",
  decision_dashboard: "snapshot_generated_at",
  performance: "calculated_at",
  calibration: "snapshot_generated_at",
  health_ribbon: "calculated_at",
});

/** Which clock a freshness label describes. */
export function clockFor({ clock = "", surface = "", source = "" } = {}) {
  if (clock && CLOCK_LABELS[clock]) return clock;
  const src = String(source || "").toLowerCase();
  if (src.includes("quote")) return "market_observed_at";
  if (src === "last_scan" || src === "last scan" || src.startsWith("/api/scan")) return "scan_completed_at";
  if (src === "validation run") return "snapshot_generated_at";
  if (src === "/api/public-config") return "requested_at";
  if (src === "position intel") return "calculated_at";
  if (src.includes("account positions")) return "market_observed_at";
  return SURFACE_CLOCKS[surface] || "source_at";
}

function classifyForClock(asOf, budget, clock) {
  if (clock === "market_observed_at") {
    const quote = quoteFreshness(asOf);
    return { state: quote.state, ageSec: quote.ageSec, live: quote.live };
  }
  return classifyFreshness(asOf, budget);
}

function provenanceBasis(provenance) {
  const explicit = String(provenance.basis || provenance.notes?.basis || "");
  if (explicit) return explicit;
  const kind = String(provenance.kind || "").toLowerCase();
  const src = String(provenance.source || "").toLowerCase();
  if (kind === "live" || src.includes("quote")) return "quote";
  return "clock";
}

export const QUOTE_BUDGET_SEC = 600;
const QUOTE_CLOSE_SLACK_SEC = 1800;
const FUTURE_SLACK_SEC = 300;
const DAY_MS = 86_400_000;
const ADHOC_CLOSURES = new Set(["2012-10-29", "2012-10-30", "2018-12-05", "2025-01-09"]);
const holidayCache = new Map();

function dayKey(ms) {
  return new Date(ms).toISOString().slice(0, 10);
}

function dayMs(key) {
  return Date.parse(`${key}T00:00:00Z`);
}

function ymd(y, m, d) {
  return Date.UTC(y, m - 1, d);
}

function weekday(ms) {
  return (new Date(ms).getUTCDay() + 6) % 7;
}

function observed(ms) {
  const wd = weekday(ms);
  if (wd === 5) return ms - DAY_MS;
  if (wd === 6) return ms + DAY_MS;
  return ms;
}

function nthWeekday(y, m, wd, n) {
  const first = ymd(y, m, 1);
  return first + (((wd - weekday(first) + 7) % 7) + 7 * (n - 1)) * DAY_MS;
}

function lastWeekday(y, m, wd) {
  const last = ymd(y, m + 1, 1) - DAY_MS;
  return last - ((weekday(last) - wd + 7) % 7) * DAY_MS;
}

function easter(y) {
  const a = y % 19, b = Math.floor(y / 100), c = y % 100;
  const d = Math.floor(b / 4), e = b % 4;
  const f = Math.floor((b + 8) / 25);
  const g = Math.floor((b - f + 1) / 3);
  const h = (19 * a + b - d - g + 15) % 30;
  const i = Math.floor(c / 4), k = c % 4;
  const l = (32 + 2 * e + 2 * i - h - k) % 7;
  const m = Math.floor((a + 11 * h + 22 * l) / 451);
  const month = Math.floor((h + l - 7 * m + 114) / 31);
  const day = ((h + l - 7 * m + 114) % 31) + 1;
  return ymd(y, month, day);
}

export function nyseHolidays(year) {
  if (holidayCache.has(year)) return holidayCache.get(year);
  const days = [
    nthWeekday(year, 1, 0, 3),
    nthWeekday(year, 2, 0, 3),
    easter(year) - 2 * DAY_MS,
    lastWeekday(year, 5, 0),
    observed(ymd(year, 7, 4)),
    nthWeekday(year, 9, 0, 1),
    nthWeekday(year, 11, 3, 4),
    observed(ymd(year, 12, 25)),
  ];
  const newYear = ymd(year, 1, 1);
  if (weekday(newYear) !== 5) days.push(observed(newYear));
  if (year >= 2022) days.push(observed(ymd(year, 6, 19)));
  const set = new Set(days.map(dayKey));
  for (const key of ADHOC_CLOSURES) if (key.startsWith(`${year}-`)) set.add(key);
  holidayCache.set(year, set);
  return set;
}

export function isSession(key) {
  const ms = dayMs(key);
  return weekday(ms) < 5 && !nyseHolidays(Number(key.slice(0, 4))).has(key);
}

function closeMinutes(key) {
  const ms = dayMs(key);
  const y = Number(key.slice(0, 4));
  const md = key.slice(5);
  const july4 = weekday(ymd(y, 7, 4));
  const early =
    ms === nthWeekday(y, 11, 3, 4) + DAY_MS ||
    md === "12-24" ||
    (md === "07-03" && july4 >= 1 && july4 <= 4);
  return early ? 13 * 60 : 16 * 60;
}

const ET_FORMAT = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hourCycle: "h23",
});

function etParts(ms) {
  const p = {};
  for (const part of ET_FORMAT.formatToParts(new Date(ms))) p[part.type] = part.value;
  const key = `${p.year}-${p.month}-${p.day}`;
  const minutes = Number(p.hour) * 60 + Number(p.minute);
  return { key, minutes, seconds: Number(p.second) };
}

/** UTC milliseconds of the NYSE close on a session date. */
export function sessionCloseMs(key) {
  const wall = dayMs(key) + closeMinutes(key) * 60_000;
  let guess = wall + 5 * 3_600_000;
  for (let i = 0; i < 2; i += 1) {
    const et = etParts(guess);
    const shown = dayMs(et.key) + et.minutes * 60_000;
    guess += wall - shown;
  }
  return guess;
}

export function previousSession(key) {
  let ms = dayMs(key) - DAY_MS;
  while (!isSession(dayKey(ms))) ms -= DAY_MS;
  return dayKey(ms);
}

export function lastCompletedSession(now = Date.now()) {
  const et = etParts(now);
  if (isSession(et.key) && et.minutes >= closeMinutes(et.key)) return et.key;
  return previousSession(et.key);
}

export function marketPhase(now = Date.now()) {
  const et = etParts(now);
  if (!isSession(et.key)) return "closed";
  if (et.minutes >= 570 && et.minutes < closeMinutes(et.key)) return "regular";
  if (et.minutes >= 240 && et.minutes < 1200) return "extended";
  return "closed";
}

/** Session date of a daily bar, keeping the bar's own calendar date. */
export function sessionDate(raw) {
  if (typeof raw !== "string") return null;
  const text = raw.trim();
  if (!/^\d{4}-\d{2}-\d{2}/.test(text)) return null;
  const key = text.slice(0, 10);
  const ms = dayMs(key);
  return Number.isFinite(ms) && dayKey(ms) === key ? key : null;
}

/** Instant timestamp. Date-only strings are not instants. */
export function instantFrom(raw) {
  if (typeof raw !== "string" || raw.trim().length <= 10) return null;
  const text = raw.trim();
  const zoned = /(Z|[+-]\d{2}:?\d{2})$/i.test(text) ? text : `${text.replace(" ", "T")}Z`;
  return isoFromPayload(zoned);
}

export function dailyBarFreshness(bar, now = Date.now(), { partialSession = null } = {}) {
  const day = sessionDate(bar);
  const partial = sessionDate(partialSession);
  const expectedSession = lastCompletedSession(now);
  const base = { expectedSession, sessionsBehind: null, marketPhase: marketPhase(now), live: false };
  if (!day) return { ...base, state: FRESHNESS_UNKNOWN, reason: "Daily bar date is unknown." };
  if (!isSession(day)) return { ...base, state: FRESHNESS_UNKNOWN, reason: `${day} is not an NYSE session.` };
  if (day > etParts(now).key) {
    return { ...base, state: FRESHNESS_UNKNOWN, reason: `Daily bar ${day} is in the future.` };
  }
  let behind = 0;
  for (let ms = dayMs(day) + DAY_MS, end = dayMs(expectedSession); ms <= end; ms += DAY_MS) {
    if (isSession(dayKey(ms))) behind += 1;
  }
  if (behind) {
    const noun = behind === 1 ? "session" : "sessions";
    return {
      ...base,
      sessionsBehind: behind,
      state: FRESHNESS_STALE,
      reason: `Daily bar ${day} is ${behind} ${noun} behind the last completed session ${expectedSession}.`,
    };
  }
  const reason = `Daily bar ${day} covers the latest completed session.`;
  return {
    ...base,
    sessionsBehind: 0,
    state: FRESHNESS_FRESH,
    reason: partial ? `Partial session bar ${partial}. ${reason}` : reason,
  };
}

function withPartialNote(verdict, partial) {
  if (!partial || verdict.reason.startsWith("Partial session bar")) return verdict;
  return { ...verdict, reason: `Partial session bar ${partial}. ${verdict.reason}` };
}

export function quoteFreshness(observedAt, now = Date.now(), budgetSec = QUOTE_BUDGET_SEC) {
  const iso = instantFrom(observedAt);
  const phase = marketPhase(now);
  const base = { marketPhase: phase, live: false, ageSec: null };
  if (!iso) return { ...base, state: FRESHNESS_UNKNOWN, reason: "Quote time is unknown." };
  const ts = Date.parse(iso);
  let age = (now - ts) / 1000;
  if (age < -FUTURE_SLACK_SEC) return { ...base, state: FRESHNESS_UNKNOWN, reason: "Quote time is in the future." };
  age = Math.max(0, Math.floor(age));
  const out = { ...base, ageSec: age };
  if (phase !== "closed") {
    return age <= budgetSec
      ? { ...out, state: FRESHNESS_FRESH, live: true, reason: "Quote print is current for this session." }
      : { ...out, state: FRESHNESS_STALE, reason: `Quote print is older than ${budgetSec}s during the session.` };
  }
  const session = lastCompletedSession(now);
  if (ts >= sessionCloseMs(session) - QUOTE_CLOSE_SLACK_SEC * 1000) {
    return { ...out, state: FRESHNESS_FRESH, reason: `Market closed. Quote is from the ${session} session.` };
  }
  return { ...out, state: FRESHNESS_STALE, reason: `Quote print predates the ${session} close.` };
}

export function buildClocks(values = {}) {
  const clocks = {};
  for (const name of CLOCK_NAMES) {
    clocks[name] = name === "last_completed_bar" ? sessionDate(values[name]) : instantFrom(values[name]);
  }
  return clocks;
}

export function dailyBarObservation(bar, { name = "daily_bar", source = "", capturedAt = null, now = Date.now() } = {}) {
  const day = sessionDate(bar);
  let barComplete = null;
  let lastCompletedBar = null;
  let marketObservedAt = null;
  if (day) {
    const captured = instantFrom(capturedAt);
    const close = sessionCloseMs(day);
    barComplete = (captured ? Date.parse(captured) : now) >= close;
    lastCompletedBar = barComplete ? day : previousSession(day);
    marketObservedAt = barComplete ? new Date(close).toISOString() : null;
  }
  const verdict =
    barComplete === false
      ? dailyBarFreshness(lastCompletedBar, now, { partialSession: day })
      : dailyBarFreshness(day, now);
  return {
    name,
    basis: "daily_bar",
    clock: "market_cutoff",
    sourceAt: day,
    source: source || "unknown",
    ...verdict,
    barComplete,
    lastCompletedBar,
    marketObservedAt,
  };
}

export function quoteObservation(observedAt, { name = "quote", source = "", now = Date.now() } = {}) {
  return {
    name,
    basis: "quote",
    clock: "market_observed_at",
    sourceAt: instantFrom(observedAt),
    source: source || "unknown",
    ...quoteFreshness(observedAt, now),
  };
}

export function clockObservation(clock, stamp, { name = clock, source = "", budgetSec = null, now = Date.now() } = {}) {
  const iso = instantFrom(stamp);
  const base = { name, basis: "clock", clock, sourceAt: iso, source: source || "unknown", live: false };
  if (!iso) return { ...base, state: FRESHNESS_UNKNOWN, ageSec: null, reason: `${CLOCK_LABELS[clock]} is unknown.` };
  const raw = (now - Date.parse(iso)) / 1000;
  if (raw < -FUTURE_SLACK_SEC) {
    return { ...base, state: FRESHNESS_UNKNOWN, ageSec: null, reason: "Timestamp is in the future." };
  }
  const ageSec = Math.max(0, Math.floor(raw));
  if (budgetSec && ageSec > budgetSec) {
    return { ...base, state: FRESHNESS_STALE, ageSec, reason: `${CLOCK_LABELS[clock]} is older than ${budgetSec}s.` };
  }
  return { ...base, state: FRESHNESS_FRESH, ageSec, reason: `${CLOCK_LABELS[clock]} recorded.` };
}

function ageText(sec) {
  if (sec < 60) return `${sec}s ago`;
  if (sec < 3600) return `${Math.floor(sec / 60)}m ago`;
  if (sec < 86400) return `${Math.floor(sec / 3600)}h ago`;
  return `${Math.floor(sec / 86400)}d ago`;
}

/** One shared wording for every financial observation. */
export function observationLabel(obs) {
  if (!obs) return "Source time unknown";
  const label = CLOCK_LABELS[obs.clock] || CLOCK_LABELS.source_at;
  if (!obs.sourceAt) return `${obs.clock === "recorded_at" ? "Record time" : label} unknown`;
  if (obs.basis === "daily_bar") {
    const partial = obs.barComplete === false ? " (partial session)" : "";
    const tail =
      obs.state === FRESHNESS_STALE
        ? ` · stale, ${obs.sessionsBehind} session${obs.sessionsBehind === 1 ? "" : "s"} behind`
        : obs.state === FRESHNESS_UNKNOWN
          ? " · freshness unknown"
          : "";
    return `${label} ${obs.sourceAt}${partial}${tail}`;
  }
  const when = Number.isFinite(obs.ageSec) ? ageText(obs.ageSec) : obs.sourceAt;
  if (obs.basis === "quote") {
    if (obs.live) return `Live quote ${when}`;
    if (obs.state === FRESHNESS_STALE) return `Quote ${when} · stale`;
    if (obs.state === FRESHNESS_UNKNOWN) return `Quote ${when} · freshness unknown`;
    return `Last quote ${when} · market closed`;
  }
  const tail = obs.state === FRESHNESS_STALE ? " · stale" : obs.state === FRESHNESS_UNKNOWN ? " · freshness unknown" : "";
  return `${label} ${when}${tail}`;
}

export function applyObservation(el, obs, { prefix = "" } = {}) {
  if (!el) return;
  el.textContent = `${prefix}${observationLabel(obs)}`;
  el.setAttribute("data-freshness", obs?.state || FRESHNESS_UNKNOWN);
  el.setAttribute("data-clock", obs?.clock || "source_at");
  el.setAttribute(
    "title",
    [
      `${CLOCK_LABELS[obs?.clock] || CLOCK_LABELS.source_at}: ${obs?.sourceAt || "unknown"}`,
      obs?.source ? `Source: ${obs.source}` : "",
      obs?.reason || "",
    ]
      .filter(Boolean)
      .join("\n"),
  );
}

/** Re-evaluate a backend timeline observation against the current clock. */
export function readObservation(row, now = Date.now()) {
  if (!row || typeof row !== "object") return null;
  const opts = { name: row.name, source: row.source, now };
  if (row.basis === "daily_bar") {
    const obs = dailyBarObservation(row.source_at, opts);
    if (row.cutoff && typeof row.cutoff.bar_complete === "boolean") {
      obs.barComplete = row.cutoff.bar_complete;
      obs.lastCompletedBar = sessionDate(row.cutoff.last_completed_bar);
      obs.marketObservedAt = instantFrom(row.cutoff.market_observed_at);
      if (obs.barComplete === false) {
        const verdict = withPartialNote(dailyBarFreshness(obs.lastCompletedBar, now), obs.sourceAt);
        Object.assign(obs, verdict);
      }
    }
    if (!obs.sourceAt && row.reason) obs.reason = String(row.reason);
    return obs;
  }
  if (row.basis === "quote") return quoteObservation(row.source_at, opts);
  const clock = CLOCK_LABELS[row.clock] ? row.clock : "source_at";
  const budgetSec = clock === "scan_completed_at" ? FRESHNESS_BUDGETS_SEC.scan_results : null;
  return clockObservation(clock, row.source_at, { ...opts, budgetSec });
}

export function readTimeline(timeline, now = Date.now()) {
  if (!timeline || typeof timeline !== "object" || !timeline.observations) return null;
  const observations = {};
  for (const [key, row] of Object.entries(timeline.observations)) {
    const obs = readObservation(row, now);
    if (obs) observations[key] = obs;
  }
  const primary = observations[timeline.primary];
  if (!primary) return null;
  return { primary, observations, clocks: buildClocks(timeline.clocks || {}), state: primary.state };
}

export function clockLines(clocks) {
  const values = buildClocks(clocks || {});
  return CLOCK_NAMES.map((name) => `${CLOCK_LABELS[name]}: ${values[name] || "unknown"}`);
}

/** Intel clocks: calculation time stays separate from the bar and chain inputs. */
export function intelProvenance(meta, now = Date.now()) {
  const m = meta && typeof meta === "object" ? meta : {};
  const s = m.sources && typeof m.sources === "object" ? m.sources : {};
  const provider = Array.isArray(s.providers) && s.providers.length ? s.providers.join(", ") : "unknown";
  const budget = Number(m.cache_ttl_sec) > 0 ? Number(m.cache_ttl_sec) : FRESHNESS_BUDGETS_SEC.intel;
  const calculated = clockObservation("calculated_at", m.computed_at, { name: "intel", budgetSec: budget, now });
  const bars = dailyBarObservation(s.history_as_of, {
    name: "history",
    source: provider,
    capturedAt: s.history_fetched_at || m.computed_at,
    now,
  });
  const chain = quoteObservation(s.chain_as_of, { name: "chain", source: "option chain", now });
  const clocks = buildClocks({
    market_observed_at: chain.sourceAt || bars.marketObservedAt,
    last_completed_bar: bars.lastCompletedBar,
    provider_retrieved_at: s.history_fetched_at || s.chain_fetched_at || s.account_fetched_at,
    calculated_at: m.computed_at,
  });
  return { calculated, bars, chain, clocks };
}

const REGIME_CUTOFF_KEYS = ["regime_market_cutoff", "spy_bar_date", "spy_last_bar_date"];

/** Regime cutoff recorded in scan diagnostics, or null. */
export function regimeCutoffFrom(diagnostics) {
  if (!diagnostics || typeof diagnostics !== "object") return null;
  for (const key of REGIME_CUTOFF_KEYS) {
    const day = sessionDate(diagnostics[key]);
    if (day) return day;
  }
  return null;
}
