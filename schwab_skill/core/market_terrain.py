"""Measured market-terrain payload from cached daily bars.

This is an original research adapter. It is not a copy of any illustrative
sandbox topography. Rows are sector and theme ETFs, not entire sectors,
subsectors, or a complete universe. Display altitude is a fixed scale of
absolute relative percentage-point moves versus SPY. It is not causal
importance, not alpha, and not a trade recommendation.

Reads only the injected driver-study source adapter. Never fetches, never
opens a broker session, and never defaults to operator disk. Tenant callers
fail closed until a data scope is injected. Compact ``close`` is split-
adjusted price, not certified total return. Missing sessions stay missing.
"""

from __future__ import annotations

import json
import logging
import math
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any

from core.driver_study_sources import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    SECTOR_ETF_TICKERS,
    SERIES_META,
    THEME_PROXY_TICKERS,
    load_driver_study_daily_bars_batch,
    parse_iso_as_of,
)

LOG = logging.getLogger(__name__)

SCHEMA_ID = "market_terrain_v1"
ENGINE_ID = "market_terrain_v1"
ALLOWED_AUDIENCES = (AUDIENCE_TENANT, AUDIENCE_OPERATOR)
ALLOWED_HORIZONS = (1, 5, 20)

STATUS_OK = "ok"
STATUS_PARTIAL = "partial"
STATUS_UNAVAILABLE = "unavailable"
STATUS_INVALID = "invalid"
STATUS_REJECTED = "rejected"

VIEW_TRADING_DAY = "trading_day"
VIEW_LONG = "long_view"

MARKET_TICKER = "SPY"
VIX_TICKER = "VIX"
MACRO_UNAVAILABLE_TICKERS: tuple[str, ...] = ("USO", "GLD", "TLT", "HYG", "UUP")
MACRO_UNAVAILABLE_REASONS: dict[str, str] = {
    "USO": "uso_missing_not_wti_spot",
    "GLD": "gld_missing_not_gold_spot",
    "TLT": "tlt_missing_not_treasury_yield",
    "HYG": "hyg_missing_not_credit_spread",
    "UUP": "uup_missing_not_dollar_index",
}

# Fixed display half-range in percentage points. Not fitted to the day's max.
DISPLAY_SCALE_PP: dict[int, float] = {1: 2.0, 5: 5.0, 20: 10.0}

MAX_CACHE_ENTRIES = 8
MAX_GAP_SAMPLE = 8
MAX_LEADERS = 3
FLAT_EPS = 0.0

# Stable identity colors. These are labels, not performance or importance.
SECTOR_COLORS: dict[str, str] = {
    "XLB": "#8a6a3b",
    "XLC": "#3d5a80",
    "XLE": "#9c4a2d",
    "XLF": "#2f5d50",
    "XLI": "#4f5d75",
    "XLK": "#3a4f7a",
    "XLP": "#5c6b4a",
    "XLRE": "#6b4f6a",
    "XLU": "#3f6d78",
    "XLV": "#3d6b5a",
    "XLY": "#7a4e3a",
}
THEME_COLORS: dict[str, str] = {
    "SMH": "#3a4f7a",
    "SOXX": "#44557f",
    "XBI": "#3d6b5a",
    "CIBR": "#4a5568",
    "HACK": "#4a5568",
    "ITA": "#4f5d75",
    "QTUM": "#3a4f7a",
}

SECTOR_SHORT_LABELS: dict[str, str] = {
    "XLB": "Materials SPDR ETF",
    "XLC": "Communication Services SPDR ETF",
    "XLE": "Energy SPDR ETF",
    "XLF": "Financials SPDR ETF",
    "XLI": "Industrials SPDR ETF",
    "XLK": "Technology SPDR ETF",
    "XLP": "Consumer Staples SPDR ETF",
    "XLRE": "Real Estate SPDR ETF",
    "XLU": "Utilities SPDR ETF",
    "XLV": "Health Care SPDR ETF",
    "XLY": "Consumer Discretionary SPDR ETF",
}

GLOBAL_CAVEATS: tuple[str, ...] = (
    "Cached daily bars only. No network, live API, Schwab, or portfolio read.",
    "Each row is an ETF proxy. It is not the entire sector or subsector and not a complete universe.",
    "Returns use matched SPY sessions only. Missing sessions are not spliced or forward-filled.",
    "Relative moves are percentage points versus the matched SPY return. They are not causal importance.",
    "Display scale is fixed by horizon. It is not fitted to the day's maximum move.",
    "Compact close is split-adjusted price. It is not certified dividend total return.",
    "Macro context is limited to available VIX and the SPY reference. Missing macro series stay missing.",
    "Hypothetical scenario output is a user-specified calculation. It is not a forecast, probability, or trade recommendation.",
    "Same-day bars dated on as_of are included when present. Session-close completeness is not certified.",
)

_SERIES_CACHE: dict[tuple[Any, ...], dict[str, Any]] = {}


def market_terrain_contract() -> dict[str, Any]:
    """Pure JSON contract for a later isolated route and panel host."""
    return {
        "schema_id": SCHEMA_ID,
        "engine": ENGINE_ID,
        "module": "core.market_terrain",
        "functions": {
            "build_market_terrain_payload": {
                "args": ["as_of", "data_scope"],
                "kwargs": ["audience", "horizon", "selected", "include_themes"],
                "returns": "JSON measured terrain payload",
            },
            "apply_market_terrain_scenario": {
                "kwargs": ["market_shock_pct", "residual_shocks", "tickers"],
                "returns": "JSON hypothetical calculation, separate from measured data",
            },
            "market_terrain_contract": {"returns": "This contract"},
        },
        "audience_default": AUDIENCE_TENANT,
        "fail_closed_without_scope": True,
        "horizons": list(ALLOWED_HORIZONS),
        "sector_etfs": list(SECTOR_ETF_TICKERS),
        "theme_etfs": list(THEME_PROXY_TICKERS),
        "market": MARKET_TICKER,
        "macro_available_if_cached": [VIX_TICKER, MARKET_TICKER],
        "macro_unavailable": list(MACRO_UNAVAILABLE_TICKERS),
        "display_scale_pp": dict(DISPLAY_SCALE_PP),
        "network": False,
        "live_api": False,
        "forecast": False,
        "alpha_claim": False,
        "trade_recommendation": False,
        "promotion": False,
        "complete_universe": False,
        "causal_importance": False,
    }


def build_market_terrain_payload(
    as_of: str | date | datetime,
    data_scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
    horizon: int = 1,
    *,
    selected: str | None = None,
    include_themes: bool = True,
) -> dict[str, Any]:
    """Build a measured terrain payload from injected cached bars.

    Default ``audience`` is tenant and fail-closes without reading disk.
    ``horizon`` is matched SPY sessions: 1, 5, or 20.
    """
    role = _audience(audience)
    cutoff = parse_iso_as_of(as_of)
    envelope = _envelope(audience=role, as_of=cutoff if cutoff is not None else as_of, horizon=horizon)
    if role not in ALLOWED_AUDIENCES:
        return _closed_payload(envelope, status=STATUS_INVALID, reason="invalid_audience")
    if cutoff is None:
        return _closed_payload(
            envelope,
            status=STATUS_INVALID,
            reason="invalid_as_of",
            authorized=role == AUDIENCE_OPERATOR or _scope_present(data_scope),
        )
    horizon_n = _parse_horizon(horizon)
    if horizon_n is None:
        return {
            **_closed_payload(
                {**envelope, "as_of": cutoff.isoformat()},
                status=STATUS_INVALID,
                reason="invalid_horizon",
                authorized=_scope_present(data_scope) or role == AUDIENCE_OPERATOR,
            ),
            "horizon": horizon,
        }
    envelope = _envelope(audience=role, as_of=cutoff, horizon=horizon_n)
    gate = _scope_gate(data_scope=data_scope, audience=role)
    if gate is not None:
        return _closed_payload(envelope, status=STATUS_UNAVAILABLE, reason=gate["reason"])

    selected_symbol = _normalize_ticker(selected) if selected else None
    if selected and not selected_symbol:
        selected_symbol = None

    tickers = _requested_tickers(include_themes=include_themes)
    loaded = _load_series(
        tickers,
        as_of=cutoff,
        data_scope=data_scope,
        audience=role,
    )
    spy = loaded.get(MARKET_TICKER) or {}
    window = _matched_window(spy, horizon=horizon_n)
    market_row = _measure_row(
        MARKET_TICKER,
        spy,
        spy=spy,
        window=window,
        horizon=horizon_n,
        role="market",
    )
    sector_rows = [
        _measure_row(
            ticker,
            loaded.get(ticker) or {},
            spy=spy,
            window=window,
            horizon=horizon_n,
            role="sector_etf",
        )
        for ticker in SECTOR_ETF_TICKERS
    ]
    theme_rows: list[dict[str, Any]] = []
    if include_themes:
        theme_rows = [
            _measure_row(
                ticker,
                loaded.get(ticker) or {},
                spy=spy,
                window=window,
                horizon=horizon_n,
                role="theme_etf",
            )
            for ticker in THEME_PROXY_TICKERS
        ]
    measured_rows = [row for row in sector_rows if row.get("vs_spy_pp") is not None]
    breadth = _breadth(sector_rows)
    theme_breadth = _breadth(theme_rows) if include_themes else None
    dispersion = _dispersion(sector_rows)
    leaders, laggards = _leaders_laggards(measured_rows)
    selected_detail = _selected_detail(
        selected_symbol,
        sector_rows=sector_rows,
        theme_rows=theme_rows,
        market_row=market_row,
        include_themes=include_themes,
    )
    macro = _macro_context(
        spy=spy,
        vix=loaded.get(VIX_TICKER) or {},
        macros={ticker: loaded.get(ticker) or {} for ticker in MACRO_UNAVAILABLE_TICKERS},
        window=window,
        horizon=horizon_n,
        market_row=market_row,
    )
    measured_n = sum(1 for row in sector_rows if row.get("return_pct") is not None)
    status = (
        STATUS_OK
        if measured_n == len(SECTOR_ETF_TICKERS) and market_row.get("return_pct") is not None
        else (STATUS_PARTIAL if measured_n or market_row.get("return_pct") is not None else STATUS_UNAVAILABLE)
    )
    reason = None
    if market_row.get("return_pct") is None:
        reason = window.get("reason") or market_row.get("reason") or "spy_window_unavailable"
        if measured_n == 0:
            status = STATUS_UNAVAILABLE
    payload = {
        **envelope,
        "status": status,
        "reason": reason,
        "authorized": True,
        "authorization": "injected_scope",
        "kind": "measured",
        "measured": True,
        "hypothetical": False,
        "forecast": False,
        "probability": None,
        "alpha_claim": False,
        "trade_recommendation": False,
        "promotion": False,
        "complete_universe": False,
        "etf_proxy": True,
        "subsector_coverage": False,
        "causal_importance": False,
        "price_field": "close",
        "price_basis": "split_adjusted_close",
        "price_only": True,
        "view": VIEW_TRADING_DAY if horizon_n == 1 else VIEW_LONG,
        "horizon_sessions": horizon_n,
        "window": {
            "start": window.get("start"),
            "end": window.get("end"),
            "dates": list(window.get("dates") or []),
            "n_dates": window.get("n_dates"),
            "required_dates": horizon_n + 1,
            "spy_sessions_available": window.get("spy_sessions_available"),
            "reason": window.get("reason"),
        },
        "display": {
            "unit": "relative_pp_vs_spy",
            "scale_pp": DISPLAY_SCALE_PP[horizon_n],
            "fitted_to_sample": False,
            "altitude_is_importance": False,
            "note": (
                "Display altitude uses the absolute matched relative percentage-point "
                "move versus SPY on a fixed horizon scale. It is not causal importance."
            ),
        },
        "taxonomy": _taxonomy(include_themes=include_themes),
        "market": market_row,
        "sectors": sector_rows,
        "themes": theme_rows,
        "breadth": breadth,
        "theme_breadth": theme_breadth,
        "dispersion": dispersion,
        "leaders": leaders,
        "laggards": laggards,
        "selected": selected_detail,
        "macro": macro,
        "scenario": None,
        "counts": {
            "sector_etfs": len(SECTOR_ETF_TICKERS),
            "sector_measured": measured_n,
            "sector_unknown": len(SECTOR_ETF_TICKERS) - measured_n,
            "theme_etfs": len(theme_rows),
            "theme_measured": sum(1 for row in theme_rows if row.get("return_pct") is not None),
        },
        "caveats": list(GLOBAL_CAVEATS),
        "abspath_omitted": True,
    }
    return _sanitize_payload(payload, data_scope=data_scope)


def apply_market_terrain_scenario(
    *,
    market_shock_pct: Any,
    residual_shocks: Mapping[str, Any] | None = None,
    tickers: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Pure hypothetical calculation from user-specified shocks.

    ``market_shock_pct`` is a market percent move. Each residual is a
    percentage-point add-on versus that market move. Missing residuals stay
    unknown. This is not a forecast, probability, or trade recommendation.
    """
    market = _finite(market_shock_pct)
    if market is None:
        return {
            "schema_id": SCHEMA_ID,
            "kind": "hypothetical",
            "measured": False,
            "hypothetical": True,
            "forecast": False,
            "probability": None,
            "alpha_claim": False,
            "trade_recommendation": False,
            "status": STATUS_INVALID,
            "reason": "invalid_market_shock",
            "market_shock_pct": None,
            "rows": [],
            "caveats": list(GLOBAL_CAVEATS),
        }
    requested = [_normalize_ticker(item) for item in (tickers or list(SECTOR_ETF_TICKERS))]
    requested = [item for item in requested if item]
    allowed = set(SECTOR_ETF_TICKERS) | set(THEME_PROXY_TICKERS)
    residuals = residual_shocks if isinstance(residual_shocks, Mapping) else {}
    rows: list[dict[str, Any]] = []
    unknown_tickers: list[str] = []
    rejected: list[str] = []
    for ticker in requested:
        if ticker not in allowed:
            rejected.append(ticker)
            rows.append(
                {
                    "ticker": ticker,
                    "status": STATUS_REJECTED,
                    "reason": "ticker_not_allowlisted",
                    "residual_pp": None,
                    "hypothetical_return_pct": None,
                    "hypothetical_vs_market_pp": None,
                }
            )
            continue
        raw_residual = residuals.get(ticker)
        if raw_residual is None and ticker.lower() in residuals:
            raw_residual = residuals.get(ticker.lower())
        residual = _finite(raw_residual) if raw_residual is not None else None
        if residual is None:
            unknown_tickers.append(ticker)
            rows.append(
                {
                    "ticker": ticker,
                    "status": STATUS_UNAVAILABLE,
                    "reason": "residual_unspecified",
                    "residual_pp": None,
                    "hypothetical_return_pct": None,
                    "hypothetical_vs_market_pp": None,
                    "label": _row_label(ticker),
                    "not_entire_sector": True,
                }
            )
            continue
        hypo_return = market + residual
        rows.append(
            {
                "ticker": ticker,
                "status": STATUS_OK,
                "reason": None,
                "residual_pp": residual,
                "hypothetical_return_pct": hypo_return,
                "hypothetical_vs_market_pp": residual,
                "label": _row_label(ticker),
                "not_entire_sector": True,
                "kind": "hypothetical",
            }
        )
    status = STATUS_OK
    reason = None
    if rejected and unknown_tickers:
        status = STATUS_PARTIAL
        reason = "rejected_and_unspecified_residuals"
    elif rejected:
        status = STATUS_PARTIAL
        reason = "ticker_not_allowlisted"
    elif unknown_tickers:
        status = STATUS_PARTIAL
        reason = "residual_unspecified"
    return {
        "schema_id": SCHEMA_ID,
        "kind": "hypothetical",
        "measured": False,
        "hypothetical": True,
        "forecast": False,
        "probability": None,
        "alpha_claim": False,
        "trade_recommendation": False,
        "status": status,
        "reason": reason,
        "market_shock_pct": market,
        "unit_market": "percent",
        "unit_residual": "percentage_points",
        "formula": "hypothetical_return_pct = market_shock_pct + residual_pp",
        "rows": rows,
        "unknown_tickers": unknown_tickers,
        "rejected_tickers": rejected,
        "caveats": list(GLOBAL_CAVEATS)
        + [
            "Scenario rows are a user-specified arithmetic calculation. They are not measured returns.",
            "Unspecified residuals stay unknown. They are not filled with zero.",
        ],
    }


def _requested_tickers(*, include_themes: bool) -> list[str]:
    tickers = [MARKET_TICKER, *SECTOR_ETF_TICKERS, VIX_TICKER, *MACRO_UNAVAILABLE_TICKERS]
    if include_themes:
        tickers.extend(THEME_PROXY_TICKERS)
    return list(dict.fromkeys(tickers))


def _load_series(
    tickers: Sequence[str],
    *,
    as_of: date,
    data_scope: Mapping[str, Any] | None,
    audience: str,
) -> dict[str, Any]:
    compact = ""
    if isinstance(data_scope, Mapping) and data_scope.get("compact_dir") is not None:
        compact = str(data_scope.get("compact_dir"))
    cache_key = (compact, as_of.isoformat(), tuple(tickers), audience)
    cached = _SERIES_CACHE.get(cache_key)
    if cached is not None:
        return cached
    batch = load_driver_study_daily_bars_batch(
        list(tickers),
        as_of=as_of.isoformat(),
        data_scope=data_scope,
        audience=audience,
        price_field="close",
    )
    series: Any = batch.get("series") if isinstance(batch.get("series"), Mapping) else {}
    loaded = {str(key): dict(value) if isinstance(value, Mapping) else {} for key, value in series.items()}
    if len(_SERIES_CACHE) >= MAX_CACHE_ENTRIES:
        oldest = next(iter(_SERIES_CACHE))
        _SERIES_CACHE.pop(oldest, None)
    _SERIES_CACHE[cache_key] = loaded
    return loaded


def _matched_window(spy: Mapping[str, Any], *, horizon: int) -> dict[str, Any]:
    dates = [str(item) for item in list(spy.get("dates") or [])]
    required = horizon + 1
    payload: dict[str, Any] = {
        "dates": [],
        "start": None,
        "end": None,
        "n_dates": 0,
        "required_dates": required,
        "spy_sessions_available": len(dates),
        "reason": None,
    }
    if spy.get("status") != STATUS_OK or not dates:
        payload["reason"] = spy.get("reason") or "spy_unavailable"
        return payload
    if len(dates) < required:
        payload["reason"] = "incomplete_spy_history"
        payload["n_dates"] = len(dates)
        return payload
    window = dates[-required:]
    payload.update(
        {
            "dates": window,
            "start": window[0],
            "end": window[-1],
            "n_dates": len(window),
            "reason": None,
        }
    )
    return payload


def _measure_row(
    ticker: str,
    series: Mapping[str, Any],
    *,
    spy: Mapping[str, Any],
    window: Mapping[str, Any],
    horizon: int,
    role: str,
) -> dict[str, Any]:
    meta = _taxonomy_row(ticker, role=role)
    base = {
        **meta,
        "status": STATUS_UNAVAILABLE,
        "reason": None,
        "return_pct": None,
        "spy_return_pct": None,
        "vs_spy_pp": None,
        "start_close": None,
        "end_close": None,
        "spy_start_close": None,
        "spy_end_close": None,
        "n_matched_dates": 0,
        "required_dates": horizon + 1,
        "window_start": window.get("start"),
        "window_end": window.get("end"),
        "as_of_bar": series.get("end"),
        "price_field": "close",
        "price_basis": (series.get("quality") or {}).get("price_basis")
        if isinstance(series.get("quality"), Mapping)
        else series.get("price_basis") or "split_adjusted_close",
        "price_only": True,
        "forward_fill": False,
        "spliced": False,
        "gaps": {
            "missing_window_dates": [],
            "missing_window_count": 0,
            "source_reason": series.get("reason"),
        },
        "display_altitude": None,
        "exceeds_display_scale": None,
        "provenance": _safe_provenance(series),
    }
    quality = series.get("quality") if isinstance(series.get("quality"), Mapping) else {}
    if quality:
        base["price_only"] = bool(quality.get("price_only", True))
        base["price_basis"] = quality.get("price_basis") or base["price_basis"]
    if series.get("status") != STATUS_OK:
        base["reason"] = series.get("reason") or "series_unavailable"
        if ticker in MACRO_UNAVAILABLE_REASONS and not series:
            base["reason"] = MACRO_UNAVAILABLE_REASONS[ticker]
        return base
    window_dates = [str(item) for item in list(window.get("dates") or [])]
    if window.get("reason") or len(window_dates) != horizon + 1:
        base["reason"] = window.get("reason") or "matched_window_unavailable"
        return base
    close_by_date = _close_map(series)
    spy_closes = _close_map(spy)
    missing = [stamp for stamp in window_dates if stamp not in close_by_date]
    spy_missing = [stamp for stamp in window_dates if stamp not in spy_closes]
    base["gaps"]["missing_window_dates"] = missing[:MAX_GAP_SAMPLE]
    base["gaps"]["missing_window_count"] = len(missing)
    if spy_missing:
        base["reason"] = "spy_window_gap"
        return base
    if missing:
        base["reason"] = "missing_matched_session"
        base["n_matched_dates"] = (horizon + 1) - len(missing)
        return base
    start_close = close_by_date[window_dates[0]]
    end_close = close_by_date[window_dates[-1]]
    spy_start = spy_closes[window_dates[0]]
    spy_end = spy_closes[window_dates[-1]]
    ret = _simple_return_pct(start_close, end_close)
    spy_ret = _simple_return_pct(spy_start, spy_end)
    vs_spy = None if ret is None or spy_ret is None else ret - spy_ret
    scale = DISPLAY_SCALE_PP[horizon]
    altitude = None if vs_spy is None else abs(vs_spy) / scale
    exceeds = None if vs_spy is None else abs(vs_spy) > scale
    base.update(
        {
            "status": STATUS_OK if ret is not None else STATUS_UNAVAILABLE,
            "reason": None if ret is not None else "invalid_close",
            "return_pct": ret,
            "spy_return_pct": spy_ret,
            "vs_spy_pp": vs_spy,
            "start_close": start_close,
            "end_close": end_close,
            "spy_start_close": spy_start,
            "spy_end_close": spy_end,
            "n_matched_dates": horizon + 1,
            "display_altitude": altitude,
            "exceeds_display_scale": exceeds,
        }
    )
    return base


def _close_map(series: Mapping[str, Any]) -> dict[str, float]:
    dates = list(series.get("dates") or [])
    values = list(series.get("values") or [])
    out: dict[str, float] = {}
    for stamp, value in zip(dates, values, strict=False):
        number = _finite(value)
        if number is None or number <= 0:
            continue
        out[str(stamp)] = number
    return out


def _simple_return_pct(start: float | None, end: float | None) -> float | None:
    if start is None or end is None or start <= 0:
        return None
    value = ((end / start) - 1.0) * 100.0
    if not math.isfinite(value):
        return None
    return value


def _breadth(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    up = 0
    down = 0
    flat = 0
    unknown = 0
    for row in rows:
        ret = row.get("return_pct")
        if ret is None:
            unknown += 1
            continue
        number = _finite(ret)
        if number is None:
            unknown += 1
        elif number > FLAT_EPS:
            up += 1
        elif number < -FLAT_EPS:
            down += 1
        else:
            flat += 1
    measured = up + down + flat
    return {
        "up": up,
        "down": down,
        "flat": flat,
        "unknown": unknown,
        "measured": measured,
        "universe": len(rows),
        "basis": "simple_etf_return_pct",
        "note": "Unknown rows stay unknown. A measured zero return counts as flat, not missing.",
    }


def _dispersion(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    values = [_finite(row.get("vs_spy_pp")) for row in rows]
    measured = [item for item in values if item is not None]
    payload: dict[str, Any] = {
        "n": len(measured),
        "unknown": len(rows) - len(measured),
        "min_vs_spy_pp": None,
        "max_vs_spy_pp": None,
        "range_pp": None,
        "mean_vs_spy_pp": None,
        "stdev_vs_spy_pp": None,
        "basis": "measured_sector_etf_relative_pp",
        "note": "Dispersion uses measured sector ETF rows only. Unknown rows are excluded, not treated as zero.",
    }
    if not measured:
        return payload
    payload["min_vs_spy_pp"] = min(measured)
    payload["max_vs_spy_pp"] = max(measured)
    payload["range_pp"] = payload["max_vs_spy_pp"] - payload["min_vs_spy_pp"]
    payload["mean_vs_spy_pp"] = sum(measured) / len(measured)
    if len(measured) >= 2:
        mean = payload["mean_vs_spy_pp"]
        variance = sum((item - mean) ** 2 for item in measured) / (len(measured) - 1)
        payload["stdev_vs_spy_pp"] = math.sqrt(variance)
    else:
        payload["stdev_vs_spy_pp"] = None
    return payload


def _leaders_laggards(
    rows: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    ranked = sorted(
        [row for row in rows if row.get("vs_spy_pp") is not None],
        key=lambda row: (-float(row["vs_spy_pp"]), str(row.get("ticker") or "")),
    )
    leaders = [_rank_row(row, rank=index + 1) for index, row in enumerate(ranked[:MAX_LEADERS])]
    laggards = [
        _rank_row(row, rank=index + 1)
        for index, row in enumerate(list(reversed(ranked[-MAX_LEADERS:])) if ranked else [])
    ]
    return leaders, laggards


def _rank_row(row: Mapping[str, Any], *, rank: int) -> dict[str, Any]:
    return {
        "rank": rank,
        "ticker": row.get("ticker"),
        "label": row.get("label"),
        "return_pct": row.get("return_pct"),
        "vs_spy_pp": row.get("vs_spy_pp"),
        "n_matched_dates": row.get("n_matched_dates"),
        "not_entire_sector": True,
    }


def _selected_detail(
    selected: str | None,
    *,
    sector_rows: Sequence[Mapping[str, Any]],
    theme_rows: Sequence[Mapping[str, Any]],
    market_row: Mapping[str, Any],
    include_themes: bool,
) -> dict[str, Any] | None:
    if not selected:
        return None
    pool = {str(row.get("ticker")): dict(row) for row in sector_rows}
    if include_themes:
        pool.update({str(row.get("ticker")): dict(row) for row in theme_rows})
    pool[MARKET_TICKER] = dict(market_row)
    if selected not in pool:
        return {
            "ticker": selected,
            "status": STATUS_REJECTED,
            "reason": "ticker_not_in_terrain_taxonomy",
            "not_entire_sector": True,
        }
    row = pool[selected]
    return {
        **row,
        "detail": True,
        "note": "Selected detail uses the same matched-session window as the terrain rows.",
    }


def _macro_context(
    *,
    spy: Mapping[str, Any],
    vix: Mapping[str, Any],
    macros: Mapping[str, Mapping[str, Any]],
    window: Mapping[str, Any],
    horizon: int,
    market_row: Mapping[str, Any],
) -> dict[str, Any]:
    vix_row = _vix_context(vix, window=window, horizon=horizon)
    unavailable = []
    for ticker in MACRO_UNAVAILABLE_TICKERS:
        series = macros.get(ticker) or {}
        present = series.get("status") == STATUS_OK
        unavailable.append(
            {
                "ticker": ticker,
                "status": STATUS_OK if present else STATUS_UNAVAILABLE,
                "reason": None
                if present
                else (series.get("reason") or MACRO_UNAVAILABLE_REASONS.get(ticker) or "local_cache_missing"),
                "substituted": False,
                "proxy_used": None,
                "fetched": False,
                "return_pct": None,
                "level": None,
                "note": _macro_unavailable_note(ticker),
            }
        )
        if present:
            # Presence is reported, but this adapter still does not treat these
            # as required terrain inputs and does not relabel them as spot.
            unavailable[-1]["note"] = (
                f"{ticker} is present in the injected cache. It is not used as a "
                "spot, yield, or spread substitute in this terrain payload."
            )
    return {
        "causal_claim": False,
        "spy": {
            "ticker": MARKET_TICKER,
            "status": market_row.get("status"),
            "reason": market_row.get("reason"),
            "return_pct": market_row.get("return_pct"),
            "start": window.get("start"),
            "end": window.get("end"),
            "n_matched_dates": market_row.get("n_matched_dates"),
            "price_only": True,
            "label": (SERIES_META.get(MARKET_TICKER) or {}).get("label"),
        },
        "vix": vix_row,
        "unavailable": unavailable,
        "missing_macro_data": [row["ticker"] for row in unavailable if row["status"] != STATUS_OK],
        "note": (
            "Macro context is descriptive. VIX is an index level when cached. "
            "USO, GLD, TLT, HYG, and UUP stay unavailable when absent. "
            "No substitute series is labeled as oil, gold, yields, credit, or the dollar."
        ),
        "spy_status": spy.get("status"),
    }


def _vix_context(vix: Mapping[str, Any], *, window: Mapping[str, Any], horizon: int) -> dict[str, Any]:
    payload = {
        "ticker": VIX_TICKER,
        "status": STATUS_UNAVAILABLE,
        "reason": vix.get("reason") or "vix_unavailable",
        "level": None,
        "level_change": None,
        "start_level": None,
        "end_level": None,
        "n_matched_dates": 0,
        "required_dates": horizon + 1,
        "series_kind": "volatility_index",
        "price_basis": "index_level",
        "not_equivalent_to": "vix_futures_total_return",
        "causal_claim": False,
        "label": (SERIES_META.get(VIX_TICKER) or {}).get("label"),
    }
    if vix.get("status") != STATUS_OK:
        return payload
    window_dates = [str(item) for item in list(window.get("dates") or [])]
    if window.get("reason") or len(window_dates) != horizon + 1:
        payload["reason"] = window.get("reason") or "matched_window_unavailable"
        return payload
    closes = _close_map(vix)
    missing = [stamp for stamp in window_dates if stamp not in closes]
    if missing:
        payload["reason"] = "missing_matched_session"
        payload["n_matched_dates"] = (horizon + 1) - len(missing)
        payload["gaps"] = {"missing_window_dates": missing[:MAX_GAP_SAMPLE], "missing_window_count": len(missing)}
        return payload
    start_level = closes[window_dates[0]]
    end_level = closes[window_dates[-1]]
    payload.update(
        {
            "status": STATUS_OK,
            "reason": None,
            "level": end_level,
            "start_level": start_level,
            "end_level": end_level,
            "level_change": end_level - start_level,
            "n_matched_dates": horizon + 1,
        }
    )
    return payload


def _macro_unavailable_note(ticker: str) -> str:
    notes = {
        "USO": "USO is absent. XLE is not used as an oil substitute. Neither is WTI spot.",
        "GLD": "GLD is absent. No gold proxy is substituted.",
        "TLT": "TLT is absent. No Treasury yield series is substituted.",
        "HYG": "HYG is absent. XLF is not used as a credit-spread substitute.",
        "UUP": "UUP is absent. No dollar-index substitute is loaded.",
    }
    return notes.get(ticker, f"{ticker} is absent. No substitute series is loaded.")


def _taxonomy(*, include_themes: bool) -> list[dict[str, Any]]:
    rows = [_taxonomy_row(MARKET_TICKER, role="market")]
    rows.extend(_taxonomy_row(ticker, role="sector_etf") for ticker in SECTOR_ETF_TICKERS)
    if include_themes:
        rows.extend(_taxonomy_row(ticker, role="theme_etf") for ticker in THEME_PROXY_TICKERS)
    return rows


def _taxonomy_row(ticker: str, *, role: str) -> dict[str, Any]:
    meta = dict(SERIES_META.get(ticker) or {})
    color = SECTOR_COLORS.get(ticker) or THEME_COLORS.get(ticker) or "#4a5568"
    return {
        "ticker": ticker,
        "role": role,
        "label": _row_label(ticker),
        "source_label": meta.get("label") or ticker,
        "proxy_for": meta.get("proxy_for"),
        "not_equivalent_to": meta.get("not_equivalent_to"),
        "series_kind": meta.get("series_kind"),
        "color": color,
        "color_role": "identity",
        "not_entire_sector": role != "market",
        "complete_universe": False,
        "subsector": False,
    }


def _row_label(ticker: str) -> str:
    if ticker in SECTOR_SHORT_LABELS:
        return SECTOR_SHORT_LABELS[ticker]
    meta = SERIES_META.get(ticker) or {}
    return str(meta.get("label") or ticker)


def _safe_provenance(series: Mapping[str, Any]) -> dict[str, Any]:
    raw: Any = series.get("provenance") if isinstance(series.get("provenance"), Mapping) else {}
    relpath = raw.get("relpath")
    if isinstance(relpath, str) and (relpath.startswith("/") or (len(relpath) > 1 and relpath[1] == ":")):
        relpath = None
    return {
        "source_id": raw.get("source_id") or series.get("source"),
        "relpath": relpath,
        "sha256": raw.get("sha256"),
        "first": raw.get("first") or series.get("start"),
        "last": raw.get("last") or series.get("end"),
        "abspath_omitted": True,
    }


def _sanitize_payload(payload: dict[str, Any], *, data_scope: Mapping[str, Any] | None) -> dict[str, Any]:
    blob = json.dumps(payload, default=str)
    if isinstance(data_scope, Mapping):
        compact = data_scope.get("compact_dir")
        if compact:
            text = str(compact)
            if text and text in blob:
                LOG.warning("Market terrain omitted an absolute compact path from the payload")
                payload = json.loads(blob.replace(text, "[compact_dir]"))
    return payload


def _scope_gate(*, data_scope: Mapping[str, Any] | None, audience: str) -> dict[str, str] | None:
    if not _scope_present(data_scope):
        reason = "tenant_scope_required" if audience == AUDIENCE_TENANT else "data_scope_required"
        return {"reason": reason, "authorization": "not_authorized"}
    return None


def _scope_present(data_scope: Mapping[str, Any] | None) -> bool:
    return isinstance(data_scope, Mapping) and bool(str(data_scope.get("compact_dir") or "").strip())


def _audience(audience: str) -> str:
    return str(audience or AUDIENCE_TENANT).strip().lower() or AUDIENCE_TENANT


def _normalize_ticker(ticker: str | None) -> str:
    return str(ticker or "").strip().upper()


def _parse_horizon(value: Any) -> int | None:
    try:
        if isinstance(value, bool):
            return None
        number = int(value)
    except (TypeError, ValueError):
        return None
    if number not in ALLOWED_HORIZONS:
        return None
    if isinstance(value, float) and not float(value).is_integer():
        return None
    return number


def _finite(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _envelope(*, audience: str, as_of: Any, horizon: Any) -> dict[str, Any]:
    cutoff = parse_iso_as_of(as_of) if not isinstance(as_of, date) else as_of
    horizon_n = _parse_horizon(horizon)
    return {
        "schema_id": SCHEMA_ID,
        "engine": ENGINE_ID,
        "status": STATUS_UNAVAILABLE,
        "reason": None,
        "audience": _audience(audience),
        "as_of": cutoff.isoformat() if isinstance(cutoff, date) else (str(as_of) if as_of else None),
        "horizon": horizon_n if horizon_n is not None else horizon,
        "network": False,
        "live_api": False,
        "portfolio_read": False,
        "forecast": False,
        "alpha_claim": False,
        "trade_recommendation": False,
        "promotion": False,
    }


def _closed_payload(
    envelope: Mapping[str, Any],
    *,
    status: str,
    reason: str,
    authorized: bool = False,
) -> dict[str, Any]:
    return {
        **dict(envelope),
        "status": status,
        "reason": reason,
        "authorized": authorized,
        "authorization": "injected_scope" if authorized else "not_authorized",
        "kind": "measured",
        "measured": False,
        "hypothetical": False,
        "complete_universe": False,
        "etf_proxy": True,
        "causal_importance": False,
        "price_only": True,
        "market": None,
        "sectors": [],
        "themes": [],
        "breadth": None,
        "theme_breadth": None,
        "dispersion": None,
        "leaders": [],
        "laggards": [],
        "selected": None,
        "macro": None,
        "scenario": None,
        "counts": None,
        "taxonomy": [],
        "window": None,
        "display": None,
        "caveats": list(GLOBAL_CAVEATS),
        "abspath_omitted": True,
    }
