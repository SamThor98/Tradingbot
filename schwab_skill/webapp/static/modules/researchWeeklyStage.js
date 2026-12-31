/**
 * Weekly stage view: one row per watchlist name, from cached daily bars.
 * Pure HTML plus an event binder. No fetch, no orders.
 *
 * Expected payload schema_id: research_weekly_stage_v1.
 * Missing numbers stay Unknown. An unrecognized payload is never rendered.
 */

import { escapeHtml, htmlText } from "./format.js";

export const WEEKLY_STAGE_PATH = "/api/research-desk/weekly-stage";
export const WEEKLY_STAGE_SCHEMA_ID = "research_weekly_stage_v1";
export const RESEARCH_STAGE_DIGEST_CSS_HREF = "/static/researchStageDigest.css";

export const WEEKLY_STAGE_LABELS = Object.freeze({
  stage2_compatible: "Stage 2-compatible",
  stage4_compatible: "Stage 4-compatible",
  indeterminate: "Indeterminate",
  unknown: "Unknown",
});

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const TICKER_RE = /^[A-Z][A-Z0-9.-]{0,9}$/;

const REASONS = Object.freeze({
  watchlist_empty: "The saved watchlist has no names.",
  watchlist_unavailable: "The saved watchlist could not be read.",
  invalid_as_of: "The as-of date is not a valid YYYY-MM-DD date.",
  as_of_in_future: "The as-of date is in the future.",
  invalid_ticker: "One of the requested tickers is not valid.",
  ticker_cap_exceeded: "Too many tickers were requested.",
  invalid_scope: "The local bar cache folder is missing or not usable.",
  compact_eod_missing: "The local bar cache has no daily price folder.",
  benchmark_unavailable: "SPY is missing from the local bar cache, so week ends cannot be checked.",
  benchmark_week_gap: "SPY is missing a completed week end in the local bar cache.",
  cache_behind_as_of: "The local bar cache does not reach the last completed week for this date.",
  no_measured_names: "None of these names has 34 completed weeks in the local bar cache.",
  price_file_missing: "Not in the local bar cache",
  price_file_unreadable: "Cached price file could not be read",
  price_file_ambiguous: "More than one cached price file",
  price_unavailable_on_or_before_cutoff: "No cached bars on or before this date",
  price_jump_flagged: "Held back: unexplained price jump in the cache",
  price_jump_list_unreadable: "The cache's price-jump list could not be read, so no names were scored.",
  history_too_short: "Fewer than 34 weeks of history",
  missing_week_close: "A week-end close is missing",
});

export function weeklyStageReason(code) {
  return REASONS[code] || String(code || "Weekly stage is unavailable.");
}

/** Request path, or "" when an input is not exact. Omitted tickers mean the saved watchlist. */
export function weeklyStagePath({ tickers = null, asOf = "" } = {}) {
  const params = [];
  if (tickers !== null) {
    const names = [...new Set(tickers.map((name) => String(name).trim().toUpperCase()))];
    if (!names.length || names.some((name) => !TICKER_RE.test(name))) return "";
    params.push(`tickers=${names.join(",")}`);
  }
  if (asOf) {
    if (!DATE_RE.test(asOf)) return "";
    params.push(`as_of=${asOf}`);
  }
  return params.length ? `${WEEKLY_STAGE_PATH}?${params.join("&")}` : WEEKLY_STAGE_PATH;
}

const finite = (value) => typeof value === "number" && Number.isFinite(value);

function validRow(row) {
  if (!row || typeof row.ticker !== "string" || !Object.hasOwn(WEEKLY_STAGE_LABELS, row.context)) return false;
  const metrics = [row.ma30, row.ma30_slope_pct, row.close_vs_ma30_pct];
  return row.context === "unknown" ? metrics.every((value) => value === null) : metrics.every(finite);
}

/** Accept only a research-only operator payload whose rows agree with their labels. */
export function validWeeklyStage(payload) {
  return Boolean(
    payload &&
      payload.schema_id === WEEKLY_STAGE_SCHEMA_ID &&
      payload.audience === "operator" &&
      payload.research_only === true &&
      payload.promotion === false &&
      payload.signal === false &&
      payload.places_order === false &&
      Array.isArray(payload.rows) &&
      payload.rows.every(validRow),
  );
}

const signedPct = (value) => (finite(value) ? `${value >= 0 ? "+" : ""}${value.toFixed(2)}%` : "Unknown");
const price = (value) => (finite(value) ? value.toFixed(2) : "Unknown");

function rowHtml(row) {
  const note = row.reason ? `<br><small class="rsd-muted">${htmlText(weeklyStageReason(row.reason))}</small>` : "";
  return `<tr data-weekly-stage-row="${escapeHtml(row.ticker)}">
    <th scope="row"><button type="button" class="research-desk-ticker" data-research-ticker="${escapeHtml(row.ticker)}">${htmlText(row.ticker)}</button></th>
    <td><span class="rsd-tag" data-context="${escapeHtml(row.context)}">${WEEKLY_STAGE_LABELS[row.context]}</span>${note}</td>
    <td>${price(row.weekly_close)}</td><td>${price(row.ma30)}</td>
    <td>${signedPct(row.close_vs_ma30_pct)}</td><td>${signedPct(row.ma30_slope_pct)}</td>
  </tr>`;
}

function controlsHtml(ui) {
  const group = ui.group && ui.group.tickers?.length ? ui.group : null;
  const useGroup = Boolean(group && ui.scope === "group");
  return `<form class="rsd-controls" data-weekly-stage-form>
    <label>Names <select data-weekly-stage-scope>
      <option value="saved"${useGroup ? "" : " selected"}>Saved watchlist</option>
      ${group ? `<option value="group"${useGroup ? " selected" : ""}>Group: ${htmlText(group.name)}</option>` : ""}
    </select></label>
    <label class="rsd-field" for="weeklyStageAsOf">As of
    <input id="weeklyStageAsOf" type="text" data-weekly-stage-as-of maxlength="10" autocomplete="off" placeholder="YYYY-MM-DD" value="${escapeHtml(ui.asOf || "")}"></label>
    <button type="submit" class="btn small secondary">Load</button>
    <span class="rsd-muted">Leave the date blank for the latest cached session.</span>
  </form>`;
}

function resultHtml(payload, filter) {
  const counts = payload.context_counts || {};
  const selected = Object.hasOwn(WEEKLY_STAGE_LABELS, filter) ? filter : "all";
  const rows = payload.rows.filter((row) => selected === "all" || row.context === selected);
  const stale = payload.newer_completed_week_missing
    ? `<p class="rsd-warn" role="status">A newer week has finished but is not in the local bar cache yet.</p>`
    : "";
  const jumpList =
    payload.price_jump_list === "missing"
      ? `<p class="rsd-warn" role="status">The cache's price-jump list is missing, so suspect prices were not held back.</p>`
      : "";
  const options = Object.entries(WEEKLY_STAGE_LABELS)
    .map(([key, label]) => `<option value="${key}"${selected === key ? " selected" : ""}>${label} (${Number(counts[key]) || 0})</option>`)
    .join("");
  return `<p>As of <strong>${htmlText(payload.as_of)}</strong>. Week ending <strong>${htmlText(payload.latest_completed_week_close)}</strong>. ${htmlText(payload.measured_count)} of ${htmlText(payload.count)} names measured.</p>
    ${stale}${jumpList}
    <label>Show <select data-weekly-stage-filter><option value="all"${selected === "all" ? " selected" : ""}>All (${payload.rows.length})</option>${options}</select></label>
    <div class="rsd-scroll" role="region" aria-label="Weekly stage by name" tabindex="0"><table>
      <caption>Weekly close against the 30-week average</caption>
      <thead><tr><th scope="col">Ticker</th><th scope="col">Stage context</th><th scope="col">Weekly close</th><th scope="col">30-week average</th><th scope="col">Close vs average</th><th scope="col">Average, 4-week change</th></tr></thead>
      <tbody>${rows.map(rowHtml).join("") || `<tr><td colspan="6">No names in this group.</td></tr>`}</tbody>
    </table></div>`;
}

/** view: { loading, error, payload }. ui: { scope, group, asOf, filter }. */
export function weeklyStageHtml(view = {}, ui = {}) {
  let state = "ready";
  let body = "";
  if (view.loading) {
    state = "loading";
    body = `<p class="rsd-muted" role="status">Reading cached weekly closes…</p>`;
  } else if (view.error) {
    state = "error";
    body = `<p class="rsd-warn" role="status">${htmlText(view.error)}</p>`;
  } else if (!validWeeklyStage(view.payload)) {
    state = "unavailable";
    body = `<p class="rsd-warn" role="status">Weekly stage is unavailable: the response was not recognized.</p>`;
  } else if (!view.payload.rows.length) {
    state = "unavailable";
    const through = view.payload.cache_through ? ` The cache ends ${view.payload.cache_through}.` : "";
    body = `<p class="rsd-warn" role="status">${htmlText(weeklyStageReason(view.payload.reason) + through)}</p>`;
  } else {
    body = resultHtml(view.payload, ui.filter);
  }
  return `<section class="rsd" data-weekly-stage-state="${state}" aria-label="Weekly stage">
    <h3>Weekly stage</h3>
    ${controlsHtml(ui)}
    ${body}
    <p class="rsd-muted">Stage 2-compatible means the close is above a rising 30-week average. Stage 4-compatible means it is below a falling one. Stages 1 and 3 are not told apart. This is not a trade signal.</p>
  </section>`;
}

export function bindWeeklyStage(root, { onLoad, onFilter } = {}) {
  root.querySelector("[data-weekly-stage-form]")?.addEventListener("submit", (event) => {
    event.preventDefault();
    onLoad?.({
      scope: root.querySelector("[data-weekly-stage-scope]")?.value || "saved",
      asOf: root.querySelector("[data-weekly-stage-as-of]")?.value || "",
    });
  });
  root.querySelector("[data-weekly-stage-filter]")?.addEventListener("change", (event) => {
    onFilter?.(event.target.value);
  });
}
