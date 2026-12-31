"""Offline company operating-history route integration. Isolated TestClient, no main imports."""

from __future__ import annotations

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
COMPACT_DIR = REPO_ROOT / "data" / "eodhd" / "compact"
COMPANYFACTS_ZIP = REPO_ROOT / "data" / "sec" / "companyfacts.zip"
SUBMISSIONS_DIR = (
    SKILL_DIR / "validation_artifacts" / "omega2" / "report93_company_operating_history" / "sec_submissions"
)
AS_OF = "2026-12-29"
ROUTE = "/api/research-desk/company-operating-history"
REVIEWED_PINS = {
    "AAPL": {
        "cik": "0000320193",
        "submissions_sha256": "221a81c10669d7a810d5ced67d05a99b87751a0ea497564b2c52ac51786ee0b6",
        "submissions_bytes": 163474,
        "member_sha256": "f085735b4d08fb116ade18d24247ffabe11df8eb52eae6556b165831f15ef1ad",
        "member_bytes": 3859564,
        "status": "ok",
        "receipts": 60,
        "latest_end": "2026-09-26",
        "latest_revenue_raw": 114477000000,
        "latest_net_income_raw": 30711000000,
    },
    "NVDA": {
        "cik": "0001045810",
        "submissions_sha256": "eb8fee5ad3a03994d7bab7b41140ed84d7a3db7ba2887be2b3d6363b7dccde71",
        "submissions_bytes": 159647,
        "member_sha256": "7988499a02062e73c52c5e49154dcd9c69f82a1d0809af3b5432f087e701de66",
        "member_bytes": 4146627,
        "status": "ok",
        "receipts": 71,
        "latest_end": "2026-10-25",
        "latest_revenue_raw": 115844000000,
        "latest_net_income_raw": 65287000000,
    },
    "CVX": {
        "cik": "0000093410",
        "submissions_sha256": "de3241d46a1f7a8b61024bd5da4a9713866c15e4e6b00bb17de6ffaa78362f76",
        "submissions_bytes": 158359,
        "member_sha256": "43eaec6a9fa044700a81b6c2283acf92d0e29e710c1c33150429ef5e68e70336",
        "member_bytes": 4868252,
        "status": "partial",
        "receipts": 45,
        "latest_end": "2026-09-30",
        "latest_revenue_raw": None,
        "latest_net_income_raw": 9924000000,
    },
}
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
    "/api/research-desk/cached-screener",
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
    raise RuntimeError("network blocked in offline operating-history integration test")


def _guarded_connect(self: socket.socket, address: Any) -> Any:
    if _is_loopback(address):
        return _ORIG_CONNECT(self, address)
    raise RuntimeError("network blocked in offline operating-history integration test")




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
    assert "SEC_USER_AGENT" not in blob


def _assert_closed_unmeasured(payload: dict[str, Any]) -> None:
    assert payload["quarters"] == []
    assert payload["receipts"] == []
    assert payload["quarter_count"] is None
    assert payload["recommendation"] is None
    assert payload["promotion"] is False
    assert payload["pit_eligible"] is False
    assert payload["backtest_eligible"] is False
    dumped = json.dumps(payload)
    assert '"quarter_count": 0' not in dumped
    assert '"revenue": 0' not in dumped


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
    assert "def research_company_operating_history(" in operator
    assert "def tenant_research_company_operating_history(" in tenant


def test_operator_route_is_authenticated_query_bounded_and_read_only() -> None:
    from webapp.routes import research_desk as operator

    source = OPERATOR.read_text(encoding="utf-8")
    assert "dependencies=[Depends(_require_api_key_if_set)]" in source
    params = inspect.signature(operator.research_company_operating_history).parameters
    assert set(params) == {"request", "ticker", "as_of"}
    for name in (
        "path",
        "dir",
        "file",
        "scope",
        "source_profile",
        "compact_dir",
        "companyfacts_zip",
        "submissions_dir",
    ):
        assert name not in params
    block = source.split("def research_company_operating_history")[1]
    assert "assemble_company_operating_history" in block
    assert "operator_company_operating_history_scope()" in block
    assert "_reviewed_operating_history_pins_ok" not in source
    assert "test_fixture" not in block
    assert "source_profile" not in inspect.signature(operator.research_company_operating_history).parameters
    assert "_holding_tickers" not in block
    assert "place_order" not in block
    route_decl = source.split(f'@router.get("{ROUTE}"')[1][:280]
    assert "Query(" in route_decl
    assert block.index("_OPERATING_HISTORY_AS_OF") < block.index("operator_company_operating_history_scope()")
    assert block.index("_operating_history_query_ticker") < block.index("operator_company_operating_history_scope()")


def test_operator_scope_is_fixed_reviewed_live_paths() -> None:
    if not (COMPACT_DIR.is_dir() and COMPANYFACTS_ZIP.is_file() and SUBMISSIONS_DIR.is_dir()):
        pytest.skip('local untracked companyfacts/submissions/compact not present in CI')
    from webapp.routes import research_desk as operator

    scope = operator.operator_company_operating_history_scope()
    assert set(scope) == {"compact_dir", "companyfacts_zip", "submissions_dir", "source_profile"}
    assert scope["source_profile"] == "reviewed_live"
    assert Path(scope["compact_dir"]).resolve() == COMPACT_DIR.resolve()
    assert Path(scope["companyfacts_zip"]).resolve() == COMPANYFACTS_ZIP.resolve()
    assert Path(scope["submissions_dir"]).resolve() == SUBMISSIONS_DIR.resolve()
    assert "test_fixture" not in scope.values()


def test_operator_testclient_returns_three_reviewed_twelve_quarter_cases() -> None:
    if not (COMPACT_DIR.is_dir() and COMPANYFACTS_ZIP.is_file() and SUBMISSIONS_DIR.is_dir()):
        pytest.skip('local untracked companyfacts/submissions/compact not present in CI')
    client = _operator_client(authenticated=True)
    missing = client.get(ROUTE)
    assert missing.status_code == 422

    total_quarters = 0
    total_receipts = 0
    for ticker, pin in REVIEWED_PINS.items():
        out = client.get(ROUTE, params={"ticker": ticker, "as_of": AS_OF})
        assert out.status_code == 200
        body = out.json()
        assert body["ok"] is True
        assert body["error"] is None
        payload = body["data"]
        dumped = json.dumps(payload)
        _assert_envelope(payload, audience="operator", authorized=True, authorization="operator")
        assert payload["schema_id"] == "research_company_operating_history_v1"
        assert payload["ticker"] == ticker
        assert payload["as_of"] == AS_OF
        assert payload["status"] == pin["status"]
        assert payload["source_profile"] == "reviewed_live"
        assert payload["quarter_count"] == 12
        assert len(payload["quarters"]) == 12
        assert len(payload["receipts"]) == pin["receipts"]
        assert payload["identity"]["cik"] == pin["cik"]
        assert payload["identity"]["how"] == "symbol+name"
        assert payload["identity"]["historical_pit"] is False
        assert payload["provenance"]["companyfacts"]["sha256"] == pin["member_sha256"]
        assert payload["provenance"]["companyfacts"]["bytes"] == pin["member_bytes"]
        assert payload["provenance"]["companyfacts"]["extracted"] is False
        assert payload["provenance"]["submissions"]["sha256"] == pin["submissions_sha256"]
        assert payload["provenance"]["submissions"]["bytes"] == pin["submissions_bytes"]
        assert payload["pit_certified"] is False
        assert payload["pit_eligible"] is False
        assert payload["backtest_eligible"] is False
        assert payload["promotion"] is False
        assert payload["recommendation"] is None
        assert payload["alpha"] is None
        latest = payload["quarters"][0]
        assert latest["end"] == pin["latest_end"]
        assert latest["revenue"]["raw"] == pin["latest_revenue_raw"]
        assert latest["net_income"]["raw"] == pin["latest_net_income_raw"]
        if ticker == "CVX":
            assert latest["revenue"]["status"] == "conflict"
            assert latest["revenue"]["raw"] is None
            assert latest["revenue"]["value"] is None
            assert all(row["revenue"]["status"] == "conflict" for row in payload["quarters"])
            assert all(row["revenue"]["raw"] is None for row in payload["quarters"])
        else:
            assert latest["revenue"]["status"] == "measured"
        assert all(item.get("accepted_at") for item in payload["receipts"])
        assert all(item.get("filed") and "T" not in str(item.get("filed")) for item in payload["receipts"])
        assert all(item.get("availability_basis") == "intraday_acceptance" for item in payload["receipts"])
        assert all(item.get("pit_eligible") is False for item in payload["receipts"])
        _assert_no_secret_paths(dumped)
        total_quarters += payload["quarter_count"]
        total_receipts += len(payload["receipts"])
    assert total_quarters == 36
    assert total_receipts == 176


def test_operator_keeps_filed_date_and_acceptance_distinct_including_nvda_friday_monday() -> None:
    if not (COMPACT_DIR.is_dir() and COMPANYFACTS_ZIP.is_file() and SUBMISSIONS_DIR.is_dir()):
        pytest.skip('local untracked companyfacts/submissions/compact not present in CI')
    client = _operator_client(authenticated=True)
    aapl = client.get(ROUTE, params={"ticker": "AAPL", "as_of": AS_OF}).json()["data"]
    shifted = next(item for item in aapl["receipts"] if item["accn"] == "0000320193-24-000081")
    assert shifted["filed"] == "2024-08-02"
    assert shifted["accepted_at"] == "2024-08-01T22:03:34.000Z"
    assert shifted["filed"] != shifted["accepted_at"][:10]

    nvda = client.get(ROUTE, params={"ticker": "NVDA", "as_of": AS_OF}).json()["data"]
    friday_monday = next(item for item in nvda["receipts"] if item["accn"] == "0001045810-23-000175")
    assert friday_monday["filed"] == "2023-08-28"
    assert friday_monday["accepted_at"] == "2023-08-25T23:36:34.000Z"
    residuals = []
    for quarter in nvda["quarters"]:
        for key in ("revenue", "operating_income", "net_income", "operating_cash_flow", "capex"):
            provenance = (quarter.get(key) or {}).get("provenance") or {}
            residual = provenance.get("rounding_residual_raw")
            if residual not in (None, 0, 0.0):
                residuals.append((quarter["end"], key, quarter[key]["raw"], residual))
    assert ("2024-01-28", "net_income", 12286000000, 1000000) in residuals
    assert ("2024-01-28", "operating_income", 13615000000, 1000000) in residuals
    assert ("2025-01-26", "operating_income", 24033000000, -1000000) in residuals
    assert len(residuals) == 3


@pytest.mark.raw_auth
def test_operator_testclient_rejects_missing_credentials() -> None:
    denied = _operator_client(authenticated=False).get(ROUTE, params={"ticker": "AAPL", "as_of": AS_OF})
    assert denied.status_code in {401, 403, 503}
    denied_blob = denied.text
    assert "114477000000" not in denied_blob
    assert REVIEWED_PINS["AAPL"]["member_sha256"] not in denied_blob


def test_operator_invalid_params_fail_closed_before_filesystem(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    from webapp.routes import research_desk as operator

    probes: list[str] = []

    def _boom_scope() -> dict[str, str]:
        probes.append("scope")
        raise AssertionError("invalid ticker or cutoff must not touch operating-history sources")

    monkeypatch.setattr(operator, "operator_company_operating_history_scope", _boom_scope)

    original_lstat = Path.lstat
    original_os_lstat = os.lstat

    def _interesting(text: str) -> bool:
        lowered = text.replace("\\", "/").lower()
        return (
            "companyfacts.zip" in lowered
            or "cik_map.csv" in lowered
            or "sec_submissions" in lowered
            or "/data/eodhd/compact" in lowered
        )

    def _guard_lstat(self: Path) -> Any:
        text = str(self)
        if _interesting(text):
            probes.append(text)
            raise AssertionError("invalid ticker or cutoff must not lstat operating-history sources")
        return original_lstat(self)

    def _guard_os_lstat(path: Any, *args: Any, **kwargs: Any) -> Any:
        text = str(path)
        if _interesting(text):
            probes.append(text)
            raise AssertionError("invalid ticker or cutoff must not lstat operating-history sources")
        return original_os_lstat(path, *args, **kwargs)

    monkeypatch.setattr(Path, "lstat", _guard_lstat)
    monkeypatch.setattr(os, "lstat", _guard_os_lstat)

    client = _operator_client(authenticated=True)
    bad = client.get(ROUTE, params={"ticker": "AAPL", "as_of": "2026-12-29T00:00:00"})
    assert bad.status_code == 200
    bad_payload = bad.json()["data"]
    _assert_envelope(bad_payload, audience="operator", authorized=True, authorization="operator")
    assert bad_payload["status"] == "invalid"
    assert bad_payload["reason"] == "invalid_as_of"
    assert bad_payload["as_of"] is None
    assert bad_payload["ticker"] == "AAPL"
    _assert_closed_unmeasured(bad_payload)
    assert "2026-12-29T00:00:00" not in json.dumps(bad_payload)

    junk = client.get(ROUTE, params={"ticker": "../../secret", "as_of": AS_OF})
    assert junk.status_code == 200
    junk_payload = junk.json()["data"]
    assert junk_payload["status"] == "rejected"
    assert junk_payload["reason"] == "ticker_not_reviewed"
    assert junk_payload["ticker"] is None
    _assert_closed_unmeasured(junk_payload)
    assert "../../secret" not in json.dumps(junk_payload)

    unsupported = client.get(ROUTE, params={"ticker": "MSFT", "as_of": AS_OF})
    unsupported_payload = unsupported.json()["data"]
    assert unsupported_payload["status"] == "rejected"
    assert unsupported_payload["reason"] == "ticker_not_reviewed"
    assert unsupported_payload["ticker"] is None
    _assert_closed_unmeasured(unsupported_payload)

    wrong = client.get(ROUTE, params={"ticker": "AAPL", "as_of": "2026-12-28"})
    wrong_payload = wrong.json()["data"]
    assert wrong_payload["status"] == "invalid"
    assert wrong_payload["reason"] == "as_of_must_be_fixed_cutoff"
    assert wrong_payload["as_of"] == "2026-12-28"
    _assert_closed_unmeasured(wrong_payload)

    extra = client.get(
        ROUTE,
        params={"ticker": "AAPL", "as_of": AS_OF, "source_profile": "test_fixture", "compact_dir": "D:/tmp"},
    )
    extra_payload = extra.json()["data"]
    assert extra_payload["status"] == "invalid"
    assert extra_payload["reason"] == "unexpected_query_parameter"
    assert extra_payload["ticker"] is None
    assert extra_payload["as_of"] is None
    _assert_closed_unmeasured(extra_payload)
    extra_blob = json.dumps(extra_payload)
    assert "test_fixture" not in extra_blob
    assert "D:/tmp" not in extra_blob
    assert probes == []


def test_operator_missing_scope_and_hash_mismatch_fail_closed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    if not (COMPACT_DIR.is_dir() and COMPANYFACTS_ZIP.is_file() and SUBMISSIONS_DIR.is_dir()):
        pytest.skip('local untracked companyfacts/submissions/compact not present in CI')
    from webapp.routes import research_desk as operator

    monkeypatch.setattr(operator, "operator_company_operating_history_scope", lambda: {})
    missing = _operator_client(authenticated=True).get(ROUTE, params={"ticker": "AAPL", "as_of": AS_OF})
    missing_payload = missing.json()["data"]
    _assert_envelope(missing_payload, audience="operator", authorized=False, authorization="not_authorized")
    assert missing_payload["status"] == "unavailable"
    assert missing_payload["reason"] == "source_scope_unverified"
    _assert_closed_unmeasured(missing_payload)

    monkeypatch.undo()
    tampered = tmp_path / "sec_submissions"
    tampered.mkdir()
    for name in ("CIK0000320193.json", "CIK0001045810.json", "CIK0000093410.json"):
        raw = (SUBMISSIONS_DIR / name).read_bytes()
        tampered.joinpath(name).write_bytes(raw[:-1] + (b"X" if raw[-1:] != b"X" else b"Y"))
    real_scope = operator.operator_company_operating_history_scope()
    monkeypatch.setattr(
        operator,
        "operator_company_operating_history_scope",
        lambda: {**real_scope, "submissions_dir": str(tampered.resolve())},
    )
    conflict = _operator_client(authenticated=True).get(ROUTE, params={"ticker": "NVDA", "as_of": AS_OF})
    conflict_payload = conflict.json()["data"]
    assert conflict_payload["status"] in {"unavailable", "rejected"}
    assert conflict_payload["reason"] in {
        "reviewed_submissions_hash_mismatch",
        "reviewed_source_pin_mismatch",
        "submissions_malformed",
    }
    _assert_closed_unmeasured(conflict_payload)
    _assert_no_secret_paths(json.dumps(conflict_payload))


def test_tenant_testclient_denies_before_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    def _boom() -> dict[str, str]:
        raise AssertionError("tenant must not read operator operating-history scope")

    monkeypatch.setattr("webapp.routes.research_desk.operator_company_operating_history_scope", _boom)

    probes: list[str] = []
    original_read = Path.read_bytes
    original_lstat = Path.lstat
    original_os_lstat = os.lstat

    def _interesting(text: str) -> bool:
        lowered = text.replace("\\", "/").lower()
        return (
            "companyfacts.zip" in lowered
            or "cik_map.csv" in lowered
            or "sec_submissions" in lowered
            or "cik0000320193.json" in lowered
            or "/data/eodhd/compact" in lowered
        )

    def _guard_read(self: Path) -> bytes:
        text = str(self)
        if _interesting(text):
            probes.append(text)
            raise AssertionError("tenant must not read operating-history bytes")
        return original_read(self)

    def _guard_lstat(self: Path) -> Any:
        text = str(self)
        if _interesting(text):
            probes.append(text)
            raise AssertionError("tenant must not lstat operating-history paths")
        return original_lstat(self)

    def _guard_os_lstat(path: Any, *args: Any, **kwargs: Any) -> Any:
        text = str(path)
        if _interesting(text):
            probes.append(text)
            raise AssertionError("tenant must not lstat operating-history paths")
        return original_os_lstat(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_bytes", _guard_read)
    monkeypatch.setattr(Path, "lstat", _guard_lstat)
    monkeypatch.setattr(os, "lstat", _guard_os_lstat)

    out = _tenant_client(authenticated=True).get(ROUTE, params={"ticker": "AAPL", "as_of": AS_OF})
    assert out.status_code == 200
    payload = out.json()["data"]
    blob = json.dumps(payload)
    _assert_envelope(payload, audience="tenant", authorized=False, authorization="not_authorized")
    assert payload["schema_id"] == "research_company_operating_history_v1"
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_local_reads_forbidden"
    assert payload["ticker"] == "AAPL"
    assert payload["as_of"] == AS_OF
    _assert_closed_unmeasured(payload)
    malformed = _tenant_client(authenticated=True).get(ROUTE, params={"ticker": "../../secret", "as_of": "2026-12-29Z"})
    malformed_payload = malformed.json()["data"]
    assert malformed_payload["ticker"] is None
    assert malformed_payload["as_of"] is None
    assert malformed_payload["reason"] == "tenant_local_reads_forbidden"
    _assert_closed_unmeasured(malformed_payload)
    dumped_malformed = json.dumps(malformed_payload)
    assert "../../secret" not in dumped_malformed
    assert "2026-12-29Z" not in dumped_malformed
    assert probes == []
    _assert_no_secret_paths(blob)
    assert "114477000000" not in blob
    tenant_src = TENANT.read_text(encoding="utf-8")
    helper = tenant_src.split("def _tenant_company_operating_history_unavailable_payload")[1].split("@router.get")[0]
    assert "operator_company_operating_history_scope" not in helper
    assert "from core.research_company_operating_history" not in helper
    assert "assemble_company_operating_history" not in helper
    from webapp.routes import tenant_research_desk as tenant

    params = inspect.signature(tenant.tenant_research_company_operating_history).parameters
    assert set(params) == {"request", "ticker", "as_of", "user"}


def test_owned_route_sources_stay_offline_and_do_not_import_live_main() -> None:
    operator = OPERATOR.read_text(encoding="utf-8")
    tenant = TENANT.read_text(encoding="utf-8")
    added_operator = operator.split("def operator_company_operating_history_scope")[1]
    added_tenant = tenant.split("def _tenant_operating_history_as_of")[1]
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
        assert "test_fixture" not in blob
    assert 'audience="operator"' in added_operator
    assert '"schema_id": "research_company_operating_history_v1"' in added_tenant
    assert "from core.research_company_operating_history" not in added_tenant
    assert "operator_company_operating_history_scope" not in added_tenant


@pytest.mark.raw_auth
def test_tenant_testclient_rejects_missing_credentials() -> None:
    denied = _tenant_client(authenticated=False).get(ROUTE, params={"ticker": "AAPL", "as_of": AS_OF})
    assert denied.status_code == 401
    assert "114477000000" not in denied.text
