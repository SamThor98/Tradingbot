"""Local ops automation helpers. No dashboard, no orders."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from core.ops_automation import (
    backup_local_state,
    claim_slot,
    format_token_health_line,
    recover_interrupted_scan,
    token_alert_needed,
    wait_for_scan,
    weekly_scan_body,
    weekly_scan_due,
    write_active_scan,
)

CHICAGO = ZoneInfo("America/Chicago")


def test_weekly_scan_body_matches_operator_desk_request() -> None:
    body = weekly_scan_body()
    assert body["universe_preset"] == "sp1500"
    assert body["scan_timeframe"] == "weekly"
    assert body["strategy_ids"] == ["trend_breakout", "weekly_swing"]


def test_token_alert_needed_for_warn_and_expired() -> None:
    assert token_alert_needed({"status": "warn"}) is True
    assert token_alert_needed({"status": "healthy"}) is False
    line = format_token_health_line(
        {
            "status": "warn",
            "market": {"status": "warn", "hours_until_expiry": 20.0},
            "account": {"status": "healthy", "hours_until_expiry": 40.0},
        }
    )
    assert "token health warn" in line
    assert "20.0h until refresh expiry" in line


def test_claim_slot_is_once_per_day(tmp_path: Path) -> None:
    day = datetime(2026, 12, 23, tzinfo=CHICAGO).date()
    assert claim_slot(tmp_path, "weekly_scan", day) is True
    assert claim_slot(tmp_path, "weekly_scan", day) is False


def test_interrupted_scan_is_marked_without_starting_a_new_scan(tmp_path: Path) -> None:
    write_active_scan(tmp_path, {"job_id": "deadbeef", "scan_timeframe": "weekly"})
    record = recover_interrupted_scan(tmp_path)
    assert record is not None
    assert record["job_id"] == "deadbeef"
    assert record["reason"] == "dashboard_restarted_before_scan_finished"
    assert recover_interrupted_scan(tmp_path) is None


def test_weekly_scan_due_weekday_slot_and_artifact(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("WEEKLY_SCAN_DESK_ENABLED", "true")
    wednesday = datetime(2026, 12, 23, 7, 0, tzinfo=CHICAGO)
    assert weekly_scan_due(tmp_path, wednesday, catch_up=False) is True
    saturday = datetime(2026, 12, 26, 7, 0, tzinfo=CHICAGO)
    assert weekly_scan_due(tmp_path, saturday, catch_up=True) is False


def test_backup_copies_sqlite_and_skips_missing_tokens(tmp_path: Path) -> None:
    db = tmp_path / "webapp"
    db.mkdir()
    (db / "webapp.db").write_bytes(b"sqlite")
    result = backup_local_state(tmp_path, now=datetime(2026, 12, 23, 18, 25, tzinfo=CHICAGO))
    assert "webapp.db" in result["copied"]
    assert "tokens_market.enc" in result["missing"]
    copied = Path(result["path"]) / "webapp.db"
    assert copied.read_bytes() == b"sqlite"


class _FakeTools:
    def __init__(self, payloads: list[dict]) -> None:
        self.payloads = list(payloads)

    def get(self, path: str, timeout: float = 30) -> dict:
        if not self.payloads:
            return {"ok": False, "data": {}, "error": "empty"}
        return self.payloads.pop(0)


def test_wait_for_scan_ignores_stale_weekly_last_scan() -> None:
    tools = _FakeTools(
        [
            {
                "ok": True,
                "data": {
                    "status": "idle",
                    "last_scan_weekly": {"job_id": "oldjob", "signals_found": 3},
                },
            },
            {
                "ok": True,
                "data": {"status": "completed", "job_id": "newjob", "signals_found": 2, "signals": []},
            },
        ]
    )
    result = wait_for_scan(tools, timeout_s=5, job_id="newjob", poll_s=0, sleeper=lambda _s: None)
    assert result["ok"] is True
    assert result["data"]["job_id"] == "newjob"
