"""Properties the paper books, stops, and chart dates are supposed to keep.

The cent-rounded swing floor can still print a hair under 7%. The locked spec
requires that rounding. The other former counterexamples are regressions.
"""

from __future__ import annotations

import math
import os
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

# A blocked DLL raises ImportError, which importorskip re-raises by default since pytest 9.1.
pytest.importorskip("hypothesis", exc_type=ImportError)

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from core.conviction_paper import conviction_paper_job_due, paper_cut_price
from core.paper_book_ledger import score_book
from core.paper_display import paper_display_shares, paper_share_line
from core.swing_paper import DEFAULT_STOP_MAX_PCT, DEFAULT_STOP_MIN_PCT, stop_for_base, swing_paper_job_due
from webapp.routes.research import _history_as_of

settings.register_profile(
    "tradingbot_properties",
    max_examples=50,
    deadline=None,
    derandomize=True,
    database=None,
    # too_slow measures wall time, so a loaded machine could fail a passing property.
    suppress_health_check=(HealthCheck.too_slow,),
)
settings.load_profile("tradingbot_properties")

_NY = ZoneInfo("America/New_York")
_PRICE = st.floats(min_value=5.0, max_value=400.0, allow_nan=False, allow_infinity=False)
_ZONES = st.sampled_from(
    (
        timezone.utc,
        ZoneInfo("America/New_York"),
        ZoneInfo("America/Chicago"),
        ZoneInfo("Europe/Paris"),
        ZoneInfo("Asia/Tokyo"),
    )
)


def _aware(day: date, hour: int, minute: int, zone: ZoneInfo = _NY) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=zone)


@given(
    st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2026, 12, 31),
        timezones=_ZONES,
    )
)
def test_paper_jobs_follow_the_new_york_clock(moment: datetime) -> None:
    """A tz-aware instant is due only at the New York minute the scheduler names."""
    ny = moment.astimezone(_NY)
    swing_due, swing_key = swing_paper_job_due(moment, None)
    conviction_due, conviction_key = conviction_paper_job_due(moment, None)
    expect_key = ny.day * 10000 + ny.hour * 60 + ny.minute
    assert swing_key == expect_key
    assert conviction_key == expect_key
    assert swing_due is (ny.weekday() == 4 and ny.hour == 16 and ny.minute == 30)
    assert conviction_due is (ny.weekday() < 5 and ny.hour == 16 and ny.minute == 25)
    again, same_key = swing_paper_job_due(moment, swing_key)
    assert same_key == swing_key
    assert again is False


def test_naive_paper_job_clock_is_the_wall_time_not_a_conversion() -> None:
    friday = datetime(2026, 1, 2, 16, 30)
    assert friday.weekday() == 4
    due, _key = swing_paper_job_due(friday, None)
    assert due is True
    # 16:30 UTC that Friday is 11:30 in New York, so an aware UTC value is not due.
    utc = friday.replace(tzinfo=timezone.utc)
    aware_due, _aware_key = swing_paper_job_due(utc, None)
    assert aware_due is False


@given(_PRICE, st.floats(min_value=0.5, max_value=500.0, allow_nan=False, allow_infinity=False))
def test_an_accepted_swing_stop_is_below_the_entry(entry: float, base_low: float) -> None:
    decision = stop_for_base(entry, base_low)
    if not decision["ok"]:
        assert decision["reason"] in {"stop_invalid", "stop_too_wide"}
        return
    assert decision["stop_price"] < decision["entry"]
    assert decision["stop_price"] > 0
    assert decision["target_1r"] >= decision["entry"]
    assert decision["target_2r"] >= decision["target_1r"]
    slack = 0.01 / decision["entry"]
    assert decision["stop_pct"] <= DEFAULT_STOP_MAX_PCT + 1e-9
    assert decision["stop_pct"] >= DEFAULT_STOP_MIN_PCT - slack - 1e-9


def test_counterexample_cent_rounding_puts_a_min_floor_stop_under_seven_percent() -> None:
    """Counterexample: the 7% floor rounded to the cent can print 6.998%.

    Entry 14.29, base low 14.20. The raw stop is tighter than 7%, so the floor
    is 14.29 * 0.93 = 13.2897, which rounds to 13.29. Distance is 1.00/14.29.
    The locked spec says to round that floor to the cent, so this is the
    post-round breach of the strict band in the docstring.
    """
    decision = stop_for_base(14.29, 14.20)
    assert decision["ok"] is True
    assert decision["stop_basis"] == "min_floor"
    assert decision["stop_price"] == 13.29
    assert decision["stop_pct"] < DEFAULT_STOP_MIN_PCT
    assert math.isclose(decision["stop_pct"], 1.0 / 14.29)


@given(
    entry=st.floats(min_value=3.0, max_value=2_000.0, allow_nan=False, allow_infinity=False),
    pain=st.floats(min_value=10.0, max_value=20.0, allow_nan=False, allow_infinity=False),
)
def test_conviction_cut_stays_below_the_entry_at_the_price_floor(entry: float, pain: float) -> None:
    cut = paper_cut_price(entry, pain)
    assert cut < entry
    assert cut > 0
    assert cut == round(cut, 2)


@given(
    entry=st.floats(min_value=0.001, max_value=50.0, allow_nan=False, allow_infinity=False),
    pain=st.floats(min_value=10.0, max_value=20.0, allow_nan=False, allow_infinity=False),
)
def test_cut_is_strictly_below_the_entry_or_absent(entry: float, pain: float) -> None:
    cut = paper_cut_price(entry, pain)
    if cut is None:
        return
    assert 0 < cut < entry
    assert cut == round(cut, 2)


def test_sub_dollar_cut_is_omitted_when_cents_cannot_sit_below_the_entry() -> None:
    """A 1 cent name at 10% pain used to round the cut back to the entry."""
    assert paper_cut_price(0.01, 10.0) is None


def test_one_cent_gap_counts_one_hundred_shares() -> None:
    """$1 of risk across a printed one-cent gap is 100 shares, not 99."""
    assert paper_display_shares(1.0, 0.99, 1.0) == 100
    assert "100 shares" in paper_share_line(1.0, 0.99, 1.0)
    assert "Not an order" in paper_share_line(1.0, 0.99, 1.0)


def test_display_shares_return_none_when_the_ratio_overflows() -> None:
    gap_stop = math.nextafter(1.0, 0.0)
    assert paper_display_shares(1.0, gap_stop, 1e308) is None
    assert paper_display_shares(1.0, 0.0, 1e308) is None
    assert "Not an order" in paper_share_line(1.0, 0.0, 1e308)


@given(
    st.lists(
        st.tuples(st.sampled_from(("AAA", "BBB", "CCC")), st.integers(min_value=0, max_value=4)),
        min_size=1,
        max_size=8,
    )
)
def test_scored_ledger_ids_are_unique(pairs: list[tuple[str, int]]) -> None:
    lock = date(2026, 11, 30)
    positions = []
    for symbol, offset in pairs:
        day = lock + timedelta(days=offset + 1)
        positions.append(
            {
                "symbol": symbol,
                "entry_date": day.isoformat(),
                "entry_price": 100.0,
                "cut_price": 80.0,
                "closed_date": (day + timedelta(days=3)).isoformat(),
                "exit_price": 110.0,
            }
        )
    scored = score_book("conviction", positions, {}, date(2027, 1, 15), lock=lock, min_closed=30)
    ids = [row["id"] for row in scored["positions"]]
    assert len(ids) == len(set(ids))
    assert scored["equity_curve"][-1]["equity"] == 10.0 * len(ids)


def test_duplicate_symbol_day_is_scored_once() -> None:
    """Two rows with one symbol and entry day used to add the P/L twice."""
    lock = date(2026, 11, 30)
    day = lock + timedelta(days=1)
    first = {
        "symbol": "AAA",
        "entry_date": day.isoformat(),
        "entry_price": 100.0,
        "cut_price": 80.0,
        "closed_date": (day + timedelta(days=5)).isoformat(),
        "exit_price": 110.0,
    }
    later = dict(first)
    later["exit_price"] = 150.0
    scored = score_book("conviction", [first, later], {}, day + timedelta(days=10), lock=lock, min_closed=30)
    ids = [item["id"] for item in scored["positions"]]
    assert ids == ["AAA|2026-12-01"]
    assert scored["positions"][0]["realized_pnl"] == 10.0
    assert scored["equity_curve"][-1]["equity"] == 10.0


@given(
    st.lists(st.floats(min_value=-20.0, max_value=20.0, allow_nan=False, allow_infinity=False), min_size=1, max_size=12)
)
def test_scored_book_shape_stays_sorted_and_refuses_a_stop_above_entry(marks: list[float]) -> None:
    lock = date(2026, 11, 30)
    positions = []
    for index, price in enumerate(marks):
        entry = abs(price) + 5.0
        positions.append(
            {
                "symbol": f"N{index}",
                "entry_date": (lock + timedelta(days=index + 1)).isoformat(),
                "entry_price": entry,
                "cut_price": entry + 1.0,
            }
        )
    scored = score_book("conviction", positions, {}, date(2027, 1, 1), lock=lock, min_closed=30)
    assert set(scored) >= {"status", "verdict", "metrics", "positions", "equity_curve"}
    assert scored["positions"] == []
    assert scored["verdict"] is None
    dates = [point["date"] for point in scored["equity_curve"]]
    assert dates == sorted(dates)


def test_chart_as_of_keeps_the_session_date_when_the_zone_is_ahead_of_utc() -> None:
    """Candle epochs are read back as a UTC date. Naive bars must stay on that session."""
    previous = os.environ.get("TZ")
    tzset = getattr(time, "tzset", None)
    try:
        os.environ["TZ"] = "Europe/Paris"
        if callable(tzset):
            tzset()
        index = pd.DatetimeIndex(["2024-06-03"])
        frame = pd.DataFrame({"close": [10.0]}, index=index)
        epoch = int(pd.Timestamp(index[-1]).timestamp())
        candles = [{"time": epoch, "close": 10.0}]
        assert _history_as_of(frame, candles) == "2024-06-03"
        assert _history_as_of(frame, None) == "2024-06-03"
    finally:
        if previous is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = previous
        if callable(tzset):
            tzset()
