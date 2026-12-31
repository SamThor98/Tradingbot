"""Offline source contract for Research Guide and Edge wiki copy (wave 4).

The live guide builder is not in core/research_desk.py. These tests read disk
sources only. They do not import FastAPI apps, call HTTP, or load .env.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SKILL_DIR.parent
CORE_DESK = SKILL_DIR / "core" / "research_desk.py"
LOCAL_ROUTE = SKILL_DIR / "webapp" / "routes" / "research_desk.py"
TENANT_ROUTE = SKILL_DIR / "webapp" / "routes" / "tenant_research_desk.py"
ROUTER_JS = SKILL_DIR / "webapp" / "static" / "modules" / "router.js"
WIKI_DESK = REPO_ROOT / "wiki" / "research-desk.md"
WIKI_ROUTES = REPO_ROOT / "wiki" / "frontend-route-contract.md"

GUIDE_STEP_IDS = ("brief", "map", "sectors", "screener", "company", "notes", "edge", "inbox")
EDGE_ALIASES = ("edge", "research-edge")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _function_names(path: Path) -> set[str]:
    tree = ast.parse(_read(path), filename=str(path))
    return {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}


def _guide_function_source(path: Path) -> str:
    src = _read(path)
    tree = ast.parse(src, filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "research_guide":
            return ast.get_source_segment(src, node) or ""
    raise AssertionError(f"research_guide() missing from {path}")


def test_core_research_desk_has_no_guide_builder() -> None:
    names = _function_names(CORE_DESK)
    assert "research_guide" not in names
    assert "build_guide" not in names
    assert "build_research_guide" not in names
    core_src = _read(CORE_DESK)
    assert "research-guide" not in core_src
    assert "/api/research-desk/guide" not in core_src


def test_guide_builder_includes_edge_on_local_route() -> None:
    names = _function_names(LOCAL_ROUTE)
    assert "research_guide" in names
    src = _read(LOCAL_ROUTE)
    assert '@router.get("/api/research-desk/guide"' in src
    guide_src = _guide_function_source(LOCAL_ROUTE)
    assert '"read_only": True' in guide_src
    for step_id in GUIDE_STEP_IDS:
        assert f'"id": "{step_id}"' in guide_src
    assert '"id": "edge"' in guide_src
    assert "prospective evidence" in guide_src.lower()
    assert "/?screen=research&section=edge" in guide_src
    assert "UNMEASURED is not a pass" in guide_src
    assert "Tenant historical and prospective evidence are unavailable" in guide_src


def test_tenant_guide_reuses_local_builder() -> None:
    src = _read(TENANT_ROUTE)
    assert "def tenant_research_guide" in src
    assert "from .research_desk import research_guide" in src
    assert '@router.get("/api/research-desk/guide"' in src


def test_frozen_edge_and_guide_aliases_remain() -> None:
    router = _read(ROUTER_JS)
    assert '"research-guide": "researchGuideSection"' in router
    assert 'edge: "researchEdgeSection"' in router
    assert '"research-edge": "researchEdgeSection"' in router
    wiki = _read(WIKI_ROUTES)
    assert "`research-guide`" in wiki
    assert "`researchGuideSection`" in wiki
    assert "`edge`, `research-edge`" in wiki
    assert "`researchEdgeSection`" in wiki
    desk = _read(WIKI_DESK)
    assert "`edge`, `research-edge`" in desk
    assert "`research-guide`" in desk


def test_route_wiki_no_longer_says_historical_only() -> None:
    wiki = _read(WIKI_ROUTES)
    assert "stored edge-discovery dossier" not in wiki
    assert "historical discovery dossier and prospective evidence" in wiki
    assert "not historical-only" in wiki
    assert "?section=edge" in wiki
    assert "?section=research-edge" in wiki
    assert "#researchEdgeSection" in wiki


def test_wiki_separates_historical_diagnostic_from_prospective_readiness() -> None:
    desk = _read(WIKI_DESK)
    routes = _read(WIKI_ROUTES)
    combined = desk + "\n" + routes
    assert "no_survivor" in combined
    assert "no_credible_alpha" in desk
    assert "diagnostic" in combined
    assert "not a holdout" in combined
    assert "data-readiness" in combined
    assert "UNMEASURED" in combined
    assert "not a pass" in combined
    assert "not a promotion" in combined or "not promotion" in combined
    assert "regime_v2_only" in desk


def test_wiki_zero_versus_unknown_and_operator_tenant_scope() -> None:
    desk = _read(WIKI_DESK)
    routes = _read(WIKI_ROUTES)
    combined = desk + "\n" + routes
    assert re.search(r"stored zero prints `0`", combined, flags=re.IGNORECASE)
    assert "Unknown" in combined
    assert "malformed" in combined
    assert "operator ledger" in combined
    assert "tenant" in combined.lower()
    assert "unavailable" in combined
    assert "does not read" in combined


def test_wiki_records_guide_and_aliases() -> None:
    desk = _read(WIKI_DESK)
    routes = _read(WIKI_ROUTES)
    combined = desk + "\n" + routes
    assert "webapp/routes/research_desk.py" in combined
    assert "research_guide()" in combined
    assert "core/research_desk.py" in combined
    assert "measured-versus-unmeasured Edge step" in desk
    assert "?section=edge" in desk
    assert "?section=research-edge" in desk
    assert "places an order" in desk
    assert "do not promote" in desk.lower() or "does not promote" in desk.lower() or "not a promotion" in desk


def test_concurrent_research_desk_wiki_hunks_preserved() -> None:
    desk = _read(WIKI_DESK)
    assert "tickers_requested" in desk
    assert "cycle-2 dossier only" in desk
    assert "Cycle-4 diagnostic artifacts are not loaded" in desk
    assert "Tenant `GET /api/scan/status?view=summary` now slims `last_scan` the same way." in desk
    assert "peeks the health-deep cache" in desk
