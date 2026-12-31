"""Offline benchmark-qualification route integration. Isolated TestClient, no main imports."""

from __future__ import annotations

import inspect
import json
import shutil
import socket
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_DIR.parent
OPERATOR = SKILL_DIR / "webapp" / "routes" / "research_desk.py"
TENANT = SKILL_DIR / "webapp" / "routes" / "tenant_research_desk.py"
QUARANTINE_ROOT = Path(r"D:\TradingBot_alpha_benchmark_independent_20261229")
AS_OF = "2026-12-29"
ROUTE = "/api/research-desk/benchmark-qualification-evidence"
NAV_CASH_PCT = 338.0967122654897
MARKET_CASH_PCT = 338.1212747509369
EXISTING_ROUTES = (
    "/api/research-desk/driver-studies",
    "/api/research-desk/cached-screener",
    "/api/research-desk/company-operating-history",
    "/api/research-desk/relationship-study",
    "/api/research-desk/tail-risk-evidence",
    "/api/research-desk/screener",
)


class _BlockedDotenv:
    def __getattr__(self, name: str) -> Any:
        raise RuntimeError(f"dotenv blocked: {name}")

    def load_dotenv(self, *_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("dotenv blocked")


_ORIG_CREATE_CONNECTION = socket.create_connection
_ORIG_CONNECT = socket.socket.connect


def _is_loopback(address: Any) -> bool:
    host = ""
    if isinstance(address, tuple) and address:
        host = str(address[0])
    elif isinstance(address, str):
        host = address
    return host in {"127.0.0.1", "::1", "localhost"}


def _guarded_create_connection(address: Any, *args: Any, **kwargs: Any) -> Any:
    if _is_loopback(address):
        return _ORIG_CREATE_CONNECTION(address, *args, **kwargs)
    raise RuntimeError("network blocked in offline benchmark-qualification integration test")


def _guarded_connect(self: socket.socket, address: Any) -> Any:
    if _is_loopback(address):
        return _ORIG_CONNECT(self, address)
    raise RuntimeError("network blocked in offline benchmark-qualification integration test")




def _user() -> Any:
    return SimpleNamespace(id="tenant-a", email="tenant-a@example.test", auth_provider="supabase")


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
    assert "TradingBot_alpha" not in blob
    assert ".env" not in blob
    assert "FINNHUB_API_KEY" not in blob
    assert "SCHWAB_APP_KEY" not in blob


def _assert_closed_unmeasured(payload: dict[str, Any]) -> None:
    assert payload["same_window_returns"] is None
    assert payload["lean_strict"] is None
    assert payload["qualification"] is False
    assert payload["nav_economic_corroboration"]["measured"] is False
    dumped = json.dumps(payload)
    assert "338.0967" not in dumped
    assert "1442/1443" not in dumped
    assert '"verified": 0' not in dumped


def _install_socket_guard() -> None:
    # The autouse _isolate_network_and_dotenv fixture installs the same guard
    # through monkeypatch, which restores it. Assigning here leaked the guard
    # into later tests whenever a test called monkeypatch.undo() first.
    return


def _operator_client(*, authenticated: bool) -> TestClient:
    _install_socket_guard()
    from webapp.routes import research_desk as operator

    app = FastAPI()
    app.include_router(operator.router)
    if authenticated:
        app.dependency_overrides[operator._require_api_key_if_set] = lambda: {"actor": "operator-test"}
    return TestClient(app)


def _tenant_client(*, authenticated: bool) -> TestClient:
    _install_socket_guard()
    from webapp.routes import tenant_research_desk as tenant
    from webapp.security import get_current_user

    app = FastAPI()
    app.include_router(tenant.router)
    if authenticated:
        app.dependency_overrides[get_current_user] = _user
    else:

        def _deny() -> Any:
            raise HTTPException(status_code=401, detail="Missing authentication.")

        app.dependency_overrides[get_current_user] = _deny
    return TestClient(app)



@pytest.fixture(autouse=True)
def _isolate_network_and_dotenv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket.socket, "connect", _guarded_connect)
    monkeypatch.setattr(socket, "create_connection", _guarded_connect)
    monkeypatch.setitem(sys.modules, "dotenv", _BlockedDotenv())

def test_existing_routes_remain_registered_and_new_route_is_exact() -> None:
    operator = OPERATOR.read_text(encoding="utf-8")
    tenant = TENANT.read_text(encoding="utf-8")
    for route in EXISTING_ROUTES:
        assert f'@router.get("{route}"' in operator
        assert f'@router.get("{route}"' in tenant
    assert f'@router.get("{ROUTE}"' in operator
    assert f'@router.get("{ROUTE}"' in tenant
    assert "def research_benchmark_qualification_evidence(" in operator
    assert "def tenant_research_benchmark_qualification_evidence(" in tenant


def test_operator_route_is_authenticated_query_bounded_and_read_only() -> None:
    from webapp.routes import research_desk as operator

    source = OPERATOR.read_text(encoding="utf-8")
    params = inspect.signature(operator.research_benchmark_qualification_evidence).parameters
    assert set(params) == {"request", "as_of"}
    for name in ("path", "dir", "file", "scope", "fixture_mode", "benchmark_independent_dir", "profile"):
        assert name not in params
    block = source.split("def research_benchmark_qualification_evidence")[1]
    assert "build_research_benchmark_qualification_evidence" in block
    assert "operator_benchmark_qualification_scope()" in block
    assert "fixture_mode=False" in block
    assert "fixture_mode=True" not in block
    assert block.index("_BENCHMARK_QUAL_AS_OF") < block.index("operator_benchmark_qualification_scope()")


def test_operator_scope_is_fixed_quarantine_root() -> None:
    if not ((REPO_ROOT / "data" / "cio_evidence" / "benchmark_qual").is_dir()):
        pytest.skip('local untracked benchmark_qual quarantine not present in CI')
    from core.research_benchmark_qualification_evidence import CANONICAL_ROOT
    from webapp.routes import research_desk as operator

    scope = operator.operator_benchmark_qualification_scope()
    assert set(scope) == {"benchmark_independent_dir"}
    assert Path(scope["benchmark_independent_dir"]).resolve() == QUARANTINE_ROOT.resolve()
    assert Path(scope["benchmark_independent_dir"]).resolve() == Path(str(CANONICAL_ROOT)).resolve()


@pytest.mark.skipif(not QUARANTINE_ROOT.is_dir(), reason="independent benchmark quarantine is absent")
def test_operator_testclient_returns_blocked_measured_evidence() -> None:
    if not ((REPO_ROOT / "data" / "cio_evidence" / "benchmark_qual").is_dir()):
        pytest.skip('local untracked benchmark_qual quarantine not present in CI')
    client = _operator_client(authenticated=True)
    missing = client.get(ROUTE)
    assert missing.status_code == 422

    response = client.get(ROUTE, params={"as_of": AS_OF})
    assert response.status_code == 200
    payload = response.json()["data"]
    dumped = json.dumps(payload)
    _assert_envelope(payload, audience="operator", authorized=True, authorization="operator")
    assert payload["schema_id"] == "research_benchmark_qualification_evidence_v1"
    assert payload["as_of"] == AS_OF
    assert payload["status"] == "BLOCKED_NOT_QUALIFIED"
    assert payload["reason"] == "independent_daily_market_history_missing"
    assert payload["qualification"] is False
    assert payload["certification"] is False
    assert payload["tolerance_waived"] is False
    assert payload["promotion"] is False
    assert payload["alpha_claim"] is False
    assert payload["hash_checks"]["verified"] == 18
    assert payload["hash_checks"]["expected"] == 18
    assert payload["nav_economic_corroboration"]["coverage_label"] == "1442/1443"
    assert payload["nav_economic_corroboration"]["distinct_from_market"] is True
    assert payload["nav_economic_corroboration"]["qualifies_daily_market"] is False
    assert payload["daily_market_qualification"]["qualified"] is False
    assert payload["daily_market_qualification"]["confirmed_closes"] == 3
    assert payload["daily_market_qualification"]["missing_sessions"] == 1440
    returns = payload["same_window_returns"]
    assert returns["base_close_date"] == "2015-01-02"
    assert returns["first_return_date"] == "2015-01-05"
    assert returns["end"] == "2026-12-28"
    assert returns["price_vs_cash_separated"] is True
    assert returns["nav_cash_reinvested_growth_pct"] == NAV_CASH_PCT
    assert returns["market_cash_reinvested_growth_pct"] == MARKET_CASH_PCT
    assert payload["lean_strict"]["matched_distribution_events"] == 25
    assert payload["lean_strict"]["strict_failures"] == 12
    assert payload["lean_strict"]["waived"] is False
    assert payload["lean_strict"]["failures_source"] == "reviewed_manifest"
    assert payload["lean_strict"]["freshly_recomputed_from_raw"] is False
    fred = payload["source_clocks"]["fred_sp500_price"]
    assert fred["status"] == "FAILED_NO_BYTES"
    assert fred["retrieved_at_utc"] is None
    assert fred["sha256"] is None
    assert fred["successful_receipt"] is False
    assert payload["official_urls"]["navhist"].startswith("https://www.ssga.com/")
    _assert_no_secret_paths(dumped)


@pytest.mark.raw_auth
def test_operator_testclient_rejects_missing_credentials() -> None:
    denied = _operator_client(authenticated=False).get(ROUTE, params={"as_of": AS_OF})
    assert denied.status_code in {401, 403, 503}
    assert "338.0967122654897" not in denied.text


def test_operator_invalid_params_fail_closed_before_filesystem(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    from webapp.routes import research_desk as operator

    probes: list[str] = []

    def _boom_scope() -> dict[str, str]:
        probes.append("scope")
        raise AssertionError("invalid cutoff must not touch quarantine scope")

    monkeypatch.setattr(operator, "operator_benchmark_qualification_scope", _boom_scope)
    original_os_lstat = os.lstat

    def _guard_os_lstat(path: Any, *args: Any, **kwargs: Any) -> Any:
        text = str(path).replace("\\", "/").lower()
        if "tradingbot_alpha_benchmark_independent_20261229" in text:
            probes.append(text)
            raise AssertionError("invalid cutoff must not lstat quarantine sources")
        return original_os_lstat(path, *args, **kwargs)

    monkeypatch.setattr(os, "lstat", _guard_os_lstat)
    client = _operator_client(authenticated=True)

    bad = client.get(ROUTE, params={"as_of": "2026-12-29T00:00:00"})
    bad_payload = bad.json()["data"]
    assert bad_payload["status"] == "invalid"
    assert bad_payload["reason"] == "invalid_as_of"
    assert bad_payload["as_of"] is None
    _assert_closed_unmeasured(bad_payload)
    assert "2026-12-29T00:00:00" not in json.dumps(bad_payload)

    wrong = client.get(ROUTE, params={"as_of": "2026-12-28"})
    wrong_payload = wrong.json()["data"]
    assert wrong_payload["status"] == "invalid"
    assert wrong_payload["reason"] == "as_of_must_be_fixed_cutoff"
    _assert_closed_unmeasured(wrong_payload)

    extra = client.get(ROUTE, params={"as_of": AS_OF, "fixture_mode": "true"})
    extra_payload = extra.json()["data"]
    assert extra_payload["reason"] == "unexpected_query_parameter"
    _assert_closed_unmeasured(extra_payload)
    assert "fixture_mode" not in json.dumps(extra_payload)

    duplicate = client.get(f"{ROUTE}?as_of={AS_OF}&as_of=2026-12-28")
    duplicate_payload = duplicate.json()["data"]
    assert duplicate_payload["reason"] == "unexpected_query_parameter"
    _assert_closed_unmeasured(duplicate_payload)
    assert probes == []


@pytest.mark.skipif(not QUARANTINE_ROOT.is_dir(), reason="independent benchmark quarantine is absent")
def test_operator_invalid_artifact_hash_closes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from core.research_benchmark_qualification_evidence import PINNED_FILES
    from webapp.routes import research_desk as operator

    copied = tmp_path / "quarantine"
    copied.mkdir()
    for relpath in PINNED_FILES.values():
        source = QUARANTINE_ROOT / relpath
        target = copied / relpath
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    tampered = copied / "reviewed_summary.json"
    tampered.write_bytes(tampered.read_bytes() + b" ")
    monkeypatch.setattr(
        operator,
        "operator_benchmark_qualification_scope",
        lambda: {"benchmark_independent_dir": str(copied.resolve())},
    )
    monkeypatch.setattr(
        "core.research_benchmark_qualification_evidence.CANONICAL_ROOT",
        copied.resolve(),
    )
    payload = _operator_client(authenticated=True).get(ROUTE, params={"as_of": AS_OF}).json()["data"]
    assert payload["ok"] is False
    assert payload["status"] == "FAIL_CLOSED"
    assert payload["reason"] == "hash_or_source_invalid"
    assert "reviewed_summary" in payload["hash_mismatches"]
    _assert_closed_unmeasured(payload)
    _assert_no_secret_paths(json.dumps(payload))


def test_tenant_testclient_denies_before_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    def _boom() -> dict[str, str]:
        raise AssertionError("tenant must not read operator benchmark scope")

    monkeypatch.setattr("webapp.routes.research_desk.operator_benchmark_qualification_scope", _boom)
    probes: list[str] = []
    original_os_lstat = os.lstat
    original_read = Path.read_bytes

    def _interesting(text: str) -> bool:
        return "tradingbot_alpha_benchmark_independent_20261229" in text.replace("\\", "/").lower()

    def _guard_os_lstat(path: Any, *args: Any, **kwargs: Any) -> Any:
        if _interesting(str(path)):
            probes.append(str(path))
            raise AssertionError("tenant must not lstat quarantine paths")
        return original_os_lstat(path, *args, **kwargs)

    def _guard_read(self: Path) -> bytes:
        if _interesting(str(self)):
            probes.append(str(self))
            raise AssertionError("tenant must not read quarantine bytes")
        return original_read(self)

    monkeypatch.setattr(os, "lstat", _guard_os_lstat)
    monkeypatch.setattr(Path, "read_bytes", _guard_read)

    payload = _tenant_client(authenticated=True).get(ROUTE, params={"as_of": AS_OF}).json()["data"]
    _assert_envelope(payload, audience="tenant", authorized=False, authorization="not_authorized")
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_local_reads_forbidden"
    _assert_closed_unmeasured(payload)
    assert probes == []
    _assert_no_secret_paths(json.dumps(payload))
    tenant_src = TENANT.read_text(encoding="utf-8")
    helper = tenant_src.split("def _tenant_benchmark_qualification_unavailable_payload")[1].split("@router.get")[0]
    assert "from core.research_benchmark_qualification_evidence" not in helper
    assert "build_research_benchmark_qualification_evidence" not in helper
    assert "operator_benchmark_qualification_scope" not in helper


def test_owned_route_sources_stay_offline_and_do_not_import_live_main() -> None:
    operator = OPERATOR.read_text(encoding="utf-8")
    tenant = TENANT.read_text(encoding="utf-8")
    added_operator = operator.split("def operator_benchmark_qualification_scope")[1]
    added_tenant = tenant.split("def _tenant_benchmark_qualification_unavailable_payload")[1]
    test_src = Path(__file__).read_text(encoding="utf-8")
    imported_main = [
        line.strip()
        for line in test_src.splitlines()
        if line.startswith("from webapp") or line.startswith("import webapp")
    ]
    assert imported_main == []
    for blob in (added_operator, added_tenant):
        assert "webapp.main" not in blob
        assert "127.0.0.1:8182" not in blob
        assert "place_order" not in blob
    assert "from core.research_benchmark_qualification_evidence" not in added_tenant
    assert "operator_benchmark_qualification_scope" not in added_tenant


@pytest.mark.raw_auth
def test_tenant_testclient_rejects_missing_credentials() -> None:
    denied = _tenant_client(authenticated=False).get(ROUTE, params={"as_of": AS_OF})
    assert denied.status_code == 401
