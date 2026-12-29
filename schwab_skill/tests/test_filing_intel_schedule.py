"""Scheduler flags, blackout, time windows, and slot behavior."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from core.filing_intel.jobs import brief_due, nightly_due, run_job, tick_filing_intel
from core.filing_intel.settings import in_blackout
from core.ops_automation import claim_slot

CHICAGO = ZoneInfo("America/Chicago")


def test_jobs_disabled_by_default(monkeypatch, tmp_path) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "FILING_INTEL_ENABLED", "FILING_INTEL_DISCORD_ENABLED")
    result = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 18, 15, tzinfo=CHICAGO))
    assert result["skipped"] is True
    assert result["reason"] == "filing_intel_disabled"


def test_blackout_blocks_manual_run(tmp_path) -> None:
    assert in_blackout(datetime(2026, 12, 28, 15, 0, tzinfo=CHICAGO)) is True
    assert in_blackout(datetime(2026, 12, 28, 16, 45, tzinfo=CHICAGO)) is False
    assert in_blackout(datetime(2026, 12, 27, 15, 30, tzinfo=CHICAGO)) is False


def test_slot_claimed_once(tmp_path) -> None:
    day = datetime(2026, 12, 28).date()
    assert claim_slot(tmp_path, "filing_intel_nightly", day) is True
    assert claim_slot(tmp_path, "filing_intel_nightly", day) is False


def test_dry_run_has_no_writes(tmp_path) -> None:
    result = run_job("screen", skill_dir=tmp_path, dry_run=True, db_url=f"sqlite:///{tmp_path / 'fi.db'}")
    assert result["dry_run"] is True
    assert result["writes"] is False


def test_schedule_windows_use_configured_times() -> None:
    assert nightly_due(datetime(2026, 12, 28, 18, 14, tzinfo=CHICAGO), "18:15") is False
    assert nightly_due(datetime(2026, 12, 28, 18, 15, tzinfo=CHICAGO), "18:15") is True
    assert brief_due(datetime(2026, 12, 28, 7, 44, tzinfo=CHICAGO), "07:45", "18:15") is False
    assert brief_due(datetime(2026, 12, 28, 7, 45, tzinfo=CHICAGO), "07:45", "18:15") is True
    assert brief_due(datetime(2026, 12, 28, 8, 30, tzinfo=CHICAGO), "07:45", "18:15") is True
    assert brief_due(datetime(2026, 12, 28, 8, 31, tzinfo=CHICAGO), "07:45", "18:15") is False
    assert brief_due(datetime(2026, 12, 28, 18, 15, tzinfo=CHICAGO), "07:45", "18:15") is False


def test_tick_runs_nightly_and_brief_once(monkeypatch, tmp_path) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "FILING_INTEL_ENABLED", "FILING_INTEL_DISCORD_ENABLED")
    monkeypatch.setenv("FILING_INTEL_ENABLED", "true")
    monkeypatch.setenv("FILING_INTEL_DISCORD_ENABLED", "true")
    calls = {"nightly": 0, "brief": 0}

    def fake_nightly(**kwargs):
        calls["nightly"] += 1
        return {"status": "ok", "job": "nightly"}

    def fake_brief(**kwargs):
        calls["brief"] += 1
        return {"status": "ok", "job": "brief", "posted": False}

    monkeypatch.setattr("core.filing_intel.jobs.run_nightly", fake_nightly)
    monkeypatch.setattr("core.filing_intel.jobs.run_brief", fake_brief)
    idle = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 7, 0, tzinfo=CHICAGO))
    assert idle["reason"] == "scheduler_idle_until_slot"
    brief = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 7, 45, tzinfo=CHICAGO))
    assert brief["skipped"] is False
    assert calls["brief"] == 1
    again = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 8, 0, tzinfo=CHICAGO))
    assert again["jobs"]["brief"]["reason"] == "slot_claimed"
    assert calls["brief"] == 1
    nightly = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 18, 15, tzinfo=CHICAGO))
    assert nightly["jobs"]["nightly"]["status"] == "ok"
    assert calls["nightly"] == 1
    replay = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 18, 40, tzinfo=CHICAGO))
    assert replay["jobs"]["nightly"]["reason"] == "slot_claimed"
    assert calls["nightly"] == 1
    weekend = tick_filing_intel(tmp_path, datetime(2026, 12, 27, 18, 15, tzinfo=CHICAGO))
    assert weekend["reason"] == "weekend"
    blocked = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 15, 30, tzinfo=CHICAGO))
    assert blocked["reason"] == "blocked_window"


def test_late_start_marks_brief_missed_and_does_not_post(monkeypatch, tmp_path) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "FILING_INTEL_ENABLED", "FILING_INTEL_DISCORD_ENABLED")
    monkeypatch.setenv("FILING_INTEL_ENABLED", "true")
    monkeypatch.setenv("FILING_INTEL_DISCORD_ENABLED", "true")
    calls = {"brief": 0}

    def fake_brief(**kwargs):
        calls["brief"] += 1
        return {"status": "ok", "job": "brief", "posted": True}

    monkeypatch.setattr("core.filing_intel.jobs.run_brief", fake_brief)
    missed = tick_filing_intel(tmp_path, datetime(2026, 12, 29, 9, 0, tzinfo=CHICAGO))
    assert missed["jobs"]["brief"]["reason"] == "brief_missed"
    assert missed["jobs"]["brief"]["posted"] is False
    assert calls["brief"] == 0
    again = tick_filing_intel(tmp_path, datetime(2026, 12, 29, 9, 5, tzinfo=CHICAGO))
    assert again["jobs"]["brief"]["reason"] == "slot_claimed"
    assert calls["brief"] == 0
