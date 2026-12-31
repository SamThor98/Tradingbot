"""Hermetic Ready Bench health: zones, countdown, pillar flips, API auth."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.bench_health import (
    classify_zone_status,
    compute_bench_health,
    days_to_trim_countdown,
    detect_pillar_flips,
    filter_bench_health,
    load_pillar4_label,
    load_ready_bench_config,
)
from webapp.routes.bench_health import router

AS_OF = date(2026, 12, 31)


def _write_json(path: Path, payload: Any) -> Path:
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _bench_config(path: Path, rows: list[dict[str, Any]]) -> Path:
    return _write_json(path, {"names": rows})


def _bars(close: float, stamp: str = "2026-12-30") -> list[dict[str, Any]]:
    return [{"date": stamp, "open": close, "high": close, "low": close, "close": close, "volume": 1000}]


def _states(**overrides: str) -> dict[str, str]:
    payload = {
        "p1_flow": "pass",
        "p2_price": "pass",
        "p3_catalyst": "pass",
        "p4_inflect": "fail",
    }
    payload.update(overrides)
    return payload


def _compute(
    tmp_path: Path,
    *,
    rows: list[dict[str, Any]],
    close: float | None = 10.5,
    today: dict[str, str] | None = None,
    yesterday: dict[str, dict[str, str]] | None = None,
    persist: bool = True,
    pillars_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    tmp_path.mkdir(parents=True, exist_ok=True)
    bench_path = _bench_config(tmp_path / "ready_bench.json", rows)
    history_path = tmp_path / "history.json"
    if yesterday is not None:
        _write_json(history_path, {"schema_id": "bench_health_history_v1", "snapshots": {"2026-12-30": yesterday}})
    pillars_path = None
    if pillars_config is not None:
        pillars_path = _write_json(tmp_path / "catalyst_tiers.json", pillars_config)
    states = today or _states()

    def bars_loader(ticker: str) -> tuple[list[dict[str, Any]], str | None]:
        if close is None:
            return [], None
        return _bars(close), "fixture"

    def pillar_loader(ticker: str) -> dict[str, Any]:
        return dict(states)

    return compute_bench_health(
        as_of=AS_OF,
        persist_history=persist,
        bench_path=bench_path,
        history_path=history_path,
        pillars_config_path=pillars_path,
        bars_loader=bars_loader,
        pillar_loader=pillar_loader,
    )


ZONE_ROW = {
    "ticker": "NTCT",
    "entry_zone": {"low": 10.0, "high": 12.0},
    "stop_price": 9.0,
    "trim_target": 15.0,
    "trim_date": "2027-01-20",
}


def test_zone_status_in_buy_zone_below_stop_trim_and_unmeasured() -> None:
    assert (
        classify_zone_status(10.5, entry_low=10.0, entry_high=12.0, stop_price=9.0, trim_target=15.0) == "in_buy_zone"
    )
    assert (
        classify_zone_status(8.5, entry_low=10.0, entry_high=12.0, stop_price=9.0, trim_target=15.0) == "below_stop"
    )
    assert (
        classify_zone_status(15.0, entry_low=10.0, entry_high=12.0, stop_price=9.0, trim_target=15.0)
        == "at_trim_target"
    )
    assert classify_zone_status(10.5, entry_low=None, entry_high=None, stop_price=None, trim_target=None) == "unmeasured"
    assert classify_zone_status(None, entry_low=10.0, entry_high=12.0, stop_price=9.0, trim_target=15.0) == "unmeasured"
    assert classify_zone_status(9.2, entry_low=10.0, entry_high=12.0, stop_price=9.0, trim_target=15.0) == "near_stop"
    assert (
        classify_zone_status(13.0, entry_low=10.0, entry_high=12.0, stop_price=9.0, trim_target=15.0) == "above_buy_zone"
    )


def test_compute_zone_cards_from_cached_bars(tmp_path: Path) -> None:
    payload = _compute(tmp_path, rows=[ZONE_ROW], close=10.5, persist=False)
    item = payload["items"][0]
    assert item["ticker"] == "NTCT"
    assert item["last_close"] == 10.5
    assert item["last_bar_date"] == "2026-12-30"
    assert item["zone_status"] == "in_buy_zone"
    assert item["pct_to_stop"] == pytest.approx(-14.29, abs=0.01)
    assert item["entry_zone"]["low"] == 10.0
    missing = _compute(tmp_path / "missing", rows=[{"ticker": "KLIC"}], close=None, persist=False)
    assert missing["items"][0]["zone_status"] == "unmeasured"
    assert missing["items"][0]["last_close"] is None


def test_default_bench_tickers_when_config_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("READY_BENCH_CONFIG_PATH", raising=False)
    config = load_ready_bench_config(tmp_path / "no-such-bench.json")
    assert config["tickers"] == ["NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM"]
    assert config["source"] == "default"
    assert all(row["stop_price"] is None for row in config["rows"])


def test_days_to_trim_countdown_states() -> None:
    overdue = days_to_trim_countdown({"trim_date": "2026-12-30"}, AS_OF)
    assert overdue["countdown_state"] == "overdue"
    assert overdue["calendar_days_to_trim"] == -1
    urgent = days_to_trim_countdown({"trim_date": "2027-01-05"}, AS_OF)
    assert urgent["countdown_state"] == "urgent_le_5d"
    assert urgent["calendar_days_to_trim"] == 5
    assert urgent["trading_days_to_trim"] == 3
    upcoming = days_to_trim_countdown({"earnings_date": "2027-01-20"}, AS_OF)
    assert upcoming["countdown_state"] == "upcoming"
    assert upcoming["calendar_days_to_trim"] == 20
    unscheduled = days_to_trim_countdown({}, AS_OF)
    assert unscheduled["countdown_state"] == "unscheduled"
    assert unscheduled["calendar_days_to_trim"] is None


def test_pillar_flips_upgrade_downgrade_none_and_no_prior(tmp_path: Path) -> None:
    labels = {
        "p1_flow": "Capital flows in",
        "p2_price": "Price action confirms",
        "p3_catalyst": "Catalyst significance",
        "p4_inflect": "Business about to inflect",
    }
    upgrade = detect_pillar_flips(_states(p1_flow="pass"), _states(p1_flow="fail"), labels=labels, compared_to_date="2026-12-30")
    assert upgrade["any_pillar_flipped"] is True
    assert upgrade["pillar_flips"][0]["direction"] == "upgraded"
    assert upgrade["pillar_flips"][0]["previous"] == "fail"
    assert upgrade["pillar_flips"][0]["current"] == "pass"
    downgrade = detect_pillar_flips(
        _states(p4_inflect="fail"),
        _states(p4_inflect="pass"),
        labels=labels,
        compared_to_date="2026-12-30",
    )
    assert downgrade["pillar_flips"][0]["pillar_key"] == "p4_inflect"
    assert downgrade["pillar_flips"][0]["direction"] == "downgraded"
    assert downgrade["pillar_flips"][0]["pillar_label"] == "Business about to inflect"
    none = detect_pillar_flips(_states(), _states(), labels=labels, compared_to_date="2026-12-30")
    assert none["any_pillar_flipped"] is False
    assert none["pillar_flips"] == []
    missing = detect_pillar_flips(_states(), None, labels=labels)
    assert missing["any_pillar_flipped"] is False
    assert missing["comparison_status"] == "no_prior_snapshot"
    assert missing["compared_to_date"] is None
    assert missing["pillar_flips"] == []

    first = _compute(tmp_path, rows=[ZONE_ROW], today=_states(p1_flow="fail"), persist=True)
    assert first["items"][0]["comparison_status"] == "no_prior_snapshot"
    assert first["items"][0]["any_pillar_flipped"] is False
    second = compute_bench_health(
        as_of=date(2027, 1, 1),
        persist_history=True,
        bench_path=tmp_path / "ready_bench.json",
        history_path=tmp_path / "history.json",
        bars_loader=lambda ticker: (_bars(10.5, "2026-12-31"), "fixture"),
        pillar_loader=lambda ticker: _states(p1_flow="pass"),
    )
    item = second["items"][0]
    assert item["compared_to_date"] == "2026-12-31"
    assert item["any_pillar_flipped"] is True
    assert item["pillar_flips"][0]["pillar_key"] == "p1_flow"
    assert item["pillar_flips"][0]["direction"] == "upgraded"


def _canonical_tiers(name: str) -> dict[str, Any]:
    source = Path(__file__).resolve().parents[1] / "config" / "catalyst_tiers.json"
    payload = json.loads(source.read_text(encoding="utf-8"))
    payload["pillar4_inflection"]["name"] = name
    return payload


def test_config_driven_pillar4_label_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from core.catalyst_tiers import clear_catalyst_tiers_cache

    path = _write_json(tmp_path / "catalyst_tiers.json", _canonical_tiers("Inflection watch"))
    monkeypatch.setenv("CATALYST_TIERS_CONFIG_PATH", str(path))
    clear_catalyst_tiers_cache()
    assert load_pillar4_label() == "Inflection watch"
    payload = _compute(
        tmp_path,
        rows=[ZONE_ROW],
        persist=False,
        pillars_config=_canonical_tiers("Business about to inflect"),
    )
    assert payload["pillar_labels"]["p4_inflect"] == "Business about to inflect"
    assert "quality growth business" not in json.dumps(payload).lower()
    fallback = load_pillar4_label(tmp_path / "missing-pillars.json")
    assert fallback == "Business about to inflect"
    clear_catalyst_tiers_cache()


def test_wave5_ready_bench_schema_maps_starter_stop_and_trim(tmp_path: Path) -> None:
    config = load_ready_bench_config(Path(__file__).resolve().parents[1] / "config" / "ready_bench.json")
    by_ticker = {row["ticker"]: row for row in config["rows"]}
    assert "NTCT" in by_ticker
    assert by_ticker["NTCT"]["entry_zone_low"] == 34.4
    assert by_ticker["NTCT"]["entry_zone_high"] == 35.9
    assert by_ticker["KLIC"]["stop_price"] == 49.15
    assert by_ticker["PLAB"]["trim_date"] == "2027-02-24"
    assert by_ticker["NTCT"]["earnings_date"] == "2027-02-04"
    fixture = _bench_config(
        tmp_path / "wave5.json",
        [],
    )
    fixture.write_text(
        json.dumps(
            {
                "bench": [
                    {
                        "ticker": "NTCT",
                        "starter_low": 34.4,
                        "starter_high": 35.9,
                        "stop": None,
                        "adds": [40.88],
                        "earnings_approx": "2027-02-04",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    mapped = load_ready_bench_config(fixture)
    assert mapped["rows"][0]["entry_zone_low"] == 34.4
    assert mapped["rows"][0]["trim_target"] == 40.88
    assert mapped["rows"][0]["earnings_date"] == "2027-02-04"


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_api_auth_and_flipped_only_filter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    history_path = tmp_path / "history.json"
    bench_path = _bench_config(
        tmp_path / "ready_bench.json",
        [
            ZONE_ROW,
            {
                "ticker": "KLIC",
                "entry_zone": {"low": 10.0, "high": 12.0},
                "stop_price": 9.0,
                "trim_target": 15.0,
                "trim_date": "2027-01-20",
            },
        ],
    )
    _write_json(
        history_path,
        {
            "schema_id": "bench_health_history_v1",
            "snapshots": {
                "2026-12-30": {
                    "NTCT": _states(p1_flow="fail"),
                    "KLIC": _states(),
                }
            },
        },
    )
    monkeypatch.setenv("READY_BENCH_CONFIG_PATH", str(bench_path))
    monkeypatch.setenv("BENCH_HEALTH_HISTORY_PATH", str(history_path))
    monkeypatch.setattr("core.bench_health.parse_as_of", lambda value=None: AS_OF)
    monkeypatch.setattr(
        "core.bench_health.default_bars_loader",
        lambda ticker: (_bars(10.5), "fixture"),
    )
    monkeypatch.setattr(
        "core.bench_health.default_pillar_loader",
        lambda snapshot=None: (lambda ticker: _states()),
    )
    client = _client()
    got = client.get("/api/bench-health")
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    data = body["data"]
    assert data["summary"]["total"] == 2
    assert data["summary"]["flipped_count"] == 1
    assert data["pillar_labels"]["p4_inflect"]
    tickers = [row["ticker"] for row in data["items"]]
    assert tickers == ["NTCT", "KLIC"]
    flipped = client.get("/api/bench-health", params={"flipped_only": True})
    assert [row["ticker"] for row in flipped.json()["data"]["items"]] == ["NTCT"]
    one = client.get("/api/bench-health", params={"ticker": "KLIC"})
    assert [row["ticker"] for row in one.json()["data"]["items"]] == ["KLIC"]
    filtered = filter_bench_health(data, ticker="NTCT", flipped_only=True)
    assert [row["ticker"] for row in filtered["items"]] == ["NTCT"]


def test_api_uses_canonical_catalyst_tiers_label(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from core.catalyst_tiers import clear_catalyst_tiers_cache

    history_path = tmp_path / "history.json"
    bench_path = _bench_config(tmp_path / "ready_bench.json", [ZONE_ROW])
    tiers_path = _write_json(tmp_path / "catalyst_tiers.json", _canonical_tiers("Inflection watch"))
    monkeypatch.setenv("READY_BENCH_CONFIG_PATH", str(bench_path))
    monkeypatch.setenv("BENCH_HEALTH_HISTORY_PATH", str(history_path))
    monkeypatch.setenv("CATALYST_TIERS_CONFIG_PATH", str(tiers_path))
    clear_catalyst_tiers_cache()
    monkeypatch.setattr("core.bench_health.parse_as_of", lambda value=None: AS_OF)
    monkeypatch.setattr(
        "core.bench_health.default_bars_loader",
        lambda ticker: (_bars(10.5), "fixture"),
    )
    monkeypatch.setattr(
        "core.bench_health.default_pillar_loader",
        lambda snapshot=None: (lambda ticker: _states()),
    )
    client = _client()
    got = client.get("/api/bench-health")
    assert got.status_code == 200
    data = got.json()["data"]
    assert data["pillar_labels"]["p4_inflect"] == "Inflection watch"
    chips = data["items"][0]["pillar_chips"]
    p4 = next(chip for chip in chips if chip["pillar_key"] == "p4_inflect")
    assert p4["pillar_label"] == "Inflection watch"
    clear_catalyst_tiers_cache()


@pytest.mark.raw_auth
def test_routes_require_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "bench-health-operator-key")
    monkeypatch.setattr(
        "webapp.routes.bench_health.compute_bench_health",
        lambda persist_history=True: {
            "items": [],
            "summary": {"total": 0, "flipped_count": 0, "near_stop_count": 0, "urgent_trim_count": 0},
            "pillar_labels": {"p4_inflect": "Business about to inflect"},
            "as_of": "2026-12-31",
            "caveats": [],
        },
    )
    client = _client()
    denied = client.get("/api/bench-health")
    assert denied.status_code in {401, 503}
    headers = {"X-API-Key": "bench-health-operator-key"}
    allowed = client.get("/api/bench-health", headers=headers)
    assert allowed.status_code == 200
    assert allowed.json()["ok"] is True
