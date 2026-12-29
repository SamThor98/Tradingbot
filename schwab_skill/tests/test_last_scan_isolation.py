"""Weekly last_scan survives a later daily default scan."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from webapp.db import Base
from webapp.models import AppState, User


def test_save_last_scan_keeps_weekly_when_daily_overwrites(tmp_path: Path, monkeypatch) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'iso.db'}")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    db.add(User(id="local", email=None, auth_provider="local_dashboard"))
    db.commit()

    import webapp.main as webapp_main

    monkeypatch.setattr(webapp_main, "LOCAL_DASHBOARD_USER_ID", "local")
    weekly = {
        "at": "2026-12-23T13:10:00+00:00",
        "job_id": "weekly1",
        "signals_found": 2,
        "signals": [{"ticker": "AAA"}],
        "diagnostics": {"scan_timeframe": "weekly"},
    }
    daily = {
        "at": "2026-12-23T14:30:00+00:00",
        "job_id": "daily1",
        "signals_found": 1,
        "signals": [{"ticker": "BBB"}],
        "diagnostics": {"scan_timeframe": "daily"},
    }
    webapp_main._save_last_scan(db, weekly)
    webapp_main._save_last_scan(db, daily)
    loaded = webapp_main._load_isolated_last_scans(db)
    assert loaded["job_id"] == "daily1"
    assert loaded["_last_scan_weekly"]["job_id"] == "weekly1"
    weekly_row = db.query(AppState).filter(AppState.key == "last_scan_weekly").one()
    assert weekly_row.value_json["job_id"] == "weekly1"
    db.close()
