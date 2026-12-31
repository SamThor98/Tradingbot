"""Offline wave-2 prospective readiness adapter tests. Fixture inputs only."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from core.prospective_evidence import load_prospective_evidence
from core.prospective_readiness_adapter import (
    EDGE_PROSPECTIVE_AVAILABLE,
    adapt_prospective_readiness,
    inspect_locked_digests,
    summarize_persisted_readiness,
)


def test_prospective_readiness_fails_closed_when_edge_modules_unavailable() -> None:
    if EDGE_PROSPECTIVE_AVAILABLE:
        pytest.skip("local edge modules are present")
    locks = inspect_locked_digests()
    assert locks["ok"] is False
    assert locks["status"] == "unavailable"
    out = adapt_prospective_readiness({}, as_of="2026-12-30T00:00:00Z")
    assert out["status"] == "unavailable"
    assert out["available"] is False
    assert out["promotion"] is False
    assert out["plugin_live"] == "regime_v2_only"


if not (EDGE_PROSPECTIVE_AVAILABLE and inspect_locked_digests().get("ok")):
    pytestmark = pytest.mark.skip(reason="local edge prospective modules not present in isolated integration")

if EDGE_PROSPECTIVE_AVAILABLE:
    from research.edge_issuer_receipt_swarm import (
        STATUS_FIXTURE_VERIFIED_ACTUAL,
        canonical_dumps,
        consensus_attestation_body,
        issuer_attestation_body,
        sha256_bytes,
        sha256_payload,
    )

    SKILL = Path(__file__).resolve().parent.parent
    NY = ZoneInfo("America/New_York")
    FILL = date(2027, 1, 8)
    AS_OF_FIXTURE = "2027-01-08T22:00:00Z"
    PROTECTED = (
        SKILL / "signal_edge_ledger.json",
        SKILL / "phase1_progress_signal_gate.json",
        SKILL / "research" / "edge_preregistration_cycle4.json",
        SKILL / "research" / "edge_amendment_e1_m1_prospective.json",
        SKILL / "research" / "out" / "prospective" / "evidence_ledger.json",
        SKILL / "research" / "out" / "edge_discovery_dossier.json",
    )
    ENROLLMENT_KEYS = {
        "consensus_snapshots",
        "receipt_verified_snapshots",
        "provisional_snapshots",
        "event_observations",
        "eligible_events",
        "candidate_events",
        "eligibility_unverified_events",
        "unmeasured_events",
        "pending_outcomes",
        "completed_evidence",
    }


    def _sha256(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()


    def _protected_hashes() -> dict[str, str]:
        return {str(path): _sha256(path) for path in PROTECTED}


    def _attest(body: dict) -> tuple[str, str, int]:
        raw = canonical_dumps(body)
        encoded = raw.encode("utf-8")
        return raw, sha256_bytes(encoded), len(encoded)


    def _complete_bundle() -> dict:
        calendar_row = {
            "symbol": "AAA",
            "year": 2026,
            "quarter": 4,
            "epsEstimate": 1.00,
            "epsActual": None,
            "actual_explicitly_null": True,
        }
        consensus = {
            "ticker": "AAA",
            "cik": "123",
            "fiscal_period": "2026Q4",
            "estimate_eps": 1.00,
            "eps_basis": "non_gaap_adjusted",
            "issuer_eps_figure": "adjusted",
            "source": "synthetic_calendar",
            "snapshot_ts": "2027-01-07T21:00:00Z",
            "observed_after_response": True,
            "actual_not_reported": True,
            "calendar_row": calendar_row,
            "calendar_row_sha256": sha256_payload(calendar_row),
            "fixture": True,
        }
        receipt_utf8, receipt_sha256, receipt_nbytes = _attest(consensus_attestation_body(consensus))
        consensus["receipt_utf8"] = receipt_utf8
        consensus["receipt_sha256"] = receipt_sha256
        consensus["receipt_nbytes"] = receipt_nbytes
        issuer = {
            "ticker": "AAA",
            "cik": "0000000123",
            "fiscal_period": "2026Q4",
            "document_role": "original",
            "form": "issuer_press_release",
            "document_id": "AAA-2026Q4-ER-ORIG",
            "amends_document_id": None,
            "issuer_release_ts": "2027-01-08T16:05:00-05:00",
            "availability_ts": "2027-01-08T21:05:00Z",
            "release_clock_source": "issuer_original_document",
            "reported_eps": 0.90,
            "reported_eps_basis": "gaap_diluted",
            "adjusted_eps": 1.20,
            "adjusted_eps_basis": "non_gaap_adjusted",
            "fixture": True,
        }
        document_utf8, document_sha256, document_nbytes = _attest(issuer_attestation_body(issuer))
        issuer["document_utf8"] = document_utf8
        issuer["document_sha256"] = document_sha256
        issuer["document_nbytes"] = document_nbytes
        return {
            "fixture": True,
            "as_of": AS_OF_FIXTURE,
            "identity": {"ticker": "AAA", "cik": "0000000123", "fiscal_period": "2026Q4"},
            "consensus": consensus,
            "consensus_vintages": [consensus],
            "issuer_original": issuer,
            "issuer_amendments": [],
            "sec_acceptance_candidate": {
                "ticker": "AAA",
                "cik": "123",
                "fiscal_period": "2026Q4",
                "form": "8-K",
                "items": "2.02,9.01",
                "accession": "0000000123-27-000001",
                "acceptance_ts": "2027-01-08T21:12:00Z",
                "claimed_verified_release": False,
            },
        }


    def _weekdays(start: date, n: int) -> list[date]:
        out: list[date] = []
        day = start
        while len(out) < n:
            if day.weekday() < 5:
                out.append(day)
            day += timedelta(days=1)
        return out


    def _bars(sessions: list[date]) -> list[dict]:
        rows = []
        for i, session in enumerate(sessions):
            px = 20.0 + i * 0.1
            rows.append(
                {
                    "session": session.isoformat(),
                    "open": px,
                    "close": px + 0.05,
                    "stale": False,
                    "price_asof": session.isoformat(),
                }
            )
        return rows


    def _as_of_after_close(session: date) -> str:
        stamp = datetime(session.year, session.month, session.day, 16, 5, tzinfo=NY)
        return stamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


    def _iso_z(stamp: datetime) -> str:
        return stamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


    def _clocks(sessions: list[date]) -> list[dict]:
        rows = []
        for session in sessions:
            open_clock = datetime(session.year, session.month, session.day, 9, 30, tzinfo=NY)
            close_clock = datetime(session.year, session.month, session.day, 16, 0, tzinfo=NY)
            rows.append(
                {
                    "session": session.isoformat(),
                    "open_ts": _iso_z(open_clock),
                    "close_ts": _iso_z(close_clock),
                    "verified": True,
                    "source": "synthetic_fixture",
                }
            )
        return rows


    def _fixture_event() -> dict:
        return {
            "event_id": "FIX-READY-1",
            "fixture": True,
            "ticker": "AAA",
            "fiscal_period": "2027Q1",
            "eligible": True,
            "eligibility_evidence": {"verified": True, "eligible": True},
            "surprise_status": "MEASURED",
            "announcement_ts": "2027-01-08T13:00:00Z",
            "availability_ts": "2027-01-08T13:00:00Z",
            "first_executable_session": FILL.isoformat(),
            "first_executable_week": "2027-W01",
            "sector_etf": "XLK",
            "dollar_volume_quintile": 3,
        }


    def _outcome_inputs(sessions: list[date]) -> dict:
        return {
            "event": _fixture_event(),
            "cash_calendar": _bars(sessions),
            "ticker_bars": _bars(sessions),
            "spy_bars": _bars(sessions),
            "sector_bars": _bars(sessions),
            "peers": [
                {
                    "ticker": "BBB",
                    "first_executable_week": "2027-W01",
                    "sector_etf": "XLK",
                    "dollar_volume_quintile": 3,
                    "qualifying_surprise": False,
                }
            ],
            "session_clocks": _clocks(sessions),
        }


    def _write_ledger(root: Path, payload: dict | str) -> Path:
        out = root / "research" / "out" / "prospective"
        out.mkdir(parents=True, exist_ok=True)
        path = out / "evidence_ledger.json"
        if isinstance(payload, str):
            path.write_text(payload, encoding="utf-8")
        else:
            path.write_text(json.dumps(payload), encoding="utf-8")
        return path


    def _assert_unmeasured_contract(summary: dict) -> None:
        assert summary["status"] == "UNMEASURED"
        assert summary["promotion"] is False
        assert summary["promotion_verdict"] is None
        assert summary["confidence_score"] is None
        assert summary["primary_endpoint"] is None
        assert summary["returns_scored"] is False
        assert summary["plugin_live"] == "regime_v2_only"
        assert summary["readiness_is_not_measured_alpha"] is True
        assert summary["fixture_verified_is_not_genuine_evidence"] is True
        assert summary["zero_observations_are_not_measured_performance"] is True
        assert summary["counts_are_real_only"] is True
        assert summary["synthetic_peer_readiness"] is False
        assert summary["counts"]["real_measurable_events"] == summary["counts"]["measurable_events"]
        assert summary["counts"]["real_matured_events"] == summary["counts"]["matured_events"]


    def test_locked_digests_match_frozen_artifacts() -> None:
        locks = inspect_locked_digests()
        assert locks["ok"] is True
        assert locks["prereg_sha256"] == "3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27"
        assert locks["amendment_sha256"] == "489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a"
        assert locks["parent_locked_at"] == "2026-12-29T19:12:00Z"


    def test_missing_ledger_keeps_unknown_counts(tmp_path: Path) -> None:
        payload = load_prospective_evidence(tmp_path)
        assert payload["enrollment"] is None
        assert payload["ledger_available"] is False
        readiness = payload["readiness"]
        _assert_unmeasured_contract(readiness)
        assert readiness["ledger_state"] == "missing"
        assert readiness["counts"]["real_events"] is None
        assert readiness["counts"]["matured_events"] is None
        assert readiness["counts"]["real_matured_events"] is None
        assert readiness["counts"]["fixture_matured_events"] is None
        assert readiness["counts"]["issuer_receipts_genuine_verified"] is None
        assert readiness["event_partition"] == "unknown"
        assert readiness["maturity_deferred"] is True
        assert "ledger_missing" in readiness["maturity_deferred_reasons"]


    def test_malformed_ledger_is_unknown_not_zero(tmp_path: Path) -> None:
        _write_ledger(tmp_path, "{")
        payload = load_prospective_evidence(tmp_path)
        assert payload["enrollment"] is None
        readiness = payload["readiness"]
        _assert_unmeasured_contract(readiness)
        assert readiness["ledger_state"] == "malformed"
        assert readiness["counts"]["consensus_snapshots"] is None
        assert readiness["counts"]["real_events"] is None
        assert "ledger_malformed" in readiness["maturity_deferred_reasons"]


    def test_empty_book_zero_is_not_measured_performance(tmp_path: Path) -> None:
        _write_ledger(
            tmp_path,
            {
                "consensus_snapshots": [],
                "events": [],
                "updated_at": "2026-12-29T21:00:00Z",
            },
        )
        payload = load_prospective_evidence(tmp_path)
        assert set(payload["enrollment"]) == ENROLLMENT_KEYS
        assert payload["enrollment"]["candidate_events"] == 0
        assert payload["enrollment"]["eligible_events"] == 0
        readiness = payload["readiness"]
        _assert_unmeasured_contract(readiness)
        assert readiness["ledger_state"] == "empty"
        assert readiness["counts"]["real_events"] == 0
        assert readiness["counts"]["consensus_snapshots"] == 0
        assert readiness["counts"]["matured_events"] is None
        assert readiness["counts"]["measurable_events"] is None
        assert readiness["counts"]["fixture_matured_events"] is None
        assert readiness["event_partition"] == "empty"
        assert readiness["counts"]["issuer_receipts_genuine_verified"] is None
        assert readiness["primary_endpoint"] is None
        assert "zero_real_observations_are_not_measured_performance" in readiness["maturity_deferred_reasons"]


    def test_provisional_snapshots_expose_missing_inputs(tmp_path: Path) -> None:
        _write_ledger(
            tmp_path,
            {
                "consensus_snapshots": [
                    {
                        "ticker": "DHI",
                        "fiscal_period": "2027Q1",
                        "estimate_eps": 1.3,
                        "eps_basis": "undocumented_finnhub",
                        "snapshot_ts": "2026-12-29T21:10:26Z",
                        "fixture": False,
                    }
                ],
                "events": [],
                "updated_at": "2026-12-29T21:10:27Z",
            },
        )
        payload = load_prospective_evidence(tmp_path)
        assert payload["enrollment"]["consensus_snapshots"] == 1
        assert payload["enrollment"]["receipt_verified_snapshots"] == 0
        assert payload["enrollment"]["provisional_snapshots"] == 1
        readiness = payload["readiness"]
        _assert_unmeasured_contract(readiness)
        assert readiness["ledger_state"] == "provisional"
        assert "eps_basis" in readiness["missing"]
        assert "identity" in readiness["missing"]
        assert "verified_original_release_bytes" in readiness["missing"]
        assert "strict_pre_release_snapshot" in readiness["missing"]
        assert "complete_observed_session_peer_inputs" in readiness["missing"]
        assert readiness["counts"]["matured_events"] is None
        assert readiness["maturity_deferred"] is True


    def test_fixture_verified_is_not_genuine_evidence() -> None:
        bundle = _complete_bundle()
        original = deepcopy(bundle)
        summary = adapt_prospective_readiness(
            {"consensus_snapshots": [], "events": [], "updated_at": AS_OF_FIXTURE},
            as_of=AS_OF_FIXTURE,
            receipt_bundles=[bundle],
        )
        _assert_unmeasured_contract(summary)
        assert bundle == original
        assert summary["receipts"][0]["status"] == STATUS_FIXTURE_VERIFIED_ACTUAL
        assert summary["receipts"][0]["fixture_verified_actual"] is True
        assert summary["receipts"][0]["genuine_verified_actual"] is False
        assert summary["receipts"][0]["prospective_evidence"] is False
        assert summary["counts"]["issuer_receipts_fixture_verified"] == 1
        assert summary["counts"]["issuer_receipts_genuine_verified"] == 0
        assert summary["counts"]["matured_events"] is None


    def test_non_fixture_bundle_is_not_certified_genuine() -> None:
        bundle = _complete_bundle()
        bundle["fixture"] = False
        bundle["consensus"]["fixture"] = False
        bundle["issuer_original"]["fixture"] = False
        receipt_utf8, receipt_sha256, receipt_nbytes = _attest(consensus_attestation_body(bundle["consensus"]))
        bundle["consensus"]["receipt_utf8"] = receipt_utf8
        bundle["consensus"]["receipt_sha256"] = receipt_sha256
        bundle["consensus"]["receipt_nbytes"] = receipt_nbytes
        bundle["consensus_vintages"] = [bundle["consensus"]]
        document_utf8, document_sha256, document_nbytes = _attest(issuer_attestation_body(bundle["issuer_original"]))
        bundle["issuer_original"]["document_utf8"] = document_utf8
        bundle["issuer_original"]["document_sha256"] = document_sha256
        bundle["issuer_original"]["document_nbytes"] = document_nbytes
        summary = adapt_prospective_readiness(
            {"consensus_snapshots": [], "events": []},
            as_of=AS_OF_FIXTURE,
            receipt_bundles=[bundle],
        )
        assert summary["receipts"][0]["genuine_verified_actual"] is False
        assert summary["receipts"][0]["prospective_evidence"] is False
        assert summary["counts"]["issuer_receipts_genuine_verified"] == 0
        assert "non_fixture_not_certified_by_unwired_validator" in summary["receipts"][0]["gaps"]


    def test_late_consensus_and_future_clock_fail_closed() -> None:
        late = _complete_bundle()
        late["consensus"]["snapshot_ts"] = "2027-01-08T21:05:00Z"
        receipt_utf8, receipt_sha256, receipt_nbytes = _attest(consensus_attestation_body(late["consensus"]))
        late["consensus"]["receipt_utf8"] = receipt_utf8
        late["consensus"]["receipt_sha256"] = receipt_sha256
        late["consensus"]["receipt_nbytes"] = receipt_nbytes
        late["consensus_vintages"] = [late["consensus"]]
        late_summary = adapt_prospective_readiness(
            {"consensus_snapshots": [], "events": []},
            as_of=AS_OF_FIXTURE,
            receipt_bundles=[late],
        )
        assert late_summary["receipts"][0]["fixture_verified_actual"] is False
        assert "late_consensus" in late_summary["receipts"][0]["gaps"]

        future = _complete_bundle()
        future_summary = adapt_prospective_readiness(
            {"consensus_snapshots": [], "events": []},
            as_of="2027-01-07T12:00:00Z",
            receipt_bundles=[future],
        )
        assert future_summary["receipts"][0]["fixture_verified_actual"] is False
        gaps = future_summary["receipts"][0]["gaps"]
        assert any(gap.endswith("_after_as_of") for gap in gaps)

        naive = adapt_prospective_readiness({"consensus_snapshots": [], "events": []}, as_of="2027-01-08")
        _assert_unmeasured_contract(naive)
        assert naive["maturity_deferred"] is True
        assert "as_of_must_be_timezone_aware" in naive["maturity_deferred_reasons"]
        assert naive["counts"]["matured_events"] is None


    def test_complete_fixture_inputs_can_assess_maturity_without_scoring() -> None:
        sessions = _weekdays(FILL, 25)
        as_of = _as_of_after_close(sessions[24])
        summary = adapt_prospective_readiness(
            {"consensus_snapshots": [], "events": [_fixture_event()]},
            as_of=as_of,
            receipt_bundles=[_complete_bundle()],
            outcome_inputs=_outcome_inputs(sessions),
        )
        _assert_unmeasured_contract(summary)
        assert summary["maturity_deferred"] is False
        assert summary["event_partition"] == "fixture_only"
        assert summary["counts"]["real_events"] == 0
        assert summary["counts"]["fixture_events"] == 1
        assert summary["counts"]["measurable_events"] is None
        assert summary["counts"]["matured_events"] is None
        assert summary["counts"]["real_measurable_events"] is None
        assert summary["counts"]["real_matured_events"] is None
        assert summary["counts"]["fixture_measurable_events"] == 1
        assert summary["counts"]["fixture_matured_events"] == 1
        assert summary["counts"]["real_peer_assessed_events"] is None
        assert summary["counts"]["fixture_peer_feasible_events"] == 1
        assert summary["events"][0]["fixture"] is True
        assert summary["events"][0]["fixture_flag"] == "fixture"
        assert summary["events"][0]["peer_readiness_is_synthetic"] is True
        assert summary["events"][0]["fixture_readiness_is_not_prospective_evidence"] is True
        assert summary["events"][0]["returns_scored"] is False
        assert summary["events"][0]["matured"] is True
        assert summary["primary_endpoint"] is None
        assert summary["counts"]["issuer_receipts_genuine_verified"] == 0


    def test_incomplete_session_peer_inputs_defer_maturity() -> None:
        sessions = _weekdays(FILL, 25)
        incomplete = _outcome_inputs(sessions)
        incomplete["peers"] = None
        summary = adapt_prospective_readiness(
            {"consensus_snapshots": [], "events": [_fixture_event()]},
            as_of=_as_of_after_close(sessions[24]),
            outcome_inputs=incomplete,
        )
        assert summary["maturity_deferred"] is True
        assert summary["counts"]["matured_events"] is None
        assert "peers_missing" in summary["maturity_deferred_reasons"]
        assert summary["events"] == []


    def test_loader_does_not_write_or_mutate_protected_artifacts(tmp_path: Path) -> None:
        before = _protected_hashes()
        ledger = _write_ledger(
            tmp_path,
            {
                "consensus_snapshots": [],
                "events": [],
                "updated_at": "2026-12-29T21:00:00Z",
            },
        )
        snapshot = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
        payload = load_prospective_evidence(tmp_path, as_of="2026-12-29T21:10:27Z")
        after_files = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
        assert after_files == snapshot
        assert ledger.read_bytes() == snapshot[ledger]
        assert _protected_hashes() == before
        assert payload["promotion"] is False
        assert payload["confidence_score"] is None
        assert payload["readiness"]["locks"]["ok"] is True
        stored = tmp_path / "stored_ledger"
        _write_ledger(
            stored,
            {
                "consensus_snapshots": [{"ticker": f"FIX{index}", "fixture": True} for index in range(3)],
                "events": [],
                "updated_at": "2026-12-29T21:00:00Z",
            },
        )
        live = load_prospective_evidence(stored)
        assert live["enrollment"]["consensus_snapshots"] == 3
        assert live["enrollment"]["candidate_events"] == 0
        assert live["readiness"]["counts"]["real_events"] == 0
        assert live["readiness"]["counts"]["matured_events"] is None
        assert live["readiness"]["counts"]["real_matured_events"] is None
        assert live["readiness"]["counts"]["fixture_matured_events"] is None
        assert live["readiness"]["status"] == "UNMEASURED"
        assert live["readiness"]["event_partition"] == "empty"
        assert _protected_hashes() == before


    def test_summarize_missing_and_empty_are_distinct() -> None:
        missing = summarize_persisted_readiness(None, ledger_available=False)
        empty = summarize_persisted_readiness(
            {"consensus_snapshots": [], "events": [], "updated_at": "2026-12-29T21:00:00Z"},
            ledger_available=True,
        )
        assert missing["counts"]["real_events"] is None
        assert empty["counts"]["real_events"] == 0
        assert missing["counts"]["matured_events"] is None
        assert empty["counts"]["matured_events"] is None
        assert missing["counts"]["real_matured_events"] is None
        assert empty["counts"]["real_matured_events"] is None
        assert missing["event_partition"] == "unknown"
        assert empty["event_partition"] == "empty"
