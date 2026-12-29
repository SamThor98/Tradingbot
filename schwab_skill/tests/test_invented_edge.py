from __future__ import annotations

from datetime import date

import pandas as pd

from research.horizon_replay import replay_horizon
from research.invented_edge import merge_union_spells, union_events
from research.sec_balance_book import BalanceBook, state_from_facts
from sp1500_membership import MembershipBook


def test_union_treats_index_migration_as_one_spell() -> None:
    intervals = {
        "ABC": [
            (date(2015, 1, 2), date(2016, 6, 1)),
            (date(2016, 6, 2), date.max),
        ]
    }
    merged = merge_union_spells(intervals)
    assert merged["ABC"] == [(date(2015, 1, 2), date.max)]
    adds, deletes = union_events(MembershipBook(intervals))
    assert adds == [("ABC", date(2015, 1, 2))]
    assert deletes == []


def test_union_deletion_when_name_leaves_1500() -> None:
    intervals = {"XYZ": [(date(2014, 3, 1), date(2018, 9, 21))]}
    book = MembershipBook(intervals)
    adds, deletes = union_events(book)
    assert adds == [("XYZ", date(2014, 3, 1))]
    assert deletes == [("XYZ", date(2018, 9, 21))]
    assert book.allows("XYZ", date(2018, 9, 21))
    assert not book.allows("XYZ", date(2018, 9, 22))


def test_open_spell_does_not_overflow_when_merging() -> None:
    intervals = {"LIVE": [(date(2010, 1, 4), date.max)]}
    merged = merge_union_spells(intervals)
    assert merged["LIVE"] == [(date(2010, 1, 4), date.max)]


def test_prehistory_start_is_not_an_addition() -> None:
    intervals = {"OLD": [(date.min, date.max)]}
    adds, deletes = union_events(MembershipBook(intervals))
    assert adds == []
    assert deletes == []


def test_next_open_fill_and_time_exit() -> None:
    days = pd.bdate_range("2015-01-01", periods=10)
    close = [10.0 + i * 0.1 for i in range(10)]
    frame = pd.DataFrame(
        {
            "open": close,
            "high": [c + 0.05 for c in close],
            "low": [c - 0.05 for c in close],
            "close": close,
            "volume": [1_000_000] * 10,
        },
        index=days,
    )
    signal_day = days[2].date()
    signals = {
        "AAA": {
            signal_day: {"stop": 9.0, "hold_sessions": 3, "priority": 1.0},
        }
    }
    result = replay_horizon(
        {"AAA": frame},
        signals,
        calendar=days,
        entry_start=date(2015, 1, 1),
        entry_end=date(2015, 12, 31),
        simulate_end=None,
        slippage_bps=0.0,
    )
    assert result["n_closed"] == 1
    trade = result["trades"][0]
    assert trade["entry_date"] == days[3].date().isoformat()
    assert trade["kind"] == "time"
    assert trade["entry"] == float(frame.loc[days[3], "open"])


def test_bars_that_stop_close_at_last_close_and_free_heat() -> None:
    days = pd.bdate_range("2015-01-01", periods=12)
    live = pd.DataFrame(
        {
            "open": [10.0] * 12,
            "high": [10.2] * 12,
            "low": [9.8] * 12,
            "close": [10.0] * 12,
            "volume": [1_000_000] * 12,
        },
        index=days,
    )
    dead = live.iloc[:5].copy()
    signals = {
        "DEAD": {days[1].date(): {"stop": 9.0, "hold_sessions": 8, "priority": 2.0}},
        "LIVE": {days[6].date(): {"stop": 9.0, "hold_sessions": 3, "priority": 1.0}},
    }
    result = replay_horizon(
        {"DEAD": dead, "LIVE": live},
        signals,
        calendar=days,
        entry_start=date(2015, 1, 1),
        entry_end=None,
        simulate_end=None,
        slippage_bps=0.0,
    )
    kinds = {t["symbol"]: t["kind"] for t in result["trades"]}
    assert kinds["DEAD"] == "last_bar"
    assert kinds["LIVE"] == "time"
    dead_trade = next(t for t in result["trades"] if t["symbol"] == "DEAD")
    assert dead_trade["exit"] == 10.0
    assert dead_trade["exit_date"] == days[4].date().isoformat()


def test_gap_through_stop_fills_at_open() -> None:
    days = pd.bdate_range("2015-01-01", periods=6)
    frame = pd.DataFrame(
        {
            "open": [10.0, 10.0, 10.0, 10.0, 8.0, 8.0],
            "high": [10.2, 10.2, 10.2, 10.2, 8.2, 8.2],
            "low": [9.8, 9.8, 9.8, 9.8, 7.8, 7.8],
            "close": [10.0, 10.0, 10.0, 10.0, 8.0, 8.0],
            "volume": [1_000_000] * 6,
        },
        index=days,
    )
    signals = {"AAA": {days[2].date(): {"stop": 9.5, "hold_sessions": 5, "priority": 1.0}}}
    result = replay_horizon(
        {"AAA": frame},
        signals,
        calendar=days,
        entry_start=date(2015, 1, 1),
        entry_end=None,
        simulate_end=None,
        slippage_bps=0.0,
    )
    trade = result["trades"][0]
    assert trade["kind"] == "gap_stop"
    assert trade["exit"] == 8.0


def test_balance_state_ignores_future_filings() -> None:
    facts = [
        {"kind": "assets", "start": "", "end": "2014-12-31", "value": 100.0, "filed": "2015-02-15", "form": "10-K"},
        {"kind": "assets", "start": "", "end": "2015-12-31", "value": 110.0, "filed": "2016-02-15", "form": "10-K"},
        {"kind": "shares", "start": "", "end": "2014-12-31", "value": 50.0, "filed": "2015-02-15", "form": "10-K"},
        {"kind": "shares", "start": "", "end": "2015-12-31", "value": 48.0, "filed": "2016-02-15", "form": "10-K"},
        {
            "kind": "gp",
            "start": "2015-01-01",
            "end": "2015-12-31",
            "value": 40.0,
            "filed": "2016-02-15",
            "form": "10-K",
        },
    ]
    early = state_from_facts(facts, date(2015, 6, 1))
    late = state_from_facts(facts, date(2016, 3, 1))
    assert early is not None and early.assets == 100.0
    assert late is not None and late.assets == 110.0
    assert late.asset_growth is not None and abs(late.asset_growth - 0.10) < 1e-9
    book = BalanceBook({"AAA": [early, late]})
    assert book.as_of("AAA", date(2015, 6, 1)).assets == 100.0
    assert book.as_of("AAA", date(2016, 3, 1)).assets == 110.0
