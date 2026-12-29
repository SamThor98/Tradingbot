"""Regression coverage for Omega II red-team findings RT-04/06/07/10/11/14/15."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from core import artifact_registry as reg
from core.entry_timing_live_compare import assess_stage2b_readiness
from scripts import validate_all
from scripts import validate_data_integrity as vdi
from webapp import position_intel_service as svc
from webapp import runtime_identity as rid
from webapp._shared import build_portfolio_risk_analytics
from webapp.tasks import _phase2_stage1_overrides

SKILL_DIR = Path(__file__).resolve().parents[1]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_rt04_hash_mismatch_refuses_bundle(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "universe.json").write_text("{}", encoding="utf-8")
    (bundle / "pm.json").write_text("[]", encoding="utf-8")
    manifest = bundle / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "universe_file": "universe.json",
                "pm_historical_file": "pm.json",
                "start_date": "2025-11-01",
                "end_date": "2026-12-24",
                "pm_sha256": "0" * 64,
            }
        ),
        encoding="utf-8",
    )
    assert vdi.load_default_inputs(manifest) is None
    (bundle / "pm.json").write_text("[]", encoding="utf-8")
    manifest.write_text(
        json.dumps(
            {
                "universe_file": "universe.json",
                "pm_historical_file": "pm.json",
                "start_date": "2025-11-01",
                "end_date": "2026-12-24",
                "pm_sha256": _sha(bundle / "pm.json"),
            }
        ),
        encoding="utf-8",
    )
    loaded = vdi.load_default_inputs(manifest)
    assert loaded is not None and loaded["pm_sha256"] == _sha(bundle / "pm.json")


def test_rt04_explicit_365_day_window_is_not_substituted(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "universe.json").write_text(json.dumps({"as_of": "2024-01-01", "tickers": ["AAPL"]}), encoding="utf-8")
    (bundle / "pm.json").write_text("[]", encoding="utf-8")
    manifest = bundle / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "universe_file": "universe.json",
                "pm_historical_file": "pm.json",
                "start_date": "2025-11-01",
                "end_date": "2026-12-24",
                "pm_sha256": _sha(bundle / "pm.json"),
            }
        ),
        encoding="utf-8",
    )
    seen: dict = {}

    def fake_run(**kwargs):
        seen.update(kwargs)
        return {
            "run_at": "x",
            "start_date": kwargs["start_date"],
            "end_date": kwargs["end_date"],
            "passed": True,
            "status": "passed",
            "skipped": False,
            "gate_failures": [],
            "gate_config": dict.fromkeys(
                [
                    "min_history_coverage_pct",
                    "min_history_bars",
                    "min_pm_coverage_pct",
                    "fail_on_silent_fallback",
                    "max_fallback_unknown_count",
                ]
            ),
            "history_coverage": {
                "covered_symbols": 1,
                "symbols_total": 1,
                "coverage_pct": 100.0,
                "missing_symbols": [],
            },
            "pm_coverage": {
                "matched_points": 1,
                "points_total": 1,
                "coverage_pct": 100.0,
                "exclusion_reasons": {},
            },
            "fallback_accounting": {
                "provider_counts": {},
                "unknown_provider_count": 0,
                "missing_fallback_reason_count": 0,
                "silent_fallback_count": 0,
            },
        }

    monkeypatch.setattr(vdi, "DEFAULT_INPUT_MANIFEST", manifest)
    monkeypatch.setattr(vdi, "ARTIFACT_DIR", tmp_path)
    monkeypatch.setattr(vdi, "run_validation", fake_run)
    today = datetime.now(timezone.utc).date()
    start = (today - timedelta(days=365)).isoformat()
    monkeypatch.setattr(
        "sys.argv",
        ["validate_data_integrity.py", "--start-date", start, "--end-date", today.isoformat(), "--allow-skip"],
    )
    assert vdi.main() == 0
    assert seen["start_date"] == start
    assert seen["end_date"] == today.isoformat()


def test_rt04_validate_all_marks_implicit_window_only(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in (
        "DATA_INTEGRITY_START_DATE",
        "DATA_INTEGRITY_END_DATE",
        "DATA_INTEGRITY_UNIVERSE_FILE",
        "DATA_INTEGRITY_PM_HISTORICAL_FILE",
    ):
        monkeypatch.delenv(key, raising=False)
    cmd = next(
        c
        for n, c, _ in validate_all._steps_for_profile("ci", "", True, False, False, False, {})
        if n == "validate_data_integrity"
    )
    assert "--implicit-window" in cmd
    monkeypatch.setenv("DATA_INTEGRITY_START_DATE", "2024-01-01")
    monkeypatch.setenv("DATA_INTEGRITY_END_DATE", "2024-06-01")
    configured = next(
        c
        for n, c, _ in validate_all._steps_for_profile("ci", "", True, False, False, False, {})
        if n == "validate_data_integrity"
    )
    assert "--implicit-window" not in configured


def test_rt06_readiness_ignores_legacy_rows_and_thin_enforceable_samples() -> None:
    legacy = assess_stage2b_readiness(
        [
            {
                "verdict": "pass",
                "stage_a_candidates": 300,
                "entry_timing_shadow_profile": "breakout_buffer_only_0.010",
                "watchlist_size": 1503,
            },
            {
                "verdict": "pass",
                "stage_a_candidates": 300,
                "entry_timing_shadow_profile": "breakout_buffer_only_0.010",
                "watchlist_size": 1503,
            },
        ]
    )
    assert legacy["ready"] is False
    thin = assess_stage2b_readiness(
        [
            {
                "verdict": "pass",
                "stage_a_candidates": 300,
                "compare_denominator": 5,
                "enforceable_stage_a_candidates": 2,
                "entry_timing_blocked": 3,
                "entry_timing_shadow_profile": "breakout_buffer_only_0.010",
                "watchlist_size": 1503,
            },
            {
                "verdict": "pass",
                "stage_a_candidates": 300,
                "compare_denominator": 5,
                "enforceable_stage_a_candidates": 2,
                "entry_timing_blocked": 3,
                "entry_timing_shadow_profile": "breakout_buffer_only_0.010",
                "watchlist_size": 1503,
            },
        ]
    )
    assert thin["ready"] is False
    ready = assess_stage2b_readiness(
        [
            {
                "verdict": "pass",
                "stage_a_candidates": 40,
                "compare_denominator": 40,
                "enforceable_stage_a_candidates": 40,
                "entry_timing_shadow_profile": "breakout_buffer_only_0.010",
                "watchlist_size": 1503,
            },
            {
                "verdict": "pass",
                "stage_a_candidates": 40,
                "compare_denominator": 40,
                "enforceable_stage_a_candidates": 40,
                "entry_timing_shadow_profile": "breakout_buffer_only_0.010",
                "watchlist_size": 1503,
            },
        ]
    )
    assert ready["ready"] is True


def test_rt07_truncated_sample_and_contradictory_fills() -> None:
    truncated = {
        "total_trades": 120,
        "execution_clock": "same_close",
        "trades_sample": [
            {"entry_price": 100.0, "entry_price_ref": 100.0, "entry_date": "2022-01-03", "signal_date": "2022-01-03"}
            for _ in range(5)
        ],
    }
    clock = reg.resolve_clock(truncated)
    assert clock["basis"] == "truncated_sample"
    assert reg.clock_class(clock) == "clock_unstamped"
    contradicted = {
        "total_trades": 3,
        "execution_clock": "same_close",
        "trades": [
            {
                "signal_date": "2022-01-03",
                "entry_date": "2022-01-04",
                "entry_price": 101.0,
                "entry_price_ref": 100.0,
            }
            for _ in range(3)
        ],
    }
    conflict = reg.resolve_clock(contradicted)
    assert conflict["clock"] == "unknown" and conflict["basis"] == "conflict"


def test_rt10_refresh_does_not_join_nonrefresh_and_tenant_cannot_fill_pool() -> None:
    service = svc.IntelService(job_workers=3, max_jobs=8, provider_workers=2)
    gate = threading.Event()
    ctx_a = svc.IntelContext("tenant-a", "acct-a", "read", "cfg", "m1")
    ctx_b = svc.IntelContext("tenant-b", "acct-b", "read", "cfg", "m1")

    def hold() -> dict:
        gate.wait(5)
        return {"summary": {"positions": 0}, "meta": {}}

    first, _ = service.submit(ctx_a, "AAA", hold, refresh=False)
    refresh_job, joined = service.submit(ctx_a, "AAA", hold, refresh=True)
    assert joined is False
    assert refresh_job.job_id != first.job_id
    assert refresh_job.refresh is True
    held = [service.submit(ctx_a, f"A{i}", hold)[0] for i in range(2)]
    other, _ = service.submit(ctx_b, "BBB", hold)
    time.sleep(0.2)
    assert other.status in {"queued", "running"}
    running_a = sum(1 for job in [first, *held] if job.status == "running")
    assert running_a <= 2
    gate.set()
    for job in (first, refresh_job, *held, other):
        assert job.done_event.wait(10)
    service.reset()


def test_rt10_token_identity_ignores_access_token_rotation() -> None:
    first = {"access_token": "a1", "refresh_token": "r1", "id_token": ""}
    second = {"access_token": "a2", "refresh_token": "r1", "id_token": ""}
    assert svc.token_account_identity(first) == svc.token_account_identity(second)
    relinked = {"access_token": "a3", "refresh_token": "r2", "id_token": ""}
    assert svc.token_account_identity(first) != svc.token_account_identity(relinked)


def test_rt11_methodology_includes_replay_modules_and_effective_modes(monkeypatch: pytest.MonkeyPatch) -> None:
    identity = rid.build_runtime_identity(SKILL_DIR)
    backtest_files = rid._methodology_files("backtest", identity.digests)
    scan_files = rid._methodology_files("scan", identity.digests)
    assert "research/price_source.py" in backtest_files
    assert "research/runtime.py" in backtest_files
    assert "webapp/scan_payload.py" in scan_files
    monkeypatch.delenv("QUALITY_GATES_MODE", raising=False)
    modes = rid.effective_mode_config(SKILL_DIR)
    assert modes["QUALITY_GATES_MODE"]
    stamp = rid.methodology_stamp("backtest", identity=identity)
    assert stamp["mode_config_id"] == rid.combine_digests(rid.effective_mode_config(SKILL_DIR).items())


def test_rt14_null_market_values_are_excluded_from_concentration(monkeypatch: pytest.MonkeyPatch) -> None:
    import sector_strength

    monkeypatch.setattr(sector_strength, "get_ticker_sector_etf", lambda *_a, **_k: None)
    summary = {
        "total_market_value": 100.0,
        "positions": [
            {"symbol": "BBB", "market_value": 100.0, "day_pl": None},
            {"symbol": "AAA", "market_value": None, "day_pl": None},
        ],
    }
    risk = build_portfolio_risk_analytics(summary, skill_dir=SKILL_DIR)
    conc = risk["concentration"]
    assert conc["unvalued_position_count"] == 1
    assert conc["complete"] is False
    assert conc["position_count"] == 2
    assert conc["top_position_pct"] == 100.0


def test_rt15_hosted_pead_profile_matches_json() -> None:
    canonical = json.loads(
        (SKILL_DIR / "research" / "env_overrides" / "pead_primary_aug.json").read_text(encoding="utf-8")
    )
    hosted = _phase2_stage1_overrides()["pead_primary_aug"]
    for key in (
        "PEAD_MIN_HISTORY_ROWS",
        "PEAD_CACHE_HOURS",
        "PEAD_WARM_HISTORY_YEARS",
        "PEAD_LOOKBACK_DAYS",
        "PEAD_YF_HISTORY_FALLBACK",
    ):
        assert hosted[key] == canonical[key]
    assert hosted == canonical
