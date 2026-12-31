"""CIO code must import and degrade gracefully without local edge-discovery files.

Sam's local edge-discovery research (schwab_skill/research/edge_*.py and
research/cio_decision_evidence_swarm.py) is intentionally not committed. These
tests simulate a clean checkout or CI machine by blocking those imports in a
subprocess, then import every new CIO module and exercise the prospective views.
They also check that CIO modules no longer hard-code D:/TradingBot paths and that
the extracted prospective ledger helpers match the local ledger when it exists.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
REPO = SKILL.parent

NEW_CIO_MODULES = [
    "core.cio_evidence_paths",
    "core.decision_evidence",
    "core.decision_inbox",
    "core.driver_studies",
    "core.driver_study_cache",
    "core.driver_study_delivery",
    "core.driver_study_service",
    "core.driver_study_sources",
    "core.industry_study",
    "core.industry_total_return_evidence",
    "core.market_terrain",
    "core.prospective_evidence",
    "core.prospective_ledger_helpers",
    "core.prospective_readiness_adapter",
    "core.research_benchmark_qualification_evidence",
    "core.research_cached_screener",
    "core.research_candidate_company_operating_history",
    "core.research_candidate_history_dispatch",
    "core.research_company_operating_history",
    "core.research_data_repair_readiness",
    "core.research_desk",
    "core.research_foundations",
    "core.research_macro_sources",
    "core.research_relationship_study",
    "core.research_shard_company_operating_history",
    "core.research_source_coverage",
    "core.research_tail_risk_evidence",
    "core.research_watchlist_market_data",
    "core.valuation_workbook_sources",
    "webapp.routes.research_candidate_company_operating_history",
    "webapp.routes.research_desk",
    "webapp.routes.tenant_research_desk",
]

_CHILD = r"""
import importlib
import importlib.abc
import json
import sys
from pathlib import Path

BLOCKED_EXACT = {"research.cio_decision_evidence_swarm"}


def _blocked(name):
    return name in BLOCKED_EXACT or name == "research.edge" or name.startswith("research.edge_") or name.startswith("research.edge.")


class _BlockLocalResearch(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if _blocked(fullname):
            raise ModuleNotFoundError("blocked local research module: " + fullname, name=fullname)
        return None


sys.meta_path.insert(0, _BlockLocalResearch())
skill = Path(sys.argv[1])
sys.path.insert(0, str(skill))
modules = json.loads(sys.argv[2])
for name in modules:
    importlib.import_module(name)

from core.prospective_evidence import load_prospective_evidence
from core.prospective_readiness_adapter import EDGE_PROSPECTIVE_AVAILABLE, adapt_prospective_readiness

assert EDGE_PROSPECTIVE_AVAILABLE is False, "local edge modules were importable"
view = load_prospective_evidence(skill)
readiness = view["readiness"]
assert readiness["status"] == "unavailable", readiness.get("status")
assert readiness["reason"] == "prospective_edge_modules_unavailable", readiness.get("reason")
assert view["promotion"] is False
out = adapt_prospective_readiness({}, as_of=None)
assert out["status"] == "unavailable", out.get("status")

from webapp.routes import research_desk

resp = research_desk.research_prospective_evidence()
assert resp.ok is True, resp
resp2 = research_desk.research_prospective_readiness_audit()
assert resp2.ok is True, resp2
audit = resp2.data if isinstance(resp2.data, dict) else {}
assert audit.get("status") == "unavailable", audit.get("status")

leaked = sorted(m for m in sys.modules if _blocked(m))
assert not leaked, leaked
print("CLEAN_TREE_OK", len(modules))
"""


def _child_env(tmp_path: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("TRADINGBOT_CIO_")}
    env.pop("EODHD_COMPACT_DIR", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["DATABASE_URL"] = "sqlite:///" + (tmp_path / "clean_tree.db").as_posix()
    return env


def test_new_cio_modules_import_without_local_edge_research(tmp_path: Path) -> None:
    proc = subprocess.run(
        [sys.executable, "-B", "-c", _CHILD, str(SKILL), json.dumps(NEW_CIO_MODULES)],
        cwd=str(SKILL),
        env=_child_env(tmp_path),
        capture_output=True,
        text=True,
        timeout=240,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "CLEAN_TREE_OK" in proc.stdout


def test_cio_modules_do_not_hardcode_tradingbot_paths() -> None:
    offenders = []
    pattern = re.compile(r"[A-Za-z]:[\\/]+TradingBot", re.IGNORECASE)
    files = [SKILL / (m.replace(".", "/") + ".py") for m in NEW_CIO_MODULES]
    for path in files:
        if pattern.search(path.read_text(encoding="utf-8")):
            offenders.append(path.relative_to(SKILL).as_posix())
    assert offenders == []


def test_cio_evidence_paths_default_repo_relative_and_env_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from core import cio_evidence_paths as paths

    for env_name, _ in paths.EVIDENCE_DIRS.values():
        monkeypatch.delenv(env_name, raising=False)
    monkeypatch.delenv(paths.COMPACT_DIR_ENV, raising=False)
    monkeypatch.delenv(paths.COMPANYFACTS_ZIP_ENV, raising=False)

    for name in paths.EVIDENCE_DIRS:
        resolved = paths.evidence_dir(name)
        assert resolved.is_relative_to(REPO / "data" / "cio_evidence")
    assert paths.compact_dir() == REPO / "data" / "eodhd" / "compact"
    assert paths.companyfacts_zip() == REPO / "data" / "sec" / "companyfacts.zip"
    assert paths.frozen_company_history_core() == SKILL / "core" / "research_company_operating_history.py"

    monkeypatch.setenv("TRADINGBOT_CIO_SCREENER_DIR", str(tmp_path / "screener"))
    assert paths.evidence_dir("screener") == tmp_path / "screener"
    monkeypatch.setenv("TRADINGBOT_CIO_SCREENER_DIR", "   ")
    assert paths.evidence_dir("screener") == REPO / "data" / "cio_evidence" / "screener"


def test_company_history_adapters_use_configured_paths() -> None:
    from core import cio_evidence_paths as paths
    from core import research_candidate_company_operating_history as candidate
    from core import research_candidate_history_dispatch as dispatch
    from core import research_shard_company_operating_history as shard

    for module in (candidate, shard):
        assert module.COMPACT_DIR == paths.compact_dir()
        assert module.COMPANYFACTS_ZIP == paths.companyfacts_zip()
        assert module.FROZEN_CORE == paths.frozen_company_history_core()
    assert dispatch.COMPACT_DIR == candidate.COMPACT_DIR
    assert dispatch.COMPANYFACTS_ZIP == candidate.COMPANYFACTS_ZIP
    assert dispatch.FROZEN_CORE_PINNED == candidate.FROZEN_CORE


def _snapshot(ticker: str = "abc", **extra: object) -> dict[str, object]:
    row: dict[str, object] = {
        "ticker": ticker,
        "fiscal_period": "2026Q4",
        "estimate_eps": 1.25,
        "estimate_revenue": None,
        "eps_basis": "unknown",
        "source": "fixture",
        "snapshot_ts": "2026-12-30T01:00:00Z",
        "fixture": True,
    }
    row.update(extra)
    return row


def test_ledger_helpers_hash_selected_consensus_fields_only() -> None:
    from core import prospective_ledger_helpers as helpers

    base = _snapshot()
    hashed = helpers.hash_consensus_snapshot(base)
    body = {k: v for k, v in hashed.items() if k not in {"consensus_sha256", "vintage_id"}}
    assert set(body) == {
        "ticker",
        "fiscal_period",
        "estimate_eps",
        "estimate_revenue",
        "eps_basis",
        "source",
        "snapshot_ts",
        "fixture",
    }
    assert body["ticker"] == "ABC"
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    assert hashed["consensus_sha256"] == hashlib.sha256(raw).hexdigest()
    assert hashed["vintage_id"] == hashed["consensus_sha256"][:16]
    # Unrelated stored fields do not change the digest; receipt fields do.
    assert helpers.hash_consensus_snapshot(_snapshot(recorded_at="later"))["consensus_sha256"] == hashed["consensus_sha256"]
    assert helpers.hash_consensus_snapshot(_snapshot(actual_not_reported=True))["consensus_sha256"] != hashed["consensus_sha256"]


def test_ledger_helpers_receipt_verification_and_event_identity() -> None:
    from core import prospective_ledger_helpers as helpers

    calendar_row = {
        "symbol": "ABC",
        "year": 2026,
        "quarter": 4,
        "epsEstimate": 1.25,
        "epsActual": None,
        "actual_explicitly_null": True,
    }
    row = _snapshot(
        calendar_row=calendar_row,
        calendar_row_sha256=helpers.sha256_payload(calendar_row),
        observed_after_response=True,
        actual_not_reported=True,
    )
    row["consensus_sha256"] = helpers.hash_consensus_snapshot(row)["consensus_sha256"]
    assert helpers.snapshot_receipt_verified(row) is True
    tampered = dict(row, estimate_eps=9.0)
    assert helpers.snapshot_receipt_verified(tampered) is False
    assert helpers.snapshot_receipt_verified(_snapshot()) is False

    assert helpers.event_identity({"ticker": "abc", "capture_id": "cap-1"}) == ("ABC", "cap-1")
    ledger = {
        "events": [
            {"ticker": "ABC", "fiscal_period": "2026Q4", "status": "old"},
            {"ticker": "ABC", "capture_id": "cap-2", "status": "other"},
        ],
        "event_observations": [{"ticker": "abc", "fiscal_period": "2026Q4", "status": "new"}],
    }
    latest = {helpers.event_identity(r): r.get("status") for r in helpers.latest_events(ledger)}
    assert latest == {("ABC", "2026Q4"): "new", ("ABC", "cap-2"): "other"}
    assert ledger["events"][0]["status"] == "old"


_LOCAL_LEDGER = SKILL / "research" / "edge_prospective_ledger.py"


@pytest.mark.skipif(not _LOCAL_LEDGER.is_file(), reason="local prospective ledger module not present")
def test_extracted_helpers_match_local_ledger_module() -> None:
    from core import prospective_ledger_helpers as helpers

    sys.path.insert(0, str(SKILL))
    try:
        spec = importlib.util.spec_from_file_location("_local_edge_prospective_ledger", _LOCAL_LEDGER)
        assert spec is not None and spec.loader is not None
        local = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(local)
    finally:
        if sys.path and sys.path[0] == str(SKILL):
            sys.path.pop(0)

    rows = [_snapshot(), _snapshot("xyz", actual_not_reported=True, calendar_row={"symbol": "XYZ"})]
    for row in rows:
        assert helpers.hash_consensus_snapshot(row) == local.hash_consensus_snapshot(row)
        assert helpers.snapshot_receipt_verified(row) == local.snapshot_receipt_verified(row)
    ledger: dict[str, list[dict[str, str]]] = {
        "events": [{"ticker": "ABC", "capture_id": "c1"}, {"ticker": "ABC", "fiscal_period": "2026Q4"}],
        "event_observations": [{"ticker": "ABC", "fiscal_period": "2026Q4", "status": "obs"}],
    }
    assert helpers.latest_events(ledger) == local.latest_events(ledger)
    for event in ledger["events"]:
        assert helpers.event_identity(event) == local.event_identity(event)
