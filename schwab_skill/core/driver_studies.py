"""Pure CIO driver-study engine.

Matched dated stock, market, and driver series in; descriptive exposure
JSON out. No network, broker, cache mutation, or order path.

Same-period exposure is market-controlled OLS of stock percent returns on
driver percent moves, with Newey-West HAC 95% intervals. Holdout models
are fit on the chronological training slice only and scored on the later
slice. Results are association studies, not causal effects or tradable
alpha.
"""

from __future__ import annotations

import logging
import math
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

LOG = logging.getLogger(__name__)

ENGINE_ID = "driver_studies_v1"
AUDIENCE_TENANT = "tenant"
AUDIENCE_OPERATOR = "operator"
ALLOWED_AUDIENCES = (AUDIENCE_TENANT, AUDIENCE_OPERATOR)
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_DATETIME_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2}(?::\d{2})?)?$"
)
SCHEMA_KEYS = ("status", "frequency", "source", "period", "exposures", "caveats")

STATUS_OK = "ok"
STATUS_PARTIAL = "partial"
STATUS_UNKNOWN = "unknown"
STATUS_INSUFFICIENT = "insufficient"
STATUS_INVALID = "invalid"

FREQ_DAILY = "daily"
FREQ_WEEKLY = "weekly"
ALLOWED_FREQUENCIES = (FREQ_DAILY, FREQ_WEEKLY)

VALUE_CLOSE = "close"
VALUE_LEVEL = "level"
VALUE_RETURN = "return"
VALUE_CHANGE = "change"
ALLOWED_VALUE_KINDS = (VALUE_CLOSE, VALUE_LEVEL, VALUE_RETURN, VALUE_CHANGE)

KIND_EQUITY = "equity_price"
KIND_PRICE_PROXY = "price_proxy"
KIND_PHYSICAL_SPOT = "physical_spot"
KIND_TOTAL_RETURN = "total_return"
KIND_VOL_INDEX = "volatility_index"
KIND_YIELD = "yield_level"
KIND_INDEX = "index_level"
KIND_UNKNOWN = "unknown"
ALLOWED_SERIES_KINDS = (
    KIND_EQUITY,
    KIND_PRICE_PROXY,
    KIND_PHYSICAL_SPOT,
    KIND_TOTAL_RETURN,
    KIND_VOL_INDEX,
    KIND_YIELD,
    KIND_INDEX,
    KIND_UNKNOWN,
)

PRICE_LIKE_KINDS = (
    KIND_EQUITY,
    KIND_PRICE_PROXY,
    KIND_PHYSICAL_SPOT,
    KIND_TOTAL_RETURN,
    KIND_VOL_INDEX,
    KIND_INDEX,
)

BASIS_SPLIT_CLOSE = "split_adjusted_close"
BASIS_TOTAL_RETURN = "total_return_adjusted"
BASIS_SPOT = "spot"
BASIS_INDEX = "index_level"
BASIS_UNKNOWN = "unknown"

DEFAULT_HOLDOUT_FRACTION = 0.30
DEFAULT_ROLLING_DAILY = 60
DEFAULT_ROLLING_WEEKLY = 26
MIN_OBS_DAILY = 40
MIN_OBS_WEEKLY = 30
MIN_HOLDOUT_TEST = 8
MIN_TRAIN = 20
HAC_CONFIDENCE = 0.95

COMPACT_CACHE_RELATIVE = Path("data") / "eodhd" / "compact"

# Local compact cache inventory as of 2026-12-29. Presence is checked at
# load time; this table only records intended interpretation.
CACHED_MARKET_SYMBOLS = ("SPY", "QQQ", "IWM")
CACHED_DRIVER_PROXIES: dict[str, dict[str, str]] = {
    "SPY": {
        "series_kind": KIND_INDEX,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "us_equity_market",
        "not_equivalent_to": "total_return_index",
    },
    "QQQ": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "nasdaq_100_equity_basket",
        "not_equivalent_to": "total_return_index",
    },
    "IWM": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "russell_2000_equity_basket",
        "not_equivalent_to": "total_return_index",
    },
    "XLE": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "energy_equity_basket",
        "not_equivalent_to": "crude_physical_spot",
    },
    "XLF": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "financial_equity_basket",
        "not_equivalent_to": "credit_spread_or_yield",
    },
    "XLK": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "technology_equity_basket",
        "not_equivalent_to": "total_return_index",
    },
    "XLU": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "utility_equity_basket",
        "not_equivalent_to": "power_spot",
    },
    "XLB": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "materials_equity_basket",
        "not_equivalent_to": "metals_physical_spot",
    },
    "XLI": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "industrial_equity_basket",
        "not_equivalent_to": "freight_spot",
    },
    "XLY": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "consumer_discretionary_equity_basket",
        "not_equivalent_to": "retail_sales",
    },
    "XLP": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "consumer_staples_equity_basket",
        "not_equivalent_to": "food_spot",
    },
    "XLV": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "health_care_equity_basket",
        "not_equivalent_to": "drug_prices",
    },
    "XLC": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "communication_equity_basket",
        "not_equivalent_to": "total_return_index",
    },
    "XLRE": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "real_estate_equity_basket",
        "not_equivalent_to": "property_spot",
    },
    "SMH": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "semiconductor_equity_basket",
        "not_equivalent_to": "chip_spot_prices",
    },
    "SOXX": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "semiconductor_equity_basket",
        "not_equivalent_to": "chip_spot_prices",
    },
    "XBI": {
        "series_kind": KIND_PRICE_PROXY,
        "price_basis": BASIS_SPLIT_CLOSE,
        "proxy_for": "biotech_equity_basket",
        "not_equivalent_to": "drug_prices",
    },
    "VIX": {
        "series_kind": KIND_VOL_INDEX,
        "price_basis": BASIS_INDEX,
        "proxy_for": "spx_implied_volatility_index",
        "not_equivalent_to": "vix_futures_total_return",
    },
}

UNAVAILABLE_LOCAL_DRIVERS = (
    {
        "id": "USO",
        "wanted_kind": KIND_PRICE_PROXY,
        "reason": "USO is not in the local compact cache. XLE is an energy-equity proxy, not crude.",
    },
    {
        "id": "GLD",
        "wanted_kind": KIND_PRICE_PROXY,
        "reason": "GLD is not in the local compact cache. No gold ETF proxy is stored.",
    },
    {
        "id": "SLV",
        "wanted_kind": KIND_PRICE_PROXY,
        "reason": "SLV is not in the local compact cache.",
    },
    {
        "id": "TLT",
        "wanted_kind": KIND_PRICE_PROXY,
        "reason": "TLT is not in the local compact cache. No Treasury ETF proxy is stored.",
    },
    {
        "id": "HYG",
        "wanted_kind": KIND_PRICE_PROXY,
        "reason": "HYG is not in the local compact cache. No credit ETF proxy is stored.",
    },
    {
        "id": "UUP",
        "wanted_kind": KIND_PRICE_PROXY,
        "reason": "UUP is not in the local compact cache. No dollar ETF proxy is stored.",
    },
    {
        "id": "WTI_SPOT",
        "wanted_kind": KIND_PHYSICAL_SPOT,
        "reason": "Physical WTI spot is not stored locally. Do not substitute XLE or USO without labeling the proxy.",
    },
    {
        "id": "BRENT_SPOT",
        "wanted_kind": KIND_PHYSICAL_SPOT,
        "reason": "Physical Brent spot is not stored locally.",
    },
    {
        "id": "GOLD_SPOT",
        "wanted_kind": KIND_PHYSICAL_SPOT,
        "reason": "Physical gold spot is not stored locally.",
    },
    {
        "id": "DGS10",
        "wanted_kind": KIND_YIELD,
        "reason": "The 10-year Treasury yield is not stored in the local compact cache.",
    },
)

GLOBAL_CAVEATS = (
    "Descriptive association only. Exposure is not a causal effect.",
    "Not a tradable alpha, forecast skill claim, or promotion input.",
    "Same-period exposure uses contemporaneous returns and is in-sample descriptive.",
    "Holdout uses lagged drivers and lagged market only; coefficients are training-only.",
    "No silent forward fill. Unmatched, missing, and nonfinite dates are dropped and counted.",
    "Close and level returns use consecutive market-observed sessions; a missing prior session drops that return.",
    "Holdout lag is the previous session, not the previous remaining matched row.",
    "Weekly return and change series are compounded or summed; an incomplete trailing ISO week is excluded.",
    "Price proxies, physical spot, and total-return series are distinct; do not relabel them.",
    "Local compact bars are split-adjusted close, not dividend total return.",
    "Uncertainty is Newey-West HAC with a Bartlett kernel; intervals are not a trading band.",
)


class DriverStudyError(ValueError):
    """Raised only for programmer misuse. Study failures return JSON status."""


def default_compact_dir(skill_dir: Path | None = None) -> Path:
    root = Path(skill_dir) if skill_dir is not None else Path(__file__).resolve().parents[2]
    return root / COMPACT_CACHE_RELATIVE


def local_driver_catalog(compact_dir: Path | None = None) -> dict[str, Any]:
    """Describe cached proxies versus unavailable physical/spot/yield series.

    Reads file existence only. Never fetches network or paid data.
    """
    cache = Path(compact_dir) if compact_dir is not None else default_compact_dir()
    available: list[dict[str, Any]] = []
    missing_cached: list[str] = []
    for symbol, meta in CACHED_DRIVER_PROXIES.items():
        path = _compact_path(symbol, cache=cache)
        row = {
            "id": symbol,
            "available": path is not None,
            "path": str(path) if path is not None else None,
            **meta,
        }
        if path is None:
            missing_cached.append(symbol)
        available.append(row)
    return {
        "cache_dir": str(cache),
        "cache_exists": cache.is_dir(),
        "proxies": available,
        "missing_expected_proxies": missing_cached,
        "unavailable": [dict(item) for item in UNAVAILABLE_LOCAL_DRIVERS],
        "price_basis_note": (
            "Compact cache close is split-adjusted and not dividend total return. "
            "adjusted_close currently equals close on the nightly refresh path."
        ),
    }


def load_cached_close_series(
    symbol: str,
    *,
    compact_dir: Path | None = None,
    series_kind: str | None = None,
    role: str = "driver",
    audience: str = AUDIENCE_TENANT,
    data_scope: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Load one local compact close series. Tenant default fail-closes. Never fetches."""
    raw_symbol = str(symbol or "").strip()
    ticker = _safe_ticker(raw_symbol)
    role_audience = str(audience or AUDIENCE_TENANT).strip().lower() or AUDIENCE_TENANT
    catalog = CACHED_DRIVER_PROXIES.get(ticker or "", {})
    kind = series_kind or catalog.get("series_kind") or (KIND_EQUITY if role == "stock" else KIND_UNKNOWN)
    basis = catalog.get("price_basis") or (BASIS_SPLIT_CLOSE if kind == KIND_EQUITY else BASIS_UNKNOWN)
    payload: dict[str, Any] = {
        "id": ticker or raw_symbol.upper(),
        "dates": [],
        "values": [],
        "value_kind": VALUE_CLOSE,
        "series_kind": kind,
        "price_basis": basis,
        "source": "eodhd_compact_local",
        "frequency": FREQ_DAILY,
        "role": role,
        "path": None,
        "status": STATUS_UNKNOWN,
        "reason": None,
        "audience": role_audience,
        "authorized": False,
        "proxy_for": catalog.get("proxy_for"),
        "not_equivalent_to": catalog.get("not_equivalent_to"),
    }
    if role_audience not in ALLOWED_AUDIENCES:
        payload["reason"] = "invalid_audience"
        return payload
    if role_audience == AUDIENCE_TENANT:
        payload["reason"] = "tenant_scope_required"
        return payload
    cache = _operator_compact_dir(compact_dir=compact_dir, data_scope=data_scope)
    if cache is None:
        payload["reason"] = "data_scope_required"
        return payload
    if not raw_symbol:
        payload["reason"] = "empty_symbol"
        return payload
    if ticker is None:
        payload["status"] = STATUS_INVALID
        payload["reason"] = "ticker_rejected"
        return payload
    path = _compact_path(ticker, cache=cache)
    payload["path"] = str(path) if path is not None else None
    if path is None:
        payload["reason"] = "local_cache_missing"
        return payload
    try:
        import pandas as pd
    except Exception as exc:  # pragma: no cover - pandas is a declared dependency
        payload["reason"] = "pandas_unavailable:%s" % type(exc).__name__
        return payload
    try:
        frame = pd.read_parquet(path)
    except Exception as exc:
        LOG.warning("Local compact read failed for %s: %s", ticker, exc)
        payload["reason"] = "local_cache_unreadable"
        return payload
    if frame is None or frame.empty:
        payload["reason"] = "local_cache_empty"
        return payload
    if not isinstance(frame.index, pd.DatetimeIndex):
        if "Date" in frame.columns:
            frame = frame.set_index("Date")
        elif "date" in frame.columns:
            frame = frame.set_index("date")
    try:
        frame.index = pd.DatetimeIndex(frame.index).tz_localize(None)
    except Exception:
        payload["reason"] = "local_cache_bad_index"
        return payload
    frame = frame.sort_index()
    close_col = "close" if "close" in frame.columns else None
    if close_col is None:
        payload["reason"] = "local_cache_missing_close"
        return payload
    dates: list[str] = []
    values: list[float | None] = []
    for stamp, raw in zip(frame.index, frame[close_col].tolist(), strict=False):
        dates.append(pd.Timestamp(stamp).date().isoformat())
        values.append(_as_float(raw))
    payload["dates"] = dates
    payload["values"] = values
    payload["status"] = STATUS_OK
    payload["reason"] = None
    payload["authorized"] = True
    payload["n"] = len(dates)
    payload["start"] = dates[0] if dates else None
    payload["end"] = dates[-1] if dates else None
    return payload


def run_driver_study(
    stock: Mapping[str, Any],
    market: Mapping[str, Any],
    drivers: Sequence[Mapping[str, Any]],
    *,
    frequency: str,
    as_of: str | date | datetime | None = None,
    holdout_fraction: float = DEFAULT_HOLDOUT_FRACTION,
    rolling_window: int | None = None,
    min_obs: int | None = None,
    hac_lags: int | None = None,
) -> dict[str, Any]:
    """Run market-controlled driver exposures on matched dated series.

    Parameters
    ----------
    stock, market:
        Series mappings. Required keys: ``dates``, ``values``. Optional:
        ``id``, ``value_kind``, ``series_kind``, ``price_basis``, ``source``,
        ``frequency``, ``return_unit`` (``decimal`` or ``percent`` when
        ``value_kind='return'``).
    drivers:
        Sequence of the same series mapping, one per driver.
    frequency:
        ``daily`` or ``weekly``. Daily inputs may be resampled to weekly
        last close/level observation, or compounded/summed returns/changes.
        Mixed undeclared frequencies are invalid. An incomplete trailing ISO
        week is excluded.
    as_of:
        Inclusive cutoff. Observations after this date are excluded.
        Future information is never used.
    holdout_fraction:
        Chronological test share. Default 0.30 (70/30 split).
    rolling_window:
        Trailing window length in matched return observations.
    min_obs:
        Minimum matched return observations required to estimate.
    hac_lags:
        Newey-West lag. Default ``floor(4 * (n/100) ** (2/9))``, at least 1.

    Returns
    -------
    dict
        JSON-ready payload with keys ``status``, ``frequency``, ``source``,
        ``period``, ``exposures``, ``caveats``.
    """
    freq = str(frequency or "").strip().lower()
    caveats = list(GLOBAL_CAVEATS)
    if freq not in ALLOWED_FREQUENCIES:
        return _envelope(
            status=STATUS_INVALID,
            frequency=freq or None,
            source=_source_block(stock, market, drivers, hac_lags=hac_lags),
            period=_empty_period(as_of),
            exposures=[],
            caveats=caveats + ["frequency must be daily or weekly."],
            reason="invalid_frequency",
        )

    try:
        holdout_fraction = float(holdout_fraction)
    except (TypeError, ValueError):
        holdout_fraction = DEFAULT_HOLDOUT_FRACTION
    if not (0.05 <= holdout_fraction <= 0.50):
        return _envelope(
            status=STATUS_INVALID,
            frequency=freq,
            source=_source_block(stock, market, drivers, hac_lags=hac_lags),
            period=_empty_period(as_of),
            exposures=[],
            caveats=caveats + ["holdout_fraction must be between 0.05 and 0.50."],
            reason="invalid_holdout_fraction",
        )

    cutoff = _parse_date(as_of) if as_of is not None else None
    if as_of is not None and cutoff is None:
        return _envelope(
            status=STATUS_INVALID,
            frequency=freq,
            source=_source_block(stock, market, drivers, hac_lags=hac_lags),
            period=_empty_period(as_of),
            exposures=[],
            caveats=caveats + ["as_of could not be parsed as a date."],
            reason="invalid_as_of",
        )

    stock_n = _normalize_series(stock, role="stock", study_frequency=freq, as_of=cutoff)
    market_n = _normalize_series(market, role="market", study_frequency=freq, as_of=cutoff)
    driver_ns = [
        _normalize_series(item, role="driver", study_frequency=freq, as_of=cutoff) for item in list(drivers or [])
    ]

    source = {
        "engine": ENGINE_ID,
        "uncertainty": "newey_west_hac",
        "hac_kernel": "bartlett",
        "alignment": "inner_join_no_fill",
        "data_policy": "caller_supplied_or_local_cache_only",
        "stock": stock_n["provenance"],
        "market": market_n["provenance"],
        "drivers": [item["provenance"] for item in driver_ns],
    }

    hard_invalid = [item for item in (stock_n, market_n, *driver_ns) if item["status"] == STATUS_INVALID]
    if hard_invalid:
        reasons = [item["reason"] for item in hard_invalid if item.get("reason")]
        return _envelope(
            status=STATUS_INVALID,
            frequency=freq,
            source=source,
            period=_empty_period(cutoff.isoformat() if cutoff else None),
            exposures=[],
            caveats=caveats + ["Strict duplicate or contract failure: %s" % "; ".join(reasons)],
            reason="invalid_series",
        )

    if stock_n["status"] != STATUS_OK or market_n["status"] != STATUS_OK:
        return _envelope(
            status=STATUS_UNKNOWN,
            frequency=freq,
            source=source,
            period=_empty_period(cutoff.isoformat() if cutoff else None),
            exposures=[],
            caveats=caveats + ["Stock or market series is unknown or empty."],
            reason="unknown_stock_or_market",
        )

    if not driver_ns:
        return _envelope(
            status=STATUS_UNKNOWN,
            frequency=freq,
            source=source,
            period=_empty_period(cutoff.isoformat() if cutoff else None),
            exposures=[],
            caveats=caveats + ["No driver series were supplied."],
            reason="no_drivers",
        )

    window = (
        int(rolling_window)
        if rolling_window is not None
        else (DEFAULT_ROLLING_DAILY if freq == FREQ_DAILY else DEFAULT_ROLLING_WEEKLY)
    )
    need = int(min_obs) if min_obs is not None else (MIN_OBS_DAILY if freq == FREQ_DAILY else MIN_OBS_WEEKLY)
    if window < 10:
        return _envelope(
            status=STATUS_INVALID,
            frequency=freq,
            source=source,
            period=_empty_period(cutoff.isoformat() if cutoff else None),
            exposures=[],
            caveats=caveats + ["rolling_window must be at least 10 observations."],
            reason="invalid_rolling_window",
        )

    exposures: list[dict[str, Any]] = []
    measured = 0
    unknownish = 0
    insufficient = 0
    period_acc = _empty_period(cutoff.isoformat() if cutoff else None)
    period_acc["alignment"] = "inner_join_no_fill"
    period_acc["holdout_fraction"] = holdout_fraction
    period_acc["rolling_window"] = window
    period_acc["min_obs"] = need

    for driver_n in driver_ns:
        exposure = _study_one_driver(
            stock_n,
            market_n,
            driver_n,
            frequency=freq,
            holdout_fraction=holdout_fraction,
            rolling_window=window,
            min_obs=need,
            hac_lags=hac_lags,
        )
        exposures.append(exposure)
        if exposure["status"] == STATUS_OK:
            measured += 1
            _accumulate_period(period_acc, exposure)
        elif exposure["status"] == STATUS_INSUFFICIENT:
            insufficient += 1
        else:
            unknownish += 1

    if measured and (unknownish or insufficient):
        status = STATUS_PARTIAL
        reason = "some_drivers_unmeasured"
    elif measured:
        status = STATUS_OK
        reason = None
    elif insufficient and not unknownish:
        status = STATUS_INSUFFICIENT
        reason = "insufficient_matched_sample"
    else:
        status = STATUS_UNKNOWN
        reason = "no_measured_exposure"

    if period_acc.get("start") is None:
        period_acc["reason"] = reason

    return _envelope(
        status=status,
        frequency=freq,
        source=source,
        period=period_acc,
        exposures=exposures,
        caveats=caveats,
        reason=reason,
    )


def _study_one_driver(
    stock_n: dict[str, Any],
    market_n: dict[str, Any],
    driver_n: dict[str, Any],
    *,
    frequency: str,
    holdout_fraction: float,
    rolling_window: int,
    min_obs: int,
    hac_lags: int | None,
) -> dict[str, Any]:
    caveats: list[str] = []
    driver_id = driver_n["provenance"].get("id")
    base = {
        "driver_id": driver_id,
        "driver_kind": driver_n["provenance"].get("series_kind"),
        "price_basis": driver_n["provenance"].get("price_basis"),
        "status": STATUS_UNKNOWN,
        "reason": None,
        "exposure_per_1pct": None,
        "ci95_low": None,
        "ci95_high": None,
        "partial_r2": None,
        "market_beta": None,
        "n": 0,
        "sample_start": None,
        "sample_end": None,
        "hac_lags": None,
        "fit_sample": "full_matched_descriptive",
        "train_exposure_per_1pct": None,
        "holdout": _empty_holdout(),
        "rolling": [],
        "limits": {},
        "caveats": caveats,
        "counts": {},
    }

    if driver_n["status"] != STATUS_OK:
        base["status"] = driver_n["status"]
        base["reason"] = driver_n.get("reason") or "unknown_driver"
        caveats.append("Driver series is not usable.")
        return base

    kind = str(driver_n["provenance"].get("series_kind") or KIND_UNKNOWN)
    if kind == KIND_UNKNOWN:
        base["reason"] = "unknown_series_kind"
        caveats.append("Driver series_kind is unknown; exposure is withheld.")
        return base
    if kind == KIND_PRICE_PROXY:
        caveats.append(
            "Driver is a price proxy (%s), not physical spot or total return unless declared."
            % (driver_n["provenance"].get("not_equivalent_to") or "the underlying physical series")
        )
    if kind == KIND_PHYSICAL_SPOT:
        caveats.append("Driver is labeled physical spot. Confirm the series is not an ETF proxy.")
    if kind == KIND_TOTAL_RETURN:
        caveats.append("Driver is labeled total return. Compact cache closes are not total return.")
    if driver_n["provenance"].get("price_basis") == BASIS_SPLIT_CLOSE:
        caveats.append("Driver price_basis is split-adjusted close, not dividend total return.")
    if kind == KIND_YIELD:
        caveats.append("Yield-level drivers use first differences in native units, not a 1% relative price move.")

    aligned = _align_three(stock_n, market_n, driver_n)
    base["counts"] = aligned["counts"]
    if aligned["n_levels"] < 3:
        base["status"] = STATUS_INSUFFICIENT
        base["reason"] = "too_few_matched_dates"
        caveats.append("Matched dates after inner join are insufficient.")
        return base

    returns = _returns_from_aligned(aligned, stock_n, market_n, driver_n, frequency=frequency)
    if returns["status"] != STATUS_OK:
        base["status"] = returns["status"]
        base["reason"] = returns["reason"]
        caveats.extend(returns.get("caveats") or [])
        return base
    caveats.extend(returns.get("caveats") or [])

    dates = returns["dates"]
    y = returns["stock"]
    m = returns["market"]
    d = returns["driver"]
    n = int(y.shape[0])
    base["n"] = n
    base["sample_start"] = dates[0] if dates else None
    base["sample_end"] = dates[-1] if dates else None
    base["limits"] = {
        "min_obs": min_obs,
        "rolling_window": rolling_window,
        "holdout_fraction": holdout_fraction,
        "frequency": frequency,
        "n_matched_returns": n,
        "n_gap_returns": returns["n_gap_returns"],
    }

    if n < min_obs:
        base["status"] = STATUS_INSUFFICIENT
        base["reason"] = "below_min_obs"
        caveats.append("Matched return sample is below min_obs.")
        return base

    lags = int(hac_lags) if hac_lags is not None else _default_hac_lags(n)
    lags = max(0, lags)
    fit = _market_controlled_fit(y, m, d, hac_lags=lags)
    if fit["status"] != STATUS_OK:
        base["status"] = fit["status"]
        base["reason"] = fit["reason"]
        caveats.append("Same-period regression could not be estimated.")
        return base

    unit_scale = 1.0 if kind != KIND_YIELD else 1.0
    # Price-like series are already in percent, so the driver coefficient is
    # stock percent return per 1 percent driver move. Yield uses native units.
    exposure = fit["driver_beta"] * unit_scale
    base["exposure_per_1pct"] = _finite(exposure)
    base["ci95_low"] = _finite(fit["driver_ci"][0] * unit_scale)
    base["ci95_high"] = _finite(fit["driver_ci"][1] * unit_scale)
    base["partial_r2"] = _finite(fit["partial_r2"])
    base["market_beta"] = _finite(fit["market_beta"])
    base["hac_lags"] = lags
    if kind == KIND_YIELD:
        base["exposure_unit"] = "stock_percent_per_1_native_driver_unit"
    else:
        base["exposure_unit"] = "stock_percent_per_1pct_driver_move"

    n_train = _train_count(n, holdout_fraction)
    if n_train >= MIN_TRAIN:
        train_fit = _market_controlled_fit(y[:n_train], m[:n_train], d[:n_train], hac_lags=_default_hac_lags(n_train))
        if train_fit["status"] == STATUS_OK:
            base["train_exposure_per_1pct"] = _finite(train_fit["driver_beta"] * unit_scale)

    base["holdout"] = _holdout_lagged(
        dates,
        y,
        m,
        d,
        session_dates=returns["session_dates"],
        holdout_fraction=holdout_fraction,
        hac_lags=hac_lags,
    )
    base["rolling"] = _rolling_exposure(
        dates,
        y,
        m,
        d,
        window=rolling_window,
        hac_lags=hac_lags,
        unit_scale=unit_scale,
    )
    base["status"] = STATUS_OK
    base["reason"] = None
    caveats.append("Same-period exposure is descriptive and uses the full matched sample.")
    caveats.append("Holdout RMSE is a lagged prediction check, not evidence of tradable alpha.")
    return base


def _holdout_lagged(
    dates: list[str],
    y: np.ndarray,
    m: np.ndarray,
    d: np.ndarray,
    *,
    session_dates: list[str],
    holdout_fraction: float,
    hac_lags: int | None,
) -> dict[str, Any]:
    out = _empty_holdout()
    if y.shape[0] < 3:
        out["status"] = STATUS_INSUFFICIENT
        out["reason"] = "too_few_returns_for_lag"
        return out
    prev_session = _previous_session_map(session_dates)
    y_map = {day: float(val) for day, val in zip(dates, y.tolist(), strict=True)}
    m_map = {day: float(val) for day, val in zip(dates, m.tolist(), strict=True)}
    d_map = {day: float(val) for day, val in zip(dates, d.tolist(), strict=True)}
    lag_dates: list[str] = []
    y_lag: list[float] = []
    m_lag: list[float] = []
    d_lag: list[float] = []
    dropped_missing_prev = 0
    for day in dates:
        prev = prev_session.get(day)
        if prev is None or prev not in y_map or prev not in m_map or prev not in d_map:
            dropped_missing_prev += 1
            continue
        lag_dates.append(day)
        y_lag.append(y_map[day])
        m_lag.append(m_map[prev])
        d_lag.append(d_map[prev])
    if dropped_missing_prev:
        out["dropped_missing_prior_session"] = dropped_missing_prev
    if len(lag_dates) < 3:
        out["status"] = STATUS_INSUFFICIENT
        out["reason"] = "too_few_returns_for_lag"
        out["n_lagged"] = len(lag_dates)
        return out
    y_l: np.ndarray = np.asarray(y_lag, dtype=float)
    m_l: np.ndarray = np.asarray(m_lag, dtype=float)
    d_l: np.ndarray = np.asarray(d_lag, dtype=float)
    n = int(y_l.shape[0])
    n_train = _train_count(n, holdout_fraction)
    n_test = n - n_train
    out["n_lagged"] = n
    out["n_train"] = n_train
    out["n_test"] = n_test
    out["train_start"] = lag_dates[0]
    out["train_end"] = lag_dates[n_train - 1] if n_train else None
    out["test_start"] = lag_dates[n_train] if n_test else None
    out["test_end"] = lag_dates[-1] if n_test else None
    out["baseline"] = "market_lag_only"
    out["model"] = "market_lag_plus_driver_lag"
    out["fit"] = "training_only"
    if n_train < MIN_TRAIN or n_test < MIN_HOLDOUT_TEST:
        out["status"] = STATUS_INSUFFICIENT
        out["reason"] = "holdout_sample_too_small"
        return out

    y_tr, y_te = y_l[:n_train], y_l[n_train:]
    m_tr, m_te = m_l[:n_train], m_l[n_train:]
    d_tr, d_te = d_l[:n_train], d_l[n_train:]

    base_fit = _ols_fit(y_tr, _design(m_tr), hac_lags=hac_lags if hac_lags is not None else _default_hac_lags(n_train))
    full_fit = _ols_fit(
        y_tr,
        _design(m_tr, d_tr),
        hac_lags=hac_lags if hac_lags is not None else _default_hac_lags(n_train),
    )
    if base_fit["status"] != STATUS_OK or full_fit["status"] != STATUS_OK:
        out["status"] = STATUS_UNKNOWN
        out["reason"] = "holdout_fit_failed"
        return out

    pred_base = _predict(full_beta=base_fit["beta"], cols=(m_te,))
    pred_full = _predict(full_beta=full_fit["beta"], cols=(m_te, d_te))
    rmse_base = _rmse(y_te, pred_base)
    rmse_full = _rmse(y_te, pred_full)
    out["rmse_baseline"] = _finite(rmse_base)
    out["rmse_lagged_driver"] = _finite(rmse_full)
    if rmse_base is None or rmse_full is None:
        out["status"] = STATUS_UNKNOWN
        out["reason"] = "rmse_undefined"
        return out
    out["rmse_delta"] = _finite(rmse_base - rmse_full)
    if rmse_base > 0:
        out["error_reduction"] = _finite((rmse_base - rmse_full) / rmse_base)
    else:
        out["error_reduction"] = None
        out["reason"] = "baseline_rmse_zero"
    out["baseline_beta_market_lag"] = _finite(float(base_fit["beta"][1]))
    out["model_beta_market_lag"] = _finite(float(full_fit["beta"][1]))
    out["model_beta_driver_lag"] = _finite(float(full_fit["beta"][2]))
    out["status"] = STATUS_OK
    out["reason"] = None
    return out


def _rolling_exposure(
    dates: list[str],
    y: np.ndarray,
    m: np.ndarray,
    d: np.ndarray,
    *,
    window: int,
    hac_lags: int | None,
    unit_scale: float,
) -> list[dict[str, Any]]:
    n = int(y.shape[0])
    rows: list[dict[str, Any]] = []
    if n < window:
        return rows
    for end in range(window, n + 1):
        start = end - window
        sl = slice(start, end)
        lags = int(hac_lags) if hac_lags is not None else _default_hac_lags(window)
        fit = _market_controlled_fit(y[sl], m[sl], d[sl], hac_lags=lags)
        row = {
            "start": dates[start],
            "end": dates[end - 1],
            "n": window,
            "exposure_per_1pct": None,
            "ci95_low": None,
            "ci95_high": None,
            "partial_r2": None,
            "status": fit["status"],
        }
        if fit["status"] == STATUS_OK:
            row["exposure_per_1pct"] = _finite(fit["driver_beta"] * unit_scale)
            row["ci95_low"] = _finite(fit["driver_ci"][0] * unit_scale)
            row["ci95_high"] = _finite(fit["driver_ci"][1] * unit_scale)
            row["partial_r2"] = _finite(fit["partial_r2"])
        rows.append(row)
    return rows


def _align_three(stock_n: dict[str, Any], market_n: dict[str, Any], driver_n: dict[str, Any]) -> dict[str, Any]:
    s_map = stock_n["points"]
    m_map = market_n["points"]
    d_map = driver_n["points"]
    dates = sorted(set(s_map) & set(m_map) & set(d_map))
    stock_vals: list[float] = []
    market_vals: list[float] = []
    driver_vals: list[float] = []
    kept: list[str] = []
    dropped_nonfinite = 0
    for day in dates:
        sv, mv, dv = s_map[day], m_map[day], d_map[day]
        if not (_is_finite(sv) and _is_finite(mv) and _is_finite(dv)):
            dropped_nonfinite += 1
            continue
        kept.append(day)
        stock_vals.append(float(sv))
        market_vals.append(float(mv))
        driver_vals.append(float(dv))
    counts = {
        "stock_dates": len(s_map),
        "market_dates": len(m_map),
        "driver_dates": len(d_map),
        "inner_join_dates": len(dates),
        "matched_finite_dates": len(kept),
        "dropped_nonfinite": dropped_nonfinite,
        "stock_unmatched": len(set(s_map) - set(kept)),
        "market_unmatched": len(set(m_map) - set(kept)),
        "driver_unmatched": len(set(d_map) - set(kept)),
        "stock_future_excluded": stock_n["future_excluded"],
        "market_future_excluded": market_n["future_excluded"],
        "driver_future_excluded": driver_n["future_excluded"],
        "stock_missing_or_nonfinite_input": stock_n["dropped_nonfinite"],
        "market_missing_or_nonfinite_input": market_n["dropped_nonfinite"],
        "driver_missing_or_nonfinite_input": driver_n["dropped_nonfinite"],
    }
    return {
        "dates": kept,
        "stock": stock_vals,
        "market": market_vals,
        "driver": driver_vals,
        "n_levels": len(kept),
        "counts": counts,
    }


def _returns_from_aligned(
    aligned: dict[str, Any],
    stock_n: dict[str, Any],
    market_n: dict[str, Any],
    driver_n: dict[str, Any],
    *,
    frequency: str,
) -> dict[str, Any]:
    caveats: list[str] = []
    session_dates = _session_calendar(stock_n["points"], market_n["points"], driver_n["points"])
    stock_moves, stock_gaps = _session_moves(
        stock_n["points"],
        stock_n["value_kind"],
        stock_n["return_unit"],
        series_kind=KIND_EQUITY,
        session_dates=session_dates,
        frequency=frequency,
    )
    market_moves, market_gaps = _session_moves(
        market_n["points"],
        market_n["value_kind"],
        market_n["return_unit"],
        series_kind=KIND_INDEX,
        session_dates=session_dates,
        frequency=frequency,
    )
    driver_moves, driver_gaps = _session_moves(
        driver_n["points"],
        driver_n["value_kind"],
        driver_n["return_unit"],
        series_kind=str(driver_n["provenance"].get("series_kind") or KIND_UNKNOWN),
        session_dates=session_dates,
        frequency=frequency,
    )
    stock_close_like = stock_n["value_kind"] in (VALUE_CLOSE, VALUE_LEVEL)
    driver_close_like = driver_n["value_kind"] in (VALUE_CLOSE, VALUE_LEVEL)
    market_close_like = market_n["value_kind"] in (VALUE_CLOSE, VALUE_LEVEL)
    if stock_close_like != market_close_like or stock_close_like != driver_close_like:
        if set(stock_moves) != set(market_moves) or set(stock_moves) != set(driver_moves):
            return {
                "status": STATUS_INVALID,
                "reason": "return_date_mismatch",
                "caveats": ["Return construction produced mismatched dates."],
            }

    dates = sorted(set(stock_moves) & set(market_moves) & set(driver_moves))
    if not dates:
        return {"status": STATUS_INSUFFICIENT, "reason": "no_returns", "caveats": caveats}

    y: np.ndarray = np.asarray([stock_moves[day] for day in dates], dtype=float)
    m: np.ndarray = np.asarray([market_moves[day] for day in dates], dtype=float)
    d: np.ndarray = np.asarray([driver_moves[day] for day in dates], dtype=float)
    finite = np.isfinite(y) & np.isfinite(m) & np.isfinite(d)
    if not bool(np.all(finite)):
        keep_dates = [day for day, ok in zip(dates, finite.tolist(), strict=False) if ok]
        y, m, d = y[finite], m[finite], d[finite]
        dates = keep_dates
        caveats.append("Nonfinite constructed returns were dropped; no fill was applied.")

    prev_session = _previous_session_map(session_dates)
    n_gap = int(stock_gaps + market_gaps + driver_gaps)
    for idx, day in enumerate(dates):
        if idx == 0:
            continue
        if prev_session.get(day) != dates[idx - 1]:
            n_gap += 1
    if n_gap:
        caveats.append(
            "Some return intervals skip a missing session; those returns are dropped and not spliced across the gap."
        )
    aligned["counts"]["n_session_dates"] = len(session_dates)
    aligned["counts"]["n_gap_returns"] = n_gap
    return {
        "status": STATUS_OK,
        "reason": None,
        "dates": dates,
        "stock": y,
        "market": m,
        "driver": d,
        "n_gap_returns": n_gap,
        "session_dates": session_dates,
        "caveats": caveats,
    }


def _session_calendar(*point_maps: Mapping[str, float]) -> list[str]:
    days: set[str] = set()
    for points in point_maps:
        days.update(points)
    return sorted(days)


def _previous_session_map(session_dates: Sequence[str]) -> dict[str, str]:
    prev: dict[str, str] = {}
    for idx, day in enumerate(session_dates):
        if idx == 0:
            continue
        prev[day] = session_dates[idx - 1]
    return prev


def _session_moves(
    points: Mapping[str, float],
    value_kind: str,
    return_unit: str,
    *,
    series_kind: str,
    session_dates: Sequence[str],
    frequency: str,
) -> tuple[dict[str, float], int]:
    if value_kind in (VALUE_RETURN, VALUE_CHANGE):
        scale = 100.0 if value_kind == VALUE_RETURN and return_unit == "decimal" else 1.0
        if value_kind == VALUE_CHANGE:
            scale = 1.0
        moves: dict[str, float] = {day: float(points[day]) * scale for day in points}
        return moves, 0

    moves = {}
    gaps = 0
    prev_session = _previous_session_map(session_dates)
    for day in session_dates:
        prev = prev_session.get(day)
        if prev is None:
            continue
        if day not in points or prev not in points:
            if day in points or prev in points:
                gaps += 1
            continue
        cur = points[day]
        prior = points[prev]
        if series_kind == KIND_YIELD or value_kind == VALUE_LEVEL:
            if not (_is_finite(prior) and _is_finite(cur)):
                continue
            moves[day] = float(cur) - float(prior)
        else:
            if not (_is_finite(prior) and _is_finite(cur)) or float(prior) == 0.0:
                continue
            moves[day] = (float(cur) / float(prior) - 1.0) * 100.0
        if _calendar_gap(prev, day, frequency=frequency):
            gaps += 1
    return moves, gaps


def _normalize_series(
    raw: Mapping[str, Any] | None,
    *,
    role: str,
    study_frequency: str,
    as_of: date | None,
) -> dict[str, Any]:
    provenance: dict[str, Any] = {
        "id": None,
        "role": role,
        "source": None,
        "series_kind": KIND_UNKNOWN,
        "price_basis": BASIS_UNKNOWN,
        "value_kind": None,
        "frequency": None,
        "proxy_for": None,
        "not_equivalent_to": None,
    }
    empty = {
        "status": STATUS_UNKNOWN,
        "reason": "missing_series",
        "points": {},
        "value_kind": VALUE_CLOSE,
        "return_unit": "decimal",
        "future_excluded": 0,
        "dropped_nonfinite": 0,
        "provenance": provenance,
    }
    if not isinstance(raw, Mapping):
        return empty

    series_id = str(raw.get("id") or raw.get("symbol") or "").strip() or None
    provenance["id"] = series_id
    provenance["source"] = _text(raw.get("source")) or None
    kind = str(raw.get("series_kind") or "").strip().lower() or KIND_UNKNOWN
    if kind not in ALLOWED_SERIES_KINDS:
        kind = KIND_UNKNOWN
    provenance["series_kind"] = kind
    basis = str(raw.get("price_basis") or "").strip().lower() or BASIS_UNKNOWN
    provenance["price_basis"] = basis
    provenance["proxy_for"] = _text(raw.get("proxy_for")) or None
    provenance["not_equivalent_to"] = _text(raw.get("not_equivalent_to")) or None
    value_kind = str(raw.get("value_kind") or VALUE_CLOSE).strip().lower()
    if value_kind not in ALLOWED_VALUE_KINDS:
        return {
            **empty,
            "status": STATUS_INVALID,
            "reason": "invalid_value_kind",
            "provenance": provenance,
        }
    provenance["value_kind"] = value_kind
    declared_freq = str(raw.get("frequency") or FREQ_DAILY).strip().lower()
    provenance["frequency"] = declared_freq
    return_unit = str(raw.get("return_unit") or "decimal").strip().lower()
    if return_unit not in ("decimal", "percent"):
        return {
            **empty,
            "status": STATUS_INVALID,
            "reason": "invalid_return_unit",
            "provenance": provenance,
        }

    dates_raw = raw.get("dates")
    values_raw = raw.get("values")
    if dates_raw is None or values_raw is None:
        empty["provenance"] = provenance
        empty["reason"] = "missing_dates_or_values"
        return empty
    try:
        dates_list = list(dates_raw)
        values_list = list(values_raw)
    except TypeError:
        return {**empty, "status": STATUS_INVALID, "reason": "dates_or_values_not_sequences", "provenance": provenance}
    if len(dates_list) != len(values_list):
        return {**empty, "status": STATUS_INVALID, "reason": "dates_values_length_mismatch", "provenance": provenance}
    if not dates_list:
        empty["provenance"] = provenance
        empty["reason"] = "empty_series"
        empty["value_kind"] = value_kind
        return empty

    points: dict[str, float] = {}
    dropped_nonfinite = 0
    future_excluded = 0
    parsed_dates: list[date] = []
    for stamp in dates_list:
        parsed = _parse_date(stamp)
        if parsed is None:
            return {**empty, "status": STATUS_INVALID, "reason": "unparseable_date", "provenance": provenance}
        parsed_dates.append(parsed)
    if len(parsed_dates) != len(set(parsed_dates)):
        return {**empty, "status": STATUS_INVALID, "reason": "duplicate_dates", "provenance": provenance}

    for parsed, raw_value in zip(parsed_dates, values_list, strict=True):
        if as_of is not None and parsed > as_of:
            future_excluded += 1
            continue
        number = _as_float(raw_value)
        if number is None:
            dropped_nonfinite += 1
            continue
        points[parsed.isoformat()] = number

    if declared_freq not in ALLOWED_FREQUENCIES:
        return {**empty, "status": STATUS_INVALID, "reason": "invalid_series_frequency", "provenance": provenance}

    partial_week_excluded = 0
    if study_frequency == FREQ_WEEKLY and declared_freq == FREQ_DAILY:
        points = _weekly_resample(points, value_kind=value_kind, return_unit=return_unit)
        provenance["frequency"] = FREQ_WEEKLY
        provenance["resampled_from"] = FREQ_DAILY
    elif study_frequency != declared_freq:
        return {
            **empty,
            "status": STATUS_INVALID,
            "reason": "frequency_mismatch",
            "provenance": provenance,
        }
    if study_frequency == FREQ_WEEKLY:
        points, partial_week_excluded = _exclude_incomplete_trailing_week(points, as_of=as_of)
        if partial_week_excluded:
            provenance["partial_week_excluded"] = True

    status = STATUS_OK if points else STATUS_UNKNOWN
    reason = None if points else "no_usable_points"
    return {
        "status": status,
        "reason": reason,
        "points": points,
        "value_kind": value_kind,
        "return_unit": return_unit,
        "future_excluded": future_excluded,
        "dropped_nonfinite": dropped_nonfinite,
        "partial_week_excluded": partial_week_excluded,
        "provenance": provenance,
    }


def _weekly_resample(points: dict[str, float], *, value_kind: str, return_unit: str) -> dict[str, float]:
    buckets: dict[tuple[int, int], list[tuple[str, float]]] = {}
    for day, value in points.items():
        parsed = date.fromisoformat(day)
        key = parsed.isocalendar()[:2]
        buckets.setdefault(key, []).append((day, float(value)))
    out: dict[str, float] = {}
    for rows in buckets.values():
        rows.sort(key=lambda item: item[0])
        last_day = rows[-1][0]
        if value_kind == VALUE_RETURN:
            out[last_day] = _compound_returns([item[1] for item in rows], return_unit=return_unit)
        elif value_kind == VALUE_CHANGE:
            out[last_day] = float(sum(item[1] for item in rows))
        else:
            out[last_day] = rows[-1][1]
    return out


def _compound_returns(values: Sequence[float], *, return_unit: str) -> float:
    growth = 1.0
    if return_unit == "percent":
        for value in values:
            growth *= 1.0 + float(value) / 100.0
        return (growth - 1.0) * 100.0
    for value in values:
        growth *= 1.0 + float(value)
    return growth - 1.0


def _exclude_incomplete_trailing_week(
    points: dict[str, float],
    *,
    as_of: date | None,
) -> tuple[dict[str, float], int]:
    if not points:
        return points, 0
    last_day = date.fromisoformat(max(points))
    if _iso_week_complete(last_day, as_of=as_of):
        return points, 0
    last_key = last_day.isocalendar()[:2]
    kept = {day: value for day, value in points.items() if date.fromisoformat(day).isocalendar()[:2] != last_key}
    return kept, 1


def _iso_week_complete(last_day: date, *, as_of: date | None) -> bool:
    if last_day.weekday() == 4:
        return True
    friday = last_day + timedelta(days=(4 - last_day.weekday()) % 7)
    return as_of is not None and as_of >= friday


def _market_controlled_fit(y: np.ndarray, m: np.ndarray, d: np.ndarray, *, hac_lags: int) -> dict[str, Any]:
    fit = _ols_fit(y, _design(m, d), hac_lags=hac_lags)
    if fit["status"] != STATUS_OK:
        return fit
    market_only = _ols_fit(y, _design(m), hac_lags=hac_lags)
    partial = None
    if market_only["status"] == STATUS_OK:
        sse_m = float(market_only["sse"])
        sse_f = float(fit["sse"])
        if sse_m > 0:
            partial = 1.0 - (sse_f / sse_m)
    beta = fit["beta"]
    se = fit["se"]
    df = max(int(y.shape[0]) - 3, 1)
    tcrit = _t_crit_975(df)
    driver_beta = float(beta[2])
    driver_se = float(se[2]) if se is not None else float("nan")
    if not math.isfinite(driver_se):
        ci = (float("nan"), float("nan"))
    else:
        ci = (driver_beta - tcrit * driver_se, driver_beta + tcrit * driver_se)
    return {
        "status": STATUS_OK,
        "reason": None,
        "driver_beta": driver_beta,
        "market_beta": float(beta[1]),
        "driver_ci": ci,
        "partial_r2": partial,
        "sse": fit["sse"],
        "n": int(y.shape[0]),
    }


def _ols_fit(y: np.ndarray, x: np.ndarray, *, hac_lags: int) -> dict[str, Any]:
    n, k = x.shape
    if n <= k or n < 4:
        return {"status": STATUS_INSUFFICIENT, "reason": "ols_sample_too_small"}
    if not (np.isfinite(y).all() and np.isfinite(x).all()):
        return {"status": STATUS_INVALID, "reason": "nonfinite_design"}
    try:
        beta, _, rank, _ = np.linalg.lstsq(x, y, rcond=None)
    except np.linalg.LinAlgError:
        return {"status": STATUS_UNKNOWN, "reason": "ols_failed"}
    if int(rank) < k:
        return {"status": STATUS_UNKNOWN, "reason": "rank_deficient"}
    resid = y - x @ beta
    sse = float(resid @ resid)
    xtx = x.T @ x
    try:
        xtx_inv = np.linalg.inv(xtx)
    except np.linalg.LinAlgError:
        return {"status": STATUS_UNKNOWN, "reason": "xtx_singular"}
    cov = _newey_west_cov(x, resid, xtx_inv, lags=hac_lags)
    se = np.sqrt(np.clip(np.diag(cov), 0.0, None))
    return {"status": STATUS_OK, "reason": None, "beta": beta, "se": se, "sse": sse, "resid": resid, "cov": cov}


def _newey_west_cov(x: np.ndarray, resid: np.ndarray, xtx_inv: np.ndarray, *, lags: int) -> np.ndarray:
    n, k = x.shape
    lags = max(0, min(int(lags), n - 1))
    scores = x * resid[:, None]
    meat = scores.T @ scores
    for lag in range(1, lags + 1):
        weight = 1.0 - lag / (lags + 1.0)
        gamma = scores[lag:].T @ scores[:-lag]
        meat += weight * (gamma + gamma.T)
    return xtx_inv @ meat @ xtx_inv


def _design(*cols: np.ndarray) -> np.ndarray:
    n = cols[0].shape[0]
    pieces = [np.ones(n, dtype=float)]
    for col in cols:
        pieces.append(np.asarray(col, dtype=float))
    return np.column_stack(pieces)


def _predict(*, full_beta: np.ndarray, cols: tuple[np.ndarray, ...]) -> np.ndarray:
    x = _design(*cols)
    return x @ full_beta


def _rmse(y: np.ndarray, yhat: np.ndarray) -> float | None:
    if y.shape[0] == 0:
        return None
    err = y - yhat
    value = float(np.sqrt(np.mean(err * err)))
    return value if math.isfinite(value) else None


def _default_hac_lags(n: int) -> int:
    if n <= 1:
        return 0
    lags = int(math.floor(4.0 * ((n / 100.0) ** (2.0 / 9.0))))
    return max(1, lags)


def _t_crit_975(df: int) -> float:
    try:
        from scipy.stats import t as student_t

        value = float(student_t.ppf(0.975, max(int(df), 1)))
        if math.isfinite(value) and value > 0:
            return value
    except Exception:
        LOG.warning("Student-t critical value unavailable; using 1.96")
    return 1.96


def _train_count(n: int, holdout_fraction: float) -> int:
    n_test = int(math.floor(n * float(holdout_fraction)))
    n_test = max(n_test, 1) if n > 1 else 0
    n_train = n - n_test
    return max(n_train, 0)


def _calendar_gap(prev: str, cur: str, *, frequency: str) -> bool:
    try:
        delta = (date.fromisoformat(cur) - date.fromisoformat(prev)).days
    except ValueError:
        return True
    limit = 10 if frequency == FREQ_WEEKLY else 4
    return delta > limit


def _parse_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        if DATE_ONLY_RE.match(text):
            return date.fromisoformat(text)
        if ISO_DATETIME_RE.match(text):
            return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        return None
    return None


def _as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _is_finite(value: Any) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _finite(value: Any, digits: int = 8) -> float | None:
    number = _as_float(value)
    if number is None:
        return None
    return round(number, digits)


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _safe_ticker(symbol: str) -> str | None:
    ticker = str(symbol or "").strip().upper()
    if not ticker or not TICKER_RE.match(ticker):
        return None
    if any(token in ticker for token in ("/", "\\", "..")):
        return None
    return ticker


def _operator_compact_dir(
    *,
    compact_dir: Path | None,
    data_scope: Mapping[str, Any] | None,
) -> Path | None:
    if compact_dir is not None:
        return Path(compact_dir)
    if isinstance(data_scope, Mapping) and data_scope.get("compact_dir"):
        return Path(str(data_scope.get("compact_dir")))
    return None


def _compact_path(symbol: str, *, cache: Path) -> Path | None:
    ticker = _safe_ticker(symbol)
    if ticker is None:
        return None
    try:
        root = Path(cache).resolve()
    except OSError:
        return None
    for folder_name in ("eod_extra", "eod"):
        path = Path(cache) / folder_name / ("%s.parquet" % ticker)
        if not path.is_file():
            continue
        try:
            resolved = path.resolve()
            resolved.relative_to(root)
        except (OSError, ValueError):
            LOG.warning("Rejected compact path outside injected cache for %s", ticker)
            continue
        return resolved
    return None


def _source_block(
    stock: Mapping[str, Any] | None,
    market: Mapping[str, Any] | None,
    drivers: Sequence[Mapping[str, Any]] | None,
    *,
    hac_lags: int | None,
) -> dict[str, Any]:
    def _prov(item: Mapping[str, Any] | None, role: str) -> dict[str, Any]:
        if not isinstance(item, Mapping):
            return {"id": None, "role": role, "source": None, "series_kind": KIND_UNKNOWN}
        return {
            "id": item.get("id") or item.get("symbol"),
            "role": role,
            "source": item.get("source"),
            "series_kind": item.get("series_kind") or KIND_UNKNOWN,
            "price_basis": item.get("price_basis") or BASIS_UNKNOWN,
            "frequency": item.get("frequency"),
        }

    return {
        "engine": ENGINE_ID,
        "uncertainty": "newey_west_hac",
        "hac_lags_override": hac_lags,
        "stock": _prov(stock, "stock"),
        "market": _prov(market, "market"),
        "drivers": [_prov(item, "driver") for item in list(drivers or [])],
    }


def _empty_period(as_of: str | date | None) -> dict[str, Any]:
    return {
        "as_of": as_of,
        "start": None,
        "end": None,
        "n_matched": None,
        "alignment": "inner_join_no_fill",
        "holdout_fraction": DEFAULT_HOLDOUT_FRACTION,
    }


def _empty_holdout() -> dict[str, Any]:
    return {
        "status": STATUS_UNKNOWN,
        "reason": None,
        "baseline": "market_lag_only",
        "model": "market_lag_plus_driver_lag",
        "fit": "training_only",
        "n_lagged": 0,
        "n_train": 0,
        "n_test": 0,
        "train_start": None,
        "train_end": None,
        "test_start": None,
        "test_end": None,
        "rmse_baseline": None,
        "rmse_lagged_driver": None,
        "rmse_delta": None,
        "error_reduction": None,
        "baseline_beta_market_lag": None,
        "model_beta_market_lag": None,
        "model_beta_driver_lag": None,
    }


def _accumulate_period(period: dict[str, Any], exposure: Mapping[str, Any]) -> None:
    start = exposure.get("sample_start")
    end = exposure.get("sample_end")
    n = exposure.get("n")
    if start and (period.get("start") is None or str(start) < str(period["start"])):
        period["start"] = start
    if end and (period.get("end") is None or str(end) > str(period["end"])):
        period["end"] = end
    if isinstance(n, int):
        prev = period.get("n_matched")
        period["n_matched"] = n if prev is None else min(int(prev), n)
    if period.get("as_of") is None:
        period["as_of"] = end


def _envelope(
    *,
    status: str,
    frequency: str | None,
    source: dict[str, Any],
    period: dict[str, Any],
    exposures: list[dict[str, Any]],
    caveats: list[str],
    reason: str | None,
) -> dict[str, Any]:
    return {
        "status": status,
        "frequency": frequency,
        "source": source,
        "period": period,
        "exposures": exposures,
        "caveats": caveats,
        "reason": reason,
        "engine": ENGINE_ID,
    }
