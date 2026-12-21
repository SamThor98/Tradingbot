from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pandas as pd

from research.sec_eps_book import EpsBook, EpsState, oneil_c_a_status, quarters_from_facts, state_from_facts
from research.three_minds import ThreeMindsSpec, new_stats, symbol_arrays, three_minds_signals


def _frame(breakout_close: float) -> pd.DataFrame:
    """300 sessions of steady uptrend, a tight 15-day flag, then one breakout day."""
    days = pd.bdate_range("2015-01-01", periods=300)
    close = np.linspace(20.0, 60.0, 270)
    base = np.concatenate([np.linspace(60.0, 54.0, 15), np.full(15, 57.0)])
    close = np.concatenate([close, base])
    high = close * 1.01
    low = close * 0.99
    volume = np.full(close.size, 1_000_000.0)
    volume[-10:] = 600_000.0
    frame = pd.DataFrame({"open": close, "high": high, "low": low, "close": close, "volume": volume}, index=days)
    nxt = days[-1] + pd.offsets.BDay(1)
    frame.loc[nxt] = [57.5, breakout_close * 1.001, 57.4, breakout_close, 3_000_000.0]
    frame.loc[nxt + pd.offsets.BDay(1)] = [breakout_close, breakout_close, breakout_close, breakout_close, 1_000_000.0]
    return frame


def _signals(frame: pd.DataFrame, spec: ThreeMindsSpec) -> tuple[dict, dict]:
    stats = new_stats()
    out = three_minds_signals(
        symbol_arrays(frame),
        spec,
        symbol="TEST",
        window=(date(2015, 1, 1), None),
        allows=lambda _s, _d: True,
        rs_rank={pd.Timestamp(d).date(): 90.0 for d in frame.index},
        market_ok={pd.Timestamp(d).date(): True for d in frame.index},
        tailwind=lambda _s, _d: (True, None),
        eps=None,
        stats=stats,
    )
    return out, stats


TECH_ONLY = replace(ThreeMindsSpec(), fundamentals=False, min_price=1.0, min_dollar_volume=0.0)


def test_tight_flag_breakout_signals_with_stop_under_flag_low() -> None:
    frame = _frame(58.5)
    out, stats = _signals(frame, TECH_ONLY)
    assert stats["passed"] == 1
    (signal,) = out.values()
    assert signal["priority"] == 90.0
    assert 57.0 * 0.99 * 0.995 - 1e-9 <= signal["stop"] < 58.5


def test_breakout_more_than_five_percent_past_pivot_is_skipped() -> None:
    out, stats = _signals(_frame(63.0), TECH_ONLY)
    assert out == {}
    assert stats["extended_past_pivot"] == 1


def test_missing_earnings_blocks_when_fundamentals_are_on() -> None:
    out, stats = _signals(_frame(58.5), replace(TECH_ONLY, fundamentals=True))
    assert out == {}
    assert stats["missing_fundamentals"] == 1


def _fact(concept: str, start: str, end: str, value: float, filed: str) -> dict:
    return {"concept": concept, "start": start, "end": end, "value": value, "filed": filed}


def test_q4_is_full_year_minus_nine_months() -> None:
    facts = [
        _fact("EarningsPerShareDiluted", "2019-01-01", "2019-09-30", 3.0, "2019-11-01"),
        _fact("EarningsPerShareDiluted", "2019-01-01", "2019-12-31", 4.5, "2020-02-20"),
    ]
    quarters, derived = quarters_from_facts(facts)
    assert quarters[date(2019, 12, 31)] == 1.5
    assert derived == {date(2019, 12, 31)}


def test_book_uses_only_filed_values() -> None:
    early = EpsState(date(2020, 2, 1), date(2019, 12, 31), 1.0, 0.5, 0.67, 3.0, 2.0, False)
    later = EpsState(date(2020, 5, 1), date(2020, 3, 31), 1.2, 0.1, 1.09, 3.5, 2.5, False)
    book = EpsBook({"X": [early, later]})
    assert book.as_of("X", date(2020, 1, 31)) is None
    assert book.as_of("X", date(2020, 3, 1)) is early
    assert book.as_of("X", date(2020, 5, 1)) is later
    assert book.as_of("X", date(2021, 1, 1)) is None


def test_oneil_c_and_a() -> None:
    passing = EpsState(date(2020, 2, 1), date(2019, 12, 31), 1.0, 0.5, 0.67, 3.0, 2.0, False)
    assert oneil_c_a_status(passing) == "pass"
    assert oneil_c_a_status(replace(passing, quarter_yoy=0.2)) == "fail"
    assert oneil_c_a_status(replace(passing, prior_quarter_eps=-0.1, quarter_yoy=None)) == "pass"
    assert oneil_c_a_status(replace(passing, ttm_eps=1.9)) == "fail"
    assert oneil_c_a_status(None) == "missing"


def test_state_reports_year_ago_growth() -> None:
    facts = [
        _fact("EarningsPerShareDiluted", f"{y}-{m:02d}-01", f"{y}-{m + 2:02d}-28", v, f"{y}-{m + 3:02d}-15")
        for y, v0 in ((2018, 1.0), (2019, 1.5))
        for m, v in ((1, v0), (4, v0), (7, v0))
    ]
    state = state_from_facts(facts, date(2019, 10, 15))
    assert state is not None
    assert state.latest_end == date(2019, 9, 28)
    assert abs(state.quarter_yoy - 0.5) < 1e-9
