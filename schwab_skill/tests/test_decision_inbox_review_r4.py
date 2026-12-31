"""Inbox floor screens and findings obey the as-of clock, and stored screens reach the route."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from core.decision_inbox import (
    NO_SOURCED_THESIS,
    DecisionRecordsUnreadable,
    build_decision_inbox,
    load_decision_records,
    save_decision_record,
)
from core.research_desk import desk_root
from webapp.models import FiFloorScreen
from webapp.routes import research_desk as desk

# 8:30 PM on Dec 29 in Chicago. The UTC date is already Dec 30.
EVENING = datetime(2026, 12, 30, 2, 30, tzinfo=timezone.utc)
HOLDING = {"positions": [{"ticker": "AAPL"}]}


def _thesis(**kwargs: Any) -> str:
    return build_decision_inbox(portfolio=HOLDING, as_of=EVENING, **kwargs)["items"][0]["thesis"]


def _screen(day: str, tier: str = "ready", **extra: Any) -> dict[str, Any]:
    return {"ticker": "AAPL", "screen_date": day, "tier": tier, **extra}


def test_evening_cutoff_uses_the_chicago_screen_date() -> None:
    thesis = _thesis(floor_screens=[_screen("2026-12-29", hard_floor=10.0), _screen("2026-12-30", hard_floor=999.0)])
    assert thesis.startswith("Floor screen dated 2026-12-29")
    assert "999" not in thesis


def test_evening_cutoff_excludes_a_finding_dated_tomorrow_in_chicago() -> None:
    assert _thesis(research_findings=[{"ticker": "AAPL", "finding": "x", "as_of": "2026-12-30"}]) == NO_SOURCED_THESIS


@pytest.mark.parametrize("key", ["stored_at", "available_at", "created_at"])
@pytest.mark.parametrize("stamp", ["2026-12-30T02:30:01Z", "2027-01-05", "2026-12-20T09:00:00", "garbage"])
def test_finding_stored_later_or_at_an_unknown_time_is_not_cited(key: str, stamp: str) -> None:
    row = {"ticker": "AAPL", "finding": "Margin rose", "as_of": "2026-12-20", key: stamp}
    assert _thesis(research_findings=[row]) == NO_SOURCED_THESIS


def test_finding_stored_before_as_of_is_cited() -> None:
    row = {"ticker": "AAPL", "finding": "Margin rose", "as_of": "2026-12-20", "stored_at": "2026-12-30T02:29:59Z"}
    assert "dated 2026-12-20" in _thesis(research_findings=[row])


@pytest.fixture()
def factory(tmp_path: Path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'inbox.db').as_posix()}")
    FiFloorScreen.__table__.create(engine)
    yield sessionmaker(bind=engine, class_=Session)
    engine.dispose()


def _client(monkeypatch: pytest.MonkeyPatch, db_factory: Any, *, stub_records: bool = True) -> TestClient:
    monkeypatch.setattr(desk, "_db", db_factory)
    monkeypatch.setattr(desk, "_inbox_request_as_of", lambda: EVENING)
    monkeypatch.setattr(desk, "_heatmap", lambda: ({"rows": []}, {"stale": False}))
    monkeypatch.setattr(desk, "_portfolio", lambda: (HOLDING, False))
    monkeypatch.setattr(desk, "_last_scan", lambda _db: {})
    monkeypatch.setattr(desk, "_pending_rows", lambda _db: [])
    monkeypatch.setattr(desk, "_events", lambda limit=80: [])
    monkeypatch.setattr(desk, "_cached_health_deep", lambda: {})
    if stub_records:
        monkeypatch.setattr("core.decision_inbox.load_decision_records", lambda _skill_dir: [])
    app = FastAPI()
    app.include_router(desk.router)
    app.dependency_overrides[desk._require_api_key_if_set] = lambda: {"actor": "synth-operator"}
    return TestClient(app)


def test_route_cites_latest_available_floor_screen_past_many_old_rows(factory, monkeypatch) -> None:
    with factory() as db:
        for index in range(350):
            db.add(FiFloorScreen(screen_date="2026-01-02", ticker=f"A{index}", tier="watch"))
        db.add(FiFloorScreen(screen_date="2026-12-22", ticker="AAPL", tier="watch", hard_floor=111.0))
        db.add(FiFloorScreen(screen_date="2026-12-29", ticker="AAPL", tier="ready", hard_floor=162.5))
        db.add(FiFloorScreen(screen_date="2026-12-30", ticker="AAPL", tier="ready", hard_floor=999.0))
        db.commit()
    data = _client(monkeypatch, factory).get("/api/decision-inbox").json()["data"]
    assert data["items"][0]["thesis"].startswith("Floor screen dated 2026-12-29: tier ready, hard floor 162.5")
    assert not any("Floor screens could not be read" in line for line in data["limitations"])


def test_route_says_so_when_floor_screens_cannot_be_read(tmp_path: Path, monkeypatch) -> None:
    engine = create_engine(f"sqlite:///{(tmp_path / 'empty.db').as_posix()}")
    data = _client(monkeypatch, sessionmaker(bind=engine)).get("/api/decision-inbox").json()["data"]
    assert data["items"][0]["thesis"] == NO_SOURCED_THESIS
    assert any("Floor screens could not be read" in line for line in data["limitations"])
    engine.dispose()


def test_corrupt_decision_records_are_not_treated_as_empty(tmp_path: Path) -> None:
    save_decision_record(tmp_path, {"ticker": "AAPL", "action": "watch", "note": "Keep the first record."})
    path = desk_root(tmp_path) / "decision_records.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(DecisionRecordsUnreadable):
        load_decision_records(tmp_path)
    with pytest.raises(DecisionRecordsUnreadable):
        save_decision_record(tmp_path, {"ticker": "MSFT", "action": "pass", "note": "Must not overwrite."})
    assert path.read_text(encoding="utf-8") == "{not json"


def test_inbox_route_fails_closed_when_decision_records_are_corrupt(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(desk, "SKILL_DIR", tmp_path)
    path = desk_root(tmp_path) / "decision_records.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    engine = create_engine(f"sqlite:///{(tmp_path / 'inbox.db').as_posix()}")
    FiFloorScreen.__table__.create(engine)
    out = _client(monkeypatch, sessionmaker(bind=engine), stub_records=False).get("/api/decision-inbox").json()
    engine.dispose()
    assert out["ok"] is False
    assert "decision_inbox failed" in str(out.get("error") or "")
