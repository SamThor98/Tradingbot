"""Isolated prospective count integrity. Direct ASGI only. No live 8182/8183/8000."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

SKILL_DIR = Path(r"D:\TradingBot") / "schwab_skill"
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.edge_prospective_ledger import (
    hash_consensus_snapshot,
    sha256_payload,
    snapshot_receipt_verified,
)

import test_preview as tp
from prospective_count_integrity import (
    LEDGER_PATH,
    classify_snapshot_row,
    correct_prospective_counts,
    count_ledger_receipts,
    load_ledger_receipts,
    strict_nonneg_int,
)

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out" / "prospective_count_integrity"
OUT.mkdir(parents=True, exist_ok=True)
PARENT = Path(r"D:/TradingBot_cio_prospective_count_integrity_20261230")
REPO_ROUTE = Path(r"D:/TradingBot/schwab_skill/webapp/routes/research_desk.py")
REPO_CARDS = Path(r"D:/TradingBot/schwab_skill/webapp/static/modules/researchEvidenceAuditCards.js")
FIXTURE_SHA = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
FIXTURE_CLOCK = "2026-12-30T13:16:56Z"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified_row(ticker: str) -> dict:
    calendar = {
        "symbol": ticker,
        "year": 2027,
        "quarter": 1,
        "epsEstimate": 1.25,
        "epsActual": None,
        "actual_explicitly_null": True,
    }
    row = {
        "ticker": ticker,
        "fiscal_period": "2027Q1",
        "estimate_eps": 1.25,
        "estimate_revenue": None,
        "eps_basis": "undocumented",
        "source": "fixture",
        "snapshot_ts": "2026-12-30T13:00:00Z",
        "fixture": True,
        "observed_after_response": True,
        "actual_not_reported": True,
        "calendar_row": calendar,
        "calendar_row_sha256": sha256_payload(calendar),
        "record_type": "consensus_snapshot",
    }
    hashed = hash_consensus_snapshot(row)
    row["consensus_sha256"] = hashed["consensus_sha256"]
    row["vintage_id"] = hashed["vintage_id"]
    assert snapshot_receipt_verified(row) is True
    return row


def provisional_row(ticker: str) -> dict:
    row = {
        "ticker": ticker,
        "fiscal_period": "2027Q1",
        "estimate_eps": 1.1,
        "estimate_revenue": None,
        "eps_basis": "undocumented",
        "source": "fixture",
        "snapshot_ts": "2026-12-29T21:10:26Z",
        "fixture": True,
        "record_type": "consensus_snapshot",
    }
    hashed = hash_consensus_snapshot(row)
    row["consensus_sha256"] = hashed["consensus_sha256"]
    row["vintage_id"] = hashed["vintage_id"]
    assert snapshot_receipt_verified(row) is False
    return row


def receipt_for(ledger: dict, sha256: str = FIXTURE_SHA, clock: str = FIXTURE_CLOCK) -> dict:
    payload = dict(ledger)
    payload.setdefault("schema_id", "edge_discovery_v2_expectations_evidence_v1")
    payload.setdefault("updated_at", clock)
    return count_ledger_receipts(payload, ledger_sha256=sha256)


def canonical(**overrides):
    payload = {
        "schema_id": "edge_prospective_readiness_audit_v1",
        "status": "UNMEASURED",
        "promotion": False,
        "qualification": False,
        "n_consensus_snapshots": 2,
        "n_malformed_snapshots": 0,
        "n_receipt_verified_snapshots": 1,
        "n_verified_snapshots": 1,
        "n_legacy_snapshots": 2,
        "legacy_unverified": True,
        "n_events": 0,
        "real_events_stored": 0,
        "e1_status": "UNMEASURED",
        "m1_status": "UNMEASURED",
        "audience": "operator",
        "authorized": True,
        "authorization": "operator",
        "evidence_ledger_sha256": FIXTURE_SHA,
        "ledger_updated_at": FIXTURE_CLOCK,
    }
    payload.update(overrides)
    return payload


def test_strict_nonneg_rejects_bool_and_negative() -> None:
    assert strict_nonneg_int(True) is None
    assert strict_nonneg_int(False) is None
    assert strict_nonneg_int(-1) is None
    assert strict_nonneg_int(0) == 0
    assert strict_nonneg_int(80) == 80


def test_empty_and_broken_rows_are_malformed_not_provisional() -> None:
    assert classify_snapshot_row({}) == "malformed"
    broken_hash = provisional_row("AAA")
    broken_hash["consensus_sha256"] = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    assert classify_snapshot_row(broken_hash) == "malformed"
    broken_receipt = verified_row("BBB")
    broken_receipt["calendar_row_sha256"] = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
    assert snapshot_receipt_verified(broken_receipt) is False
    assert classify_snapshot_row(broken_receipt) == "malformed"
    receipt = count_ledger_receipts(
        {"schema_id": "edge_discovery_v2_expectations_evidence_v1", "consensus_snapshots": [{}, broken_hash, broken_receipt], "events": []},
        ledger_sha256=FIXTURE_SHA,
    )
    assert receipt["n_consensus_snapshots"] == 3
    assert receipt["n_malformed_snapshots"] == 3
    assert receipt["n_provisional_snapshots"] == 0
    assert receipt["n_receipt_verified_snapshots"] == 0
    assert receipt["n_legacy_snapshots"] == 0


def test_broken_receipt_with_explicit_legacy_is_malformed() -> None:
    row = verified_row("BRK")
    row["calendar_row_sha256"] = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
    row["legacy"] = True
    hashed = hash_consensus_snapshot(row)
    row["consensus_sha256"] = hashed["consensus_sha256"]
    row["vintage_id"] = hashed["vintage_id"]
    assert snapshot_receipt_verified(row) is False
    assert classify_snapshot_row(row) == "malformed"
    receipt = count_ledger_receipts(
        {
            "schema_id": "edge_discovery_v2_expectations_evidence_v1",
            "consensus_snapshots": [row],
            "events": [],
            "updated_at": FIXTURE_CLOCK,
        },
        ledger_sha256=FIXTURE_SHA,
    )
    assert receipt["n_malformed_snapshots"] == 1
    assert receipt["n_legacy_snapshots"] == 0
    assert receipt["n_receipt_verified_snapshots"] == 0
    assert receipt["n_provisional_snapshots"] == 0


def test_legacy_and_verified_are_mutually_exclusive() -> None:
    row = verified_row("LEG")
    row["legacy"] = True
    hashed = hash_consensus_snapshot(row)
    row["consensus_sha256"] = hashed["consensus_sha256"]
    row["vintage_id"] = hashed["vintage_id"]
    assert snapshot_receipt_verified(row) is True
    assert classify_snapshot_row(row) == "legacy"
    receipt = count_ledger_receipts(
        {
            "schema_id": "edge_discovery_v2_expectations_evidence_v1",
            "consensus_snapshots": [row],
            "events": [],
            "updated_at": FIXTURE_CLOCK,
        },
        ledger_sha256=FIXTURE_SHA,
    )
    assert receipt["n_legacy_snapshots"] == 1
    assert receipt["n_receipt_verified_snapshots"] == 0
    assert receipt["n_provisional_snapshots"] == 0
    assert receipt["n_malformed_snapshots"] == 0


def test_zero_ledger_counts_are_stored_zeros() -> None:
    receipt = receipt_for({"consensus_snapshots": [], "events": []})
    assert receipt["n_consensus_snapshots"] == 0
    assert receipt["n_receipt_verified_snapshots"] == 0
    assert receipt["n_provisional_snapshots"] == 0
    assert receipt["n_legacy_snapshots"] == 0
    assert receipt["n_malformed_snapshots"] == 0
    assert receipt["n_events"] == 0
    corrected = correct_prospective_counts(
        canonical(
            n_consensus_snapshots=0,
            n_malformed_snapshots=0,
            n_receipt_verified_snapshots=0,
            n_verified_snapshots=0,
            n_legacy_snapshots=0,
            n_events=0,
        ),
        receipt,
    )
    assert corrected["status"] == "UNMEASURED"
    assert corrected["n_consensus_snapshots"] == 0
    assert corrected["n_legacy_snapshots"] == 0
    assert corrected["n_provisional_snapshots"] == 0
    assert corrected["legacy_unverified"] is False
    assert corrected["promotion"] is False


def test_missing_and_null_counts_fail_closed_unknown() -> None:
    receipt = receipt_for({"events": []})
    assert receipt["n_consensus_snapshots"] is None
    assert receipt["n_provisional_snapshots"] is None
    corrected = correct_prospective_counts(
        canonical(
            n_consensus_snapshots=None,
            n_receipt_verified_snapshots=None,
            n_verified_snapshots=None,
            n_legacy_snapshots=None,
            n_malformed_snapshots=None,
            n_events=None,
        ),
        receipt,
    )
    assert corrected["status"] == "invalid"
    assert corrected["n_consensus_snapshots"] is None
    assert corrected["n_receipt_verified_snapshots"] is None
    assert corrected["n_provisional_snapshots"] is None
    assert corrected["n_legacy_snapshots"] is None
    assert corrected["n_malformed_snapshots"] is None
    assert corrected["n_events"] is None
    assert corrected["legacy_unverified"] is None
    assert corrected["promotion"] is False


def test_bool_invalid_and_alias_conflict_fail_closed() -> None:
    receipt = receipt_for({"consensus_snapshots": [provisional_row("AAA")], "events": []})
    bool_payload = correct_prospective_counts(
        canonical(n_consensus_snapshots=1, n_receipt_verified_snapshots=False, n_verified_snapshots=0, n_legacy_snapshots=1),
        receipt,
    )
    assert bool_payload["status"] == "invalid"
    assert bool_payload["reason"] == "invalid_count"
    assert bool_payload["n_receipt_verified_snapshots"] is None
    assert bool_payload["n_provisional_snapshots"] is None
    conflict = correct_prospective_counts(
        canonical(
            n_consensus_snapshots=1,
            n_receipt_verified_snapshots=0,
            n_verified_snapshots=1,
            n_legacy_snapshots=1,
        ),
        receipt,
    )
    assert conflict["status"] == "invalid"
    assert conflict["reason"] == "alias_conflict"
    bad = correct_prospective_counts(
        canonical(n_consensus_snapshots=1, n_receipt_verified_snapshots=2, n_verified_snapshots=2, n_legacy_snapshots=1),
        receipt,
    )
    assert bad["status"] == "invalid"
    assert bad["n_legacy_snapshots"] is None


def test_event_clock_and_hash_mismatch_fail_closed() -> None:
    receipt = receipt_for({"consensus_snapshots": [provisional_row("AAA")], "events": []})
    event_mismatch = correct_prospective_counts(
        canonical(n_consensus_snapshots=1, n_receipt_verified_snapshots=0, n_verified_snapshots=0, n_legacy_snapshots=1, n_events=1, real_events_stored=0),
        receipt,
    )
    assert event_mismatch["status"] == "invalid"
    assert event_mismatch["reason"] == "event_count_mismatch"
    assert event_mismatch["n_events"] is None
    clock = correct_prospective_counts(
        canonical(
            n_consensus_snapshots=1,
            n_receipt_verified_snapshots=0,
            n_verified_snapshots=0,
            n_legacy_snapshots=1,
            ledger_updated_at="2026-12-30T12:00:00Z",
        ),
        receipt,
    )
    assert clock["status"] == "invalid"
    assert clock["reason"] == "ledger_clock_mismatch"
    hashed = correct_prospective_counts(
        canonical(
            n_consensus_snapshots=1,
            n_receipt_verified_snapshots=0,
            n_verified_snapshots=0,
            n_legacy_snapshots=1,
            evidence_ledger_sha256="dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
        ),
        receipt,
    )
    assert hashed["status"] == "invalid"
    assert hashed["reason"] == "ledger_sha_mismatch"
    assert hashed["n_consensus_snapshots"] is None


def test_mixed_verified_only_and_original_provisional() -> None:
    mixed = {
        "consensus_snapshots": [provisional_row("AAA"), verified_row("BBB"), "bad-row"],
        "events": [],
    }
    mixed_receipt = receipt_for(mixed)
    assert mixed_receipt["n_consensus_snapshots"] == 3
    assert mixed_receipt["n_malformed_snapshots"] == 1
    assert mixed_receipt["n_receipt_verified_snapshots"] == 1
    assert mixed_receipt["n_provisional_snapshots"] == 1
    assert mixed_receipt["n_legacy_snapshots"] == 0
    mixed_out = correct_prospective_counts(
        canonical(
            n_consensus_snapshots=3,
            n_malformed_snapshots=1,
            n_receipt_verified_snapshots=1,
            n_verified_snapshots=1,
            n_legacy_snapshots=3,
        ),
        mixed_receipt,
    )
    assert mixed_out["status"] == "UNMEASURED"
    assert mixed_out["n_legacy_snapshots"] == 0
    assert mixed_out["n_provisional_snapshots"] == 1
    assert mixed_out["n_malformed_snapshots"] == 1
    assert mixed_out["legacy_unverified"] is False

    full = {"consensus_snapshots": [verified_row("CCC"), verified_row("DDD")], "events": []}
    full_receipt = receipt_for(full)
    assert full_receipt["n_receipt_verified_snapshots"] == 2
    assert full_receipt["n_provisional_snapshots"] == 0
    full_out = correct_prospective_counts(
        canonical(
            n_consensus_snapshots=2,
            n_receipt_verified_snapshots=2,
            n_verified_snapshots=2,
            n_legacy_snapshots=2,
        ),
        full_receipt,
    )
    assert full_out["n_legacy_snapshots"] != 2
    assert full_out["n_provisional_snapshots"] == 0
    assert full_out["n_verified_snapshots"] == 2
    assert full_out["status"] == "UNMEASURED"


def test_actual_ledger_receipt_and_isolated_asgi() -> None:
    before = sha(LEDGER_PATH)
    assert before == "79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780"
    receipt = load_ledger_receipts()
    assert receipt["n_consensus_snapshots"] == 136
    assert receipt["n_receipt_verified_snapshots"] == 80
    assert receipt["n_provisional_snapshots"] == 56
    assert receipt["n_legacy_snapshots"] == 0
    assert receipt["n_malformed_snapshots"] == 0
    assert receipt["n_events"] == 0
    assert receipt["ledger_sha256"] == before
    assert receipt["ledger_updated_at"] == "2026-12-30T13:16:56Z"

    status, payload = tp.asgi_json("GET", "/api/research-desk/prospective-readiness-audit")
    assert status == 200 and payload["ok"] is True
    data = payload["data"]
    assert data["n_consensus_snapshots"] == 136
    assert data["n_receipt_verified_snapshots"] == 80
    assert data["n_verified_snapshots"] == 80
    assert data["n_provisional_snapshots"] == 56
    assert data["n_legacy_snapshots"] == 0
    assert data["n_legacy_snapshots"] != 136
    assert data["legacy_unverified"] is False
    assert data["n_malformed_snapshots"] == 0
    assert data["n_events"] == 0
    assert data["status"] == "UNMEASURED"
    assert data["promotion"] is False
    assert data["qualification"] is False
    assert data["evidence_ledger_sha256"] == before
    assert data["ledger_updated_at"] == "2026-12-30T13:16:56Z"
    blob = json.dumps(data)
    assert "calendar_row" not in blob
    assert "estimate_eps" not in blob
    assert "FINNHUB" not in blob
    assert "SCHWAB" not in blob

    js = tp.asgi_request("GET", "/static/modules/researchEvidenceAuditCards.js")
    text = js["text"]
    assert "Provisional unverified snapshots" in text
    assert "Total snapshots" in text
    assert "136 legacy" not in text

    (OUT / "prospective-readiness-audit.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    after = sha(LEDGER_PATH)
    assert after == before
    assert sha(PARENT / "RELEASE_REPORT.md") == "65095f77abb8ba3fab4452a93949bb096188672be122f3b945655af2240191ac"
    assert sha(PARENT / "SOURCE_MANIFEST.json") == "6f2591efdf06a1349db4d1ddf6fbd56d52baf1667da12cc307e106d1984894f1"
    assert sha(PARENT / "prospective_count_integrity.py") == "a33956c5018c844c6d3fe04120f361e2f697ba15c50c3c79747bb2f625abfa45"
    route_text = REPO_ROUTE.read_text(encoding="utf-8")
    assert 'cleaned["n_legacy_snapshots"] = cleaned.get("n_consensus_snapshots")' in route_text
    assert "Provisional unverified snapshots" not in REPO_CARDS.read_text(encoding="utf-8")
    print("PASS actual", data["n_receipt_verified_snapshots"], "/", data["n_consensus_snapshots"], "provisional", data["n_provisional_snapshots"])


def main() -> None:
    test_strict_nonneg_rejects_bool_and_negative()
    test_empty_and_broken_rows_are_malformed_not_provisional()
    test_broken_receipt_with_explicit_legacy_is_malformed()
    test_legacy_and_verified_are_mutually_exclusive()
    test_zero_ledger_counts_are_stored_zeros()
    test_missing_and_null_counts_fail_closed_unknown()
    test_bool_invalid_and_alias_conflict_fail_closed()
    test_event_clock_and_hash_mismatch_fail_closed()
    test_mixed_verified_only_and_original_provisional()
    test_actual_ledger_receipt_and_isolated_asgi()
    print("PASS prospective count integrity final")


if __name__ == "__main__":
    main()
