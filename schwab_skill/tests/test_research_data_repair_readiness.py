"""Dataset-repair readiness: fail-closed tenant scope, candidate vs certified, no network."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from core.research_data_repair_readiness import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    DIM_BENCHMARK,
    DIM_IDENTITY,
    DIM_PIT,
    DIM_PRICES,
    QUALIFICATION_NOT_CERTIFIED,
    SCHEMA_ID,
    STATUS_BLOCKED,
    STATUS_FAIL_CLOSED,
    STATUS_NOT_QUALIFIED,
    build_research_data_repair_readiness,
    canonical_evidence_roots,
    compact_research_data_repair_diagnostic,
    research_data_repair_readiness_contract,
)

SRC = Path(__file__).resolve().parents[1] / "core" / "research_data_repair_readiness.py"
ACTUAL_ROOTS = canonical_evidence_roots()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _write_csv(path: Path, fieldnames: list[str], rows: Sequence[Mapping[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _seed_scope(root: Path) -> dict[str, str]:
    membership = root / "membership"
    quarantine = root / "quarantine"
    chains = root / "chains"
    acceptance = root / "acceptance"
    spy = root / "spy"
    price = root / "price"
    compact = root / "compact"
    for folder in (membership, quarantine, chains, acceptance, spy, price, compact):
        folder.mkdir(parents=True)

    _write_csv(
        compact / "membership_sp1500.csv",
        ["ticker", "start_date", "end_date", "index"],
        [
            {"ticker": "AAA", "start_date": "", "end_date": "2020-01-02", "index": "sp500"},
            {"ticker": "BBB", "start_date": "", "end_date": "", "index": "sp500"},
            {"ticker": "CCC", "start_date": "2016-01-04", "end_date": "2018-01-02", "index": "sp600"},
            {"ticker": "DD", "start_date": "2016-01-04", "end_date": "", "index": "sp500"},
        ],
    )
    _write_csv(
        compact / "cik_map.csv",
        ["code", "cik", "how"],
        [
            {"code": "AAA", "cik": "", "how": "unmatched"},
            {"code": "BBB", "cik": "", "how": "ambiguous"},
            {"code": "CCC", "cik": "0001", "how": "symbol+name"},
        ],
    )
    _write_csv(
        compact / "sector_map.csv",
        ["code", "etf", "source"],
        [
            {"code": "AAA", "etf": "XLK", "source": "gics_today"},
            {"code": "BBB", "etf": "", "source": "missing"},
            {"code": "CCC", "etf": "XLF", "source": "sec_sic"},
            {"code": "DD", "etf": "XLB", "source": "gics_today"},
        ],
    )
    (compact / "price_jump_flagged.txt").write_text("ASRT\nCOH\n", encoding="utf-8")
    (compact / "eod").mkdir()
    (compact / "eod_extra").mkdir()

    v2_rows = [
        {"ticker": "AAA", "start_date": "", "end_date": "2020-01-02", "index": "sp500"},
        {"ticker": "BBB", "start_date": "2015-01-02", "end_date": "", "index": "sp500"},
        {"ticker": "CCC", "start_date": "2016-01-04", "end_date": "2018-01-02", "index": "sp600"},
    ]
    v1_rows = v2_rows + [{"ticker": "DDD", "start_date": "", "end_date": "", "index": "sp400"}]
    _write_csv(
        membership / "membership_sp1500_CANDIDATE_V2_NOT_CERTIFIED.csv",
        ["ticker", "start_date", "end_date", "index"],
        v2_rows,
    )
    _write_csv(
        membership / "membership_sp1500_CANDIDATE_NOT_CERTIFIED.csv",
        ["ticker", "start_date", "end_date", "index"],
        v1_rows,
    )
    _write_csv(
        membership / "remaining_cross_index_overlap_2026_12_24.csv",
        ["ticker", "start_date", "end_date", "index"],
        [{"ticker": "CORT", "start_date": "2026-09-21", "end_date": "", "index": "sp400"}],
    )
    v2_sha = _sha256(membership / "membership_sp1500_CANDIDATE_V2_NOT_CERTIFIED.csv")
    v1_sha = _sha256(membership / "membership_sp1500_CANDIDATE_NOT_CERTIFIED.csv")
    _write_json(
        membership / "followup_summary.json",
        {
            "v1_sha256": v1_sha,
            "v2_sha256": v2_sha,
            "candidate": {"rows": 3, "blank_start": 1, "inverted": 0},
            "qualification_study": False,
        },
    )
    _write_json(
        membership / "summary.json",
        {
            "source": {"rows": 4, "blank_start": 2},
            "unresolved_cik_codes": 2,
        },
    )

    _write_json(
        quarantine / "DATA_GATE.json",
        {
            "status": "NOT_QUALIFIED",
            "can_promote": False,
            "blank_start": 2,
            "blank_start_and_end": 1,
            "unresolved_identity_count": 2,
            "membership_rows": 4,
            "tickers": 3,
            "members_without_bars": ["MISS1", "MISS2"],
            "preflagged_histories": ["ASRT", "COH"],
            "source_sha256": {
                "membership": _sha256(compact / "membership_sp1500.csv"),
                "cik": _sha256(compact / "cik_map.csv"),
                "sector": _sha256(compact / "sector_map.csv"),
                "price_jump_flags": _sha256(compact / "price_jump_flagged.txt"),
            },
        },
    )
    _write_json(
        quarantine / "quarantine_summary.json",
        {"flagged_tickers": 2, "extreme_sessions_in_flagged_histories": 3},
    )
    _write_csv(
        quarantine / "quarantine_manifest.csv",
        ["ticker", "status"],
        [
            {"ticker": "ASRT", "status": "QUARANTINE_RECONCILIATION_REQUIRED"},
            {"ticker": "COH", "status": "QUARANTINE_RECONCILIATION_REQUIRED"},
        ],
    )
    _write_json(
        quarantine / "jump_root_cause_triage.json",
        {"events": 3, "tickers_with_events": 2},
    )
    _write_csv(
        quarantine / "jump_root_cause_triage.csv",
        ["ticker", "classification"],
        [
            {"ticker": "ASRT", "classification": "RAW_AND_VENDOR_ADJUSTED_BOTH_EXTREME"},
            {"ticker": "ASRT", "classification": "RAW_PAIR_UNAVAILABLE"},
            {"ticker": "COH", "classification": "RAW_ONLY_EXTREME"},
        ],
    )
    _write_json(
        quarantine / "confirmed_ticker_reuse" / "RECEIPTS.json",
        {"status": "DO_NOT_PROMOTE", "confirmed_identity_reuse_cases": 2, "reports": []},
    )
    _write_json(
        quarantine / "more_reused_symbol_candidates" / "RECEIPTS.json",
        {"status": "REVIEW_ONLY_NOT_PIT_OR_PRICE_QUALIFIED", "reports": [{"ticker": "BKI"}, {"ticker": "CELL"}]},
    )
    _write_json(quarantine / "symbol_reuse_inventory" / "summary.json", {"unique_tickers": 4})

    chain_specs = {
        "PVAC_ROCC_raw_candidate_90d_each_side.csv": 2,
        "COH_TPR_raw_candidate_90d_each_side.csv": 2,
        "ATU_EPAC_raw_candidate_90d_each_side.csv": 2,
        "MYL_VTRS_raw_candidate_90d_each_side.csv": 2,
    }
    chain_results = []
    for filename, rows in chain_specs.items():
        _write_csv(
            chains / filename,
            ["date", "close"],
            [{"date": f"2020-01-0{idx}", "close": "10"} for idx in range(1, rows + 1)],
        )
        chain_results.append(
            {
                "output_file": filename,
                "output_sha256": _sha256(chains / filename),
                "windows_rows": rows,
                "independent_dated_market_bars_verified": False,
            }
        )
    _write_json(chains / "chain_results.json", chain_results)

    _write_json(
        acceptance / "ASRT_ACCEPTANCE_REPORT.json",
        {
            "status": "BLOCKED_NOT_QUALIFIED",
            "qualification_status": "NOT_CERTIFIED",
            "can_promote": False,
            "local_receipts_consistent": True,
            "external_receipts_consistent": False,
            "blockers": [{"id": "independent_prices"}, {"id": "independent_identity"}],
            "file_receipts": {"gate": {"sha256": _sha256(quarantine / "DATA_GATE.json")}},
        },
    )
    _write_json(
        acceptance / "ASRT_unresolved_manifest.json", {"candidate_rows": 3, "scope": "research_only_no_promotion"}
    )

    dist_rows = [
        {"ex_date": "2015-03-20", "ticker": "SPY", "cash_distribution_usd": "0.93"},
        {"ex_date": "2015-06-19", "ticker": "SPY", "cash_distribution_usd": "1.03"},
    ]
    _write_csv(
        spy / "spy_issuer_distributions.csv",
        ["ex_date", "ticker", "cash_distribution_usd"],
        dist_rows,
    )
    _write_csv(
        spy / "spy_total_return_candidate.csv",
        ["date", "cash_distribution_usd"],
        [
            {"date": "2015-01-02", "cash_distribution_usd": "0"},
            {"date": "2015-03-20", "cash_distribution_usd": "0.93"},
            {"date": "2015-06-19", "cash_distribution_usd": "1.03"},
        ],
    )
    _write_csv(
        spy / "spy_lean_overlap_reconciliation.csv",
        ["date", "cash_distribution_usd", "lean_implied_cash_from_factor_usd"],
        [
            {"date": "2015-03-20", "cash_distribution_usd": "0.93", "lean_implied_cash_from_factor_usd": "0.93"},
            {"date": "2015-06-19", "cash_distribution_usd": "1.03", "lean_implied_cash_from_factor_usd": "1.02"},
        ],
    )
    _write_json(
        spy / "manifest.json",
        {
            "status": "isolated_candidate_not_certified_or_production",
            "artifact_sha256": {
                "spy_issuer_distributions.csv": _sha256(spy / "spy_issuer_distributions.csv"),
                "spy_total_return_candidate.csv": _sha256(spy / "spy_total_return_candidate.csv"),
                "spy_lean_overlap_reconciliation.csv": _sha256(spy / "spy_lean_overlap_reconciliation.csv"),
            },
        },
    )

    for filename, rows in (
        ("ASRT_DEPO_candidate.csv", 3),
        ("CAA_SPF_candidate.csv", 2),
        ("AOI_PYX_candidate.csv", 2),
    ):
        _write_csv(
            price / filename,
            ["date", "close"],
            [{"date": f"2016-01-0{idx}", "close": "10"} for idx in range(1, rows + 1)],
        )
    _write_csv(
        price / "external_anchor_checks.csv",
        ["ticker", "source_class", "matches_at_cent"],
        [
            {"ticker": "DEPO", "source_class": "issuer_primary", "matches_at_cent": "True"},
            {
                "ticker": "ASRT",
                "source_class": "secondary_published_price_upstream_unverified",
                "matches_at_cent": "True",
            },
        ],
    )
    _write_json(
        price / "repair_receipts.json",
        {
            "all_primary_anchor_match": True,
            "candidates": [
                {"file": "ASRT_DEPO_candidate.csv", "sha256": _sha256(price / "ASRT_DEPO_candidate.csv"), "rows": 3},
                {"file": "CAA_SPF_candidate.csv", "sha256": _sha256(price / "CAA_SPF_candidate.csv"), "rows": 2},
                {"file": "AOI_PYX_candidate.csv", "sha256": _sha256(price / "AOI_PYX_candidate.csv"), "rows": 2},
            ],
        },
    )

    return {
        "membership_dir": str(membership),
        "quarantine_dir": str(quarantine),
        "symbol_chain_dir": str(chains),
        "acceptance_dir": str(acceptance),
        "spy_benchmark_dir": str(spy),
        "price_repair_dir": str(price),
        "compact_dir": str(compact),
    }


def test_contract_exposes_root_hooks_and_never_promotes() -> None:
    contract = research_data_repair_readiness_contract()
    assert contract["schema_id"] == SCHEMA_ID
    assert contract["can_promote"] is False
    assert contract["qualification"] == QUALIFICATION_NOT_CERTIFIED
    assert contract["tenant_reads_disk"] is False
    assert contract["integration"]["route_later"] == "GET /api/research-desk/data-repair-readiness"
    assert "DATA_GATE.json" in contract["integration"]["do_not_edit"]


def test_tenant_default_fail_closed_without_reading_disk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    scope = _seed_scope(tmp_path)

    def _boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("tenant readiness must not read disk")

    monkeypatch.setattr(Path, "read_text", _boom)
    monkeypatch.setattr(Path, "open", _boom)
    payload = build_research_data_repair_readiness(evidence_scope=scope, audience=AUDIENCE_TENANT, fixture_mode=True)
    dumped = json.dumps(payload)
    assert payload["status"] == STATUS_FAIL_CLOSED
    assert payload["can_promote"] is False
    assert payload["measured"] == {}
    assert str(tmp_path) not in dumped
    assert all(row["frozen_count"] is None for row in payload["acceptance_matrix"])


def test_operator_missing_scope_fail_closed() -> None:
    payload = build_research_data_repair_readiness(audience=AUDIENCE_OPERATOR)
    assert payload["status"] == STATUS_FAIL_CLOSED
    assert payload["reason"] == "missing_evidence_scope"
    assert payload["can_promote"] is False


def test_measured_counts_distinguish_candidate_from_frozen(tmp_path: Path) -> None:
    payload = build_research_data_repair_readiness(
        evidence_scope=_seed_scope(tmp_path),
        audience=AUDIENCE_OPERATOR,
        as_of="2026-12-29",
        fixture_mode=True,
    )
    dumped = json.dumps(payload)
    measured = payload["measured"]
    assert payload["status"] == STATUS_NOT_QUALIFIED
    assert payload["qualification"] == QUALIFICATION_NOT_CERTIFIED
    assert payload["can_promote"] is False
    assert payload["candidate_repairs_are_not_certified_data"] is True
    assert measured["frozen_blank_start"] == 2
    assert measured["candidate_v2_blank_start"] == 1
    assert measured["unresolved_cik"] == 2
    assert measured["missing_bars"] == 2
    assert measured["flagged_histories"] == 2
    assert measured["spy_distributions"] == 2
    assert measured["spy_strict_tolerance_failures"] == 1
    assert measured["price_repair_candidate_rows"] == 7
    assert measured["issuer_primary_anchors"] == 1
    assert measured["symbol_chain_independent_bars_verified"] is False
    pit = next(row for row in payload["acceptance_matrix"] if row["dimension"] == DIM_PIT)
    assert pit["frozen_count"] == 2
    assert pit["candidate_count"] == 1
    assert pit["certified"] is False
    assert str(tmp_path) not in dumped
    assert "C:\\" not in dumped
    assert "D:\\" not in dumped


def test_missing_file_is_unknown_not_zero(tmp_path: Path) -> None:
    scope = _seed_scope(tmp_path)
    Path(scope["membership_dir"], "membership_sp1500_CANDIDATE_V2_NOT_CERTIFIED.csv").unlink()
    payload = build_research_data_repair_readiness(evidence_scope=scope, audience=AUDIENCE_OPERATOR, fixture_mode=True)
    assert payload["status"] == STATUS_BLOCKED
    assert payload["measured"]["candidate_v2_blank_start"] is None
    assert payload["measured"]["candidate_v2_rows"] is None
    pit = next(row for row in payload["acceptance_matrix"] if row["dimension"] == DIM_PIT)
    assert pit["candidate_count"] is None
    assert pit["certified"] is False


def test_hash_mismatch_fail_closed(tmp_path: Path) -> None:
    scope = _seed_scope(tmp_path)
    followup = Path(scope["membership_dir"]) / "followup_summary.json"
    payload_json = json.loads(followup.read_text(encoding="utf-8"))
    payload_json["v2_sha256"] = "0" * 64
    followup.write_text(json.dumps(payload_json), encoding="utf-8")
    payload = build_research_data_repair_readiness(evidence_scope=scope, audience=AUDIENCE_OPERATOR, fixture_mode=True)
    assert payload["status"] == STATUS_BLOCKED
    assert "membership.candidate_v2" in payload["hash_mismatches"]
    assert payload["measured"]["candidate_v2_blank_start"] is None
    assert payload["can_promote"] is False


def test_invalid_json_fail_closed(tmp_path: Path) -> None:
    scope = _seed_scope(tmp_path)
    Path(scope["quarantine_dir"], "DATA_GATE.json").write_text("{not-json", encoding="utf-8")
    payload = build_research_data_repair_readiness(evidence_scope=scope, audience=AUDIENCE_OPERATOR, fixture_mode=True)
    assert payload["status"] == STATUS_BLOCKED
    assert payload["measured"]["frozen_blank_start"] is None
    assert payload["hash_checks"]["failed"] >= 1
    identity = next(row for row in payload["acceptance_matrix"] if row["dimension"] == DIM_IDENTITY)
    assert identity["certified"] is False


def test_forbidden_env_and_unknown_scope_keys_rejected(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text("SECRET=1\n", encoding="utf-8")
    payload = build_research_data_repair_readiness(
        evidence_scope={"compact_dir": str(tmp_path), "not_allowed": "x"},
        audience=AUDIENCE_OPERATOR,
        fixture_mode=True,
    )
    assert payload["status"] == STATUS_FAIL_CLOSED
    assert payload["reason"] == "unknown_scope_key"
    env_payload = build_research_data_repair_readiness(
        evidence_scope={**_seed_scope(tmp_path / "envfix"), "compact_dir": str(env_path)},
        audience=AUDIENCE_OPERATOR,
        fixture_mode=True,
    )
    assert env_payload["status"] == STATUS_FAIL_CLOSED
    assert env_payload["reason"] in {
        "forbidden_env_path",
        "scope_path_missing_or_redirected",
        "scope_path_missing_or_not_directory",
    }


def test_compact_diagnostic_redacts_paths_and_stays_unqualified(tmp_path: Path) -> None:
    payload = build_research_data_repair_readiness(
        evidence_scope=_seed_scope(tmp_path),
        audience=AUDIENCE_OPERATOR,
        fixture_mode=True,
    )
    diagnostic = compact_research_data_repair_diagnostic(payload)
    dumped = json.dumps(diagnostic)
    assert diagnostic["can_promote"] is False
    assert diagnostic["qualification"] == QUALIFICATION_NOT_CERTIFIED
    assert diagnostic["candidate_repairs_are_not_certified_data"] is True
    assert str(tmp_path) not in dumped
    assert len(diagnostic["acceptance_matrix"]) == 6
    prices = next(row for row in diagnostic["acceptance_matrix"] if row["dimension"] == DIM_PRICES)
    bench = next(row for row in diagnostic["acceptance_matrix"] if row["dimension"] == DIM_BENCHMARK)
    assert prices["certified"] is False
    assert bench["certified"] is False


def test_module_source_has_no_network_or_secret_reads() -> None:
    text = SRC.read_text(encoding="utf-8")
    assert "requests" not in text
    assert "urllib" not in text
    assert ".env" in text
    assert "schwab" not in text.lower()
    assert "can_promote" in text


def _actual_roots_present() -> bool:
    return all(path.is_dir() for path in ACTUAL_ROOTS.values())


@pytest.mark.skipif(not _actual_roots_present(), reason="quarantined compact evidence roots are absent")
def test_actual_compact_evidence_counts_and_hashes() -> None:
    payload = build_research_data_repair_readiness(
        evidence_scope={key: str(root) for key, root in ACTUAL_ROOTS.items()},
        audience=AUDIENCE_OPERATOR,
        as_of="2026-12-29",
    )
    dumped = json.dumps(payload)
    measured = payload["measured"]
    diagnostic = compact_research_data_repair_diagnostic(payload)
    assert payload["status"] in {STATUS_NOT_QUALIFIED, STATUS_BLOCKED}
    assert payload["can_promote"] is False
    assert payload["qualification"] == QUALIFICATION_NOT_CERTIFIED
    assert payload["hash_mismatches"] == []
    assert measured["frozen_blank_start"] == 1087
    assert measured["candidate_v2_blank_start"] == 1086
    assert measured["candidate_v2_rows"] == 3705
    assert measured["candidate_v2_inverted"] == 0
    assert measured["unresolved_cik"] == 107
    assert measured["missing_bars"] == 17
    assert measured["flagged_histories"] == 61
    assert measured["flagged_events"] == 244
    assert measured["spy_distributions"] == 48
    assert measured["spy_candidate_sessions"] == 3015
    assert measured["spy_strict_tolerance_failures"] == 12
    assert measured["price_repair_candidate_rows"] == 1701
    assert measured["issuer_primary_anchors"] == 44
    assert measured["secondary_unverified_anchors"] == 7
    assert measured["symbol_chain_rows"] == 498
    assert measured["symbol_chain_independent_bars_verified"] is False
    assert measured["acceptance_missing_independent_receipts"] == 6
    assert measured["membership_tickers_missing_cik_row"] == 1
    assert measured["candidate_v2_duplicates_2015_01_02"] == ["COHR"]
    assert "D:/TradingBot" not in dumped
    assert "D:\\TradingBot" not in dumped
    assert diagnostic["measured"]["candidate_v2_blank_start"] == 1086
    assert diagnostic["can_promote"] is False
    assert payload["hash_checks"]["verified"] == 33
    assert payload["hash_checks"]["passed"] == 33
    assert payload["hash_checks"]["hashed"] == 33


def test_noncanonical_scope_rejected_without_fixture_mode(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    canonical = {key: Path(value) for key, value in _seed_scope(tmp_path / "canonical").items()}
    monkeypatch.setattr("core.research_data_repair_readiness.canonical_evidence_roots", lambda: canonical)
    payload = build_research_data_repair_readiness(
        evidence_scope=_seed_scope(tmp_path / "caller"),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["status"] == STATUS_FAIL_CLOSED
    assert payload["reason"] == "scope_not_canonical"
    assert payload["measured"] == {}


def test_stripped_sha_claims_fail_and_null_counts(tmp_path: Path) -> None:
    scope = _seed_scope(tmp_path)
    followup = Path(scope["membership_dir"]) / "followup_summary.json"
    payload_json = json.loads(followup.read_text(encoding="utf-8"))
    payload_json.pop("v2_sha256")
    followup.write_text(json.dumps(payload_json), encoding="utf-8")
    payload = build_research_data_repair_readiness(evidence_scope=scope, audience=AUDIENCE_OPERATOR, fixture_mode=True)
    pit = next(row for row in payload["acceptance_matrix"] if row["dimension"] == DIM_PIT)
    assert payload["status"] == STATUS_BLOCKED
    assert payload["measured"]["candidate_v2_blank_start"] is None
    assert pit["candidate_count"] is None
    assert pit["frozen_count"] is None


def test_malformed_csv_schema_fail_closed(tmp_path: Path) -> None:
    scope = _seed_scope(tmp_path)
    path = Path(scope["membership_dir"]) / "membership_sp1500_CANDIDATE_V2_NOT_CERTIFIED.csv"
    path.write_text("ticker,start_date\nAAA,2015-01-02\n", encoding="utf-8")
    payload = build_research_data_repair_readiness(evidence_scope=scope, audience=AUDIENCE_OPERATOR, fixture_mode=True)
    assert payload["status"] == STATUS_BLOCKED
    assert payload["measured"]["candidate_v2_rows"] is None
    pit = next(row for row in payload["acceptance_matrix"] if row["dimension"] == DIM_PIT)
    assert pit["candidate_count"] is None


def test_tampered_counts_are_not_exposed(tmp_path: Path) -> None:
    scope = _seed_scope(tmp_path)
    path = Path(scope["compact_dir"]) / "membership_sp1500.csv"
    path.write_text(
        "ticker,start_date,end_date,index\nZZZ,2015-01-02,,sp500\n",
        encoding="utf-8",
    )
    payload = build_research_data_repair_readiness(evidence_scope=scope, audience=AUDIENCE_OPERATOR, fixture_mode=True)
    dumped = json.dumps(payload)
    assert payload["status"] == STATUS_BLOCKED
    assert payload["measured"]["frozen_blank_start"] is None
    assert payload["measured"]["frozen_membership_rows"] is None
    assert "ZZZ" not in dumped
    pit = next(row for row in payload["acceptance_matrix"] if row["dimension"] == DIM_PIT)
    assert pit["frozen_count"] is None


def _redirect_path(link: Path, target: Path) -> None:
    try:
        os.symlink(target, link, target_is_directory=target.is_dir())
        return
    except OSError:
        pass
    if os.name == "nt" and target.is_dir():
        completed = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode == 0 and link.exists():
            return
    pytest.skip("symlink or junction creation is unavailable")


def test_symlink_receipt_rejected(tmp_path: Path) -> None:
    scope = _seed_scope(tmp_path)
    membership = Path(scope["membership_dir"])
    real = tmp_path / "membership_real"
    membership.replace(real)
    _redirect_path(membership, real)
    payload = build_research_data_repair_readiness(evidence_scope=scope, audience=AUDIENCE_OPERATOR, fixture_mode=True)
    assert payload["status"] in {STATUS_BLOCKED, STATUS_FAIL_CLOSED}
    assert payload["measured"].get("candidate_v2_blank_start") is None
    pit = next(row for row in payload["acceptance_matrix"] if row["dimension"] == DIM_PIT)
    assert pit["candidate_count"] is None
    assert pit["frozen_count"] is None


def test_redirected_child_directory_rejected(tmp_path: Path) -> None:
    scope = _seed_scope(tmp_path)
    child = Path(scope["quarantine_dir"]) / "confirmed_ticker_reuse"
    real = tmp_path / "reuse_real"
    child.replace(real)
    _redirect_path(child, real)
    payload = build_research_data_repair_readiness(evidence_scope=scope, audience=AUDIENCE_OPERATOR, fixture_mode=True)
    assert payload["status"] in {STATUS_BLOCKED, STATUS_FAIL_CLOSED}
    assert payload["measured"].get("confirmed_reuse_cases") is None
    identity = next(row for row in payload["acceptance_matrix"] if row["dimension"] == DIM_IDENTITY)
    assert identity["candidate_count"] is None


def test_nonfinite_spy_row_is_unknown_not_zero(tmp_path: Path) -> None:
    scope = _seed_scope(tmp_path)
    path = Path(scope["spy_benchmark_dir"]) / "spy_issuer_distributions.csv"
    path.write_text(
        "ex_date,ticker,cash_distribution_usd\n2015-03-20,SPY,nan\n",
        encoding="utf-8",
    )
    payload = build_research_data_repair_readiness(evidence_scope=scope, audience=AUDIENCE_OPERATOR, fixture_mode=True)
    assert payload["measured"]["spy_distributions"] is None
    bench = next(row for row in payload["acceptance_matrix"] if row["dimension"] == DIM_BENCHMARK)
    assert bench["frozen_count"] is None


def test_compact_diagnostic_allowlist_drops_raw_fields(tmp_path: Path) -> None:
    payload = build_research_data_repair_readiness(
        evidence_scope=_seed_scope(tmp_path),
        audience=AUDIENCE_OPERATOR,
        fixture_mode=True,
    )
    payload["receipts"] = [{"relpath": str(tmp_path), "raw": "secret"}]
    payload["measured"]["abs_path"] = str(tmp_path)
    diagnostic = compact_research_data_repair_diagnostic(payload)
    dumped = json.dumps(diagnostic)
    assert "receipts" not in diagnostic
    assert "abs_path" not in diagnostic["measured"]
    assert str(tmp_path) not in dumped
    assert set(diagnostic) <= {
        "schema_id",
        "status",
        "qualification",
        "can_promote",
        "candidate_repairs_are_not_certified_data",
        "as_of",
        "reason",
        "measured",
        "hash_checks",
        "hash_mismatches",
        "acceptance_matrix",
        "blockers",
        "limitations",
    }
