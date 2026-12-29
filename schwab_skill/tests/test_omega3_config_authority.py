"""Configuration authority: unsigned, authorized, conflict, restart, and redaction."""

from __future__ import annotations

import json
import threading
from pathlib import Path

from core import effective_config as ec
from tests.test_omega2_effective_config import (
    PRIOR,
    _ids,
    _plugin,
    _snap,
    _write_env,
    _write_ledger,
    _write_promotions,
)


def test_authorized_soft_quality_gates_are_not_unsigned(tmp_path: Path) -> None:
    _write_ledger(tmp_path)
    _write_promotions(tmp_path, [*PRIOR, "QUALITY_GATES_MODE=soft"])
    _write_env(tmp_path, {"REGIME_V2_MODE": "live", "QUALITY_GATES_MODE": "soft", "PTS_52W_CAP_MODE": "live"})
    snap = _snap(tmp_path)
    blockers = set(snap["verdict"]["release_blockers"])
    assert "unsigned_live:QUALITY_GATES_MODE" not in blockers
    assert _plugin(snap, "QUALITY_GATES_MODE")["authorization_basis"] == "prior_signed_promotion"


def test_unsigned_operator_overrides_remain_blockers(tmp_path: Path) -> None:
    _write_ledger(tmp_path)
    _write_promotions(tmp_path, [t for t in PRIOR if not t.startswith("PTS_52W")] + ["QUALITY_GATES_MODE=shadow"])
    _write_env(tmp_path, {"REGIME_V2_MODE": "live", "QUALITY_GATES_MODE": "soft", "PTS_52W_CAP_MODE": "live"})
    snap = _snap(tmp_path)
    blockers = set(snap["verdict"]["release_blockers"])
    assert "unsigned_live:QUALITY_GATES_MODE" in blockers
    assert "unsigned_documented_live:PTS_52W_CAP_MODE" in blockers
    quality = _plugin(snap, "QUALITY_GATES_MODE")
    cap = _plugin(snap, "PTS_52W_CAP_MODE")
    assert quality["execution_authority"]["level"] == "scan_selection"
    assert cap["execution_authority"]["level"] == "scan_selection"
    assert quality["execution_authority"]["enforced"] is True
    assert quality["research_only_eligibility"]["research_only"] is True
    assert quality["research_only_eligibility"]["reason"] == "no_live_authorization"
    assert snap["capital_authority"]["live_orders_possible"] in {True, False}


def test_missing_promotion_metadata_fails_closed(tmp_path: Path) -> None:
    _write_ledger(tmp_path)
    _write_env(tmp_path, {"REGIME_V2_MODE": "live", "QUALITY_GATES_MODE": "soft"})
    snap = _snap(tmp_path)
    assert snap["verdict"]["release_blocked"] is True
    assert any(item.startswith("unsigned") or "promotion" in item for item in snap["verdict"]["release_blockers"])


def test_conflicting_process_and_dotenv_overrides_are_reported(tmp_path: Path) -> None:
    _write_ledger(tmp_path)
    _write_promotions(tmp_path, PRIOR)
    _write_env(tmp_path, {"REGIME_V2_MODE": "live", "QUALITY_GATES_MODE": "shadow"})
    snap = _snap(tmp_path, process_env={"QUALITY_GATES_MODE": "soft"})
    assert _plugin(snap, "QUALITY_GATES_MODE")["runtime_effective_mode"] == "soft"
    assert _plugin(snap, "QUALITY_GATES_MODE")["source"] == "process_env"
    assert "process_overrides_dotenv:QUALITY_GATES_MODE" in snap["verdict"]["release_blockers"]


def test_invalid_mode_values_are_flagged(tmp_path: Path) -> None:
    _write_ledger(tmp_path)
    _write_promotions(tmp_path, PRIOR)
    _write_env(tmp_path, {"REGIME_V2_MODE": "live", "QUALITY_GATES_MODE": "maybe"})
    snap = _snap(tmp_path)
    assert "invalid_value:QUALITY_GATES_MODE" in _ids(snap)


def test_process_restart_rereads_dotenv(tmp_path: Path) -> None:
    _write_ledger(tmp_path)
    _write_promotions(tmp_path, PRIOR)
    _write_env(tmp_path, {"REGIME_V2_MODE": "live", "QUALITY_GATES_MODE": "shadow"})
    first = _snap(tmp_path)
    assert _plugin(first, "QUALITY_GATES_MODE")["runtime_effective_mode"] == "shadow"
    _write_env(tmp_path, {"REGIME_V2_MODE": "live", "QUALITY_GATES_MODE": "soft"})
    second = _snap(tmp_path)
    assert _plugin(second, "QUALITY_GATES_MODE")["runtime_effective_mode"] == "soft"
    assert "unsigned_live:QUALITY_GATES_MODE" in second["verdict"]["release_blockers"]


def test_concurrent_inspects_are_read_only(tmp_path: Path) -> None:
    _write_ledger(tmp_path)
    _write_promotions(tmp_path, PRIOR)
    _write_env(tmp_path, {"REGIME_V2_MODE": "live"})
    before = (tmp_path / ".env").read_bytes()
    results: list[dict] = []

    def _run() -> None:
        results.append(_snap(tmp_path))

    threads = [threading.Thread(target=_run) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(5)
        assert thread.is_alive() is False
    assert len(results) == 4
    assert all(row["read_only"] is True for row in results)
    assert (tmp_path / ".env").read_bytes() == before


def test_preview_then_dotenv_change_is_visible_on_reinspect(tmp_path: Path) -> None:
    _write_ledger(tmp_path)
    _write_promotions(tmp_path, PRIOR)
    _write_env(tmp_path, {"REGIME_V2_MODE": "live", "EXIT_MANAGER_MODE": "live"})
    preview = _snap(tmp_path, overlay={"EXIT_MANAGER_MODE": "off"})
    assert _plugin(preview, "EXIT_MANAGER_MODE")["source"] == "runtime_overlay"
    _write_env(tmp_path, {"REGIME_V2_MODE": "live", "EXIT_MANAGER_MODE": "shadow"})
    approval = _snap(tmp_path)
    assert _plugin(approval, "EXIT_MANAGER_MODE")["runtime_effective_mode"] == "shadow"
    assert _plugin(approval, "EXIT_MANAGER_MODE")["source"] == "dotenv"


def test_inspector_does_not_emit_secret_values(tmp_path: Path) -> None:
    secret = "sk-live-OMEGA3-SECRET"
    _write_ledger(tmp_path)
    _write_promotions(tmp_path, PRIOR)
    _write_env(
        tmp_path,
        {
            "REGIME_V2_MODE": "live",
            "SCHWAB_ACCOUNT_APP_SECRET": secret,
            "QUALITY_GATES_MODE": "soft",
        },
    )
    snap = _snap(tmp_path, process_env={"XAI_API_KEY": secret})
    blob = json.dumps(snap)
    assert secret not in blob
    assert "SCHWAB_ACCOUNT_APP_SECRET" not in blob
    assert ec.redact_value("XAI_API_KEY", secret) == ec.REDACTED
