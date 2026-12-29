from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

import sp1500_membership
from sp1500_membership import (
    UNIVERSE_LIVE_WATCHLIST,
    UNIVERSE_PARTIAL_PIT,
    load_membership_book,
    resolve_membership_source,
    tickers_as_of,
    tickers_overlapping,
    validate_membership_file,
)


def test_membership_as_of_excludes_future_adds_and_keeps_removed_names(tmp_path: Path) -> None:
    path = tmp_path / "membership.csv"
    path.write_text(
        "ticker,start_date,end_date,index\n"
        "OLD,2010-01-01,2015-06-01,sp500\n"
        "NEW,2016-01-01,,sp500\n"
        "KEEP,2000-01-01,,sp500\n",
        encoding="utf-8",
    )
    before_new = tickers_as_of(date(2015, 12, 31), path)
    after_new = tickers_as_of(date(2016, 1, 2), path)
    during_old = tickers_as_of(date(2014, 1, 2), path)
    after_old = tickers_as_of(date(2015, 6, 2), path)
    assert before_new is not None and "NEW" not in before_new
    assert after_new is not None and "NEW" in after_new
    assert during_old is not None and "OLD" in during_old
    assert after_old is not None and "OLD" not in after_old
    overlap = tickers_overlapping(date(2014, 1, 1), date(2016, 12, 31), path)
    assert overlap is not None
    assert {"OLD", "NEW", "KEEP"} <= set(overlap)
    book = load_membership_book(path)
    assert book is not None
    assert book.allows("OLD", date(2014, 1, 2))
    assert not book.allows("OLD", date(2015, 6, 2))
    assert not book.allows("NEW", date(2015, 12, 31))


def test_missing_membership_is_labeled_live_fallback(tmp_path: Path) -> None:
    missing = tmp_path / "nope.csv"
    source = resolve_membership_source(missing)
    assert source.universe_type == UNIVERSE_LIVE_WATCHLIST
    assert source.path is None
    report = validate_membership_file(missing)
    assert report["ok"] is False


def test_existing_sp500_pit_file_is_partial_not_verified_sp1500(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        sp1500_membership, "DEFAULT_MEMBERSHIP_PATH", tmp_path / "sp1500_membership.csv"
    )
    monkeypatch.setattr(
        sp1500_membership, "EODHD_SP1500_PATH", tmp_path / "eodhd_membership_sp1500.csv"
    )
    source = resolve_membership_source()
    assert source.path == sp1500_membership.SP500_PIT_PATH
    assert source.universe_type in {UNIVERSE_PARTIAL_PIT, "verified_point_in_time"}
    assert source.universe_type != UNIVERSE_LIVE_WATCHLIST
    assert source.universe_type == UNIVERSE_PARTIAL_PIT
    assert "S&P 400/600 history is absent" in source.coverage_note


def test_compact_sp1500_file_takes_precedence_over_sp500_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    compact = tmp_path / "membership_sp1500.csv"
    compact.write_text(
        "ticker,start_date,end_date,index\n"
        "AAA,2010-01-01,,sp500\n"
        "BBB,2010-01-01,,sp400\n"
        "CCC,2010-01-01,,sp600\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        sp1500_membership, "DEFAULT_MEMBERSHIP_PATH", tmp_path / "sp1500_membership.csv"
    )
    monkeypatch.setattr(sp1500_membership, "EODHD_SP1500_PATH", compact)
    source = resolve_membership_source()
    assert source.path == compact
    assert source.universe_type == UNIVERSE_PARTIAL_PIT
    assert "EODHD compact S&P 1500 spells" in source.coverage_note
    assert "S&P 400/600 history is absent" not in source.coverage_note
