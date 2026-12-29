from __future__ import annotations

import hashlib
import inspect
import json
import os
import sqlite3
from pathlib import Path
from typing import Any

import pytest

import config
from core import effective_config as ec
from scripts import inspect_effective_config as cli

SECRET = "sk-live-SUPERSECRET-0123456789"


def _write_env(root: Path, values: dict[str, str]) -> None:
    (root / ".env").write_text("".join(f"{k}={v}\n" for k, v in values.items()), encoding="utf-8")
    config.clear_env_cache()


def _write_ledger(root: Path, designation: str = "regime_v2_only") -> None:
    (root / "signal_edge_ledger.json").write_text(
        json.dumps({"updated": "2026-10-08", "plugin_live": designation}), encoding="utf-8"
    )


def _write_promotions(root: Path, targets: list[str]) -> None:
    path = root / "scripts" / "promotion_ledger.jsonl"
    path.parent.mkdir(exist_ok=True)
    prev = ""
    lines = []
    for seq, target in enumerate(targets, start=1):
        row: dict[str, Any] = {
            "seq": seq,
            "ts": "2026-07-01T00:00:00+00:00",
            "target": target,
            "reason": SECRET,
            "approver": "tester",
            "prev_sig": prev,
        }
        blob = json.dumps(row, sort_keys=True, separators=(",", ":"))
        row["sig"] = hashlib.sha256((prev + blob).encode("utf-8")).hexdigest()
        prev = row["sig"]
        lines.append(json.dumps(row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


PRIOR = [
    "EXEC_QUALITY_MODE=live",
    "EVENT_RISK_MODE=live",
    "EXIT_MANAGER_MODE=live",
    "ENTRY_TIMING_SHADOW_MODE=live",
    "RANK_FILTER_V2_MODE=live",
    "PTS_52W_CAP_MODE=live",
    "REGIME_V2_MODE=live",
]


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    _write_ledger(tmp_path)
    _write_promotions(tmp_path, PRIOR)
    _write_env(tmp_path, {"REGIME_V2_MODE": "live"})
    return tmp_path


def _snap(root: Path, **kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("process_env", {})
    return ec.inspect_effective_config(root, **kwargs)


def _plugin(snap: dict[str, Any], key: str) -> dict[str, Any]:
    return next(p for p in snap["plugins"] if p["env_key"] == key)


def _ids(snap: dict[str, Any]) -> set[str]:
    return {c["id"] for c in snap["conflicts"]}


def test_every_config_mode_getter_is_covered() -> None:
    covered = {s.getter for s in ec.MODE_SPECS} | {f"get_{k.lower()}" for k in ec.ALLOWLIST}
    covered.add("get_strategy_pead_primary_effective_mode")
    getters = {
        name
        for name, fn in inspect.getmembers(config, inspect.isfunction)
        if name.startswith("get_") and name.endswith("_mode")
    }
    assert getters - covered == set()


@pytest.mark.parametrize("variant", ["default", "live", "off", "invalid"])
def test_resolution_matches_config_getters(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, variant: str) -> None:
    for key in ec.ALLOWLIST:
        monkeypatch.delenv(key, raising=False)
    values: dict[str, str] = {}
    if variant != "default":
        for spec in ec.MODE_SPECS:
            if variant == "live":
                values[spec.key] = sorted(spec.live_values)[-1]
            elif variant == "off":
                values[spec.key] = spec.allowed[0]
            else:
                values[spec.key] = "bogus"
        values["SELF_STUDY_ENABLED"] = "true"
        values["QUALITY_GATES_ENABLED"] = "true"
    _write_env(tmp_path, values)
    resolver = ec.Resolver(values, {})
    for spec in ec.MODE_SPECS:
        assert resolver.getter_mode(spec) == getattr(config, spec.getter)(tmp_path), spec.key
    pead = ec.SPEC_BY_KEY["STRATEGY_PEAD_PRIMARY_MODE"]
    assert resolver.effective_mode(pead)[0] == config.get_strategy_pead_primary_effective_mode(tmp_path)


def test_setting_defaults_match_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ec.ALLOWLIST:
        monkeypatch.delenv(key, raising=False)
    resolver = ec.Resolver({}, {})
    checked = 0
    for key in [*ec.ENUM_SETTINGS, *ec.BOOL_SETTINGS, *ec.NUMBER_SETTINGS]:
        fn = getattr(config, f"get_{key.lower()}", None)
        if fn is None or key in {"EXECUTION_SHADOW_MODE", "USER_TRADING_HALTED"}:
            continue
        if key in ec.ENUM_SETTINGS:
            mine: Any = resolver.enum(key)[0]
        elif key in ec.BOOL_SETTINGS:
            mine = resolver.boolean(key)[0]
        else:
            mine = resolver.number(key)[0]
        assert mine == fn(tmp_path), key
        checked += 1
    assert checked > 20


def test_signed_stack_is_label_scope_only(root: Path) -> None:
    snap = _snap(root)
    assert snap["verdict"]["release_blocked"] is False
    assert snap["verdict"]["primary_class"] == "incorrect_interpretation"
    regime = _plugin(snap, "REGIME_V2_MODE")
    assert regime["ledger_declared_mode"] == "live"
    assert regime["runtime_effective_mode"] == "live"
    assert regime["source"] == "dotenv"
    assert regime["registered_plugin_mode"]["id"] == "regime_v2"
    assert regime["execution_authority"]["level"] == "order_gating"
    assert regime["research_only_eligibility"]["research_only"] is False
    exit_mgr = _plugin(snap, "EXIT_MANAGER_MODE")
    assert exit_mgr["authorization_basis"] == "prior_signed_promotion"
    assert exit_mgr["source"] == "config_default"
    assert _plugin(snap, "PROB_RANK_MODE")["research_only_eligibility"]["research_only"] is True


def test_unsigned_and_contradicting_live_modes_block(root: Path) -> None:
    _write_promotions(root, [t for t in PRIOR if not t.startswith("PTS_52W")] + ["QUALITY_GATES_MODE=shadow"])
    _write_env(
        root,
        {
            "REGIME_V2_MODE": "live",
            "QUALITY_GATES_MODE": "soft",
            "CORRELATION_GUARD_MODE": "live",
            "SCAN_LIVE_SORT_KEY": "rank_score_v2",
        },
    )
    snap = _snap(root)
    blockers = set(snap["verdict"]["release_blockers"])
    assert {
        "unsigned_live:QUALITY_GATES_MODE",
        "unsigned_documented_live:PTS_52W_CAP_MODE",
        "ledger_contradiction:CORRELATION_GUARD_MODE",
        "ledger_setting:SCAN_LIVE_SORT_KEY",
    } <= blockers
    assert snap["verdict"]["primary_class"] == "execution_mode_mismatch"
    assert snap["verdict"]["critical_warning"] is True


def test_process_env_drift_is_reported(root: Path) -> None:
    _write_env(root, {"REGIME_V2_MODE": "live", "ENTRY_TIMING_SHADOW_MODE": "live"})
    snap = _snap(root, process_env={"ENTRY_TIMING_SHADOW_MODE": "off"})
    entry = _plugin(snap, "ENTRY_TIMING_SHADOW_MODE")
    assert entry["runtime_effective_mode"] == "off"
    assert entry["source"] == "process_env"
    assert entry["sources"]["dotenv"] == "live"
    assert snap["entry_timing_profile"] == "off"
    assert "process_overrides_dotenv:ENTRY_TIMING_SHADOW_MODE" in snap["verdict"]["release_blockers"]


def test_runtime_process_and_overlay_preview(root: Path) -> None:
    before = dict(os.environ)
    snap = _snap(
        root,
        overlay={"EXIT_MANAGER_MODE": "off"},
        runtime_processes=[{"role": "dashboard", "pid": 42, "env": {"REGIME_V2_MODE": "live"}}],
    )
    assert _plugin(snap, "EXIT_MANAGER_MODE")["source"] == "runtime_overlay"
    assert "runtime_process_drift:dashboard:EXIT_MANAGER_MODE" in _ids(snap)
    assert dict(os.environ) == before


def test_consumer_coercion_and_dependencies(root: Path) -> None:
    _write_env(
        root,
        {
            "REGIME_V2_MODE": "live",
            "DEBATE_GRADE_MODE": "live",
            "ANALOG_OVERLAY_MODE": "live",
            "STRATEGY_PEAD_PRIMARY_MODE": "live",
            "PRED_MARKET_MODE": "live",
            "FORENSIC_FILTER_MODE": "hard",
        },
    )
    snap = _snap(root)
    assert _plugin(snap, "DEBATE_GRADE_MODE")["runtime_effective_mode"] == "shadow"
    assert _plugin(snap, "ANALOG_OVERLAY_MODE")["runtime_effective_mode"] == "off"
    assert _plugin(snap, "STRATEGY_PEAD_PRIMARY_MODE")["runtime_effective_mode"] == "shadow"
    assert _plugin(snap, "PRED_MARKET_MODE")["runtime_effective_mode"] == "off"
    assert _plugin(snap, "FORENSIC_FILTER_MODE")["execution_authority"]["enforced"] is False
    assert snap["verdict"]["release_blocked"] is False


def test_missing_ledger_and_broken_chain_fail_closed(root: Path) -> None:
    (root / "signal_edge_ledger.json").unlink()
    path = root / "scripts" / "promotion_ledger.jsonl"
    path.write_text(path.read_text(encoding="utf-8").replace("tester", "forger", 1), encoding="utf-8")
    snap = _snap(root)
    assert {"ledger_designation_unknown", "promotion_ledger_invalid"} <= set(snap["verdict"]["release_blockers"])


def test_redaction_is_allowlist_only(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_env(
        root,
        {
            "REGIME_V2_MODE": "live",
            "SCHWAB_ACCOUNT_APP_SECRET": SECRET,
            "DISCORD_WEBHOOK_URL": f"https://example.invalid/{SECRET}",
            "HARMLESS_LOOKING_NAME": SECRET,
            "EXIT_MANAGER_MODE": SECRET,
            "SIGNAL_TOP_N": SECRET,
            "EXECUTION_SHADOW_MODE": SECRET,
            "SCAN_LIVE_SORT_KEY": SECRET,
        },
    )
    overrides = root / "research" / "env_overrides"
    overrides.mkdir(parents=True)
    (overrides / "probe.json").write_text(json.dumps({"API_TOKEN": SECRET, "EVENT_RISK_MODE": SECRET}))
    snap = _snap(
        root,
        process_env={"XAI_API_KEY": SECRET, "META_POLICY_MODE": SECRET},
        overlay={"OTHER": SECRET},
        dashboard={"status": SECRET, "scan_at": SECRET, "modes": {"REGIME_V2_MODE": SECRET}},
        runtime_processes=[{"role": SECRET, "pid": SECRET, "env": {"TOKEN": SECRET, "ALLOCATOR_MODE": SECRET}}],
    )
    blob = json.dumps(snap)
    assert SECRET not in blob
    assert SECRET.lower() not in blob
    assert "SCHWAB_ACCOUNT_APP_SECRET" not in blob
    assert _plugin(snap, "EXIT_MANAGER_MODE")["sources"]["dotenv"] == ec.REDACTED
    assert "invalid_value:EXIT_MANAGER_MODE" in _ids(snap)
    assert snap["redaction"]["policy"] == "allowlist"
    assert snap["redaction"]["dotenv_keys_redacted"] == 3
    assert ec.redact_value("UNKNOWN_MODE", "live") == ec.REDACTED
    assert ec.redact_value("REGIME_V2_MODE", "LIVE") == "live"

    assert cli.main(["--skill-dir", str(root), "--json", "--no-db"]) == 0
    assert SECRET not in capsys.readouterr().out


def _make_db(root: Path, running: bool = False) -> Path:
    path = root / "webapp" / "webapp.db"
    path.parent.mkdir()
    con = sqlite3.connect(path)
    con.executescript(
        """
        CREATE TABLE app_state (user_id TEXT, key TEXT, value_json TEXT, updated_at TEXT);
        CREATE TABLE backtest_runs (status TEXT, spec_json TEXT);
        CREATE TABLE users (id TEXT, trading_halted INT, live_execution_enabled INT);
        """
    )
    scan = {"at": "2026-12-28T19:59:36+00:00", "diagnostics": {"regime_v2_mode": "shadow", "x": SECRET}}
    ui = {"profile": "aggressive", "automation_opt_in": False, "updated_at": "2026-05-01T08:47:51+00:00"}
    con.execute("INSERT INTO app_state VALUES ('local','last_scan',?,NULL)", (json.dumps(scan),))
    con.execute("INSERT INTO app_state VALUES ('local','ui_settings',?,NULL)", (json.dumps(ui),))
    con.execute("INSERT INTO users VALUES ('local',0,0)")
    if running:
        spec = {"overrides": {"exit_manager_mode": "off", "quality_gates_mode": None}}
        con.execute("INSERT INTO backtest_runs VALUES ('running',?)", (json.dumps(spec),))
    con.commit()
    con.close()
    return path


def test_database_state_is_read_only_and_flags_stale_presentation(root: Path) -> None:
    db = _make_db(root, running=True)
    before = db.read_bytes()
    env_before = (root / ".env").read_bytes()
    snap = _snap(root)
    assert db.read_bytes() == before
    assert (root / ".env").read_bytes() == env_before
    reg = _plugin(snap, "REGIME_V2_MODE")["registered_plugin_mode"]
    assert reg["mode"] == "shadow" and reg["basis"] == "last_scan_diagnostics"
    assert {"stale_workbench:REGIME_V2_MODE", "saved_profile_not_applied"} <= _ids(snap)
    assert "shared_process_overlay" in snap["verdict"]["release_blockers"]
    assert snap["database"]["backtests"]["running_overrides"][0]["values"] == {"EXIT_MANAGER_MODE": "off"}
    assert SECRET not in json.dumps(snap)


def test_halt_file_removes_capital_influence(root: Path) -> None:
    (root / ".user_trading_halt.json").write_text("not json", encoding="utf-8")
    snap = _snap(root)
    assert snap["capital_authority"]["live_orders_possible"] is False
    assert _plugin(snap, "REGIME_V2_MODE")["execution_authority"]["influences_real_capital"] is False


def test_cli_writes_snapshot_and_refuses_protected_paths(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ec.ALLOWLIST:
        monkeypatch.delenv(key, raising=False)
    out = root / "out" / "effective_config.json"
    assert cli.main(["--skill-dir", str(root), "--out", str(out), "--strict"]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["read_only"] is True
    assert cli.main(["--skill-dir", str(root), "--out", str(root / "signal_edge_ledger.json")]) == 2
    _write_env(root, {"REGIME_V2_MODE": "live", "ALLOCATOR_MODE": "live"})
    assert cli.main(["--skill-dir", str(root), "--strict"]) == 1


def test_dashboard_probe_never_creates_a_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import webapp.local_auth as local_auth

    key_path = tmp_path / "operator_key"
    monkeypatch.setattr(local_auth, "LOCAL_OPERATOR_KEY_PATH", key_path)
    for name in ("WEB_API_KEY", "WEB_LOCAL_OPERATOR_KEY", "ENV", "APP_ENV", "RENDER"):
        monkeypatch.delenv(name, raising=False)
    assert cli.fetch_dashboard_modes(tmp_path) == {"status": "no_operator_key", "modes": {}}
    assert not key_path.exists()
