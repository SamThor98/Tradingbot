"""Wave-6 dataops scheduler jobs stay off by default and fail closed."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from core.dataops_jobs import (
    next_run_ct,
    resolve_refresh,
    stream_due,
    tick_dataops,
)
from core.ops_automation import claim_slot

CHICAGO = ZoneInfo("America/Chicago")
FLAG_KEYS = (
    "DATAOPS_FORM4_ENABLED",
    "DATAOPS_13F_ENABLED",
    "DATAOPS_XBRL_ENABLED",
    "DATAOPS_FINRA_SI_ENABLED",
    "DATAOPS_EARNINGS_ENABLED",
    "DATAOPS_FRED_ENABLED",
    "DATAOPS_SECTOR_STRENGTH_ENABLED",
    "DATAOPS_PRECOMPUTE_ENABLED",
    "DATAOPS_CACHE_DIR",
    "TRADINGBOT_PLATFORM_CACHE_DIR",
)


def _isolate(monkeypatch) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, *FLAG_KEYS)


def test_flags_disabled_by_default(monkeypatch, tmp_path) -> None:
    _isolate(monkeypatch)
    from config import (
        get_dataops_13f_enabled,
        get_dataops_earnings_enabled,
        get_dataops_finra_si_enabled,
        get_dataops_form4_enabled,
        get_dataops_fred_enabled,
        get_dataops_precompute_enabled,
        get_dataops_sector_strength_enabled,
        get_dataops_xbrl_enabled,
    )

    assert get_dataops_form4_enabled(tmp_path) is False
    assert get_dataops_13f_enabled(tmp_path) is False
    assert get_dataops_xbrl_enabled(tmp_path) is False
    assert get_dataops_finra_si_enabled(tmp_path) is False
    assert get_dataops_earnings_enabled(tmp_path) is False
    assert get_dataops_fred_enabled(tmp_path) is False
    assert get_dataops_sector_strength_enabled(tmp_path) is False
    assert get_dataops_precompute_enabled(tmp_path) is False
    result = tick_dataops(tmp_path, datetime(2026, 12, 31, 18, 20, tzinfo=CHICAGO))
    assert result["jobs"]["form4"]["reason"] == "disabled"
    assert result["skipped"] is True


def test_missing_module_fails_closed(monkeypatch, tmp_path) -> None:
    _isolate(monkeypatch)
    monkeypatch.setenv("DATAOPS_FORM4_ENABLED", "true")
    monkeypatch.setenv("DATAOPS_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr("core.dataops_jobs.resolve_refresh", lambda stream_id: (None, "module_unavailable"))
    result = tick_dataops(tmp_path, datetime(2026, 12, 31, 18, 20, tzinfo=CHICAGO))
    job = result["jobs"]["form4"]
    assert job["status"] == "unavailable"
    assert "no data yet" in str(job["last_error"])
    status = (tmp_path / "cache" / "dataops" / "form4.json").read_text(encoding="utf-8")
    assert "unavailable" in status


def test_enabled_job_runs_once(monkeypatch, tmp_path) -> None:
    _isolate(monkeypatch)
    monkeypatch.setenv("DATAOPS_FORM4_ENABLED", "true")
    monkeypatch.setenv("DATAOPS_CACHE_DIR", str(tmp_path / "cache"))
    calls = {"n": 0}

    def fake_refresh(*, cache_dir, skill_dir, as_of):
        calls["n"] += 1
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        return {"ok": True, "row_count": 4, "as_of": "2026-12-31", "source": "fixture"}

    monkeypatch.setattr("core.dataops_jobs.resolve_refresh", lambda stream_id: (fake_refresh, "fixture.refresh_form4"))
    first = tick_dataops(tmp_path, datetime(2026, 12, 31, 18, 20, tzinfo=CHICAGO))
    assert first["jobs"]["form4"]["status"] == "ok"
    assert first["jobs"]["form4"]["row_count"] == 4
    second = tick_dataops(tmp_path, datetime(2026, 12, 31, 18, 40, tzinfo=CHICAGO))
    assert second["jobs"]["form4"]["reason"] == "slot_claimed"
    assert calls["n"] == 1


def test_blackout_skips_jobs(monkeypatch, tmp_path) -> None:
    _isolate(monkeypatch)
    monkeypatch.setenv("DATAOPS_FRED_ENABLED", "true")
    result = tick_dataops(tmp_path, datetime(2026, 12, 31, 15, 30, tzinfo=CHICAGO))
    assert result["reason"] == "blackout"
    assert result["jobs"] == {}


def test_due_windows(monkeypatch, tmp_path) -> None:
    _isolate(monkeypatch)
    assert stream_due("form4", datetime(2026, 12, 31, 18, 19, tzinfo=CHICAGO), tmp_path)[0] is False
    assert stream_due("form4", datetime(2026, 12, 31, 18, 20, tzinfo=CHICAGO), tmp_path)[0] is True
    assert stream_due("form4", datetime(2026, 12, 27, 18, 20, tzinfo=CHICAGO), tmp_path)[0] is False
    assert stream_due("xbrl", datetime(2026, 12, 27, 18, 30, tzinfo=CHICAGO), tmp_path)[0] is True
    assert stream_due("xbrl", datetime(2026, 12, 31, 18, 30, tzinfo=CHICAGO), tmp_path)[0] is False
    due, key = stream_due("form13f", datetime(2026, 11, 16, 18, 30, tzinfo=CHICAGO), tmp_path)
    assert due is True
    assert key == "2026-Q4"
    due, key = stream_due("finra_si", datetime(2026, 12, 15, 18, 25, tzinfo=CHICAGO), tmp_path)
    assert due is True
    assert key.endswith("-15")
    due, key = stream_due("finra_si", datetime(2026, 12, 31, 18, 25, tzinfo=CHICAGO), tmp_path)
    assert due is True
    assert key.endswith("-end")
    assert stream_due("precompute", datetime(2026, 12, 31, 18, 40, tzinfo=CHICAGO), tmp_path)[0] is True
    nxt = next_run_ct("form4", datetime(2026, 12, 31, 18, 21, tzinfo=CHICAGO), tmp_path)
    assert nxt.isoformat().startswith("2027-01-01")


def test_resolve_refresh_finds_shared_adapter() -> None:
    fn, reason = resolve_refresh("form4")
    assert callable(fn)
    assert reason == "core.platform_refresh_adapters.refresh_form4"


def test_resolve_refresh_unknown_stream_is_none() -> None:
    fn, reason = resolve_refresh("not_a_stream")
    assert fn is None
    assert reason == "module_unavailable"


def test_claim_slot_helper(tmp_path) -> None:
    day = datetime(2026, 12, 31).date()
    assert claim_slot(tmp_path, "dataops_form4_2026-12-31", day) is True
    assert claim_slot(tmp_path, "dataops_form4_2026-12-31", day) is False
