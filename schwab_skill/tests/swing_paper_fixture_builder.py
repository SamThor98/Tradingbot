"""Build the recorded swing-paper fixture. Not a test and not a threshold search.

The prices are constructed so a reader can see which gate each name is meant to
hit. They are not market bars and they are not evidence of an edge.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent / "fixtures" / "swing_paper_cases.json.gz"
SESSIONS = 280
BASE_LEN = 40
VOLUME = 1_000_000.0


def _index() -> pd.DatetimeIndex:
    return pd.bdate_range("2024-01-02", periods=SESSIONS)


def _frame_from_parts(
    index: pd.DatetimeIndex,
    ramp_start: float,
    ramp_end: float,
    *,
    base_low: float,
    base_high: float,
    base_close: float,
    signal_open: float,
    signal_high: float,
    signal_low: float,
    signal_close: float,
    signal_volume: float,
    volume: float = VOLUME,
) -> pd.DataFrame:
    ramp_n = SESSIONS - BASE_LEN - 1
    ramp = np.round(np.linspace(ramp_start, ramp_end, ramp_n), 2)
    base_close_v = np.full(BASE_LEN, round(base_close, 2))
    base_high_v = np.full(BASE_LEN, round(base_high, 2))
    base_low_v = np.full(BASE_LEN, round(base_low, 2))
    close = np.concatenate([ramp, base_close_v, [round(signal_close, 2)]])
    high = np.concatenate([ramp + 0.40, base_high_v, [round(signal_high, 2)]])
    low = np.concatenate([np.maximum(ramp - 0.40, 0.50), base_low_v, [round(signal_low, 2)]])
    open_ = close.copy()
    open_[-1] = round(signal_open, 2)
    vol = np.full(SESSIONS, volume)
    vol[-1] = signal_volume
    frame = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": vol},
        index=index,
    )
    # A daily bar has to contain its close.
    frame["high"] = frame[["high", "open", "close"]].max(axis=1)
    frame["low"] = frame[["low", "open", "close"]].min(axis=1)
    return frame


def _trend(index: pd.DatetimeIndex, start: float, end: float) -> pd.DataFrame:
    close = np.round(np.linspace(start, end, len(index)), 2)
    return pd.DataFrame(
        {
            "open": close,
            "high": close + 0.25,
            "low": np.maximum(close - 0.25, 0.50),
            "close": close,
            "volume": 5_000_000.0,
        },
        index=index,
    )


def _rows(frame: pd.DataFrame) -> list[dict[str, float | str]]:
    rows: list[dict[str, float | str]] = []
    for ts, row in frame.iterrows():
        rows.append(
            {
                "date": pd.Timestamp(ts).date().isoformat(),
                "open": round(float(row["open"]), 4),
                "high": round(float(row["high"]), 4),
                "low": round(float(row["low"]), 4),
                "close": round(float(row["close"]), 4),
                "volume": float(row["volume"]),
            }
        )
    return rows


def _scale(frame: pd.DataFrame, factor: float) -> pd.DataFrame:
    out = frame.copy()
    for col in ("open", "high", "low", "close"):
        out[col] = (out[col] * factor).round(4)
    return out


def _position(entry_date: str, entry: float, stop: float) -> dict[str, object]:
    risk = round(entry - stop, 2)
    return {
        "symbol": "HELD",
        "side": "long",
        "entry_date": entry_date,
        "entry_price": entry,
        "stop_price": stop,
        "stop_pct": round(risk / entry, 6),
        "stop_basis": "base_low",
        "target_1r": round(entry + risk, 2),
        "target_2r": round(entry + 2 * risk, 2),
        "base_low": stop + 0.01,
        "base_high": entry - 1,
        "base_days": 15,
        "base_range": 0.05,
        "relative_strength": 0.2,
        "sector_etf": "XLK",
        "sector_rank": 1,
        "sector_count": 2,
        "shares_remaining": 3,
        "status": "open",
        "partial_date": None,
        "partial_price": None,
        "closed_date": None,
        "exit_price": None,
        "exit_kind": None,
        "last_asof": entry_date,
        "last_close": entry,
        "best_close": entry,
    }


def _flat_then(index: pd.DatetimeIndex, entry_at: int, closes: list[float]) -> pd.DataFrame:
    close = np.full(len(index), 100.0)
    close[entry_at:] = 0.0
    # closes[0] is the entry session. Later values follow.
    for offset, price in enumerate(closes):
        close[entry_at + offset] = price
    # Sessions before the entry stay at 100 so the 21-day average exists.
    if entry_at + len(closes) < len(index):
        close[entry_at + len(closes) :] = closes[-1]
    return pd.DataFrame(
        {
            "open": close,
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": VOLUME,
        },
        index=index,
    )


def build_payload() -> dict[str, object]:
    index = _index()
    tight = _frame_from_parts(
        index,
        40,
        98,
        base_low=100,
        base_high=102,
        base_close=101,
        signal_open=103,
        signal_high=104.5,
        signal_low=102.4,
        signal_close=104,
        signal_volume=2_000_000,
    )
    strong = _frame_from_parts(
        index,
        20,
        98,
        base_low=100,
        base_high=102,
        base_close=101,
        signal_open=103,
        signal_high=104.5,
        signal_low=102.4,
        signal_close=104,
        signal_volume=2_000_000,
    )
    band = _frame_from_parts(
        index,
        40,
        98,
        base_low=100,
        base_high=109,
        base_close=105,
        signal_open=109.5,
        signal_high=112,
        signal_low=109.4,
        signal_close=111,
        signal_volume=2_000_000,
    )
    wide = _frame_from_parts(
        index,
        40,
        98,
        base_low=100,
        base_high=113,
        base_close=108,
        signal_open=113.4,
        signal_high=115,
        signal_low=113.2,
        signal_close=114,
        signal_volume=2_000_000,
    )
    cheap = _scale(tight, 1 / 50)
    thin = tight.copy()
    thin["volume"] = 1_000.0
    soft = tight.copy()
    soft.iloc[-1, soft.columns.get_loc("volume")] = VOLUME

    symbols = {
        "RSTRONG": strong,
        "TIGHT": tight,
        "LAG": tight.copy(),
        "BAND": band,
        "WIDE": wide,
        "CHEAP": cheap,
        "THIN": thin,
        "SOFT": soft,
        "XLK": _trend(index, 50, 150),
        "XLE": _trend(index, 80, 85),
    }
    asof = pd.Timestamp(index[-1]).date().isoformat()

    # Exit paths are separate short books. They do not have to pass the entry screen.
    exit_index = pd.bdate_range("2024-06-03", periods=80)
    entry_at = 30
    entry_day = pd.Timestamp(exit_index[entry_at]).date().isoformat()
    partial_closes = [100.0, 130.0, 100.0]
    stop_closes = [100.0, 92.0]
    quiet = [100.0] + [110.0] * 20 + [90.0]
    # Time stop needs a close that never reaches +1R and never tags the stop.
    time_closes = [100.0] + [103.0] * (len(exit_index) - entry_at - 1)
    exits = {
        "partial_then_trail": {
            "asof": pd.Timestamp(exit_index[-1]).date().isoformat(),
            "position": _position(entry_day, 100.0, 90.0),
            "rows": _rows(_flat_then(exit_index, entry_at, partial_closes)),
        },
        "stopped": {
            "asof": pd.Timestamp(exit_index[-1]).date().isoformat(),
            "position": _position(entry_day, 100.0, 93.0),
            "rows": _rows(_flat_then(exit_index, entry_at, stop_closes)),
        },
        "no_trail_before_partial": {
            "asof": pd.Timestamp(exit_index[entry_at + len(quiet) - 1]).date().isoformat(),
            "position": _position(entry_day, 100.0, 80.0),
            "rows": _rows(_flat_then(exit_index, entry_at, quiet)),
        },
        "time_stop": {
            "asof": pd.Timestamp(exit_index[-1]).date().isoformat(),
            "position": _position(entry_day, 100.0, 90.0),
            "rows": _rows(_flat_then(exit_index, entry_at, time_closes)),
        },
    }
    # The quiet path's 2R is 140 when the stop is 80 (R=20). 110 never reaches it.
    # The recorded position from _position(100, 80) has target_2r = 140. Good.
    return {
        "asof": asof,
        "sector_by_symbol": {
            "RSTRONG": "XLK",
            "TIGHT": "XLK",
            "LAG": "XLE",
            "BAND": "XLK",
            "WIDE": "XLK",
            "CHEAP": "XLK",
            "THIN": "XLK",
            "SOFT": "XLK",
        },
        "symbols": {symbol: _rows(frame) for symbol, frame in symbols.items()},
        "exits": exits,
    }


def main() -> None:
    payload = build_payload()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(OUT, "wt") as handle:
        json.dump(payload, handle, separators=(",", ":"))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
