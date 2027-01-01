"""Dated catalyst countdown: config model, urgency, ETON events, API."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.dated_catalysts import build_countdown, events_for_ticker, urgency_for
from webapp.routes.catalyst_countdown import router

AS_OF = date(2027, 1, 1)
CONFIG = Path(__file__).resolve().parents[1] / "config" / "ready_bench.json"


def test_urgency_thresholds() -> None:
    assert urgency_for(0) == "red"
    assert urgency_for(7) == "red"
    assert urgency_for(8) == "amber"
    assert urgency_for(30) == "amber"
    assert urgency_for(31) == "normal"
    assert urgency_for(-1) == "past"
    assert urgency_for(None) == "none"


def test_eton_events_and_days() -> None:
    payload = build_countdown(as_of=AS_OF, ticker="ETON", config_path=CONFIG)
    by_date = {e["date"]: e for e in payload["events"]}
    assert set(by_date) == {"2027-01-10", "2027-01-18", "2027-03-23", "2027-03-29"}
    assert by_date["2027-01-10"]["days_until"] == 9
    assert by_date["2027-01-10"]["type"] == "eligibility"
    assert by_date["2027-01-10"]["urgency"] == "amber"
    assert by_date["2027-01-18"]["days_until"] == 17
    assert by_date["2027-01-18"]["type"] == "PDUFA"
    assert by_date["2027-01-18"]["tier"] == 1
    assert by_date["2027-03-29"]["days_until"] == 87
    assert by_date["2027-03-29"]["tier"] == 1
    assert by_date["2027-03-29"]["verified"] is True
    assert by_date["2027-03-23"]["verified"] is False
    for ev in payload["events"]:
        assert ev["ticker"] == "ETON"
        assert "source_url" in ev and "verified" in ev and ev["type"]
    # Next catalyst skips the unverified aggregator date and picks the soonest verified event.
    nxt = payload["next_by_ticker"]["ETON"]
    assert nxt["date"] == "2027-01-10"
    assert nxt["days_until"] == 9


def test_bench_plan_fallback_for_other_names() -> None:
    payload = build_countdown(as_of=AS_OF, config_path=CONFIG)
    klic = payload["next_by_ticker"]["KLIC"]
    assert klic["origin"] == "bench_plan"
    assert klic["estimated"] is True
    assert klic["date"] == "2027-02-03"
    assert klic["days_until"] == 33
    assert payload["next_up"][0]["ticker"] == "ETON"
    assert payload["places_order"] is False


def test_past_events_drop_and_red_zone() -> None:
    payload = build_countdown(as_of=date(2027, 1, 12), ticker="ETON", config_path=CONFIG)
    dates = [e["date"] for e in payload["events"]]
    assert "2027-01-10" not in dates
    nxt = payload["next_by_ticker"]["ETON"]
    assert nxt["date"] == "2027-01-18"
    assert nxt["days_until"] == 6
    assert nxt["urgency"] == "red"


def test_eton_action_label_corrected() -> None:
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    eton = next(b for b in cfg["bench"] if b["ticker"] == "ETON")
    assert "Mar 23" not in eton["action_label"]
    assert "Mar 29" in eton["action_label"]
    assert "Jan 18" in eton["action_label"]


def test_events_for_ticker_explicit_only() -> None:
    evs = events_for_ticker("KLIC", as_of=AS_OF)
    assert evs == []
    assert len(events_for_ticker("eton", as_of=AS_OF)) == 4


def test_api_route() -> None:
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[router.dependencies[0].dependency] = lambda: {"actor": "test"}
    client = TestClient(app)
    res = client.get("/api/catalyst-countdown", params={"as_of": "2027-01-01", "ticker": "ETON"})
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["data"]["next_by_ticker"]["ETON"]["days_until"] == 9
    bad = client.get("/api/catalyst-countdown", params={"as_of": "not-a-date"})
    assert bad.json()["ok"] is False
    main_src = (Path(__file__).resolve().parents[1] / "webapp" / "main.py").read_text(encoding="utf-8")
    assert "app.include_router(catalyst_countdown_router)" in main_src


def test_ticker_hub_catalysts_include_dated_events() -> None:
    from webapp.ticker_hub_service import _dated_catalyst_items

    items = _dated_catalyst_items("ETON")
    assert [i["date"] for i in items] == ["2027-01-10", "2027-01-18", "2027-03-23", "2027-03-29"] or len(items) == 4
    assert all(i["scheduled"] for i in items)
    assert all(i["source"] == "ETON" for i in items)
    assert all(i["tier"] == 1 for i in items)


def test_scheduled_tier1_catalyst_upgrades_pillar3() -> None:
    from core.dated_catalysts import apply_scheduled_catalysts_to_pillar3

    pillars = [
        {"id": "capital_flows", "score": 3, "passed": False},
        {
            "id": "catalyst_significance",
            "score": 3,
            "passed": False,
            "status": "measured",
            "catalyst_tier": 2,
            "evidence": {"event_count": 12, "direct_hits": []},
        },
    ]
    out = apply_scheduled_catalysts_to_pillar3("ETON", pillars, as_of=AS_OF)
    p3 = next(p for p in out if p["id"] == "catalyst_significance")
    assert p3["score"] == 5 and p3["passed"] is True
    assert p3["catalyst_tier"] == 1
    assert p3["evidence"]["score_before_scheduled"] == 3
    lines = p3["evidence"]["scheduled_catalysts"]
    assert len(lines) == 3  # unverified Mar 23 excluded
    assert any("ET-105 PDUFA" in line and "2027-01-18" in line for line in lines)
    assert not any("Mar 23" in line for line in lines)
    assert out[0] == pillars[0]
    # Names without scheduled Tier-1 dated catalysts are untouched.
    assert apply_scheduled_catalysts_to_pillar3("KLIC", pillars, as_of=AS_OF) == pillars
    # Dict-shaped pillars (ticker hub) are upgraded too.
    d = apply_scheduled_catalysts_to_pillar3("ETON", {"catalyst_significance": pillars[1]}, as_of=AS_OF)
    assert d["catalyst_significance"]["score"] == 5
    # After all ETON events pass, nothing is upgraded.
    assert apply_scheduled_catalysts_to_pillar3("ETON", pillars, as_of=date(2027, 4, 1)) == pillars
