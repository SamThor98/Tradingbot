"""Mounted candidate company operating-history route: operator GET and fail-closed tenant GET."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

SKILL_DIR = Path(__file__).resolve().parents[1]
ROUTE = "/api/research-desk/candidate-company-operating-history"
AS_OF = "2026-12-29"
FIRST5 = ("MSFT", "CAT", "AMZN", "AVGO", "AMD")
SHARD3 = ("META", "GOOGL", "WMT")
# Same resolution as core/cio_evidence_paths.py (deps slice; not on this branch yet):
# a non-empty TRADINGBOT_CIO_* env var wins, otherwise <repo>/data/cio_evidence/<name>.
REPO_ROOT = SKILL_DIR.parent
EVIDENCE_DIRS = {
    "TRADINGBOT_CIO_COMPANY_EXPANSION_DIR": "company_expansion",
    "TRADINGBOT_CIO_COMPANY_SHARDS_DIR": "company_shards",
    "TRADINGBOT_CIO_COMPANY_SHARD_ADAPTER_DIR": "company_shard_adapter",
}


def _evidence_root(env_name: str) -> Path:
    raw = (os.environ.get(env_name) or "").strip()
    return Path(raw) if raw else REPO_ROOT / "data" / "cio_evidence" / EVIDENCE_DIRS[env_name]


REVIEWED_ROOTS = {name: _evidence_root(name) for name in EVIDENCE_DIRS}


def _user() -> Any:
    return SimpleNamespace(id="tenant-a", email="tenant-a@example.test", auth_provider="supabase")


def _operator_client(*, authenticated: bool = True) -> TestClient:
    from webapp.routes import research_candidate_company_operating_history as route

    app = FastAPI()
    app.include_router(route.operator_router)
    if authenticated:
        app.dependency_overrides[route._require_api_key_if_set] = lambda: {"actor": "operator-test"}
    return TestClient(app)


def _tenant_client(*, authenticated: bool = True) -> TestClient:
    from webapp.routes import research_candidate_company_operating_history as route
    from webapp.security import get_current_user

    app = FastAPI()
    app.include_router(route.tenant_router)
    if authenticated:
        app.dependency_overrides[get_current_user] = _user
    else:

        def _deny() -> Any:
            raise HTTPException(status_code=401, detail="Missing authentication.")

        app.dependency_overrides[get_current_user] = _deny
    return TestClient(app)


def _align_dispatch_pins(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin the dispatch to the adapter files on this branch (the deps slice refreshes these pins)."""
    from core import research_candidate_history_dispatch as dispatch

    for prefix, path in (
        ("CANDIDATE_ADAPTER", dispatch.CANDIDATE_ADAPTER_FILE),
        ("SHARD_ADAPTER", dispatch.SHARD_ADAPTER_FILE),
    ):
        raw = path.read_bytes()
        monkeypatch.setattr(dispatch, f"{prefix}_SHA256", hashlib.sha256(raw).hexdigest())
        monkeypatch.setattr(dispatch, f"{prefix}_BYTES", len(raw))


def _point_roots(monkeypatch: pytest.MonkeyPatch, roots: dict[str, Path]) -> None:
    """Roots are resolved at import time, so patch the module attributes directly."""
    import core.research_candidate_company_operating_history as candidate
    import core.research_shard_company_operating_history as shard
    from core import research_candidate_history_dispatch as dispatch

    expansion = roots["TRADINGBOT_CIO_COMPANY_EXPANSION_DIR"]
    shards = roots["TRADINGBOT_CIO_COMPANY_SHARDS_DIR"]
    shard_adapter = roots["TRADINGBOT_CIO_COMPANY_SHARD_ADAPTER_DIR"]
    monkeypatch.setattr(candidate, "QUARANTINE_ROOT", expansion)
    monkeypatch.setattr(dispatch, "CANDIDATE_QUARANTINE_ROOT", expansion)
    monkeypatch.setattr(shard, "SOURCE_ROOT", shards)
    monkeypatch.setattr(shard, "ADAPTER_ROOT", shard_adapter)
    monkeypatch.setattr(dispatch, "SHARD_SOURCE_ROOT", shards)
    monkeypatch.setattr(dispatch, "SHARD_ADAPTER_ROOT", shard_adapter)


def _use_reviewed_roots(monkeypatch: pytest.MonkeyPatch) -> bool:
    if not all(path.is_dir() for path in REVIEWED_ROOTS.values()):
        return False
    _point_roots(monkeypatch, REVIEWED_ROOTS)
    return True


def test_operator_router_is_mounted_on_local_app_and_tenant_router_on_saas_app() -> None:
    main_src = (SKILL_DIR / "webapp" / "main.py").read_text(encoding="utf-8")
    saas_src = (SKILL_DIR / "webapp" / "main_saas.py").read_text(encoding="utf-8")
    assert "operator_router as candidate_history_operator_router" in main_src
    assert "app.include_router(candidate_history_operator_router)" in main_src
    assert "tenant_router as candidate_history_tenant_router" not in main_src
    assert "tenant_router as candidate_history_tenant_router" in saas_src
    assert "app.include_router(candidate_history_tenant_router)" in saas_src
    assert "candidate_history_operator_router" not in saas_src
    from webapp.routes import research_candidate_company_operating_history as route

    assert route.INTEGRATION_MOUNTED is True
    assert route.ROUTE_PATH == ROUTE


def test_operator_route_keeps_api_key_dependency() -> None:
    source = (SKILL_DIR / "webapp" / "routes" / "research_candidate_company_operating_history.py").read_text(
        encoding="utf-8"
    )
    assert "dependencies=[Depends(_require_api_key_if_set)]" in source


def test_operator_serves_eight_reviewed_companies_with_unknowns_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    _align_dispatch_pins(monkeypatch)
    if not _use_reviewed_roots(monkeypatch):
        pytest.skip("reviewed candidate evidence is not present at the resolved TRADINGBOT_CIO_* roots")
    client = _operator_client()
    total_quarters = 0
    for ticker in FIRST5 + SHARD3:
        out = client.get(ROUTE, params={"ticker": ticker, "as_of": AS_OF})
        assert out.status_code == 200
        payload = out.json()["data"]
        assert payload["ticker"] == ticker
        assert payload["audience"] == "operator"
        assert payload["authorization"] == "canonical_quarantine"
        assert payload["status"] in {"ok", "partial"}, payload.get("reason")
        assert payload["quarter_count"] == 12
        assert payload["promotion"] is False
        assert payload["pit_certified"] is False
        assert payload["backtest_eligible"] is False
        total_quarters += len(payload["quarters"])
        dumped = json.dumps(payload)
        assert "D:\\\\TradingBot" not in dumped and "D:/TradingBot" not in dumped
    assert total_quarters == 96

    cat = client.get(ROUTE, params={"ticker": "CAT", "as_of": AS_OF}).json()["data"]
    assert all((q.get("net_income") or {}).get("raw") is None for q in cat["quarters"])
    wmt = client.get(ROUTE, params={"ticker": "WMT", "as_of": AS_OF}).json()["data"]
    assert all((q.get("revenue") or {}).get("raw") is None for q in wmt["quarters"])


def test_operator_rejects_unreviewed_names_and_bad_queries_without_fallback() -> None:
    client = _operator_client()
    for ticker in ("AAPL", "NVDA", "CVX", "GOOG", "ASML", "../MSFT"):
        payload = client.get(ROUTE, params={"ticker": ticker, "as_of": AS_OF}).json()["data"]
        assert payload["quarters"] == []
        assert payload["ok"] is False
    wrong = client.get(ROUTE, params={"ticker": "MSFT", "as_of": "2026-12-28"}).json()["data"]
    assert wrong["reason"] == "as_of_not_reviewed_cutoff"
    assert wrong["quarters"] == []
    extra = client.get(ROUTE, params={"ticker": "MSFT", "as_of": AS_OF, "source_profile": "reviewed_live"}).json()[
        "data"
    ]
    assert extra["reason"] == "unexpected_query_parameter"
    assert extra["quarters"] == []


def test_operator_fails_closed_when_reviewed_evidence_is_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _align_dispatch_pins(monkeypatch)
    _point_roots(monkeypatch, {name: tmp_path / "missing" for name in REVIEWED_ROOTS})
    for ticker in ("MSFT", "META"):
        payload = _operator_client().get(ROUTE, params={"ticker": ticker, "as_of": AS_OF}).json()["data"]
        assert payload["ok"] is False
        assert payload["status"] in {"unavailable", "rejected", "invalid"}
        assert payload["quarters"] == []
        assert payload["receipts"] == []


def test_tenant_route_fails_closed_for_operator_data(monkeypatch: pytest.MonkeyPatch) -> None:
    _align_dispatch_pins(monkeypatch)
    _use_reviewed_roots(monkeypatch)
    client = _tenant_client()
    for ticker in FIRST5 + SHARD3:
        out = client.get(ROUTE, params={"ticker": ticker, "as_of": AS_OF})
        assert out.status_code == 200
        payload = out.json()["data"]
        assert payload["audience"] == "tenant"
        assert payload["authorized"] is False
        assert payload["reason"] == "tenant_local_reads_forbidden"
        assert payload["quarters"] == []
        assert payload["receipts"] == []
        assert payload["provenance"]["local_reads"] is False
        dumped = json.dumps(payload)
        assert "92279000000" not in dumped
        assert "64601000000" not in dumped


def test_tenant_route_requires_authentication() -> None:
    out = _tenant_client(authenticated=False).get(ROUTE, params={"ticker": "MSFT", "as_of": AS_OF})
    assert out.status_code == 401
