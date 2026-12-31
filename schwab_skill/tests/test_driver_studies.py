"""Deterministic tests for the pure CIO driver-study engine."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from core.driver_studies import (
    KIND_PRICE_PROXY,
    KIND_UNKNOWN,
    SCHEMA_KEYS,
    STATUS_INSUFFICIENT,
    STATUS_INVALID,
    STATUS_OK,
    STATUS_UNKNOWN,
    load_cached_close_series,
    local_driver_catalog,
    run_driver_study,
)


def _bdays(n: int, start: date = date(2020, 1, 2)) -> list[str]:
    out: list[str] = []
    day = start
    while len(out) < n:
        if day.weekday() < 5:
            out.append(day.isoformat())
        day += timedelta(days=1)
    return out


def _series(
    series_id: str,
    dates: list[str],
    values: list[float],
    *,
    value_kind: str = "return",
    series_kind: str = "equity_price",
    frequency: str = "daily",
    return_unit: str = "percent",
    price_basis: str = "split_adjusted_close",
    source: str = "synthetic",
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
        "source": source,
    }


def _closes_from_returns(returns_pct: np.ndarray, start: float = 100.0) -> list[float]:
    prices = [start]
    for ret in returns_pct:
        prices.append(prices[-1] * (1.0 + float(ret) / 100.0))
    return prices


def _synthetic_panel(
    n: int = 120,
    *,
    driver_beta: float = 0.80,
    market_beta: float = 0.40,
    seed: int = 7,
    lag_driver: bool = False,
) -> tuple[list[str], dict[str, Any], dict[str, Any], dict[str, Any]]:
    rng = np.random.default_rng(seed)
    dates = _bdays(n)
    market = rng.normal(0.0, 1.0, size=n)
    driver = rng.normal(0.0, 1.2, size=n)
    noise = rng.normal(0.0, 0.15, size=n)
    stock = market_beta * market + noise
    if lag_driver:
        stock[1:] = stock[1:] + driver_beta * driver[:-1]
    else:
        stock = stock + driver_beta * driver
    stock_s = _series("AAA", dates, stock.tolist(), series_kind="equity_price")
    market_s = _series("SPY", dates, market.tolist(), series_kind="index_level", price_basis="index_level")
    driver_s = _series(
        "XLE",
        dates,
        driver.tolist(),
        series_kind=KIND_PRICE_PROXY,
        price_basis="split_adjusted_close",
    )
    driver_s["proxy_for"] = "energy_equity_basket"
    driver_s["not_equivalent_to"] = "crude_physical_spot"
    return dates, stock_s, market_s, driver_s


def test_schema_keys_and_positive_exposure() -> None:
    _, stock, market, driver = _synthetic_panel()
    result = run_driver_study(stock, market, [driver], frequency="daily", rolling_window=40, min_obs=40)
    for key in SCHEMA_KEYS:
        assert key in result
    assert result["status"] == STATUS_OK
    assert result["frequency"] == "daily"
    assert result["source"]["engine"] == "driver_studies_v1"
    assert result["period"]["n_matched"] >= 40
    assert result["period"]["start"]
    assert result["period"]["end"]
    row = result["exposures"][0]
    assert row["status"] == STATUS_OK
    assert row["exposure_per_1pct"] == pytest.approx(0.80, abs=0.08)
    assert row["ci95_low"] < row["exposure_per_1pct"] < row["ci95_high"]
    assert row["partial_r2"] > 0.5
    assert row["holdout"]["status"] == STATUS_OK
    assert row["holdout"]["fit"] == "training_only"
    assert row["holdout"]["rmse_baseline"] is not None
    assert row["holdout"]["rmse_lagged_driver"] is not None
    assert row["rolling"]
    assert any("causal" in item.lower() or "association" in item.lower() for item in result["caveats"])
    assert any("alpha" in item.lower() for item in result["caveats"])


def test_negative_sign_is_recovered() -> None:
    _, stock, market, driver = _synthetic_panel(driver_beta=-0.55, seed=11)
    result = run_driver_study(stock, market, [driver], frequency="daily", min_obs=40, rolling_window=40)
    exposure = result["exposures"][0]["exposure_per_1pct"]
    assert exposure == pytest.approx(-0.55, abs=0.08)
    assert exposure < 0


def test_scale_driver_returns_halves_exposure() -> None:
    _, stock, market, driver = _synthetic_panel(seed=13)
    base = run_driver_study(stock, market, [driver], frequency="daily", min_obs=40, rolling_window=40)
    scaled = dict(driver)
    scaled["values"] = [float(v) * 2.0 for v in driver["values"]]
    doubled = run_driver_study(stock, market, [scaled], frequency="daily", min_obs=40, rolling_window=40)
    assert doubled["exposures"][0]["exposure_per_1pct"] == pytest.approx(
        base["exposures"][0]["exposure_per_1pct"] / 2.0,
        abs=0.04,
    )


def test_lagged_driver_holdout_beats_market_lag_baseline() -> None:
    _, stock, market, driver = _synthetic_panel(n=160, driver_beta=0.90, market_beta=0.05, seed=17, lag_driver=True)
    result = run_driver_study(stock, market, [driver], frequency="daily", min_obs=40, rolling_window=40)
    row = result["exposures"][0]
    assert abs(row["exposure_per_1pct"]) < 0.25
    holdout = row["holdout"]
    assert holdout["status"] == STATUS_OK
    assert holdout["rmse_lagged_driver"] < holdout["rmse_baseline"]
    assert holdout["error_reduction"] > 0
    assert holdout["model_beta_driver_lag"] == pytest.approx(0.90, abs=0.12)


def test_as_of_excludes_future_and_future_mutation_does_not_change_fit() -> None:
    dates, stock, market, driver = _synthetic_panel(n=120, seed=19)
    cutoff = dates[89]
    first = run_driver_study(stock, market, [driver], frequency="daily", as_of=cutoff, min_obs=40, rolling_window=40)
    mutated_stock = dict(stock)
    mutated_values = list(stock["values"])
    for idx in range(90, len(mutated_values)):
        mutated_values[idx] = 50.0
    mutated_stock["values"] = mutated_values
    second = run_driver_study(
        mutated_stock, market, [driver], frequency="daily", as_of=cutoff, min_obs=40, rolling_window=40
    )
    assert first["period"]["end"] <= cutoff
    assert first["exposures"][0]["sample_end"] <= cutoff
    assert first["exposures"][0]["exposure_per_1pct"] == second["exposures"][0]["exposure_per_1pct"]
    assert first["exposures"][0]["n"] == second["exposures"][0]["n"]
    leaked = run_driver_study(mutated_stock, market, [driver], frequency="daily", min_obs=40, rolling_window=40)
    assert leaked["exposures"][0]["exposure_per_1pct"] != first["exposures"][0]["exposure_per_1pct"]


def test_holdout_coefficients_are_training_only() -> None:
    dates, stock, market, driver = _synthetic_panel(n=120, seed=23, lag_driver=True, driver_beta=0.7)
    base = run_driver_study(stock, market, [driver], frequency="daily", min_obs=40, rolling_window=40)
    holdout = base["exposures"][0]["holdout"]
    test_start = holdout["test_start"]
    mutated = dict(stock)
    values = list(stock["values"])
    for idx, day in enumerate(dates):
        if day >= test_start:
            values[idx] = values[idx] + 25.0
    mutated["values"] = values
    after = run_driver_study(mutated, market, [driver], frequency="daily", min_obs=40, rolling_window=40)
    after_holdout = after["exposures"][0]["holdout"]
    assert after_holdout["model_beta_driver_lag"] == holdout["model_beta_driver_lag"]
    assert after_holdout["baseline_beta_market_lag"] == holdout["baseline_beta_market_lag"]
    assert after_holdout["rmse_lagged_driver"] != holdout["rmse_lagged_driver"]


def test_rolling_windows_do_not_use_future_points() -> None:
    dates, stock, market, driver = _synthetic_panel(n=100, seed=29)
    base = run_driver_study(stock, market, [driver], frequency="daily", min_obs=40, rolling_window=40)
    rolling = base["exposures"][0]["rolling"]
    assert rolling[0]["n"] == 40
    assert rolling[-1]["end"] == dates[-1]
    pivot = rolling[5]["end"]
    mutated = dict(stock)
    values = list(stock["values"])
    for idx, day in enumerate(dates):
        if day > pivot:
            values[idx] = -40.0
    mutated["values"] = values
    after = run_driver_study(mutated, market, [driver], frequency="daily", min_obs=40, rolling_window=40)
    before_rows = [row for row in rolling if row["end"] <= pivot]
    after_rows = [row for row in after["exposures"][0]["rolling"] if row["end"] <= pivot]
    assert [row["exposure_per_1pct"] for row in before_rows] == [row["exposure_per_1pct"] for row in after_rows]
    assert after["exposures"][0]["rolling"][-1]["exposure_per_1pct"] != rolling[-1]["exposure_per_1pct"]


def test_unknown_kind_and_missing_series_stay_unknown() -> None:
    _, stock, market, driver = _synthetic_panel(n=80, seed=31)
    unknown_driver = dict(driver)
    unknown_driver["series_kind"] = KIND_UNKNOWN
    result = run_driver_study(stock, market, [unknown_driver], frequency="daily", min_obs=40)
    assert result["status"] == STATUS_UNKNOWN
    assert result["exposures"][0]["status"] == STATUS_UNKNOWN
    assert result["exposures"][0]["exposure_per_1pct"] is None
    missing = run_driver_study(stock, market, [{"id": "ZZZ"}], frequency="daily")
    assert missing["status"] == STATUS_UNKNOWN
    assert missing["exposures"][0]["exposure_per_1pct"] is None
    empty_market = dict(market)
    empty_market["dates"] = []
    empty_market["values"] = []
    no_market = run_driver_study(stock, empty_market, [driver], frequency="daily")
    assert no_market["status"] == STATUS_UNKNOWN


def test_duplicate_dates_are_invalid() -> None:
    dates, stock, market, driver = _synthetic_panel(n=50, seed=37)
    bad = dict(driver)
    bad["dates"] = list(dates) + [dates[-1]]
    bad["values"] = list(driver["values"]) + [0.1]
    result = run_driver_study(stock, market, [bad], frequency="daily")
    assert result["status"] == STATUS_INVALID
    assert result["exposures"] == []


def test_missing_and_nonfinite_are_dropped_without_fill() -> None:
    dates, stock, market, driver = _synthetic_panel(n=90, seed=41)
    gapped = dict(driver)
    gapped_dates = list(dates)
    gapped_values = list(driver["values"])
    drop_day = dates[20]
    keep = [i for i, day in enumerate(gapped_dates) if day != drop_day]
    gapped["dates"] = [gapped_dates[i] for i in keep]
    gapped["values"] = [gapped_values[i] for i in keep]
    dropped = run_driver_study(stock, market, [gapped], frequency="daily", min_obs=40, rolling_window=40)
    filled = dict(driver)
    filled_values = list(driver["values"])
    filled_values[20] = filled_values[19]
    filled["values"] = filled_values
    filled_result = run_driver_study(stock, market, [filled], frequency="daily", min_obs=40, rolling_window=40)
    assert dropped["exposures"][0]["n"] == filled_result["exposures"][0]["n"] - 1
    assert dropped["exposures"][0]["counts"]["driver_unmatched"] >= 0
    assert dropped["exposures"][0]["exposure_per_1pct"] != filled_result["exposures"][0]["exposure_per_1pct"]

    nan_driver = dict(driver)
    nan_values = list(driver["values"])
    nan_values[15] = float("nan")
    nan_driver["values"] = nan_values
    nan_result = run_driver_study(stock, market, [nan_driver], frequency="daily", min_obs=40, rolling_window=40)
    assert nan_result["exposures"][0]["counts"]["driver_missing_or_nonfinite_input"] == 1
    assert nan_result["exposures"][0]["n"] == dropped["exposures"][0]["n"]


def test_close_series_and_weekly_resample() -> None:
    rng = np.random.default_rng(43)
    n = 180
    dates = _bdays(n)
    market_r = rng.normal(0.0, 0.8, size=n - 1)
    driver_r = rng.normal(0.0, 1.0, size=n - 1)
    stock_r = 0.3 * market_r + 0.6 * driver_r + rng.normal(0.0, 0.1, size=n - 1)
    stock = _series("AAA", dates, _closes_from_returns(stock_r), value_kind="close")
    market = _series("SPY", dates, _closes_from_returns(market_r), value_kind="close", series_kind="index_level")
    driver = _series(
        "XLE",
        dates,
        _closes_from_returns(driver_r),
        value_kind="close",
        series_kind=KIND_PRICE_PROXY,
    )
    daily = run_driver_study(stock, market, [driver], frequency="daily", min_obs=40, rolling_window=40)
    assert daily["status"] == STATUS_OK
    assert daily["exposures"][0]["exposure_per_1pct"] == pytest.approx(0.6, abs=0.12)
    weekly = run_driver_study(stock, market, [driver], frequency="weekly", min_obs=20, rolling_window=12)
    assert weekly["frequency"] == "weekly"
    assert weekly["status"] in {STATUS_OK, STATUS_INSUFFICIENT, "partial"}
    if weekly["status"] == STATUS_OK:
        assert weekly["exposures"][0]["n"] < daily["exposures"][0]["n"]
        assert weekly["source"]["stock"]["resampled_from"] == "daily"


def test_short_sample_is_insufficient() -> None:
    _, stock, market, driver = _synthetic_panel(n=20, seed=47)
    result = run_driver_study(stock, market, [driver], frequency="daily", min_obs=40)
    assert result["status"] == STATUS_INSUFFICIENT
    assert result["exposures"][0]["exposure_per_1pct"] is None


def test_local_catalog_distinguishes_proxy_from_spot(tmp_path: Path) -> None:
    catalog = local_driver_catalog(tmp_path / "missing_cache")
    ids = {row["id"] for row in catalog["proxies"]}
    assert "XLE" in ids
    xle = next(row for row in catalog["proxies"] if row["id"] == "XLE")
    assert xle["series_kind"] == KIND_PRICE_PROXY
    assert xle["not_equivalent_to"] == "crude_physical_spot"
    assert xle["available"] is False
    unavailable_ids = {row["id"] for row in catalog["unavailable"]}
    assert "WTI_SPOT" in unavailable_ids
    assert "USO" in unavailable_ids
    tenant = load_cached_close_series("USO", compact_dir=tmp_path / "missing_cache")
    assert tenant["status"] == STATUS_UNKNOWN
    assert tenant["reason"] == "tenant_scope_required"
    assert tenant["values"] == []
    missing = load_cached_close_series(
        "USO",
        compact_dir=tmp_path / "missing_cache",
        audience="operator",
    )
    assert missing["status"] == STATUS_UNKNOWN
    assert missing["reason"] == "local_cache_missing"
    assert missing["values"] == []


def test_load_cached_close_series_reads_local_parquet_only(tmp_path: Path) -> None:
    pd = pytest.importorskip("pandas")
    extra = tmp_path / "eod_extra"
    extra.mkdir()
    idx = pd.to_datetime(["2026-12-28", "2026-12-29"])
    frame = pd.DataFrame({"close": [10.0, 10.5]}, index=idx)
    frame.index.name = "Date"
    frame.to_parquet(extra / "XLE.parquet")
    loaded = load_cached_close_series("XLE", compact_dir=tmp_path, audience="operator")
    assert loaded["status"] == STATUS_OK
    assert loaded["authorized"] is True
    assert loaded["series_kind"] == KIND_PRICE_PROXY
    assert loaded["price_basis"] == "split_adjusted_close"
    assert loaded["not_equivalent_to"] == "crude_physical_spot"
    assert loaded["dates"] == ["2026-12-28", "2026-12-29"]
    assert loaded["values"] == [10.0, 10.5]
    assert loaded["source"] == "eodhd_compact_local"


def test_malformed_date_suffix_is_invalid() -> None:
    dates, stock, market, driver = _synthetic_panel(n=50, seed=51)
    bad = dict(driver)
    bad_dates = list(dates)
    bad_dates[-1] = dates[-1] + " extra"
    bad["dates"] = bad_dates
    result = run_driver_study(stock, market, [bad], frequency="daily", min_obs=20, rolling_window=20)
    assert result["status"] == STATUS_INVALID


def test_missing_close_session_does_not_splice_returns() -> None:
    dates = _bdays(60)
    driver_r = np.array([1.0 + 0.2 * ((i % 4) - 1.5) for i in range(59)])
    stock_r = driver_r.copy()
    market_r = np.array([0.1 * ((i % 5) - 2) for i in range(59)])
    stock_r[3] = 10.0
    stock = _series("AAA", dates, _closes_from_returns(stock_r), value_kind="close")
    market = _series(
        "SPY",
        dates,
        _closes_from_returns(market_r, start=200.0),
        value_kind="close",
        series_kind="index_level",
        price_basis="index_level",
    )
    drop_day = dates[4]
    keep = [i for i, day in enumerate(dates) if day != drop_day]
    driver = _series(
        "XLE",
        [dates[i] for i in keep],
        [_closes_from_returns(driver_r, start=50.0)[i] for i in keep],
        value_kind="close",
        series_kind=KIND_PRICE_PROXY,
    )
    result = run_driver_study(stock, market, [driver], frequency="daily", min_obs=20, rolling_window=20, hac_lags=1)
    row = result["exposures"][0]
    assert row["status"] == STATUS_OK
    assert row["exposure_per_1pct"] == pytest.approx(1.0, abs=0.05)
    assert row["limits"]["n_gap_returns"] >= 1
    assert row["n"] <= 57


def test_holdout_lag_drops_missing_prior_session() -> None:
    dates, stock, market, driver = _synthetic_panel(n=90, seed=53, lag_driver=True, driver_beta=0.85)
    full = run_driver_study(stock, market, [driver], frequency="daily", min_obs=40, rolling_window=40, hac_lags=1)
    drop_day = dates[20]
    gapped = dict(driver)
    keep = [i for i, day in enumerate(dates) if day != drop_day]
    gapped["dates"] = [dates[i] for i in keep]
    gapped["values"] = [driver["values"][i] for i in keep]
    after = run_driver_study(stock, market, [gapped], frequency="daily", min_obs=40, rolling_window=40, hac_lags=1)
    full_beta = full["exposures"][0]["holdout"]["model_beta_driver_lag"]
    after_holdout = after["exposures"][0]["holdout"]
    assert full_beta == pytest.approx(0.85, abs=0.12)
    assert after_holdout["dropped_missing_prior_session"] >= 1
    assert after_holdout["n_lagged"] < full["exposures"][0]["holdout"]["n_lagged"]
    assert after_holdout["model_beta_driver_lag"] == pytest.approx(full_beta, abs=0.20)


def test_weekly_resample_compounds_daily_returns() -> None:
    dates = _bdays(90)
    driver: list[float] = []
    stock: list[float] = []
    market: list[float] = []
    rng = np.random.default_rng(59)
    for idx, day in enumerate(dates):
        weekday = date.fromisoformat(day).weekday()
        shock = 1.0 if weekday == 0 else 0.0
        scale = 1.0 + 0.15 * ((idx // 5) % 3)
        driver.append(shock * scale)
        stock.append(shock * scale)
        market.append(float(rng.normal(0.0, 0.05)))
    result = run_driver_study(
        _series("AAA", dates, stock, value_kind="return", return_unit="percent"),
        _series("SPY", dates, market, value_kind="return", return_unit="percent", series_kind="index_level"),
        [_series("XLE", dates, driver, value_kind="return", return_unit="percent", series_kind=KIND_PRICE_PROXY)],
        frequency="weekly",
        min_obs=8,
        rolling_window=10,
        hac_lags=1,
    )
    row = result["exposures"][0]
    assert row["status"] == STATUS_OK
    assert row["exposure_per_1pct"] == pytest.approx(1.0, abs=0.05)


def test_partial_week_as_of_wednesday_is_excluded() -> None:
    dates = _bdays(100)
    rng = np.random.default_rng(61)
    market_r = rng.normal(0.0, 0.4, size=99)
    driver_r = rng.normal(0.0, 0.5, size=99)
    stock_r = 0.3 * market_r + 0.6 * driver_r
    stock = _series("AAA", dates, _closes_from_returns(stock_r), value_kind="close")
    market = _series(
        "SPY",
        dates,
        _closes_from_returns(market_r, start=200.0),
        value_kind="close",
        series_kind="index_level",
        price_basis="index_level",
    )
    driver = _series(
        "XLE",
        dates,
        _closes_from_returns(driver_r, start=50.0),
        value_kind="close",
        series_kind=KIND_PRICE_PROXY,
    )
    as_of = "2020-05-13"
    result = run_driver_study(
        stock, market, [driver], frequency="weekly", as_of=as_of, min_obs=8, rolling_window=10, hac_lags=1
    )
    row = result["exposures"][0]
    assert row["sample_end"] is not None
    assert date.fromisoformat(row["sample_end"]).weekday() == 4
    assert row["sample_end"] != as_of


def test_cached_close_loader_rejects_path_escape_and_tenant_default(tmp_path: Path) -> None:
    pd = pytest.importorskip("pandas")
    extra = tmp_path / "eod_extra"
    eod = tmp_path / "eod"
    extra.mkdir()
    eod.mkdir()
    idx = pd.to_datetime(["2026-01-02"])
    pd.DataFrame({"close": [10.0]}, index=idx).to_parquet(eod / "SPY.parquet")
    crossed = load_cached_close_series("../eod/SPY", compact_dir=tmp_path, audience="operator")
    escaped = load_cached_close_series("../../RT_ESCAPE_OUTSIDE", compact_dir=tmp_path, audience="operator")
    tenant = load_cached_close_series("SPY", compact_dir=tmp_path)
    assert crossed["status"] != STATUS_OK
    assert crossed["values"] == []
    assert escaped["status"] != STATUS_OK
    assert escaped["values"] == []
    assert tenant["reason"] == "tenant_scope_required"
    assert tenant["values"] == []
