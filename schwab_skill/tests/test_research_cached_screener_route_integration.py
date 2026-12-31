"""Offline cached-screener route integration. Isolated TestClient, no main imports."""

from __future__ import annotations

import hashlib
import inspect
import json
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
SNAPSHOT_DIR = Path(r"D:\TradingBot_cio_screener_20261229")
AS_OF = "2026-12-29"
ROUTE = "/api/research-desk/cached-screener"
REVIEWED_SNAPSHOT_SHA256 = "bd070c052af052b51b5543fd99bf8e6d8fbab8f6bede18329c3a6c3f0f765e4f"
REVIEWED_METADATA_SHA256 = "22a57c8285ff70d2ca8253e8c9493106f474ed3bfaa44be4723a787bbe2a6e20"
EXISTING_ROUTES = (
    "/api/research-desk/driver-studies",
    "/api/research-desk/industry-study",
    "/api/research-desk/foundations",
    "/api/research-desk/source-coverage",
    "/api/research-desk/market-terrain",
    "/api/research-desk/valuation-prefill",
    "/api/research-desk/industry-total-return-evidence",
    "/api/research-desk/data-repair-readiness",
    "/api/research-desk/prospective-readiness-audit",
    "/api/research-desk/watchlist-market-data",
    "/api/research-desk/macro-sources",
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
    raise RuntimeError("network blocked in offline cached-screener integration test")


def _guarded_connect(self: socket.socket, address: Any) -> Any:
    if _is_loopback(address):
        return _ORIG_CONNECT(self, address)
    raise RuntimeError("network blocked in offline cached-screener integration test")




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
    assert ".env" not in blob
    assert "FINNHUB_API_KEY" not in blob
    assert "SCHWAB_APP_KEY" not in blob


def _independent_snapshot() -> dict[str, Any]:
    snapshot_bytes = (SNAPSHOT_DIR / "snapshot.json").read_bytes()
    metadata_bytes = (SNAPSHOT_DIR / "metadata.json").read_bytes()
    assert hashlib.sha256(snapshot_bytes).hexdigest() == REVIEWED_SNAPSHOT_SHA256
    assert hashlib.sha256(metadata_bytes).hexdigest() == REVIEWED_METADATA_SHA256
    snapshot = json.loads(snapshot_bytes.decode("utf-8"))
    rows = snapshot["rows"]
    rejected = snapshot["rejected"]
    return {
        "snapshot": snapshot,
        "rows": rows,
        "rejected": rejected,
        "universe": snapshot["counts"]["current_unique_tickers"],
        "accepted": len(rows),
        "rejected_count": len(rejected),
        "partial": sum(1 for row in rows if row.get("status") == "partial"),
    }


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
    assert "def research_screener(" in operator
    assert "def research_cached_screener(" in operator
    assert "def tenant_research_cached_screener(" in tenant


def test_operator_route_is_authenticated_query_bounded_and_read_only() -> None:
    from webapp.routes import research_desk as operator

    source = OPERATOR.read_text(encoding="utf-8")
    assert "dependencies=[Depends(_require_api_key_if_set)]" in source
    params = inspect.signature(operator.research_cached_screener).parameters
    assert set(params) == {"as_of"}
    for name in ("path", "dir", "file", "snapshot_dir", "compact_dir", "holdings", "body"):
        assert name not in params
    block = source.split("def research_cached_screener")[1]
    assert "load_cached_screener_snapshot" in block
    assert "build_cached_screener_snapshot" not in block
    assert "operator_cached_screener_scope()" in block
    assert "_holding_tickers" not in block
    assert "last_scan" not in block
    assert "path:" not in block
    assert "Query(" in source.split(f'@router.get("{ROUTE}"')[1][:240]


def test_operator_scope_is_fixed_snapshot_dir() -> None:
    if not ((REPO_ROOT / "data" / "cio_evidence" / "screener" / "snapshot.json").is_file()):
        pytest.skip('local untracked screener snapshot not present in CI')
    from core.research_cached_screener import TRUSTED_SNAPSHOT_ROOT
    from webapp.routes import research_desk as operator

    scope = operator.operator_cached_screener_scope()
    assert set(scope) == {"snapshot_dir"}
    assert "compact_dir" not in scope
    resolved = Path(scope["snapshot_dir"]).resolve()
    assert resolved == SNAPSHOT_DIR.resolve()
    assert resolved == TRUSTED_SNAPSHOT_ROOT.resolve()


def test_operator_testclient_requires_auth_and_returns_full_pinned_snapshot() -> None:
    if not ((REPO_ROOT / "data" / "cio_evidence" / "screener" / "snapshot.json").is_file()):
        pytest.skip('local untracked screener snapshot not present in CI')
    derived = _independent_snapshot()
    assert derived["universe"] == 1497
    assert derived["accepted"] == 1469
    assert derived["rejected_count"] == 28
    assert derived["partial"] == 8

    client = _operator_client(authenticated=True)
    missing = client.get(ROUTE)
    assert missing.status_code == 422

    out = client.get(ROUTE, params={"as_of": AS_OF})
    assert out.status_code == 200
    body = out.json()
    assert body["ok"] is True
    assert body["error"] is None
    payload = body["data"]
    dumped = json.dumps(payload)
    _assert_envelope(payload, audience="operator", authorized=True, authorization="operator")
    assert payload["schema_id"] == "research_cached_screener_v1"
    assert payload["as_of"] == AS_OF
    assert payload["status"] == "partial"
    assert payload["reason"] is None
    assert payload["rescanned"] is False
    assert payload["snapshot_sha256"] == REVIEWED_SNAPSHOT_SHA256
    assert payload["metadata_sha256"] == REVIEWED_METADATA_SHA256
    assert payload["counts"]["current_unique_tickers"] == 1497
    assert payload["counts"]["accepted_rows"] == 1469
    assert payload["counts"]["rejected_rows"] == 28
    assert payload["counts"]["partial_metric_rows"] == 8
    assert len(payload["rows"]) == 1469
    assert len(payload["rejected"]) == 28
    assert payload["universe_kind"] == "descriptive_current_membership"
    assert payload["historical_qualification"] is False
    assert payload["present_certified_membership"] is False
    aapl = next(row for row in payload["rows"] if row["ticker"] == "AAPL")
    assert aapl["close"] == 343.40
    assert aapl["close_date"] == "2026-12-29"
    _assert_no_secret_paths(dumped)
    assert "stage2" not in dumped
    assert "signal_score" not in dumped


@pytest.mark.raw_auth
def test_operator_testclient_rejects_missing_credentials() -> None:
    denied = _operator_client(authenticated=False).get(ROUTE, params={"as_of": AS_OF})
    assert denied.status_code in {401, 403, 503}
    denied_blob = denied.text
    assert "1469" not in denied_blob
    assert REVIEWED_SNAPSHOT_SHA256 not in denied_blob
    assert "343.4" not in denied_blob


def _assert_closed_unmeasured(payload: dict[str, Any]) -> None:
    assert payload["rows"] == []
    assert payload["rejected"] == []
    assert payload["counts"] == {}
    dumped = json.dumps(payload)
    assert '"accepted_rows": 0' not in dumped
    assert '"rejected_rows": 0' not in dumped
    assert '"current_unique_tickers": 0' not in dumped
    assert payload.get("accepted_rows") not in {0, "0"}
    assert payload.get("rejected_rows") not in {0, "0"}


def test_operator_invalid_cutoff_and_wrong_fixed_date_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    from webapp.routes import research_desk as operator

    probes: list[str] = []

    def _boom_scope() -> dict[str, str]:
        probes.append("scope")
        raise AssertionError("wrong or malformed as_of must not lstat the snapshot directory")

    monkeypatch.setattr(operator, "operator_cached_screener_scope", _boom_scope)

    original_lstat = Path.lstat
    original_os_lstat = os.lstat

    def _guard_lstat(self: Path) -> Any:
        text = str(self).replace("\\", "/")
        if "TradingBot_cio_screener_20261229" in text:
            probes.append(text)
            raise AssertionError("wrong or malformed as_of must not lstat the snapshot directory")
        return original_lstat(self)

    def _guard_os_lstat(path: Any, *args: Any, **kwargs: Any) -> Any:
        text = str(path).replace("\\", "/")
        if "TradingBot_cio_screener_20261229" in text:
            probes.append(text)
            raise AssertionError("wrong or malformed as_of must not lstat the snapshot directory")
        return original_os_lstat(path, *args, **kwargs)

    monkeypatch.setattr(Path, "lstat", _guard_lstat)
    monkeypatch.setattr(os, "lstat", _guard_os_lstat)

    client = _operator_client(authenticated=True)
    bad = client.get(ROUTE, params={"as_of": "2026-12-29T00:00:00"})
    assert bad.status_code == 200
    bad_payload = bad.json()["data"]
    _assert_envelope(bad_payload, audience="operator", authorized=True, authorization="operator")
    assert bad_payload["status"] == "invalid"
    assert bad_payload["reason"] == "invalid_as_of"
    assert bad_payload["as_of"] is None
    _assert_closed_unmeasured(bad_payload)
    assert "2026-12-29T00:00:00" not in json.dumps(bad_payload)

    junk = client.get(ROUTE, params={"as_of": "../../secret"})
    assert junk.status_code == 200
    junk_payload = junk.json()["data"]
    assert junk_payload["status"] == "invalid"
    assert junk_payload["reason"] == "invalid_as_of"
    assert junk_payload["as_of"] is None
    _assert_closed_unmeasured(junk_payload)
    assert "../../secret" not in json.dumps(junk_payload)

    wrong = client.get(ROUTE, params={"as_of": "2026-12-28"})
    assert wrong.status_code == 200
    wrong_payload = wrong.json()["data"]
    assert wrong_payload["status"] == "invalid"
    assert wrong_payload["reason"] == "as_of_must_be_fixed_cutoff"
    assert wrong_payload["as_of"] == "2026-12-28"
    _assert_closed_unmeasured(wrong_payload)
    assert probes == []


def test_operator_missing_snapshot_is_explicitly_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import research_desk as operator

    monkeypatch.setattr(operator, "operator_cached_screener_scope", lambda: {})
    client = _operator_client(authenticated=True)
    out = client.get(ROUTE, params={"as_of": AS_OF})
    assert out.status_code == 200
    payload = out.json()["data"]
    _assert_envelope(payload, audience="operator", authorized=False, authorization="not_authorized")
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "snapshot_dir_unverified"
    _assert_closed_unmeasured(payload)


def test_tenant_testclient_denies_before_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    from webapp.routes import tenant_research_desk as tenant

    def _boom() -> dict[str, str]:
        raise AssertionError("tenant must not read operator snapshot scope")

    monkeypatch.setattr("webapp.routes.research_desk.operator_cached_screener_scope", _boom)

    probes: list[str] = []
    original_read = Path.read_bytes
    original_lstat = Path.lstat
    original_os_lstat = os.lstat

    def _interesting(text: str) -> bool:
        lowered = text.replace("\\", "/").lower()
        return (
            "tradingbot_cio_screener_20261229" in lowered
            or lowered.endswith("snapshot.json")
            or lowered.endswith("metadata.json")
            or "/data/eodhd/compact" in lowered
            or "\\data\\eodhd\\compact" in text.lower()
        )

    def _guard_read(self: Path) -> bytes:
        text = str(self)
        if _interesting(text):
            probes.append(text)
            raise AssertionError("tenant must not read snapshot or compact bytes")
        return original_read(self)

    def _guard_lstat(self: Path) -> Any:
        text = str(self)
        if _interesting(text):
            probes.append(text)
            raise AssertionError("tenant must not lstat snapshot or compact paths")
        return original_lstat(self)

    def _guard_os_lstat(path: Any, *args: Any, **kwargs: Any) -> Any:
        text = str(path)
        if _interesting(text):
            probes.append(text)
            raise AssertionError("tenant must not lstat snapshot or compact paths")
        return original_os_lstat(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_bytes", _guard_read)
    monkeypatch.setattr(Path, "lstat", _guard_lstat)
    monkeypatch.setattr(os, "lstat", _guard_os_lstat)

    out = _tenant_client(authenticated=True).get(ROUTE, params={"as_of": AS_OF})
    assert out.status_code == 200
    body = out.json()
    assert body["ok"] is True
    payload = body["data"]
    blob = json.dumps(payload)
    _assert_envelope(payload, audience="tenant", authorized=False, authorization="not_authorized")
    assert payload["schema_id"] == "research_cached_screener_v1"
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_local_reads_forbidden"
    assert payload["as_of"] == AS_OF
    _assert_closed_unmeasured(payload)
    malformed = _tenant_client(authenticated=True).get(ROUTE, params={"as_of": "2026-12-29Z"})
    assert malformed.status_code == 200
    malformed_payload = malformed.json()["data"]
    assert malformed_payload["as_of"] is None
    assert malformed_payload["reason"] == "tenant_local_reads_forbidden"
    _assert_closed_unmeasured(malformed_payload)
    assert "2026-12-29Z" not in json.dumps(malformed_payload)
    assert probes == []
    _assert_no_secret_paths(blob)
    assert "343.4" not in blob
    tenant_src = TENANT.read_text(encoding="utf-8")
    helper = tenant_src.split("def _tenant_cached_screener_unavailable_payload")[1].split("@router.get")[0]
    assert "operator_cached_screener_scope" not in helper
    assert "from core.research_cached_screener" not in helper
    assert "load_cached_screener_snapshot" not in helper
    assert "TRUSTED_COMPACT_ROOT" not in helper
    params = inspect.signature(tenant.tenant_research_cached_screener).parameters
    assert "as_of" in params
    assert "user" in params


def test_owned_route_sources_stay_offline_and_do_not_import_live_main() -> None:
    operator = OPERATOR.read_text(encoding="utf-8")
    tenant = TENANT.read_text(encoding="utf-8")
    added_operator = operator.split("def operator_cached_screener_scope")[1]
    added_tenant = tenant.split("def _tenant_cached_screener_as_of")[1]
    test_src = Path(__file__).read_text(encoding="utf-8")
    for blob in (operator, tenant):
        assert "load_dotenv" not in blob
    imported_main = [
        line.strip()
        for line in test_src.splitlines()
        if line.startswith("from webapp") or line.startswith("import webapp")
    ]
    assert imported_main == []
    for blob in (added_operator, added_tenant):
        assert "DualSchwabAuth" not in blob
        assert "requests." not in blob
        assert "webapp.main" not in blob
        assert "from webapp import main" not in blob
        assert "127.0.0.1:8182" not in blob
        assert "127.0.0.1:8183" not in blob
        assert "place_order" not in blob
        assert "build_cached_screener_snapshot" not in blob
    assert 'audience="operator"' in added_operator
    assert '"schema_id": "research_cached_screener_v1"' in added_tenant
    assert "from core.research_cached_screener" not in added_tenant
    assert "load_cached_screener_snapshot" not in added_tenant
    assert "operator_cached_screener_scope" not in added_tenant
    operator_route = operator.split("def research_cached_screener")[1]
    assert operator_route.index("FIXED_AS_OF") < operator_route.index("operator_cached_screener_scope()")


@pytest.mark.raw_auth
def test_tenant_testclient_rejects_missing_credentials() -> None:
    denied = _tenant_client(authenticated=False).get(ROUTE, params={"as_of": AS_OF})
    assert denied.status_code == 401
    assert "1469" not in denied.text
    assert "343.4" not in denied.text
