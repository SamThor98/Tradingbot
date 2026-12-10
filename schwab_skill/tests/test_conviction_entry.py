"""Conviction v3 entry filters: filed-date facts, sector tailwind, extension cap."""

from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from core.paper_book_lock import load_spec
from core.paper_risk_envelope import RiskEnvelopeSettings
from research.conviction_entry import (
    ConvictionEntrySpec,
    FundamentalBook,
    FundamentalState,
    distinct_cik_map,
    entry_fundamental_status,
    extension_ok,
    fact_identity_matches,
    sector_tailwind,
    state_as_of,
)
from research.paper_book_clean_replay import ConvictionExitSpec, run_clean_replay


def _rev(end: str, filed: str, value: float) -> dict[str, object]:
    return {"end": end, "filed": filed, "value": value, "span": 90, "concept": "Revenues"}


def _shares(end: str, filed: str, value: float) -> dict[str, object]:
    return {"end": end, "filed": filed, "value": value, "span": None, "concept": "CommonStockSharesOutstanding"}


def _book() -> FundamentalBook:
    state = FundamentalState(
        filed=date(2010, 1, 4),
        revenue_yoy=0.12,
        quarter_yoy=0.12,
        ttm_yoy=0.12,
        shares_yoy=0.01,
        margin_bonus=False,
    )
    return FundamentalBook({"AAA": [state]}, symbols_with_facts=1, symbols_requested=1)


def _frames(count: int = 280) -> dict[str, object]:
    import pandas as pd

    index = pd.bdate_range("2016-01-04", periods=count)
    spy = 10.0 * np.power(1.002, np.arange(count, dtype=float))
    xlk = 10.0 * np.power(1.008, np.arange(count, dtype=float))
    stock = 10.0 * np.power(1.005, np.arange(count, dtype=float))

    def ohlc(close: np.ndarray, volume: float) -> pd.DataFrame:
        opened = np.empty_like(close)
        opened[0] = close[0]
        opened[1:] = close[:-1]
        return pd.DataFrame(
            {
                "open": opened,
                "high": np.maximum(opened, close) * 1.002,
                "low": np.minimum(opened, close) * 0.998,
                "close": close,
                "volume": np.full(count, volume),
            },
            index=index,
        )

    vix = np.full(count, 15.0)
    return {
        "AAA": ohlc(stock, 2_000_000.0),
        "SPY": ohlc(spy, 80_000_000.0),
        "QQQ": ohlc(spy, 50_000_000.0),
        "VIX": ohlc(vix, 1_000_000.0),
        "XLK": ohlc(xlk, 20_000_000.0),
    }


def _settings() -> RiskEnvelopeSettings:
    return RiskEnvelopeSettings(
        enabled=True,
        account_equity=100_000.0,
        risk_fraction=0.0075,
        heat_cap=0.06,
        atr_multiple=1.0,
    )


def test_restatement_filed_after_the_signal_is_ignored() -> None:
    revenue = [
        _rev("2018-03-31", "2018-05-01", 100.0),
        _rev("2019-03-31", "2019-05-01", 80.0),
        _rev("2019-03-31", "2019-08-15", 130.0),
    ]
    shares = [
        _shares("2018-03-31", "2018-05-01", 100.0),
        _shares("2019-03-31", "2019-05-01", 102.0),
    ]
    spec = ConvictionEntrySpec("v3")
    early = state_as_of(revenue, shares, [], date(2019, 6, 1))
    assert early is not None
    assert early.quarter_yoy is not None and early.quarter_yoy < 0.0
    assert entry_fundamental_status(early, spec) == "fail"
    later = state_as_of(revenue, shares, [], date(2019, 9, 1))
    assert later is not None and later.revenue_yoy is not None and later.revenue_yoy > 0.0
    assert entry_fundamental_status(later, spec) == "pass"
    before = state_as_of(revenue, shares, [], date(2019, 4, 1))
    assert entry_fundamental_status(before, spec) == "missing"


def test_dilution_and_shrinking_revenue_fail_and_missing_is_excluded() -> None:
    spec = ConvictionEntrySpec("v3", dilution_max=0.05, revenue_min=0.0)
    rich = FundamentalState(date(2019, 5, 1), 0.2, 0.2, 0.2, 0.08, False)
    assert entry_fundamental_status(rich, spec) == "fail"
    shrink = FundamentalState(date(2019, 5, 1), 0.2, -0.01, 0.2, 0.01, False)
    assert entry_fundamental_status(shrink, spec) == "fail"
    assert entry_fundamental_status(None, spec) == "missing"
    tight = ConvictionEntrySpec("revenue_gt_10", revenue_min=0.10)
    slow = FundamentalState(date(2019, 5, 1), 0.04, 0.04, 0.04, 0.01, False)
    assert entry_fundamental_status(slow, tight) == "fail"


def test_extension_and_sector_helpers() -> None:
    assert extension_ok(115.0, 100.0, 0.15) is True
    assert extension_ok(115.01, 100.0, 0.15) is False
    assert extension_ok(100.0, float("nan"), 0.15) is False
    assert sector_tailwind(etf_return=0.10, spy_return=0.02, etf_above_sma50=True) is True
    assert sector_tailwind(etf_return=0.01, spy_return=0.05, etf_above_sma50=True) is False
    assert sector_tailwind(etf_return=0.10, spy_return=0.02, etf_above_sma50=False) is False
    assert (
        sector_tailwind(
            etf_return=0.10,
            spy_return=0.02,
            etf_above_sma50=True,
            other_etf_return=0.01,
            other_spy_return=0.04,
            require_both=True,
        )
        is False
    )


def test_one_cik_for_every_ticker_is_rejected() -> None:
    with pytest.raises(ValueError):
        distinct_cik_map([{"ticker": "AAA", "cik": "1"}, {"ticker": "BBB", "cik": "1"}])
    mapped = distinct_cik_map([{"ticker": "AAA", "cik": "1"}, {"ticker": "BBB", "cik": "2"}])
    assert mapped == {"AAA": "0000000001", "BBB": "0000000002"}
    assert fact_identity_matches(
        symbol="AAA",
        fact_cik="0000000001",
        fact_entity="AAA INC",
        expected_cik="1",
        expected_title="AAA INC",
    )
    assert not fact_identity_matches(
        symbol="AAA",
        fact_cik="0000000009",
        fact_entity="OTHER INC",
        expected_cik="1",
        expected_title="AAA INC",
    )


def test_locked_rules_and_replay_without_entry_stay_put() -> None:
    spec = load_spec()
    assert spec["conviction"]["fingerprint"]["exit_id"] == "max_pain_close_or_never_worked"
    assert spec["auto_tune"] is False
    result = run_clean_replay(
        _frames(),
        settings=_settings(),
        price_basis="split_only",
        sector_of={"AAA": "XLK"},
        etfs=["XLK"],
        run_books=("conviction",),
    )
    assert result["meta"]["conviction_entry"] is None
    assert result["conviction"]["trades"]


def test_v3_requires_facts_and_skips_an_extended_close() -> None:
    frames = _frames()
    empty = FundamentalBook({}, symbols_with_facts=0, symbols_requested=1)
    missing = run_clean_replay(
        frames,
        settings=_settings(),
        price_basis="split_only",
        sector_of={"AAA": "XLK"},
        etfs=["XLK"],
        run_books=("conviction",),
        conviction_exit=ConvictionExitSpec("v2"),
        conviction_entry=ConvictionEntrySpec("v3"),
        fundamentals=empty,
    )
    assert missing["conviction"]["trades"] == []
    assert missing["meta"]["entry_filter_stats"]["missing_fundamentals"] > 0
    extended = run_clean_replay(
        frames,
        settings=_settings(),
        price_basis="split_only",
        sector_of={"AAA": "XLK"},
        etfs=["XLK"],
        run_books=("conviction",),
        conviction_exit=ConvictionExitSpec("v2"),
        conviction_entry=ConvictionEntrySpec("extension_10", max_extension=0.05),
        fundamentals=_book(),
    )
    assert extended["conviction"]["trades"] == []
    assert extended["meta"]["entry_filter_stats"]["failed_extension"] > 0
    allowed = run_clean_replay(
        frames,
        settings=_settings(),
        price_basis="split_only",
        sector_of={"AAA": "XLK"},
        etfs=["XLK"],
        run_books=("conviction",),
        conviction_exit=ConvictionExitSpec("v2"),
        conviction_entry=ConvictionEntrySpec("v3"),
        fundamentals=_book(),
    )
    assert allowed["conviction"]["trades"]
    assert allowed["meta"]["conviction_exit"] == "v2"
    assert allowed["meta"]["entry_filter_stats"]["passed"] > 0
