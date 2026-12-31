"""Independent red-team checks for driver-study and industry-study engines.

Toy panels are hand-computable. Assertions encode the required contract:
lag chronology, unit alignment, monthly t/t+1 pairing, fail-closed dates and
paths, tenant isolation, and price-versus-distribution basis. Failures are
defects, not retune targets. No network, dotenv, broker, or dashboard.
"""

from __future__ import annotations

import inspect
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from core.driver_studies import (
    default_compact_dir,
    load_cached_close_series,
    run_driver_study,
)
from core.driver_study_service import (
    build_driver_study_payload,
    build_industry_study_payload,
    tenant_driver_studies_unavailable,
    tenant_industry_study_unavailable,
)
from core.driver_study_sources import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    load_driver_study_daily_bars,
    load_driver_study_daily_bars_batch,
    load_monthly_sector_etf_series,
)
from core.industry_study import (
    IndustryStudyError,
    PanelRow,
    StudySpec,
    add_months,
    default_etf_cache_dir,
    load_local_sector_etf_monthly,
    parse_monthly_rows,
    run_industry_study,
)


def _bdays(n: int, start: date = date(2020, 1, 6)) -> list[str]:
    out: list[str] = []
    day = start
    while len(out) < n:
        if day.weekday() < 5:
            out.append(day.isoformat())
        day += timedelta(days=1)
    return out


def _closes(returns_pct: list[float] | np.ndarray, start: float = 100.0) -> list[float]:
    prices = [float(start)]
    for ret in returns_pct:
        prices.append(prices[-1] * (1.0 + float(ret) / 100.0))
    return prices


def _series(
    series_id: str,
    dates: list[str],
    values: list[float],
    *,
    value_kind: str = "close",
    series_kind: str = "equity_price",
    frequency: str = "daily",
    return_unit: str = "decimal",
    price_basis: str = "split_adjusted_close",
) -> dict[str, Any]:
    return {
        "id": series_id,
        "dates": dates,
        "values": values,
        "value_kind": value_kind,
        "series_kind": series_kind,
        "frequency": frequency,
        "return_unit": return_unit,
        "price_basis": price_basis,
        "source": "redteam_toy",
    }


def _row(month: str, group: str, ret: float, known: str | None = None) -> PanelRow:
    month_end = date.fromisoformat(month)
    published = date.fromisoformat(known) if known else month_end
    return PanelRow(month_end=month_end, group=group, ret=ret, publication_known=published)


def _five_groups(months: list[str], returns: dict[str, list[float]]) -> list[PanelRow]:
    panel: list[PanelRow] = []
    for group, series in returns.items():
        for month, ret in zip(months, series, strict=True):
            panel.append(_row(month, group, ret))
    return panel


def _write_parquet(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(path, index=False)


# --- Checks that currently hold -------------------------------------------------


def test_as_of_clock_excludes_later_bars_and_refuses_causal_claim() -> None:
    dates = _bdays(50)
    rng = np.random.default_rng(19)
    market = rng.normal(0.0, 0.3, size=50)
    driver = rng.normal(0.0, 0.4, size=50)
    stock = 0.2 * market + 0.5 * driver
    stock_s = _series("AAA", dates, stock.tolist(), value_kind="return", return_unit="percent")
    market_s = _series(
        "SPY", dates, market.tolist(), value_kind="return", return_unit="percent", series_kind="index_level"
    )
    driver_s = _series(
        "XLE", dates, driver.tolist(), value_kind="return", return_unit="percent", series_kind="price_proxy"
    )
    cutoff = dates[40]
    first = run_driver_study(
        stock_s, market_s, [driver_s], frequency="daily", as_of=cutoff, min_obs=20, rolling_window=20
    )
    mutated = dict(stock_s)
    values = list(stock_s["values"])
    values[-1] = 80.0
    mutated["values"] = values
    second = run_driver_study(
        mutated, market_s, [driver_s], frequency="daily", as_of=cutoff + "T23:59:59", min_obs=20, rolling_window=20
    )
    assert first["period"]["end"] <= cutoff
    assert first["exposures"][0]["sample_end"] <= cutoff
    assert first["exposures"][0]["exposure_per_1pct"] == second["exposures"][0]["exposure_per_1pct"]
    blob = " ".join(first["caveats"]).lower()
    assert "association" in blob or "not a causal" in blob
    assert "alpha" in blob


def test_price_coefficient_ci_and_decimal_scale_stay_aligned() -> None:
    dates = _bdays(60)
    rng = np.random.default_rng(1)
    market = rng.normal(0.0, 0.2, size=60)
    driver = rng.normal(0.0, 1.0, size=60)
    stock = 0.5 * driver + 0.01 * market
    percent = run_driver_study(
        _series("AAA", dates, stock.tolist(), value_kind="return", return_unit="percent"),
        _series("SPY", dates, market.tolist(), value_kind="return", return_unit="percent", series_kind="index_level"),
        [_series("XLE", dates, driver.tolist(), value_kind="return", return_unit="percent", series_kind="price_proxy")],
        frequency="daily",
        min_obs=40,
        rolling_window=40,
        hac_lags=1,
    )
    decimal = run_driver_study(
        _series("AAA", dates, (stock / 100.0).tolist(), value_kind="return", return_unit="decimal"),
        _series(
            "SPY",
            dates,
            (market / 100.0).tolist(),
            value_kind="return",
            return_unit="decimal",
            series_kind="index_level",
        ),
        [
            _series(
                "XLE",
                dates,
                (driver / 100.0).tolist(),
                value_kind="return",
                return_unit="decimal",
                series_kind="price_proxy",
            )
        ],
        frequency="daily",
        min_obs=40,
        rolling_window=40,
        hac_lags=1,
    )
    row = percent["exposures"][0]
    assert row["exposure_per_1pct"] == pytest.approx(0.5, abs=1e-8)
    assert row["ci95_low"] == pytest.approx(row["exposure_per_1pct"], abs=1e-8)
    assert row["ci95_high"] == pytest.approx(row["exposure_per_1pct"], abs=1e-8)
    assert row["exposure_unit"] == "stock_percent_per_1pct_driver_move"
    assert decimal["exposures"][0]["exposure_per_1pct"] == pytest.approx(row["exposure_per_1pct"], abs=1e-8)
    holdout = row["holdout"]
    if holdout["error_reduction"] is not None:
        assert abs(holdout["error_reduction"]) < 5.0
        reconstructed = (holdout["rmse_baseline"] - holdout["rmse_lagged_driver"]) / holdout["rmse_baseline"]
        assert holdout["error_reduction"] == pytest.approx(round(reconstructed, 8), abs=1e-8)


def test_close_follow_recovers_one_percent_per_one_percent() -> None:
    dates = _bdays(50)
    rng = np.random.default_rng(4)
    driver_r = rng.normal(0.0, 1.0, size=49)
    market_r = rng.normal(0.0, 1.0, size=49)
    stock = _series("AAA", dates, _closes(driver_r, 100.0))
    market = _series("SPY", dates, _closes(market_r, 200.0), series_kind="index_level", price_basis="index_level")
    driver = _series("XLE", dates, _closes(driver_r, 50.0), series_kind="price_proxy")
    result = run_driver_study(stock, market, [driver], frequency="daily", min_obs=20, rolling_window=20, hac_lags=1)
    row = result["exposures"][0]
    assert row["exposure_per_1pct"] == pytest.approx(1.0, abs=1e-8)
    assert row["ci95_low"] == pytest.approx(1.0, abs=1e-6)
    assert row["ci95_high"] == pytest.approx(1.0, abs=1e-6)


def test_industry_skip_uses_prior_calendar_month() -> None:
    months = ["2020-01-31", "2020-02-29", "2020-03-31", "2020-04-30"]
    panel = _five_groups(
        months,
        {
            "A": [0.10, -0.10, 0.04, 0.00],
            "B": [0.05, -0.05, 0.00, 0.00],
            "C": [0.00, 0.00, 0.00, 0.00],
            "D": [-0.05, 0.05, 0.00, 0.00],
            "E": [-0.10, 0.10, -0.02, 0.00],
        },
    )
    skipped = run_industry_study(panel, StudySpec(lookback=1, skip=1, trading_cost_bps=0.0, annual_borrow_bps=0.0))
    assert skipped["ok"] is True
    first = skipped["months"][0]
    assert first["formation_date"] == "2020-02-29"
    assert first["holding_date"] == "2020-03-31"
    assert first["longs"] == ["A"]
    assert first["shorts"] == ["E"]
    assert first["gross_return"] == pytest.approx(0.03)


def test_industry_cash_flatten_charges_turnover() -> None:
    panel = _five_groups(
        ["2020-01-31", "2020-02-29", "2020-03-31"],
        {
            "A": [0.10, 0.04, 0.02],
            "B": [0.05, 0.01, 0.00],
            "C": [0.00, 0.00, 0.00],
            "D": [-0.05, -0.01, 0.00],
            "E": [-0.10, -0.02, 0.00],
        },
    )
    panel.extend(
        [
            _row("2020-04-30", "A", 0.01),
            _row("2020-04-30", "B", 0.00),
            _row("2020-04-30", "C", -0.01),
            _row("2020-05-31", "A", 0.03),
            _row("2020-05-31", "B", 0.00),
            _row("2020-05-31", "C", -0.01),
        ]
    )
    result = run_industry_study(panel, StudySpec(lookback=1, skip=0, trading_cost_bps=10.0, annual_borrow_bps=0.0))
    may = next(row for row in result["months"] if row["holding_date"] == "2020-05-31")
    assert may["action"] == "cash_insufficient_groups"
    assert may["weights"] == {}
    assert may["turnover"] == pytest.approx(1.0)
    assert may["trading_cost"] == pytest.approx(0.001)


def test_sources_tenant_fail_closed_and_path_tickers_rejected(tmp_path: Path) -> None:
    closed = load_driver_study_daily_bars("SPY", as_of="2020-02-14")
    assert closed["status"] == "unavailable"
    assert closed["reason"] == "tenant_scope_required"
    assert closed["authorized"] is False
    assert closed["dates"] == []
    compact = tmp_path / "compact"
    _write_parquet(
        compact / "eod_extra" / "SPY.parquet",
        [{"date": "2020-02-14", "close": 10.0, "adjusted_close": 10.0}],
    )
    escaped = load_driver_study_daily_bars(
        "../../SPY",
        as_of="2020-02-14",
        data_scope={"compact_dir": str(compact)},
        audience=AUDIENCE_TENANT,
    )
    assert escaped["status"] == "rejected"
    assert escaped["dates"] == []
    operator_closed = load_driver_study_daily_bars("SPY", as_of="2020-02-14", audience=AUDIENCE_OPERATOR)
    assert operator_closed["authorized"] is False
    assert operator_closed["dates"] == []


def test_uso_missing_is_not_replaced_and_wti_is_rejected(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    _write_parquet(
        compact / "eod_extra" / "XLE.parquet",
        [{"date": "2020-02-14", "close": 50.0, "adjusted_close": 50.0}],
    )
    _write_parquet(
        compact / "eod_extra" / "WTI.parquet",
        [{"date": "2020-02-14", "close": 2.0, "adjusted_close": 2.0}],
    )
    uso = load_driver_study_daily_bars(
        "USO", as_of="2020-02-14", data_scope={"compact_dir": str(compact)}, audience=AUDIENCE_OPERATOR
    )
    wti = load_driver_study_daily_bars(
        "WTI", as_of="2020-02-14", data_scope={"compact_dir": str(compact)}, audience=AUDIENCE_OPERATOR
    )
    assert uso["status"] == "unavailable"
    assert uso["reason"] == "uso_missing_not_wti_spot"
    assert uso["values"] == []
    assert wti["status"] == "rejected"
    assert wti["reason"] == "false_oil_proxy_rejected"


# --- Material defects: required contract ----------------------------------------


def test_missing_driver_session_must_not_splice_close_returns() -> None:
    """Vary driver returns so beta is identified independently of the intercept.
    Stock follows the driver except for a Thursday +10% jump. Missing driver
    Thursday invalidates both Thursday and Friday one-session driver returns.
    """
    dates = _bdays(50)
    driver_r = [0.75 + 0.11 * (i % 7) for i in range(49)]
    stock_r = list(driver_r)
    market_r = [0.1 * ((i % 5) - 2) for i in range(49)]
    thu = "2020-01-09"
    thu_ret_idx = dates.index(thu) - 1
    stock_r[thu_ret_idx] = 10.0
    stock = _series("AAA", dates, _closes(stock_r, 100.0))
    market = _series("SPY", dates, _closes(market_r, 200.0), series_kind="index_level", price_basis="index_level")
    driver = _series("XLE", dates, _closes(driver_r, 50.0), series_kind="price_proxy")
    full = run_driver_study(stock, market, [driver], frequency="daily", min_obs=20, rolling_window=20, hac_lags=1)
    keep = [i for i, day in enumerate(dates) if day != thu]
    gapped_driver = _series(
        "XLE",
        [dates[i] for i in keep],
        [_closes(driver_r, 50.0)[i] for i in keep],
        series_kind="price_proxy",
    )
    gapped = run_driver_study(
        stock, market, [gapped_driver], frequency="daily", min_obs=20, rolling_window=20, hac_lags=1
    )
    row = gapped["exposures"][0]
    assert row["status"] == "ok"
    # Required: the invalid Thursday/Friday pair is excluded, not spliced.
    assert row["exposure_per_1pct"] == pytest.approx(1.0, abs=0.05)
    assert row["limits"]["n_gap_returns"] >= 1
    assert full["status"] == "ok"


def test_holdout_lag_is_previous_session_not_previous_matched_row() -> None:
    dates = _bdays(80)
    rng = np.random.default_rng(8)
    market = rng.normal(0.0, 0.2, size=80)
    driver = rng.normal(0.0, 0.3, size=80)
    stock = 0.05 * market + rng.normal(0.0, 0.05, size=80)
    driver[20] = 8.0
    stock[21] = 8.0
    stock_s = _series("AAA", dates, stock.tolist(), value_kind="return", return_unit="percent")
    market_s = _series(
        "SPY", dates, market.tolist(), value_kind="return", return_unit="percent", series_kind="index_level"
    )
    driver_s = _series(
        "XLE", dates, driver.tolist(), value_kind="return", return_unit="percent", series_kind="price_proxy"
    )
    full = run_driver_study(stock_s, market_s, [driver_s], frequency="daily", min_obs=40, rolling_window=40, hac_lags=1)
    keep_dates = [day for i, day in enumerate(dates) if i != 20]
    gapped_driver = _series(
        "XLE",
        keep_dates,
        [float(driver[i]) for i in range(80) if i != 20],
        value_kind="return",
        return_unit="percent",
        series_kind="price_proxy",
    )
    gapped = run_driver_study(
        stock_s, market_s, [gapped_driver], frequency="daily", min_obs=40, rolling_window=40, hac_lags=1
    )
    assert full["exposures"][0]["holdout"]["model_beta_driver_lag"] == pytest.approx(0.94, abs=0.12)
    # Dropping the shock session must remove the outcome at day 21 from
    # the lag fit, not relabel day 19 as its prior session. Independent OLS
    # over the exact chronological valid-pair indices tests the coefficient.
    pairs = [i for i in range(1, len(dates)) if i not in {20, 21}]
    n_train = len(pairs) - int(np.floor(len(pairs) * 0.30))
    train: Any = np.asarray(pairs[:n_train], dtype=int)
    design = np.column_stack((np.ones(len(train)), market[train - 1], driver[train - 1]))
    expected = np.linalg.lstsq(design, stock[train], rcond=None)[0][2]
    holdout = gapped["exposures"][0]["holdout"]
    assert holdout["n_lagged"] == len(pairs)
    assert holdout["n_train"] == n_train
    assert holdout["model_beta_driver_lag"] == pytest.approx(expected, abs=1e-6)


def test_weekly_resample_of_daily_returns_must_compound() -> None:
    """Vary Monday returns by week; Friday is zero so last-day sampling fails."""
    dates = _bdays(90)
    driver: list[float] = []
    stock: list[float] = []
    market: list[float] = []
    rng = np.random.default_rng(2)
    for day in dates:
        stamp = date.fromisoformat(day)
        shock = 0.4 + 0.15 * (stamp.isocalendar().week % 7) if stamp.weekday() == 0 else 0.0
        driver.append(shock)
        stock.append(shock)
        market.append(float(rng.normal(0.0, 0.05)))
    result = run_driver_study(
        _series("AAA", dates, stock, value_kind="return", return_unit="percent"),
        _series("SPY", dates, market, value_kind="return", return_unit="percent", series_kind="index_level"),
        [_series("XLE", dates, driver, value_kind="return", return_unit="percent", series_kind="price_proxy")],
        frequency="weekly",
        min_obs=8,
        rolling_window=10,
        hac_lags=1,
    )
    row = result["exposures"][0]
    assert row["status"] == "ok"
    assert row["exposure_per_1pct"] == pytest.approx(1.0, abs=0.05)


def test_partial_week_as_of_wednesday_is_labeled_or_excluded() -> None:
    dates = _bdays(100)
    rng = np.random.default_rng(3)
    market_r = rng.normal(0.0, 0.4, size=99)
    driver_r = rng.normal(0.0, 0.5, size=99)
    stock_r = 0.3 * market_r + 0.6 * driver_r
    stock = _series("AAA", dates, _closes(stock_r.tolist()))
    market = _series(
        "SPY", dates, _closes(market_r.tolist(), 200.0), series_kind="index_level", price_basis="index_level"
    )
    driver = _series("XLE", dates, _closes(driver_r.tolist(), 50.0), series_kind="price_proxy")
    as_of = "2020-05-13"  # Wednesday
    assert date.fromisoformat(as_of).weekday() == 2
    result = run_driver_study(
        stock, market, [driver], frequency="weekly", as_of=as_of, min_obs=8, rolling_window=10, hac_lags=1
    )
    row = result["exposures"][0]
    caveats = " ".join(result["caveats"] + row.get("caveats", [])).lower()
    sample_end = row.get("sample_end")
    labeled = "partial" in caveats
    excluded = sample_end is not None and date.fromisoformat(sample_end).weekday() == 4
    assert labeled or excluded
    assert sample_end != as_of or labeled


def test_malformed_date_suffix_is_invalid() -> None:
    dates = _bdays(45)
    rng = np.random.default_rng(5)
    market = rng.normal(0.0, 0.3, size=45)
    driver = rng.normal(0.0, 0.4, size=45)
    stock = 0.5 * driver + 0.1 * market
    driver_s = _series(
        "XLE", dates, driver.tolist(), value_kind="return", return_unit="percent", series_kind="price_proxy"
    )
    driver_s["dates"] = list(dates)
    driver_s["dates"][-1] = dates[-1] + " extra"
    result = run_driver_study(
        _series("AAA", dates, stock.tolist(), value_kind="return", return_unit="percent"),
        _series("SPY", dates, market.tolist(), value_kind="return", return_unit="percent", series_kind="index_level"),
        [driver_s],
        frequency="daily",
        min_obs=20,
        rolling_window=20,
    )
    assert result["status"] == "invalid"


def test_industry_malformed_date_suffix_fails_closed() -> None:
    with pytest.raises(IndustryStudyError) as exc:
        parse_monthly_rows([{"date": "2020-01-31xyz", "group": "A", "return": 0.1}])
    assert exc.value.reason == "malformed_date"


def test_mixed_close_and_return_kinds_fail_closed_or_align() -> None:
    dates = _bdays(50)
    closes = _closes([1.0] * 49)
    stock = _series("AAA", dates, closes, value_kind="close")
    market = _series("SPY", dates, closes, value_kind="close", series_kind="index_level")
    driver = _series("XLE", dates, [1.0] * 50, value_kind="return", return_unit="percent", series_kind="price_proxy")
    result = run_driver_study(stock, market, [driver], frequency="daily", min_obs=20, rolling_window=20)
    row = result["exposures"][0]
    assert row["status"] in {"invalid", "unknown", "insufficient"}
    assert row["exposure_per_1pct"] is None


def test_yield_level_against_close_stock_keeps_native_unit() -> None:
    dates = _bdays(60)
    rng = np.random.default_rng(6)
    market_r = rng.normal(0.0, 0.3, size=59)
    yield_level = [2.0]
    stock_r: list[float] = []
    for _ in range(59):
        yield_level.append(yield_level[-1] + float(rng.normal(0.0, 0.05)))
        stock_r.append(2.0 * (yield_level[-1] - yield_level[-2]) + float(rng.normal(0.0, 0.01)))
    result = run_driver_study(
        _series("AAA", dates, _closes(stock_r)),
        _series("SPY", dates, _closes(market_r.tolist(), 200.0), series_kind="index_level", price_basis="index_level"),
        [_series("YLD", dates, yield_level, value_kind="level", series_kind="yield_level", price_basis="unknown")],
        frequency="daily",
        min_obs=20,
        rolling_window=20,
        hac_lags=1,
    )
    row = result["exposures"][0]
    assert row["status"] == "ok"
    assert row["exposure_unit"] == "stock_percent_per_1_native_driver_unit"
    assert row["exposure_per_1pct"] == pytest.approx(2.0, abs=0.15)


def test_industry_global_missing_month_does_not_pair_t_with_t_plus_2() -> None:
    months = ["2020-01-31", "2020-02-29", "2020-04-30", "2020-05-31"]
    panel = _five_groups(
        months,
        {
            "A": [0.10, 0.04, 0.50, 0.01],
            "B": [0.05, 0.01, 0.00, 0.00],
            "C": [0.00, 0.00, 0.00, 0.00],
            "D": [-0.05, -0.01, 0.00, 0.00],
            "E": [-0.10, -0.02, -0.50, 0.00],
        },
    )
    result = run_industry_study(panel, StudySpec(lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0))
    if not result["ok"]:
        assert result["reason"] in {"missing_month", "calendar_gap", "insufficient_history", "no_trading_months"}
        return
    for row in result["months"]:
        formation = date.fromisoformat(row["formation_date"])
        holding = date.fromisoformat(row["holding_date"])
        assert holding == add_months(formation, 1)
        assert row["gross_return"] != pytest.approx(0.50)


def test_industry_terminal_open_book_discloses_flatten_cost() -> None:
    panel = _five_groups(
        ["2020-01-31", "2020-02-29", "2020-03-31"],
        {
            "A": [0.10, 0.04, 0.02],
            "B": [0.05, 0.01, 0.00],
            "C": [0.00, 0.00, 0.00],
            "D": [-0.05, -0.01, 0.00],
            "E": [-0.10, -0.02, 0.00],
        },
    )
    result = run_industry_study(panel, StudySpec(lookback=1, skip=0, trading_cost_bps=10.0, annual_borrow_bps=120.0))
    assert result["ok"] is True
    # The CIO workbench explicitly leaves terminal positions open in the
    # baseline. Require a separate reproducible liquidation sensitivity rather
    # than charging an undisclosed extra trade or silently omitting its cost.
    summary = result["summary"]
    assert summary["terminal_positions_open"] is True
    assert summary["terminal_liquidation_charged"] is False
    assert summary["terminal_open_gross"] == pytest.approx(1.0)
    assert summary["terminal_estimated_liquidation_turnover"] == pytest.approx(1.0)
    flatten_cost = 1.0 * 10.0 / 10000.0
    assert summary["terminal_estimated_liquidation_cost"] == pytest.approx(flatten_cost)
    assert summary["ending_equity_net_after_estimated_close"] == pytest.approx(
        summary["ending_equity_net"] * (1.0 - flatten_cost)
    )


def test_industry_in_memory_duplicate_month_group_fails_closed() -> None:
    panel = _five_groups(
        ["2020-01-31", "2020-02-29"],
        {
            "A": [0.10, 0.04],
            "B": [0.05, 0.01],
            "C": [0.00, 0.00],
            "D": [-0.05, -0.01],
            "E": [-0.10, -0.02],
        },
    )
    panel.append(_row("2020-01-31", "A", -0.99))
    result = run_industry_study(panel, StudySpec(lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0))
    assert result["ok"] is False
    assert result["reason"] in {"duplicate_row", "duplicate_dates"}


def test_industry_etf_loader_does_not_silently_switch_to_adjusted_close(tmp_path: Path) -> None:
    idx = pd.to_datetime(["2020-01-31", "2020-02-28"])
    frame = pd.DataFrame({"close": [10.0, 20.0], "adjusted_close": [10.0, 10.0]}, index=idx)
    frame.index.name = "Date"
    frame.to_parquet(tmp_path / "XLB.parquet")
    panel, source = load_local_sector_etf_monthly(tmp_path, tickers=("XLB",))
    assert source["etf_proxy"] is True
    assert len(panel) == 1
    # Close 10 -> 20 is a +100% price return. adjusted_close stayed 10.
    assert panel[0].ret == pytest.approx(1.0)
    assert source.get("price_basis") in {None, "split_adjusted_close", "close", "price_only"}


def test_sources_complete_friday_month_is_not_flagged_incomplete(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    rows = [
        {"date": "2020-01-31", "close": 10.0, "adjusted_close": 10.0},
        {"date": "2020-02-28", "close": 11.0, "adjusted_close": 11.0},
    ]
    for ticker in ("SPY", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY"):
        _write_parquet(compact / "eod_extra" / f"{ticker}.parquet", rows)
    payload = load_monthly_sector_etf_series(
        as_of="2020-02-28",
        data_scope={"compact_dir": str(compact)},
        audience=AUDIENCE_OPERATOR,
    )
    last = payload["series"]["XLB"]["points"][-1]
    assert last["session_date"] == "2020-02-28"
    assert last["incomplete_trailing_month"] is False
    panel_last = [row for row in payload["panel_rows"] if row["group"] == "XLB"][-1]
    assert panel_last.get("incomplete_trailing_month") is False


def test_sources_incomplete_trailing_month_is_flagged_on_panel_rows(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    rows = [
        {"date": "2020-01-31", "close": 10.0, "adjusted_close": 10.0},
        {"date": "2020-02-14", "close": 11.0, "adjusted_close": 11.0},
    ]
    for ticker in ("SPY", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY"):
        _write_parquet(compact / "eod_extra" / f"{ticker}.parquet", rows)
    payload = load_monthly_sector_etf_series(
        as_of="2020-02-14",
        data_scope={"compact_dir": str(compact)},
        audience=AUDIENCE_OPERATOR,
    )
    point = payload["series"]["XLB"]["points"][-1]
    assert point["incomplete_trailing_month"] is True
    panel_last = [row for row in payload["panel_rows"] if row["group"] == "XLB"][-1]
    assert panel_last.get("incomplete_trailing_month") is True
    assert panel_last.get("return") is None or panel_last.get("incomplete_trailing_month") is True


def test_cached_close_loader_rejects_path_escape(tmp_path: Path) -> None:
    extra = tmp_path / "eod_extra"
    eod = tmp_path / "eod"
    extra.mkdir()
    eod.mkdir()
    idx = pd.to_datetime(["2026-01-02"])
    pd.DataFrame({"close": [10.0]}, index=idx).to_parquet(eod / "SPY.parquet")
    outside = tmp_path.parent / "RT_ESCAPE_OUTSIDE.parquet"
    pd.DataFrame({"close": [7.77]}, index=idx).to_parquet(outside)
    try:
        crossed = load_cached_close_series("../eod/SPY", compact_dir=tmp_path)
        escaped = load_cached_close_series("../../RT_ESCAPE_OUTSIDE", compact_dir=tmp_path)
        assert crossed["status"] != "ok"
        assert crossed["values"] == []
        assert escaped["status"] != "ok"
        assert escaped["values"] == []
    finally:
        if outside.is_file():
            outside.unlink()


def test_cached_close_loader_has_no_tenant_scope_gate() -> None:
    params = inspect.signature(load_cached_close_series).parameters
    # Required for tenant use: either a fail-closed audience/scope gate, or
    # callers must be forbidden from using this helper on tenant routes.
    has_gate = "audience" in params or "data_scope" in params
    default_root = default_compact_dir()
    industry_root = default_etf_cache_dir()
    assert has_gate
    assert default_root.name == "compact"
    assert industry_root.name == "eod_extra"


def test_duplicate_batch_tickers_do_not_inflate_loaded_ok(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    _write_parquet(
        compact / "eod_extra" / "SPY.parquet",
        [{"date": "2020-02-14", "close": 10.0, "adjusted_close": 10.0}],
    )
    payload = load_driver_study_daily_bars_batch(
        ["SPY", "SPY", "spy"],
        as_of="2020-02-14",
        data_scope={"compact_dir": str(compact)},
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["requested_count"] == 3
    assert payload["loaded"] == 1
    assert payload["status"] != "ok" or payload.get("duplicate_tickers")


def _last_weekday(year: int, month: int) -> date:
    if month == 12:
        cursor = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        cursor = date(year, month + 1, 1) - timedelta(days=1)
    while cursor.weekday() >= 5:
        cursor -= timedelta(days=1)
    return cursor


def test_service_keeps_complete_friday_month_when_calendar_end_is_weekend(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    months: list[tuple[int, int]] = []
    year, month = 2019, 1
    for _ in range(14):
        months.append((year, month))
        month += 1
        if month == 13:
            month = 1
            year += 1
    assert months[-1] == (2020, 2)
    assert _last_weekday(2020, 2) == date(2020, 2, 28)
    for idx, ticker in enumerate(("SPY", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY")):
        rows = []
        close = 40.0 + idx
        for year, month in months:
            # Distinct cross-sectional returns make the long/short quintiles
            # identifiable rather than asking the engine to trade identical ranks.
            close *= 1.002 + 0.001 * idx
            stamp = _last_weekday(year, month).isoformat()
            rows.append({"date": stamp, "close": close, "adjusted_close": close})
        folder = compact / "eod_extra"
        _write_parquet(folder / f"{ticker}.parquet", rows)
    payload = build_industry_study_payload(
        dataset="local_sector_etf_proxy",
        signal="momentum",
        lookback=3,
        skip=0,
        trading_cost_bps=0.0,
        annual_borrow_bps=0.0,
        as_of="2020-02-28",
        data_scope={"compact_dir": str(compact)},
        use_cache=False,
    )
    mapping = payload.get("mapping") or {}
    assert "2020-02" in (mapping.get("months") or [])
    assert payload.get("ok") is True


def test_service_as_of_suffix_is_invalid(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    _write_parquet(
        compact / "eod_extra" / "SPY.parquet",
        [{"date": "2020-02-28", "close": 10.0, "adjusted_close": 10.0}],
    )
    payload = build_driver_study_payload(
        frequency="daily",
        as_of="2020-02-28 extra",
        data_scope={"compact_dir": str(compact)},
        use_cache=False,
    )
    assert payload["status"] == "invalid"


def test_tenant_unavailable_helpers_expose_no_operator_artifacts() -> None:
    driver = tenant_driver_studies_unavailable()
    industry = tenant_industry_study_unavailable()
    assert driver["authorized"] is False
    assert driver["exposures"] == []
    assert driver["private_artifacts"] == []
    assert industry["authorized"] is False
    blob = str(driver) + str(industry)
    assert "eodhd" not in blob
    assert "XLE" not in blob
    assert "CVX" not in blob
