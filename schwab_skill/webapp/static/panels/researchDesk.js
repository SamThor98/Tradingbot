/**
 * Loads Research desk panels from /api/research-desk/*.
 */

import { api } from "../modules/api.js";
import { pinStudyExportPath, fullStudyMatchesSummary } from "../modules/driverStudyExportContract.js";
import { getLightweightChartsProps } from "../modules/chartThemeAdapters.js";
import { htmlText } from "../modules/format.js";
import {
  briefHtml,
  companyHtml,
  earningsHtml,
  edgeDeskResult,
  financingHtml,
  followingHtml,
  guideHtml,
  deskLoadingHtml,
  libraryHtml,
  mapHtml,
  matchesDeskRow,
  notesHtml,
  screenerHtml,
  sectorsDeskEtf,
  sectorsHtml,
  shouldApplyDeskLoad,
  shouldMountCompanyChart,
} from "../modules/researchDesk.js";
import { applyResearchTab } from "../modules/researchTabs.js";
import { captureFocus, restoreFocus } from "../modules/focusKeeper.js";
import {
  DRIVER_STUDIES_CSS_HREF,
  bindDriverStudies,
  driverStudiesHtml,
} from "../modules/driverStudies.js";
import {
  RESEARCH_FOUNDATIONS_CSS_HREF,
  bindResearchFoundations,
  researchFoundationsHtml,
} from "../modules/researchFoundations.js";
import {
  RESEARCH_SOURCE_COVERAGE_CSS_HREF,
  bindResearchSourceCoverage,
  researchSourceCoverageHtml,
} from "../modules/researchSourceCoverage.js";
import {
  MARKET_TERRAIN_CSS_HREF,
  bindMarketTerrain,
  buildMarketTerrainExport,
  marketTerrainHtml,
} from "../modules/marketTerrain.js";
import {
  VALUATION_WORKBOOK_CSS_HREF,
  bindValuationWorkbook,
  createBlankWorkbookSet,
  defaultUiState as defaultValuationUiState,
  downloadWorkbookSet,
  parseWorkbookSetText,
  reduceValuationWorkbook,
  valuationWorkbookHtml,
} from "../modules/valuationWorkbook.js";
import {
  normalizeScreenerConditions,
  screenerAddCondition,
  screenerDefaultValue,
  screenerField,
  screenerMode,
  screenerOperators,
  screenerPresets,
} from "../modules/researchScreener.js";
import {
  EVIDENCE_GET_PATHS,
  RESEARCH_EVIDENCE_AUDIT_CSS_HREF,
  bindResearchEvidenceAuditCards,
  dataRepairReadinessHtml,
  evidenceLoadingHtml,
  evidenceRetryAllowed,
  industryLockedComparisonHtml,
  prospectiveReadinessAuditHtml,
  shouldApplyEvidenceLoad,
  unwrapResearchDeskEvidence,
} from "../modules/researchEvidenceAuditCards.js";
import {
  RESEARCH_WATCHLISTS_CSS_HREF,
  bindResearchWatchlists,
  createWatchlistSession,
  researchWatchlistsHtml,
  watchlistMarketRequest,
} from "../modules/researchWatchlists.js";
import { mountAlphaDigest, mountWeeklyStage } from "./researchStageDigest.js";
import {
  RESEARCH_MACRO_SOURCES_SCHEMA_ID,
  bindResearchMacroSources,
  researchMacroSourcesHtml,
} from "../modules/researchMacroSources.js";
import { loadMacroBrief, mountMacroBrief } from "./researchMacroCanonical.js";
import {
  CACHED_SCREENER_FIXED_AS_OF,
  CACHED_SCREENER_SCHEMA,
  RESEARCH_CACHED_SCREENER_CSS_HREF,
  bindCachedScreener,
  cachedScreenerErrorHtml,
  cachedScreenerLoadingHtml,
  cachedScreenerPath,
  cachedScreenerUnavailableHtml,
  cachedScreenerUpgradeHtml,
  captureCachedScreenerFocus,
  classifyCachedScreenerPayload,
  focusCachedScreenerDetail,
  restoreCachedScreenerFocus,
  restoreCachedScreenerTickerFocus,
  defaultCachedScreenerUi,
  evaluateCachedScreener,
  exportCachedScreener,
  paginateCachedMatches,
  reduceCachedScreenerUi,
  renderCachedScreener,
} from "../modules/researchCachedScreener.js";
import {
  COMPANY_OPERATING_HISTORY_FIXED_AS_OF,
  RESEARCH_COMPANY_OPERATING_HISTORY_CSS_HREF,
  classifyCompanyOperatingHistoryPayload,
  companyOperatingHistoryLoadingHtml,
  companyOperatingHistoryPath,
  companyOperatingHistoryUnavailableHtml,
  companyOperatingHistoryUnsupportedHtml,
  companyOperatingHistoryUpgradeHtml,
  createCompanyDeskLoadGate,
  isReviewedOperatingHistoryTicker,
  researchCompanyOperatingHistoryHtml,
} from "../modules/researchCompanyOperatingHistory.js";
import { RECONCILED_NET_INCOME_AS_OF, mountReconciledNetIncome } from "../modules/researchReconciledNetIncome.js";
import { deskAsOf, withDeskAsOf } from "../modules/deskAsOf.js";
import {
  candidateCompanyHistoryUnsupportedHtml,
  classifyCandidateCompanyHistoryPayload,
  isCandidateCompanyHistoryTicker,
  researchCandidateCompanyHistoryHtml,
} from "../modules/researchCandidateCompanyHistory.js";
import {
  RESEARCH_RELATIONSHIP_FIXED_AS_OF,
  RESEARCH_RELATIONSHIP_STUDY_CSS_HREF,
  bindResearchRelationshipStudy,
  researchRelationshipStudyHtml,
  validateRelationshipStudyPayload,
} from "../modules/researchRelationshipStudy.js";
import {
  RESEARCH_TAIL_RISK_EVIDENCE_CSS_HREF,
  RESEARCH_TAIL_RISK_FIXED_AS_OF,
  RESEARCH_TAIL_RISK_TICKERS,
  researchTailRiskEvidenceHtml,
  validateTailRiskEvidencePayload,
} from "../modules/researchTailRiskEvidence.js";
import {
  RESEARCH_BENCHMARK_QUALIFICATION_EVIDENCE_CSS_HREF,
  bindResearchBenchmarkQualificationEvidence,
  classifyBenchmarkQualificationStatus,
  researchBenchmarkQualificationEvidenceHtml,
} from "../modules/researchBenchmarkQualificationEvidence.js";
import {
  bindResearchTickerContextCandidatePolicy,
  candidatePolicyCompanyHistoryLane,
  createResearchTickerContextCandidatePolicySession,
  researchTickerContextCandidatePolicyCompanyHistoryPath,
  researchTickerContextCandidatePolicyHtml,
} from "../modules/researchTickerContextCandidatePolicy.js";
import { mountAlphaDispositionHost } from "./alphaDisposition.js";

let _companyChart = null;
let _companyChartGen = 0;
let _pendingSectorsEtf = "";
let _edgeDeskGen = 0;
const _deskLoadGen = Object.create(null);
const _deskFilterSelections = Object.create(null);
let _screenerState = { mode: "", conditions: [], activePreset: "", error: "" };
let _cachedScreenerGen = 0;
let _cachedScreenerPayload = null;
let _cachedScreenerError = "";
let _cachedScreenerUpgrade = false;
let _cachedScreenerLoading = false;
let _cachedScreenerUnavailable = false;
let _cachedScreenerState = defaultCachedScreenerUi();
let _cachedScreenerFocusIntent = null;
let _operatingHistoryGen = 0;
let _operatingHistoryTicker = "";
const _companyDeskGate = createCompanyDeskLoadGate();
let _relationshipStudyGen = 0;
let _relationshipIncludeSpy = false;
let _relationshipStudyPayload = null;
let _relationshipStudyPath = "";
let _relationshipStudyError = "";
let _relationshipStudyUpgrade = false;
let _relationshipStudyLoading = false;
let _relationshipUi = { metric: "raw", left: "", right: "", theme: "" };
let _tailRiskGen = 0;
let _tailRiskPayload = null;
let _tailRiskPath = "";
let _tailRiskError = "";
let _tailRiskUpgrade = false;
let _tailRiskLoading = false;
let _benchmarkQualGen = 0;
let _benchmarkQualPayload = null;
let _benchmarkQualError = "";
let _benchmarkQualUpgrade = false;
let _benchmarkQualLoading = false;
let _benchmarkQualUnbind = null;
let _tickerContextSession = null;
const _tickerContextUnbindByBody = Object.create(null);
let _tickerContextHoldHistory = false;
let _tickerContextDestinationAccepted = false;
let _tickerContextHistoryGen = 0;
let _tickerContextCarryError = "";
let _tickerContextReturnFocus = null;
const RESEARCH_TICKER_CONTEXT_HOST_CSS_HREF = "/static/researchTickerContextHost.css";
const DRIVER_STUDIES_TAB = "drivers";
const FOUNDATIONS_TAB = "foundations";
const SOURCE_COVERAGE_TAB = "sources";
const MARKET_TERRAIN_TAB = "terrain";
const VALUATION_TAB = "valuation";
const MARKET_TERRAIN_SELECTED = new Set([
  "SPY",
  "XLB",
  "XLC",
  "XLE",
  "XLF",
  "XLI",
  "XLK",
  "XLP",
  "XLRE",
  "XLU",
  "XLV",
  "XLY",
  "SMH",
  "SOXX",
  "XBI",
  "CIBR",
  "HACK",
  "ITA",
  "QTUM",
]);
let _driverStudyGen = 0;
let _driverIndustryGen = 0;
let _driverExportGen = 0;
let _driverStudyPayload = null;
let _driverIndustryPayload = null;
let _driverIndustryQuery = "";
let _driverUi = {
  tab: "sensitivity",
  frequency: "daily",
  selectedTicker: "",
  methodsOpen: false,
  industryMethodsOpen: false,
  industryForm: {},
  exportBusy: false,
  exportError: "",
};
let _foundationsGen = 0;
let _foundationsPayload = null;
let _foundationsUi = { query: "", category: "all", readDepth: "all" };
let _sourceCoverageGen = 0;
let _sourceCoveragePayload = null;
let _sourceCoverageUi = {
  section: "all",
  statusFilter: "all",
  query: "",
  sortKey: "label",
  sortDir: "asc",
  docsOpen: false,
};
let _terrainGen = 0;
let _terrainPayload = null;
let _terrainUi = {
  horizon: 1,
  view: "terrain",
  mode: "measured",
  family: "all",
  signFilter: "all",
  selectedTicker: "",
  compareTickers: [],
  marketShock: "",
  sectorShock: "",
  sandboxTicker: "",
};
let _valuationState = null;
let _valuationUi = null;
let _valuationPrefillGen = 0;
let _valuationPrefillTarget = null;
let _industryEvidenceGen = 0;
let _dataRepairGen = 0;
let _prospectiveAuditGen = 0;
let _industryEvidencePayload = null;
let _dataRepairPayload = null;
let _prospectiveAuditPayload = null;
let _industryEvidenceError = "";
let _dataRepairError = "";
let _prospectiveAuditError = "";
let _industryEvidenceLoading = false;
let _dataRepairLoading = false;
let _prospectiveAuditLoading = false;
let _watchlistSession = null;
let _watchlistRouteNotice = "";
let _macroGen = 0;
let _macroPayload = null;
let _macroError = "";
let _macroUpgrade = false;
let _macroUi = { horizon: 1 };
let _macroLoadedAsOf = "";
let _payloadAsOf = "";

// These routes only read current stores, so they cannot answer for an earlier date.
const LIVE_ONLY_SECTIONS = new Set([
  "researchBriefSection",
  "researchMapSection",
  "researchSectorsSection",
  "researchScreenerSection",
  "researchCompanySection",
  "researchEarningsSection",
  "researchFinancingSection",
  "researchFollowingSection",
  "researchEdgeSection",
  "researchNotesSection",
  "researchLibrarySection",
]);
const REVIEWED_EVIDENCE_AS_OF = "2026-12-29";

const PREFILL_TICKER_RE = /^[A-Z][A-Z0-9.-]{0,9}$/;
const PREFILL_ASOF_RE = /^\d{4}-\d{2}-\d{2}$/;
const PREFILL_BLOCKED_FIELDS = new Set(["coverShares", "dilutedSharesWeightedAverage", "otherClaims"]);

function nextDeskLoadGen(sectionId) {
  const gen = (_deskLoadGen[sectionId] || 0) + 1;
  _deskLoadGen[sectionId] = gen;
  return gen;
}

function isCurrentDeskLoadGen(sectionId, gen) {
  return shouldApplyDeskLoad(gen, _deskLoadGen[sectionId] || 0);
}

function isCurrentCompanyChartGen(gen) {
  return shouldMountCompanyChart(gen, _companyChartGen);
}

function dropCompanyChart() {
  if (!_companyChart) return;
  try {
    _companyChart.remove();
  } catch {
    /* ignore */
  }
  _companyChart = null;
}

function host(id) {
  return document.getElementById(id);
}

function setState(sectionId, state) {
  const section = document.getElementById(sectionId);
  if (section) section.setAttribute("data-async-state", state);
}

function localToday() {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/New_York",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

export { withDeskAsOf };

/** True when data dated `dataDate` may be shown under the selected cutoff. */
export function deskCutoffAllows(dataDate, asOf = deskAsOf()) {
  if (!asOf) return true;
  const cutoff = exactResearchAsOf(asOf);
  return Boolean(cutoff) && String(dataDate || "") <= cutoff;
}

function withheldReason(dataDate) {
  return `Withheld: this evidence is dated ${dataDate}, which is not on or before the selected as-of date ${deskAsOf()}.`;
}

function liveOnlyWithheld(sectionId) {
  return LIVE_ONLY_SECTIONS.has(sectionId) && !deskCutoffAllows(localToday());
}

function showLiveOnlyNotice(sectionId, bodyId) {
  nextDeskLoadGen(sectionId);
  const body = host(bodyId);
  if (!body) return null;
  delete body.dataset.loaded;
  delete body.dataset.loadedPath;
  body.innerHTML = `<p class="muted" role="status" data-research-live-only="1">This view only has current data, so it is not available as of ${htmlText(
    deskAsOf(),
  )}. Remove the as-of date to see it.</p>`;
  setState(sectionId, "empty");
  return null;
}

/** Drop dated payloads and in-flight requests when the selected cutoff changes. */
function dropPayloadsForNewCutoff() {
  const asOf = deskAsOf();
  if (asOf === _payloadAsOf) return;
  _payloadAsOf = asOf;
  _driverStudyGen += 1;
  _driverIndustryGen += 1;
  _driverExportGen += 1;
  _sourceCoverageGen += 1;
  _terrainGen += 1;
  _macroGen += 1;
  _driverStudyPayload = null;
  _driverIndustryPayload = null;
  _driverIndustryQuery = "";
  _driverUi = { ..._driverUi, exportBusy: false, exportError: "" };
  _sourceCoveragePayload = null;
  _terrainPayload = null;
  _macroPayload = null;
  _macroError = "";
  _macroLoadedAsOf = "";
}

async function loadInto(sectionId, bodyId, path, render) {
  if (liveOnlyWithheld(sectionId)) return showLiveOnlyNotice(sectionId, bodyId);
  const body = host(bodyId);
  if (!body) return null;
  const gen = nextDeskLoadGen(sectionId);
  // A stale payload is safe to retain only for exactly the same resource.
  const hadContent = body.dataset.loaded === "1" && body.dataset.loadedPath === path;
  setState(sectionId, hadContent ? "success" : "loading");
  const focusBeforeLoad = captureFocus(body);
  if (!hadContent) {
    body.innerHTML = deskLoadingHtml();
    restoreFocus(body, focusBeforeLoad);
  } else {
    body.insertAdjacentHTML("afterbegin", `<p class="muted research-desk-refresh">Refreshing measured rows…</p>`);
  }
  const started = Date.now();
  const tick = window.setInterval(() => {
    if (!isCurrentDeskLoadGen(sectionId, gen)) return;
    const elapsed = Math.round((Date.now() - started) / 1000);
    const label = body.querySelector("[data-research-desk-loading], .research-desk-refresh");
    if (!label) return;
    label.textContent =
      elapsed >= 8
        ? `Still loading measured rows (${elapsed}s). A cold sector cache can take several seconds.`
        : `Loading measured rows (${elapsed}s)…`;
  }, 1000);
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  } finally {
    window.clearInterval(tick);
  }
  if (!isCurrentDeskLoadGen(sectionId, gen)) return null;
  body.querySelector(".research-desk-refresh")?.remove();
  if (!out.ok) {
    setState(sectionId, "error");
    const error = `<div class="research-desk-retained-error" role="status">
      <p>${hadContent ? "Refresh failed. Retaining the previous successful rows for this same resource; check the stored source dates." : "No current result was loaded."} ${htmlText(out.user_message || out.error || "Request failed.")}</p>
      <button type="button" class="btn small secondary" data-research-desk-retry="${sectionId}">Retry</button></div>`;
    if (hadContent) body.insertAdjacentHTML("afterbegin", error);
    else body.innerHTML = error;
    body.querySelector("[data-research-desk-retry]")?.addEventListener("click", () => {
      void refreshResearchDeskTab();
    });
    return null;
  }
  const data = out.data || {};
  const empty =
    (Array.isArray(data.rows) && data.rows.length === 0 && !data.headline) ||
    (Array.isArray(data.screens) && data.screens.every((screen) => !screen.available));
  setState(sectionId, empty ? "empty" : "success");
  body.dataset.loaded = "1";
  body.dataset.loadedPath = path;
  const focus = captureFocus(body);
  body.innerHTML = render(data);
  restoreFocus(body, focus);
  bindTickerButtons(body);
  bindDeskFilters(body);
  bindDynamicDeskLinks(body);
  if (sectionId === "researchScreenerSection") bindScreenerBuilder(body, data);
  return data;
}

function bindTickerButtons(root) {
  root.querySelectorAll("[data-research-ticker]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const ticker = btn.getAttribute("data-research-ticker") || "";
      const input = document.getElementById("researchCompanyTicker");
      const search = document.getElementById("researchDeskSearchInput");
      if (input) input.value = ticker;
      if (search) search.value = ticker;
      invalidateTickerContextForDirectCompany();
      applyResearchTab("company");
    });
  });
  root.querySelectorAll("[data-research-sector]").forEach((btn) => {
    btn.addEventListener("click", () => {
      _pendingSectorsEtf = btn.getAttribute("data-research-sector") || "";
      applyResearchTab("sectors");
    });
  });
}


/** Rebind only newly rendered immutable controls; does not trigger any request. */
function bindDeskFilters(root) {
  root.querySelectorAll("[data-desk-filter]").forEach((select) => {
    const kind = select.dataset.deskFilter;
    if (!["sectors", "earnings"].includes(kind)) return;
    const rows = Array.from(root.querySelectorAll(`[data-desk-row="${kind}"]`));
    const label = root.querySelector(`[data-desk-filter-count="${kind}"]`);
    const empty = root.querySelector(`[data-desk-filter-empty="${kind}"]`);
    const last = _deskFilterSelections[kind];
    if (Array.from(select.options).some((option) => option.value === last)) select.value = last;
    const apply = () => {
      const filter = select.value;
      _deskFilterSelections[kind] = filter;
      let count = 0;
      for (const row of rows) {
        row.hidden = !matchesDeskRow(kind, filter, row.dataset);
        if (!row.hidden) count++;
      }
      if (label) label.textContent = `${count} of ${rows.length} rows shown`;
      if (empty) empty.hidden = count !== 0;
    };
    select.addEventListener("change", apply);
    apply();
  });
}

// Local-only controls over the immutable successful response. No API requests,
// scanner configuration, or trading operations are initiated from this binder.
function bindScreenerBuilder(root, data) {
  const mode = screenerMode(data);
  const renderLocal = (focusPreset = "") => {
    // Preserve stale-refresh/failure notices when local filters change.
    const notices = [...root.querySelectorAll(":scope > .research-desk-retained-error, :scope > .research-desk-refresh")];
    root.innerHTML = screenerHtml(data, _screenerState);
    for (const notice of notices.reverse()) root.prepend(notice);
    bindTickerButtons(root);
    bindDeskFilters(root);
    bindDynamicDeskLinks(root);
    bindScreenerBuilder(root, data);
    const target = focusPreset
      ? [...root.querySelectorAll("[data-screener-preset]")].find((button) => button.dataset.screenerPreset === focusPreset)
      : (root.querySelector(".research-screener-add-menu:not([open]) > summary") || root.querySelector("[data-screener-field]"));
    target?.focus({ preventScroll: true });
  };
  const form = root.querySelector("[data-screener-add]");
  if (form) {
    const picker = form.querySelector("[data-screener-field]");
    const operator = form.querySelector("[data-screener-op]");
    const input = form.querySelector("[data-screener-value]");
    const wrap = form.querySelector("[data-screener-value-wrap]");
    const unit = form.querySelector("[data-screener-unit]");
    const syncOperator = () => {
      if (operator?.value === "abs_lt") input?.setAttribute("min", "0");
      else input?.removeAttribute("min");
    };
    const syncField = () => {
      if (!picker || !operator || !input || !wrap) return;
      const field = screenerField(picker.value);
      const numeric = mode === "rows" && field?.type === "number";
      const options = screenerOperators(picker.value, mode);
      operator.replaceChildren(...options.map(([value, label]) => {
        const option = document.createElement("option");
        option.value = value;
        option.textContent = label;
        return option;
      }));
      if (numeric && options.some(([key]) => key === "gte")) operator.value = "gte";
      input.disabled = !numeric;
      input.required = numeric;
      wrap.hidden = !numeric;
      input.value = String(screenerDefaultValue(picker.value));
      if (unit) unit.textContent = field?.unit || "";
      syncOperator();
    };
    picker?.addEventListener("change", syncField);
    operator?.addEventListener("change", syncOperator);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const next = screenerAddCondition(_screenerState.conditions, {
        field: picker?.value,
        op: operator?.value,
        value: input?.value,
      }, mode);
      if (next.error) {
        _screenerState.error = next.error;
        const status = root.querySelector(".research-screener-status");
        if (status) status.textContent = next.error;
        return;
      }
      _screenerState = { mode, conditions: next.conditions, activePreset: "", error: "" };
      renderLocal();
    });
  }
  root.querySelectorAll("[data-screener-remove]").forEach((button) => {
    button.addEventListener("click", () => {
      const index = Number(button.dataset.screenerRemove);
      const conditions = normalizeScreenerConditions(_screenerState.conditions, mode);
      if (!Number.isSafeInteger(index) || index < 0 || index >= conditions.length) return;
      _screenerState = { mode, conditions: conditions.filter((_, i) => i !== index), activePreset: "", error: "" };
      renderLocal();
    });
  });
  root.querySelector("[data-screener-reset]")?.addEventListener("click", () => {
    _screenerState = { mode, conditions: [], activePreset: "", error: "" };
    renderLocal();
  });
  root.querySelectorAll("[data-screener-preset]").forEach((button) => {
    button.addEventListener("click", () => {
      const preset = screenerPresets(data).find((item) => item.id === button.dataset.screenerPreset);
      if (!preset) return;
      _screenerState = {
        mode,
        conditions: normalizeScreenerConditions(preset.conditions, mode),
        activePreset: preset.id,
        error: "",
      };
      renderLocal(preset.id);
    });
  });
  mountCachedScreenerHost();
}

const DESK_TAB_LINKS = Object.freeze({
  "#researchMapSection": "map",
  "#researchSectorsSection": "sectors",
  "#researchFollowingSection": "following",
  "#researchEarningsSection": "earnings",
  "#quickCheckSection": "check",
  "#sharadarBundleSection": "check",
  "#pricingModelSection": "check",
  "#researchNotesSection": "notes",
});

/** initResearchTabs binds static links only. Newly rendered links still use the single tab owner. */
function bindDynamicDeskLinks(root) {
  root.querySelectorAll("a[data-research-tab-link]").forEach((link) => {
    const hash = link.getAttribute("href");
    const tab = DESK_TAB_LINKS[hash];
    if (!tab || link.dataset.researchTabLink !== tab) return;
    link.addEventListener("click", (event) => {
      if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const deep = tab === "check" && link.dataset.researchCheckMode === "deep";
      applyResearchTab(deep ? "diligence" : tab);
      const target = document.getElementById(hash.slice(1));
      if (target && !target.classList.contains("research-tab-hidden")) {
        const url = new URL(window.location.href);
        url.hash = hash;
        window.history.replaceState(window.history.state, "", url);
        target.scrollIntoView({ block: "start" });
      }
      document.querySelector(`[data-research-tab-btn="${tab}"]`)?.focus({ preventScroll: true });
    });
  });
}

async function renderCompanyChart(ticker) {
  const gen = ++_companyChartGen;
  const requested = String(ticker || "").trim().toUpperCase();
  dropCompanyChart();
  let container = document.getElementById("researchCompanyChart");
  if (!container) return;
  container.innerHTML = "";
  container.setAttribute("role", "group");
  container.setAttribute("aria-label", "Daily price chart");
  if (typeof LightweightCharts === "undefined") {
    container.innerHTML = `<p class="muted">Chart library is not loaded.</p>`;
    return;
  }
  const out = await api.get(`/api/chart/${encodeURIComponent(requested)}`);
  if (!isCurrentCompanyChartGen(gen)) return;
  container = document.getElementById("researchCompanyChart");
  if (!container) return;
  dropCompanyChart();
  container.innerHTML = "";
  if (!out.ok || !out.data?.candles?.length) {
    container.innerHTML = `<p class="muted">No chart data available for ${htmlText(requested)}.</p>`;
    return;
  }
  const chartTheme = getLightweightChartsProps();
  const chart = LightweightCharts.createChart(container, {
    width: container.clientWidth || 640,
    height: 260,
    layout: chartTheme.layout,
    grid: chartTheme.grid,
    crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
    rightPriceScale: chartTheme.rightPriceScale,
    timeScale: { ...chartTheme.timeScale, timeVisible: false },
  });
  const candleSeries = chart.addCandlestickSeries(chartTheme.candlestick);
  candleSeries.setData(out.data.candles);
  chart.timeScale().fitContent();
  _companyChart = chart;
  container.setAttribute("role", "img");
  container.setAttribute("aria-label", companyChartLabel(requested, out.data.candles));
}

/** Text alternative built only from the candles that were drawn. */
function companyChartLabel(ticker, candles) {
  const last = candles[candles.length - 1];
  const dated = typeof candles[0].time === "string" && typeof last.time === "string";
  const span = dated ? ` from ${candles[0].time} to ${last.time}` : "";
  const close = Number.isFinite(last.close) ? ` Last close ${last.close}.` : "";
  return `Daily price chart for ${ticker}. ${candles.length} sessions${span}.${close}`;
}

export async function refreshBriefDesk() {
  await loadInto("researchBriefSection", "researchBriefBody", "/api/research-desk/brief", briefHtml);
}

export async function refreshSectorsDesk(etf = "") {
  const selected = sectorsDeskEtf(etf, _pendingSectorsEtf);
  _pendingSectorsEtf = "";
  const path = selected ? `/api/research-desk/sectors?etf=${encodeURIComponent(selected)}` : "/api/research-desk/sectors";
  await loadInto("researchSectorsSection", "researchSectorsBody", path, sectorsHtml);
}

export async function refreshMapDesk() {
  await loadInto("researchMapSection", "researchMapBody", "/api/research-desk/map", mapHtml);
}

export async function refreshScreenerDesk() {
  await loadInto("researchScreenerSection", "researchScreenerBody", "/api/research-desk/screener", (data) => {
    const mode = screenerMode(data);
    if (_screenerState.mode !== mode) _screenerState = { mode, conditions: [], activePreset: "", error: "" };
    return screenerHtml(data, _screenerState);
  });
  mountCachedScreenerHost();
  void loadCachedScreener();
}

function urlTicker() {
  try {
    return String(new URL(window.location.href).searchParams.get("ticker") || "")
      .trim()
      .toUpperCase();
  } catch {
    return "";
  }
}

export async function refreshCompanyDesk(ticker) {
  const fromUrl = urlTicker();
  const symbol = String(
    ticker || document.getElementById("researchCompanyTicker")?.value || fromUrl || "",
  )
    .trim()
    .toUpperCase();
  if (symbol) {
    const input = document.getElementById("researchCompanyTicker");
    const search = document.getElementById("researchDeskSearchInput");
    if (input && !input.value) input.value = symbol;
    if (search && !search.value) search.value = symbol;
  }
  // Invalidate in-flight company, chart, and operating-history work as soon as selection changes.
  ++_companyChartGen;
  const token = /^[A-Z][A-Z0-9.-]{0,9}$/.test(symbol) ? _companyDeskGate.begin(symbol) : _companyDeskGate.invalidate();
  _operatingHistoryGen = token.historyGen;
  _operatingHistoryTicker = token.symbol;
  nextDeskLoadGen("researchCompanySection");
  const companyBody = host("researchCompanyBody");
  const path = `/api/research-desk/company/${encodeURIComponent(symbol)}`;
  if (companyBody?.dataset.loadedPath !== path) dropCompanyChart();
  if (!/^[A-Z][A-Z0-9.-]{0,9}$/.test(symbol)) {
    const body = host("researchCompanyBody");
    if (body) {
      delete body.dataset.loaded;
      delete body.dataset.loadedPath;
      body.innerHTML = companyHtml({}) + (symbol ? `<p class="muted" role="status">Enter a valid listed ticker.</p>` : "");
    }
    setState("researchCompanySection", "empty");
    return;
  }
  if (carriedCompanyContextReady(symbol)) {
    renderCarriedCompanyDeskPending(symbol);
    return;
  }
  if (liveOnlyWithheld("researchCompanySection")) {
    dropCompanyChart();
    showLiveOnlyNotice("researchCompanySection", "researchCompanyBody");
    return;
  }
  const requestedChartGen = _companyChartGen;
  const data = await loadInto(
    "researchCompanySection",
    "researchCompanyBody",
    path,
    companyHtml,
  );
  if (!_companyDeskGate.isCurrent(token) || token.symbol !== symbol) return;
  if (_tickerContextHoldHistory || carriedCompanyContextReady(symbol)) return;
  if (data && String(data.ticker || "").trim().toUpperCase() !== symbol) return;
  mountCompanyOperatingHistoryHost();
  void loadCompanyOperatingHistory(symbol, token);
  mountReconciledNetIncome(host("researchCompanyBody"), symbol, api);
  mountTickerContextDestinationChrome("company-history");
  if (data?.ticker === symbol && isCurrentCompanyChartGen(requestedChartGen) && _companyDeskGate.isCurrent(token)) {
    await renderCompanyChart(data.ticker);
  }
}

const RESEARCH_CANDIDATE_COMPANY_HISTORY_CSS_HREF = "/static/researchCandidateCompanyHistory.css";
const CANDIDATE_COMPANY_HISTORY_ROUTE = "/api/research-desk/candidate-company-operating-history";

function candidateCompanyHistoryDirectPath(ticker) {
  const symbol = String(ticker || "")
    .trim()
    .toUpperCase();
  if (!isCandidateCompanyHistoryTicker(symbol)) return "";
  return `${CANDIDATE_COMPANY_HISTORY_ROUTE}?ticker=${symbol}&as_of=${COMPANY_OPERATING_HISTORY_FIXED_AS_OF}`;
}

function companyOperatingHistoryHostHtml() {
  if (isCandidateCompanyHistoryTicker(_operatingHistoryTicker)) {
    return `<section class="research-candidate-company-history" data-rcch-status="loading" role="status">
      <p class="muted">Loading candidate company operating history. Missing or unverified quarters stay Unknown.</p>
    </section>`;
  }
  if (!isReviewedOperatingHistoryTicker(_operatingHistoryTicker)) {
    return companyOperatingHistoryUnsupportedHtml(_operatingHistoryTicker);
  }
  return companyOperatingHistoryLoadingHtml();
}

function mountCompanyOperatingHistoryHost(html) {
  const body = host("researchCompanyBody");
  if (!body) return;
  ensureStylesheet(RESEARCH_COMPANY_OPERATING_HISTORY_CSS_HREF, "data-research-company-operating-history-css");
  ensureStylesheet(RESEARCH_CANDIDATE_COMPANY_HISTORY_CSS_HREF, "data-research-candidate-company-history-css");
  let hostEl = body.querySelector("#researchCompanyOperatingHistoryHost");
  if (!hostEl) {
    body.insertAdjacentHTML(
      "beforeend",
      `<div id="researchCompanyOperatingHistoryHost" data-research-company-operating-history-host="1"></div>`,
    );
    hostEl = body.querySelector("#researchCompanyOperatingHistoryHost");
  }
  if (!hostEl) return;
  hostEl.innerHTML = html || companyOperatingHistoryHostHtml();
}

async function loadCompanyOperatingHistory(ticker, token) {
  const symbol = String(ticker || "")
    .trim()
    .toUpperCase();
  if (!token || !_companyDeskGate.isCurrent(token) || token.symbol !== symbol) return null;
  mountCompanyOperatingHistoryHost();
  if (isCandidateCompanyHistoryTicker(symbol)) {
    return loadCandidateCompanyOperatingHistory(symbol, token);
  }
  if (!isReviewedOperatingHistoryTicker(symbol)) {
    if (!_companyDeskGate.isCurrent(token)) return null;
    mountCompanyOperatingHistoryHost(companyOperatingHistoryUnsupportedHtml(symbol));
    return null;
  }
  const path = companyOperatingHistoryPath(symbol, COMPANY_OPERATING_HISTORY_FIXED_AS_OF);
  if (!path) {
    if (!_companyDeskGate.isCurrent(token)) return null;
    mountCompanyOperatingHistoryHost(companyOperatingHistoryUnavailableHtml("Operating history needs the exact 2026-12-29 cutoff."));
    return null;
  }
  if (!_companyDeskGate.isCurrent(token) || token.symbol !== symbol) return null;
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (!_companyDeskGate.isCurrent(token) || token.symbol !== symbol || token.historyGen !== _operatingHistoryGen) return null;
  if (out?.status === 404) {
    mountCompanyOperatingHistoryHost(`${researchBackendUpgradeHtml()}${companyOperatingHistoryUpgradeHtml()}`);
    return null;
  }
  const unwrapped = unwrapResearchDeskRoute(out);
  if (!unwrapped.ok) {
    mountCompanyOperatingHistoryHost(companyOperatingHistoryUnavailableHtml(unwrapped.reason || "Operating history request failed."));
    return null;
  }
  const classified = classifyCompanyOperatingHistoryPayload(unwrapped.payload, {
    ticker: symbol,
    asOf: COMPANY_OPERATING_HISTORY_FIXED_AS_OF,
  });
  if (!_companyDeskGate.isCurrent(token) || token.symbol !== symbol) return null;
  if (!classified.ok) {
    mountCompanyOperatingHistoryHost(
      unwrapped.payload?.reason === "ticker_not_reviewed"
        ? companyOperatingHistoryUnsupportedHtml(symbol)
        : companyOperatingHistoryUnavailableHtml(classified.reason),
    );
    return null;
  }
  if (String(unwrapped.payload?.ticker || "").trim().toUpperCase() !== symbol) return null;
  mountCompanyOperatingHistoryHost(researchCompanyOperatingHistoryHtml(unwrapped.payload));
  return unwrapped.payload;
}

async function loadCandidateCompanyOperatingHistory(symbol, token) {
  const path = candidateCompanyHistoryDirectPath(symbol);
  if (!path) {
    mountCompanyOperatingHistoryHost(candidateCompanyHistoryUnsupportedHtml(symbol));
    return null;
  }
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (!_companyDeskGate.isCurrent(token) || token.symbol !== symbol || token.historyGen !== _operatingHistoryGen) return null;
  if (out?.status === 404) {
    mountCompanyOperatingHistoryHost(
      `${researchBackendUpgradeHtml()}${candidateCompanyUnavailableHtml("Candidate company history route is not served by this backend.")}`,
    );
    return null;
  }
  const unwrapped = unwrapResearchDeskRoute(out);
  if (!unwrapped.ok && !unwrapped.payload) {
    mountCompanyOperatingHistoryHost(
      candidateCompanyUnavailableHtml(unwrapped.reason || "Candidate company history request failed."),
    );
    return null;
  }
  return renderCandidateCompanyHistory(unwrapped.payload, symbol);
}

function candidateCompanyUnavailableHtml(reason) {
  return researchCandidateCompanyHistoryHtml(
    {
      schema_id: "research_company_operating_history_v1",
      ok: false,
      status: "unavailable",
      reason: `Candidate company operating history is unavailable: ${String(reason || "Unknown")}. Missing data stays Unknown.`,
    },
    {},
  );
}

function renderCandidateCompanyHistory(payload, symbol) {
  const classified = classifyCandidateCompanyHistoryPayload(payload, { expectedTicker: symbol });
  // The renderer itself fails closed and never draws quarters for a rejected payload.
  mountCompanyOperatingHistoryHost(researchCandidateCompanyHistoryHtml(payload, { expectedTicker: symbol }));
  return classified.ok ? payload : null;
}

export async function refreshEarningsDesk() {
  await loadInto("researchEarningsSection", "researchEarningsBody", "/api/research-desk/earnings", earningsHtml);
}

export async function refreshFinancingDesk() {
  await loadInto("researchFinancingSection", "researchFinancingBody", "/api/research-desk/financing", financingHtml);
}

export async function refreshNotesDesk() {
  await loadInto("researchNotesSection", "researchNotesBody", "/api/research-desk/notes", notesHtml);
}

export async function refreshLibraryDesk() {
  const query = document.getElementById("researchLibraryQuery")?.value || "";
  const path = query ? `/api/research-desk/library?q=${encodeURIComponent(query)}` : "/api/research-desk/library";
  await loadInto("researchLibrarySection", "researchLibraryBody", path, libraryHtml);
}

export async function refreshFollowingDesk() {
  await loadInto("researchFollowingSection", "researchFollowingBody", "/api/research-desk/following", followingHtml);
  mountFollowingWatchlist();
  mountTickerContextHost("researchFollowingBody");
  mountTickerContextDestinationChrome("watchlists");
  if (_tickerContextReturnFocus?.source === "watchlists") {
    restoreTickerContextOriginFocus("watchlists", _tickerContextReturnFocus.ticker);
    _tickerContextReturnFocus = null;
  }
  void mountWeeklyStage(host("researchFollowingBody"), {
    deskCutoff: deskAsOf(),
    getGroup: selectedWatchlistGroup,
    bindTickers: bindTickerButtons,
  });
}

function selectedWatchlistGroup() {
  const { groupName, tickers } = watchlistMarketRequest(ensureWatchlistSession().getState());
  return tickers.length ? { name: groupName, tickers } : null;
}

export async function refreshGuideDesk() {
  await loadInto("researchGuideSection", "researchGuideBody", "/api/research-desk/guide", guideHtml);
}

export async function refreshEdgeDesk() {
  const body = host("researchEdgeBody");
  if (!body) return null;
  const gen = ++_edgeDeskGen;
  if (liveOnlyWithheld("researchEdgeSection")) return showLiveOnlyNotice("researchEdgeSection", "researchEdgeBody");
  const hadContent = Boolean(body.dataset.loaded);
  setState("researchEdgeSection", hadContent ? "success" : "loading");
  if (!hadContent) body.innerHTML = deskLoadingHtml("Refreshing historical and prospective evidence.");
  else body.insertAdjacentHTML("afterbegin", `<p class="muted research-desk-refresh">Refreshing historical and prospective evidence.</p>`);
  const started = Date.now();
  const settled = await Promise.allSettled([
    api.get("/api/research-desk/edge", { timeoutMs: 60000 }),
    api.get("/api/research-desk/prospective-evidence", { timeoutMs: 60000 }),
  ]);
  if (gen !== _edgeDeskGen) return null;
  body.querySelector(".research-desk-refresh")?.remove();
  const [edgeOut, prospectiveOut] = settled.map((result) =>
    result.status === "fulfilled" ? result.value : { ok: false, error: "Evidence request failed." }
  );
  const view = edgeDeskResult(edgeOut, prospectiveOut);
  const elapsedSec = Math.max(0, Math.round((Date.now() - started) / 1000));
  setState("researchEdgeSection", view.state);
  if (view.state === "success") body.dataset.loaded = "1";
  else delete body.dataset.loaded;
  body.innerHTML = `${view.html}<p class="muted">Evidence request ${elapsedSec}s.</p>`;
  body.querySelector("[data-research-desk-retry]")?.addEventListener("click", () => {
    void refreshEdgeDesk();
  });
  bindTickerButtons(body);
  mountProspectiveAuditCard(body);
  void loadProspectiveReadinessAudit();
  void mountAlphaDigest(body, { deskCutoff: deskAsOf() });
  return edgeOut?.ok ? edgeOut.data || {} : null;
}

export async function refreshResearchDeskTab(tab) {
  const key = tab || document.querySelector("[data-research-tab-btn].active")?.getAttribute("data-research-tab-btn");
  if (key === "brief") return refreshBriefDesk();
  if (key === "map") return refreshMapDesk();
  if (key === "sectors") return refreshSectorsDesk();
  if (key === "screener") return refreshScreenerDesk();
  if (key === "company" || key === "check") {
    if (key === "company" && _tickerContextHoldHistory) {
      const carried = currentTickerContextDestination();
      if (carried?.ticker) return refreshCompanyDesk(carried.ticker);
    }
    return refreshCompanyDesk();
  }
  if (key === "earnings") return refreshEarningsDesk();
  if (key === "financing") return refreshFinancingDesk();
  if (key === "notes") return refreshNotesDesk();
  if (key === "library") return refreshLibraryDesk();
  if (key === "following") return refreshFollowingDesk();
  if (key === "guide") return refreshGuideDesk();
  if (key === "edge") return refreshEdgeDesk();
  if (key === DRIVER_STUDIES_TAB) return refreshDriverStudiesDesk();
  if (key === FOUNDATIONS_TAB) return refreshFoundationsDesk();
  if (key === SOURCE_COVERAGE_TAB) return refreshSourceCoverageDesk();
  if (key === MARKET_TERRAIN_TAB) return refreshMarketTerrainDesk();
  if (key === VALUATION_TAB) return refreshValuationWorkbookDesk();
  return undefined;
}

function ensureDriverStudiesCss() {
  if (typeof document === "undefined") return;
  if (document.querySelector(`link[data-driver-studies-css="1"]`)) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = DRIVER_STUDIES_CSS_HREF;
  link.dataset.driverStudiesCss = "1";
  document.head?.appendChild(link);
}

function driverStudiesHost() {
  return {
    section: document.getElementById("researchDriverStudiesSection"),
    body: document.getElementById("researchDriverStudiesBody"),
  };
}

function combinedDriverPayload() {
  const study = _driverStudyPayload && typeof _driverStudyPayload === "object" ? _driverStudyPayload : {};
  const industry = _driverIndustryPayload && typeof _driverIndustryPayload === "object"
    ? (_driverIndustryPayload.industry || _driverIndustryPayload)
    : (study.industry || {});
  return { ...study, industry };
}

function renderDriverStudiesHost(focusSelector = "") {
  const { section, body } = driverStudiesHost();
  if (!body) return;
  body.innerHTML = driverStudiesHtml(combinedDriverPayload(), _driverUi);
  bindDriverStudies(body, {
    onTabChange(tab) {
      _driverUi = { ..._driverUi, tab: tab === "industry" ? "industry" : "sensitivity" };
      renderDriverStudiesHost(tab === "industry" ? "#driverStudiesTabIndustry" : "#driverStudiesTabSensitivity");
      if (tab === "industry") void loadIndustryTotalReturnEvidence();
    },
    onFrequencyChange(frequency) {
      const next = frequency === "weekly" ? "weekly" : "daily";
      if (next === _driverUi.frequency && _driverStudyPayload?.frequency === next) {
        renderDriverStudiesHost(`[data-driver-frequency="${next}"]`);
        return;
      }
      _driverUi = { ..._driverUi, frequency: next };
      void refreshDriverStudiesDesk();
    },
    onSelectTicker(ticker) {
      _driverUi = { ..._driverUi, selectedTicker: String(ticker || "").toUpperCase() };
      renderDriverStudiesHost(`[data-driver-ticker="${_driverUi.selectedTicker}"]`);
    },
    onExport(kind) {
      void exportDriverStudyJson(kind);
    },
    onIndustryRun(form) {
      _driverUi = { ..._driverUi, tab: "industry", industryForm: form || {} };
      void runIndustryStudy(form || {});
    },
  });
  if (section) section.setAttribute("data-async-state", _driverStudyPayload ? "success" : "loading");
  mountIndustryLockedComparison(body);
  const focus = focusSelector ? body.querySelector(focusSelector) : null;
  focus?.focus?.({ preventScroll: true });
}

function driverSummaryPath(frequency) {
  return withDeskAsOf(`/api/research-desk/driver-studies?frequency=${encodeURIComponent(frequency)}&view=summary`);
}

function driverFullExportPath(frequency) {
  return withDeskAsOf(`/api/research-desk/driver-studies?frequency=${encodeURIComponent(frequency)}&view=full`);
}

function industryQueryFromForm(form) {
  const params = new URLSearchParams();
  const dataset = String(form?.dataset || "local_sector_etf_proxy");
  params.set("dataset", dataset);
  if (form?.signal) params.set("signal", String(form.signal));
  if (form?.lookback != null) params.set("lookback", String(form.lookback));
  if (form?.skip != null) params.set("skip", String(form.skip));
  if (form?.trading_bps != null) params.set("trading_bps", String(form.trading_bps));
  if (form?.borrow_bps != null) params.set("borrow_bps", String(form.borrow_bps));
  if (form?.from) params.set("from", String(form.from));
  if (form?.through) params.set("through", String(form.through));
  const asOf = deskAsOf();
  if (asOf) params.set("as_of", asOf);
  return params;
}

function isFullDriverExport(payload) {
  if (!payload || typeof payload !== "object") return false;
  if (payload.delivery?.view === "summary") return false;
  const rows = Array.isArray(payload.exposures) ? payload.exposures : [];
  return rows.every((row) => {
    const rolling = Array.isArray(row?.rolling) ? row.rolling : [];
    const full = Number(row?.rolling_full_count ?? row?.full_count);
    return !Number.isFinite(full) || rolling.length >= full;
  });
}

function isFullIndustryExport(payload) {
  if (!payload || typeof payload !== "object") return false;
  if (payload.delivery?.view === "summary") return false;
  const months = Array.isArray(payload.months)
    ? payload.months
    : Array.isArray(payload.result?.months)
      ? payload.result.months
      : Array.isArray(payload.industry?.months)
        ? payload.industry.months
        : [];
  return Boolean(months[0] && months[0].weights);
}

function downloadStudyBlob(payload, filename) {
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

function currentDriverExportSummary(kind) {
  return kind === "industry" ? _driverIndustryPayload : _driverStudyPayload;
}

async function exportDriverStudyJson(kind) {
  const industry = kind === "industry";
  const frequency = _driverUi.frequency === "weekly" ? "weekly" : "daily";
  const summary = currentDriverExportSummary(kind);
  const rawPath = industry
    ? (_driverIndustryQuery ? `/api/research-desk/industry-study?${_driverIndustryQuery}&view=full` : "")
    : driverFullExportPath(frequency);
  const path = pinStudyExportPath(rawPath, summary);
  if (!path) {
    _driverUi = { ..._driverUi, exportError: "Run the industry test before exporting the full result.", exportBusy: false };
    renderDriverStudiesHost("[data-driver-export='industry']");
    return;
  }
  const gen = ++_driverExportGen;
  _driverUi = { ..._driverUi, exportBusy: true, exportError: "" };
  renderDriverStudiesHost(industry ? "[data-driver-export='industry']" : "[data-driver-export='sensitivity']");
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Full export request failed." };
  }
  if (gen !== _driverExportGen) return;
  _driverUi = { ..._driverUi, exportBusy: false };
  if (!out?.ok) {
    _driverUi = {
      ..._driverUi,
      exportError: out?.user_message || out?.error || "Full export request failed.",
    };
    renderDriverStudiesHost(industry ? "[data-driver-export='industry']" : "[data-driver-export='sensitivity']");
    return;
  }
  const payload = out.data || {};
  const full = industry ? isFullIndustryExport(payload) : isFullDriverExport(payload);
  if (!full || currentDriverExportSummary(kind) !== summary || !fullStudyMatchesSummary(summary, payload, kind)) {
    _driverUi = { ..._driverUi, exportError: "Full export did not match the displayed study. Refresh or rerun the study and try again." };
    renderDriverStudiesHost(industry ? "[data-driver-export='industry']" : "[data-driver-export='sensitivity']");
    return;
  }
  _driverUi = { ..._driverUi, exportError: "" };
  downloadStudyBlob(payload, industry ? "industry-study.json" : "driver-study.json");
  renderDriverStudiesHost(industry ? "[data-driver-export='industry']" : "[data-driver-export='sensitivity']");
}

export async function refreshDriverStudiesDesk() {
  const { section, body } = driverStudiesHost();
  if (!body) return null;
  ensureDriverStudiesCss();
  dropPayloadsForNewCutoff();
  mountRelationshipStudyHost();
  void loadRelationshipStudy();
  mountTailRiskHost();
  void loadTailRiskEvidence();
  const gen = ++_driverStudyGen;
  const frequency = _driverUi.frequency === "weekly" ? "weekly" : "daily";
  const path = driverSummaryPath(frequency);
  if (section) section.setAttribute("data-async-state", _driverStudyPayload ? "success" : "loading");
  if (!_driverStudyPayload) body.innerHTML = driverStudiesHtml({ status: "loading" }, _driverUi);
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _driverStudyGen) return null;
  if (!out?.ok) {
    _driverStudyPayload = {
      status: "error",
      ok: false,
      error: out?.user_message || out?.error || "Driver study request failed.",
      frequency,
    };
    renderDriverStudiesHost();
    if (section) section.setAttribute("data-async-state", "error");
    void loadIndustryTotalReturnEvidence();
    return null;
  }
  _driverStudyPayload = out.data || {};
  if (!_driverUi.selectedTicker) {
    const first = Array.isArray(_driverStudyPayload.exposures) ? _driverStudyPayload.exposures[0] : null;
    _driverUi.selectedTicker = String(first?.ticker || "").toUpperCase();
  }
  body.dataset.loaded = "1";
  body.dataset.loadedPath = path;
  renderDriverStudiesHost();
  void loadIndustryTotalReturnEvidence();
  return _driverStudyPayload;
}

async function runIndustryStudy(form) {
  const { section, body } = driverStudiesHost();
  if (!body) return null;
  dropPayloadsForNewCutoff();
  const gen = ++_driverIndustryGen;
  const params = industryQueryFromForm(form);
  _driverIndustryQuery = params.toString();
  params.set("view", "summary");
  const priorIndustry = combinedDriverPayload().industry || {};
  _driverIndustryPayload = {
    status: "loading",
    form,
    datasets: priorIndustry.datasets || [],
    signals: priorIndustry.signals || [],
  };
  renderDriverStudiesHost("[data-driver-run='industry']");
  let out;
  try {
    out = await api.get(`/api/research-desk/industry-study?${params.toString()}`, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Industry study request failed." };
  }
  if (gen !== _driverIndustryGen) return null;
  if (!out?.ok) {
    _driverIndustryPayload = {
      status: "error",
      ok: false,
      error: out?.user_message || out?.error || "Industry study failed.",
      detail: out?.error || "Industry study failed.",
      form,
      datasets: combinedDriverPayload().industry?.datasets || [],
      signals: combinedDriverPayload().industry?.signals || [],
    };
    renderDriverStudiesHost("[data-driver-run='industry']");
    if (section) section.setAttribute("data-async-state", "error");
    return null;
  }
  _driverIndustryPayload = out.data || {};
  renderDriverStudiesHost("[data-driver-run='industry']");
  return _driverIndustryPayload;
}

function ensureStylesheet(href, dataAttr) {
  if (typeof document === "undefined") return;
  if (document.querySelector(`link[${dataAttr}="1"]`)) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = href;
  link.setAttribute(dataAttr, "1");
  document.head?.appendChild(link);
}

function retryNoticeHtml(sectionId, message, hadContent) {
  return `<div class="research-desk-retained-error" role="status">
      <p>${hadContent ? "Refresh failed. Retaining the previous successful rows for this same resource." : "No current result was loaded."} ${htmlText(message)}</p>
      <button type="button" class="btn small secondary" data-research-desk-retry="${sectionId}">Retry</button></div>`;
}

function bindRetry(body, refresh) {
  body.querySelector("[data-research-desk-retry]")?.addEventListener("click", () => {
    void refresh();
  });
}

function restoreControlFocus(body, selector, start) {
  const field = selector ? body.querySelector(selector) : null;
  if (!field || typeof field.focus !== "function") return;
  field.focus({ preventScroll: true });
  if (typeof start === "number" && typeof field.setSelectionRange === "function") {
    try {
      field.setSelectionRange(start, start);
    } catch {
      /* ignore unsupported inputs */
    }
  }
}

function captureFoundationsFocus(body) {
  const active = document.activeElement;
  if (!active || !body.contains?.(active)) return { kind: "none" };
  if (active.id === "researchFoundationsQuery") {
    return {
      kind: "query",
      caret: typeof active.selectionStart === "number" ? active.selectionStart : null,
    };
  }
  if (active.id === "researchFoundationsCategory" || active.id === "researchFoundationsDepth") {
    return { kind: "select", id: active.id };
  }
  return { kind: "none" };
}

function renderFoundationsHost() {
  const body = host("researchFoundationsBody");
  const section = host("researchFoundationsSection");
  if (!body) return;
  const focus = captureFoundationsFocus(body);
  body.innerHTML = researchFoundationsHtml(_foundationsPayload, _foundationsUi);
  bindResearchFoundations(body, {
    onFilterChange(next) {
      _foundationsUi = {
        query: String(next?.query || ""),
        category: String(next?.category || "all"),
        readDepth: String(next?.readDepth || "all"),
      };
      renderFoundationsHost();
    },
  });
  if (section && _foundationsPayload) {
    const status = String(_foundationsPayload.status || "");
    section.setAttribute("data-async-state", status === "unavailable" || status === "error" ? "error" : "success");
  }
  if (focus.kind === "query") restoreControlFocus(body, "#researchFoundationsQuery", focus.caret);
  if (focus.kind === "select" && focus.id) restoreControlFocus(body, `#${focus.id}`);
}

export async function refreshFoundationsDesk() {
  const body = host("researchFoundationsBody");
  const section = host("researchFoundationsSection");
  if (!body) return null;
  ensureStylesheet(RESEARCH_FOUNDATIONS_CSS_HREF, "data-research-foundations-css");
  mountAlphaDispositionHost();
  const gen = ++_foundationsGen;
  const hadContent = Boolean(_foundationsPayload) && body.dataset.loaded === "1";
  if (section) section.setAttribute("data-async-state", hadContent ? "success" : "loading");
  if (!hadContent) body.innerHTML = deskLoadingHtml("Loading annotated study cards.");
  else body.insertAdjacentHTML("afterbegin", `<p class="muted research-desk-refresh">Refreshing annotated study cards…</p>`);
  let out;
  try {
    out = await api.get("/api/research-desk/foundations", { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _foundationsGen) return null;
  body.querySelector(".research-desk-refresh")?.remove();
  if (!out?.ok) {
    if (section) section.setAttribute("data-async-state", "error");
    const error = retryNoticeHtml(
      "researchFoundationsSection",
      out?.user_message || out?.error || "Foundations request failed.",
      hadContent,
    );
    if (hadContent) {
      renderFoundationsHost();
      body.insertAdjacentHTML("afterbegin", error);
    } else {
      _foundationsPayload = { status: "error", error: out?.user_message || out?.error || "Foundations request failed." };
      body.innerHTML = `${researchFoundationsHtml(_foundationsPayload, _foundationsUi)}${error}`;
    }
    bindRetry(body, refreshFoundationsDesk);
    return null;
  }
  _foundationsPayload = out.data || {};
  body.dataset.loaded = "1";
  body.dataset.loadedPath = "/api/research-desk/foundations";
  renderFoundationsHost();
  return _foundationsPayload;
}

function captureSourceCoverageFocus(body) {
  const active = document.activeElement;
  if (!active || !body.contains?.(active)) return { kind: "none" };
  const filter = active.getAttribute?.("data-rsc-filter");
  if (filter === "query") {
    return {
      kind: "query",
      caret: typeof active.selectionStart === "number" ? active.selectionStart : null,
    };
  }
  if (filter === "section" || filter === "status") {
    return { kind: "filter", attr: filter };
  }
  const sortKey = active.getAttribute?.("data-rsc-sort");
  if (sortKey) return { kind: "sort", key: sortKey };
  return { kind: "none" };
}

function renderSourceCoverageHost() {
  const body = host("researchSourceCoverageBody");
  const section = host("researchSourceCoverageSection");
  if (!body) return;
  const focus = captureSourceCoverageFocus(body);
  body.innerHTML = researchSourceCoverageHtml(_sourceCoveragePayload, _sourceCoverageUi);
  bindResearchSourceCoverage(body, {
    onFilterChange(next) {
      _sourceCoverageUi = {
        ..._sourceCoverageUi,
        section: String(next?.section || "all"),
        statusFilter: String(next?.statusFilter || "all"),
        query: String(next?.query || ""),
      };
      renderSourceCoverageHost();
    },
    onSortChange(sortKey) {
      const key = String(sortKey || "label");
      const same = _sourceCoverageUi.sortKey === key;
      _sourceCoverageUi = {
        ..._sourceCoverageUi,
        sortKey: key,
        sortDir: same && _sourceCoverageUi.sortDir === "asc" ? "desc" : "asc",
      };
      renderSourceCoverageHost();
    },
    onDocsToggle(open) {
      _sourceCoverageUi = { ..._sourceCoverageUi, docsOpen: Boolean(open) };
    },
  });
  if (section && _sourceCoveragePayload) {
    const status = String(_sourceCoveragePayload.status || "");
    section.setAttribute("data-async-state", status === "unavailable" || status === "error" ? "error" : "success");
  }
  if (focus.kind === "query") restoreControlFocus(body, "[data-rsc-filter='query']", focus.caret);
  if (focus.kind === "filter" && focus.attr) restoreControlFocus(body, `[data-rsc-filter='${focus.attr}']`);
  if (focus.kind === "sort" && focus.key) restoreControlFocus(body, `[data-rsc-sort='${focus.key}']`);
  mountDataRepairCard(body);
}

export async function refreshSourceCoverageDesk() {
  const body = host("researchSourceCoverageBody");
  const section = host("researchSourceCoverageSection");
  if (!body) return null;
  ensureStylesheet(RESEARCH_SOURCE_COVERAGE_CSS_HREF, "data-research-source-coverage-css");
  mountBenchmarkQualificationHost();
  void loadBenchmarkQualification();
  dropPayloadsForNewCutoff();
  const gen = ++_sourceCoverageGen;
  const path = withDeskAsOf("/api/research-desk/source-coverage");
  const hadContent = Boolean(_sourceCoveragePayload) && body.dataset.loaded === "1";
  if (section) section.setAttribute("data-async-state", hadContent ? "success" : "loading");
  if (!hadContent) body.innerHTML = deskLoadingHtml("Measuring cached research inputs.");
  else body.insertAdjacentHTML("afterbegin", `<p class="muted research-desk-refresh">Refreshing cached source coverage…</p>`);
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _sourceCoverageGen) return null;
  body.querySelector(".research-desk-refresh")?.remove();
  if (!out?.ok) {
    if (section) section.setAttribute("data-async-state", "error");
    const error = retryNoticeHtml(
      "researchSourceCoverageSection",
      out?.user_message || out?.error || "Source coverage request failed.",
      hadContent,
    );
    if (hadContent) {
      renderSourceCoverageHost();
      body.insertAdjacentHTML("afterbegin", error);
    } else {
      _sourceCoveragePayload = {
        status: "error",
        error: out?.user_message || out?.error || "Source coverage request failed.",
      };
      body.innerHTML = `${researchSourceCoverageHtml(_sourceCoveragePayload, _sourceCoverageUi)}${error}`;
    }
    bindRetry(body, refreshSourceCoverageDesk);
    void loadDataRepairReadiness();
    return null;
  }
  _sourceCoveragePayload = out.data || {};
  body.dataset.loaded = "1";
  body.dataset.loadedPath = path;
  renderSourceCoverageHost();
  void loadDataRepairReadiness();
  return _sourceCoveragePayload;
}

function terrainPath() {
  const horizon = [1, 5, 20].includes(Number(_terrainUi.horizon)) ? Number(_terrainUi.horizon) : 1;
  const params = new URLSearchParams();
  params.set("horizon", String(horizon));
  const selected = String(_terrainUi.selectedTicker || "").trim().toUpperCase();
  if (selected && MARKET_TERRAIN_SELECTED.has(selected)) params.set("selected", selected);
  return withDeskAsOf(`/api/research-desk/market-terrain?${params.toString()}`);
}

function captureTerrainFocus(body) {
  const active = document.activeElement;
  if (!active || !body.contains?.(active)) return { kind: "none" };
  if (active.name === "marketTerrainHorizon" || active.name === "marketTerrainMode") {
    return { kind: "named", name: active.name, value: active.value };
  }
  const filter = active.getAttribute?.("data-mt-filter");
  if (filter) return { kind: "filter", attr: filter };
  const sandbox = active.getAttribute?.("data-mt-sandbox-field");
  if (sandbox) {
    return {
      kind: "sandbox",
      attr: sandbox,
      caret: typeof active.selectionStart === "number" ? active.selectionStart : null,
    };
  }
  const selected = active.getAttribute?.("data-mt-select");
  if (selected) return { kind: "select", ticker: selected };
  return { kind: "none" };
}

function restoreTerrainFocus(body, focus) {
  if (!focus || focus.kind === "none") return;
  if (focus.kind === "named") {
    restoreControlFocus(body, `[name="${focus.name}"][value="${focus.value}"]`);
    return;
  }
  if (focus.kind === "filter") restoreControlFocus(body, `[data-mt-filter="${focus.attr}"]`);
  if (focus.kind === "sandbox") restoreControlFocus(body, `[data-mt-sandbox-field="${focus.attr}"]`, focus.caret);
  if (focus.kind === "select") restoreControlFocus(body, `[data-mt-select="${focus.ticker}"]`);
}

function downloadTerrainBlob(payload, filename) {
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

function renderMarketTerrainHost() {
  const body = host("researchMarketTerrainBody");
  const section = host("researchMarketTerrainSection");
  if (!body) return;
  const focus = captureTerrainFocus(body);
  body.innerHTML = marketTerrainHtml(_terrainPayload || { status: "loading" }, _terrainUi);
  bindMarketTerrain(body, {
    onHorizonChange(horizon) {
      const next = [1, 5, 20].includes(Number(horizon)) ? Number(horizon) : 1;
      if (next === _terrainUi.horizon && _terrainPayload?.horizon_sessions === next) {
        renderMarketTerrainHost();
        return;
      }
      _terrainUi = { ..._terrainUi, horizon: next };
      void refreshMarketTerrainDesk();
    },
    onModeChange(mode) {
      _terrainUi = { ..._terrainUi, mode: mode === "sandbox" ? "sandbox" : "measured" };
      renderMarketTerrainHost();
    },
    onFilterChange(next) {
      _terrainUi = {
        ..._terrainUi,
        family: String(next?.family || "all"),
        signFilter: String(next?.signFilter || "all"),
        view: next?.view === "bars" ? "bars" : "terrain",
        mode: next?.mode === "sandbox" ? "sandbox" : "measured",
      };
      renderMarketTerrainHost();
    },
    onSelectTicker(ticker) {
      const symbol = String(ticker || "").trim().toUpperCase();
      _terrainUi = {
        ..._terrainUi,
        selectedTicker: MARKET_TERRAIN_SELECTED.has(symbol) ? symbol : "",
        sandboxTicker: MARKET_TERRAIN_SELECTED.has(symbol) ? symbol : _terrainUi.sandboxTicker,
      };
      renderMarketTerrainHost();
    },
    onCompareToggle(ticker) {
      const symbol = String(ticker || "").trim().toUpperCase();
      if (!MARKET_TERRAIN_SELECTED.has(symbol)) return;
      const current = Array.isArray(_terrainUi.compareTickers) ? _terrainUi.compareTickers : [];
      const next = current.includes(symbol) ? current.filter((item) => item !== symbol) : current.concat(symbol);
      _terrainUi = { ..._terrainUi, compareTickers: next };
      renderMarketTerrainHost();
    },
    onSandboxChange(form) {
      _terrainUi = {
        ..._terrainUi,
        marketShock: form?.marketShock ?? "",
        sectorShock: form?.sectorShock ?? "",
        sandboxTicker: form?.sandboxTicker ?? _terrainUi.sandboxTicker,
      };
      renderMarketTerrainHost();
    },
    onSandboxApply(form) {
      _terrainUi = {
        ..._terrainUi,
        mode: "sandbox",
        marketShock: form?.marketShock ?? "",
        sectorShock: form?.sectorShock ?? "",
        sandboxTicker: form?.sandboxTicker ?? _terrainUi.sandboxTicker,
      };
      renderMarketTerrainHost();
    },
    onExport(kind) {
      const exportKind = kind === "hypothetical" ? "hypothetical" : "measured";
      const payload = buildMarketTerrainExport(_terrainPayload || {}, { ..._terrainUi, exportKind });
      downloadTerrainBlob(payload, exportKind === "hypothetical" ? "market-terrain-hypothetical.json" : "market-terrain-measured.json");
    },
  });
  if (section && _terrainPayload) {
    const status = String(_terrainPayload.status || "");
    section.setAttribute("data-async-state", status === "unavailable" || status === "error" || status === "invalid" ? "error" : "success");
  }
  restoreTerrainFocus(body, focus);
  mountMacroSourcesHost();
  mountMacroBrief(body);
}

export async function refreshMarketTerrainDesk() {
  const body = host("researchMarketTerrainBody");
  const section = host("researchMarketTerrainSection");
  if (!body) return null;
  ensureStylesheet(MARKET_TERRAIN_CSS_HREF, "data-market-terrain-css");
  dropPayloadsForNewCutoff();
  const gen = ++_terrainGen;
  const path = terrainPath();
  const hadContent = Boolean(_terrainPayload) && body.dataset.loaded === "1" && body.dataset.loadedPath === path;
  if (section) section.setAttribute("data-async-state", hadContent ? "success" : "loading");
  if (!hadContent) body.innerHTML = marketTerrainHtml({ status: "loading" }, _terrainUi);
  else body.insertAdjacentHTML("afterbegin", `<p class="muted research-desk-refresh">Refreshing cached market terrain…</p>`);
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _terrainGen) return null;
  body.querySelector(".research-desk-refresh")?.remove();
  if (!out?.ok) {
    if (section) section.setAttribute("data-async-state", "error");
    const error = retryNoticeHtml(
      "researchMarketTerrainSection",
      out?.user_message || out?.error || "Market terrain request failed.",
      hadContent,
    );
    if (hadContent) {
      renderMarketTerrainHost();
      body.insertAdjacentHTML("afterbegin", error);
    } else {
      _terrainPayload = { status: "error", error: out?.user_message || out?.error || "Market terrain request failed." };
      body.innerHTML = `${marketTerrainHtml(_terrainPayload, _terrainUi)}${error}`;
    }
    bindRetry(body, refreshMarketTerrainDesk);
    mountMacroSourcesHost();
    mountMacroBrief(body);
    void loadMacroSources();
    return null;
  }
  _terrainPayload = out.data || {};
  body.dataset.loaded = "1";
  body.dataset.loadedPath = path;
  renderMarketTerrainHost();
  void loadMacroSources();
  void loadMacroBrief(body, terrainMacroAsOf(_terrainPayload));
  return _terrainPayload;
}

function ensureValuationState() {
  if (!_valuationState) _valuationState = createBlankWorkbookSet();
  if (!_valuationUi) _valuationUi = defaultValuationUiState();
}

export function createValuationPrefillHostState(selectedId = "") {
  return {
    gen: 0,
    selectedId: String(selectedId || ""),
    target: null,
    ticker: "",
    asOf: "",
    payload: null,
    error: null,
    loading: false,
    selected: {},
  };
}

export function invalidateValuationPrefillHost(host, { keepInputs = true } = {}) {
  const current = host && typeof host === "object" ? host : createValuationPrefillHostState();
  return {
    ...current,
    gen: Number(current.gen || 0) + 1,
    target: null,
    payload: null,
    error: null,
    loading: false,
    selected: {},
    ticker: keepInputs ? String(current.ticker || "") : "",
    asOf: keepInputs ? String(current.asOf || "") : "",
  };
}

export function beginValuationPrefillRequest(host, { ticker, asOf, selectedId } = {}) {
  const current = host && typeof host === "object" ? host : createValuationPrefillHostState(selectedId);
  const nextTicker = String(ticker || "")
    .trim()
    .toUpperCase();
  const nextAsOf = String(asOf || "").trim();
  const nextSelected = String(selectedId || current.selectedId || "");
  const gen = Number(current.gen || 0) + 1;
  const cleared = {
    ...current,
    gen,
    selectedId: nextSelected,
    ticker: nextTicker,
    asOf: nextAsOf,
    target: null,
    payload: null,
    error: null,
    loading: false,
    selected: {},
  };
  if (!PREFILL_TICKER_RE.test(nextTicker) || !PREFILL_ASOF_RE.test(nextAsOf) || !nextSelected) {
    return {
      ...cleared,
      error: "Enter an allowlisted ticker and an exact YYYY-MM-DD as-of date.",
    };
  }
  return {
    ...cleared,
    loading: true,
    target: { selectedId: nextSelected, ticker: nextTicker, asOf: nextAsOf, gen },
  };
}

export function acceptValuationPrefillResponse(host, { gen, payload, selectedId, ok = true, error = null } = {}) {
  const current = host && typeof host === "object" ? host : createValuationPrefillHostState();
  if (gen !== current.gen) return current;
  if (!current.target || current.target.gen !== gen) return current;
  const currentSelected = String(selectedId || current.selectedId || "");
  if (currentSelected !== current.target.selectedId || String(current.selectedId || "") !== current.target.selectedId) {
    return {
      ...current,
      loading: false,
      payload: null,
      target: null,
      selected: {},
      error: null,
    };
  }
  if (!ok) {
    return {
      ...current,
      loading: false,
      payload: null,
      selected: {},
      error: error || "Prefill request failed.",
    };
  }
  const gotTicker = String(payload?.ticker || "")
    .trim()
    .toUpperCase();
  const gotAsOf = String(payload?.as_of || "").trim();
  if (gotTicker !== current.target.ticker || gotAsOf !== current.target.asOf) {
    return {
      ...current,
      loading: false,
      payload: null,
      selected: {},
      error: "Prefill response did not match the requested ticker and as-of date.",
    };
  }
  return {
    ...current,
    loading: false,
    payload: payload || {},
    error: null,
    selected: {},
  };
}

export function canApplyValuationPrefill(host, { companyId, selectedId, payload } = {}) {
  const current = host && typeof host === "object" ? host : createValuationPrefillHostState();
  const target = current.target;
  const currentPayload = payload || current.payload;
  if (!target || !currentPayload || current.loading) return false;
  if (String(companyId || "") !== String(target.selectedId || "")) return false;
  if (String(selectedId || "") !== String(target.selectedId || "")) return false;
  if (String(current.selectedId || "") !== String(target.selectedId || "")) return false;
  const gotTicker = String(currentPayload.ticker || "")
    .trim()
    .toUpperCase();
  const gotAsOf = String(currentPayload.as_of || "").trim();
  return gotTicker === target.ticker && gotAsOf === target.asOf;
}

export function safePrefillApplyFieldIds(payload, fieldIds) {
  const wanted = Array.isArray(fieldIds) ? fieldIds.filter(Boolean) : [];
  const blocked = new Set(PREFILL_BLOCKED_FIELDS);
  const hostBlocked = payload?.host_apply?.blocked_fields;
  if (Array.isArray(hostBlocked)) {
    for (const name of hostBlocked) blocked.add(String(name));
  }
  if (payload?.share_price_basis?.mismatch === true || payload?.host_apply?.share_auto_apply === false) {
    blocked.add("coverShares");
    blocked.add("dilutedSharesWeightedAverage");
  }
  if (payload?.host_apply?.other_claims_auto_apply === false) blocked.add("otherClaims");
  const candidates = payload?.candidates && typeof payload.candidates === "object" ? payload.candidates : {};
  return wanted.filter((id) => {
    if (blocked.has(id)) return false;
    const row = candidates[id];
    if (row && (row.auto_apply === false || row.applicable === false || row.stale === true)) return false;
    return true;
  });
}

export function applyValuationPrefillIfCurrent({ host, state, companyId, fieldIds } = {}) {
  const currentHost = host && typeof host === "object" ? host : createValuationPrefillHostState();
  const currentState = state && typeof state === "object" ? state : createBlankWorkbookSet();
  if (
    !canApplyValuationPrefill(currentHost, {
      companyId,
      selectedId: currentState.selectedId,
      payload: currentHost.payload,
    })
  ) {
    return { applied: false, host: currentHost, state: currentState, reason: "stale_prefill_target" };
  }
  const safeIds = safePrefillApplyFieldIds(currentHost.payload, fieldIds);
  if (!safeIds.length) {
    return { applied: false, host: currentHost, state: currentState, reason: "no_safe_fields" };
  }
  return {
    applied: true,
    host: { ...currentHost, selected: {} },
    state: reduceValuationWorkbook(currentState, {
      type: "prefillApply",
      payload: currentHost.payload,
      fieldIds: safeIds,
    }),
    reason: null,
  };
}

function snapshotValuationPrefillHost() {
  return {
    gen: _valuationPrefillGen,
    selectedId: String(_valuationState?.selectedId || ""),
    target: _valuationPrefillTarget,
    ticker: String(_valuationUi?.prefillTicker || ""),
    asOf: String(_valuationUi?.prefillAsOf || ""),
    payload: _valuationUi?.prefillPayload || null,
    error: _valuationUi?.prefillError || null,
    loading: _valuationUi?.prefillLoading === true,
    selected: _valuationUi?.prefillSelected && typeof _valuationUi.prefillSelected === "object" ? _valuationUi.prefillSelected : {},
  };
}

function commitValuationPrefillHost(host) {
  _valuationPrefillGen = Number(host?.gen || 0);
  _valuationPrefillTarget = host?.target || null;
  _valuationUi = {
    ...(_valuationUi || defaultValuationUiState()),
    prefillTicker: String(host?.ticker || ""),
    prefillAsOf: String(host?.asOf || ""),
    prefillPayload: host?.payload || null,
    prefillError: host?.error || null,
    prefillSelected: host?.selected && typeof host.selected === "object" ? host.selected : {},
    prefillLoading: host?.loading === true,
  };
}

function invalidateValuationPrefillPreview({ keepInputs = true } = {}) {
  ensureValuationState();
  commitValuationPrefillHost(
    invalidateValuationPrefillHost(
      { ...snapshotValuationPrefillHost(), selectedId: String(_valuationState?.selectedId || "") },
      { keepInputs },
    ),
  );
}

function valuationUiForRender() {
  const ui = { ...(_valuationUi || defaultValuationUiState()) };
  const selectedId = String(_valuationState?.selectedId || "");
  const target = _valuationPrefillTarget;
  if (!target || target.selectedId !== selectedId) {
    ui.prefillPayload = null;
    return ui;
  }
  if (ui.prefillPayload) {
    const ticker = String(ui.prefillPayload.ticker || "")
      .trim()
      .toUpperCase();
    const asOf = String(ui.prefillPayload.as_of || "").trim();
    if (ticker !== target.ticker || asOf !== target.asOf) ui.prefillPayload = null;
  }
  return ui;
}

function captureValuationFocus(body) {
  const active = document.activeElement;
  if (!active || !body.contains?.(active)) return { kind: "none" };
  const field = active.getAttribute?.("data-vw-field");
  if (field) {
    return {
      kind: "field",
      path: field,
      company: active.getAttribute("data-vw-company") || "",
      caret: typeof active.selectionStart === "number" ? active.selectionStart : null,
    };
  }
  if (active.getAttribute?.("data-vw-prefill-ticker") != null) {
    return {
      kind: "prefill-ticker",
      caret: typeof active.selectionStart === "number" ? active.selectionStart : null,
    };
  }
  if (active.getAttribute?.("data-vw-prefill-asof") != null) {
    return {
      kind: "prefill-asof",
      caret: typeof active.selectionStart === "number" ? active.selectionStart : null,
    };
  }
  const select = active.getAttribute?.("data-vw-select");
  if (select) return { kind: "select", id: select };
  return { kind: "none" };
}

function restoreValuationFocus(body, focus) {
  if (!focus || focus.kind === "none") return;
  if (focus.kind === "field") {
    restoreControlFocus(body, `[data-vw-field="${focus.path}"][data-vw-company="${focus.company}"]`, focus.caret);
    return;
  }
  if (focus.kind === "prefill-ticker") restoreControlFocus(body, "[data-vw-prefill-ticker]", focus.caret);
  if (focus.kind === "prefill-asof") restoreControlFocus(body, "[data-vw-prefill-asof]", focus.caret);
  if (focus.kind === "select") restoreControlFocus(body, `[data-vw-select="${focus.id}"]`);
}

function renderValuationWorkbookHost() {
  const body = host("researchValuationWorkbookBody");
  const section = host("researchValuationWorkbookSection");
  if (!body) return;
  ensureValuationState();
  const focus = captureValuationFocus(body);
  const renderUi = valuationUiForRender();
  body.innerHTML = valuationWorkbookHtml(_valuationState, renderUi);
  body.setAttribute("data-vw-selected", String(_valuationState.selectedId || ""));
  body.setAttribute("data-prefill-loading", renderUi.prefillLoading === true ? "true" : "false");
  bindValuationWorkbook(body, {
    onSelectCompany(id) {
      _valuationState = reduceValuationWorkbook(_valuationState, { type: "select", id });
      invalidateValuationPrefillPreview();
      renderValuationWorkbookHost();
    },
    onAddCompany() {
      _valuationState = reduceValuationWorkbook(_valuationState, { type: "add" });
      invalidateValuationPrefillPreview();
      renderValuationWorkbookHost();
    },
    onRemoveCompany() {
      _valuationState = reduceValuationWorkbook(_valuationState, { type: "remove", id: _valuationState.selectedId });
      invalidateValuationPrefillPreview();
      renderValuationWorkbookHost();
    },
    onFieldChange(event) {
      _valuationState = reduceValuationWorkbook(_valuationState, {
        type: "field",
        companyId: event?.companyId,
        path: event?.path,
        raw: event?.raw,
      });
      renderValuationWorkbookHost();
    },
    onLoadDemo() {
      _valuationState = reduceValuationWorkbook(_valuationState, { type: "loadDemo" });
      invalidateValuationPrefillPreview();
      renderValuationWorkbookHost();
    },
    onLoadBlank() {
      _valuationState = reduceValuationWorkbook(_valuationState, { type: "loadBlank" });
      _valuationUi = defaultValuationUiState();
      invalidateValuationPrefillPreview({ keepInputs: false });
      renderValuationWorkbookHost();
    },
    onExport() {
      downloadWorkbookSet(_valuationState);
    },
    onImportText(text) {
      const parsed = parseWorkbookSetText(text);
      _valuationUi = {
        ..._valuationUi,
        importPreview: parsed.ok ? parsed.preview : null,
        importError: parsed.ok ? null : parsed.error || "Import failed.",
      };
      renderValuationWorkbookHost();
    },
    onImportConfirm() {
      if (_valuationUi?.importPreview) {
        _valuationState = reduceValuationWorkbook(_valuationState, { type: "replace", preview: _valuationUi.importPreview });
      }
      _valuationUi = { ..._valuationUi, importPreview: null, importError: null };
      invalidateValuationPrefillPreview();
      renderValuationWorkbookHost();
    },
    onImportCancel() {
      _valuationUi = { ..._valuationUi, importPreview: null, importError: null };
      renderValuationWorkbookHost();
    },
    onProjectionCase(caseKey) {
      _valuationUi = { ..._valuationUi, projectionCase: caseKey === "marketCase" ? "marketCase" : "insideView" };
      renderValuationWorkbookHost();
    },
    onPrefillRequest(request) {
      void requestValuationPrefillCandidates(request);
    },
    onPrefillSelect(event) {
      const fieldId = String(event?.fieldId || "");
      if (!fieldId) return;
      if (!_valuationPrefillTarget || _valuationPrefillTarget.selectedId !== String(_valuationState.selectedId || "")) {
        renderValuationWorkbookHost();
        return;
      }
      _valuationUi = {
        ..._valuationUi,
        prefillSelected: { ...(_valuationUi.prefillSelected || {}), [fieldId]: event?.checked === true },
      };
      renderValuationWorkbookHost();
    },
    onPrefillApply(event) {
      const fieldIds = Array.isArray(event?.fieldIds) ? event.fieldIds.filter(Boolean) : [];
      const hostState = snapshotValuationPrefillHost();
      const result = applyValuationPrefillIfCurrent({
        host: hostState,
        state: _valuationState,
        companyId: event?.companyId,
        fieldIds,
      });
      if (!result.applied) {
        if (result.reason === "stale_prefill_target") {
          invalidateValuationPrefillPreview();
          _valuationUi = {
            ..._valuationUi,
            prefillError: "Prefill preview is stale for the selected company, ticker, or as-of date.",
          };
        }
        renderValuationWorkbookHost();
        return;
      }
      _valuationState = result.state;
      commitValuationPrefillHost(result.host);
      renderValuationWorkbookHost();
    },
    onPrefillCancel() {
      invalidateValuationPrefillPreview();
      renderValuationWorkbookHost();
    },
  });
  if (section) section.setAttribute("data-async-state", "success");
  restoreValuationFocus(body, focus);
}

export async function requestValuationPrefillCandidates(request = {}) {
  ensureValuationState();
  const started = beginValuationPrefillRequest(snapshotValuationPrefillHost(), {
    ticker: request?.ticker,
    asOf: request?.asOf,
    selectedId: _valuationState.selectedId,
  });
  commitValuationPrefillHost(started);
  renderValuationWorkbookHost();
  if (!started.target) return null;
  const gen = started.gen;
  const target = started.target;
  const path = `/api/research-desk/valuation-prefill?ticker=${encodeURIComponent(target.ticker)}&as_of=${encodeURIComponent(target.asOf)}`;
  let out;
  try {
    out = deskCutoffAllows(target.asOf)
      ? await api.get(path, { timeoutMs: 60000 })
      : { ok: false, error: withheldReason(target.asOf) };
  } catch {
    out = { ok: false, error: "Prefill request failed." };
  }
  if (gen !== _valuationPrefillGen) return null;
  const accepted = acceptValuationPrefillResponse(snapshotValuationPrefillHost(), {
    gen,
    payload: out?.data,
    selectedId: _valuationState.selectedId,
    ok: out?.ok === true,
    error: out?.user_message || out?.error || "Prefill request failed.",
  });
  if (accepted.gen !== gen) return null;
  commitValuationPrefillHost(accepted);
  renderValuationWorkbookHost();
  return accepted.payload;
}

export async function refreshValuationWorkbookDesk() {
  const body = host("researchValuationWorkbookBody");
  const section = host("researchValuationWorkbookSection");
  if (!body) return null;
  ensureStylesheet(VALUATION_WORKBOOK_CSS_HREF, "data-valuation-workbook-css");
  ensureValuationState();
  if (section) section.setAttribute("data-async-state", "success");
  renderValuationWorkbookHost();
  mountTickerContextDestinationChrome("valuation");
  return _valuationState;
}

const RESEARCH_ASOF_RE = /^\d{4}-\d{2}-\d{2}$/;
const RESEARCH_TICKER_RE = /^[A-Z][A-Z0-9.-]{0,9}$/;
export const RESEARCH_PREVIEW_HREF = "http://127.0.0.1:8183/";
export const WATCHLIST_MARKET_DATA_PATH = "/api/research-desk/watchlist-market-data";
export const MACRO_SOURCES_PATH = "/api/research-desk/macro-sources";
export const MACRO_SUPPLEMENT_PATH = "/api/data/macro";
const RESEARCH_UPGRADE_TEXT = "Dashboard backend awaits approved safe upgrade.";

export function exactResearchAsOf(value) {
  if (typeof value !== "string") return "";
  const text = value.trim();
  if (!RESEARCH_ASOF_RE.test(text)) return "";
  const year = Number(text.slice(0, 4));
  const month = Number(text.slice(5, 7));
  const day = Number(text.slice(8, 10));
  const stamp = new Date(Date.UTC(year, month - 1, day));
  if (stamp.getUTCFullYear() !== year || stamp.getUTCMonth() !== month - 1 || stamp.getUTCDate() !== day) return "";
  return text;
}

export function watchlistMarketDataPath(tickers, asOf) {
  const cutoff = exactResearchAsOf(asOf);
  const list = [];
  const seen = new Set();
  for (const raw of Array.isArray(tickers) ? tickers : []) {
    const ticker = String(raw || "")
      .trim()
      .toUpperCase();
    if (!RESEARCH_TICKER_RE.test(ticker) || seen.has(ticker)) continue;
    seen.add(ticker);
    list.push(ticker);
  }
  if (!cutoff || !list.length) return "";
  return `${WATCHLIST_MARKET_DATA_PATH}?tickers=${list.join(",")}&as_of=${cutoff}`;
}

export function macroSourcesPath(asOf) {
  const cutoff = exactResearchAsOf(asOf);
  return cutoff ? `${MACRO_SOURCES_PATH}?as_of=${cutoff}` : "";
}

export function terrainMacroAsOf(payload) {
  if (!payload || typeof payload !== "object") return "";
  return exactResearchAsOf(payload.as_of) || exactResearchAsOf(payload.session_date) || "";
}

export function unwrapResearchDeskRoute(out) {
  if (!out || out.ok !== true) {
    return {
      ok: false,
      status: out?.status ?? null,
      payload: null,
      reason: out?.user_message || out?.error || "Request failed.",
    };
  }
  const data = out.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    return { ok: false, status: out.status ?? 200, payload: null, reason: "Response data was missing." };
  }
  return { ok: true, status: out.status ?? 200, payload: data, reason: "" };
}

export function researchBackendUpgradeHtml() {
  return `<aside class="research-desk-upgrade" data-research-backend-upgrade="1" role="status">
    <p>${RESEARCH_UPGRADE_TEXT}</p>
    <p><a href="${RESEARCH_PREVIEW_HREF}" rel="noreferrer">Open the local 8183 research-only preview</a></p>
  </aside>`;
}

export const RELATIONSHIP_STUDY_PATH = "/api/research-desk/relationship-study";
export const RELATIONSHIP_STUDY_FIXED_FIVE = Object.freeze(["AAPL", "NVDA", "CVX", "CAT", "WMT"]);
export const RELATIONSHIP_STUDY_REVIEWED_NAMES = Object.freeze(["AAPL", "NVDA", "CVX", "CAT", "WMT", "SPY"]);
export const RESEARCH_RELATIONSHIP_STUDY_PANEL_CSS_HREF = "/static/researchRelationshipStudyPanel.css";

export function relationshipStudyRequestedTickers(includeSpy = false) {
  return includeSpy ? [...RELATIONSHIP_STUDY_FIXED_FIVE, "SPY"] : [...RELATIONSHIP_STUDY_FIXED_FIVE];
}

export function relationshipStudyPath(includeSpy = false, asOf = RESEARCH_RELATIONSHIP_FIXED_AS_OF) {
  const cutoff = exactResearchAsOf(asOf);
  if (cutoff !== RESEARCH_RELATIONSHIP_FIXED_AS_OF) return "";
  const tickers = relationshipStudyRequestedTickers(includeSpy === true);
  if (tickers.some((name) => !RELATIONSHIP_STUDY_REVIEWED_NAMES.includes(name))) return "";
  return `${RELATIONSHIP_STUDY_PATH}?tickers=${tickers.join(",")}&as_of=${cutoff}`;
}

export function createRelationshipStudyLoadGate() {
  let gen = 0;
  let path = "";
  return {
    begin(nextPath) {
      gen += 1;
      path = String(nextPath || "");
      return { gen, path };
    },
    invalidate() {
      gen += 1;
      path = "";
      return { gen, path };
    },
    current() {
      return { gen, path };
    },
    isCurrent(token) {
      return Boolean(token && token.gen === gen && token.path === path);
    },
  };
}

export function classifyRelationshipStudyPayload(payload, { tickers, asOf } = {}) {
  const gate = validateRelationshipStudyPayload(payload);
  if (!gate.ok) return gate;
  if (payload.authorization !== "operator") {
    return { ok: false, reason: "authorization_mismatch", status: "unavailable" };
  }
  const expectedAsOf = exactResearchAsOf(asOf) || RESEARCH_RELATIONSHIP_FIXED_AS_OF;
  if (payload.as_of !== expectedAsOf) {
    return { ok: false, reason: "response_identity_mismatch", status: "unavailable" };
  }
  const expected = Array.isArray(tickers) ? tickers.map((name) => String(name || "").trim().toUpperCase()) : [];
  if (expected.length && (!Array.isArray(payload.tickers) || payload.tickers.join() !== expected.join())) {
    return { ok: false, reason: "response_identity_mismatch", status: "unavailable" };
  }
  return gate;
}

export function relationshipStudyUnavailableHtml(reason) {
  const text = htmlText(reason || "Relationship study is unavailable.");
  return `<section class="research-relationship-study" data-rrs-status="unavailable" aria-labelledby="rrs-heading">
    <header class="rrs-hero">
      <p class="rrs-kicker">CIO Relationships</p>
      <h2 id="rrs-heading">Pairwise return relationships</h2>
      <p class="rrs-banner" role="status">${text} This is not a measured zero. No fallback matrix is shown.</p>
    </header>
  </section>`;
}

export function relationshipStudyUpgradeHtml() {
  return `<section class="research-relationship-study" data-rrs-status="unavailable" aria-labelledby="rrs-heading">
    <header class="rrs-hero">
      <p class="rrs-kicker">CIO Relationships</p>
      <h2 id="rrs-heading">Pairwise return relationships</h2>
      <p class="rrs-banner" role="status">This dashboard backend is an older deployment and does not expose GET /api/research-desk/relationship-study. No fallback matrix is shown.</p>
    </header>
  </section>`;
}

export function relationshipStudyLoadingHtml() {
  const names = relationshipStudyRequestedTickers(_relationshipIncludeSpy).join(", ");
  return `<p class="muted" role="status">Loading reviewed relationship study for ${htmlText(names)}.</p>`;
}

function currentRelationshipTheme() {
  if (typeof document === "undefined") return "";
  const value =
    document.documentElement?.dataset?.colorTheme ||
    document.body?.dataset?.colorTheme ||
    "";
  return value === "dark" || value === "light" ? value : "";
}

function relationshipStudyPickerHtml() {
  const spyChecked = _relationshipIncludeSpy ? " checked" : "";
  const names = RELATIONSHIP_STUDY_FIXED_FIVE.map(
    (name) => `<label class="rrs-panel-name"><input type="checkbox" checked disabled value="${name}" /> ${name}</label>`,
  ).join("");
  return `<form id="researchRelationshipStudyForm" class="rrs-panel-picker" data-research-relationship-picker="1">
    <fieldset>
      <legend>Reviewed names only</legend>
      <p class="muted">Exact fixed five. Optional SPY. No holdings, scan, or further names.</p>
      <div class="rrs-panel-names">${names}
        <label class="rrs-panel-name"><input type="checkbox" id="researchRelationshipStudySpy" name="spy"${spyChecked} /> SPY</label>
      </div>
    </fieldset>
  </form>`;
}

function mountRelationshipStudyHost() {
  const section = document.getElementById("researchDriverStudiesSection");
  if (!section) return null;
  ensureStylesheet(RESEARCH_RELATIONSHIP_STUDY_CSS_HREF, "data-research-relationship-study-css");
  ensureStylesheet(RESEARCH_RELATIONSHIP_STUDY_PANEL_CSS_HREF, "data-research-relationship-study-panel-css");
  let hostEl = section.querySelector("#researchRelationshipStudyHost");
  if (!hostEl) {
    section.insertAdjacentHTML(
      "beforeend",
      `<section id="researchRelationshipStudyHost" class="research-relationship-study-host" data-research-relationship-study-host="1" aria-labelledby="researchRelationshipStudyHeading">
        <h3 id="researchRelationshipStudyHeading">CIO Relationships</h3>
        <div id="researchRelationshipStudyPicker"></div>
        <div id="researchRelationshipStudyBody" aria-live="polite"></div>
      </section>`,
    );
    hostEl = section.querySelector("#researchRelationshipStudyHost");
  }
  if (!hostEl) return null;
  const theme = currentRelationshipTheme();
  if (theme) hostEl.setAttribute("data-rrs-theme", theme);
  else hostEl.removeAttribute("data-rrs-theme");
  const picker = hostEl.querySelector("#researchRelationshipStudyPicker");
  if (picker && !picker.dataset.bound) {
    picker.innerHTML = relationshipStudyPickerHtml();
    picker.dataset.bound = "1";
    picker.querySelector("#researchRelationshipStudySpy")?.addEventListener("change", (event) => {
      _relationshipIncludeSpy = event.currentTarget?.checked === true;
      _relationshipUi = { metric: "raw", left: "", right: "", theme: currentRelationshipTheme() };
      void loadRelationshipStudy({ force: true });
    });
  } else if (picker) {
    const spy = picker.querySelector("#researchRelationshipStudySpy");
    if (spy) spy.checked = _relationshipIncludeSpy;
  }
  paintRelationshipStudyHost();
  return hostEl;
}

function paintRelationshipStudyHost() {
  const body = document.getElementById("researchRelationshipStudyBody");
  if (!body) return;
  const theme = currentRelationshipTheme();
  _relationshipUi.theme = theme;
  if (_relationshipStudyLoading && !_relationshipStudyPayload) {
    body.innerHTML = relationshipStudyLoadingHtml();
    return;
  }
  if (_relationshipStudyUpgrade) {
    body.innerHTML = `${researchBackendUpgradeHtml()}${relationshipStudyUpgradeHtml()}`;
    return;
  }
  if (_relationshipStudyError) {
    body.innerHTML = relationshipStudyUnavailableHtml(_relationshipStudyError);
    return;
  }
  if (!_relationshipStudyPayload) {
    body.innerHTML = relationshipStudyLoadingHtml();
    return;
  }
  body.innerHTML = researchRelationshipStudyHtml(_relationshipStudyPayload, _relationshipUi);
  bindResearchRelationshipStudy(body, _relationshipStudyPayload, _relationshipUi);
}

async function loadRelationshipStudy({ force = false } = {}) {
  mountRelationshipStudyHost();
  const tickers = relationshipStudyRequestedTickers(_relationshipIncludeSpy);
  const allowed = deskCutoffAllows(RESEARCH_RELATIONSHIP_FIXED_AS_OF);
  const path = allowed ? relationshipStudyPath(_relationshipIncludeSpy, RESEARCH_RELATIONSHIP_FIXED_AS_OF) : "";
  if (!path) {
    _relationshipStudyGen += 1;
    _relationshipStudyLoading = false;
    _relationshipStudyPayload = null;
    _relationshipStudyError = allowed
      ? "Relationship study needs the exact 2026-12-29 cutoff and reviewed names only."
      : withheldReason(RESEARCH_RELATIONSHIP_FIXED_AS_OF);
    _relationshipStudyUpgrade = false;
    paintRelationshipStudyHost();
    return null;
  }
  if (
    !force &&
    _relationshipStudyPayload &&
    _relationshipStudyPath === path &&
    !_relationshipStudyError &&
    !_relationshipStudyUpgrade
  ) {
    paintRelationshipStudyHost();
    return _relationshipStudyPayload;
  }
  const gen = ++_relationshipStudyGen;
  _relationshipStudyLoading = true;
  _relationshipStudyError = "";
  _relationshipStudyUpgrade = false;
  if (_relationshipStudyPath !== path) _relationshipStudyPayload = null;
  paintRelationshipStudyHost();
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _relationshipStudyGen) return null;
  _relationshipStudyLoading = false;
  if (out?.status === 404) {
    _relationshipStudyPayload = null;
    _relationshipStudyPath = path;
    _relationshipStudyUpgrade = true;
    _relationshipStudyError = "";
    paintRelationshipStudyHost();
    return null;
  }
  const unwrapped = unwrapResearchDeskRoute(out);
  if (!unwrapped.ok) {
    _relationshipStudyPayload = null;
    _relationshipStudyPath = path;
    _relationshipStudyError = unwrapped.reason || "Relationship study request failed.";
    paintRelationshipStudyHost();
    return null;
  }
  const classified = classifyRelationshipStudyPayload(unwrapped.payload, {
    tickers,
    asOf: RESEARCH_RELATIONSHIP_FIXED_AS_OF,
  });
  if (gen !== _relationshipStudyGen) return null;
  if (!classified.ok) {
    _relationshipStudyPayload = null;
    _relationshipStudyPath = path;
    _relationshipStudyError = classified.reason || unwrapped.payload?.reason || "Relationship study is unavailable.";
    paintRelationshipStudyHost();
    return null;
  }
  if (String(unwrapped.payload?.as_of || "") !== RESEARCH_RELATIONSHIP_FIXED_AS_OF) return null;
  if (!Array.isArray(unwrapped.payload?.tickers) || unwrapped.payload.tickers.join() !== tickers.join()) return null;
  _relationshipStudyPayload = unwrapped.payload;
  _relationshipStudyPath = path;
  _relationshipStudyError = "";
  _relationshipStudyUpgrade = false;
  paintRelationshipStudyHost();
  return _relationshipStudyPayload;
}

export const TAIL_RISK_EVIDENCE_PATH = "/api/research-desk/tail-risk-evidence";
export const BENCHMARK_QUALIFICATION_PATH = "/api/research-desk/benchmark-qualification-evidence";
export const RESEARCH_RISK_BENCHMARK_PANEL_CSS_HREF = "/static/researchRiskBenchmarkPanel.css";
const BENCHMARK_QUALIFICATION_FIXED_AS_OF = "2026-12-29";

export function tailRiskRequestedTickers(selected = RESEARCH_TAIL_RISK_TICKERS) {
  if (!Array.isArray(selected) || selected.length !== RESEARCH_TAIL_RISK_TICKERS.length) return [];
  const names = selected.map((name) => String(name || "").trim().toUpperCase());
  if (names.some((name, idx) => name !== RESEARCH_TAIL_RISK_TICKERS[idx])) return [];
  return [...RESEARCH_TAIL_RISK_TICKERS];
}

export function tailRiskEvidencePath(selected = RESEARCH_TAIL_RISK_TICKERS, asOf = RESEARCH_TAIL_RISK_FIXED_AS_OF) {
  const cutoff = exactResearchAsOf(asOf);
  if (cutoff !== RESEARCH_TAIL_RISK_FIXED_AS_OF) return "";
  const tickers = tailRiskRequestedTickers(selected);
  if (tickers.length !== RESEARCH_TAIL_RISK_TICKERS.length) return "";
  return `${TAIL_RISK_EVIDENCE_PATH}?tickers=${tickers.join(",")}&as_of=${cutoff}`;
}

export function benchmarkQualificationPath(asOf = BENCHMARK_QUALIFICATION_FIXED_AS_OF) {
  const cutoff = exactResearchAsOf(asOf);
  return cutoff === BENCHMARK_QUALIFICATION_FIXED_AS_OF
    ? `${BENCHMARK_QUALIFICATION_PATH}?as_of=${cutoff}`
    : "";
}

export function createEvidenceLoadGate() {
  let gen = 0;
  let path = "";
  return {
    begin(nextPath) {
      gen += 1;
      path = String(nextPath || "");
      return { gen, path };
    },
    isCurrent(token) {
      return Boolean(token && token.gen === gen && token.path === path);
    },
  };
}

export function classifyTailRiskEvidencePayload(payload, { tickers, asOf } = {}) {
  const gate = validateTailRiskEvidencePayload(payload);
  if (!gate.ok) return gate;
  if (payload.authorization !== "operator") {
    return { ok: false, reason: "authorization_mismatch", status: "unavailable" };
  }
  const expectedAsOf = exactResearchAsOf(asOf) || RESEARCH_TAIL_RISK_FIXED_AS_OF;
  if (payload.as_of !== expectedAsOf || payload.fixed_as_of !== expectedAsOf) {
    return { ok: false, reason: "response_identity_mismatch", status: "unavailable" };
  }
  const expected = tailRiskRequestedTickers(tickers ?? RESEARCH_TAIL_RISK_TICKERS);
  if (expected.length !== RESEARCH_TAIL_RISK_TICKERS.length) {
    return { ok: false, reason: "tickers_must_be_exact_five", status: "unavailable" };
  }
  if (!Array.isArray(payload.tickers) || payload.tickers.join() !== expected.join()) {
    return { ok: false, reason: "response_identity_mismatch", status: "unavailable" };
  }
  if (payload.forward_var !== false || payload.order_size !== false || payload.risk_capacity !== false) {
    return { ok: false, reason: "dishonest_claim_flags", status: "rejected" };
  }
  return gate;
}

export function classifyBenchmarkQualificationPayload(payload, { asOf } = {}) {
  const status = classifyBenchmarkQualificationStatus(payload);
  if (status !== "blocked") {
    return { ok: false, reason: payload?.reason || status || "unavailable", status };
  }
  if (payload.authorization !== "operator") {
    return { ok: false, reason: "authorization_mismatch", status: "unavailable" };
  }
  const expectedAsOf = exactResearchAsOf(asOf) || BENCHMARK_QUALIFICATION_FIXED_AS_OF;
  if (payload.as_of !== expectedAsOf) {
    return { ok: false, reason: "response_identity_mismatch", status: "unavailable" };
  }
  if (payload.qualification !== false || payload.certification !== false || payload.alpha_claim !== false) {
    return { ok: false, reason: "dishonest_claim_flags", status: "rejected" };
  }
  return { ok: true, reason: "", status: "blocked" };
}

export function tailRiskUnavailableHtml(reason) {
  const text = htmlText(reason || "Tail-risk evidence is unavailable.");
  return `<section class="research-tail-risk-evidence" data-rtr-status="unavailable" aria-labelledby="rtr-heading">
    <header class="rtr-hero">
      <p class="rtr-kicker">CIO Tail Risk</p>
      <h2 id="rtr-heading">Historic close-price tails</h2>
      <p class="rtr-banner" role="status">${text} This is not a measured zero. No fallback table is shown. Historic close-price tails are not VaR, order size, or a trade rank.</p>
    </header>
  </section>`;
}

export function tailRiskUpgradeHtml() {
  return `<section class="research-tail-risk-evidence" data-rtr-status="unavailable" aria-labelledby="rtr-heading">
    <header class="rtr-hero">
      <p class="rtr-kicker">CIO Tail Risk</p>
      <h2 id="rtr-heading">Historic close-price tails</h2>
      <p class="rtr-banner" role="status">This dashboard backend is an older deployment and does not expose GET /api/research-desk/tail-risk-evidence. No fallback table is shown.</p>
    </header>
  </section>`;
}

export function benchmarkQualificationUnavailableHtml(reason) {
  const text = htmlText(reason || "Benchmark qualification evidence is unavailable.");
  return `<section class="rbqe" data-rbqe-status="unavailable" data-rbqe-qualification="false" data-rbqe-promotion="false" data-rbqe-alpha="false" data-rbqe-certification="false">
    <p class="rbqe-kicker">Independent benchmark source evidence</p>
    <h3>Is the independent SPY daily market benchmark qualified?</h3>
    <p class="rbqe-banner" role="status">${text} Missing metrics stay Unknown. Not certification. Not alpha.</p>
  </section>`;
}

export function benchmarkQualificationUpgradeHtml() {
  return `<section class="rbqe" data-rbqe-status="unavailable" data-rbqe-qualification="false">
    <p class="rbqe-kicker">Independent benchmark source evidence</p>
    <h3>Is the independent SPY daily market benchmark qualified?</h3>
    <p class="rbqe-banner" role="status">This dashboard backend is an older deployment and does not expose GET /api/research-desk/benchmark-qualification-evidence. No fallback card is shown.</p>
  </section>`;
}

function currentEvidenceTheme() {
  const value = currentRelationshipTheme();
  return value === "dark" ? "dark" : "light";
}

export function tailRiskScopeHtml() {
  const names = RESEARCH_TAIL_RISK_TICKERS.map(
    (name) =>
      `<span class="rrb-panel-pill" data-tail-risk-scope="${name}">${name}</span>`,
  ).join("");
  return `<div class="rrb-panel-picker" data-research-tail-risk-picker="1">
    <fieldset>
      <legend>Reviewed names only</legend>
      <p class="muted">Exact fixed five: AAPL, NVDA, CVX, CAT, WMT. Subsets are not supported. SPY stays the benchmark and is not a study ticker. No holdings or scan.</p>
      <div class="rrb-panel-names">${names}</div>
      <p class="rrb-panel-benchmark muted"><span class="rrb-panel-pill" data-tail-risk-benchmark="SPY">SPY benchmark</span> Separate session calendar. Never sent as a study ticker.</p>
    </fieldset>
  </div>`;
}

function mountTailRiskHost() {
  const section = document.getElementById("researchDriverStudiesSection");
  if (!section) return null;
  ensureStylesheet(RESEARCH_TAIL_RISK_EVIDENCE_CSS_HREF, "data-research-tail-risk-css");
  ensureStylesheet(RESEARCH_RISK_BENCHMARK_PANEL_CSS_HREF, "data-research-risk-benchmark-panel-css");
  let hostEl = section.querySelector("#researchTailRiskHost");
  if (!hostEl) {
    section.insertAdjacentHTML(
      "beforeend",
      `<section id="researchTailRiskHost" class="research-risk-benchmark-host" data-research-tail-risk-host="1" aria-labelledby="researchTailRiskHeading">
        <h3 id="researchTailRiskHeading">Risk</h3>
        <div id="researchTailRiskPicker"></div>
        <div id="researchTailRiskBody" aria-live="polite"></div>
      </section>`,
    );
    hostEl = section.querySelector("#researchTailRiskHost");
  }
  if (!hostEl) return null;
  hostEl.setAttribute("data-rtr-theme", currentEvidenceTheme());
  const picker = hostEl.querySelector("#researchTailRiskPicker");
  if (picker && picker.dataset.bound !== "1") {
    picker.innerHTML = tailRiskScopeHtml();
    picker.dataset.bound = "1";
  }
  paintTailRiskHost();
  return hostEl;
}

function closeTailRiskLoad(reason, { upgrade = false } = {}) {
  _tailRiskGen += 1;
  _tailRiskLoading = false;
  _tailRiskPayload = null;
  _tailRiskError = upgrade ? "" : String(reason || "Tail-risk evidence is unavailable.");
  _tailRiskUpgrade = Boolean(upgrade);
  paintTailRiskHost();
}

function paintTailRiskHost() {
  const body = document.getElementById("researchTailRiskBody");
  if (!body) return;
  if (_tailRiskLoading && !_tailRiskPayload) {
    body.innerHTML = `<p class="muted" role="status">Loading reviewed tail-risk evidence.</p>`;
    return;
  }
  if (_tailRiskUpgrade) {
    body.innerHTML = `${researchBackendUpgradeHtml()}${tailRiskUpgradeHtml()}`;
    return;
  }
  if (_tailRiskError) {
    body.innerHTML = tailRiskUnavailableHtml(_tailRiskError);
    return;
  }
  if (!_tailRiskPayload) {
    body.innerHTML = `<p class="muted" role="status">Loading reviewed tail-risk evidence.</p>`;
    return;
  }
  body.innerHTML = researchTailRiskEvidenceHtml(_tailRiskPayload, { theme: currentEvidenceTheme() });
  labelTailRiskTable(body);
}

/**
 * The renderer is a hash-pinned reviewed module, so header scope and the table
 * name are added here. Its scroll wrapper is already a tab stop; the table
 * inside does not need to be a second one.
 */
function labelTailRiskTable(body) {
  const table = body.querySelector?.("table.rtr-table");
  if (!table) return;
  table.setAttribute("aria-label", "Historic close-price tails");
  table.removeAttribute("tabindex");
  table.querySelectorAll("thead th").forEach((cell) => cell.setAttribute("scope", "col"));
}

export async function loadTailRiskEvidence({ force = false, selected, asOf } = {}) {
  mountTailRiskHost();
  const requested = selected === undefined ? RESEARCH_TAIL_RISK_TICKERS : selected;
  const cutoff = asOf === undefined ? RESEARCH_TAIL_RISK_FIXED_AS_OF : asOf;
  const tickers = tailRiskRequestedTickers(requested);
  if (!deskCutoffAllows(RESEARCH_TAIL_RISK_FIXED_AS_OF)) {
    closeTailRiskLoad(withheldReason(RESEARCH_TAIL_RISK_FIXED_AS_OF));
    return null;
  }
  const path = tickers.length ? tailRiskEvidencePath(tickers, cutoff) : "";
  if (!path) {
    closeTailRiskLoad(
      "Tail-risk evidence requires the exact ordered five reviewed names and the 2026-12-29 cutoff. Subsets are not supported.",
    );
    return null;
  }
  if (!force && _tailRiskPayload && _tailRiskPath === path && !_tailRiskError && !_tailRiskUpgrade) {
    paintTailRiskHost();
    return _tailRiskPayload;
  }
  const gen = ++_tailRiskGen;
  _tailRiskLoading = true;
  _tailRiskError = "";
  _tailRiskUpgrade = false;
  if (_tailRiskPath !== path) _tailRiskPayload = null;
  paintTailRiskHost();
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _tailRiskGen) return null;
  _tailRiskLoading = false;
  if (out?.status === 404) {
    _tailRiskPayload = null;
    _tailRiskPath = path;
    _tailRiskUpgrade = true;
    _tailRiskError = "";
    paintTailRiskHost();
    return null;
  }
  const unwrapped = unwrapResearchDeskRoute(out);
  if (!unwrapped.ok) {
    _tailRiskPayload = null;
    _tailRiskPath = path;
    _tailRiskError = unwrapped.reason || "Tail-risk evidence request failed.";
    _tailRiskUpgrade = false;
    paintTailRiskHost();
    return null;
  }
  const classified = classifyTailRiskEvidencePayload(unwrapped.payload, {
    tickers,
    asOf: RESEARCH_TAIL_RISK_FIXED_AS_OF,
  });
  if (gen !== _tailRiskGen) return null;
  if (!classified.ok) {
    _tailRiskPayload = null;
    _tailRiskPath = path;
    _tailRiskError = classified.reason || unwrapped.payload?.reason || "Tail-risk evidence is unavailable.";
    _tailRiskUpgrade = false;
    paintTailRiskHost();
    return null;
  }
  if (String(unwrapped.payload?.as_of || "") !== RESEARCH_TAIL_RISK_FIXED_AS_OF) {
    _tailRiskPayload = null;
    _tailRiskPath = path;
    _tailRiskError = "response_identity_mismatch";
    _tailRiskUpgrade = false;
    paintTailRiskHost();
    return null;
  }
  if (!Array.isArray(unwrapped.payload?.tickers) || unwrapped.payload.tickers.join() !== tickers.join()) {
    _tailRiskPayload = null;
    _tailRiskPath = path;
    _tailRiskError = "response_identity_mismatch";
    _tailRiskUpgrade = false;
    paintTailRiskHost();
    return null;
  }
  _tailRiskPayload = unwrapped.payload;
  _tailRiskPath = path;
  _tailRiskError = "";
  _tailRiskUpgrade = false;
  paintTailRiskHost();
  return _tailRiskPayload;
}

function mountBenchmarkQualificationHost() {
  const section = document.getElementById("researchSourceCoverageSection");
  if (!section) return null;
  ensureStylesheet(RESEARCH_BENCHMARK_QUALIFICATION_EVIDENCE_CSS_HREF, "data-research-benchmark-qualification-css");
  ensureStylesheet(RESEARCH_RISK_BENCHMARK_PANEL_CSS_HREF, "data-research-risk-benchmark-panel-css");
  let hostEl = section.querySelector("#researchBenchmarkQualificationHost");
  if (!hostEl) {
    section.insertAdjacentHTML(
      "beforeend",
      `<section id="researchBenchmarkQualificationHost" class="research-risk-benchmark-host" data-research-benchmark-qualification-host="1" aria-labelledby="researchBenchmarkQualificationHeading">
        <h3 id="researchBenchmarkQualificationHeading">Benchmark Qualification</h3>
        <p class="muted">Read-only independent SPY source evidence. Daily market qualification stays blocked. Not certification. Not alpha.</p>
        <div id="researchBenchmarkQualificationBody" aria-live="polite"></div>
      </section>`,
    );
    hostEl = section.querySelector("#researchBenchmarkQualificationHost");
  }
  paintBenchmarkQualificationHost();
  return hostEl;
}

function paintBenchmarkQualificationHost() {
  const body = document.getElementById("researchBenchmarkQualificationBody");
  if (!body) return;
  if (typeof _benchmarkQualUnbind === "function") {
    _benchmarkQualUnbind();
    _benchmarkQualUnbind = null;
  }
  if (_benchmarkQualLoading && !_benchmarkQualPayload) {
    body.innerHTML = `<p class="muted" role="status">Loading independent benchmark qualification evidence.</p>`;
    return;
  }
  if (_benchmarkQualUpgrade) {
    body.innerHTML = `${researchBackendUpgradeHtml()}${benchmarkQualificationUpgradeHtml()}`;
    return;
  }
  if (_benchmarkQualError) {
    body.innerHTML = benchmarkQualificationUnavailableHtml(_benchmarkQualError);
    return;
  }
  if (!_benchmarkQualPayload) {
    body.innerHTML = `<p class="muted" role="status">Loading independent benchmark qualification evidence.</p>`;
    return;
  }
  body.innerHTML = researchBenchmarkQualificationEvidenceHtml(_benchmarkQualPayload);
  _benchmarkQualUnbind = bindResearchBenchmarkQualificationEvidence(body, {
    onRetry() {
      void loadBenchmarkQualification({ force: true });
    },
  });
}

async function loadBenchmarkQualification({ force = false } = {}) {
  mountBenchmarkQualificationHost();
  const allowed = deskCutoffAllows(BENCHMARK_QUALIFICATION_FIXED_AS_OF);
  const path = allowed ? benchmarkQualificationPath(BENCHMARK_QUALIFICATION_FIXED_AS_OF) : "";
  if (!path) {
    _benchmarkQualGen += 1;
    _benchmarkQualLoading = false;
    _benchmarkQualPayload = null;
    _benchmarkQualError = allowed
      ? "Benchmark qualification needs the exact 2026-12-29 cutoff."
      : withheldReason(BENCHMARK_QUALIFICATION_FIXED_AS_OF);
    _benchmarkQualUpgrade = false;
    paintBenchmarkQualificationHost();
    return null;
  }
  if (!force && _benchmarkQualPayload && !_benchmarkQualError && !_benchmarkQualUpgrade) {
    paintBenchmarkQualificationHost();
    return _benchmarkQualPayload;
  }
  const gen = ++_benchmarkQualGen;
  _benchmarkQualLoading = true;
  _benchmarkQualError = "";
  _benchmarkQualUpgrade = false;
  paintBenchmarkQualificationHost();
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _benchmarkQualGen) return null;
  _benchmarkQualLoading = false;
  if (out?.status === 404) {
    _benchmarkQualPayload = null;
    _benchmarkQualUpgrade = true;
    paintBenchmarkQualificationHost();
    return null;
  }
  const unwrapped = unwrapResearchDeskRoute(out);
  if (!unwrapped.ok) {
    _benchmarkQualPayload = null;
    _benchmarkQualError = unwrapped.reason || "Benchmark qualification request failed.";
    paintBenchmarkQualificationHost();
    return null;
  }
  const classified = classifyBenchmarkQualificationPayload(unwrapped.payload, {
    asOf: BENCHMARK_QUALIFICATION_FIXED_AS_OF,
  });
  if (gen !== _benchmarkQualGen) return null;
  if (!classified.ok) {
    _benchmarkQualPayload = null;
    _benchmarkQualError = classified.reason || unwrapped.payload?.reason || "Benchmark qualification evidence is unavailable.";
    paintBenchmarkQualificationHost();
    return null;
  }
  if (String(unwrapped.payload?.as_of || "") !== BENCHMARK_QUALIFICATION_FIXED_AS_OF) return null;
  _benchmarkQualPayload = unwrapped.payload;
  _benchmarkQualError = "";
  _benchmarkQualUpgrade = false;
  paintBenchmarkQualificationHost();
  return _benchmarkQualPayload;
}

function ensureWatchlistSession() {
  if (_watchlistSession) return _watchlistSession;
  _watchlistSession = createWatchlistSession({
    loadMarketData: loadWatchlistMarketData,
  });
  return _watchlistSession;
}

export async function loadWatchlistMarketData({ tickers, asOf } = {}) {
  _watchlistRouteNotice = deskCutoffAllows(asOf) ? "" : withheldReason(asOf);
  const path = _watchlistRouteNotice ? "" : watchlistMarketDataPath(tickers, asOf);
  if (!path) return null;
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (out?.status === 404) {
    _watchlistRouteNotice = "upgrade";
    return null;
  }
  _watchlistRouteNotice = "";
  const unwrapped = unwrapResearchDeskRoute(out);
  if (!unwrapped.ok) return null;
  return unwrapped.payload;
}

function wrapWatchlistHandlers(session) {
  const base = session.handlers();
  const wrapped = {};
  for (const [name, fn] of Object.entries(base)) {
    wrapped[name] = (...args) => {
      const result = fn(...args);
      if (result && typeof result.then === "function") {
        return result.finally(() => {
          renderFollowingWatchlist();
        });
      }
      renderFollowingWatchlist();
      return result;
    };
  }
  return wrapped;
}

function captureWatchlistFocus(hostEl) {
  const active = typeof document === "undefined" ? null : document.activeElement;
  if (!active || !hostEl?.contains?.(active) || !active.id) return null;
  return {
    id: active.id,
    caret: typeof active.selectionStart === "number" ? active.selectionStart : null,
  };
}

function restoreWatchlistFocus(hostEl, focus) {
  if (!focus?.id || !hostEl?.querySelector) return;
  const field = hostEl.querySelector(`#${focus.id}`);
  if (!field || typeof field.focus !== "function") return;
  field.focus();
  if (focus.caret != null && typeof field.setSelectionRange === "function") {
    try {
      field.setSelectionRange(focus.caret, focus.caret);
    } catch {
      /* number inputs may reject caret restore */
    }
  }
}

function renderFollowingWatchlist() {
  const hostEl = host("researchFollowingWatchlistHost");
  if (!hostEl) return;
  const session = ensureWatchlistSession();
  const focus = captureWatchlistFocus(hostEl);
  const notice =
    _watchlistRouteNotice === "upgrade"
      ? researchBackendUpgradeHtml()
      : _watchlistRouteNotice && `<p class="muted" role="status">${htmlText(_watchlistRouteNotice)}</p>`;
  hostEl.innerHTML = `${notice}<div id="researchFollowingWatchlistMount">${researchWatchlistsHtml(session.getState(), session.getUi())}</div>`;
  const mount = hostEl.querySelector("#researchFollowingWatchlistMount") || hostEl;
  bindResearchWatchlists(mount, wrapWatchlistHandlers(session));
  restoreWatchlistFocus(hostEl, focus);
  mountTickerContextHost("researchFollowingBody");
}

function mountFollowingWatchlist() {
  const body = host("researchFollowingBody");
  if (!body) return;
  ensureStylesheet(RESEARCH_WATCHLISTS_CSS_HREF, "data-research-watchlists-css");
  ensureWatchlistSession();
  let hostEl = body.querySelector("#researchFollowingWatchlistHost");
  if (!hostEl) {
    body.insertAdjacentHTML(
      "beforeend",
      `<div id="researchFollowingWatchlistHost" data-research-watchlist-host="1"></div>`,
    );
    hostEl = body.querySelector("#researchFollowingWatchlistHost");
  }
  renderFollowingWatchlist();
}

function closedMacroPayload(reason) {
  return {
    schema_id: RESEARCH_MACRO_SOURCES_SCHEMA_ID,
    status: "unavailable",
    authorized: false,
    reason: reason || "Macro sources are unavailable.",
    series: [],
    measured_count: null,
  };
}

function mountMacroSourcesHost() {
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  let hostEl = body.querySelector("#researchMacroSourcesHost");
  if (!hostEl) {
    body.insertAdjacentHTML(
      "beforeend",
      `<div id="researchMacroSourcesHost" data-research-macro-host="1"></div>`,
    );
    hostEl = body.querySelector("#researchMacroSourcesHost");
  }
  const payload = _macroPayload || closedMacroPayload(_macroError || "Macro sources have not been loaded.");
  const notice = _macroUpgrade ? researchBackendUpgradeHtml() : "";
  hostEl.innerHTML = `${notice}${researchMacroSourcesHtml(payload, _macroUi)}`;
  bindResearchMacroSources(hostEl, {
    onHorizonChange(horizon) {
      const next = [1, 5, 20].includes(Number(horizon)) ? Number(horizon) : 1;
      _macroUi = { ..._macroUi, horizon: next };
      mountMacroSourcesHost();
    },
  });
}

async function loadMacroSources({ force = false } = {}) {
  const asOf = terrainMacroAsOf(_terrainPayload);
  if (!asOf) {
    // Drop any request still in flight for the previous cutoff.
    _macroGen += 1;
    _macroPayload = closedMacroPayload("Macro sources need an exact YYYY-MM-DD cutoff from Market Terrain.");
    _macroError = _macroPayload.reason;
    _macroUpgrade = false;
    _macroLoadedAsOf = "";
    mountMacroSourcesHost();
    return null;
  }
  if (!force && _macroPayload && !_macroError && !_macroUpgrade && _macroLoadedAsOf === asOf) {
    mountMacroSourcesHost();
    return _macroPayload;
  }
  const path = macroSourcesPath(asOf);
  if (!path) {
    _macroPayload = closedMacroPayload("Macro sources need an exact YYYY-MM-DD cutoff from Market Terrain.");
    _macroError = _macroPayload.reason;
    mountMacroSourcesHost();
    return null;
  }
  const gen = ++_macroGen;
  _macroError = "";
  _macroUpgrade = false;
  // Levels for another cutoff must not stay on screen under the new one.
  if (!_macroPayload || _macroLoadedAsOf !== asOf) {
    _macroLoadedAsOf = "";
    _macroPayload = closedMacroPayload("Loading government-source macro levels.");
    mountMacroSourcesHost();
  }
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _macroGen) return null;
  if (out?.status === 404) {
    _macroUpgrade = true;
    _macroError = RESEARCH_UPGRADE_TEXT;
    _macroPayload = closedMacroPayload(RESEARCH_UPGRADE_TEXT);
    _macroLoadedAsOf = "";
    mountMacroSourcesHost();
    return null;
  }
  const unwrapped = unwrapResearchDeskRoute(out);
  if (!unwrapped.ok) {
    _macroUpgrade = false;
    _macroError = unwrapped.reason || "Macro sources request failed.";
    _macroPayload = closedMacroPayload(_macroError);
    _macroLoadedAsOf = "";
    mountMacroSourcesHost();
    return null;
  }
  if (unwrapped.payload.schema_id !== RESEARCH_MACRO_SOURCES_SCHEMA_ID) {
    _macroError = "Macro source payload schema is unrecognized.";
    _macroPayload = closedMacroPayload(_macroError);
    _macroLoadedAsOf = "";
    mountMacroSourcesHost();
    return null;
  }
  _macroPayload = unwrapped.payload;
  _macroError = "";
  _macroUpgrade = false;
  _macroLoadedAsOf = asOf;
  try {
    const extra = await api.get(`${MACRO_SUPPLEMENT_PATH}?as_of=${asOf}`, { timeoutMs: 60000 });
    if (gen !== _macroGen) return null;
    if (extra?.ok && extra.data && typeof extra.data === "object") {
      _macroPayload = { ..._macroPayload, supplemental: extra.data };
    }
  } catch {
    // Keep the pinned FRED receipts on screen when the supplement is unavailable.
  }
  mountMacroSourcesHost();
  return _macroPayload;
}

export async function refreshResearchDeskStreams() {
  const tab = document.querySelector("[data-research-tab-btn].active")?.getAttribute("data-research-tab-btn");
  if (tab === "brief" || tab === "sectors" || tab === "screener" || tab === "following" || tab === "map") {
    await refreshResearchDeskTab(tab);
  }
}

function evidenceCardHtml(kind) {
  if (kind === "industry") {
    if (_industryEvidenceLoading && !_industryEvidencePayload) {
      return evidenceLoadingHtml("industry", "Locked 88-month cash-versus-price comparison");
    }
    if (_industryEvidenceError && !_industryEvidencePayload) {
      return industryLockedComparisonHtml({
        schema_id: "industry_total_return_evidence_v1",
        ok: false,
        status: "unavailable",
        reason: _industryEvidenceError,
      });
    }
    return industryLockedComparisonHtml(_industryEvidencePayload);
  }
  if (kind === "repair") {
    if (_dataRepairLoading && !_dataRepairPayload) {
      return evidenceLoadingHtml("repair", "Dataset repair acceptance matrix");
    }
    if (_dataRepairError && !_dataRepairPayload) {
      return dataRepairReadinessHtml({
        schema_id: "research_data_repair_readiness_v1",
        status: "FAIL_CLOSED",
        qualification: "NOT_CERTIFIED",
        can_promote: false,
        reason: _dataRepairError,
      });
    }
    return dataRepairReadinessHtml(_dataRepairPayload);
  }
  if (_prospectiveAuditLoading && !_prospectiveAuditPayload) {
    return evidenceLoadingHtml("prospective", "Prospective snapshot and readiness audit");
  }
  if (_prospectiveAuditError && !_prospectiveAuditPayload) {
    return prospectiveReadinessAuditHtml({
      schema_id: "edge_prospective_readiness_audit_v1",
      status: "unavailable",
      promotion: false,
      reason: _prospectiveAuditError,
    });
  }
  return prospectiveReadinessAuditHtml(_prospectiveAuditPayload);
}

function replaceAuditCard(hostEl, kind) {
  if (!hostEl) return;
  hostEl.querySelector(`[data-reac-kind="${kind}"]`)?.remove();
  hostEl.insertAdjacentHTML("beforeend", evidenceCardHtml(kind));
  bindResearchEvidenceAuditCards(hostEl, {
    onRetry(retryKind) {
      if (retryKind === "industry") void loadIndustryTotalReturnEvidence({ force: true });
      if (retryKind === "repair") void loadDataRepairReadiness({ force: true });
      if (retryKind === "prospective") void loadProspectiveReadinessAudit({ force: true });
    },
  });
}

function mountIndustryLockedComparison(body) {
  ensureStylesheet(RESEARCH_EVIDENCE_AUDIT_CSS_HREF, "data-research-evidence-audit-css");
  const panel = body?.querySelector?.("#driverStudiesPanelIndustry") || document.getElementById("driverStudiesPanelIndustry");
  replaceAuditCard(panel || body, "industry");
}

function mountDataRepairCard(body) {
  ensureStylesheet(RESEARCH_EVIDENCE_AUDIT_CSS_HREF, "data-research-evidence-audit-css");
  replaceAuditCard(body, "repair");
}

function mountProspectiveAuditCard(body) {
  ensureStylesheet(RESEARCH_EVIDENCE_AUDIT_CSS_HREF, "data-research-evidence-audit-css");
  replaceAuditCard(body, "prospective");
}

async function getEvidenceWithBoundedRetry(path) {
  let last = { ok: false, error: "Request failed." };
  for (let attempt = 0; attempt <= 2; attempt += 1) {
    try {
      last = await api.get(path, { timeoutMs: 60000 });
    } catch {
      last = { ok: false, error: "Request failed." };
    }
    if (last?.ok) return last;
    if (!evidenceRetryAllowed(last?.status, attempt + 1)) return last;
  }
  return last;
}

async function loadIndustryTotalReturnEvidence({ force = false } = {}) {
  if (!deskCutoffAllows(REVIEWED_EVIDENCE_AS_OF)) {
    _industryEvidenceGen += 1;
    _industryEvidenceLoading = false;
    _industryEvidencePayload = null;
    _industryEvidenceError = withheldReason(REVIEWED_EVIDENCE_AS_OF);
    mountIndustryLockedComparison(host("researchDriverStudiesBody"));
    return null;
  }
  if (!force && _industryEvidencePayload && !_industryEvidenceError) {
    mountIndustryLockedComparison(host("researchDriverStudiesBody"));
    return _industryEvidencePayload;
  }
  const gen = ++_industryEvidenceGen;
  _industryEvidenceLoading = true;
  _industryEvidenceError = "";
  mountIndustryLockedComparison(host("researchDriverStudiesBody"));
  const out = await getEvidenceWithBoundedRetry(EVIDENCE_GET_PATHS.industry);
  if (!shouldApplyEvidenceLoad(gen, _industryEvidenceGen)) return null;
  _industryEvidenceLoading = false;
  const unwrapped = unwrapResearchDeskEvidence(out);
  if (!unwrapped.ok) {
    _industryEvidencePayload = unwrapped.payload;
    _industryEvidenceError = unwrapped.reason || "Industry total-return evidence request failed.";
  } else {
    _industryEvidencePayload = unwrapped.payload;
    _industryEvidenceError = "";
  }
  mountIndustryLockedComparison(host("researchDriverStudiesBody"));
  return _industryEvidencePayload;
}

async function loadDataRepairReadiness({ force = false } = {}) {
  if (!deskCutoffAllows(REVIEWED_EVIDENCE_AS_OF)) {
    _dataRepairGen += 1;
    _dataRepairLoading = false;
    _dataRepairPayload = null;
    _dataRepairError = withheldReason(REVIEWED_EVIDENCE_AS_OF);
    mountDataRepairCard(host("researchSourceCoverageBody"));
    return null;
  }
  if (!force && _dataRepairPayload && !_dataRepairError) {
    mountDataRepairCard(host("researchSourceCoverageBody"));
    return _dataRepairPayload;
  }
  const gen = ++_dataRepairGen;
  _dataRepairLoading = true;
  _dataRepairError = "";
  mountDataRepairCard(host("researchSourceCoverageBody"));
  const out = await getEvidenceWithBoundedRetry(EVIDENCE_GET_PATHS.dataRepair);
  if (!shouldApplyEvidenceLoad(gen, _dataRepairGen)) return null;
  _dataRepairLoading = false;
  const unwrapped = unwrapResearchDeskEvidence(out);
  if (!unwrapped.ok) {
    _dataRepairPayload = unwrapped.payload;
    _dataRepairError = unwrapped.reason || "Data-repair readiness request failed.";
  } else {
    _dataRepairPayload = unwrapped.payload;
    _dataRepairError = "";
  }
  mountDataRepairCard(host("researchSourceCoverageBody"));
  return _dataRepairPayload;
}

async function loadProspectiveReadinessAudit({ force = false } = {}) {
  if (!force && _prospectiveAuditPayload && !_prospectiveAuditError) {
    mountProspectiveAuditCard(host("researchEdgeBody"));
    return _prospectiveAuditPayload;
  }
  const gen = ++_prospectiveAuditGen;
  _prospectiveAuditLoading = true;
  _prospectiveAuditError = "";
  mountProspectiveAuditCard(host("researchEdgeBody"));
  const out = await getEvidenceWithBoundedRetry(EVIDENCE_GET_PATHS.prospective);
  if (!shouldApplyEvidenceLoad(gen, _prospectiveAuditGen)) return null;
  _prospectiveAuditLoading = false;
  const unwrapped = unwrapResearchDeskEvidence(out);
  if (!unwrapped.ok) {
    _prospectiveAuditPayload = unwrapped.payload;
    _prospectiveAuditError = unwrapped.reason || "Prospective readiness audit request failed.";
  } else {
    _prospectiveAuditPayload = unwrapped.payload;
    _prospectiveAuditError = "";
  }
  mountProspectiveAuditCard(host("researchEdgeBody"));
  return _prospectiveAuditPayload;
}

function cachedScreenerHostHtml() {
  if (_cachedScreenerUpgrade) {
    return `${researchBackendUpgradeHtml()}${cachedScreenerUpgradeHtml()}`;
  }
  if (_cachedScreenerLoading && !_cachedScreenerPayload) return cachedScreenerLoadingHtml();
  if (_cachedScreenerUnavailable) return cachedScreenerUnavailableHtml(_cachedScreenerError || "Cached screener is unavailable.");
  if (_cachedScreenerError && !_cachedScreenerPayload) return cachedScreenerErrorHtml(_cachedScreenerError);
  if (_cachedScreenerPayload) return renderCachedScreener(_cachedScreenerPayload, _cachedScreenerState);
  return cachedScreenerLoadingHtml();
}

function downloadCachedScreenerCsv() {
  if (!_cachedScreenerPayload || typeof document === "undefined") return;
  const exported = exportCachedScreener(_cachedScreenerPayload, _cachedScreenerState);
  const blob = new Blob([exported.csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `cached-screener-${CACHED_SCREENER_FIXED_AS_OF}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}

function mountCachedScreenerHost() {
  const body = host("researchScreenerBody");
  if (!body) return;
  ensureStylesheet(RESEARCH_CACHED_SCREENER_CSS_HREF, "data-research-cached-screener-css");
  let hostEl = body.querySelector("#researchCachedScreenerHost");
  if (!hostEl) {
    body.insertAdjacentHTML(
      "beforeend",
      `<div id="researchCachedScreenerHost" data-research-cached-screener-host="1"></div>`,
    );
    hostEl = body.querySelector("#researchCachedScreenerHost");
  }
  if (!hostEl) return;
  const focusSnapshot = captureCachedScreenerFocus(hostEl);
  hostEl.innerHTML = cachedScreenerHostHtml();
  bindCachedScreener(hostEl, {
    onAction(action) {
      const previousTicker = _cachedScreenerState.selectedTicker;
      _cachedScreenerState = reduceCachedScreenerUi(_cachedScreenerState, action);
      if (action?.type === "draftValue") return;
      if (action?.type === "select") _cachedScreenerFocusIntent = { type: "detail" };
      else if (action?.type === "clearSelect") _cachedScreenerFocusIntent = { type: "ticker", ticker: previousTicker };
      mountCachedScreenerHost();
    },
    onPage(dir) {
      if (!_cachedScreenerPayload) return;
      const result = evaluateCachedScreener(_cachedScreenerPayload, _cachedScreenerState);
      const page = paginateCachedMatches(result.matches, _cachedScreenerState.page, _cachedScreenerState.pageSize);
      const next = dir === "next" ? page.page + 1 : page.page - 1;
      _cachedScreenerState = reduceCachedScreenerUi(_cachedScreenerState, { type: "page", page: next });
      mountCachedScreenerHost();
    },
    onExport() {
      downloadCachedScreenerCsv();
    },
    onRetry() {
      void loadCachedScreener({ force: true });
    },
  });
  bindTickerButtons(hostEl);
  mountTickerContextHost("researchScreenerBody");
  if (_cachedScreenerFocusIntent?.type === "detail") {
    focusCachedScreenerDetail(hostEl);
  } else if (_cachedScreenerFocusIntent?.type === "ticker") {
    restoreCachedScreenerTickerFocus(hostEl, _cachedScreenerFocusIntent.ticker);
    _tickerContextReturnFocus = null;
  } else if (_tickerContextReturnFocus?.source === "screener") {
    restoreCachedScreenerTickerFocus(hostEl, _tickerContextReturnFocus.ticker);
    _tickerContextReturnFocus = null;
  } else {
    restoreCachedScreenerFocus(hostEl, focusSnapshot);
  }
  _cachedScreenerFocusIntent = null;
}

async function loadCachedScreener({ force = false } = {}) {
  const allowed = deskCutoffAllows(CACHED_SCREENER_FIXED_AS_OF);
  const path = allowed ? cachedScreenerPath(CACHED_SCREENER_FIXED_AS_OF) : "";
  if (!path) {
    _cachedScreenerGen += 1;
    _cachedScreenerLoading = false;
    _cachedScreenerUnavailable = true;
    _cachedScreenerError = allowed
      ? "Cached screener needs the exact 2026-12-29 cutoff."
      : withheldReason(CACHED_SCREENER_FIXED_AS_OF);
    _cachedScreenerPayload = null;
    mountCachedScreenerHost();
    return null;
  }
  if (!force && _cachedScreenerPayload && !_cachedScreenerError && !_cachedScreenerUpgrade && !_cachedScreenerUnavailable) {
    mountCachedScreenerHost();
    return _cachedScreenerPayload;
  }
  const gen = ++_cachedScreenerGen;
  _cachedScreenerLoading = true;
  _cachedScreenerError = "";
  _cachedScreenerUpgrade = false;
  _cachedScreenerUnavailable = false;
  if (!_cachedScreenerPayload) mountCachedScreenerHost();
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _cachedScreenerGen) return null;
  _cachedScreenerLoading = false;
  if (out?.status === 404) {
    _cachedScreenerUpgrade = true;
    _cachedScreenerPayload = null;
    _cachedScreenerError = "This dashboard backend is an older deployment and does not expose GET /api/research-desk/cached-screener.";
    mountCachedScreenerHost();
    return null;
  }
  const unwrapped = unwrapResearchDeskRoute(out);
  if (!unwrapped.ok) {
    _cachedScreenerPayload = null;
    _cachedScreenerError = unwrapped.reason || "Cached screener request failed.";
    mountCachedScreenerHost();
    return null;
  }
  const classified = classifyCachedScreenerPayload(unwrapped.payload);
  if (!classified.ok) {
    _cachedScreenerPayload = null;
    _cachedScreenerUnavailable = true;
    _cachedScreenerError = classified.reason;
    mountCachedScreenerHost();
    return null;
  }
  if (unwrapped.payload.schema_id !== CACHED_SCREENER_SCHEMA) {
    _cachedScreenerPayload = null;
    _cachedScreenerUnavailable = true;
    _cachedScreenerError = "Cached screener schema is unrecognized.";
    mountCachedScreenerHost();
    return null;
  }
  _cachedScreenerPayload = unwrapped.payload;
  _cachedScreenerError = "";
  _cachedScreenerUnavailable = false;
  mountCachedScreenerHost();
  return _cachedScreenerPayload;
}

export function bindResearchDesk() {
  const root = document.getElementById("researchTabNav");
  if (!root || root.dataset.deskWired) return;
  root.dataset.deskWired = "1";
  document.getElementById("researchDeskSearch")?.addEventListener("submit", (event) => {
    event.preventDefault();
    const ticker = String(document.getElementById("researchDeskSearchInput")?.value || "")
      .trim()
      .toUpperCase();
    const input = document.getElementById("researchCompanyTicker");
    const search = document.getElementById("researchDeskSearchInput");
    if (search) search.value = ticker;
    if (input) input.value = ticker;
    invalidateTickerContextForDirectCompany();
    applyResearchTab("company");
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey) return;
    const target = event.target;
    if (target instanceof HTMLElement && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable)) {
      return;
    }
    if (!document.body.classList.contains("ui-screen-research")) return;
    event.preventDefault();
    document.getElementById("researchDeskSearchInput")?.focus();
  });
  document.getElementById("researchCompanyForm")?.addEventListener("submit", (event) => {
    event.preventDefault();
    invalidateTickerContextForDirectCompany();
    void refreshCompanyDesk();
  });
  document.getElementById("researchNoteForm")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const body = {
      column: document.getElementById("researchNoteColumn")?.value || "inside",
      body: document.getElementById("researchNoteBody")?.value || "",
      ticker: document.getElementById("researchNoteTicker")?.value || "",
    };
    const out = await api.post("/api/research-desk/notes", body);
    if (!out.ok) {
      const status = document.getElementById("researchNoteStatus");
      if (status) status.textContent = out.error || "Note was not saved.";
      return;
    }
    const field = document.getElementById("researchNoteBody");
    if (field) field.value = "";
    await refreshNotesDesk();
  });
  document.getElementById("researchLibraryForm")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const file = document.getElementById("researchLibraryFile")?.files?.[0];
    if (!file) return;
    const bytes = await file.arrayBuffer();
    const out = await api.request(
      `/api/research-desk/library?filename=${encodeURIComponent(file.name)}`,
      {
        method: "POST",
        body: bytes,
        headers: { "Content-Type": "application/octet-stream" },
        timeoutMs: 60000,
      },
    );
    const status = document.getElementById("researchLibraryStatus");
    if (!out.ok) {
      if (status) status.textContent = out.error || "Upload failed.";
      return;
    }
    if (status) status.textContent = `Stored ${out.data?.name || file.name}.`;
    await refreshLibraryDesk();
  });
  document.getElementById("researchLibraryQuery")?.addEventListener("change", () => {
    void refreshLibraryDesk();
  });
  void refreshResearchDeskTab();
  void refreshBriefDesk();
}

function readTickerContextPreservedState() {
  const session = _watchlistSession;
  return {
    watchlist: session ? session.getState() : null,
    workbook: _valuationState,
  };
}

function ensureTickerContextSession() {
  if (_tickerContextSession) return _tickerContextSession;
  _tickerContextSession = createResearchTickerContextCandidatePolicySession({
    readPreserved: readTickerContextPreservedState,
    validateCandidateRenderer: classifyCandidateCompanyHistoryPayload,
  });
  return _tickerContextSession;
}

export function currentTickerContextDestination() {
  const state = ensureTickerContextSession().getState();
  if (!state.originAuthorized || !state.destination || !_tickerContextDestinationAccepted) return null;
  return {
    destination: state.destination,
    ticker: state.ticker,
    asOf: state.as_of,
    source: state.source,
    generation: state.generation,
  };
}

function activeCompanyIdentity() {
  return String(document.getElementById("researchCompanyTicker")?.value || "")
    .trim()
    .toUpperCase();
}

function carriedCompanyContextReady(symbol) {
  const session = ensureTickerContextSession();
  const state = session.getState();
  const carried = currentTickerContextDestination();
  const token = {
    generation: state.generation,
    ticker: state.ticker,
    asOf: state.as_of,
    source: state.source,
    destination: state.destination || "",
  };
  return Boolean(
    _tickerContextHoldHistory &&
      state.originAuthorized === true &&
      session.isCurrent(token) &&
      carried &&
      carried.destination === "company-history" &&
      carried.ticker === symbol &&
      state.ticker === symbol &&
      state.destination === "company-history" &&
      (!activeCompanyIdentity() || activeCompanyIdentity() === symbol),
  );
}

function renderCarriedCompanyDeskPending(symbol) {
  if (!carriedCompanyContextReady(symbol)) return;
  const body = host("researchCompanyBody");
  if (!body) return;
  delete body.dataset.loaded;
  delete body.dataset.loadedPath;
  body.innerHTML = `${companyHtml({ ticker: symbol })}<p class="muted research-ticker-context-pending" role="status">${htmlText(
    symbol,
  )} is carried at cutoff 2026-12-29. The company file is not requested until a direct Company search. History loads only after Load.</p>`;
  setState("researchCompanySection", "success");
  mountTickerContextCompanyHistoryPending(symbol);
  if (deskCutoffAllows(RECONCILED_NET_INCOME_AS_OF)) mountReconciledNetIncome(body, symbol, api);
  mountTickerContextDestinationChrome("company-history");
}

export function invalidateTickerContextForDirectCompany() {
  _tickerContextHistoryGen += 1;
  _tickerContextHoldHistory = false;
  _tickerContextDestinationAccepted = false;
  const session = _tickerContextSession;
  if (!session) return;
  const state = session.getState();
  if (state.originAuthorized || state.destination) session.returnToOrigin();
}

export function tickerContextCarryHtml(origin) {
  const label =
    origin === "watchlists"
      ? "Carry selected watchlist ticker"
      : "Carry selected screener ticker";
  const error = _tickerContextCarryError
    ? `<p class="muted" role="status">${htmlText(_tickerContextCarryError)}</p>`
    : "";
  return `<div class="research-ticker-context-host" data-research-ticker-context-host="${htmlText(origin)}">
    <button type="button" class="rtc-carry" data-rtc-carry="${htmlText(origin)}">${htmlText(label)}</button>
    ${error}
    <div data-rtc-panel="1">${researchTickerContextCandidatePolicyHtml(ensureTickerContextSession().getState())}</div>
  </div>`;
}

export function tickerContextDestinationBannerHtml(destination) {
  const carried = currentTickerContextDestination();
  if (!carried || carried.destination !== destination) return "";
  const ticker = htmlText(carried.ticker);
  const asOf = htmlText(carried.asOf);
  if (destination === "company-history") {
    return `<aside class="research-ticker-context-banner" data-rtc-carried-destination="company-history" tabindex="0">
      <p>Company History carries exact ticker <strong>${ticker}</strong> at cutoff <strong>${asOf}</strong>. History loads only after an explicit Load. AAPL is not substituted.</p>
    </aside>`;
  }
  if (destination === "watchlists") {
    return `<aside class="research-ticker-context-banner" data-rtc-carried-destination="watchlists" tabindex="0">
      <p>Watchlists carry exact ticker <strong>${ticker}</strong> at cutoff <strong>${asOf}</strong>. Membership was not changed. ${ticker} was not added.</p>
    </aside>`;
  }
  return `<aside class="research-ticker-context-banner" data-rtc-carried-destination="valuation" tabindex="0">
    <p>Valuation carries exact ticker <strong>${ticker}</strong> at cutoff <strong>${asOf}</strong>. Workbook fields were not prefilled or applied.</p>
  </aside>`;
}

function tickerContextCompanyHistoryPendingHtml(ticker) {
  const symbol = String(ticker || "").trim().toUpperCase();
  if (isCandidateCompanyHistoryTicker(symbol)) {
    return `<section class="research-candidate-company-history" data-rcch-status="pending">
    <p class="muted" role="status">${htmlText(symbol)} Candidate Company History is ready at cutoff 2026-12-29 as descriptive historical quarantine. Click Load to request the reviewed history. Nothing loads until you click.</p>
    <p><button type="button" class="rtc-load-history" data-rtc-load-history="${htmlText(symbol)}">Load Company History for ${htmlText(symbol)}</button></p>
  </section>`;
  }
  if (!isReviewedOperatingHistoryTicker(symbol)) {
    return companyOperatingHistoryUnsupportedHtml(symbol);
  }
  return `<section class="research-company-operating-history" data-rcoh-status="pending">
    <p class="muted" role="status">${htmlText(symbol)} Company History is ready at cutoff 2026-12-29. Click Load to request the reviewed history. Nothing loads until you click.</p>
    <p><button type="button" class="rtc-load-history" data-rtc-load-history="${htmlText(symbol)}">Load Company History for ${htmlText(symbol)}</button></p>
  </section>`;
}

function mountTickerContextCompanyHistoryPending(ticker) {
  mountCompanyOperatingHistoryHost(tickerContextCompanyHistoryPendingHtml(ticker));
  const hostEl = host("researchCompanyBody")?.querySelector("#researchCompanyOperatingHistoryHost");
  hostEl?.querySelector("[data-rtc-load-history]")?.addEventListener("click", () => {
    void loadTickerContextCompanyHistory();
  });
}

function mountTickerContextDestinationChrome(destination) {
  const bodyId =
    destination === "company-history"
      ? "researchCompanyBody"
      : destination === "watchlists"
        ? "researchFollowingBody"
        : "researchValuationWorkbookBody";
  const body = host(bodyId);
  if (!body) return;
  const carried = currentTickerContextDestination();
  const active =
    Boolean(carried) &&
    carried.destination === destination &&
    (destination !== "company-history" || _tickerContextHoldHistory);
  const existing = body.querySelector("[data-rtc-carried-destination]");
  if (existing) existing.remove();
  if (!active) {
    if (destination !== "watchlists") {
      body.querySelector("[data-research-ticker-context-host='destination']")?.remove();
    }
    return;
  }
  const banner = tickerContextDestinationBannerHtml(destination);
  if (banner) body.insertAdjacentHTML("afterbegin", banner);
  if (destination !== "watchlists") mountTickerContextHost(bodyId);
}

function restoreTickerContextOriginFocus(source, ticker) {
  if (typeof document === "undefined") return;
  if (source === "screener") {
    const root = document.getElementById("researchCachedScreenerHost");
    restoreCachedScreenerTickerFocus(root, ticker);
    return;
  }
  const button = document.querySelector(`[data-rw-select-member="${ticker}"]`);
  button?.focus?.();
}

function paintTickerContextHosts() {
  mountTickerContextHost("researchScreenerBody");
  mountTickerContextHost("researchFollowingBody");
  const carried = currentTickerContextDestination();
  if (carried?.destination) mountTickerContextDestinationChrome(carried.destination);
}

export function mountTickerContextHost(bodyId) {
  const body = host(bodyId);
  if (!body) return null;
  ensureStylesheet(RESEARCH_TICKER_CONTEXT_HOST_CSS_HREF, "data-research-ticker-context-host-css");
  const origin = bodyId === "researchFollowingBody" ? "watchlists" : bodyId === "researchScreenerBody" ? "screener" : "destination";
  const hostHtml =
    origin === "destination"
      ? `<div class="research-ticker-context-host" data-research-ticker-context-host="destination"><div data-rtc-panel="1">${researchTickerContextCandidatePolicyHtml(
          ensureTickerContextSession().getState(),
        )}</div></div>`
      : tickerContextCarryHtml(origin);
  let hostEl = body.querySelector("[data-research-ticker-context-host]");
  if (!hostEl) {
    body.insertAdjacentHTML("beforeend", hostHtml);
    hostEl = body.querySelector("[data-research-ticker-context-host]");
  } else {
    hostEl.outerHTML = hostHtml;
    hostEl = body.querySelector("[data-research-ticker-context-host]");
  }
  if (!hostEl) return null;
  if (typeof _tickerContextUnbindByBody[bodyId] === "function") _tickerContextUnbindByBody[bodyId]();
  const panel = hostEl.querySelector("[data-rtc-panel]") || hostEl;
  _tickerContextUnbindByBody[bodyId] = bindResearchTickerContextCandidatePolicy(panel, {
    onNavigate({ destination }) {
      void navigateTickerContextDestination(destination);
    },
    onReturn() {
      returnTickerContextOrigin();
    },
  });
  hostEl.querySelector("[data-rtc-carry]")?.addEventListener("click", () => {
    const carryOrigin = hostEl.getAttribute("data-research-ticker-context-host");
    if (carryOrigin === "watchlists") beginTickerContextFromWatchlist();
    else beginTickerContextFromScreener();
  });
  return hostEl;
}

export function beginTickerContextFromScreener({ selectedTicker, envelope } = {}) {
  const session = ensureTickerContextSession();
  const ticker = selectedTicker === undefined ? String(_cachedScreenerState.selectedTicker || "") : String(selectedTicker || "");
  const started = session.beginFromScreener(
    { selectedTicker: ticker },
    {
      originFocus: ticker,
      envelope: envelope === undefined ? _cachedScreenerPayload : envelope,
    },
  );
  _tickerContextCarryError = started.ok ? "" : started.reason || "authorized_envelope_required";
  _tickerContextHoldHistory = false;
  _tickerContextDestinationAccepted = false;
  paintTickerContextHosts();
  return started;
}

export function beginTickerContextFromWatchlist({ watchlistState, envelope } = {}) {
  const session = ensureTickerContextSession();
  const watch = ensureWatchlistSession();
  const watchState = watchlistState === undefined ? watch.getState() : watchlistState;
  const loaded = envelope === undefined ? watch.getUi()?.marketPayload || null : envelope;
  const started = session.beginFromWatchlist(watchState, {
    originFocus: watchState?.selectedMemberKey || "",
    envelope: loaded,
  });
  _tickerContextCarryError = started.ok ? "" : started.reason || "authorized_envelope_required";
  _tickerContextHoldHistory = false;
  _tickerContextDestinationAccepted = false;
  paintTickerContextHosts();
  return started;
}

export async function navigateTickerContextDestination(destination) {
  const session = ensureTickerContextSession();
  const moved = session.navigate(destination);
  _tickerContextHistoryGen += 1;
  const allowedUnavailable = moved.reason === "ticker_not_reviewed" || moved.reason === "alias_substitution_forbidden";
  if (!moved.context?.originAuthorized || (!moved.ok && !allowedUnavailable)) {
    _tickerContextHoldHistory = false;
    _tickerContextDestinationAccepted = false;
    paintTickerContextHosts();
    return moved;
  }
  _tickerContextDestinationAccepted = true;
  if (destination === "company-history") {
    _tickerContextHoldHistory = true;
    const input = document.getElementById("researchCompanyTicker");
    const search = document.getElementById("researchDeskSearchInput");
    if (input) input.value = moved.context.ticker;
    if (search) search.value = moved.context.ticker;
    applyResearchTab("company");
    return moved;
  }
  _tickerContextHoldHistory = false;
  if (destination === "watchlists") {
    applyResearchTab("following");
    return moved;
  }
  if (destination === "valuation") {
    applyResearchTab("valuation");
    return moved;
  }
  paintTickerContextHosts();
  return moved;
}

export function returnTickerContextOrigin() {
  const session = ensureTickerContextSession();
  const returned = session.returnToOrigin();
  _tickerContextHistoryGen += 1;
  _tickerContextHoldHistory = false;
  _tickerContextDestinationAccepted = false;
  _tickerContextReturnFocus = { source: returned.source, ticker: returned.ticker };
  if (returned.source === "watchlists") applyResearchTab("following");
  else {
    _cachedScreenerFocusIntent = { type: "ticker", ticker: returned.ticker };
    applyResearchTab("screener");
  }
  restoreTickerContextOriginFocus(returned.source, returned.ticker);
  return returned;
}

export async function loadTickerContextCompanyHistory() {
  const session = ensureTickerContextSession();
  const state = session.getState();
  const token = {
    generation: state.generation,
    ticker: state.ticker,
    asOf: state.as_of,
    source: state.source,
    destination: state.destination || "",
  };
  if (
    !session.isCurrent(token) ||
    state.destination !== "company-history" ||
    state.originAuthorized !== true ||
    !_tickerContextHoldHistory ||
    !_tickerContextDestinationAccepted ||
    (activeCompanyIdentity() && activeCompanyIdentity() !== state.ticker)
  ) {
    return null;
  }
  const gen = ++_tickerContextHistoryGen;
  if (!deskCutoffAllows(state.as_of)) {
    mountCompanyOperatingHistoryHost(companyOperatingHistoryUnavailableHtml(withheldReason(state.as_of)));
    return null;
  }
  const lane = candidatePolicyCompanyHistoryLane(state.ticker);
  const path = researchTickerContextCandidatePolicyCompanyHistoryPath(state.ticker, state.as_of);
  if (!path || lane === "unavailable") {
    mountCompanyOperatingHistoryHost(
      isCandidateCompanyHistoryTicker(state.ticker) || lane === "candidate"
        ? candidateCompanyHistoryUnsupportedHtml(state.ticker)
        : companyOperatingHistoryUnsupportedHtml(state.ticker),
    );
    return null;
  }
  mountCompanyOperatingHistoryHost(companyOperatingHistoryLoadingHtml());
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (
    gen !== _tickerContextHistoryGen ||
    !session.isCurrent(token) ||
    !_tickerContextHoldHistory ||
    !_tickerContextDestinationAccepted ||
    session.getState().originAuthorized !== true ||
    session.getState().ticker !== token.ticker ||
    session.getState().destination !== "company-history" ||
    (activeCompanyIdentity() && activeCompanyIdentity() !== token.ticker)
  ) {
    return null;
  }
  if (out?.status === 404) {
    mountCompanyOperatingHistoryHost(`${researchBackendUpgradeHtml()}${companyOperatingHistoryUpgradeHtml()}`);
    return null;
  }
  const unwrapped = unwrapResearchDeskRoute(out);
  if (!unwrapped.ok) {
    if (unwrapped.payload) session.acceptDestinationPayload(token, unwrapped.payload);
    mountCompanyOperatingHistoryHost(companyOperatingHistoryUnavailableHtml(unwrapped.reason || "Operating history request failed."));
    return null;
  }
  const accepted =
    lane === "candidate"
      ? session.acceptDestinationPayload(token, unwrapped.payload, {
          validateCandidateRenderer: classifyCandidateCompanyHistoryPayload,
        })
      : session.acceptDestinationPayload(token, unwrapped.payload);
  if (
    gen !== _tickerContextHistoryGen ||
    !session.isCurrent(token) ||
    !_tickerContextHoldHistory ||
    !_tickerContextDestinationAccepted ||
    session.getState().originAuthorized !== true ||
    session.getState().ticker !== token.ticker ||
    (activeCompanyIdentity() && activeCompanyIdentity() !== token.ticker)
  ) {
    return null;
  }
  if (!accepted.ok) {
    mountCompanyOperatingHistoryHost(
      accepted.reason === "ticker_not_reviewed"
        ? companyOperatingHistoryUnsupportedHtml(state.ticker)
        : companyOperatingHistoryUnavailableHtml(accepted.reason),
    );
    return null;
  }
  if (String(unwrapped.payload?.ticker || "").trim().toUpperCase() !== state.ticker) {
    mountCompanyOperatingHistoryHost(companyOperatingHistoryUnavailableHtml("response_identity_mismatch"));
    return null;
  }
  if (lane === "candidate") {
    mountCompanyOperatingHistoryHost(
      researchCandidateCompanyHistoryHtml(unwrapped.payload, { expectedTicker: state.ticker }),
    );
    return unwrapped.payload;
  }
  mountCompanyOperatingHistoryHost(researchCompanyOperatingHistoryHtml(unwrapped.payload));
  return unwrapped.payload;
}
