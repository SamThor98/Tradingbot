"""Isolated local-only research cache preview.

Serves the current research UI modules and twenty verified local-cache GET
handlers. Does not import webapp.main, start the operator clock, or bind
8182/8000. Report134 unified context host is mounted for explicit CAT/AVGO/WMT Load.
"""

from __future__ import annotations

import hashlib
import logging
import stat
import sys
from datetime import date
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote

LOG = logging.getLogger(__name__)

PREVIEW_ROOT = Path(__file__).resolve().parent
REPO_ROOT = PREVIEW_ROOT.parent.parent
SKILL_DIR = REPO_ROOT / "schwab_skill"
STATIC_DIR = SKILL_DIR / "webapp" / "static"
HOST = "127.0.0.1"
PORT = 8183
FORBIDDEN_PORTS = frozenset({8000, 8182})
ALLOWED_HOSTS = frozenset({"127.0.0.1:8183", "127.0.0.1"})
ALLOWED_ORIGINS = frozenset({"http://127.0.0.1:8183"})

if str(PREVIEW_ROOT) not in sys.path:
    sys.path.insert(0, str(PREVIEW_ROOT))

from guards import enable_serve_bind, install_preview_guards

install_preview_guards()

if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from webapp.routes.research_candidate_company_operating_history import (  # noqa: E402
    research_candidate_company_operating_history,
)
from webapp.routes.research_desk import (  # noqa: E402
    _err,
    _ok,
    _study_delivery_view,
    research_benchmark_qualification_evidence,
    research_cached_screener,
    research_company_operating_history,
    research_data_repair_readiness,
    research_driver_studies,
    research_foundations,
    research_industry_study,
    research_industry_total_return_evidence,
    research_macro_sources,
    research_market_terrain,
    research_prospective_readiness_audit,
    research_relationship_study,
    research_tail_risk_evidence,
    research_valuation_prefill,
    research_watchlist_market_data,
)
from webapp.route_helpers import require_api_key_if_set as _require_api_key_if_set  # noqa: E402
from webapp.schemas import ApiResponse  # noqa: E402
from core.driver_study_cache import (  # noqa: E402
    BoundedStudyMemo,
    compact_dir_present,
    compact_source_identity,
)
from core.driver_study_delivery import deliver_driver_study_payload  # noqa: E402
from core.driver_study_service import (  # noqa: E402
    ALLOWED_FREQUENCIES,
    _as_of_date,
    _driver_fail_closed,
    _driver_payload_cacheable,
    build_driver_study_payload,
    driver_source_tickers,
    operator_data_scope,
)

from semicap_history_route import TICKERS as SEMICAP_TICKERS, semicap_history  # noqa: E402
from research_source_coverage_session import cached_session_source_coverage  # noqa: E402
from driver_coverage_gaps import attach_driver_coverage_gaps  # noqa: E402
from prospective_count_integrity import correct_preview_prospective_response  # noqa: E402
from earnings_calendar_route import research_earnings_calendar  # noqa: E402
from company_financing_route import research_company_financing  # noqa: E402
from alphabet_issuer_route import (  # noqa: E402
    research_alphabet_issuer_financing,
    research_alphabet_issuer_operating_history,
)
from rate_driver_route import research_rate_driver  # noqa: E402
from spread_2s10s_route import research_spread_2s10s  # noqa: E402
from profit_bridge_route import research_alphabet_profit_bridge  # noqa: E402
from company_profit_bridge_route import research_company_profit_bridge  # noqa: E402
from screener_leadership_route import research_cached_screener_leadership  # noqa: E402
from fundamentals_comparison_route import research_fundamentals_comparison  # noqa: E402
from labor_macro_route import research_labor_macro  # noqa: E402
from inflation_cpi_route import research_inflation_cpi  # noqa: E402
from valuation_scope_route import research_valuation_scope  # noqa: E402
from cvx_reconciled_route import research_reconciled_cvx_operating_history  # noqa: E402
from retail_sales_route import research_retail_sales  # noqa: E402
from ppi_macro_route import research_ppi_macro  # noqa: E402
from annual_cash_conversion_route import research_annual_cash_conversion  # noqa: E402
from bea_evidence.bea_pce_route import research_bea_pce  # noqa: E402
from bea_gdp_route import research_bea_gdp  # noqa: E402
from eci_evidence.eci_route import research_eci  # noqa: E402
from g19_evidence.g19_route import research_g19  # noqa: E402
from g17_evidence.fed_g17_route import research_fed_g17  # noqa: E402
from cvx_annual_cash_route import research_cvx_annual_cash  # noqa: E402
from msft_annual_cash_route import research_msft_annual_cash  # noqa: E402
from weekly_stage_route import weekly_stage_get  # noqa: E402
from source_registry_route import research_source_registry  # noqa: E402
from housing_rendered_route import research_housing_rendered  # noqa: E402
from sector_breadth_route import current_sector_breadth_get  # noqa: E402
from treasury_curve_route import treasury_curve_get  # noqa: E402
from macro_brief_public_static import (  # noqa: E402
    PAYLOAD_BYTES as MACRO_BRIEF_BYTES,
    peer_is_trusted_loopback,
    read_verified_payload,
)
from alpha_qualification_digest_route import research_alpha_qualification_digest  # noqa: E402
from amd_tagged_cash_scopes_route import research_amd_tagged_cash_scopes  # noqa: E402

_JOLTS_ROOT = PREVIEW_ROOT / "jolts"
if str(_JOLTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_JOLTS_ROOT))
from jolts_route import research_jolts  # noqa: E402
from source_clock_quality12_route import research_source_clock_quality12  # noqa: E402

from alpha_disposition_evidence_route import (  # noqa: E402
    research_alpha_disposition_evidence,
)
from reconciled_net_income_operating_history_route import (  # noqa: E402
    research_reconciled_net_income_operating_history,
)
from reconciled_wmt_operating_history_route import (  # noqa: E402
    research_reconciled_wmt_operating_history,
)

SAFE_GET_PATHS = frozenset(
    {
        "/",
        "/index.html",
        "/favicon.ico",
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
        "/api/research-desk/annual-cash-conversion",
        "/api/research-desk/bea-pce-release",
        "/api/research-desk/fed-g17-table11",
        "/api/research-desk/cvx-annual-cash",
        "/api/research-desk/msft-annual-cash",
        "/api/research-desk/weekly-stage-context",
        "/api/research-desk/source-registry",
        "/api/research-desk/housing-rendered",
        "/api/research-desk/treasury-curve",
        "/api/research-desk/current-sector-breadth",
        "/api/research-desk/jolts",
        "/api/research-desk/bea-gdp-release",
        "/api/research-desk/bls-eci-table-a",
        "/api/research-desk/fed-g19-release",
        "/MACRO_BRIEF_PUBLIC.json",
        "/api/research-desk/alpha-qualification-digest",
        "/api/research-desk/source-clock-quality",
        "/api/research-desk/amd-tagged-cash-scopes",
    }
)

PREVIEW_RELATIONSHIP_TICKER_QUERIES = frozenset(
    {
        "AAPL,NVDA,CVX,CAT,WMT",
        "AAPL,NVDA,CVX,CAT,WMT,SPY",
    }
)
PREVIEW_COMPANY_HISTORY_TICKERS = frozenset({"AAPL", "NVDA", "CVX"})
PREVIEW_TAIL_RISK_TICKER_QUERY = "AAPL,NVDA,CVX,CAT,WMT"
PREVIEW_DRIVER_SUMMARY_CACHE_KEY = "preview-driver-summary"
_PREVIEW_DRIVER_SUMMARY_MEMO = BoundedStudyMemo(max_entries=8)

STATIC_ALLOWLIST: dict[str, Path] = {
    "/preview.css": PREVIEW_ROOT / "preview.css",
    "/preview.js": PREVIEW_ROOT / "preview.js",
    "/static/styles.css": STATIC_DIR / "styles.css",
    "/static/overhaul.css": STATIC_DIR / "overhaul.css",
    "/static/readability.css": STATIC_DIR / "readability.css",
    "/static/driverStudies.css": STATIC_DIR / "driverStudies.css",
    "/static/researchFoundations.css": STATIC_DIR / "researchFoundations.css",
    "/static/researchSourceCoverage.css": STATIC_DIR / "researchSourceCoverage.css",
    "/static/marketTerrain.css": STATIC_DIR / "marketTerrain.css",
    "/static/valuationWorkbook.css": STATIC_DIR / "valuationWorkbook.css",
    "/static/researchEvidenceAuditCards.css": STATIC_DIR
    / "researchEvidenceAuditCards.css",
    "/static/researchWatchlists.css": STATIC_DIR / "researchWatchlists.css",
    "/static/researchCachedScreener.css": PREVIEW_ROOT / "researchCachedScreener.css",
    "/static/researchRelationshipStudy.css": STATIC_DIR
    / "researchRelationshipStudy.css",
    "/static/researchCompanyOperatingHistory.css": STATIC_DIR
    / "researchCompanyOperatingHistory.css",
    "/static/researchTailRiskEvidence.css": STATIC_DIR / "researchTailRiskEvidence.css",
    "/static/researchBenchmarkQualificationEvidence.css": STATIC_DIR
    / "researchBenchmarkQualificationEvidence.css",
    "/static/researchCandidateCompanyHistory.css": STATIC_DIR
    / "researchCandidateCompanyHistory.css",
    "/static/modules/format.js": STATIC_DIR / "modules" / "format.js",
    "/static/modules/researchDesk.js": STATIC_DIR / "modules" / "researchDesk.js",
    "/static/modules/researchScreener.js": STATIC_DIR
    / "modules"
    / "researchScreener.js",
    "/static/modules/researchTabs.js": STATIC_DIR / "modules" / "researchTabs.js",
    "/static/modules/driverStudies.js": PREVIEW_ROOT / "driverStudies.js",
    "/static/modules/driverStudyExportContract.js": STATIC_DIR
    / "modules"
    / "driverStudyExportContract.js",
    "/static/modules/researchFoundations.js": STATIC_DIR
    / "modules"
    / "researchFoundations.js",
    "/static/modules/researchSourceCoverage.js": PREVIEW_ROOT
    / "researchSourceCoverage.js",
    "/static/modules/marketTerrain.js": STATIC_DIR / "modules" / "marketTerrain.js",
    "/static/modules/valuationWorkbook.js": STATIC_DIR
    / "modules"
    / "valuationWorkbook.js",
    "/static/modules/valuationWorkbookMath.js": STATIC_DIR
    / "modules"
    / "valuationWorkbookMath.js",
    "/static/modules/industryTotalReturnEvidence.js": STATIC_DIR
    / "modules"
    / "industryTotalReturnEvidence.js",
    "/static/modules/researchEvidenceAuditCards.js": PREVIEW_ROOT
    / "researchEvidenceAuditCards.js",
    "/static/modules/researchWatchlists.js": STATIC_DIR
    / "modules"
    / "researchWatchlists.js",
    "/static/modules/researchMacroSources.js": STATIC_DIR
    / "modules"
    / "researchMacroSources.js",
    "/static/modules/researchCachedScreener.js": PREVIEW_ROOT
    / "researchCachedScreener.js",
    "/static/modules/researchRelationshipStudy.js": STATIC_DIR
    / "modules"
    / "researchRelationshipStudy.js",
    "/static/modules/researchCompanyOperatingHistory.js": STATIC_DIR
    / "modules"
    / "researchCompanyOperatingHistory.js",
    "/static/modules/researchTailRiskEvidence.js": STATIC_DIR
    / "modules"
    / "researchTailRiskEvidence.js",
    "/static/modules/researchBenchmarkQualificationEvidence.js": STATIC_DIR
    / "modules"
    / "researchBenchmarkQualificationEvidence.js",
    "/static/modules/researchTickerContext.js": STATIC_DIR
    / "modules"
    / "researchTickerContext.js",
    "/static/modules/researchTickerContextCandidatePolicy.js": PREVIEW_ROOT / "researchTickerContextCandidatePolicy.js",
    "/static/modules/researchSemicapHistory.js": PREVIEW_ROOT / "researchSemicapHistory.js",
    "/static/modules/researchCandidateCompanyHistory.js": STATIC_DIR
    / "modules"
    / "researchCandidateCompanyHistory.js",
    "/researchAlphaDisposition.js": PREVIEW_ROOT / "researchAlphaDisposition.js",
    "/researchAlphaDisposition.css": PREVIEW_ROOT / "researchAlphaDisposition.css",
    "/alphaDispositionBridgeHost.js": PREVIEW_ROOT / "alphaDispositionBridgeHost.js",
    "/alphaDispositionAllowedGetPaths.js": PREVIEW_ROOT
    / "alphaDispositionAllowedGetPaths.js",
    "/static/modules/researchCatAvgoNetIncomeHistory.js": PREVIEW_ROOT
    / "researchCatAvgoNetIncomeHistory.js",
    "/static/modules/researchWmtReconciledHistory.js": PREVIEW_ROOT
    / "researchWmtReconciledHistory.js",
    "/static/modules/researchWmtReconciledContextPolicy.js": PREVIEW_ROOT
    / "researchWmtReconciledContextPolicy.js",
    "/static/modules/researchReconciledHistoryContextPolicy.js": PREVIEW_ROOT
    / "researchReconciledHistoryContextPolicy.js",
    "/static/modules/researchReconciledHistoryContextHost.js": PREVIEW_ROOT
    / "researchReconciledHistoryContextHost.js",
    "/static/researchCatAvgoNetIncomeHistory.css": PREVIEW_ROOT
    / "researchCatAvgoNetIncomeHistory.css",
    "/static/researchWmtReconciledHistory.css": PREVIEW_ROOT
    / "researchWmtReconciledHistory.css",
    "/static/researchReconciledHistoryContextHost.css": PREVIEW_ROOT
    / "researchReconciledHistoryContextHost.css",
    "/researchOperatorNavigation.js": PREVIEW_ROOT / "researchOperatorNavigation.js",
    "/researchOperatorNavigation.css": PREVIEW_ROOT / "researchOperatorNavigation.css",
    "/operatorBrief.js": PREVIEW_ROOT / "operatorBrief.js",
    "/operatorBriefContract.js": PREVIEW_ROOT / "operatorBriefContract.js",
    "/operatorBrief.css": PREVIEW_ROOT / "operatorBrief.css",
    "/researchEarningsCalendar.js": PREVIEW_ROOT / "researchEarningsCalendar.js",
    "/researchEarningsCalendar.css": PREVIEW_ROOT / "researchEarningsCalendar.css",
    "/researchCompanyFinancing.js": PREVIEW_ROOT / "researchCompanyFinancing.js",
    "/researchCompanyFinancing.css": PREVIEW_ROOT / "researchCompanyFinancing.css",
    "/researchAlphabetIssuer.js": PREVIEW_ROOT / "researchAlphabetIssuer.js",
    "/researchAlphabetIssuer.css": PREVIEW_ROOT / "researchAlphabetIssuer.css",
    "/researchRateDriver.js": PREVIEW_ROOT / "researchRateDriver.js",
    "/researchRateDriver.css": PREVIEW_ROOT / "researchRateDriver.css",
    "/researchSpread2s10s.js": PREVIEW_ROOT / "researchSpread2s10s.js",
    "/researchProfitBridge.js": PREVIEW_ROOT / "researchProfitBridge.js",
    "/researchProfitBridge.css": PREVIEW_ROOT / "researchProfitBridge.css",
    "/profitBridgeCanonical.js": PREVIEW_ROOT / "profitBridgeCanonical.js",
    "/companyProfitBridgeCanonical.js": PREVIEW_ROOT / "companyProfitBridgeCanonical.js",
    "/researchFundamentalsComparison.js": PREVIEW_ROOT / "researchFundamentalsComparison.js",
    "/researchFundamentalsComparison.css": PREVIEW_ROOT / "researchFundamentalsComparison.css",
    "/fundamentalsComparisonCanonical.js": PREVIEW_ROOT / "fundamentalsComparisonCanonical.js",
    "/researchLaborMacro.js": PREVIEW_ROOT / "researchLaborMacro.js",
    "/researchLaborMacro.css": PREVIEW_ROOT / "researchLaborMacro.css",
    "/laborMacroCanonical.js": PREVIEW_ROOT / "laborMacroCanonical.js",
    "/researchInflationCpi.js": PREVIEW_ROOT / "researchInflationCpi.js",
    "/researchInflationCpi.css": PREVIEW_ROOT / "researchInflationCpi.css",
    "/researchBeaPce.mjs": PREVIEW_ROOT / "researchBeaPce.mjs",
    "/beaPceCanonical.mjs": PREVIEW_ROOT / "beaPceCanonical.mjs",
    "/researchBeaPce.css": PREVIEW_ROOT / "researchBeaPce.css",
    "/researchFedG17.mjs": PREVIEW_ROOT / "researchFedG17.mjs",
    "/fedG17Canonical.mjs": PREVIEW_ROOT / "fedG17Canonical.mjs",
    "/researchFedG17.css": PREVIEW_ROOT / "researchFedG17.css",
    "/inflationCpiCanonical.js": PREVIEW_ROOT / "inflationCpiCanonical.js",
    "/researchValuationScope.js": PREVIEW_ROOT / "researchValuationScope.js",
    "/researchValuationScope.css": PREVIEW_ROOT / "researchValuationScope.css",
    "/valuationScopeCanonical.js": PREVIEW_ROOT / "valuationScopeCanonical.js",
    "/researchCvxReconciledHistory.js": PREVIEW_ROOT / "researchCvxReconciledHistory.js",
    "/researchCvxReconciledHistory.css": PREVIEW_ROOT / "researchCvxReconciledHistory.css",
    "/cvxReconciledCanonical.js": PREVIEW_ROOT / "cvxReconciledCanonical.js",
    "/researchRetailSales.js": PREVIEW_ROOT / "researchRetailSales.js",
    "/researchRetailSales.css": PREVIEW_ROOT / "researchRetailSales.css",
    "/retailSalesCanonical.js": PREVIEW_ROOT / "retailSalesCanonical.js",
    "/researchPpiMacro.js": PREVIEW_ROOT / "researchPpiMacro.js",
    "/researchPpiMacro.css": PREVIEW_ROOT / "researchPpiMacro.css",
    "/researchHousingRendered.mjs": PREVIEW_ROOT / "researchHousingRendered.mjs",
    "/researchTreasuryCurve.mjs": PREVIEW_ROOT / "researchTreasuryCurve.mjs",
    "/researchTreasuryCurve.css": PREVIEW_ROOT / "researchTreasuryCurve.css",
    "/housingRenderedCanonical.mjs": PREVIEW_ROOT / "housingRenderedCanonical.mjs",
    "/researchHousingRendered.css": PREVIEW_ROOT / "researchHousingRendered.css",
    "/ppiMacroCanonical.js": PREVIEW_ROOT / "ppiMacroCanonical.js",
    "/researchAnnualCashConversion.js": PREVIEW_ROOT / "researchAnnualCashConversion.js",
    "/researchAnnualCashConversion.css": PREVIEW_ROOT / "researchAnnualCashConversion.css",
    "/annualCashConversionCanonical.js": PREVIEW_ROOT / "annualCashConversionCanonical.js",
    "/researchCvxAnnualCash.js": PREVIEW_ROOT / "researchCvxAnnualCash.js",
    "/researchCvxAnnualCash.css": PREVIEW_ROOT / "researchCvxAnnualCash.css",
    "/researchMsftAnnualCash.js": PREVIEW_ROOT / "researchMsftAnnualCash.js",
    "/researchMsftAnnualCash.css": PREVIEW_ROOT / "researchMsftAnnualCash.css",
    "/cvxAnnualCashCanonical.js": PREVIEW_ROOT / "cvxAnnualCashCanonical.js",
    "/researchWeeklyStageContext.mjs": PREVIEW_ROOT / "researchWeeklyStageContext.mjs",
    "/researchWeeklyStageContext.css": PREVIEW_ROOT / "researchWeeklyStageContext.css",
    "/researchWeeklyStageHost.css": PREVIEW_ROOT / "researchWeeklyStageHost.css",
    "/researchSourceRegistry.js": PREVIEW_ROOT / "researchSourceRegistry.js",
    "/researchSourceRegistry.css": PREVIEW_ROOT / "researchSourceRegistry.css",
    "/sourceRegistryCanonical.js": PREVIEW_ROOT / "sourceRegistryCanonical.js",
    "/sectorBreadth.js": PREVIEW_ROOT / "sectorBreadth.js",
    "/sectorBreadthHost.css": PREVIEW_ROOT / "sectorBreadthHost.css",
    "/jolts/researchJolts.js": PREVIEW_ROOT / "jolts" / "researchJolts.js",
    "/jolts/joltsCanonical.js": PREVIEW_ROOT / "jolts" / "joltsCanonical.js",
    "/jolts/researchJolts.css": PREVIEW_ROOT / "jolts" / "researchJolts.css",
    "/researchBeaGdp.mjs": PREVIEW_ROOT / "researchBeaGdp.mjs",
    "/beaGdpCanonical.mjs": PREVIEW_ROOT / "beaGdpCanonical.mjs",
    "/researchBeaGdp.css": PREVIEW_ROOT / "researchBeaGdp.css",
    "/researchEci.mjs": PREVIEW_ROOT / "researchEci.mjs",
    "/eciCanonical.mjs": PREVIEW_ROOT / "eciCanonical.mjs",
    "/researchEci.css": PREVIEW_ROOT / "researchEci.css",
    "/researchG19.mjs": PREVIEW_ROOT / "researchG19.mjs",
    "/g19Canonical.mjs": PREVIEW_ROOT / "g19Canonical.mjs",
    "/researchG19.css": PREVIEW_ROOT / "researchG19.css",
    "/researchMacroOverview.js": PREVIEW_ROOT / "researchMacroOverview.js",
    "/researchMacroOverview.css": PREVIEW_ROOT / "researchMacroOverview.css",
    "/qualificationDigest.js": PREVIEW_ROOT / "qualificationDigest.js",
    "/qualificationDigest.css": PREVIEW_ROOT / "qualificationDigest.css",
    "/terrainSectionNav.js": PREVIEW_ROOT / "terrainSectionNav.js",
    "/terrainSectionNav.css": PREVIEW_ROOT / "terrainSectionNav.css",
    "/researchSourceClockQuality.js": PREVIEW_ROOT / "researchSourceClockQuality.js",
    "/researchSourceClockQuality.css": PREVIEW_ROOT / "researchSourceClockQuality.css",
    "/researchSourceClockQuality12.js": PREVIEW_ROOT / "researchSourceClockQuality12.js",
    "/researchSourceClockQuality12.css": PREVIEW_ROOT / "researchSourceClockQuality12.css",
    "/researchAmdTaggedCashScopes.js": PREVIEW_ROOT / "researchAmdTaggedCashScopes.js",
    "/researchAmdTaggedCashScopes.css": PREVIEW_ROOT / "researchAmdTaggedCashScopes.css",
    "/researchAmdTaggedCashHost.css": PREVIEW_ROOT / "researchAmdTaggedCashHost.css",
    "/amdTaggedCashScopesCanonical.js": PREVIEW_ROOT / "amdTaggedCashScopesCanonical.js",
}

MEDIA_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".html": "text/html; charset=utf-8",
}

# Renderers emit layout style attributes (terrain bar width, valuation mark left).
# style-src-attr allows those attributes; scripts and fetches stay self-only.
CSP = (
    "default-src 'self'; "
    "connect-src 'self'; "
    "img-src 'self' data:; "
    "style-src 'self'; "
    "style-src-attr 'unsafe-inline'; "
    "script-src 'self'; "
    "font-src 'self'; "
    "object-src 'none'; "
    "worker-src 'none'; "
    "base-uri 'none'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return False
    return True


def canonical_request_path(raw: str) -> str | None:
    text = str(raw or "")
    if not text.startswith("/"):
        return None
    current = text
    for _ in range(4):
        decoded = unquote(current)
        if decoded == current:
            break
        current = decoded
    if "\\" in current or "\x00" in current:
        return None
    parts = current.split("/")
    if any(part in {".", ".."} for part in parts):
        return None
    if "//" in current:
        return None
    return current


def request_host_allowed(host: str | None) -> bool:
    return str(host or "").strip().lower() in ALLOWED_HOSTS


def request_origin_allowed(origin: str | None) -> bool:
    if origin is None or str(origin).strip() == "":
        return True
    return str(origin).strip().rstrip("/").lower() in ALLOWED_ORIGINS


def _regular_file_inside(candidate: Path, root: Path) -> Path | None:
    try:
        if candidate.is_symlink() or root.is_symlink():
            return None
        resolved = candidate.resolve()
        root_resolved = root.resolve()
    except OSError:
        return None
    if resolved.is_symlink() or not _inside(resolved, root_resolved):
        return None
    if not resolved.is_file():
        return None
    return resolved


def preview_index_file() -> Path | None:
    return _regular_file_inside(PREVIEW_ROOT / "index.html", PREVIEW_ROOT)


def _static_file(url_path: str) -> Path | None:
    canonical = canonical_request_path(url_path)
    if canonical is None:
        return None
    candidate = STATIC_ALLOWLIST.get(canonical)
    if candidate is None:
        return None
    preview_roots = {
        "/preview.css": PREVIEW_ROOT,
        "/preview.js": PREVIEW_ROOT,
        "/researchAlphaDisposition.js": PREVIEW_ROOT,
        "/researchAlphaDisposition.css": PREVIEW_ROOT,
        "/alphaDispositionBridgeHost.js": PREVIEW_ROOT,
        "/alphaDispositionAllowedGetPaths.js": PREVIEW_ROOT,
        "/static/modules/researchCatAvgoNetIncomeHistory.js": PREVIEW_ROOT,
        "/static/modules/researchWmtReconciledHistory.js": PREVIEW_ROOT,
        "/static/modules/researchWmtReconciledContextPolicy.js": PREVIEW_ROOT,
        "/static/modules/researchReconciledHistoryContextPolicy.js": PREVIEW_ROOT,
        "/static/modules/researchEvidenceAuditCards.js": PREVIEW_ROOT,
        "/static/modules/researchTickerContextCandidatePolicy.js": PREVIEW_ROOT,
        "/static/modules/researchSemicapHistory.js": PREVIEW_ROOT,
        "/static/modules/researchReconciledHistoryContextHost.js": PREVIEW_ROOT,
        "/static/researchCatAvgoNetIncomeHistory.css": PREVIEW_ROOT,
        "/static/researchWmtReconciledHistory.css": PREVIEW_ROOT,
        "/static/researchReconciledHistoryContextHost.css": PREVIEW_ROOT,
        "/researchOperatorNavigation.js": PREVIEW_ROOT,
        "/researchOperatorNavigation.css": PREVIEW_ROOT,
        "/operatorBrief.js": PREVIEW_ROOT,
        "/operatorBriefContract.js": PREVIEW_ROOT,
        "/operatorBrief.css": PREVIEW_ROOT,
        "/researchEarningsCalendar.js": PREVIEW_ROOT,
        "/researchEarningsCalendar.css": PREVIEW_ROOT,
        "/researchCompanyFinancing.js": PREVIEW_ROOT,
        "/researchCompanyFinancing.css": PREVIEW_ROOT,
        "/researchAlphabetIssuer.js": PREVIEW_ROOT,
        "/researchAlphabetIssuer.css": PREVIEW_ROOT,
        "/researchRateDriver.js": PREVIEW_ROOT,
        "/researchRateDriver.css": PREVIEW_ROOT,
        "/researchSpread2s10s.js": PREVIEW_ROOT,
        "/researchProfitBridge.js": PREVIEW_ROOT,
        "/researchProfitBridge.css": PREVIEW_ROOT,
        "/profitBridgeCanonical.js": PREVIEW_ROOT,
        "/companyProfitBridgeCanonical.js": PREVIEW_ROOT,
        "/researchFundamentalsComparison.js": PREVIEW_ROOT,
        "/researchFundamentalsComparison.css": PREVIEW_ROOT,
        "/fundamentalsComparisonCanonical.js": PREVIEW_ROOT,
        "/researchLaborMacro.js": PREVIEW_ROOT,
        "/researchLaborMacro.css": PREVIEW_ROOT,
        "/laborMacroCanonical.js": PREVIEW_ROOT,
        "/researchInflationCpi.js": PREVIEW_ROOT,
        "/researchInflationCpi.css": PREVIEW_ROOT,
        "/researchBeaPce.mjs": PREVIEW_ROOT,
        "/beaPceCanonical.mjs": PREVIEW_ROOT,
        "/researchBeaPce.css": PREVIEW_ROOT,
        "/researchFedG17.mjs": PREVIEW_ROOT,
        "/fedG17Canonical.mjs": PREVIEW_ROOT,
        "/researchFedG17.css": PREVIEW_ROOT,
        "/inflationCpiCanonical.js": PREVIEW_ROOT,
        "/researchValuationScope.js": PREVIEW_ROOT,
        "/researchValuationScope.css": PREVIEW_ROOT,
        "/valuationScopeCanonical.js": PREVIEW_ROOT,
        "/researchCvxReconciledHistory.js": PREVIEW_ROOT,
        "/researchCvxReconciledHistory.css": PREVIEW_ROOT,
        "/cvxReconciledCanonical.js": PREVIEW_ROOT,
        "/researchRetailSales.js": PREVIEW_ROOT,
        "/researchRetailSales.css": PREVIEW_ROOT,
        "/retailSalesCanonical.js": PREVIEW_ROOT,
        "/researchPpiMacro.js": PREVIEW_ROOT,
        "/researchPpiMacro.css": PREVIEW_ROOT,
        "/researchHousingRendered.mjs": PREVIEW_ROOT,
        "/researchTreasuryCurve.mjs": PREVIEW_ROOT,
        "/researchTreasuryCurve.css": PREVIEW_ROOT,
        "/housingRenderedCanonical.mjs": PREVIEW_ROOT,
        "/researchHousingRendered.css": PREVIEW_ROOT,
        "/ppiMacroCanonical.js": PREVIEW_ROOT,
        "/researchAnnualCashConversion.js": PREVIEW_ROOT,
        "/researchAnnualCashConversion.css": PREVIEW_ROOT,
        "/annualCashConversionCanonical.js": PREVIEW_ROOT,
        "/researchCvxAnnualCash.js": PREVIEW_ROOT,
        "/researchCvxAnnualCash.css": PREVIEW_ROOT,
        "/researchMsftAnnualCash.js": PREVIEW_ROOT,
        "/researchMsftAnnualCash.css": PREVIEW_ROOT,
        "/cvxAnnualCashCanonical.js": PREVIEW_ROOT,
        "/researchWeeklyStageContext.mjs": PREVIEW_ROOT,
        "/researchWeeklyStageContext.css": PREVIEW_ROOT,
        "/researchWeeklyStageHost.css": PREVIEW_ROOT,
        "/researchSourceRegistry.js": PREVIEW_ROOT,
        "/researchSourceRegistry.css": PREVIEW_ROOT,
        "/sourceRegistryCanonical.js": PREVIEW_ROOT,
        "/sectorBreadth.js": PREVIEW_ROOT,
        "/sectorBreadthHost.css": PREVIEW_ROOT,
        "/jolts/researchJolts.js": PREVIEW_ROOT,
        "/jolts/joltsCanonical.js": PREVIEW_ROOT,
        "/jolts/researchJolts.css": PREVIEW_ROOT,
        "/researchBeaGdp.mjs": PREVIEW_ROOT,
        "/beaGdpCanonical.mjs": PREVIEW_ROOT,
        "/researchBeaGdp.css": PREVIEW_ROOT,
        "/researchEci.mjs": PREVIEW_ROOT,
        "/eciCanonical.mjs": PREVIEW_ROOT,
        "/researchEci.css": PREVIEW_ROOT,
        "/researchG19.mjs": PREVIEW_ROOT,
        "/g19Canonical.mjs": PREVIEW_ROOT,
        "/researchG19.css": PREVIEW_ROOT,
        "/researchMacroOverview.js": PREVIEW_ROOT,
        "/researchMacroOverview.css": PREVIEW_ROOT,
        "/qualificationDigest.js": PREVIEW_ROOT,
        "/qualificationDigest.css": PREVIEW_ROOT,
        "/terrainSectionNav.js": PREVIEW_ROOT,
        "/terrainSectionNav.css": PREVIEW_ROOT,
        "/researchSourceClockQuality.js": PREVIEW_ROOT,
        "/researchSourceClockQuality.css": PREVIEW_ROOT,
        "/researchSourceClockQuality12.js": PREVIEW_ROOT,
        "/researchSourceClockQuality12.css": PREVIEW_ROOT,
        "/researchAmdTaggedCashScopes.js": PREVIEW_ROOT,
        "/researchAmdTaggedCashScopes.css": PREVIEW_ROOT,
        "/researchAmdTaggedCashHost.css": PREVIEW_ROOT,
        "/amdTaggedCashScopesCanonical.js": PREVIEW_ROOT,
        "/static/modules/researchSourceCoverage.js": PREVIEW_ROOT,
        "/static/modules/driverStudies.js": PREVIEW_ROOT,
        "/static/modules/researchCachedScreener.js": PREVIEW_ROOT,
        "/static/researchCachedScreener.css": PREVIEW_ROOT,
    }
    root = preview_roots.get(canonical, STATIC_DIR)
    return _regular_file_inside(candidate, root)


app = FastAPI(
    title="Research cache preview",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@app.middleware("http")
async def allowlist_guard(request: Request, call_next: Callable) -> Response:
    if not request_host_allowed(request.headers.get("host")):
        return JSONResponse(
            {"ok": False, "error": "Host is not the loopback preview."}, status_code=403
        )
    if not request_origin_allowed(request.headers.get("origin")):
        return JSONResponse(
            {"ok": False, "error": "Origin is not the loopback preview."},
            status_code=403,
        )
    if request.method not in {"GET", "HEAD"}:
        return JSONResponse(
            {"ok": False, "error": "Preview is read-only."}, status_code=405
        )
    path = canonical_request_path(request.url.path)
    if path is None or (path not in SAFE_GET_PATHS and path not in STATIC_ALLOWLIST):
        return JSONResponse(
            {"ok": False, "error": "Route is not on the preview allowlist."},
            status_code=404,
        )
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = CSP
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/", response_class=HTMLResponse, response_model=None)
@app.get("/index.html", response_class=HTMLResponse, response_model=None)
def preview_index() -> HTMLResponse:
    path = preview_index_file()
    if path is None:
        return HTMLResponse("Preview index is unavailable.", status_code=404)
    html = path.read_text(encoding="utf-8")
    return HTMLResponse(html)


@app.get("/favicon.ico")
def favicon() -> Response:
    return Response(status_code=204)


@app.get("/preview.css")
@app.get("/preview.js")
@app.get("/static/styles.css")
@app.get("/static/overhaul.css")
@app.get("/static/readability.css")
@app.get("/static/driverStudies.css")
@app.get("/static/researchFoundations.css")
@app.get("/static/researchSourceCoverage.css")
@app.get("/static/marketTerrain.css")
@app.get("/static/valuationWorkbook.css")
@app.get("/static/researchEvidenceAuditCards.css")
@app.get("/static/researchWatchlists.css")
@app.get("/static/researchCachedScreener.css")
@app.get("/static/researchRelationshipStudy.css")
@app.get("/static/researchCompanyOperatingHistory.css")
@app.get("/static/researchTailRiskEvidence.css")
@app.get("/static/researchBenchmarkQualificationEvidence.css")
@app.get("/static/researchCandidateCompanyHistory.css")
@app.get("/static/modules/format.js")
@app.get("/static/modules/researchDesk.js")
@app.get("/static/modules/researchScreener.js")
@app.get("/static/modules/researchTabs.js")
@app.get("/static/modules/driverStudies.js")
@app.get("/static/modules/driverStudyExportContract.js")
@app.get("/static/modules/researchFoundations.js")
@app.get("/static/modules/researchSourceCoverage.js")
@app.get("/static/modules/marketTerrain.js")
@app.get("/static/modules/valuationWorkbook.js")
@app.get("/static/modules/valuationWorkbookMath.js")
@app.get("/static/modules/industryTotalReturnEvidence.js")
@app.get("/static/modules/researchEvidenceAuditCards.js")
@app.get("/static/modules/researchWatchlists.js")
@app.get("/static/modules/researchMacroSources.js")
@app.get("/static/modules/researchCachedScreener.js")
@app.get("/static/modules/researchRelationshipStudy.js")
@app.get("/static/modules/researchCompanyOperatingHistory.js")
@app.get("/static/modules/researchTailRiskEvidence.js")
@app.get("/static/modules/researchBenchmarkQualificationEvidence.js")
@app.get("/static/modules/researchTickerContext.js")
@app.get("/static/modules/researchTickerContextCandidatePolicy.js")
@app.get("/static/modules/researchSemicapHistory.js")
@app.get("/static/modules/researchCandidateCompanyHistory.js")
@app.get("/researchAlphaDisposition.js")
@app.get("/researchAlphaDisposition.css")
@app.get("/alphaDispositionBridgeHost.js")
@app.get("/alphaDispositionAllowedGetPaths.js")
@app.get("/static/modules/researchCatAvgoNetIncomeHistory.js")
@app.get("/static/modules/researchWmtReconciledHistory.js")
@app.get("/static/modules/researchWmtReconciledContextPolicy.js")
@app.get("/static/modules/researchReconciledHistoryContextPolicy.js")
@app.get("/static/modules/researchReconciledHistoryContextHost.js")
@app.get("/static/researchCatAvgoNetIncomeHistory.css")
@app.get("/static/researchWmtReconciledHistory.css")
@app.get("/static/researchReconciledHistoryContextHost.css")
@app.get("/researchOperatorNavigation.js")
@app.get("/researchOperatorNavigation.css")
@app.get("/operatorBrief.js")
@app.get("/operatorBriefContract.js")
@app.get("/operatorBrief.css")
@app.get("/researchEarningsCalendar.js")
@app.get("/researchEarningsCalendar.css")
@app.get("/researchCompanyFinancing.js")
@app.get("/researchCompanyFinancing.css")
@app.get("/researchAlphabetIssuer.js")
@app.get("/researchAlphabetIssuer.css")
@app.get("/researchRateDriver.js")
@app.get("/researchRateDriver.css")
@app.get("/researchSpread2s10s.js")
@app.get("/researchProfitBridge.js")
@app.get("/researchProfitBridge.css")
@app.get("/profitBridgeCanonical.js")
@app.get("/companyProfitBridgeCanonical.js")
@app.get("/researchFundamentalsComparison.js")
@app.get("/researchFundamentalsComparison.css")
@app.get("/fundamentalsComparisonCanonical.js")
@app.get("/researchLaborMacro.js")
@app.get("/researchLaborMacro.css")
@app.get("/laborMacroCanonical.js")
@app.get("/researchInflationCpi.js")
@app.get("/researchInflationCpi.css")
@app.get("/researchBeaPce.mjs")
@app.get("/beaPceCanonical.mjs")
@app.get("/researchBeaPce.css")
@app.get("/researchFedG17.mjs")
@app.get("/fedG17Canonical.mjs")
@app.get("/researchFedG17.css")
@app.get("/inflationCpiCanonical.js")
@app.get("/researchValuationScope.js")
@app.get("/researchValuationScope.css")
@app.get("/valuationScopeCanonical.js")
@app.get("/researchCvxReconciledHistory.js")
@app.get("/researchCvxReconciledHistory.css")
@app.get("/cvxReconciledCanonical.js")
@app.get("/researchRetailSales.js")
@app.get("/researchRetailSales.css")
@app.get("/retailSalesCanonical.js")
@app.get("/researchPpiMacro.js")
@app.get("/researchPpiMacro.css")
@app.get("/researchHousingRendered.mjs")
@app.get("/researchTreasuryCurve.mjs")
@app.get("/researchTreasuryCurve.css")
@app.get("/housingRenderedCanonical.mjs")
@app.get("/researchHousingRendered.css")
@app.get("/ppiMacroCanonical.js")
@app.get("/researchAnnualCashConversion.js")
@app.get("/researchAnnualCashConversion.css")
@app.get("/annualCashConversionCanonical.js")
@app.get("/researchCvxAnnualCash.js")
@app.get("/researchCvxAnnualCash.css")
@app.get("/researchMsftAnnualCash.js")
@app.get("/researchMsftAnnualCash.css")
@app.get("/cvxAnnualCashCanonical.js")
@app.get("/researchWeeklyStageContext.mjs")
@app.get("/researchWeeklyStageContext.css")
@app.get("/researchWeeklyStageHost.css")
@app.get("/researchSourceRegistry.js")
@app.get("/researchSourceRegistry.css")
@app.get("/sourceRegistryCanonical.js")
@app.get("/sectorBreadth.js")
@app.get("/sectorBreadthHost.css")
@app.get("/jolts/researchJolts.js")
@app.get("/jolts/joltsCanonical.js")
@app.get("/jolts/researchJolts.css")
@app.get("/researchBeaGdp.mjs")
@app.get("/beaGdpCanonical.mjs")
@app.get("/researchBeaGdp.css")
@app.get("/researchEci.mjs")
@app.get("/eciCanonical.mjs")
@app.get("/researchEci.css")
@app.get("/researchG19.mjs")
@app.get("/g19Canonical.mjs")
@app.get("/researchG19.css")
@app.get("/researchMacroOverview.js")
@app.get("/researchMacroOverview.css")
@app.get("/qualificationDigest.js")
@app.get("/qualificationDigest.css")
@app.get("/terrainSectionNav.js")
@app.get("/terrainSectionNav.css")
@app.get("/researchSourceClockQuality.js")
@app.get("/researchSourceClockQuality.css")
@app.get("/researchSourceClockQuality12.js")
@app.get("/researchSourceClockQuality12.css")
@app.get("/researchAmdTaggedCashScopes.js")
@app.get("/researchAmdTaggedCashScopes.css")
@app.get("/researchAmdTaggedCashHost.css")
@app.get("/amdTaggedCashScopesCanonical.js")
def preview_static(request: Request) -> Response:
    path = _static_file(request.url.path)
    if path is None:
        return JSONResponse(
            {"ok": False, "error": "Static asset is not on the preview allowlist."},
            status_code=404,
        )
    media = MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(path, media_type=media)


@app.get("/MACRO_BRIEF_PUBLIC.json")
def preview_macro_brief_public(request: Request) -> Response:
    query = request.scope.get("query_string") or b""
    raw_path = request.scope.get("raw_path") or b""
    url_text = str(request.url)
    if query or b"?" in raw_path or "?" in url_text or bool(request.url.query):
        return JSONResponse(
            {"ok": False, "error": "Query is not accepted on the pinned macro brief."},
            status_code=400,
        )
    client_host = request.client.host if request.client is not None else None
    if not peer_is_trusted_loopback(client_host):
        return JSONResponse(
            {"ok": False, "error": "Peer is not the trusted loopback preview."},
            status_code=403,
        )
    if request.url.path.startswith("/api/"):
        try:
            _require_api_key_if_set(request, x_api_key=request.headers.get("X-API-Key"), x_user=request.headers.get("X-User"))
        except Exception as exc:
            status_code = getattr(exc, "status_code", 401)
            detail = getattr(exc, "detail", "Operator authorization required.")
            return JSONResponse({"ok": False, "error": str(detail)}, status_code=status_code)
    data = read_verified_payload()
    if data is None or len(data) != MACRO_BRIEF_BYTES:
        return JSONResponse(
            {"ok": False, "error": "Pinned macro brief is unavailable."},
            status_code=404,
        )
    return Response(content=data, media_type="application/json; charset=utf-8")


def _preview_driver_summary_store_key(
    frequency: str, cutoff: date, identity: tuple[Any, ...]
) -> tuple[Any, ...]:
    return (
        PREVIEW_DRIVER_SUMMARY_CACHE_KEY,
        frequency,
        cutoff.isoformat(),
        identity[0],
        identity,
    )


def _preview_driver_summary_is_compact(payload: dict[str, Any]) -> bool:
    delivery = payload.get("delivery")
    return isinstance(delivery, dict) and delivery.get("view") == "summary"


def build_preview_driver_summary(
    *,
    frequency: str,
    as_of: str | date | None,
    data_scope: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the interactive driver summary, memoized by stable source identity."""
    freq = str(frequency or "daily").strip().lower()
    cutoff = _as_of_date(as_of)
    if freq not in ALLOWED_FREQUENCIES:
        return build_driver_study_payload(
            frequency=frequency, as_of=as_of, skill_dir=SKILL_DIR, data_scope=data_scope
        )
    if cutoff is None:
        return build_driver_study_payload(
            frequency=freq, as_of=as_of, skill_dir=SKILL_DIR, data_scope=data_scope
        )
    scope = data_scope if isinstance(data_scope, dict) else operator_data_scope(SKILL_DIR)
    compact_dir = scope.get("compact_dir")
    source_tickers = driver_source_tickers()

    def identity_fn() -> tuple[Any, ...] | None:
        return compact_source_identity(compact_dir, source_tickers)

    identity = identity_fn()
    if identity is None:
        if compact_dir_present(compact_dir):
            return deliver_driver_study_payload(
                _driver_fail_closed("source_identity_unavailable"),
                view="summary",
            )
        full = build_driver_study_payload(
            frequency=freq, as_of=cutoff, skill_dir=SKILL_DIR, data_scope=scope
        )
        if full.get("status") == "invalid":
            return full
        return deliver_driver_study_payload(full, view="summary")

    full_cacheable = False

    def compute() -> dict[str, Any]:
        nonlocal full_cacheable
        full = build_driver_study_payload(
            frequency=freq, as_of=cutoff, skill_dir=SKILL_DIR, data_scope=scope
        )
        full_cacheable = _driver_payload_cacheable(full)
        if full.get("status") == "invalid":
            return full
        return deliver_driver_study_payload(full, view="summary")

    cache_key = _preview_driver_summary_store_key(freq, cutoff, identity)
    payload = _PREVIEW_DRIVER_SUMMARY_MEMO.get_or_compute(
        cache_key,
        compute,
        identity_fn=identity_fn,
        expected_identity=identity,
        cacheable_fn=lambda compact: full_cacheable
        and _preview_driver_summary_is_compact(compact),
        fail_closed_fn=_driver_fail_closed,
        store_key_fn=lambda stable: _preview_driver_summary_store_key(
            freq, cutoff, stable
        ),
    )
    if isinstance(payload, dict) and payload.get("status") == "invalid":
        return payload
    if isinstance(payload, dict) and _preview_driver_summary_is_compact(payload):
        return payload
    return deliver_driver_study_payload(payload, view="summary")


@app.get("/api/research-desk/driver-studies", response_model=ApiResponse)
def preview_driver_studies(
    frequency: str = Query(default="daily", max_length=16),
    as_of: str | None = Query(default=None, max_length=32),
    view: str = Query(default="summary", max_length=16),
) -> ApiResponse:
    delivery_view = _study_delivery_view(view)
    if delivery_view != "summary":
        return _preview_driver_studies_with_gaps(
            research_driver_studies(frequency=frequency, as_of=as_of, view=view)
        )
    freq = str(frequency or "daily").strip().lower()
    cutoff = _as_of_date(as_of)
    if freq not in ALLOWED_FREQUENCIES or cutoff is None:
        return _preview_driver_studies_with_gaps(
            research_driver_studies(frequency=frequency, as_of=as_of, view=view)
        )
    try:
        payload = build_preview_driver_summary(
            frequency=freq,
            as_of=cutoff,
            data_scope=operator_data_scope(SKILL_DIR),
        )
        if payload.get("status") == "invalid":
            return ApiResponse(
                ok=False,
                error=str(payload.get("detail") or payload.get("reason") or "invalid"),
            )
        return _ok(attach_driver_coverage_gaps(payload))
    except Exception as exc:
        return _err("research_driver_studies", exc)


def _preview_driver_studies_with_gaps(response: ApiResponse) -> ApiResponse:
    if response.ok and isinstance(response.data, dict):
        return _ok(attach_driver_coverage_gaps(response.data))
    return response


@app.get("/api/research-desk/industry-study", response_model=ApiResponse)
def preview_industry_study(
    dataset: str = Query(default="local_sector_etf_proxy", max_length=64),
    signal: str = Query(default="momentum", max_length=32),
    lookback: int = Query(default=12, ge=1, le=36),
    skip: int = Query(default=1, ge=0, le=12),
    trading_bps: float | None = Query(default=None, ge=0, le=200),
    trading_cost_bps: float | None = Query(default=None, ge=0, le=200),
    borrow_bps: float | None = Query(default=None, ge=0, le=500),
    annual_borrow_bps: float | None = Query(default=None, ge=0, le=500),
    start: str | None = Query(default=None, max_length=10, alias="from"),
    end: str | None = Query(default=None, max_length=10, alias="through"),
    as_of: str | None = Query(default=None, max_length=32),
    view: str = Query(default="summary", max_length=16),
) -> ApiResponse:
    return research_industry_study(
        dataset=dataset,
        signal=signal,
        lookback=lookback,
        skip=skip,
        trading_bps=trading_bps,
        trading_cost_bps=trading_cost_bps,
        borrow_bps=borrow_bps,
        annual_borrow_bps=annual_borrow_bps,
        start=start,
        end=end,
        as_of=as_of,
        view=view,
    )


@app.get("/api/research-desk/foundations", response_model=ApiResponse)
def preview_foundations() -> ApiResponse:
    return research_foundations()


@app.get("/api/research-desk/source-coverage", response_model=ApiResponse)
def preview_source_coverage() -> ApiResponse:
    try:
        as_of = date.today().isoformat()
        return _ok(cached_session_source_coverage(as_of=as_of))
    except Exception as exc:
        return _err("research_source_coverage", exc)


@app.get("/api/research-desk/market-terrain", response_model=ApiResponse)
def preview_market_terrain(
    horizon: int = Query(default=1),
    selected: str | None = Query(default=None, max_length=16),
    as_of: str | None = Query(default=None, max_length=32),
) -> ApiResponse:
    return research_market_terrain(horizon=horizon, selected=selected, as_of=as_of)


@app.get("/api/research-desk/valuation-prefill", response_model=ApiResponse)
def preview_valuation_prefill(
    ticker: str = Query(default="", max_length=16),
    as_of: str | None = Query(default=None, max_length=32),
) -> ApiResponse:
    return research_valuation_prefill(ticker=ticker, as_of=as_of)


@app.get("/api/research-desk/industry-total-return-evidence", response_model=ApiResponse)
def preview_industry_total_return_evidence() -> ApiResponse:
    return research_industry_total_return_evidence()


@app.get("/api/research-desk/data-repair-readiness", response_model=ApiResponse)
def preview_data_repair_readiness() -> ApiResponse:
    return research_data_repair_readiness()


@app.get("/api/research-desk/prospective-readiness-audit", response_model=ApiResponse)
def preview_prospective_readiness_audit() -> ApiResponse:
    return correct_preview_prospective_response(research_prospective_readiness_audit())


@app.get("/api/research-desk/watchlist-market-data", response_model=ApiResponse)
def preview_watchlist_market_data(
    tickers: str = Query(..., max_length=320),
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    return research_watchlist_market_data(tickers=tickers, as_of=as_of)


@app.get("/api/research-desk/macro-sources", response_model=ApiResponse)
def preview_macro_sources(as_of: str = Query(..., max_length=32)) -> ApiResponse:
    return research_macro_sources(as_of=as_of)


@app.get("/api/research-desk/cached-screener", response_model=ApiResponse)
def preview_cached_screener(as_of: str = Query(..., max_length=32)) -> ApiResponse:
    return research_cached_screener(as_of=as_of)


@app.get("/api/research-desk/cached-screener-leadership", response_model=ApiResponse)
def preview_cached_screener_leadership(request: Request) -> ApiResponse:
    return research_cached_screener_leadership(request)


@app.get("/api/research-desk/relationship-study", response_model=ApiResponse)
def preview_relationship_study(
    request: Request,
    tickers: str = Query(..., max_length=64),
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    if tickers not in PREVIEW_RELATIONSHIP_TICKER_QUERIES:
        return research_relationship_study(request, tickers="MSFT", as_of=as_of)
    return research_relationship_study(request, tickers=tickers, as_of=as_of)


@app.get("/api/research-desk/company-operating-history", response_model=ApiResponse)
def preview_company_operating_history(
    request: Request,
    ticker: str = Query(..., max_length=16),
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    symbol = ticker.strip().upper()
    if symbol not in PREVIEW_COMPANY_HISTORY_TICKERS:
        return research_company_operating_history(request, ticker="MSFT", as_of=as_of)
    return research_company_operating_history(request, ticker=symbol, as_of=as_of)


@app.get("/api/research-desk/tail-risk-evidence", response_model=ApiResponse)
def preview_tail_risk_evidence(
    request: Request,
    tickers: str = Query(..., max_length=64),
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    if tickers != PREVIEW_TAIL_RISK_TICKER_QUERY:
        return research_tail_risk_evidence(request, tickers="MSFT", as_of=as_of)
    return research_tail_risk_evidence(request, tickers=tickers, as_of=as_of)


@app.get("/api/research-desk/benchmark-qualification-evidence", response_model=ApiResponse)
def preview_benchmark_qualification_evidence(
    request: Request,
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    return research_benchmark_qualification_evidence(request, as_of=as_of)


@app.get("/api/research-desk/candidate-company-operating-history", response_model=ApiResponse)
def preview_candidate_company_operating_history(
    request: Request,
    ticker: str = Query(..., max_length=16),
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    if ticker.strip().upper() in SEMICAP_TICKERS:
        return _ok(semicap_history(request, ticker, as_of))
    return research_candidate_company_operating_history(
        request, ticker=ticker, as_of=as_of
    )


@app.get("/api/research-desk/alpha-disposition-evidence", response_model=ApiResponse)
def preview_alpha_disposition_evidence(request: Request) -> ApiResponse:
    return research_alpha_disposition_evidence(request)


@app.get("/api/research-desk/reconciled-net-income-operating-history", response_model=ApiResponse)
def preview_reconciled_net_income_operating_history(
    request: Request,
    ticker: str = Query(..., max_length=16),
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    return research_reconciled_net_income_operating_history(
        request, ticker=ticker, as_of=as_of
    )


@app.get("/api/research-desk/reconciled-wmt-operating-history", response_model=ApiResponse)
def preview_reconciled_wmt_operating_history(
    request: Request,
    ticker: str = Query(..., max_length=16),
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    return research_reconciled_wmt_operating_history(
        request, ticker=ticker, as_of=as_of
    )


@app.get("/api/research-desk/earnings-calendar", response_model=ApiResponse)
def preview_earnings_calendar(request: Request) -> ApiResponse:
    return research_earnings_calendar(request)


@app.get("/api/research-desk/company-financing", response_model=ApiResponse)
def preview_company_financing(request: Request) -> ApiResponse:
    return research_company_financing(request)


@app.get(
    "/api/research-desk/alphabet-issuer-operating-history",
    response_model=ApiResponse,
)
def preview_alphabet_issuer_operating_history(request: Request) -> ApiResponse:
    return research_alphabet_issuer_operating_history(request)


@app.get("/api/research-desk/alphabet-issuer-financing", response_model=ApiResponse)
def preview_alphabet_issuer_financing(request: Request) -> ApiResponse:
    return research_alphabet_issuer_financing(request)


@app.get("/api/research-desk/rate-driver", response_model=ApiResponse)
def preview_rate_driver(request: Request) -> ApiResponse:
    return research_rate_driver(request)


@app.get("/api/research-desk/spread-2s10s", response_model=ApiResponse)
def preview_spread_2s10s(request: Request) -> ApiResponse:
    return research_spread_2s10s(request)


@app.get("/api/research-desk/alphabet-profit-bridge", response_model=ApiResponse)
def preview_alphabet_profit_bridge(request: Request) -> ApiResponse:
    return research_alphabet_profit_bridge(request)


@app.get("/api/research-desk/company-profit-bridge", response_model=ApiResponse)
def preview_company_profit_bridge(request: Request) -> ApiResponse:
    return research_company_profit_bridge(request)


@app.get("/api/research-desk/fundamentals-comparison", response_model=ApiResponse)
def preview_fundamentals_comparison(request: Request) -> ApiResponse:
    return research_fundamentals_comparison(request)


@app.get("/api/research-desk/labor-macro", response_model=ApiResponse)
def preview_labor_macro(request: Request) -> ApiResponse:
    return research_labor_macro(request)


@app.get("/api/research-desk/inflation-cpi", response_model=ApiResponse)
def preview_inflation_cpi(request: Request) -> ApiResponse:
    return research_inflation_cpi(request)


@app.get("/api/research-desk/valuation-scope", response_model=ApiResponse)
def preview_valuation_scope(request: Request) -> ApiResponse:
    return research_valuation_scope(request)


@app.get(
    "/api/research-desk/reconciled-cvx-operating-history",
    response_model=ApiResponse,
)
def preview_reconciled_cvx_operating_history(request: Request) -> ApiResponse:
    return research_reconciled_cvx_operating_history(request)


@app.get("/api/research-desk/retail-sales", response_model=ApiResponse)
def preview_retail_sales(request: Request) -> ApiResponse:
    return research_retail_sales(request)


@app.get("/api/research-desk/ppi-macro", response_model=ApiResponse)
def preview_ppi_macro(request: Request) -> ApiResponse:
    return research_ppi_macro(request)


@app.get("/api/research-desk/bea-pce-release", response_model=ApiResponse)
def preview_bea_pce(request: Request) -> ApiResponse:
    operator = request.client is not None and request.client.host == HOST
    return ApiResponse(**research_bea_pce(request, operator_authorized=operator))


@app.get("/api/research-desk/fed-g17-table11", response_model=ApiResponse)
def preview_fed_g17(request: Request) -> ApiResponse:
    operator = request.client is not None and request.client.host == HOST
    return ApiResponse(**research_fed_g17(request, operator_authorized=operator))


@app.get("/api/research-desk/annual-cash-conversion", response_model=ApiResponse)
def preview_annual_cash_conversion(request: Request) -> ApiResponse:
    return research_annual_cash_conversion(request)


@app.get("/api/research-desk/cvx-annual-cash", response_model=ApiResponse)
def preview_cvx_annual_cash(request: Request) -> Response | ApiResponse:
    if request.client is None or request.client.host != HOST:
        return JSONResponse({"ok": False, "error": "Operator authorization required."}, status_code=403)
    return research_cvx_annual_cash(request)


@app.get("/api/research-desk/msft-annual-cash", response_model=ApiResponse)
def preview_msft_annual_cash(request: Request) -> ApiResponse:
    operator = request.client is not None and request.client.host == HOST
    return ApiResponse(**research_msft_annual_cash(request, operator_authorized=operator))


@app.get("/api/research-desk/weekly-stage-context")
def preview_weekly_stage_context(request: Request) -> Response:
    return weekly_stage_get(request, audience="operator" if request.client is not None and request.client.host == HOST else "tenant")


@app.get("/api/research-desk/housing-rendered", response_model=ApiResponse)
def preview_housing_rendered(request: Request) -> ApiResponse:
    # The parent middleware already enforces canonical allowlist, host, origin and GET.
    # Server-derived peer must be loopback; no caller auth/trust field is consumed.
    operator = request.client is not None and request.client.host == HOST
    return ApiResponse(**research_housing_rendered(request, operator_authorized=operator))


_FOUR_MOUNT_SOURCE_PINS = (
    ("bea_evidence/data/bea_pce_payload.json", "5f530874f58ab6bc19c88116a7eb29e98ef417d1bb7f6f16c722281d4fda7676", 2520),
    ("g17_evidence/data/fed_g17_payload.json", "946742de59d89b8c493cab8e6a38b5a3966afe628fb436b0331ce75f29ffa011", 13506),
    ("out/msft_annual_cash.json", "f1c1f336f3373336fb73ce2e5ec11bc343c2468777cb62d8f86a8f281420a05b", 14148),
    ("treasury_curve.json", "9e2fff24977e81f61a94916aa3aac5ef00e5244a85e0a72cdc3d8842097cd45f", 5304),
)
_FIVE_MOUNT_SOURCE_PINS = _FOUR_MOUNT_SOURCE_PINS + (
    ("jolts/out/jolts.json", "8f13840728ade394626c4706c5805d89f1d73fc7de93315201a62d601ee49215", 89421),
)
_THREE_MOUNT_SOURCE_PINS = (
    ("data/bea_gdp_payload.json", "ab6e4307c52644fb2e65fdda0a2fd0ea77f067ff14da3d5ca3f4f039987f18d4", 3557),
    ("eci_evidence/data/eci_payload.json", "72426be7686ea56a0d9060d7e34f9dd06320066d84044a7647022bc5e1b5d8c7", 4708),
    ("g19_evidence/data/g19_payload.json", "d0f96b7f6c3d3c622594925a99d3387377f92886c2268036222b41d0fb05dadc", 30530),
)


def _reparse_or_symlink(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return True
    return bool(stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024)


def _canonical_mount_file(rel: str) -> Path | None:
    if not rel or "\\" in rel or "\x00" in rel or rel.startswith("/") or "//" in rel:
        return None
    parts = rel.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        return None
    path = PREVIEW_ROOT.joinpath(*parts)
    try:
        if path.resolve() != path.absolute():
            return None
        if not _inside(path, PREVIEW_ROOT):
            return None
        current = path
        while True:
            if _reparse_or_symlink(current):
                return None
            if current == PREVIEW_ROOT:
                break
            parent = current.parent
            if parent == current:
                return None
            current = parent
        if not path.is_file() or path.is_symlink():
            return None
    except OSError:
        return None
    return path


def _bounded_mount_pin_match(rel: str, digest: str, size: int) -> bool:
    path = _canonical_mount_file(rel)
    if path is None:
        return False
    try:
        before = path.stat()
        if before.st_size != size:
            return False
        with path.open("rb") as handle:
            raw = handle.read(size + 1)
        after = path.stat()
    except OSError:
        return False
    if after.st_size != size or len(raw) != size:
        return False
    return hashlib.sha256(raw).hexdigest() == digest


def _mounted_five_source_pins() -> tuple[bool, bool]:
    matched = [
        _bounded_mount_pin_match(rel, digest, size) for rel, digest, size in _FIVE_MOUNT_SOURCE_PINS
    ]
    four = all(matched[:4])
    five = four and matched[4]
    return four, five


def _mounted_three_source_pins() -> bool:
    return all(
        _bounded_mount_pin_match(rel, digest, size) for rel, digest, size in _THREE_MOUNT_SOURCE_PINS
    )


@app.get("/api/research-desk/source-registry", response_model=ApiResponse)
def preview_source_registry(request: Request) -> Response:
    operator = request.client is not None and request.client.host == HOST
    if operator is not True:
        return research_source_registry(
            request,
            operator_authorized=False,
            all_four_hosts_verified=False,
            all_five_hosts_verified=False,
            all_three_hosts_verified=False,
        )
    if list(request.query_params.multi_items()):
        return research_source_registry(
            request,
            operator_authorized=True,
            all_four_hosts_verified=False,
            all_five_hosts_verified=False,
            all_three_hosts_verified=False,
        )
    four, five = _mounted_five_source_pins()
    three = five and _mounted_three_source_pins()
    return research_source_registry(
        request,
        operator_authorized=True,
        all_four_hosts_verified=four,
        all_five_hosts_verified=five,
        all_three_hosts_verified=three,
    )


@app.get("/api/research-desk/current-sector-breadth")
def preview_current_sector_breadth(request: Request) -> Response:
    return current_sector_breadth_get(request, audience="operator" if request.client is not None and request.client.host == HOST else "tenant")


@app.get("/api/research-desk/treasury-curve")
def preview_treasury_curve(request: Request) -> Response:
    return treasury_curve_get(request, audience="operator" if request.client is not None and request.client.host == HOST else "tenant")


@app.get("/api/research-desk/bea-gdp-release", response_model=ApiResponse)
def preview_bea_gdp(request: Request) -> ApiResponse:
    operator = request.client is not None and request.client.host == HOST
    return ApiResponse(**research_bea_gdp(request, operator_authorized=operator))


@app.get("/api/research-desk/bls-eci-table-a", response_model=ApiResponse)
def preview_eci(request: Request) -> ApiResponse:
    operator = request.client is not None and request.client.host == HOST
    return ApiResponse(**research_eci(request, operator_authorized=operator))


@app.get("/api/research-desk/fed-g19-release", response_model=ApiResponse)
def preview_g19(request: Request) -> ApiResponse:
    operator = request.client is not None and request.client.host == HOST
    return ApiResponse(**research_g19(request, operator_authorized=operator))


@app.get("/api/research-desk/jolts", response_model=ApiResponse)
def preview_jolts(request: Request) -> ApiResponse:
    operator = request.client is not None and request.client.host == HOST
    audience = "operator" if operator else "tenant"
    return ApiResponse(**research_jolts(request, authorized=operator, audience=audience))


@app.get("/api/research-desk/alpha-qualification-digest")
def preview_alpha_qualification_digest(request: Request) -> Response:
    operator = request.client is not None and request.client.host == HOST
    return research_alpha_qualification_digest(request, operator_authorized=operator)
@app.get("/api/research-desk/source-clock-quality", response_model=ApiResponse)
def preview_source_clock_quality(request: Request) -> ApiResponse:
    operator = request.client is not None and request.client.host == HOST
    if operator is not True:
        return ApiResponse(**research_source_clock_quality12(request, operator_authorized=False))
    if list(request.query_params.multi_items()):
        return ApiResponse(**research_source_clock_quality12(request, operator_authorized=True))
    return ApiResponse(**research_source_clock_quality12(request, operator_authorized=True))
@app.get("/api/research-desk/amd-tagged-cash-scopes", response_model=ApiResponse)
def preview_amd_tagged_cash_scopes(request: Request) -> ApiResponse:
    return research_amd_tagged_cash_scopes(request)


def prewarm_preview_driver_summary() -> dict[str, Any]:
    """Fill the existing daily summary memo with the Brief/Drivers key.

    Uses the same builder, cutoff default, and operator scope as the live
    summary GET. Does not attach gap inventory and does not write a new
    cache. Identity is rechecked by the existing memo path.
    """
    return build_preview_driver_summary(
        frequency="daily",
        as_of=None,
        data_scope=operator_data_scope(SKILL_DIR),
    )


def serve_with_loop(loop: object) -> None:
    if PORT in FORBIDDEN_PORTS or HOST != "127.0.0.1" or PORT != 8183:
        raise RuntimeError("Preview refused a forbidden bind.")
    try:
        prewarm_preview_driver_summary()
    except Exception as exc:  # noqa: BLE001
        LOG.warning("Preview driver summary prewarm failed closed: %s", exc)
    enable_serve_bind()
    import uvicorn

    config = uvicorn.Config(
        app=app,
        host=HOST,
        port=PORT,
        lifespan="off",
        reload=False,
        access_log=True,
    )
    server = uvicorn.Server(config)
    loop.run_until_complete(server.serve())


if __name__ == "__main__":
    raise RuntimeError(
        "Launch with python launch_preview.py so the event loop exists before guards."
    )
