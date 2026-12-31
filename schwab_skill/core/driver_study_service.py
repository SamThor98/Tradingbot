"""Operator driver-study and industry-study assembly from cached local bars.

Reads only through the vetted source adapter with an injected compact_dir.
Never fetches, never opens a broker session, and never reads participant
account data. Tenant callers receive an unavailable envelope with no
operator artifacts.
"""

from __future__ import annotations

import logging
import math
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any

from core.driver_studies import run_driver_study
from core.driver_study_cache import (
    BoundedStudyMemo,
    SourceIdentity,
    compact_dir_present,
    compact_source_identity,
)
from core.driver_study_sources import (
    ALLOWLIST,
    AUDIENCE_OPERATOR,
    SECTOR_ETF_TICKERS,
    load_driver_study_daily_bars,
    load_monthly_sector_etf_series,
    parse_iso_as_of,
    to_driver_study_series,
)
from core.industry_study import PanelRow, StudySpec, run_industry_study
from core.point_in_time import market_today

LOG = logging.getLogger(__name__)

INTENDED_DEFAULT_TICKERS: tuple[str, ...] = ("COP", "EOG", "CVX", "VLO", "DAL")
ALTERNATIVE_MEASURED_COHORT: tuple[str, ...] = ("CVX", "XOM", "CAT", "GE", "WMT")
MARKET_CONTROL = "SPY"
WANTED_OIL_PROXY = "USO"
ENERGY_EQUITY_PROXY = "XLE"
ALLOWED_FREQUENCIES = ("daily", "weekly")
MAX_COHORT_NAMES = 5
COLD_COMPUTE_BUDGET_SEC = 45.0
ALLOWED_INDUSTRY_DATASETS = ("local_sector_etf_proxy",)
ALLOWED_INDUSTRY_SIGNALS = ("momentum", "acceleration")
INDUSTRY_LOOKBACK_MIN = 1
INDUSTRY_LOOKBACK_MAX = 36
INDUSTRY_SKIP_MIN = 0
INDUSTRY_SKIP_MAX = 12
INDUSTRY_COST_MIN = 0.0
INDUSTRY_TRADING_BPS_MAX = 200.0
INDUSTRY_BORROW_BPS_MAX = 500.0
STUDY_CACHE_MAX_ENTRIES = 8
COMPACT_RELATIVE = Path("data") / "eodhd" / "compact"
INDUSTRY_SOURCE_TICKERS: tuple[str, ...] = tuple(
    ticker for ticker in dict.fromkeys(("SPY", *SECTOR_ETF_TICKERS)) if ticker in set(ALLOWLIST)
)
TRANSIENT_STUDY_REASONS = frozenset(
    {
        "local_cache_unreadable",
        "cold_compute_budget",
        "source_identity_changed_during_compute",
        "source_identity_unavailable",
        "inflight_key_bound",
        "inflight_wait_timeout",
        "inflight_missing",
        "inflight_empty",
    }
)

TICKER_META: dict[str, dict[str, str]] = {
    "COP": {"name": "ConocoPhillips", "role": "Producer"},
    "EOG": {"name": "EOG Resources", "role": "Producer"},
    "CVX": {"name": "Chevron", "role": "Producer"},
    "VLO": {"name": "Valero Energy", "role": "Refiner"},
    "DAL": {"name": "Delta Air Lines", "role": "Airline"},
    "XOM": {"name": "Exxon Mobil", "role": "Producer"},
    "CAT": {"name": "Caterpillar", "role": "Industrial"},
    "GE": {"name": "GE Aerospace", "role": "Industrial"},
    "WMT": {"name": "Walmart", "role": "Consumer"},
}

_STUDY_MEMO = BoundedStudyMemo(max_entries=STUDY_CACHE_MAX_ENTRIES)
_INDUSTRY_MEMO = BoundedStudyMemo(max_entries=STUDY_CACHE_MAX_ENTRIES)


def operator_compact_dir(skill_dir: Path | str | None = None) -> Path:
    root = Path(skill_dir) if skill_dir is not None else Path(__file__).resolve().parents[1]
    repo = root.parent if root.name == "schwab_skill" else root
    return repo / COMPACT_RELATIVE


def operator_data_scope(skill_dir: Path | str | None = None) -> dict[str, str]:
    return {"compact_dir": str(operator_compact_dir(skill_dir))}


def tenant_driver_studies_unavailable() -> dict[str, Any]:
    reason = (
        "Driver studies are operator-scoped. The tenant desk is not authorized "
        "to read the local compact cache or private study artifacts."
    )
    return _unavailable_envelope("driver_studies", reason)


def tenant_industry_study_unavailable() -> dict[str, Any]:
    reason = (
        "Industry studies are operator-scoped. The tenant desk is not authorized "
        "to read the local compact cache or private study artifacts."
    )
    return _unavailable_envelope("industry_study", reason)


def build_driver_study_payload(
    *,
    frequency: str = "daily",
    as_of: str | date | None = None,
    skill_dir: Path | str | None = None,
    data_scope: dict[str, Any] | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    freq = str(frequency or "daily").strip().lower()
    if freq not in ALLOWED_FREQUENCIES:
        return _invalid_payload("invalid_frequency", "frequency must be daily or weekly")
    cutoff = _as_of_date(as_of)
    if cutoff is None:
        return _invalid_payload("invalid_as_of", "as_of must be an ISO date")
    if cutoff.isoformat() > market_today():
        return _invalid_payload("as_of_in_future", "as_of must be on or before the New York market day")
    scope = data_scope if isinstance(data_scope, dict) else operator_data_scope(skill_dir)

    def compute() -> dict[str, Any]:
        return _run_driver_study_payload(frequency=freq, as_of=cutoff, data_scope=scope)

    compact_dir = scope.get("compact_dir")
    source_tickers = driver_source_tickers()

    def identity_fn() -> SourceIdentity | None:
        return compact_source_identity(compact_dir, source_tickers)

    if not use_cache:
        if compact_dir_present(compact_dir) and identity_fn() is None:
            return _driver_fail_closed("source_identity_unavailable")
        return compute()
    identity = identity_fn()
    if identity is None:
        if compact_dir_present(compact_dir):
            return _driver_fail_closed("source_identity_unavailable")
        return compute()
    cache_key = ("driver", freq, cutoff.isoformat(), identity[0], identity)
    return _STUDY_MEMO.get_or_compute(
        cache_key,
        compute,
        identity_fn=identity_fn,
        expected_identity=identity,
        cacheable_fn=_driver_payload_cacheable,
        fail_closed_fn=_driver_fail_closed,
        store_key_fn=lambda stable: ("driver", freq, cutoff.isoformat(), stable[0], stable),
    )


def build_industry_study_payload(
    *,
    dataset: str = "local_sector_etf_proxy",
    signal: str = "momentum",
    lookback: Any = 12,
    skip: Any = 1,
    trading_cost_bps: Any = 10.0,
    annual_borrow_bps: Any = 50.0,
    start: str | None = None,
    end: str | None = None,
    as_of: str | date | None = None,
    skill_dir: Path | str | None = None,
    data_scope: dict[str, Any] | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    cutoff = _as_of_date(as_of)
    if cutoff is None:
        return _invalid_industry("invalid_as_of", "as_of must be an ISO date")
    if cutoff.isoformat() > market_today():
        return _invalid_industry("as_of_in_future", "as_of must be on or before the New York market day")
    parsed = _validate_industry_controls(
        dataset=dataset,
        signal=signal,
        lookback=lookback,
        skip=skip,
        trading_cost_bps=trading_cost_bps,
        annual_borrow_bps=annual_borrow_bps,
        start=start,
        end=end,
    )
    if parsed.get("ok") is not True:
        return parsed
    scope = data_scope if isinstance(data_scope, dict) else operator_data_scope(skill_dir)

    def compute() -> dict[str, Any]:
        return _run_industry_payload(parsed, as_of=cutoff, data_scope=scope)

    compact_dir = scope.get("compact_dir")

    def identity_fn() -> SourceIdentity | None:
        return compact_source_identity(compact_dir, INDUSTRY_SOURCE_TICKERS)

    if not use_cache:
        if compact_dir_present(compact_dir) and identity_fn() is None:
            return _industry_fail_closed("source_identity_unavailable")
        return compute()
    identity = identity_fn()
    if identity is None:
        if compact_dir_present(compact_dir):
            return _industry_fail_closed("source_identity_unavailable")
        return compute()

    def industry_key(stable: SourceIdentity) -> tuple[Any, ...]:
        return (
            "industry",
            parsed["dataset"],
            parsed["signal"],
            parsed["lookback"],
            parsed["skip"],
            parsed["trading_cost_bps"],
            parsed["annual_borrow_bps"],
            parsed["start"],
            parsed["end"],
            cutoff.isoformat(),
            stable[0],
            stable,
        )

    cache_key = industry_key(identity)
    return _INDUSTRY_MEMO.get_or_compute(
        cache_key,
        compute,
        identity_fn=identity_fn,
        expected_identity=identity,
        cacheable_fn=_industry_payload_cacheable,
        fail_closed_fn=_industry_fail_closed,
        store_key_fn=industry_key,
    )


def industry_form_defaults() -> dict[str, Any]:
    spec = StudySpec()
    return {
        "datasets": [
            {
                "id": "local_sector_etf_proxy",
                "label": "Local sector SPDR ETF proxy, not a Fama-French industry panel",
            }
        ],
        "signals": [
            {"id": "momentum", "label": "Price momentum"},
            {"id": "acceleration", "label": "Price acceleration"},
        ],
        "form": {
            "dataset": "local_sector_etf_proxy",
            "signal": spec.signal,
            "lookback": spec.lookback,
            "skip": spec.skip,
            "trading_bps": spec.trading_cost_bps,
            "borrow_bps": spec.annual_borrow_bps,
            "from": "",
            "through": "",
        },
        "status": "empty",
        "research_only": True,
        "promotion": False,
        "profitability_claim": False,
    }


def panel_rows_from_monthly_points(
    series_by_ticker: dict[str, Any],
) -> tuple[list[PanelRow], dict[str, Any]]:
    """Map adapter monthly points onto industry PanelRows without bridging gaps."""
    rows: list[PanelRow] = []
    gaps: list[dict[str, str]] = []
    skipped_first_null = 0
    excluded_incomplete = 0
    months_by_group: dict[str, list[str]] = {}
    for ticker, series in series_by_ticker.items():
        points = list((series or {}).get("points") or [])
        prev: dict[str, Any] | None = None
        group_months: list[str] = []
        for point in points:
            if not isinstance(point, dict):
                continue
            month = str(point.get("month") or "")
            if point.get("incomplete_trailing_month") is True:
                excluded_incomplete += 1
                prev = None
                continue
            close = _finite(point.get("close"))
            if close is None or close <= 0 or not month:
                prev = None
                continue
            if prev is None:
                skipped_first_null += 1
                prev = point
                continue
            prev_month = str(prev.get("month") or "")
            if month != _next_month_key(prev_month):
                gaps.append(
                    {
                        "group": str(ticker),
                        "after": prev_month,
                        "before": month,
                        "reason": "nonconsecutive_months",
                    }
                )
                prev = point
                continue
            prev_close = _finite(prev.get("close"))
            if prev_close is None or prev_close <= 0:
                prev = point
                continue
            month_end = str(point.get("month_end") or "")
            stamp = parse_iso_as_of(month_end)
            if stamp is None:
                prev = point
                continue
            rows.append(
                PanelRow(
                    month_end=stamp,
                    group=str(ticker),
                    ret=(close / prev_close) - 1.0,
                    publication_known=stamp,
                )
            )
            group_months.append(month)
            prev = point
        months_by_group[str(ticker)] = group_months
    union = sorted({row.month_end.isoformat()[:7] for row in rows})
    calendar_gaps: list[dict[str, str]] = []
    for left, right in zip(union, union[1:], strict=False):
        if right != _next_month_key(left):
            calendar_gaps.append({"after": left, "before": right, "reason": "nonconsecutive_months"})
    meta = {
        "skipped_first_null": skipped_first_null,
        "excluded_incomplete": excluded_incomplete,
        "bridged_gaps": gaps,
        "calendar_gaps": calendar_gaps,
        "row_count": len(rows),
        "months": union,
        "groups": sorted(months_by_group),
    }
    return rows, meta


def _run_driver_study_payload(
    *,
    frequency: str,
    as_of: date,
    data_scope: dict[str, Any],
) -> dict[str, Any]:
    allowlist = set(ALLOWLIST)
    intended_gaps = [
        {
            "ticker": ticker,
            "reason": "ticker_not_allowlisted" if ticker not in allowlist else "pending_load",
        }
        for ticker in INTENDED_DEFAULT_TICKERS
        if ticker not in allowlist
    ]
    cohort_kind = "intended_default"
    selected = list(INTENDED_DEFAULT_TICKERS)
    if intended_gaps:
        selected = [ticker for ticker in ALTERNATIVE_MEASURED_COHORT if ticker in allowlist][:MAX_COHORT_NAMES]
        cohort_kind = "allowlisted_measured_alternative"
    started = time.perf_counter()
    driver_choice = _choose_driver(as_of=as_of, data_scope=data_scope)
    market_payload = load_driver_study_daily_bars(
        MARKET_CONTROL,
        as_of=as_of,
        data_scope=data_scope,
        audience=AUDIENCE_OPERATOR,
    )
    market_series = to_driver_study_series(market_payload)
    driver_series = to_driver_study_series(driver_choice["payload"])
    exposures: list[dict[str, Any]] = []
    load_gaps: list[dict[str, Any]] = list(intended_gaps)
    statuses: list[str] = []
    compute_bound_hit = False
    for ticker in selected:
        if (time.perf_counter() - started) > COLD_COMPUTE_BUDGET_SEC:
            compute_bound_hit = True
            load_gaps.append({"ticker": ticker, "reason": "cold_compute_budget", "status": "unknown"})
            exposures.append(_unmeasured_exposure(ticker, "cold_compute_budget"))
            statuses.append("unknown")
            continue
        stock_payload = load_driver_study_daily_bars(
            ticker,
            as_of=as_of,
            data_scope=data_scope,
            audience=AUDIENCE_OPERATOR,
        )
        if stock_payload.get("status") != "ok":
            load_gaps.append(
                {
                    "ticker": ticker,
                    "reason": stock_payload.get("reason") or "local_cache_missing",
                    "status": stock_payload.get("status"),
                }
            )
            exposures.append(_unmeasured_exposure(ticker, stock_payload.get("reason")))
            statuses.append("unknown")
            continue
        study = run_driver_study(
            to_driver_study_series(stock_payload),
            market_series,
            [driver_series],
            frequency=frequency,
            as_of=as_of,
        )
        exposures.append(_map_stock_exposure(ticker, study, driver_choice))
        statuses.append(str(study.get("status") or "unknown"))
    measured = [row for row in exposures if row.get("coefficient") is not None]
    status = _combine_status(statuses, measured_count=len(measured), selected_count=len(selected))
    samples_differ = _samples_differ(measured)
    driver_label = driver_choice["label"]
    caveats = [
        "Associations are descriptive, not causal, and not tradable alpha.",
        "Selected names are a fixed surviving cohort, not a point-in-time universe.",
        "Compact close is split-adjusted price, not dividend total return.",
        driver_choice["caveat"],
        "Local ticker WTI is an equity series, not West Texas Intermediate crude.",
        "USO is absent from the local compact cache; no crude ETF proxy was loaded.",
        "Each name keeps its own matched sample dates and counts. No common period is fabricated.",
        "The selected cohort is a fixed surviving list, not a point-in-time universe, and is not oil-spot sensitivity.",
    ]
    if intended_gaps:
        caveats.append(
            "Intended default COP/EOG/VLO/DAL are not measured. COP, EOG, VLO, and DAL "
            "are absent from the source-adapter allowlist even if local files exist. "
            "The measured cohort is the labeled allowlisted alternative CVX/XOM/CAT/GE/WMT."
        )
    if compute_bound_hit:
        caveats.append(
            "Cold compute hit the bounded time budget. Remaining names stay unmeasured rather than truncated silently."
        )
    if samples_differ:
        caveats.append("Per-stock matched samples differ. Counts and dates stay on each row.")
    finding = (
        f"Same-period market-controlled association versus {driver_label}. "
        "This is not oil-spot sensitivity and not a profitability claim."
    )
    return {
        "ok": status in {"ok", "partial"},
        "status": status,
        "reason": None if measured else "no_measured_exposures",
        "read_only": True,
        "research_only": True,
        "promotion": False,
        "frequency": frequency,
        "as_of": as_of.isoformat(),
        "scope": "fixed selected tickers, not PIT",
        "source": {
            "name": "eodhd_compact",
            "label": driver_label,
            "as_of": as_of.isoformat(),
            "scope": "operator local compact cache",
        },
        "driver": {
            "id": driver_choice["id"],
            "label": driver_label,
            "series_kind": driver_choice["series_kind"],
            "proxy_for": driver_choice["proxy_for"],
            "not_equivalent_to": "wti_physical_spot",
            "uso_present": driver_choice["uso_present"],
        },
        "market_control": MARKET_CONTROL,
        "cohort": {
            "kind": cohort_kind,
            "intended": list(INTENDED_DEFAULT_TICKERS),
            "selected": selected,
            "allowlist_gaps": intended_gaps,
            "label": (
                "Allowlisted measured alternative CVX/XOM/CAT/GE/WMT; fixed selected cohort, not PIT, not oil spot"
                if cohort_kind == "allowlisted_measured_alternative"
                else "Intended fixed default cohort"
            ),
            "point_in_time": False,
            "oil_spot": False,
        },
        "compute": {
            "cold_budget_sec": COLD_COMPUTE_BUDGET_SEC,
            "elapsed_sec": round(time.perf_counter() - started, 4),
            "bound_hit": compute_bound_hit,
            "cohort_cap": MAX_COHORT_NAMES,
            "rolling_exported": "full",
        },
        "period": {
            "as_of": as_of.isoformat(),
            "sample_scope": "per_stock",
            "common_period_fabricated": False,
            "samples_differ": samples_differ,
            "note": "Each exposure carries its own sample_start, sample_end, and n.",
        },
        "finding": finding,
        "exposures": exposures,
        "load_gaps": load_gaps,
        "industry": industry_form_defaults(),
        "caveats": caveats,
        "methods": [
            "stock_percent[t] = intercept + market_beta * SPY_percent[t] + driver_beta * driver_percent[t]",
            "Headline exposure_per_1pct is stock percent return per 1% driver move.",
            "Holdout RMSE is in stock percent-return units. error_reduction is a decimal fraction.",
        ],
        "units": {
            "coefficient": "stock_percent_per_1pct_driver_move",
            "partial_r2": "decimal_fraction",
            "holdout_error_reduction": "decimal_fraction",
            "holdout_rmse": "stock_percent_return_points",
        },
        "network": False,
        "live_api": False,
        "portfolio_read": False,
    }


def _run_industry_payload(
    parsed: dict[str, Any],
    *,
    as_of: date,
    data_scope: dict[str, Any],
) -> dict[str, Any]:
    monthly = load_monthly_sector_etf_series(
        as_of=as_of,
        data_scope=data_scope,
        audience=AUDIENCE_OPERATOR,
    )
    series: Any = monthly.get("series") if isinstance(monthly.get("series"), dict) else {}
    panel, mapping = panel_rows_from_monthly_points(series)
    defaults = industry_form_defaults()
    envelope = {
        **defaults,
        "ok": False,
        "status": "failed",
        "as_of": as_of.isoformat(),
        "dataset": parsed["dataset"],
        "mapping": mapping,
        "source": {
            "kind": "local_sector_etf_proxy",
            "label": "ETF proxy",
            "etf_proxy": True,
            "french_industry_dataset": False,
            "as_of": as_of.isoformat(),
        },
        "research_only": True,
        "promotion": False,
        "profitability_claim": False,
        "network": False,
        "live_api": False,
    }
    if mapping["calendar_gaps"]:
        envelope["reason"] = "nonconsecutive_months"
        envelope["detail"] = "Monthly panel has a missing realized month; dates were not compressed."
        envelope["industry"] = dict(envelope)
        return envelope
    if not panel:
        envelope["reason"] = "empty_panel"
        envelope["detail"] = "No consecutive complete monthly ETF proxy returns were available."
        envelope["industry"] = dict(envelope)
        return envelope
    spec = StudySpec(
        signal=parsed["signal"],
        lookback=parsed["lookback"],
        skip=parsed["skip"],
        trading_cost_bps=parsed["trading_cost_bps"],
        annual_borrow_bps=parsed["annual_borrow_bps"],
        start=parsed["start"],
        end=parsed["end"],
        as_of=as_of.isoformat(),
    )
    source = {
        "kind": "local_sector_etf_proxy",
        "label": "ETF proxy",
        "etf_proxy": True,
        "french_industry_dataset": False,
        "tickers_loaded": monthly.get("tickers_loaded") or [],
        "tickers_missing": monthly.get("tickers_missing") or [],
        "row_count": len(panel),
        "caveat": (
            "Local sector SPDR monthly returns are an ETF proxy for industry groups. "
            "They are not Fama-French 49 industry portfolios."
        ),
    }
    result = run_industry_study(panel, spec, source)
    mapped = _map_industry_result(result)
    status = "ok" if result.get("ok") is True else str(result.get("status") or "failed")
    if status == "complete":
        status = "ok"
    payload = {
        **defaults,
        "ok": result.get("ok") is True,
        "status": status if result.get("ok") is True else str(result.get("status") or "failed"),
        "reason": result.get("reason"),
        "detail": result.get("detail"),
        "as_of": as_of.isoformat(),
        "dataset": parsed["dataset"],
        "spec": result.get("spec"),
        "form": {
            "dataset": parsed["dataset"],
            "signal": parsed["signal"],
            "lookback": parsed["lookback"],
            "skip": parsed["skip"],
            "trading_bps": parsed["trading_cost_bps"],
            "borrow_bps": parsed["annual_borrow_bps"],
            "from": parsed["start"] or "",
            "through": parsed["end"] or "",
        },
        "source": result.get("source") or source,
        "mapping": mapping,
        "result": mapped,
        "summary": result.get("summary"),
        "months": result.get("months") or [],
        "caveats": list(result.get("caveats") or [])
        + [
            "Research only. Stored net equity is a historical measurement, not a profitability claim.",
            "ETF proxy, not a Fama-French industry dataset.",
        ],
        "research_only": True,
        "promotion": False,
        "profitability_claim": False,
        "network": False,
        "live_api": False,
    }
    payload["industry"] = {
        "datasets": payload["datasets"],
        "signals": payload["signals"],
        "form": payload["form"],
        "status": payload["status"],
        "reason": payload["reason"],
        "detail": payload["detail"],
        "result": mapped,
        "summary": payload["summary"],
        "months": payload["months"],
        "caveats": payload["caveats"],
        "source": payload["source"],
        "spec": payload["spec"],
        "research_only": True,
        "promotion": False,
        "profitability_claim": False,
    }
    return payload


def _choose_driver(*, as_of: date, data_scope: dict[str, Any]) -> dict[str, Any]:
    uso = load_driver_study_daily_bars(
        WANTED_OIL_PROXY,
        as_of=as_of,
        data_scope=data_scope,
        audience=AUDIENCE_OPERATOR,
    )
    if uso.get("status") == "ok":
        return {
            "id": WANTED_OIL_PROXY,
            "payload": uso,
            "uso_present": True,
            "label": "USO crude ETF proxy, not WTI spot",
            "caveat": "USO is a crude oil ETF proxy, not WTI spot.",
            "series_kind": uso.get("series_kind") or "price_proxy",
            "proxy_for": uso.get("proxy_for") or "wti_crude_etf_proxy",
        }
    xle = load_driver_study_daily_bars(
        ENERGY_EQUITY_PROXY,
        as_of=as_of,
        data_scope=data_scope,
        audience=AUDIENCE_OPERATOR,
    )
    return {
        "id": ENERGY_EQUITY_PROXY,
        "payload": xle,
        "uso_present": False,
        "label": "XLE energy-equity proxy, not WTI spot",
        "caveat": (
            "USO is missing from the local cache. XLE is an energy-equity ETF proxy, "
            "not WTI spot and not oil-spot sensitivity."
        ),
        "series_kind": xle.get("series_kind") or "price_proxy",
        "proxy_for": xle.get("proxy_for") or "energy_equity_basket",
        "uso_reason": uso.get("reason") or "uso_missing_not_wti_spot",
    }


def _map_stock_exposure(ticker: str, study: dict[str, Any], driver_choice: dict[str, Any]) -> dict[str, Any]:
    meta = TICKER_META.get(ticker, {"name": ticker, "role": "Selected"})
    exposures = study.get("exposures") if isinstance(study.get("exposures"), list) else []
    raw = exposures[0] if exposures and isinstance(exposures[0], dict) else {}
    holdout_raw: Any = raw.get("holdout") if isinstance(raw.get("holdout"), dict) else {}
    rolling_raw: Any = raw.get("rolling") if isinstance(raw.get("rolling"), list) else []
    period: Any = study.get("period") if isinstance(study.get("period"), dict) else {}
    holdout = {
        "status": holdout_raw.get("status"),
        "reason": holdout_raw.get("reason"),
        "rmse_lagged_driver": holdout_raw.get("rmse_lagged_driver"),
        "rmse_baseline": holdout_raw.get("rmse_baseline"),
        "rmse": holdout_raw.get("rmse_lagged_driver"),
        "baseline_rmse": holdout_raw.get("rmse_baseline"),
        "n_test": holdout_raw.get("n_test"),
        "n": holdout_raw.get("n_test"),
        "test_start": holdout_raw.get("test_start"),
        "test_end": holdout_raw.get("test_end"),
        "start": holdout_raw.get("test_start"),
        "end": holdout_raw.get("test_end"),
        "error_reduction": holdout_raw.get("error_reduction"),
        "improvement_unit": "fraction",
        "rmse_unit": "pp",
        "note": "Holdout RMSE is stock percent-return error. error_reduction is a decimal fraction.",
    }
    rolling = []
    for row in rolling_raw:
        if not isinstance(row, dict):
            continue
        rolling.append(
            {
                "start": row.get("start"),
                "end": row.get("end"),
                "n": row.get("n"),
                "coefficient": row.get("exposure_per_1pct"),
                "exposure_per_1pct": row.get("exposure_per_1pct"),
                "ci_low": row.get("ci95_low"),
                "ci_high": row.get("ci95_high"),
                "ci95_low": row.get("ci95_low"),
                "ci95_high": row.get("ci95_high"),
                "partial_r2": row.get("partial_r2"),
                "status": row.get("status"),
            }
        )
    return {
        "ticker": ticker,
        "name": meta["name"],
        "role": meta["role"],
        "driver_id": driver_choice["id"],
        "status": raw.get("status") or study.get("status"),
        "reason": raw.get("reason") or study.get("reason"),
        "coefficient": raw.get("exposure_per_1pct"),
        "exposure_per_1pct": raw.get("exposure_per_1pct"),
        "unit": "pct",
        "coefficient_unit": "stock_percent_per_1pct_driver_move",
        "ci_low": raw.get("ci95_low"),
        "ci_high": raw.get("ci95_high"),
        "ci95_low": raw.get("ci95_low"),
        "ci95_high": raw.get("ci95_high"),
        "partial_r2": raw.get("partial_r2"),
        "residual_variance_explained": raw.get("partial_r2"),
        "residual_unit": "fraction",
        "n": raw.get("n"),
        "sample_start": raw.get("sample_start"),
        "sample_end": raw.get("sample_end"),
        "period": {
            "start": raw.get("sample_start") or period.get("start"),
            "end": raw.get("sample_end") or period.get("end"),
            "n": raw.get("n") if raw.get("n") is not None else period.get("n_matched"),
            "n_matched": period.get("n_matched"),
        },
        "holdout": holdout,
        "rolling": rolling,
        "rolling_n": len(rolling),
        "rolling_complete": True,
        "note": (
            f"{ticker} sample {raw.get('sample_start') or 'Unknown'} to "
            f"{raw.get('sample_end') or 'Unknown'}, n={raw.get('n') if raw.get('n') is not None else 'Unknown'}."
        ),
    }


def _unmeasured_exposure(ticker: str, reason: Any) -> dict[str, Any]:
    meta = TICKER_META.get(ticker, {"name": ticker, "role": "Selected"})
    return {
        "ticker": ticker,
        "name": meta["name"],
        "role": meta["role"],
        "status": "unknown",
        "reason": reason,
        "coefficient": None,
        "ci_low": None,
        "ci_high": None,
        "partial_r2": None,
        "holdout": None,
        "rolling": [],
        "n": None,
        "sample_start": None,
        "sample_end": None,
        "period": {
            "start": None,
            "end": None,
            "n": None,
            "n_matched": None,
        },
    }


def _map_industry_result(result: dict[str, Any]) -> dict[str, Any]:
    summary: Any = result.get("summary") if isinstance(result.get("summary"), dict) else {}
    months: Any = result.get("months") if isinstance(result.get("months"), list) else []
    series = []
    for row in months:
        if not isinstance(row, dict):
            continue
        series.append(
            {
                "date": row.get("holding_date"),
                "value": row.get("equity_net"),
                "equity_net": row.get("equity_net"),
                "net_return": row.get("net_return"),
            }
        )
    return {
        "n": summary.get("n_months"),
        "n_months": summary.get("n_months"),
        "series": series,
        "months": months,
        "summary": summary,
        "metrics": {
            "n": summary.get("n_months"),
            "n_months": summary.get("n_months"),
            "ending_equity_net": summary.get("ending_equity_net"),
            "cagr_net": summary.get("cagr_net"),
            "max_drawdown_net": summary.get("max_drawdown_net"),
            "unit": "equity",
        },
        "ending_equity_net": summary.get("ending_equity_net"),
        "cagr_net": summary.get("cagr_net"),
        "max_drawdown_net": summary.get("max_drawdown_net"),
        "unit": "equity",
        "promotion": False,
        "profitability_claim": False,
    }


def _validate_industry_controls(
    *,
    dataset: Any,
    signal: Any,
    lookback: Any,
    skip: Any,
    trading_cost_bps: Any,
    annual_borrow_bps: Any,
    start: Any,
    end: Any,
) -> dict[str, Any]:
    dataset_id = str(dataset or "").strip()
    if dataset_id != "local_sector_etf_proxy":
        return _invalid_industry(
            "dataset_not_allowed",
            "Only local_sector_etf_proxy is accepted. Paths, CSV uploads, and other datasets are rejected.",
        )
    signal_id = str(signal or "").strip().lower()
    if signal_id not in ALLOWED_INDUSTRY_SIGNALS:
        return _invalid_industry("unknown_signal", "signal must be momentum or acceleration")
    lookback_n = _as_int(lookback)
    skip_n = _as_int(skip)
    trading = _finite(trading_cost_bps)
    borrow = _finite(annual_borrow_bps)
    if lookback_n is None or lookback_n < INDUSTRY_LOOKBACK_MIN or lookback_n > INDUSTRY_LOOKBACK_MAX:
        return _invalid_industry("invalid_lookback", "lookback must be an integer from 1 to 36")
    if skip_n is None or skip_n < INDUSTRY_SKIP_MIN or skip_n > INDUSTRY_SKIP_MAX:
        return _invalid_industry("invalid_skip", "skip must be an integer from 0 to 12")
    if trading is None or trading < INDUSTRY_COST_MIN or trading > INDUSTRY_TRADING_BPS_MAX:
        return _invalid_industry("invalid_trading_cost", "trading cost bps must be between 0 and 200")
    if borrow is None or borrow < INDUSTRY_COST_MIN or borrow > INDUSTRY_BORROW_BPS_MAX:
        return _invalid_industry("invalid_borrow", "annual borrow bps must be between 0 and 500")
    start_text = _month_or_none(start)
    end_text = _month_or_none(end)
    if start not in (None, "") and start_text is None:
        return _invalid_industry("malformed_date", "start must be YYYY-MM or YYYY-MM-DD")
    if end not in (None, "") and end_text is None:
        return _invalid_industry("malformed_date", "end must be YYYY-MM or YYYY-MM-DD")
    if start_text and end_text and start_text > end_text:
        return _invalid_industry("invalid_range", "start is after end")
    return {
        "ok": True,
        "dataset": dataset_id,
        "signal": signal_id,
        "lookback": lookback_n,
        "skip": skip_n,
        "trading_cost_bps": trading,
        "annual_borrow_bps": borrow,
        "start": start_text,
        "end": end_text,
    }


def _combine_status(statuses: list[str], *, measured_count: int, selected_count: int) -> str:
    if selected_count == 0 or measured_count == 0:
        return "unknown"
    if measured_count < selected_count or any(item not in {"ok", "partial"} for item in statuses):
        return "partial"
    return "ok"


def _samples_differ(rows: list[dict[str, Any]]) -> bool:
    keys = {(row.get("sample_start"), row.get("sample_end"), row.get("n")) for row in rows}
    return len(keys) > 1


def _unavailable_envelope(kind: str, reason: str) -> dict[str, Any]:
    return {
        "ok": False,
        "read_only": True,
        "status": "unavailable",
        "reason": reason,
        "headline": reason,
        "authorized": False,
        "authorization": "not_authorized",
        "kind": kind,
        "exposures": [],
        "industry": {"status": "unavailable", "result": None, "datasets": [], "signals": []},
        "promotion": False,
        "profitability_claim": False,
        "private_artifacts": [],
        "network": False,
        "live_api": False,
        "portfolio_read": False,
        "source_gaps": [{"id": f"{kind}_scope", "label": kind, "reason": reason}],
        "provenance": {"kind": "unavailable", "source": None, "as_of": None, "note": reason},
    }


def _invalid_payload(reason: str, detail: str) -> dict[str, Any]:
    return {
        "ok": False,
        "status": "invalid",
        "reason": reason,
        "detail": detail,
        "exposures": [],
        "promotion": False,
    }


def _invalid_industry(reason: str, detail: str) -> dict[str, Any]:
    payload = industry_form_defaults()
    payload.update(
        {
            "ok": False,
            "status": "invalid",
            "reason": reason,
            "detail": detail,
            "result": None,
            "promotion": False,
            "profitability_claim": False,
        }
    )
    payload["industry"] = {
        "status": "invalid",
        "reason": reason,
        "detail": detail,
        "datasets": payload["datasets"],
        "signals": payload["signals"],
        "form": payload["form"],
        "result": None,
    }
    return payload


def driver_source_tickers() -> tuple[str, ...]:
    """Allowlisted symbols the driver-study assembler actually reads."""
    allowlist = set(ALLOWLIST)
    intended_missing = [ticker for ticker in INTENDED_DEFAULT_TICKERS if ticker not in allowlist]
    if intended_missing:
        selected = [ticker for ticker in ALTERNATIVE_MEASURED_COHORT if ticker in allowlist][:MAX_COHORT_NAMES]
    else:
        selected = [ticker for ticker in INTENDED_DEFAULT_TICKERS if ticker in allowlist][:MAX_COHORT_NAMES]
    ordered = (WANTED_OIL_PROXY, ENERGY_EQUITY_PROXY, MARKET_CONTROL, *selected)
    return tuple(ticker for ticker in dict.fromkeys(ordered) if ticker in allowlist)


def _driver_payload_cacheable(payload: dict[str, Any]) -> bool:
    if not isinstance(payload, dict):
        return False
    if payload.get("status") != "ok":
        return False
    compute: Any = payload.get("compute") if isinstance(payload.get("compute"), dict) else {}
    if compute.get("bound_hit") is True:
        return False
    if str(payload.get("reason") or "") in TRANSIENT_STUDY_REASONS:
        return False
    for gap in payload.get("load_gaps") or []:
        if isinstance(gap, dict) and str(gap.get("reason") or "") in TRANSIENT_STUDY_REASONS:
            return False
    for row in payload.get("exposures") or []:
        if isinstance(row, dict) and str(row.get("reason") or "") in TRANSIENT_STUDY_REASONS:
            return False
    return True


def _industry_payload_cacheable(payload: dict[str, Any]) -> bool:
    if not isinstance(payload, dict):
        return False
    if payload.get("ok") is not True or payload.get("status") != "ok":
        return False
    return str(payload.get("reason") or "") not in TRANSIENT_STUDY_REASONS


def _driver_fail_closed(reason: str) -> dict[str, Any]:
    return {
        "ok": False,
        "status": "unknown",
        "reason": reason,
        "detail": (
            "Driver-study source identity was unavailable or changed, or the cache wait bound was hit. "
            "No unverified measurements were returned."
        ),
        "exposures": [],
        "promotion": False,
        "research_only": True,
        "network": False,
        "live_api": False,
    }


def _industry_fail_closed(reason: str) -> dict[str, Any]:
    payload = industry_form_defaults()
    payload.update(
        {
            "ok": False,
            "status": "unknown",
            "reason": reason,
            "detail": (
                "Industry-study source identity was unavailable or changed, or the cache wait bound was hit. "
                "No unverified measurements were returned."
            ),
            "result": None,
            "promotion": False,
            "profitability_claim": False,
        }
    )
    payload["industry"] = {
        "status": "unknown",
        "reason": reason,
        "detail": payload["detail"],
        "datasets": payload["datasets"],
        "signals": payload["signals"],
        "form": payload["form"],
        "result": None,
    }
    return payload


def reset_study_memos() -> None:
    """Clear process-local study memos. Tests use this to isolate cache state."""
    _STUDY_MEMO.clear()
    _INDUSTRY_MEMO.clear()


def _as_of_date(value: str | date | datetime | None) -> date | None:
    if value is None or value == "":
        return date.fromisoformat(market_today())
    return parse_iso_as_of(value)


def _month_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if len(text) == 7 and text[4] == "-":
        try:
            year, month = int(text[:4]), int(text[5:7])
            date(year, month, 1)
        except ValueError:
            return None
        return text
    parsed = parse_iso_as_of(text)
    if parsed is None:
        return None
    return parsed.isoformat()


def _next_month_key(month: str) -> str:
    try:
        year, mon = int(month[:4]), int(month[5:7])
    except (TypeError, ValueError):
        return ""
    if mon == 12:
        return f"{year + 1}-01"
    return f"{year}-{mon + 1:02d}"


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    text = str(value).strip()
    if not text or not text.lstrip("+-").isdigit():
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number
