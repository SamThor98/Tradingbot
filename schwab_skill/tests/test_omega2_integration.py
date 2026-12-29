"""Omega II integration: validation reporting, multi-era callers, paper book, SaaS intel and orders."""

from __future__ import annotations

import base64
import json
import os
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import jwt
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

import env_overrides  # noqa: E402
from scripts import phase1_overlay_sweep as phase1  # noqa: E402
from scripts import resume_signal_edge_after_auth as resume  # noqa: E402
from scripts import run_legacy_universe_sweep as legacy_sweep  # noqa: E402
from scripts import run_multi_era_backtest_schwab_only as runner  # noqa: E402
from scripts import run_three_minds_paper as paper  # noqa: E402
from scripts import run_three_minds_us_all as us_all  # noqa: E402
from scripts import validate_all  # noqa: E402
from webapp import main_saas, tasks, tenant_dashboard, tenant_runtime  # noqa: E402
from webapp.db import Base, get_db  # noqa: E402
from webapp.models import Order, PendingTrade, User, UserCredential  # noqa: E402
from webapp.position_intel_service import get_service  # noqa: E402
from webapp.routes import tenant_position_intel as tpi  # noqa: E402
from webapp.security import encrypt_secret, get_current_user  # noqa: E402


# ---------------------------------------------------------------- validate_all
def _step(name: str, stdout: str = "", rc: int = 0) -> dict[str, Any]:
    return {
        "name": name,
        "command": "",
        "returncode": rc,
        "started_at": "",
        "ended_at": "",
        "stdout": stdout,
        "stderr": "",
    }


def _run_validate_all(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, outputs: dict[str, tuple[str, int]], *args: str):
    def fake(name, _cmd, _env=None):
        stdout, rc = outputs.get(name, ("", 0))
        return _step(name, stdout, rc)

    monkeypatch.setattr(validate_all, "_run_step", fake)
    monkeypatch.setattr(validate_all, "ARTIFACT_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["validate_all.py", "--profile", "local", *args])
    rc = validate_all.main()
    return rc, json.loads((tmp_path / "latest_validation_report.json").read_text(encoding="utf-8"))


def test_validate_all_reports_skips_without_failing(monkeypatch, tmp_path, capsys) -> None:
    integrity = json.dumps({"passed": False, "status": "skipped", "skipped": True, "skip_reason": "missing_inputs"})
    rc, summary = _run_validate_all(
        monkeypatch,
        tmp_path,
        {
            "validate_data_integrity": (integrity + "\nJSON artifact: x.json", 0),
            "validate_scoring_metrics": ("PASS: scoring metrics skipped (no candidate dataset)", 0),
            "compare_live_entry_shadow_to_offline": ("SKIP: no live scan", 0),
            "validate_advisory_model": ("PASS: advisory model not present (optional in non-strict mode).", 0),
        },
        "--strict",
    )
    assert rc == 0 and summary["passed"] is True
    assert set(summary["skipped_steps"]) == {
        "validate_data_integrity",
        "validate_scoring_metrics",
        "compare_live_entry_shadow_to_offline",
        "validate_advisory_model",
    }
    row = next(r for r in summary["results"] if r["name"] == "validate_data_integrity")
    assert row["status"] == "skipped" and row["skip_reason"] == "missing_inputs"
    out = capsys.readouterr().out
    assert "SKIPPED: validate_data_integrity (missing_inputs)" in out
    assert "PASS: validate_data_integrity" not in out


def test_skip_detection_ignores_real_passes_and_failures() -> None:
    nested = json.dumps({"skipped": False, "status": "passed", "inner": {"skipped": True}})
    assert validate_all._classify_step(_step("validate_data_integrity", nested))["status"] == "pass"
    assert validate_all._classify_step(_step("x", "SKIP: y", 1))["status"] == "fail"
    assert validate_all._classify_step(_step("x", "PASS: done\n  skipped rows: 0"))["status"] == "pass"


def test_baseline_delta_does_not_treat_skip_as_pass(tmp_path) -> None:
    base = tmp_path / "base.json"
    base.write_text(json.dumps({"results": [_step("a"), _step("b", rc=1)]}), encoding="utf-8")
    new = {"results": [_step("a", "SKIP: none"), _step("b", "SKIP: none")]}
    delta = validate_all._baseline_delta(str(base), new)
    assert delta["newly_skipped"] == ["a"]
    assert delta["recovered"] == [] and delta["regressed"] == []


@pytest.fixture
def no_integrity_env(monkeypatch, tmp_path) -> Path:
    for key in (
        "DATA_INTEGRITY_START_DATE",
        "DATA_INTEGRITY_END_DATE",
        "DATA_INTEGRITY_UNIVERSE_FILE",
        "DATA_INTEGRITY_PM_HISTORICAL_FILE",
    ):
        monkeypatch.delenv(key, raising=False)
    manifest = tmp_path / "bundle" / "manifest.json"
    monkeypatch.setattr(validate_all, "DATA_INTEGRITY_MANIFEST", manifest)
    monkeypatch.setattr(validate_all, "_data_integrity_min_bars", lambda: 260)
    return manifest


def _integrity_window() -> tuple[date, date]:
    steps = validate_all._steps_for_profile("ci", "", True, False, False, False, {})
    cmd = next(c for n, c, _ in steps if n == "validate_data_integrity")
    return date.fromisoformat(cmd[cmd.index("--start-date") + 1]), date.fromisoformat(cmd[cmd.index("--end-date") + 1])


def test_default_integrity_window_holds_min_bars(no_integrity_env, monkeypatch) -> None:
    start, end = _integrity_window()
    assert len(pd.bdate_range(start, end)) >= 260 + 20
    monkeypatch.setattr(validate_all, "_data_integrity_min_bars", lambda: 600)
    start, end = _integrity_window()
    assert len(pd.bdate_range(start, end)) >= 600 + 30


def test_integrity_window_keeps_bundle_and_configured_dates(no_integrity_env, monkeypatch) -> None:
    root = no_integrity_env.parent
    root.mkdir()
    (root / "u.json").write_text("[]")
    (root / "p.json").write_text("[]")
    pm_path = root / "p.json"
    no_integrity_env.write_text(
        json.dumps(
            {
                "universe_file": "u.json",
                "pm_historical_file": "p.json",
                "start_date": "2025-10-30",
                "end_date": "2026-12-24",
                "pm_sha256": __import__("hashlib").sha256(pm_path.read_bytes()).hexdigest(),
            }
        )
    )
    _start, end = _integrity_window()
    assert end == date.today()
    cmd = next(
        c
        for n, c, _ in validate_all._steps_for_profile("ci", "", True, False, False, False, {})
        if n == "validate_data_integrity"
    )
    assert "--implicit-window" in cmd
    monkeypatch.setenv("DATA_INTEGRITY_START_DATE", "2024-01-01")
    monkeypatch.setenv("DATA_INTEGRITY_END_DATE", "2024-06-01")
    assert _integrity_window() == (date(2024, 1, 1), date(2024, 6, 1))
    configured = next(
        c
        for n, c, _ in validate_all._steps_for_profile("ci", "", True, False, False, False, {})
        if n == "validate_data_integrity"
    )
    assert "--implicit-window" not in configured


def _snapshot(blocked: bool) -> str:
    conflict = {"id": "unsigned_live:X", "severity": "high", "detail": "no approval", "release_blocker": blocked}
    return json.dumps(
        {
            "verdict": {
                "primary_class": "authority" if blocked else "ok",
                "release_blocked": blocked,
                "release_blockers": ["unsigned_live:X"] if blocked else [],
            },
            "conflicts": [conflict],
        }
    )


@pytest.mark.parametrize("args", [(), ("--strict",)])
def test_authority_discrepancy_fails_gate(monkeypatch, tmp_path, args) -> None:
    rc, summary = _run_validate_all(monkeypatch, tmp_path, {"inspect_effective_config": (_snapshot(True), 1)}, *args)
    assert rc == 1
    assert summary["failed_steps"] == ["inspect_effective_config"]
    assert summary["authority"]["release_blockers"] == ["unsigned_live:X"]
    row = next(r for r in summary["results"] if r["name"] == "inspect_effective_config")
    assert "BLOCKER unsigned_live:X: no approval" in row["stdout"]


def test_effective_config_pass_and_unreadable() -> None:
    ok = validate_all._classify_step(_step("inspect_effective_config", _snapshot(False)))
    assert ok["status"] == "pass" and ok["authority"]["release_blocked"] is False
    bad = validate_all._classify_step(_step("inspect_effective_config", "garbage"))
    assert bad["status"] == "fail"
    sneaky = validate_all._classify_step(_step("inspect_effective_config", _snapshot(True), 0))
    assert sneaky["status"] == "fail"


def test_effective_config_step_runs_on_operator_profiles() -> None:
    for profile, expected in (("local", True), ("server", True), ("ci", False), ("container", False)):
        steps = {n: c for n, c, _ in validate_all._steps_for_profile(profile, "", True, False, False, False, {})}
        assert ("inspect_effective_config" in steps) is expected
        if expected:
            assert steps["inspect_effective_config"][-2:] == ["--json", "--strict"]


# ---------------------------------------------------------------- multi-era callers
def _arg(cmd: list[str], flag: str) -> str:
    return cmd[cmd.index(flag) + 1]


def test_contract_constants_match_runner() -> None:
    assert phase1.RUNNER_CONTRACT == resume.RUNNER_CONTRACT == tasks.PHASE2_RUNNER_CONTRACT == runner.RUNNER_CONTRACT
    assert phase1.RC_ARTIFACT_PROTECTED == runner.RC_ARTIFACT_PROTECTED
    assert runner.RUNNER_CONTRACT in legacy_sweep.ARTIFACT_DIR.name


@pytest.fixture
def phase1_root(monkeypatch, tmp_path) -> Path:
    monkeypatch.setattr(phase1, "HISTORICAL_ARTIFACT_DIR", tmp_path)
    for name in ("ARTIFACT_DIR", "RESULTS_DIR", "DEFAULT_PROGRESS_PATH", "ENV_DIR"):
        monkeypatch.setattr(phase1, name, getattr(phase1, name))
    monkeypatch.setattr(runner, "_auth_preflight_ok", lambda: True)
    # phase1 prefers the bare module name when an earlier test puts scripts/ on sys.path.
    scripts_dir = str(SKILL_DIR / "scripts")
    if scripts_dir in sys.path:
        import run_multi_era_backtest_schwab_only as bare_runner

        if bare_runner is not runner:
            monkeypatch.setattr(bare_runner, "_auth_preflight_ok", lambda: True)
    return tmp_path


def test_phase1_sweep_writes_to_contract_directory(phase1_root, monkeypatch) -> None:
    history = phase1_root / "multi_era_backtest_schwab_only_control_legacy.json"
    history.write_text('{"results": []}')
    (phase1_root / "phase1_results").mkdir()
    (phase1_root / "phase1_results" / "control_legacy.json").write_text("{}")
    calls: list[list[str]] = []

    def fake_run(cmd, **_kw):
        calls.append(cmd)
        out = Path(_arg(cmd, "--output-dir"))
        payload = {
            "runner_contract": runner.RUNNER_CONTRACT,
            "results": [{"era": "late_bull", "total_trades": 60, "profit_factor_net": 1.1}],
        }
        (out / f"multi_era_backtest_schwab_only_{_arg(cmd, '--run-tag')}.json").write_text(json.dumps(payload))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(phase1.subprocess, "run", fake_run)
    monkeypatch.setattr(sys, "argv", ["phase1", "--only", "control_legacy"])
    assert phase1.main() == 0
    out = Path(_arg(calls[0], "--output-dir"))
    assert out == (phase1_root / f"phase1_{runner.RUNNER_CONTRACT}").resolve()
    assert (out / "phase1_results" / "control_legacy.json").is_file()
    assert history.read_text() == '{"results": []}'
    assert (phase1_root / "phase1_results" / "control_legacy.json").read_text() == "{}"


def test_phase1_refuses_history_and_protected_exit(phase1_root, monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["phase1", "--output-dir", str(phase1_root)])
    assert phase1.main() == 6
    monkeypatch.setattr(phase1, "_run_one", lambda *a, **k: 6)
    monkeypatch.setattr(phase1, "_artifact_is_complete", lambda _c: True)
    monkeypatch.setattr(sys, "argv", ["phase1", "--only", "control_legacy"])
    phase1.main()
    progress = json.loads(phase1.DEFAULT_PROGRESS_PATH.read_text())
    assert progress["failed"] == [{"config_id": "control_legacy", "rc": 6}]


def test_legacy_universe_sweep_uses_output_dir(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(legacy_sweep, "HISTORICAL_ARTIFACT_DIR", tmp_path)
    monkeypatch.setattr(legacy_sweep, "ARTIFACT_DIR", tmp_path / "new")
    monkeypatch.setattr(runner, "_load_universe_tickers", lambda _p: ["AAPL"])
    calls: list[list[str]] = []

    def fake_run(cmd, **_k):
        calls.append(cmd)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(legacy_sweep.subprocess, "run", fake_run)
    monkeypatch.setattr(sys, "argv", ["sweep", "--universes", "sp500"])
    assert legacy_sweep.main() == 0
    assert _arg(calls[0], "--output-dir") == str(tmp_path / "new")
    assert (tmp_path / "new" / "legacy_universe_sweep_smoke.json").is_file()
    monkeypatch.setattr(sys, "argv", ["sweep", "--output-dir", str(tmp_path)])
    assert legacy_sweep.main() == 6


def test_resume_pipeline_uses_contract_tag(monkeypatch, tmp_path) -> None:
    env = tmp_path / "env.json"
    env.write_text("{}")
    monkeypatch.setattr(resume, "ART", tmp_path)
    monkeypatch.setattr(resume, "MULTI_ERA_ENV_OVERRIDES", env)
    monkeypatch.setattr(resume, "_schwab_refresh_ok", lambda: (True, "ok"))
    steps: dict[str, list[str]] = {}
    monkeypatch.setattr(resume, "_run_step", lambda name, cmd, **k: steps.setdefault(name, cmd) is not None)
    monkeypatch.setattr(sys, "argv", ["resume", "--run"])
    assert resume.main() == 0
    tag = f"control_legacy_aug_{runner.RUNNER_CONTRACT}"
    assert _arg(steps["multi_era_resume"], "--run-tag") == tag
    assert _arg(steps["signal_stack_counterfactual"], "--run-id") == tag
    assert "phase2_edge_audit_aug" not in steps
    (tmp_path / "multi_era_chunks" / resume.contract_run_id("stage2_only_aug")).mkdir(parents=True)
    steps.clear()
    assert resume.main() == 0
    assert _arg(steps["phase2_edge_audit_aug"], "--out-prefix") != "phase2_edge_audit_aug"


# ---------------------------------------------------------------- SaaS fixtures
@pytest.fixture
def saas_db(monkeypatch) -> sessionmaker:
    monkeypatch.setenv("CREDENTIAL_ENCRYPTION_KEY", base64.urlsafe_b64encode(b"k" * 32).decode())
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "unit_test_jwt_secret")
    monkeypatch.delenv("SAAS_BILLING_ENFORCE", raising=False)
    monkeypatch.delenv("LIVE_TRADING_KILL_SWITCH", raising=False)
    for key in (
        "SCHWAB_MARKET_APP_KEY",
        "SCHWAB_MARKET_APP_SECRET",
        "SCHWAB_ACCOUNT_APP_KEY",
        "SCHWAB_ACCOUNT_APP_SECRET",
    ):
        monkeypatch.setenv(key, key.lower())
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    db = factory()
    for uid in ("u1", "u2"):
        db.add(User(id=uid, email=f"{uid}@example.com", auth_provider="supabase", live_execution_enabled=True))
        db.add(
            UserCredential(
                user_id=uid,
                market_token_payload_enc=encrypt_secret(
                    json.dumps({"access_token": "m", "refresh_token": f"mr-{uid}"})
                ),
                account_token_payload_enc=encrypt_secret(
                    json.dumps({"access_token": "a", "refresh_token": f"ar-{uid}"})
                ),
            )
        )
    db.commit()
    db.close()
    for module in (tasks, tpi, tenant_runtime):
        monkeypatch.setattr(module, "SessionLocal", factory)
    return factory


@pytest.fixture
def saas(saas_db) -> Iterator[tuple[TestClient, dict[str, str]]]:
    who = {"id": "u1"}

    def override_db():
        db = saas_db()
        try:
            yield db
        finally:
            db.close()

    def current_user():
        db = saas_db()
        try:
            return db.query(User).filter(User.id == who["id"]).first()
        finally:
            db.close()

    app = main_saas.app
    app.dependency_overrides.update(
        {
            main_saas._db: override_db,
            tenant_dashboard._db: override_db,
            get_db: override_db,
            get_current_user: current_user,
        }
    )
    get_service().reset()
    with TestClient(app) as client:
        token = jwt.encode({"sub": "u1"}, "unit_test_jwt_secret", algorithm="HS256")
        client.headers["Authorization"] = f"Bearer {token}"
        yield client, who
    app.dependency_overrides.clear()
    get_service().reset()


@contextmanager
def _fake_skill_dir(_db, _uid):
    yield Path(".")


class _Auth:
    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


def test_saas_phase2_regeneration_uses_new_generation(saas_db, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("SAAS_PHASE2_ARTIFACT_ROOT", str(tmp_path))
    monkeypatch.delenv("SAAS_PHASE2_CHUNK_SIZE", raising=False)
    old = tmp_path / "u1" / "multi_era_chunks" / "control_legacy_aug" / "late_bull" / "chunk_0001.json"
    old.parent.mkdir(parents=True)
    old.write_text('{"trades": [], "excluded_count": 0}')
    calls: list[tuple[list[str], dict[str, str]]] = []

    def fake(*, cmd, env, cwd, timeout_seconds):
        calls.append((cmd, env))
        return {"returncode": 0, "stdout_tail": "", "stderr_tail": ""}

    monkeypatch.setattr(tasks, "_run_logged_subprocess", fake)
    monkeypatch.setattr(tasks, "tenant_skill_dir", _fake_skill_dir)
    out = tasks.phase2_stage1_for_user.run("u1")
    assert out["ok"] is True
    generation = str(tmp_path / "u1" / f"{runner.RUNNER_CONTRACT}_c120")
    assert out["artifact_dir"] == generation
    assert all(env["BACKTEST_ARTIFACT_DIR"] == generation for _, env in calls)
    assert all(_arg(cmd, "--output-dir") == generation for cmd, _ in calls[:3])
    assert old.exists()


def test_control_legacy_aug_matches_canonical_profile() -> None:
    canonical = json.loads((SKILL_DIR / "research" / "env_overrides" / "control_legacy_aug.json").read_text())
    assert tasks._phase2_stage1_overrides()["control_legacy_aug"] == canonical


# ---------------------------------------------------------------- paper book
def test_paper_book_keeps_legacy_universe(monkeypatch, tmp_path) -> None:
    seen: list[bool] = []

    def capture(_ns, *, legacy_case=False):
        seen.append(legacy_case)
        raise RuntimeError("stop")

    monkeypatch.setattr(paper, "last_spy", lambda _p: date(2026, 12, 24))
    monkeypatch.setattr(paper, "prepare_us_all", capture)
    monkeypatch.setattr(sys, "argv", ["paper", "--data-dir", str(tmp_path), "--sec-zip", str(tmp_path / "s.zip")])
    with pytest.raises(RuntimeError):
        paper.main()
    assert seen == [True]

    cmap = pd.DataFrame({"code": ["AAA", "BBB_old"], "cik": ["1", "2"], "listing": ["active", "delisted"]})
    per = {
        "AAA": {"first": "2010-01-01", "last": "2026-12-18"},
        "BBB_old": {"first": "2010-01-01", "last": "2020-01-01"},
    }
    legacy, _, _ = us_all.select_us_all_codes(cmap, per, legacy_case=True)
    fixed, _, _ = us_all.select_us_all_codes(cmap, per)
    assert list(legacy.code) == ["AAA"]
    assert list(fixed.code) == ["AAA", "BBB_OLD"]


def test_prepare_us_all_legacy_case_is_explicit(monkeypatch, tmp_path) -> None:
    pd.DataFrame({"code": ["AAA"], "cik": ["1"], "listing": ["active"]}).to_csv(tmp_path / "cik_map.csv", index=False)
    (tmp_path / "build_summary.json").write_text('{"per_code": {}}')
    modes: list[bool] = []

    def spy(_cmap, _per, *, legacy_case=False):
        modes.append(legacy_case)
        raise RuntimeError("stop")

    monkeypatch.setattr(us_all, "select_us_all_codes", spy)
    start = paper.FORWARD_START.isoformat()
    ns = SimpleNamespace(data_dir=tmp_path, dev_start=start, hold_start=start)
    for kwargs in ({}, {"legacy_case": True}):
        with pytest.raises(RuntimeError):
            us_all.prepare_us_all(ns, **kwargs)
    assert modes == [False, True]


# ---------------------------------------------------------------- SaaS intel
def _intel_payload(ticker: str = "TEST") -> dict[str, Any]:
    return {
        "conviction": [{"ticker": ticker}],
        "volatility": [],
        "options_setup": [],
        "covered_calls": [],
        "summary": {},
        "garch_params": {},
        "data_quality": [],
        "meta": {"computed_at": "2026-12-28T00:00:00+00:00"},
    }


@pytest.fixture
def intel_runtime(monkeypatch) -> None:
    monkeypatch.setattr(tpi, "tenant_skill_dir", _fake_skill_dir)
    monkeypatch.setattr("schwab_auth.DualSchwabAuth", lambda **_kw: _Auth())


def test_tenant_intel_hydrates_polls_and_isolates(saas, intel_runtime, monkeypatch) -> None:
    client, who = saas
    gate = threading.Event()

    def compute(_dir, auth=None):
        gate.wait(5)
        return _intel_payload()

    monkeypatch.setattr(tpi, "compute_position_intel_payload", compute)
    first = client.get("/api/position-intel?hydrate=1&subscriber=ui").json()["data"]
    job = first["research"]["job_id"]
    assert first["research"]["status"] in {"queued", "running"}
    who["id"] = "u2"
    other = client.get(f"/api/position-intel?hydrate=1&job_id={job}&subscriber=ui").json()
    assert other["ok"] is False
    who["id"] = "u1"
    gate.set()
    deadline = time.time() + 5
    while time.time() < deadline:
        out = client.get(f"/api/position-intel?hydrate=1&job_id={job}&subscriber=ui").json()["data"]
        if out["research"]["status"] == "complete":
            break
        time.sleep(0.02)
    assert out["research"]["status"] == "complete"
    assert client.get("/api/position-intel").json()["data"]["meta"]["cache_hit"] is True


def test_tenant_intel_cancel_and_lookup(saas, intel_runtime, monkeypatch) -> None:
    client, _ = saas
    gate = threading.Event()
    monkeypatch.setattr(
        tpi, "compute_position_intel_lookup_payload", lambda t, _d, auth=None: gate.wait(5) and _intel_payload(t)
    )
    data = client.get("/api/position-intel/lookup?ticker=AAPL&hydrate=1&subscriber=ui").json()["data"]
    params = {"request_id": data["research"]["request_id"], "job_id": data["research"]["job_id"], "subscriber": "ui"}
    out = client.post("/api/position-intel/cancel", params=params).json()
    gate.set()
    assert out["ok"] is True and out["data"]["outcome"] == "cancelled"


def test_tenant_intel_context_tracks_relink_and_plan(saas_db) -> None:
    db = saas_db()
    user = db.query(User).filter(User.id == "u1").first()
    before = tpi.tenant_intel_context(db, user)
    assert "ar-u1" not in json.dumps(before.parts())
    row = db.query(UserCredential).filter(UserCredential.user_id == "u1").first()
    row.account_token_payload_enc = encrypt_secret(json.dumps({"access_token": "b", "refresh_token": "new"}))
    user.subscription_status = "active"
    db.commit()
    after = tpi.tenant_intel_context(db, user)
    assert after.account != before.account and after.permission_scope != before.permission_scope
    stale = tpi._tenant_compute("u1", before, lambda *_a: _intel_payload())
    with pytest.raises(PermissionError):
        stale()
    db.close()


def test_tenant_intel_follows_its_own_token_refresh(saas_db, monkeypatch) -> None:
    from schwab_auth import write_encrypted_token_file

    def compute(skill_dir, auth=None):
        fresh = {"access_token": "a2", "refresh_token": "ar2", "_last_refresh_at": "2026-12-28T00:00:00"}
        write_encrypted_token_file(
            Path(skill_dir) / "tokens_account.enc", fresh, os.environ["SCHWAB_ACCOUNT_APP_SECRET"]
        )
        return _intel_payload()

    monkeypatch.setattr("schwab_auth.DualSchwabAuth", lambda **_kw: _Auth())
    monkeypatch.setattr(tpi, "compute_position_intel_payload", compute)
    get_service().reset()
    db = saas_db()
    user = db.query(User).filter(User.id == "u1").first()
    context = tpi.tenant_intel_context(db, user)
    job_fn = tpi._tenant_compute("u1", context, lambda d, a: tpi.compute_position_intel_payload(d, auth=a))
    tpi.serve_intel(context, tpi.PORTFOLIO, job_fn)
    db.expire_all()
    moved = tpi.tenant_intel_context(db, user)
    assert moved.account != context.account
    assert get_service().cached(moved, tpi.PORTFOLIO)[1] == "hit"
    db.close()
    get_service().reset()


# ---------------------------------------------------------------- runtime identity
def test_saas_runtime_contract_reports_page_identity(saas) -> None:
    client, _ = saas
    identity = client.get("/api/runtime-contract").json()["data"]["identity"]
    html = client.get("/").text
    assert f'window.appVersion = "{identity["asset_version"]}"' in html


def test_app_js_watches_runtime_identity() -> None:
    src = (SKILL_DIR / "webapp" / "static" / "app.js").read_text(encoding="utf-8")
    body = src[src.index("function validateRuntimeContract") :][:200]
    assert "checkRuntimeIdentity(" in body
    assert "watchRuntimeIdentity();" in src
    assert "window.appVersion" in src


def test_app_js_passes_provenance_inputs() -> None:
    src = (SKILL_DIR / "webapp" / "static" / "app.js").read_text(encoding="utf-8")
    surface = src[src.index("scanSurface({") :].split("});", 1)[0]
    assert "diagnostics: scanDiag" in surface
    ribbon = src[src.index("renderHealthRibbonSummary({") :].split("});", 1)[0]
    assert "quoteHealth," in ribbon


# ---------------------------------------------------------------- SaaS interlock
def _stage(factory) -> None:
    db = factory()
    db.add(PendingTrade(id="t1", user_id="u1", ticker="AAPL", qty=1, price=100.0, status="pending", signal_json="{}"))
    db.commit()
    db.close()


def test_saas_approval_refuses_during_override(saas, saas_db, monkeypatch) -> None:
    client, _ = saas
    _stage(saas_db)
    monkeypatch.setattr(tenant_dashboard, "tenant_skill_dir", _fake_skill_dir)
    monkeypatch.setattr(tenant_dashboard, "get_account_status", lambda **_k: {"accounts": []})
    placed: list[bool] = []

    def submit(**_k):
        placed.append(bool(env_overrides._leases))
        return {"orderId": "o"}

    monkeypatch.setattr(tenant_dashboard, "submit_order", submit)
    url = "/api/trades/t1/approve?confirm_live=true"
    with env_overrides.temporary_env({"EVENT_RISK_MODE": "off"}, source="test_override"):
        body = client.post(url, json={"typed_ticker": "AAPL"}).json()
        wrong = client.post(url, json={"typed_ticker": "MSFT"}).json()
    assert body["ok"] is False and body["data"]["blocked_by"] == "env_override_interlock"
    assert "test_override" in body["error"] and not placed
    assert "typed_ticker" in wrong["error"]
    db = saas_db()
    assert db.query(PendingTrade).filter(PendingTrade.id == "t1").first().status == "pending"
    db.close()
    assert client.post(url, json={"typed_ticker": "AAPL"}).json()["ok"] is True
    assert placed == [True]


def test_saas_paper_order_uses_exclusive_lease(saas, monkeypatch) -> None:
    client, _ = saas
    monkeypatch.setenv("EXECUTION_SHADOW_MODE", "0")
    monkeypatch.setattr(tenant_dashboard, "tenant_skill_dir", _fake_skill_dir)
    monkeypatch.setattr(tenant_dashboard, "DualSchwabAuth", lambda **_k: _Auth())
    monkeypatch.setattr(tenant_dashboard, "get_current_quote", lambda *a, **k: {})
    seen: list[tuple[str | None, bool]] = []

    def submit(**_k):
        seen.append((os.environ.get("EXECUTION_SHADOW_MODE"), env_overrides._exclusive_lease is not None))
        return {"shadow_mode": True}

    monkeypatch.setattr(tenant_dashboard, "submit_order", submit)
    with env_overrides.research_env_scope("busy"):
        step = client.post("/api/onboarding/step/test_paper_order").json()["data"]["steps"]["test_paper_order"]
    assert step["details"]["blocked_by"] == "env_override_interlock"
    step = client.post("/api/onboarding/step/test_paper_order").json()["data"]["steps"]["test_paper_order"]
    assert step["ok"] is True
    assert seen == [("1", True)]
    assert os.environ["EXECUTION_SHADOW_MODE"] == "0"


def test_worker_order_task_refuses_during_override(saas_db, monkeypatch) -> None:
    monkeypatch.setattr(tasks, "tenant_skill_dir", _fake_skill_dir)
    monkeypatch.setattr(tasks, "submit_order", lambda **_k: pytest.fail("order placed during override"))
    with env_overrides.research_env_scope("saas_backtest"):
        out = tasks.execute_order_for_user.run("u1", "AAPL", 1)
    assert out["blocked_by"] == "env_override_interlock"
    db = saas_db()
    assert db.query(Order).filter(Order.id == out["order_id"]).first().status == "failed"
    db.close()


def test_saas_preset_does_not_touch_shared_env(saas, monkeypatch) -> None:
    client, who = saas
    preset = tenant_dashboard.PRESET_PROFILES["aggressive"]
    for key in preset:
        monkeypatch.setenv(key, "platform")
    body = client.post("/api/settings/profile?profile=aggressive&mode=expert&automation_opt_in=true").json()
    assert body["ok"] is True
    assert body["data"]["runtime_applied"] is False and body["data"]["runtime_overrides"] == {}
    assert body["data"]["profile_settings"] == preset
    assert all(os.environ[key] == "platform" for key in preset)
    mine = client.get("/api/settings/profiles?expert=true").json()["data"]
    assert mine["profile"] == "aggressive" and mine["automation_opt_in"] is True
    assert set(mine["expert_runtime_overrides"].values()) == {"platform"}
    who["id"] = "u2"
    other = client.get("/api/settings/profiles").json()["data"]
    assert other["profile"] == tenant_dashboard.DEFAULT_PROFILE and other["automation_opt_in"] is False
