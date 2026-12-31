"""Offline Research market-terrain and valuation integration. Direct routes, no HTTPX."""

from __future__ import annotations

import json
import socket
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from cio_evidence_support import write_price_cache

SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_DIR.parent
OPERATOR = SKILL_DIR / "webapp" / "routes" / "research_desk.py"
TENANT = SKILL_DIR / "webapp" / "routes" / "tenant_research_desk.py"
PANEL = SKILL_DIR / "webapp" / "static" / "panels" / "researchDesk.js"
APP_JS = SKILL_DIR / "webapp" / "static" / "app.js"
INDEX = SKILL_DIR / "webapp" / "static" / "index.html"
AS_OF = "2026-12-29"


class _BlockedDotenv:
    def __getattr__(self, name: str) -> Any:
        raise RuntimeError(f"dotenv blocked: {name}")

    def load_dotenv(self, *_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("dotenv blocked")


def _block_network(*_args: Any, **_kwargs: Any) -> Any:
    raise RuntimeError("network blocked in offline research integration test")




def _user() -> Any:
    return SimpleNamespace(id="tenant-a", email="tenant-a@example.test", auth_provider="supabase")



@pytest.fixture(autouse=True)
def _isolate_network_and_dotenv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket.socket, "connect", _block_network)
    monkeypatch.setattr(socket, "create_connection", _block_network)
    monkeypatch.setitem(sys.modules, "dotenv", _BlockedDotenv())


@pytest.fixture
def source_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Temp repo root holding an empty compact cache that the operator routes accept."""
    from webapp.routes import research_desk as operator

    assert operator._SOURCE_COVERAGE_CANDIDATES["compact_dir"] == REPO_ROOT / "data" / "eodhd" / "compact"
    assert operator._SOURCE_COVERAGE_CANDIDATES["sec_dir"] == REPO_ROOT / "data" / "sec"
    (tmp_path / "compact").mkdir()
    monkeypatch.setattr(operator, "_REPO_ROOT", tmp_path)
    monkeypatch.setitem(operator._SOURCE_COVERAGE_CANDIDATES, "compact_dir", tmp_path / "compact")
    monkeypatch.setitem(operator._SOURCE_COVERAGE_CANDIDATES, "sec_dir", tmp_path / "sec")
    return tmp_path


def test_operator_terrain_scope_is_fixed_compact_dir_only(source_root: Path) -> None:
    from webapp.routes import research_desk as operator

    (source_root / "sec").mkdir()
    assert operator.operator_market_terrain_scope() == {"compact_dir": str((source_root / "compact").resolve())}


def test_operator_market_terrain_reads_cached_eleven_sectors_and_seven_themes(source_root: Path) -> None:
    from core.driver_study_sources import SECTOR_ETF_TICKERS, THEME_PROXY_TICKERS
    from core.market_terrain import build_market_terrain_payload
    from webapp.routes import research_desk as operator

    write_price_cache(source_root / "compact", (*SECTOR_ETF_TICKERS, *THEME_PROXY_TICKERS))
    operator._MARKET_TERRAIN_CACHE.clear()
    out = operator.research_market_terrain(horizon=1, selected=None, as_of=AS_OF)
    assert out.ok is True
    payload = out.data or {}
    dumped = json.dumps(payload)
    scope = operator.operator_market_terrain_scope()
    direct = build_market_terrain_payload(
        AS_OF,
        scope,
        audience="operator",
        horizon=1,
        selected=None,
        include_themes=True,
    )
    assert payload["schema_id"] == "market_terrain_v1"
    assert payload["authorized"] is True
    assert payload["audience"] == "operator"
    assert payload["horizon_sessions"] == 1
    assert payload["price_only"] is True
    assert payload["forecast"] is False
    assert payload["alpha_claim"] is False
    assert payload["trade_recommendation"] is False
    assert payload["promotion"] is False
    assert len(payload["sectors"]) == 11
    assert len(payload["themes"]) == 7
    assert payload["counts"]["sector_etfs"] == 11
    assert payload["counts"]["theme_etfs"] == 7
    assert payload["counts"]["sector_measured"] == direct["counts"]["sector_measured"]
    assert payload["counts"]["theme_measured"] == direct["counts"]["theme_measured"]
    assert payload["counts"]["sector_measured"] == 11
    assert payload["counts"]["theme_measured"] == 7
    encoded = json.dumps(payload, separators=(",", ":"))
    assert 30000 <= len(encoded) <= 45000
    assert str(REPO_ROOT) not in dumped
    assert str(SKILL_DIR) not in dumped
    assert "compact_dir" not in dumped
    assert ".env" not in dumped
    cached = operator.research_market_terrain(horizon=1, selected=None, as_of=AS_OF)
    assert cached.ok is True
    assert cached.data["as_of"] == payload["as_of"]
    assert cached.data["window"] == payload["window"]


def test_operator_market_terrain_rejects_bad_horizon_and_unlisted_selected(source_root: Path) -> None:
    from core.driver_study_sources import SECTOR_ETF_TICKERS
    from webapp.routes import research_desk as operator

    write_price_cache(source_root / "compact", SECTOR_ETF_TICKERS)
    bad_horizon = operator.research_market_terrain(horizon=2, selected=None, as_of=AS_OF)
    assert bad_horizon.ok is False
    unlisted = operator.research_market_terrain(horizon=1, selected="AAPL", as_of=AS_OF)
    assert unlisted.ok is False
    allowed = operator.research_market_terrain(horizon=5, selected="XLE", as_of=AS_OF)
    assert allowed.ok is True
    assert allowed.data["horizon_sessions"] == 5
    assert allowed.data["selected"]["ticker"] == "XLE"


def test_tenant_market_terrain_fail_closed_without_operator_artifacts() -> None:
    from webapp.routes import tenant_research_desk as tenant

    out = tenant.tenant_research_market_terrain(
        horizon=1,
        selected="XLE",
        as_of=AS_OF,
        user=cast(Any, _user()),
    )
    assert out.ok is True
    payload = out.data or {}
    blob = json.dumps(payload)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_scope_required"
    assert payload["authorized"] is False
    assert payload["sectors"] == []
    assert payload["themes"] == []
    assert str(REPO_ROOT) not in blob
    assert str(SKILL_DIR) not in blob
    assert "compact_dir" not in blob
    assert "eodhd" not in blob


def test_operator_valuation_prefill_scope_is_fixed_local_sources(source_root: Path) -> None:
    from webapp.routes import research_desk as operator

    compact = str((source_root / "compact").resolve())
    assert operator.operator_valuation_prefill_scope() == {"compact_dir": compact}
    facts = source_root / "sec" / "companyfacts.zip"
    facts.parent.mkdir()
    facts.write_bytes(b"synthetic")
    assert operator.operator_valuation_prefill_scope() == {
        "compact_dir": compact,
        "companyfacts_zip": str(facts.resolve()),
    }


def test_operator_valuation_prefill_allowlist_and_no_path_query() -> None:
    from webapp.routes import research_desk as operator

    operator._VALUATION_PREFILL_CACHE.clear()
    rejected = operator.research_valuation_prefill(ticker="ZZZZ", as_of=AS_OF)
    assert rejected.ok is False
    missing = operator.research_valuation_prefill(ticker="", as_of=AS_OF)
    assert missing.ok is False
    out = operator.research_valuation_prefill(ticker="AAPL", as_of=AS_OF)
    assert out.ok is True
    payload = out.data or {}
    dumped = json.dumps(payload)
    assert payload["schema_id"] == "valuation_workbook_sources_v1"
    assert payload["ticker"] == "AAPL"
    assert payload["as_of"] == AS_OF
    assert payload.get("assumptions") is None
    assert payload.get("valuation") is None
    assert payload.get("recommendation") is None
    assert str(REPO_ROOT) not in dumped
    assert str(SKILL_DIR) not in dumped
    assert str(REPO_ROOT / "data" / "sec" / "companyfacts.zip") not in dumped
    source = OPERATOR.read_text(encoding="utf-8")
    prefill_sig = source.split("def research_valuation_prefill")[1]
    assert "path:" not in prefill_sig
    assert "Query(" in prefill_sig


@pytest.mark.skipif(
    not (REPO_ROOT / "data" / "sec" / "companyfacts.zip").is_file(), reason="SEC companyfacts.zip is absent"
)
def test_operator_valuation_prefill_nvda_uses_fiscal_2026_revenue() -> None:
    from webapp.routes import research_desk as operator

    operator._VALUATION_PREFILL_CACHE.clear()
    out = operator.research_valuation_prefill(ticker="NVDA", as_of=AS_OF)
    assert out.ok is True
    payload = out.data or {}
    revenue = (payload.get("candidates") or {}).get("baseRevenue") or {}
    provenance = revenue.get("provenance") or {}
    assert payload["ticker"] == "NVDA"
    assert payload["as_of"] == AS_OF
    assert revenue.get("status") == "measured"
    assert provenance.get("tag") == "Revenues"
    assert provenance.get("end") == "2026-01-25"
    assert provenance.get("filed") == "2026-02-25"
    assert provenance.get("accn") == "0001045810-26-000021"
    assert provenance.get("fy") == 2026
    assert provenance.get("end") != "2022-01-30"
    assert revenue.get("raw") == 215938000000
    host_apply = payload.get("host_apply") or {}
    assert host_apply.get("automatic_workbook_write") is False
    assert host_apply.get("share_auto_apply") is False
    cover = (payload.get("candidates") or {}).get("coverShares") or {}
    assert cover.get("auto_apply") is False
    assert (payload.get("share_price_basis") or {}).get("mismatch") is True


def test_tenant_valuation_prefill_fail_closed_without_operator_artifacts() -> None:
    from webapp.routes import tenant_research_desk as tenant

    out = tenant.tenant_research_valuation_prefill(
        ticker="AAPL",
        as_of=AS_OF,
        user=cast(Any, _user()),
    )
    assert out.ok is True
    payload = out.data or {}
    blob = json.dumps(payload)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_local_reads_forbidden"
    assert payload["authorized"] is False
    assert payload["candidates"] == {}
    assert str(REPO_ROOT) not in blob
    assert "companyfacts" not in blob
    assert "compact_dir" not in blob


def test_owned_route_sources_stay_offline_and_path_closed() -> None:
    operator = OPERATOR.read_text(encoding="utf-8")
    tenant = TENANT.read_text(encoding="utf-8")
    panel = PANEL.read_text(encoding="utf-8")
    html = INDEX.read_text(encoding="utf-8")
    for blob in (operator, tenant, panel):
        assert "load_dotenv" not in blob
    new_operator = operator.split("def research_market_terrain")[1]
    new_tenant = tenant.split("def tenant_research_market_terrain")[1]
    for blob in (new_operator, new_tenant, panel):
        assert "DualSchwabAuth" not in blob
        assert "requests." not in blob
    assert '@router.get("/api/research-desk/market-terrain"' in operator
    assert '@router.get("/api/research-desk/valuation-prefill"' in operator
    assert "operator_market_terrain_scope" in operator
    assert 'audience="operator"' in operator
    assert "include_themes=True" in operator
    assert 'build_market_terrain_payload(cutoff, audience="tenant"' in tenant
    assert 'assemble_valuation_prefill(symbol, cutoff, None, audience="tenant")' in tenant
    assert "operator_research_source_scope" not in tenant
    assert "operator_market_terrain_scope" not in tenant
    assert "operator_valuation_prefill_scope" not in tenant
    terrain_sig = operator.split("def research_market_terrain")[1].split("def operator_valuation_prefill_scope")[0]
    assert "path:" not in terrain_sig
    assert 'id="pricingModelSection"' in html
    assert 'id="researchMarketTerrainSection"' in html
    assert 'id="researchValuationWorkbookSection"' in html
    app = APP_JS.read_text(encoding="utf-8")
    assert "researchMarketTerrainSection" not in app
    assert date.fromisoformat(AS_OF).isoformat() == AS_OF
