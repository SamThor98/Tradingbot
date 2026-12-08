"""Chart candles from the fast path match the original row walk."""

from __future__ import annotations

import pandas as pd

from webapp.routes.research import _candles_iterrows, candles_from_daily_frame


def _frame(index: pd.Index) -> pd.DataFrame:
    n = len(index)
    close = [10.0 + i * 0.1 for i in range(n)]
    return pd.DataFrame(
        {
            "open": close,
            "high": [px + 0.4 for px in close],
            "low": [px - 0.3 for px in close],
            "close": close,
            "volume": [1000 + i for i in range(n)],
        },
        index=index,
    )


def _sorted_rows(frame: pd.DataFrame) -> list[dict]:
    rows = _candles_iterrows(frame)
    rows.sort(key=lambda candle: candle["time"])
    return rows


def test_datetime_index_matches_the_row_walk() -> None:
    frame = _frame(pd.bdate_range("2024-01-02", periods=40))
    assert candles_from_daily_frame(frame) == _sorted_rows(frame)


def test_timezone_aware_index_matches_the_row_walk() -> None:
    index = pd.bdate_range("2024-03-01", periods=15, tz="America/New_York")
    frame = _frame(index)
    assert candles_from_daily_frame(frame) == _sorted_rows(frame)


def test_date_column_keeps_the_row_walk() -> None:
    frame = _frame(pd.RangeIndex(6))
    frame["date"] = pd.date_range("2024-04-01", periods=6)
    assert candles_from_daily_frame(frame) == _sorted_rows(frame)


def test_a_bad_timestamp_is_skipped() -> None:
    frame = _frame(pd.RangeIndex(2))
    frame["datetime"] = ["not-a-date", "2024-05-02T00:00:00"]
    got = candles_from_daily_frame(frame)
    assert got == _sorted_rows(frame)
    assert len(got) == 1
