"""Offline tail-risk evidence route integration. Isolated TestClient, no main imports."""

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
ROUTE = "/api/research-desk/tail-risk-evidence"
REVIEWED = ["AAPL", "NVDA", "CVX", "CAT", "WMT"]
AAPL_WORST_CTC_60 = -3.0771851136911943
NVDA_DD_OBSERVED = -50.18475171376024
REVIEWED_HASHES = {
    "AAPL": "314922553aa73c3bc084f4342b89ba8724b08ff634d6d092586c791b1c527f93",
    "NVDA": "8b2f2c10db9651d4e7f20621cb6bd7ed7f2bf825d9e472180572d2cd2291d4d7",
    "CVX": "e1a734e06668c323ec7d6ad64752633d630a955d846b8966743df37e77c40cb7",
    "CAT": "c9ccbb878df2b90307e639df36fff903357505de39c18540d0e07c5a346ceaa8",
    "WMT": "c853356e138cb868644aa8ec2a33c897f314da5ee0ce1a56506afa3e3159c01f",
    "SPY": "f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94",
}
REVIEWED_CIK = {
    "AAPL": "0000320193",
    "NVDA": "0001045810",
    "CVX": "0000093410",
    "CAT": "0000018230",
    "WMT": "0000104169",
}
EXISTING_ROUTES = (
    "/api/research-desk/driver-studies",
    "/api/research-desk/cached-screener",
    "/api/research-desk/company-operating-history",
    "/api/research-desk/relationship-study",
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
    raise RuntimeError("network blocked in offline tail-risk integration test")


def _guarded_connect(self: socket.socket, address: Any) -> Any:
    if _is_loopback(address):
        return _ORIG_CONNECT(self, address)
    raise RuntimeError("network blocked in offline tail-risk integration test")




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
    assert payload["rows"] == []
    assert payload["benchmark"] is None
    assert payload["count"] is None
    assert payload["measured_count"] is None
    assert payload["forward_var"] is False
    assert payload["risk_capacity"] is False
    assert payload["order_size"] is False
    dumped = json.dumps(payload)
    assert '"count": 0' not in dumped
    assert '"measured_count": 0' not in dumped
    assert "MSFT" not in dumped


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


def _row_map(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(row.get("ticker")): row for row in payload["rows"]}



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
    assert "def research_tail_risk_evidence(" in operator
    assert "def tenant_research_tail_risk_evidence(" in tenant


def test_operator_route_is_authenticated_query_bounded_and_read_only() -> None:
    from webapp.routes import research_desk as operator

    source = OPERATOR.read_text(encoding="utf-8")
    params = inspect.signature(operator.research_tail_risk_evidence).parameters
    assert set(params) == {"request", "tickers", "as_of"}
    for name in ("path", "dir", "file", "scope", "compact_dir", "windows"):
        assert name not in params
    block = source.split("def research_tail_risk_evidence")[1]
    assert "assemble_tail_risk_evidence" in block
    assert "operator_tail_risk_evidence_scope()" in block
    assert block.index("_TAIL_RISK_AS_OF") < block.index("operator_tail_risk_evidence_scope()")
    assert block.index("_tail_risk_query_tickers") < block.index("operator_tail_risk_evidence_scope()")




@pytest.fixture(autouse=True)
def _hermetic_compact_when_absent(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    if (COMPACT_DIR / "eod").is_dir() and (COMPACT_DIR / "cik_map.csv").is_file():
        return
    from tests.fixtures.cio_route_fixtures import activate_hermetic_compact, build_hermetic_compact

    compact, manifest = build_hermetic_compact(tmp_path, as_of=AS_OF)
    activate_hermetic_compact(monkeypatch, compact, manifest)
    monkeypatch.setattr(sys.modules[__name__], "COMPACT_DIR", compact)

def test_operator_scope_is_fixed_compact_root() -> None:
    from core.research_tail_risk_evidence import TRUSTED_COMPACT_ROOT
    from webapp.routes import research_desk as operator

    scope = operator.operator_tail_risk_evidence_scope()
    assert set(scope) == {"compact_dir"}
    assert Path(scope["compact_dir"]).resolve() == COMPACT_DIR.resolve()
    assert Path(scope["compact_dir"]).resolve() == TRUSTED_COMPACT_ROOT


def test_operator_testclient_returns_five_names_and_spy_benchmark() -> None:
    if not (REPO_ROOT / "data" / "eodhd" / "compact" / "eod").is_dir():
        client = _operator_client(authenticated=True)
        five = client.get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF})
        assert five.status_code == 200
        payload = five.json()["data"]
        assert payload["status"] in {"ok", "partial"}
        assert payload["pin_state"] == "ok"
        assert len(payload["rows"]) == 5
        return
    client = _operator_client(authenticated=True)
    probe = client.get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF}).json()["data"]
    if probe.get("pin_state") == "data_refreshed_reverify_required":
        assert probe["status"] == "rejected"
        assert probe["reason"] == "data_refreshed_reverify_required"
        assert probe["reverify_required"] is True
        assert probe["rows"] == []
        return
    client = _operator_client(authenticated=True)
    missing = client.get(ROUTE)
    assert missing.status_code == 422

    five = client.get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF})
    assert five.status_code == 200
    payload = five.json()["data"]
    dumped = json.dumps(payload)
    _assert_envelope(payload, audience="operator", authorized=True, authorization="operator")
    assert payload["schema_id"] == "research_tail_risk_evidence_v1"
    assert payload["as_of"] == AS_OF
    assert payload["tickers"] == REVIEWED
    assert payload["status"] == "partial"
    assert payload["reason"] == "partial_coverage_or_stale"
    assert payload["forward_var"] is False
    assert payload["risk_capacity"] is False
    assert payload["order_size"] is False
    assert payload["alpha"] is False
    assert payload["promotion"] is False
    assert payload["price_basis"]["close_basis"] == "split_adjusted"
    assert payload["price_basis"]["open_basis"] == "split_adjusted"
    assert payload["price_basis"]["same_split_basis"] is True
    assert payload["price_basis"]["verified_from"] == "pinned_readme_and_build_summary"
    assert payload["price_basis"]["hashes_pinned"] is True
    assert payload["price_basis"]["overnight_usable"] is True
    benchmark = payload["benchmark"]
    assert benchmark["ticker"] == "SPY"
    assert benchmark["identity"]["basis"] == "benchmark_session_calendar"
    assert benchmark["identity"]["cik"] is None
    assert benchmark["provenance"]["sha256"] == REVIEWED_HASHES["SPY"]
    assert benchmark["provenance"]["relpath"] == "eod_extra/SPY.parquet"
    rows = _row_map(payload)
    assert list(rows) == REVIEWED
    for ticker in REVIEWED:
        row = rows[ticker]
        assert row["identity"]["cik"] == REVIEWED_CIK[ticker]
        assert row["identity"]["how"] in {"symbol+name", "name_exact"}
        assert row["price_basis"] == "split_adjusted_ohlc"
        assert row["provenance"]["sha256"] == REVIEWED_HASHES[ticker]
        assert row["provenance"]["price_basis"] == "split_adjusted_ohlc"
        window_252 = row["windows"]["sessions_252"]
        window_60 = row["windows"]["sessions_60"]
        assert window_252["close_to_close"]["n"] == 251
        assert window_252["close_to_close"]["worst_tail_n"] == 12
        assert window_252["close_to_close"]["tail_label"] == "worst 12 of 251"
        assert window_252["close_to_close"]["min_n"] == 200
        assert window_60["close_to_close"]["n"] == 59
        assert window_60["close_to_close"]["worst_tail_n"] == 2
        assert window_60["close_to_close"]["tail_label"] == "worst 2 of 59"
        assert window_60["close_to_close"]["min_n"] == 50
        assert window_60["declared_n_closes"] == 60
        assert window_60["declared_n_adjacent_returns"] == 59
        assert window_60["max_drawdown"]["scope"] == "longest_contiguous_segment"
        assert window_60["max_drawdown"]["whole_window"] is False
    aapl_60 = rows["AAPL"]["windows"]["sessions_60"]
    assert aapl_60["matched_close_sessions"] == 60
    assert aapl_60["close_to_close"]["worst"] == AAPL_WORST_CTC_60
    nvda_dd = rows["NVDA"]["windows"]["sessions_60"]["max_drawdown"]["max_drawdown_pct"]
    assert nvda_dd == NVDA_DD_OBSERVED
    assert rows["NVDA"]["windows"]["sessions_252"]["max_drawdown"]["max_drawdown_pct"] == NVDA_DD_OBSERVED
    _assert_no_secret_paths(dumped)


@pytest.mark.raw_auth
def test_operator_testclient_rejects_missing_credentials() -> None:
    denied = _operator_client(authenticated=False).get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF})
    assert denied.status_code in {401, 403, 503}
    assert "-3.0771851136911943" not in denied.text


def test_operator_invalid_params_fail_closed_before_filesystem(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    from webapp.routes import research_desk as operator

    probes: list[str] = []

    def _boom_scope() -> dict[str, str]:
        probes.append("scope")
        raise AssertionError("invalid ticker or cutoff must not touch compact scope")

    monkeypatch.setattr(operator, "operator_tail_risk_evidence_scope", _boom_scope)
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

    spy = client.get(ROUTE, params={"tickers": "AAPL,SPY", "as_of": AS_OF})
    spy_payload = spy.json()["data"]
    assert spy_payload["status"] == "rejected"
    assert spy_payload["reason"] == "ticker_not_reviewed"
    _assert_closed_unmeasured(spy_payload)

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
    assert probes == []


def test_operator_wrong_source_and_core_hash_reason(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from webapp.routes import research_desk as operator

    monkeypatch.setattr(
        operator,
        "operator_tail_risk_evidence_scope",
        lambda: {"compact_dir": str(tmp_path.resolve())},
    )
    wrong = _operator_client(authenticated=True).get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF}).json()["data"]
    assert wrong["status"] == "unavailable"
    assert wrong["reason"] == "compact_dir_unverified"
    _assert_closed_unmeasured(wrong)

    monkeypatch.setattr(operator, "operator_tail_risk_evidence_scope", lambda: {"compact_dir": str(COMPACT_DIR.resolve())})

    def _closed_hash(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        return {
            "schema_id": "research_tail_risk_evidence_v1",
            "as_of": AS_OF,
            "status": "rejected",
            "reason": "readme_hash_mismatch",
            "authorized": True,
            "tickers": [],
            "count": 0,
            "measured_count": 0,
            "rows": [],
            "benchmark": None,
        }

    monkeypatch.setattr("core.research_tail_risk_evidence.assemble_tail_risk_evidence", _closed_hash)
    hashed = _operator_client(authenticated=True).get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF}).json()["data"]
    assert hashed["status"] == "rejected"
    assert hashed["reason"] == "readme_hash_mismatch"
    assert hashed["reason"] != "response_identity_mismatch"
    _assert_closed_unmeasured(hashed)


def test_tenant_testclient_denies_before_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    def _boom() -> dict[str, str]:
        raise AssertionError("tenant must not read operator tail-risk scope")

    monkeypatch.setattr("webapp.routes.research_desk.operator_tail_risk_evidence_scope", _boom)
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
    helper = tenant_src.split("def _tenant_tail_risk_evidence_unavailable_payload")[1].split("@router.get")[0]
    assert "from core.research_tail_risk_evidence" not in helper
    assert "assemble_tail_risk_evidence" not in helper
    assert "operator_tail_risk_evidence_scope" not in helper


def test_owned_route_sources_stay_offline_and_do_not_import_live_main() -> None:
    operator = OPERATOR.read_text(encoding="utf-8")
    tenant = TENANT.read_text(encoding="utf-8")
    added_operator = operator.split("def operator_tail_risk_evidence_scope")[1]
    added_tenant = tenant.split("def _tenant_tail_risk_tickers")[1]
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
    assert "from core.research_tail_risk_evidence" not in added_tenant
    assert "operator_tail_risk_evidence_scope" not in added_tenant


@pytest.mark.raw_auth
def test_tenant_testclient_rejects_missing_credentials() -> None:
    denied = _tenant_client(authenticated=False).get(ROUTE, params={"tickers": FIVE, "as_of": AS_OF})
    assert denied.status_code == 401
