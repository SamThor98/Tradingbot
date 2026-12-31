"""Independent benchmark qualification evidence: fail-closed tenant, hashes, no network."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from core import research_benchmark_qualification_evidence as evidence
from core.research_benchmark_qualification_evidence import (
    AS_OF,
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    PINNED_FILES,
    REVIEWED_DIGESTS,
    SCHEMA_ID,
    STATUS_BLOCKED,
    STATUS_FAIL_CLOSED,
    STATUS_UNAVAILABLE,
    build_research_benchmark_qualification_evidence,
    canonical_benchmark_root,
    compact_research_benchmark_qualification_diagnostic,
    research_benchmark_qualification_evidence_contract,
)

SRC = Path(__file__).resolve().parents[1] / "core" / "research_benchmark_qualification_evidence.py"
ACTUAL_ROOT = evidence.CANONICAL_ROOT


def _copy_quarantine(dest: Path) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    for relpath in PINNED_FILES.values():
        source = ACTUAL_ROOT / relpath
        target = dest / relpath
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    return dest


def _scope(root: Path) -> dict[str, str]:
    return {"benchmark_independent_dir": str(root)}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_contract_stays_unqualified_and_offline() -> None:
    contract = research_benchmark_qualification_evidence_contract()
    assert contract["schema_id"] == SCHEMA_ID
    assert contract["tenant_reads_disk"] is False
    assert contract["network"] is False
    assert contract["promotion"] is False
    assert contract["alpha_claim"] is False
    assert contract["qualification"] is False
    assert contract["tolerance_waived"] is False
    assert contract["as_of"] == AS_OF


def test_tenant_fail_closed_without_disk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    reads: list[str] = []

    def boom(*_args: object, **_kwargs: object) -> None:
        reads.append("io")
        raise AssertionError("tenant must not read disk")

    monkeypatch.setattr(evidence, "_read_regular_file", boom)
    monkeypatch.setattr(evidence, "_plain_existing_dir", boom)
    payload = build_research_benchmark_qualification_evidence(
        audience=AUDIENCE_TENANT,
        evidence_scope=_scope(tmp_path),
        fixture_mode=True,
        snapshot={"nav": 1},
    )
    assert reads == []
    assert payload["status"] == STATUS_FAIL_CLOSED
    assert payload["reason"] == "tenant_fail_closed"
    assert payload["authorized"] is False
    assert payload["promotion"] is False
    assert payload["same_window_returns"] is None
    dumped = json.dumps(payload)
    assert "1442" not in dumped
    assert "338.10" not in dumped


@pytest.mark.skipif(not ACTUAL_ROOT.is_dir(), reason="independent benchmark quarantine is absent")
def test_actual_operator_evidence_stays_blocked() -> None:
    payload = build_research_benchmark_qualification_evidence(
        audience=AUDIENCE_OPERATOR,
        evidence_scope=_scope(canonical_benchmark_root()),
        as_of=AS_OF,
    )
    dumped = json.dumps(payload)
    diagnostic = compact_research_benchmark_qualification_diagnostic(payload)
    assert payload["ok"] is True
    assert payload["status"] == STATUS_BLOCKED
    assert payload["promotion"] is False
    assert payload["alpha_claim"] is False
    assert payload["qualification"] is False
    assert payload["certification"] is False
    assert payload["tolerance_waived"] is False
    assert payload["nav_economic_corroboration"]["coverage_label"] == "1442/1443"
    assert payload["nav_economic_corroboration"]["qualifies_daily_market"] is False
    assert payload["daily_market_qualification"]["qualified"] is False
    assert payload["daily_market_qualification"]["confirmed_closes"] == 3
    assert payload["daily_market_qualification"]["missing_sessions"] == 1440
    assert payload["missing_market"]["blocked"] is True
    assert payload["lean_strict"]["matched_distribution_events"] == 25
    assert payload["lean_strict"]["strict_failures"] == 12
    assert payload["lean_strict"]["waived"] is False
    assert payload["same_window_returns"]["base_close_date"] == "2015-01-02"
    assert payload["same_window_returns"]["first_return_date"] == "2015-01-05"
    assert payload["same_window_returns"]["end"] == "2026-12-28"
    assert payload["same_window_returns"]["nav_cash_reinvested_growth_pct"] == pytest.approx(338.0967122654897)
    assert payload["same_window_returns"]["market_cash_reinvested_growth_pct"] == pytest.approx(338.1212747509369)
    assert payload["lean_strict"]["failures_source"] == "reviewed_manifest"
    assert payload["lean_strict"]["freshly_recomputed_from_raw"] is False
    assert payload["official_market_closes"][2]["close_loaded_from"] == "pinned_market_flags"
    assert payload["official_market_closes"][2]["freshly_recomputed_from_raw_product_data"] is False
    assert [row["date"] for row in payload["official_market_closes"]] == [
        "2026-07-01",
        "2026-07-02",
        "2026-12-28",
    ]
    assert payload["official_market_closes"][0]["close"] == 745.76
    assert payload["hash_checks"]["verified"] == len(PINNED_FILES) == 18
    assert payload["hash_checks"]["expected"] == 18
    assert payload["source_clocks"]["ssga_navhist_spy"]["retrieved_at_utc"] == "2026-12-30T04:10:52+00:00"
    assert payload["source_clocks"]["ssga_performance"]["status"] == "PINNED_VERIFIED"
    assert payload["source_clocks"]["ssga_factsheet_spy"]["hash_verified"] is True
    fred = payload["source_clocks"]["fred_sp500_price"]
    assert fred["status"] == "FAILED_NO_BYTES"
    assert fred["attempted_at_utc"] == "2026-12-30T04:13:08.130466+00:00"
    assert fred["retrieved_at_utc"] is None
    assert fred["sha256"] is None
    assert fred["successful_receipt"] is False
    assert fred["price_only"] is True
    assert payload["official_urls"]["navhist"].startswith("https://www.ssga.com/")
    assert "D:\\" not in dumped
    assert "D:/" not in dumped
    assert "TradingBot_alpha" not in dumped
    assert diagnostic["promotion"] is False
    assert diagnostic["daily_market_qualification"]["qualified"] is False


@pytest.mark.skipif(not ACTUAL_ROOT.is_dir(), reason="independent benchmark quarantine is absent")
def test_hash_mismatch_fail_closed(tmp_path: Path) -> None:
    root = _copy_quarantine(tmp_path / "hash")
    target = root / "reviewed_summary.json"
    target.write_bytes(target.read_bytes() + b" ")
    payload = build_research_benchmark_qualification_evidence(
        audience=AUDIENCE_OPERATOR,
        evidence_scope=_scope(root),
        fixture_mode=True,
    )
    assert payload["ok"] is False
    assert payload["status"] == STATUS_FAIL_CLOSED
    assert payload["reason"] == "hash_or_source_invalid"
    assert "reviewed_summary" in payload["hash_mismatches"]
    assert payload["same_window_returns"] is None
    assert payload["promotion"] is False


@pytest.mark.skipif(not ACTUAL_ROOT.is_dir(), reason="independent benchmark quarantine is absent")
def test_missing_source_fail_closed(tmp_path: Path) -> None:
    root = _copy_quarantine(tmp_path / "missing")
    (root / "parsed" / "ssga_spy_nav_daily.csv").unlink()
    payload = build_research_benchmark_qualification_evidence(
        audience=AUDIENCE_OPERATOR,
        evidence_scope=_scope(root),
        fixture_mode=True,
    )
    assert payload["ok"] is False
    assert payload["status"] == STATUS_FAIL_CLOSED
    assert payload["reason"] == "missing_source"
    assert payload["hash_checks"]["missing"] >= 1
    assert payload["nav_economic_corroboration"]["measured"] is False


@pytest.mark.skipif(not ACTUAL_ROOT.is_dir(), reason="independent benchmark quarantine is absent")
def test_missing_official_date_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _copy_quarantine(tmp_path / "date")
    flags = root / "parsed" / "post_2021_local_sessions_independent_market_flag.csv"
    text = flags.read_text(encoding="utf-8").replace(
        "2026-07-01,745.76,True,nyse_arca_taq_sample_last",
        "2026-07-01,745.76,False,",
    )
    flags.write_text(text, encoding="utf-8")
    digest = _sha256(flags)
    monkeypatch.setitem(REVIEWED_DIGESTS, "market_flags", digest)
    payload = build_research_benchmark_qualification_evidence(
        audience=AUDIENCE_OPERATOR,
        evidence_scope=_scope(root),
        fixture_mode=True,
    )
    assert payload["ok"] is False
    assert payload["status"] == STATUS_FAIL_CLOSED
    assert payload["reason"] == "official_market_dates_mismatch"
    assert payload["daily_market_qualification"]["qualified"] is False


def test_malformed_scope_and_traversal_rejected(tmp_path: Path) -> None:
    unknown = build_research_benchmark_qualification_evidence(
        audience=AUDIENCE_OPERATOR,
        evidence_scope={"benchmark_independent_dir": str(tmp_path), "extra": "nope"},
        fixture_mode=True,
    )
    assert unknown["status"] == STATUS_FAIL_CLOSED
    assert unknown["reason"] == "unknown_scope_key"
    traversal = build_research_benchmark_qualification_evidence(
        audience=AUDIENCE_OPERATOR,
        evidence_scope={"benchmark_independent_dir": str(tmp_path) + "\\..\\escape"},
        fixture_mode=True,
    )
    assert traversal["status"] == STATUS_FAIL_CLOSED
    assert traversal["reason"] == "path_escape"
    incomplete = build_research_benchmark_qualification_evidence(
        audience=AUDIENCE_OPERATOR,
        evidence_scope={},
        fixture_mode=True,
    )
    assert incomplete["reason"] == "missing_evidence_scope"


@pytest.mark.skipif(not ACTUAL_ROOT.is_dir(), reason="independent benchmark quarantine is absent")
def test_wrong_cutoff_and_noncanonical_root_rejected() -> None:
    wrong = build_research_benchmark_qualification_evidence(
        audience=AUDIENCE_OPERATOR,
        evidence_scope=_scope(canonical_benchmark_root()),
        as_of="2026-12-28",
    )
    assert wrong["status"] == STATUS_FAIL_CLOSED
    assert wrong["reason"] == "wrong_cutoff"
    other = build_research_benchmark_qualification_evidence(
        audience=AUDIENCE_OPERATOR,
        evidence_scope=_scope(ACTUAL_ROOT.parent),
    )
    assert other["status"] == STATUS_FAIL_CLOSED
    assert other["reason"] == "scope_not_canonical"


def test_true_unavailable_when_canonical_root_missing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    missing = tmp_path / "absent-root"
    monkeypatch.setattr(evidence, "CANONICAL_ROOT", missing)
    payload = build_research_benchmark_qualification_evidence(
        audience=AUDIENCE_OPERATOR,
        evidence_scope=_scope(missing),
    )
    assert payload["status"] == STATUS_UNAVAILABLE
    assert payload["reason"] == "canonical_root_unavailable"
    assert payload["ok"] is False
    assert payload["same_window_returns"] is None
    assert payload["promotion"] is False


@pytest.mark.skipif(not ACTUAL_ROOT.is_dir(), reason="independent benchmark quarantine is absent")
def test_missing_factsheet_pin_fail_closed(tmp_path: Path) -> None:
    root = _copy_quarantine(tmp_path / "factsheet")
    (root / "raw" / "factsheet-us-en-spy.pdf").unlink()
    payload = build_research_benchmark_qualification_evidence(
        audience=AUDIENCE_OPERATOR,
        evidence_scope=_scope(root),
        fixture_mode=True,
    )
    assert payload["ok"] is False
    assert payload["status"] == STATUS_FAIL_CLOSED
    assert payload["reason"] == "missing_source"
    assert "raw_factsheet" in [row["name"] for row in payload["hash_checks"]["files"] if row["status"] == "missing"]


def test_module_source_has_no_network_or_secret_reads() -> None:
    text = SRC.read_text(encoding="utf-8")
    assert "requests" not in text
    assert "urllib" not in text
    assert "schwab" not in text.lower()
    assert ".env" in text
    assert "promotion" in text
