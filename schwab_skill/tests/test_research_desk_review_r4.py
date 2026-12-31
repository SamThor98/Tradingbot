"""Research desk floor screens use the latest stored row per ticker."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from webapp.models import FiCompany, FiEvent, FiFiling, FiFloorScreen, FiFundamentals, FiWatchlist
from webapp.routes import filing_intel as filing_routes
from webapp.routes import research_desk as desk


def _factory(tmp_path: Path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'desk.db').as_posix()}")
    FiFloorScreen.__table__.create(engine)
    FiWatchlist.__table__.create(engine)
    FiCompany.__table__.create(engine)
    FiEvent.__table__.create(engine)
    FiFiling.__table__.create(engine)
    FiFundamentals.__table__.create(engine)
    return engine, sessionmaker(bind=engine, class_=Session)


def test_floor_rows_keep_the_latest_screen_after_many_old_rows(tmp_path: Path, monkeypatch) -> None:
    engine, factory = _factory(tmp_path)
    with factory() as db:
        for index in range(350):
            db.add(FiFloorScreen(screen_date="2026-01-02", ticker=f"A{index}", tier="watch"))
        db.add(FiFloorScreen(screen_date="2026-12-22", ticker="PLAB", tier="base_watch", hard_floor=10.0))
        db.add(FiFloorScreen(screen_date="2026-12-29", ticker="PLAB", tier="ready", hard_floor=17.85))
        db.commit()
    monkeypatch.setattr(desk, "_db", factory)
    rows = desk._floor_rows()
    engine.dispose()
    assert rows is not None
    plab = [row for row in rows if row["ticker"] == "PLAB"]
    assert len(plab) == 1
    assert plab[0]["screen_date"] == "2026-12-29"
    assert plab[0]["tier"] == "ready"
    assert any(row["ticker"] == "A349" for row in rows)


def test_company_route_uses_the_latest_floor_screen(tmp_path: Path, monkeypatch) -> None:
    engine, factory = _factory(tmp_path)
    with factory() as db:
        db.add(
            FiFloorScreen(
                screen_date="2026-12-22",
                ticker="PLAB",
                tier="base_watch",
                next_earnings_date="2026-12-23",
            )
        )
        db.add(
            FiFloorScreen(
                screen_date="2026-12-29",
                ticker="PLAB",
                tier="ready",
                next_earnings_date="2027-02-01",
            )
        )
        db.commit()
    monkeypatch.setattr(desk, "_db", factory)
    monkeypatch.setattr(desk, "_last_scan", lambda _db: {})
    monkeypatch.setattr(desk, "_portfolio", lambda: ({"positions": []}, False))
    monkeypatch.setattr(desk, "_bars", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(desk, "_sharadar_snapshot", lambda _symbol: None)
    monkeypatch.setattr(desk, "_related_tickers", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(desk, "_pricing_payload", lambda _symbol: None)
    app = FastAPI()
    app.include_router(desk.router)
    app.dependency_overrides[desk._require_api_key_if_set] = lambda: {"actor": "synth-operator"}
    payload = TestClient(app).get("/api/research-desk/company/PLAB").json()["data"]
    engine.dispose()
    filing = payload.get("filing") or {}
    assert filing.get("next_earnings_date") == "2027-02-01"


def test_floor_screen_api_defaults_to_the_latest_screen_date(tmp_path: Path, monkeypatch) -> None:
    engine, factory = _factory(tmp_path)
    with factory() as db:
        db.add(FiFloorScreen(screen_date="2026-12-22", ticker="PLAB", tier="base_watch"))
        db.add(FiFloorScreen(screen_date="2026-12-29", ticker="PLAB", tier="ready"))
        db.add(FiFloorScreen(screen_date="2026-12-29", ticker="STAA", tier="fail"))
        db.commit()
    monkeypatch.setattr(filing_routes, "_db", factory)
    monkeypatch.setattr(filing_routes, "load_daily_bars", lambda *_args, **_kwargs: None)
    app = FastAPI()
    app.include_router(filing_routes.router)
    app.dependency_overrides[filing_routes._require_api_key_if_set] = lambda: {"actor": "synth-operator"}
    data = TestClient(app).get("/api/filing-intel/floor-screen?include_fail=true").json()["data"]
    engine.dispose()
    assert data["screen_date"] == "2026-12-29"
    tickers = {row["ticker"] for row in data["rows"]}
    assert tickers == {"PLAB", "STAA"}
    assert all(row["screen_date"] == "2026-12-29" for row in data["rows"])
