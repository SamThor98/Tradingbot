"""Scheduler flags, blackout, and slot behavior."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from core.filing_intel.jobs import run_job, tick_filing_intel
from core.filing_intel.settings import in_blackout
from core.ops_automation import claim_slot


def test_jobs_disabled_by_default(monkeypatch, tmp_path) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "FILING_INTEL_ENABLED", "FILING_INTEL_DISCORD_ENABLED")
    result = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 18, 15, tzinfo=ZoneInfo("America/Chicago")))
    assert result["skipped"] is True
    assert result["reason"] == "filing_intel_disabled"


def test_blackout_blocks_manual_run(tmp_path) -> None:
    chicago = ZoneInfo("America/Chicago")
    assert in_blackout(datetime(2026, 12, 28, 15, 0, tzinfo=chicago)) is True
    assert in_blackout(datetime(2026, 12, 28, 16, 45, tzinfo=chicago)) is False
    assert in_blackout(datetime(2026, 12, 27, 15, 30, tzinfo=chicago)) is False


def test_slot_claimed_once(tmp_path) -> None:
    day = datetime(2026, 12, 28).date()
    assert claim_slot(tmp_path, "filing_intel_nightly", day) is True
    assert claim_slot(tmp_path, "filing_intel_nightly", day) is False


def test_dry_run_has_no_writes(tmp_path) -> None:
    result = run_job("screen", skill_dir=tmp_path, dry_run=True, db_url=f"sqlite:///{tmp_path / 'fi.db'}")
    assert result["dry_run"] is True
    assert result["writes"] is False
