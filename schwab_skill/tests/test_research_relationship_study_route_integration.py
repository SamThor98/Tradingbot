"""Offline relationship-study route integration. Isolated TestClient, no main imports."""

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
AS_OF = "2026-12-29"
FIVE = "AAPL,NVDA,CVX,CAT,WMT"
SIX = "AAPL,NVDA,CVX,CAT,WMT,SPY"
ROUTE = "/api/research-desk/relationship-study"
REVIEWED = ["AAPL", "NVDA", "CVX", "CAT", "WMT", "SPY"]
FIVE_PAIRS = {
    ("AAPL", "NVDA"): (0.11528998101267472, -0.22303898026054242, 0.09063378838920826),
    ("AAPL", "CVX"): (-0.11701177051518452, -0.04155238149978943, 0.18322845843851773),
    ("AAPL", "CAT"): (0.060383388661323784, -0.24244211261484094, -0.10248083456605135),
    ("AAPL", "WMT"): (0.1819068546975327, 0.18391782468432563, 0.15397806495377483),
    ("NVDA", "CVX"): (-0.13209233283571933, 0.03750527103845526, -0.020838892182324376),
    ("NVDA", "CAT"): (0.46442216861206254, 0.0014640004932324421, 0.40917970135588766),
    ("NVDA", "WMT"): (-0.08246215475545135, -0.14872057911616077, -0.14976463088865677),
    ("CVX", "CAT"): (-0.10440994192282348, 0.04951932972793622, 0.05289971031937294),
    ("CVX", "WMT"): (0.06841293519883201, 0.07667176130879678, 0.17660277617200346),
    ("CAT", "WMT"): (0.01686535334977207, -0.002440719162814855, -0.05011747138959187),
}
EXISTING_ROUTES = (
    "/api/research-desk/driver-studies",
    "/api/research-desk/cached-screener",
    "/api/research-desk/company-operating-history",
    "/api/research-desk/screener",
    "/api/research-desk/tail-risk-evidence",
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
    raise RuntimeError("network blocked in offline relationship-study integration test")


def _guarded_connect(self: socket.socket, address: Any) -> Any:
    if _is_loopback(address):
        return _ORIG_CONNECT(self, address)
    raise RuntimeError("network blocked in offline relationship-study integration test")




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


def _assert_closed_unmeasured(payload: dict[str, Any]) -> None:
    assert payload["pairs"] == []
    assert payload["series"] == []
    assert payload["count"] is None
    assert payload["trade_rank"] is False
    assert payload["causal_claim"] is False
    dumped = json.dumps(payload)
    assert '"count": 0' not in dumped
    assert "MSFT" not in dumped
    assert "liquid_issuers" not in dumped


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


def _pair_map(payload: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for pair in payload["pairs"]:
        left = str(pair.get("left") or pair.get("a") or "")
        right = str(pair.get("right") or pair.get("b") or "")
        out[(left, right)] = pair
        out[(right, left)] = pair
    return out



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
    assert "def research_relationship_study(" in operator
    assert "def tenant_research_relationship_study(" in tenant


def test_operator_route_is_authenticated_query_bounded_and_read_only() -> None:
    from webapp.routes import research_desk as operator

    source = OPERATOR.read_text(encoding="utf-8")
    params = inspect.signature(operator.research_relationship_study).parameters
    assert set(params) == {"request", "tickers", "as_of"}
    for name in ("path", "dir", "file", "scope", "compact_dir"):
        assert name not in params
    block = source.split("def research_relationship_study")[1]
    assert "assemble_relationship_study" in block
    assert "operator_relationship_study_scope()" in block
    assert block.index("_RELATIONSHIP_STUDY_AS_OF") < block.index("operator_relationship_study_scope()")
    assert block.index("_relationship_study_query_tickers") < block.index("operator_relationship_study_scope()")




@pytest.fixture(autouse=True)
def _hermetic_compact_when_absent(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    if (COMPACT_DIR / "eod").is_dir() and (COMPACT_DIR / "cik_map.csv").is_file():
        return
    from tests.fixtures.cio_route_fixtures import activate_hermetic_compact, build_hermetic_compact

    compact, manifest = build_hermetic_compact(tmp_path, as_of=AS_OF)
    activate_hermetic_compact(monkeypatch, compact, manifest)
    monkeypatch.setattr(sys.modules[__name__], "COMPACT_DIR", compact)

def test_operator_scope_is_fixed_compact_root() -> None:
    from core.research_relationship_study import TRUSTED_COMPACT_ROOT
    from webapp.routes import research_desk as operator

    scope = operator.operator_relationship_study_scope()
    assert set(scope) == {"compact_dir"}
    assert Path(scope["compact_dir"]).resolve() == COMPACT_DIR.resolve()
    assert Path(scope["compact_dir"]).resolve() == TRUSTED_COMPACT_ROOT


def test_operator_testclient_returns_five_name_pairs_and_spy_residual_unknown() -> None:
    if not (REPO_ROOT / "data" / "eodhd" / "compact" / "eod").is_dir():
        client = _operator_client(authenticated=True)
        five = client.get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF})
        assert five.status_code == 200
        payload = five.json()["data"]
        assert payload["status"] in {"ok", "partial"}
        assert payload["pin_state"] == "ok"
        assert len(payload["pairs"]) == 10
        return
    client = _operator_client(authenticated=True)
    probe = client.get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF}).json()["data"]
    if probe.get("pin_state") == "data_refreshed_reverify_required":
        assert probe["status"] == "rejected"
        assert probe["reason"] == "data_refreshed_reverify_required"
        assert probe["reverify_required"] is True
        assert probe["pairs"] == []
        return
    client = _operator_client(authenticated=True)
    missing = client.get(ROUTE)
    assert missing.status_code == 422

    five = client.get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF})
    assert five.status_code == 200
    payload = five.json()["data"]
    dumped = json.dumps(payload)
    _assert_envelope(payload, audience="operator", authorized=True, authorization="operator")
    assert payload["schema_id"] == "research_relationship_study_v1"
    assert payload["as_of"] == AS_OF
    assert payload["tickers"] == ["AAPL", "NVDA", "CVX", "CAT", "WMT"]
    assert payload["status"] == "ok"
    assert payload["reason"] is None
    assert payload["universe"]["allowlist"] == REVIEWED
    assert payload["universe"]["accepted_universe"] == REVIEWED
    assert "liquid_issuers" not in payload["universe"]
    assert payload["renderer"]["universe"]["allowlist"] == REVIEWED
    assert "liquid_issuers" not in payload["renderer"]["universe"]
    assert "MSFT" not in dumped
    assert payload["trade_rank"] is False
    assert payload["causal_claim"] is False
    assert payload["promotion"] is False
    pairs = _pair_map(payload)
    assert len(payload["pairs"]) == 10
    for key, (raw, residual, down) in FIVE_PAIRS.items():
        pair = pairs[key]
        assert pair["raw"]["status"] == "measured"
        assert pair["residual"]["status"] == "measured"
        assert pair["down_market"]["status"] == "measured"
        assert pair["raw"]["n"] == 252
        assert pair["residual"]["n"] == 252
        assert pair["down_market"]["n"] == 127
        assert pair["raw"]["value"] == raw
        assert pair["residual"]["value"] == residual
        assert pair["down_market"]["value"] == down
    _assert_no_secret_paths(dumped)

    six = client.get(ROUTE, params={"tickers": SIX, "as_of": AS_OF}).json()["data"]
    assert six["status"] == "partial"
    assert six["tickers"] == REVIEWED
    spy_pairs = [
        pair for pair in six["pairs"] if "SPY" in {pair.get("left"), pair.get("right"), pair.get("a"), pair.get("b")}
    ]
    assert spy_pairs
    for pair in spy_pairs:
        assert pair["residual"]["value"] is None
        assert pair["residual"]["status"] == "constant_series"
        assert pair["residual"]["reason"] == "near_constant_residual"
    assert "MSFT" not in json.dumps(six)
    _assert_no_secret_paths(json.dumps(six))


@pytest.mark.raw_auth
def test_operator_testclient_rejects_missing_credentials() -> None:
    denied = _operator_client(authenticated=False).get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF})
    assert denied.status_code in {401, 403, 503}
    assert "0.11528998101267472" not in denied.text


def test_operator_invalid_params_fail_closed_before_filesystem(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    from webapp.routes import research_desk as operator

    probes: list[str] = []

    def _boom_scope() -> dict[str, str]:
        probes.append("scope")
        raise AssertionError("invalid ticker or cutoff must not touch compact scope")

    monkeypatch.setattr(operator, "operator_relationship_study_scope", _boom_scope)
    original_os_lstat = os.lstat

    def _guard_os_lstat(path: Any, *args: Any, **kwargs: Any) -> Any:
        text = str(path).replace("\\", "/").lower()
        if "/data/eodhd/compact" in text or text.endswith(".parquet"):
            probes.append(text)
            raise AssertionError("invalid ticker or cutoff must not lstat compact sources")
        return original_os_lstat(path, *args, **kwargs)

    monkeypatch.setattr(os, "lstat", _guard_os_lstat)
    client = _operator_client(authenticated=True)

    bad = client.get(ROUTE, params={"tickers": FIVE, "as_of": "2026-12-29T00:00:00"})
    bad_payload = bad.json()["data"]
    assert bad_payload["status"] == "invalid"
    assert bad_payload["reason"] == "invalid_as_of"
    assert bad_payload["as_of"] is None
    _assert_closed_unmeasured(bad_payload)
    assert "2026-12-29T00:00:00" not in json.dumps(bad_payload)

    other = client.get(ROUTE, params={"tickers": "AAPL,MSFT", "as_of": AS_OF})
    other_payload = other.json()["data"]
    assert other_payload["status"] == "rejected"
    assert other_payload["reason"] == "ticker_not_reviewed"
    assert other_payload["tickers"] == []
    _assert_closed_unmeasured(other_payload)

    wrong = client.get(ROUTE, params={"tickers": FIVE, "as_of": "2026-12-28"})
    wrong_payload = wrong.json()["data"]
    assert wrong_payload["status"] == "invalid"
    assert wrong_payload["reason"] == "as_of_must_be_fixed_cutoff"
    _assert_closed_unmeasured(wrong_payload)

    extra = client.get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF, "compact_dir": "D:/tmp"})
    extra_payload = extra.json()["data"]
    assert extra_payload["reason"] == "unexpected_query_parameter"
    _assert_closed_unmeasured(extra_payload)
    assert "D:/tmp" not in json.dumps(extra_payload)

    duplicate = client.get(f"{ROUTE}?tickers={FIVE}&tickers=MSFT&as_of={AS_OF}")
    duplicate_payload = duplicate.json()["data"]
    assert duplicate_payload["reason"] == "unexpected_query_parameter"
    _assert_closed_unmeasured(duplicate_payload)
    assert "MSFT" not in json.dumps(duplicate_payload)

    duplicate_as_of = client.get(f"{ROUTE}?tickers={FIVE}&as_of={AS_OF}&as_of=2026-12-28")
    duplicate_as_of_payload = duplicate_as_of.json()["data"]
    assert duplicate_as_of_payload["reason"] == "unexpected_query_parameter"
    _assert_closed_unmeasured(duplicate_as_of_payload)
    assert probes == []


def test_operator_preserves_core_closed_hash_reason_without_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    def _closed_hash(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        return {
            "schema_id": "research_relationship_study_v1",
            "as_of": AS_OF,
            "status": "rejected",
            "reason": "flagged_hash_mismatch",
            "authorized": True,
            "tickers": [],
            "count": 0,
            "series": [],
            "pairs": [],
            "universe": {"allowlist": ["MSFT"], "liquid_issuers": ["MSFT"]},
        }

    monkeypatch.setattr("core.research_relationship_study.assemble_relationship_study", _closed_hash)
    payload = _operator_client(authenticated=True).get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF}).json()["data"]
    assert payload["status"] == "rejected"
    assert payload["reason"] == "flagged_hash_mismatch"
    assert payload["reason"] != "response_identity_mismatch"
    _assert_closed_unmeasured(payload)


def test_operator_wrong_source_fails_closed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from webapp.routes import research_desk as operator

    monkeypatch.setattr(
        operator,
        "operator_relationship_study_scope",
        lambda: {"compact_dir": str(tmp_path.resolve())},
    )
    payload = _operator_client(authenticated=True).get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF}).json()["data"]
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "compact_dir_unverified"
    _assert_closed_unmeasured(payload)


def test_tenant_testclient_denies_before_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    def _boom() -> dict[str, str]:
        raise AssertionError("tenant must not read operator relationship scope")

    monkeypatch.setattr("webapp.routes.research_desk.operator_relationship_study_scope", _boom)
    probes: list[str] = []
    original_os_lstat = os.lstat
    original_read = Path.read_bytes

    def _interesting(text: str) -> bool:
        lowered = text.replace("\\", "/").lower()
        return "/data/eodhd/compact" in lowered or lowered.endswith(".parquet") or "cik_map.csv" in lowered

    def _guard_os_lstat(path: Any, *args: Any, **kwargs: Any) -> Any:
        if _interesting(str(path)):
            probes.append(str(path))
            raise AssertionError("tenant must not lstat compact paths")
        return original_os_lstat(path, *args, **kwargs)

    def _guard_read(self: Path) -> bytes:
        if _interesting(str(self)):
            probes.append(str(self))
            raise AssertionError("tenant must not read compact bytes")
        return original_read(self)

    monkeypatch.setattr(os, "lstat", _guard_os_lstat)
    monkeypatch.setattr(Path, "read_bytes", _guard_read)

    payload = _tenant_client(authenticated=True).get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF}).json()["data"]
    _assert_envelope(payload, audience="tenant", authorized=False, authorization="not_authorized")
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_local_reads_forbidden"
    _assert_closed_unmeasured(payload)
    assert probes == []
    _assert_no_secret_paths(json.dumps(payload))
    tenant_src = TENANT.read_text(encoding="utf-8")
    helper = tenant_src.split("def _tenant_relationship_study_unavailable_payload")[1].split("@router.get")[0]
    assert "from core.research_relationship_study" not in helper
    assert "assemble_relationship_study" not in helper
    assert "operator_relationship_study_scope" not in helper


def test_owned_route_sources_stay_offline_and_do_not_import_live_main() -> None:
    operator = OPERATOR.read_text(encoding="utf-8")
    tenant = TENANT.read_text(encoding="utf-8")
    added_operator = operator.split("def operator_relationship_study_scope")[1]
    added_tenant = tenant.split("def _tenant_relationship_study_tickers")[1]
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
    assert "from core.research_relationship_study" not in added_tenant
    assert "operator_relationship_study_scope" not in added_tenant


@pytest.mark.raw_auth
def test_tenant_testclient_rejects_missing_credentials() -> None:
    denied = _tenant_client(authenticated=False).get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF})
    assert denied.status_code == 401
