"""Display-only Ready-Bench desk: zones, IWM gate, R sizing, and auth."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.ready_bench import (
    CASH_BANNER,
    ZONE_AT_ADD,
    ZONE_BELOW_FLOOR,
    ZONE_BELOW_STOP,
    ZONE_BETWEEN,
    ZONE_IN_STARTER,
    ZONE_UNAVAILABLE,
    build_ready_bench,
    classify_zone,
    days_to_event,
    load_config,
    sizing_plan_r,
    trading_days_between,
)
from webapp.routes.ready_bench import router

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = SKILL_DIR / "config" / "ready_bench.json"
AS_OF = date(2026, 12, 30)


def _weekdays_ending(end: date, count: int) -> list[date]:
    days: list[date] = []
    cursor = end
    while len(days) < count:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor -= timedelta(days=1)
    days.reverse()
    return days


def _write_csv(path: Path, closes: list[tuple[date, float]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["date,close"]
    for stamp, close in closes:
        lines.append(f"{stamp.isoformat()},{close}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _series(end: date, last_close: float, count: int = 5, base: float | None = None) -> list[tuple[date, float]]:
    days = _weekdays_ending(end, count)
    start = base if base is not None else last_close
    if count == 1:
        return [(days[0], last_close)]
    step = (last_close - start) / float(count - 1)
    return [(stamp, start + step * idx) for idx, stamp in enumerate(days)]


def _write_iwm(compact: Path, last_close: float, *, sma_base: float = 100.0, parquet: bool = False) -> None:
    rows = _series(AS_OF, last_close, count=220, base=sma_base)
    folder = compact / "eod_extra"
    folder.mkdir(parents=True, exist_ok=True)
    if parquet:
        frame = pd.DataFrame({"date": [stamp.isoformat() for stamp, _ in rows], "close": [close for _, close in rows]})
        frame.to_parquet(folder / "IWM.parquet", index=False)
    else:
        _write_csv(folder / "IWM.csv", rows)


def _write_ticker(compact: Path, ticker: str, last_close: float, *, last_date: date = AS_OF) -> None:
    _write_csv(compact / "eod" / f"{ticker}.csv", _series(last_date, last_close, count=8, base=last_close))


def _install_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, compact: Path) -> None:
    monkeypatch.setenv("READY_BENCH_CONFIG_PATH", str(DEFAULT_CONFIG))
    monkeypatch.setenv("READY_BENCH_COMPACT_DIR", str(compact))
    monkeypatch.setenv("READY_BENCH_PRICE_CACHE_DIR", str(tmp_path / "price_cache"))
    monkeypatch.setenv("READY_BENCH_FILING_DB", str(tmp_path / "missing-filing.db"))


def _seed_bench(compact: Path, prices: dict[str, float], iwm_close: float = 110.0) -> None:
    _write_iwm(compact, iwm_close)
    defaults = {"NTCT": 35.0, "KLIC": 54.0, "PLAB": 19.0, "STAA": 23.5, "PEGA": 26.9, "USLM": 98.0}
    defaults.update(prices)
    for ticker, close in defaults.items():
        _write_ticker(compact, ticker, close)


@pytest.fixture
def compact(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "compact"
    (root / "eod").mkdir(parents=True)
    (root / "eod_extra").mkdir(parents=True)
    _install_env(monkeypatch, tmp_path, root)
    return root


def test_config_is_versioned_and_lists_six_bench_names() -> None:
    payload = json.loads(DEFAULT_CONFIG.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1
    assert payload["system"] == "B0_IWM"
    assert payload["direction"] == "long_only"
    assert payload["min_slots"] == 4
    assert payload["max_slots"] == 6
    assert payload["hard_stop_pct"] == -12.0
    tickers = [row["ticker"] for row in payload["bench"]]
    assert tickers == ["NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM"]
    klic = next(row for row in payload["bench"] if row["ticker"] == "KLIC")
    assert klic["tags"] == ["Cyclical exception"]


def test_classify_zone_covers_every_state() -> None:
    floor = 34.38
    starter_low = 34.40
    starter_high = 35.90
    stop = 30.93
    adds = [40.88]
    assert (
        classify_zone(None, floor=floor, starter_low=starter_low, starter_high=starter_high, stop=stop, adds=adds)
        == ZONE_UNAVAILABLE
    )
    assert (
        classify_zone(30.0, floor=floor, starter_low=starter_low, starter_high=starter_high, stop=stop, adds=adds)
        == ZONE_BELOW_STOP
    )
    assert (
        classify_zone(34.0, floor=floor, starter_low=starter_low, starter_high=starter_high, stop=stop, adds=adds)
        == ZONE_BELOW_FLOOR
    )
    assert (
        classify_zone(35.0, floor=floor, starter_low=starter_low, starter_high=starter_high, stop=stop, adds=adds)
        == ZONE_IN_STARTER
    )
    assert (
        classify_zone(38.0, floor=floor, starter_low=starter_low, starter_high=starter_high, stop=stop, adds=adds)
        == ZONE_BETWEEN
    )
    assert (
        classify_zone(41.0, floor=floor, starter_low=starter_low, starter_high=starter_high, stop=stop, adds=adds)
        == ZONE_AT_ADD
    )


def test_ready_bench_rows_cover_zone_states_and_klic_tag(compact: Path) -> None:
    _seed_bench(
        compact,
        {
            "NTCT": 30.0,
            "KLIC": 54.0,
            "PLAB": 17.0,
            "STAA": 23.5,
            "PEGA": 29.0,
            "USLM": 114.0,
        },
    )
    payload = build_ready_bench(as_of=AS_OF)
    assert payload["display_only"] is True
    assert payload["execution_enabled"] is False
    by_ticker = {row["ticker"]: row for row in payload["rows"]}
    assert by_ticker["NTCT"]["zone_status"]["id"] == ZONE_BELOW_STOP
    assert by_ticker["PLAB"]["zone_status"]["id"] == ZONE_BELOW_FLOOR
    assert by_ticker["STAA"]["zone_status"]["id"] == ZONE_IN_STARTER
    assert by_ticker["PEGA"]["zone_status"]["id"] == ZONE_BETWEEN
    assert by_ticker["USLM"]["zone_status"]["id"] == ZONE_AT_ADD
    assert by_ticker["KLIC"]["cyclical_exception"] is True
    assert "Cyclical exception" in by_ticker["KLIC"]["tags"]
    assert by_ticker["KLIC"]["zone_status"]["id"] == ZONE_IN_STARTER
    assert by_ticker["NTCT"]["stop_derived"] is True
    assert by_ticker["NTCT"]["distances"]["floor_pct"] is not None


def test_iwm_gate_risk_on_and_cash(compact: Path) -> None:
    _seed_bench(compact, {}, iwm_close=110.0)
    open_gate = build_ready_bench(as_of=AS_OF)["iwm_gate"]
    assert open_gate["gate_open"] is True
    assert open_gate["state"] == "RISK_ON"
    assert open_gate["sma200"] is not None
    assert build_ready_bench(as_of=AS_OF)["cash_banner"] is None

    _write_iwm(compact, 90.0, sma_base=100.0)
    closed = build_ready_bench(as_of=AS_OF)
    assert closed["iwm_gate"]["gate_open"] is False
    assert closed["iwm_gate"]["state"] == "CASH"
    assert closed["cash_banner"] == CASH_BANNER
    assert closed["iwm_gate"]["banner"] == CASH_BANNER


def test_iwm_parquet_is_readable(compact: Path) -> None:
    _write_iwm(compact, 110.0, parquet=True)
    for ticker, close in {"NTCT": 35.0, "KLIC": 54.0, "PLAB": 19.0, "STAA": 23.5, "PEGA": 26.9, "USLM": 98.0}.items():
        _write_ticker(compact, ticker, close)
    gate = build_ready_bench(as_of=AS_OF)["iwm_gate"]
    assert gate["gate_open"] is True
    assert gate["last_close"] == pytest.approx(110.0)


def test_sizing_plan_r_and_twenty_percent_add_rail() -> None:
    config = load_config(DEFAULT_CONFIG)
    ntct = next(row for row in config["bench"] if row["ticker"] == "NTCT")
    klic = next(row for row in config["bench"] if row["ticker"] == "KLIC")
    ntct_stop = ((34.40 + 35.90) / 2.0) * 0.88
    ntct_plan = sizing_plan_r(ntct, config, ntct_stop)
    assert ntct_plan["entry"] == pytest.approx(34.40)
    assert ntct_plan["risk_per_share"] == pytest.approx(34.40 - ntct_stop)
    assert ntct_plan["starter_risk_r"] == 0.5
    assert ntct_plan["add_risk_r"] == 0.25
    assert ntct_plan["adds"][0]["within_add_rail"] is True
    klic_plan = sizing_plan_r(klic, config, 49.45)
    rails = {item["level"]: item["within_add_rail"] for item in klic_plan["adds"]}
    assert rails[62.79] is True
    assert rails[66.19] is False
    assert klic_plan["all_adds_within_rail"] is False


def test_days_to_trim_calendar_trading_and_urgency() -> None:
    as_of = date(2027, 1, 28)
    target = date(2027, 2, 4)
    block = days_to_event(as_of, target, 10)
    assert block["calendar_days"] == 7
    assert block["trading_days"] == trading_days_between(as_of, target)
    assert block["trading_days"] == 5
    assert block["urgent"] is True
    later = days_to_event(date(2026, 12, 30), target, 10)
    assert later["calendar_days"] == 36
    assert later["urgent"] is False


def test_missing_cache_fails_soft(compact: Path) -> None:
    _write_iwm(compact, 110.0)
    payload = build_ready_bench(as_of=AS_OF)
    assert payload["count"] == 6
    assert all(row["zone_status"]["id"] == ZONE_UNAVAILABLE for row in payload["rows"])
    assert all(row["missing"] is True for row in payload["rows"])
    assert payload["display_only"] is True


def test_stale_flag_when_last_bar_lags(compact: Path) -> None:
    _seed_bench(compact, {})
    _write_ticker(compact, "NTCT", 35.0, last_date=date(2026, 12, 18))
    row = next(item for item in build_ready_bench(as_of=AS_OF)["rows"] if item["ticker"] == "NTCT")
    assert row["stale"] is True
    assert row["last_date"] == "2026-12-18"


def test_filing_intel_reads_local_store(compact: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_bench(compact, {})
    db_path = tmp_path / "fi.db"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE fi_events (id INTEGER PRIMARY KEY, ticker TEXT, event_date TEXT, summary TEXT)")
    conn.execute(
        "INSERT INTO fi_events (ticker, event_date, summary) VALUES ('NTCT', '2026-12-15', 'Buyback authorization')"
    )
    conn.commit()
    conn.close()
    monkeypatch.setenv("READY_BENCH_FILING_DB", str(db_path))
    row = next(item for item in build_ready_bench(as_of=AS_OF)["rows"] if item["ticker"] == "NTCT")
    intel = row["filing_intel"]
    assert intel["available"] is True
    assert intel["event_count"] == 1
    assert intel["latest_event_date"] == "2026-12-15"
    assert intel["latest_headline"] == "Buyback authorization"
    assert intel["api_href"] == "/api/filing-intel/ticker/NTCT"
    missing = next(item for item in build_ready_bench(as_of=AS_OF)["rows"] if item["ticker"] == "PLAB")
    assert missing["filing_intel"]["event_count"] == 0


def test_route_returns_display_only_payload(compact: Path) -> None:
    _seed_bench(compact, {})
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    got = client.get("/api/ready-bench", params={"as_of": AS_OF.isoformat()})
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    assert body["data"]["display_only"] is True
    assert body["data"]["execution_enabled"] is False
    assert body["data"]["rails"]["system"] == "B0_IWM"
    assert client.post("/api/ready-bench").status_code == 405


@pytest.mark.raw_auth
def test_route_enforces_auth(compact: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_bench(compact, {})
    monkeypatch.setenv("WEB_API_KEY", "ready-bench-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    denied = client.get("/api/ready-bench")
    assert denied.status_code in {401, 503}
    allowed = client.get("/api/ready-bench", headers={"X-API-Key": "ready-bench-operator-key"})
    assert allowed.status_code == 200
    assert allowed.json()["ok"] is True
    assert allowed.json()["data"]["execution_enabled"] is False
