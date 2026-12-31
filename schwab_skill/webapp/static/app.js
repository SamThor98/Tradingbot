/**
 * Dashboard orchestrator. The big render functions, panel-specific helpers,
 * and the bootstrap IIFE live here. Cleanly-separable concerns have been
 * pulled into ./modules/*.js — see [[static-module-layout]] in the wiki for
 * the map of what lives where.
 */

import {
  state,
  UI_VIEW_MODE_KEY,
  AUTH_TOKEN_KEY,
  LEGACY_AUTH_TOKEN_KEYS,
  BACKTEST_PREFS_KEY,
} from "./modules/state.js";
import {
  safeText,
  htmlText,
  escapeHtml,
  safeHttpUrl,
  safeNum,
  formatMoney,
  formatDecimal,
  pct,
  formatPercentPoints,
  verdictFromScore,
  timeAgo,
  durationSec,
  formatCount,
  formatStrategyLabel,
} from "./modules/format.js";
import { normalizeScanSignal, signalFromScanResultRow } from "./modules/scanSignals.js";
import { buildLocalScanBrief, glanceLines, materialBriefLines, mergeScanBriefs } from "./modules/scanBrief.js";
import { morningNoteCopy } from "./modules/morningNote.js";
import {
  TODAY_BOOT_TIMEOUT_MS,
  bootDeadlineReached,
  scanSurface,
} from "./modules/todayBoot.js";
import { tradeHeadlineLines } from "./modules/tradeHeadline.js";
import { sharadarBriefStripHtml } from "./modules/sharadarBrief.js";
import {
  configureScanTable,
  renderScanRows,
  bindScanSortHandlers,
  applyRankExplainModeSelection,
  setRankExplainMode,
} from "./panels/scanTable.js";
import { renderCanActStrips } from "./modules/canActStrip.js";
import { bindScanStudio, loadScanCatalog, readScanStudioBody, scanStudioProgressLabel } from "/static/panels/scanStudio.js";
import { refreshSettledLessons } from "./panels/settledLessons.js";
import {
  configureApproveDialog,
  openApproveDialog,
  syncApproveDialogGuardrails,
  approveTradeById,
} from "./panels/approveDialog.js";
import { api, ensureApiKeyOnLoad } from "./modules/api.js";
import { afterTodayBoot } from "./modules/afterTodayBoot.js";
import { setupDeskPreferences } from "./modules/deskPreferences.js";
import {
  applyFreshness,
  applyProvenance,
  markUnavailable,
  clearUnavailable,
  FRESHNESS_BUDGETS_SEC,
  isoFromPayload,
  scanAsOfFrom,
} from "./modules/freshness.js";
import {
  resolveLandingFrameState as resolveLandingTrust,
  systemHealthWarnings,
} from "./modules/landingTrust.js";
import { getPortfolioSource } from "./panels/portfolioManual.js";
import { retryGet } from "./modules/asyncState.js";
import {
  authSessionReady,
  markAuthReady,
  normalizeUserJwt,
  getApiAccessToken,
  clearLegacyApiJwtKeys,
  readStoredApiJwt,
  clearStoredApiJwt,
  ensureCookieAuthSession,
  createCookieAuthSession,
  clearCookieAuthSession,
  persistApiJwtFromSession,
  updateSupabaseAuthUI,
  setSupabaseClient,
  SUPABASE_ESM,
  isProbablyAccessJwt,
  JWT_BAD_SHAPE_HINT,
  hasVerifiedEmailOnce,
  authActionLabel,
} from "./modules/auth.js";
import { showToast, addNotification, setupNotifications } from "./modules/notifications.js";
import { setupScrollToTop } from "./modules/scrollToTop.js";
import {
  clearOAuthQueryParams,
  handleRouteHash,
  installRouter,
  isSupabaseAuthCallbackHash,
} from "./modules/router.js";
import {
  attachVerifyCooldownButton,
  requestVerificationEmail,
  wireManualJwtBlock,
} from "./modules/authPresentation.js";
import {
  initPriorityFeed,
  pushPriorityItem,
  removePriorityItem,
  isPriorityFeedActive,
  getTopPriorityItem,
} from "./modules/priorityFeed.js";
import { initFeatureFlags, isFlagEnabled } from "./modules/featureFlags.js";
import {
  setupCommandPalette,
  openCommandPalette,
  closeCommandPalette,
} from "./modules/commandPalette.js";
import { setupKeyboardShortcuts } from "./modules/shortcuts.js";
import { installPlatformNav, syncPlatformNav } from "./modules/platformNav.js";
import { installPlatformHelp, openOnboardingGuide } from "./modules/platformHelp.js";
window.openOnboardingGuide = openOnboardingGuide;
import { installHelpContent } from "./modules/helpContent.js";
import {
  logEvent,
  updateActionCenter,
  updateActivityBadge,
  statusClass,
  sentimentTagClass,
  healthBadgeClass,
  healthBadgeStateClass,
  setStatusPill,
  DIAG_LABELS,
} from "./modules/logger.js";
import {
  renderTwoFaPanel,
  refreshTwoFaStatus,
  submitEnableLiveTrading as _submitEnableLiveTradingPanel,
} from "./panels/twoFa.js";
import {
  renderOnboardingCards,
  refreshOnboarding as _refreshOnboardingPanel,
} from "./panels/onboarding.js";
import {
  renderCalibrationPanel,
  refreshCalibration,
  submitTradingHaltSave as _submitTradingHaltSavePanel,
} from "./panels/calibration.js";
import { refreshShadowScoreboard, refreshShadowWorkbenchTeaser } from "./panels/shadowScoreboard.js";
import { refreshReviewLoop, runReviewBackfill } from "./panels/reviewLoop.js";
import {
  mapRecovery,
  openTradeDrawer,
} from "./panels/tradeDrawer.js";
import { refreshSectors } from "./panels/sectors.js";
import { refreshThemeStage2 } from "./panels/themeStage2.js";
import { refreshStockPersonality, wireStockPersonality } from "./panels/stockPersonality.js";
import { refreshMovers } from "./panels/movers.js";
import {
  renderQuickCheckCard,
  quickCheck,
  renderTickerChart,
} from "./panels/quickCheck.js";
// Quick-view, decision-card, and recovery have been merged into the
// unified slide-in trade drawer (see imports above).
import {
  refreshPortfolio as _refreshPortfolioPanel,
} from "./panels/portfolio.js";
import {
  loadPortfolioRiskDashboard,
  wirePortfolioSubtabs,
} from "./panels/portfolioRisk.js";
import {
  applySecCompareMode,
  renderSecAnalysisCard,
  toReadableDeltaLabel,
  buildNarrativeSummary,
  renderSecCompareEmpty,
  renderSecCompareVisual as _renderSecCompareVisualPanel,
  buildFallbackSecCompare,
  runSecCompare as _runSecComparePanel,
  resetSecCompareProfileOverride,
  wireSecCompareActions,
} from "./panels/sec.js";
import {
  renderReportTabs,
  renderReportVisual,
  applyReportViewMode,
  runReport,
} from "./panels/report.js";
import {
  runResearchDossier,
  downloadResearchDossier,
  downloadResearchFundamentalWorkbook,
  loadResearchDossierPreflight,
} from "./panels/dossier.js";
import {
  PRESET_SETTING_LABELS,
  presetSettingLabel,
  renderProfilePanel,
  renderPresetApplyPreview,
  loadProfiles,
  applyProfile,
} from "./panels/profile.js";
import {
  renderPerformancePanel as _renderPerformancePanel,
  renderChallengerPanel,
  renderEvolvePanel,
  refreshPerformance as _refreshPerformancePanel,
} from "./panels/performance.js";
import {
  setDefaultBacktestDates,
  restoreBacktestFormFromStorage,
  wireBacktestFormPersistence,
  resetBacktestFormToDefaults,
  setBacktestQueueUiBusy,
  setBtMetaMessage,
  syncBtUniverseRow,
  applyBacktestPresetYears,
  collectBacktestOverrides,
  collectBacktestSpecFromForm,
  renderBacktestResultSummary,
  renderBacktestResultRaw as _renderBacktestResultRawPanel,
  backtestSpecSummaryLine,
  switchBacktestHubTab,
  refreshBacktestRuns,
  pollBacktestTask as _pollBacktestTaskPanel,
  queueUserBacktest as _queueUserBacktestPanel,
  queueSpec as _queueSpecPanel,
  applySpecToForm,
  openBacktestComposer,
  mountBacktestComposerCatalog,
  refreshBacktestComposerCatalog,
  queueBacktestWindow as _queueBacktestWindowPanel,
  extrasFromQueueButton,
  renderBacktestQueueNowSummary,
  applyNamedIndexQueueDefaults,
} from "./panels/backtest.js";
import {
  strategyChatPayloadMessages,
  scrollStrategyChatToEnd,
  renderStrategyChatMessages,
  hideScQueueCallout,
  showScQueueCallout as _showScQueueCalloutPanel,
  sendStrategyChat as _sendStrategyChatPanel,
  adaptLocalBacktestChatUi,
} from "./panels/strategyChat.js";
import { renderValidationRecentSteps } from "./modules/validationView.js";
import { setSystemStatusStrip } from "./modules/systemStatus.js";
import { setOperationsStatusStrip } from "./modules/operationsStatus.js";
import { renderSignalTrustRow } from "./modules/signalTrustRow.js";
import { updateKanbanLaneSummaries } from "./modules/kanbanLaneSummaries.js";
import { updateWorkflowKanban } from "./modules/workflowKanban.js";
import {
  syncScanDetailBriefState,
  syncScanDetailPanelState,
  syncScanSectionState,
} from "./modules/operationsPanelState.js";
import { renderOperationsPanelSnapshot } from "./modules/operationsPanelSnapshot.js";
import { paintSystemPanelSnapshot } from "./modules/systemPanelContract.js";
import {
  applySystemLane,
  readExplicitSystemLane,
  systemLaneForPanelId,
  wireSystemLaneNav,
  buildSystemNextDecision,
} from "./modules/systemLanes.js";
import { buildMarketDataFix, scanQualityBlocker } from "./modules/marketDataFix.js";
import {
  setHealthRibbonUnavailable,
  setHealthRibbonTiles,
  renderHealthRibbonSummary,
  prioritizeActionCenterFromHealth,
} from "./panels/healthRibbon.js";
import {
  buildScanMeta,
  diagnosticsHeadline,
  renderScanDeltaStrip,
  renderStaleScanBanner,
  renderDiagnostics as _renderDiagnosticsPanel,
  paintScanProvenance,
} from "./panels/scanDiagnostics.js";
import { refreshPendingBoard as _refreshPendingBoardPanel } from "./panels/pendingBoard.js";
import {
  optionalNum,
  getCompositeScore,
  getConvictionScore,
  getCalibratedPUp,
  getReliabilityScore,
  getRankScore,
  getTrustScore,
  getTrustScoreRaw,
  listPlaceBasis,
  getRankCellTrust,
  getExtensionPts,
  getEquityConfidence,
  getEquityConfidenceSummary,
  isReliabilityEstimated,
  getEdgeScore,
  getExecutionScore,
  formatConfidenceLabel,
} from "./modules/signalScores.js";
import { formatFilterReasons } from "./modules/filterReasons.js";
import {
  isScanSignalStageable,
  renderSignalProvenanceChip,
} from "./modules/signalProvenance.js";
import { clearToQueue, renderStageEvidenceHtml, stageHoldReasons } from "./modules/stageEvidence.js";
import {
  initResearchTabs,
  applyResearchTab,
  DEFAULT_RESEARCH_TAB,
} from "./modules/researchTabs.js";
import {
  applyScanDetailOverlays,
  renderChartOverlayLegend,
} from "./modules/chartOverlays.js";
import { getLightweightChartsProps } from "./modules/chartThemeAdapters.js";
import { chartRequestPath, smaLineData } from "./modules/weeklyChart.js";
import {
  renderDecisionDashboard,
  renderDecisionDashboardLoading,
  renderDecisionDashboardUnavailable,
} from "./panels/decisionDashboard.js";
import { initCockpitPanel, primeCockpitPanel } from "./panels/cockpit.js";
import { createOperationsController } from "./screens/operations.js";
import { createResearchController } from "./screens/research.js";
import { createCockpitController } from "./screens/cockpit.js";
import { createDiagnosticsController } from "./screens/diagnostics.js";
import { createSettingsController } from "./screens/settings.js";
import { createPositionIntelController } from "./screens/positionIntel.js";
import { initPositionIntelPanel, primePositionIntelPanel } from "./panels/positionIntel.js";
import { createBacktestController } from "./screens/backtest.js";
import { createTickerHubController } from "./screens/tickerHub.js";
import { refreshBacktestHub, getSelectedBacktestRun } from "./panels/backtestHub.js";
import { refreshOsLibrary } from "./panels/osLibrary.js";
import { refreshCatalystScorecard } from "./panels/catalystScorecard.js";
import { refreshStage2ForwardScorecard } from "./panels/stage2ForwardScorecard.js";
import { refreshReadyBench } from "./panels/readyBench.js";
import { refreshIwmGate } from "./panels/iwmGate.js";
import { initCatalystCalendarPanel } from "./panels/catalystCalendar.js";
import { initCatalystImpactPanel } from "./panels/catalystImpact.js";
import { refreshFilingIntel, refreshScanDetailFilings } from "./panels/filingIntel.js";
import { refreshRetestStatus } from "./panels/retestStatus.js";
import { refreshThreeMindsPaper } from "./panels/threeMindsPaper.js";
import { bindSignalLab, refreshSignalLabRegistry } from "./panels/signalLab.js";
import { refreshGovernmentNews } from "./panels/governmentNews.js";
import { refreshJobHeartbeat } from "./panels/jobHeartbeat.js";
import { invalidateFetchCache } from "./modules/fetchCache.js";
import { refreshDataStreamsHealth } from "./panels/dataStreamsHealth.js";
import { refreshPlatformRefreshStatus } from "./panels/platformRefresh.js";

if (typeof window !== "undefined") window.__todayBootOwned = true;

// Thin wrappers preserve the call signatures used by `wireEvents`,
// `connectSSE`, `runLazyApi`, etc. without leaking the panel-module
// dependency-injection contract into every call site.
const submitEnableLiveTrading = () =>
  _submitEnableLiveTradingPanel({ refreshAccountMe, refreshPending });
const refreshOnboarding = async () => {
  await _refreshOnboardingPanel({ runLazyApi });
  updateSettingsSummaryLanding();
};
const submitTradingHaltSave = () =>
  _submitTradingHaltSavePanel({ refreshAccountMe });
const refreshPortfolio = async () => {
  await _refreshPortfolioPanel({ runScan });
  updateResearchSummaryLanding();
};
const renderSecCompareVisual = (data) =>
  _renderSecCompareVisualPanel(data, { getDisplayMode });
const runSecCompare = () => _runSecComparePanel({ getDisplayMode });
const refreshPerformance = () => _refreshPerformancePanel({ getDisplayMode });
const renderPerformancePanel = (rootEl, data, opts = {}) =>
  _renderPerformancePanel(rootEl, data, { ...opts, getDisplayMode });
const renderBacktestResultRaw = (result, fallbackText) =>
  _renderBacktestResultRawPanel(result, fallbackText, { getDisplayMode });
const pollBacktestTask = (taskId) =>
  _pollBacktestTaskPanel(taskId, { setJobProgress, getDisplayMode });
const queueUserBacktest = () =>
  _queueUserBacktestPanel({ setJobProgress, getDisplayMode });
const queueSpec = (spec) => _queueSpecPanel(spec, { setJobProgress, getDisplayMode });
const queueBacktestWindow = (years, extras) =>
  _queueBacktestWindowPanel(years, extras, { setJobProgress, getDisplayMode });
const showScQueueCallout = (taskId, runId) =>
  _showScQueueCalloutPanel(taskId, runId, { switchBacktestHubTab });
const sendStrategyChat = () =>
  _sendStrategyChatPanel({ refreshBacktestRuns, switchBacktestHubTab });
function handleFunnelStageClick(stageKey) {
  const next = state.scanFunnelFilter === stageKey ? null : stageKey;
  state.scanFunnelFilter = next;
  const rows = state.latestShortlistSignals?.length ? state.latestShortlistSignals : state.latestSignals;
  renderScanRows(Array.isArray(rows) ? rows : []);
  if (state.lastScanDiagnostics) {
    _renderDiagnosticsPanel(state.lastScanDiagnostics, {
      updateHeroInfographic,
      getDisplayMode,
      onFunnelStageClick: handleFunnelStageClick,
      activeFunnelStage: state.scanFunnelFilter,
      updateKanbanLaneSummaries,
    });
  }
  const nearMissPanel = document.getElementById("nearMissPanel");
  if (next && nearMissPanel) nearMissPanel.open = true;
}

const renderDiagnostics = (diag) => {
  state.lastScanDiagnostics = diag && typeof diag === "object" ? diag : null;
  _renderDiagnosticsPanel(diag, {
    updateHeroInfographic,
    getDisplayMode,
    onFunnelStageClick: handleFunnelStageClick,
    activeFunnelStage: state.scanFunnelFilter,
    updateKanbanLaneSummaries,
  });
  void refreshScanDeltas();
};
const refreshPending = async () => {
  try {
    await _refreshPendingBoardPanel({
      openApproveDialog,
      updateHeroInfographic,
      updateTodaySummaryLanding,
      trackFunnelMilestoneOnce,
      FUNNEL_EVENTS,
      getDisplayMode,
    });
  } catch (err) {
    state.lastPendingError = safeText(err?.message || err || "Pending trades did not load.");
    todayBoot.queuePhase = "error";
  } finally {
    todayBoot.queuePhase = state.lastPendingError ? "error" : "ready";
    paintTodayBoot();
  }
};

const lazyLoaded = {
  portfolio: false,
  sectors: false,
  movers: false,
  performance: false,
  backtest: false,
  onboarding: false,
  profiles: false,
  calibration: false,
  shadowScoreboard: false,
  reviewLoop: false,
};

// Lazy-keyed panels grouped by owning screen. `refreshAll` re-runs only the
// visible screen's panels plus panels the user has already loaded; everything
// else stays deferred for IntersectionObserver / first-expand loading.
const SCREEN_LAZY_KEYS = Object.freeze({
  operations: [],
  research: ["portfolio"],
  backtest: ["backtest"],
  diagnostics: ["calibration", "shadowScoreboard", "reviewLoop"],
  settings: ["onboarding", "profiles"],
  ticker: [],
});
let _ablationCyclePollTimer = null;
let _lastAblationRunStatus = "idle";

const SCREEN_MODES = Object.freeze(["operations", "research", "intel", "diagnostics", "backtest", "ticker"]);
const SCREEN_ALIASES = Object.freeze({
  cockpit: "research",
  today: "operations",
  home: "operations",
  ideas: "operations",
  journal: "operations",
  ticker: "ticker",
  data: "research",
  lab: "backtest",
  system: "diagnostics",
  // Settings merged into the System screen; old ?screen=settings deep links keep working.
  settings: "diagnostics",
  hub: "ticker",
  "ticker-hub": "ticker",
});
const SCREEN_CONTEXT = Object.freeze({
  operations: {
    title: "Today",
    subtitle: "Scan → review → approve",
    text: "Scan, review candidates, and stage only tradeable setups — nothing else.",
    ctaLabel: "",
    ctaHref: "#scanSection",
    altCtaLabel: "Open scan table",
    altCtaHref: "#scanSection",
  },
  research: {
    title: "Research",
    subtitle: "Brief, sectors, and company files",
    text: "See what changed, open a sector, screen names, then record a view. Portfolio and Quick check stay on this screen.",
    ctaLabel: "Open Brief",
    ctaHref: "#researchBriefSection",
    altCtaLabel: "Quick check",
    altCtaHref: "#quickCheckSection",
    altCta2Label: "Backtest",
    altCta2Href: "#backtestSummaryLanding",
  },
  backtest: {
    title: "Backtest",
    subtitle: "Results, queue, next steps",
    text: "Read what a historical replay means, watch the queue, and see what to do next — then run another test if you need one.",
    ctaLabel: "Queue a backtest",
    ctaHref: "#backtestSection",
    altCtaLabel: "Recent runs",
    altCtaHref: "#backtestQueuePanel",
    altCta2Label: "Related evidence",
    altCta2Href: "#backtestRelatedPanel",
  },
  intel: {
    title: "Intel",
    subtitle: "Conviction, volatility, options",
    text: "Score each open position: conviction, volatility, and option setups — look up a ticker to start.",
    ctaLabel: "Look up ticker",
    ctaHref: "#intelTickerInput",
    altCtaLabel: "Open tables",
    altCtaHref: "#positionIntelSection",
  },
  diagnostics: {
    title: "System",
    subtitle: "Health first, then connect",
    text: "Check connection and data health first — then settings. Calibration and plugins live in later lanes.",
    ctaLabel: "Health summary",
    ctaHref: "#systemSummaryLanding",
    altCtaLabel: "Connect Schwab",
    altCtaHref: "#onboardingSection",
    altCta2Label: "",
    altCta2Href: "",
  },
  ticker: {
    title: "Ticker",
    subtitle: "One name, every stream",
    text: "Open one ticker and read price, flow, filings, fundamentals, journal, and bench data together. Missing streams stay empty.",
    ctaLabel: "Search ticker",
    ctaHref: "#tickerHubSearchInput",
    altCtaLabel: "Hub sections",
    altCtaHref: "#tickerHubSection",
    altCta2Label: "",
    altCta2Href: "",
  },
  cockpit: {
    title: "One glance, full picture.",
    subtitle: "Portfolio, diligence, backtests",
    text: "Market regime, ranked opportunities, portfolio risk, and the execution blotter in a single view with provenance on every lane.",
    ctaLabel: "Opportunities",
    ctaHref: "#laneOpportunities",
    altCtaLabel: "Execution blotter",
    altCtaHref: "#laneBlotter",
  },
});
/** Latest health snapshot for landing-frame chips / System zone verdict. */
let lastHealthSnapshot = {
  authState: "unknown",
  quoteOk: null,
  errRate: null,
  deepReachable: null,
  probeFailed: false,
  probeError: "",
  quoteHint: "",
  marketTokenOk: null,
  deepPending: false,
  validation: null,
};
let healthDeepPendingTries = 0;

function isDeepHealthPending(deepRes) {
  const data = deepRes?.data;
  if (!deepRes?.ok || !data || typeof data !== "object") return false;
  if (String(data.freshness || "").toLowerCase() === "pending") return true;
  if (String(data.quote_health?.reason || "") === "probe_pending") return true;
  if (String(data.provenance?.fallback || "") === "health_deep_pending") return true;
  return false;
}
const todayBoot = {
  startedAt: Date.now(),
  generation: 0,
  connectionPhase: "checking",
  queuePhase: "checking",
  scanPhase: "checking",
  scanError: "",
  signedOut: false,
  sidePanelsReleased: false,
};
const SCREEN_NUDGE_KEY_PREFIX = "tradingbot.ui.screen_seen.";
const FEATURE_GUIDE_SEEN_KEY = "tradingbot.ui.feature_guide_seen";
const SCREEN_SECTIONS = Object.freeze({
  operations: [
    "dashboardToday",
    "iwmGateSection",
    "cioBriefingSection",
    "decisionInboxSection",
    "catalystScorecardSection",
    "stage2ForwardScorecardSection",
    "readyBenchSection",
    "synapsesSection",
    "retestStatusSection",
    "todaySummaryLanding",
    "settledLessonsSection",
    "scanStudioPanel",
    "operatorAgentsSection",
    "grokReviewSection",
    "agentMonitorSection",
    "todayTabAgent",
    "debateTabAgent",
    "tabAgentsSection",
    "workflowPrimary",
    "scanSection",
    "scanDetailPanel",
    "peadCanarySection",
    "pendingSection",
  ],
  research: [
    "researchTabNav",
    "researchBriefSection",
    "researchBriefsSection",
    "catalystJournalEntrySection",
    "researchMapSection",
    "researchSectorsSection",
    "researchEarningsSection",
    "catalystCalendarSection",
    "catalystImpactSection",
    "researchFinancingSection",
    "researchCompanySection",
    "stockPersonalitySection",
    "researchScreenerSection",
    "capitalFlowScannerSection",
    "fourPillarScreenerSection",
    "benchHealthSection",
    "researchNotesSection",
    "researchLibrarySection",
    "researchFollowingSection",
    "researchGuideSection",
    "researchEdgeSection",
    "researchDriverStudiesSection",
    "researchFoundationsSection",
    "researchSourceCoverageSection",
    "researchSummaryLanding",
    "researchCheckPanel",
    "researchPortfolioPrimary",
    "researchPortfolioSecondary",
    "quickCheckSection",
    "eventProbabilitySection",
    "liquidPositioningSection",
    "pricingModelSection",
    "sharadarBundleSection",
    "sectorsSection",
    "themeStage2Section",
    "moversSection",
    "reportSectionCard",
    "filingIntelSection",
    "secDataSection",
    "secCompareSection",
    "sharadarCompareSection",
    "portfolioSection",
    "weeklyHoldingsSection",
    "portfolioPanelRisk",
    "portfolioPanelBook",
    "performanceSection",
    "cockpitMergedPanel",
    "cockpitSection",
    "recoverySection",
    "learningSection",
  ],
  intel: ["positionIntelSection"],
  diagnostics: [
    "systemAlertBanner",
    "systemSummaryLanding",
    "systemZoneBlockers",
    "healthRibbon",
    "governmentNewsSection",
    "jobHeartbeatSection",
    "dataStreamsHealth",
    "platformRefreshSection",
    "systemDecisionPanel",
    "decisionDashboardCard",
    "decisionBookWidth",
    "statusDetailsPanel",
    "systemQualityDiagnostics",
    "calibrationSection",
    "shadowScoreboardSection",
    "reviewLoopSection",
    // Settings sections re-homed under System (merge, not redesign).
    "settingsSummaryLanding",
    "onboardingSection",
    "settingsSection",
    "settingsAccountPanel",
  ],
  backtest: [
    "osHome",
    "osJournal",
    "osRiskCheck",
    "osDataHealth",
    "osDrift",
    "osLibrary",
    "backtestSummaryLanding",
    "signalLabSection",
    "threeMindsPaperSection",
    "backtestLeaderboard",
    "backtestLiveMonitor",
    "backtestWorkspace",
    "backtestQueuePanel",
    "backtestResultPanel",
    "backtestRelatedPanel",
    "researchBacktestWrap",
    "backtestSection",
  ],
  ticker: ["tickerHubSection"],
});
const SECTION_TO_SCREEN = Object.freeze(
  Object.entries(SCREEN_SECTIONS).reduce((acc, [screen, ids]) => {
    ids.forEach((id) => {
      acc[id] = screen;
    });
    return acc;
  }, {}),
);
let currentScreenMode = "operations";
// Screen controller registry (static/screens/*). Populated by wireEvents via
// buildScreenControllers(); prime() dispatch is gated by the
// screen_controllers flag (see wiki [[section-migration-map]]).
let screenControllers = {};
let screenSwitchTimer = null;

const FUNNEL_EVENTS = Object.freeze({
  SIGNUP: "signup",
  AUTH_LINKED: "auth_linked",
  FIRST_SCAN: "first_scan",
  FIRST_PENDING_TRADE: "first_pending_trade",
  FIRST_APPROVED_TRADE: "first_approved_trade",
  RETAINED_SESSION: "retained_session",
});

let retainedSessionTimer = null;

function canTrackProductAnalytics() {
  return Boolean(state.publicConfig?.saas_mode && state.accountMe?.id);
}

async function trackProductEvent(eventName, properties = {}) {
  if (!canTrackProductAnalytics()) return false;
  const out = await api.post("/api/analytics/event", {
    event: safeText(eventName).toLowerCase(),
    properties: properties && typeof properties === "object" ? properties : {},
  });
  return Boolean(out?.ok);
}

async function trackFunnelMilestoneOnce(eventName, properties = {}) {
  const key = safeText(eventName).toLowerCase();
  if (!key || state.funnelMilestonesSent[key]) return false;
  const sent = await trackProductEvent(key, properties);
  if (sent) state.funnelMilestonesSent[key] = true;
  return sent;
}

/**
 * KPI instrumentation wrapper (wiki [[ux-kpi-baseline]]). Sends through the
 * existing SaaS analytics route when available and always emits a local
 * console.debug so usability sessions can be traced without backend access.
 */
function trackUiEvent(eventName, properties = {}) {
  void trackProductEvent(eventName, properties);
  try {
    console.debug("[ui-event]", safeText(eventName).toLowerCase(), properties);
  } catch {
    /* ignore */
  }
}

function scheduleRetainedSessionTracking() {
  if (retainedSessionTimer) return;
  if (!state.publicConfig?.saas_mode) return;
  retainedSessionTimer = window.setTimeout(() => {
    retainedSessionTimer = null;
    void trackFunnelMilestoneOnce(FUNNEL_EVENTS.RETAINED_SESSION, {
      seconds_since_load: 60,
      had_signals_loaded: Array.isArray(state.latestSignals) && state.latestSignals.length > 0,
    });
  }, 60_000);
}

function getDisplayMode() {
  const m = localStorage.getItem(UI_VIEW_MODE_KEY) || "pro";
  return ["simple", "standard", "pro"].includes(m) ? m : "pro";
}

function normalizeScreenMode(raw) {
  const mode = safeText(raw).toLowerCase();
  const resolved = SCREEN_ALIASES[mode] || mode;
  return SCREEN_MODES.includes(resolved) ? resolved : "operations";
}

function inferScreenFromHash() {
  const id = safeText(window.location.hash || "").replace(/^#/, "");
  if (!id) return "";
  return SECTION_TO_SCREEN[id] || "";
}

function getScreenModeFromUrl() {
  try {
    const u = new URL(window.location.href);
    const fromQuery = normalizeScreenMode(u.searchParams.get("screen"));
    if (u.searchParams.get("screen")) return fromQuery;
  } catch {
    /* ignore */
  }
  return normalizeScreenMode(inferScreenFromHash() || "operations");
}

function writeScreenModeToUrl(mode, { resetHash = false } = {}) {
  try {
    const u = new URL(window.location.href);
    u.searchParams.set("screen", mode);
    if (mode !== "ticker") u.searchParams.delete("symbol");
    if (resetHash && mode !== "diagnostics") u.searchParams.delete("lane");
    const hash = resetHash ? "" : u.hash || "";
    const q = u.searchParams.toString();
    window.history.replaceState({}, "", `${u.pathname}${q ? `?${q}` : ""}${hash}`);
    if (resetHash) window.scrollTo(0, 0);
  } catch {
    /* ignore */
  }
}

function setWorkspaceMenuOpen(open) {
  const menuBtn = document.getElementById("workspaceMenuBtn");
  const tabs = document.getElementById("workspaceTabs");
  if (!menuBtn || !tabs) return;
  menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
  tabs.classList.toggle("is-open", Boolean(open));
}

function refreshScreenSwitchUi(mode) {
  const grouped = document.querySelector(".screen-switch-btn[data-nav-group]");
  if (grouped) {
    syncPlatformNav(mode);
    return;
  }
  document.querySelectorAll(".screen-switch-btn[data-screen-mode]").forEach((btn) => {
    const active = btn.getAttribute("data-screen-mode") === mode;
    btn.setAttribute("aria-selected", active ? "true" : "false");
    btn.setAttribute("tabindex", active ? "0" : "-1");
    btn.classList.toggle("active", active);
    if (active) {
      const label = document.getElementById("workspaceMenuLabel");
      const name = btn.querySelector(".tab-label")?.textContent || "";
      if (label && name) label.textContent = name;
    }
  });
  document.querySelectorAll("[data-mobile-screen]").forEach((btn) => {
    const active = btn.getAttribute("data-mobile-screen") === mode;
    btn.classList.toggle("is-active", active);
    if (active) btn.setAttribute("aria-current", "page");
    else btn.removeAttribute("aria-current");
  });
}

function applyLaneJumpAttr(el, href) {
  if (!el) return;
  const lane = systemLaneForPanelId(String(href || "").replace(/^#/, ""));
  if (lane) el.setAttribute("data-system-lane-jump", lane);
  else el.removeAttribute("data-system-lane-jump");
}

function refreshSectionNavForScreen(mode) {
  document.querySelectorAll(".section-nav a[data-nav-screens]").forEach((link) => {
    const scopes = safeText(link.getAttribute("data-nav-screens"))
      .split(",")
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean);
    const visible = scopes.length === 0 || scopes.includes(mode);
    link.classList.toggle("hidden", !visible);
  });
}

function settingsConnectNeedsAttention() {
  if (shouldForceConnectFirst()) return true;
  const auth = safeText(lastHealthSnapshot.authState).toLowerCase();
  if (auth === "disconnected" || auth === "unverified") return true;
  const connEl = document.getElementById("settingsSummaryConnection");
  const conn = safeText(connEl?.textContent || "").toLowerCase();
  if (conn.includes("not linked")) return true;
  return false;
}

function collectSystemBlockers(health = lastHealthSnapshot) {
  const blockers = [];
  if (state.publicConfig?.platform_live_trading_kill_switch) {
    blockers.push("Platform kill switch is active — new risk-increasing orders are blocked.");
  }
  if (state.accountMe?.trading_halted) {
    blockers.push("Trading pause is on — clear it in Settings before approving live orders.");
  }
  const auth = safeText(health.authState).toLowerCase();
  if (auth === "disconnected") {
    blockers.push("Schwab auth disconnected — reconnect account and market sessions.");
  } else if (auth === "unverified" && !health.deepPending) {
    blockers.push("Schwab auth unverified — confirm broker API reachability.");
  }
  if (health.deepPending) {
    blockers.push("Deep health probe is still running. Quotes are unverified.");
  } else if (health.quoteOk === false) {
    blockers.push("Quote feed degraded — data quality may fail closed.");
  }
  if (!health.deepPending && typeof health.errRate === "number" && health.errRate >= 3.0) {
    blockers.push(`API error rate elevated (${health.errRate.toFixed(1)}%).`);
  }
  if (health.deepReachable === false) {
    blockers.push("Deep health probe unreachable.");
  }
  if (state.lastScanAt && safeNum(state.lastScanDiagnostics?.scan_blocked, 0) > 0) {
    const rawReason = state.lastScanDiagnostics?.scan_blocked_reason || "regime gate";
    const reason = String(rawReason).replace(/[_-]+/g, " ");
    blockers.push(`Last scan blocked: ${reason}. New entries stay blocked until the regime gate clears.`);
  }
  const scanDq = safeText(state.lastScanDiagnostics?.data_quality || "").toLowerCase();
  const scanBlocker = state.lastScanAt ? scanQualityBlocker(state.lastScanDiagnostics) : "";
  if (scanBlocker && ["stale", "conflict", "degraded"].includes(scanDq)) {
    blockers.push(scanBlocker);
  } else if (state.lastScanAt && ["stale", "conflict"].includes(scanDq)) {
    blockers.push(`Last scan data is ${scanDq} — do not stage new risk until the feed recovers.`);
  } else if (state.lastScanAt && scanDq === "degraded") {
    blockers.push("Last scan data quality is degraded.");
  }
  try {
    const top = getTopPriorityItem();
    if (top && top.severity === "error" && blockers.length < 4) {
      const msg = safeText(top.message || top.title);
      const looksLikeTimingKey = /_ms$|scan_stage_/i.test(msg);
      if (msg && !looksLikeTimingKey && !blockers.some((b) => b.includes(msg.slice(0, 24)))) {
        blockers.push(msg);
      }
    }
  } catch {
    /* priority feed may not be initialized yet during first paint */
  }
  return blockers;
}

const LANDING_TONE_RANK = { blocked: 0, attention: 1, neutral: 2, healthy: 3 };

function landingChipTone(chip) {
  return ["healthy", "attention", "blocked", "neutral"].includes(chip?.tone) ? chip.tone : "neutral";
}

function renderLandingChips(chips) {
  const host = document.getElementById("screenContextChips");
  if (!host) return;
  const list = Array.isArray(chips) ? chips.filter((c) => c && c.label).slice(0, 3) : [];
  if (!list.length) {
    host.innerHTML = "";
    return;
  }
  let primaryIdx = 0;
  let best = 99;
  list.forEach((chip, idx) => {
    const rank = LANDING_TONE_RANK[landingChipTone(chip)] ?? 2;
    if (rank < best) {
      best = rank;
      primaryIdx = idx;
    }
  });
  const primary = list[primaryIdx];
  const tone = landingChipTone(primary);
  const title = safeText(primary.title || "");
  const titleAttr = title ? ` title="${escapeHtml(title)}"` : "";
  const rest = list.filter((_, idx) => idx !== primaryIdx);
  const hintLabels = rest.map((chip) => safeText(chip.label)).filter(Boolean).join(" · ");
  const hintDetail = rest.map((chip) => safeText(chip.title)).filter(Boolean).join(" ");
  const freshness = hintLabels
    ? `<p class="tab-landing-freshness">${escapeHtml(hintLabels)}${
        hintDetail ? `<span class="visually-hidden"> ${escapeHtml(hintDetail)}</span>` : ""
      }</p>`
    : "";
  const needsRetry = list.some((chip) => chip.retry);
  const retryBtn = needsRetry
    ? `<button type="button" id="todayBootRetry" class="btn small secondary">Retry</button>`
    : "";
  const primaryFresh = primary.freshness ? ` data-freshness="${escapeHtml(primary.freshness)}"` : "";
  const restFresh = rest.find((chip) => chip.freshness)?.freshness;
  const restHtml = restFresh
    ? freshness.replace('class="tab-landing-freshness"', `class="tab-landing-freshness" data-freshness="${escapeHtml(restFresh)}"`)
    : freshness;
  const primaryDetail = title && title !== "—" ? `<span class="visually-hidden"> ${escapeHtml(title)}</span>` : "";
  host.innerHTML = `<span class="tab-landing-chip tab-landing-chip--${tone}"${titleAttr}${primaryFresh}><span class="tab-landing-chip-dot" aria-hidden="true"></span>${escapeHtml(primary.label)}${primaryDetail}</span>${restHtml}${retryBtn}`;
  document.getElementById("todayBootRetry")?.addEventListener("click", () => {
    void retryTodayBoot();
  });
}

function resolveLandingFrameState(mode) {
  const cfg = SCREEN_CONTEXT[mode] || SCREEN_CONTEXT.operations;
  const pending =
    state.lastPendingCount === null || state.lastPendingCount === undefined
      ? null
      : Number(state.lastPendingCount) || 0;
  return resolveLandingTrust(mode, {
    cfg,
    pending,
    pendingError: state.lastPendingError,
    queuePhase: todayBoot.queuePhase,
    scanPhase: todayBoot.scanPhase,
    scanError: todayBoot.scanError,
    scanRunning: Boolean(localScanPollActive),
    connectionPhase: todayBoot.connectionPhase,
    lastScanAt: state.lastScanAt,
    lastScanDiagnostics: state.lastScanDiagnostics,
    health: lastHealthSnapshot,
    portfolio: state.lastPortfolioData,
    portfolioSource: getPortfolioSource(),
    lastPortfolioAt: state.lastPortfolioAt,
    quickCheckTicker: state.lastQuickCheckTicker,
    quickCheckQuality: state.lastQuickCheckQuality,
    intel: {
      at: state.lastIntelAt,
      notes: state.lastIntelNotes,
      summary: state.lastIntelSummary,
      error: state.lastIntelError,
      cacheAgeSec: state.lastIntelCacheAgeSec,
      cacheHit: state.lastIntelCacheHit,
      positions: state.lastIntelSummary?.positions,
    },
    blockers: mode === "diagnostics" ? collectSystemBlockers() : [],
    backtestRunning: state.backtestQueueBusy ? 1 : 0,
    backtestQueued: 0,
  });
}

function refreshLandingFrameState(mode = currentScreenMode) {
  try {
    const resolved = resolveLandingFrameState(mode);
    const subtitleEl = document.getElementById("screenContextSubtitle");
    const ctaEl = document.getElementById("screenContextCta");
    const altCtaEl = document.getElementById("screenContextAltCta");
    const altCta2El = document.getElementById("screenContextAltCta2");
    if (subtitleEl) subtitleEl.textContent = resolved.subtitle || "";
    if (ctaEl) {
      const show = Boolean(resolved.ctaLabel);
      ctaEl.textContent = resolved.ctaLabel || "";
      ctaEl.setAttribute("href", resolved.ctaHref || "#");
      applyLaneJumpAttr(ctaEl, resolved.ctaHref);
      ctaEl.classList.toggle("hidden", !show);
      ctaEl.hidden = !show;
    }
    if (altCtaEl) {
      altCtaEl.textContent = resolved.altCtaLabel;
      altCtaEl.setAttribute("href", resolved.altCtaHref);
      applyLaneJumpAttr(altCtaEl, resolved.altCtaHref);
      altCtaEl.classList.toggle("hidden", !resolved.altCtaLabel);
    }
    if (altCta2El) {
      const show = Boolean(resolved.altCta2Label);
      altCta2El.textContent = resolved.altCta2Label || "";
      altCta2El.setAttribute("href", resolved.altCta2Href || "#");
      applyLaneJumpAttr(altCta2El, resolved.altCta2Href);
      altCta2El.classList.toggle("hidden", !show);
      altCta2El.hidden = !show;
    }
    renderLandingChips(resolved.chips);
  } catch (err) {
    console.warn("refreshLandingFrameState failed", err);
  }
}

function renderScreenContext(mode) {
  const cfg = SCREEN_CONTEXT[mode] || SCREEN_CONTEXT.operations;
  const titleEl = document.getElementById("screenContextTitle");
  const textEl = document.getElementById("screenContextText");
  const hintEl = document.getElementById("screenContextHint");
  if (titleEl) titleEl.textContent = cfg.title;
  if (textEl) textEl.textContent = cfg.text;
  if (hintEl) hintEl.textContent = "Press Ctrl/Cmd + 1 Today, 2 Research, 3 Intel, 4 System, 5 Backtest, 6 Ticker.";
  refreshLandingFrameState(mode);
}

function maybePrimeScreenData(mode) {
  const controller = screenControllers[mode];
  if (controller) controller.prime();
  // Settings sections are re-homed on the System screen; prime them together.
  if (mode === "diagnostics") screenControllers.settings?.prime();
}

function maybeShowScreenNudge(mode) {
  if (!mode || mode === "operations") return;
  const key = `${SCREEN_NUDGE_KEY_PREFIX}${mode}`;
  try {
    if (localStorage.getItem(key)) return;
    localStorage.setItem(key, "1");
  } catch {
    return;
  }
  const cfg = SCREEN_CONTEXT[mode] || SCREEN_CONTEXT.operations;
  const nudgeMap = {
    research: "Use Portfolio to triage the book, then Quick check for one ticker.",
    backtest: "Read the latest result first, then queue another run if you need more evidence.",
    intel: "Conviction, volatility, and options tables for your open positions — hit Refresh to recompute.",
    diagnostics: "Validate reliability, troubleshoot blockers, and manage connectivity + account settings here.",
    ticker: "Search a ticker in the nav or on this page. Each stream loads on its own and fails closed.",
    cockpit: "Click any opportunity row for the decision card and order-intent preview.",
  };
  const hint = nudgeMap[mode] || "Use the context actions to jump into this screen.";
  showToast(`${cfg.title}: ${hint}`, "info", 2800);
}

let lastTrackedScreen = null;

function applyScreenMode(mode, { updateUrl = false, resetHash = false } = {}) {
  const m = normalizeScreenMode(mode);
  if (m !== lastTrackedScreen) {
    trackUiEvent("screen_view", { screen: m, initial: lastTrackedScreen === null });
    lastTrackedScreen = m;
  }
  currentScreenMode = m;
  document.body.classList.add("ui-screen-switching");
  if (screenSwitchTimer) clearTimeout(screenSwitchTimer);
  screenSwitchTimer = window.setTimeout(() => {
    document.body.classList.remove("ui-screen-switching");
    screenSwitchTimer = null;
  }, 170);
  document.body.classList.remove(
    "ui-screen-operations",
    "ui-screen-research",
    "ui-screen-intel",
    "ui-screen-diagnostics",
    "ui-screen-settings",
    "ui-screen-cockpit",
    "ui-screen-backtest",
    "ui-screen-ticker",
  );
  document.body.classList.add(`ui-screen-${m}`);
  refreshScreenSwitchUi(m);
  refreshSectionNavForScreen(m);
  renderScreenContext(m);
  if (m === "diagnostics") {
    void refreshGovernmentNews();
    void refreshJobHeartbeat();
  }
  maybePrimeScreenData(m);
  maybeShowScreenNudge(m);
  if (m === "research") {
    // Preserve a sub-tab already activated by a ?section= deep link (e.g.
    // section=sec → Quick check Deep) or by the user; default to Portfolio.
    const activeTab = document
      .querySelector("[data-research-tab-btn].active")
      ?.getAttribute("data-research-tab-btn");
    applyResearchTab(activeTab || DEFAULT_RESEARCH_TAB);
    updateResearchSummaryLanding();
  }
  if (m === "backtest") {
    void refreshBacktestHub();
    void refreshOsLibrary();
    void refreshSignalLabRegistry();
  }
  if (m === "diagnostics") {
    updateSystemSummaryLanding();
    refreshSystemAlertBanner();
    // Settings lives on this screen after the merge.
    updateSettingsSummaryLanding();
    scrollToConnectSchwabIfNeeded();
    wireSystemLaneNav();
    applySystemLane(readExplicitSystemLane() || state.systemLane || "ready", { updateUrl: false });
    void refreshDataStreamsHealth();
    void refreshPlatformRefreshStatus();
  }
  if (updateUrl) writeScreenModeToUrl(m, { resetHash });
}

function shouldForceConnectFirst() {
  return Boolean(state.publicConfig?.saas_mode && state.accountMe?.onboarding_required);
}

function applyConnectFirstExperience() {
  const active = shouldForceConnectFirst();
  document.body.classList.toggle("ui-connect-first", active);

  const banner = document.getElementById("connectSchwabBanner");
  if (banner) {
    banner.classList.toggle("hidden", !active);
    banner.setAttribute("aria-hidden", active ? "false" : "true");
  }

  if (isPriorityFeedActive()) {
    if (active) {
      pushPriorityItem({
        key: "connect_schwab_required",
        title: "Connect Schwab first",
        message: "Link your Schwab account before scans and trades will work. You can still browse the app.",
        severity: "warn",
        href: "/?screen=diagnostics#onboardingSection",
        hrefLabel: "Connect",
      });
    } else {
      removePriorityItem("connect_schwab_required");
    }
  }
}

function scrollToConnectSchwabIfNeeded() {
  if (!shouldForceConnectFirst()) return;
  document.getElementById("onboardingSection")?.scrollIntoView({ behavior: "smooth", block: "start" });
}

/**
 * Consume a `?display=simple|standard|pro` deep link (the retired /simple
 * page redirects here). Strips the param via replaceState, mirroring the
 * `?section=` / `?ff=` handling, and returns the mode or "".
 */
function consumeDisplayModeFromUrl() {
  try {
    const u = new URL(window.location.href);
    const raw = safeText(u.searchParams.get("display")).toLowerCase();
    if (!raw) return "";
    u.searchParams.delete("display");
    const q = u.searchParams.toString();
    window.history.replaceState({}, "", `${u.pathname}${q ? `?${q}` : ""}${u.hash || ""}`);
    return ["simple", "standard", "pro"].includes(raw) ? raw : "";
  } catch {
    return "";
  }
}

function applyDisplayMode(mode) {
  const m = ["simple", "standard", "pro"].includes(mode) ? mode : "pro";
  localStorage.setItem(UI_VIEW_MODE_KEY, m);
  document.body.classList.remove("ui-simple", "ui-standard", "ui-pro");
  document.body.classList.add(`ui-${m}`);
  const sel = document.getElementById("displayModeSelect");
  if (sel) sel.value = m;
  const pro = m === "pro";
  const scanDiag = document.getElementById("scanDiagnosticsPanel");
  const secDerived = document.getElementById("secCompareDerivedPanel");
  if (scanDiag && !pro) scanDiag.open = false;
  if (secDerived && !pro) secDerived.open = false;
}

async function runLazyApi(key) {
  if (!key || lazyLoaded[key]) return;
  lazyLoaded[key] = true;
  try {
    if (key === "portfolio") await refreshPortfolio();
    else if (key === "sectors") await refreshSectors();
    else if (key === "themeStage2") await refreshThemeStage2();
    else if (key === "stockPersonality") await refreshStockPersonality();
    else if (key === "movers") await refreshMovers();
    else if (key === "performance") await refreshPerformance();
    else if (key === "backtest") await refreshBacktestRuns();
    else if (key === "onboarding") await refreshOnboarding();
    else if (key === "profiles") {
      await loadProfiles();
    } else if (key === "calibration") {
      await refreshCalibration();
    } else if (key === "shadowScoreboard") {
      await refreshShadowScoreboard();
    } else if (key === "reviewLoop") {
      await refreshReviewLoop();
    }
  } catch (err) {
    console.warn("lazy load failed", key, err);
    lazyLoaded[key] = false;
  }
}

function setupLazySectionLoading() {
  const nodes = document.querySelectorAll("[data-lazy-api]");
  if (!nodes.length) return;
  const io = new IntersectionObserver(
    (entries) => {
      entries.forEach((e) => {
        if (!e.isIntersecting) return;
        // Collapsed disclosures load on first expand (toggle listener below),
        // not on scroll-by — keeps the slim Operations landing cheap.
        if (e.target.tagName === "DETAILS" && !e.target.open) return;
        const k = e.target.getAttribute("data-lazy-api");
        if (k) void runLazyApi(k);
      });
    },
    { rootMargin: "120px 0px", threshold: 0.04 }
  );
  nodes.forEach((n) => {
    io.observe(n);
    if (n.tagName === "DETAILS") {
      n.addEventListener("toggle", () => {
        if (!n.open) return;
        const k = n.getAttribute("data-lazy-api");
        if (k) void runLazyApi(k);
      });
    }
  });
}

function markDeferredDataPlaceholders() {
  const pb = document.getElementById("portfolioBody");
  const firstCell = pb?.querySelector("td");
  if (pb && firstCell && firstCell.textContent === "Loading...") {
    pb.innerHTML = `<tr><td colspan="5" class="muted">Portfolio loads when you scroll here (or use Refresh All).</td></tr>`;
  }
  const pm = document.getElementById("portfolioMeta");
  if (pm && pm.textContent === "Loading...") pm.textContent = "Not loaded yet";
}

function renderLiveTradingSaasPanel() {
  const block = document.getElementById("liveTradingSaasBlock");
  const killBanner = document.getElementById("platformKillSwitchBanner");
  if (killBanner) {
    const freshEl = document.getElementById("platformKillSwitchBannerFresh");
    if (state.publicConfig.platform_live_trading_kill_switch) {
      killBanner.classList.remove("hidden");
      // Mirror into the priority feed (banner stays for regulatory prominence).
      if (isPriorityFeedActive()) {
        pushPriorityItem({
          key: "platform_kill_switch",
          title: "Platform kill switch active",
          message: "New risk-increasing orders are blocked until the host clears the kill switch.",
          severity: "error",
          href: "#platformKillSwitchBanner",
          hrefLabel: "Details",
        });
      }
    } else {
      killBanner.classList.add("hidden");
      if (isPriorityFeedActive()) removePriorityItem("platform_kill_switch");
    }
    // Stamp freshness whenever we re-evaluate, even if hidden — so toggling
    // the banner on/off carries a "verified at" label.
    applyFreshness(freshEl, {
      asOf: new Date().toISOString(),
      source: "/api/public-config",
      surface: "status_details",
      unavailable: "config not loaded",
    });
    refreshSystemAlertBanner();
  }
  if (!block) return;
  const localHint = document.getElementById("settingsGuardrailsLocalHint");
  if (!state.publicConfig.saas_mode) {
    block.classList.add("hidden");
    if (localHint) {
      localHint.classList.remove("hidden");
      localHint.textContent = "Live order toggles appear here when account controls are available.";
    }
    updateSettingsSummaryLanding();
    return;
  }
  if (localHint) localHint.classList.add("hidden");
  block.classList.remove("hidden");
  block.querySelectorAll("input, button").forEach((el) => {
    el.disabled = shouldForceConnectFirst();
  });
  const statusEl = document.getElementById("liveTradingStatus");
  if (statusEl) {
    const on = Boolean(state.accountMe?.live_execution_enabled);
    const halted = Boolean(state.accountMe?.trading_halted);
    let line = on
      ? "Account status: live orders from this app are on."
      : "Account status: live orders from this app are still off.";
    if (halted) line += " Trading pause is on (new approvals blocked).";
    statusEl.textContent = line;
  }
  const haltCb = document.getElementById("tradingHaltedCheckbox");
  if (haltCb && state.accountMe) {
    haltCb.checked = Boolean(state.accountMe.trading_halted);
  }
  updateSettingsSummaryLanding();
}

function billingCallbackUrls() {
  const base = `${window.location.origin}${window.location.pathname}`;
  return {
    success_url: `${base}?billing=checkout_success`,
    cancel_url: `${base}?billing=checkout_cancel`,
  };
}

function renderBillingPanel() {
  const card = document.getElementById("billingSaasBlock");
  if (!card) return;
  card.classList.add("hidden");
  card.setAttribute("aria-hidden", "true");
}

async function beginBillingCheckout() {
  const btn = document.getElementById("billingCheckoutBtn");
  if (btn) btn.disabled = true;
  try {
    const out = await api.post("/api/billing/checkout-session", billingCallbackUrls());
    if (!out.ok) {
      updateActionCenter({ title: "Billing checkout failed", message: out.error, severity: "error" });
      logEvent({ kind: "system", severity: "error", message: `Billing checkout failed: ${out.error}` });
      return;
    }
    const url = safeHttpUrl(out.data?.url || "");
    if (!url) {
      updateActionCenter({ title: "Billing checkout failed", message: "Missing checkout URL.", severity: "error" });
      return;
    }
    await trackProductEvent("billing_checkout_started", { source: "settings_panel" });
    window.location.href = url;
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function openBillingPortal() {
  const btn = document.getElementById("billingPortalBtn");
  if (btn) btn.disabled = true;
  try {
    const out = await api.post("/api/billing/portal-session", {});
    if (!out.ok) {
      updateActionCenter({ title: "Billing portal failed", message: out.error, severity: "error" });
      logEvent({ kind: "system", severity: "error", message: `Billing portal failed: ${out.error}` });
      return;
    }
    const url = safeHttpUrl(out.data?.url || "");
    if (!url) {
      updateActionCenter({ title: "Billing portal failed", message: "Missing portal URL.", severity: "error" });
      return;
    }
    await trackProductEvent("billing_portal_opened", { source: "settings_panel" });
    window.location.href = url;
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function refreshAccountMe() {
  if (!state.publicConfig.saas_mode) {
    state.accountMe = null;
    renderLiveTradingSaasPanel();
    renderBillingPanel();
    applyConnectFirstExperience();
    return;
  }
  const token = await getApiAccessToken();
  if (!token) {
    state.accountMe = null;
    renderLiveTradingSaasPanel();
    renderBillingPanel();
    applyConnectFirstExperience();
    return;
  }
  const out = await api.get("/api/me");
  state.accountMe = out.ok ? out.data : null;
  renderLiveTradingSaasPanel();
  renderBillingPanel();
  applyConnectFirstExperience();
}

async function refreshCritical() {
  await Promise.all([refreshStatus(), refreshAccountMe(), refreshPending(), refreshTwoFaStatus()]);
}

function setJobProgress(barId, labelId, fraction, labelText) {
  const bar = document.getElementById(barId);
  const lbl = labelId ? document.getElementById(labelId) : null;
  const wrap = bar?.closest?.(".job-progress-wrap");
  if (bar && bar.tagName === "PROGRESS") {
    const pct = Math.max(0, Math.min(100, Math.round((fraction || 0) * 100)));
    bar.value = pct;
    if (wrap) wrap.classList.toggle("hidden", pct <= 0 && !labelText);
  }
  if (lbl) lbl.textContent = labelText || "";
}

async function initSupabaseAuth(url, anonKey) {
  let createClient;
  try {
    const mod = await import(SUPABASE_ESM);
    createClient = mod.createClient;
  } catch (err) {
    console.warn("Supabase client SDK failed to load", err);
    logEvent({
      kind: "system",
      severity: "warn",
      message: "Could not load Supabase from CDN; use manual JWT below.",
    });
    markAuthReady();
    return;
  }

  const sb = createClient(url, anonKey, {
    auth: {
      autoRefreshToken: true,
      persistSession: true,
      detectSessionInUrl: true,
    },
  });
  setSupabaseClient(sb);

  const {
    data: { session },
  } = await sb.auth.getSession();
  persistApiJwtFromSession(session);
  if (session?.access_token) {
    await createCookieAuthSession(session.access_token);
  }
  updateSupabaseAuthUI(session);

  sb.auth.onAuthStateChange(async (_event, nextSession) => {
    persistApiJwtFromSession(nextSession);
    if (nextSession?.access_token) {
      await createCookieAuthSession(nextSession.access_token);
    }
    updateSupabaseAuthUI(nextSession);
    if (nextSession?.access_token) scheduleRetainedSessionTracking();
    void refreshAccountMe();
    void loadProfiles();
    void refreshOnboarding();
    void refreshAuthDebugPanel();
  });

  const verifyBtn = document.getElementById("supabaseVerifyBtn");
  if (verifyBtn) {
    // Shared cooldown keeps the topbar and onboarding inline buttons in sync.
    attachVerifyCooldownButton(verifyBtn, { label: authActionLabel });
  }
  verifyBtn?.addEventListener("click", async () => {
    const email = document.getElementById("supabaseEmail")?.value?.trim() || "";
    const result = await requestVerificationEmail({
      supabase: sb,
      email,
      redirectTo: `${window.location.origin}/login`,
      verified: hasVerifiedEmailOnce(),
    });
    logEvent({
      kind: "system",
      severity: result.ok ? "info" : "warn",
      message: result.message,
    });
    if (result.ok) {
      void trackFunnelMilestoneOnce(FUNNEL_EVENTS.SIGNUP, {
        source: "supabase_email_verification",
      });
    }
  });

  document.getElementById("supabaseSignOutBtn")?.addEventListener("click", async () => {
    await sb.auth.signOut();
    clearStoredApiJwt();
    await clearCookieAuthSession();
    const inp = document.getElementById("jwtInput");
    if (inp) inp.value = "";
    logEvent({ kind: "system", severity: "info", message: "Signed out." });
  });

  markAuthReady();
}

function formatStrategySummary(summary = null) {
  if (!summary || typeof summary !== "object") return "";
  const dominant = formatStrategyLabel(summary.dominant_live_strategy || "", state.scanCatalog);
  const total = safeNum(summary.total_ranked, 0);
  const count = safeNum(summary.dominant_count, 0);
  if (!dominant || dominant === "—" || total <= 0 || count <= 0) return "";
  return ` Dominant strategy: ${dominant} (${count}/${total}).`;
}

function updateTopStrategyChip(summary = null) {
  const el = document.getElementById("scanTopStrategy");
  if (!el) return;
  const dominant = formatStrategyLabel(summary?.dominant_live_strategy || "—", state.scanCatalog);
  const total = safeNum(summary?.total_ranked, 0);
  const count = safeNum(summary?.dominant_count, 0);
  if (dominant === "—" || total <= 0 || count <= 0) {
    el.textContent = "Top Strategy: --";
    return;
  }
  el.textContent = `Top Strategy: ${dominant} (${count}/${total})`;
}

function formatRelativeScanTime(iso) {
  if (!iso) return "—";
  const ts = new Date(iso).getTime();
  if (!Number.isFinite(ts)) return "—";
  const mins = Math.max(0, Math.round((Date.now() - ts) / 60000));
  if (mins < 1) return "Just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 48) return `${hrs}h ago`;
  return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function updateTodaySummaryLanding() {
  const sigEl = document.getElementById("todaySummarySignals");
  const sigHint = document.getElementById("todaySummarySignalsHint");
  const pendEl = document.getElementById("todaySummaryPending");
  const pendHint = document.getElementById("todaySummaryPendingHint");
  const scanEl = document.getElementById("todaySummaryScan");
  const scanHint = document.getElementById("todaySummaryScanHint");

  if (sigEl) {
    if (state.lastScanAt) {
      clearUnavailable(sigEl);
      const kept = Array.isArray(state.latestSignals) ? state.latestSignals.length : 0;
      const tradeable = Array.isArray(state.latestSignals)
        ? state.latestSignals.filter((row) => isScanSignalStageable(row)).length
        : 0;
      sigEl.textContent = formatCount(tradeable);
      if (sigHint) {
        const dq = safeText(state.lastScanDiagnostics?.data_quality || "").toLowerCase();
        const countBit = kept === 0 ? "zero candidates" : `${tradeable} tradeable · ${kept} kept`;
        sigHint.textContent = dq ? `${countBit} · data ${dq}` : countBit;
      }
    } else {
      markUnavailable(sigEl, "no scan run this session");
      if (sigHint) sigHint.textContent = "no scan yet";
    }
  }

  if (pendEl) {
    if (state.lastPendingCount === null || state.lastPendingCount === undefined) {
      markUnavailable(pendEl, state.lastPendingError || "pending queue not loaded");
      if (pendHint) {
        pendHint.textContent = state.lastPendingError
          ? "queue unavailable — press Refresh"
          : "loading queue";
      }
    } else {
      clearUnavailable(pendEl);
      pendEl.textContent = formatCount(state.lastPendingCount);
      if (pendHint) {
        pendHint.textContent =
          state.lastPendingCount === 0 ? "nothing staged" : "needs approval on Today";
      }
    }
  }

  if (scanEl) {
    if (state.lastScanAt) {
      clearUnavailable(scanEl);
      scanEl.textContent = formatRelativeScanTime(state.lastScanAt);
      if (scanHint) scanHint.textContent = "most recent scan";
    } else {
      markUnavailable(scanEl, "no scan yet");
      if (scanHint) scanHint.textContent = "run scan to begin";
    }
  }
  updateWorkflowKanban();
  updateMorningNote();
}

function firstRenderedScanRow() {
  const ticker = safeText(
    document.querySelector("#scanTableBody tr[data-scan-ticker]")?.getAttribute("data-scan-ticker") || "",
  )
    .trim()
    .toUpperCase();
  if (!ticker) return null;
  const pools = [...(state.latestShortlistSignals || []), ...(state.latestSignals || [])];
  const raw = pools.find(
    (sig) => safeText(sig?.ticker || sig?.symbol || "").trim().toUpperCase() === ticker,
  );
  return raw ? normalizeScanSignal(raw) : { ticker };
}

function paintScanBootState(surface) {
  const host = document.getElementById("scanBootState");
  const emptyRow = document.querySelector("#scanTableBody .scan-row--empty td");
  if (host) {
    const show = surface.phase !== "success";
    host.classList.toggle("hidden", !show);
    host.hidden = !show;
    host.setAttribute("data-state", surface.phase === "loading" ? "loading" : surface.phase);
    host.setAttribute("data-resolved", surface.phase === "loading" ? "false" : "true");
    const headline = host.querySelector(".operator-alert__headline");
    const detail = host.querySelector(".operator-alert__detail");
    if (headline) headline.textContent = surface.headline;
    if (detail) detail.textContent = surface.detail;
    let retry = host.querySelector("[data-scan-boot-retry]");
    if (surface.retry) {
      if (!retry) {
        retry = document.createElement("button");
        retry.type = "button";
        retry.className = "btn small secondary";
        retry.setAttribute("data-scan-boot-retry", "true");
        retry.textContent = "Retry";
        retry.addEventListener("click", () => {
          void retryTodayBoot();
        });
        host.appendChild(retry);
      }
      retry.hidden = false;
    } else if (retry) {
      retry.hidden = true;
    }
  }
  if (emptyRow && surface.tableMessage) emptyRow.textContent = surface.tableMessage;
}

function scanCompletionNotice(payload, count) {
  const diag = payload?.diagnostics_summary || payload?.diagnostics || payload || {};
  const n = Number(count);
  const found = Number.isFinite(n) ? n : 0;
  if (safeNum(diag.scan_blocked, 0) > 0) {
    return {
      title: "Scan blocked",
      message: diagnosticsHeadline(diag) || "The scan was blocked before it finished.",
      severity: "warn",
      toast: "Scan blocked. This is not a verified empty book.",
    };
  }
  const dq = safeText(diag.data_quality || "").trim().toLowerCase();
  if (found <= 0 && ["stale", "fail", "failed", "missing", "error", "conflict"].includes(dq)) {
    return {
      title: "Scan finished with insufficient data",
      message: `Data quality is ${dq}. Zero signals is not a verified empty book.`,
      severity: "warn",
      toast: `Scan finished with insufficient data (${dq}).`,
    };
  }
  if (found <= 0) {
    return {
      title: "Scan finished with no qualified names",
      message: "The scan completed and kept nothing.",
      severity: "info",
      toast: "Scan finished with no qualified names.",
    };
  }
  return {
    title: "Scan Complete",
    message: `Found ${found} signal(s). Review queue candidates in Scan Results.`,
    severity: "success",
    toast: `Scan complete: ${found} signal(s) found`,
  };
}

function paintDeskChrome() {
  const market = document.getElementById("deskMarketStatus");
  const health = document.getElementById("deskHealthStatus");
  if (market) {
    const connected = safeText(lastHealthSnapshot.authState).toLowerCase() === "connected";
    market.dataset.state = connected ? "ok" : lastHealthSnapshot.authState === "unknown" ? "unknown" : "warn";
    market.textContent = connected ? "Broker linked" : lastHealthSnapshot.authState === "unknown" ? "Market —" : "Broker offline";
  }
  if (health) {
    const pending =
      lastHealthSnapshot.deepPending ||
      (lastHealthSnapshot.deepReachable == null && !lastHealthSnapshot.probeFailed);
    const warnings = systemHealthWarnings(lastHealthSnapshot);
    health.dataset.state = pending ? "unknown" : warnings.length ? "bad" : "ok";
    health.textContent = pending
      ? "Health checking"
      : warnings.length
        ? "Health degraded"
        : "Health checked";
    if (!pending && warnings.length) health.title = warnings.join(" ");
    else health.removeAttribute("title");
  }
}

function paintTodayBoot() {
  const scanDiag = state.lastScanDiagnostics && typeof state.lastScanDiagnostics === "object"
    ? state.lastScanDiagnostics
    : {};
  const surface = scanSurface({
    phase: todayBoot.scanPhase,
    scanAt: state.lastScanAt || "",
    rowCount: Array.isArray(state.latestSignals) ? state.latestSignals.length : 0,
    error: todayBoot.scanError,
    running: localScanPollActive,
    blocked: safeNum(scanDiag.scan_blocked, 0) > 0,
    blockedReason: safeText(scanDiag.scan_blocked_reason || ""),
    dataQuality: safeText(scanDiag.data_quality || ""),
    diagnostics: scanDiag,
    incomplete: Boolean(
      scanDiag.scan_incomplete ||
        scanDiag.incomplete ||
        safeNum(scanDiag.scan_partial, 0) > 0,
    ),
  });
  paintScanBootState(surface);
  paintDeskChrome();
  const note = document.getElementById("morningNote");
  if (note) note.setAttribute("data-resolved", todayBoot.connectionPhase === "checking" ? "false" : "true");
  const chips = document.getElementById("screenContextChips");
  if (chips) {
    const pending =
      todayBoot.connectionPhase === "checking" ||
      todayBoot.queuePhase === "checking" ||
      todayBoot.scanPhase === "checking";
    chips.setAttribute("data-resolved", pending ? "false" : "true");
  }
  updateMorningNote();
  refreshLandingFrameState();
  const pending =
    todayBoot.connectionPhase === "checking" ||
    todayBoot.queuePhase === "checking" ||
    todayBoot.scanPhase === "checking";
  if (!pending && !todayBoot.sidePanelsReleased) {
    todayBoot.sidePanelsReleased = true;
    window.__todayBootSettled = true;
    window.dispatchEvent(new Event("today_boot_settled"));
  }
}

function armTodayBootWatchdog() {
  const generation = ++todayBoot.generation;
  const startedAt = todayBoot.startedAt;
  window.setTimeout(() => {
    if (generation !== todayBoot.generation) return;
    if (!bootDeadlineReached(startedAt, Date.now())) return;
    let changed = false;
    if (todayBoot.connectionPhase === "checking") {
      todayBoot.connectionPhase = "timed_out";
      changed = true;
    }
    if (todayBoot.queuePhase === "checking") {
      todayBoot.queuePhase = "timed_out";
      changed = true;
    }
    if (todayBoot.scanPhase === "checking") {
      todayBoot.scanPhase = "timed_out";
      changed = true;
    }
    if (changed) paintTodayBoot();
  }, TODAY_BOOT_TIMEOUT_MS);
}

function retryTodayBoot() {
  todayBoot.startedAt = Date.now();
  todayBoot.connectionPhase = "checking";
  todayBoot.queuePhase = "checking";
  todayBoot.scanPhase = "checking";
  todayBoot.scanError = "";
  todayBoot.signedOut = false;
  todayBoot.sidePanelsReleased = false;
  window.__todayBootSettled = false;
  state.lastPendingError = "";
  lastHealthSnapshot = {
    ...lastHealthSnapshot,
    authState: "unknown",
    quoteOk: null,
    errRate: null,
    deepReachable: null,
    probeFailed: false,
    probeError: "",
    deepPending: false,
  };
  healthDeepPendingTries = 0;
  paintTodayBoot();
  armTodayBootWatchdog();
  const tokenPromise = getApiAccessToken();
  return Promise.resolve(tokenPromise).then((token) => {
    if (token || state.config?.auth_mode !== "supabase") return refreshAll();
    todayBoot.signedOut = true;
    todayBoot.connectionPhase = "error";
    todayBoot.queuePhase = "error";
    todayBoot.scanPhase = "ready";
    lastHealthSnapshot = {
      ...lastHealthSnapshot,
      probeFailed: true,
      probeError: "Sign in to check connection status.",
    };
    state.lastPendingError = "Sign in to load the approval queue.";
    paintTodayBoot();
    return null;
  });
}

function settleTodayBootSignedOut() {
  todayBoot.signedOut = true;
  todayBoot.connectionPhase = "error";
  todayBoot.queuePhase = "error";
  todayBoot.scanPhase = "ready";
  todayBoot.scanError = "";
  lastHealthSnapshot = {
    ...lastHealthSnapshot,
    probeFailed: true,
    probeError: "Sign in to check connection status.",
  };
  state.lastPendingError = "Sign in to load the approval queue.";
  paintTodayBoot();
}

function updateMorningNote() {
  const allowEl = document.getElementById("morningNoteAllow");
  const nameEl = document.getElementById("morningNoteName");
  const riskEl = document.getElementById("morningNoteRisk");
  if (!allowEl || !nameEl || !riskEl) return;
  const row = firstRenderedScanRow();
  const auth = safeText(lastHealthSnapshot.authState).toLowerCase();
  const statusChecked = todayBoot.connectionPhase === "ready";
  const copy = morningNoteCopy({
    statusChecked,
    statusTimedOut: todayBoot.connectionPhase === "timed_out",
    statusFailed: todayBoot.connectionPhase === "error" && !todayBoot.signedOut,
    signedOut: todayBoot.signedOut,
    killSwitch: Boolean(
      state.publicConfig?.platform_live_trading_kill_switch || state.accountMe?.trading_halted,
    ),
    schwabDisconnected: shouldForceConnectFirst() || auth === "disconnected" || auth === "unverified",
    scanBlocked: safeNum(state.lastScanDiagnostics?.scan_blocked, 0) > 0,
    scanRunning: Boolean(localScanPollActive),
    row,
    strategyLabel: row
      ? formatStrategyLabel(row?.strategy_attribution?.top_live || "", state.scanCatalog)
      : "",
  });
  allowEl.textContent = copy.allow;
  nameEl.textContent = copy.name;
  riskEl.textContent = copy.risk;
  allowEl.setAttribute("data-resolved", todayBoot.connectionPhase === "checking" ? "false" : "true");
}

function setScanStatusLoading(title, detail) {
  setOperationsStatusStrip("scanStatusStrip", "loading", title, detail);
  syncScanSectionState("loading");
  updateWorkflowKanban({ forceState: "loading", title: "Scan running.", detail });
}

function setScanStatusError(title, detail) {
  setOperationsStatusStrip("scanStatusStrip", "error", title, detail);
  syncScanSectionState("error");
  updateWorkflowKanban();
}

function updateHeroInfographic() {
  const sigEl = document.getElementById("heroKpiSignals");
  const sigFreshEl = document.getElementById("heroKpiSignalsFresh");
  const pendEl = document.getElementById("heroKpiPending");
  const pendFreshEl = document.getElementById("heroKpiPendingFresh");
  const wlEl = document.getElementById("heroKpiWatchlist");
  const wlFreshEl = document.getElementById("heroKpiWatchlistFresh");

  // Signals: "—" until a scan has actually returned (state.lastScanAt set).
  if (sigEl) {
    if (state.lastScanAt) {
      clearUnavailable(sigEl);
      sigEl.textContent = formatCount(
        Array.isArray(state.latestSignals) ? state.latestSignals.length : 0,
      );
    } else {
      markUnavailable(sigEl, "no scan run this session");
    }
  }
  applyFreshness(sigFreshEl, {
    asOf: state.lastScanAt,
    source: "/api/scan",
    surface: "scan_results",
    unavailable: "no scan yet",
  });

  // Pending: "—" until /api/pending-trades has answered. We piggyback on the
  // dedicated state field rather than scraping #pendingCount text.
  if (pendEl) {
    if (state.lastPendingCount === null || state.lastPendingCount === undefined) {
      markUnavailable(pendEl, "Pending trades not loaded yet");
    } else {
      clearUnavailable(pendEl);
      pendEl.textContent = formatCount(state.lastPendingCount);
    }
  }
  applyFreshness(pendFreshEl, {
    asOf: state.lastPendingAt || null,
    source: "/api/pending-trades",
    surface: "pending_queue",
    unavailable: state.lastPendingError
      ? "queue unavailable"
      : state.lastPendingCount === null || state.lastPendingCount === undefined
        ? "loading queue"
        : state.lastPendingCount > 0
          ? "pending time missing"
          : "no pending trades",
  });

  // Watchlist universe comes from scan diagnostics. Missing size stays unavailable.
  if (wlEl) {
    const n = Number(state.lastWatchlistSize);
    if (!Number.isFinite(n) || n <= 0) {
      markUnavailable(wlEl, "Universe size not reported yet");
    } else {
      clearUnavailable(wlEl);
      wlEl.textContent = formatCount(n);
    }
  }
  applyFreshness(wlFreshEl, {
    asOf: state.lastScanAt,
    source: state.lastScanAt ? "last scan" : "universe size not reported",
    surface: "scan_results",
    unavailable: "scan to populate",
  });
  updateTodaySummaryLanding();
  refreshLandingFrameState();
}

function prefillResearchTicker(ticker, { overwrite = false } = {}) {
  const sym = safeText(ticker || "").trim().toUpperCase();
  if (!sym) return;
  const setTickerValue = (id, force = overwrite) => {
    const el = document.getElementById(id);
    if (el && (force || !el.value.trim())) el.value = sym;
  };
  setTickerValue("tickerInput", true);
  setTickerValue("reportTickerInput", true);
  setTickerValue("secCompareTickerA", true);
  setTickerValue("intelTickerInput", overwrite);
  const btUniverse = document.getElementById("btUniverse");
  const btTickers = document.getElementById("btTickers");
  if (btUniverse && (overwrite || !btTickers?.value.trim())) {
    btUniverse.value = "tickers";
    syncBtUniverseRow();
  }
  if (btTickers && (overwrite || !btTickers.value.trim())) btTickers.value = sym;
  updateResearchSummaryLanding();
}

function openResearchForTicker(ticker) {
  const sym = safeText(ticker || _scanDetailSignal?.ticker || _scanDetailSignal?.symbol || "").trim().toUpperCase();
  if (!sym) return;
  prefillResearchTicker(sym, { overwrite: true });
  applyScreenMode("research", { updateUrl: true });
  applyResearchTab("check");
  document.getElementById("quickCheckSection")?.scrollIntoView({ behavior: "smooth", block: "start" });
  void quickCheck();
}

function openIntelForTicker(ticker) {
  const sym = safeText(ticker || _scanDetailSignal?.ticker || _scanDetailSignal?.symbol || "").trim().toUpperCase();
  if (!sym) return;
  const input = document.getElementById("intelTickerInput");
  if (input) input.value = sym;
  applyScreenMode("intel", { updateUrl: true });
  document.getElementById("positionIntelSection")?.scrollIntoView({ behavior: "smooth", block: "start" });
  window.setTimeout(() => {
    document.getElementById("intelLookupBtn")?.click();
  }, 0);
}

function syncSystemSummaryKpi(summaryId, ribbonId, hintId, hintWhenOk) {
  const summaryEl = document.getElementById(summaryId);
  const ribbonEl = document.getElementById(ribbonId);
  const hintEl = document.getElementById(hintId);
  if (!summaryEl || !ribbonEl) return;
  if (ribbonEl.hasAttribute("data-unavailable")) {
    markUnavailable(summaryEl, ribbonEl.getAttribute("data-unavailable-reason") || "not loaded");
    if (hintEl) hintEl.textContent = "awaiting health check";
    return;
  }
  clearUnavailable(summaryEl);
  summaryEl.textContent = safeText(ribbonEl.textContent || "—");
  if (hintEl) hintEl.textContent = hintWhenOk;
}

function updateSystemSummaryLanding() {
  const statusLine = document.getElementById("systemSummaryStatusLine");
  const ribbonSummary = document.getElementById("healthRibbonSummary");
  const landing = document.getElementById("systemSummaryLanding");
  const verdictEl = document.getElementById("systemZoneVerdict");
  const blockersEl = document.getElementById("systemZoneBlockers");
  const blockers = collectSystemBlockers();
  if (statusLine) {
    const line = safeText(ribbonSummary?.textContent || "").trim();
    if (line && !ribbonSummary?.hasAttribute("data-unavailable")) {
      clearUnavailable(statusLine);
      statusLine.textContent = line;
    } else {
      markUnavailable(statusLine, "awaiting first health check");
    }
  }
  syncSystemSummaryKpi("systemSummaryAuth", "ribbonAuth", "systemSummaryAuthHint", "broker session");
  syncSystemSummaryKpi("systemSummaryQuotes", "ribbonQuotes", "systemSummaryQuotesHint", "live market data");
  syncSystemSummaryKpi(
    "systemSummaryValidation",
    "ribbonValidation",
    "systemSummaryValidationHint",
    "last validation run",
  );
  const jobsEl = document.getElementById("systemSummaryJobs");
  const jobsHint = document.getElementById("systemSummaryJobsHint");
  const blockedEl = document.getElementById("systemSummaryBlocked");
  const blockedHint = document.getElementById("systemSummaryBlockedHint");
  const probeEl = document.getElementById("systemSummaryProbe");
  const probeHint = document.getElementById("systemSummaryProbeHint");
  if (jobsEl) {
    const scanBusy = Boolean(localScanPollActive);
    jobsEl.textContent = scanBusy ? "Scan running" : "Idle";
    clearUnavailable(jobsEl);
    if (jobsHint) jobsHint.textContent = scanBusy ? "interactive scan in flight" : "no scan in flight";
  }
  if (blockedEl) {
    blockedEl.textContent = String(blockers.length);
    blockedEl.dataset.tone = blockers.length ? "bad" : "ok";
    clearUnavailable(blockedEl);
    if (blockedHint) blockedHint.textContent = blockers.length ? "open System blockers" : "none";
  }
  if (probeEl) {
    const pending =
      lastHealthSnapshot.deepPending ||
      (lastHealthSnapshot.deepReachable == null && !lastHealthSnapshot.probeFailed);
    const bad = Boolean(lastHealthSnapshot.probeFailed) || lastHealthSnapshot.deepReachable === false;
    probeEl.textContent = pending ? "Unverified" : bad ? "Failed" : "Checked";
    probeEl.dataset.tone = pending ? "neutral" : bad ? "bad" : "ok";
    if (pending) markUnavailable(probeEl, "deep health not finished");
    else clearUnavailable(probeEl);
    if (probeHint) {
      probeHint.textContent = pending
        ? "first response is not a completed probe"
        : bad
          ? "dependency check failed"
          : "dependency check finished";
    }
  }
  const healthWarnings = lastHealthSnapshot.deepPending ? [] : systemHealthWarnings(lastHealthSnapshot);
  const systemState = blockers.length
    ? "blocked"
    : lastHealthSnapshot.authState === "unknown"
      ? "unknown"
      : healthWarnings.length
        ? "degraded"
        : "healthy";
  if (landing) landing.setAttribute("data-system-state", systemState);
  if (verdictEl) {
    const scanMs = Date.parse(state.lastScanAt || "");
    const scanStale = Number.isFinite(scanMs) && Date.now() - scanMs >= 24 * 60 * 60 * 1000;
    let tone = "ok";
    if (blockers.length) {
      verdictEl.textContent = "FIX BLOCKERS";
      tone = "bad";
    } else if (systemState === "unknown") {
      verdictEl.textContent = "CHECKING…";
      tone = "neutral";
    } else if (systemState === "degraded") {
      verdictEl.textContent = "HEALTH DEGRADED";
      tone = "warn";
    } else if (scanStale) {
      verdictEl.textContent = "SCAN STALE";
      tone = "warn";
    } else {
      verdictEl.textContent = "TRADE READY";
      tone = "ok";
    }
    verdictEl.setAttribute("data-tone", tone);
  }
  if (blockersEl) {
    if (!blockers.length && systemState === "unknown") {
      blockersEl.innerHTML = `<li class="system-blocker-item system-blocker-item--clear"><span class="muted">Blockers unverified until health probes finish.</span></li>`;
    } else if (systemState === "degraded") {
      blockersEl.innerHTML = healthWarnings
        .map(
          (w) =>
            `<li class="system-blocker-item"><span class="tab-landing-chip tab-landing-chip--attention"><span class="tab-landing-chip-dot" aria-hidden="true"></span>!</span><span>${escapeHtml(w)}</span></li>`,
        )
        .join("");
    } else if (!blockers.length) {
      blockersEl.innerHTML = `<li class="system-blocker-item system-blocker-item--clear"><span class="muted">No actionable blockers.</span></li>`;
    } else {
      blockersEl.innerHTML = blockers
        .slice(0, 3)
        .map(
          (b, idx) =>
            `<li class="system-blocker-item"><span class="tab-landing-chip tab-landing-chip--blocked"><span class="tab-landing-chip-dot" aria-hidden="true"></span>${idx + 1}</span><span>${escapeHtml(b)}</span></li>`,
        )
        .join("");
    }
  }
  const nextCard = document.getElementById("systemNextDecision");
  const nextTitle = document.getElementById("systemNextDecisionTitle");
  const nextWhy = document.getElementById("systemNextDecisionWhy");
  const nextCta = document.getElementById("systemNextDecisionCta");
  const market = buildMarketDataFix({
    authState: lastHealthSnapshot.authState,
    quoteOk: lastHealthSnapshot.quoteOk,
    quoteHint: lastHealthSnapshot.quoteHint,
    marketTokenOk: lastHealthSnapshot.marketTokenOk,
    diag: state.lastScanDiagnostics,
  });
  const next = buildSystemNextDecision({
    blockers,
    authState: lastHealthSnapshot.authState,
    quoteOk: lastHealthSnapshot.quoteOk,
    systemState,
    healthWarning: healthWarnings[0] || "",
    marketData: market,
  });
  if (nextCard) {
    nextCard.setAttribute("data-decision", next.decision || "hold");
    if (next.marketState) nextCard.setAttribute("data-market", next.marketState);
    else nextCard.removeAttribute("data-market");
  }
  const nextEyebrow = document.getElementById("systemNextDecisionEyebrow");
  if (nextEyebrow) nextEyebrow.textContent = next.eyebrow || "Next decision";
  if (nextTitle) nextTitle.textContent = next.title;
  const nextStatus = document.getElementById("systemNextDecisionStatus");
  if (nextStatus) {
    const status = safeText(next.status || "").trim();
    const showStatus = Boolean(status) && status !== "—";
    nextStatus.textContent = showStatus ? status : "";
    nextStatus.hidden = !showStatus;
  }
  if (nextWhy) nextWhy.textContent = next.why;
  const nextSteps = document.getElementById("systemNextDecisionSteps");
  if (nextSteps) {
    nextSteps.replaceChildren();
    const steps = Array.isArray(next.steps) ? next.steps : [];
    for (const step of steps) {
      const li = document.createElement("li");
      if (typeof step === "string") {
        li.textContent = step;
      } else if (step && typeof step === "object") {
        if (step.text) li.append(document.createTextNode(step.text));
        if (step.command) {
          const code = document.createElement("code");
          code.textContent = step.command;
          li.append(code);
        }
        if (step.tail) li.append(document.createTextNode(step.tail));
      }
      nextSteps.append(li);
    }
    nextSteps.hidden = steps.length === 0;
  }
  if (nextCta) {
    nextCta.textContent = next.ctaLabel;
    nextCta.href = next.ctaHref;
    nextCta.classList.toggle("primary", Boolean(next.ctaPrimary));
    nextCta.classList.toggle("secondary", !next.ctaPrimary);
    if (next.ctaLane) nextCta.setAttribute("data-system-lane-jump", next.ctaLane);
    else nextCta.removeAttribute("data-system-lane-jump");
  }
  if (currentScreenMode === "diagnostics") refreshLandingFrameState("diagnostics");
  updateSettingsSummaryLanding();
}

function hideSystemAlertBanner() {
  const banner = document.getElementById("systemAlertBanner");
  if (!banner) return;
  banner.classList.add("hidden");
  banner.setAttribute("aria-hidden", "true");
}

function showSystemAlertBanner({ title = "", message = "", severity = "warn", href = "", hrefLabel = "" } = {}) {
  const banner = document.getElementById("systemAlertBanner");
  const titleEl = document.getElementById("systemAlertBannerTitle");
  const textEl = document.getElementById("systemAlertBannerText");
  const linkEl = document.getElementById("systemAlertBannerLink");
  if (!banner || !titleEl || !textEl) return;
  const sev = ["error", "warn", "success", "info"].includes(severity) ? severity : "warn";
  banner.classList.remove("hidden");
  banner.setAttribute("aria-hidden", "false");
  banner.classList.remove("info", "success", "warn", "error");
  banner.classList.add(sev);
  titleEl.textContent = safeText(title) || "System alert";
  textEl.textContent = safeText(message);
  if (linkEl) {
    const target = safeHttpUrl(href);
    if (target) {
      linkEl.classList.remove("hidden");
      linkEl.href = target;
      linkEl.textContent = safeText(hrefLabel) || "Open";
    } else {
      linkEl.classList.add("hidden");
    }
  }
}

function refreshSystemAlertBanner(health = lastHealthSnapshot) {
  if (state.publicConfig?.platform_live_trading_kill_switch) {
    showSystemAlertBanner({
      title: "Platform kill switch active",
      message: "New risk-increasing orders are blocked until the host clears the kill switch.",
      severity: "error",
      href: "#platformKillSwitchBanner",
      hrefLabel: "Details",
    });
    return;
  }
  if (state.accountMe?.trading_halted) {
    showSystemAlertBanner({
      title: "Trading pause active",
      message: "New approvals are blocked until trading pause is cleared in Settings.",
      severity: "warn",
      href: "#settingsSummaryGuardrails",
      hrefLabel: "Live order controls",
    });
    return;
  }
  const authState = health.authState;
  if (authState === "disconnected") {
    showSystemAlertBanner({
      title: "Broker authentication blocked",
      message: "Reconnect Schwab account and market sessions before running scans or approving orders.",
      severity: "error",
      href: "#onboardingSection",
      hrefLabel: "Connect Schwab",
    });
    return;
  }
  if (authState === "unverified" && !health.deepPending) {
    showSystemAlertBanner({
      title: "Broker connection unverified",
      message:
        "Schwab tokens are saved but the live API has not confirmed a response yet. Reconnect if this persists.",
      severity: "warn",
      href: "#healthRibbon",
      hrefLabel: "Health tiles",
    });
    return;
  }
  if (health.deepPending) {
    showSystemAlertBanner({
      title: "Health check still running",
      message: "Quote and API tiles stay unverified until the deep probe finishes.",
      severity: "warn",
      href: "#statusDetailsPanel",
      hrefLabel: "Detailed status",
    });
    return;
  }
  if (health.quoteOk === false || (typeof health.errRate === "number" && health.errRate >= 3.0)) {
    showSystemAlertBanner({
      title: "Market data reliability degraded",
      message: "Quote health or API error rate needs attention before trusting execution.",
      severity: "warn",
      href: "#statusDetailsPanel",
      hrefLabel: "Detailed status",
    });
    return;
  }
  const top = getTopPriorityItem();
  if (top && (top.severity === "error" || top.severity === "warn")) {
    showSystemAlertBanner({
      title: top.title,
      message: top.message,
      severity: top.severity,
      href: top.href || "#healthRibbon",
      hrefLabel: top.hrefLabel || "Open",
    });
    return;
  }
  hideSystemAlertBanner();
}

function updateSettingsSummaryLanding() {
  const connEl = document.getElementById("settingsSummaryConnection");
  const connHint = document.getElementById("settingsSummaryConnectionHint");
  const liveEl = document.getElementById("settingsSummaryLive");
  const liveHint = document.getElementById("settingsSummaryLiveHint");
  const guardrails = document.getElementById("settingsSummaryGuardrails");
  const landing = document.getElementById("settingsSummaryLanding");
  const connectPriority = document.getElementById("settingsConnectPriority");
  const leadEl = document.getElementById("settingsSummaryLead");

  if (guardrails) {
    guardrails.classList.toggle("settings-summary-guardrails--blocked", shouldForceConnectFirst());
  }
  const localHint = document.getElementById("settingsGuardrailsLocalHint");
  if (localHint && shouldForceConnectFirst()) {
    localHint.classList.remove("hidden");
    localHint.textContent = "Connect Schwab first — live order controls unlock after your account is linked.";
  } else if (localHint && state.publicConfig?.saas_mode) {
    localHint.classList.add("hidden");
  }

  const onboardingMeta = document.getElementById("onboardingMeta");
  const metaText = safeText(onboardingMeta?.textContent || "").trim();
  let linked = false;
  if (connEl) {
    if (metaText && !/loading/i.test(metaText)) {
      clearUnavailable(connEl);
      linked = /linked|connected|complete|done/i.test(metaText);
      connEl.textContent = linked ? "Linked" : "Not linked";
      if (connHint) {
        connHint.textContent = linked ? "Schwab is connected" : "Start Connect Schwab below";
      }
    } else {
      markUnavailable(connEl, "status not loaded yet");
      if (connHint) connHint.textContent = "open Connect Schwab below";
    }
  }

  if (liveEl) {
    if (state.publicConfig?.saas_mode && state.accountMe) {
      clearUnavailable(liveEl);
      const halted = Boolean(state.accountMe.trading_halted);
      const enabled = Boolean(state.accountMe.live_execution_enabled);
      if (halted) {
        liveEl.textContent = "Paused";
        if (liveHint) liveHint.textContent = "new approvals are blocked";
      } else if (enabled) {
        liveEl.textContent = "On";
        if (liveHint) liveHint.textContent = "live orders can send";
      } else {
        liveEl.textContent = "Off";
        if (liveHint) liveHint.textContent = "paper / review only";
      }
    } else {
      const statusLine = safeText(document.getElementById("liveTradingStatus")?.textContent || "").trim();
      if (statusLine) {
        clearUnavailable(liveEl);
        liveEl.textContent = /pause|halt/i.test(statusLine) ? "Paused" : /live orders.*on/i.test(statusLine) ? "On" : "Off";
        if (liveHint) liveHint.textContent = "see controls below";
      } else {
        markUnavailable(liveEl, "not configured");
        if (liveHint) {
          liveHint.textContent = linked
            ? "approve each trade on this desk"
            : "turn on after Schwab is linked";
        }
      }
    }
  }

  const attention = settingsConnectNeedsAttention() || (Boolean(metaText) && !linked && !/loading/i.test(metaText));
  if (landing) {
    landing.setAttribute("data-settings-state", attention ? "attention" : linked || lastHealthSnapshot.authState === "connected" ? "healthy" : "unknown");
    landing.classList.toggle("settings-summary-landing--attention", attention);
    landing.classList.toggle("settings-summary-landing--healthy", !attention && (linked || lastHealthSnapshot.authState === "connected"));
  }
  if (connectPriority) {
    connectPriority.classList.toggle("hidden", !attention);
  }
  if (guardrails) {
    guardrails.classList.toggle("settings-summary-guardrails--secondary", attention);
  }
  const market = buildMarketDataFix({
    authState: lastHealthSnapshot.authState,
    quoteOk: lastHealthSnapshot.quoteOk,
    quoteHint: lastHealthSnapshot.quoteHint,
    marketTokenOk: lastHealthSnapshot.marketTokenOk,
    diag: state.lastScanDiagnostics,
  });
  if (localHint && !shouldForceConnectFirst() && !state.publicConfig?.saas_mode && metaText && !/loading/i.test(metaText)) {
    localHint.classList.toggle("hidden", linked);
  }
  const guardLead = guardrails?.querySelector(".settings-summary-guardrails-lead");
  if (guardLead && metaText && !/loading/i.test(metaText)) {
    guardLead.textContent = linked
      ? "Schwab is linked. Each trade still needs your approval. On/off toggles show up here for a hosted account."
      : "Nothing sends to your broker until Schwab is linked and you turn live orders on. Each trade still needs your approval.";
  }
  if (leadEl) {
    if (attention) {
      leadEl.textContent = "Needs attention: fix Connect / auth first. Live-order controls stay visible but secondary.";
    } else if (market.state === "down") {
      leadEl.textContent = "Schwab quotes are not live. Press Connect Market Data below. Linking the account does not turn quotes on.";
    } else if (market.state === "fix") {
      leadEl.textContent = "Schwab is linked. The card above is a scan data flag, not a disconnected login.";
    } else {
      leadEl.textContent = "Schwab looks healthy. Live-order controls are the primary action; Connect and account stay secondary.";
    }
  }
  if (currentScreenMode === "settings") refreshLandingFrameState("settings");
}

function updateResearchSummaryLanding() {
  const posEl = document.getElementById("researchSummaryPositions");
  const posHint = document.getElementById("researchSummaryPositionsHint");
  const alertEl = document.getElementById("researchSummaryAlert");
  const alertHint = document.getElementById("researchSummaryAlertHint");
  const bookEl = document.getElementById("researchSummaryBook");
  const bookHint = document.getElementById("researchSummaryBookHint");
  const nextEl = document.getElementById("researchSummaryNext");
  const nextHint = document.getElementById("researchSummaryNextHint");
  const statusStrip = document.getElementById("researchTriageStatus");
  const statusTitle = document.getElementById("researchTriageStatusTitle");
  const statusDetail = document.getElementById("researchTriageStatusDetail");
  const statusPill = statusStrip?.querySelector(".research-status-pill");

  const portfolioBody = document.getElementById("portfolioBody");
  let positionCount = null;
  const pdata = state.lastPortfolioData;
  if (pdata && typeof pdata.positions_count === "number") {
    positionCount = pdata.positions_count;
  } else if (portfolioBody) {
    const rows = [...portfolioBody.querySelectorAll("tr")].filter((tr) => {
      const cell = tr.querySelector("td");
      return (
        cell &&
        !cell.classList.contains("muted") &&
        !/loading|open portfolio|not loaded|scroll here|no open positions/i.test(cell.textContent || "")
      );
    });
    if (rows.length) positionCount = rows.length;
  }

  const valueEl = document.getElementById("researchSummaryValue");
  const valueHint = document.getElementById("researchSummaryValueHint");
  const dayEl = document.getElementById("researchSummaryDayPl");
  const dayHint = document.getElementById("researchSummaryDayPlHint");
  const concEl = document.getElementById("researchSummaryConc");
  const concHint = document.getElementById("researchSummaryConcHint");
  const freshEl = document.getElementById("researchSummaryFresh");
  const freshHint = document.getElementById("researchSummaryFreshHint");
  const markNumber = (value) => (value == null || value === "" ? NaN : Number(value));
  const totalValue = markNumber(pdata?.total_market_value);
  if (valueEl) {
    if (!Number.isFinite(totalValue)) {
      markUnavailable(valueEl, "portfolio not loaded");
    } else {
      clearUnavailable(valueEl);
      valueEl.textContent = formatMoney(totalValue);
    }
    if (valueHint) valueHint.textContent = Number.isFinite(totalValue) ? "broker or manual marks" : "market value";
  }
  let dayPl = markNumber(pdata?.day_pl_total);
  if (!Number.isFinite(dayPl) && Array.isArray(pdata?.positions)) {
    const marks = pdata.positions.map((row) => markNumber(row?.day_pl)).filter((n) => Number.isFinite(n));
    if (marks.length) dayPl = marks.reduce((sum, n) => sum + n, 0);
  }
  if (dayEl) {
    if (!Number.isFinite(dayPl)) {
      markUnavailable(dayEl, "day P/L not in payload");
    } else {
      clearUnavailable(dayEl);
      dayEl.textContent = `${dayPl > 0 ? "+" : ""}${formatMoney(dayPl)}`;
      dayEl.dataset.tone = dayPl > 0 ? "ok" : dayPl < 0 ? "bad" : "neutral";
    }
    if (dayHint) dayHint.textContent = Number.isFinite(dayPl) ? "session mark" : "session mark";
  }
  let topWeight = null;
  if (Array.isArray(pdata?.positions) && Number.isFinite(totalValue) && totalValue > 0) {
    topWeight = pdata.positions.reduce((best, row) => {
      const mv = markNumber(row?.market_value);
      if (!Number.isFinite(mv)) return best;
      return Math.max(best, (mv / totalValue) * 100);
    }, 0);
  }
  if (concEl) {
    if (topWeight == null) {
      markUnavailable(concEl, "weights unavailable");
    } else {
      clearUnavailable(concEl);
      concEl.textContent = `${topWeight.toFixed(1)}%`;
    }
    if (concHint) concHint.textContent = topWeight == null ? "largest weight" : "largest position weight";
  }
  if (freshEl) {
    const asOf = pdata?.provenance?.as_of || null;
    freshEl.textContent = asOf ? "Loaded" : "—";
    if (!asOf) markUnavailable(freshEl, "freshness unknown");
    else clearUnavailable(freshEl);
    applyFreshness(freshHint, {
      asOf,
      source: pdata?.provenance?.source || "/api/portfolio",
      surface: "portfolio",
      unavailable: "open Portfolio",
    });
  }

  if (posEl) {
    if (positionCount === null) {
      markUnavailable(posEl, "portfolio not loaded");
    } else {
      clearUnavailable(posEl);
      posEl.textContent = formatCount(positionCount);
    }
    applyFreshness(posHint, {
      asOf: positionCount === null ? null : state.lastPortfolioAt,
      source: getPortfolioSource() === "manual" ? "manual book" : "/api/portfolio",
      surface: "portfolio",
      unavailable: "open Portfolio",
    });
  }

  const alertCount =
    typeof pdata?.alert_count === "number"
      ? pdata.alert_count
      : Array.isArray(pdata?.alerts)
        ? pdata.alerts.length
        : null;
  if (alertEl) {
    if (positionCount === null) {
      alertEl.textContent = "—";
      if (alertHint) alertHint.textContent = "awaiting portfolio";
    } else if (alertCount == null) {
      alertEl.textContent = "—";
      if (alertHint) alertHint.textContent = "alert feed not loaded";
    } else if (alertCount === 0) {
      alertEl.textContent = "0";
      if (alertHint) alertHint.textContent = "no flags";
    } else {
      alertEl.textContent = formatCount(alertCount);
      if (alertHint) alertHint.textContent = alertCount === 1 ? "flag to review" : "flags to review";
    }
  }

  const bookPnl =
    typeof pdata?.book_mtd_pnl_pct === "number"
      ? pdata.book_mtd_pnl_pct
      : typeof pdata?.mtd_pnl_pct === "number"
        ? pdata.mtd_pnl_pct
        : null;
  if (bookEl) {
    if (bookPnl == null) {
      markUnavailable(bookEl, "book not loaded");
      applyFreshness(bookHint, {
        asOf: null,
        source: "/api/portfolio",
        surface: "portfolio",
        unavailable: "open Book tab",
      });
    } else {
      clearUnavailable(bookEl);
      const sign = bookPnl > 0 ? "+" : "";
      bookEl.textContent = `${sign}${bookPnl.toFixed(1)}%`;
      applyFreshness(bookHint, {
        asOf: state.lastPortfolioAt,
        source: getPortfolioSource() === "manual" ? "manual book" : "/api/portfolio",
        surface: "portfolio",
      });
    }
  }

  if (nextEl) {
    if (positionCount === null) {
      const auth = safeText(lastHealthSnapshot.authState).toLowerCase();
      if (auth === "connected") {
        nextEl.textContent = "Load book";
        if (nextHint) nextHint.textContent = "open Portfolio to fetch positions";
      } else {
        nextEl.textContent = "Connect";
        if (nextHint) nextHint.textContent = "link Schwab or add manual book";
      }
    } else if (alertCount > 0) {
      nextEl.textContent = "Review";
      if (nextHint) nextHint.textContent = "Risk tab · open flags";
    } else if (bookPnl == null) {
      nextEl.textContent = "Book";
      if (nextHint) nextHint.textContent = "load calendar / journal";
    } else {
      nextEl.textContent = "Monitor";
      if (nextHint) nextHint.textContent = "Positions · Risk · Book";
    }
  }

  if (statusStrip && statusTitle && statusDetail) {
    if (positionCount === null) {
      statusStrip.dataset.state = "empty";
      if (statusPill) statusPill.textContent = "Empty";
      statusTitle.textContent = "No portfolio loaded.";
      statusDetail.textContent =
        safeText(lastHealthSnapshot.authState).toLowerCase() === "connected"
          ? "Schwab is connected. Open Portfolio to load positions."
          : "Connect Schwab or add a manual portfolio to unlock Research home.";
    } else if (alertCount > 0 || bookPnl == null) {
      statusStrip.dataset.state = "partial";
      if (statusPill) statusPill.textContent = "Partial";
      statusTitle.textContent = "Portfolio loaded with gaps.";
      statusDetail.textContent = `${formatCount(positionCount)} positions · ${
        alertCount > 0 ? `${formatCount(alertCount)} alert(s)` : "no alerts"
      } · ${bookPnl == null ? "book unavailable" : "book current"}.`;
    } else {
      statusStrip.dataset.state = "ready";
      if (statusPill) statusPill.textContent = "Ready";
      statusTitle.textContent = "Portfolio triage looks healthy.";
      statusDetail.textContent = `${formatCount(positionCount)} positions · no concentration alert · book current.`;
    }
  }
}

function setLoading(textMap = {}) {
  if (textMap.scan) document.getElementById("scanMeta").textContent = textMap.scan;
  if (textMap.portfolio) document.getElementById("portfolioMeta").textContent = textMap.portfolio;
}

const RUNTIME_IDENTITY_RECHECK_MS = 60000;
let _runtimeIdentityWarned = "";
let _runtimeIdentityWatching = false;

function pageRuntimeIdentity() {
  let embedded = {};
  try {
    embedded = JSON.parse(document.getElementById("runtimeIdentity")?.textContent || "{}") || {};
  } catch { /* unrendered template */ }
  const version = String(window.appVersion || embedded.asset_version || "");
  return {
    asset_version: version.startsWith("__") ? "" : version,
    backend_tree: String(embedded.backend_tree || ""),
  };
}

function checkRuntimeIdentity(server) {
  if (!server || typeof server !== "object") return false;
  const page = pageRuntimeIdentity();
  const serverVersion = String(server.asset_version || "");
  const serverTree = String(server.backend_tree || "");
  const versionDiffers = Boolean(page.asset_version && serverVersion && page.asset_version !== serverVersion);
  const treeDiffers = Boolean(page.backend_tree && serverTree && page.backend_tree !== serverTree);
  if (!versionDiffers && !treeDiffers) return false;
  const key = `${serverVersion}|${serverTree}`;
  if (_runtimeIdentityWarned === key) return true;
  _runtimeIdentityWarned = key;
  const shown = versionDiffers
    ? `${page.asset_version} vs server ${serverVersion}`
    : `${page.backend_tree} vs server ${serverTree}`;
  const message = `This tab is running an older dashboard build (${shown}). Reload the page to continue.`;
  logEvent({ kind: "system", severity: "warn", message });
  updateActionCenter({ title: "App version mismatch", message, severity: "warn" });
  showToast(message, "warn", 0);
  return true;
}

async function recheckRuntimeIdentity() {
  if (document.hidden) return;
  const out = await api.get("/api/runtime-contract", { timeoutMs: 10000 });
  if (out?.ok) checkRuntimeIdentity(out.data?.identity);
}

function watchRuntimeIdentity() {
  if (_runtimeIdentityWatching) return;
  _runtimeIdentityWatching = true;
  window.setInterval(() => { void recheckRuntimeIdentity(); }, RUNTIME_IDENTITY_RECHECK_MS);
  document.addEventListener("visibilitychange", () => { void recheckRuntimeIdentity(); });
}

function validateRuntimeContract(publicCfg, runtimeContract) {
  checkRuntimeIdentity(runtimeContract?.identity || publicCfg?.identity);
  const cfgMode = safeText(publicCfg?.runtime_mode || (publicCfg?.saas_mode ? "saas" : "local")).toLowerCase();
  const contractMode = safeText(runtimeContract?.runtime_mode || "").toLowerCase();
  const cfgTransport = safeText(publicCfg?.scan_transport || "").toLowerCase();
  const contractTransport = safeText(runtimeContract?.scan_transport || "").toLowerCase();
  if (!contractMode || !contractTransport) return;
  if (cfgMode !== contractMode || cfgTransport !== contractTransport) {
    const message =
      `Frontend/runtime contract mismatch (${cfgMode}/${cfgTransport} vs ${contractMode}/${contractTransport}). ` +
      "Deploy matching frontend+API revisions before continuing.";
    logEvent({ kind: "system", severity: "error", message });
    updateActionCenter({
      title: "App version mismatch",
      message,
      severity: "error",
    });
  }
}

let _scanDetailChart = null;
let _scanDetailResizeObserver = null;
let _scanDetailSignal = null;
let _scanDetailChartTicker = null;
let _scanDetailOverlayDispose = null;
let _scanDetailChartGen = 0;
let _scanDetailChartInterval = "daily";

function wireScanDetailChartInterval() {
  const bar = document.getElementById("scanDetailChartInterval");
  if (!bar || bar.dataset.wired) return;
  bar.dataset.wired = "1";
  bar.addEventListener("click", (event) => {
    const button = event.target.closest("[data-chart-interval]");
    if (!button || !bar.contains(button)) return;
    const next = button.getAttribute("data-chart-interval") === "weekly" ? "weekly" : "daily";
    if (next === _scanDetailChartInterval) return;
    _scanDetailChartInterval = next;
    bar.querySelectorAll("[data-chart-interval]").forEach((el) => {
      const on = el === button;
      el.classList.toggle("tab-btn-active", on);
      el.setAttribute("aria-pressed", on ? "true" : "false");
    });
    if (_scanDetailChartTicker) void renderScanDetailChart(_scanDetailChartTicker);
  });
}

function syncScanDetailStageButton(signal) {
  const btn = document.getElementById("scanDetailStageBtn");
  const researchBtn = document.getElementById("scanDetailResearchBtn");
  const intelBtn = document.getElementById("scanDetailIntelBtn");
  const sig = normalizeScanSignal(signal || {});
  const ticker = safeText(sig.ticker || sig.symbol || "");
  if (!ticker) {
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Add to approval queue";
      btn.title = "Select a candidate first.";
    }
    if (researchBtn) {
      researchBtn.disabled = true;
      researchBtn.title = "Select a candidate first.";
    }
    if (intelBtn) {
      intelBtn.disabled = true;
      intelBtn.title = "Select a candidate first.";
    }
    const grokBtn = document.getElementById("scanDetailGrokBtn");
    if (grokBtn) {
      grokBtn.disabled = true;
      grokBtn.textContent = "Ask Grok";
      grokBtn.title = "Select a candidate first.";
    }
    return;
  }
  if (researchBtn) {
    researchBtn.disabled = false;
    researchBtn.textContent = `Research ${ticker}`;
    researchBtn.title = `Open ${ticker} in Research quick check.`;
  }
  if (intelBtn) {
    intelBtn.disabled = false;
    intelBtn.textContent = `Intel ${ticker}`;
    intelBtn.title = `Open ${ticker} in Intel conviction tables.`;
  }
  const grokBtn = document.getElementById("scanDetailGrokBtn");
  if (grokBtn) {
    grokBtn.disabled = false;
    grokBtn.textContent = `Ask Grok about ${ticker}`;
    grokBtn.title = "Open Grok review with this setup. Does not stage an order.";
  }
  if (!btn) return;
  const stageable = isScanSignalStageable(sig);
  const holds = stageHoldReasons(sig);
  const clear = clearToQueue(sig);
  btn.disabled = !clear;
  btn.textContent = clear ? `Add ${ticker} to queue` : stageable ? `Do not queue ${ticker}` : `${ticker} is research only`;
  btn.title = clear
    ? "Send to Pending approvals for review — not a live order yet."
    : holds.length
      ? holds.join(". ")
      : "Research sleeve or filtered row — open Research or Intel instead of staging.";
}

function renderScanDetailTrade(row, card = null) {
  const entryEl = document.getElementById("scanDetailTradeEntry");
  const stopEl = document.getElementById("scanDetailTradeStop");
  const sizeEl = document.getElementById("scanDetailTradeSize");
  const tickerEl = document.getElementById("scanDetailTicker");
  if (!entryEl || !stopEl || !sizeEl) return;
  const ticker = safeText(row?.ticker || row?.symbol || "").trim();
  const size = card?.size && typeof card.size === "object" ? card.size : null;
  const lines = tradeHeadlineLines({
    ticker,
    price: row?.price ?? row?.current_price ?? card?.entry_price,
    sma200: row?.sma_200,
    qty: size ? size.qty : null,
    sizeUsd: size ? size.usd : null,
  });
  entryEl.textContent = lines.entry;
  stopEl.textContent = lines.stop;
  sizeEl.textContent = lines.size;
  stopEl.hidden = !lines.stop;
  sizeEl.hidden = !lines.size;
  if (tickerEl) {
    tickerEl.textContent = lines.empty ? "" : ticker.toUpperCase();
    tickerEl.hidden = lines.empty;
  }
  const actions = document.querySelector("#scanDetailPanel .scan-detail-actions");
  if (actions) actions.hidden = lines.empty;
  const advanced = document.getElementById("scanDetailAdvancedStats");
  if (advanced) {
    advanced.hidden = lines.empty;
    if (lines.empty) advanced.open = false;
  }
  const briefCard = document.getElementById("scanDetailBriefCard");
  if (briefCard && lines.empty) briefCard.hidden = true;
}

function renderScanDetailChartMessage(message, detail) {
  const container = document.getElementById("scanDetailChartContainer");
  if (!container) return;
  const body = detail == null
    ? "Price overlays need daily bars in the same units as SMA and stop."
    : detail;
  container.innerHTML = `<div class="operator-alert operator-alert--neutral"><div class="operator-alert__body"><strong class="operator-alert__headline">${htmlText(message || "Chart unavailable.")}</strong><p class="operator-alert__detail">${htmlText(body)}</p></div></div>`;
}

function buildScanBriefNoteText(row, sections) {
  const ticker = safeText(row?.ticker || row?.symbol || "?");
  const lines = [
    `${ticker} decision brief`,
    "",
    `${safeText(sections.verdict || "Watch")}${
      sections.verdictReasons?.length ? ` — ${sections.verdictReasons.map((x) => safeText(x)).join(" ")}` : ""
    }`,
    sections.glanceLine,
    sections.planLine,
    "",
    "Why:",
    ...(sections.why?.length ? sections.why.map((x) => `- ${safeText(x)}`) : ["- No standout catalyst on this row."]),
    "",
    "Risks:",
    ...(sections.visibleRisks?.length
      ? sections.visibleRisks.map((x) => `- ${safeText(x)}`)
      : ["- No hard blockers on this scan row."]),
    "",
    `Setup summary: ${safeText(sections.setupSummary)}`,
    `Expected move window: ${safeText(sections.expectedMoveWindow)}`,
    "",
    "Key risks:",
    ...(sections.keyRisks || []).map((x) => `- ${safeText(x)}`),
    "",
    "Catalyst notes:",
    ...(sections.catalystNotes || []).map((x) => `- ${safeText(x)}`),
    "",
    "Forensic flags:",
    ...(sections.forensicFlags || []).map((x) => `- ${safeText(x)}`),
    "",
    "SEC notes:",
    ...(sections.secNotes || []).map((x) => `- ${safeText(x)}`),
    "",
    "Entry/stop ideas:",
    ...(sections.entryStopIdeas || []).map((x) => `- ${safeText(x)}`),
  ];
  return lines.join("\n");
}

function briefPillClassForScore(score) {
  const n = optionalNum(score);
  if (n === null) return "neutral";
  if (n >= 70) return "good";
  if (n >= 55) return "warn";
  return "bad";
}

function briefPillClassForConfidence(label) {
  const v = safeText(label).toUpperCase();
  if (v === "HIGH") return "good";
  if (v === "MEDIUM" || v === "MED") return "warn";
  if (v === "LOW") return "bad";
  return "neutral";
}

function briefPillClassForPup(pUp) {
  const n = optionalNum(pUp);
  if (n === null) return "neutral";
  if (n >= 0.6) return "good";
  if (n >= 0.52) return "warn";
  return "bad";
}

function summarizeBriefRiskSeverity(items) {
  const rows = Array.isArray(items) ? items.map((x) => safeText(x).toLowerCase()) : [];
  if (!rows.length) return { label: "Risk low", cls: "good" };
  const highRe = /blocked|distress|manipulator|negative surprise|event risk|\bhigh\b|data quality is (degraded|fail|failed|error|stale)/;
  const medRe = /\bmedium\b|\bwatch\b|unknown|low\/unknown|fallback market data/;
  if (rows.some((row) => highRe.test(row)) || rows.length >= 3) return { label: "Risk high", cls: "bad" };
  if (rows.some((row) => medRe.test(row)) || rows.length === 2) return { label: "Risk medium", cls: "warn" };
  return { label: "Risk low", cls: "good" };
}

function briefFactTile(label, value, tone, sub, title) {
  const cls = tone && tone !== "neutral" ? ` decision-gate-tile--${tone}` : "";
  const titleAttr = title ? ` title="${escapeHtml(title)}"` : "";
  const subHtml = sub ? `<small class="decision-gate-sub muted">${escapeHtml(sub)}</small>` : "";
  return `<div class="decision-gate-tile${cls}"${titleAttr}><span class="decision-gate-label">${escapeHtml(label)}</span><strong class="decision-gate-value mono-nums">${escapeHtml(value)}</strong>${subHtml}</div>`;
}

function briefWindowGlance(expected) {
  const text = safeText(expected) || "10 trading days";
  const parts = text.split("·").map((part) => part.trim()).filter(Boolean);
  const head = parts[0] || "10 trading days";
  const value = /^10 trading days$/i.test(head) ? "10 days" : head;
  const sub = parts.find((part) => part !== head && !/^P\(up\)/i.test(part)) || "";
  return { value, sub };
}

function visibleBriefRisks(lines) {
  const material = materialBriefLines(lines);
  const pinned = material.filter((line) => /data quality|fallback market data/i.test(line));
  const rest = material.filter((line) => !pinned.includes(line));
  const shown = [...pinned, ...rest.slice(0, 2)];
  return { shown, hidden: Math.max(0, material.length - shown.length) };
}

function uniqueBriefLines(items) {
  const seen = new Set();
  const out = [];
  for (const raw of Array.isArray(items) ? items : []) {
    const txt = safeText(raw);
    const key = txt.toLowerCase().replace(/\s+/g, " ").trim();
    if (!txt || txt === "—" || seen.has(key)) continue;
    seen.add(key);
    out.push(txt);
  }
  return out;
}

function briefNoteGroup(title, items) {
  const rows = uniqueBriefLines(items);
  if (!rows.length) return "";
  return `<h5 class="scan-brief-note-label">${escapeHtml(title)}</h5><ul>${rows.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>`;
}

function renderScanDetailBrief(row, brief, card = null) {
  const container = document.getElementById("scanDetailBrief");
  if (!container) return;
  const briefCard = document.getElementById("scanDetailBriefCard");
  if (!row) {
    container.innerHTML = "";
    if (briefCard) briefCard.hidden = true;
    return;
  }
  if (briefCard) briefCard.hidden = false;
  const localBrief = buildLocalScanBrief(row);
  const merged = mergeScanBriefs(localBrief, brief);
  const setupSummary = safeText(merged.setup_summary);
  const tradeBrief = merged.trade_brief && typeof merged.trade_brief === "object" ? merged.trade_brief : localBrief.trade_brief;
  const verdict = safeText(merged.verdict || tradeBrief?.verdict || localBrief.verdict || "Watch");
  const verdictReasons = Array.isArray(merged.verdict_reasons) && merged.verdict_reasons.length
    ? merged.verdict_reasons
    : Array.isArray(tradeBrief?.reasons)
      ? tradeBrief.reasons
      : localBrief.verdict_reasons || [];
  const keyRisks = Array.isArray(merged.key_risks) && merged.key_risks.length ? merged.key_risks : localBrief.key_risks;
  const catalystNotes =
    Array.isArray(merged.catalyst_notes) && merged.catalyst_notes.length
      ? merged.catalyst_notes
      : localBrief.catalyst_notes;
  const forensicFlags =
    Array.isArray(merged.forensic_flags) && merged.forensic_flags.length
      ? merged.forensic_flags
      : localBrief.forensic_flags;
  const secNotes = Array.isArray(merged.sec_notes) && merged.sec_notes.length ? merged.sec_notes : localBrief.sec_notes;
  const expectedMoveWindow = safeText(merged.expected_move_window || "10 trading days");
  const entryStopIdeas =
    Array.isArray(merged.entry_stop_ideas) && merged.entry_stop_ideas.length
      ? merged.entry_stop_ideas
      : localBrief.entry_stop_ideas;
  const confidenceLabel = formatConfidenceLabel((row.advisory || {}).confidence_bucket ?? row.confidence_bucket ?? row.advisory_confidence);
  const pUp = getCalibratedPUp(row);
  const score = getCompositeScore(row);
  const materialRisks = materialBriefLines(keyRisks);
  const riskSeverity = summarizeBriefRiskSeverity(materialRisks);
  const riskWord = riskSeverity.label.replace(/^Risk\s+/i, "");
  const riskValue = riskWord ? riskWord.charAt(0).toUpperCase() + riskWord.slice(1) : "—";
  const price = optionalNum(row.price ?? row.current_price);
  const entryValue = price !== null && price > 0 ? formatMoney(price) : "—";
  const strategy = formatStrategyLabel((row.strategy_attribution || {}).top_live || "");
  const windowGlance = briefWindowGlance(expectedMoveWindow);
  const why = glanceLines(catalystNotes, 2);
  const riskView = visibleBriefRisks(keyRisks);
  const scoreText = score === null ? "—" : formatDecimal(score, 1);
  const pupText = pUp === null ? "—" : pct(pUp, 1); // ratio 0–1 from GET /api/scan
  const gradeLabel = (() => {
    const grade = row?.debate_grade;
    if (!grade || grade.qual_abstain || !grade.qual_letter) return "";
    return `Grade ${safeText(grade.qual_letter)}`;
  })();
  const sections = {
    setupSummary,
    verdict,
    verdictReasons,
    tradeBrief,
    keyRisks,
    catalystNotes,
    forensicFlags,
    secNotes,
    expectedMoveWindow,
    entryStopIdeas,
    why,
    visibleRisks: riskView.shown,
    glanceLine: `${verdict} · Score ${scoreText} · Confidence ${confidenceLabel || "—"} · P(up) ${pupText} · ${riskSeverity.label}`,
    planLine: `Entry ${entryValue} · Window ${windowGlance.value}`,
  };
  const noteText = buildScanBriefNoteText(row, sections);
  const whyHtml = why.length
    ? `<p class="scan-brief-why"><span class="scan-brief-kicker">Why</span> ${why
        .map((line) => escapeHtml(String(line).replace(/\.$/, "")))
        .join('<span aria-hidden="true"> · </span>')}</p>`
    : "";
  const riskHtml = riskView.shown.length
    ? `<ul class="scan-brief-risks scan-brief-risks--${riskSeverity.cls}" aria-label="Risks that change the call">${riskView.shown
        .map((line) => `<li>${escapeHtml(line)}</li>`)
        .join("")}${riskView.hidden ? `<li class="muted">+ ${riskView.hidden} more in full notes</li>` : ""}</ul>`
    : `<p class="scan-brief-clear muted">No hard blockers on this row.</p>`;
  const noteCount =
    (Array.isArray(keyRisks) ? keyRisks.length : 0) +
    (Array.isArray(catalystNotes) ? catalystNotes.length : 0) +
    (Array.isArray(forensicFlags) ? forensicFlags.length : 0) +
    (Array.isArray(secNotes) ? secNotes.length : 0) +
    (Array.isArray(entryStopIdeas) ? entryStopIdeas.length : 0);
  container.innerHTML = `
    ${renderStageEvidenceHtml(row)}
    <div class="scan-brief-glance">
      <div class="decision-gate-tiles scan-brief-facts">
        ${briefFactTile(
          "Score",
          scoreText,
          briefPillClassForScore(score),
          gradeLabel || "composite",
          gradeLabel ? "Uncalibrated shadow grade. Does not change rank." : "",
        )}
        ${briefFactTile("Confidence", confidenceLabel || "—", briefPillClassForConfidence(confidenceLabel), strategy && strategy !== "—" ? strategy : "")}
        ${briefFactTile("10-day up", pupText, briefPillClassForPup(pUp), "")}
        ${briefFactTile("Risk", riskValue, riskSeverity.cls, materialRisks.length ? `${materialRisks.length} note${materialRisks.length === 1 ? "" : "s"}` : "none flagged")}
      </div>
      <div class="decision-gate-tiles scan-brief-plan">
        ${briefFactTile("Window", windowGlance.value, "", windowGlance.sub)}
      </div>
    </div>
    ${whyHtml}
    ${riskHtml}
    <div class="scan-brief-provenance">${renderSignalProvenanceChip(row)}</div>
    ${sharadarBriefStripHtml(card?.sharadar)}
    <div class="scan-brief-actions">
      <button id="scanDetailBriefCopyBtn" type="button" class="btn small secondary">Copy brief</button>
      <button id="scanDetailBriefStageNoteBtn" type="button" class="btn small secondary">Use as stage note</button>
    </div>
    <details class="scan-brief-detail scan-brief-rest">
      <summary>Full notes <span class="disclosure-hint muted">${noteCount}</span></summary>
      <div class="scan-brief-trade">
        <p class="scan-brief-verdict"><strong>${escapeHtml(verdict)}</strong>${
          verdictReasons.length ? ` — ${verdictReasons.map((line) => escapeHtml(String(line).replace(/\.$/, ""))).join(". ")}.` : ""
        }</p>
        <h5 class="scan-brief-note-label">Entry and risk rails</h5>
        <ul>
          <li>Entry zone: ${
            price !== null && price > 0
              ? `${escapeHtml(formatMoney(price * 0.995))} – ${escapeHtml(formatMoney(price * 1.005))}`
              : "—"
          }</li>
          <li>Hard stop: ${
            tradeBrief?.hard_stop != null
              ? `${escapeHtml(formatMoney(tradeBrief.hard_stop))} (capped at -12%)`
              : "—"
          }</li>
          ${
            tradeBrief?.technical_wider_than_cap
              ? "<li>Technical support is wider than -12%. Use the capped hard stop, not the wider level.</li>"
              : ""
          }
          <li>${escapeHtml(tradeBrief?.position_cap_note || "Keep this name at or under ~20% of portfolio market value.")}</li>
        </ul>
        ${briefNoteGroup("Red flags and timing", [...(tradeBrief?.timing || []), ...(tradeBrief?.red_flags || [])])}
        ${briefNoteGroup(
          "Catalysts",
          catalystNotes.filter((line) => !/pre-earnings|weak breakout volume|relative volume|earnings in \d/i.test(String(line))),
        )}
        <div id="scanDetailFilingChanges" class="scan-brief-filings">
          <h5 class="scan-brief-note-label">What changed in filings</h5>
          <p class="muted">No filing changes stored.</p>
        </div>
      </div>
      <details class="scan-brief-detail scan-brief-raw">
        <summary>Raw scan fields</summary>
        <p class="scan-brief-setup">${escapeHtml(setupSummary)}</p>
        <div class="scan-brief-sections">
          ${briefNoteGroup("Key risks", keyRisks)}
          ${briefNoteGroup("Catalyst notes", catalystNotes)}
          ${briefNoteGroup("Forensic flags", forensicFlags)}
          ${briefNoteGroup("SEC notes", secNotes)}
          <h5 class="scan-brief-note-label">Expected move window</h5>
          <p>${escapeHtml(expectedMoveWindow)}</p>
          ${briefNoteGroup("Entry and stop", entryStopIdeas)}
        </div>
      </details>
    </details>
  `;
  const copyBtn = document.getElementById("scanDetailBriefCopyBtn");
  copyBtn?.addEventListener("click", async () => {
    const ok = await copyTextToClipboard(noteText);
    if (ok) {
      updateActionCenter({
        title: "Brief copied",
        message: "Decision brief copied to clipboard.",
        severity: "success",
      });
    } else {
      updateActionCenter({
        title: "Copy failed",
        message: "Could not copy brief to clipboard.",
        severity: "warn",
      });
    }
  });
  const stageNoteBtn = document.getElementById("scanDetailBriefStageNoteBtn");
  const isStageable = clearToQueue(row);
  if (stageNoteBtn) {
    stageNoteBtn.disabled = !isStageable;
    stageNoteBtn.title = isStageable
      ? "Open stage dialog with this brief prefilled as note."
      : stageHoldReasons(row).join(". ") || "Only a clear tradeable row can be staged.";
    stageNoteBtn.addEventListener("click", () => {
      if (!isStageable) return;
      openQueueScanDialog(row);
      const noteInput = document.getElementById("queueScanNote");
      if (noteInput) noteInput.value = noteText;
    });
  }
}

async function loadScanDetailBrief(row) {
  const ticker = safeText(row?.ticker || row?.symbol || "").trim();
  if (!row || !ticker) {
    renderScanDetailBrief(null, null);
    syncScanDetailBriefState("empty");
    return;
  }
  const localBrief = buildLocalScanBrief(row);
  syncScanDetailBriefState("loading");
  renderScanDetailTrade(row, null);
  renderScanDetailBrief(row, localBrief);
  const out = await api.get(`/api/decision-card/${encodeURIComponent(ticker)}`);
  const stillSelected = safeText(_scanDetailSignal?.ticker || _scanDetailSignal?.symbol || "").trim().toUpperCase();
  if (stillSelected !== ticker.toUpperCase()) return;
  if (!out.ok) {
    renderScanDetailTrade(row, null);
    renderScanDetailBrief(row, localBrief);
    syncScanDetailBriefState("partial");
    return;
  }
  renderScanDetailTrade(row, out.data);
  renderScanDetailBrief(row, mergeScanBriefs(localBrief, out.data?.brief || null), out.data);
  void refreshScanDetailFilings(ticker);
  syncScanDetailBriefState(clearToQueue(row) ? "success" : "partial");
}

function getScanDetailChartWidth(container) {
  if (!container) return 320;
  const measured = Math.round(container.getBoundingClientRect().width || container.clientWidth || 0);
  const panel = container.closest(".scan-detail-panel");
  const panelWidth = panel ? Math.round(panel.getBoundingClientRect().width || panel.clientWidth || 0) : 0;
  const viewportCap = Math.max(220, Math.round((window.innerWidth || 0) - 96));
  const panelCap = panelWidth > 0 ? Math.max(220, panelWidth - 24) : viewportCap;
  const fallback = Math.min(panelCap, viewportCap);
  const safeMeasured = measured > 0 ? measured : fallback;
  // Clamp against parent panel and viewport so canvas sizing cannot blow out layout.
  return Math.max(220, Math.min(safeMeasured, panelCap, viewportCap));
}

function toScanDetailCandlestickData(candles) {
  if (!Array.isArray(candles)) return [];
  const out = [];
  for (const c of candles) {
    const time = c?.time;
    const open = Number(c?.open);
    const high = Number(c?.high);
    const low = Number(c?.low);
    const close = Number(c?.close);
    if (time == null || time === "") continue;
    if (![open, high, low, close].every((n) => Number.isFinite(n) && n > 0)) continue;
    if (high < low || high < open || high < close || low > open || low > close) continue;
    out.push({ time, open, high, low, close });
  }
  return out;
}

function resizeScanDetailChart(container) {
  if (!_scanDetailChart || !container) return;
  try {
    _scanDetailChart.applyOptions({ width: getScanDetailChartWidth(container) });
  } catch {
    // ignore resize races during teardown
  }
}

async function renderScanDetailChart(ticker) {
  const gen = ++_scanDetailChartGen;
  const container = document.getElementById("scanDetailChartContainer");
  if (!container) return;
  if (_scanDetailResizeObserver) {
    _scanDetailResizeObserver.disconnect();
    _scanDetailResizeObserver = null;
  }
  if (typeof _scanDetailOverlayDispose === "function") {
    try {
      _scanDetailOverlayDispose();
    } catch {
      // ignore overlay cleanup failures
    }
    _scanDetailOverlayDispose = null;
  }
  if (_scanDetailChart) {
    try {
      _scanDetailChart.remove();
    } catch {
      // ignore chart cleanup failures
    }
    _scanDetailChart = null;
  }
  _scanDetailChartTicker = null;
  if (!ticker) {
    container.innerHTML = "";
    return;
  }
  if (typeof LightweightCharts === "undefined") {
    renderScanDetailChartMessage("Chart library unavailable.");
    return;
  }

  container.innerHTML = "";
  const chartHost = document.createElement("div");
  chartHost.className = "scan-detail-chart-canvas";
  container.appendChild(chartHost);
  const loading = document.createElement("div");
  loading.className = "scan-detail-chart-loading muted";
  loading.textContent = "Loading price chart\u2026";
  container.appendChild(loading);
  wireScanDetailChartInterval();
  const interval = _scanDetailChartInterval === "weekly" ? "weekly" : "daily";
  const note = document.getElementById("scanDetailChartNote");
  _scanDetailChartTicker = ticker;
  const out = await api.get(chartRequestPath(ticker, interval));
  if (gen !== _scanDetailChartGen) return;
  loading.remove();
  if (!out.ok) {
    if (note) {
      note.hidden = true;
      note.textContent = "";
    }
    renderScanDetailChartMessage(
      out.user_message || out.error || `Could not load the chart for ${ticker}.`,
      out.hint || "The chart request failed. Retry from the row.",
    );
    return;
  }
  const candles = toScanDetailCandlestickData(out.data?.candles);
  if (!candles.length) {
    if (note) {
      note.hidden = true;
      note.textContent = "";
    }
    renderScanDetailChartMessage(`No chart data available for ${ticker}.`);
    return;
  }

  try {
    const chartTheme = getLightweightChartsProps();
    const chart = LightweightCharts.createChart(chartHost, {
      width: getScanDetailChartWidth(container),
      height: 240,
      layout: chartTheme.layout,
      grid: chartTheme.grid,
      rightPriceScale: chartTheme.rightPriceScale,
      timeScale: { ...chartTheme.timeScale, timeVisible: false },
    });
    const candleSeries = chart.addCandlestickSeries(chartTheme.candlestick);
    candleSeries.setData(candles);
    const weeklyLine = out.data?.interval === "weekly" ? smaLineData(out.data?.candles) : [];
    if (weeklyLine.length && typeof chart.addLineSeries === "function") {
      const smaSeries = chart.addLineSeries({
        color: chartTheme.candlestick.upColor,
        lineWidth: 2,
        priceLineVisible: false,
        lastValueVisible: true,
        title: "10-week SMA",
      });
      smaSeries.setData(weeklyLine);
    }
    if (note) {
      if (out.data?.interval === "weekly") {
        note.hidden = false;
        note.textContent = weeklyLine.length
          ? "10-week SMA. Weekly bars are resampled from daily prices."
          : "Not enough weekly bars for a 10-week SMA.";
      } else {
        note.hidden = true;
        note.textContent = "";
      }
    }
    chart.timeScale().fitContent();
    _scanDetailChart = chart;
    _scanDetailChartTicker = ticker;
    const signal = _scanDetailSignal && safeText(_scanDetailSignal.ticker || _scanDetailSignal.symbol).toUpperCase() === safeText(ticker).toUpperCase()
      ? _scanDetailSignal
      : null;
    if (signal) {
      _scanDetailOverlayDispose = applyScanDetailOverlays(chart, candleSeries, signal, candles);
      const diag = state.lastScanDiagnostics || {};
      renderChartOverlayLegend(container, signal, {
        scanBlocked: safeNum(diag.scan_blocked, 0) > 0,
      });
    }
    _scanDetailResizeObserver = new ResizeObserver(() => {
      if (gen !== _scanDetailChartGen) return;
      resizeScanDetailChart(container);
    });
    _scanDetailResizeObserver.observe(container);
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        if (gen !== _scanDetailChartGen) return;
        resizeScanDetailChart(container);
        try {
          _scanDetailChart?.timeScale().fitContent();
        } catch {
          // ignore
        }
      });
    });
  } catch (err) {
    renderScanDetailChartMessage(
      `Could not draw the chart for ${ticker}.`,
      err?.message || "The chart library rejected the price data.",
    );
  }
}

async function renderScanDetail(sig) {
  const row = normalizeScanSignal(sig || {});
  const ticker = safeText(row.ticker || row.symbol || "");
  if (ticker && ticker !== state.selectedScanTicker) {
    trackUiEvent("candidate_opened", { ticker, source: "scan_table" });
  }
  _scanDetailSignal = ticker ? row : null;
  state.selectedScanTicker = ticker;
  highlightSelectedScanRow(ticker);
  const advisory = row.advisory || {};
  const trust = getRankCellTrust(row);
  const extension = getExtensionPts(row);
  const place = optionalNum(state.scanDisplayRankByTicker?.[ticker.toUpperCase()]);
  const rank = place !== null ? place : trust !== null ? trust : getRankScore(row);
  const fileConfidence = getEquityConfidence(row);
  const fileSummary = getEquityConfidenceSummary(row);
  const score = getCompositeScore(row);
  const conviction = getConvictionScore(row);
  const pUp = getCalibratedPUp(row);
  const confidence = formatConfidenceLabel(advisory.confidence_bucket ?? row.confidence_bucket ?? row.advisory_confidence);
  const strategy = formatStrategyLabel(row?.strategy_attribution?.top_live || "—");
  const reliability = getReliabilityScore(row);
  const reliabilityLabel =
    reliability === null
      ? "—"
      : `${formatDecimal(reliability, 1)}${isReliabilityEstimated(row) ? " (est.)" : ""}`;
  const edge = getEdgeScore(row);
  const execution = getExecutionScore(row);

  const setText = (id, value) => {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
  };
  setText("scanDetailStrategy", ticker ? `Top strategy: ${strategy}` : "Choose a scan row to review chart and scoring context.");
  renderScanDetailTrade(ticker ? row : null, null);
  const missing = ticker ? "Not scored" : "—";
  setText("scanDetailRank", rank === null ? missing : formatDecimal(rank, place !== null || trust !== null ? 0 : 1));
  const rankNote = (() => {
    const ext = extension !== null ? ` 52-week extension is ${extension.toFixed(0)} (lower means less stretched, and the same extension can show on more than one row).` : "";
    const trustRaw = getTrustScoreRaw(row);
    const trustBound = trust !== null && trustRaw !== null && trustRaw - trust >= 0.05;
    const stretch = trust === null
      ? ""
      : trustBound
        ? ` Stretch ${trust.toFixed(0)} is capped from ${trustRaw.toFixed(0)}.`
        : ` Stretch ${trust.toFixed(0)} is how extended the name is. Higher means less extended.`;
    if (place !== null) {
      const basis = listPlaceBasis(row);
      const by = basis.text ? `, by ${basis.text}` : "";
      return `Place ${Math.round(place)} in this list${by}.${stretch}${ext}`;
    }
    if (trust !== null && fileConfidence !== null) {
      const ledger = fileSummary ? ` ${fileSummary}.` : "";
      return `${stretch.trim()} File confidence ${fileConfidence.toFixed(0)} is coverage, agreement, and freshness.${ledger}${ext}`;
    }
    if (trust !== null) {
      return `${stretch.trim()}${ext}`;
    }
    return "Rank score the live percentile cut uses.";
  })();
  setText("scanDetailRankNote", rankNote);
  setText("scanDetailPrice", row.price || row.current_price ? formatMoney(row.price || row.current_price) : missing);
  setText("scanDetailScore", score === null ? missing : formatDecimal(score, 1));
  setText("scanDetailPup", pUp === null ? missing : pct(pUp, 1)); // ratio 0–1 from GET /api/scan p_up_calibrated
  setText("scanDetailConfidence", confidence && confidence !== "—" ? confidence : missing);
  setText("scanDetailConviction", conviction === null ? missing : formatDecimal(conviction, 1));
  setText("scanDetailSector", safeText(row.sector_etf || missing));
  setText("scanDetailEdge", edge === null ? missing : formatDecimal(edge, 1));
  setText("scanDetailReliability", reliability === null ? missing : reliabilityLabel);
  setText("scanDetailExecution", execution === null ? missing : formatDecimal(execution, 1));
  if (!ticker) {
    setOperationsStatusStrip(
      "scanDetailStatusStrip",
      "empty",
      "No ticker selected.",
      "Pick a candidate row to review evidence before staging.",
    );
    syncScanDetailPanelState("empty");
    syncScanDetailBriefState("empty");
    renderOperationsPanelSnapshot("scanDetailSnapshot", "scanDetailPanel", "empty", {
      hint: "Detail path: select a scan row → review brief → stage",
      kpis: [
        { label: "SCORE", sub: "composite quality", value: "—", tone: "neutral" },
        { label: "RELIABILITY", sub: "evidence quality", value: "—", tone: "neutral" },
        { label: "DATA", sub: "stageable", value: "Clear", tone: "neutral" },
      ],
      lines: ["No ticker selected.", "Pick a candidate row to review evidence before staging."],
    });
  } else {
    const stageable = isScanSignalStageable(row);
    const holds = stageHoldReasons(row);
    const clear = clearToQueue(row);
    const missingEvidence = [
      score === null ? "score" : "",
      reliability === null ? "reliability" : "",
      row.price == null && row.current_price == null ? "price" : "",
    ].filter(Boolean);
    const detailState = holds.length
      ? "hold"
      : clear && missingEvidence.length === 0
        ? "success"
        : "partial";
    const headline = !stageable
      ? `${ticker} is filtered or guarded.`
      : holds.length
        ? `Do not queue ${ticker}.`
        : `${ticker} is clear to queue.`;
    const detailLine = holds.length
      ? holds.join(" · ")
      : missingEvidence.length
        ? `Missing ${missingEvidence.join(", ")}; keep guardrails visible before staging.`
        : `Score ${score === null ? "—" : formatDecimal(score, 1)} · Reliability ${reliabilityLabel} · Execution ${execution === null ? "—" : formatDecimal(execution, 1)}.`;
    setOperationsStatusStrip(
      "scanDetailStatusStrip",
      detailState,
      headline,
      detailLine,
    );
    syncScanDetailPanelState(detailState);
    syncScanDetailBriefState("loading");
    renderOperationsPanelSnapshot("scanDetailSnapshot", "scanDetailPanel", detailState, {
      hint: `Reviewing ${ticker} — chart, brief, and staging controls`,
      kpis: [
        {
          label: "SCORE",
          sub: "composite quality",
          value: score === null ? "—" : formatDecimal(score, 1),
          tone: score === null ? "warn" : "success",
        },
        {
          label: "RELIABILITY",
          sub: "evidence quality",
          value: reliability === null ? "—" : formatDecimal(reliability, 1),
          tone: reliability === null ? "warn" : "success",
        },
        {
          label: "DATA",
          sub: "stageable",
          value: clear ? "Clear" : stageable ? "Hold" : "Filtered",
          tone: clear ? "success" : "warn",
        },
      ],
      meters: {
        reliability: reliability,
        execution: execution,
      },
      lines: [headline, detailLine],
    });
  }
  const trustEl = document.getElementById("scanDetailTrust");
  if (trustEl) {
    trustEl.innerHTML = ticker ? renderSignalTrustRow(row) : "";
  }
  const advanced = document.getElementById("scanDetailAdvancedStats");
  if (advanced && !ticker) advanced.open = false;
  syncScanDetailStageButton(_scanDetailSignal);
  updateWorkflowKanban({ selectedTicker: ticker });
  try {
    await Promise.all([loadScanDetailBrief(row), renderScanDetailChart(ticker)]);
  } catch (err) {
    // Brief rendering must not leave the chart blank; retry if the first chart pass never attached.
    if (ticker && !_scanDetailChart) {
      try {
        await renderScanDetailChart(ticker);
      } catch {
        renderScanDetailChartMessage(
          `Could not load the chart for ${ticker}.`,
          err?.message || "The decision brief failed before the chart could render.",
        );
      }
    }
  }
}

function highlightSelectedScanRow(ticker) {
  const body = document.getElementById("scanTableBody");
  if (!body) return;
  const selected = safeText(ticker).toUpperCase();
  body.querySelectorAll("tr[data-scan-ticker]").forEach((tr) => {
    const rowTicker = safeText(tr.getAttribute("data-scan-ticker")).toUpperCase();
    tr.classList.toggle("is-active", Boolean(selected) && rowTicker === selected);
  });
}

// Update both `state.latestSignals` (kept-only — used for trade staging /
// pending-queue counts) and `state.latestShortlistSignals` (full Stage-B
// shortlist with `_filter_status` tags — used for the candidate table).
// Returns the rows that should drive `renderScanRows`: prefers the full
// shortlist when the backend provided one, falls back to kept signals so
// older API versions still render.
function applyScanResponseSignals(payload = {}) {
  const signals = Array.isArray(payload?.signals) ? payload.signals : [];
  const shortlist = Array.isArray(payload?.shortlist_signals) ? payload.shortlist_signals : [];
  state.latestSignals = signals;
  state.latestShortlistSignals = shortlist;
  return shortlist.length > 0 ? shortlist : signals;
}

const SCAN_MODE_DEFAULT = "balanced";
const SCAN_MODE_PROFILES = {
  balanced: {
    label: "Balanced",
    minScore: 50,
    minVolumeRatio: 1.1,
  },
  strict: {
    label: "Strict",
    minScore: 60,
    minVolumeRatio: 1.2,
  },
};
const AUTO_SCAN_COOLDOWN_MS = 20 * 60 * 1000;
const AUTO_SCAN_STORAGE_KEY = "tradingbot.scan.auto_run_at";

function getScanMode() {
  const raw = safeText(document.getElementById("scanModeSelect")?.value || SCAN_MODE_DEFAULT).toLowerCase();
  return Object.prototype.hasOwnProperty.call(SCAN_MODE_PROFILES, raw) ? raw : SCAN_MODE_DEFAULT;
}

function getScanModeProfile(mode = getScanMode()) {
  return SCAN_MODE_PROFILES[mode] || SCAN_MODE_PROFILES[SCAN_MODE_DEFAULT];
}

async function refreshScanDeltas() {
  const out = await api.get("/api/cockpit/deltas");
  if (out.ok) renderScanDeltaStrip(out.data);
}

function updateScanModeHelperText() {
  const helperEl = document.getElementById("scanModeHelperText");
  if (!helperEl) return;
  const mode = getScanMode();
  const profile = getScanModeProfile(mode);
  helperEl.textContent =
    `${profile.label}: score >= ${profile.minScore}, volume ratio >= ${profile.minVolumeRatio.toFixed(1)}. ` +
    "This scan uses softer quality filters for this run (may differ from saved settings).";
}

function mergeScanRunOptionsWithMode(baseOptions) {
  const body = baseOptions && typeof baseOptions === "object" ? { ...baseOptions } : {};
  const mode = getScanMode();
  const profile = getScanModeProfile(mode);
  const rawOverrides = body.strategy_overrides;
  const strategyOverrides =
    rawOverrides && typeof rawOverrides === "object" && !Array.isArray(rawOverrides)
      ? { ...rawOverrides }
      : {};
  strategyOverrides.quality_gates_mode = "soft";
  strategyOverrides.quality_min_signal_score = profile.minScore;
  strategyOverrides.quality_require_breakout_volume = true;
  strategyOverrides.quality_breakout_volume_min_ratio = profile.minVolumeRatio;
  body.strategy_overrides = strategyOverrides;
  return body;
}

function applySchwabConnectButtonVisibility() {
  // Single-path onboarding keeps one CTA visible; availability checks happen on click.
}

async function copyTextToClipboard(text) {
  const value = String(text || "");
  if (!value) return false;
  if (navigator?.clipboard?.writeText) {
    await navigator.clipboard.writeText(value);
    return true;
  }
  const ta = document.createElement("textarea");
  ta.value = value;
  ta.setAttribute("readonly", "");
  ta.style.position = "absolute";
  ta.style.left = "-9999px";
  document.body.appendChild(ta);
  ta.select();
  const ok = document.execCommand("copy");
  document.body.removeChild(ta);
  return ok;
}

function setAuthDebugValue(id, value) {
  const el = document.getElementById(id);
  if (!el) return;
  el.value = safeText(value || "—");
}

async function refreshAuthDebugPanel() {
  const cfg = state.publicConfig || {};
  const authSetup = cfg?.auth_setup && typeof cfg.auth_setup === "object" ? cfg.auth_setup : {};
  const hasSupabaseUi = Boolean(cfg?.supabase?.url && cfg?.supabase?.anon_key);
  const jwtReady =
    authSetup.jwt_verification_ready === true ||
    (authSetup.jwt_verification_ready === undefined && authSetup.jwt_secret_configured === true);

  setAuthDebugValue("authDebugSupabaseUi", hasSupabaseUi ? "ready" : "missing SUPABASE_URL / SUPABASE_ANON_KEY");
  setAuthDebugValue("authDebugJwtVerify", jwtReady ? "ready" : "missing SUPABASE_URL and/or SUPABASE_JWT_SECRET");

  const hint = document.getElementById("authDebugHint");
  const sessionRoutes = Boolean(cfg?.saas_mode) || hasSupabaseUi;
  if (!sessionRoutes) {
    setAuthDebugValue("authDebugSession", "local desk");
    setAuthDebugValue("authDebugSubject", "—");
    setAuthDebugValue("authDebugEmail", "—");
    if (hint) hint.textContent = "This computer uses the local API key. Email session checks are for the hosted app.";
    return;
  }
  if (hint) hint.textContent = "Checking sign-in status…";

  try {
    const out = await api.get("/api/auth/session");
    if (!out.ok) {
      setAuthDebugValue("authDebugSession", `error: ${out.error || "request failed"}`);
      setAuthDebugValue("authDebugSubject", "—");
      setAuthDebugValue("authDebugEmail", "—");
      if (hint) hint.textContent = "Session check failed. Verify your email session and retry.";
      return;
    }
    const data = out.data || {};
    const authed = Boolean(data.authenticated);
    setAuthDebugValue("authDebugSession", authed ? "yes" : "no");
    setAuthDebugValue("authDebugSubject", data.sub || "—");
    setAuthDebugValue("authDebugEmail", data.email || "—");
    if (hint) {
      hint.textContent = authed
        ? "Session cookie is valid for protected APIs."
        : "No auth session cookie yet. Use Verify email to unlock protected APIs.";
    }
  } catch (err) {
    setAuthDebugValue("authDebugSession", "error");
    setAuthDebugValue("authDebugSubject", "—");
    setAuthDebugValue("authDebugEmail", "—");
    if (hint) hint.textContent = `Session check error: ${safeText(err?.message || err || "unknown")}`;
  }
}

async function loadConfig() {
  const tokenInput = document.getElementById("jwtInput");
  const saveBtn = document.getElementById("saveJwtBtn");
  const copyBtn = document.getElementById("copyJwtBtn");
  const manualDetails = document.getElementById("manualJwtDetails");
  const manualSummary = document.getElementById("manualJwtSummary");
  const supabaseBlock = document.getElementById("supabaseAuthBlock");

  let publicCfg = {
    supabase: null,
    saas_mode: false,
    runtime_mode: "local",
    schwab_oauth: false,
    schwab_market_oauth: false,
    auth_setup: null,
  };
  // Bootstrap GETs are idempotent — retry with capped backoff on transient
  // failures so a single packet loss doesn't poison the entire dashboard.
  // Mutations (POST/PATCH/DELETE) are NEVER auto-retried; they require an
  // explicit user click so unintended duplicates can't slip through.
  const cfgOut = await retryGet(() => api.get("/api/public-config", { timeoutMs: 20000 }), {
    attempts: 3,
    baseDelayMs: 500,
  });
  if (cfgOut?.ok && cfgOut?.data) {
    publicCfg = { ...publicCfg, ...cfgOut.data };
  } else if (cfgOut?.error) {
    logEvent({ kind: "system", severity: "warn", message: `Public config unavailable: ${cfgOut.error}` });
  }
  const runtimeOut = await retryGet(
    () => api.get("/api/runtime-contract", { timeoutMs: 20000 }),
    { attempts: 3, baseDelayMs: 500 },
  );
  if (runtimeOut?.ok && runtimeOut?.data) {
    state.runtimeContract = runtimeOut.data;
    validateRuntimeContract(publicCfg, runtimeOut.data);
  } else {
    state.runtimeContract = null;
    checkRuntimeIdentity(publicCfg?.identity);
  }
  watchRuntimeIdentity();
  state.publicConfig = publicCfg;
  state.sseEnabled = publicCfg?.sse_enabled === true;
  paintLiveUpdatesNote();
  state.allowManualJwt = publicCfg?.manual_jwt_entry_enabled !== false;
  applySchwabConnectButtonVisibility();
  renderLiveTradingSaasPanel();

  const implLink = document.getElementById("implementationGuideLink");
  const implUrl = safeHttpUrl(publicCfg?.implementation_guide_url || "");
  if (implLink) {
    if (implUrl) {
      implLink.href = implUrl;
      implLink.classList.remove("hidden");
    } else {
      implLink.classList.add("hidden");
      implLink.setAttribute("href", "#");
    }
  }

  const hasSupabaseUi = Boolean(publicCfg?.supabase?.url && publicCfg?.supabase?.anon_key);
  const manualJwtAllowed = Boolean(state.allowManualJwt);
  if (!manualJwtAllowed) clearStoredApiJwt();
  if (hasSupabaseUi && supabaseBlock) {
    supabaseBlock.classList.remove("hidden");
    if (manualDetails) {
      manualDetails.classList.add("hidden");
      manualDetails.open = false;
    }
    await initSupabaseAuth(publicCfg.supabase.url, publicCfg.supabase.anon_key);
  } else {
    if (supabaseBlock) supabaseBlock.classList.add("hidden");
    if (manualDetails) {
      manualDetails.classList.toggle("hidden", !manualJwtAllowed);
      manualDetails.open = false;
    }
    if (manualSummary) {
      manualSummary.textContent = "Session token";
      manualSummary.classList.add("manual-jwt-summary--hidden");
    }
    markAuthReady();
  }

  wireManualJwtBlock({
    input: tokenInput,
    saveBtn,
    copyBtn,
    allowManual: manualJwtAllowed,
    normalizeJwt: normalizeUserJwt,
    isProbablyJwt: isProbablyAccessJwt,
    badShapeHint: JWT_BAD_SHAPE_HINT,
    readStoredToken: readStoredApiJwt,
    saveToken: (token) => {
      localStorage.setItem(AUTH_TOKEN_KEY, token);
      clearLegacyApiJwtKeys();
      void createCookieAuthSession(token);
    },
    clearToken: () => {
      clearStoredApiJwt();
      void clearCookieAuthSession();
    },
    onMessage: (text, severity) => logEvent({ kind: "system", severity, message: text }),
  });
  state.config = { auth_mode: hasSupabaseUi ? "supabase" : "jwt" };
  await refreshAuthDebugPanel();
  const authSetup = publicCfg?.auth_setup && typeof publicCfg.auth_setup === "object" ? publicCfg.auth_setup : {};
  const saasHost = Boolean(publicCfg?.saas_mode);
  const originHint = window.location.origin || "";
  const jwtReady =
    authSetup.jwt_verification_ready === true ||
    (authSetup.jwt_verification_ready === undefined && authSetup.jwt_secret_configured === true);
  if (saasHost && !jwtReady) {
    updateActionCenter({
      title: "Server cannot verify Supabase tokens",
      message:
        "Set SUPABASE_URL (for ES256/RS256 JWKS) and/or SUPABASE_JWT_SECRET (for legacy HS256) from Supabase → Project Settings → API on your host (e.g. Render → Environment), then redeploy.",
      severity: "error",
    });
  } else if (saasHost && authSetup.supabase_sign_in_available === false) {
    updateActionCenter({
      title: "Hosted sign-in not configured",
      message: hasSupabaseUi
        ? "Use Verify email when prompted. Your session token is used automatically."
        : `This server did not expose Supabase browser sign-in (set SUPABASE_URL and SUPABASE_ANON_KEY in Render to match your local .env). In Supabase → Authentication → URL configuration, add ${originHint} to Site URL and Redirect URLs.`,
      severity: "warn",
    });
  } else if (saasHost) {
    updateActionCenter({
      title: "Authentication Required",
      message: hasSupabaseUi
        ? "Use Verify email when prompted. Your session token is handled automatically."
        : "Supabase browser auth is required to access protected APIs.",
      severity: "warn",
    });
  } else if (hasSupabaseUi) {
    updateActionCenter({
      title: "Local sign-in available",
      message: "Use Verify email when prompted. Your session token is handled automatically.",
      severity: "info",
    });
  } else if (publicCfg?.private_data_locked) {
    const keyFile = publicCfg?.local_operator_key_file || "schwab_skill/.runtime/local_operator_key";
    updateActionCenter({
      title: "Desk locked",
      message: `Operator authentication is not configured. Private portfolio data and trade writes are locked. Set WEB_API_KEY or use the local operator key file at ${keyFile}, then reload.`,
      severity: "warn",
    });
  } else if (publicCfg?.api_key_required) {
    const hasKey = Boolean((localStorage.getItem("tradingbot.api_key") || "").trim());
    updateActionCenter({
      title: hasKey ? "Local mode" : "API key required",
      message: hasKey
        ? "Local dashboard — operator key saved in this browser. Run Scan to load candidates."
        : "Local dashboard — enter the operator key when prompted. It is the WEB_API_KEY value, or the local operator key file if WEB_API_KEY is unset.",
      severity: hasKey ? "info" : "warn",
    });
  } else {
    updateActionCenter({
      title: "Local mode",
      message: "Operator authentication is required for private data and trade writes.",
      severity: "info",
    });
  }

  if (!saasHost && publicCfg?.api_key_required && ensureApiKeyOnLoad()) {
    updateActionCenter({
      title: "Local mode",
      message: "WEB_API_KEY saved in this browser. Run Scan to load candidates.",
      severity: "info",
    });
  }

  const params = new URLSearchParams(window.location.search);
  const section = safeText(params.get("section") || "").trim().toLowerCase();
  if (section === "connect") {
    applyScreenMode("diagnostics", { updateUrl: false });
    applySystemLane("connect", { updateUrl: false });
    const onboardingEl = document.getElementById("onboardingSection");
    onboardingEl?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  const oauthSt = params.get("schwab_oauth");
  const marketOauthSt = params.get("schwab_market_oauth");
  const billingSt = params.get("billing");
  if (oauthSt || marketOauthSt) {
    const msg = params.get("message") || "";
    clearOAuthQueryParams(["schwab_oauth", "schwab_market_oauth", "message"]);
    applySchwabConnectButtonVisibility();

    if (oauthSt) {
      if (oauthSt === "ok") {
        logEvent({ kind: "system", severity: "info", message: "Schwab account linked successfully." });
        updateActionCenter({
          title: "Schwab",
          message: "Brokerage side linked (balances, positions, orders). If you have not yet, also connect market data.",
          severity: "success",
        });
        try { showToast("Schwab account linked.", "success", 4000); } catch { /* ignore */ }
        void trackFunnelMilestoneOnce(FUNNEL_EVENTS.AUTH_LINKED, {
          source: "oauth_callback_account",
        });
      } else {
        logEvent({ kind: "system", severity: "error", message: `Schwab OAuth: ${msg || "failed"}` });
        updateActionCenter({ title: "Schwab OAuth", message: msg || "Connection failed.", severity: "error" });
        try { showToast(`Schwab OAuth: ${msg || "failed"}`, "error", 6000); } catch { /* ignore */ }
      }
    }
    if (marketOauthSt) {
      if (marketOauthSt === "ok") {
        logEvent({ kind: "system", severity: "info", message: "Schwab market data linked successfully." });
        updateActionCenter({
          title: "Schwab market",
          message: "Market data linked (quotes and history for scans).",
          severity: "success",
        });
        try { showToast("Schwab market data linked.", "success", 4000); } catch { /* ignore */ }
        void trackFunnelMilestoneOnce(FUNNEL_EVENTS.AUTH_LINKED, {
          source: "oauth_callback_market",
        });
      } else {
        logEvent({ kind: "system", severity: "error", message: `Schwab market OAuth: ${msg || "failed"}` });
        updateActionCenter({
          title: "Schwab market OAuth",
          message: msg || "Connection failed.",
          severity: "error",
        });
        try { showToast(`Schwab market OAuth: ${msg || "failed"}`, "error", 6000); } catch { /* ignore */ }
      }
    }

    // After any Schwab OAuth callback, the server has updated /api/onboarding/status
    // (schwab_linked, wizard_required, etc.). Re-pull it so the wizard stepper, CTA,
    // and connection meta line reflect the new state instead of the cached pre-link view.
    try {
      await refreshOnboarding();
    } catch (err) {
      logEvent({
        kind: "system",
        severity: "warn",
        message: `Could not refresh onboarding after OAuth: ${err?.message || err}`,
      });
    }
  }
  if (billingSt) {
    clearOAuthQueryParams(["billing"]);
    if (billingSt === "checkout_success") {
      updateActionCenter({
        title: "Billing updated",
        message: "Checkout completed. Refreshing account subscription state.",
        severity: "success",
      });
      void trackProductEvent("billing_checkout_success", { source: "redirect_query" });
      void refreshAccountMe();
    } else if (billingSt === "checkout_cancel") {
      updateActionCenter({
        title: "Checkout canceled",
        message: "No charge was made. You can restart checkout anytime.",
        severity: "warn",
      });
      void trackProductEvent("billing_checkout_canceled", { source: "redirect_query" });
    }
  }
  applyConnectFirstExperience();
}

/**
 * Restore scan table + diagnostics from persisted last_scan (local) or scan-results (SaaS).
 * Without this, the UI stayed empty after refresh even when a scan had completed.
 */
function preferredLastScan(status) {
  const last = status && status.last_scan;
  const weekly = status && status.last_scan_weekly;
  if (!weekly || !weekly.at) return last;
  if (!last || !last.at) return weekly;
  const lastTf = String(((last.diagnostics || {}).scan_timeframe) || "daily").toLowerCase();
  if (lastTf === "weekly") return last;
  const lastAt = Date.parse(last.at);
  const weeklyAt = Date.parse(weekly.at);
  if (!Number.isFinite(lastAt) || !Number.isFinite(weeklyAt) || lastAt <= weeklyAt) return last;
  const lastDay = new Date(lastAt).toISOString().slice(0, 10);
  const weeklyDay = new Date(weeklyAt).toISOString().slice(0, 10);
  return lastDay === weeklyDay ? weekly : last;
}

async function hydrateScanTableFromStatus(status) {
  const ls = preferredLastScan(status);
  if (!ls || !ls.at) return;
  const persistedMs = Date.parse(ls.at);
  if (Number.isFinite(persistedMs)) state.lastScanAt = new Date(persistedMs).toISOString();
  state.lastScanProvenance = status?.provenance || ls?.provenance || null;
  paintScanProvenance(state.lastScanProvenance);

  const diag = ls.diagnostics || ls.diagnostics_summary || {};
  const metaEl = document.getElementById("scanMeta");
  const strat = ls.strategy_summary || null;

  if (state.publicConfig.saas_mode) {
    const jobId = safeText(ls.job_id || "").trim();
    const foundRaw = ls.signals_found;
    const foundN = foundRaw === null || foundRaw === undefined ? null : safeNum(foundRaw, 0);

    if (jobId && foundN === 0) {
      const tableRows = applyScanResponseSignals({ signals: [], shortlist_signals: ls.shortlist_signals });
      const headline = diagnosticsHeadline(diag);
      if (metaEl) metaEl.textContent = (headline || buildScanMeta([], 0)) + formatStrategySummary(strat);
      updateTopStrategyChip(strat);
      renderDiagnostics(diag);
      renderScanRows(tableRows);
      return;
    }

    const url = jobId
      ? `/api/scan-results?limit=5000&job_id=${encodeURIComponent(jobId)}`
      : `/api/scan-results?limit=5000`;
    const listOut = await api.get(url);
    if (!listOut.ok) {
      const err = safeText(listOut.error || "Scan results could not be loaded.");
      if (metaEl) metaEl.textContent = err;
      setScanStatusError("Scan results failed.", err);
      updateActionCenter({ title: "Scan results failed", message: err, severity: "error" });
      return;
    }
    const rows = Array.isArray(listOut.data) ? listOut.data : [];
    const signals = rows.map((r) => signalFromScanResultRow(r)).filter((p) => p && typeof p === "object");
    // SaaS path persists kept-only signals via /api/scan-results; the
    // shortlist (when present) comes from the lifecycle response itself.
    const tableRows = applyScanResponseSignals({ signals, shortlist_signals: ls.shortlist_signals });
    const headline = diagnosticsHeadline(diag);
    if (metaEl)
      metaEl.textContent =
        (headline || buildScanMeta(signals, ls.signals_found ?? signals.length)) + formatStrategySummary(strat);
    updateTopStrategyChip(strat);
    renderDiagnostics(diag);
    renderScanRows(tableRows);
    return;
  }

  const localSignals = Array.isArray(ls.signals) ? ls.signals : [];
  const tableRows = applyScanResponseSignals({
    signals: localSignals,
    shortlist_signals: ls.shortlist_signals,
  });
  const headline = diagnosticsHeadline(diag);
  if (metaEl)
    metaEl.textContent =
      (headline || buildScanMeta(localSignals, ls.signals_found)) + formatStrategySummary(strat);
  updateTopStrategyChip(strat);
  renderDiagnostics(diag);
  renderScanRows(tableRows);
}

// Render the Schwab refresh-token health chip + detail row.
// Status field comes from /api/status -> schwab_token_health (a roll-up of
// market + account sessions, severity-ordered). The chip warns *before* the
// 7-day refresh-token TTL silently runs out, so the operator can re-OAuth on
// schedule rather than being surprised by 401s mid-session.
function renderSchwabTokenHealth(health) {
  const badgeEl = document.getElementById("tokenAgeBadge");
  const detailEl = document.getElementById("tokenAgeDetail");
  if (!badgeEl || !detailEl) return;

  const safe = health && typeof health === "object" ? health : {};
  const market = (safe.market && typeof safe.market === "object") ? safe.market : {};
  const account = (safe.account && typeof safe.account === "object") ? safe.account : {};
  const status = safeText(safe.status || "unknown").toLowerCase();

  // Pick the worst session for the visible badge (matches roll-up semantics).
  const severity = { healthy: 0, unknown: 1, warn: 2, critical: 3, expired: 4 };
  const worstSession =
    (severity[market.status] || 0) >= (severity[account.status] || 0) ? market : account;
  const hours = Number.isFinite(worstSession.hours_until_expiry)
    ? worstSession.hours_until_expiry
    : null;

  clearUnavailable(badgeEl);
  badgeEl.removeAttribute("data-unavailable");

  let label = "—";
  let pillClass = "pill neutral";
  let detail = "no token age recorded yet";

  if (status === "healthy") {
    pillClass = "pill ok";
    if (hours !== null) {
      const days = hours / 24;
      label = days >= 1 ? `Fresh · ${days.toFixed(1)}d left` : `Fresh · ${Math.max(1, Math.round(hours))}h left`;
    } else {
      label = "Fresh";
    }
    detail = "Both Schwab refresh tokens are healthy.";
  } else if (status === "warn") {
    pillClass = "pill warn";
    label = hours !== null ? `Refresh soon · ${(hours / 24).toFixed(1)}d` : "Refresh soon";
    detail = "Re-OAuth within 1–2 days. Run python run_dual_auth.py from schwab_skill/.";
  } else if (status === "critical") {
    pillClass = "pill warn";
    label = hours !== null ? `Refresh now · ${Math.max(0, Math.round(hours))}h` : "Refresh now";
    detail = "< 12 h until Schwab refresh tokens expire. Re-OAuth immediately.";
  } else if (status === "expired") {
    pillClass = "pill error";
    label = "Expired";
    detail = "Schwab refresh tokens are dead. Re-OAuth (python run_dual_auth.py) before scanning.";
  } else {
    // "unknown" — token file present but no _last_refresh_at marker (legacy
    // file from before the timestamp rollout). Trigger one save cycle and
    // the badge will populate; in the meantime just say "unknown".
    pillClass = "pill neutral";
    label = "Unknown";
    detail = "Token age unknown — will populate on next refresh cycle (~25 min).";
  }
  badgeEl.className = pillClass;
  badgeEl.textContent = label;
  detailEl.textContent = detail;
  detailEl.dataset.freshness = status;

  // Mirror critical/expired into the action center so it's visible without
  // expanding the "Detailed system status" disclosure.
  if (status === "expired" || status === "critical") {
    updateActionCenter({
      title: status === "expired" ? "Schwab tokens expired" : "Schwab tokens expiring soon",
      message: detail,
      severity: status === "expired" ? "error" : "warn",
    });
  }
}

async function refreshStatus() {
  try {
  const saasMode = !!state.publicConfig?.saas_mode;
  // /api/status is now network-free: it returns token *presence* only and does
  // NOT run a live Schwab quote probe (that probe refreshed per-tenant tokens
  // and raced the scan worker on Schwab's single-use refresh token). Live quote
  // health comes from /api/health/deep (server-side cached). Older servers may
  // still embed quote_ok/quote_health in status.api_health — if so, reuse it to
  // avoid a redundant probe; otherwise fetch /api/health/deep.
  const statusRes = await api.get("/api/status");
  let deepRes;
  if (saasMode) {
    if (statusRes.ok) {
      const ah = statusRes.data?.api_health || {};
      const hasEmbeddedApiHealth =
        Object.prototype.hasOwnProperty.call(ah, "quote_ok") ||
        Object.prototype.hasOwnProperty.call(ah, "quote_health");
      if (hasEmbeddedApiHealth) {
        deepRes = {
          ok: true,
          data: {
            db_ok: true,
            market_token_ok: !!ah.market_token_ok,
            account_token_ok: !!ah.account_token_ok,
            quote_ok: !!ah.quote_ok,
            quote_health: ah.quote_health || {
              symbol: "AAPL",
              ok: !!ah.quote_ok,
              reason: ah.quote_ok ? null : ah.error || "not_linked_or_probe_failed",
              operator_hint: null,
            },
            metrics: ah.metrics || { requests_total: 0, errors_total: 0, client_errors_total: 0 },
          },
        };
      } else {
        deepRes = await api.get("/api/health/deep", { timeoutMs: 30000 });
      }
    } else {
      deepRes = { ok: false, error: statusRes.error };
    }
  } else {
    deepRes = await api.get("/api/health/deep", { timeoutMs: 30000 });
  }
  if (!statusRes.ok) {
    logEvent({ kind: "system", severity: "error", message: `Status failed: ${statusRes.error}` });
    const statusUiError = (() => {
      const raw = safeText(statusRes.error || "").trim();
      const lower = raw.toLowerCase();
      if (
        lower.includes("missing authentication") ||
        lower.includes("authorization: bearer") ||
        lower.includes("auth session cookie")
      ) {
        return "Verify your email session first, then connect Schwab to unlock live status.";
      }
      if (lower.includes("expired") && lower.includes("token")) {
        return "Session expired. Verify your email again to continue.";
      }
      return raw || "Status check unavailable right now.";
    })();
    // Mark each detail pill unavailable. Honest "—" beats a confident "Unknown"
    // because "Unknown" can read as "passed Unknown check" to a tired user.
    [
      "marketToken",
      "accountToken",
      "quoteHealth",
      "validationHealth",
      "lastScan",
      "apiErrorRate",
    ].forEach((id) => markUnavailable(document.getElementById(id), statusUiError));
    // Reset ribbon to honest unknown.
    setHealthRibbonUnavailable(statusUiError);
    setSystemStatusStrip(
      "statusDetailsStatusStrip",
      "error",
      "Detailed status unavailable.",
      statusUiError,
    );
    paintSystemPanelSnapshot("statusDetailsSnapshot", "statusDetailsPanel", "error", {
      hint: "Tokens · last scan · quotes · validation",
      kpis: [
        { label: "AUTH", sub: "session", value: "—", tone: "bad" },
        { label: "QUOTES", sub: "market", value: "—", tone: "bad" },
        { label: "API", sub: "errors", value: "—", tone: "bad" },
      ],
      lines: ["Detailed status unavailable.", statusUiError],
    });
    updateActionCenter({ title: "Status unavailable", message: statusUiError, severity: "error" });
    lastHealthSnapshot = {
      authState: "unknown",
      quoteOk: null,
      errRate: null,
      deepReachable: false,
      probeFailed: true,
      probeError: statusUiError,
      quoteHint: "",
      marketTokenOk: null,
      deepPending: false,
    };
    updateSystemSummaryLanding();
    refreshLandingFrameState();
    return;
  }

  const status = statusRes.data || {};
  try {
    await hydrateScanTableFromStatus(status);
  } catch (e) {
    console.warn("hydrateScanTableFromStatus", e);
  }
  renderStaleScanBanner(status?.last_scan?.at);
  const marketTokenEl = document.getElementById("marketToken");
  const accountTokenEl = document.getElementById("accountToken");
  clearUnavailable(marketTokenEl);
  clearUnavailable(accountTokenEl);
  setStatusPill(marketTokenEl, status.market_state || (status.market_token_ok ? "Connected" : "Disconnected"));
  setStatusPill(accountTokenEl, status.account_state || (status.account_token_ok ? "Connected" : "Disconnected"));
  renderSchwabTokenHealth(status.schwab_token_health);

  const lastScanEl = document.getElementById("lastScan");
  if (lastScanEl) {
    if (status.last_scan && status.last_scan.at) {
      clearUnavailable(lastScanEl);
      lastScanEl.className = "pill neutral";
      const ts = new Date(status.last_scan.at);
      const when = Number.isNaN(ts.getTime()) ? "recently" : ts.toLocaleTimeString();
      lastScanEl.textContent = `${formatCount(status.last_scan.signals_found, "0")} @ ${when}`;
      // Carry the timestamp into shared state so the hero KPI can render
      // freshness without re-parsing pill text.
      if (!state.lastScanAt && !Number.isNaN(ts.getTime())) {
        state.lastScanAt = ts.toISOString();
      }
    } else {
      markUnavailable(lastScanEl, "no scan recorded yet");
    }
  }

  const quoteEl = document.getElementById("quoteHealth");
  const errEl = document.getElementById("apiErrorRate");
  const validationEl = document.getElementById("validationHealth");
  const validationAgeEl = document.getElementById("validationAge");
  const validationProgressEl = document.getElementById("validationProgress");
  const validation = status.validation_status || {};
  const runStatus = safeText(validation.run_status || "idle").toLowerCase();
  if (runStatus === "running") {
    setStatusPill(validationEl, "Running");
  } else if (validation.exists && validation.passed === true) {
    setStatusPill(validationEl, "Pass");
  } else if (validation.exists && validation.passed === false) {
    setStatusPill(validationEl, "Fail");
  } else if (validation.exists) {
    setStatusPill(validationEl, "Degraded");
  } else {
    setStatusPill(validationEl, "Unknown");
  }
  if (validationAgeEl) {
    const failedSteps = (validation.failed_steps || []).slice(0, 2).join(", ");
    const failHint = failedSteps ? ` | failed: ${failedSteps}` : "";
    if (validation.exists) {
      validationAgeEl.textContent = `Updated ${timeAgo(validation.generated_at)}${failHint}`;
    } else if (state.publicConfig?.saas_mode) {
      validationAgeEl.textContent =
        "No validation artifact on this server (ephemeral deploy). Run validate_all locally or in CI.";
    } else {
      validationAgeEl.textContent = "No validation artifact yet — run: python scripts/validate_all.py --profile local";
    }
  }
  if (validationProgressEl) {
    if (runStatus === "running") {
      const completed = safeNum(validation.completed_steps, 0);
      const total = safeNum(validation.total_steps, 0);
      const pctDone = safeNum(validation.progress_pct, 0);
      const stepName = safeText(validation.current_step || "starting");
      validationProgressEl.textContent = `Progress: ${completed}/${total} (${pctDone}%) | step: ${stepName}`;
    } else if (validation.exists) {
      const completed = safeNum(validation.completed_steps, 0);
      const total = safeNum(validation.total_steps, 0);
      if (total > 0) {
        validationProgressEl.textContent = `Progress: ${completed}/${total} (100%)`;
      } else {
        validationProgressEl.textContent = "Progress: complete";
      }
    } else {
      validationProgressEl.textContent = "Progress: --";
    }
  }
  renderValidationRecentSteps(validation);
  const deepPending = isDeepHealthPending(deepRes);
  if (deepPending) {
    setStatusPill(quoteEl, "Checking", "Deep health probe is still running. This is not a healthy mark.");
    errEl.className = "pill neutral";
    errEl.textContent = "--";
  } else if (deepRes.ok) {
    const qh = deepRes.data.quote_health;
    // Surface the operator hint (e.g. Schwab 401 market-data entitlement) on the
    // pill tooltip so "Degraded" is actionable at a glance, not just in the log.
    const quoteTooltip =
      !deepRes.data.quote_ok && qh && qh.operator_hint ? qh.operator_hint : "";
    setStatusPill(quoteEl, deepRes.data.quote_ok ? "Connected" : "Degraded", quoteTooltip);
    if (!deepRes.data.quote_ok && qh && qh.operator_hint) {
      const sig = `${qh.reason || ""}|${qh.operator_hint}`;
      if (sig !== state.lastQuoteHealthLogSig) {
        state.lastQuoteHealthLogSig = sig;
        logEvent({
          kind: "system",
          severity: "warn",
          message: `Quotes: ${qh.reason || "issue"} — ${qh.operator_hint}`,
        });
      }
    } else if (deepRes.data.quote_ok) {
      state.lastQuoteHealthLogSig = null;
    }
    const metrics = deepRes.data.metrics || {};
    const req = safeNum(metrics.requests_total, 0);
    const srvErr = safeNum(metrics.errors_total, 0);
    const clientErr = safeNum(metrics.client_errors_total, 0);
    const rate = req > 0 ? `${((srvErr / req) * 100).toFixed(1)}%` : "0.0%";
    errEl.className = statusClass(srvErr > 0 ? "warn" : clientErr > 0 ? "info" : "info");
    errEl.textContent =
      clientErr > 0 ? `${rate} srv (${srvErr}/${req}, 4xx:${clientErr})` : `${rate} srv (${srvErr}/${req})`;
  } else {
    setStatusPill(quoteEl, "Unknown");
    errEl.className = "pill neutral";
    errEl.textContent = "--";
  }

  // Tri-state broker auth: green is reserved for a *live*-confirmed connection.
  // Token presence (from /api/status) alone is "Verifying" (amber), never green,
  // so a saved-but-revoked token no longer reads as Connected.
  const authPresent = Boolean(status.market_token_ok && status.account_token_ok);
  let authState; // "connected" | "unverified" | "disconnected"
  if (deepPending) {
    authState = authPresent ? "unverified" : "disconnected";
  } else if (deepRes.ok && deepRes.data && typeof deepRes.data.connection_state === "string") {
    authState = deepRes.data.connection_state;
  } else if (deepRes.ok && deepRes.data) {
    const liveOk = Boolean(
      deepRes.data.market_token_ok && deepRes.data.account_token_ok && deepRes.data.quote_ok,
    );
    authState = liveOk ? "connected" : authPresent ? "unverified" : "disconnected";
  } else {
    // Deep probe unreachable: we can confirm presence but not a live response.
    authState = authPresent ? "unverified" : "disconnected";
  }
  const authOk = authState === "connected";
  const quoteOk = deepPending ? null : Boolean(deepRes.ok && deepRes.data?.quote_ok);
  const req = safeNum(deepRes?.data?.metrics?.requests_total, 0);
  const srvErrRibbon = safeNum(deepRes?.data?.metrics?.errors_total, 0);
  const errRate = deepPending ? null : req > 0 ? (srvErrRibbon / req) * 100 : 0;

  const ribbonAuth = document.getElementById("ribbonAuth");
  const ribbonQuotes = document.getElementById("ribbonQuotes");
  const ribbonApi = document.getElementById("ribbonApiErrorRate");
  const ribbonValidation = document.getElementById("ribbonValidation");
  const statusAt = isoFromPayload(status.checked_at);
  const quoteAt = isoFromPayload(deepRes?.data?.checked_at) || statusAt;
  state.lastStatusAt = statusAt;
  if (ribbonAuth) {
    clearUnavailable(ribbonAuth);
    ribbonAuth.className = healthBadgeStateClass(authState);
    if (authState === "connected") {
      ribbonAuth.textContent = "Connected";
      ribbonAuth.title = "Schwab market data and account APIs responded successfully just now.";
    } else if (authState === "unverified") {
      ribbonAuth.textContent = "Verifying";
      ribbonAuth.title =
        "Schwab tokens are saved but a live API response hasn't been confirmed yet. If this persists, reconnect Schwab.";
    } else {
      ribbonAuth.textContent = "Disconnected";
      ribbonAuth.title = "No usable Schwab session. Connect or re-authenticate Schwab to continue.";
    }
  }
  const ribbonAuthReason = document.getElementById("ribbonAuthReason");
  if (ribbonAuthReason) {
    ribbonAuthReason.textContent =
      authState === "connected"
        ? "Schwab market data and account APIs are responding."
        : authState === "unverified"
          ? "Tokens saved, but the live API hasn't confirmed yet. Reconnect if this persists."
          : "No usable Schwab session — connect or re-authenticate.";
  }
  applyFreshness(document.getElementById("ribbonAuthFresh"), {
    asOf: statusAt,
    source: "/api/status",
    surface: "health_ribbon",
    unavailable: "status time missing",
  });
  if (ribbonQuotes) {
    clearUnavailable(ribbonQuotes);
    if (deepPending) {
      markUnavailable(ribbonQuotes, "deep health probe still running");
      ribbonQuotes.className = "health-badge bg-slate-900";
      ribbonQuotes.textContent = "Checking";
    } else if (deepRes.ok) {
      ribbonQuotes.className = healthBadgeClass(quoteOk);
      ribbonQuotes.textContent = quoteOk ? "Healthy" : "Degraded";
    } else {
      markUnavailable(ribbonQuotes, deepRes.error || "Quote health check failed");
      ribbonQuotes.className = "health-badge bg-slate-900";
      ribbonQuotes.textContent = "Unknown";
    }
  }
  const ribbonQuotesReason = document.getElementById("ribbonQuotesReason");
  if (ribbonQuotesReason) {
    const qh = deepRes?.data?.quote_health || {};
    if (deepPending) {
      ribbonQuotesReason.textContent = "Deep health probe is still running. Quotes are unverified.";
    } else if (!deepRes.ok) {
      ribbonQuotesReason.textContent = "Live market-data probe is unreachable.";
    } else if (quoteOk && qh.price_basis === "prior_close") {
      ribbonQuotesReason.textContent = "AAPL probe is the prior close, not a live print.";
    } else if (quoteOk && qh.price_basis === "live") {
      ribbonQuotesReason.textContent = "Live AAPL quote returned.";
    } else if (quoteOk) {
      ribbonQuotesReason.textContent = "AAPL quote returned. Trade time was not on the payload.";
    } else {
      const reason = safeText(qh.operator_hint || qh.reason || "").trim();
      ribbonQuotesReason.textContent = reason
        ? `Quote check failed: ${reason}`
        : "Quote check failed. See logs for details.";
    }
  }
  const quoteProvenance = deepRes?.data?.provenance;
  const quoteAsOf = isoFromPayload(quoteProvenance?.as_of);
  applyFreshness(document.getElementById("ribbonQuotesFresh"), {
    asOf: deepRes.ok ? quoteAsOf : null,
    source: quoteProvenance?.source || "/api/health/deep",
    surface: "health_ribbon",
    budgetSec: quoteProvenance && Number(quoteProvenance.stale_after_sec) > 0 ? Number(quoteProvenance.stale_after_sec) : undefined,
    unavailable: deepRes.ok ? "quote time not on the probe" : "deep health unreachable",
  });
  let quoteProvenanceHost = document.getElementById("ribbonQuotesProvenance");
  const ribbonQuotesFresh = document.getElementById("ribbonQuotesFresh");
  if (!quoteProvenanceHost && ribbonQuotesFresh?.parentElement) {
    quoteProvenanceHost = document.createElement("div");
    quoteProvenanceHost.id = "ribbonQuotesProvenance";
    quoteProvenanceHost.className = "provenance-host";
    ribbonQuotesFresh.insertAdjacentElement("afterend", quoteProvenanceHost);
  }
  applyProvenance(quoteProvenanceHost, deepRes.ok ? quoteProvenance : null);
  if (ribbonApi) {
    if (deepPending) {
      markUnavailable(ribbonApi, "deep health probe still running");
      ribbonApi.className = "health-badge bg-slate-900";
      ribbonApi.textContent = "—";
    } else if (deepRes.ok) {
      clearUnavailable(ribbonApi);
      const apiHealthy = errRate < 2.0;
      ribbonApi.className = healthBadgeClass(apiHealthy);
      ribbonApi.textContent = `${errRate.toFixed(1)}%`;
    } else {
      markUnavailable(ribbonApi, deepRes.error || "no metrics available");
      ribbonApi.className = "health-badge bg-slate-900";
      ribbonApi.textContent = "—";
    }
  }
  applyFreshness(document.getElementById("ribbonApiErrorRateFresh"), {
    asOf: deepRes.ok ? quoteAt : null,
    source: "/api/health/deep",
    surface: "health_ribbon",
    unavailable: deepRes.ok ? "status time missing" : "metrics unreachable",
  });
  if (ribbonValidation) {
    if (validation.exists) {
      clearUnavailable(ribbonValidation);
      const validOk = validation.passed === true;
      ribbonValidation.className = healthBadgeClass(validOk);
      ribbonValidation.textContent = validOk
        ? "Pass"
        : validation.passed === false
          ? "Fail"
          : safeText(validation.run_status || "Fail");
    } else {
      const noArtifactHint =
        state.publicConfig?.saas_mode
          ? "Run validate_all on a build host"
          : "run python scripts/validate_all.py";
      markUnavailable(ribbonValidation, `no artifact — ${noArtifactHint}`);
      ribbonValidation.className = "health-badge bg-slate-900";
      ribbonValidation.textContent = "No run";
    }
  }
  applyFreshness(document.getElementById("ribbonValidationFresh"), {
    asOf: validation.generated_at || null,
    source: "validation run",
    surface: "health_ribbon",
    budgetSec: 24 * 3600,
    unavailable: "no validation artifact",
  });
  setHealthRibbonTiles(authState, quoteOk, errRate, validation, deepPending);
  const probeHealth = deepRes?.data?.quote_health;
  const quoteHealth = probeHealth && typeof probeHealth === "object"
    ? {
        ...probeHealth,
        as_of: probeHealth.as_of || quoteProvenance?.as_of || null,
        fallback: probeHealth.fallback || quoteProvenance?.fallback || null,
      }
    : null;
  renderHealthRibbonSummary({
    authState,
    quoteOk,
    quoteHealth,
    deepReachable: deepRes.ok && !deepPending,
    lastScan: status?.last_scan,
    errRate,
    deepPending,
    validation,
  });
  const validationFailed = Boolean(validation.exists && validation.passed === false);
  const statusState = deepPending
    ? "loading"
    : validationFailed
      ? "partial"
      : authState === "connected" && quoteOk && errRate < 2.0
        ? "success"
        : authState === "disconnected" || !deepRes.ok
          ? "error"
          : "partial";
  setSystemStatusStrip(
    "statusDetailsStatusStrip",
    statusState,
    deepPending ? "Deep health probe still running." : "Detailed system status loaded.",
    deepPending
      ? `Auth ${authState} · quotes checking · API errors unverified.`
      : `Auth ${authState} · quotes ${quoteOk ? "healthy" : "degraded"} · API errors ${Number(errRate || 0).toFixed(1)}%.`,
  );
  paintSystemPanelSnapshot("statusDetailsSnapshot", "statusDetailsPanel", statusState, {
    hint: "Tokens · last scan · quotes · validation",
    kpis: [
      {
        label: "AUTH",
        sub: "broker session",
        value: authState === "connected" ? "ok" : authState === "unverified" ? "check" : "off",
        tone: authState === "connected" ? "success" : authState === "unverified" ? "warn" : "bad",
      },
      {
        label: "QUOTES",
        sub: "market data",
        value: deepPending ? "checking" : quoteOk ? "live" : "degraded",
        tone: deepPending ? "neutral" : quoteOk ? "success" : "warn",
      },
      {
        label: "API",
        sub: "error rate",
        value: deepPending || errRate == null ? "—" : `${errRate.toFixed(1)}%`,
        tone: deepPending || errRate == null ? "neutral" : errRate < 2 ? "success" : errRate < 8 ? "warn" : "bad",
      },
    ],
    lines: [
      deepPending ? "Deep health probe still running." : "Detailed system status loaded.",
      deepPending
        ? `Auth ${authState} · quotes checking · API errors unverified.`
        : `Auth ${authState} · quotes ${quoteOk ? "healthy" : "degraded"} · API errors ${Number(errRate || 0).toFixed(1)}%.`,
    ],
  });
  const quoteHealthPayload = deepRes?.data?.quote_health || {};
  const quoteHintRaw = safeText(quoteHealthPayload.operator_hint || quoteHealthPayload.reason || "").trim();
  lastHealthSnapshot = {
    authState,
    quoteOk,
    errRate,
    deepReachable: deepRes.ok && !deepPending,
    probeFailed: false,
    probeError: "",
    quoteHint: quoteHintRaw === "—" ? "" : quoteHintRaw,
    marketTokenOk: Boolean(status.market_token_ok),
    deepPending,
    validation,
  };
  updateSystemSummaryLanding();
  refreshSystemAlertBanner({ authState, quoteOk, errRate, deepPending });
  if (deepPending) {
    healthDeepPendingTries += 1;
    if (healthDeepPendingTries <= 8) {
      window.setTimeout(() => {
        void refreshStatus();
      }, 1500);
    }
  } else {
    healthDeepPendingTries = 0;
  }
  // Mark the ribbon container as success now that it has rendered real data.
  const ribbonContainer = document.getElementById("healthRibbon");
  if (ribbonContainer) ribbonContainer.setAttribute("data-async-state", "success");
  const scanSummary = status?.last_scan?.diagnostics_summary || {};
  const scanDiag = status?.last_scan?.diagnostics || {};
  prioritizeActionCenterFromHealth({
    authState,
    quoteOk,
    errRate: errRate == null ? 0 : errRate,
    validation,
    quoteHealth: deepRes?.data?.quote_health || null,
    deepPending,
    scanNotice: {
      blockers: Array.isArray(scanSummary.top_blockers) ? scanSummary.top_blockers : [],
      headline: scanSummary.headline || "",
      scanBlocked: Boolean(scanSummary.scan_blocked),
      signalsFound: status?.last_scan?.signals_found,
      watchlistSize: scanDiag.watchlist_size ?? scanSummary.funnel?.watchlist,
      dataQuality: scanSummary.data_quality || scanDiag.data_quality || "",
    },
  });
  if (authOk) {
    void trackFunnelMilestoneOnce(FUNNEL_EVENTS.AUTH_LINKED, {
      source: "status_health_check",
    });
  }
  updateHeroInfographic();
  refreshLandingFrameState();
  void maybeResumeLocalScanPolling();
  } catch (err) {
    const message = safeText(err?.message || err || "Status check failed.");
    lastHealthSnapshot = {
      ...lastHealthSnapshot,
      authState: "unknown",
      probeFailed: true,
      probeError: message,
    };
    todayBoot.scanError = message;
    logEvent({ kind: "system", severity: "error", message: `Status check failed: ${message}` });
  } finally {
    todayBoot.connectionPhase = lastHealthSnapshot.probeFailed ? "error" : "ready";
    if (todayBoot.scanPhase === "checking" || todayBoot.scanPhase === "timed_out" || lastHealthSnapshot.probeFailed) {
      todayBoot.scanPhase = lastHealthSnapshot.probeFailed ? "error" : "ready";
      todayBoot.scanError = lastHealthSnapshot.probeFailed
        ? lastHealthSnapshot.probeError || "Scan status did not load."
        : "";
    }
    paintTodayBoot();
  }
}

async function maybeResumeLocalScanPolling() {
  if (state.publicConfig?.saas_mode) return;
  if (localScanPollActive) return;
  const lifecycle = await api.get("/api/scan-lifecycle?view=summary", { timeoutMs: 20000 });
  if (!lifecycle.ok) return;
  const data = lifecycle.data || {};
  if (!scanStillWorking(data)) return;
  const jobId = safeText(data.job_id || "").trim();
  if (jobId && jobId === resumedLocalScanJobId) return;
  if (jobId) resumedLocalScanJobId = jobId;
  const scanBtn = document.getElementById("scanBtn");
  try {
    if (scanBtn) {
      scanBtn.disabled = true;
      scanBtn.textContent = "Scanning...";
    }
    paintTodayBoot();
    refreshLandingFrameState();
    await waitForScanCompletion();
  } finally {
    if (scanBtn) {
      scanBtn.disabled = false;
      scanBtn.textContent = "Run Scan";
    }
    paintTodayBoot();
    refreshLandingFrameState();
  }
}

function applyEntryTimingExperimentPreflight(preflight) {
  if (!preflight || typeof preflight !== "object") return;
  state.entryTimingScanPreflight = preflight;
  const scanBtn = document.getElementById("scanBtn");
  const needsRestart = preflight.needs_dashboard_restart === true;
  const needsRescan = preflight.stale_last_scan === true;
  const needsConfig = preflight.experiment_recommended && !preflight.experiment_env_ready && !preflight.experiment_env_file_ready;
  if (scanBtn) {
    if (needsRestart) {
      scanBtn.title = "Restart the dashboard to load experiment .env vars, then Run Scan.";
    } else if (needsRescan) {
      scanBtn.title = "Experiment env is loaded — Run Scan to refresh entry-timing shadow counters.";
    } else if (needsConfig) {
      scanBtn.title = "Run scripts/apply_entry_timing_experiment_env.py, restart server, then Run Scan.";
    } else {
      scanBtn.title = "";
    }
  }
  const warn = (preflight.warnings || [])[0];
  if (!warn) return;
  updateActionCenter({
    title: needsRestart
      ? "Restart dashboard for experiment env"
      : needsRescan
        ? "Run Scan for experiment evidence"
        : "Configure entry-timing experiment",
    message: warn,
    severity: "warn",
  });
}

async function refreshDecisionDashboard() {
  const freshEl = document.getElementById("decisionDashboardFresh");
  renderDecisionDashboardLoading();
  const out = await api.get("/api/decision-dashboard");
  if (!out.ok) {
    const msg = safeText(out.user_message || out.error || "Decision dashboard unavailable.");
    renderDecisionDashboardUnavailable(msg, () => refreshDecisionDashboard());
    [
      "decisionReliabilityState",
      "decisionPromotionState",
    ].forEach((id) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.className = "health-badge bg-slate-900";
      el.textContent = "Unknown";
      markUnavailable(el, msg);
    });
    [
      "decisionValidationStatus",
      "decisionSloStatus",
      "decisionLastScan",
      "decisionSignalsFound",
      "decisionStrategyLead",
      "decisionDataQuality",
      "decisionSignalEdgeState",
      "decisionEarlyStopConstraint",
      "decisionRankFilterShadow",
      "decisionEntryTimingExperiment",
      "decisionLatestPromotion",
      "decisionAblationStatus",
      "decisionAblationLift",
      "decisionAblationSummary",
    ].forEach((id) => markUnavailable(document.getElementById(id), msg));
    const ablationList = document.getElementById("decisionAblationTopList");
    if (ablationList) {
      ablationList.innerHTML = '<li class="muted">Strategy comparison unavailable.</li>';
    }
    applyFreshness(freshEl, {
      asOf: null,
      source: "/api/decision-dashboard",
      surface: "decision_dashboard",
      unavailable: msg,
    });
    return;
  }
  const stackArtifact = out.data?.signal_edge?.signal_stack_counterfactual || {};
  const artifactAt = typeof stackArtifact.generated_at === "string" && stackArtifact.generated_at
    ? stackArtifact.generated_at
    : null;
  state.lastDecisionDashboardAt = artifactAt;
  [
    "decisionReliabilityState",
    "decisionPromotionState",
    "decisionValidationStatus",
    "decisionSloStatus",
    "decisionLastScan",
    "decisionSignalsFound",
    "decisionStrategyLead",
    "decisionDataQuality",
    "decisionSignalEdgeState",
    "decisionEarlyStopConstraint",
    "decisionRankFilterShadow",
    "decisionEntryTimingExperiment",
    "decisionLatestPromotion",
    "decisionAblationStatus",
    "decisionAblationLift",
    "decisionAblationSummary",
  ].forEach((id) => clearUnavailable(document.getElementById(id)));
  renderDecisionDashboard(out.data || {});
  applyEntryTimingExperimentPreflight(out.data?.scan_preflight || null);
  const provenance = out.data?.provenance;
  const provenanceAsOf = provenance && typeof provenance.as_of === "string" ? provenance.as_of : artifactAt;
  state.lastDecisionDashboardAt = provenanceAsOf;
  applyFreshness(freshEl, {
    asOf: provenanceAsOf,
    source: (provenance && provenance.source) || stackArtifact.artifact || "signal_stack_counterfactual",
    surface: "decision_dashboard",
    unavailable: "artifact date missing",
    budgetSec: provenance && Number(provenance.stale_after_sec) > 0 ? Number(provenance.stale_after_sec) : undefined,
  });
  let provenanceHost = document.getElementById("decisionDashboardProvenance");
  if (!provenanceHost && freshEl?.parentElement) {
    provenanceHost = document.createElement("div");
    provenanceHost.id = "decisionDashboardProvenance";
    provenanceHost.className = "provenance-host";
    freshEl.insertAdjacentElement("beforebegin", provenanceHost);
  }
  applyProvenance(provenanceHost, provenance);
}

function _setAblationStatusUi(statusText, metaText) {
  const statusEl = document.getElementById("ablationCycleStatus");
  const metaEl = document.getElementById("ablationCycleMeta");
  if (statusEl) statusEl.textContent = statusText;
  if (metaEl) metaEl.textContent = metaText;
}

function _syncAblationButtons(running) {
  const runBtn = document.getElementById("ablationCycleBtn");
  if (!runBtn) return;
  const hostedBlocked = state.publicConfig?.ablation_writes_enabled === false;
  runBtn.disabled = hostedBlocked || Boolean(running);
  if (hostedBlocked) {
    runBtn.textContent = "Local operator only";
    return;
  }
  runBtn.textContent = running ? "Strategy test running…" : "Run strategy comparison";
}

async function refreshAblationCycleStatus({ quiet = false } = {}) {
  if (state.publicConfig?.ablation_writes_enabled === false) {
    _setAblationStatusUi(
      "Status: local operator only",
      "Hosted mode does not run in-process strategy comparison.",
    );
    _syncAblationButtons(false);
    return;
  }
  const out = await api.get("/api/ablation/status");
  if (!out.ok) {
    _setAblationStatusUi("Status: unknown", safeText(out.error || "Strategy test status unavailable."));
    if (!quiet) {
      updateActionCenter({
        title: "Strategy test unavailable",
        message: safeText(out.error || "Could not load strategy test status."),
        severity: "warn",
      });
    }
    _syncAblationButtons(false);
    return;
  }
  const data = out.data || {};
  const runStatus = safeText(data.run_status || "idle").toLowerCase();
  const running = Boolean(data.running) || runStatus === "running";
  const report = data.latest_report || {};
  const summary = report.summary || {};
  const passCount = Number(summary.pass_count ?? 0);
  const failCount = Number(summary.fail_count ?? 0);
  const best = report.best || {};
  const bestId = safeText(best.variant_id || "—");
  const bestLiftRaw = Number(best.relative_lift_vs_baseline);
  const bestLift = Number.isFinite(bestLiftRaw) ? `${bestLiftRaw >= 0 ? "+" : ""}${(bestLiftRaw * 100).toFixed(1)}%` : "—";
  const startedAt = safeText(data.started_at || "");
  const finishedAt = safeText(data.finished_at || "");
  const stamp = running ? startedAt : finishedAt;
  const when = stamp ? ` (${timeAgo(stamp)})` : "";
  _setAblationStatusUi(
    `Status: ${runStatus}${when}`,
    report.exists
      ? `Best ${bestId} ${bestLift} | pass ${passCount}, fail ${failCount}`
      : "No ablation report artifact yet."
  );
  _syncAblationButtons(running);
  if (running) {
    if (!_ablationCyclePollTimer) {
      _ablationCyclePollTimer = window.setInterval(() => {
        void refreshAblationCycleStatus({ quiet: true });
      }, 5000);
    }
  } else if (_ablationCyclePollTimer) {
    window.clearInterval(_ablationCyclePollTimer);
    _ablationCyclePollTimer = null;
  }
  if (_lastAblationRunStatus === "running" && runStatus !== "running") {
    void refreshDecisionDashboard();
    if (!quiet) {
      const msg = runStatus === "completed" ? "Strategy comparison completed." : "Strategy comparison finished with issues.";
      updateActionCenter({ title: "Strategy comparison", message: msg, severity: runStatus === "completed" ? "success" : "warn" });
    }
  }
  _lastAblationRunStatus = runStatus;
}

async function runAblationCycle() {
  if (state.publicConfig?.ablation_writes_enabled === false) {
    _setAblationStatusUi(
      "Status: local operator only",
      "Hosted mode does not run in-process strategy comparison.",
    );
    _syncAblationButtons(false);
    return;
  }
  const btn = document.getElementById("ablationCycleBtn");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "Starting...";
  }
  try {
    const out = await api.post("/api/ablation/run", {});
    if (!out.ok) {
      const msg = safeText(out.error || "Could not start ablation cycle.");
      _setAblationStatusUi("Status: failed_to_start", msg);
      updateActionCenter({ title: "Strategy comparison failed to start", message: msg, severity: "error" });
      return;
    }
    const d = out.data || {};
    if (d.already_running) {
      updateActionCenter({
        title: "Strategy test already running",
        message: "A previous run is still in progress.",
        severity: "info",
      });
    } else {
      updateActionCenter({
        title: "Strategy comparison started",
        message: "Running parameter sweep and report scoring in the background.",
        severity: "success",
      });
    }
    await refreshAblationCycleStatus({ quiet: true });
  } catch (e) {
    const msg = safeText(String(e));
    _setAblationStatusUi("Status: error", msg);
    updateActionCenter({ title: "Strategy comparison error", message: msg, severity: "error" });
  } finally {
    _syncAblationButtons(_lastAblationRunStatus === "running");
  }
}

let localScanPollActive = false;
let resumedLocalScanJobId = null;

function readScanOptionsFromForm() {
  const studio = readScanStudioBody();
  if (studio.error) {
    showToast(studio.error, "error", 4000);
    updateActionCenter({ title: "Scan options", message: studio.error, severity: "warn" });
    return false;
  }
  state.scanRunOptions = studio.body && typeof studio.body === "object" ? studio.body : {};
  return true;
}

function strategySummaryFromSignals(signals) {
  const rows = Array.isArray(signals) ? signals : [];
  const counts = {};
  rows.forEach((sig) => {
    const attr = sig?.strategy_attribution;
    const name = String((attr && attr.top_live) || "unknown");
    counts[name] = (counts[name] || 0) + 1;
  });
  const ranked = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  const dominant = ranked[0]?.[0] || "—";
  const dominantCount = ranked[0]?.[1] || 0;
  return {
    dominant_live_strategy: dominant,
    dominant_count: dominantCount,
    total_ranked: rows.length,
    counts: Object.fromEntries(ranked),
  };
}

async function waitForSaaScanCompletion(taskId) {
  const isGatewayLikeFailure = (out) => {
    const err = safeText(out?.error || "").toLowerCase();
    const statusCode = Number(out?.status || 0);
    return statusCode === 502 || err.includes("invalid json response (502)") || err.includes("bad gateway");
  };
  const pollScanStatus = async () => {
    const primary = await api.get(`/api/scan-lifecycle?task_id=${encodeURIComponent(taskId)}`);
    if (primary.ok) return primary;
    const fallback = await api.get(`/api/scan/${encodeURIComponent(taskId)}`);
    if (fallback.ok) {
      const d = fallback.data || {};
      return {
        ok: true,
        data: {
          status: d.status,
          result: d.result,
          worker_queue: d.worker_queue,
        },
      };
    }
    const errParts = [primary.error, fallback.error].filter(Boolean);
    return {
      ok: false,
      status: primary.status || fallback.status,
      error: errParts.join(" | ") || "Scan status unavailable.",
    };
  };
  const maxPolls = 400;
  const metaEl = document.getElementById("scanMeta");
  let firstPendingAt = null;
  let workerHintShown = false;
  let transientGatewayFailures = 0;
  let unknownStatusStreak = 0;
  setJobProgress("scanJobProgress", "scanJobProgressLabel", 0.05, "Queued…");
  for (let i = 0; i < maxPolls; i++) {
    const status = await pollScanStatus();
    if (!status.ok) {
      if (isGatewayLikeFailure(status) && transientGatewayFailures < 12) {
        transientGatewayFailures += 1;
        metaEl.textContent = "Scan status endpoint temporarily unavailable… retrying.";
        updateActionCenter({
          title: "Scan Polling Retrying",
          message: "Temporary gateway error while checking task status. Retrying automatically.",
          severity: "warn",
        });
        await new Promise((r) => setTimeout(r, Math.min(2000 * transientGatewayFailures, 12000)));
        continue;
      }
      metaEl.textContent = "Scan failed.";
      updateTopStrategyChip(null);
      logEvent({ kind: "scan", severity: "error", message: `Scan task status failed: ${status.error}` });
      updateActionCenter({ title: "Scan Failed", message: status.error, severity: "error" });
      return;
    }
    transientGatewayFailures = 0;
    const data = status.data || {};
    const celeryStatus = safeText(data.status || "").toLowerCase();
    if (celeryStatus === "pending" || celeryStatus === "received") {
      if (firstPendingAt === null) firstPendingAt = Date.now();
      // Distinguish "worker is reachable but busy with another scan" from
      // "no worker is consuming the queue". A reachable worker with an active
      // or reserved task means we're simply queued behind a running scan, so
      // the "start a worker" hint would be misleading.
      const wq = data.worker_queue || {};
      const busyHint = wq.busy_hint && typeof wq.busy_hint === "object" ? wq.busy_hint : {};
      const workerReachable = wq.inspect_available === true && wq.inspect_error !== true;
      const workerBusy =
        wq.worker_busy === true ||
        busyHint.busy === true ||
        (workerReachable && (safeNum(wq.active_total, 0) + safeNum(wq.reserved_total, 0)) > 0);
      metaEl.textContent = workerBusy
        ? "Scan queued… worker is busy finishing another scan."
        : "Scan queued… waiting for worker.";
      setJobProgress(
        "scanJobProgress",
        "scanJobProgressLabel",
        0.12,
        workerBusy ? "Queued — worker busy" : "Queued — waiting for worker",
      );
      const queuedMs = Date.now() - firstPendingAt;
      if (workerBusy) {
        // Healthy queueing behind an in-flight scan — no operator action needed.
        updateActionCenter({
          title: "Scan Queued",
          message:
            "A worker is busy finishing another scan. Yours is next in line and this page will update automatically when it runs.",
          severity: "info",
        });
      } else if (queuedMs > 50_000 && !workerHintShown) {
        workerHintShown = true;
        metaEl.textContent =
          "Still queued — no worker is consuming the \"scan\" queue. Confirm the Celery worker is running and shares the app's REDIS_URL.";
        updateActionCenter({
          title: "Scan waiting for worker",
          message:
            "No worker has picked this up. Ensure a Celery worker is running with: celery -A webapp.tasks worker -Q scan,orders,celery — using the same REDIS_URL as the app.",
          severity: "warn",
        });
      } else {
        updateActionCenter({
          title: "Scan Queued",
          message: "Task is waiting for a worker. This page will update when results are ready.",
          severity: "info",
        });
      }
      await new Promise((r) => setTimeout(r, 5000));
      continue;
    }
    firstPendingAt = null;
    if (celeryStatus === "started" || celeryStatus === "retry") {
      unknownStatusStreak = 0;
      metaEl.textContent = "Scan running…";
      setJobProgress("scanJobProgress", "scanJobProgressLabel", 0.55, "Running scan…");
      updateActionCenter({
        title: "Scan Running",
        message: "Scan task is executing. Results will appear below when finished.",
        severity: "info",
      });
      await new Promise((r) => setTimeout(r, 7000));
      continue;
    }
    if (celeryStatus === "success") {
      unknownStatusStreak = 0;
      const result = data.result;
      if (!result || typeof result !== "object") {
        metaEl.textContent = "Scan failed.";
        updateTopStrategyChip(null);
        const raw = typeof result === "string" ? result : "Invalid task result.";
        logEvent({ kind: "scan", severity: "error", message: raw });
        updateActionCenter({ title: "Scan Failed", message: raw, severity: "error" });
        return;
      }
      if (result.ok === false) {
        metaEl.textContent = "Scan failed.";
        updateTopStrategyChip(null);
        const errMsg = safeText(result.error || "Scan task returned error.");
        logEvent({ kind: "scan", severity: "error", message: errMsg });
        updateActionCenter({ title: "Scan Failed", message: errMsg, severity: "error" });
        return;
      }
      const jobId = result.job_id;
      let listOut;
      if (jobId) {
        listOut = await api.get(`/api/scan-results?limit=5000&job_id=${encodeURIComponent(jobId)}`);
      } else {
        listOut = { ok: false, error: "Missing job_id in scan result." };
      }
      if (!listOut.ok) {
        metaEl.textContent = "Scan finished but results could not be loaded.";
        updateTopStrategyChip(null);
        logEvent({ kind: "scan", severity: "error", message: `Scan results failed: ${listOut.error}` });
        updateActionCenter({ title: "Scan Results Failed", message: listOut.error, severity: "error" });
        return;
      }
      const rows = Array.isArray(listOut.data) ? listOut.data : [];
      const signals = rows.map((r) => signalFromScanResultRow(r)).filter((p) => p && typeof p === "object");
      const tableRows = applyScanResponseSignals({
        signals,
        shortlist_signals: result.shortlist_signals,
      });
      const diag = result.diagnostics || {};
      const headline = diagnosticsHeadline(diag);
      const n = safeNum(result.signals_found, signals.length);
      const strat =
        result.strategy_summary && typeof result.strategy_summary === "object"
          ? result.strategy_summary
          : strategySummaryFromSignals(signals);
      metaEl.textContent =
        (headline || buildScanMeta(signals, n)) + formatStrategySummary(strat);
      updateTopStrategyChip(strat);
      const scanAt = scanAsOfFrom(result);
      if (scanAt) state.lastScanAt = scanAt;
      state.lastScanProvenance = result.provenance || result.last_scan?.provenance || state.lastScanProvenance;
      renderDiagnostics(diag);
      renderScanRows(tableRows);
      logEvent({
        kind: "scan",
        severity: "info",
        message: `Scan complete (SaaS): ${n} signal(s), task ${safeText(taskId).slice(0, 12)}…`,
      });
      void trackFunnelMilestoneOnce(FUNNEL_EVENTS.FIRST_SCAN, {
        transport: "saas_celery",
        signals_found: n,
      });
      updateActionCenter(scanCompletionNotice(result, n));
      setJobProgress("scanJobProgress", "scanJobProgressLabel", 1, "Complete");
      return;
    }
    if (celeryStatus === "failure" || celeryStatus === "revoked") {
      unknownStatusStreak = 0;
      metaEl.textContent = "Scan failed.";
      updateTopStrategyChip(null);
      const res = data.result;
      let errMsg = "Scan task failed.";
      if (typeof res === "string") errMsg = res;
      else if (res && typeof res === "object")
        errMsg = safeText(res.error || res.message || res.exc_message || res.user_message || "Request failed — retry");
      logEvent({ kind: "scan", severity: "error", message: errMsg });
      updateActionCenter({ title: "Scan Failed", message: errMsg, severity: "error" });
      setJobProgress("scanJobProgress", "scanJobProgressLabel", 0, "");
      return;
    }
    if (celeryStatus === "unknown" || !celeryStatus) {
      unknownStatusStreak += 1;
      if (unknownStatusStreak >= 6) {
        const inspectError = safeText((data.worker_queue || {}).inspect_error || "");
        const statusError = safeText(data.status_error || "");
        const details = [statusError, inspectError].filter(Boolean).join(" | ");
        const msg =
          details ||
          "Task status remained unknown. Verify Redis/Celery backend connectivity and refresh once workers are healthy.";
        metaEl.textContent = "Scan status is unavailable.";
        updateTopStrategyChip(null);
        logEvent({ kind: "scan", severity: "error", message: `Scan polling stopped: ${msg}` });
        updateActionCenter({
          title: "Scan Status Unavailable",
          message: msg,
          severity: "error",
        });
        setJobProgress("scanJobProgress", "scanJobProgressLabel", 0, "");
        return;
      }
      metaEl.textContent = "Scan status unavailable… retrying.";
      updateActionCenter({
        title: "Scan Status Pending",
        message: "Status backend is not ready yet. Retrying automatically.",
        severity: "warn",
      });
      await new Promise((r) => setTimeout(r, 5000));
      continue;
    }
    unknownStatusStreak = 0;
    await new Promise((r) => setTimeout(r, 5000));
  }
  metaEl.textContent = "Scan still running. Use Refresh to check progress.";
  updateTopStrategyChip(null);
  logEvent({ kind: "scan", severity: "warn", message: "SaaS scan polling window ended." });
  updateActionCenter({
    title: "Scan Still Running",
    message: "Polling window ended. Use Refresh All to check task status.",
    severity: "warn",
  });
}

async function runScan() {
  const btn = document.getElementById("scanBtn");
  const scanMetaEl = document.getElementById("scanMeta");
  if (!readScanOptionsFromForm()) return;
  const scanStartMeta = scanStudioProgressLabel();
  const mode = getScanMode();
  const profile = getScanModeProfile(mode);
  btn.disabled = true;
  btn.textContent = "Scanning...";
  setJobProgress("scanJobProgress", "scanJobProgressLabel", 0, "");
  setLoading({ scan: scanStartMeta });
  setScanStatusLoading(
    "Scan running.",
    `${profile.label} mode · score >= ${profile.minScore} · volume >= ${profile.minVolumeRatio.toFixed(1)}.`,
  );
  trackUiEvent("scan_started", { mode });
  updateActionCenter({
    title: "Scan Running",
    message: `${profile.label} scan running (score >= ${profile.minScore}, vol ratio >= ${profile.minVolumeRatio.toFixed(1)}).`,
    severity: "info",
  });
  const pf = state.entryTimingScanPreflight;
  if (pf?.experiment_recommended && !pf?.experiment_env_ready) {
    logEvent({
      kind: "scan",
      severity: "warn",
      message: (pf.warnings || [])[0] || "Entry-timing experiment env not ready; shadow compare will skip.",
    });
  }
  try {
    const baseScanBody =
      state.scanRunOptions && typeof state.scanRunOptions === "object"
        ? state.scanRunOptions
        : {};
    const scanBody = mergeScanRunOptionsWithMode(baseScanBody);
    state.scanRowsExpanded = false;
    state.scanFunnelFilter = null;
    const out = await api.post("/api/scan?async_mode=true", scanBody);
    if (!out.ok) {
      scanMetaEl.textContent = "Scan failed.";
      updateTopStrategyChip(null);
      logEvent({ kind: "scan", severity: "error", message: out.error });
      setScanStatusError("Scan failed.", out.user_message || out.error || "Check API logs and retry.");
      updateActionCenter({ title: "Scan Failed", message: out.error, severity: "error" });
      return;
    }
    const d = out.data || {};
    if (d.task_id) {
      const wq = d.worker_queue || {};
      const qBusy =
        wq.inspect_available && (wq.reserved_total != null || wq.active_total != null)
          ? safeNum(wq.reserved_total, 0) + safeNum(wq.active_total, 0)
          : null;
      const qPart = qBusy !== null ? ` · worker backlog ~${qBusy}` : "";
      const limPart =
        d.daily_scan_limit != null ? ` · daily scan quota ${safeNum(d.daily_scan_limit, 0)}/24h` : "";
      logEvent({
        kind: "scan",
        severity: "info",
        message: `Scan queued (task ${safeText(d.task_id).slice(0, 12)}…)${qPart}${limPart}.`,
      });
      await waitForSaaScanCompletion(d.task_id);
      await refreshStatus();
      return;
    }
    if (d.status === "running") {
      logEvent({
        kind: "scan",
        severity: "info",
        message: d.started ? "Scan started in background." : "Scan already running; monitoring progress.",
      });
      await waitForScanCompletion();
      await refreshStatus();
      return;
    }
    if (d.signals) {
      const tableRows = applyScanResponseSignals(d);
      const headline = diagnosticsHeadline(d.diagnostics_summary || d.diagnostics || {});
      scanMetaEl.textContent =
        (headline || buildScanMeta(state.latestSignals, d.signals_found)) + formatStrategySummary(d.strategy_summary);
      updateTopStrategyChip(d.strategy_summary);
      const scanAt = scanAsOfFrom(d);
      if (scanAt) state.lastScanAt = scanAt;
      state.lastScanProvenance = d.provenance || d.last_scan?.provenance || null;
      renderDiagnostics(d.diagnostics || d.diagnostics_summary || {});
      renderScanRows(tableRows);
      logEvent({ kind: "scan", severity: "info", message: `Scan complete: ${d.signals_found} signal(s).` });
      void trackFunnelMilestoneOnce(FUNNEL_EVENTS.FIRST_SCAN, {
        transport: state.publicConfig?.saas_mode ? "saas_inline" : "local",
        signals_found: safeNum(d.signals_found, state.latestSignals.length),
      });
      updateActionCenter(scanCompletionNotice(d, d.signals_found));
      return;
    }
    scanMetaEl.textContent = "Unexpected scan response; try Refresh or check API version.";
    updateTopStrategyChip(null);
    logEvent({ kind: "scan", severity: "warn", message: "Scan POST returned ok but unrecognized payload." });
    updateActionCenter({
      title: "Scan",
      message: "Unexpected response from server. Try Refresh All.",
      severity: "warn",
    });
  } finally {
    btn.disabled = false;
    btn.textContent = "Run Scan";
    if (scanMetaEl && scanMetaEl.textContent === scanStartMeta) {
      scanMetaEl.textContent = "No scan run yet.";
      setOperationsStatusStrip(
        "scanStatusStrip",
        "empty",
        "No scan yet.",
        "Run scan to populate candidates, blockers, and data quality.",
      );
      updateActionCenter({
        title: "Scan",
        message: "Scan did not start. Check connection and try again.",
        severity: "warn",
      });
    }
  }
}

function scanStillWorking(data) {
  const status = safeText(data?.status).toLowerCase();
  if (status === "running" || status === "queued") return true;
  // The server used to mark a live full-universe scan failed at 60 minutes.
  // The worker can still finish and write completed after that message.
  const err = safeText(data?.error).toLowerCase();
  return status === "failed" && err.includes("watchdog timeout");
}

async function waitForScanCompletion() {
  if (localScanPollActive) {
    return;
  }
  localScanPollActive = true;
  paintTodayBoot();
  refreshLandingFrameState();
  // 5s polls for 3 hours. A full SP1500 scan can run past 90 minutes; the old
  // 30-minute window stopped the page while the worker was still going.
  const maxPolls = 2160;
  const metaEl = document.getElementById("scanMeta");
  let unknownStatusStreak = 0;
  let transientFailures = 0;
  try {
  for (let i = 0; i < maxPolls; i++) {
    // Bounded per-poll timeout: a heavy in-process scan can make the single
    // web instance slow to answer status checks. Abort a stuck poll and retry
    // rather than letting the default client timeout surface as a hard failure.
    const status = await api.get("/api/scan-lifecycle?view=summary", { timeoutMs: 60000 });
    if (!status.ok) {
      // The scan keeps running on the server even when a status poll fails
      // (timeout, gateway blip, transient network). Treat these as transient
      // and keep polling so a busy server doesn't abort the whole scan UX.
      const errText = safeText(status.error || "").toLowerCase();
      const statusCode = Number(status.status || 0);
      const looksTransient =
        errText.includes("timed out") ||
        errText.includes("timeout") ||
        errText.includes("gateway") ||
        errText.includes("failed to fetch") ||
        errText.includes("networkerror") ||
        errText.includes("load failed") ||
        statusCode === 502 ||
        statusCode === 503 ||
        statusCode === 504;
      transientFailures += 1;
      if (looksTransient && transientFailures <= 60) {
        metaEl.textContent = "Scan running… (server busy, status check slow — retrying)";
        updateActionCenter({
          title: "Scan Running",
          message:
            "The server is busy running your scan, so status checks are slow. Still working — this page will update when results are ready.",
          severity: "info",
        });
        await new Promise((r) => setTimeout(r, Math.min(3000 + transientFailures * 1000, 12000)));
        continue;
      }
      metaEl.textContent = "Scan failed.";
      updateTopStrategyChip(null);
      logEvent({ kind: "scan", severity: "error", message: `Scan status failed: ${status.error}` });
      updateActionCenter({ title: "Scan Status Failed", message: status.error, severity: "error" });
      return;
    }
    transientFailures = 0;
    const data = status.data || {};
    if (scanStillWorking(data)) {
      unknownStatusStreak = 0;
      updateTopStrategyChip(null);
      const elapsed = data.elapsed_seconds ?? (
        data.started_at ? Math.max(0, Math.floor((Date.now() - Date.parse(data.started_at)) / 1000)) : null
      );
      const watchdogHold = safeText(data.status).toLowerCase() === "failed";
      metaEl.textContent = elapsed !== null
        ? `Scan running... ${elapsed}s elapsed`
        : "Scan running...";
      updateActionCenter({
        title: watchdogHold ? "Scan Still Working" : "Scan Running",
        message: watchdogHold
          ? (elapsed !== null
            ? `Status timer elapsed at ${elapsed}s, but this scan is still running. Results will show up when it finishes.`
            : "Status timer elapsed, but this scan is still running. Results will show up when it finishes.")
          : (elapsed !== null
            ? `Local scan in progress (${elapsed}s elapsed). Results will appear when complete.`
            : "Local scan in progress. Results will appear when complete."),
        severity: "info",
      });
      await new Promise((r) => setTimeout(r, 5000));
      continue;
    }
    if (data.status === "completed") {
      unknownStatusStreak = 0;
      const detail = await api.get("/api/scan-lifecycle", { timeoutMs: 60000 });
      const full = detail.ok && detail.data ? detail.data : data;
      const tableRows = applyScanResponseSignals(full);
      const headline = diagnosticsHeadline(full.diagnostics_summary || full.diagnostics || {});
      metaEl.textContent =
        (headline || buildScanMeta(state.latestSignals, full.signals_found ?? state.latestSignals.length))
        + formatStrategySummary(full.strategy_summary);
      updateTopStrategyChip(full.strategy_summary);
      const scanAt = scanAsOfFrom(full);
      if (scanAt) state.lastScanAt = scanAt;
      state.lastScanProvenance = full.provenance || full.last_scan?.provenance || null;
      renderDiagnostics(full.diagnostics_summary || full.diagnostics || {});
      renderScanRows(tableRows);
      logEvent({ kind: "scan", severity: "info", message: `Scan complete: ${full.signals_found ?? state.latestSignals.length} signal(s).` });
      void trackFunnelMilestoneOnce(FUNNEL_EVENTS.FIRST_SCAN, {
        transport: "local_polling",
        signals_found: safeNum(full.signals_found, state.latestSignals.length),
      });
      updateActionCenter(
        scanCompletionNotice(full, full.signals_found ?? state.latestSignals.length),
      );
      void refreshDecisionDashboard();
      return;
    }
    if (data.status === "failed") {
      unknownStatusStreak = 0;
      metaEl.textContent = "Scan failed.";
      updateTopStrategyChip(null);
      const errMsg = data.error || "unknown error";
      logEvent({ kind: "scan", severity: "error", message: errMsg });
      updateActionCenter({ title: "Scan Failed", message: errMsg, severity: "error" });
      return;
    }
    if (data.status === "idle" && data.last_scan) {
      unknownStatusStreak = 0;
      metaEl.textContent = `Last scan: ${data.last_scan.signals_found ?? 0} signal(s).`;
      updateTopStrategyChip(data.last_scan.strategy_summary || null);
      updateActionCenter({
        title: "Scan Idle",
        message: `No active scan. Last run: ${data.last_scan.signals_found ?? 0} signal(s).`,
        severity: "info",
      });
      return;
    }
    if (data.status === "unknown" || !safeText(data.status)) {
      unknownStatusStreak += 1;
      if (unknownStatusStreak >= 6) {
        const errMsg = safeText(data.error || data.status_error || "Local scan status remained unknown.");
        metaEl.textContent = "Scan status is unavailable.";
        updateTopStrategyChip(null);
        logEvent({ kind: "scan", severity: "error", message: errMsg });
        updateActionCenter({ title: "Scan Status Unavailable", message: errMsg, severity: "error" });
        return;
      }
      metaEl.textContent = "Scan status unavailable… retrying.";
      updateActionCenter({
        title: "Scan Status Pending",
        message: "Waiting for scan lifecycle status to stabilize.",
        severity: "warn",
      });
      await new Promise((r) => setTimeout(r, 3000));
      continue;
    }
    unknownStatusStreak = 0;
    await new Promise((r) => setTimeout(r, 2000));
  }
  metaEl.textContent = "Scan still running. Use Refresh to check progress.";
  updateTopStrategyChip(null);
  logEvent({ kind: "scan", severity: "warn", message: "Scan still running in background; polling window ended." });
  updateActionCenter({
    title: "Scan Still Running",
    message: "Polling window ended. Use Refresh All to check progress.",
    severity: "warn",
  });
  } finally {
    localScanPollActive = false;
    paintTodayBoot();
    refreshLandingFrameState();
  }
}

function openQueueScanDialog(sig) {
  const dialog = document.getElementById("queueScanDialog");
  const headline = document.getElementById("queueScanHeadline");
  const qty = document.getElementById("queueScanQty");
  const note = document.getElementById("queueScanNote");
  if (!dialog || !sig) return;
  const holds = stageHoldReasons(sig);
  if (!isScanSignalStageable(sig) || holds.length) {
    const reasons = formatFilterReasons(sig._filter_reasons);
    const hint = holds[0] || (reasons.length ? reasons[0] : "Signal did not pass current scan gates.");
    logEvent({ kind: "trade", severity: "warn", message: `Cannot stage filtered candidate: ${hint}` });
    updateActionCenter({
      title: "Cannot stage",
      message: hint,
      severity: "warn",
    });
    return;
  }
  state.queueScanDraft = sig;
  const t = sig.ticker || sig.symbol || "?";
  if (headline) {
    const px = sig.price ?? sig.current_price;
    headline.textContent = `${t} · last price ${px != null ? formatMoney(px) : "—"}`;
  }
  if (qty) qty.value = "";
  if (note) note.value = "Queued from scan table";
  void loadQueueScanChecklist(sig);
  dialog.showModal();
}

async function loadQueueScanChecklist(sig) {
  const host = document.getElementById("queueScanChecklist");
  if (!host) return;
  const ticker = safeText(sig?.ticker || sig?.symbol || "").trim();
  if (!ticker) {
    host.innerHTML = "";
    return;
  }
  host.innerHTML = `<p class="muted">Loading pre-stage checklist…</p>`;
  const out = await api.get(`/api/decision-card/${encodeURIComponent(ticker)}`);
  if (!out.ok || !out.data) {
    host.innerHTML = `<p class="muted warn-text">Checklist unavailable: ${escapeHtml(safeText(out.error || "unknown"))}</p>`;
    return;
  }
  const checklist = out.data.checklist || {};
  const blocked = Boolean(checklist.blocked);
  const reasons = Array.isArray(checklist.block_reasons_plain)
    ? checklist.block_reasons_plain
    : Array.isArray(checklist.block_reasons)
      ? checklist.block_reasons
      : [];
  const prov = renderSignalProvenanceChip(sig);
  const stageable = isScanSignalStageable(sig);
  const items = [
    { ok: !sig.used_fallback_data, label: "Using primary market data (not a fallback feed)" },
    { ok: stageable, label: "Passed current scan filters" },
    { ok: !blocked, label: "Pre-trade safety checklist is clear" },
    {
      ok: safeText((sig.advisory || {}).confidence_bucket || "").toLowerCase() !== "low",
      label: "Advisory confidence is not low",
    },
    { ok: true, label: `Data source: ${prov.replace(/<[^>]+>/g, "")}` },
  ];
  host.innerHTML = `
    <div class="queue-scan-checklist ${blocked ? "queue-scan-checklist--blocked" : ""}">
      <strong>Before you queue</strong>
      <ul>${items
        .map(
          (it) =>
            `<li class="${it.ok ? "check-ok" : "check-fail"}">${it.ok ? "✓" : "✗"} ${escapeHtml(it.label)}</li>`,
        )
        .join("")}</ul>
      ${
        reasons.length
          ? `<p class="muted small">Issues to fix first: ${escapeHtml(reasons.slice(0, 3).join("; "))}</p>`
          : ""
      }
    </div>
  `;
  const confirmBtn = document.getElementById("queueScanConfirmBtn");
  if (confirmBtn) {
    const canStage = stageable && !blocked;
    confirmBtn.disabled = !canStage;
    confirmBtn.textContent = canStage ? "Add to queue" : "Can't queue yet";
    if (!stageable) {
      confirmBtn.title = "This candidate did not pass scan filters.";
    } else if (blocked) {
      confirmBtn.title = "Fix the checklist issues above before queuing.";
    } else {
      confirmBtn.title = "Add to Pending approvals for review.";
    }
  }
}

function closeQueueScanDialog() {
  const dialog = document.getElementById("queueScanDialog");
  state.queueScanDraft = null;
  dialog?.close();
}

async function confirmQueueScanDialog() {
  const sig = state.queueScanDraft;
  if (!sig) {
    closeQueueScanDialog();
    return;
  }
  const confirmHolds = stageHoldReasons(sig);
  if (!isScanSignalStageable(sig) || confirmHolds.length) {
    logEvent({ kind: "trade", severity: "warn", message: "Cannot stage a filtered scan candidate." });
    updateActionCenter({
      title: "Cannot stage",
      message: confirmHolds[0] || "Only a clear tradeable row can be added to pending.",
      severity: "warn",
    });
    return;
  }
  const qtyRaw = document.getElementById("queueScanQty")?.value?.trim();
  const note = document.getElementById("queueScanNote")?.value?.trim() || "Queued from scan table";
  let qty = null;
  if (qtyRaw) {
    const n = parseInt(qtyRaw, 10);
    if (!Number.isFinite(n) || n < 1) {
      logEvent({ kind: "trade", severity: "warn", message: "Enter a positive whole number for quantity, or leave blank for auto sizing." });
      return;
    }
    qty = n;
  }
  const btn = document.getElementById("queueScanConfirmBtn");
  if (btn) btn.disabled = true;
  const payload = {
    ticker: sig.ticker || sig.symbol,
    price: sig.price ?? sig.current_price ?? null,
    signal: sig,
    note,
  };
  if (qty != null) payload.qty = qty;
  const out = await api.post("/api/pending-trades", payload);
  if (!out.ok) {
    logEvent({ kind: "trade", severity: "error", message: `Queue failed: ${out.error}` });
    updateActionCenter({ title: "Queue failed", message: out.error, severity: "error" });
  } else {
    logEvent({ kind: "trade", severity: "info", message: `Queued ${payload.ticker} (${out.data.id})` });
    trackUiEvent("trade_staged", { source: "queue_scan_dialog" });
    void trackFunnelMilestoneOnce(FUNNEL_EVENTS.FIRST_PENDING_TRADE, {
      source: "queue_scan_dialog",
      ticker: safeText(payload.ticker),
    });
    prefillResearchTicker(payload.ticker, { overwrite: true });
    updateActionCenter({ title: "Staged for approval", message: `${payload.ticker} added to pending queue.`, severity: "success" });
    await refreshPending();
    closeQueueScanDialog();
  }
  if (btn) btn.disabled = false;
}

async function submitManualPendingTrade() {
  const tEl = document.getElementById("manualPendingTicker");
  const qEl = document.getElementById("manualPendingQty");
  const nEl = document.getElementById("manualPendingNote");
  const ticker = (tEl?.value || "").trim().toUpperCase();
  if (!ticker) {
    logEvent({ kind: "trade", severity: "warn", message: "Enter a ticker to stage a trade." });
    return;
  }
  let qty = null;
  const qRaw = (qEl?.value || "").trim();
  if (qRaw) {
    const n = parseInt(qRaw, 10);
    if (!Number.isFinite(n) || n < 1) {
      logEvent({ kind: "trade", severity: "warn", message: "Quantity must be a positive whole number, or leave blank for auto sizing." });
      return;
    }
    qty = n;
  }
  const note = (nEl?.value || "").trim() || "Manual staging from dashboard";
  const btn = document.getElementById("manualPendingBtn");
  if (btn) btn.disabled = true;
  const payload = { ticker, note };
  if (qty != null) payload.qty = qty;
  const out = await api.post("/api/pending-trades", payload);
  if (!out.ok) {
    logEvent({ kind: "trade", severity: "error", message: `Manual queue failed: ${out.error}` });
    updateActionCenter({ title: "Could not stage trade", message: out.error, severity: "error" });
  } else {
    logEvent({ kind: "trade", severity: "info", message: `Queued ${ticker} (${out.data.id})` });
    trackUiEvent("trade_staged", { source: "manual_pending_trade" });
    void trackFunnelMilestoneOnce(FUNNEL_EVENTS.FIRST_PENDING_TRADE, {
      source: "manual_pending_trade",
      ticker: safeText(ticker),
    });
    prefillResearchTicker(ticker, { overwrite: true });
    updateActionCenter({ title: "Staged for approval", message: `${ticker} added to pending.`, severity: "success" });
    if (tEl) tEl.value = "";
    if (qEl) qEl.value = "";
    if (nEl) nEl.value = "";
    await refreshPending();
  }
  if (btn) btn.disabled = false;
}

// Non-lazy refreshers that only matter on one screen. Values are thunks so the
// underlying panel functions are only invoked when their screen is refreshed.
const SCREEN_REFRESH_JOBS = Object.freeze({
  operations: [["settled_lessons", () => refreshSettledLessons()]],
  research: [
    ["research_desk", () => import("./panels/researchDesk.js").then((mod) => mod.refreshResearchDeskTab?.())],
    ["research_briefs", () => import("./panels/researchBriefs.js").then((mod) => mod.refreshResearchBriefs?.())],
    ["capital_flow_scanner", () => import("./panels/capitalFlowScanner.js").then((mod) => {
      mod.bindCapitalFlowScanner?.();
      return mod.refreshCapitalFlowScanner?.();
    })],
    ["catalyst_journal_entry", () => import("./panels/catalystJournalEntry.js").then((mod) => mod.refreshCatalystJournalEntry?.())],
    ["four_pillar_screener", () => import("./panels/fourPillarScreener.js").then((mod) => {
      mod.bindFourPillarScreener?.();
      return mod.refreshFourPillarScreener?.();
    })],
    ["bench_health", () => import("./panels/benchHealth.js").then((mod) => {
      mod.bindBenchHealth?.();
      return mod.refreshBenchHealth?.();
    })],
  ],
  backtest: [
    ["backtest_hub", () => refreshBacktestHub()],
    ["os_library", () => refreshOsLibrary()],
  ],
  diagnostics: [
    ["decision_dashboard", () => refreshDecisionDashboard()],
    ["ablation_cycle", () => refreshAblationCycleStatus({ quiet: true })],
  ],
  settings: [["auth_debug", () => refreshAuthDebugPanel()]],
  ticker: [["ticker_hub", () => Promise.resolve(screenControllers.ticker?.prime())]],
});

let refreshAllInFlight = null;

/**
 * Scoped refresh (Refresh button / `R` shortcut / non-auth boot).
 *
 * Always re-fetches the cheap global segments (status, account, pending) and
 * then only the panels that are actually relevant: the visible screen's
 * sections plus any lazy panels the user has already loaded on other screens
 * (so previously viewed data doesn't go stale). Panels never opened stay
 * deferred to the IntersectionObserver path in `setupLazySectionLoading`.
 *
 * Re-entrant calls (double-click, `R` mash) reuse the in-flight pass instead
 * of firing duplicate requests.
 */
function refreshAll() {
  if (refreshAllInFlight) return refreshAllInFlight;
  invalidateFetchCache("/api/");
  // Visible acknowledgment — a silent Refresh looks like a dead button.
  showToast("Refreshing visible panels…", "info", 1800);
  refreshAllInFlight = runScopedRefresh(currentScreenMode)
    .then((result) => {
      showToast("Refresh complete.", "success", 1600);
      return result;
    })
    .finally(() => {
      refreshAllInFlight = null;
    });
  return refreshAllInFlight;
}

async function runScopedRefresh(screen) {
  const jobs = [
    ["status", refreshStatus()],
    ["account", refreshAccountMe()],
    ["pending", refreshPending()],
  ];
  (SCREEN_REFRESH_JOBS[screen] || []).forEach(([name, thunk]) => {
    jobs.push([name, thunk()]);
  });
  const lazyKeys = new Set(SCREEN_LAZY_KEYS[screen] || []);
  Object.keys(lazyLoaded).forEach((key) => {
    if (lazyLoaded[key]) lazyKeys.add(key);
  });
  if (lazyKeys.has("portfolio")) setLoading({ portfolio: "Loading portfolio..." });
  lazyKeys.forEach((key) => {
    // Clear the flag so runLazyApi re-fetches; it re-marks the key loaded.
    lazyLoaded[key] = false;
    jobs.push([key, runLazyApi(key)]);
  });
  const results = await Promise.allSettled(jobs.map(([, promise]) => promise));
  results.forEach((result, idx) => {
    if (result.status === "rejected") {
      const [name] = jobs[idx];
      logEvent({ kind: "system", severity: "error", message: `Refresh segment failed (${name}): ${safeText(result.reason)}` });
    }
  });
}

function shouldAutoRunScanNow() {
  try {
    const lastRaw = Number(localStorage.getItem(AUTO_SCAN_STORAGE_KEY) || 0);
    if (Number.isFinite(lastRaw) && lastRaw > 0 && Date.now() - lastRaw < AUTO_SCAN_COOLDOWN_MS) {
      return false;
    }
  } catch {
    // Ignore storage read failures; fall through to runtime checks.
  }
  const scanBtn = document.getElementById("scanBtn");
  if (!scanBtn || scanBtn.disabled) return false;
  if (state.latestSignals?.length) return false;
  return true;
}

function markAutoScanTriggered() {
  try {
    localStorage.setItem(AUTO_SCAN_STORAGE_KEY, String(Date.now()));
  } catch {
    // Ignore storage write failures.
  }
}

async function maybeAutoRunScanOnLoad() {
  if (!shouldAutoRunScanNow()) return;
  markAutoScanTriggered();
  updateActionCenter({
    title: "Auto Scan",
    message: "Running scan automatically on load. You can rerun anytime with Run Scan.",
    severity: "info",
  });
  await runScan();
}

function markFeatureGuideSeen() {
  try {
    localStorage.setItem(FEATURE_GUIDE_SEEN_KEY, "1");
  } catch {
    // Ignore storage write failures.
  }
}

function hasSeenFeatureGuide() {
  try {
    return localStorage.getItem(FEATURE_GUIDE_SEEN_KEY) === "1";
  } catch {
    return false;
  }
}

function openFeatureGuide({ markSeen = true } = {}) {
  const dialog = document.getElementById("featureGuideDialog");
  if (!dialog) return false;
  if (dialog.open) return true;
  if (markSeen) markFeatureGuideSeen();
  if (typeof dialog.showModal === "function") {
    dialog.showModal();
    return true;
  }
  dialog.setAttribute("open", "open");
  return true;
}

function closeFeatureGuide() {
  const dialog = document.getElementById("featureGuideDialog");
  if (!dialog?.open) return;
  dialog.close();
}

function setupFeatureGuideFirstClick() {
  if (hasSeenFeatureGuide()) return;
  const handler = () => {
    if (hasSeenFeatureGuide()) {
      document.removeEventListener("click", handler, true);
      return;
    }
    const blockingDialog = document.querySelector("dialog[open]:not(#featureGuideDialog)");
    if (blockingDialog) return;
    const opened = openFeatureGuide({ markSeen: true });
    if (opened) document.removeEventListener("click", handler, true);
  };
  document.addEventListener("click", handler, true);
}

/**
 * Safe DOM binder. Logs (but never throws) when an element is missing so a
 * single stale id can't take down the whole bootstrap. Returns the element
 * (or null) for callers that want to do more with it.
 */
function bindEvent(elementId, eventName, handler, options) {
  const el = document.getElementById(elementId);
  if (!el) {
    logEvent({
      kind: "system",
      severity: "warn",
      message: `wireEvents: missing #${elementId} (skipped ${eventName} binding)`,
    });
    return null;
  }
  el.addEventListener(eventName, handler, options);
  return el;
}

/**
 * Constructs the per-screen controllers (static/screens/*) with their shared
 * dependency context. app.js stays the shell (auth/config boot, router,
 * flags, priority feed, shared topbar/drawer wiring); each controller owns
 * the one-time wiring and prime() loading for its screen. The order of the
 * returned map matters: research wiring restores the persisted backtest form
 * first, matching the legacy wireEvents sequence.
 */
function buildScreenControllers() {
  const ctx = {
    // Shared utilities
    bindEvent,
    state,
    api,
    safeText,
    htmlText,
    logEvent,
    updateActionCenter,
    runLazyApi,
    // Operations
    runScan,
    refreshPending,
    updateScanModeHelperText,
    renderScanRows,
    bindScanSortHandlers,
    bindScanStudio,
    loadScanCatalog,
    closeQueueScanDialog,
    confirmQueueScanDialog,
    submitManualPendingTrade,
    normalizeScanSignal,
    openQueueScanDialog,
    getScanDetailSignal: () => _scanDetailSignal,
    approveTradeById,
    syncApproveDialogGuardrails,
    // Research
    restoreBacktestFormFromStorage,
    setDefaultBacktestDates,
    syncBtUniverseRow,
    wireBacktestFormPersistence,
    renderStrategyChatMessages,
    adaptLocalBacktestChatUi,
    switchBacktestHubTab,
    applyBacktestPresetYears,
    sendStrategyChat,
    queueUserBacktest,
    queueSpec,
    queueBacktestWindow,
    extrasFromQueueButton,
    renderBacktestQueueNowSummary,
    applyNamedIndexQueueDefaults,
    applySpecToForm,
    openBacktestComposer,
    getSelectedBacktestRun,
    collectBacktestSpecFromForm,
    mountBacktestComposerCatalog,
    refreshBacktestComposerCatalog,
    refreshBacktestRuns,
    resetBacktestFormToDefaults,
    quickCheck,
    runReport,
    runResearchDossier,
    downloadResearchDossier,
    downloadResearchFundamentalWorkbook,
    loadResearchDossierPreflight,
    runSecCompare,
    applySecCompareMode,
    resetSecCompareProfileOverride,
    renderSecCompareVisual,
    wireSecCompareActions,
    openTradeDrawer,
    applyReportViewMode,
    mapRecovery,
    refreshPerformance,
    loadPortfolioRiskDashboard,
    wirePortfolioSubtabs,
    renderEvolvePanel,
    renderChallengerPanel,
    runAblationCycle,
    refreshAblationCycleStatus,
    // Diagnostics
    refreshCalibration,
    refreshShadowScoreboard,
    refreshReviewLoop,
    runReviewBackfill,
    refreshDecisionDashboard,
    // Settings
    applyProfile: async (...args) => {
      const before = state.profile;
      await applyProfile(...args);
      if (state.profile !== before && state.profile?.runtime_applied === false) {
        const message = "Preset saved for this account. Hosted scans and orders keep the platform settings.";
        updateActionCenter({
          title: "Preset saved for this account",
          message,
          severity: "warn",
        });
        logEvent({ kind: "system", severity: "warn", message });
        showToast(message, "warn", 6000);
      }
    },
    openFeatureGuide,
    closeFeatureGuide,
    markFeatureGuideSeen,
    submitEnableLiveTrading,
    submitTradingHaltSave,
    beginBillingCheckout,
    openBillingPortal,
    loadProfiles,
    setRankExplainMode,
    renderPresetApplyPreview,
    // Cockpit
    initCockpitPanel,
    primeCockpitPanel,
    // Position Intel
    initPositionIntelPanel,
    primePositionIntelPanel,
    refreshScanDeltas,
    refreshShadowWorkbenchTeaser,
    updateResearchSummaryLanding,
    openResearchForTicker,
    openIntelForTicker,
    refreshBacktestHub,
    refreshOsLibrary,
  };
  return {
    research: createResearchController(ctx),
    backtest: createBacktestController(ctx),
    operations: createOperationsController(ctx),
    settings: createSettingsController(ctx),
    diagnostics: createDiagnosticsController(ctx),
    cockpit: createCockpitController(ctx),
    intel: createPositionIntelController(ctx),
    ticker: createTickerHubController(),
  };
}

/**
 * Settings sections are re-homed on the System screen (Settings tab removed).
 * The markup stays where it always was in index.html; this one-time DOM move
 * places them after the System quality diagnostics so the merged screen reads
 * health-first, settings-second. Listeners and deep links survive the move.
 */
function rehomeSettingsSectionsUnderSystem() {
  const anchor = document.getElementById("systemQualityDiagnostics");
  if (!anchor || !anchor.parentElement) return;
  const ids = ["settingsSummaryLanding", "settingsWorkspaceIntro", "settingsWorkflowStrip"];
  const movable = ids
    .map((id) => document.getElementById(id))
    .filter(Boolean);
  // The onboarding/presets/account markup lives inside the .settings-workspace
  // wrapper and the settingsAccountPanel disclosure; move those wholesale.
  const workspace = document.querySelector("section.settings-workspace");
  if (workspace) movable.push(workspace);
  const accountPanel = document.getElementById("settingsAccountPanel");
  if (accountPanel && (!workspace || !workspace.contains(accountPanel))) movable.push(accountPanel);
  let after = anchor;
  movable.forEach((el) => {
    after.insertAdjacentElement("afterend", el);
    after = el;
  });
}

function wireFeatureGuideChrome() {
  // Global chrome so the first-run guide can always close, even if Settings
  // controller init fails or never primes.
  document.getElementById("featureGuideCloseBtn")?.addEventListener("click", closeFeatureGuide);
  document.getElementById("featureGuideDialog")?.addEventListener("close", markFeatureGuideSeen);
  document.getElementById("featureGuideDialog")?.addEventListener("click", (e) => {
    if (e.target?.id === "featureGuideDialog") closeFeatureGuide();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeFeatureGuide();
  });
}

function wireEvents() {
  wireFeatureGuideChrome();
  setupFeatureGuideFirstClick();
  // Per-screen wiring lives in static/screens/* controllers. Each controller
  // initializes in isolation so one failing screen cannot break the others.
  screenControllers = buildScreenControllers();
  Object.values(screenControllers).forEach((controller) => {
    try {
      controller.init();
    } catch (err) {
      console.error(`[init] screen:${controller.id} wiring failed`, err);
      logEvent({
        kind: "system",
        severity: "error",
        message: `Screen wiring failed (${controller.id}): ${String(err?.message || err)}`,
      });
    }
  });
  document.querySelectorAll("[data-forward-click]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = safeText(btn.getAttribute("data-forward-click"));
      if (!targetId) return;
      document.getElementById(targetId)?.click();
    });
  });
  bindEvent("refreshBtn", "click", refreshAll);
  // Close button + Esc + backdrop are wired inside panels/tradeDrawer.js.
  bindEvent("activityDrawerToggle", "click", () => {
    const body = document.getElementById("activityDrawerBody");
    const toggle = document.getElementById("activityDrawerToggle");
    const drawer = document.getElementById("activityDrawer");
    if (!body || !toggle || !drawer) return;
    const setActivityDrawerOpen = (open) => {
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      body.classList.toggle("open", open);
      drawer.classList.toggle("open", open);
      document.body.classList.toggle("activity-drawer-open", open);
    };
    const expanded = toggle.getAttribute("aria-expanded") === "true";
    setActivityDrawerOpen(!expanded);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    const body = document.getElementById("activityDrawerBody");
    const toggle = document.getElementById("activityDrawerToggle");
    const drawer = document.getElementById("activityDrawer");
    if (!body || !toggle || !drawer) return;
    if (!body.classList.contains("open")) return;
    toggle.setAttribute("aria-expanded", "false");
    body.classList.remove("open");
    drawer.classList.remove("open");
    document.body.classList.remove("activity-drawer-open");
  });
  const navLinks = [...document.querySelectorAll(".section-nav a")]
    .filter((a) => String(a.getAttribute("href") || "").startsWith("#"));
  const sections = navLinks
    .map((a) => document.querySelector(a.getAttribute("href")))
    .filter(Boolean);
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      const id = entry.target.getAttribute("id");
      navLinks.forEach((a) => {
        const active = a.getAttribute("href") === `#${id}`;
        a.classList.toggle("active", active);
        a.setAttribute("aria-current", active ? "location" : "false");
      });
    });
  }, { rootMargin: "-35% 0px -55% 0px", threshold: 0.01 });
  sections.forEach((section) => observer.observe(section));

  const screenSwitchButtons = [...document.querySelectorAll(".screen-switch-btn[data-screen-mode]")];
  document.querySelectorAll("[data-mobile-screen]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.hasAttribute("data-mobile-nav-group")) return;
      const mode = btn.getAttribute("data-mobile-screen") || "operations";
      applyScreenMode(mode, { updateUrl: true, resetHash: true });
      setWorkspaceMenuOpen(false);
    });
  });
  const workspaceMenuBtn = document.getElementById("workspaceMenuBtn");
  workspaceMenuBtn?.addEventListener("click", () => {
    const open = workspaceMenuBtn.getAttribute("aria-expanded") === "true";
    setWorkspaceMenuOpen(!open);
    if (!open) {
      document.querySelector('.screen-switch-btn[aria-selected="true"]')?.focus();
    }
  });
  screenSwitchButtons.forEach((btn, idx) => {
    btn.addEventListener("click", () => {
      if (btn.hasAttribute("data-nav-group")) return;
      const mode = btn.getAttribute("data-screen-mode") || "operations";
      applyScreenMode(mode, { updateUrl: true, resetHash: true });
      setWorkspaceMenuOpen(false);
    });
    btn.addEventListener("keydown", (e) => {
      const key = e.key;
      if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(key)) return;
      e.preventDefault();
      const total = screenSwitchButtons.length;
      if (!total) return;
      let nextIdx = idx;
      if (key === "ArrowRight") nextIdx = (idx + 1) % total;
      else if (key === "ArrowLeft") nextIdx = (idx - 1 + total) % total;
      else if (key === "Home") nextIdx = 0;
      else if (key === "End") nextIdx = total - 1;
      const nextBtn = screenSwitchButtons[nextIdx];
      if (!nextBtn) return;
      const mode = nextBtn.getAttribute("data-screen-mode") || "operations";
      applyScreenMode(mode, { updateUrl: true, resetHash: true });
      nextBtn.focus();
    });
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (workspaceMenuBtn?.getAttribute("aria-expanded") !== "true") return;
    if (document.querySelector("dialog[open]")) return;
    setWorkspaceMenuOpen(false);
    workspaceMenuBtn.focus();
  });

  window.addEventListener("hashchange", () => {
    const inferred = inferScreenFromHash();
    if (inferred) applyScreenMode(inferred, { updateUrl: true });
  });

  document.getElementById("displayModeSelect")?.addEventListener("change", (e) => {
    const v = e.target.value;
    applyDisplayMode(v);
    if (v === "pro" && state.performance) {
      const panel = document.getElementById("performancePanel");
      if (panel) renderPerformancePanel(panel, state.performance);
    }
  });
}

/* ── Scroll-to-top button ─────────────────────── */
/* ── Server-Sent Events ───────────────────────── */
let _sseSource = null;
function buildSseUrl() {
  return "/api/events";
}
function paintLiveUpdatesNote() {
  const btn = document.getElementById("refreshBtn");
  if (!btn) return;
  let note = document.getElementById("liveUpdatesNote");
  if (state.sseEnabled) {
    if (note) note.remove();
    return;
  }
  if (!note) {
    note = document.createElement("small");
    note.id = "liveUpdatesNote";
    note.className = "muted";
    btn.insertAdjacentElement("afterend", note);
  }
  note.textContent = "Live updates are off. Use Refresh.";
}

async function refreshScanFailure(errorText) {
  const status = await api.get("/api/scan-lifecycle");
  const data = status.ok ? (status.data || {}) : {};
  const scanAt = scanAsOfFrom(data);
  if (scanAt) state.lastScanAt = scanAt;
  const detail = safeText(errorText || data.error || "Scan failed.");
  const metaEl = document.getElementById("scanMeta");
  if (metaEl) metaEl.textContent = "Scan failed.";
  setScanStatusError("Scan failed.", detail);
  const diag = data.diagnostics || data.diagnostics_summary;
  if (diag && typeof diag === "object") renderDiagnostics(diag);
  applyFreshness(document.getElementById("scanFresh"), {
    asOf: state.lastScanAt || null,
    source: "/api/scan-lifecycle",
    surface: "scan_results",
    unavailable: "scan time missing",
  });
  state.lastScanProvenance = data.provenance || data.last_scan?.provenance || state.lastScanProvenance;
  paintScanProvenance(state.lastScanProvenance);
}

/**
 * Tell self-booting panels (CIO briefing, decision inbox) that stored desk data
 * moved. An event, not an import: those panels load as their own script tags,
 * and importing them here could create a second copy with separate state.
 */
function announceDeskDataChange(reason) {
  window.dispatchEvent(new CustomEvent("desk_data_change", { detail: { reason } }));
}

function handleDashboardSseMessage(msg) {
  const event = msg && msg.event;
  if (event === "scan_started") {
    const btn = document.getElementById("scanBtn");
    if (btn) { btn.disabled = true; btn.textContent = "Scanning..."; }
    updateActionCenter({ title: "Scan Running", message: "Market scan started. Results will appear automatically.", severity: "info" });
    return;
  }
  if (event === "scan_completed") {
    const btn = document.getElementById("scanBtn");
    if (btn) { btn.disabled = false; btn.textContent = "Run Scan"; }
    const count = msg.signals_found ?? 0;
    const notice = scanCompletionNotice(
      { diagnostics: state.lastScanDiagnostics, diagnostics_summary: msg.diagnostics_summary },
      count,
    );
    showToast(notice.toast, notice.severity === "success" ? "success" : "warn", 4000);
    addNotification(notice.toast, notice.severity === "success" ? "success" : "warn");
    updateActionCenter(notice);
    refreshStatus();
    void refreshDecisionDashboard();
    announceDeskDataChange(event);
    void import("./panels/researchDesk.js").then((mod) => mod.refreshResearchDeskStreams?.());
    return;
  }
  if (event === "scan_failed") {
    const btn = document.getElementById("scanBtn");
    if (btn) { btn.disabled = false; btn.textContent = "Run Scan"; }
    showToast("Scan failed: " + (msg.error || "unknown error"), "error", 6000);
    addNotification(`Scan failed: ${msg.error || "unknown"}`, "error");
    updateActionCenter({ title: "Scan Failed", message: msg.error || "Unknown error", severity: "error" });
    void refreshScanFailure(msg.error);
    return;
  }
  if (event === "trade_created") {
    showToast(`Trade queued: ${msg.ticker || "?"} (${msg.qty || "?"} shares)`, "info", 3000);
    addNotification(`Trade queued: ${msg.ticker || "?"} (${msg.qty || "?"} shares)`, "info");
    refreshPending();
    announceDeskDataChange(event);
    return;
  }
  if (event === "trade_approved") {
    showToast(`Trade executed: ${msg.ticker || "?"}`, "success", 4000);
    addNotification(`Trade executed: ${msg.ticker || "?"}`, "success");
    refreshPending();
    announceDeskDataChange(event);
    return;
  }
  if (event === "trade_rejected") {
    showToast(`Trade rejected: ${msg.ticker || "?"}`, "warn", 3000);
    addNotification(`Trade rejected: ${msg.ticker || "?"}`, "info");
    refreshPending();
    announceDeskDataChange(event);
    return;
  }
  if (event === "trade_failed") {
    showToast(`Trade failed: ${msg.ticker || "?"} — ${msg.error || ""}`, "error", 5000);
    addNotification(`Trade failed: ${msg.ticker || "?"} — ${msg.error || ""}`, "error");
    refreshPending();
    announceDeskDataChange(event);
  }
}

function connectSSE() {
  if (!state.sseEnabled) return;
  if (_sseSource) return;
  _sseSource = new EventSource(buildSseUrl(), { withCredentials: true });
  _sseSource.addEventListener("connected", () => {
    logEvent({ kind: "system", severity: "info", message: "Live connection established." });
    if (_runtimeIdentityWatching) void recheckRuntimeIdentity();
  });
  _sseSource.addEventListener("message", (ev) => {
    try {
      const msg = JSON.parse(ev.data);
      handleDashboardSseMessage(msg);
    } catch { /* ignore malformed events */ }
  });
  _sseSource.onerror = () => {
    _sseSource.close();
    _sseSource = null;
    if (state.sseEnabled) setTimeout(connectSSE, 5000);
  };
}

(async () => {
  // Wrap each step so a stale/missing element in one area can't kill all the
  // downstream init (and leave the page looking dead with no buttons working).
  armTodayBootWatchdog();
  paintTodayBoot();
  const startTodayOpeningPanels = () => {
    void refreshCatalystScorecard();
    void refreshIwmGate();
    void refreshStage2ForwardScorecard();
    void refreshReadyBench();
    void refreshFilingIntel();
    void refreshRetestStatus();
  };
  const deferTodaySidePanels = () => {
    afterTodayBoot(() => {
      void refreshThreeMindsPaper();
    });
  };
  function safeInit(label, fn) {
    try {
      const result = fn();
      return result instanceof Promise
        ? result.catch((err) => {
            console.error(`[init] ${label} failed`, err);
            try {
              logEvent({ kind: "system", severity: "error", message: `${label} failed: ${String(err?.message || err)}` });
            } catch {
              /* ignore */
            }
            try { showToast(`Init step failed: ${label}. Some buttons may not work.`, "error", 6000); } catch { /* ignore */ }
          })
        : result;
    } catch (err) {
      console.error(`[init] ${label} failed`, err);
      try {
        logEvent({ kind: "system", severity: "error", message: `${label} failed: ${String(err?.message || err)}` });
      } catch {
        /* ignore */
      }
      try { showToast(`Init step failed: ${label}. Some buttons may not work.`, "error", 6000); } catch { /* ignore */ }
      return undefined;
    }
  }

  safeInit("initFeatureFlags", () => {
    initFeatureFlags();
  });
  safeInit("rehomeSettingsSectionsUnderSystem", rehomeSettingsSectionsUnderSystem);
  safeInit("applyResearchSlimDefault", () => {
    ["sectorsSection", "moversSection", "cockpitMergedPanel", "researchAdvancedTools"].forEach((id) => {
      const el = document.getElementById(id);
      if (el && el.tagName === "DETAILS") el.open = false;
    });
  });
  safeInit("applySystemSlimDefault", () => {
    ["statusDetailsPanel", "systemDecisionPanel", "systemQualityDiagnostics"].forEach((id) => {
      const el = document.getElementById(id);
      if (el && el.tagName === "DETAILS") el.open = false;
    });
  });
  safeInit("applySettingsSlimDefault", () => {
    ["settingsAccountPanel", "authDebugPanel"].forEach((id) => {
      const el = document.getElementById(id);
      if (el && el.tagName === "DETAILS") el.open = false;
    });
  });
  safeInit("initSettingsSummaryRefresh", () => {
    const refresh = () => updateSettingsSummaryLanding();
    window.addEventListener("settings_summary_refresh", refresh);
    document.getElementById("profileSelect")?.addEventListener("change", refresh);
    refresh();
  });
  safeInit("initResearchSummaryRefresh", () => {
    const refresh = () => {
      updateResearchSummaryLanding();
      refreshLandingFrameState();
    };
    window.addEventListener("research_summary_refresh", refresh);
    window.addEventListener("research_tab_change", refresh);
    window.addEventListener("research_tab_change", (event) => {
      if (event?.detail?.tab !== "flow") return;
      void import("./panels/capitalFlowScanner.js").then((mod) => {
        mod.bindCapitalFlowScanner?.();
        return mod.refreshCapitalFlowScanner?.();
      });
    });
    window.addEventListener("research_tab_change", (event) => {
      if (event?.detail?.tab !== "pillars") return;
      void import("./panels/fourPillarScreener.js").then((mod) => {
        mod.bindFourPillarScreener?.();
        return mod.refreshFourPillarScreener?.();
      });
    });
    window.addEventListener("research_tab_change", (event) => {
      if (event?.detail?.tab !== "bench") return;
      void import("./panels/benchHealth.js").then((mod) => {
        mod.bindBenchHealth?.();
        return mod.refreshBenchHealth?.();
      });
    });
    document.getElementById("tickerInput")?.addEventListener("input", refresh);
    refresh();
  });
  safeInit("initIntelSummaryRefresh", () => {
    window.addEventListener("intel_summary_refresh", () => refreshLandingFrameState());
  });
  safeInit("initSystemAlertRefresh", () => {
    window.addEventListener("priority_feed_change", () => refreshSystemAlertBanner());
  });
  safeInit("initPriorityFeed", () => {
    if (!isFlagEnabled("priority_feed")) return;
    initPriorityFeed({
      onAction: ({ key, severity }) => trackUiEvent("priority_feed_action_clicked", { item_key: key, severity }),
    });
  });
  safeInit("initResearchTabs", initResearchTabs);
  safeInit("wireStockPersonality", wireStockPersonality);
  safeInit("initCatalystCalendarPanel", initCatalystCalendarPanel);
  safeInit("initCatalystImpactPanel", initCatalystImpactPanel);
  safeInit("bindResearchDesk", () => {
    import("./panels/researchDesk.js").then((mod) => mod.bindResearchDesk());
  });
  // Scan-table panel gets its cross-panel callbacks once, up front, so every
  // later renderScanRows() call (scan responses, SSE, sort clicks) can reach
  // the chart panel, hero KPIs, staging dialog, and trade drawer.
  safeInit("configureScanTable", () =>
    configureScanTable({
      renderScanDetail,
      highlightSelectedScanRow,
      updateHeroInfographic,
      renderDiagnostics,
      runScan,
      openQueueScanDialog,
      openTradeDrawer,
    }),
  );
  safeInit("renderCanActStrips", () => renderCanActStrips());
  safeInit("configureApproveDialog", () =>
    configureApproveDialog({
      refreshPending,
      trackUiEvent,
      trackFunnelMilestoneOnce,
      FUNNEL_EVENTS,
    }),
  );
  safeInit("wireEvents", wireEvents);
  safeInit("bindSignalLab", bindSignalLab);
  safeInit("setupScrollToTop", setupScrollToTop);
  safeInit("setupCommandPalette", () =>
    setupCommandPalette({ runLazyApi, applyDisplayMode, applyScreenMode, openTradeDrawer }),
  );
  safeInit("deskCommandBtn", () => {
    document.getElementById("deskCommandBtn")?.addEventListener("click", () => openCommandPalette());
  });
  safeInit("shadowWorkbenchJump", () => {
    window.addEventListener("shadow_workbench_open", () => {
      applyScreenMode("diagnostics", { updateUrl: true });
      applySystemLane("shadow", { updateUrl: true });
      void runLazyApi("shadowScoreboard");
      document.getElementById("shadowScoreboardSection")?.scrollIntoView({ behavior: "smooth" });
    });
  });
  safeInit("setupKeyboardShortcuts", () =>
    setupKeyboardShortcuts({
      openCommandPalette,
      closeCommandPalette,
      showToast,
      applyDisplayMode,
      applyScreenMode,
    }),
  );
  safeInit("installPlatformNav", () => installPlatformNav({ applyScreenMode }));
  safeInit("installPlatformHelp", () => installPlatformHelp(document, { showOnboarding: true }));
  safeInit("installHelpContent", () => {
    // Panel help buttons from help_content.json. The glossary and tour stay
    // with platformHelp so the desk has one glossary and one guide.
    void installHelpContent(document, { mountGlossary: false, startTour: false }).catch(() => {});
  });
  safeInit("setupNotifications", setupNotifications);
  safeInit("installRouter", () => {
    installRouter();
    // installRouter rewrites ?section= deep links into a #hash via
    // history.replaceState, which does NOT fire hashchange. Run the route
    // handler once here before applyScreenMode writes any ?screen= param.
    // Skip Supabase magic-link / OAuth hashes — those are not section ids.
    if (window.location.hash && !isSupabaseAuthCallbackHash(window.location.hash)) {
      handleRouteHash();
    }
  });
  safeInit("applyDisplayMode", () => applyDisplayMode(consumeDisplayModeFromUrl() || getDisplayMode()));
  safeInit("applyScreenMode", () => applyScreenMode(getScreenModeFromUrl(), { updateUrl: true }));
  safeInit("applySystemLaneFromUrl", () => {
    if (document.body.classList.contains("ui-screen-diagnostics")) {
      wireSystemLaneNav();
      applySystemLane(readExplicitSystemLane() || state.systemLane || "ready", { updateUrl: false });
    }
  });
  safeInit("wireSystemLaneJumpLinks", () => {
    document.addEventListener("click", (e) => {
      const a = e.target?.closest?.("[data-system-lane-jump]");
      if (!a) return;
      const lane = a.getAttribute("data-system-lane-jump");
      if (!lane) return;
      applyScreenMode("diagnostics", { updateUrl: true });
      applySystemLane(lane, { updateUrl: true });
    });
  });
  safeInit("applyReportViewMode", applyReportViewMode);
  safeInit("applySecCompareMode", applySecCompareMode);
  safeInit("updateScanModeHelperText", updateScanModeHelperText);
  safeInit("applyRankExplainModeSelection", applyRankExplainModeSelection);
  safeInit("setupDeskPreferences", setupDeskPreferences);
  await safeInit("loadConfig", loadConfig);
  if (state.sseEnabled) safeInit("connectSSE", connectSSE);
  await authSessionReady;
  const token = await getApiAccessToken();
  if (token) {
    scheduleRetainedSessionTracking();
    startTodayOpeningPanels();
    await safeInit("refreshCritical", refreshCritical);
    deferTodaySidePanels();
    await safeInit("maybeAutoRunScanOnLoad", maybeAutoRunScanOnLoad);
    safeInit("markDeferredDataPlaceholders", markDeferredDataPlaceholders);
    safeInit("setupLazySectionLoading", setupLazySectionLoading);
  } else if (state.config?.auth_mode === "supabase") {
    const returning = hasVerifiedEmailOnce();
    updateActionCenter({
      title: returning ? "Sign in to continue" : "Verify your email to get started",
      message: returning
        ? "Your session expired. Sign in with your email link to load portfolio, pending trades, and billing-protected actions."
        : "Verify your email once with the link we send to load portfolio, pending trades, and billing-protected actions. You only do this once.",
      severity: "info",
    });
    settleTodayBootSignedOut();
    startTodayOpeningPanels();
    deferTodaySidePanels();
    safeInit("setupLazySectionLoading", setupLazySectionLoading);
  } else {
    startTodayOpeningPanels();
    await safeInit("refreshAll", refreshAll);
    deferTodaySidePanels();
    await safeInit("maybeAutoRunScanOnLoad", maybeAutoRunScanOnLoad);
    safeInit("markDeferredDataPlaceholders", markDeferredDataPlaceholders);
    safeInit("setupLazySectionLoading", setupLazySectionLoading);
  }
  safeInit("updateActivityBadge", updateActivityBadge);
  try {
    if (!localStorage.getItem("tradingbot.keyboard_hint_shown")) {
      localStorage.setItem("tradingbot.keyboard_hint_shown", "1");
      showToast("Tip: press ? for shortcuts · Ctrl+K command palette · Ctrl+1..6 switch tabs", "info", 6500);
    }
  } catch {
    /* ignore storage failures */
  }
  logEvent({ kind: "system", severity: "info", message: "Dashboard loaded." });
})();

