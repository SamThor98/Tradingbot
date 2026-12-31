/**
 * Isolated research cache preview host.
 * Reuses current pure renderers and binders. Does not load app.js or api.js.
 */

import { htmlText } from "/static/modules/format.js";
import { deskLoadingHtml } from "/static/modules/researchDesk.js";
import { initResearchTabs } from "/static/modules/researchTabs.js";
import { pinStudyExportPath, fullStudyMatchesSummary } from "/static/modules/driverStudyExportContract.js";
import {
  bindDriverStudies,
  driverStudiesHtml,
} from "/static/modules/driverStudies.js";
import {
  bindResearchFoundations,
  researchFoundationsHtml,
} from "/static/modules/researchFoundations.js";
import {
  bindResearchSourceCoverage,
  researchSourceCoverageHtml,
} from "/static/modules/researchSourceCoverage.js";
import {
  bindMarketTerrain,
  buildMarketTerrainExport,
  marketTerrainHtml,
} from "/static/modules/marketTerrain.js";
import {
  bindValuationWorkbook,
  createBlankWorkbookSet,
  defaultUiState as defaultValuationUiState,
  downloadWorkbookSet,
  parseWorkbookSetText,
  reduceValuationWorkbook,
  valuationWorkbookHtml,
} from "/static/modules/valuationWorkbook.js";
import {
  EVIDENCE_GET_PATHS,
  bindResearchEvidenceAuditCards,
  dataRepairReadinessHtml,
  evidenceLoadingHtml,
  evidenceRetryAllowed,
  industryLockedComparisonHtml,
  prospectiveReadinessAuditHtml,
  shouldApplyEvidenceLoad,
  unwrapResearchDeskEvidence,
} from "/static/modules/researchEvidenceAuditCards.js";
import {
  createWatchlistSession,
  researchWatchlistsHtml,
  bindResearchWatchlists,
} from "/static/modules/researchWatchlists.js";
import {
  bindResearchMacroSources,
  researchMacroSourcesHtml,
} from "/static/modules/researchMacroSources.js";
import {
  CACHED_SCREENER_FIXED_AS_OF,
  bindCachedScreener,
  cachedScreenerErrorHtml,
  cachedScreenerLoadingHtml,
  cachedScreenerPath,
  cachedScreenerUnavailableHtml,
  captureCachedScreenerFocus,
  cachedScreenerLeadershipPath,
  classifyCachedScreenerLeadershipPayload,
  classifyCachedScreenerPayload,
  defaultCachedScreenerUi,
  mergeCachedScreenerLeadership,
  evaluateCachedScreener,
  exportCachedScreener,
  focusCachedScreenerDetail,
  paginateCachedMatches,
  reduceCachedScreenerUi,
  renderCachedScreener,
  restoreCachedScreenerFocus,
  restoreCachedScreenerTickerFocus,
} from "/static/modules/researchCachedScreener.js";
import {
  bindWeeklyStage,
  createWeeklyStageRequestGate,
  weeklyStageHtml,
} from "/researchWeeklyStageContext.mjs";
import { renderCvxAnnualCash } from "/researchCvxAnnualCash.js";
import { createMsftAnnualCashRenderer } from "/researchMsftAnnualCash.js";
import { researchAmdTaggedCashScopesHtml } from "/researchAmdTaggedCashScopes.js";
import {
  RESEARCH_RELATIONSHIP_FIXED_AS_OF,
  bindResearchRelationshipStudy,
  researchRelationshipStudyHtml,
  validateRelationshipStudyPayload,
} from "/static/modules/researchRelationshipStudy.js";
import { researchRateDriverHtml } from "/researchRateDriver.js";
import { researchSpread2s10sHtml } from "/researchSpread2s10s.js";
import {
  ALL_PROFIT_BRIDGE_TICKERS,
  COMPANY_PROFIT_BRIDGE_PATH,
  COMPANY_PROFIT_BRIDGE_TICKERS,
  PROFIT_BRIDGE_AS_OF,
  PROFIT_BRIDGE_PATH,
  bindProfitBridge,
  researchProfitBridgeHtml,
} from "/researchProfitBridge.js";
import "/researchFundamentalsComparison.js";
import {
  FUNDAMENTALS_COMPARISON_CANONICAL,
  FUNDAMENTALS_COMPARISON_DIGEST,
  FUNDAMENTALS_COMPARISON_SHA256,
} from "/fundamentalsComparisonCanonical.js";
import {
  researchLaborMacroCardsHtml,
  researchLaborMacroPanelHtml,
} from "/researchLaborMacro.js";
import { researchInflationCpiHtml } from "/researchInflationCpi.js";
import {
  VALUATION_SCOPE_CANONICAL,
  VALUATION_SCOPE_DIGEST,
} from "/valuationScopeCanonical.js";
import {
  classifyValuationScope,
  renderValuationScope,
  canonical as valuationCanonical,
} from "/researchValuationScope.js";
import {
  CVX_RECONCILED_AS_OF,
  bindCvxReconciledHistory,
  researchCvxReconciledHistoryHtml,
} from "/researchCvxReconciledHistory.js";
import { researchRetailSalesHtml } from "/researchRetailSales.js";
import { html as researchBeaPceHtml } from "/researchBeaPce.mjs";
import { html as researchFedG17Html } from "/researchFedG17.mjs";
import { html as researchBeaGdpHtml } from "/researchBeaGdp.mjs";
import { html as researchEciHtml } from "/researchEci.mjs";
import { html as researchG19Html } from "/researchG19.mjs";
import { researchPpiMacroHtml } from "/researchPpiMacro.js";
import { html as researchHousingRenderedHtml } from "/researchHousingRendered.mjs";
import { createRenderer as createTreasuryCurveRenderer, TREASURY_CURVE_URL } from "/researchTreasuryCurve.mjs";
import "/researchAnnualCashConversion.js";
import {
  ANNUAL_CASH_CANONICAL,
  ANNUAL_CASH_DIGEST,
  ANNUAL_CASH_SHA256,
} from "/annualCashConversionCanonical.js";
import {
  bindResearchSourceRegistry,
  classifySourceRegistry,
  researchSourceRegistryHtml,
} from "/researchSourceRegistry.js";
import {
  COMPANY_OPERATING_HISTORY_FIXED_AS_OF,
  classifyCompanyOperatingHistoryPayload,
  companyOperatingHistoryLoadingHtml,
  companyOperatingHistoryPath,
  companyOperatingHistoryUnavailableHtml,
  companyOperatingHistoryUnsupportedHtml,
  createCompanyDeskLoadGate,
  isReviewedOperatingHistoryTicker,
  researchCompanyOperatingHistoryHtml,
} from "/static/modules/researchCompanyOperatingHistory.js";
import { isSemicapHistoryTicker, SEMICAP_TICKERS, semicapHistoryPath, classifySemicapHistoryPayload, researchSemicapHistoryHtml } from "/static/modules/researchSemicapHistory.js";
import {
  classifyCandidateCompanyHistoryPayload,
  researchCandidateCompanyHistoryHtml,
} from "/static/modules/researchCandidateCompanyHistory.js";
import {
  RESEARCH_TAIL_RISK_FIXED_AS_OF,
  RESEARCH_TAIL_RISK_TICKERS,
  researchTailRiskEvidenceHtml,
  validateTailRiskEvidencePayload,
} from "/static/modules/researchTailRiskEvidence.js";
import {
  bindResearchBenchmarkQualificationEvidence,
  classifyBenchmarkQualificationStatus,
  researchBenchmarkQualificationEvidenceHtml,
} from "/static/modules/researchBenchmarkQualificationEvidence.js";
import {
  bindResearchTickerContextCandidatePolicy,
  candidatePolicyCompanyHistoryLane,
  createResearchTickerContextCandidatePolicySession,
  isAliasForbiddenTicker,
  isElevenNameHistoryTicker,
  researchTickerContextCandidatePolicyCompanyHistoryPath,
  researchTickerContextCandidatePolicyHtml,
} from "/static/modules/researchTickerContextCandidatePolicy.js";
import {
  bindAlphaDispositionBridgeHost,
  openAlphaDispositionCard,
} from "/alphaDispositionBridgeHost.js";
import { createReconciledHistoryContextHost } from "/static/modules/researchReconciledHistoryContextHost.js";
import {
  bindOperatorNavigation,
  operatorNavProvenance,
  parseOperatorNavUrl,
  serializeOperatorNavUrl,
} from "/researchOperatorNavigation.js";
import { mountOperatorBrief } from "/operatorBrief.js";
import { OPERATOR_BRIEF_DEEP_LINKS } from "/operatorBriefContract.js";
import {
  bindEarningsCalendar,
  createEarningsCalendarSession,
} from "/researchEarningsCalendar.js";
import {
  COMPANY_FINANCING_TICKERS,
  bindCompanyFinancing,
  companyFinancingHtml,
  createCompanyFinancingSession,
} from "/researchCompanyFinancing.js";
import {
  ALPHABET_ISSUER_TICKERS,
  bindAlphabetIssuer,
  createAlphabetIssuerSession,
} from "/researchAlphabetIssuer.js";
import { mountSectorBreadth } from "/sectorBreadth.js";
import {
  JOLTS_DIGEST,
  classifyJolts,
  createJoltsRequestGate,
  joltsHtml,
} from "/jolts/researchJolts.js";
import { bindMacroOverviewHost, notifyMacroOverviewTab } from "/researchMacroOverview.js";
import {
  createQualificationDigestGate,
  qualificationDigestHtml,
} from "/qualificationDigest.js";
import { classifySourceClockQuality12 as classifySourceClockQuality, createSourceClockQuality12Renderer as createSourceClockQualityRenderer } from "/researchSourceClockQuality12.js";

const ALLOWED_GET_PATHS = new Set([
  "/api/research-desk/driver-studies",
  "/api/research-desk/industry-study",
  "/api/research-desk/foundations",
  "/api/research-desk/source-coverage",
  "/api/research-desk/market-terrain",
  "/api/research-desk/valuation-prefill",
  "/api/research-desk/industry-total-return-evidence",
  "/api/research-desk/data-repair-readiness",
  "/api/research-desk/prospective-readiness-audit",
  "/api/research-desk/watchlist-market-data",
  "/api/research-desk/macro-sources",
  "/api/research-desk/cached-screener",
  "/api/research-desk/relationship-study",
  "/api/research-desk/company-operating-history",
  "/api/research-desk/tail-risk-evidence",
  "/api/research-desk/benchmark-qualification-evidence",
  "/api/research-desk/candidate-company-operating-history",
  "/api/research-desk/alpha-disposition-evidence",
  "/api/research-desk/reconciled-net-income-operating-history",
  "/api/research-desk/reconciled-wmt-operating-history",
  "/api/research-desk/earnings-calendar",
  "/api/research-desk/company-financing",
  "/api/research-desk/alphabet-issuer-operating-history",
  "/api/research-desk/alphabet-issuer-financing",
  "/api/research-desk/rate-driver",
  "/api/research-desk/spread-2s10s",
  "/api/research-desk/alphabet-profit-bridge",
  "/api/research-desk/company-profit-bridge",
  "/api/research-desk/cached-screener-leadership",
  "/api/research-desk/fundamentals-comparison",
  "/api/research-desk/labor-macro",
  "/api/research-desk/inflation-cpi",
  "/api/research-desk/valuation-scope",
  "/api/research-desk/reconciled-cvx-operating-history",
  "/api/research-desk/retail-sales",
  "/api/research-desk/ppi-macro",
  "/api/research-desk/housing-rendered",
  "/api/research-desk/annual-cash-conversion",
  "/api/research-desk/bea-pce-release",
  "/api/research-desk/fed-g17-table11",
  "/api/research-desk/source-registry",
  "/api/research-desk/weekly-stage-context",
  "/api/research-desk/cvx-annual-cash",
  "/api/research-desk/msft-annual-cash",
  "/api/research-desk/current-sector-breadth",
  "/api/research-desk/jolts",
  "/api/research-desk/bea-gdp-release",
  "/api/research-desk/bls-eci-table-a",
  "/api/research-desk/fed-g19-release",
  "/api/research-desk/alpha-qualification-digest",
  "/api/research-desk/source-clock-quality",
  "/api/research-desk/amd-tagged-cash-scopes",
]);
const BENCHMARK_QUAL_AS_OF = "2026-12-29";
const TAIL_RISK_FIVE = "AAPL,NVDA,CVX,CAT,WMT";
const RELATIONSHIP_FIVE = "AAPL,NVDA,CVX,CAT,WMT";
const RELATIONSHIP_SIX = "AAPL,NVDA,CVX,CAT,WMT,SPY";
const MARKET_TERRAIN_SELECTED = new Set([
  "SPY", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY",
  "SMH", "SOXX", "XBI", "CIBR", "HACK", "ITA", "QTUM",
]);
const PREFILL_TICKER_RE = /^[A-Z][A-Z0-9.-]{0,9}$/;
const PREFILL_ASOF_RE = /^\d{4}-\d{2}-\d{2}$/;
const PREFILL_BLOCKED_FIELDS = new Set(["coverShares", "dilutedSharesWeightedAverage", "otherClaims"]);
const PREVIEW_THEME_KEY = "cio.preview.color_theme";
const PREVIEW_TAB_PANELS = Object.freeze({
  brief: "operatorBriefPanel",
  drivers: "researchDriverStudiesSection",
  foundations: "researchFoundationsSection",
  sources: "researchSourceCoverageSection",
  terrain: "researchMarketTerrainSection",
  valuation: "researchValuationWorkbookSection",
  watchlists: "researchWatchlistsSection",
  screener: "researchCachedScreenerSection",
  relationships: "researchRelationshipStudySection",
  "company-history": "researchCompanyOperatingHistorySection",
  risk: "researchTailRiskEvidenceSection",
});
const PREVIEW_OWNED_TABS = new Set(["brief", "watchlists", "screener", "relationships", "company-history", "risk"]);
const BRIEF_HOST_TABS = new Set(Object.values(OPERATOR_BRIEF_DEEP_LINKS).map((link) => link.tab));
const BRIEF_HOST_SECTIONS = new Set(Object.values(OPERATOR_BRIEF_DEEP_LINKS).map((link) => link.section_id));
let _earningsCalendarOpen = false;
let _earningsCalendarSession = null;
let _earningsCalendarInvoker = null;
let _earningsCalendarInvokerSelector = "";
let _earningsCalendarReturnTab = "brief";
let _earningsCalendarFocusGen = 0;
let _companyFinancingOpen = false;
let _companyFinancingSession = null;
let _companyFinancingInvoker = null;
let _companyFinancingInvokerSelector = "";
let _companyFinancingReturnTab = "brief";
let _companyFinancingFocusGen = 0;
let _alphabetIssuerOpen = false;
let _alphabetIssuerSession = null;
let _alphabetIssuerInvoker = null;
let _alphabetIssuerInvokerSelector = "";
let _alphabetIssuerReturnTab = "brief";
let _alphabetIssuerFocusGen = 0;

function earningsCalendarInvokerSelector(node) {
  if (!(node instanceof Element)) return "";
  if (node.getAttribute("data-ob-earnings-calendar") === "true") return "[data-ob-focus='earnings-calendar']";
  if (node.id) return `#${CSS.escape(node.id)}`;
  return "";
}

function companyFinancingInvokerSelector(node) {
  if (!(node instanceof Element)) return "";
  if (node.getAttribute("data-ob-company-financing") === "true") return "[data-ob-focus='company-financing']";
  if (node.getAttribute("data-company-financing-open") === "true") return "[data-company-financing-open='true']";
  if (node.id) return `#${CSS.escape(node.id)}`;
  return "";
}

function companyFinancingInvokerTarget() {
  return _companyFinancingInvokerSelector
    ? document.querySelector(_companyFinancingInvokerSelector)
    : _companyFinancingInvoker;
}

function earningsCalendarInvokerTarget() {
  return _earningsCalendarInvokerSelector
    ? document.querySelector(_earningsCalendarInvokerSelector)
    : _earningsCalendarInvoker;
}

function focusRestoreMovedOn(target) {
  const active = document.activeElement;
  if (!active || active === document.body || active === document.documentElement) return false;
  if (target && (active === target || (typeof target.contains === "function" && target.contains(active)))) return false;
  return true;
}

function restoreCompanyFinancingInvoker() {
  const target = companyFinancingInvokerTarget();
  if (target && document.contains(target) && typeof target.focus === "function" && !target.closest("[hidden]")) {
    target.focus();
    return document.activeElement === target;
  }
  return false;
}

function selectedFinancingTicker() {
  const symbol = String(_companyHistoryTicker || "").trim().toUpperCase();
  if (COMPANY_FINANCING_TICKERS.includes(symbol)) return symbol;
  if (_previewActiveTab === "company-history") return symbol;
  return "AAPL";
}

function restoreEarningsCalendarInvoker() {
  const target = earningsCalendarInvokerTarget();
  if (target && document.contains(target) && typeof target.focus === "function" && !target.closest("[hidden]")) {
    target.focus();
    return document.activeElement === target;
  }
  return false;
}

let _rateDriverGen = 0;
let _rateDriverPayload = null;
let _spread2s10sGen = 0;
let _spread2s10sPayload = null;
let _laborMacroGen = 0;
let _laborMacroPayload = null;
let _inflationCpiGen = 0;
let _inflationCpiPayload = null;
let _valuationScopeGen = 0;
let _valuationScopePayload = null;
let _valuationScopeError = "";
let _profitBridgeGen = 0;
let _profitBridgeTicker = "AAPL";
let _profitBridgePayload = null;
let _cvxReconciledGen = 0;
let _cvxReconciledPayload = null;
let _futureMacroGen = 0;
let _futureMacroPayloads = {bea:null,g17:null};
let _retailSalesGen = 0;
let _retailSalesPayload = null;
let _housingRenderedGen = 0;
let _housingRenderedPayload = null;
let _ppiMacroGen = 0;
let _ppiMacroPayload = null;
let _annualCashPayload = null;
let _annualCashError = "";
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
let _previewInitialScrollDone = false;
let _industryEvidenceGen = 0;
let _industryEvidencePayload = null;
let _industryEvidenceError = "";
let _industryEvidenceLoading = false;
let _dataRepairGen = 0;
let _dataRepairPayload = null;
let _dataRepairError = "";
let _dataRepairLoading = false;
let _prospectiveAuditGen = 0;
let _prospectiveAuditPayload = null;
let _prospectiveAuditError = "";
let _prospectiveAuditLoading = false;
const _evidenceUnbind = Object.create(null);
let _watchlistSession = null;
let _watchlistUnbind = null;
let _macroGen = 0;
let _macroPayload = null;
let _macroError = "";
let _macroLoadedAsOf = "";
let _macroUi = { horizon: 1 };
let _macroUnbind = null;
let _cachedScreenerGen = 0;
let _cachedScreenerPayload = null;
let _cachedScreenerError = "";
let _cachedScreenerUnavailable = false;
let _cachedScreenerLoading = false;
let _cachedScreenerUi = defaultCachedScreenerUi();
let _cachedScreenerUnbind = null;
let _cachedScreenerFocusIntent = null;
let _relationshipGen = 0;
let _relationshipPayload = null;
let _relationshipError = "";
let _relationshipUnavailable = false;
let _relationshipLoading = false;
let _relationshipIncludeSpy = false;
let _relationshipUi = { metric: "raw", left: "", right: "", theme: "light" };
const _companyHistoryGate = createCompanyDeskLoadGate();
let _companyHistoryTicker = "AAPL";
let _companyHistoryPayload = null;
let _companyHistoryError = "";
let _companyHistoryLoading = false;
let _tailRiskGen = 0;
let _tailRiskPayload = null;
let _tailRiskError = "";
let _tailRiskLoading = false;
let _tailRiskSelected = "AAPL";
let _benchmarkQualGen = 0;
let _benchmarkQualPayload = null;
let _benchmarkQualError = "";
let _benchmarkQualLoading = false;
let _benchmarkQualUnbind = null;
let _previewActiveTab = "brief";
let _operatorBrief = null;
let _tickerContextSession = null;
let _reconciledHistoryHost = null;
let _reconciledHistoryUnbind = null;
let _reconciledHistoryBoundRoot = null;
let _reconciledHistoryBoundHost = null;
let _reconciledHistoryRenderedHtml = "";
let _reconciledHistoryRenderedRevision = "";
let _tickerContextUnbinds = [];
let _tickerContextMode = false;
let _watchlistOriginGen = 0;
let _heldOriginIdentity = null;
let _returningToOrigin = false;
let _tickerContextCompanyPayload = null;
let _tickerContextCompanyError = "";
let _tickerContextCompanyLoading = false;
let _companyHistoryAwaitingExplicitLoad = false;
let _operatorNavApplyingUrl = false;
let _operatorNavUrlRejection = "";
let _operatorNavigation = null;

function host(id) {
  return document.getElementById(id);
}

async function apiGet(path) {
  const url = new URL(path, window.location.origin);
  if (url.origin !== window.location.origin || !ALLOWED_GET_PATHS.has(url.pathname)) {
    return { ok: false, error: "Preview blocked a non-allowlisted request." };
  }
  const response = await fetch(`${url.pathname}${url.search}`, {
    method: "GET",
    credentials: "omit",
    cache: "no-store",
    headers: { Accept: "application/json" },
  });
  const payload = await response.json();
  if (!payload || typeof payload !== "object") {
    return { ok: false, error: "Preview received a non-JSON payload.", httpStatus: response.status };
  }
  return { ...payload, httpStatus: response.status };
}

async function apiGetBytes(path) {
  const url = new URL(path, window.location.origin);
  if (url.origin !== window.location.origin || !ALLOWED_GET_PATHS.has(url.pathname)) {
    throw new Error("Preview blocked a non-allowlisted request.");
  }
  const response = await fetch(`${url.pathname}${url.search}`, {
    method: "GET",
    credentials: "omit",
    cache: "no-store",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw new Error("Preview raw GET failed.");
  return new Uint8Array(await response.arrayBuffer());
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

function downloadBlob(payload, filename) {
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

function combinedDriverPayload() {
  const study = _driverStudyPayload && typeof _driverStudyPayload === "object" ? _driverStudyPayload : {};
  const industry = _driverIndustryPayload && typeof _driverIndustryPayload === "object"
    ? (_driverIndustryPayload.industry || _driverIndustryPayload)
    : (study.industry || {});
  return { ...study, industry };
}

function renderDriverStudiesHost(focusSelector = "") {
  const section = host("researchDriverStudiesSection");
  const body = host("researchDriverStudiesBody");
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
  const focus = focusSelector ? body.querySelector(focusSelector) : null;
  focus?.focus?.({ preventScroll: true });
  if (_driverUi.tab === "industry") mountIndustryLockedComparison(body);
}

function driverSummaryPath(frequency) {
  return `/api/research-desk/driver-studies?frequency=${encodeURIComponent(frequency)}&view=summary`;
}

function driverFullExportPath(frequency) {
  return `/api/research-desk/driver-studies?frequency=${encodeURIComponent(frequency)}&view=full`;
}

function industryQueryFromForm(form) {
  const params = new URLSearchParams();
  params.set("dataset", String(form?.dataset || "local_sector_etf_proxy"));
  if (form?.signal) params.set("signal", String(form.signal));
  if (form?.lookback != null) params.set("lookback", String(form.lookback));
  if (form?.skip != null) params.set("skip", String(form.skip));
  if (form?.trading_bps != null) params.set("trading_bps", String(form.trading_bps));
  if (form?.borrow_bps != null) params.set("borrow_bps", String(form.borrow_bps));
  if (form?.from) params.set("from", String(form.from));
  if (form?.through) params.set("through", String(form.through));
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

async function exportDriverStudyJson(kind) {
  const industry = kind === "industry";
  const frequency = _driverUi.frequency === "weekly" ? "weekly" : "daily";
  const summary = industry ? _driverIndustryPayload : _driverStudyPayload;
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
    out = await apiGet(path);
  } catch {
    out = { ok: false, error: "Full export request failed." };
  }
  if (gen !== _driverExportGen) return;
  _driverUi = { ..._driverUi, exportBusy: false };
  if (!out?.ok) {
    _driverUi = { ..._driverUi, exportError: out?.error || "Full export request failed." };
    renderDriverStudiesHost(industry ? "[data-driver-export='industry']" : "[data-driver-export='sensitivity']");
    return;
  }
  const payload = out.data || {};
  const full = industry ? isFullIndustryExport(payload) : isFullDriverExport(payload);
  if (!full || (industry ? _driverIndustryPayload : _driverStudyPayload) !== summary || !fullStudyMatchesSummary(summary, payload, kind)) {
    _driverUi = { ..._driverUi, exportError: "Full export did not match the displayed study. Refresh or rerun the study and try again." };
    renderDriverStudiesHost(industry ? "[data-driver-export='industry']" : "[data-driver-export='sensitivity']");
    return;
  }
  _driverUi = { ..._driverUi, exportError: "" };
  downloadBlob(payload, industry ? "industry-study.json" : "driver-study.json");
  renderDriverStudiesHost(industry ? "[data-driver-export='industry']" : "[data-driver-export='sensitivity']");
}

function renderRateDriverHost() {
  const hostNode = host("researchRateDriverHost");
  if (!hostNode) return;
  hostNode.innerHTML = researchRateDriverHtml(_rateDriverPayload);
}

async function refreshRateDriverCard() {
  const hostNode = host("researchRateDriverHost");
  if (!hostNode) return null;
  const gen = ++_rateDriverGen;
  if (!_rateDriverPayload) {
    hostNode.innerHTML = researchRateDriverHtml({ status: "loading" });
  }
  let out;
  try {
    out = await apiGet("/api/research-desk/rate-driver?as_of=2026-12-29");
  } catch {
    out = { ok: false, error: "Rate-driver request failed." };
  }
  if (gen !== _rateDriverGen) return null;
  if (!out?.ok) {
    _rateDriverPayload = { status: "unavailable", reason: out?.error || "unavailable" };
    renderRateDriverHost();
    return null;
  }
  _rateDriverPayload = out.data || { status: "unavailable", reason: "empty" };
  renderRateDriverHost();
  return _rateDriverPayload;
}

async function refreshDriverStudiesDesk() {
  const section = host("researchDriverStudiesSection");
  const body = host("researchDriverStudiesBody");
  if (!body) return null;
  void refreshRateDriverCard();
  const gen = ++_driverStudyGen;
  const frequency = _driverUi.frequency === "weekly" ? "weekly" : "daily";
  const path = driverSummaryPath(frequency);
  if (section) section.setAttribute("data-async-state", _driverStudyPayload ? "success" : "loading");
  if (!_driverStudyPayload) body.innerHTML = driverStudiesHtml({ status: "loading" }, _driverUi);
  let out;
  try {
    out = await apiGet(path);
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _driverStudyGen) return null;
  if (!out?.ok) {
    _driverStudyPayload = {
      status: "error",
      ok: false,
      error: out?.error || "Driver study request failed.",
      frequency,
    };
    renderDriverStudiesHost();
    if (section) section.setAttribute("data-async-state", "error");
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
  if (_driverUi.tab === "industry") void loadIndustryTotalReturnEvidence();
  if (!_previewInitialScrollDone) {
    _previewInitialScrollDone = true;
    scrollPreviewNav("drivers");
  }
  return _driverStudyPayload;
}

async function runIndustryStudy(form) {
  const section = host("researchDriverStudiesSection");
  const body = host("researchDriverStudiesBody");
  if (!body) return null;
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
    out = await apiGet(`/api/research-desk/industry-study?${params.toString()}`);
  } catch {
    out = { ok: false, error: "Industry study request failed." };
  }
  if (gen !== _driverIndustryGen) return null;
  if (!out?.ok) {
    _driverIndustryPayload = {
      status: "error",
      ok: false,
      error: out?.error || "Industry study failed.",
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

function captureFoundationsFocus(body) {
  const active = document.activeElement;
  if (!active || !body.contains?.(active)) return { kind: "none" };
  if (active.id === "researchFoundationsQuery") {
    return { kind: "query", caret: typeof active.selectionStart === "number" ? active.selectionStart : null };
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
  mountProspectiveAuditCard(body);
}

async function refreshFoundationsDesk() {
  const body = host("researchFoundationsBody");
  const section = host("researchFoundationsSection");
  if (!body) return null;
  const gen = ++_foundationsGen;
  const hadContent = Boolean(_foundationsPayload) && body.dataset.loaded === "1";
  if (section) section.setAttribute("data-async-state", hadContent ? "success" : "loading");
  if (!hadContent) body.innerHTML = deskLoadingHtml("Loading annotated study cards.");
  else body.insertAdjacentHTML("afterbegin", `<p class="muted research-desk-refresh">Refreshing annotated study cards…</p>`);
  let out;
  try {
    out = await apiGet("/api/research-desk/foundations");
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _foundationsGen) return null;
  body.querySelector(".research-desk-refresh")?.remove();
  if (!out?.ok) {
    if (section) section.setAttribute("data-async-state", "error");
    const error = retryNoticeHtml("researchFoundationsSection", out?.error || "Foundations request failed.", hadContent);
    if (hadContent) {
      renderFoundationsHost();
      body.insertAdjacentHTML("afterbegin", error);
    } else {
      _foundationsPayload = { status: "error", error: out?.error || "Foundations request failed." };
      body.innerHTML = `${researchFoundationsHtml(_foundationsPayload, _foundationsUi)}${error}`;
    }
    bindRetry(body, refreshFoundationsDesk);
    mountProspectiveAuditCard(body);
    void loadProspectiveReadinessAudit();
    return null;
  }
  _foundationsPayload = out.data || {};
  body.dataset.loaded = "1";
  body.dataset.loadedPath = "/api/research-desk/foundations";
  renderFoundationsHost();
  void loadProspectiveReadinessAudit();
  return _foundationsPayload;
}

function captureSourceCoverageFocus(body) {
  const active = document.activeElement;
  if (!active || !body.contains?.(active)) return { kind: "none" };
  const filter = active.getAttribute?.("data-rsc-filter");
  if (filter === "query") {
    return { kind: "query", caret: typeof active.selectionStart === "number" ? active.selectionStart : null };
  }
  if (filter === "section" || filter === "status") return { kind: "filter", attr: filter };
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
  mountBenchmarkQualificationCard();
}

async function refreshSourceCoverageDesk() {
  const body = host("researchSourceCoverageBody");
  const section = host("researchSourceCoverageSection");
  if (!body) return null;
  const gen = ++_sourceCoverageGen;
  const hadContent = Boolean(_sourceCoveragePayload) && body.dataset.loaded === "1";
  if (section) section.setAttribute("data-async-state", hadContent ? "success" : "loading");
  if (!hadContent) body.innerHTML = deskLoadingHtml("Measuring cached research inputs.");
  else body.insertAdjacentHTML("afterbegin", `<p class="muted research-desk-refresh">Refreshing cached source coverage…</p>`);
  let out;
  try {
    out = await apiGet("/api/research-desk/source-coverage");
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _sourceCoverageGen) return null;
  body.querySelector(".research-desk-refresh")?.remove();
  if (!out?.ok) {
    if (section) section.setAttribute("data-async-state", "error");
    const error = retryNoticeHtml("researchSourceCoverageSection", out?.error || "Source coverage request failed.", hadContent);
    if (hadContent) {
      renderSourceCoverageHost();
      body.insertAdjacentHTML("afterbegin", error);
    } else {
      _sourceCoveragePayload = { status: "error", error: out?.error || "Source coverage request failed." };
      body.innerHTML = `${researchSourceCoverageHtml(_sourceCoveragePayload, _sourceCoverageUi)}${error}`;
    }
    bindRetry(body, refreshSourceCoverageDesk);
    mountDataRepairCard(body);
    mountBenchmarkQualificationCard();
    void loadDataRepairReadiness();
    void loadBenchmarkQualification();
    return null;
  }
  _sourceCoveragePayload = out.data || {};
  body.dataset.loaded = "1";
  body.dataset.loadedPath = "/api/research-desk/source-coverage";
  renderSourceCoverageHost();
  void loadDataRepairReadiness();
  void loadBenchmarkQualification();
  void loadSourceRegistry();
  return _sourceCoveragePayload;
}

let _sourceRegistryPayload = null;
let _sourceRegistryUnbind = null;
let _registryHousingFocusPending = false;
let _registryAnchorPending = "";
let _registryAnchorGen = 0;
let _registryAnchorCleanup = null;
let _registryReturnOrigin = null;
let _registryOpenInFlight = false;
let _operatorNavHistoryPush = false;
const REGISTRY_ANCHOR_SETTLE_MS = 4500;

function cancelRegistryAnchorSettle() {
  _registryAnchorGen += 1;
  if (typeof _registryAnchorCleanup === "function") {
    _registryAnchorCleanup();
    _registryAnchorCleanup = null;
  }
}

function registryAnchorInView(target) {
  const rect = target.getBoundingClientRect();
  const topLimit = Math.max(96, Math.min(window.innerHeight * 0.42, window.innerHeight - 120));
  return rect.height > 0 && rect.top >= 0 && rect.top <= topLimit;
}

function catalogCoverageHeading() {
  const body = document.getElementById("researchSourceCoverageBody");
  if (!body || body.closest("[hidden]")) return null;
  return body.querySelector(".rsc-hero h2") || body.querySelector("h2");
}

function registryAnchorTarget(anchor) {
  if (anchor === "researchSourceCoverageBody") return catalogCoverageHeading();
  return document.getElementById(anchor);
}

function registryCatalogHeadingInView(target) {
  if (registryAnchorInView(target)) return true;
  const rect = target.getBoundingClientRect();
  if (!(rect.height > 0 && rect.top >= 0 && rect.bottom <= window.innerHeight + 1)) return false;
  const maxScroll = Math.max(0, Math.ceil((document.documentElement.scrollHeight || 0) - window.innerHeight));
  return window.scrollY >= maxScroll - 2;
}

function scrollRegistryAnchorTarget(anchor, target) {
  if (anchor !== "researchSourceCoverageBody") {
    target.scrollIntoView?.({ block: "start" });
    return;
  }
  const topLimit = Math.max(96, Math.min(window.innerHeight * 0.42, window.innerHeight - 120));
  const rect = target.getBoundingClientRect();
  const desiredTop = Math.min(96, topLimit);
  const nextTop = Math.max(0, window.scrollY + rect.top - desiredTop);
  const maxScroll = Math.max(0, (document.documentElement.scrollHeight || 0) - window.innerHeight);
  window.scrollTo({ top: Math.min(nextTop, maxScroll), left: 0, behavior: "auto" });
}

function syncRegistryReturnButton() {
  const button = document.getElementById("cioRegistryReturn");
  if (!button) return;
  const show = Boolean(_registryReturnOrigin?.sourceId) && _previewActiveTab !== "sources";
  button.hidden = !show;
}

function clearRegistryReturnOrigin() {
  _registryReturnOrigin = null;
  syncRegistryReturnButton();
}

function focusRegistryOriginRow(sourceId) {
  const id = String(sourceId || "");
  if (!/^[A-Za-z0-9_]+$/.test(id)) return;
  const row = document.querySelector(`[data-rsr-nav="${id}"]`);
  row?.focus?.();
  row?.scrollIntoView?.({ block: "nearest" });
}

function returnToSourceRegistryOrigin() {
  const origin = _registryReturnOrigin;
  cancelRegistryAnchorSettle();
  clearRegistryReturnOrigin();
  if (!origin?.sourceId) {
    activatePreviewTab("sources");
    return;
  }
  activatePreviewTab("sources");
  const started = performance.now();
  const restore = () => {
    if (_previewActiveTab !== "sources") return;
    if (document.querySelector(`[data-rsr-nav="${origin.sourceId}"]`)) {
      focusRegistryOriginRow(origin.sourceId);
      return;
    }
    if (performance.now() - started > 2000) return;
    window.setTimeout(restore, 80);
  };
  restore();
}

function settleRegistryAnchor(tab, anchor) {
  cancelRegistryAnchorSettle();
  const gen = _registryAnchorGen;
  const allowed = typeof anchor === "string" && /^[A-Za-z][A-Za-z0-9_-]*$/.test(anchor) ? anchor : "";
  if (!allowed) return;
  const panelId = PREVIEW_TAB_PANELS[tab] || "";
  const panel = panelId ? document.getElementById(panelId) : null;
  let userInterrupted = false;
  let applying = false;
  let lastLayoutKey = "";
  let stablePasses = 0;
  const started = performance.now();
  const onUserIntent = (event) => {
    if (applying || gen !== _registryAnchorGen) return;
    if (event.type === "keydown") {
      const keys = ["Tab", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "PageUp", "PageDown", "Home", "End", " ", "Escape"];
      if (!keys.includes(event.key)) return;
    }
    userInterrupted = true;
    cancelRegistryAnchorSettle();
  };
  const observer = new MutationObserver(() => recheck());
  observer.observe(panel || document.body, { childList: true, subtree: true, characterData: true });
  const resize = typeof ResizeObserver === "function" ? new ResizeObserver(() => recheck()) : null;
  if (resize && panel) resize.observe(panel);
  window.addEventListener("wheel", onUserIntent, { passive: true });
  window.addEventListener("touchmove", onUserIntent, { passive: true });
  window.addEventListener("pointerdown", onUserIntent, true);
  window.addEventListener("keydown", onUserIntent, true);
  const interval = window.setInterval(() => recheck(), 100);
  const timeout = window.setTimeout(() => finish(), REGISTRY_ANCHOR_SETTLE_MS);
  function cleanup() {
    observer.disconnect();
    resize?.disconnect();
    window.clearInterval(interval);
    window.clearTimeout(timeout);
    window.removeEventListener("wheel", onUserIntent);
    window.removeEventListener("touchmove", onUserIntent);
    window.removeEventListener("pointerdown", onUserIntent, true);
    window.removeEventListener("keydown", onUserIntent, true);
  }
  function finish() {
    if (gen !== _registryAnchorGen) return;
    cleanup();
    if (_registryAnchorCleanup === cleanup) _registryAnchorCleanup = null;
  }
  function recheck() {
    if (gen !== _registryAnchorGen || userInterrupted) return;
    if (_previewActiveTab !== tab) {
      finish();
      return;
    }
    if (performance.now() - started > REGISTRY_ANCHOR_SETTLE_MS) {
      finish();
      return;
    }
    const target = registryAnchorTarget(allowed);
    if (!target || target.closest("[hidden]")) return;
    const focused = document.activeElement;
    const loadFocused = Boolean(focused?.hasAttribute?.("data-operator-company-load"));
    const focusedTab = focused?.getAttribute?.("data-research-tab-btn") || "";
    if (focusedTab && focusedTab !== tab) {
      finish();
      return;
    }
    const catalogBody = document.getElementById("researchSourceCoverageBody");
    const allowedFocus =
      !focused ||
      focused === document.body ||
      focused === target ||
      focused === panel ||
      focused === catalogBody ||
      loadFocused ||
      focusedTab === tab ||
      focused.id === "cioRegistryReturn";
    if (!allowedFocus) {
      finish();
      return;
    }
    const rect = target.getBoundingClientRect();
    const panelState = panel?.dataset.asyncState || "";
    const panelBusy = panelState === "loading";
    const layoutKey = `${Math.round(rect.top + window.scrollY)}:${Math.round(rect.height)}:${(target.innerText || "").length}:${panelState}:${(panel?.innerText || "").length}`;
    if (layoutKey === lastLayoutKey) stablePasses += 1;
    else {
      lastLayoutKey = layoutKey;
      stablePasses = 0;
    }
    applying = true;
    if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
    if (!loadFocused && document.activeElement !== target) target.focus?.({ preventScroll: true });
    const inView = allowed === "researchSourceCoverageBody" ? registryCatalogHeadingInView(target) : registryAnchorInView(target);
    if (!inView) scrollRegistryAnchorTarget(allowed, target);
    applying = false;
    const focusedNow = document.activeElement;
    const focusSettled = focusedNow === target || Boolean(focusedNow?.hasAttribute?.("data-operator-company-load"));
    const settledInView = allowed === "researchSourceCoverageBody" ? registryCatalogHeadingInView(target) : registryAnchorInView(target);
    if (!panelBusy && settledInView && focusSettled && stablePasses >= 3 && performance.now() - started > 500) {
      // Keep the bounded observer alive so a late host remount can re-focus before the 4500ms cap.
      return;
    }
  }
  _registryAnchorCleanup = cleanup;
  recheck();
}


function renderSourceRegistryHost() {
  const hostNode = host("researchSourceRegistryHost");
  if (!hostNode) return;
  const focusedNav = hostNode.contains(document.activeElement)
    ? document.activeElement.getAttribute?.("data-rsr-nav") || ""
    : "";
  hostNode.innerHTML = researchSourceRegistryHtml(_sourceRegistryPayload, { forged: true });
  if (typeof _sourceRegistryUnbind === "function") _sourceRegistryUnbind();
  _sourceRegistryUnbind = bindResearchSourceRegistry(hostNode, {
    onOpen(tab, anchor, ticker = "") {
      // The registry maps only fixed source IDs; never accept a ticker or anchor from the DOM.
      const sourceId = hostNode.contains(document.activeElement)
        ? document.activeElement.getAttribute?.("data-rsr-nav") || ""
        : "";
      const bridgeTarget = tab === "company-history" && anchor === "researchProfitBridgeHost" &&
        ["AAPL", "NVDA", "CVX", "GOOGL"].includes(ticker);
      const cvxTarget = tab === "company-history" && ["researchCvxReconciledHost","researchCvxAnnualCashHost"].includes(anchor) && ticker === "CVX";
      const msftTarget = tab === "company-history" && anchor === "researchMsftAnnualCashHost" && ticker === "MSFT";
      if (ticker && !bridgeTarget && !cvxTarget && !msftTarget) {
        activatePreviewTab("sources");
        return;
      }
      _registryOpenInFlight = true;
      try {
        if (msftTarget) {
          // Direct explicit MSFT selection and load. Do not arm or substitute another ticker.
          selectPreviewTab("company-history", { focus: false, scroll: true });
          selectCompanyHistoryTicker("MSFT", { focusMsftAnnual: true });
        } else if (bridgeTarget || cvxTarget) {
          // Arm the exact company before activating/refreshing its desk. Existing bridge generation checks
          // reject slower old-ticker responses. General company history remains explicitly loadable.
          armCompanyHistoryTicker(ticker);
        } else {
          activatePreviewTab(String(tab || "sources"));
        }
      } finally {
        _registryOpenInFlight = false;
      }
      const destTab = String(tab || "sources");
      if (sourceId && destTab !== "sources") {
        _registryReturnOrigin = { sourceId, tab: destTab, anchor: String(anchor || "") };
      } else {
        clearRegistryReturnOrigin();
      }
      syncRegistryReturnButton();
      settleRegistryAnchor(destTab, String(anchor || ""));
    },
  });
  if (
    focusedNav === "source_coverage_catalog" ||
    focusedNav === "cached_screener_leadership" ||
    focusedNav === "company_profit_bridge_AAPL" ||
    focusedNav === "company_profit_bridge_NVDA" ||
    focusedNav === "company_profit_bridge_CVX" ||
    focusedNav === "alphabet_profit_bridge" ||
    focusedNav === "fundamentals_comparison_ttm" ||
    focusedNav === "labor_macro" ||
    focusedNav === "inflation_cpi" ||
    focusedNav === "retail_sales" ||
    focusedNav === "valuation_scope" ||
    focusedNav === "cvx_reconciled_history" ||
    focusedNav === "ppi_macro" ||
    focusedNav === "annual_cash_conversion" ||
    focusedNav === "weekly_stage_context" ||
    focusedNav === "current_sector_breadth" ||
    focusedNav === "cvx_annual_tagged_cash" ||
    focusedNav === "housing_rendered" ||
    focusedNav === "bea_pce_release" ||
    focusedNav === "fed_g17_table11" ||
    focusedNav === "msft_annual_tagged_cash" ||
    focusedNav === "treasury_nominal_par_curve" ||
    focusedNav === "bls_jolts"
  ) {
    hostNode.querySelector(`[data-rsr-nav="${focusedNav}"]`)?.focus();
  }
}

let _sourceClockEpoch = 0;
let _sourceClockRenderer = null;
function sourceClockActive(node) {
  const panel = host("researchSourceCoverageSection");
  return _previewActiveTab === "sources" && !document.body.dataset.operatorOverlay && Boolean(panel && !panel.hidden && node?.isConnected) && node === host("researchSourceClockQualityHost");
}
function disposeSourceClockQuality() {
  ++_sourceClockEpoch;
  _sourceClockRenderer?.dispose();
  _sourceClockRenderer = null;
  const node = host("researchSourceClockQualityHost");
  if (node) { node.dataset.clockQualityState = "idle"; node.innerHTML = '<p class="muted">Open Data Sources to load the evidence-clock diagnostic. This is provenance only; not a source feed or additional registry entry.</p>'; }
}
async function loadSourceClockQuality() {
  const node = host("researchSourceClockQualityHost");
  if (!sourceClockActive(node)) return false;
  const epoch = ++_sourceClockEpoch;
  _sourceClockRenderer?.dispose();
  const renderer = createSourceClockQualityRenderer(node);
  _sourceClockRenderer = renderer;
  const token = renderer.begin();
  const current = () => epoch === _sourceClockEpoch && renderer === _sourceClockRenderer && sourceClockActive(node);
  node.dataset.clockQualityState = "loading";
  node.innerHTML = '<p class="muted">Loading sealed evidence-clock diagnostic.</p>';
  try {
    const out = await apiGet("/api/research-desk/source-clock-quality");
    if (!current()) return false;
    const data = out?.ok === true ? out.data : null;
    const verified = classifySourceClockQuality(data).ok;
    renderer.render(token, data);
    node.dataset.clockQualityState = verified ? "success" : "unavailable";
    return verified;
  } catch {
    if (current()) { renderer.render(token, null); node.dataset.clockQualityState = "unavailable"; }
    return false;
  }
}

async function loadSourceRegistry() {
  const hostNode = host("researchSourceRegistryHost");
  if (!hostNode) return null;
  let out;
  try {
    out = await apiGet("/api/research-desk/source-registry");
  } catch {
    out = { ok: false, error: "Source registry request failed." };
  }
  if (!out?.ok || !out.data) {
    _sourceRegistryPayload = { status: "unavailable" };
    renderSourceRegistryHost();
    return null;
  }
  const classified = classifySourceRegistry(out.data, {
    forged: true,
    payload_digest: "0".repeat(64),
  });
  if (!classified.ok) {
    _sourceRegistryPayload = { status: "unavailable", reason: classified.reason };
    renderSourceRegistryHost();
    return null;
  }
  const next = classified.data;
  const unchanged =
    _sourceRegistryPayload &&
    hostNode.querySelector(".rsr-card") &&
    _sourceRegistryPayload === next;
  _sourceRegistryPayload = next;
  if (!unchanged) renderSourceRegistryHost();
  return _sourceRegistryPayload;
}

function terrainPath() {
  const horizon = [1, 5, 20].includes(Number(_terrainUi.horizon)) ? Number(_terrainUi.horizon) : 1;
  const params = new URLSearchParams();
  params.set("horizon", String(horizon));
  const selected = String(_terrainUi.selectedTicker || "").trim().toUpperCase();
  if (selected && MARKET_TERRAIN_SELECTED.has(selected)) params.set("selected", selected);
  return `/api/research-desk/market-terrain?${params.toString()}`;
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
    return { kind: "sandbox", attr: sandbox, caret: typeof active.selectionStart === "number" ? active.selectionStart : null };
  }
  const selected = active.getAttribute?.("data-mt-select");
  if (selected) return { kind: "select", ticker: selected };
  return { kind: "none" };
}

function restoreTerrainFocus(body, focus) {
  if (!focus || focus.kind === "none") return;
  if (focus.kind === "named") restoreControlFocus(body, `[name="${focus.name}"][value="${focus.value}"]`);
  if (focus.kind === "filter") restoreControlFocus(body, `[data-mt-filter="${focus.attr}"]`);
  if (focus.kind === "sandbox") restoreControlFocus(body, `[data-mt-sandbox-field="${focus.attr}"]`, focus.caret);
  if (focus.kind === "select") restoreControlFocus(body, `[data-mt-select="${focus.ticker}"]`);
}

function renderMarketTerrainHost() {
  const body = host("researchMarketTerrainBody");
  const section = host("researchMarketTerrainSection");
  if (!body) return;
  const housingWasFocused = document.activeElement === host("researchHousingRenderedHost");
  const joltsWasFocused = document.activeElement === host("researchJoltsHost") || Boolean(host("researchJoltsHost")?.contains(document.activeElement));
  const gdpWasFocused = document.activeElement === host("researchBeaGdpHost") || Boolean(host("researchBeaGdpHost")?.contains(document.activeElement));
  const eciWasFocused = document.activeElement === host("researchEciHost") || Boolean(host("researchEciHost")?.contains(document.activeElement));
  const g19WasFocused = document.activeElement === host("researchG19Host") || Boolean(host("researchG19Host")?.contains(document.activeElement));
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
      downloadBlob(payload, exportKind === "hypothetical" ? "market-terrain-hypothetical.json" : "market-terrain-measured.json");
    },
  });
  if (section && _terrainPayload) {
    const status = String(_terrainPayload.status || "");
    section.setAttribute("data-async-state", status === "unavailable" || status === "error" || status === "invalid" ? "error" : "success");
  }
  restoreTerrainFocus(body, focus);
  distinguishLegacyTerrainMacro(body);
  mountMacroSourcesHost();
  if (housingWasFocused && housingTerrainActive()) {
    const target = host("researchHousingRenderedHost");
    if (target) { target.setAttribute("tabindex","-1"); target.focus({preventScroll:true}); }
  }
  if (joltsWasFocused && housingTerrainActive()) {
    const target = host("researchJoltsHost");
    if (target) { target.setAttribute("tabindex", "0"); target.focus({ preventScroll: true }); }
  }
  if (gdpWasFocused && gdpTerrainActive()) {
    const target = host("researchBeaGdpHost");
    if (target) { target.setAttribute("tabindex", "-1"); target.focus({ preventScroll: true }); }
  }
  if (eciWasFocused && eciTerrainActive()) {
    const target = host("researchEciHost");
    if (target) { target.setAttribute("tabindex", "-1"); target.focus({ preventScroll: true }); }
  }
  if (g19WasFocused && g19TerrainActive()) {
    const target = host("researchG19Host");
    if (target) { target.setAttribute("tabindex", "-1"); target.focus({ preventScroll: true }); }
  }
}

const SECTOR_BREADTH_PATH = "/api/research-desk/current-sector-breadth?as_of=2026-12-29";
let _sectorBreadthHost = null;

async function readSectorBreadthBytes() {
  const url = new URL(SECTOR_BREADTH_PATH, window.location.origin);
  if (
    url.origin !== window.location.origin ||
    url.pathname !== "/api/research-desk/current-sector-breadth" ||
    url.search !== "?as_of=2026-12-29"
  ) {
    throw new Error("Preview blocked a non-allowlisted sector breadth request.");
  }
  const response = await fetch(`${url.pathname}${url.search}`, {
    method: "GET",
    credentials: "omit",
    cache: "no-store",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw new Error("Sealed sector breadth is unavailable.");
  return new Uint8Array(await response.arrayBuffer());
}

let _treasuryCurveEpoch = 0;
let _treasuryCurveRenderer = null;
function treasuryCurveTerrainActive(node) {
  return _previewActiveTab === "terrain" && !document.body.dataset.operatorOverlay && node === host("researchTreasuryCurveHost") && !!node?.isConnected && !host("researchMarketTerrainSection")?.hidden;
}
function disposeTreasuryCurve() {
  ++_treasuryCurveEpoch;
  _treasuryCurveRenderer?.invalidate();
  _treasuryCurveRenderer = null;
  const node = host("researchTreasuryCurveHost");
  if (node) { node.dataset.treasuryState = "idle"; node.innerHTML = '<p class="muted">Open Market Terrain to load official Treasury nominal yields through Dec 29. Separate from FRED; not a trade signal.</p>'; }
}
async function loadTreasuryCurve() {
  const node = host("researchTreasuryCurveHost");
  if (!treasuryCurveTerrainActive(node)) return false;
  const epoch = ++_treasuryCurveEpoch;
  _treasuryCurveRenderer?.invalidate();
  const renderer = createTreasuryCurveRenderer(node);
  _treasuryCurveRenderer = renderer;
  const token = renderer.begin();
  const current = () => epoch === _treasuryCurveEpoch && renderer === _treasuryCurveRenderer && treasuryCurveTerrainActive(node);
  node.dataset.treasuryState = "loading";
  node.innerHTML = '<p class="muted">Loading sealed Treasury snapshot.</p>';
  try {
    const url = new URL(TREASURY_CURVE_URL, window.location.origin);
    if (url.origin !== window.location.origin || url.pathname !== "/api/research-desk/treasury-curve" || url.search !== "?as_of=2026-12-29") throw new Error("Blocked Treasury source request");
    const response = await fetch(url.pathname + url.search, {method:"GET",credentials:"omit",cache:"no-store",headers:{Accept:"application/json"}});
    if (!current()) return false;
    if (!response.ok) throw new Error("Treasury unavailable");
    const bytes = new Uint8Array(await response.arrayBuffer());
    if (!current()) return false;
    const rendered = await renderer.render(token, bytes);
    if (!current()) return false;
    node.dataset.treasuryState = rendered ? "success" : "unavailable";
    return rendered;
  } catch {
    if (current()) { node.dataset.treasuryState = "unavailable"; node.innerHTML = '<p class="muted">Unverified Treasury source snapshot. No data shown.</p>'; }
    return false;
  }
}

function cleanupSectorBreadth() {
  if (_sectorBreadthHost && typeof _sectorBreadthHost.cleanup === "function") {
    _sectorBreadthHost.cleanup();
  }
  _sectorBreadthHost = null;
}

function loadSectorBreadth() {
  const card = host("sector-breadth-card");
  if (!card) return Promise.resolve(false);
  cleanupSectorBreadth();
  _sectorBreadthHost = mountSectorBreadth(card, readSectorBreadthBytes);
  return _sectorBreadthHost.load();
}

async function refreshMarketTerrainDesk() {
  const body = host("researchMarketTerrainBody");
  const section = host("researchMarketTerrainSection");
  if (!body) return null;
  const gen = ++_terrainGen;
  const path = terrainPath();
  const hadContent = Boolean(_terrainPayload) && body.dataset.loaded === "1" && body.dataset.loadedPath === path;
  if (section) section.setAttribute("data-async-state", hadContent ? "success" : "loading");
  if (!hadContent) body.innerHTML = marketTerrainHtml({ status: "loading" }, _terrainUi);
  else body.insertAdjacentHTML("afterbegin", `<p class="muted research-desk-refresh">Refreshing cached market terrain…</p>`);
  let out;
  try {
    out = await apiGet(path);
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _terrainGen) return null;
  body.querySelector(".research-desk-refresh")?.remove();
  if (!out?.ok) {
    if (section) section.setAttribute("data-async-state", "error");
    const error = retryNoticeHtml("researchMarketTerrainSection", out?.error || "Market terrain request failed.", hadContent);
    if (hadContent) {
      renderMarketTerrainHost();
      body.insertAdjacentHTML("afterbegin", error);
    } else {
      _terrainPayload = { status: "error", error: out?.error || "Market terrain request failed." };
      body.innerHTML = `${marketTerrainHtml(_terrainPayload, _terrainUi)}${error}`;
    }
    bindRetry(body, refreshMarketTerrainDesk);
    return null;
  }
  _terrainPayload = out.data || {};
  body.dataset.loaded = "1";
  body.dataset.loadedPath = path;
  renderMarketTerrainHost();
  void loadMacroSources();
  void loadSpread2s10s();
  void loadLaborMacro();
  void loadInflationCpi();
  void loadRetailSales();
  if (futureMacroActive()) void loadFutureMacro();
  void loadPpiMacro();
  if (housingTerrainActive()) void loadHousingRendered();
  if (housingTerrainActive()) void loadJolts();
  if (gdpTerrainActive()) void loadGdpTerrain();
  if (eciTerrainActive()) void loadEci();
  if (g19TerrainActive()) void loadG19();
  return _terrainPayload;
}

function ensureValuationState() {
  if (!_valuationState) _valuationState = createBlankWorkbookSet();
  if (!_valuationUi) _valuationUi = defaultValuationUiState();
}

function createValuationPrefillHostState(selectedId = "") {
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

function invalidateValuationPrefillHost(hostState, { keepInputs = true } = {}) {
  const current = hostState && typeof hostState === "object" ? hostState : createValuationPrefillHostState();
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

function beginValuationPrefillRequest(hostState, { ticker, asOf, selectedId } = {}) {
  const current = hostState && typeof hostState === "object" ? hostState : createValuationPrefillHostState(selectedId);
  const nextTicker = String(ticker || "").trim().toUpperCase();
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
    return { ...cleared, error: "Enter an allowlisted ticker and an exact YYYY-MM-DD as-of date." };
  }
  return {
    ...cleared,
    loading: true,
    target: { selectedId: nextSelected, ticker: nextTicker, asOf: nextAsOf, gen },
  };
}

function acceptValuationPrefillResponse(hostState, { gen, payload, selectedId, ok = true, error = null } = {}) {
  const current = hostState && typeof hostState === "object" ? hostState : createValuationPrefillHostState();
  if (gen !== current.gen) return current;
  if (!current.target || current.target.gen !== gen) return current;
  const currentSelected = String(selectedId || current.selectedId || "");
  if (currentSelected !== current.target.selectedId || String(current.selectedId || "") !== current.target.selectedId) {
    return { ...current, loading: false, payload: null, target: null, selected: {}, error: null };
  }
  if (!ok) {
    return { ...current, loading: false, payload: null, selected: {}, error: error || "Prefill request failed." };
  }
  const gotTicker = String(payload?.ticker || "").trim().toUpperCase();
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
  return { ...current, loading: false, payload: payload || {}, error: null, selected: {} };
}

function canApplyValuationPrefill(hostState, { companyId, selectedId, payload } = {}) {
  const current = hostState && typeof hostState === "object" ? hostState : createValuationPrefillHostState();
  const target = current.target;
  const currentPayload = payload || current.payload;
  if (!target || !currentPayload || current.loading) return false;
  if (String(companyId || "") !== String(target.selectedId || "")) return false;
  if (String(selectedId || "") !== String(target.selectedId || "")) return false;
  if (String(current.selectedId || "") !== String(target.selectedId || "")) return false;
  const gotTicker = String(currentPayload.ticker || "").trim().toUpperCase();
  const gotAsOf = String(currentPayload.as_of || "").trim();
  return gotTicker === target.ticker && gotAsOf === target.asOf;
}

function safePrefillApplyFieldIds(payload, fieldIds) {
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

function applyValuationPrefillIfCurrent({ host: hostState, state, companyId, fieldIds } = {}) {
  const currentHost = hostState && typeof hostState === "object" ? hostState : createValuationPrefillHostState();
  const currentState = state && typeof state === "object" ? state : createBlankWorkbookSet();
  if (!canApplyValuationPrefill(currentHost, { companyId, selectedId: currentState.selectedId, payload: currentHost.payload })) {
    return { applied: false, host: currentHost, state: currentState, reason: "stale_prefill_target" };
  }
  const safeIds = safePrefillApplyFieldIds(currentHost.payload, fieldIds);
  if (!safeIds.length) {
    return { applied: false, host: currentHost, state: currentState, reason: "no_safe_fields" };
  }
  return {
    applied: true,
    host: { ...currentHost, selected: {} },
    state: reduceValuationWorkbook(currentState, { type: "prefillApply", payload: currentHost.payload, fieldIds: safeIds }),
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

function commitValuationPrefillHost(hostState) {
  _valuationPrefillGen = Number(hostState?.gen || 0);
  _valuationPrefillTarget = hostState?.target || null;
  _valuationUi = {
    ...(_valuationUi || defaultValuationUiState()),
    prefillTicker: String(hostState?.ticker || ""),
    prefillAsOf: String(hostState?.asOf || ""),
    prefillPayload: hostState?.payload || null,
    prefillError: hostState?.error || null,
    prefillSelected: hostState?.selected && typeof hostState.selected === "object" ? hostState.selected : {},
    prefillLoading: hostState?.loading === true,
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
    const ticker = String(ui.prefillPayload.ticker || "").trim().toUpperCase();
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
    return { kind: "prefill-ticker", caret: typeof active.selectionStart === "number" ? active.selectionStart : null };
  }
  if (active.getAttribute?.("data-vw-prefill-asof") != null) {
    return { kind: "prefill-asof", caret: typeof active.selectionStart === "number" ? active.selectionStart : null };
  }
  const select = active.getAttribute?.("data-vw-select");
  if (select) return { kind: "select", id: select };
  const prefillField = active.getAttribute?.("data-vw-prefill-field");
  if (prefillField) return { kind: "prefill-field", id: prefillField };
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
  if (focus.kind === "prefill-field" && focus.id) {
    restoreControlFocus(body, `[data-vw-prefill-field="${focus.id}"]`);
  }
}

function prefillDraftFromBody(body) {
  return {
    ticker: String(body.querySelector?.("[data-vw-prefill-ticker]")?.value || "")
      .trim()
      .toUpperCase(),
    asOf: String(body.querySelector?.("[data-vw-prefill-asof]")?.value || "").trim(),
  };
}

function clearPrefillIfDraftChanged(body) {
  const draft = prefillDraftFromBody(body);
  const hostState = snapshotValuationPrefillHost();
  const previewTicker = String(hostState.target?.ticker || hostState.payload?.ticker || hostState.ticker || "")
    .trim()
    .toUpperCase();
  const previewAsOf = String(hostState.target?.asOf || hostState.payload?.as_of || hostState.asOf || "").trim();
  const hasPreview = Boolean(
    hostState.payload || hostState.target || hostState.loading || Object.keys(hostState.selected || {}).length,
  );
  _valuationUi = {
    ...(_valuationUi || defaultValuationUiState()),
    prefillTicker: draft.ticker,
    prefillAsOf: draft.asOf,
  };
  if (!hasPreview) return;
  if (draft.ticker === previewTicker && draft.asOf === previewAsOf) return;
  commitValuationPrefillHost({
    ...invalidateValuationPrefillHost(
      { ...hostState, selectedId: String(_valuationState?.selectedId || "") },
      { keepInputs: true },
    ),
    ticker: draft.ticker,
    asOf: draft.asOf,
  });
  renderValuationWorkbookHost();
}

function renderValuationWorkbookHost() {
  const body = host("researchValuationWorkbookBody");
  const section = host("researchValuationWorkbookSection");
  if (!body) return;
  ensureValuationState();
  const focus = captureValuationFocus(body);
  const renderUi = valuationUiForRender();
  body.innerHTML = `${carriedTickerNoteHtml("valuation")}${valuationWorkbookHtml(_valuationState, renderUi)}`;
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
      const result = applyValuationPrefillIfCurrent({
        host: snapshotValuationPrefillHost(),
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
  if (body.dataset.prefillDraftWired !== "1") {
    body.dataset.prefillDraftWired = "1";
    body.addEventListener("input", (event) => {
      const target = event.target;
      if (!target || (target.getAttribute?.("data-vw-prefill-ticker") == null && target.getAttribute?.("data-vw-prefill-asof") == null)) {
        return;
      }
      clearPrefillIfDraftChanged(body);
    });
  }
  if (section) section.setAttribute("data-async-state", "success");
  restoreValuationFocus(body, focus);
  mountTickerContextHosts();
}

async function requestValuationPrefillCandidates(request = {}) {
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
    out = await apiGet(path);
  } catch {
    out = { ok: false, error: "Prefill request failed." };
  }
  if (gen !== _valuationPrefillGen) return null;
  const accepted = acceptValuationPrefillResponse(snapshotValuationPrefillHost(), {
    gen,
    payload: out?.data,
    selectedId: _valuationState.selectedId,
    ok: out?.ok === true,
    error: out?.error || "Prefill request failed.",
  });
  if (accepted.gen !== gen) return null;
  commitValuationPrefillHost(accepted);
  renderValuationWorkbookHost();
  return accepted.payload;
}

async function refreshValuationWorkbookDesk() {
  const body = host("researchValuationWorkbookBody");
  const section = host("researchValuationWorkbookSection");
  if (!body) return null;
  ensureValuationState();
  if (section) section.setAttribute("data-async-state", "success");
  renderValuationWorkbookHost();
  void refreshValuationScope();
  return _valuationState;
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
  if (typeof _evidenceUnbind[kind] === "function") {
    _evidenceUnbind[kind]();
    _evidenceUnbind[kind] = null;
  }
  hostEl.querySelector(`[data-reac-kind="${kind}"]`)?.remove();
  hostEl.insertAdjacentHTML("beforeend", evidenceCardHtml(kind));
  _evidenceUnbind[kind] = bindResearchEvidenceAuditCards(hostEl, {
    onRetry(retryKind) {
      if (retryKind === "industry") void loadIndustryTotalReturnEvidence({ force: true });
      if (retryKind === "repair") void loadDataRepairReadiness({ force: true });
      if (retryKind === "prospective") void loadProspectiveReadinessAudit({ force: true });
    },
  });
}

function mountIndustryLockedComparison(body) {
  const panel = body?.querySelector?.("#driverStudiesPanelIndustry") || document.getElementById("driverStudiesPanelIndustry");
  replaceAuditCard(panel || body, "industry");
}

function mountDataRepairCard(body) {
  replaceAuditCard(body, "repair");
}

function mountProspectiveAuditCard(body) {
  replaceAuditCard(body, "prospective");
}

async function getEvidenceWithBoundedRetry(path) {
  let last = { ok: false, error: "Request failed." };
  for (let attempt = 0; attempt <= 2; attempt += 1) {
    try {
      last = await apiGet(path);
    } catch {
      last = { ok: false, error: "Request failed." };
    }
    if (last?.ok) return last;
    if (!evidenceRetryAllowed(last?.httpStatus, attempt + 1)) return last;
  }
  return last;
}

async function loadIndustryTotalReturnEvidence({ force = false } = {}) {
  const body = host("researchDriverStudiesBody");
  if (!force && _industryEvidencePayload && !_industryEvidenceError) {
    mountIndustryLockedComparison(body);
    return _industryEvidencePayload;
  }
  const gen = ++_industryEvidenceGen;
  _industryEvidenceLoading = true;
  _industryEvidenceError = "";
  mountIndustryLockedComparison(body);
  const out = await getEvidenceWithBoundedRetry(EVIDENCE_GET_PATHS.industry);
  if (!shouldApplyEvidenceLoad(gen, _industryEvidenceGen)) return null;
  _industryEvidenceLoading = false;
  const unwrapped = unwrapResearchDeskEvidence({
    ok: out?.ok,
    data: out?.data,
    error: out?.error,
    status: out?.httpStatus,
  });
  if (!unwrapped.ok) {
    _industryEvidencePayload = unwrapped.payload;
    _industryEvidenceError = unwrapped.reason || "Industry total-return evidence request failed.";
  } else {
    _industryEvidencePayload = unwrapped.payload;
    _industryEvidenceError = "";
  }
  mountIndustryLockedComparison(body);
  return _industryEvidencePayload;
}

async function loadDataRepairReadiness({ force = false } = {}) {
  const body = host("researchSourceCoverageBody");
  if (!force && _dataRepairPayload && !_dataRepairError) {
    mountDataRepairCard(body);
    return _dataRepairPayload;
  }
  const gen = ++_dataRepairGen;
  _dataRepairLoading = true;
  _dataRepairError = "";
  mountDataRepairCard(body);
  const out = await getEvidenceWithBoundedRetry(EVIDENCE_GET_PATHS.dataRepair);
  if (!shouldApplyEvidenceLoad(gen, _dataRepairGen)) return null;
  _dataRepairLoading = false;
  const unwrapped = unwrapResearchDeskEvidence({
    ok: out?.ok,
    data: out?.data,
    error: out?.error,
    status: out?.httpStatus,
  });
  if (!unwrapped.ok) {
    _dataRepairPayload = unwrapped.payload;
    _dataRepairError = unwrapped.reason || "Data-repair readiness request failed.";
  } else {
    _dataRepairPayload = unwrapped.payload;
    _dataRepairError = "";
  }
  mountDataRepairCard(body);
  return _dataRepairPayload;
}

const QUALIFICATION_DIGEST_PATH = "/api/research-desk/alpha-qualification-digest";
const _qualificationDigestGate = createQualificationDigestGate();
const QUALIFICATION_DIGEST_IDLE =
  '<p class="muted">Open Foundations to load the sealed qualification digest. No alpha is qualified.</p>';

function qualificationDigestHost() {
  return document.getElementById("researchAlphaQualificationDigestHost");
}

function clearQualificationDigestHost() {
  _qualificationDigestGate.invalidate();
  const hostEl = qualificationDigestHost();
  if (hostEl) hostEl.innerHTML = QUALIFICATION_DIGEST_IDLE;
}

function qualificationDigestOverlayOpen() {
  return Boolean(_earningsCalendarOpen || _companyFinancingOpen || _alphabetIssuerOpen);
}

function qualificationDigestCommitAllowed(hostEl) {
  if (_previewActiveTab !== "foundations") return false;
  if (qualificationDigestOverlayOpen()) return false;
  if (!hostEl || hostEl !== qualificationDigestHost() || hostEl.isConnected !== true) return false;
  const panel = document.getElementById("researchFoundationsSection");
  if (!panel || panel.hidden || panel.classList.contains("research-tab-hidden")) return false;
  if (panel.getAttribute("aria-hidden") === "true") return false;
  return panel.contains(hostEl);
}

async function loadQualificationDigest() {
  const hostEl = qualificationDigestHost();
  if (!hostEl) return null;
  return _qualificationDigestGate.request(
    async () => {
      const url = new URL(QUALIFICATION_DIGEST_PATH, window.location.origin);
      if (url.origin !== window.location.origin || !ALLOWED_GET_PATHS.has(url.pathname) || url.search) {
        throw new Error("Preview blocked a non-allowlisted request.");
      }
      const response = await fetch(url.pathname, {
        method: "GET",
        credentials: "omit",
        cache: "no-store",
        headers: { Accept: "application/json" },
      });
      if (!response.ok) throw new Error("Qualification digest request failed.");
      return new Uint8Array(await response.arrayBuffer());
    },
    (payload) => {
      if (!qualificationDigestCommitAllowed(hostEl)) return;
      hostEl.innerHTML = qualificationDigestHtml(payload);
    },
  );
}

async function loadProspectiveReadinessAudit({ force = false } = {}) {
  const body = host("researchFoundationsBody");
  if (!force && _prospectiveAuditPayload && !_prospectiveAuditError) {
    mountProspectiveAuditCard(body);
    return _prospectiveAuditPayload;
  }
  const gen = ++_prospectiveAuditGen;
  _prospectiveAuditLoading = true;
  _prospectiveAuditError = "";
  mountProspectiveAuditCard(body);
  const out = await getEvidenceWithBoundedRetry(EVIDENCE_GET_PATHS.prospective);
  if (!shouldApplyEvidenceLoad(gen, _prospectiveAuditGen)) return null;
  _prospectiveAuditLoading = false;
  const unwrapped = unwrapResearchDeskEvidence({
    ok: out?.ok,
    data: out?.data,
    error: out?.error,
    status: out?.httpStatus,
  });
  if (!unwrapped.ok) {
    _prospectiveAuditPayload = unwrapped.payload;
    _prospectiveAuditError = unwrapped.reason || "Prospective readiness audit request failed.";
  } else {
    _prospectiveAuditPayload = unwrapped.payload;
    _prospectiveAuditError = "";
  }
  mountProspectiveAuditCard(body);
  return _prospectiveAuditPayload;
}

function exactPreviewAsOf(value) {
  const text = String(value || "").trim();
  return PREFILL_ASOF_RE.test(text) ? text : "";
}

function terrainMacroAsOf(payload) {
  if (!payload || typeof payload !== "object") return "";
  return exactPreviewAsOf(payload.as_of) || exactPreviewAsOf(payload.session_date);
}

function closedMacroPayload(reason) {
  return {
    schema_id: "research_macro_sources_v1",
    status: "unavailable",
    authorized: false,
    reason: reason || "Macro sources are unavailable.",
    series: [],
    measured_count: null,
  };
}

function distinguishLegacyTerrainMacro(body) {
  const section = body?.querySelector?.(".mt-macro");
  if (!section) return;
  section.classList.add("cio-preview-legacy-macro");
  const heading = section.querySelector("#mtMacroHeading");
  if (heading) heading.textContent = "Legacy compact-cache snapshot";
  const note = section.querySelector(":scope > .mt-note");
  if (note) {
    note.textContent =
      "These rows are compact-cache ETF proxies and gaps. They are not the verified government FRED prints. Missing compact-cache sources stay missing. No proxy is substituted.";
  }
  section.querySelectorAll(".mt-macro-item").forEach((item) => {
    const id = item.querySelector("strong")?.textContent?.trim() || "";
    if (id !== "DGS10" && id !== "RATES") return;
    item.setAttribute("data-legacy-macro-gap", id);
    const valueEl = item.querySelector(".mono-nums");
    const reasonEl = item.querySelector(".mt-note");
    if (valueEl && /unavailable/i.test(valueEl.textContent || "")) {
      valueEl.textContent = "Not in legacy snapshot";
    }
    if (!reasonEl) return;
    reasonEl.textContent =
      id === "DGS10"
        ? "The 10-year Treasury yield is not stored in the legacy compact-cache snapshot. The verified government DGS10 print is in the FRED cards above. DGS10 is not TLT."
        : "No local rates series is stored in the legacy compact-cache snapshot. Verified government DGS10 and DGS2 prints are in the FRED cards above. TLT is not a yield substitute.";
  });
}

function verifiedMacroStripHtml(payload) {
  const series = Array.isArray(payload?.series) ? payload.series : [];
  const wanted = ["DGS10", "DGS2", "DCOILWTICO", "DTWEXBGS"];
  const cards = wanted.map((id) => {
    const row = series.find((item) => item && item.id === id) || {};
    const level = typeof row.level === "number" && Number.isFinite(row.level) ? String(row.level) : "Unknown";
    const observed = typeof row.observation_date === "string" && row.observation_date ? row.observation_date : "Unknown";
    const unit = typeof row.unit === "string" && row.unit ? row.unit : "";
    return `<article class="cio-preview-macro-card" data-verified-series="${id}"><strong>${id}</strong><span class="mono-nums">${level}${unit ? ` ${unit}` : ""}</span><small>Observation ${observed} · FRED · not a proxy</small></article>`;
  });
  cards.push(researchSpread2s10sHtml(_spread2s10sPayload));
  cards.push(researchLaborMacroCardsHtml(_laborMacroPayload));
  return `<section id="researchMacroVerifiedStrip" class="cio-preview-macro-strip" aria-label="Verified government macro prints">${cards.join("")}</section>`;
}

async function loadSpread2s10s() {
  const gen = ++_spread2s10sGen;
  let out;
  try {
    out = await apiGet("/api/research-desk/spread-2s10s?as_of=2026-12-29");
  } catch {
    out = { ok: false };
  }
  if (gen !== _spread2s10sGen) return null;
  _spread2s10sPayload = out?.ok ? out.data : { status: "unavailable" };
  mountMacroSourcesHost();
  return _spread2s10sPayload;
}

async function loadLaborMacro() {
  const gen = ++_laborMacroGen;
  let out;
  try {
    out = await apiGet("/api/research-desk/labor-macro?as_of=2026-12-29");
  } catch {
    out = { ok: false };
  }
  if (gen !== _laborMacroGen) return null;
  _laborMacroPayload = out?.ok ? out.data : { status: "unavailable" };
  mountMacroSourcesHost();
  return _laborMacroPayload;
}

async function loadInflationCpi() {
  const gen = ++_inflationCpiGen;
  let out;
  try {
    out = await apiGet("/api/research-desk/inflation-cpi?as_of=2026-12-29");
  } catch {
    out = { ok: false };
  }
  if (gen !== _inflationCpiGen) return null;
  _inflationCpiPayload = out?.ok ? out.data : { status: "unavailable", reason: "unavailable" };
  mountInflationCpiHost();
  return _inflationCpiPayload;
}

function mountInflationCpiHost() {
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  let hostEl = body.querySelector("#researchInflationCpiHost");
  if (!hostEl) {
    const markup = `<div id="researchInflationCpiHost" data-research-inflation-cpi-host="1"></div>`;
    const laborEl = body.querySelector("#researchLaborMacroHost");
    const macroHost = body.querySelector("#researchMacroSourcesHost");
    const stripEl = body.querySelector("#researchMacroVerifiedStrip");
    if (macroHost) macroHost.insertAdjacentHTML("afterend", markup);
    else if (laborEl) laborEl.insertAdjacentHTML("afterend", markup);
    else if (stripEl) stripEl.insertAdjacentHTML("afterend", markup);
    else body.insertAdjacentHTML("afterbegin", markup);
    hostEl = body.querySelector("#researchInflationCpiHost");
  }
  if (!hostEl) return;
  hostEl.innerHTML = researchInflationCpiHtml(_inflationCpiPayload || { status: "unavailable", reason: "CPI receipt has not been loaded." });
}

function mountMacroSourcesHost() {
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  distinguishLegacyTerrainMacro(body);
  let stripEl = body.querySelector("#researchMacroVerifiedStrip");
  const stripMarkup = verifiedMacroStripHtml(_macroPayload);
  if (!stripEl) {
    body.insertAdjacentHTML("afterbegin", stripMarkup);
    stripEl = body.querySelector("#researchMacroVerifiedStrip");
  } else {
    stripEl.outerHTML = stripMarkup;
    stripEl = body.querySelector("#researchMacroVerifiedStrip");
  }
  let laborEl = body.querySelector("#researchLaborMacroHost");
  const laborMarkup = researchLaborMacroPanelHtml(_laborMacroPayload);
  if (!laborEl) {
    if (stripEl) stripEl.insertAdjacentHTML("afterend", laborMarkup);
    else body.insertAdjacentHTML("afterbegin", laborMarkup);
    laborEl = body.querySelector("#researchLaborMacroHost");
  } else {
    laborEl.outerHTML = laborMarkup;
    laborEl = body.querySelector("#researchLaborMacroHost");
    if (stripEl && laborEl && stripEl.nextElementSibling !== laborEl) {
      stripEl.insertAdjacentElement("afterend", laborEl);
    }
  }
  let hostEl = body.querySelector("#researchMacroSourcesHost");
  if (!hostEl) {
    const markup = `<div id="researchMacroSourcesHost" data-research-macro-host="1"></div>`;
    if (laborEl) laborEl.insertAdjacentHTML("afterend", markup);
    else if (stripEl) stripEl.insertAdjacentHTML("afterend", markup);
    else body.insertAdjacentHTML("afterbegin", markup);
    hostEl = body.querySelector("#researchMacroSourcesHost");
  } else if (laborEl && laborEl.nextElementSibling !== hostEl) {
    laborEl.insertAdjacentElement("afterend", hostEl);
  } else if (!laborEl && stripEl && stripEl.nextElementSibling !== hostEl) {
    stripEl.insertAdjacentElement("afterend", hostEl);
  } else if (!stripEl && body.firstElementChild !== hostEl) {
    body.insertAdjacentElement("afterbegin", hostEl);
  }
  if (!hostEl) return;
  if (typeof _macroUnbind === "function") {
    _macroUnbind();
    _macroUnbind = null;
  }
  const payload = _macroPayload || closedMacroPayload(_macroError || "Macro sources have not been loaded.");
  hostEl.innerHTML = researchMacroSourcesHtml(payload, _macroUi);
  _macroUnbind = bindResearchMacroSources(hostEl, {
    onHorizonChange(horizon) {
      const next = [1, 5, 20].includes(Number(horizon)) ? Number(horizon) : 1;
      _macroUi = { ..._macroUi, horizon: next };
      mountMacroSourcesHost();
    },
  });
  mountInflationCpiHost();
  mountFutureMacroHost();
  mountRetailSalesHost();
  mountPpiMacroHost();
  mountHousingRenderedHost();
  mountJoltsHost();
  mountGdpTerrainHost();
  mountEciHost();
  mountG19Host();
}

function disposeHousingRendered() {
  ++_housingRenderedGen;
  _registryHousingFocusPending = false;
  _housingRenderedPayload = null;
  host("researchMarketTerrainBody")?.querySelector("#researchHousingRenderedHost")?.remove();
  disposeJoltsHost();
}

function housingTerrainActive() {
  const section = host("researchMarketTerrainSection");
  return _previewActiveTab === "terrain" && Boolean(section && !section.hidden);
}

function registryAnchorReady(anchor) {
  if (anchor === "researchBeaPceHost") return document.querySelector("#researchBeaPceHost tbody")?.children.length === 7;
  if (anchor === "researchFedG17Host") return document.querySelector("#researchFedG17Host tbody")?.children.length === 35;
  if (anchor === "researchTreasuryCurveHost") return document.getElementById("researchTreasuryCurveHost")?.dataset.treasuryState === "success";
  if (anchor === "researchJoltsHost") return Boolean(document.querySelector("#researchJoltsHost")?.innerText.includes("7739"));
  if (anchor === "researchBeaGdpHost") return Boolean(document.querySelector("#researchBeaGdpHost")?.innerText.includes("4.3"));
  if (anchor === "researchEciHost") return Boolean(document.querySelector("#researchEciHost")?.innerText.includes("September 2026"));
  if (anchor === "researchG19Host") return Boolean(document.querySelector("#researchG19Host")?.innerText.includes("5,224.4"));
  return false;
}

async function waitRegistryAnchorReady(anchor, gen) {
  const end = Date.now() + 20000;
  while (Date.now() < end) {
    if (gen !== _registryAnchorGen || _previewActiveTab !== "terrain" || _registryAnchorPending !== anchor) return;
    if (registryAnchorReady(anchor)) {
      const target = document.getElementById(anchor);
      if (target) target.scrollIntoView?.({ block: "start" });
      _registryAnchorPending = "";
      return;
    }
    await new Promise((resolve) => window.setTimeout(resolve, 100));
  }
}

function mountHousingRenderedHost() {
  if (!housingTerrainActive()) return;
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  let node = body.querySelector("#researchHousingRenderedHost");
  const anchor = body.querySelector("#researchPpiMacroHost") || body.querySelector("#researchRetailSalesHost");
  if (!node) {
    node = document.createElement("div");
    node.id = "researchHousingRenderedHost";
    if (anchor) anchor.after(node); else body.append(node);
  }
  node.innerHTML = researchHousingRenderedHtml(_housingRenderedPayload);
  if (_registryHousingFocusPending && _housingRenderedPayload) {
    _registryHousingFocusPending = false;
    // Transfer only while the user is still on the intended desk focus, never on an intervening control.
    if (document.activeElement === host("researchMarketTerrainSection") && housingTerrainActive()) {
      node.setAttribute("tabindex", "-1");
      node.focus({ preventScroll: true });
      node.scrollIntoView({ block: "start" });
    }
  }
}

async function loadHousingRendered() {
  const gen = ++_housingRenderedGen;
  _housingRenderedPayload = null;
  mountHousingRenderedHost();
  let out;
  try { out = await apiGet("/api/research-desk/housing-rendered"); }
  catch { out = null; }
  if (gen !== _housingRenderedGen || !housingTerrainActive()) return null;
  _housingRenderedPayload = out?.ok === true ? out.data : null;
  mountHousingRenderedHost();
  return _housingRenderedPayload;
}

const _joltsGate = createJoltsRequestGate();
let _joltsPayload = null;

function joltsHostHtml(payload) {
  const before = classifyJolts(payload);
  const inner = joltsHtml(before.ok ? before.data : null);
  const after = before.ok ? classifyJolts(before.data) : { ok: false };
  const digestOk = before.ok === true && after.ok === true && before.data.payload_digest === JOLTS_DIGEST && after.data.payload_digest === JOLTS_DIGEST;
  const body = digestOk ? inner : joltsHtml(null);
  return `<section class="jolts-host" aria-labelledby="researchJoltsHeading">
    <h2 id="researchJoltsHeading">JOLTS/openings hires quits</h2>
    <p class="muted">Pinned historical BLS receipt. Source cutoff Dec 29, 2026. Latest observation Oct 2026. Not latest-live. Not a current labor-market claim.</p>
    <div class="table-wrap" tabindex="0" role="region" aria-label="JOLTS openings hires and quits scroll">${body}</div>
  </section>`;
}

function disposeJoltsHost() {
  _joltsGate.invalidate();
  _joltsPayload = null;
  host("researchMarketTerrainBody")?.querySelector("#researchJoltsHost")?.remove();
}

function mountJoltsHost() {
  if (!housingTerrainActive()) return;
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  let node = body.querySelector("#researchJoltsHost");
  const anchor = body.querySelector("#researchHousingRenderedHost") || body.querySelector("#researchPpiMacroHost");
  if (!node) {
    node = document.createElement("div");
    node.id = "researchJoltsHost";
    node.setAttribute("tabindex", "0");
    if (anchor) anchor.after(node); else body.append(node);
  }
  node.innerHTML = joltsHostHtml(_joltsPayload);
}

async function loadJolts() {
  if (!housingTerrainActive()) return null;
  _joltsPayload = null;
  mountJoltsHost();
  await _joltsGate.request(
    async () => {
      const out = await apiGet("/api/research-desk/jolts?as_of=2026-12-29");
      return out?.ok === true ? out.data : null;
    },
    (value) => {
      if (!housingTerrainActive()) return;
      _joltsPayload = value;
      mountJoltsHost();
    },
  );
  return _joltsPayload;
}

function mountPpiMacroHost() {
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  let hostEl = body.querySelector("#researchPpiMacroHost");
  if (!hostEl) {
    const markup = `<div id="researchPpiMacroHost" data-research-ppi-macro-host="1"></div>`;
    const retailHost = body.querySelector("#researchRetailSalesHost");
    const cpiHost = body.querySelector("#researchInflationCpiHost");
    const macroHost = body.querySelector("#researchMacroSourcesHost");
    const stripEl = body.querySelector("#researchMacroVerifiedStrip");
    if (retailHost) retailHost.insertAdjacentHTML("afterend", markup);
    else if (cpiHost) cpiHost.insertAdjacentHTML("afterend", markup);
    else if (macroHost) macroHost.insertAdjacentHTML("afterend", markup);
    else if (stripEl) stripEl.insertAdjacentHTML("afterend", markup);
    else body.insertAdjacentHTML("afterbegin", markup);
    hostEl = body.querySelector("#researchPpiMacroHost");
  }
  if (!hostEl) return;
  hostEl.innerHTML = researchPpiMacroHtml(_ppiMacroPayload || { status: "unavailable", reason: "PPI receipt has not been loaded." });
}

async function loadPpiMacro() {
  const gen = ++_ppiMacroGen;
  let out;
  try {
    out = await apiGet("/api/research-desk/ppi-macro?as_of=2026-12-29");
  } catch {
    out = { ok: false };
  }
  if (gen !== _ppiMacroGen) return null;
  _ppiMacroPayload = out?.ok ? out.data : { status: "unavailable", reason: "unavailable" };
  mountPpiMacroHost();
  return _ppiMacroPayload;
}

function futureMacroActive() {
  const section = host("researchMarketTerrainSection");
  return _previewActiveTab === "terrain" && Boolean(section && !section.hidden);
}

function disposeFutureMacro() {
  ++_futureMacroGen;
  _futureMacroPayloads = {bea:null,g17:null};
  host("researchMarketTerrainBody")?.querySelector("#researchBeaG17Host")?.remove();
}

function mountFutureMacroHost() {
  if (!futureMacroActive()) return;
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  let node = body.querySelector("#researchBeaG17Host");
  if (!node) {
    node = document.createElement("div");
    node.id = "researchBeaG17Host";
    node.innerHTML = '<div id="researchBeaPceHost"></div><div id="researchFedG17Host"></div>';
    const anchor = body.querySelector("#researchMacroSourcesHost");
    if (anchor) anchor.after(node); else body.append(node);
  }
  node.querySelector("#researchBeaPceHost").innerHTML = researchBeaPceHtml(_futureMacroPayloads.bea);
  node.querySelector("#researchFedG17Host").innerHTML = researchFedG17Html(_futureMacroPayloads.g17);
}


let _gdpGen = 0;
let _gdpPayload = null;
let _gdpResizeObserver = null;
let _eciGen = 0;
let _eciPayload = null;
let _g19Gen = 0;
let _g19Payload = null;

function gdpTerrainActive() {
  const section = host("researchMarketTerrainSection");
  return _previewActiveTab === "terrain" && Boolean(section && !section.hidden) && !_earningsCalendarOpen && !_alphabetIssuerOpen && !_companyFinancingOpen;
}

function eciTerrainActive() {
  return gdpTerrainActive();
}

function g19TerrainActive() {
  return gdpTerrainActive();
}

function disposeGdpTerrain() {
  ++_gdpGen;
  _gdpPayload = null;
  _gdpResizeObserver?.disconnect();
  _gdpResizeObserver = null;
  host("researchMarketTerrainBody")?.querySelector("#researchBeaGdpHost")?.remove();
}

function disposeEci() {
  ++_eciGen;
  _eciPayload = null;
  host("researchMarketTerrainBody")?.querySelector("#researchEciHost")?.remove();
}

function disposeG19() {
  ++_g19Gen;
  _g19Payload = null;
  host("researchMarketTerrainBody")?.querySelector("#researchG19Host")?.remove();
}

function disposeJoint26Hosts() {
  disposeGdpTerrain();
  disposeEci();
  disposeG19();
}

function mountGdpTerrainHost() {
  if (!gdpTerrainActive()) return;
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  let node = body.querySelector("#researchBeaGdpHost");
  if (!node) {
    node = document.createElement("div");
    node.id = "researchBeaGdpHost";
    node.tabIndex = -1;
    node.style.minWidth = "0";
    const anchor = body.querySelector("#researchBeaG17Host") || body.querySelector("#researchMacroSourcesHost");
    if (anchor) anchor.after(node); else body.append(node);
  }
  _gdpResizeObserver?.disconnect();
  _gdpResizeObserver = null;
  node.innerHTML = researchBeaGdpHtml(_gdpPayload);
  const table = node.querySelector(".bea-gdp-table");
  const cue = node.querySelector(".bea-gdp-scroll-cue");
  if (table && cue) {
    const syncCue = () => {
      const narrow = table.clientWidth <= 500;
      const grid = table.querySelector("table");
      if (grid) {
        grid.style.minWidth = narrow ? "34rem" : "";
        grid.style.tableLayout = narrow ? "fixed" : "";
        for (const cell of grid.querySelectorAll("tr > th:first-child")) {
          Object.assign(cell.style, narrow ? {
            position: "sticky", left: "0", zIndex: cell.closest("thead") ? "20" : "1", width: "10.5rem",
            whiteSpace: "normal", textTransform: "none", overflowWrap: "normal",
            background: cell.closest("thead") ? "var(--cio-op-surface-2)" : "var(--cio-op-surface)", boxShadow: "1px 0 var(--cio-op-surface-2)",
          } : {position:"",left:"",zIndex:"",width:"",whiteSpace:"",textTransform:"",overflowWrap:"",background:"",boxShadow:""});
        }
      }
      cue.style.display = table.scrollWidth > table.clientWidth + 1 ? "block" : "none";
    };
    syncCue();
    const observer = new ResizeObserver(syncCue);
    observer.observe(table);
    _gdpResizeObserver = observer;
  }
}

function mountEciHost() {
  if (!eciTerrainActive()) return;
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  let node = body.querySelector("#researchEciHost");
  if (!node) {
    node = document.createElement("div");
    node.id = "researchEciHost";
    node.tabIndex = -1;
    for (const [name,value] of Object.entries({"--eci-fg":"var(--cio-op-ink)","--eci-border":"var(--cio-op-line)","--eci-surface-2":"var(--cio-op-surface-2)","--eci-heading":"var(--cio-op-ink)","--eci-link":"var(--cio-op-accent)"})) node.style.setProperty(name,value);
    const anchor = body.querySelector("#researchLaborMacroHost") || body.querySelector("#researchMacroSourcesHost");
    if (anchor) anchor.after(node); else body.append(node);
  }
  const focused = node.contains(document.activeElement);
  const nextMarkup = researchEciHtml(_eciPayload);
  if (node.innerHTML !== nextMarkup) node.innerHTML = nextMarkup;
  for (const header of node.querySelectorAll(".eci-table thead th:first-child")) header.style.setProperty("width","34%");
  for (const cell of node.querySelectorAll(".eci-table td")) {
    cell.style.setProperty("white-space","nowrap");
    cell.style.setProperty("font-size","12px","important");
    cell.style.setProperty("min-width","0");
    cell.style.setProperty("padding-inline",".2rem");
    cell.style.setProperty("overflow-wrap","normal");
    cell.style.setProperty("word-break","normal");
  }
  if (focused) node.focus({preventScroll:true});
}

function mountG19Host() {
  if (!g19TerrainActive()) return;
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  let node = body.querySelector("#researchG19Host");
  if (!node) {
    node = document.createElement("div");
    node.id = "researchG19Host";
    node.tabIndex = -1;
    for (const [name,value] of Object.entries({"--g19-fg":"var(--cio-op-ink)","--g19-border":"var(--cio-op-line)","--g19-surface-2":"var(--cio-op-surface-2)","--g19-heading":"var(--cio-op-ink)","--g19-link":"var(--cio-op-accent)"})) node.style.setProperty(name,value);
    const anchor = body.querySelector("#researchRetailSalesHost") || body.querySelector("#researchMacroSourcesHost");
    if (anchor) anchor.after(node); else body.append(node);
  }
  if (node._g19Rendered && node._g19RenderedPayload === _g19Payload) return;
  const focused = node.contains(document.activeElement);
  node.innerHTML = researchG19Html(_g19Payload);
  node._g19Rendered = true;
  node._g19RenderedPayload = _g19Payload;
  const terms = node.querySelector('.g19-group[aria-label="Terms of credit — not seasonally adjusted"]');
  if (terms) {
    const note = document.createElement("p");
    note.textContent = "Terms subgroup/product mapping context was not preserved in the sanitized receipt. Literal printed row labels and units only; no loan-product identification is inferred.";
    note.dataset.g19TermsScope = "1";
    terms.querySelector("h3")?.after(note);
  }
  for (const wrap of node.querySelectorAll(".g19-table")) {
    const table = wrap.querySelector("table");
    if (table) table.style.minWidth = wrap.closest("details") ? "34rem" : "28rem";
    wrap.style.setProperty("overflow-x","auto");
    if (!wrap.closest("details")) {
      const cue = document.createElement("p");
      cue.className = "g19-cue";
      cue.textContent = "If needed, scroll horizontally or focus the table and use the arrow keys.";
      wrap.before(cue);
    }
    for (const cell of wrap.querySelectorAll("td")) {
      cell.style.setProperty("white-space","nowrap");
      cell.style.setProperty("font-size","12px","important");
      cell.style.setProperty("overflow-wrap","normal");
      cell.style.setProperty("word-break","normal");
    }
  }
  if (focused) node.focus({preventScroll:true});
}

async function loadGdpTerrain() {
  const gen = ++_gdpGen;
  _gdpPayload = null;
  mountGdpTerrainHost();
  let out;
  try { out = await apiGet("/api/research-desk/bea-gdp-release"); } catch { out = null; }
  if (gen !== _gdpGen || !gdpTerrainActive()) return;
  _gdpPayload = out?.ok === true ? out.data : null;
  mountGdpTerrainHost();
}

async function loadEci() {
  const gen = ++_eciGen;
  _eciPayload = null;
  mountEciHost();
  let out;
  try { out = await apiGet("/api/research-desk/bls-eci-table-a"); } catch { out = null; }
  if (gen !== _eciGen || !eciTerrainActive()) return;
  _eciPayload = out?.ok === true ? out.data : null;
  mountEciHost();
}

async function loadG19() {
  const gen = ++_g19Gen;
  _g19Payload = null;
  mountG19Host();
  let out;
  try { out = await apiGet("/api/research-desk/fed-g19-release"); } catch { out = null; }
  if (gen !== _g19Gen || !g19TerrainActive()) return;
  _g19Payload = out?.ok === true ? out.data : null;
  mountG19Host();
}

async function loadFutureMacro() {
  const gen = ++_futureMacroGen;
  _futureMacroPayloads = {bea:null,g17:null};
  mountFutureMacroHost();
  const load = async (key,path) => {
    let out;
    try { out = await apiGet(path); } catch { out = null; }
    if (gen !== _futureMacroGen || !futureMacroActive()) return;
    _futureMacroPayloads[key] = out?.ok === true ? out.data : null;
    mountFutureMacroHost();
  };
  await Promise.all([load("bea","/api/research-desk/bea-pce-release"),load("g17","/api/research-desk/fed-g17-table11")]);
}

function mountRetailSalesHost() {
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  let hostEl = body.querySelector("#researchRetailSalesHost");
  if (!hostEl) {
    const markup = `<div id="researchRetailSalesHost" data-research-retail-sales-host="1"></div>`;
    const cpiHost = body.querySelector("#researchInflationCpiHost");
    const macroHost = body.querySelector("#researchMacroSourcesHost");
    const stripEl = body.querySelector("#researchMacroVerifiedStrip");
    if (cpiHost) cpiHost.insertAdjacentHTML("afterend", markup);
    else if (macroHost) macroHost.insertAdjacentHTML("afterend", markup);
    else if (stripEl) stripEl.insertAdjacentHTML("afterend", markup);
    else body.insertAdjacentHTML("afterbegin", markup);
    hostEl = body.querySelector("#researchRetailSalesHost");
  }
  if (!hostEl) return;
  hostEl.innerHTML = researchRetailSalesHtml(_retailSalesPayload || { status: "unavailable", reason: "Retail receipt has not been loaded." });
}

async function loadRetailSales() {
  const gen = ++_retailSalesGen;
  let out;
  try {
    out = await apiGet("/api/research-desk/retail-sales?as_of=2026-12-29");
  } catch {
    out = { ok: false };
  }
  if (gen !== _retailSalesGen) return null;
  _retailSalesPayload = out?.ok ? out.data : { status: "unavailable", reason: "unavailable" };
  mountRetailSalesHost();
  return _retailSalesPayload;
}

async function loadMacroSources({ force = false } = {}) {
  const asOf = terrainMacroAsOf(_terrainPayload);
  if (!asOf) {
    _macroPayload = closedMacroPayload("Macro sources need an exact YYYY-MM-DD cutoff from Market Terrain.");
    _macroError = _macroPayload.reason;
    _macroLoadedAsOf = "";
    mountMacroSourcesHost();
    return null;
  }
  if (!force && _macroPayload && !_macroError && _macroLoadedAsOf === asOf) {
    mountMacroSourcesHost();
    return _macroPayload;
  }
  const gen = ++_macroGen;
  _macroError = "";
  if (!_macroPayload) {
    _macroPayload = closedMacroPayload("Loading government-source macro levels.");
    mountMacroSourcesHost();
  }
  let out;
  try {
    out = await apiGet(`/api/research-desk/macro-sources?as_of=${encodeURIComponent(asOf)}`);
  } catch {
    out = { ok: false, error: "Macro sources request failed." };
  }
  if (gen !== _macroGen) return null;
  if (!out?.ok || !out.data || typeof out.data !== "object") {
    _macroError = out?.error || "Macro sources request failed.";
    _macroPayload = closedMacroPayload(_macroError);
    _macroLoadedAsOf = "";
    mountMacroSourcesHost();
    return null;
  }
  _macroPayload = out.data;
  _macroError = "";
  _macroLoadedAsOf = asOf;
  mountMacroSourcesHost();
  return _macroPayload;
}

function watchlistMarketDataPath(tickers, asOf) {
  const cutoff = exactPreviewAsOf(asOf);
  const list = [];
  const seen = new Set();
  for (const raw of Array.isArray(tickers) ? tickers : []) {
    const ticker = String(raw || "").trim().toUpperCase();
    if (!PREFILL_TICKER_RE.test(ticker) || seen.has(ticker)) continue;
    seen.add(ticker);
    list.push(ticker);
  }
  if (!cutoff || !list.length) return "";
  return `/api/research-desk/watchlist-market-data?tickers=${encodeURIComponent(list.join(","))}&as_of=${encodeURIComponent(cutoff)}`;
}

async function loadWatchlistMarketData({ tickers, asOf } = {}) {
  const path = watchlistMarketDataPath(tickers, asOf);
  if (!path) return null;
  let out;
  try {
    out = await apiGet(path);
  } catch {
    out = { ok: false, error: "Watchlist cache request failed." };
  }
  if (!out?.ok || !out.data || typeof out.data !== "object") return null;
  return out.data;
}

function ensureWatchlistSession() {
  if (_watchlistSession) return _watchlistSession;
  _watchlistSession = createWatchlistSession({
    loadMarketData: loadWatchlistMarketData,
  });
  return _watchlistSession;
}

function disablePreviewCompanyLinks(root) {
  if (!root || typeof root.querySelectorAll !== "function") return;
  root.querySelectorAll('a[href*="section=company"]').forEach((link) => {
    const note = document.createElement("span");
    note.className = "muted cio-preview-company-disabled";
    note.textContent = "Company file is unavailable in this preview.";
    link.replaceWith(note);
  });
}

function captureWatchlistFocus(hostEl) {
  const active = document.activeElement;
  if (!active || !hostEl?.contains?.(active) || !active.id) return null;
  return {
    id: active.id,
    caret: typeof active.selectionStart === "number" ? active.selectionStart : null,
  };
}

function restoreWatchlistFocus(hostEl, focus) {
  if (!focus?.id || !hostEl?.querySelector) return;
  restoreControlFocus(hostEl, `#${focus.id}`, focus.caret);
}

function wrapWatchlistHandlers(session) {
  const base = session.handlers();
  const wrapped = {};
  const originMutations = new Set([
    "onSelectMember",
    "onSelectGroup",
    "onRemoveMember",
    "onRemoveGroup",
  ]);
  for (const [name, fn] of Object.entries(base)) {
    wrapped[name] = (...args) => {
      if (originMutations.has(name)) {
        _watchlistOriginGen += 1;
        invalidateWatchlistOrigin();
      }
      const capturedGen = _watchlistOriginGen;
      const result = fn(...args);
      const finish = () => {
        renderWatchlistsHost();
        if (name === "onSelectMember") {
          queueMicrotask(() => {
            if (capturedGen === _watchlistOriginGen) beginTickerContextFromWatchlist(capturedGen);
          });
        }
      };
      if (result && typeof result.then === "function") {
        return result.finally(finish);
      }
      finish();
      return result;
    };
  }
  return wrapped;
}

function renderWatchlistsHost() {
  const body = host("researchWatchlistsBody");
  const section = host("researchWatchlistsSection");
  if (!body) return;
  const session = ensureWatchlistSession();
  const focus = captureWatchlistFocus(body);
  if (typeof _watchlistUnbind === "function") {
    _watchlistUnbind();
    _watchlistUnbind = null;
  }
  body.innerHTML = `${carriedTickerNoteHtml("watchlists")}${researchWatchlistsHtml(session.getState(), session.getUi())}`;
  disablePreviewCompanyLinks(body);
  _watchlistUnbind = bindResearchWatchlists(body, wrapWatchlistHandlers(session));
  restoreWatchlistFocus(body, focus);
  mountTickerContextHosts();
  if (section) section.setAttribute("data-async-state", "success");
}

function refreshWatchlistsDesk() {
  renderWatchlistsHost();
  return ensureWatchlistSession().getState();
}

function cachedScreenerHostHtml() {
  if (_cachedScreenerLoading && !_cachedScreenerPayload) return cachedScreenerLoadingHtml();
  if (_cachedScreenerUnavailable) {
    return cachedScreenerUnavailableHtml(_cachedScreenerError || "Cached screener is unavailable.");
  }
  if (_cachedScreenerError && !_cachedScreenerPayload) return cachedScreenerErrorHtml(_cachedScreenerError);
  if (_cachedScreenerPayload) return renderCachedScreener(_cachedScreenerPayload, _cachedScreenerUi);
  return cachedScreenerLoadingHtml();
}

function downloadCachedScreenerCsv() {
  if (!_cachedScreenerPayload || typeof document === "undefined") return;
  const exported = exportCachedScreener(_cachedScreenerPayload, _cachedScreenerUi);
  const blob = new Blob([exported.csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `cached-screener-${CACHED_SCREENER_FIXED_AS_OF}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}

function mountCachedScreenerHost() {
  const body = host("researchCachedScreenerBody");
  const section = host("researchCachedScreenerSection");
  if (!body) return;
  const scrollX = typeof window !== "undefined" ? window.scrollX : 0;
  const scrollY = typeof window !== "undefined" ? window.scrollY : 0;
  const focusSnapshot = captureCachedScreenerFocus(body);
  body.dataset.cachedScreenerGen = String(_cachedScreenerGen);
  if (typeof _cachedScreenerUnbind === "function") {
    _cachedScreenerUnbind();
    _cachedScreenerUnbind = null;
  }
  body.innerHTML = cachedScreenerHostHtml();
  disablePreviewCompanyLinks(body);
  _cachedScreenerUnbind = bindCachedScreener(body, {
    onAction(action) {
      const previousTicker = _cachedScreenerUi.selectedTicker;
      _cachedScreenerUi = reduceCachedScreenerUi(_cachedScreenerUi, action);
      if (action?.type === "draftValue") return;
      if (action?.type === "select") _cachedScreenerFocusIntent = { type: "detail" };
      else if (action?.type === "clearSelect") {
        _cachedScreenerFocusIntent = { type: "ticker", ticker: previousTicker };
      }
      mountCachedScreenerHost();
      if (action?.type === "select") beginTickerContextFromScreener();
      if (action?.type === "clearSelect") clearTickerContextIfOrigin("screener");
    },
    onPage(dir) {
      if (!_cachedScreenerPayload) return;
      const result = evaluateCachedScreener(_cachedScreenerPayload, _cachedScreenerUi);
      const page = paginateCachedMatches(result.matches, _cachedScreenerUi.page, _cachedScreenerUi.pageSize);
      const next = dir === "next" ? page.page + 1 : page.page - 1;
      _cachedScreenerUi = reduceCachedScreenerUi(_cachedScreenerUi, { type: "page", page: next });
      mountCachedScreenerHost();
    },
    onExport() {
      downloadCachedScreenerCsv();
    },
    onRetry() {
      void loadCachedScreener({ force: true });
    },
  });
  if (_cachedScreenerFocusIntent?.type === "detail") {
    focusCachedScreenerDetail(body);
  } else if (_cachedScreenerFocusIntent?.type === "ticker") {
    restoreCachedScreenerTickerFocus(body, _cachedScreenerFocusIntent.ticker);
  } else {
    restoreCachedScreenerFocus(body, focusSnapshot);
    if (typeof window !== "undefined") window.scrollTo(scrollX, scrollY);
  }
  _cachedScreenerFocusIntent = null;
  mountTickerContextHosts();
  if (section) {
    const state = _cachedScreenerLoading
      ? "loading"
      : _cachedScreenerUnavailable || (_cachedScreenerError && !_cachedScreenerPayload)
        ? "error"
        : _cachedScreenerPayload
          ? "success"
          : "idle";
    section.setAttribute("data-async-state", state);
  }
}

const _weeklyStageGate = createWeeklyStageRequestGate();
let _weeklyStageCleanup = null;
let _weeklyStageResult = null;

function invalidateWeeklyStageHost() {
  _weeklyStageGate.invalidate();
  _weeklyStageResult = null;
  if (typeof _weeklyStageCleanup === "function") {
    _weeklyStageCleanup();
    _weeklyStageCleanup = null;
  }
  const node = host("researchWeeklyStageHost");
  if (node) node.innerHTML = weeklyStageHtml(null);
}

function cachedScreenerRunCurrent(gen) {
  return gen === _cachedScreenerGen && _previewActiveTab === "screener";
}

function invalidateCachedScreenerExit() {
  _cachedScreenerGen += 1;
  _cachedScreenerLoading = false;
  invalidateWeeklyStageHost();
}

function mountWeeklyStageHost(stage) {
  const node = host("researchWeeklyStageHost");
  if (!node) return;
  if (typeof _weeklyStageCleanup === "function") {
    _weeklyStageCleanup();
    _weeklyStageCleanup = null;
  }
  if (!stage) {
    node.innerHTML = weeklyStageHtml(null);
    return;
  }
  _weeklyStageCleanup = bindWeeklyStage(node, stage);
}

async function loadVerifiedWeeklyStage(parentData, gen, stageBytesPromise = null) {
  let weeklyMerged = null;
  await _weeklyStageGate.request(
    async () => parentData,
    async () => {
      if (stageBytesPromise) {
        const bytes = await stageBytesPromise;
        if (!(bytes instanceof Uint8Array)) throw new Error("Preview raw GET failed.");
        return bytes;
      }
      return apiGetBytes("/api/research-desk/weekly-stage-context?as_of=2026-12-29");
    },
    (result) => {
      if (gen !== _cachedScreenerGen || _previewActiveTab !== "screener") return;
      if (!result?.stage) {
        _weeklyStageResult = null;
        mountWeeklyStageHost(null);
        return;
      }
      _weeklyStageResult = result;
      weeklyMerged = result.merged || null;
      mountWeeklyStageHost(result.stage);
    },
  );
  return weeklyMerged;
}

async function loadCachedScreener({ force = false } = {}) {
  const path = cachedScreenerPath(CACHED_SCREENER_FIXED_AS_OF);
  const leadershipPath = cachedScreenerLeadershipPath(CACHED_SCREENER_FIXED_AS_OF);
  if (!path || !leadershipPath) {
    _cachedScreenerUnavailable = true;
    _cachedScreenerError = "Cached screener needs the exact 2026-12-29 cutoff.";
    _cachedScreenerPayload = null;
    mountCachedScreenerHost();
    return null;
  }
  if (
    !force &&
    _cachedScreenerPayload &&
    !_cachedScreenerError &&
    !_cachedScreenerUnavailable &&
    _weeklyStageResult?.stage
  ) {
    mountCachedScreenerHost();
    mountWeeklyStageHost(_weeklyStageResult.stage);
    return _cachedScreenerPayload;
  }
  if (
    !force &&
    _cachedScreenerPayload &&
    !_cachedScreenerError &&
    !_cachedScreenerUnavailable
  ) {
    mountCachedScreenerHost();
    mountWeeklyStageHost(null);
  }
  const gen = ++_cachedScreenerGen;
  invalidateWeeklyStageHost();
  _cachedScreenerLoading = true;
  _cachedScreenerError = "";
  _cachedScreenerUnavailable = false;
  if (!_cachedScreenerPayload) mountCachedScreenerHost();
  const screenerRequest = apiGet(path).then(
    (payload) => payload,
    () => ({ ok: false, error: "Cached screener request failed." }),
  );
  const leadershipRequest = apiGet(leadershipPath).then(
    (payload) => payload,
    () => ({ ok: false, error: "Leadership request failed." }),
  );
  const weeklyBytesRequest = apiGetBytes("/api/research-desk/weekly-stage-context?as_of=2026-12-29").then(
    (bytes) => bytes,
    () => null,
  );
  const [out, leadershipOut] = await Promise.all([screenerRequest, leadershipRequest]);
  if (!cachedScreenerRunCurrent(gen)) return null;
  _cachedScreenerLoading = false;
  if (!out?.ok || !out.data || typeof out.data !== "object") {
    _cachedScreenerPayload = null;
    _cachedScreenerError = out?.error || "Cached screener request failed.";
    invalidateWeeklyStageHost();
    mountCachedScreenerHost();
    return null;
  }
  if (!cachedScreenerRunCurrent(gen)) return null;
  const classified = classifyCachedScreenerPayload(out.data);
  if (!classified.ok) {
    _cachedScreenerPayload = null;
    _cachedScreenerUnavailable = true;
    _cachedScreenerError = classified.reason || out.data.reason || "Cached screener is unavailable.";
    invalidateWeeklyStageHost();
    mountCachedScreenerHost();
    return null;
  }
  const leadershipData =
    leadershipOut?.ok && leadershipOut.data && typeof leadershipOut.data === "object"
      ? leadershipOut.data
      : null;
  const leadershipClassified = classifyCachedScreenerLeadershipPayload(leadershipData);
  if (!cachedScreenerRunCurrent(gen)) return null;
  const weeklyMerged = await loadVerifiedWeeklyStage(out.data, gen, weeklyBytesRequest);
  if (!cachedScreenerRunCurrent(gen)) return null;
  _cachedScreenerPayload = mergeCachedScreenerLeadership(
    weeklyMerged || out.data,
    leadershipClassified.ok ? leadershipData : null,
  );
  _cachedScreenerError = "";
  _cachedScreenerUnavailable = false;
  mountCachedScreenerHost();
  return _cachedScreenerPayload;
}

function refreshCachedScreenerDesk() {
  return loadCachedScreener();
}

function relationshipTickers() {
  return _relationshipIncludeSpy ? RELATIONSHIP_SIX : RELATIONSHIP_FIVE;
}

function relationshipPath() {
  const tickers = relationshipTickers();
  if (tickers !== RELATIONSHIP_FIVE && tickers !== RELATIONSHIP_SIX) return "";
  if (RESEARCH_RELATIONSHIP_FIXED_AS_OF !== "2026-12-29") return "";
  return `/api/research-desk/relationship-study?tickers=${tickers}&as_of=${RESEARCH_RELATIONSHIP_FIXED_AS_OF}`;
}

function relationshipControlsHtml() {
  const checked = _relationshipIncludeSpy ? " checked" : "";
  return `<div class="cio-preview-relationship-controls">
    <label for="cioPreviewRelationshipSpy">
      <input type="checkbox" id="cioPreviewRelationshipSpy"${checked} />
      Include SPY as the sixth reviewed name
    </label>
    <p class="muted">Default names are AAPL, NVDA, CVX, CAT, and WMT. No other tickers can be requested. Correlations stay descriptive.</p>
  </div>`;
}

function bindRelationshipControls(body) {
  const box = body.querySelector("#cioPreviewRelationshipSpy");
  box?.addEventListener("change", () => {
    _relationshipIncludeSpy = box.checked === true;
    _relationshipPayload = null;
    _relationshipError = "";
    _relationshipUnavailable = false;
    _relationshipUi.left = "";
    _relationshipUi.right = "";
    void loadRelationshipStudy({ force: true });
  });
}

function mountRelationshipHost() {
  const body = host("researchRelationshipStudyBody");
  const section = host("researchRelationshipStudySection");
  if (!body) return;
  _relationshipUi.theme = resolvePreviewTheme();
  if (_relationshipLoading && !_relationshipPayload) {
    body.innerHTML = `${relationshipControlsHtml()}<p class="muted">Loading the reviewed relationship study…</p>`;
    bindRelationshipControls(body);
  } else if ((_relationshipUnavailable || _relationshipError) && !_relationshipPayload) {
    body.innerHTML = `${relationshipControlsHtml()}<p class="muted">${htmlText(_relationshipError || "Relationship study is unavailable.")}</p>`;
    bindRelationshipControls(body);
  } else if (!_relationshipPayload) {
    body.innerHTML = `${relationshipControlsHtml()}<p class="muted">Open Relationships to load the reviewed five-name study. SPY can be added only as the sixth reviewed name. Missing correlations stay missing.</p>`;
    bindRelationshipControls(body);
  } else {
    body.innerHTML = `${relationshipControlsHtml()}${researchRelationshipStudyHtml(_relationshipPayload, _relationshipUi)}`;
    bindRelationshipControls(body);
    const study = body.querySelector(".research-relationship-study");
    if (study) bindResearchRelationshipStudy(study, _relationshipPayload, _relationshipUi);
  }
  if (section) {
    const state = _relationshipLoading
      ? "loading"
      : _relationshipUnavailable || (_relationshipError && !_relationshipPayload)
        ? "error"
        : _relationshipPayload
          ? "success"
          : "idle";
    section.setAttribute("data-async-state", state);
  }
}

async function loadRelationshipStudy({ force = false } = {}) {
  const path = relationshipPath();
  const expected = _relationshipIncludeSpy
    ? ["AAPL", "NVDA", "CVX", "CAT", "WMT", "SPY"]
    : ["AAPL", "NVDA", "CVX", "CAT", "WMT"];
  if (!path) {
    _relationshipUnavailable = true;
    _relationshipError = "Relationship study needs the reviewed names and the exact 2026-12-29 cutoff.";
    _relationshipPayload = null;
    mountRelationshipHost();
    return null;
  }
  if (!force && _relationshipPayload && !_relationshipError && !_relationshipUnavailable) {
    mountRelationshipHost();
    return _relationshipPayload;
  }
  const gen = ++_relationshipGen;
  _relationshipLoading = true;
  _relationshipError = "";
  _relationshipUnavailable = false;
  if (!_relationshipPayload) mountRelationshipHost();
  let out;
  try {
    out = await apiGet(path);
  } catch {
    out = { ok: false, error: "Relationship study request failed." };
  }
  if (gen !== _relationshipGen) return null;
  _relationshipLoading = false;
  if (!out?.ok || !out.data || typeof out.data !== "object") {
    _relationshipPayload = null;
    _relationshipError = out?.error || "Relationship study request failed.";
    mountRelationshipHost();
    return null;
  }
  const gate = validateRelationshipStudyPayload(out.data);
  if (!gate.ok) {
    _relationshipPayload = null;
    _relationshipUnavailable = true;
    _relationshipError = gate.reason || out.data.reason || "Relationship study is unavailable.";
    mountRelationshipHost();
    return null;
  }
  const got = Array.isArray(out.data.tickers) ? out.data.tickers.join(",") : "";
  if (got !== expected.join(",") || out.data.as_of !== RESEARCH_RELATIONSHIP_FIXED_AS_OF) {
    _relationshipPayload = null;
    _relationshipUnavailable = true;
    _relationshipError = "response_identity_mismatch";
    mountRelationshipHost();
    return null;
  }
  _relationshipPayload = out.data;
  _relationshipError = "";
  _relationshipUnavailable = false;
  mountRelationshipHost();
  return _relationshipPayload;
}

function refreshRelationshipDesk() {
  return loadRelationshipStudy();
}

function companyHistoryControlsHtml() {
  const buttons = ["AAPL", "NVDA", "CVX"]
    .map((ticker) => {
      const pressed = ticker === _companyHistoryTicker ? "true" : "false";
      return `<button type="button" data-company-history-ticker="${ticker}" aria-pressed="${pressed}">${ticker}</button>`;
    })
    .join("");
  const semicapButtons = SEMICAP_TICKERS.map(ticker => `<button type="button" data-company-history-ticker="${ticker}" aria-pressed="${ticker===_companyHistoryTicker}">${ticker}</button>`).join("");
  return `<div class="cio-preview-company-tickers" role="group" aria-label="Reviewed company history names">${buttons}</div>
    <p class="muted">Original reviewed names: AAPL, NVDA, and CVX. Cutoff stays 2026-12-29. Latest-vintage filings are not PIT or backtest eligible.</p>
    <p class="muted">Semiconductor candidate snapshots (descriptive SEC history)</p><div class="cio-preview-company-tickers" role="group" aria-label="Semiconductor candidate company histories">${semicapButtons}</div>
    <p class="muted">Microsoft candidate: original annual tagged cash evidence, separate from conventional free cash flow.</p>
    <div class="cio-preview-company-tickers" role="group" aria-label="Microsoft annual evidence"><button type="button" data-company-history-ticker="MSFT" aria-pressed="${_companyHistoryTicker==="MSFT"}">MSFT annual cash</button></div>
    <p><button type="button" data-company-financing-open="true">Financing</button></p>
    <p class="muted">Financing is a separate capital-structure panel for AAPL, NVDA, CVX, AMAT, LRCX, KLAC, ACMR, and AEHR. It does not repeat operating history or valuation.</p>
    <p class="muted">Alphabet issuer direct reconciled candidate. GOOG Class C and GOOGL Class A stay separate. Existing GOOGL partial history is unchanged.</p>
    <div class="cio-preview-company-tickers" role="group" aria-label="Alphabet issuer direct reconciled candidate">
      <button type="button" data-alphabet-issuer-open="GOOG">GOOG Class C issuer candidate</button>
      <button type="button" data-alphabet-issuer-open="GOOGL">GOOGL Class A issuer candidate</button>
    </div>`;
}

function bindCompanyHistoryControls(body) {
  body.querySelectorAll("[data-company-history-ticker]").forEach((button) => {
    button.addEventListener("click", () => {
      const ticker = button.getAttribute("data-company-history-ticker") || "";
      selectCompanyHistoryTicker(ticker, { focusMsftAnnual: ticker === "MSFT" });
      renderAmdTaggedCashIdle();
      if (ALL_PROFIT_BRIDGE_TICKERS.includes(String(ticker || "").trim().toUpperCase())) {
        void refreshProfitBridgeCard(ticker);
      }
    });
  });
  body.querySelector("[data-company-financing-open]")?.addEventListener("click", () => {
    void openCompanyFinancing();
  });
  body.querySelectorAll("[data-alphabet-issuer-open]").forEach((button) => {
    button.addEventListener("click", () => {
      const ticker = button.getAttribute("data-alphabet-issuer-open") || "GOOG";
      void openAlphabetIssuer(ticker);
    });
  });
}

function mountCompanyHistoryHost() {
  const body = host("researchCompanyOperatingHistoryBody");
  const section = host("researchCompanyOperatingHistorySection");
  if (!body) return;
  if (carriedCompanyDestinationActive()) {
    mountCompanyHistoryFromContext();
    return;
  }
  if (_companyHistoryLoading && !_companyHistoryPayload) {
    body.innerHTML = `${companyHistoryControlsHtml()}${companyOperatingHistoryLoadingHtml()}`;
  } else if (_companyHistoryError && !_companyHistoryPayload) {
    body.innerHTML = `${companyHistoryControlsHtml()}${companyOperatingHistoryUnavailableHtml(_companyHistoryError)}`;
  } else if (_companyHistoryAwaitingExplicitLoad) {
    const provenance = operatorNavProvenance(_companyHistoryTicker);
    body.innerHTML = `${companyHistoryControlsHtml()}<p class="cio-operator-provenance" data-operator-armed="${htmlText(_companyHistoryTicker)}" data-operator-lane="${htmlText(provenance.lane)}" data-operator-profile="${htmlText(provenance.profile)}">Armed exact ticker ${htmlText(_companyHistoryTicker)} · cutoff ${htmlText(provenance.cutoff)} · lane ${htmlText(provenance.lane)} · source_profile ${htmlText(provenance.profile)}. Nothing loads until you click.</p><p><button type="button" class="cio-operator-load" data-operator-company-load="${htmlText(_companyHistoryTicker)}">Load ${htmlText(_companyHistoryTicker)} operating history</button></p>`;
  } else if (!_companyHistoryPayload) {
    body.innerHTML = `${companyHistoryControlsHtml()}<p class="muted">Select a reviewed original or semiconductor candidate history. Missing filings stay missing.</p>`;
  } else {
    const historyHtml = isSemicapHistoryTicker(_companyHistoryTicker)
      ? researchSemicapHistoryHtml(_companyHistoryPayload,{ticker:_companyHistoryTicker,asOf:COMPANY_OPERATING_HISTORY_FIXED_AS_OF})
      : candidatePolicyCompanyHistoryLane(_companyHistoryTicker) === "candidate"
        ? researchCandidateCompanyHistoryHtml(_companyHistoryPayload, { expectedTicker: _companyHistoryTicker, asOf: COMPANY_OPERATING_HISTORY_FIXED_AS_OF })
        : researchCompanyOperatingHistoryHtml(_companyHistoryPayload);
    body.innerHTML = `${companyHistoryControlsHtml()}${historyHtml}`;
  }
  bindCompanyHistoryControls(body);
  body.querySelector("[data-operator-company-load]")?.addEventListener("click", () => {
    void loadArmedCompanyHistory();
  });
  mountTickerContextHosts();
  if (section) {
    const state = _companyHistoryLoading
      ? "loading"
      : _companyHistoryError && !_companyHistoryPayload
        ? "error"
        : _companyHistoryPayload
          ? "success"
          : "idle";
    section.setAttribute("data-async-state", state);
  }
}

function selectCompanyHistoryTicker(ticker, { focusMsftAnnual = false } = {}) {
  disposeMsftAnnualCash();
  disposeAmdTaggedCashScopes();
  _companyHistoryAwaitingExplicitLoad = false;
  invalidateCarriedTickerContext();
  const symbol = String(ticker || "").trim().toUpperCase();
  if (!isReviewedOperatingHistoryTicker(symbol) && !isSemicapHistoryTicker(symbol) && candidatePolicyCompanyHistoryLane(symbol) !== "candidate") {
    const token = _companyHistoryGate.invalidate();
    _companyHistoryTicker = symbol;
    _companyHistoryPayload = null;
    _companyHistoryError = "";
    _companyHistoryLoading = false;
    const body = host("researchCompanyOperatingHistoryBody");
    if (body) {
      body.innerHTML = `${companyHistoryControlsHtml()}${companyOperatingHistoryUnsupportedHtml(symbol)}`;
      bindCompanyHistoryControls(body);
    }
    syncOperatorNavUrl();
    renderAmdTaggedCashIdle();
    return token;
  }
  const token = _companyHistoryGate.begin(symbol);
  const tickerChanged = token.symbol !== String(_companyHistoryTicker || "").trim().toUpperCase();
  _companyHistoryTicker = token.symbol;
  if (token.symbol === "MSFT") void refreshMsftAnnualCash({ focus: focusMsftAnnual });
  _companyHistoryPayload = null;
  _companyHistoryError = "";
  if (!_operatorNavApplyingUrl && tickerChanged) _operatorNavHistoryPush = true;
  syncOperatorNavUrl();
  renderAmdTaggedCashIdle();
  if (ALL_PROFIT_BRIDGE_TICKERS.includes(token.symbol)) {
    void refreshProfitBridgeCard(token.symbol);
  }
  void loadCompanyHistory(token);
  return token;
}

async function loadCompanyHistory(token) {
  if (!token || !_companyHistoryGate.isCurrent(token) || token.symbol !== _companyHistoryTicker) return null;
  const path = isSemicapHistoryTicker(token.symbol)
    ? semicapHistoryPath(token.symbol, COMPANY_OPERATING_HISTORY_FIXED_AS_OF)
    : candidatePolicyCompanyHistoryLane(token.symbol) === "candidate"
      ? researchTickerContextCandidatePolicyCompanyHistoryPath(token.symbol, COMPANY_OPERATING_HISTORY_FIXED_AS_OF)
      : companyOperatingHistoryPath(token.symbol, COMPANY_OPERATING_HISTORY_FIXED_AS_OF);
  if (!path) {
    _companyHistoryPayload = null;
    _companyHistoryError = "Operating history needs a reviewed ticker and the exact 2026-12-29 cutoff.";
    _companyHistoryLoading = false;
    mountCompanyHistoryHost();
    syncOperatorNavUrl();
    return null;
  }
  _companyHistoryLoading = true;
  _companyHistoryError = "";
  if (!_companyHistoryPayload) mountCompanyHistoryHost();
  let out;
  try {
    out = await apiGet(path);
  } catch {
    out = { ok: false, error: "Company operating history request failed." };
  }
  if (!_companyHistoryGate.isCurrent(token) || token.symbol !== _companyHistoryTicker) return null;
  _companyHistoryLoading = false;
  if (!out?.ok || !out.data || typeof out.data !== "object") {
    _companyHistoryPayload = null;
    _companyHistoryError = out?.error || "Company operating history request failed.";
    mountCompanyHistoryHost();
    syncOperatorNavUrl();
    return null;
  }
  const classified = isSemicapHistoryTicker(token.symbol)
    ? classifySemicapHistoryPayload(out.data, { ticker: token.symbol, asOf: COMPANY_OPERATING_HISTORY_FIXED_AS_OF })
    : candidatePolicyCompanyHistoryLane(token.symbol) === "candidate"
      ? classifyCandidateCompanyHistoryPayload(out.data, { expectedTicker: token.symbol, asOf: COMPANY_OPERATING_HISTORY_FIXED_AS_OF })
      : classifyCompanyOperatingHistoryPayload(out.data, { ticker: token.symbol, asOf: COMPANY_OPERATING_HISTORY_FIXED_AS_OF });
  if (!_companyHistoryGate.isCurrent(token) || token.symbol !== _companyHistoryTicker) return null;
  if (!classified.ok) {
    _companyHistoryPayload = null;
    _companyHistoryError = classified.reason || out.data.reason || "Company operating history is unavailable.";
    mountCompanyHistoryHost();
    syncOperatorNavUrl();
    return null;
  }
  if (String(out.data.ticker || "").trim().toUpperCase() !== token.symbol) return null;
  _companyHistoryPayload = out.data;
  _companyHistoryError = "";
  mountCompanyHistoryHost();
  syncOperatorNavUrl();
  return _companyHistoryPayload;
}

function renderProfitBridgeHost() {
  const hostNode = host("researchProfitBridgeHost");
  if (!hostNode) return;
  hostNode.innerHTML = researchProfitBridgeHtml(_profitBridgePayload, { expectedTicker: _profitBridgeTicker });
  bindProfitBridge(hostNode, {
    onTicker: (ticker) => {
      void refreshProfitBridgeCard(ticker);
    },
  });
}

async function refreshProfitBridgeCard(requestedTicker = _profitBridgeTicker) {
  const hostNode = host("researchProfitBridgeHost");
  if (!hostNode) return null;
  const ticker = String(requestedTicker || "AAPL").trim().toUpperCase();
  const gen = ++_profitBridgeGen;
  const nextTicker = ALL_PROFIT_BRIDGE_TICKERS.includes(ticker) ? ticker : "AAPL";
  if (_profitBridgeTicker !== nextTicker) _profitBridgePayload = null;
  _profitBridgeTicker = nextTicker;
  if (!_profitBridgePayload) {
    hostNode.innerHTML = researchProfitBridgeHtml({ status: "loading" }, { expectedTicker: _profitBridgeTicker });
    bindProfitBridge(hostNode, {
      onTicker: (ticker) => {
        void refreshProfitBridgeCard(ticker);
      },
    });
  }
  const requestTicker = nextTicker;
  const path = COMPANY_PROFIT_BRIDGE_TICKERS.includes(requestTicker)
    ? COMPANY_PROFIT_BRIDGE_PATH
    : PROFIT_BRIDGE_PATH;
  let out;
  try {
    out = await apiGet(`${path}?ticker=${encodeURIComponent(requestTicker)}&as_of=${PROFIT_BRIDGE_AS_OF}`);
  } catch {
    out = { ok: false, error: "Profit-bridge request failed." };
  }
  if (gen !== _profitBridgeGen) return null;
  if (!out?.ok) {
    _profitBridgePayload = { status: "unavailable", reason: out?.error || "unavailable" };
    renderProfitBridgeHost();
    return null;
  }
  if (out.data?.ticker !== requestTicker || requestTicker !== _profitBridgeTicker) {
    return null;
  }
  _profitBridgePayload = out.data || { status: "unavailable", reason: "empty" };
  renderProfitBridgeHost();
  return _profitBridgePayload;
}

let _fundamentalsComparisonPayload = null;
let _fundamentalsComparisonError = "";

function fundamentalsApi() {
  return window.ResearchFundamentalsComparison;
}

function renderFundamentalsComparisonHost() {
  const hostNode = host("researchFundamentalsComparisonHost");
  const api = fundamentalsApi();
  if (!hostNode || !api) return;
  if (_fundamentalsComparisonError) {
    hostNode.innerHTML = `<p class="muted">${_fundamentalsComparisonError}</p>`;
    return;
  }
  if (!_fundamentalsComparisonPayload) {
    hostNode.innerHTML = `<p class="muted">Open Company History to load the 3-issuer trailing comparison. Unknown stays Unknown.</p>`;
    return;
  }
  api.renderFundamentalsComparison(hostNode, _fundamentalsComparisonPayload, null, {
    sortKey: "revenue",
    sortDir: "desc",
  });
  hostNode.querySelectorAll("[data-rfc-ticker]").forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      const ticker = String(link.getAttribute("data-rfc-ticker") || "").trim().toUpperCase();
      if (ticker === "AAPL" || ticker === "NVDA" || ticker === "CVX") {
        const button = document.querySelector(`[data-company-history-ticker="${ticker}"]`);
        button?.click();
      }
      if (ALL_PROFIT_BRIDGE_TICKERS.includes(ticker)) {
        void refreshProfitBridgeCard(ticker);
      }
    });
  });
}

async function refreshFundamentalsComparison() {
  const hostNode = host("researchFundamentalsComparisonHost");
  const api = fundamentalsApi();
  if (!hostNode || !api) return null;
  let out;
  try {
    out = await apiGet("/api/research-desk/fundamentals-comparison?as_of=2026-12-29");
  } catch {
    out = { ok: false, error: "Fundamentals comparison request failed." };
  }
  if (!out?.ok || !out.data || typeof out.data !== "object") {
    _fundamentalsComparisonPayload = null;
    _fundamentalsComparisonError = out?.error || "Fundamentals comparison is unavailable.";
    renderFundamentalsComparisonHost();
    return null;
  }
  const classified = api.classifyFundamentalsComparison(out.data, {
    forged: true,
    payload_digest: "0".repeat(64),
  });
  if (
    !classified.ok ||
    out.data.payload_digest !== FUNDAMENTALS_COMPARISON_DIGEST ||
    api.canonical(out.data) !== api.canonical(FUNDAMENTALS_COMPARISON_CANONICAL)
  ) {
    _fundamentalsComparisonPayload = null;
    _fundamentalsComparisonError = classified.reason || "Fundamentals comparison failed canonical pin.";
    renderFundamentalsComparisonHost();
    return null;
  }
  _fundamentalsComparisonPayload = classified.data;
  _fundamentalsComparisonError = "";
  renderFundamentalsComparisonHost();
  return _fundamentalsComparisonPayload;
}

function renderValuationScopeHost() {
  const hostNode = host("researchValuationScopeHost");
  if (!hostNode) return;
  if (_valuationScopeError) {
    hostNode.innerHTML = `<p class="muted">${_valuationScopeError}</p>`;
    return;
  }
  if (!_valuationScopePayload) {
    hostNode.innerHTML = `<p class="muted">Open Valuation to load AAPL and NVDA illustrative equity evidence. Unknown stays Unknown.</p>`;
    return;
  }
  renderValuationScope(hostNode, _valuationScopePayload, { forged: true });
}

async function refreshValuationScope() {
  const hostNode = host("researchValuationScopeHost");
  if (!hostNode) return null;
  const gen = ++_valuationScopeGen;
  let out;
  try {
    out = await apiGet("/api/research-desk/valuation-scope?as_of=2026-12-29");
  } catch {
    out = { ok: false, error: "Valuation scope request failed." };
  }
  if (gen !== _valuationScopeGen) return null;
  if (!out?.ok || !out.data || typeof out.data !== "object") {
    _valuationScopePayload = null;
    _valuationScopeError = out?.error || "Valuation scope is unavailable.";
    renderValuationScopeHost();
    return null;
  }
  const classified = classifyValuationScope(out.data, {
    forged: true,
    payload_digest: "0".repeat(64),
  });
  if (
    !classified.ok ||
    out.data.payload_digest !== VALUATION_SCOPE_DIGEST ||
    valuationCanonical(out.data) !== valuationCanonical(VALUATION_SCOPE_CANONICAL)
  ) {
    _valuationScopePayload = null;
    _valuationScopeError = classified.reason || "Valuation scope failed canonical pin.";
    renderValuationScopeHost();
    return null;
  }
  _valuationScopePayload = classified.data;
  _valuationScopeError = "";
  renderValuationScopeHost();
  return _valuationScopePayload;
}

function renderCvxReconciledHost() {
  const hostNode = host("researchCvxReconciledHost");
  if (!hostNode) return;
  hostNode.innerHTML = researchCvxReconciledHistoryHtml(_cvxReconciledPayload, { expectedTicker: "CVX" });
  bindCvxReconciledHistory(hostNode, {
    onLoad: () => {
      void refreshCvxReconciledCard();
    },
  });
}

async function refreshCvxReconciledCard() {
  const hostNode = host("researchCvxReconciledHost");
  if (!hostNode) return null;
  const gen = ++_cvxReconciledGen;
  if (!_cvxReconciledPayload) {
    hostNode.innerHTML = researchCvxReconciledHistoryHtml({ status: "loading" }, { expectedTicker: "CVX" });
  }
  let out;
  try {
    out = await apiGet(`/api/research-desk/reconciled-cvx-operating-history?ticker=CVX&as_of=${CVX_RECONCILED_AS_OF}`);
  } catch {
    out = { ok: false, error: "CVX reconciled request failed." };
  }
  if (gen !== _cvxReconciledGen) return null;
  if (_previewActiveTab !== "company-history") return null;
  if (!out?.ok) {
    _cvxReconciledPayload = { status: "unavailable", reason: out?.error || "unavailable" };
    renderCvxReconciledHost();
    return null;
  }
  if (out.data?.ticker && out.data.ticker !== "CVX") {
    return null;
  }
  _cvxReconciledPayload = out.data || { status: "unavailable", reason: "empty" };
  renderCvxReconciledHost();
  return _cvxReconciledPayload;
}

function annualCashApi() {
  return window.ResearchAnnualCashConversion;
}

function renderAnnualCashConversionHost() {
  const hostNode = host("researchAnnualCashConversionHost");
  const api = annualCashApi();
  if (!hostNode || !api) return;
  if (_annualCashError) {
    hostNode.innerHTML = `<p class="muted">${_annualCashError}</p>`;
    return;
  }
  if (!_annualCashPayload) {
    hostNode.innerHTML = `<p class="muted">Open Company History to load original full fiscal-year cash generation. Not TTM. Unknown stays Unknown.</p>`;
    return;
  }
  api.renderAnnualCashConversion(hostNode, _annualCashPayload);
}

async function refreshAnnualCashConversion() {
  const hostNode = host("researchAnnualCashConversionHost");
  const api = annualCashApi();
  if (!hostNode || !api) return null;
  let out;
  try {
    out = await apiGet("/api/research-desk/annual-cash-conversion?as_of=2026-12-29");
  } catch {
    out = { ok: false, error: "Annual cash conversion request failed." };
  }
  if (!out?.ok || !out.data || typeof out.data !== "object") {
    _annualCashPayload = null;
    _annualCashError = out?.error || "Annual cash conversion is unavailable.";
    renderAnnualCashConversionHost();
    return null;
  }
  const classified = api.classifyAnnualCashConversion(out.data, {
    forged: true,
    payload_digest: "0".repeat(64),
  });
  if (
    !classified.ok ||
    out.data.payload_digest !== ANNUAL_CASH_DIGEST ||
    api.canonical(out.data) !== api.canonical(ANNUAL_CASH_CANONICAL)
  ) {
    _annualCashPayload = null;
    _annualCashError = classified.reason || "Annual cash conversion failed canonical pin.";
    renderAnnualCashConversionHost();
    return null;
  }
  _annualCashPayload = classified.data;
  _annualCashError = "";
  renderAnnualCashConversionHost();
  return _annualCashPayload;
}

let _cvxAnnualCashGen = 0;
async function refreshCvxAnnualCash() {
  const node = host("researchCvxAnnualCashHost");
  if (!node) return null;
  const generation = ++_cvxAnnualCashGen;
  let out;
  try {
    out = await apiGet("/api/research-desk/cvx-annual-cash?ticker=CVX&as_of=2026-12-29");
  } catch {
    out = null;
  }
  if (generation !== _cvxAnnualCashGen) return null;
  const result = renderCvxAnnualCash(node, out?.ok ? out.data : null);
  return result.ok ? result.data : null;
}

let _msftAnnualRenderer = null;
function disposeMsftAnnualCash() {
  const node = host("researchMsftAnnualCashHost");
  if (_msftAnnualRenderer) _msftAnnualRenderer.dispose();
  _msftAnnualRenderer = null;
  if (node) { node.hidden = true; node.replaceChildren(); }
}
function msftCompanySelectionActive() {
  return _previewActiveTab === "company-history" && _companyHistoryTicker === "MSFT" && !_companyHistoryAwaitingExplicitLoad && !carriedCompanyDestinationActive();
}
async function refreshMsftAnnualCash({ focus = false } = {}) {
  disposeMsftAnnualCash();
  const node = host("researchMsftAnnualCashHost");
  if (!node || !msftCompanySelectionActive()) return null;
  node.hidden = false;
  node.textContent = "Loading exact MSFT annual cash evidence.";
  const renderer = createMsftAnnualCashRenderer(node);
  _msftAnnualRenderer = renderer;
  const token = renderer.begin();
  let out;
  try { out = await apiGet("/api/research-desk/msft-annual-cash?ticker=MSFT&as_of=2026-12-29"); } catch { out = null; }
  if (_msftAnnualRenderer !== renderer || !msftCompanySelectionActive()) return null;
  renderer.render(token, out?.ok ? out.data : null);
  if (focus) {
    const card = node.querySelector(".msfta-card");
    if (card) { card.focus({ preventScroll: true }); card.scrollIntoView({ block: "start", behavior: "auto" }); }
    else { node.tabIndex = -1; node.focus({ preventScroll: true }); node.scrollIntoView({ block: "start", behavior: "auto" }); }
  }
  return out?.ok ? out.data : null;
}

let _amdTaggedCashGen = 0;
let _amdTaggedCashPayload = null;

function amdTaggedCashTicker() {
  if (_tickerContextMode && _tickerContextSession?.getState()?.ticker) {
    return String(_tickerContextSession.getState().ticker || "").trim().toUpperCase();
  }
  return String(_companyHistoryTicker || "").trim().toUpperCase();
}

function amdTaggedCashOverlayOpen() {
  return _earningsCalendarOpen || _companyFinancingOpen || _alphabetIssuerOpen;
}

function amdTaggedCashPanelVisible() {
  const section = host("researchCompanyOperatingHistorySection");
  const node = host("researchAmdTaggedCashScopesHost");
  if (!section || !node) return false;
  if (section.hidden || section.classList.contains("research-tab-hidden")) return false;
  if (section.getAttribute("aria-hidden") === "true") return false;
  if (node.closest("[hidden]")) return false;
  return true;
}

function amdTaggedCashScopeActive() {
  return (
    _previewActiveTab === "company-history" &&
    amdTaggedCashTicker() === "AMD" &&
    !amdTaggedCashOverlayOpen() &&
    amdTaggedCashPanelVisible()
  );
}

function amdTaggedCashIdleHtml() {
  return `<section class="atc-root" data-atc-status="idle"><h2 tabindex="-1">AMD tagged cumulative cash scopes</h2><p class="muted">Optional AMD-only descriptive card. Original Q1 YTD tagged total only. Continuing and discontinued stay Unknown. Not official candidate operating cash flow, not generic FCF, and not a quarter series. Existing AMD candidate official OCF remains Unknown.</p><p><button type="button" data-amd-cash-load="true">Load AMD tagged cash scopes</button></p></section>`;
}

function amdTaggedCashLoadingHtml() {
  return `<section class="atc-root" data-atc-status="loading"><h2 tabindex="-1">AMD tagged cumulative cash scopes</h2><p class="muted">Loading AMD tagged cumulative cash scopes…</p></section>`;
}

function captureAmdTaggedCashFocusOwnership(node) {
  const active = document.activeElement;
  return Boolean(node && active && (active === node || node.contains(active)));
}

function amdTaggedCashOwnedFocusStillHeld(node, owned) {
  if (!owned) return false;
  return !focusRestoreMovedOn(node);
}

function focusAmdTaggedCashStable(node) {
  if (!node) return false;
  const heading = node.querySelector("h2") || node.querySelector(".atc-root") || node;
  if (!heading.hasAttribute("tabindex")) heading.setAttribute("tabindex", "-1");
  heading.focus({ preventScroll: true });
  if (document.activeElement !== heading) {
    heading.focus({ preventScroll: true });
  }
  if (document.activeElement === heading) {
    heading.scrollIntoView({ block: "center", inline: "nearest" });
    return true;
  }
  return false;
}

function restoreAmdTaggedCashOwnedFocus(node, generation, owned) {
  if (generation !== _amdTaggedCashGen) return false;
  if (!amdTaggedCashScopeActive()) return false;
  if (!amdTaggedCashPanelVisible()) return false;
  if (!amdTaggedCashOwnedFocusStillHeld(node, owned)) return false;
  if (focusAmdTaggedCashStable(node)) return true;
  window.setTimeout(() => {
    if (generation !== _amdTaggedCashGen) return;
    if (!amdTaggedCashScopeActive() || !amdTaggedCashPanelVisible()) return;
    if (!amdTaggedCashOwnedFocusStillHeld(node, owned)) return;
    focusAmdTaggedCashStable(node);
  }, 0);
  return false;
}

function bindAmdTaggedCashHost(node) {
  node.querySelector("[data-amd-cash-load]")?.addEventListener("click", () => {
    void loadAmdTaggedCashScopes();
  });
}

function renderAmdTaggedCashIdle() {
  const node = host("researchAmdTaggedCashScopesHost");
  if (!node) return;
  if (!amdTaggedCashScopeActive()) {
    disposeAmdTaggedCashScopes();
    node.innerHTML = `<p class="muted">Optional AMD tagged cumulative cash scopes stay on the AMD company card. Other tickers do not load this view. Existing AMD candidate official OCF remains Unknown.</p>`;
    return;
  }
  if (_amdTaggedCashPayload) {
    node.innerHTML = researchAmdTaggedCashScopesHtml(_amdTaggedCashPayload);
    const heading = node.querySelector("h2");
    if (heading && !heading.hasAttribute("tabindex")) heading.setAttribute("tabindex", "-1");
    return;
  }
  node.innerHTML = amdTaggedCashIdleHtml();
  bindAmdTaggedCashHost(node);
}

function disposeAmdTaggedCashScopes() {
  _amdTaggedCashGen += 1;
  _amdTaggedCashPayload = null;
  const node = host("researchAmdTaggedCashScopesHost");
  if (!node) return;
  node.innerHTML = `<p class="muted">Optional AMD tagged cumulative cash scopes. Not official candidate operating cash flow. Existing AMD candidate official OCF remains Unknown. Nothing loads until you click.</p>`;
}

async function loadAmdTaggedCashScopes() {
  const node = host("researchAmdTaggedCashScopesHost");
  if (!node || !amdTaggedCashScopeActive()) return null;
  const owned = captureAmdTaggedCashFocusOwnership(node);
  const generation = ++_amdTaggedCashGen;
  node.innerHTML = amdTaggedCashLoadingHtml();
  restoreAmdTaggedCashOwnedFocus(node, generation, owned);
  let out;
  try {
    out = await apiGet("/api/research-desk/amd-tagged-cash-scopes?ticker=AMD&as_of=2026-12-29");
  } catch {
    out = null;
  }
  if (generation !== _amdTaggedCashGen || !amdTaggedCashScopeActive()) return null;
  const payload = out?.ok ? out.data : null;
  const html = researchAmdTaggedCashScopesHtml(payload);
  if (!html.includes('data-atc-status="descriptive"')) {
    _amdTaggedCashPayload = null;
    node.innerHTML = `${html}<p><button type="button" data-amd-cash-load="true">Load AMD tagged cash scopes</button></p>`;
    const heading = node.querySelector("h2");
    if (heading && !heading.hasAttribute("tabindex")) heading.setAttribute("tabindex", "-1");
    bindAmdTaggedCashHost(node);
    restoreAmdTaggedCashOwnedFocus(node, generation, owned);
    return null;
  }
  _amdTaggedCashPayload = payload;
  node.innerHTML = html;
  const heading = node.querySelector("h2");
  if (heading && !heading.hasAttribute("tabindex")) heading.setAttribute("tabindex", "-1");
  restoreAmdTaggedCashOwnedFocus(node, generation, owned);
  return payload;
}

function refreshCompanyHistoryDesk() {
  disposeMsftAnnualCash();
  const historyTicker = String(_companyHistoryTicker || "AAPL").trim().toUpperCase();
  void refreshProfitBridgeCard(ALL_PROFIT_BRIDGE_TICKERS.includes(historyTicker) ? historyTicker : _profitBridgeTicker);
  void refreshFundamentalsComparison();
  void refreshCvxReconciledCard();
  renderCvxReconciledHost();
  void refreshAnnualCashConversion();
  void refreshCvxAnnualCash();
  if (carriedCompanyDestinationActive()) {
    mountCompanyHistoryFromContext();
    renderAmdTaggedCashIdle();
    return _tickerContextCompanyPayload;
  }
  if (_companyHistoryAwaitingExplicitLoad) {
    mountCompanyHistoryHost();
    renderAmdTaggedCashIdle();
    return _companyHistoryPayload;
  }
  if (_companyHistoryPayload && !_companyHistoryError && !_companyHistoryLoading) {
    if (msftCompanySelectionActive()) void refreshMsftAnnualCash();
    mountCompanyHistoryHost();
    renderAmdTaggedCashIdle();
    return _companyHistoryPayload;
  }
  const selected = selectCompanyHistoryTicker(_companyHistoryTicker || "AAPL");
  renderAmdTaggedCashIdle();
  return selected;
}

function tailRiskControlsHtml() {
  const buttons = RESEARCH_TAIL_RISK_TICKERS.map((ticker) => {
    const pressed = ticker === _tailRiskSelected ? "true" : "false";
    return `<button type="button" data-tail-risk-ticker="${ticker}" aria-pressed="${pressed}" aria-label="Focus ${ticker} rows">${ticker}</button>`;
  }).join("");
  return `<div class="cio-preview-risk-tickers" role="group" aria-label="Focus historic tail rows for a reviewed name">${buttons}</div>
    <p class="cio-preview-risk-benchmark muted">Fixed request: AAPL, NVDA, CVX, CAT, and WMT at cutoff 2026-12-29. Buttons focus rows only. SPY stays the separate session-calendar benchmark. Not VaR or a forecast.</p>`;
}

function bindTailRiskControls(body) {
  body.querySelectorAll("[data-tail-risk-ticker]").forEach((button) => {
    button.addEventListener("click", () => {
      const ticker = button.getAttribute("data-tail-risk-ticker") || "";
      selectTailRiskTicker(ticker);
    });
  });
}

function highlightTailRiskSelection(body) {
  const rows = body.querySelectorAll(".rtr-table tbody tr");
  rows.forEach((row) => {
    const name = String(row.querySelector("td")?.textContent || "").trim().toUpperCase();
    if (name === _tailRiskSelected) row.setAttribute("data-preview-risk-focus", "1");
    else row.removeAttribute("data-preview-risk-focus");
  });
}

function selectTailRiskTicker(ticker) {
  const symbol = String(ticker || "").trim().toUpperCase();
  if (!RESEARCH_TAIL_RISK_TICKERS.includes(symbol)) return;
  _tailRiskSelected = symbol;
  mountTailRiskHost();
}

function mountTailRiskHost() {
  const body = host("researchTailRiskEvidenceBody");
  const section = host("researchTailRiskEvidenceSection");
  if (!body) return;
  const theme = resolvePreviewTheme();
  if (_tailRiskLoading && !_tailRiskPayload) {
    body.innerHTML = `${tailRiskControlsHtml()}<p class="muted">Loading pinned historic close-price tails…</p>`;
  } else if (_tailRiskError && !_tailRiskPayload) {
    body.innerHTML = `${tailRiskControlsHtml()}<p class="muted">${htmlText(_tailRiskError)}</p>`;
  } else if (!_tailRiskPayload) {
    body.innerHTML = `${tailRiskControlsHtml()}<p class="muted">Open Risk to load AAPL, NVDA, CVX, CAT, and WMT at the pinned cutoff. SPY stays the separate benchmark. Missing tails stay missing.</p>`;
  } else {
    body.innerHTML = `${tailRiskControlsHtml()}${researchTailRiskEvidenceHtml(_tailRiskPayload, { theme })}`;
    highlightTailRiskSelection(body);
  }
  bindTailRiskControls(body);
  if (section) {
    const state = _tailRiskLoading
      ? "loading"
      : _tailRiskError && !_tailRiskPayload
        ? "error"
        : _tailRiskPayload
          ? "success"
          : "idle";
    section.setAttribute("data-async-state", state);
  }
}

async function loadTailRiskEvidence({ force = false } = {}) {
  if (!force && _tailRiskPayload && !_tailRiskError && !_tailRiskLoading) {
    mountTailRiskHost();
    return _tailRiskPayload;
  }
  const gen = ++_tailRiskGen;
  _tailRiskLoading = true;
  _tailRiskError = "";
  if (!_tailRiskPayload) mountTailRiskHost();
  const path = `/api/research-desk/tail-risk-evidence?tickers=${TAIL_RISK_FIVE}&as_of=${RESEARCH_TAIL_RISK_FIXED_AS_OF}`;
  let out;
  try {
    out = await apiGet(path);
  } catch {
    out = { ok: false, error: "Tail-risk evidence request failed." };
  }
  if (gen !== _tailRiskGen) return null;
  _tailRiskLoading = false;
  if (!out?.ok || !out.data || typeof out.data !== "object") {
    _tailRiskPayload = null;
    _tailRiskError = out?.error || "Tail-risk evidence request failed.";
    mountTailRiskHost();
    return null;
  }
  const gate = validateTailRiskEvidencePayload(out.data);
  if (!gate.ok) {
    _tailRiskPayload = null;
    _tailRiskError = gate.reason || out.data.reason || "Tail-risk evidence is unavailable.";
    mountTailRiskHost();
    return null;
  }
  const got = Array.isArray(out.data.tickers) ? out.data.tickers.join(",") : "";
  if (got !== TAIL_RISK_FIVE || out.data.as_of !== RESEARCH_TAIL_RISK_FIXED_AS_OF) {
    _tailRiskPayload = null;
    _tailRiskError = "response_identity_mismatch";
    mountTailRiskHost();
    return null;
  }
  if (String(out.data.benchmark?.ticker || "").toUpperCase() !== "SPY") {
    _tailRiskPayload = null;
    _tailRiskError = "benchmark_identity_mismatch";
    mountTailRiskHost();
    return null;
  }
  _tailRiskPayload = out.data;
  _tailRiskError = "";
  mountTailRiskHost();
  return _tailRiskPayload;
}

function refreshTailRiskDesk() {
  return loadTailRiskEvidence();
}

function mountBenchmarkQualificationCard() {
  const hostEl = host("researchBenchmarkQualificationHost");
  if (!hostEl) return;
  if (typeof _benchmarkQualUnbind === "function") {
    _benchmarkQualUnbind();
    _benchmarkQualUnbind = null;
  }
  if (_benchmarkQualLoading && !_benchmarkQualPayload) {
    hostEl.innerHTML = `<p class="muted">Loading independent SPY benchmark qualification evidence…</p>`;
    return;
  }
  if (_benchmarkQualError && !_benchmarkQualPayload) {
    hostEl.innerHTML = `<p class="muted">${htmlText(_benchmarkQualError)}</p>`;
    return;
  }
  if (!_benchmarkQualPayload) {
    hostEl.innerHTML = `<p class="muted">Open Data Sources to load independent SPY benchmark qualification evidence. Daily market qualification stays blocked until independent history exists.</p>`;
    return;
  }
  hostEl.innerHTML = researchBenchmarkQualificationEvidenceHtml(_benchmarkQualPayload);
  _benchmarkQualUnbind = bindResearchBenchmarkQualificationEvidence(hostEl, {
    onRetry() {
      void loadBenchmarkQualification({ force: true });
    },
  });
}

async function loadBenchmarkQualification({ force = false } = {}) {
  if (!force && _benchmarkQualPayload && !_benchmarkQualError && !_benchmarkQualLoading) {
    mountBenchmarkQualificationCard();
    return _benchmarkQualPayload;
  }
  const gen = ++_benchmarkQualGen;
  _benchmarkQualLoading = true;
  _benchmarkQualError = "";
  if (!_benchmarkQualPayload) mountBenchmarkQualificationCard();
  const path = `/api/research-desk/benchmark-qualification-evidence?as_of=${BENCHMARK_QUAL_AS_OF}`;
  let out;
  try {
    out = await apiGet(path);
  } catch {
    out = { ok: false, error: "Benchmark qualification request failed." };
  }
  if (gen !== _benchmarkQualGen) return null;
  _benchmarkQualLoading = false;
  if (!out?.ok || !out.data || typeof out.data !== "object") {
    _benchmarkQualPayload = null;
    _benchmarkQualError = out?.error || "Benchmark qualification request failed.";
    mountBenchmarkQualificationCard();
    return null;
  }
  const classified = classifyBenchmarkQualificationStatus(out.data);
  if (classified === "blocked" && out.data.as_of !== BENCHMARK_QUAL_AS_OF) {
    _benchmarkQualPayload = null;
    _benchmarkQualError = "response_identity_mismatch";
    mountBenchmarkQualificationCard();
    return null;
  }
  _benchmarkQualPayload = out.data;
  _benchmarkQualError = "";
  mountBenchmarkQualificationCard();
  return classified === "blocked" ? _benchmarkQualPayload : null;
}

function currentTickerContextToken() {
  const state = ensureTickerContextSession().getState();
  return {
    generation: state.generation,
    ticker: state.ticker,
    asOf: state.as_of,
    source: state.source,
    destination: state.destination || "",
  };
}

function createTickerContextSession() {
  return createResearchTickerContextCandidatePolicySession({
    readPreserved: readPreviewPreservedState,
    validateCandidateRenderer: classifyCandidateCompanyHistoryPayload,
  });
}

function ensureTickerContextSession() {
  if (_tickerContextSession) return _tickerContextSession;
  _tickerContextSession = createTickerContextSession();
  return _tickerContextSession;
}

function carriedTickerNoteHtml(destination) {
  const state = _tickerContextSession ? _tickerContextSession.getState() : null;
  if (!_tickerContextMode || !state || state.destination !== destination || !state.ticker) return "";
  if (destination === "watchlists") {
    return `<p class="cio-preview-carried-ticker" data-rtc-watchlist-carried="${htmlText(state.ticker)}">Watchlists opened for exact ticker ${htmlText(state.ticker)} at ${htmlText(state.as_of)}. ${htmlText(state.ticker)} was not added.</p>`;
  }
  if (destination === "valuation") {
    return `<p class="cio-preview-carried-ticker" data-rtc-valuation-ticker="${htmlText(state.ticker)}" data-rtc-valuation-cutoff="${htmlText(state.as_of)}">Valuation opened for exact ticker ${htmlText(state.ticker)} at ${htmlText(state.as_of)}. Prefill was not requested. Apply was not run.</p>`;
  }
  return "";
}

function readPreviewPreservedState() {
  return {
    watchlist: ensureWatchlistSession().getState(),
    workbook: _valuationState,
  };
}

function createReconciledHistoryPreviewHost() {
  return createReconciledHistoryContextHost({
    sessionOptions: {
      readPreserved: readPreviewPreservedState,
    },
    readCandidateEnvelope: async ({ ticker, asOf }) => {
      const path = researchTickerContextCandidatePolicyCompanyHistoryPath(ticker, asOf);
      if (!path) return { ok: false, error: "candidate_path_unavailable" };
      return apiGet(path);
    },
    readReconciledEnvelope: async ({ path }) => {
      if (!path) return { ok: false, error: "reconciled_path_unavailable" };
      return apiGet(path);
    },
    restoreOriginFocus: (returned) => applyReturnedOrigin(returned),
  });
}

function ensureReconciledHistoryHost() {
  if (_reconciledHistoryHost) return _reconciledHistoryHost;
  _reconciledHistoryHost = createReconciledHistoryPreviewHost();
  return _reconciledHistoryHost;
}

function unbindReconciledHistoryHost() {
  if (typeof _reconciledHistoryUnbind === "function") {
    _reconciledHistoryUnbind();
    _reconciledHistoryUnbind = null;
  }
  _reconciledHistoryBoundRoot = null;
  _reconciledHistoryBoundHost = null;
  _reconciledHistoryRenderedHtml = "";
  _reconciledHistoryRenderedRevision = "";
}

function reconciledHistoryRevision(state) {
  if (!state) return "";
  return [
    state.generation || 0,
    state.ticker || "",
    state.destination || "",
    state.originAuthorized === true ? "1" : "0",
    state.reconciled?.lane || "",
    state.reconciled?.generation || 0,
    state.reconciled?.status || "",
    state.reconciled?.accepted === true ? "1" : "0",
    state.reconciled?.explicitLoadRequired === true ? "1" : "0",
  ].join("|");
}

function reconciledUnavailableCompareHtml(reason) {
  return `<p class="rhc-compare" data-rhc-compare="unverified" role="status">Reconciled history is unavailable. ${htmlText(
    reason || "unavailable",
  )}</p>`;
}

function reconciledHistoryHtmlForMount(hostInstance, state) {
  const html = hostInstance.getHtml();
  if (state?.reconciled?.status === "unavailable" && !String(html).includes('data-rhc-compare="unverified"')) {
    return `${html}${reconciledUnavailableCompareHtml(state.reconciled?.reason)}`;
  }
  return html;
}

function reconciledHistoryDomMatches(el, state) {
  const section = el?.querySelector?.("[data-rhc-ticker]");
  if (!section || !state) return false;
  const unavailable = String(state.reconciled?.status || "") === "unavailable";
  return (
    String(section.getAttribute("data-rhc-ticker") || "") === String(state.ticker || "") &&
    String(section.getAttribute("data-rhc-status") || "") === String(state.reconciled?.status || "") &&
    String(section.getAttribute("data-rhc-accepted") || "") === (state.reconciled?.accepted === true ? "true" : "false") &&
    String(section.getAttribute("data-rhc-origin-authorized") || "") ===
      (state.originAuthorized === true ? "true" : "false") &&
    (!unavailable || Boolean(el.querySelector?.('[data-rhc-compare="unverified"]')))
  );
}

function resetReconciledHistoryHost() {
  unbindReconciledHistoryHost();
  _reconciledHistoryHost = createReconciledHistoryPreviewHost();
}

function reconciledHistoryTickerReady(ticker) {
  const symbol = String(ticker || "").trim().toUpperCase();
  return symbol === "CAT" || symbol === "AVGO" || symbol === "WMT";
}

function mountReconciledHistoryHost() {
  const hosts = [
    ["screener", "researchReconciledHistoryScreenerHost"],
    ["watchlists", "researchReconciledHistoryWatchlistHost"],
    ["company-history", "researchReconciledHistoryCompanyHost"],
  ];
  const hostInstance = _reconciledHistoryHost;
  const state = hostInstance ? hostInstance.getState() : null;
  let shownRoot = null;
  hosts.forEach(([tab, id]) => {
    const el = host(id);
    if (!el) return;
    const originShow =
      !_tickerContextMode &&
      _previewActiveTab === tab &&
      (tab === "screener" || tab === "watchlists") &&
      state?.originAuthorized === true &&
      reconciledHistoryTickerReady(state.ticker) &&
      state.source === tab;
    const destShow =
      _tickerContextMode &&
      _previewActiveTab === "company-history" &&
      tab === "company-history" &&
      state?.originAuthorized === true &&
      reconciledHistoryTickerReady(state.ticker);
    const show = Boolean(originShow || destShow);
    if (!show) {
      if (el !== _reconciledHistoryBoundRoot) el.innerHTML = "";
      return;
    }
    shownRoot = el;
    const html = reconciledHistoryHtmlForMount(hostInstance, state);
    const revision = reconciledHistoryRevision(state);
    const sameRoot =
      _reconciledHistoryBoundHost === hostInstance &&
      _reconciledHistoryBoundRoot === el &&
      el.isConnected !== false;
    if (sameRoot) {
      if (reconciledHistoryDomMatches(el, state)) {
        _reconciledHistoryRenderedHtml = html;
        _reconciledHistoryRenderedRevision = revision;
        return;
      }
      el.innerHTML = html;
      _reconciledHistoryRenderedHtml = html;
      _reconciledHistoryRenderedRevision = revision;
      return;
    }
    unbindReconciledHistoryHost();
    el.innerHTML = html;
    _reconciledHistoryUnbind = hostInstance.bind(el);
    _reconciledHistoryBoundRoot = el;
    _reconciledHistoryBoundHost = hostInstance;
    _reconciledHistoryRenderedHtml = html;
    _reconciledHistoryRenderedRevision = revision;
  });
  if (!shownRoot) unbindReconciledHistoryHost();
}

function heldOriginIdentityMatchesCurrentSelection() {
  if (!_heldOriginIdentity) return false;
  const ticker = String(_heldOriginIdentity.ticker || "").trim().toUpperCase();
  const source = String(_heldOriginIdentity.source || "");
  if (!ticker || (source !== "screener" && source !== "watchlists")) return false;
  if (source === "screener") {
    return String(_cachedScreenerUi.selectedTicker || "").trim().toUpperCase() === ticker;
  }
  const memberKey = String(ensureWatchlistSession().getState().selectedMemberKey || "");
  return memberKey === _heldOriginIdentity.memberKey && memberKey.split("::")[1] === ticker;
}

function identityScopedDenialActive(state) {
  return Boolean(
    state &&
      state.originAuthorized !== true &&
      state.destinationReason &&
      heldOriginIdentityMatchesCurrentSelection(),
  );
}

function identityScopedDenialDisplayState(state) {
  const held = _heldOriginIdentity || {};
  const reason = String(state?.destinationReason || "");
  const marketEvidenceMissing =
    reason === "authorized_envelope_required" ||
    reason === "payload_unavailable" ||
    reason === "selected_ticker_absent_from_envelope" ||
    reason === "watchlist_envelope_unavailable";
  return {
    ...state,
    ticker: held.ticker,
    source: held.source,
    originAuthorized: false,
    as_of: state?.as_of || "2026-12-29",
    destinationReason: marketEvidenceMissing ? "Load market evidence first" : reason,
  };
}

function mountTickerContextHosts() {
  const session = _tickerContextSession;
  const state = session ? session.getState() : null;
  const originLive = Boolean(state && originIdentityStillHeld(state));
  const denialLive = identityScopedDenialActive(state);
  const html = originLive
    ? researchTickerContextCandidatePolicyHtml(state)
    : denialLive
      ? `${researchTickerContextCandidatePolicyHtml(identityScopedDenialDisplayState(state))}<p class="rtc-status" role="status" data-rtc-denial-reason="load-market-evidence-first">${htmlText(
          identityScopedDenialDisplayState(state).destinationReason || "Load market evidence first",
        )}</p>`
      : "";
  const hosts = [
    "researchTickerContextScreenerHost",
    "researchTickerContextWatchlistHost",
    "researchTickerContextCompanyHost",
    "researchTickerContextValuationHost",
  ];
  if (_tickerContextUnbinds.length) {
    _tickerContextUnbinds.forEach((unbind) => {
      if (typeof unbind === "function") unbind();
    });
    _tickerContextUnbinds = [];
  }
  hosts.forEach((id) => {
    const el = host(id);
    if (!el) return;
    const deniedHere = state?.originAuthorized !== true && Boolean(state?.destinationReason);
    const denialShow =
      denialLive &&
      !_tickerContextMode &&
      ((_previewActiveTab === "screener" &&
        id === "researchTickerContextScreenerHost" &&
        _heldOriginIdentity?.source === "screener") ||
        (_previewActiveTab === "watchlists" &&
          id === "researchTickerContextWatchlistHost" &&
          _heldOriginIdentity?.source === "watchlists"));
    const originShow =
      originLive &&
      ((_previewActiveTab === "screener" &&
        id === "researchTickerContextScreenerHost" &&
        (state?.source === "screener" || deniedHere)) ||
        (_previewActiveTab === "watchlists" &&
          id === "researchTickerContextWatchlistHost" &&
          (state?.source === "watchlists" || (deniedHere && state?.source !== "screener"))));
    const destShow =
      originLive &&
      _tickerContextMode &&
      ((_previewActiveTab === "company-history" && id === "researchTickerContextCompanyHost") ||
        (_previewActiveTab === "valuation" && id === "researchTickerContextValuationHost") ||
        (_previewActiveTab === "watchlists" && id === "researchTickerContextWatchlistHost"));
    const show = Boolean(html && (originShow || destShow || denialShow));
    el.innerHTML = show ? html : "";
    if (show) {
      _tickerContextUnbinds.push(
        bindResearchTickerContextCandidatePolicy(el, {
          onNavigate({ destination }) {
            navigateTickerContext(destination);
          },
          onReturn() {
            returnTickerContextToOrigin();
          },
        }),
      );
    }
  });
  mountReconciledHistoryHost();
}

function beginTickerContextFromScreener() {
  const ticker = String(_cachedScreenerUi.selectedTicker || "").trim().toUpperCase();
  if (!ticker || !_cachedScreenerPayload) return null;
  const started = ensureTickerContextSession().beginFromScreener(_cachedScreenerUi, {
    originFocus: `screener-${ticker}`,
    envelope: _cachedScreenerPayload,
  });
  ensureReconciledHistoryHost().beginFromScreener(_cachedScreenerUi, {
    originFocus: `screener-${ticker}`,
    envelope: _cachedScreenerPayload,
  });
  _heldOriginIdentity = { source: "screener", ticker, memberKey: "" };
  _tickerContextMode = false;
  _tickerContextCompanyPayload = null;
  _tickerContextCompanyError = "";
  _tickerContextCompanyLoading = false;
  mountTickerContextHosts();
  return started;
}

function beginTickerContextFromWatchlist(capturedGen = _watchlistOriginGen) {
  if (capturedGen !== _watchlistOriginGen) return null;
  const session = ensureWatchlistSession();
  const memberKey = String(session.getState().selectedMemberKey || "");
  const ticker = memberKey.split("::")[1] || "";
  if (!ticker) return null;
  const started = ensureTickerContextSession().beginFromWatchlist(session.getState(), {
    originFocus: `watchlist-${memberKey}`,
    envelope: session.getUi().marketPayload,
  });
  if (capturedGen !== _watchlistOriginGen) return null;
  ensureReconciledHistoryHost().beginFromWatchlist(session.getState(), {
    originFocus: `watchlist-${memberKey}`,
    envelope: session.getUi().marketPayload,
  });
  _heldOriginIdentity = { source: "watchlists", ticker, memberKey };
  _tickerContextMode = false;
  _tickerContextCompanyPayload = null;
  _tickerContextCompanyError = "";
  _tickerContextCompanyLoading = false;
  mountTickerContextHosts();
  return started;
}

function clearTickerContextIfOrigin(source) {
  const state = _tickerContextSession ? _tickerContextSession.getState() : null;
  if (!state || state.source !== source) return;
  _tickerContextSession = createTickerContextSession();
  resetReconciledHistoryHost();
  _heldOriginIdentity = null;
  _tickerContextMode = false;
  mountTickerContextHosts();
}

function carriedCompanyDestinationActive() {
  if (!_tickerContextMode || !_tickerContextSession) return false;
  const session = _tickerContextSession;
  return carriedCompanyContextIsLive(session, currentTickerContextToken(), session.getState().ticker);
}

function originIdentityStillHeld(state) {
  if (!state || state.originAuthorized !== true || !_heldOriginIdentity) return false;
  const ticker = String(state.ticker || "").trim().toUpperCase();
  if (_heldOriginIdentity.ticker !== ticker || _heldOriginIdentity.source !== state.source) return false;
  if (state.source === "screener") {
    return String(_cachedScreenerUi.selectedTicker || "").trim().toUpperCase() === ticker;
  }
  if (state.source === "watchlists") {
    const memberKey = String(ensureWatchlistSession().getState().selectedMemberKey || "");
    return memberKey === _heldOriginIdentity.memberKey && memberKey.split("::")[1] === ticker;
  }
  return false;
}

function carriedCompanyContextIsLive(session, token, ticker) {
  if (!_tickerContextSession || session !== _tickerContextSession) return false;
  if (_previewActiveTab !== "company-history") return false;
  const state = session.getState();
  const symbol = String(ticker || "").trim().toUpperCase();
  return Boolean(
    _tickerContextMode &&
      state.originAuthorized === true &&
      originIdentityStillHeld(state) &&
      state.destination === "company-history" &&
      state.ticker === symbol &&
      token &&
      token.ticker === symbol &&
      token.destination === "company-history" &&
      session.isCurrent(token),
  );
}

function invalidateWatchlistOrigin() {
  const state = _tickerContextSession ? _tickerContextSession.getState() : null;
  if (state?.source === "watchlists" || _heldOriginIdentity?.source === "watchlists") {
    invalidateCarriedTickerContext();
  }
}

function invalidateCarriedTickerContext() {
  const session = _tickerContextSession;
  if (session) {
    const state = session.getState();
    if (state.destination || _tickerContextCompanyLoading) session.returnToOrigin();
  }
  _tickerContextSession = createTickerContextSession();
  _tickerContextMode = false;
  _tickerContextCompanyPayload = null;
  _tickerContextCompanyError = "";
  _tickerContextCompanyLoading = false;
  _heldOriginIdentity = null;
  resetReconciledHistoryHost();
}

function closeRejectedTickerContextNavigation(session) {
  if (session.getState().destination) session.returnToOrigin();
  if (!originIdentityStillHeld(session.getState())) {
    _tickerContextSession = createTickerContextSession();
  }
  resetReconciledHistoryHost();
  _heldOriginIdentity = null;
  _tickerContextMode = false;
  _tickerContextCompanyPayload = null;
  _tickerContextCompanyError = "";
  _tickerContextCompanyLoading = false;
  mountTickerContextHosts();
}

function currentReconciledHostToken(hostInstance = ensureReconciledHistoryHost()) {
  const state = hostInstance.getState();
  return {
    generation: state.generation,
    ticker: state.ticker,
    asOf: state.as_of,
    source: state.source,
    destination: state.destination || "",
    lane: state.reconciled?.lane || "",
    laneGeneration: state.reconciled?.generation || 0,
  };
}

function navigateTickerContext(destination) {
  const session = ensureTickerContextSession();
  if (!originIdentityStillHeld(session.getState())) {
    closeRejectedTickerContextNavigation(session);
    return { ok: false, reason: "origin_identity_lost", context: session.getState() };
  }
  const moved = session.navigate(destination, currentTickerContextToken());
  ensureReconciledHistoryHost().navigate(destination, currentReconciledHostToken());
  const unavailableReviewed =
    moved.ok !== true &&
    destination === "company-history" &&
    (moved.reason === "ticker_not_reviewed" || moved.reason === "alias_substitution_forbidden");
  if (moved.ok !== true && !unavailableReviewed) {
    closeRejectedTickerContextNavigation(session);
    return moved;
  }
  _tickerContextMode = true;
  _tickerContextCompanyPayload = null;
  _tickerContextCompanyError = "";
  _tickerContextCompanyLoading = false;
  selectPreviewTab(destination, { focus: false, scroll: true, fromContext: true });
  mountTickerContextHosts();
  const destHost =
    destination === "company-history"
      ? host("researchTickerContextCompanyHost")
      : destination === "watchlists"
        ? host("researchTickerContextWatchlistHost")
        : host("researchTickerContextValuationHost");
  destHost?.querySelector(".research-ticker-context")?.focus?.();
  return moved;
}

function companyHistoryContextNoteHtml(ticker, asOf) {
  const symbol = htmlText(ticker || "");
  const cutoff = htmlText(asOf || "");
  return `<p class="cio-preview-carried-ticker" data-rtc-company-carried="${symbol}">Company History opened for exact ticker ${symbol} at ${cutoff}. Direct original and semiconductor buttons stay on this tab when opened without carried context. Candidate names stay descriptive historical quarantine. AAPL is not substituted. GOOG is not replaced with GOOGL.</p>`;
}

function companyHistoryContextBodyHtml(ticker, asOf, lane) {
  if (_tickerContextCompanyLoading && !_tickerContextCompanyPayload) {
    return `<p class="muted">Loading exact ticker ${htmlText(ticker)} operating history…</p>`;
  }
  if (_tickerContextCompanyError && !_tickerContextCompanyPayload) {
    const unavailable =
      lane === "candidate" || lane === "semicap"
        ? `<p class="muted">${htmlText(_tickerContextCompanyError)}</p>`
        : companyOperatingHistoryUnavailableHtml(_tickerContextCompanyError);
    return `${unavailable}<p><button type="button" data-rtc-company-load="${htmlText(ticker)}">Load ${htmlText(ticker)} operating history</button></p>`;
  }
  if (!_tickerContextCompanyPayload) {
    return `<p class="muted">Carried exact ticker ${htmlText(ticker)} at cutoff ${htmlText(asOf)}. Nothing loads until you click.</p><p><button type="button" data-rtc-company-load="${htmlText(ticker)}">Load ${htmlText(ticker)} operating history</button></p>`;
  }
  if (lane === "semicap") return researchSemicapHistoryHtml(_tickerContextCompanyPayload,{ticker,asOf});
  if (lane === "candidate") {
    return researchCandidateCompanyHistoryHtml(_tickerContextCompanyPayload, {
      expectedTicker: ticker,
      asOf,
    });
  }
  return researchCompanyOperatingHistoryHtml(_tickerContextCompanyPayload);
}

function mountCompanyHistoryFromContext() {
  const body = host("researchCompanyOperatingHistoryBody");
  const section = host("researchCompanyOperatingHistorySection");
  if (!body) return;
  const session = ensureTickerContextSession();
  const state = session.getState();
  if (!carriedCompanyContextIsLive(session, currentTickerContextToken(), state.ticker)) {
    return;
  }
  const ticker = state.ticker;
  const lane = candidatePolicyCompanyHistoryLane(ticker);
  const controls = companyHistoryContextNoteHtml(ticker, state.as_of);
  if (!ticker) {
    body.innerHTML = `${controls}<p class="muted">Exact ticker required. AAPL is not substituted.</p>`;
  } else if (!isElevenNameHistoryTicker(ticker) && !isSemicapHistoryTicker(ticker)) {
    const aliasNote = isAliasForbiddenTicker(ticker)
      ? "GOOG is not replaced with GOOGL. ASML is not substituted."
      : "AAPL is not substituted.";
    body.innerHTML = `${controls}${companyOperatingHistoryUnsupportedHtml(ticker)}<p class="muted">${htmlText(ticker)} Company History is unavailable. ${aliasNote}</p>`;
  } else {
    body.innerHTML = `${controls}${companyHistoryContextBodyHtml(ticker, state.as_of, lane)}`;
  }
  body.querySelector("[data-rtc-company-load]")?.addEventListener("click", () => {
    void loadCompanyHistoryFromContext();
  });
  mountTickerContextHosts();
  if (section) {
    section.setAttribute(
      "data-async-state",
      _tickerContextCompanyLoading ? "loading" : _tickerContextCompanyPayload ? "success" : "idle",
    );
  }
}

async function loadCompanyHistoryFromContext() {
  const session = ensureTickerContextSession();
  const state = session.getState();
  const token = currentTickerContextToken();
  const ticker = String(state.ticker || "").trim().toUpperCase();
  if (!carriedCompanyContextIsLive(session, token, ticker)) return null;
  const path = researchTickerContextCandidatePolicyCompanyHistoryPath(ticker, state.as_of);
  if (!path) {
    _tickerContextCompanyPayload = null;
    _tickerContextCompanyError = "";
    mountCompanyHistoryFromContext();
    return null;
  }
  _tickerContextCompanyLoading = true;
  _tickerContextCompanyError = "";
  mountCompanyHistoryFromContext();
  let out;
  try {
    out = await apiGet(path);
  } catch {
    out = { ok: false, error: "Company operating history request failed." };
  }
  if (!carriedCompanyContextIsLive(session, token, ticker)) return null;
  _tickerContextCompanyLoading = false;
  if (!out?.ok || !out.data || typeof out.data !== "object") {
    _tickerContextCompanyPayload = null;
    _tickerContextCompanyError = out?.error || "Company operating history request failed.";
    mountCompanyHistoryFromContext();
    return null;
  }
  const accepted = session.acceptDestinationPayload(token, out.data);
  if (!carriedCompanyContextIsLive(session, token, ticker) || !accepted.ok) {
    _tickerContextCompanyPayload = null;
    _tickerContextCompanyError = accepted.reason || "stale_generation";
    if (carriedCompanyContextIsLive(session, token, ticker)) mountCompanyHistoryFromContext();
    return null;
  }
  if (String(out.data.ticker || "").trim().toUpperCase() !== ticker) {
    _tickerContextCompanyPayload = null;
    _tickerContextCompanyError = "response_identity_mismatch";
    mountCompanyHistoryFromContext();
    return null;
  }
  _tickerContextCompanyPayload = out.data;
  _tickerContextCompanyError = "";
  mountCompanyHistoryFromContext();
  syncOperatorNavUrl();
  return _tickerContextCompanyPayload;
}

function originRowForReturn(returned) {
  const ticker = String(returned?.ticker || "").trim().toUpperCase();
  if (!ticker) return null;
  if (returned?.source === "watchlists") {
    const memberKey = String(_heldOriginIdentity?.memberKey || "");
    const groupId = memberKey.split("::")[0] || "";
    if (groupId) {
      return document.querySelector(
        `[data-rw-select-member="${ticker}"][data-rw-group="${groupId}"]`,
      );
    }
    return document.querySelector(`[data-rw-select-member="${ticker}"]`);
  }
  return document.querySelector(`[data-cached-screener-detail="${ticker}"]`);
}

function applyReturnedOrigin(returned) {
  if (_returningToOrigin) return returned;
  _returningToOrigin = true;
  try {
    const session = _tickerContextSession;
    if (session && session.getState().destination) session.returnToOrigin();
    _tickerContextMode = false;
    _tickerContextCompanyPayload = null;
    _tickerContextCompanyError = "";
    _tickerContextCompanyLoading = false;
    const source = returned?.source === "watchlists" ? "watchlists" : "screener";
    selectPreviewTab(source, { focus: false, scroll: true, fromContext: true });
    mountTickerContextHosts();
    originRowForReturn(returned)?.focus?.();
    return returned;
  } finally {
    _returningToOrigin = false;
  }
}

function returnTickerContextToOrigin() {
  const session = ensureTickerContextSession();
  const returned = session.returnToOrigin();
  if (_reconciledHistoryHost) _reconciledHistoryHost.returnToOrigin();
  else applyReturnedOrigin(returned);
  return returned;
}

let _alphaDispositionOpenInFlight = false;

async function openFoundationsAlphaDisposition() {
  bindAlphaDispositionBridgeHost(document, apiGet);
  _alphaDispositionOpenInFlight = true;
  try {
    return await openAlphaDispositionCard(document, apiGet);
  } finally {
    _alphaDispositionOpenInFlight = false;
  }
}

function operatorBriefFetch(path, init = {}) {
  const url = new URL(path, window.location.origin);
  if (url.origin !== window.location.origin || !ALLOWED_GET_PATHS.has(url.pathname)) {
    return Promise.resolve({
      ok: false,
      status: 404,
      json: async () => ({ ok: false, error: "Preview blocked a non-allowlisted request." }),
    });
  }
  return fetch(`${url.pathname}${url.search}`, {
    method: "GET",
    credentials: "omit",
    cache: "no-store",
    headers: { Accept: "application/json" },
    signal: init.signal,
  });
}

function selectPreviewTabFromBrief(tab, options = {}) {
  if (!BRIEF_HOST_TABS.has(tab)) return;
  selectPreviewTab(tab, { focus: false, scroll: options.scroll !== false, fromContext: false });
}

function afterBriefActivation(focus) {
  const target =
    document.querySelector("#researchTabNav [data-research-tab-btn][aria-selected='true']")?.getAttribute("data-research-tab-btn") ||
    "";
  if (!BRIEF_HOST_TABS.has(target)) return;
  const attempt = (left) => {
    if (_previewActiveTab !== target) return;
    const active = document.querySelector("#researchTabNav [data-research-tab-btn][aria-selected='true']");
    const tab = active?.getAttribute("data-research-tab-btn") || "";
    if (tab !== target) return;
    if (focus()) return;
    if (left <= 0) return;
    window.requestAnimationFrame(() => attempt(left - 1));
  };
  window.requestAnimationFrame(() => attempt(20));
}

function ensureOperatorBriefMounted() {
  const root = host("operatorBriefMount");
  if (!root) return null;
  if (!_operatorBrief) {
    _operatorBrief = mountOperatorBrief(root, {
      fetchImpl: operatorBriefFetch,
      selectPreviewTab: selectPreviewTabFromBrief,
      afterRender: afterBriefActivation,
    });
  }
  return _operatorBrief;
}

function refreshOperatorBriefDesk() {
  const panel = host("operatorBriefPanel");
  const brief = ensureOperatorBriefMounted();
  if (!brief) return undefined;
  if (panel) panel.setAttribute("data-async-state", "loading");
  bindMacroOverviewHost(host("macroOverviewMount"));
  return brief.refresh().then(() => {
    if (panel) {
      const status = brief.getState()?.status || "idle";
      panel.setAttribute("data-async-state", status === "ready" ? "ready" : status);
    }
  });
}

function cancelOperatorBriefLoad() {
  if (_operatorBrief?.session) _operatorBrief.session.begin();
}

function refreshActiveTab(tab) {
  notifyMacroOverviewTab(tab);
  if (tab !== "terrain") { disposeFutureMacro(); disposeJoint26Hosts(); }
  if (tab !== "brief") cancelOperatorBriefLoad();
  if (tab !== "terrain") { cleanupSectorBreadth(); disposeTreasuryCurve(); }
  if (tab !== "sources") disposeSourceClockQuality();
  if (tab === "brief") return refreshOperatorBriefDesk();
  if (tab === "drivers") return refreshDriverStudiesDesk();
  if (tab === "foundations") {
    void openFoundationsAlphaDisposition();
    void loadQualificationDigest();
    return refreshFoundationsDesk();
  }
  if (tab === "sources") {
    void loadBenchmarkQualification();
    void loadSourceRegistry();
    void loadSourceClockQuality();
    bindCombinedPanelLinks();
    return refreshSourceCoverageDesk();
  }
  if (tab === "terrain") {
    void loadSectorBreadth();
    void loadTreasuryCurve();
    return refreshMarketTerrainDesk();
  }
  if (tab === "valuation") return refreshValuationWorkbookDesk();
  if (tab === "watchlists") return refreshWatchlistsDesk();
  if (tab === "screener") return refreshCachedScreenerDesk();
  if (tab === "relationships") return refreshRelationshipDesk();
  if (tab === "company-history") return refreshCompanyHistoryDesk();
  if (tab === "risk") return refreshTailRiskDesk();
  return undefined;
}

function previewThemePref() {
  try {
    const stored = localStorage.getItem(PREVIEW_THEME_KEY);
    if (stored === "dark" || stored === "light") return stored;
  } catch {
    /* ignore quota / private mode */
  }
  return "light";
}

function resolvePreviewTheme() {
  const select = document.getElementById("cioPreviewThemeSelect");
  if (select && select.value === "dark") return "dark";
  return previewThemePref();
}

function persistPreviewTheme(theme) {
  try {
    localStorage.setItem(PREVIEW_THEME_KEY, theme === "dark" ? "dark" : "light");
  } catch {
    /* ignore quota / private mode */
  }
}

function applyPreviewTheme(theme) {
  const next = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.colorTheme = next;
  document.documentElement.style.colorScheme = next;
  if (document.body) document.body.dataset.colorTheme = next;
  const themeColor = document.querySelector('meta[name="theme-color"]');
  if (themeColor) themeColor.setAttribute("content", next === "dark" ? "#121614" : "#f5f1e8");
  const select = document.getElementById("cioPreviewThemeSelect");
  if (select && select.value !== next) select.value = next;
  if (_relationshipPayload || _relationshipLoading || _relationshipError) {
    _relationshipUi.theme = next;
    mountRelationshipHost();
  }
  if (_tailRiskPayload || _tailRiskLoading || _tailRiskError) {
    mountTailRiskHost();
  }
}

function bindPreviewThemeSelect() {
  const select = document.getElementById("cioPreviewThemeSelect");
  if (!select || select.dataset.previewThemeBound === "1") return;
  select.dataset.previewThemeBound = "1";
  select.addEventListener("change", () => {
    const next = select.value === "dark" ? "dark" : "light";
    persistPreviewTheme(next);
    applyPreviewTheme(next);
  });
}

function previewTabButtons() {
  return Array.from(document.querySelectorAll("#researchTabNav [data-research-tab-btn]"));
}

function hideEarningsCalendarPanel() {
  const panel = document.getElementById("researchEarningsCalendarSection");
  if (!panel) return;
  panel.hidden = true;
  panel.classList.add("research-tab-hidden");
  panel.setAttribute("aria-hidden", "true");
  _earningsCalendarOpen = false;
}

function renderEarningsCalendar() {
  const body = document.getElementById("researchEarningsCalendarBody");
  if (!body || !_earningsCalendarSession) return;
  body.innerHTML = _earningsCalendarSession.html();
  bindEarningsCalendar(body, {
    onFilter: (next) => {
      _earningsCalendarSession.setUiState(next);
      renderEarningsCalendar();
      body.querySelector("#recTickerFilter")?.focus();
    },
    onReset: () => {
      _earningsCalendarSession.resetUiState();
      renderEarningsCalendar();
      body.querySelector("#recTickerFilter")?.focus();
    },
    onRetry: () => {
      void openEarningsCalendar();
    },
    onReturn: () => closeEarningsCalendar(),
  });
}

function closeEarningsCalendar({ restoreFocus = true } = {}) {
  if (!_earningsCalendarOpen) return;
  hideEarningsCalendarPanel();
  const returnTab = PREVIEW_TAB_PANELS[_earningsCalendarReturnTab] ? _earningsCalendarReturnTab : "brief";
  const focusGen = ++_earningsCalendarFocusGen;
  selectPreviewTab(returnTab, { focus: false, scroll: true });
  if (restoreFocus) {
    restoreEarningsCalendarInvoker();
    const retry = (left) => {
      if (focusGen !== _earningsCalendarFocusGen || _earningsCalendarOpen) return;
      if (focusRestoreMovedOn(earningsCalendarInvokerTarget())) {
        _earningsCalendarInvoker = null;
        _earningsCalendarInvokerSelector = "";
        return;
      }
      restoreEarningsCalendarInvoker();
      if (left <= 0) {
        if (!restoreEarningsCalendarInvoker()) {
          previewTabButtons()
            .find((btn) => btn.getAttribute("data-research-tab-btn") === returnTab)
            ?.focus();
        }
        _earningsCalendarInvoker = null;
        _earningsCalendarInvokerSelector = "";
        return;
      }
      window.setTimeout(() => retry(left - 1), 50);
    };
    window.setTimeout(() => retry(24), 50);
    return;
  }
  _earningsCalendarInvoker = null;
  _earningsCalendarInvokerSelector = "";
  if (!restoreFocus) return;
  previewTabButtons()
    .find((btn) => btn.getAttribute("data-research-tab-btn") === returnTab)
    ?.focus();
}

async function openEarningsCalendar() {
  const panel = document.getElementById("researchEarningsCalendarSection");
  const body = document.getElementById("researchEarningsCalendarBody");
  if (!panel || !body) return;
  notifyMacroOverviewTab("overlay");
  disposeHousingRendered();
  clearQualificationDigestHost();
  disposeTreasuryCurve();
  disposeSourceClockQuality();
  if (_previewActiveTab === "screener") invalidateCachedScreenerExit();
  disposeAmdTaggedCashScopes();
  if (_companyFinancingOpen) hideCompanyFinancingPanel();
  disposeFutureMacro();
  disposeJoint26Hosts();
  _companyFinancingFocusGen += 1;
  if (!_earningsCalendarOpen) {
    _earningsCalendarFocusGen += 1;
    _earningsCalendarInvoker = document.activeElement;
    _earningsCalendarInvokerSelector = earningsCalendarInvokerSelector(document.activeElement);
    _earningsCalendarReturnTab = PREVIEW_TAB_PANELS[_previewActiveTab] ? _previewActiveTab : "brief";
  }
  Object.values(PREVIEW_TAB_PANELS).forEach((panelId) => {
    const tabPanel = document.getElementById(panelId);
    if (!tabPanel) return;
    tabPanel.hidden = true;
    tabPanel.classList.add("research-tab-hidden");
    tabPanel.setAttribute("aria-hidden", "true");
  });
  previewTabButtons().forEach((btn) => {
    const active = btn.getAttribute("data-research-tab-btn") === _earningsCalendarReturnTab;
    btn.setAttribute("aria-selected", active ? "true" : "false");
    btn.classList.toggle("active", active);
    btn.tabIndex = active ? 0 : -1;
  });
  panel.hidden = false;
  panel.classList.remove("research-tab-hidden");
  panel.setAttribute("aria-hidden", "false");
  _earningsCalendarOpen = true;
  if (!_earningsCalendarSession) {
    _earningsCalendarSession = createEarningsCalendarSession({
      fetchJson: async (path, init = {}) => {
        const response = await operatorBriefFetch(path, init);
        return response.json();
      },
    });
  }
  body.innerHTML = `<p class="muted">Loading stored earnings calendar. Missing stays Unknown.</p>`;
  const result = await _earningsCalendarSession.load();
  if (result.stale || !_earningsCalendarOpen) return;
  renderEarningsCalendar();
  document.getElementById("researchEarningsCalendarHeading")?.focus();
  const status = document.getElementById("cioOperatorStatus");
  if (status) status.textContent = "Earnings Calendar · estimated vendor dates · not a verified issuer clock";
}

function hideCompanyFinancingPanel() {
  const panel = document.getElementById("researchCompanyFinancingSection");
  if (!panel) return;
  panel.hidden = true;
  panel.classList.add("research-tab-hidden");
  panel.setAttribute("aria-hidden", "true");
  _companyFinancingOpen = false;
}

function alphabetIssuerInvokerSelector(node) {
  if (!(node instanceof Element)) return "";
  if (node.getAttribute("data-alphabet-issuer-open")) {
    return `[data-alphabet-issuer-open='${CSS.escape(node.getAttribute("data-alphabet-issuer-open") || "")}']`;
  }
  if (node.id) return `#${CSS.escape(node.id)}`;
  return "";
}

function alphabetIssuerInvokerTarget() {
  return _alphabetIssuerInvokerSelector
    ? document.querySelector(_alphabetIssuerInvokerSelector)
    : _alphabetIssuerInvoker;
}

function restoreAlphabetIssuerInvoker() {
  const target = alphabetIssuerInvokerTarget();
  if (
    target instanceof HTMLElement &&
    document.contains(target) &&
    typeof target.focus === "function" &&
    !target.closest("[hidden]")
  ) {
    target.focus();
    return document.activeElement === target;
  }
  return false;
}

function hideAlphabetIssuerPanel() {
  const panel = document.getElementById("researchAlphabetIssuerSection");
  if (!panel) return;
  panel.hidden = true;
  panel.classList.add("research-tab-hidden");
  panel.setAttribute("aria-hidden", "true");
  _alphabetIssuerOpen = false;
}

function renderAlphabetIssuer() {
  const body = document.getElementById("researchAlphabetIssuerBody");
  if (!body || !_alphabetIssuerSession) return;
  body.innerHTML = _alphabetIssuerSession.html();
  bindAlphabetIssuer(body, {
    onTicker: (ticker) => {
      void openAlphabetIssuer(ticker);
    },
    onReturn: () => closeAlphabetIssuer(),
  });
}

function alphabetIssuerFocusStillClosing() {
  const panel = document.getElementById("researchAlphabetIssuerSection");
  const active = document.activeElement;
  if (!active || active === document.body || active === document.documentElement) return true;
  return Boolean(panel && panel.contains(active));
}

function closeAlphabetIssuer({ restoreFocus = true } = {}) {
  if (!_alphabetIssuerOpen) return;
  hideAlphabetIssuerPanel();
  const returnTab = PREVIEW_TAB_PANELS[_alphabetIssuerReturnTab] ? _alphabetIssuerReturnTab : "brief";
  const focusGen = ++_alphabetIssuerFocusGen;
  selectPreviewTab(returnTab, { focus: false, scroll: true });
  if (restoreFocus) {
    const retry = (left) => {
      if (focusGen !== _alphabetIssuerFocusGen || _alphabetIssuerOpen) return;
      if (!alphabetIssuerFocusStillClosing() && focusRestoreMovedOn(alphabetIssuerInvokerTarget())) {
        _alphabetIssuerInvoker = null;
        _alphabetIssuerInvokerSelector = "";
        return;
      }
      if (restoreAlphabetIssuerInvoker()) {
        _alphabetIssuerInvoker = null;
        _alphabetIssuerInvokerSelector = "";
        return;
      }
      if (left <= 0) {
        previewTabButtons()
          .find((btn) => btn.getAttribute("data-research-tab-btn") === returnTab)
          ?.focus();
        _alphabetIssuerInvoker = null;
        _alphabetIssuerInvokerSelector = "";
        return;
      }
      window.setTimeout(() => retry(left - 1), 50);
    };
    window.setTimeout(() => retry(24), 50);
    return;
  }
  _alphabetIssuerInvoker = null;
  _alphabetIssuerInvokerSelector = "";
}

async function openAlphabetIssuer(requestedTicker = "GOOG") {
  const panel = document.getElementById("researchAlphabetIssuerSection");
  const body = document.getElementById("researchAlphabetIssuerBody");
  if (!panel || !body) return;
  notifyMacroOverviewTab("overlay");
  disposeHousingRendered();
  clearQualificationDigestHost();
  disposeTreasuryCurve();
  disposeSourceClockQuality();
  if (_previewActiveTab === "screener") invalidateCachedScreenerExit();
  disposeAmdTaggedCashScopes();
  if (_earningsCalendarOpen) hideEarningsCalendarPanel();
  if (_companyFinancingOpen) hideCompanyFinancingPanel();
  _earningsCalendarFocusGen += 1;
  _companyFinancingFocusGen += 1;
  disposeFutureMacro();
  disposeJoint26Hosts();
  const ticker = String(requestedTicker || "GOOG").trim().toUpperCase();
  if (!_alphabetIssuerOpen) {
    _alphabetIssuerFocusGen += 1;
    const openerSelector = ALPHABET_ISSUER_TICKERS.includes(ticker)
      ? `#researchCompanyOperatingHistoryBody [data-alphabet-issuer-open='${CSS.escape(ticker)}']`
      : "";
    const opener = openerSelector ? document.querySelector(openerSelector) : null;
    _alphabetIssuerInvoker = opener || document.activeElement;
    _alphabetIssuerInvokerSelector = opener
      ? openerSelector
      : alphabetIssuerInvokerSelector(document.activeElement);
    _alphabetIssuerReturnTab = PREVIEW_TAB_PANELS[_previewActiveTab] ? _previewActiveTab : "brief";
  }
  Object.values(PREVIEW_TAB_PANELS).forEach((panelId) => {
    const tabPanel = document.getElementById(panelId);
    if (!tabPanel) return;
    tabPanel.hidden = true;
    tabPanel.classList.add("research-tab-hidden");
    tabPanel.setAttribute("aria-hidden", "true");
  });
  previewTabButtons().forEach((btn) => {
    const active = btn.getAttribute("data-research-tab-btn") === _alphabetIssuerReturnTab;
    btn.setAttribute("aria-selected", active ? "true" : "false");
    btn.classList.toggle("active", active);
    btn.tabIndex = active ? 0 : -1;
  });
  panel.hidden = false;
  panel.classList.remove("research-tab-hidden");
  panel.setAttribute("aria-hidden", "false");
  _alphabetIssuerOpen = true;
  if (!_alphabetIssuerSession) {
    _alphabetIssuerSession = createAlphabetIssuerSession({
      expectedTicker: ALPHABET_ISSUER_TICKERS.includes(ticker) ? ticker : "GOOG",
      fetchJson: async (path, init = {}) => {
        const response = await operatorBriefFetch(path, init);
        return response.json();
      },
    });
  }
  body.innerHTML = `<p class="muted">Loading Alphabet issuer candidate. Missing stays Unknown.</p>`;
  if (!ALPHABET_ISSUER_TICKERS.includes(ticker)) {
    body.innerHTML = _alphabetIssuerSession.html();
    bindAlphabetIssuer(body, { onReturn: () => closeAlphabetIssuer() });
    document.getElementById("researchAlphabetIssuerHeading")?.focus();
    return;
  }
  const result = await _alphabetIssuerSession.load(ticker);
  if (result.stale || !_alphabetIssuerOpen) return;
  if (_alphabetIssuerSession.getTicker() !== ticker) return;
  renderAlphabetIssuer();
  document.getElementById("researchAlphabetIssuerHeading")?.focus();
  const status = document.getElementById("cioOperatorStatus");
  if (status) {
    status.textContent = `Alphabet issuer direct reconciled candidate · ${ticker} · existing GOOGL partial history unchanged`;
  }
}

function renderCompanyFinancing() {
  const body = document.getElementById("researchCompanyFinancingBody");
  if (!body || !_companyFinancingSession) return;
  body.innerHTML = _companyFinancingSession.html();
  bindCompanyFinancing(body, {
    onTicker: (ticker) => {
      void openCompanyFinancing(ticker);
    },
    onRetry: () => {
      void openCompanyFinancing(_companyFinancingSession.getTicker());
    },
    onReturn: () => closeCompanyFinancing(),
  });
}

function closeCompanyFinancing({ restoreFocus = true } = {}) {
  if (!_companyFinancingOpen) return;
  hideCompanyFinancingPanel();
  const returnTab = PREVIEW_TAB_PANELS[_companyFinancingReturnTab] ? _companyFinancingReturnTab : "brief";
  const focusGen = ++_companyFinancingFocusGen;
  selectPreviewTab(returnTab, { focus: false, scroll: true });
  if (restoreFocus) {
    const retry = (left) => {
      if (focusGen !== _companyFinancingFocusGen || _companyFinancingOpen) return;
      if (focusRestoreMovedOn(companyFinancingInvokerTarget())) {
        _companyFinancingInvoker = null;
        _companyFinancingInvokerSelector = "";
        return;
      }
      restoreCompanyFinancingInvoker();
      if (left <= 0) {
        if (!restoreCompanyFinancingInvoker()) {
          previewTabButtons()
            .find((btn) => btn.getAttribute("data-research-tab-btn") === returnTab)
            ?.focus();
        }
        _companyFinancingInvoker = null;
        _companyFinancingInvokerSelector = "";
        return;
      }
      window.setTimeout(() => retry(left - 1), 50);
    };
    window.setTimeout(() => retry(24), 50);
    return;
  }
  _companyFinancingInvoker = null;
  _companyFinancingInvokerSelector = "";
  if (!restoreFocus) return;
  previewTabButtons()
    .find((btn) => btn.getAttribute("data-research-tab-btn") === returnTab)
    ?.focus();
}

async function openCompanyFinancing(requestedTicker = "") {
  const panel = document.getElementById("researchCompanyFinancingSection");
  const body = document.getElementById("researchCompanyFinancingBody");
  if (!panel || !body) return;
  notifyMacroOverviewTab("overlay");
  disposeHousingRendered();
  clearQualificationDigestHost();
  disposeTreasuryCurve();
  disposeSourceClockQuality();
  if (_previewActiveTab === "screener") invalidateCachedScreenerExit();
  disposeAmdTaggedCashScopes();
  if (_earningsCalendarOpen) hideEarningsCalendarPanel();
  if (_alphabetIssuerOpen) hideAlphabetIssuerPanel();
  _earningsCalendarFocusGen += 1;
  disposeFutureMacro();
  disposeJoint26Hosts();
  _alphabetIssuerFocusGen += 1;
  if (!_companyFinancingOpen) {
    _companyFinancingFocusGen += 1;
    _companyFinancingInvoker = document.activeElement;
    _companyFinancingInvokerSelector = companyFinancingInvokerSelector(document.activeElement);
    _companyFinancingReturnTab = PREVIEW_TAB_PANELS[_previewActiveTab] ? _previewActiveTab : "brief";
  }
  Object.values(PREVIEW_TAB_PANELS).forEach((panelId) => {
    const tabPanel = document.getElementById(panelId);
    if (!tabPanel) return;
    tabPanel.hidden = true;
    tabPanel.classList.add("research-tab-hidden");
    tabPanel.setAttribute("aria-hidden", "true");
  });
  previewTabButtons().forEach((btn) => {
    const active = btn.getAttribute("data-research-tab-btn") === _companyFinancingReturnTab;
    btn.setAttribute("aria-selected", active ? "true" : "false");
    btn.classList.toggle("active", active);
    btn.tabIndex = active ? 0 : -1;
  });
  panel.hidden = false;
  panel.classList.remove("research-tab-hidden");
  panel.setAttribute("aria-hidden", "false");
  _companyFinancingOpen = true;
  const ticker = String(requestedTicker || selectedFinancingTicker() || "").trim().toUpperCase();
  if (!_companyFinancingSession) {
    _companyFinancingSession = createCompanyFinancingSession({
      expectedTicker: COMPANY_FINANCING_TICKERS.includes(ticker) ? ticker : "AAPL",
      fetchJson: async (path, init = {}) => {
        const response = await operatorBriefFetch(path, init);
        return response.json();
      },
    });
  }
  body.innerHTML = `<p class="muted">Loading stored financing. Missing stays Unknown.</p>`;
  if (!COMPANY_FINANCING_TICKERS.includes(ticker)) {
    body.innerHTML = companyFinancingHtml({
      ok: false,
      status: "unavailable",
      reason: "ticker_not_reviewed",
      ticker,
      as_of: null,
      rows: [],
    });
    bindCompanyFinancing(body, { onReturn: () => closeCompanyFinancing() });
    document.getElementById("researchCompanyFinancingHeading")?.focus();
    const status = document.getElementById("cioOperatorStatus");
    if (status) status.textContent = "Company Financing · reviewed names only · Unknown stays Unknown";
    return;
  }
  const result = await _companyFinancingSession.load(ticker);
  if (result.stale || !_companyFinancingOpen) return;
  renderCompanyFinancing();
  document.getElementById("researchCompanyFinancingHeading")?.focus();
  const status = document.getElementById("cioOperatorStatus");
  if (status) status.textContent = `Company Financing · ${ticker} · cached SEC context · not operating history`;
}

function syncPreviewTabAria(tab) {
  hideEarningsCalendarPanel();
  hideCompanyFinancingPanel();
  hideAlphabetIssuerPanel();
  const key = PREVIEW_TAB_PANELS[tab] ? tab : "brief";
  if (key !== "foundations") clearQualificationDigestHost();
  if (key !== "terrain") { disposeHousingRendered(); disposeTreasuryCurve(); disposeJoltsHost(); disposeJoint26Hosts(); _registryAnchorPending = ""; _registryAnchorGen += 1; }
  if (key !== "sources") disposeSourceClockQuality();
  _previewActiveTab = key;
  previewTabButtons().forEach((btn) => {
    const active = btn.getAttribute("data-research-tab-btn") === key;
    const panelId = PREVIEW_TAB_PANELS[btn.getAttribute("data-research-tab-btn") || ""];
    if (panelId) btn.setAttribute("aria-controls", panelId);
    btn.setAttribute("aria-selected", active ? "true" : "false");
    btn.classList.toggle("active", active);
    btn.tabIndex = active ? 0 : -1;
  });
  Object.entries(PREVIEW_TAB_PANELS).forEach(([tabKey, panelId]) => {
    const panel = document.getElementById(panelId);
    if (!panel) return;
    const active = tabKey === key;
    panel.hidden = !active;
    panel.classList.toggle("research-tab-hidden", !active);
    panel.setAttribute("aria-hidden", active ? "false" : "true");
  });
}

function syncPreviewTabOrientation() {
  const nav = document.getElementById("researchTabNav");
  if (!nav) return;
  const stacked = window.matchMedia("(max-width: 860px)").matches;
  nav.setAttribute("aria-orientation", stacked ? "horizontal" : "vertical");
}

function updatePreviewBannerOffset() {
  const banner = document.querySelector(".cio-preview-banner");
  const height = banner ? Math.ceil(banner.getBoundingClientRect().height) : 54;
  document.documentElement.style.setProperty("--cio-preview-banner-offset", `${height}px`);
}

function scrollPreviewNav(tab) {
  const panelId = PREVIEW_TAB_PANELS[tab] || PREVIEW_TAB_PANELS.brief;
  const panel = document.getElementById(panelId);
  window.scrollTo({ top: 0, left: 0, behavior: "auto" });
  if (panel) panel.scrollTop = 0;
}

function selectPreviewTab(tab, { focus = true, scroll = true, fromContext = false } = {}) {
  const key = PREVIEW_TAB_PANELS[tab] ? tab : "brief";
  const tabChanged = key !== _previewActiveTab;
  cancelRegistryAnchorSettle();
  if (!_registryOpenInFlight && tabChanged) clearRegistryReturnOrigin();
  if (key !== "company-history") {
    _cvxReconciledGen += 1;
    disposeMsftAnnualCash();
    _cvxAnnualCashGen += 1;
    disposeAmdTaggedCashScopes();
  }
  if (key !== "screener") {
    if (_previewActiveTab === "screener") invalidateCachedScreenerExit();
    else invalidateWeeklyStageHost();
  }
  if (!_operatorNavApplyingUrl) _operatorNavUrlRejection = "";
  if (!fromContext) invalidateCarriedTickerContext();
  const buttons = previewTabButtons();
  const next = buttons.find((btn) => btn.getAttribute("data-research-tab-btn") === key) || buttons[0];
  syncPreviewTabAria(key);
  if (focus) next?.focus();
  if (scroll) scrollPreviewNav(key);
  void refreshActiveTab(key);
  mountTickerContextHosts();
  if (!_operatorNavApplyingUrl && tabChanged) _operatorNavHistoryPush = true;
  syncOperatorNavUrl();
  syncRegistryReturnButton();
}

function currentOperatorTicker() {
  if (_previewActiveTab !== "company-history") return "";
  if (_tickerContextMode && _tickerContextSession?.getState()?.ticker) {
    return String(_tickerContextSession.getState().ticker || "").trim().toUpperCase();
  }
  return String(_companyHistoryTicker || "").trim().toUpperCase();
}

function syncOperatorNavUrl() {
  if (_operatorNavApplyingUrl) return;
  const next = serializeOperatorNavUrl({
    tab: _previewActiveTab,
    ticker: currentOperatorTicker(),
  });
  const current = `${window.location.pathname}${window.location.search}`;
  if (current !== next) {
    const state = { operatorNav: true };
    if (_operatorNavHistoryPush) window.history.pushState(state, "", next);
    else window.history.replaceState(state, "", next);
  }
  _operatorNavHistoryPush = false;
  _operatorNavigation?.renderChrome?.();
}

function armCompanyHistoryTicker(ticker) {
  disposeMsftAnnualCash();
  disposeAmdTaggedCashScopes();
  const symbol = String(ticker || "").trim().toUpperCase();
  const tickerChanged = symbol !== String(_companyHistoryTicker || "").trim().toUpperCase();
  if (!_operatorNavApplyingUrl) _operatorNavUrlRejection = "";
  invalidateCarriedTickerContext();
  const token = _companyHistoryGate.invalidate();
  _companyHistoryTicker = symbol;
  _companyHistoryPayload = null;
  _companyHistoryError = "";
  _companyHistoryLoading = false;
  _companyHistoryAwaitingExplicitLoad = true;
  if (!_operatorNavApplyingUrl && tickerChanged) _operatorNavHistoryPush = true;
  selectPreviewTab("company-history", { focus: false, scroll: true });
  mountCompanyHistoryHost();
  renderAmdTaggedCashIdle();
  document.querySelector("[data-operator-company-load]")?.focus?.({ preventScroll: true });
  syncOperatorNavUrl();
  return token;
}

function loadArmedCompanyHistory() {
  if (!_companyHistoryAwaitingExplicitLoad) return null;
  const symbol = String(_companyHistoryTicker || "").trim().toUpperCase();
  _companyHistoryAwaitingExplicitLoad = false;
  return selectCompanyHistoryTicker(symbol);
}

function writeOperatorNavRejectionNotice() {
  const status = document.getElementById("cioOperatorStatus");
  if (status && _operatorNavUrlRejection) {
    status.textContent = `URL rejected: ${_operatorNavUrlRejection}. Reset to Brief. No ticker substituted.`;
  }
}

function resetOperatorNavigation({ preserveRejection = false } = {}) {
  _companyHistoryGate.invalidate();
  _companyHistoryAwaitingExplicitLoad = false;
  invalidateCarriedTickerContext();
  _companyHistoryTicker = "AAPL";
  _companyHistoryPayload = null;
  _companyHistoryError = "";
  _companyHistoryLoading = false;
  if (!preserveRejection) _operatorNavUrlRejection = "";
  cancelRegistryAnchorSettle();
  clearRegistryReturnOrigin();
  window.history.replaceState({ operatorNav: true }, "", "/");
  selectPreviewTab("brief", { focus: true, scroll: true });
}

function applyOperatorNavUrl(search) {
  const parsed = parseOperatorNavUrl(search);
  _operatorNavApplyingUrl = true;
  try {
    if (!parsed.ok) {
      resetOperatorNavigation({ preserveRejection: true });
      _operatorNavUrlRejection = parsed.reason;
      writeOperatorNavRejectionNotice();
      return parsed;
    }
    _operatorNavUrlRejection = "";
    if (parsed.ticker) {
      armCompanyHistoryTicker(parsed.ticker);
      return parsed;
    }
    selectPreviewTab(parsed.tab, { focus: false, scroll: true });
    return parsed;
  } finally {
    _operatorNavApplyingUrl = false;
    if (parsed.ok) syncOperatorNavUrl();
    else writeOperatorNavRejectionNotice();
  }
}

function activatePreviewTab(tab, { focus = true, scroll = true } = {}) {
  const buttons = previewTabButtons();
  const next = buttons.find((btn) => btn.getAttribute("data-research-tab-btn") === tab) || buttons[0];
  if (!next) return;
  next.click();
  if (focus) next.focus();
      if (scroll) scrollPreviewNav(next.getAttribute("data-research-tab-btn") || "brief");
}

function scrollCombinedPanel(id) {
  const target = host(id);
  if (!target) return;
  if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
  target.focus?.({ preventScroll: true });
  target.scrollIntoView?.({ block: "start" });
}

function bindCombinedPanelLinks() {
  const weekly = document.querySelector("[data-open-weekly-stage]");
  const cvx = document.querySelector("[data-open-cvx-annual]");
  if (weekly) {
    weekly.onclick = () => {
      selectPreviewTab("screener");
      scrollCombinedPanel("researchWeeklyStageHost");
      void Promise.resolve(refreshCachedScreenerDesk()).then(() => {
        if (_previewActiveTab === "screener") scrollCombinedPanel("researchWeeklyStageHost");
      });
    };
  }
  if (cvx) {
    cvx.onclick = () => {
      selectPreviewTab("company-history");
      scrollCombinedPanel("researchCvxAnnualCashHost");
      void Promise.resolve(refreshCvxAnnualCash()).then(() => {
        if (_previewActiveTab === "company-history") scrollCombinedPanel("researchCvxAnnualCashHost");
      });
    };
  }
}

function bindPreviewChrome() {
  const theme = resolvePreviewTheme();
  persistPreviewTheme(theme);
  applyPreviewTheme(theme);
  bindPreviewThemeSelect();
  bindCombinedPanelLinks();
  new MutationObserver(() => {
    if (!document.body.dataset.operatorOverlay) return;
    disposeSourceClockQuality();
  }).observe(document.body, { attributes: true, attributeFilter: ["data-operator-overlay"] });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    if (document.body.dataset.operatorOverlay) return;
    if (_earningsCalendarOpen) {
      event.preventDefault();
      closeEarningsCalendar();
      return;
    }
    if (_companyFinancingOpen) {
      event.preventDefault();
      closeCompanyFinancing();
      return;
    }
    const state = _tickerContextSession ? _tickerContextSession.getState() : null;
    if (state?.originAuthorized && state.destination) {
      event.preventDefault();
      returnTickerContextToOrigin();
      return;
    }
    if (_registryReturnOrigin?.sourceId) {
      event.preventDefault();
      returnToSourceRegistryOrigin();
    }
  });
  document.getElementById("cioRegistryReturn")?.addEventListener("click", () => {
    returnToSourceRegistryOrigin();
  });
  const nav = document.getElementById("researchTabNav");
  nav?.addEventListener(
    "click",
    (event) => {
      const btn = event.target.closest?.("[data-research-tab-btn]");
      if (!btn || !nav.contains(btn)) return;
      const tab = btn.getAttribute("data-research-tab-btn") || "";
      if (!PREVIEW_OWNED_TABS.has(tab) && !PREVIEW_OWNED_TABS.has(_previewActiveTab)) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      selectPreviewTab(tab);
    },
    true,
  );
  nav?.addEventListener(
    "keydown",
    (event) => {
      const arrows = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"];
      if (!arrows.includes(event.key)) return;
      const buttons = previewTabButtons();
      const current = buttons.findIndex((btn) => btn.getAttribute("data-research-tab-btn") === _previewActiveTab);
      if (current < 0) return;
      const nextIndex = event.key === "ArrowRight" || event.key === "ArrowDown"
        ? (current + 1) % buttons.length
        : (current - 1 + buttons.length) % buttons.length;
      const nextTab = buttons[nextIndex]?.getAttribute("data-research-tab-btn") || "";
      if (!PREVIEW_OWNED_TABS.has(nextTab) && !PREVIEW_OWNED_TABS.has(_previewActiveTab)) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      selectPreviewTab(nextTab);
    },
    true,
  );
  nav?.addEventListener("keydown", (event) => {
    if (event.key !== "Home" && event.key !== "End") return;
    const buttons = previewTabButtons();
    if (!buttons.length) return;
    event.preventDefault();
    const target = event.key === "Home" ? buttons[0] : buttons[buttons.length - 1];
    activatePreviewTab(target.getAttribute("data-research-tab-btn") || "brief");
  });
  updatePreviewBannerOffset();
  syncPreviewTabOrientation();
  window.addEventListener("resize", () => {
    updatePreviewBannerOffset();
    syncPreviewTabOrientation();
  });
  if (typeof ResizeObserver === "function") {
    const banner = document.querySelector(".cio-preview-banner");
    if (banner) new ResizeObserver(() => updatePreviewBannerOffset()).observe(banner);
  }
}

function bootPreview() {
  bindPreviewChrome();
  document.getElementById("cioOperatorEarningsOpen")?.addEventListener("click", () => {
    void openEarningsCalendar();
  });
  document.getElementById("researchEarningsCalendarFoundationsOpen")?.addEventListener("click", () => {
    void openEarningsCalendar();
  });
  document.addEventListener("cio_earnings_calendar_open", () => {
    void openEarningsCalendar();
  });
  document.getElementById("cioOperatorFinancingOpen")?.addEventListener("click", () => {
    void openCompanyFinancing();
  });
  document.querySelector("[data-company-financing-open]")?.addEventListener("click", () => {
    void openCompanyFinancing();
  });
  document.querySelectorAll("[data-alphabet-issuer-open]").forEach((button) => {
    button.addEventListener("click", () => {
      const ticker = button.getAttribute("data-alphabet-issuer-open") || "GOOG";
      void openAlphabetIssuer(ticker);
    });
  });
  document.addEventListener("cio_company_financing_open", () => {
    void openCompanyFinancing();
  });
  bindAlphaDispositionBridgeHost(document, apiGet);
  initResearchTabs();
  const initial = document.querySelector("[data-research-tab-btn].active")?.getAttribute("data-research-tab-btn") || "brief";
  syncPreviewTabAria(initial);
  window.addEventListener("research_tab_change", (event) => {
    const tab = event?.detail?.tab || "brief";
    if (PREVIEW_OWNED_TABS.has(tab) || PREVIEW_OWNED_TABS.has(_previewActiveTab)) return;
    if (!_operatorNavApplyingUrl) _operatorNavUrlRejection = "";
    syncPreviewTabAria(tab);
    scrollPreviewNav(tab);
    void refreshActiveTab(tab);
    syncOperatorNavUrl();
  });
  scrollPreviewNav(initial);
  void refreshActiveTab(initial);
  _operatorNavigation = bindOperatorNavigation({
    getActiveTab: () => (_earningsCalendarOpen ? "earnings-calendar" : _companyFinancingOpen ? "company-financing" : _alphabetIssuerOpen ? "company-history" : _previewActiveTab),
    getArmedTicker: () => currentOperatorTicker(),
    getLoadedTicker: () => {
      if (carriedCompanyDestinationActive()) {
        const session = _tickerContextSession;
        const token = currentTickerContextToken();
        const ticker = String(session?.getState()?.ticker || "").trim().toUpperCase();
        if (!session || !carriedCompanyContextIsLive(session, token, ticker)) return "";
        const loaded = String(_tickerContextCompanyPayload?.ticker || "")
          .trim()
          .toUpperCase();
        return loaded === ticker ? loaded : "";
      }
      return String(_companyHistoryPayload?.ticker || "")
        .trim()
        .toUpperCase();
    },
    isAwaitingLoad: () => {
      if (carriedCompanyDestinationActive()) {
        const session = _tickerContextSession;
        const token = currentTickerContextToken();
        const ticker = String(session?.getState()?.ticker || "").trim().toUpperCase();
        if (!session || !carriedCompanyContextIsLive(session, token, ticker)) return false;
        const loaded = String(_tickerContextCompanyPayload?.ticker || "")
          .trim()
          .toUpperCase();
        return loaded !== ticker;
      }
      return _companyHistoryAwaitingExplicitLoad === true;
    },
    getUrlRejection: () => _operatorNavUrlRejection,
    selectTab: (tab) => selectPreviewTab(tab),
    openEarningsCalendar: () => {
      void openEarningsCalendar();
    },
    openCompanyFinancing: () => {
      void openCompanyFinancing();
    },
    armCompanyTicker: (ticker) => armCompanyHistoryTicker(ticker),
    loadArmedCompanyHistory: () => loadArmedCompanyHistory(),
    resetNavigation: () => resetOperatorNavigation(),
    applyUrl: (search) => applyOperatorNavUrl(search),
  });
}

bindPreviewThemeSelect();
bootPreview();
