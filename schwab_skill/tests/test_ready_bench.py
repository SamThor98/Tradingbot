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
    UNAVAILABLE_BANNER,
    ZONE_AT_ADD,
    ZONE_BELOW_FLOOR,
    ZONE_BELOW_STARTER,
    ZONE_BELOW_STOP,
    ZONE_BETWEEN,
    ZONE_IN_STARTER,
    ZONE_UNAVAILABLE,
    build_ready_bench,
    classify_zone,
    days_to_event,
    load_config,
    parse_as_of,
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
    assert payload["gate"] == "IWM >= 200-day SMA (else 100% cash)"
    assert payload["min_slots"] == 4
    assert payload["max_slots"] == 6
    assert payload["max_slots_label"] == "4-6"
    assert payload["hard_stop_pct"] == -12.0
    assert payload["risk_per_trade_pct"] == 2.0
    assert payload["default_hard_stop_pct"] == -12.0
    assert payload["tier1_hard_stop_pct"] == -25.0
    assert payload["tier1_size_scale"] == 0.48
    assert payload["max_position_pct"] == 20.0
    assert payload["add_max_above_entry_pct"] == 20.0
    assert payload["pre_earnings_trim"] is True
    assert payload["starter_fraction"] == 0.5
    assert payload["add_fraction"] == 0.25
    assert payload["sizing_plan"] == "Hard floor first: 1/2 starter at the low, then +1/4 on a new breakout or retest"
    tickers = [row["ticker"] for row in payload["bench"]]
    assert tickers == ["NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM", "ETON", "DCTH", "QNST", "VCEL"]
    by_ticker = {row["ticker"]: row for row in payload["bench"]}
    ntct = by_ticker["NTCT"]
    assert ntct["floor"] == 34.38
    assert ntct["starter_low"] == 34.40
    assert ntct["starter_high"] == 35.90
    assert ntct["stop"] is None
    assert ntct["adds"] == [40.88]
    assert ntct["earnings_approx"] == "2027-02-04"
    assert ntct["action_label"] == "earnings ~Feb 4 (est.)"
    assert ntct["tags"] == []
    klic = by_ticker["KLIC"]
    assert klic["floor_low"] == 52.99
    assert klic["floor_high"] == 55.15
    assert klic["starter_low"] == 52.99
    assert klic["starter_high"] == 55.15
    assert klic["stop_low"] == 49.15
    assert klic["stop_high"] == 49.45
    assert klic["adds"] == [62.79, 66.19]
    assert klic["earnings_approx"] == "2027-02-03"
    assert klic["action_label"] == "earnings ~Feb 3 (est.)"
    assert klic["tags"] == ["Cyclical exception"]
    plab = by_ticker["PLAB"]
    assert plab["floor"] == 17.85
    assert plab["starter_low"] == 18.48
    assert plab["starter_high"] == 19.60
    assert plab["stop"] is None
    assert plab["adds"] == [20.06, 25.38]
    assert plab["trim_before"] == "2027-02-24"
    assert plab["action_label"] == "trim before ~Feb 24 (est.)"
    staa = by_ticker["STAA"]
    assert staa["floor"] is None
    assert staa["starter_low"] == 23.26
    assert staa["starter_high"] == 23.93
    assert staa["stop"] == 22.10
    assert staa["adds"] == [26.48, 29.57]
    assert staa["earnings_approx"] == "2027-03-02"
    pega = by_ticker["PEGA"]
    assert pega["floor"] is None
    assert pega["starter_low"] == 26.55
    assert pega["starter_high"] == 27.28
    assert pega["stop"] == 24.95
    assert pega["adds"] == [31.17]
    assert pega["trim_before"] == "2027-02-09"
    uslm = by_ticker["USLM"]
    assert uslm["floor"] is None
    assert uslm["starter_low"] == 96.27
    assert uslm["starter_high"] == 100.34
    assert uslm["stop"] == 90.50
    assert uslm["adds_zone"] == [113.50, 117.97]
    assert uslm["trim_before"] == "2027-02-03"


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
        classify_zone(34.39, floor=floor, starter_low=starter_low, starter_high=starter_high, stop=stop, adds=adds)
        == ZONE_BELOW_STARTER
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
    assert by_ticker["NTCT"]["stop_used"] == pytest.approx(((34.40 + 35.90) / 2.0) * 0.88)
    assert by_ticker["NTCT"]["hard_stop_pct"] == -12.0
    assert by_ticker["NTCT"]["size_scale_vs_normal"] == 1.0
    assert payload["rails"]["tier1_hard_stop_pct"] == -25.0
    assert payload["rails"]["tier1_size_scale"] == 0.48
    assert "0.48x" in str(payload["rails"]["rails_note"])
    assert by_ticker["NTCT"]["distances"]["floor_pct"] is not None
    assert by_ticker["NTCT"]["zone_status"]["color"] == "red"
    assert by_ticker["PLAB"]["zone_status"]["color"] == "amber"
    assert by_ticker["STAA"]["zone_status"]["color"] == "green"
    assert by_ticker["PEGA"]["zone_status"]["color"] == "blue"
    assert by_ticker["USLM"]["zone_status"]["color"] == "teal"


def test_price_below_starter_is_not_labeled_between(compact: Path) -> None:
    _seed_bench(compact, {"PLAB": 18.00, "STAA": 22.50})
    by_ticker = {row["ticker"]: row for row in build_ready_bench(as_of=AS_OF)["rows"]}
    assert by_ticker["PLAB"]["zone_status"]["id"] == ZONE_BELOW_STARTER
    assert by_ticker["PLAB"]["zone_status"]["label"] == "Below starter"
    assert by_ticker["STAA"]["zone_status"]["id"] == ZONE_BELOW_STARTER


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


def test_iwm_gate_open_when_close_equals_sma(compact: Path) -> None:
    rows = [(stamp, 100.0) for stamp in _weekdays_ending(AS_OF, 220)]
    _write_csv(compact / "eod_extra" / "IWM.csv", rows)
    for ticker, close in {"NTCT": 35.0, "KLIC": 54.0, "PLAB": 19.0, "STAA": 23.5, "PEGA": 26.9, "USLM": 98.0}.items():
        _write_ticker(compact, ticker, close)
    gate = build_ready_bench(as_of=AS_OF)["iwm_gate"]
    assert gate["sma200"] == pytest.approx(100.0)
    assert gate["last_close"] == pytest.approx(100.0)
    assert gate["gate_open"] is True
    assert gate["state"] == "RISK_ON"
    assert gate["banner"] is None


def test_iwm_missing_or_short_history_does_not_claim_below_sma(compact: Path) -> None:
    missing = build_ready_bench(as_of=AS_OF)
    assert missing["iwm_gate"]["gate_open"] is False
    assert missing["iwm_gate"]["state"] == "CASH"
    assert missing["iwm_gate"]["missing"] is True
    assert missing["cash_banner"] == UNAVAILABLE_BANNER
    assert missing["cash_banner"] != CASH_BANNER

    _write_csv(
        compact / "eod_extra" / "IWM.csv",
        _series(AS_OF, 110.0, count=10, base=100.0),
    )
    short = build_ready_bench(as_of=AS_OF)
    assert short["iwm_gate"]["missing"] is False
    assert short["iwm_gate"]["sma200"] is None
    assert short["iwm_gate"]["gate_open"] is False
    assert short["cash_banner"] == UNAVAILABLE_BANNER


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
    expected = {
        "PLAB": (16.7552, {20.06: True, 25.38: False}),
        "STAA": (22.10, {26.48: True, 29.57: False}),
        "PEGA": (24.95, {31.17: True}),
        "USLM": (90.50, {113.50: True, 117.97: False}),
    }
    for ticker, (stop, rail_map) in expected.items():
        entry = next(row for row in config["bench"] if row["ticker"] == ticker)
        plan = sizing_plan_r(entry, config, stop if ticker != "PLAB" else ((18.48 + 19.60) / 2.0) * 0.88)
        got = {item["level"]: item["within_add_rail"] for item in plan["adds"]}
        assert got == rail_map
        assert plan["starter_risk_r"] == 0.5
        assert plan["add_risk_r"] == 0.25
        assert plan["entry"] == pytest.approx(entry["starter_low"])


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
    same_day = days_to_event(target, target, 10)
    assert same_day["calendar_days"] == 0
    assert same_day["trading_days"] == 0
    assert same_day["urgent"] is True
    past = days_to_event(date(2027, 2, 5), target, 10)
    assert past["calendar_days"] == -1
    assert past["urgent"] is False
    weekend = days_to_event(date(2027, 1, 31), date(2027, 2, 3), 10)
    assert weekend["calendar_days"] == 3
    assert weekend["trading_days"] == 3


def test_missing_cache_fails_soft(compact: Path) -> None:
    _write_iwm(compact, 110.0)
    payload = build_ready_bench(as_of=AS_OF)
    assert payload["count"] == 10
    assert all(row["zone_status"]["id"] == ZONE_UNAVAILABLE for row in payload["rows"])
    assert all(row["missing"] is True for row in payload["rows"])
    assert payload["display_only"] is True
    intel = payload["rows"][0]["filing_intel"]
    assert intel["available"] is False
    assert intel["event_count"] == 0
    assert intel["api_href"] == "/api/filing-intel/ticker/NTCT"
    assert intel["ui_href"] == "/?screen=research&section=filings&ticker=NTCT"


def test_bars_after_as_of_are_ignored(compact: Path) -> None:
    _seed_bench(compact, {})
    path = compact / "eod" / "NTCT.csv"
    path.write_text("date,close\n2026-12-29,35.0\n2026-12-30,35.5\n2026-12-31,99.0\n", encoding="utf-8")
    row = next(item for item in build_ready_bench(as_of=AS_OF)["rows"] if item["ticker"] == "NTCT")
    assert row["last_close"] == pytest.approx(35.5)
    assert row["last_date"] == "2026-12-30"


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
    assert intel["ui_href"] == "/?screen=research&section=filings&ticker=NTCT"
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
    assert body["data"]["screener_candidates_read_only"] is True
    assert isinstance(body["data"]["screener_candidates"], list)
    assert client.post("/api/ready-bench").status_code == 405
    bad = client.get("/api/ready-bench", params={"as_of": "not-a-date"})
    assert bad.status_code == 200
    assert bad.json()["ok"] is False
    assert bad.json()["error"] == "as_of must be YYYY-MM-DD"


def test_parse_as_of_rejects_invalid_text() -> None:
    assert parse_as_of("2026-12-30") == AS_OF
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        parse_as_of("not-a-date")


def test_tier1_bench_row_uses_wider_stop_and_smaller_size(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, compact: Path
) -> None:
    payload = json.loads(DEFAULT_CONFIG.read_text(encoding="utf-8"))
    payload["bench"][0]["catalyst_tier"] = 1
    custom = tmp_path / "ready_bench_tier1.json"
    custom.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setenv("READY_BENCH_CONFIG_PATH", str(custom))
    _seed_bench(compact, {"NTCT": 35.0})
    row = next(item for item in build_ready_bench(as_of=AS_OF)["rows"] if item["ticker"] == "NTCT")
    assert row["catalyst_tier"] == 1
    assert row["hard_stop_pct"] == -25.0
    assert row["size_scale_vs_normal"] == 0.48
    assert row["stop_derived"] is True
    assert row["stop_used"] == pytest.approx(((34.40 + 35.90) / 2.0) * 0.75)
    assert row["sizing_plan_r"]["starter_fraction"] == pytest.approx(0.24)
    assert row["sizing_plan_r"]["size_scale_vs_normal"] == 0.48
    assert "-25%" in str(row["stop_and_sizing_plan"]["explanation"])
    assert "0.48x" in str(row["stop_and_sizing_plan"]["explanation"])


def test_tier2_bench_row_keeps_default_stop_and_full_size(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, compact: Path
) -> None:
    payload = json.loads(DEFAULT_CONFIG.read_text(encoding="utf-8"))
    payload["bench"][0]["catalyst_tier"] = 2
    custom = tmp_path / "ready_bench_tier2.json"
    custom.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setenv("READY_BENCH_CONFIG_PATH", str(custom))
    _seed_bench(compact, {"NTCT": 35.0})
    row = next(item for item in build_ready_bench(as_of=AS_OF)["rows"] if item["ticker"] == "NTCT")
    assert row["catalyst_tier"] == 2
    assert row["hard_stop_pct"] == -12.0
    assert row["size_scale_vs_normal"] == 1.0
    assert row["stop_used"] == pytest.approx(((34.40 + 35.90) / 2.0) * 0.88)
    assert row["sizing_plan_r"]["starter_fraction"] == pytest.approx(0.5)


def test_ready_bench_rails_note_follows_edited_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, compact: Path
) -> None:
    payload = json.loads(DEFAULT_CONFIG.read_text(encoding="utf-8"))
    payload["tier1_hard_stop_pct"] = -30.0
    payload["tier1_size_scale"] = 0.40
    payload["default_hard_stop_pct"] = -10.0
    payload["hard_stop_pct"] = -10.0
    payload["bench"][0]["catalyst_tier"] = 1
    custom = tmp_path / "ready_bench_edited_rails.json"
    custom.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setenv("READY_BENCH_CONFIG_PATH", str(custom))
    _seed_bench(compact, {"NTCT": 35.0})
    desk = build_ready_bench(as_of=AS_OF)
    note = str(desk["rails"]["rails_note"])
    assert "-30%" in note
    assert "0.40x" in note
    assert "-10%" in note
    row = next(item for item in desk["rows"] if item["ticker"] == "NTCT")
    assert row["hard_stop_pct"] == -30.0
    assert row["size_scale_vs_normal"] == 0.40
    assert "-30%" in str(row["stop_and_sizing_plan"]["explanation"])
    assert "0.40x" in str(row["stop_and_sizing_plan"]["explanation"])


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
