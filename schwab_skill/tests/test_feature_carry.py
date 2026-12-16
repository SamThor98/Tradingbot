"""Feature carry: three trading sessions by default, unlimited only in legacy mode."""

from __future__ import annotations

import numpy as np
import pandas as pd

from research.feature_carry import CARRY_LIMIT_SESSIONS, carry_feature
from research.paper_book_ablation import assemble_study
from research.paper_book_clean_replay import _ffill


def _old_unlimited(values: np.ndarray) -> np.ndarray:
    """The previous forward-fill, copied here so legacy mode can be checked against it."""
    out = np.array(values, dtype=np.float64, copy=True)
    last = np.nan
    seen = False
    for i, value in enumerate(out):
        if np.isfinite(value):
            last = float(value)
            seen = True
        elif seen:
            out[i] = last
    return out


def test_legacy_ffill_matches_the_old_unlimited_fill() -> None:
    raw = np.array([1.0, np.nan, np.nan, np.nan, np.nan, np.nan, 2.0, np.nan], dtype=float)
    legacy, age = carry_feature(raw, legacy=True)
    assert np.allclose(legacy, _old_unlimited(raw), equal_nan=True)
    assert np.allclose(legacy, _ffill(raw, legacy=True), equal_nan=True)
    assert age.tolist() == [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 0.0, 1.0]


def test_default_carry_stops_after_three_sessions_and_records_age() -> None:
    raw = np.array([1.0, np.nan, np.nan, np.nan, np.nan, np.nan], dtype=float)
    filled, age = carry_feature(raw, legacy=False)
    assert CARRY_LIMIT_SESSIONS == 3
    assert filled.tolist()[:4] == [1.0, 1.0, 1.0, 1.0]
    assert np.isnan(filled[4]) and np.isnan(filled[5])
    assert age[:4].tolist() == [0.0, 1.0, 2.0, 3.0]
    assert np.isnan(age[4]) and np.isnan(age[5])
    expired = int(np.sum(np.isfinite(_old_unlimited(raw)) & ~np.isfinite(filled)))
    assert expired == 2


def _gapped_etf_frames() -> dict[str, pd.DataFrame]:
    index = pd.bdate_range("2020-01-02", periods=90)
    close = np.linspace(20.0, 40.0, len(index))
    frame = pd.DataFrame(
        {
            "open": close,
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": np.full(len(index), 1_000_000.0),
        },
        index=index,
    )
    # Drop five sessions so the aligned ETF return has a hole longer than 3 days.
    keep = [stamp for i, stamp in enumerate(index) if i not in {70, 71, 72, 73, 74}]
    return {"AAA": frame, "SPY": frame, "XLK": frame.loc[keep]}


def test_study_legacy_mode_keeps_the_old_etf_panel() -> None:
    frames = _gapped_etf_frames()
    calendar = frames["SPY"].index
    common = dict(frames=frames, calendar=calendar, sector_of={"AAA": "XLK"}, etfs=["XLK"], stock_symbols=["AAA"])
    capped = assemble_study(**common, legacy_ffill=False)
    legacy = assemble_study(**common, legacy_ffill=True)
    raw = np.where(capped.etf_r63_age[0] == 0.0, capped.etf_r63[0], np.nan)
    assert np.allclose(legacy.etf_r63[0], _old_unlimited(raw), equal_nan=True)
    assert capped.meta["etf_feature_fill"]["expired_feature_cells"] > 0
    assert legacy.meta["etf_feature_fill"]["expired_feature_cells"] == 0
    assert int(np.sum(np.isfinite(capped.etf_r63))) < int(np.sum(np.isfinite(legacy.etf_r63)))
