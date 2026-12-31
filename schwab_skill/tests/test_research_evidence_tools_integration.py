"""Offline Research foundations and source-coverage integration. Direct routes, no HTTPX."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from core.research_foundations import SOURCE_CARDS, assemble_research_foundations
from core.research_source_coverage import ALLOWED_SCOPE_KEYS, build_research_source_coverage

SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_DIR.parent
OPERATOR = SKILL_DIR / "webapp" / "routes" / "research_desk.py"
TENANT = SKILL_DIR / "webapp" / "routes" / "tenant_research_desk.py"
PANEL = SKILL_DIR / "webapp" / "static" / "panels" / "researchDesk.js"


def _user() -> Any:
    return SimpleNamespace(id="tenant-a", email="tenant-a@example.test", auth_provider="supabase")


def test_operator_scope_is_allowlisted_and_repo_verified(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import research_desk as operator

    compact = REPO_ROOT / "data" / "eodhd" / "compact"
    assert operator._SOURCE_COVERAGE_CANDIDATES["compact_dir"] == compact
    scope = operator.operator_research_source_scope()
    assert scope
    assert set(scope) <= set(ALLOWED_SCOPE_KEYS)
    for key, raw in scope.items():
        path = Path(raw).resolve()
        path.relative_to(REPO_ROOT.resolve())
        if key in {"filing_intel_dir", "earnings_cache_path", "sp500_pit_path"}:
            path.relative_to(SKILL_DIR.resolve())
        if key.endswith("_path"):
            assert path.is_file()
        else:
            assert path.is_dir()
    assert ("compact_dir" in scope) is compact.is_dir()

    cached = tmp_path / "repo" / "compact"
    cached.mkdir(parents=True)
    monkeypatch.setitem(operator._SOURCE_COVERAGE_CANDIDATES, "compact_dir", cached)
    assert "compact_dir" not in operator.operator_research_source_scope()
    monkeypatch.setattr(operator, "_REPO_ROOT", tmp_path / "repo")
    assert operator.operator_research_source_scope() == {"compact_dir": str(cached.resolve())}


def test_operator_foundations_route_reads_allowlisted_skill_dir() -> None:
    from webapp.routes import research_desk as operator

    out = operator.research_foundations()
    assert out.ok is True
    payload = out.data or {}
    dumped = json.dumps(payload)
    direct = assemble_research_foundations(skill_dir=SKILL_DIR, audience="operator")
    assert payload["schema_id"] == "research_foundations_v1"
    assert payload["authorized"] is True
    assert payload["audience"] == "operator"
    assert payload["promotion"] is False
    assert payload["places_order"] is False
    assert payload["counts"]["annotated_sources"] == len(SOURCE_CARDS)
    assert payload["counts"]["annotated_sources"] == direct["counts"]["annotated_sources"]
    depths = {row["read_depth"] for row in payload["sources"]}
    assert depths <= {"full_read", "abstract", "citation_only"}
    assert "full_read" not in depths
    # A checkout without the operator's evidence ledger reports the count as unknown, never zero.
    ledger = SKILL_DIR / "research" / "out" / "prospective" / "evidence_ledger.json"
    assert payload["counts"]["evidence_events"] == (0 if ledger.is_file() else None)
    assert str(SKILL_DIR) not in dumped
    assert str(REPO_ROOT) not in dumped
    assert ".env" not in dumped


def test_operator_source_coverage_route_measures_local_caches() -> None:
    from webapp.routes import research_desk as operator

    operator._SOURCE_COVERAGE_CACHE.clear()
    out = operator.research_source_coverage()
    assert out.ok is True
    payload = out.data or {}
    dumped = json.dumps(payload)
    scope = operator.operator_research_source_scope()
    direct = build_research_source_coverage(
        data_scope=scope,
        audience="operator",
        as_of=date.today().isoformat(),
    )
    assert payload["schema_id"] == "research_source_coverage_v1"
    assert payload["authorized"] is True
    assert payload["audience"] == "operator"
    assert payload["as_of"] == date.today().isoformat()
    assert payload["predictive_validity"] is False
    assert payload["promotion"] is False
    assert payload["network"] is False
    assert payload["live_api"] is False
    assert payload["abspath_omitted"] is True
    impact = payload.get("impact_validation") or {}
    assert impact.get("status") == "not_run"
    assert impact.get("profit_factor") is None
    assert payload["counts"]["sources"] == direct["counts"]["sources"]
    assert payload["counts"]["checked"] == direct["counts"]["checked"]
    assert payload["counts"]["sources"] == len(payload["sources"])
    assert payload["counts"]["checked"] > 0
    compact = next(row for row in payload["sources"] if row["id"] == "eodhd_compact")
    direct_compact = next(row for row in direct["sources"] if row["id"] == "eodhd_compact")
    assert compact["coverage"] == direct_compact["coverage"]
    assert compact["status"] == direct_compact["status"]
    assert str(REPO_ROOT) not in dumped
    assert str(SKILL_DIR) not in dumped
    cached = operator.research_source_coverage()
    assert cached.ok is True
    assert cached.data["checked_at"] == payload["checked_at"]


def test_tenant_routes_fail_closed_without_operator_artifacts() -> None:
    from webapp.routes import tenant_research_desk as tenant

    foundations = tenant.tenant_research_foundations(user=cast(Any, _user()))
    coverage = tenant.tenant_research_source_coverage(user=cast(Any, _user()))
    assert foundations.ok is True
    assert coverage.ok is True
    assert foundations.data["status"] == "unavailable"
    assert foundations.data["reason"] == "tenant_scope_required"
    assert foundations.data["authorized"] is False
    assert foundations.data["sources"] == []
    assert coverage.data["status"] == "unavailable"
    assert coverage.data["reason"] == "tenant_scope_required"
    assert coverage.data["authorized"] is False
    blob = json.dumps(foundations.data) + json.dumps(coverage.data)
    assert str(SKILL_DIR) not in blob
    assert str(REPO_ROOT) not in blob
    assert "compact_dir" not in blob
    assert ".earnings_cache.json" not in blob
    assert foundations.data.get("plugin_live") is None
    assert coverage.data.get("counts", {}).get("checked") in {0, None}
    for row in coverage.data.get("sources") or []:
        assert row.get("checked") is False
        coverage_block = row.get("coverage") or {}
        assert coverage_block.get("file_count") in {None, 0} or "file_count" not in coverage_block


def test_owned_route_sources_stay_offline_and_path_closed() -> None:
    operator = OPERATOR.read_text(encoding="utf-8")
    tenant = TENANT.read_text(encoding="utf-8")
    panel = PANEL.read_text(encoding="utf-8")
    for blob in (operator, tenant, panel):
        assert "load_dotenv" not in blob
    new_operator = operator.split("def research_foundations")[1].split("def research_guide")[0]
    new_tenant = tenant.split("def tenant_research_foundations")[1].split("def tenant_research_guide")[0]
    for blob in (new_operator, new_tenant, panel):
        assert "DualSchwabAuth" not in blob
        assert "requests." not in blob
    assert '@router.get("/api/research-desk/foundations"' in operator
    assert '@router.get("/api/research-desk/source-coverage"' in operator
    assert 'assemble_research_foundations(skill_dir=SKILL_DIR, audience="operator")' in operator
    assert 'audience="operator"' in operator
    assert "data_scope=scope" in operator
    assert 'assemble_research_foundations(audience="tenant")' in tenant
    assert 'build_research_source_coverage(audience="tenant")' in tenant
    assert "skill_dir=" not in tenant.split("def tenant_research_foundations")[1].split("def tenant_research_guide")[0]
    assert "data_scope" not in tenant.split("def tenant_research_foundations")[1].split("def tenant_research_guide")[0]
    assert "operator_research_source_scope" not in tenant
    foundations_sig = operator.split("def research_foundations")[1].split("def research_source_coverage")[0]
    coverage_sig = operator.split("def research_source_coverage")[1].split("def research_guide")[0]
    assert "Query(" not in foundations_sig
    assert "Query(" not in coverage_sig
    assert "path:" not in foundations_sig
    assert "path:" not in coverage_sig
