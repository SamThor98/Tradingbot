"""Property-based temporal-integrity checks on replay, membership and fundamentals."""

from __future__ import annotations

import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

# A blocked DLL raises ImportError, which importorskip re-raises by default since pytest 9.1.
pytest.importorskip("hypothesis", exc_type=ImportError)

from hypothesis import example, given
from hypothesis import strategies as st

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

import backtest  # noqa: E402
import earnings_signal  # noqa: E402
import sec_enrichment  # noqa: E402
import sharadar_research  # noqa: E402
import sp1500_membership  # noqa: E402
from research.pit_fundamentals import (  # noqa: E402
    FUNDAMENTAL_RAW_FIELDS,
    MAX_FUNDAMENTAL_STALENESS_DAYS,
    attach_fundamentals_asof,
)
from research.providers.sharadar_pit import sp500_members_asof  # noqa: E402
from sharadar_data import art_row_asof  # noqa: E402
from stage_analysis import add_indicators, compute_signal_components, stage2_mask  # noqa: E402
from tests import test_omega2_temporal as temporal  # noqa: E402
from tests.test_next_open_clock import _ctx, _ohlc  # noqa: E402
from tests.test_omega2_properties import _limits, _replay, money, prop  # noqa: E402
from tests.test_omega2_temporal import (  # noqa: E402
    _art,
    _day,
    _earnings_dir,
    _enable_forensic,
    _membership,
    _trend,
    _upto,
    replay,  # noqa: F401
)

_DAY = st.dates(min_value=date(2015, 1, 1), max_value=date(2024, 12, 31))


def _iso(day: date, offset: int = 0) -> str:
    return (day + timedelta(days=offset)).isoformat()


# ---------------------------------------------------------------------------
# Future-data extensions
# ---------------------------------------------------------------------------


@prop(25)
@given(s=st.integers(0, 100_000), cut=st.integers(210, 280), extra=st.integers(1, 60))
def test_indicators_ignore_appended_bars(s, cut, extra) -> None:
    frame = _trend(cut + 1 + extra, seed=s)
    prefix = frame.iloc[: cut + 1]
    left, right = add_indicators(prefix), add_indicators(frame).iloc[: cut + 1]
    for col in ("sma_50", "sma_150", "sma_200", "avg_vol_50", "atr_14"):
        np.testing.assert_allclose(left[col].to_numpy(), right[col].to_numpy(), equal_nan=True)
    assert stage2_mask(prefix).tolist() == stage2_mask(frame)[: cut + 1].tolist()
    assert compute_signal_components(left) == compute_signal_components(right)


@prop(6)
@given(s=st.integers(0, 100_000), cut=st.integers(201, 205), extra=st.integers(1, 8))
def test_replay_decisions_ignore_appended_bars(replay, monkeypatch, s, cut, extra) -> None:  # noqa: F811
    _limits(monkeypatch, slots=1)
    monkeypatch.setattr(backtest, "get_scan_allow_bear_regime", lambda _sd: True)
    frames = {"AAA": _trend(cut + 1 + extra, seed=s), "BBB": _trend(cut + 1 + extra, seed=s + 7)}
    spy = _trend(cut + 1 + extra, seed=s + 3, base=200.0)
    ref = frames["AAA"]
    start, cutoff = _day(ref, 200), _day(ref, cut)
    short = {k: v.iloc[: cut + 1] for k, v in frames.items()}
    _l, before = replay(short, start=start, end=cutoff, real_context=True, spy=spy.iloc[: cut + 1])
    _r, after = replay(frames, start=start, end=_day(ref, -1), real_context=True, spy=spy)
    assert before and before == _upto(after, cutoff)


@prop(6)
@given(s=st.integers(0, 100_000), cut=st.integers(201, 205), extra=st.integers(1, 40))
def test_bars_after_end_date_do_not_change_the_replay(replay, monkeypatch, s, cut, extra) -> None:  # noqa: F811
    _limits(monkeypatch)
    frame = add_indicators(_trend(cut + 1 + extra, seed=s))
    start, end = _day(frame, 200), _day(frame, cut)
    left, left_dec = replay({"AAA": frame.iloc[: cut + 1]}, start=start, end=end)
    right, right_dec = replay({"AAA": frame}, start=start, end=end)
    assert left_dec == right_dec
    assert left.get("trades") == right.get("trades")
    assert left.get("equity_curve") == right.get("equity_curve")


@prop(6)
@given(s=st.integers(0, 100_000), cut=st.integers(202, 206))
def test_real_stage2_path_ignores_appended_bars(replay, monkeypatch, s, cut) -> None:  # noqa: F811
    _limits(monkeypatch)
    monkeypatch.setattr(backtest, "is_stage_2", backtest._REAL_IS_STAGE_2)
    frame = _trend(cut + 8)
    noise = np.random.default_rng(s).normal(0.0, 0.002, len(frame))
    frame.iloc[:, :4] = frame.iloc[:, :4].mul(1.0 + noise, axis=0)
    start, cutoff = _day(frame, 200), _day(frame, cut)
    left, before = replay({"AAA": frame.iloc[: cut + 1]}, start=start, end=cutoff, real_context=True)
    _r, after = replay({"AAA": frame}, start=start, end=_day(frame, -1), real_context=True)
    assert before == _upto(after, cutoff)
    assert before or left["diagnostics"]["stage2_fail"] > 0


# ---------------------------------------------------------------------------
# Membership
# ---------------------------------------------------------------------------


@st.composite
def spells(draw):
    base = draw(_DAY)
    rows = []
    for _ in range(draw(st.integers(1, 12))):
        ticker = draw(st.sampled_from(("AAA", "BBB", "CCC", "DDD", "EEE")))
        start = base + timedelta(days=draw(st.integers(-400, 400)))
        length = draw(st.one_of(st.none(), st.integers(0, 300)))
        end = None if length is None else start + timedelta(days=length)
        rows.append((ticker, start, end))
    return base, rows


def _csv(rows) -> list[tuple[str, str, str]]:
    return [(t, s.isoformat(), "" if e is None else e.isoformat()) for t, s, e in rows]


@prop(50)
@given(data=spells(), offset=st.integers(-450, 450))
def test_as_of_membership_matches_spells(data, offset) -> None:
    base, rows = data
    as_of = base + timedelta(days=offset)
    expected = frozenset(t for t, s, e in rows if s <= as_of and (e is None or as_of <= e))
    with tempfile.TemporaryDirectory() as tmp:
        path = _membership(Path(tmp) / "m.csv", _csv(rows))
        book = sp1500_membership.load_membership_book(path)
        assert book.members_as_of(as_of) == expected
        assert sp1500_membership.tickers_as_of(as_of, path) == expected
        future = [("NEW", as_of + timedelta(days=1), None)]
        path2 = _membership(Path(tmp) / "n.csv", _csv([*future, *rows]))
        assert sp1500_membership.load_membership_book(path2).members_as_of(as_of) == expected
        assert sp1500_membership.tickers_as_of(as_of, path2) == expected
        assert not book.allows("UNKNOWN", as_of)


@prop(40)
@given(as_of=_DAY, lag=st.integers(1, 500), names=st.sets(st.sampled_from("ABCDEFG"), min_size=1))
def test_event_walk_drops_later_additions(as_of, lag, names) -> None:
    events = [(_iso(as_of, lag), "added", n) for n in names]
    assert sp500_members_asof({"KEEP", *names}, events, as_of.isoformat()) == {"KEEP"}
    assert sp500_members_asof({"KEEP", *names}, events, _iso(as_of, lag)) == {"KEEP", *names}


@prop(6)
@given(join=st.integers(201, 206), leave=st.integers(0, 3))
def test_replay_signals_only_inside_membership(replay, monkeypatch, join, leave) -> None:  # noqa: F811
    _limits(monkeypatch)
    frame = _ohlc(210, open_px=100.0, close_px=100.0)
    start, end = frame.index[join].date(), frame.index[join + leave].date()
    book = sp1500_membership.MembershipBook({"AAA": [(start, end)]})

    def ctx(frames):
        c = _ctx(frames)
        c.membership_book = book
        return c

    monkeypatch.setattr(temporal, "_ctx", ctx)
    out, decisions = _replay(replay, {"AAA": frame, "OUT": frame.copy()})
    assert decisions
    for ticker, day, *_ in decisions:
        assert ticker == "AAA" and start.isoformat() <= day <= end.isoformat()
    assert out["diagnostics"]["membership_blocked"] > 0


@prop(30)
@given(join=st.integers(0, 30), length=st.integers(0, 20))
def test_member_session_coverage_counts_only_member_days(join, length) -> None:
    frame = _ohlc(240)
    cal = frame.index[200:]
    start = cal[join].date()
    end = start + timedelta(days=length)
    book = sp1500_membership.MembershipBook({"AAA": [(start, end)]})
    cov = backtest.member_session_coverage(book, ["AAA"], {"AAA": frame}, frame, _day(frame, 200), _day(frame, -1))
    expected = sum(1 for d in cal if start <= d.date() <= end)
    assert cov["member_sessions_total"] == cov["member_sessions_covered"] == cov["member_sessions_eligible"] == expected


# ---------------------------------------------------------------------------
# Fundamentals
# ---------------------------------------------------------------------------

_OFFSETS = st.lists(st.integers(-500, 200), min_size=1, max_size=8, unique=True)


@prop(50)
@given(as_of=_DAY, offsets=_OFFSETS)
def test_forensic_uses_latest_filing_before_the_decision(as_of, offsets) -> None:
    rows = [_art(_iso(as_of, o), 20.0 + i) for i, o in enumerate(offsets)]
    noise = [
        {"calendardate": _iso(as_of, -10), "netinc": 1.0, "ncfo": 1.0, "assets": 100.0},
        {**_art(_iso(as_of, -1), 99.0), "dimension": "MRT"},
    ]
    snap = sharadar_research.forensic_snapshot_asof("AAA", as_of.isoformat(), [*noise, *rows])
    known = [o for o in offsets if o < 0]
    if not known or -max(known) > sharadar_research.PIT_FORENSIC_MAX_AGE_DAYS:
        assert snap["ok"] is False and snap["filed"] is None and snap["sloan"] is None
        return
    assert snap["filed"] == _iso(as_of, max(known))
    only_known = [r for r, o in zip(rows, offsets, strict=True) if o < 0]
    assert snap == sharadar_research.forensic_snapshot_asof("AAA", as_of.isoformat(), only_known)


@prop(50)
@given(signal=_DAY, offsets=_OFFSETS)
def test_pit_fundamentals_join_respects_availability(signal, offsets) -> None:
    field = FUNDAMENTAL_RAW_FIELDS[0]
    fund = pd.DataFrame(
        [
            {"ticker": "AAA", "pit_date": _iso(signal, o), **{f: float(o) for f in FUNDAMENTAL_RAW_FIELDS}}
            for o in offsets
        ]
    )
    trades = pd.DataFrame({"ticker": ["AAA"], "signal_date": [_iso(signal)], "entry_date": [_iso(signal, 1)]})
    row = attach_fundamentals_asof(trades, fund).iloc[0]
    known = [o for o in offsets if o < 0]
    if not known or -max(known) > MAX_FUNDAMENTAL_STALENESS_DAYS:
        assert pd.isna(row[f"fund_{field}"]) and pd.isna(row["fund_staleness_days"])
    else:
        assert row[f"fund_{field}"] == float(max(known))
        assert row["fund_staleness_days"] == -max(known)


@prop(50)
@given(as_of=_DAY, offsets=_OFFSETS)
def test_art_lookup_never_returns_a_later_filing(as_of, offsets) -> None:
    rows = [{"datekey": _iso(as_of, o), "roe": float(o)} for o in offsets]
    rows.append({"calendardate": _iso(as_of, -1), "roe": 999.0})
    got = art_row_asof(rows, as_of.isoformat())
    known = [o for o in offsets if o <= 0]
    if not known:
        assert got == {}
    else:
        assert got["datekey"] == _iso(as_of, max(known))


@prop(50)
@given(as_of=_DAY, offsets=_OFFSETS, form=st.sampled_from(("10-K", "10-Q", "8-K")))
def test_sec_tag_uses_only_earlier_filings(as_of, offsets, form) -> None:
    filings: list[dict[str, Any]] = [{"form": form, "date": _iso(as_of, o)} for o in offsets]
    got = sec_enrichment.pit_business_from_filings(filings, as_of.isoformat())
    known = [f for f, o in zip(filings, offsets, strict=True) if o < 0]
    assert got == sec_enrichment.pit_business_from_filings(known, as_of.isoformat())
    if got is not None:
        assert got["business_as_of"] < as_of.isoformat()


@prop(15)
@given(as_of=_DAY, offsets=st.lists(st.integers(-15, 10), min_size=1, max_size=5, unique=True), eps=money(-2, 4))
def test_earnings_use_only_earlier_announcements(monkeypatch, as_of, offsets, eps) -> None:
    from config import clear_env_cache

    for key in ("PEAD_DATA_PROVIDER", "FINNHUB_API_KEY", "PEAD_MIN_HISTORY_ROWS", "PEAD_CACHE_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    clear_env_cache()
    offsets = [*offsets, -40]
    rows = [{"date": _iso(as_of, o), "actual_eps": eps, "estimate_eps": 1.0, "source": "yfinance"} for o in offsets]
    known = [r for r, o in zip(rows, offsets, strict=True) if o < 0]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        try:
            got = earnings_signal.check_earnings_at_date(
                "AAA", as_of.isoformat(), lookback_days=10, skill_dir=_earnings_dir(root, rows)
            )
            ref = earnings_signal.check_earnings_at_date(
                "AAA", as_of.isoformat(), lookback_days=10, skill_dir=_earnings_dir(root, known)
            )
            assert got == ref
        finally:
            earnings_signal.clear_earnings_cache_memo(root)
            clear_env_cache()
    seen = (got or {}).get("earnings_date")
    if seen is not None:
        assert seen < as_of.isoformat()
    elif any(-9 <= o < 0 for o in offsets):
        pytest.fail("an announcement inside the lookback was dropped")


@prop(5)
@given(lag=st.integers(0, 30), netinc=money(30, 200))
@example(lag=0, netinc=90.0)
def test_replay_ignores_filings_on_or_after_the_signal(replay, monkeypatch, lag, netinc) -> None:  # noqa: F811
    _limits(monkeypatch)
    frame = _ohlc(202, open_px=100.0, close_px=100.0)
    signal = frame.index[200].date()
    known = [_art(_iso(signal, -30), 12.0)]
    _enable_forensic(monkeypatch, {"AAA": known})
    left, left_dec = _replay(replay, {"AAA": frame})
    _enable_forensic(monkeypatch, {"AAA": [_art(_iso(signal, lag), netinc), *known]})
    right, right_dec = _replay(replay, {"AAA": frame})
    assert left_dec and left_dec == right_dec
    assert left["trades"][0]["forensic_sloan"] == right["trades"][0]["forensic_sloan"]
