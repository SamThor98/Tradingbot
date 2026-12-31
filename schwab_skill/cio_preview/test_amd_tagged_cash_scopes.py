"""Guarded AMD tagged cash-scope tests. File-only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import amd_tagged_cash_scopes as amd

ROOT = Path(__file__).resolve().parent


def test_descriptive_payload_pins_and_independent_receipts() -> None:
    data = amd.load_scopes("AMD", "2026-12-29", operator=True, audience="operator")
    assert data["status"] == "descriptive"
    assert data["official_reconciliation"] is False
    assert data["official_candidate_ocf"] is None
    assert data["chosen_alias"] is None
    assert data["face_captions_present"] is False
    assert data["conventional_fcf"] is None
    assert data["pit_eligible"] is False
    assert data["promotion"] is False
    periods = {row["end"]: row for row in data["periods"]}
    assert periods["2025-03-29"]["scopes"]["total"]["raw"] == 939000000
    assert periods["2025-03-29"]["scopes"]["continuing"]["raw"] is None
    assert periods["2025-03-29"]["scopes"]["discontinued"]["raw"] is None
    assert periods["2025-06-28"]["scopes"]["total"]["raw"] == 2950000000
    assert periods["2025-06-28"]["scopes"]["continuing"]["raw"] == 2401000000
    assert periods["2025-06-28"]["scopes"]["discontinued"]["raw"] == 549000000
    assert periods["2025-09-27"]["scopes"]["total"]["raw"] == 5109000000
    assert periods["2025-12-27"]["scopes"]["total"]["raw"] == 7709000000
    assert periods["2025-12-27"]["scope_identity"]["exact"] is True
    assert periods["2025-06-28"]["single_quarter"] is False
    assert periods["2025-12-27"]["ttm"] is False
    raw = (ROOT / "out" / "amd_tagged_cash_scopes.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == amd.PAYLOAD_SHA256
    canonical = json.dumps(
        {key: value for key, value in data.items() if key != "payload_digest"},
        sort_keys=True,
        separators=(",", ":"),
    )
    assert hashlib.sha256(canonical.encode("utf-8")).hexdigest() == amd.PAYLOAD_DIGEST
    facts = json.loads(
        (ROOT / "out" / "companyfacts" / "CIK0000002488.json").read_text(
            encoding="utf-8"
        )
    )
    rows = facts["facts"]["us-gaap"]["NetCashProvidedByUsedInOperatingActivities"][
        "units"
    ]["USD"]
    original = [
        row
        for row in rows
        if row.get("accn") == "0000002488-26-000018" and row.get("end") == "2025-12-27"
    ]
    assert len(original) == 1
    assert original[0]["val"] == 7709000000
    assert original[0]["start"] == "2024-12-29"
    continuing = facts["facts"]["us-gaap"][
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"
    ]["units"]["USD"]
    q1_continuing = [
        row
        for row in continuing
        if row.get("accn") == "0000002488-25-000047" and row.get("end") == "2025-03-29"
    ]
    assert q1_continuing == []
    discontinued = facts["facts"]["us-gaap"][
        "CashProvidedByUsedInOperatingActivitiesDiscontinuedOperations"
    ]["units"]["USD"]
    q1_discontinued = [
        row
        for row in discontinued
        if row.get("accn") == "0000002488-25-000047" and row.get("end") == "2025-03-29"
    ]
    assert q1_discontinued == []


def test_operator_query_path_tenant_rejected_before_disk() -> None:
    with patch.object(
        amd, "_verified_bytes", side_effect=AssertionError("unexpected disk")
    ):
        assert amd.load_scopes("AMD")["reason"] == "operator_only"
        assert amd.load_scopes("AMD", operator=True, audience="tenant")["reason"] == (
            "operator_only"
        )
        assert amd.load_scopes("AMD", operator="true", audience="operator")[
            "reason"
        ] == ("operator_only")
        assert amd.load_scopes("AMD", operator=1, audience="operator")["reason"] == (
            "operator_only"
        )
        assert amd.load_scopes("MU", operator=True)["reason"] == "scope_not_reviewed"
        assert (
            amd.load_scopes("AMD", "2026-12-28", operator=True)["reason"]
            == "scope_not_reviewed"
        )
        assert (
            amd.load_scopes(
                "AMD", operator=True, query={"ticker": "AMD", "tenant": "desk"}
            )["reason"]
            == "unexpected_query_parameter"
        )
        assert (
            amd.load_scopes(
                "AMD",
                operator=True,
                query={"ticker": "AMD", "as_of": ["2026-12-29"]},
            )["reason"]
            == "unexpected_query_parameter"
        )
        assert (
            amd.load_scopes("AMD", operator=True, path="C:/secret")["reason"]
            == "caller_path_or_tenant_rejected"
        )
        assert (
            amd.load_scopes("AMD", operator=True, tenant="desk")["reason"]
            == "caller_path_or_tenant_rejected"
        )


def test_tamper_stale_and_zero_fail_closed() -> None:
    payload = ROOT / "out" / "amd_tagged_cash_scopes.json"
    original = payload.read_bytes()
    try:
        payload.write_bytes(b"")
        closed = amd.load_scopes("AMD", operator=True)
        assert closed["reason"] == "pinned_snapshot_unavailable"
        assert closed["periods"] == []
        forged = json.loads(original.decode("utf-8"))
        forged["official_candidate_ocf"] = 7709000000
        forged["chosen_alias"] = "NetCashProvidedByUsedInOperatingActivities"
        payload.write_text(json.dumps(forged, indent=2) + "\n", encoding="utf-8")
        closed = amd.load_scopes("AMD", operator=True)
        assert closed["reason"] == "pinned_snapshot_unavailable"
        stale = json.loads(original.decode("utf-8"))
        stale["as_of"] = "2026-12-28"
        payload.write_text(json.dumps(stale, indent=2) + "\n", encoding="utf-8")
        closed = amd.load_scopes("AMD", operator=True)
        assert closed["reason"] == "pinned_snapshot_unavailable"
        negative = json.loads(original.decode("utf-8"))
        negative["periods"][3]["scopes"]["total"]["raw"] = -7709000000
        negative["periods"][3]["scopes"]["total"]["signed_raw"] = "-7709000000"
        payload.write_text(json.dumps(negative, indent=2) + "\n", encoding="utf-8")
        closed = amd.load_scopes("AMD", operator=True)
        assert closed["reason"] == "pinned_snapshot_unavailable"
        missing = json.loads(original.decode("utf-8"))
        missing["periods"] = missing["periods"][:3]
        payload.write_text(json.dumps(missing, indent=2) + "\n", encoding="utf-8")
        closed = amd.load_scopes("AMD", operator=True)
        assert closed["reason"] == "pinned_snapshot_unavailable"
        duplicate = json.loads(original.decode("utf-8"))
        duplicate["periods"][3] = duplicate["periods"][2]
        payload.write_text(json.dumps(duplicate, indent=2) + "\n", encoding="utf-8")
        closed = amd.load_scopes("AMD", operator=True)
        assert closed["reason"] == "pinned_snapshot_unavailable"
        q1 = json.loads(original.decode("utf-8"))
        q1["periods"][0]["scopes"]["discontinued"]["raw"] = 0
        q1["periods"][0]["scopes"]["discontinued"]["status"] = "measured"
        payload.write_text(json.dumps(q1, indent=2) + "\n", encoding="utf-8")
        closed = amd.load_scopes("AMD", operator=True)
        assert closed["reason"] == "pinned_snapshot_unavailable"
    finally:
        payload.write_bytes(original)
    restored = amd.load_scopes("AMD", operator=True)
    assert restored["status"] == "descriptive"
    assert restored["periods"][0]["scopes"]["total"]["raw"] == 939000000
    assert restored["periods"][0]["scopes"]["continuing"]["raw"] is None
    assert restored["periods"][0]["scopes"]["discontinued"]["raw"] is None
