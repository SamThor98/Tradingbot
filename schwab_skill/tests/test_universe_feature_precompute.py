"""Point-in-time universe feature precompute. Tiny fixtures, no live cache writes."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from core.feature_store import (
    read_features,
    read_labels,
    signal_lab_panel,
    store_status,
    ticker_hub_snapshot,
)
from core.universe_features import compute_ticker_features, feature_partition_path, label_partition_path
from scripts.precompute_universe_features import in_pause_window, main, pause_until_open

CT = ZoneInfo("America/Chicago")


def _bars(n: int = 280, start: str = "2020-01-02", seed: int = 7, drift: float = 0.001) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, periods=n)
    rets = drift + rng.normal(0.0, 0.01, size=n)
    close = 100.0 * np.cumprod(1.0 + rets)
    high = close * 1.01
    low = close * 0.99
    open_ = close * 0.998
    volume = rng.integers(800_000, 1_200_000, size=n).astype(float)
    return pd.DataFrame(
        {
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
            "adjusted_close": close,
        },
        index=idx,
    )


def _write_parquet(path: Path, frame: pd.DataFrame) -> None:
    out = frame.copy()
    out.index.name = "Date"
    path.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(path)


def test_features_are_point_in_time_and_labels_are_research_only() -> None:
    bars = _bars()
    spy = _bars(seed=1, drift=0.0004)
    iwm = _bars(seed=2, drift=0.0003)
    features, labels = compute_ticker_features("AAA", bars, spy_bars=spy, iwm_bars=iwm)
    assert list(features.columns)
    assert features["sma_50"].iloc[48] != features["sma_50"].iloc[48] or pd.isna(features["sma_50"].iloc[48])
    assert pd.notna(features["sma_50"].iloc[49])
    assert pd.isna(features["sma_200"].iloc[198])
    assert pd.notna(features["sma_200"].iloc[199])
    last = features.iloc[-1]
    expected_ret_1 = float(bars["adjusted_close"].iloc[-1] / bars["adjusted_close"].iloc[-2] - 1.0)
    assert last["ret_1"] == pytest.approx(expected_ret_1)
    assert pd.isna(labels["fwd_ret_5"].iloc[-1])
    assert pd.isna(labels["fwd_ret_5"].iloc[-5])
    assert pd.notna(labels["fwd_ret_5"].iloc[-6])
    expected_fwd = float(bars["adjusted_close"].iloc[-1] / bars["adjusted_close"].iloc[-6] - 1.0)
    assert labels["fwd_ret_5"].iloc[-6] == pytest.approx(expected_fwd)
    assert bool(labels["research_only"].iloc[0]) is True
    assert "research-only" in str(labels["label_note"].iloc[0])
    assert "fwd_ret_5" not in features.columns

    mutated = bars.copy()
    future_idx = mutated.index[-1] + pd.offsets.BDay(1)
    mutated.loc[future_idx] = {
        "open": 999.0,
        "high": 1000.0,
        "low": 998.0,
        "close": 999.0,
        "volume": 9_000_000.0,
        "adjusted_close": 999.0,
    }
    features_future, labels_future = compute_ticker_features("AAA", mutated, spy_bars=spy, iwm_bars=iwm)
    prior = features_future.iloc[:-1].reset_index(drop=True)
    original = features.reset_index(drop=True)
    for col in ("ret_1", "sma_50", "sma_200", "atr_pct", "stage2", "rs_spy_20"):
        left = pd.to_numeric(original[col], errors="coerce")
        right = pd.to_numeric(prior[col], errors="coerce")
        pd.testing.assert_series_equal(left, right, check_names=False)
    assert pd.notna(labels_future["fwd_ret_5"].iloc[-6])


def test_missing_benchmark_leaves_relative_strength_unmeasured() -> None:
    features, _labels = compute_ticker_features("AAA", _bars(), spy_bars=None, iwm_bars=None)
    assert features["rs_spy_20"].isna().all()
    assert features["rs_iwm_60"].isna().all()
    assert pd.notna(features["ret_20"].iloc[-1])


def test_pause_window_is_weekday_chicago_afternoon() -> None:
    thursday_open = datetime(2026, 12, 31, 14, 59, tzinfo=CT)
    thursday_pause = datetime(2026, 12, 31, 15, 0, tzinfo=CT)
    thursday_still = datetime(2026, 12, 31, 16, 44, tzinfo=CT)
    thursday_done = datetime(2026, 12, 31, 16, 45, tzinfo=CT)
    saturday = datetime(2027, 1, 2, 15, 30, tzinfo=CT)
    assert in_pause_window(thursday_open) is False
    assert in_pause_window(thursday_pause) is True
    assert in_pause_window(thursday_still) is True
    assert in_pause_window(thursday_done) is False
    assert in_pause_window(saturday) is False
    resume = pause_until_open(thursday_pause)
    assert resume.hour == 16 and resume.minute == 45


def test_reader_fail_closed_and_hub_omits_forward_returns(tmp_path: Path) -> None:
    missing = store_status(tmp_path / "empty")
    assert missing["status"] == "no_data"
    assert missing["message"] == "no data yet"
    snap = ticker_hub_snapshot("AAA", store_dir=tmp_path / "empty")
    assert snap["status"] == "no_data"
    assert snap["features"] is None
    with pytest.raises(ValueError, match="research-only"):
        read_labels("AAA", store_dir=tmp_path / "empty")


def test_precompute_cli_writes_partitions_and_resumes(tmp_path: Path) -> None:
    bar_dir = tmp_path / "bars"
    store_dir = tmp_path / "store"
    spy = _bars(seed=1, drift=0.0004)
    iwm = _bars(seed=2, drift=0.0003)
    aaa = _bars(seed=3, drift=0.0012)
    bbb = _bars(seed=4, drift=0.0008)
    _write_parquet(bar_dir / "SPY.parquet", spy)
    _write_parquet(bar_dir / "IWM.parquet", iwm)
    _write_parquet(bar_dir / "AAA.parquet", aaa)
    _write_parquet(bar_dir / "BBB.parquet", bbb)
    _write_parquet(bar_dir / "ZZZ_old.parquet", aaa)

    rc = main(
        [
            "--bar-dir",
            str(bar_dir),
            "--store-dir",
            str(store_dir),
            "--workers",
            "1",
            "--batch-size",
            "2",
            "--skip-pause",
        ]
    )
    assert rc == 0
    assert feature_partition_path(store_dir, "AAA").is_file()
    assert label_partition_path(store_dir, "AAA").is_file()
    assert not feature_partition_path(store_dir, "ZZZ_OLD").is_file()
    status = store_status(store_dir)
    assert status["status"] == "ready"
    assert status["ticker_count"] >= 2
    features = read_features("AAA", store_dir=store_dir)
    assert len(features) == len(aaa)
    assert "fwd_ret_5" not in features.columns
    labels = read_labels("AAA", store_dir=store_dir, research_only=True)
    assert "fwd_ret_20" in labels.columns
    hub = ticker_hub_snapshot("AAA", store_dir=store_dir)
    assert hub["status"] == "ready"
    assert hub["forward_returns"] is None
    assert hub["features"]["ticker"] == "AAA"
    as_of = str(features["date"].iloc[100])
    pit = ticker_hub_snapshot("AAA", as_of=as_of, store_dir=store_dir)
    assert pit["features"]["date"] == as_of
    panel = signal_lab_panel(["AAA", "BBB"], store_dir=store_dir, include_research_labels=True)
    assert panel["status"] == "ready"
    assert panel["research_only_labels"] is True
    assert "fwd_ret_5" in panel["frame"].columns
    omitted = signal_lab_panel(["AAA"], store_dir=store_dir)
    assert "fwd_ret_5" not in omitted["frame"].columns

    done_before = (store_dir / "done.jsonl").read_text(encoding="utf-8")
    rc2 = main(
        [
            "--bar-dir",
            str(bar_dir),
            "--store-dir",
            str(store_dir),
            "--workers",
            "1",
            "--skip-pause",
        ]
    )
    assert rc2 == 0
    manifest = json.loads((store_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["skipped"] >= 2
    assert manifest["computed"] == 0
    assert manifest["ticker_count"] >= 2
    assert (store_dir / "done.jsonl").read_text(encoding="utf-8") == done_before
    assert (store_dir / "tickers.json").is_file()


def test_short_history_stays_unmeasured_not_zero() -> None:
    features, labels = compute_ticker_features("SHORT", _bars(n=10))
    assert features["sma_50"].isna().all()
    assert features["ret_20"].isna().all()
    assert (features["heavy_up_day"] == False).all()  # noqa: E712
    assert labels["fwd_ret_60"].isna().all()
