"""Deterministic CIO decision-evidence completeness tests. Synthetic records only."""

from __future__ import annotations

from datetime import datetime

from core.decision_evidence import (
    assess_decision_evidence,
    inspect_claim,
    parse_aware_timestamp,
    project_filing_event,
    project_inbox_item,
    refuse_decision_send,
)

AS_OF = "2026-12-29T21:00:00Z"


def _as_of() -> datetime:
    parsed = parse_aware_timestamp(AS_OF)
    assert parsed is not None
    return parsed


def _complete_claim(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "claim_id": "c1",
        "ticker": "UFPT",
        "statement": "Gross margin expanded versus the prior 10-Q.",
        "statement_kind": "fact",
        "facts": ["10-Q accession 0000000000-26-000001 reports gross margin 41.2% versus 38.0%."],
        "inference": "",
        "source_identity": "0000000000-26-000001",
        "source_available_at": "2026-12-20T16:05:00Z",
        "source_availability": "available",
        "provenance_status": "verified",
        "time_horizon": "next reported quarter",
        "measurable_change": "gross_margin_qoq",
        "falsifier": "Next 10-Q gross margin is at or below 38.0%.",
        "contrasting_interpretation": "The margin change is mix, not pricing power.",
        "missing_inputs": [],
        "polarity": "bullish",
        "stale_after_sec": 2_592_000,
        "evidence_verified": True,
    }
    row.update(overrides)
    return row


def test_parse_aware_timestamp_rejects_naive_and_date_only() -> None:
    assert parse_aware_timestamp("2026-12-29T21:00:00Z") is not None
    assert parse_aware_timestamp("2026-12-29T21:00:00") is None
    assert parse_aware_timestamp("2026-12-29") is None
    assert parse_aware_timestamp(None) is None


def test_complete_verified_claim_is_ready() -> None:
    payload = assess_decision_evidence([_complete_claim()], as_of=AS_OF)
    assert payload["ready"] is True
    assert payload["status"] == "ready"
    assert payload["sends_decision"] is False
    assert payload["places_order"] is False
    assert payload["conviction"] is None
    assert payload["alpha_rank"] is None
    assert payload["promotion"] is False
    report = payload["claim_reports"][0]
    assert report["complete"] is True
    assert report["missing_fields"] == []


def test_missing_required_fields_are_not_inferred() -> None:
    claim = _complete_claim()
    for field in (
        "source_identity",
        "time_horizon",
        "measurable_change",
        "falsifier",
        "contrasting_interpretation",
        "statement_kind",
        "source_availability",
        "provenance_status",
        "facts",
        "missing_inputs",
        "inference",
    ):
        incomplete = dict(claim)
        incomplete.pop(field)
        report = inspect_claim(incomplete, as_of=_as_of())
        assert field in report["missing_fields"]
        assert report["ready"] is False
        assert incomplete.get(field) is None


def test_empty_missing_inputs_list_is_explicit_and_allowed() -> None:
    report = inspect_claim(_complete_claim(missing_inputs=[]), as_of=_as_of())
    assert "missing_inputs" not in report["missing_fields"]
    omitted = _complete_claim()
    omitted.pop("missing_inputs")
    omitted_report = inspect_claim(omitted, as_of=_as_of())
    assert "missing_inputs" in omitted_report["missing_fields"]


def test_inference_requires_cited_facts_and_inference_text() -> None:
    claim = _complete_claim(
        statement_kind="inference",
        statement="Margin expansion implies durable pricing power.",
        inference="Margin expansion implies durable pricing power.",
        facts=["10-Q accession 0000000000-26-000001 reports gross margin 41.2% versus 38.0%."],
    )
    ready = inspect_claim(claim, as_of=_as_of())
    assert ready["ready"] is True
    no_facts = dict(claim)
    no_facts["facts"] = []
    blocked = inspect_claim(no_facts, as_of=_as_of())
    assert "inference_without_cited_facts" in blocked["defects"]
    assert blocked["ready"] is False


def test_fact_claim_cannot_smuggle_inference_text() -> None:
    claim = _complete_claim(inference="This proves the thesis.")
    report = inspect_claim(claim, as_of=_as_of())
    assert "fact_claim_carries_inference_text" in report["defects"]
    assert report["ready"] is False


def test_as_of_cutoff_blocks_lookahead_and_invalid_clocks() -> None:
    future = assess_decision_evidence(
        [_complete_claim(source_available_at="2026-12-30T00:00:00Z")],
        as_of=AS_OF,
    )
    assert future["ready"] is False
    assert future["claim_reports"][0]["lookahead"] is True
    naive = assess_decision_evidence([_complete_claim()], as_of="2026-12-29T21:00:00")
    assert naive["status"] == "as_of_invalid"
    date_only_source = inspect_claim(
        _complete_claim(source_available_at="2026-12-20"),
        as_of=_as_of(),
    )
    assert "source_available_at_not_timezone_aware" in date_only_source["defects"]
    assert date_only_source["ready"] is False


def test_stale_and_unverified_provenance_fail_closed() -> None:
    stale = inspect_claim(
        _complete_claim(provenance_status="stale"),
        as_of=_as_of(),
    )
    assert stale["stale"] is True
    assert stale["ready"] is False
    unverified = inspect_claim(
        _complete_claim(source_availability="unverified", evidence_verified=False),
        as_of=_as_of(),
    )
    assert unverified["unverified"] is True
    assert "evidence_unverified" in unverified["defects"]
    aged = inspect_claim(
        _complete_claim(source_available_at="2026-01-01T00:00:00Z", stale_after_sec=3600),
        as_of=_as_of(),
    )
    assert "source_older_than_declared_stale_after_sec" in aged["defects"]
    assert aged["ready"] is False


def test_duplicates_are_flagged_not_ranked() -> None:
    first = _complete_claim(claim_id="c1")
    second = _complete_claim(claim_id="c2")
    payload = assess_decision_evidence([first, second], as_of=AS_OF)
    assert payload["ready"] is False
    kinds = {row["kind"] for row in payload["duplicates"]}
    assert "duplicate_fingerprint" in kinds
    assert "duplicate_statement" in kinds
    assert payload["conviction"] is None
    assert payload["alpha_rank"] is None
    assert "rank" not in payload
    assert "score" not in payload


def test_contradictions_are_flagged_not_ranked() -> None:
    bull = _complete_claim(claim_id="bull", polarity="bullish")
    bear = _complete_claim(
        claim_id="bear",
        statement="Gross margin contracted versus the prior 10-Q.",
        polarity="bearish",
        facts=["Synthetic fixture: margin 36.0% versus 38.0%."],
        source_identity="0000000000-26-000002",
        falsifier="Next 10-Q gross margin is at or above 38.0%.",
    )
    payload = assess_decision_evidence([bull, bear], as_of=AS_OF)
    assert payload["ready"] is False
    kinds = {row["kind"] for row in payload["contradictions"]}
    assert "opposing_polarity_same_change" in kinds
    falsifier_hit = _complete_claim(
        claim_id="kill",
        statement="Next 10-Q gross margin is at or below 38.0%.",
        source_identity="0000000000-26-000003",
        measurable_change="gross_margin_next_print",
        polarity="bearish",
        facts=["Synthetic fixture falsifier observation."],
    )
    mixed = assess_decision_evidence([bull, falsifier_hit], as_of=AS_OF)
    mixed_kinds = {row["kind"] for row in mixed["contradictions"]}
    assert "statement_equals_other_falsifier" in mixed_kinds


def test_inbox_projection_does_not_invent_epistemic_fields() -> None:
    item = {
        "id": "candidate-UFPT",
        "ticker": "UFPT",
        "kind": "candidate",
        "thesis": "Last-scan candidate. Rank is not a trade instruction.",
        "evidence": "Stored signal score 81. No stored filing event.",
        "risk_challenge": "Health probe connected. Open the company file and challenge the thesis before any queue action.",
        "scan_at": "2026-12-29T14:47:00Z",
        "event_date": None,
        "places_order": False,
    }
    projected = project_inbox_item(item)
    assert projected["statement"] == item["thesis"]
    assert "falsifier" not in projected
    assert "time_horizon" not in projected
    assert "contrasting_interpretation" not in projected
    assert "missing_inputs" not in projected
    assert "statement_kind" not in projected
    assert "source_identity" not in projected
    payload = assess_decision_evidence([], as_of=AS_OF, inbox_items=[item])
    inspection = payload["projected_inbox"][0]["inspection"]
    for field in (
        "source_identity",
        "source_available_at",
        "time_horizon",
        "measurable_change",
        "falsifier",
        "contrasting_interpretation",
        "missing_inputs",
        "statement_kind",
        "facts",
    ):
        assert field in inspection["missing_fields"]
    assert "inference" not in projected
    assert payload["ready"] is False


def test_filing_projection_does_not_invent_epistemic_fields() -> None:
    event = {
        "event_key": "evt-1",
        "ticker": "JAKK",
        "accession": "0000000000-26-000010",
        "event_date": "2026-12-28",
        "source": "diff",
        "change_type": "buyback",
        "direction": "bullish",
        "severity": 2,
        "summary": "Board authorized a repurchase.",
        "evidence": "Board authorized repurchase of up to an additional $50 million of stock",
        "llm_used": False,
    }
    projected = project_filing_event(event)
    assert projected["source_identity"] == event["accession"]
    assert projected["measurable_change"] == "buyback"
    assert "source_available_at" not in projected
    assert "time_horizon" not in projected
    assert "falsifier" not in projected
    assert "contrasting_interpretation" not in projected
    assert "statement_kind" not in projected
    payload = assess_decision_evidence([], as_of=AS_OF, filing_events=[event])
    inspection = payload["projected_filings"][0]["inspection"]
    assert "time_horizon" in inspection["missing_fields"]
    assert "falsifier" in inspection["missing_fields"]
    assert "source_available_at" in inspection["missing_fields"]
    assert payload["ready"] is False


def test_assessment_is_deterministic_and_never_sends() -> None:
    claims = [
        _complete_claim(claim_id="b"),
        _complete_claim(claim_id="a", ticker="JAKK", statement="Inventory declined."),
    ]
    first = assess_decision_evidence(claims, as_of=AS_OF)
    second = assess_decision_evidence(list(reversed(claims)), as_of=AS_OF)
    assert first["claim_reports"] == second["claim_reports"]
    refused = refuse_decision_send(first)
    assert refused["sent"] is False
    assert refused["sends_decision"] is False
    assert refused["places_order"] is False
    assert refused["conviction"] is None
    empty = assess_decision_evidence([], as_of=AS_OF)
    assert empty["status"] == "no_claims"
    assert empty["ready"] is False
