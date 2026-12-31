"""Offline CIO evidence-readiness route integration. Direct routes, no HTTPX."""

from __future__ import annotations

import importlib.util
import inspect
import json
import shutil
import socket
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_DIR.parent
OPERATOR = SKILL_DIR / "webapp" / "routes" / "research_desk.py"
TENANT = SKILL_DIR / "webapp" / "routes" / "tenant_research_desk.py"
LOCKED_DIR = Path(r"D:\TradingBot_alpha_sector_total_return_20261229")
ORDER_ONLY_DATES = (
    "2024-06-30",
    "2026-05-31",
    "2026-06-30",
    "2026-07-31",
    "2026-11-30",
)
EXISTING_SIX_ROUTES = (
    "/api/research-desk/driver-studies",
    "/api/research-desk/industry-study",
    "/api/research-desk/foundations",
    "/api/research-desk/source-coverage",
    "/api/research-desk/market-terrain",
    "/api/research-desk/valuation-prefill",
)
NEW_ROUTES = (
    "/api/research-desk/industry-total-return-evidence",
    "/api/research-desk/data-repair-readiness",
    "/api/research-desk/prospective-readiness-audit",
)
FORBIDDEN_AUDIT_KEYS = (
    "estimate_eps",
    "estimate_revenue",
    "actual_eps",
    "consensus_eps",
    "calendar_row",
    "tickers",
    "cik_list",
    "ciks",
)


class _BlockedDotenv:
    def __getattr__(self, name: str) -> Any:
        raise RuntimeError(f"dotenv blocked: {name}")

    def load_dotenv(self, *_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("dotenv blocked")


def _block_network(*_args: Any, **_kwargs: Any) -> Any:
    raise RuntimeError("network blocked in offline CIO evidence integration test")




def _user() -> Any:
    return SimpleNamespace(id="tenant-a", email="tenant-a@example.test", auth_provider="supabase")


def _independent_change_counts() -> dict[str, Any]:
    price = json.loads((LOCKED_DIR / "study_price_only.json").read_text(encoding="utf-8"))
    cash = json.loads((LOCKED_DIR / "study_cash_reinvested.json").read_text(encoding="utf-8"))
    ordered = 0
    membership = 0
    order_only: list[str] = []
    for left, right in zip(price["months"], cash["months"], strict=True):
        list_changed = (left["longs"], left["shorts"]) != (right["longs"], right["shorts"])
        membership_changed = (set(left["longs"]), set(left["shorts"])) != (
            set(right["longs"]),
            set(right["shorts"]),
        )
        weight_changed = left["weights"] != right["weights"]
        if list_changed:
            ordered += 1
        if membership_changed or weight_changed:
            membership += 1
        if list_changed and not membership_changed and not weight_changed:
            order_only.append(left["holding_date"])
    return {
        "ordered": ordered,
        "membership": membership,
        "order_only": tuple(order_only),
    }


def _copy_locked(tmp_path: Path) -> Path:
    if not LOCKED_DIR.is_dir():
        pytest.skip("locked total-return artifact dir is absent")
    from core.industry_total_return_evidence import ALLOWLIST_FILES

    dest = tmp_path / "locked_copy"
    dest.mkdir()
    for name in ALLOWLIST_FILES:
        shutil.copy2(LOCKED_DIR / name, dest / name)
    return dest


def _assert_envelope(payload: dict[str, Any], *, audience: str, authorized: bool, authorization: str) -> None:
    assert payload["audience"] == audience
    assert payload["authorized"] is authorized
    assert payload["authorization"] == authorization
    assert payload["research_only"] is True
    assert payload["read_only"] is True
    assert payload["promotion"] is False
    assert payload["alpha_claim"] is False
    assert payload["profitability_claim"] is False
    assert payload.get("status") not in (None, "")


def _assert_no_secret_paths(blob: str) -> None:
    assert str(REPO_ROOT) not in blob
    assert str(SKILL_DIR) not in blob
    assert "D:\\TradingBot" not in blob
    assert "D:/TradingBot" not in blob
    assert ".env" not in blob
    assert "FINNHUB_API_KEY" not in blob
    assert "SCHWAB_APP_KEY" not in blob



@pytest.fixture(autouse=True)
def _isolate_network_and_dotenv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket.socket, "connect", _block_network)
    monkeypatch.setattr(socket, "create_connection", _block_network)
    monkeypatch.setitem(sys.modules, "dotenv", _BlockedDotenv())

def test_existing_six_routes_remain_registered() -> None:
    operator = OPERATOR.read_text(encoding="utf-8")
    tenant = TENANT.read_text(encoding="utf-8")
    for route in EXISTING_SIX_ROUTES:
        assert f'@router.get("{route}"' in operator
        assert f'@router.get("{route}"' in tenant
    for route in NEW_ROUTES:
        assert f'@router.get("{route}"' in operator
        assert f'@router.get("{route}"' in tenant
    assert "def research_driver_studies(" in operator
    assert "def research_industry_study(" in operator
    assert "def research_foundations(" in operator
    assert "def research_source_coverage(" in operator
    assert "def research_market_terrain(" in operator
    assert "def research_valuation_prefill(" in operator


def test_operator_routes_are_authenticated_and_path_closed() -> None:
    from webapp.routes import research_desk as operator

    source = OPERATOR.read_text(encoding="utf-8")
    assert "dependencies=[Depends(_require_api_key_if_set)]" in source
    for fn_name in (
        "research_industry_total_return_evidence",
        "research_data_repair_readiness",
        "research_prospective_readiness_audit",
    ):
        fn = getattr(operator, fn_name)
        params = inspect.signature(fn).parameters
        assert "path" not in params
        assert "dir" not in params
        assert "file" not in params
        assert "evidence_scope" not in params
        block = source.split(f"def {fn_name}")[1].split("@router.")[0]
        assert "Query(" not in block
        assert "path:" not in block


def test_operator_industry_total_return_matches_direct_loader_and_recount() -> None:
    if not ((REPO_ROOT / "data" / "eodhd" / "compact").is_dir() and (REPO_ROOT / "data" / "cio_evidence" / "industry_tr").is_dir()):
        pytest.skip('local untracked CIO evidence dirs not present in CI')
    from core.industry_total_return_evidence import load_industry_total_return_evidence
    from webapp.routes import research_desk as operator

    derived = _independent_change_counts()
    assert derived["ordered"] == 34
    assert derived["membership"] == 29
    assert derived["order_only"] == ORDER_ONLY_DATES
    out = operator.research_industry_total_return_evidence()
    assert out.ok is True
    payload = out.data or {}
    dumped = json.dumps(payload)
    direct = load_industry_total_return_evidence(audience="operator")
    _assert_envelope(payload, audience="operator", authorized=True, authorization="operator")
    assert payload["schema_id"] == "industry_total_return_evidence_v1"
    assert payload["status"] == "diagnostic_not_qualified_no_promotion"
    assert payload["qualification"] is False
    assert payload["ok"] is True
    matched = payload["matched"]
    assert matched["ordered_book_list_changes"] == 34
    assert matched["changed_books"] == 34
    assert matched["membership_or_weight_changes"] == 29
    assert tuple(matched["order_only_holding_dates"]) == ORDER_ONLY_DATES
    assert matched["n_months"] == 88
    assert matched["price_only"]["cagr_net"] == direct["matched"]["price_only"]["cagr_net"]
    assert matched["cash_reinvested"]["cagr_net"] == direct["matched"]["cash_reinvested"]["cagr_net"]
    assert payload["receipts"]["manifest_sha256"] == direct["receipts"]["manifest_sha256"]
    _assert_no_secret_paths(dumped)
    assert str(LOCKED_DIR) not in dumped


def test_operator_industry_total_return_tamper_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import research_desk as operator

    copy_dir = _copy_locked(tmp_path)
    target = copy_dir / "study_price_only.json"
    blob = bytearray(target.read_bytes())
    blob[-2] = blob[-2] ^ 0x01
    target.write_bytes(bytes(blob))
    monkeypatch.setattr("core.industry_total_return_evidence.LOCKED_ARTIFACT_DIR", copy_dir)
    out = operator.research_industry_total_return_evidence()
    assert out.ok is True
    payload = out.data or {}
    assert payload["ok"] is False
    assert payload["status"] == "invalid"
    assert payload["reason"] == "sha256_mismatch:study_price_only.json"
    assert payload["matched"] is None
    assert payload["promotion"] is False
    assert payload["alpha_claim"] is False
    assert payload["qualification"] is False


def test_operator_industry_total_return_missing_artifact_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from webapp.routes import research_desk as operator

    missing = tmp_path / "missing_locked"
    monkeypatch.setattr("core.industry_total_return_evidence.LOCKED_ARTIFACT_DIR", missing)
    out = operator.research_industry_total_return_evidence()
    assert out.ok is True
    payload = out.data or {}
    assert payload["ok"] is False
    assert payload["status"] in {"invalid", "unavailable"}
    assert payload["matched"] is None
    assert payload["alpha_claim"] is False


def test_tenant_industry_total_return_fail_closed_without_operator_disk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webapp.routes import tenant_research_desk as tenant

    monkeypatch.setattr(
        "core.industry_total_return_evidence.LOCKED_ARTIFACT_DIR",
        Path(r"D:\TradingBot_missing_locked_artifact"),
    )
    out = tenant.tenant_research_industry_total_return_evidence(user=cast(Any, _user()))
    assert out.ok is True
    payload = out.data or {}
    blob = json.dumps(payload)
    _assert_envelope(payload, audience="tenant", authorized=False, authorization="not_authorized")
    assert payload["status"] == "rejected"
    assert payload["reason"] == "tenant_access_denied"
    assert payload["matched"] is None
    assert payload["receipts"] is None
    assert payload["coverage_notes"] is None
    _assert_no_secret_paths(blob)
    assert str(LOCKED_DIR) not in blob


def test_operator_data_repair_scope_is_fixed_allowlist() -> None:
    if not ((REPO_ROOT / "data" / "eodhd" / "compact").is_dir() and (REPO_ROOT / "data" / "cio_evidence" / "industry_tr").is_dir()):
        pytest.skip('local untracked CIO evidence dirs not present in CI')
    from core.research_data_repair_readiness import ALLOWED_SCOPE_KEYS
    from webapp.routes import research_desk as operator

    scope = operator.operator_data_repair_evidence_scope()
    assert set(scope) == set(ALLOWED_SCOPE_KEYS)
    compact = Path(scope["compact_dir"]).resolve()
    compact.relative_to(REPO_ROOT.resolve())
    assert compact == (REPO_ROOT / "data" / "eodhd" / "compact").resolve()
    assert Path(scope["membership_dir"]).name == "membership_repair_candidates"
    assert Path(scope["quarantine_dir"]).name == "data_integrity_quarantine"
    source = OPERATOR.read_text(encoding="utf-8")
    route = source.split("def research_data_repair_readiness")[1].split("@router.")[0]
    assert "Query(" not in route
    assert "evidence_scope=" in route
    assert "operator_data_repair_evidence_scope()" in route


def test_operator_data_repair_readiness_verifies_hashes_and_stays_unqualified() -> None:
    if not ((REPO_ROOT / "data" / "eodhd" / "compact").is_dir() and (REPO_ROOT / "data" / "cio_evidence" / "industry_tr").is_dir()):
        pytest.skip('local untracked CIO evidence dirs not present in CI')
    from core.research_data_repair_readiness import (
        build_research_data_repair_readiness,
        compact_research_data_repair_diagnostic,
    )
    from webapp.routes import research_desk as operator

    out = operator.research_data_repair_readiness()
    assert out.ok is True
    payload = out.data or {}
    dumped = json.dumps(payload)
    scope = operator.operator_data_repair_evidence_scope()
    direct = build_research_data_repair_readiness(
        evidence_scope=scope,
        audience="operator",
        as_of=payload["as_of"],
    )
    compact = compact_research_data_repair_diagnostic(direct)
    _assert_envelope(payload, audience="operator", authorized=True, authorization="operator")
    assert payload["schema_id"] == "research_data_repair_readiness_v1"
    assert payload["status"] in {"NOT_QUALIFIED", "BLOCKED_NOT_QUALIFIED"}
    assert payload["qualification"] == "NOT_CERTIFIED"
    assert payload["can_promote"] is False
    assert payload["hash_checks"]["passed"] == 33
    assert payload["hash_checks"]["failed"] == 0
    assert payload["hash_checks"]["missing"] == 0
    assert payload["hash_checks"]["hashed"] == 33
    assert payload["hash_checks"]["verified"] == 33
    assert payload["hash_mismatches"] == []
    assert payload["measured"]["candidate_v2_rows"] == compact["measured"]["candidate_v2_rows"]
    assert payload["measured"]["frozen_blank_start"] == 1087
    assert payload["measured"]["candidate_v2_blank_start"] == 1086
    assert "secondary_unverified_anchors" not in payload["measured"]
    assert "candidate_v2_duplicates_2015_01_02" not in payload["measured"]
    assert "reuse_inventory_tickers" not in payload["measured"]
    assert "COHR" not in dumped
    _assert_no_secret_paths(dumped)


def test_operator_data_repair_tamper_and_missing_scope_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if not ((REPO_ROOT / "data" / "eodhd" / "compact").is_dir() and (REPO_ROOT / "data" / "cio_evidence" / "industry_tr").is_dir()):
        pytest.skip('local untracked CIO evidence dirs not present in CI')
    from webapp.routes import research_desk as operator

    real = operator.operator_data_repair_evidence_scope()
    tamper_root = tmp_path / "quarantine"
    shutil.copytree(real["quarantine_dir"], tamper_root)
    gate = tamper_root / "DATA_GATE.json"
    gate.write_text("{not-json", encoding="utf-8")
    tampered = dict(real)
    tampered["quarantine_dir"] = str(tamper_root)
    monkeypatch.setattr(operator, "operator_data_repair_evidence_scope", lambda: tampered)
    noncanonical_out = operator.research_data_repair_readiness()
    assert noncanonical_out.ok is True
    noncanonical_payload = noncanonical_out.data or {}
    assert noncanonical_payload["can_promote"] is False
    assert noncanonical_payload["qualification"] == "NOT_CERTIFIED"
    assert noncanonical_payload["status"] == "FAIL_CLOSED"
    assert noncanonical_payload["reason"] == "scope_not_canonical"
    assert noncanonical_payload["measured"] == {}
    assert noncanonical_payload["hash_checks"]["failed"] == 0

    from core.research_data_repair_readiness import canonical_evidence_roots

    real_roots = canonical_evidence_roots()

    def _canonical_with_tamper() -> dict[str, Path]:
        roots = dict(real_roots)
        roots["quarantine_dir"] = tamper_root
        return roots

    monkeypatch.setattr(
        "core.research_data_repair_readiness.canonical_evidence_roots",
        _canonical_with_tamper,
    )
    tamper_out = operator.research_data_repair_readiness()
    assert tamper_out.ok is True
    tamper_payload = tamper_out.data or {}
    assert tamper_payload["can_promote"] is False
    assert tamper_payload["qualification"] == "NOT_CERTIFIED"
    assert tamper_payload["hash_checks"]["failed"] >= 1
    assert tamper_payload["status"] in {"FAIL_CLOSED", "NOT_QUALIFIED", "BLOCKED_NOT_QUALIFIED", "invalid"}
    measured = tamper_payload.get("measured") or {}
    assert all(value is None for value in measured.values())
    assert "COHR" not in json.dumps(tamper_payload)

    monkeypatch.setattr(operator, "operator_data_repair_evidence_scope", lambda: {})
    missing_out = operator.research_data_repair_readiness()
    assert missing_out.ok is True
    missing_payload = missing_out.data or {}
    _assert_envelope(missing_payload, audience="operator", authorized=False, authorization="not_authorized")
    assert missing_payload["status"] == "FAIL_CLOSED"
    assert missing_payload["reason"] == "missing_evidence_scope"
    assert missing_payload["measured"] == {}
    assert missing_payload["can_promote"] is False


def test_operator_data_repair_rejects_unknown_scope_key(monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import research_desk as operator

    real = operator.operator_data_repair_evidence_scope()
    bad = dict(real)
    bad["not_allowed"] = str(REPO_ROOT)
    monkeypatch.setattr(operator, "operator_data_repair_evidence_scope", lambda: bad)
    out = operator.research_data_repair_readiness()
    assert out.ok is True
    payload = out.data or {}
    assert payload["status"] == "FAIL_CLOSED"
    assert payload["reason"] == "unknown_scope_key"
    assert payload["can_promote"] is False
    assert payload["measured"] == {}


def test_tenant_data_repair_fail_closed_without_operator_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import tenant_research_desk as tenant

    def _boom() -> dict[str, str]:
        raise AssertionError("tenant must not inject operator evidence scope")

    monkeypatch.setattr("webapp.routes.research_desk.operator_data_repair_evidence_scope", _boom)
    out = tenant.tenant_research_data_repair_readiness(user=cast(Any, _user()))
    assert out.ok is True
    payload = out.data or {}
    blob = json.dumps(payload)
    _assert_envelope(payload, audience="tenant", authorized=False, authorization="not_authorized")
    assert payload["status"] == "FAIL_CLOSED"
    assert payload["reason"] == "tenant_fail_closed"
    assert payload["measured"] == {}
    assert payload["can_promote"] is False
    assert payload["qualification"] == "NOT_CERTIFIED"
    _assert_no_secret_paths(blob)
    assert "membership_repair_candidates" not in blob
    assert "compact_dir" not in blob


FIXTURE_SNAPSHOT_COUNT = 3


def _fixture_prospective_skill(root: Path) -> Path:
    """Copy the locked protocol inputs and store a ledger with a known snapshot count."""
    skill = root / "fixture_skill"
    prospective = skill / "research" / "out" / "prospective"
    prospective.mkdir(parents=True)
    for rel in (
        "research/edge_preregistration_cycle4.json",
        "research/edge_amendment_e1_m1_prospective.json",
        "research/edge_prospective_capture.py",
        "research/edge_prospective_ledger.py",
        "research/edge_prospective_protocol.py",
        "research/edge_cycle4_expectations.py",
        "research/out/prospective/operator_authorization.json",
        "research/out/prospective/last_capture_run.json",
    ):
        src = SKILL_DIR / rel
        if src.is_file():
            (skill / rel).write_bytes(src.read_bytes())
    ledger = SKILL_DIR / "research" / "out" / "prospective" / "evidence_ledger.json"
    payload = json.loads(ledger.read_text(encoding="utf-8")) if ledger.is_file() else {}
    snapshots = list(payload.get("consensus_snapshots") or [])[:FIXTURE_SNAPSHOT_COUNT]
    while len(snapshots) < FIXTURE_SNAPSHOT_COUNT:
        snapshots.append({"ticker": f"FIX{len(snapshots)}", "fixture": True})
    payload["consensus_snapshots"] = snapshots
    payload["events"] = []
    payload.setdefault("real_events_stored", 0)
    (prospective / "evidence_ledger.json").write_text(json.dumps(payload), encoding="utf-8")
    return skill


def test_operator_prospective_readiness_audit_matches_direct_compact_counts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    if not (importlib.util.find_spec("research.edge_prospective_readiness_audit") is not None):
        pytest.skip("published edge_prospective_readiness_audit module is missing")
    from research.edge_prospective_readiness_audit import audit_prospective_readiness
    from webapp.routes import research_desk as operator

    fixture_skill = _fixture_prospective_skill(tmp_path)
    compact_dir = tmp_path / "compact"
    compact_dir.mkdir()
    monkeypatch.setattr(operator, "SKILL_DIR", fixture_skill)
    monkeypatch.setattr(operator, "operator_market_terrain_scope", lambda: {"compact_dir": str(compact_dir)})
    # The route only accepts a compact dir inside the repo; the fixture dir is outside it.
    monkeypatch.setattr(operator, "_path_inside", lambda path, root: True)
    out = operator.research_prospective_readiness_audit()
    assert out.ok is True
    payload = out.data or {}
    dumped = json.dumps(payload)
    direct = audit_prospective_readiness(skill_dir=fixture_skill, compact_dir=compact_dir)
    _assert_envelope(payload, audience="operator", authorized=True, authorization="operator")
    assert payload["schema_id"] == "edge_prospective_readiness_audit_v1"
    assert payload["status"] == "UNMEASURED"
    assert payload["e1_status"] == "UNMEASURED"
    assert payload["m1_status"] == "UNMEASURED"
    assert payload["n_consensus_snapshots"] == FIXTURE_SNAPSHOT_COUNT
    assert payload["n_legacy_snapshots"] == FIXTURE_SNAPSHOT_COUNT
    assert payload["n_receipt_verified_snapshots"] == direct["n_receipt_verified_snapshots"]
    assert payload["n_verified_snapshots"] == 0
    assert payload["legacy_unverified"] is True
    assert payload["n_events"] == 0
    assert payload["real_events_stored"] == 0
    assert payload["n_event_observations"] is None
    assert payload["n_consensus_snapshots"] == direct["n_consensus_snapshots"]
    assert payload["n_receipt_verified_snapshots"] == direct["n_receipt_verified_snapshots"]
    assert payload["n_events"] == direct["n_events"]
    assert payload["promotion"] is False
    for key in FORBIDDEN_AUDIT_KEYS:
        assert key not in dumped
    assert "n_estimate_null" not in dumped
    assert "n_estimate_zero" not in dumped
    assert "n_strong_cik" not in dumped
    assert "missing_cik_how" not in dumped
    _assert_no_secret_paths(dumped)
    assert "estimate" not in dumped.lower()


def test_operator_prospective_readiness_audit_missing_compact_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if not (importlib.util.find_spec("research.edge_prospective_readiness_audit") is not None):
        pytest.skip("published edge_prospective_readiness_audit module is missing")
    from webapp.routes import research_desk as operator

    monkeypatch.setattr(operator, "operator_market_terrain_scope", lambda: {})
    out = operator.research_prospective_readiness_audit()
    assert out.ok is True
    payload = out.data or {}
    _assert_envelope(payload, audience="operator", authorized=False, authorization="not_authorized")
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "compact_dir_unverified"
    assert payload["n_consensus_snapshots"] is None
    assert payload["n_events"] is None


def test_tenant_prospective_readiness_fail_closed_without_audit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if not (importlib.util.find_spec("research.edge_prospective_readiness_audit") is not None):
        pytest.skip("published edge_prospective_readiness_audit module is missing")
    from webapp.routes import tenant_research_desk as tenant

    def _boom(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise AssertionError("tenant must not run the operator prospective audit")

    monkeypatch.setattr("research.edge_prospective_readiness_audit.audit_prospective_readiness", _boom)
    out = tenant.tenant_research_prospective_readiness_audit(user=cast(Any, _user()))
    assert out.ok is True
    payload = out.data or {}
    blob = json.dumps(payload)
    _assert_envelope(payload, audience="tenant", authorized=False, authorization="not_authorized")
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_access_denied"
    assert payload["n_consensus_snapshots"] is None
    assert payload["n_receipt_verified_snapshots"] is None
    assert payload["n_events"] is None
    assert payload["n_event_observations"] is None
    assert payload["source_receipts"] == []
    _assert_no_secret_paths(blob)
    for key in FORBIDDEN_AUDIT_KEYS:
        assert key not in blob


def test_owned_route_sources_stay_offline_and_do_not_import_live_main() -> None:
    operator = OPERATOR.read_text(encoding="utf-8")
    tenant = TENANT.read_text(encoding="utf-8")
    new_operator = operator.split("def research_industry_total_return_evidence")[0]
    added_operator = operator.split("_FILE_ATTRIBUTE_REPARSE_POINT", 1)[1]
    added_tenant = tenant.split("_TENANT_CIO_GAP_REASON", 1)[1]
    for blob in (operator, tenant):
        assert "load_dotenv" not in blob
    for blob in (added_operator, added_tenant):
        assert "DualSchwabAuth" not in blob
        assert "requests." not in blob
        assert "webapp.main" not in blob
        assert "from webapp import main" not in blob
        assert "127.0.0.1:8182" not in blob
        assert "127.0.0.1:8183" not in blob
        assert "place_order" not in blob
    assert 'load_industry_total_return_evidence(audience="operator")' in added_operator
    assert 'audience="operator"' in added_operator
    assert 'audience="tenant"' in added_tenant
    assert "audit_prospective_readiness" not in added_tenant
    assert "operator_data_repair_evidence_scope" not in added_tenant
    assert '@router.get("/api/research-desk/driver-studies"' in new_operator
