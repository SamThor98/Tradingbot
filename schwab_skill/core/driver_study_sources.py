"""Bounded local daily-bar reader for driver and industry studies.

Reads only injected cached files. Never fetches, never opens a broker
session, and never defaults to operator disk. Tenant callers fail closed
until a data scope is injected. Compact ``close`` is split-adjusted price,
not a certified total-return series. USO and XLE are labeled proxies;
neither is WTI spot. The local ``WTI`` equity ticker is not an oil series.
"""

from __future__ import annotations

import hashlib
import logging
import math
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

LOG = logging.getLogger(__name__)

SCHEMA_ID = "driver_study_sources_v1"
SOURCE_EODHD_COMPACT = "eodhd_compact"
AUDIENCE_TENANT = "tenant"
AUDIENCE_OPERATOR = "operator"
ALLOWED_AUDIENCES = (AUDIENCE_TENANT, AUDIENCE_OPERATOR)

STATUS_OK = "ok"
STATUS_UNAVAILABLE = "unavailable"
STATUS_INVALID = "invalid"
STATUS_REJECTED = "rejected"

KIND_EQUITY = "equity_price"
KIND_PRICE_PROXY = "price_proxy"
KIND_INDEX = "index_level"
KIND_VOL_INDEX = "volatility_index"

BASIS_SPLIT_CLOSE = "split_adjusted_close"
BASIS_INDEX = "index_level"
BASIS_UNKNOWN = "unknown"

PRICE_FIELD_CLOSE = "close"
PRICE_FIELD_ADJUSTED = "adjusted_close"
ALLOWED_PRICE_FIELDS = (PRICE_FIELD_CLOSE, PRICE_FIELD_ADJUSTED)

MAX_BATCH_TICKERS = 40
MAX_DAILY_BARS = 6000
MAX_GAP_SAMPLE = 12
MAX_MONTHLY_POINTS = 360
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})?$")
_SPY_CALENDAR_CACHE: dict[tuple[str, str], list[str] | None] = {}

# Static liquid names verified present in compact/eod on 2026-12-29.
LIQUID_TICKERS: tuple[str, ...] = (
    "AAPL",
    "MSFT",
    "NVDA",
    "AMZN",
    "GOOGL",
    "GOOG",
    "META",
    "TSLA",
    "AVGO",
    "JPM",
    "V",
    "MA",
    "UNH",
    "XOM",
    "JNJ",
    "WMT",
    "PG",
    "HD",
    "COST",
    "NFLX",
    "AMD",
    "BAC",
    "ORCL",
    "CRM",
    "ADBE",
    "CSCO",
    "PEP",
    "KO",
    "MRK",
    "ABBV",
    "CVX",
    "LLY",
    "CAT",
    "GE",
    "IBM",
    "QCOM",
    "TXN",
    "AMAT",
    "INTU",
    "ISRG",
)

MARKET_PROXY_TICKERS: tuple[str, ...] = ("SPY", "QQQ", "IWM")
SECTOR_ETF_TICKERS: tuple[str, ...] = (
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
)
THEME_PROXY_TICKERS: tuple[str, ...] = ("SMH", "SOXX", "XBI", "CIBR", "HACK", "ITA", "QTUM")
WANTED_MISSING_PROXIES: tuple[str, ...] = ("USO", "GLD", "SLV", "TLT", "HYG", "UUP")
INDEX_PROXY_TICKERS: tuple[str, ...] = ("VIX",)

ALLOWLIST: tuple[str, ...] = tuple(
    dict.fromkeys(
        LIQUID_TICKERS
        + MARKET_PROXY_TICKERS
        + SECTOR_ETF_TICKERS
        + THEME_PROXY_TICKERS
        + WANTED_MISSING_PROXIES
        + INDEX_PROXY_TICKERS
    )
)

SERIES_META: dict[str, dict[str, str]] = {
    "SPY": {
        "series_kind": KIND_INDEX,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "us_equity_market",
        "not_equivalent_to": "total_return_index",
        "label": "SPDR S&P 500 ETF; split-adjusted price proxy, not a total-return index",
    },
    "QQQ": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "nasdaq_100_equity_basket",
        "not_equivalent_to": "total_return_index",
        "label": "Invesco QQQ; Nasdaq-100 equity ETF proxy",
    },
    "IWM": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "russell_2000_equity_basket",
        "not_equivalent_to": "total_return_index",
        "label": "iShares Russell 2000 ETF proxy",
    },
    "XLE": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "energy_equity_basket",
        "not_equivalent_to": "wti_physical_spot",
        "label": "Energy Select Sector SPDR; energy-equity proxy, not WTI spot",
    },
    "USO": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "wti_crude_etf_proxy",
        "not_equivalent_to": "wti_physical_spot",
        "label": "United States Oil Fund; crude ETF proxy, not WTI spot",
    },
    "VIX": {
        "series_kind": KIND_VOL_INDEX,
        "price_basis": BASIS_INDEX,
        "proxy_for": "spx_implied_volatility_index",
        "not_equivalent_to": "vix_futures_total_return",
        "label": "CBOE VIX index level stored beside ETF files; not a tradeable ETF",
    },
    "XLF": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "financial_equity_basket",
        "not_equivalent_to": "credit_spread_or_yield",
        "label": "Financial Select Sector SPDR",
    },
    "XLK": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "technology_equity_basket",
        "not_equivalent_to": "total_return_index",
        "label": "Technology Select Sector SPDR",
    },
    "XLU": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "utility_equity_basket",
        "not_equivalent_to": "power_spot",
        "label": "Utilities Select Sector SPDR",
    },
    "XLB": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "materials_equity_basket",
        "not_equivalent_to": "metals_physical_spot",
        "label": "Materials Select Sector SPDR",
    },
    "XLI": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "industrial_equity_basket",
        "not_equivalent_to": "freight_spot",
        "label": "Industrial Select Sector SPDR",
    },
    "XLY": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "consumer_discretionary_equity_basket",
        "not_equivalent_to": "retail_sales",
        "label": "Consumer Discretionary Select Sector SPDR",
    },
    "XLP": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "consumer_staples_equity_basket",
        "not_equivalent_to": "food_spot",
        "label": "Consumer Staples Select Sector SPDR",
    },
    "XLV": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "health_care_equity_basket",
        "not_equivalent_to": "drug_prices",
        "label": "Health Care Select Sector SPDR",
    },
    "XLC": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "communication_equity_basket",
        "not_equivalent_to": "total_return_index",
        "label": "Communication Services Select Sector SPDR",
    },
    "XLRE": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "real_estate_equity_basket",
        "not_equivalent_to": "property_spot",
        "label": "Real Estate Select Sector SPDR",
    },
    "SMH": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "semiconductor_equity_basket",
        "not_equivalent_to": "chip_spot_prices",
        "label": "VanEck Semiconductor ETF proxy",
    },
    "SOXX": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "semiconductor_equity_basket",
        "not_equivalent_to": "chip_spot_prices",
        "label": "iShares Semiconductor ETF proxy",
    },
    "XBI": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "biotech_equity_basket",
        "not_equivalent_to": "drug_prices",
        "label": "SPDR S&P Biotech ETF proxy",
    },
}

IDENTIFIED_CACHED_SOURCES: tuple[dict[str, Any], ...] = (
    {
        "id": SOURCE_EODHD_COMPACT,
        "layout": "compact/eod and compact/eod_extra parquet or csv",
        "vetted_default": True,
        "price_basis": BASIS_SPLIT_CLOSE,
        "notes": (
            "Local EODHD compact daily bars. close is split-adjusted and not "
            "dividend-adjusted. Stock adjusted_close can differ from close. "
            "Measured SPY and sector ETF adjusted_close currently equals close."
        ),
    },
    {
        "id": "eodhd_us_all_compact",
        "layout": "us_all/compact parquet",
        "vetted_default": False,
        "price_basis": BASIS_SPLIT_CLOSE,
        "notes": (
            "Broader local compact store. Documented stale versus compact/eod "
            "and missing SPY. Not used unless a later owner adds an explicit "
            "source switch. This adapter does not splice stores."
        ),
    },
    {
        "id": "price_cache",
        "layout": "repo price_cache parquet plus _meta.json",
        "vetted_default": False,
        "price_basis": "yfinance_auto_adjust_total_return_close",
        "notes": (
            "Local yfinance cache. Meta records auto_adjust true, so close is "
            "split-and-dividend adjusted. Different basis and typically staler "
            "than compact. Not mixed into the vetted reader."
        ),
    },
    {
        "id": "dashboard_bar_cache",
        "layout": "validation_artifacts/price_cache, research/cache, .price_cache",
        "vetted_default": False,
        "price_basis": BASIS_UNKNOWN,
        "notes": "Operator dashboard caches. Not tenant-safe and not the vetted default.",
    },
    {
        "id": "sharadar_recovered_sidecar",
        "layout": "validation_artifacts/omega2/recovered/sharadar",
        "vetted_default": False,
        "price_basis": BASIS_UNKNOWN,
        "notes": "Operator recovery sidecar. Excluded from this adapter and from tenant exposure.",
    },
)

REJECTED_FALSE_PROXIES: tuple[dict[str, str], ...] = (
    {
        "id": "WTI",
        "reason": (
            "Local compact ticker WTI is an equity series, not West Texas "
            "Intermediate crude. It is not on the allowlist."
        ),
    },
    {
        "id": "WTI_SPOT",
        "reason": "Physical WTI spot is not stored. Do not relabel USO or XLE as spot.",
    },
)

GLOBAL_CAVEATS: tuple[str, ...] = (
    "Cached daily bars only. No network, live API, Schwab, or portfolio read.",
    "No forward fill. Missing sessions stay missing and are counted.",
    "Duplicate dates, invalid dates, and non-positive closes are rejected.",
    "Compact close is split-adjusted price. It is not certified dividend total return.",
    "USO, when present, is a crude ETF proxy. XLE is an energy-equity proxy. Neither is WTI spot.",
    "Same-day bars are included when dated on or before as_of; session-close completeness is not certified.",
    "A trailing month is complete only when as_of and the last session reach the last expected trading day, using SPY coverage when present and the last weekday otherwise.",
    "Monthly returns are consecutive-month only. A missing month is not bridged.",
)


def driver_study_source_contract() -> dict[str, Any]:
    """Pure JSON contract for driver-study and industry-study callers."""
    return {
        "schema_id": SCHEMA_ID,
        "module": "core.driver_study_sources",
        "functions": {
            "load_driver_study_daily_bars": {
                "args": ["ticker"],
                "kwargs": ["as_of", "data_scope", "audience", "start", "price_field"],
                "returns": "JSON object with dates, values, bars, provenance, coverage, gaps",
            },
            "load_driver_study_daily_bars_batch": {
                "args": ["tickers"],
                "kwargs": ["as_of", "data_scope", "audience", "start", "price_field"],
            },
            "load_monthly_sector_etf_series": {
                "kwargs": ["as_of", "data_scope", "audience", "start", "price_field"],
                "returns": "JSON object with per-ETF monthly last-session closes and price-only caveat",
            },
            "inventory_driver_study_sources": {
                "kwargs": ["data_scope", "audience"],
                "returns": "Allowlist presence counts against the injected compact_dir",
            },
            "to_driver_study_series": {
                "args": ["payload"],
                "returns": "dates/values series accepted by core.driver_studies.run_driver_study",
            },
        },
        "data_scope": {
            "compact_dir": "Required injected path to the compact root that contains eod/ and eod_extra/.",
        },
        "defaults": {
            "audience": AUDIENCE_TENANT,
            "price_field": PRICE_FIELD_CLOSE,
            "fail_closed_without_scope": True,
        },
        "allowlist": list(ALLOWLIST),
        "sector_etfs": list(SECTOR_ETF_TICKERS),
        "identified_sources": [dict(item) for item in IDENTIFIED_CACHED_SOURCES],
        "rejected_false_proxies": [dict(item) for item in REJECTED_FALSE_PROXIES],
        "caveats": list(GLOBAL_CAVEATS),
    }


def to_driver_study_series(payload: Mapping[str, Any] | None) -> dict[str, Any]:
    """Map an adapter payload onto the driver-study series JSON shape."""
    raw = dict(payload or {})
    quality: Any = raw.get("quality") if isinstance(raw.get("quality"), Mapping) else {}
    provenance: Any = raw.get("provenance") if isinstance(raw.get("provenance"), Mapping) else {}
    return {
        "id": raw.get("ticker"),
        "dates": list(raw.get("dates") or []),
        "values": list(raw.get("values") or []),
        "value_kind": "close",
        "series_kind": raw.get("series_kind") or KIND_EQUITY,
        "price_basis": quality.get("price_basis") or raw.get("price_basis") or BASIS_UNKNOWN,
        "source": provenance.get("source_id") or raw.get("source"),
        "frequency": "daily",
        "role": raw.get("role"),
        "proxy_for": raw.get("proxy_for"),
        "not_equivalent_to": raw.get("not_equivalent_to"),
        "status": raw.get("status"),
        "reason": raw.get("reason"),
    }


def load_driver_study_daily_bars(
    ticker: str,
    *,
    as_of: str | date | datetime,
    data_scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
    start: str | date | datetime | None = None,
    price_field: str = PRICE_FIELD_CLOSE,
) -> dict[str, Any]:
    """Read one allowlisted daily series from an injected compact store."""
    gate = _scope_gate(data_scope=data_scope, audience=audience)
    symbol = _normalize_ticker(ticker)
    if gate is not None:
        return _closed_payload(ticker=symbol or str(ticker or ""), as_of=as_of, gate=gate, audience=audience)
    cutoff = _parse_as_of(as_of)
    if cutoff is None:
        return _invalid_payload(symbol or str(ticker or ""), as_of, "invalid_as_of", audience)
    start_day = _parse_as_of(start) if start is not None else None
    if start is not None and start_day is None:
        return _invalid_payload(symbol, as_of, "invalid_start", audience)
    field = str(price_field or PRICE_FIELD_CLOSE).strip().lower()
    if field not in ALLOWED_PRICE_FIELDS:
        return _invalid_payload(symbol, as_of, "invalid_price_field", audience)
    if not symbol or symbol not in ALLOWLIST:
        reason = "false_oil_proxy_rejected" if symbol == "WTI" else "ticker_not_allowlisted"
        return _rejected_payload(symbol or str(ticker or ""), as_of, reason, audience)
    compact_dir = _compact_dir(data_scope)
    if compact_dir is None:
        return _closed_payload(
            ticker=symbol,
            as_of=as_of,
            gate={"reason": "data_scope_required", "authorization": "not_authorized"},
            audience=audience,
        )
    return _read_daily(
        symbol,
        compact_dir=compact_dir,
        as_of=cutoff,
        start=start_day,
        price_field=field,
        audience=_audience(audience),
    )


def load_driver_study_daily_bars_batch(
    tickers: Sequence[str],
    *,
    as_of: str | date | datetime,
    data_scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
    start: str | date | datetime | None = None,
    price_field: str = PRICE_FIELD_CLOSE,
) -> dict[str, Any]:
    """Read a bounded allowlisted batch. Extra names are rejected, not fetched."""
    requested = [str(item) for item in list(tickers or [])]
    gate = _scope_gate(data_scope=data_scope, audience=audience)
    if gate is not None:
        return {
            **_envelope(audience=audience, as_of=as_of, status=STATUS_UNAVAILABLE, reason=gate["reason"]),
            "authorized": False,
            "authorization": gate["authorization"],
            "series": {},
            "requested": requested[:MAX_BATCH_TICKERS],
            "truncated_request": len(requested) > MAX_BATCH_TICKERS,
        }
    cutoff = _parse_as_of(as_of)
    if cutoff is None:
        return {
            **_envelope(audience=audience, as_of=as_of, status=STATUS_INVALID, reason="invalid_as_of"),
            "authorized": True,
            "authorization": "injected_scope",
            "series": {},
            "requested": requested[:MAX_BATCH_TICKERS],
            "truncated_request": len(requested) > MAX_BATCH_TICKERS,
            "loaded": 0,
            "requested_count": min(len(requested), MAX_BATCH_TICKERS),
            "unique_requested_count": 0,
            "duplicate_tickers": [],
            "duplicate_count": 0,
        }
    clipped = requested[:MAX_BATCH_TICKERS]
    unique_requested: list[str] = []
    seen: set[str] = set()
    duplicate_tickers: list[str] = []
    for ticker in clipped:
        symbol = _normalize_ticker(ticker) or ticker
        if symbol in seen:
            if symbol not in duplicate_tickers:
                duplicate_tickers.append(symbol)
            continue
        seen.add(symbol)
        unique_requested.append(ticker)
    series = {
        _normalize_ticker(ticker) or ticker: load_driver_study_daily_bars(
            ticker,
            as_of=as_of,
            data_scope=data_scope,
            audience=audience,
            start=start,
            price_field=price_field,
        )
        for ticker in unique_requested
    }
    ok_n = sum(1 for item in series.values() if item.get("status") == STATUS_OK)
    unique_n = len(series)
    status = STATUS_OK if ok_n == unique_n and unique_n and not duplicate_tickers else STATUS_UNAVAILABLE
    reason = None if ok_n else "no_series_loaded"
    if duplicate_tickers:
        status = "partial" if ok_n else STATUS_UNAVAILABLE
        reason = "duplicate_tickers"
    elif 0 < ok_n < unique_n:
        status = "partial"
        reason = None
    return {
        **_envelope(audience=audience, as_of=as_of, status=status, reason=reason),
        "authorized": True,
        "authorization": "injected_scope",
        "series": series,
        "requested": clipped,
        "truncated_request": len(requested) > MAX_BATCH_TICKERS,
        "loaded": ok_n,
        "requested_count": len(clipped),
        "unique_requested_count": unique_n,
        "duplicate_tickers": duplicate_tickers,
        "duplicate_count": len(clipped) - unique_n,
    }


def load_monthly_sector_etf_series(
    *,
    as_of: str | date | datetime,
    data_scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
    start: str | date | datetime | None = None,
    price_field: str = PRICE_FIELD_CLOSE,
) -> dict[str, Any]:
    """Month-end last-session sector ETF closes from the same daily source."""
    gate = _scope_gate(data_scope=data_scope, audience=audience)
    if gate is not None:
        return {
            **_envelope(audience=audience, as_of=as_of, status=STATUS_UNAVAILABLE, reason=gate["reason"]),
            "authorized": False,
            "authorization": gate["authorization"],
            "frequency": "monthly",
            "price_only": True,
            "series": {},
            "panel_rows": [],
            "caveats": list(GLOBAL_CAVEATS)
            + [
                "Sector SPDR monthly closes are an ETF proxy, not a Fama-French industry panel.",
                "Monthly points use the last available session close. Missing months are omitted.",
            ],
        }
    cutoff = _parse_as_of(as_of)
    if cutoff is None:
        return {
            **_envelope(audience=audience, as_of=as_of, status=STATUS_INVALID, reason="invalid_as_of"),
            "authorized": True,
            "authorization": "injected_scope",
            "frequency": "monthly",
            "price_only": True,
            "series": {},
            "panel_rows": [],
        }
    compact_dir = _compact_dir(data_scope)
    reference_dates = _spy_calendar_dates(compact_dir) if compact_dir is not None else None
    series: dict[str, Any] = {}
    panel_rows: list[dict[str, Any]] = []
    missing: list[str] = []
    price_only = True
    for ticker in SECTOR_ETF_TICKERS:
        daily = load_driver_study_daily_bars(
            ticker,
            as_of=as_of,
            data_scope=data_scope,
            audience=audience,
            start=start,
            price_field=price_field,
        )
        monthly = _to_monthly(daily, as_of=cutoff, reference_dates=reference_dates)
        series[ticker] = monthly
        if monthly.get("status") != STATUS_OK:
            missing.append(ticker)
            continue
        if monthly.get("quality", {}).get("total_return_distinct"):
            price_only = False
        panel_rows.extend(monthly.get("panel_rows") or [])
    spy = load_driver_study_daily_bars(
        "SPY",
        as_of=as_of,
        data_scope=data_scope,
        audience=audience,
        start=start,
        price_field=price_field,
    )
    loaded = len(SECTOR_ETF_TICKERS) - len(missing)
    status = STATUS_OK if loaded == len(SECTOR_ETF_TICKERS) else ("partial" if loaded else STATUS_UNAVAILABLE)
    caveats = list(GLOBAL_CAVEATS) + [
        "Sector SPDR monthly closes are an ETF proxy, not a Fama-French industry panel.",
        "Monthly points use the last available session close in each month. Missing months are omitted, not filled.",
        "Trailing-month completeness uses SPY sessions when the reference calendar is present, otherwise the last weekday.",
    ]
    if price_only:
        caveats.append(
            "Sector ETF monthly series are price-only. Compact adjusted_close matched close on the measured local files."
        )
    return {
        **_envelope(audience=audience, as_of=as_of, status=status, reason=None if loaded else "no_sector_series"),
        "authorized": True,
        "authorization": "injected_scope",
        "frequency": "monthly",
        "price_field": str(price_field or PRICE_FIELD_CLOSE),
        "price_only": price_only,
        "etf_proxy": True,
        "french_industry_dataset": False,
        "series": series,
        "market": _to_monthly(spy, as_of=cutoff, reference_dates=reference_dates),
        "panel_rows": panel_rows,
        "tickers_loaded": [ticker for ticker in SECTOR_ETF_TICKERS if ticker not in missing],
        "tickers_missing": missing,
        "caveats": caveats,
    }


def inventory_driver_study_sources(
    *,
    data_scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
) -> dict[str, Any]:
    """Count allowlist files in the injected compact store. Does not read bar values."""
    gate = _scope_gate(data_scope=data_scope, audience=audience)
    catalog = {
        "schema_id": SCHEMA_ID,
        "identified_sources": [dict(item) for item in IDENTIFIED_CACHED_SOURCES],
        "rejected_false_proxies": [dict(item) for item in REJECTED_FALSE_PROXIES],
        "allowlist_size": len(ALLOWLIST),
        "liquid_count": len(LIQUID_TICKERS),
        "sector_etf_count": len(SECTOR_ETF_TICKERS),
        "caveats": list(GLOBAL_CAVEATS),
    }
    if gate is not None:
        return {
            **catalog,
            "status": STATUS_UNAVAILABLE,
            "reason": gate["reason"],
            "authorized": False,
            "authorization": gate["authorization"],
            "audience": _audience(audience),
            "present": [],
            "missing": [],
            "counts": None,
        }
    compact_dir = _compact_dir(data_scope)
    if compact_dir is None or not compact_dir.is_dir():
        return {
            **catalog,
            "status": STATUS_UNAVAILABLE,
            "reason": "compact_dir_missing",
            "authorized": True,
            "authorization": "injected_scope",
            "audience": _audience(audience),
            "present": [],
            "missing": list(ALLOWLIST),
            "counts": {
                "allowlist": len(ALLOWLIST),
                "present": 0,
                "missing": len(ALLOWLIST),
            },
        }
    present: list[str] = []
    missing: list[str] = []
    for ticker in ALLOWLIST:
        path = _resolve_bar_path(compact_dir, ticker)
        if path is None:
            missing.append(ticker)
        else:
            present.append(ticker)
    groups = {
        "liquid": _count_group(LIQUID_TICKERS, present),
        "market": _count_group(MARKET_PROXY_TICKERS, present),
        "sector_etf": _count_group(SECTOR_ETF_TICKERS, present),
        "theme_proxy": _count_group(THEME_PROXY_TICKERS, present),
        "wanted_missing_proxies": _count_group(WANTED_MISSING_PROXIES, present),
        "index_proxy": _count_group(INDEX_PROXY_TICKERS, present),
    }
    return {
        **catalog,
        "status": STATUS_OK,
        "reason": None,
        "authorized": True,
        "authorization": "injected_scope",
        "audience": _audience(audience),
        "source_id": SOURCE_EODHD_COMPACT,
        "compact_dir_injected": True,
        "present": present,
        "missing": missing,
        "counts": {
            "allowlist": len(ALLOWLIST),
            "present": len(present),
            "missing": len(missing),
            **{f"{name}_present": item["present"] for name, item in groups.items()},
            **{f"{name}_missing": item["missing"] for name, item in groups.items()},
        },
        "groups": groups,
        "uso_present": "USO" in present,
        "xle_present": "XLE" in present,
        "wti_equity_file_ignored": (_resolve_bar_path(compact_dir, "WTI") is not None),
    }


def _read_daily(
    ticker: str,
    *,
    compact_dir: Path,
    as_of: date,
    start: date | None,
    price_field: str,
    audience: str,
) -> dict[str, Any]:
    path = _resolve_bar_path(compact_dir, ticker)
    meta = _series_meta(ticker)
    base = {
        **_envelope(audience=audience, as_of=as_of.isoformat(), status=STATUS_UNAVAILABLE, reason=None),
        "authorized": True,
        "authorization": "injected_scope",
        "ticker": ticker,
        "role": _role_for(ticker),
        "dates": [],
        "values": [],
        "bars": [],
        "series_kind": meta["series_kind"],
        "price_basis": meta["price_basis"],
        "proxy_for": meta.get("proxy_for"),
        "not_equivalent_to": meta.get("not_equivalent_to"),
        "label": meta.get("label"),
        "frequency": "daily",
        "price_field": price_field,
        "forward_fill": False,
        "caveats": list(GLOBAL_CAVEATS),
    }
    if ticker in WANTED_MISSING_PROXIES:
        base["caveats"] = list(base["caveats"]) + [
            f"{ticker} is an allowlisted wanted proxy. Absence stays a gap; no substitute series is loaded."
        ]
    if path is None:
        reason = "uso_missing_not_wti_spot" if ticker == "USO" else "local_cache_missing"
        return {
            **base,
            "reason": reason,
            "coverage": _empty_coverage(),
            "gaps": _empty_gaps(reason),
            "quality": _quality(meta, price_field, None),
        }
    digest = _sha256_file(path)
    relpath = _relpath(compact_dir, path)
    try:
        frame = _read_bar_file(path)
    except Exception as exc:
        LOG.warning("Driver-study source read failed for %s: %s", ticker, exc)
        return {
            **base,
            "reason": "local_cache_unreadable",
            "provenance": _provenance(ticker, relpath, digest, None, None),
            "coverage": _empty_coverage(),
            "gaps": _empty_gaps("local_cache_unreadable"),
            "quality": _quality(meta, price_field, None),
        }
    vetted, vet_reason = _vet_frame(frame, price_field=price_field)
    if vetted is None:
        return {
            **base,
            "status": STATUS_REJECTED,
            "reason": vet_reason,
            "provenance": _provenance(ticker, relpath, digest, None, None),
            "coverage": _empty_coverage(),
            "gaps": _empty_gaps(vet_reason or "rejected"),
            "quality": _quality(meta, price_field, frame),
        }
    clipped = vetted[vetted.index.date <= as_of]
    future_excluded = int(len(vetted) - len(clipped))
    if start is not None:
        clipped = clipped[clipped.index.date >= start]
    if clipped.empty:
        return {
            **base,
            "reason": "no_bars_on_or_before_as_of",
            "provenance": _provenance(ticker, relpath, digest, None, None),
            "coverage": _empty_coverage(),
            "gaps": _empty_gaps("no_bars_on_or_before_as_of"),
            "quality": _quality(meta, price_field, vetted),
            "future_excluded": future_excluded,
        }
    truncated = False
    if len(clipped) > MAX_DAILY_BARS:
        return {
            **base,
            "status": STATUS_REJECTED,
            "reason": "series_exceeds_bar_bound",
            "truncated": True,
            "bar_bound": MAX_DAILY_BARS,
            "bars_available": int(len(clipped)),
            "provenance": _provenance(ticker, relpath, digest, None, None),
            "coverage": {**_empty_coverage(), "truncated": True, "n_bars": 0},
            "gaps": _empty_gaps("series_exceeds_bar_bound"),
            "quality": _quality(meta, price_field, clipped),
            "future_excluded": future_excluded,
            "caveats": list(base["caveats"])
            + ["Series length exceeds the daily bar bound. Bars were not silently truncated."],
        }
    dates = [stamp.date().isoformat() for stamp in clipped.index]
    values = [float(value) for value in clipped[price_field].tolist()]
    bars = [_bar_row(stamp, row, price_field) for stamp, row in clipped.iterrows()]
    spy_dates = _spy_session_dates(
        compact_dir, as_of=as_of, start=clipped.index[0].date(), end=clipped.index[-1].date()
    )
    spy_full = _spy_session_dates(compact_dir, as_of=as_of, start=date(1970, 1, 1), end=as_of)
    coverage, gaps = _coverage_and_gaps(
        dates,
        spy_dates,
        truncated=truncated,
        future_excluded=future_excluded,
        spy_full=spy_full,
    )
    quality = _quality(meta, price_field, clipped)
    caveats = list(base["caveats"])
    if quality.get("price_only"):
        caveats.append("This series is price-only for the selected field. Do not treat it as total return.")
    if ticker == "XLE":
        caveats.append("XLE is an energy-equity ETF proxy, not WTI spot.")
    if ticker == "USO":
        caveats.append("USO is a crude oil ETF proxy, not WTI spot.")
    return {
        **base,
        "status": STATUS_OK,
        "reason": None,
        "dates": dates,
        "values": values,
        "bars": bars,
        "n": len(dates),
        "start": dates[0],
        "end": dates[-1],
        "future_excluded": future_excluded,
        "truncated": truncated,
        "provenance": _provenance(ticker, relpath, digest, dates[0], dates[-1]),
        "coverage": coverage,
        "gaps": gaps,
        "quality": quality,
        "caveats": caveats,
        "source": SOURCE_EODHD_COMPACT,
    }


def _to_monthly(
    daily: Mapping[str, Any],
    *,
    as_of: date | None = None,
    reference_dates: Sequence[str] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "ticker": daily.get("ticker"),
        "status": daily.get("status"),
        "reason": daily.get("reason"),
        "frequency": "monthly",
        "price_field": daily.get("price_field"),
        "price_only": True,
        "points": [],
        "panel_rows": [],
        "coverage": daily.get("coverage"),
        "gaps": daily.get("gaps"),
        "provenance": daily.get("provenance"),
        "quality": daily.get("quality"),
        "label": daily.get("label"),
        "proxy_for": daily.get("proxy_for"),
        "not_equivalent_to": daily.get("not_equivalent_to"),
        "caveats": list(daily.get("caveats") or []),
        "truncated": False,
    }
    if daily.get("status") != STATUS_OK:
        return payload
    dates = list(daily.get("dates") or [])
    values = list(daily.get("values") or [])
    last_by_month: dict[str, tuple[str, float]] = {}
    for stamp, value in zip(dates, values, strict=False):
        last_by_month[stamp[:7]] = (stamp, float(value))
    months = sorted(last_by_month)
    truncated = False
    if len(months) > MAX_MONTHLY_POINTS:
        payload.update(
            {
                "status": STATUS_REJECTED,
                "reason": "series_exceeds_month_bound",
                "truncated": True,
                "month_bound": MAX_MONTHLY_POINTS,
                "months_available": len(months),
                "points": [],
                "panel_rows": [],
                "n": 0,
            }
        )
        payload["caveats"] = list(payload["caveats"]) + [
            "Monthly history exceeds the month bound. Points were not silently truncated."
        ]
        return payload
    cutoff = as_of or _parse_as_of(daily.get("as_of"))
    points: list[dict[str, Any]] = []
    panel_rows: list[dict[str, Any]] = []
    prev_value: float | None = None
    prev_month: str | None = None
    bridged_gaps: list[dict[str, str]] = []
    for key in months:
        session_date, close = last_by_month[key]
        month_end = _calendar_month_end(session_date)
        incomplete = False
        if key == months[-1] and cutoff is not None:
            incomplete = _trailing_month_incomplete(
                session_date=session_date,
                month_key=key,
                as_of=cutoff,
                reference_dates=reference_dates,
            )
        consecutive = prev_month is None or key == _next_month_key(prev_month)
        if prev_month is not None and not consecutive:
            bridged_gaps.append(
                {
                    "after": prev_month,
                    "before": key,
                    "reason": "nonconsecutive_months",
                }
            )
        ret = None
        if consecutive and not incomplete and prev_value is not None and prev_value > 0:
            ret = (close / prev_value) - 1.0
        point = {
            "month": key,
            "month_end": month_end,
            "session_date": session_date,
            "close": close,
            "return": ret,
            "incomplete_trailing_month": incomplete,
            "nonconsecutive_month": bool(prev_month is not None and not consecutive),
        }
        points.append(point)
        panel_rows.append(
            {
                "date": month_end,
                "group": daily.get("ticker"),
                "close": close,
                "return": ret,
                "session_date": session_date,
                "price_only": True,
                "incomplete_trailing_month": incomplete,
                "nonconsecutive_month": bool(prev_month is not None and not consecutive),
            }
        )
        if incomplete:
            prev_value = None
            prev_month = None
        else:
            prev_value = close
            prev_month = key
    quality: Any = daily.get("quality") if isinstance(daily.get("quality"), Mapping) else {}
    payload.update(
        {
            "status": STATUS_OK if points else STATUS_UNAVAILABLE,
            "reason": None if points else "no_monthly_points",
            "points": points,
            "panel_rows": panel_rows,
            "n": len(points),
            "price_only": bool(quality.get("price_only", True)),
            "truncated": truncated,
            "bridged_gaps": bridged_gaps,
        }
    )
    if payload["price_only"]:
        payload["caveats"] = list(payload["caveats"]) + [
            "Monthly sector ETF closes are price-only unless a distinct total-return field is present."
        ]
    if any(point.get("incomplete_trailing_month") for point in points):
        payload["caveats"] = list(payload["caveats"]) + [
            "The trailing month is incomplete as of the cutoff and is flagged on points and panel rows."
        ]
    return payload


def _vet_frame(frame: pd.DataFrame | None, *, price_field: str) -> tuple[pd.DataFrame | None, str | None]:
    if frame is None or frame.empty:
        return None, "local_cache_empty"
    out = frame.copy()
    out.columns = [str(col).strip().lower() for col in out.columns]
    if "date" in out.columns:
        parsed_dates: list[pd.Timestamp] = []
        for item in out["date"].tolist():
            parsed_day = _parse_bar_date(item)
            if parsed_day is None:
                return None, "invalid_date"
            parsed_dates.append(pd.Timestamp(parsed_day))
        out = out.drop(columns=["date"])
        out.index = pd.DatetimeIndex(parsed_dates)
    try:
        parsed_index: list[pd.Timestamp] = []
        for item in list(out.index):
            parsed_day = _parse_bar_date(item)
            if parsed_day is None:
                return None, "invalid_date"
            parsed_index.append(pd.Timestamp(parsed_day))
        index = pd.DatetimeIndex(parsed_index)
    except Exception:
        return None, "invalid_date"
    if index.isna().any():
        return None, "invalid_date"
    if getattr(index, "tz", None) is not None:
        index = index.tz_localize(None)
    index = index.normalize()
    if index.has_duplicates:
        return None, "duplicate_dates"
    out.index = index
    out = out.sort_index()
    if price_field not in out.columns:
        if price_field == PRICE_FIELD_CLOSE and "adj close" in out.columns:
            return None, "close_missing_adjusted_only"
        return None, f"missing_{price_field}"
    close = pd.to_numeric(out[price_field], errors="coerce")
    if close.isna().any() or (close <= 0).any() or (~close.map(lambda value: math.isfinite(float(value)))).any():
        return None, "nonpositive_or_invalid_close"
    out[price_field] = close.astype(float)
    for col in ("open", "high", "low", "close", "adjusted_close", "volume"):
        if col in out.columns:
            numeric = pd.to_numeric(out[col], errors="coerce")
            if col != "volume" and ((numeric.notna()) & (numeric <= 0)).any():
                return None, "nonpositive_or_invalid_price"
            out[col] = numeric
    return out, None


def _coverage_and_gaps(
    dates: Sequence[str],
    spy_dates: Sequence[str] | None,
    *,
    truncated: bool,
    future_excluded: int,
    spy_full: Sequence[str] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    have = set(dates)
    missing_vs_spy: list[str] = []
    extra_vs_spy: list[str] = []
    if spy_dates:
        spy_set = set(spy_dates)
        missing_vs_spy = [stamp for stamp in spy_dates if stamp not in have]
        extra_vs_spy = [stamp for stamp in dates if stamp not in spy_set]
    leading_missing: int | None = None
    spy_first = None
    spy_last = None
    if spy_full:
        spy_first = spy_full[0]
        spy_last = spy_full[-1]
        leading_missing = 0
        if dates:
            leading_missing = sum(1 for stamp in spy_full if stamp < dates[0])
    internal: list[dict[str, str]] = []
    for prev, cur in zip(dates, dates[1:], strict=False):
        delta = (date.fromisoformat(cur) - date.fromisoformat(prev)).days
        if delta > 4:
            internal.append({"after": prev, "before": cur, "calendar_days": str(delta)})
    coverage = {
        "n_bars": len(dates),
        "first": dates[0] if dates else None,
        "last": dates[-1] if dates else None,
        "spy_sessions_in_span": None if spy_dates is None else len(spy_dates),
        "missing_vs_spy": len(missing_vs_spy),
        "extra_vs_spy": len(extra_vs_spy),
        "spy_first": spy_first,
        "spy_last": spy_last,
        "leading_spy_sessions_before_series": leading_missing,
        "internal_gap_count": len(internal),
        "truncated": truncated,
        "future_excluded": future_excluded,
        "forward_filled": 0,
    }
    gaps = {
        "missing_vs_spy_sample": missing_vs_spy[:MAX_GAP_SAMPLE],
        "missing_vs_spy_count": len(missing_vs_spy),
        "extra_vs_spy_sample": extra_vs_spy[:MAX_GAP_SAMPLE],
        "internal_gaps_sample": internal[:MAX_GAP_SAMPLE],
        "forward_fill": False,
    }
    return coverage, gaps


def _spy_calendar_dates(compact_dir: Path | None) -> list[str] | None:
    if compact_dir is None:
        return None
    path = _resolve_bar_path(compact_dir, "SPY")
    if path is None:
        return None
    try:
        digest = _sha256_file(path)
    except OSError as exc:
        LOG.warning("SPY calendar hash failed: %s", exc)
        return None
    cache_key = (str(path), digest)
    if cache_key in _SPY_CALENDAR_CACHE:
        cached = _SPY_CALENDAR_CACHE[cache_key]
        return None if cached is None else list(cached)
    try:
        frame = _read_bar_file(path)
    except Exception as exc:
        LOG.warning("SPY calendar read failed: %s", exc)
        _SPY_CALENDAR_CACHE[cache_key] = None
        return None
    vetted, _reason = _vet_frame(frame, price_field=PRICE_FIELD_CLOSE)
    if vetted is None:
        _SPY_CALENDAR_CACHE[cache_key] = None
        return None
    dates = [stamp.date().isoformat() for stamp in vetted.index]
    _SPY_CALENDAR_CACHE[cache_key] = dates
    return list(dates)


def _spy_session_dates(compact_dir: Path, *, as_of: date, start: date, end: date) -> list[str] | None:
    dates = _spy_calendar_dates(compact_dir)
    if dates is None:
        return None
    start_s = start.isoformat()
    end_s = end.isoformat()
    as_of_s = as_of.isoformat()
    return [stamp for stamp in dates if start_s <= stamp <= end_s and stamp <= as_of_s]


def _resolve_bar_path(compact_dir: Path, ticker: str) -> Path | None:
    symbol = _normalize_ticker(ticker)
    if not symbol or not TICKER_RE.match(symbol):
        return None
    names = (f"{symbol}.parquet", f"{symbol}.csv", f"{symbol}.US.parquet", f"{symbol}.US.csv")
    folders = (compact_dir / "eod_extra", compact_dir / "eod", compact_dir)
    root = compact_dir.resolve()
    for folder in folders:
        for name in names:
            path = folder / name
            if not path.is_file():
                continue
            try:
                resolved = path.resolve()
                resolved.relative_to(root)
            except (OSError, ValueError):
                LOG.warning("Rejected bar path outside injected compact_dir for %s", symbol)
                continue
            return resolved
    return None


def _read_bar_file(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(path)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _scope_gate(*, data_scope: Mapping[str, Any] | None, audience: str) -> dict[str, str] | None:
    role = _audience(audience)
    if role not in ALLOWED_AUDIENCES:
        return {"reason": "invalid_audience", "authorization": "not_authorized"}
    if not isinstance(data_scope, Mapping) or not data_scope.get("compact_dir"):
        reason = "tenant_scope_required" if role == AUDIENCE_TENANT else "data_scope_required"
        return {"reason": reason, "authorization": "not_authorized"}
    return None


def _compact_dir(data_scope: Mapping[str, Any] | None) -> Path | None:
    if not isinstance(data_scope, Mapping):
        return None
    raw = data_scope.get("compact_dir")
    if raw is None or str(raw).strip() == "":
        return None
    return Path(str(raw))


def _audience(audience: str) -> str:
    return str(audience or AUDIENCE_TENANT).strip().lower() or AUDIENCE_TENANT


def _normalize_ticker(ticker: str) -> str:
    return str(ticker or "").strip().upper()


def parse_iso_as_of(value: str | date | datetime | None) -> date | None:
    """Parse an exact ISO date or datetime. Trailing junk is rejected."""
    return _parse_as_of(value)


def _parse_as_of(value: str | date | datetime | None) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    if ISO_DATE_RE.fullmatch(text):
        try:
            return date.fromisoformat(text)
        except ValueError:
            return None
    if ISO_DATETIME_RE.fullmatch(text):
        try:
            return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
        except ValueError:
            return None
    return None


def _parse_bar_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, pd.Timestamp):
        if pd.isna(value):
            return None
        return value.date()
    text = str(value).strip()
    if ISO_DATE_RE.fullmatch(text):
        try:
            return date.fromisoformat(text)
        except ValueError:
            return None
    if ISO_DATETIME_RE.fullmatch(text) or (len(text) >= 19 and text[10] == " " and ISO_DATE_RE.fullmatch(text[:10])):
        try:
            return datetime.fromisoformat(text.replace("Z", "+00:00").replace(" ", "T", 1)).date()
        except ValueError:
            return None
    return None


def _series_meta(ticker: str) -> dict[str, str]:
    if ticker in SERIES_META:
        return dict(SERIES_META[ticker])
    if ticker in LIQUID_TICKERS:
        return {
            "series_kind": KIND_EQUITY,
            "price_basis": BASIS_SPLIT_CLOSE,
            "proxy_for": "",
            "not_equivalent_to": "total_return_unless_adjusted_close_diverges",
            "label": f"{ticker} liquid equity; compact close is split-adjusted",
        }
    if ticker in WANTED_MISSING_PROXIES:
        return {
            "series_kind": KIND_PRICE_PROXY,
            "price_basis": BASIS_SPLIT_CLOSE,
            "proxy_for": f"{ticker.lower()}_wanted_proxy",
            "not_equivalent_to": "physical_spot",
            "label": f"{ticker} wanted public proxy; not a physical spot series",
        }
    return {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_UNKNOWN,
        "label": ticker,
    }


def _role_for(ticker: str) -> str:
    if ticker in LIQUID_TICKERS:
        return "stock"
    if ticker in MARKET_PROXY_TICKERS:
        return "market"
    return "driver"


def _quality(meta: Mapping[str, str], price_field: str, frame: pd.DataFrame | None) -> dict[str, Any]:
    distinct = False
    compared = False
    if frame is not None and "close" in frame.columns and "adjusted_close" in frame.columns:
        close = pd.to_numeric(frame["close"], errors="coerce")
        adj = pd.to_numeric(frame["adjusted_close"], errors="coerce")
        compared = True
        distinct = bool(((close - adj).abs() > 1e-9).fillna(False).any())
    price_only = price_field == PRICE_FIELD_CLOSE or not distinct
    basis = meta.get("price_basis") or BASIS_UNKNOWN
    if price_field == PRICE_FIELD_ADJUSTED and distinct:
        basis = "total_return_adjusted"
        price_only = False
    return {
        "price_field": price_field,
        "price_basis": basis,
        "close_is_split_adjusted": True,
        "close_is_total_return": False,
        "adjusted_close_present": bool(frame is not None and "adjusted_close" in getattr(frame, "columns", [])),
        "adjusted_close_compared": compared,
        "total_return_distinct": distinct,
        "price_only": price_only,
        "limitation": (
            "close is split-adjusted and not dividend total return"
            if price_only
            else "adjusted_close diverges from close and is labeled total-return adjusted"
        ),
    }


def _provenance(
    ticker: str,
    relpath: str | None,
    digest: str | None,
    first: str | None,
    last: str | None,
) -> dict[str, Any]:
    return {
        "source_id": SOURCE_EODHD_COMPACT,
        "ticker": ticker,
        "relpath": relpath,
        "sha256": digest,
        "first": first,
        "last": last,
        "abspath_omitted": True,
    }


def _bar_row(stamp: pd.Timestamp, row: pd.Series, price_field: str) -> dict[str, Any]:
    payload = {
        "date": stamp.date().isoformat(),
        "close": _finite(row["close"]) if "close" in row.index else None,
        "value": _finite(row[price_field]),
    }
    for col in ("open", "high", "low", "volume", "adjusted_close"):
        if col in row.index:
            payload[col] = _finite(row[col])
    return payload


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _relpath(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except (OSError, ValueError):
        return path.name


def _calendar_month_end(session_date: str) -> str:
    day = date.fromisoformat(session_date)
    if day.month == 12:
        nxt = date(day.year + 1, 1, 1)
    else:
        nxt = date(day.year, day.month + 1, 1)
    return (nxt - timedelta(days=1)).isoformat()


def _last_weekday_of_month(year: int, month: int) -> date:
    if month == 12:
        cursor = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        cursor = date(year, month + 1, 1) - timedelta(days=1)
    while cursor.weekday() >= 5:
        cursor -= timedelta(days=1)
    return cursor


def _next_month_key(month: str) -> str:
    try:
        year, mon = int(month[:4]), int(month[5:7])
    except (TypeError, ValueError):
        return ""
    if mon == 12:
        return f"{year + 1}-01"
    return f"{year}-{mon + 1:02d}"


def _trailing_month_incomplete(
    *,
    session_date: str,
    month_key: str,
    as_of: date,
    reference_dates: Sequence[str] | None,
) -> bool:
    try:
        year, month = int(month_key[:4]), int(month_key[5:7])
        session = date.fromisoformat(session_date)
    except (TypeError, ValueError):
        return True
    last_weekday = _last_weekday_of_month(year, month)
    last_expected = last_weekday
    ref_in_month = [stamp for stamp in (reference_dates or []) if stamp[:7] == month_key]
    if ref_in_month:
        later_ref = [stamp for stamp in ref_in_month if stamp > as_of.isoformat()]
        if later_ref:
            return True
        last_ref = date.fromisoformat(max(ref_in_month))
        if last_ref >= last_weekday:
            last_expected = last_ref
        elif as_of >= last_weekday:
            last_expected = last_ref
        else:
            return True
    elif as_of < last_weekday:
        return True
    if as_of < last_expected:
        return True
    return session < last_expected


def _count_group(tickers: Sequence[str], present: Sequence[str]) -> dict[str, Any]:
    have = set(present)
    found = [ticker for ticker in tickers if ticker in have]
    missing = [ticker for ticker in tickers if ticker not in have]
    return {"requested": len(tickers), "present": len(found), "missing": len(missing), "missing_tickers": missing}


def _empty_coverage() -> dict[str, Any]:
    return {
        "n_bars": 0,
        "first": None,
        "last": None,
        "spy_sessions_in_span": None,
        "missing_vs_spy": None,
        "extra_vs_spy": None,
        "spy_first": None,
        "spy_last": None,
        "leading_spy_sessions_before_series": None,
        "internal_gap_count": None,
        "truncated": False,
        "future_excluded": 0,
        "forward_filled": 0,
    }


def _empty_gaps(reason: str) -> dict[str, Any]:
    return {
        "reason": reason,
        "missing_vs_spy_sample": [],
        "missing_vs_spy_count": None,
        "extra_vs_spy_sample": [],
        "internal_gaps_sample": [],
        "forward_fill": False,
    }


def _envelope(*, audience: str, as_of: Any, status: str, reason: str | None) -> dict[str, Any]:
    cutoff = _parse_as_of(as_of) if not isinstance(as_of, date) else as_of
    return {
        "schema_id": SCHEMA_ID,
        "status": status,
        "reason": reason,
        "audience": _audience(audience),
        "as_of": cutoff.isoformat() if isinstance(cutoff, date) else (str(as_of) if as_of else None),
        "network": False,
        "live_api": False,
        "portfolio_read": False,
    }


def _closed_payload(*, ticker: str, as_of: Any, gate: Mapping[str, str], audience: str) -> dict[str, Any]:
    return {
        **_envelope(audience=audience, as_of=as_of, status=STATUS_UNAVAILABLE, reason=gate["reason"]),
        "authorized": False,
        "authorization": gate["authorization"],
        "ticker": ticker,
        "dates": [],
        "values": [],
        "bars": [],
        "coverage": _empty_coverage(),
        "gaps": _empty_gaps(gate["reason"]),
        "provenance": {"source_id": None, "sha256": None, "relpath": None, "abspath_omitted": True},
        "caveats": list(GLOBAL_CAVEATS),
    }


def _invalid_payload(ticker: str, as_of: Any, reason: str, audience: str) -> dict[str, Any]:
    return {
        **_envelope(audience=audience, as_of=as_of, status=STATUS_INVALID, reason=reason),
        "authorized": True,
        "authorization": "injected_scope",
        "ticker": ticker,
        "dates": [],
        "values": [],
        "bars": [],
        "coverage": _empty_coverage(),
        "gaps": _empty_gaps(reason),
        "provenance": {"source_id": None, "sha256": None, "relpath": None, "abspath_omitted": True},
    }


def _rejected_payload(ticker: str, as_of: Any, reason: str, audience: str) -> dict[str, Any]:
    caveats = list(GLOBAL_CAVEATS)
    if ticker == "WTI":
        caveats.append(REJECTED_FALSE_PROXIES[0]["reason"])
    return {
        **_envelope(audience=audience, as_of=as_of, status=STATUS_REJECTED, reason=reason),
        "authorized": True,
        "authorization": "injected_scope",
        "ticker": ticker,
        "dates": [],
        "values": [],
        "bars": [],
        "coverage": _empty_coverage(),
        "gaps": _empty_gaps(reason),
        "provenance": {"source_id": None, "sha256": None, "relpath": None, "abspath_omitted": True},
        "caveats": caveats,
    }
