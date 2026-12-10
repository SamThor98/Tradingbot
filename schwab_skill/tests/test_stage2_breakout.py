"""Stage 2 breakout research signals: base, breakout volume, volume profile, stop."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from research.paper_book_clean_replay import _features
from research.stage2_breakout import (
    Stage2Spec,
    new_stats,
    point_of_control,
    share_above,
    stage2_signals,
    volume_profile,
)


def _frame(close: np.ndarray, volume: np.ndarray) -> pd.DataFrame:
    idx = pd.bdate_range("2015-01-02", periods=close.size)
    return pd.DataFrame(
        {"open": close, "high": close * 1.01, "low": close * 0.99, "close": close, "volume": volume}, index=idx
    )


def _setup(breakout_volume: float = 3_000_000.0) -> tuple[pd.DataFrame, int]:
    up = 20.0 * np.power(1.004, np.arange(300))
    base = np.full(80, up[-1]) * (1.0 + 0.02 * np.sin(np.arange(80) / 5.0))
    close = np.concatenate([up, base, [base.max() * 1.06], np.full(5, base.max() * 1.06)])
    volume = np.full(close.size, 1_000_000.0)
    t = 380
    volume[t] = breakout_volume
    return _frame(close, volume), t


def _run(frame: pd.DataFrame, spec: Stage2Spec) -> tuple[dict[date, float], dict]:
    stats = new_stats()
    sig = stage2_signals(
        _features(frame), spec, symbol="AAA", fundamentals=None,
        allows=lambda _s, _d: True, window=(date(2000, 1, 1), None), stats=stats,
    )
    return sig, stats


def test_profile_spreads_volume_and_finds_the_heavy_price() -> None:
    edges = np.linspace(0.0, 10.0, 11)
    hist = volume_profile(np.array([10.0, 3.0]), np.array([0.0, 2.0]), np.array([100.0, 50.0]), edges)
    assert np.isclose(hist.sum(), 150.0)
    assert np.isclose(hist[2], 10.0 + 50.0)
    assert point_of_control(np.array([10.0, 3.0]), np.array([0.0, 2.0]), np.array([100.0, 50.0]), 10) == 2.5
    assert np.isclose(share_above(np.array([10.0]), np.array([0.0]), np.array([100.0]), 7.5), 0.25)


def test_breakout_from_a_clean_base_signals_with_a_capped_stop() -> None:
    frame, t = _setup()
    spec = Stage2Spec(use_fundamentals=False, min_dollar_volume=0.0, max_overhead_share=1.0)
    sig, stats = _run(frame, spec)
    day = frame.index[t].date()
    assert day in sig
    close = float(frame["close"].iloc[t])
    assert close * 0.9 - 1e-9 <= sig[day] < close
    assert stats["passed"] == len(sig)


def test_light_volume_and_missing_fundamentals_do_not_pass() -> None:
    frame, t = _setup(breakout_volume=1_200_000.0)
    sig, _ = _run(frame, Stage2Spec(use_fundamentals=False, min_dollar_volume=0.0, max_overhead_share=1.0))
    assert frame.index[t].date() not in sig
    frame, t = _setup()
    sig, stats = _run(frame, Stage2Spec(min_dollar_volume=0.0, max_overhead_share=1.0))
    assert sig == {}
    assert stats["missing_fundamentals"] >= 1
