"""Weekly stage view: calendar, arithmetic, fail-closed reasons, and the route.

Hermetic. Bars are small CSV files in tmp_path, the watchlist is in-memory
SQLite, and any socket connection fails the test.
"""

from __future__ import annotations

import csv
import json
import socket
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from core import research_weekly_stage as stage

SKILL_DIR = Path(__file__).resolve().parents[1]
ROUTE = "/api/research-desk/weekly-stage"
AS_OF = date(2026, 12, 29)
TODAY = date(2026, 12, 30)

# ICE NYSE Group 2026/2027 full-day holiday calendar.
OFFICIAL_CLOSURES = {
    2026: "01-01 01-19 02-16 04-03 05-25 06-19 07-03 09-07 11-26 12-25",
    2027: "01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24",
}


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    original = socket.socket.connect

    def _connect(self: socket.socket, address: Any) -> Any:
        if isinstance(address, tuple) and address and address[0] in {"127.0.0.1", "::1"}:
            return original(self, address)
        raise AssertionError("weekly stage must not open a network connection")

    monkeypatch.setattr(socket.socket, "connect", _connect)


def _sessions(end: date = AS_OF, weeks: int = 40) -> list[date]:
    start = end - timedelta(weeks=weeks)
    days = [start + timedelta(days=offset) for offset in range((end - start).days + 1)]
    return [day for day in days if day.weekday() < 5 and day not in stage.nyse_full_closures(day.year)]


def _write(compact: Path, ticker: str, bars: list[tuple[date, float]], folder: str = "eod") -> None:
    target = compact / folder
    target.mkdir(parents=True, exist_ok=True)
    with (target / f"{ticker}.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["date", "close"])
        writer.writerows((day.isoformat(), close) for day, close in bars)


def _trend(step: float, days: list[date]) -> list[tuple[date, float]]:
    return [(day, 100.0 + step * index) for index, day in enumerate(days)]


@pytest.fixture
def compact(tmp_path: Path) -> Path:
    root = tmp_path / "compact"
    days = _sessions()
    _write(root, "SPY", _trend(0.1, days), folder="eod_extra")
    _write(root, "UP", _trend(0.5, days))
    _write(root, "DOWN", _trend(-0.3, days))
    # Rising for most of the window, then one hard drop: the average still rises.
    _write(root, "DROP", [(day, 50.0 if day >= date(2026, 12, 21) else close) for day, close in _trend(0.5, days)])
    _write(root, "YOUNG", _trend(0.5, days[-60:]))
    _write(root, "GAP", [bar for bar in _trend(0.5, days) if bar[0] != date(2026, 10, 2)])
    _write(root, "JUMP", _trend(0.5, days))
    (root / stage.JUMP_LIST_NAME).write_text("JUMP\nICON_old\n", encoding="utf-8")
    return root


def _build(compact: Path, tickers: list[str], as_of: str | None = "2026-12-29", **kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("today", TODAY)
    return stage.build_weekly_stage(tickers, as_of, {"compact_dir": str(compact)}, audience="operator", **kwargs)


@pytest.mark.parametrize("year", sorted(OFFICIAL_CLOSURES))
def test_closures_match_the_official_calendar(year: int) -> None:
    expected = {date.fromisoformat(f"{year}-{day}") for day in OFFICIAL_CLOSURES[year].split()}
    assert stage.nyse_full_closures(year) == expected


def test_december_31_stays_a_trading_day() -> None:
    assert stage.last_session_of_week(date(2021, 12, 29)) == date(2021, 12, 31)
    assert stage.last_session_of_week(date(2027, 12, 29)) == date(2027, 12, 31)


def test_endpoints_skip_the_partial_week_and_cross_years() -> None:
    endpoints = stage.completed_week_endpoints(AS_OF)
    assert len(endpoints) == 34
    assert (endpoints[0], endpoints[-1]) == (date(2026, 5, 8), date(2026, 12, 24))
    assert date(2026, 7, 2) in endpoints
    assert stage.completed_week_endpoints(date(2026, 12, 23))[-1] == date(2026, 12, 18)
    assert stage.completed_week_endpoints(date(2027, 1, 8), 3) == [
        date(2026, 12, 24),
        date(2026, 12, 31),
        date(2027, 1, 8),
    ]


def test_contexts_and_arithmetic(compact: Path) -> None:
    payload = _build(compact, ["UP", "DOWN", "DROP"])
    assert payload["status"] == "ok"
    assert payload["as_of"] == "2026-12-29"
    assert payload["latest_completed_week_close"] == "2026-12-24"
    assert [row["context"] for row in payload["rows"]] == ["stage2_compatible", "stage4_compatible", "indeterminate"]

    closes = dict(_trend(0.5, _sessions()))
    weekly = [closes[day] for day in stage.completed_week_endpoints(AS_OF)]
    row = payload["rows"][0]
    average, prior = sum(weekly[4:]) / 30, sum(weekly[:30]) / 30
    assert row["weekly_close"] == weekly[-1]
    assert row["ma30"] == pytest.approx(average)
    assert row["ma30_slope_pct"] == pytest.approx((average / prior - 1) * 100)
    assert row["close_vs_ma30_pct"] == pytest.approx((weekly[-1] / average - 1) * 100)
    assert row["provenance"]["relpath"] == "eod/UP.csv"


def test_unmeasured_names_say_why_and_carry_no_metrics(compact: Path) -> None:
    payload = _build(compact, ["UP", "YOUNG", "GAP", "JUMP", "ABSENT"])
    assert payload["status"] == "partial"
    assert payload["reason"] == "some_names_unmeasured"
    assert payload["measured_count"] == 1
    assert {row["ticker"]: row["reason"] for row in payload["rows"]} == {
        "UP": None,
        "YOUNG": "history_too_short",
        "GAP": "missing_week_close",
        "JUMP": "price_jump_flagged",
        "ABSENT": "price_file_missing",
    }
    for row in payload["rows"][1:]:
        assert row["context"] == "unknown"
        assert row["ma30"] is row["ma30_slope_pct"] is row["close_vs_ma30_pct"] is None


def test_later_bars_do_not_change_an_earlier_as_of(compact: Path) -> None:
    before = _build(compact, ["UP"], "2026-12-18")
    _write(
        compact, "UP", [(day, 1.0 if day > date(2026, 12, 18) else close) for day, close in _trend(0.5, _sessions())]
    )
    after = _build(compact, ["UP"], "2026-12-18")
    assert before["latest_completed_week_close"] == "2026-12-18"
    assert after["rows"][0]["ma30"] == before["rows"][0]["ma30"]


def test_omitted_as_of_uses_the_cache_and_flags_a_newer_week(compact: Path) -> None:
    current = _build(compact, ["UP"], None)
    assert (current["as_of"], current["as_of_source"]) == ("2026-12-29", "latest_cached_benchmark_session")
    assert current["newer_completed_week_missing"] is False
    later = _build(compact, ["UP"], None, today=date(2027, 1, 11))
    assert later["as_of"] == "2026-12-29"
    assert later["newer_completed_week_missing"] is True


def test_missing_jump_list_is_reported(compact: Path) -> None:
    (compact / stage.JUMP_LIST_NAME).unlink()
    payload = _build(compact, ["UP"])
    assert (payload["status"], payload["reason"]) == ("partial", "price_jump_list_missing")


def test_unreadable_jump_list_does_not_score_flagged_names(compact: Path) -> None:
    flagged = compact / stage.JUMP_LIST_NAME
    flagged.write_text("JUMP\n" + ("X" * (stage.MAX_JUMP_LIST_BYTES + 1)), encoding="utf-8")
    oversized = _build(compact, ["JUMP"])
    assert (oversized["status"], oversized["reason"], oversized["rows"]) == (
        "unavailable",
        "price_jump_list_unreadable",
        [],
    )
    flagged.unlink()
    flagged.mkdir()
    as_dir = _build(compact, ["JUMP"])
    assert (as_dir["status"], as_dir["reason"], as_dir["rows"]) == ("unavailable", "price_jump_list_unreadable", [])


@pytest.mark.parametrize(
    ("tickers", "as_of", "status", "reason"),
    [
        (["UP"], "2026-12-29T00:00:00", "invalid", "invalid_as_of"),
        (["UP"], "2027-01-04", "invalid", "as_of_in_future"),
        (["../UP"], "2026-12-29", "rejected", "invalid_ticker"),
        ([], "2026-12-29", "unavailable", "watchlist_empty"),
        ([f"T{n}" for n in range(61)], "2026-12-29", "rejected", "ticker_cap_exceeded"),
        (["ABSENT"], "2026-12-29", "unavailable", "no_measured_names"),
    ],
)
def test_bad_requests_fail_closed(compact: Path, tickers: list[str], as_of: str, status: str, reason: str) -> None:
    payload = _build(compact, tickers, as_of)
    assert (payload["status"], payload["reason"]) == (status, reason)


def test_cache_gaps_fail_closed(compact: Path, tmp_path: Path) -> None:
    behind = _build(compact, ["UP"], "2027-01-08", today=date(2027, 1, 11))
    assert behind["reason"] == "cache_behind_as_of"
    assert behind["cache_through"] == "2026-12-29"
    assert behind["rows"] == [] and behind["count"] is None

    _write(compact, "SPY", [bar for bar in _trend(0.1, _sessions()) if bar[0] != date(2026, 9, 4)], folder="eod_extra")
    assert _build(compact, ["UP"])["reason"] == "benchmark_week_gap"
    (compact / "eod_extra" / "SPY.csv").unlink()
    assert _build(compact, ["UP"])["reason"] == "benchmark_unavailable"
    assert _build(tmp_path / "nowhere", ["UP"])["reason"] == "invalid_scope"


def test_tenant_reads_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(stage, "_load_series", lambda *_a, **_k: pytest.fail("tenant read the bar cache"))
    payload = stage.build_weekly_stage(["UP"], None, {"compact_dir": "x"}, today=TODAY)
    assert (payload["audience"], payload["authorized"]) == ("tenant", False)
    assert payload["reason"] == "tenant_local_reads_forbidden"


@pytest.fixture
def watchlist() -> Iterator[sessionmaker[Session]]:
    from webapp.models import FiWatchlist

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    FiWatchlist.__table__.create(engine)
    yield sessionmaker(bind=engine)
    engine.dispose()


@pytest.fixture
def client(compact: Path, watchlist: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    from webapp.routes import research_stage_digest as routes

    monkeypatch.setenv("EODHD_COMPACT_DIR", str(compact))
    monkeypatch.setattr(routes, "_db", watchlist)
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as test_client:
        yield test_client


def _data(client: TestClient, **params: str) -> dict[str, Any]:
    response = client.get(ROUTE, params=params)
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    payload = body["data"]
    assert payload["research_only"] is True and payload["read_only"] is True
    assert payload["promotion"] is False and payload["signal"] is False and payload["places_order"] is False
    return payload


def test_route_reads_the_saved_watchlist_without_seeding_it(
    client: TestClient, watchlist: sessionmaker[Session], compact: Path
) -> None:
    from webapp.models import FiWatchlist

    assert _data(client, as_of="2026-12-29")["reason"] == "watchlist_empty"
    with watchlist() as db:
        assert db.query(FiWatchlist).count() == 0
        db.add_all([FiWatchlist(ticker="UP", role="bench"), FiWatchlist(ticker="DOWN", role="watch")])
        db.commit()
    payload = _data(client, as_of="2026-12-29")
    assert [(row["ticker"], row["role"]) for row in payload["rows"]] == [("UP", "bench"), ("DOWN", "watch")]
    assert payload["authorized"] is True
    assert str(compact) not in json.dumps(payload)
    with watchlist() as db:
        assert db.query(FiWatchlist).count() == 2


def test_route_takes_explicit_tickers_and_rejects_other_params(client: TestClient) -> None:
    assert [row["ticker"] for row in _data(client, tickers="up,down", as_of="2026-12-29")["rows"]] == ["UP", "DOWN"]
    assert _data(client, tickers="UP", compact_dir="C:/x")["reason"] == "unexpected_query"


def test_route_is_unavailable_when_data_or_watchlist_is_missing(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def _broken() -> Any:
        return sessionmaker(bind=create_engine("sqlite://"))()

    monkeypatch.setattr("webapp.routes.research_stage_digest._db", _broken)
    assert _data(client)["reason"] == "watchlist_unavailable"
    monkeypatch.setenv("EODHD_COMPACT_DIR", str(tmp_path / "nowhere"))
    payload = _data(client, tickers="UP", as_of="2026-12-29")
    assert (payload["status"], payload["authorized"]) == ("unavailable", False)
    assert payload["as_of"] == "2026-12-29"


@pytest.mark.raw_auth
def test_route_requires_credentials(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "expected-key")
    assert client.get(ROUTE).status_code in {401, 403}


def test_main_mounts_the_router_and_saas_does_not() -> None:
    webapp = SKILL_DIR / "webapp"
    assert "app.include_router(research_stage_digest_router)" in (webapp / "main.py").read_text(encoding="utf-8")
    assert "research_stage_digest" not in (webapp / "main_saas.py").read_text(encoding="utf-8")
