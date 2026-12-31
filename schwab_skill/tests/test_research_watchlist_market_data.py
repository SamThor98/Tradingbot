"""Watchlist market-data adapter: cutoff, path safety, tenant fail-closed, no aliases."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from core.research_watchlist_market_data import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    MAX_TICKERS,
    SCHEMA_ID,
    assemble_watchlist_market_data,
    parse_iso_as_of,
    research_watchlist_market_data_contract,
    resolve_ticker_path,
)

AS_OF = "2026-12-29"


def _write_csv(path: Path, rows: list[tuple[str, float]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["date,close"]
    lines.extend(f"{stamp},{close}" for stamp, close in rows)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _session_rows(end: str, closes: list[float]) -> list[tuple[str, float]]:
    year, month, day = (int(part) for part in end.split("-"))
    from datetime import date, timedelta

    cursor = date(year, month, day)
    stamps: list[str] = []
    while len(stamps) < len(closes):
        if cursor.weekday() < 5:
            stamps.append(cursor.isoformat())
        cursor -= timedelta(days=1)
    stamps.reverse()
    return list(zip(stamps, closes, strict=True))


def _compact(tmp_path: Path) -> Path:
    root = tmp_path / "compact"
    spy = _session_rows(AS_OF, [100 + i for i in range(25)])
    aaa = _session_rows(AS_OF, [50 + i for i in range(25)])
    _write_csv(root / "eod_extra" / "SPY.csv", spy)
    _write_csv(root / "eod" / "AAA.csv", aaa)
    _write_csv(root / "eod" / "BBB.csv", _session_rows("2026-12-18", [20 + i for i in range(25)]))
    (root / "eod").mkdir(parents=True, exist_ok=True)
    return root


def _scope(root: Path) -> dict[str, str]:
    return {"compact_dir": str(root)}


def test_contract_is_price_only_and_tenant_default() -> None:
    contract = research_watchlist_market_data_contract()
    assert contract["schema_id"] == SCHEMA_ID
    assert contract["audience_default"] == AUDIENCE_TENANT
    assert contract["tenant_reads_disk"] is False
    assert contract["price_only"] is True
    assert contract["promotion"] is False
    assert contract["alias_guessing"] is False
    assert contract["max_tickers"] == MAX_TICKERS
    assert contract["reject_reparse"] is True
    assert contract["trusted_compact_root"].replace("\\", "/").endswith("data/eodhd/compact")


def test_parse_iso_as_of_requires_exact_calendar_date() -> None:
    parsed = parse_iso_as_of(AS_OF)
    assert parsed is not None
    assert parsed.isoformat() == AS_OF
    assert parse_iso_as_of("2026-12-29T00:00:00Z") is None
    assert parse_iso_as_of("2026-13-01") is None
    assert parse_iso_as_of("2026-12-29 ") == parse_iso_as_of("2026-12-29")
    assert parse_iso_as_of("29-12-2026") is None


def test_tenant_fail_closed_does_not_read_injected_cache(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    payload = assemble_watchlist_market_data(["AAA"], AS_OF, _scope(root), audience=AUDIENCE_TENANT)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_local_reads_forbidden"
    assert payload["rows"] == []
    assert payload["authorized"] is False
    defaulted = assemble_watchlist_market_data(["AAA"], AS_OF, _scope(root))
    assert defaulted["reason"] == "tenant_local_reads_forbidden"


def test_operator_measures_close_and_matched_spy_relative(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    payload = assemble_watchlist_market_data(["AAA"], AS_OF, _scope(root), audience=AUDIENCE_OPERATOR)
    assert payload["status"] == "ok"
    row = payload["rows"][0]
    assert row["ticker"] == "AAA"
    assert row["close"] == 74.0
    assert row["close_date"] == AS_OF
    assert row["missing"] is False
    assert row["stale"] is False
    assert row["price_only"] is True
    assert row["horizons"]["1"]["status"] == "ok"
    assert row["horizons"]["5"]["vs_spy_pp"] is not None
    assert row["horizons"]["20"]["n_matched_dates"] == 21
    assert row["provenance"]["relpath"] == "eod/AAA.csv"
    assert row["provenance"]["abspath_omitted"] is True
    assert payload["promotion"] is False
    assert payload["places_order"] is False


def test_invalid_unknown_missing_stale_and_boundary(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    invalid_cutoff = assemble_watchlist_market_data(["AAA"], "2026-12-29T12:00:00", _scope(root), AUDIENCE_OPERATOR)
    assert invalid_cutoff["status"] == "invalid"
    assert invalid_cutoff["reason"] == "invalid_as_of"

    invalid_ticker = assemble_watchlist_market_data(["??"], AS_OF, _scope(root), AUDIENCE_OPERATOR)
    assert invalid_ticker["status"] == "rejected"
    assert invalid_ticker["reason"] == "invalid_ticker"

    unknown = assemble_watchlist_market_data(["ZZZZ"], AS_OF, _scope(root), AUDIENCE_OPERATOR)
    assert unknown["rows"][0]["missing"] is True
    assert unknown["rows"][0]["close"] is None
    assert unknown["rows"][0]["reason"] == "price_file_missing"
    assert unknown["rows"][0]["horizons"]["1"]["vs_spy_pp"] is None

    stale = assemble_watchlist_market_data(["BBB"], AS_OF, _scope(root), AUDIENCE_OPERATOR)
    assert stale["rows"][0]["stale"] is True
    assert stale["rows"][0]["close_date"] == "2026-12-18"
    assert stale["rows"][0]["horizons"]["1"]["reason"] == "missing_matched_session"

    before_history = assemble_watchlist_market_data(["AAA"], "2010-01-04", _scope(root), AUDIENCE_OPERATOR)
    assert before_history["rows"][0]["reason"] == "price_unavailable_on_or_before_cutoff"
    assert before_history["rows"][0]["close"] is None

    too_many = assemble_watchlist_market_data(
        [f"T{i:02d}" for i in range(MAX_TICKERS + 1)], AS_OF, _scope(root), AUDIENCE_OPERATOR
    )
    assert too_many["reason"] == "ticker_cap_exceeded"

    extra_scope = assemble_watchlist_market_data(
        ["AAA"],
        AS_OF,
        {"compact_dir": str(root), "holdings": ["AAA"]},
        AUDIENCE_OPERATOR,
    )
    assert extra_scope["reason"] == "invalid_scope"


def test_no_alias_guessing_and_path_escape_rejected(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    _write_csv(root / "eod" / "BRK-B.csv", _session_rows(AS_OF, [10 + i for i in range(25)]))
    guessed = assemble_watchlist_market_data(["BRK.B"], AS_OF, _scope(root), AUDIENCE_OPERATOR)
    assert guessed["rows"][0]["reason"] == "price_file_missing"
    path, reason = resolve_ticker_path(root, "../AAA")
    assert path is None
    assert reason == "invalid_ticker"
    escaped, escaped_reason = resolve_ticker_path(root, "AAA/../../SPY")
    assert escaped is None
    assert escaped_reason == "invalid_ticker"


def test_ambiguous_and_non_regular_files_fail_closed(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    _write_csv(root / "eod" / "AAA.parquet", _session_rows(AS_OF, [1.0, 2.0]))
    payload = assemble_watchlist_market_data(["AAA"], AS_OF, _scope(root), AUDIENCE_OPERATOR)
    assert payload["rows"][0]["reason"] == "price_file_ambiguous"
    folder = root / "eod" / "CCC.csv"
    folder.mkdir()
    blocked = assemble_watchlist_market_data(["CCC"], AS_OF, _scope(root), AUDIENCE_OPERATOR)
    assert blocked["rows"][0]["reason"] == "price_file_not_regular"


def _make_dir_reparse(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target, target_is_directory=True)
        return
    except OSError:
        pass
    if os.name == "nt":
        import _winapi

        getattr(_winapi, "CreateJunction")(str(target), str(link))
        return
    pytest.skip("directory reparse creation is not permitted")


def _make_file_reparse(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target)
        return
    except OSError:
        pass
    if os.name == "nt":
        holder = link.parent / f"{link.stem}_reparse_target"
        holder.mkdir(exist_ok=True)
        import _winapi

        getattr(_winapi, "CreateJunction")(str(holder), str(link))
        return
    pytest.skip("file reparse creation is not permitted")


def test_within_root_symlink_and_reparse_alias_rejected(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    target = root / "eod" / "AAA.csv"
    alias = root / "eod" / "CCC.csv"
    _make_file_reparse(alias, target)
    path, reason = resolve_ticker_path(root, "CCC")
    assert path is None
    assert reason == "price_file_symlink"
    payload = assemble_watchlist_market_data(["CCC"], AS_OF, _scope(root), AUDIENCE_OPERATOR)
    assert payload["rows"][0]["reason"] == "price_file_symlink"
    assert payload["rows"][0]["close"] is None

    alias_root = tmp_path / "compact_alias"
    _make_dir_reparse(alias_root, root)
    scoped = assemble_watchlist_market_data(["AAA"], AS_OF, {"compact_dir": str(alias_root)}, AUDIENCE_OPERATOR)
    assert scoped["reason"] == "invalid_scope"
    assert scoped["rows"] == []


def test_benchmark_stale_and_incomplete_horizons_are_partial(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    _write_csv(root / "eod_extra" / "SPY.csv", _session_rows("2026-12-18", [100 + i for i in range(25)]))
    stale_spy = assemble_watchlist_market_data(["AAA"], AS_OF, _scope(root), AUDIENCE_OPERATOR)
    assert stale_spy["benchmark"]["stale"] is True
    assert stale_spy["benchmark"]["aligned_to"] == "cached_spy_session"
    assert stale_spy["status"] == "partial"
    assert stale_spy["rows"][0]["status"] == "partial"

    short = tmp_path / "short"
    _write_csv(short / "eod_extra" / "SPY.csv", _session_rows(AS_OF, [100.0, 101.0, 102.0]))
    _write_csv(short / "eod" / "AAA.csv", _session_rows(AS_OF, [50.0, 51.0, 52.0]))
    incomplete = assemble_watchlist_market_data(["AAA"], AS_OF, _scope(short), AUDIENCE_OPERATOR)
    assert incomplete["rows"][0]["close"] == 52.0
    assert incomplete["rows"][0]["horizons"]["5"]["status"] != "ok"
    assert incomplete["rows"][0]["status"] == "partial"
    assert incomplete["status"] == "partial"
