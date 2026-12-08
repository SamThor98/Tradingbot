"""Stage 2 mask and the one-row check must accept the same bars."""

from __future__ import annotations

import numpy as np
import pandas as pd

from stage_analysis import add_indicators, is_stage_2, stage2_mask


def _ohlcv(n: int, seed: int, *, drift: float = 0.001, vol: float = 0.01, start: float = 50.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = start * np.cumprod(1.0 + rng.normal(drift, vol, n))
    high = np.maximum(close * (1.0 + np.abs(rng.normal(0.0, 0.004, n))), close)
    low = np.minimum(close * (1.0 - np.abs(rng.normal(0.0, 0.004, n))), close)
    volume = rng.integers(100_000, 3_000_000, n).astype(float)
    index = pd.bdate_range("2019-01-02", periods=n)
    return pd.DataFrame(
        {"open": close, "high": high, "low": low, "close": close, "volume": volume},
        index=index,
    )


def test_stage2_mask_matches_every_prefix() -> None:
    frame = _ohlcv(120, seed=7, drift=0.003, vol=0.007, start=80.0)
    mask = stage2_mask(frame)
    assert len(mask) == len(frame)
    for idx in range(len(frame)):
        assert bool(mask[idx]) is is_stage_2(frame.iloc[: idx + 1])


def test_indicated_prefix_matches_a_fresh_frame() -> None:
    raw = _ohlcv(90, seed=3, drift=0.002)
    indicated = add_indicators(raw)
    for idx in range(0, len(raw), 7):
        assert is_stage_2(raw.iloc[: idx + 1]) is is_stage_2(indicated.iloc[: idx + 1])


def test_tail_slice_is_recomputed_instead_of_trusting_old_averages() -> None:
    raw = _ohlcv(160, seed=11, drift=0.004, vol=0.006)
    indicated = add_indicators(raw)
    tail_raw = raw.iloc[40:]
    tail_indicated = indicated.iloc[40:]
    assert is_stage_2(tail_raw) is is_stage_2(tail_indicated)
    assert bool(stage2_mask(tail_raw)[-1]) is is_stage_2(tail_raw)


def test_overrides_apply_to_the_mask_and_the_one_row_check() -> None:
    frame = _ohlcv(80, seed=5, drift=0.01, vol=0.004, start=30.0)
    mask = stage2_mask(frame, pct_min_override=0.5, sma_upward_days_override=5)
    assert bool(mask[-1]) is is_stage_2(frame, pct_min_override=0.5, sma_upward_days_override=5)


def test_empty_and_short_frames_are_false() -> None:
    empty = _ohlcv(10, seed=1).iloc[0:0]
    assert stage2_mask(empty).size == 0
    assert is_stage_2(empty) is False
    short = _ohlcv(10, seed=2)
    assert stage2_mask(short).sum() == 0
    assert is_stage_2(short) is False
