"""Job heartbeat reads existing logs and flags a missed window."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from core.job_heartbeat import build_job_heartbeat
from webapp import main

NY = ZoneInfo("America/New_York")
# Wednesday afternoon, after the morning scan and the 16:00 digest, before 16:25.
NOW = datetime(2026, 12, 16, 16, 10, tzinfo=NY)


def _write_log(skill_dir: Path, day: str, lines: list[str]) -> None:
    folder = skill_dir / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"main_scheduler_{day}.log").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _by_id(payload: dict, job_id: str) -> dict:
    return next(row for row in payload["jobs"] if row["id"] == job_id)


def test_missed_morning_scan_when_the_log_is_silent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("config.get_conviction_paper_alerts_enabled", lambda skill_dir=None: False)
    monkeypatch.setattr("config.get_book_ytd_export_enabled", lambda skill_dir=None: True)
    monkeypatch.setattr("config.get_book_ytd_export_hhmm", lambda skill_dir=None: (16, 30))
    payload = build_job_heartbeat(tmp_path, now=NOW)
    morning = _by_id(payload, "morning_scan")
    assert morning["status"] == "missed"
    assert "may have been off" in morning["detail"]
    assert _by_id(payload, "afternoon_scan")["status"] == "disabled"
    assert _by_id(payload, "forward_tracker")["status"] == "not_visible"


def test_morning_log_line_covers_the_window(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("config.get_conviction_paper_alerts_enabled", lambda skill_dir=None: True)
    monkeypatch.setattr("config.get_book_ytd_export_enabled", lambda skill_dir=None: True)
    monkeypatch.setattr("config.get_book_ytd_export_hhmm", lambda skill_dir=None: (16, 30))
    # 08:31 America/Chicago is 09:31 America/New_York.
    _write_log(
        tmp_path,
        "2026-12-16",
        [
            "2026-12-16 08:31:02,123 | INFO     | __main__ | - | Signal scan: 3 signals found, Discord notifications sent.",
            "2026-12-16 08:00:00,000 | WARNING  | __main__ | - | Signal scan failed: disk full",
        ],
    )
    payload = build_job_heartbeat(tmp_path, now=NOW)
    morning = _by_id(payload, "morning_scan")
    assert morning["status"] == "ok"
    assert morning["source"] == "main_scheduler_2026-12-16.log"
    afternoon = _by_id(payload, "afternoon_scan")
    assert afternoon["status"] == "missed"
    assert "16:25" in afternoon["expected"]


def test_failure_line_does_not_count_as_success(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("config.get_conviction_paper_alerts_enabled", lambda skill_dir=None: True)
    monkeypatch.setattr("config.get_book_ytd_export_enabled", lambda skill_dir=None: False)
    _write_log(
        tmp_path,
        "2026-12-16",
        [
            "2026-12-16 15:26:00,000 | INFO     | __main__ | - | Conviction paper failed: no prices",
        ],
    )
    payload = build_job_heartbeat(tmp_path, now=datetime(2026, 12, 16, 17, 20, tzinfo=NY))
    assert _by_id(payload, "afternoon_scan")["status"] == "missed"
    assert _by_id(payload, "schwab_export")["status"] == "disabled"


def test_export_status_weekly_stamp_digest_file_and_forward_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("config.get_conviction_paper_alerts_enabled", lambda skill_dir=None: False)
    monkeypatch.setattr("config.get_book_ytd_export_enabled", lambda skill_dir=None: True)
    monkeypatch.setattr("config.get_book_ytd_export_hhmm", lambda skill_dir=None: (16, 30))
    exports = tmp_path / "exports"
    exports.mkdir()
    (exports / "book_ytd_export_status.json").write_text(
        json.dumps({"ok": True, "finished_at": "2026-12-16T21:31:00+00:00", "error": None}),
        encoding="utf-8",
    )
    (tmp_path / ".operator_notify_sent.json").write_text(
        json.dumps({"weekly_digest": "2026-12-13"}),
        encoding="utf-8",
    )
    digest = tmp_path / ".tab_agent_digest"
    digest.mkdir()
    digest_path = digest / "2026-12-16.json"
    digest_path.write_text("{}\n", encoding="utf-8")
    written = datetime(2026, 12, 16, 16, 5, tzinfo=NY).timestamp()
    os.utime(digest_path, (written, written))
    ledger = tmp_path / "forward_paper" / "ledger"
    ledger.mkdir(parents=True)
    (ledger / "runs.csv").write_text(
        "system,mode,as_of,recorded_on\nstage2_v4,forward,2026-12-16,2026-12-16T18:20:00\nstage2_v4,dry_run,2026-12-16,2026-12-16T18:40:00\n",
        encoding="utf-8",
    )
    # 18:20 naive is Chicago, which is 19:20 ET, after the 18:15 CT slot.
    payload = build_job_heartbeat(tmp_path, now=datetime(2026, 12, 16, 20, 0, tzinfo=NY))
    assert _by_id(payload, "schwab_export")["status"] == "ok"
    assert _by_id(payload, "schwab_export")["source"] == "exports/book_ytd_export_status.json"
    assert _by_id(payload, "weekly_digest")["status"] == "ok"
    assert _by_id(payload, "tab_agent_digest")["status"] == "ok"
    forward = _by_id(payload, "forward_tracker")
    assert forward["status"] == "ok"
    assert forward["source"] == "ledger/runs.csv"
    assert "dry_run" not in forward["detail"]


def test_inside_the_grace_window_is_waiting_not_missed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("config.get_conviction_paper_alerts_enabled", lambda skill_dir=None: True)
    monkeypatch.setattr("config.get_book_ytd_export_enabled", lambda skill_dir=None: True)
    monkeypatch.setattr("config.get_book_ytd_export_hhmm", lambda skill_dir=None: (16, 30))
    _write_log(
        tmp_path,
        "2026-12-15",
        [
            "2026-12-15 08:31:00,000 | INFO     | __main__ | - | Signal scan: 1 signals found, Discord notifications sent.",
        ],
    )
    payload = build_job_heartbeat(tmp_path, now=datetime(2026, 12, 16, 9, 40, tzinfo=NY))
    assert _by_id(payload, "morning_scan")["status"] == "waiting"


def test_route_returns_the_job_list(monkeypatch: pytest.MonkeyPatch) -> None:
    sample = {
        "as_of": NOW.isoformat(),
        "clock_note": "test",
        "read_only": True,
        "missed_count": 1,
        "missed_labels": ["Morning scan"],
        "jobs": [
            {
                "id": "morning_scan",
                "label": "Morning scan",
                "expected": "Weekdays 09:30 America/New_York",
                "status": "missed",
                "last_success": None,
                "source": None,
                "window_start": NOW.isoformat(),
                "detail": "No success since the window.",
            }
        ],
    }
    monkeypatch.setattr("core.job_heartbeat.build_job_heartbeat", lambda skill_dir, now=None: sample)
    with TestClient(main.app) as client:
        response = client.get("/api/job-heartbeat")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["data"]["jobs"][0]["status"] == "missed"
    assert body["data"]["read_only"] is True
