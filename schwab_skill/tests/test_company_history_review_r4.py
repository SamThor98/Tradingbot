"""Candidate history rejects acceptance clocks after the reviewed cutoff."""

from __future__ import annotations

from typing import Any

import pytest

LATE = "2026-12-30T00:00:00.000Z"
ON_TIME = "2026-12-29T21:05:00.000Z"


def _receipt(**overrides: Any) -> dict[str, Any]:
    row = {
        "accn": "0000000000-26-000001",
        "tag": "Revenues",
        "filed": "2026-12-29",
        "accepted_at": ON_TIME,
        "availability_basis": "intraday_acceptance",
        "period_end": "2026-09-30",
        "pit_eligible": False,
        "backtest_eligible": False,
    }
    row.update(overrides)
    return row


def _direct(**overrides: Any) -> dict[str, Any]:
    provenance: dict[str, Any] = {
            "filed": "2026-12-29",
            "accepted_at": ON_TIME,
            "unit": "USD",
            "pit_eligible": False,
            "backtest_eligible": False,
            "accn": "0000000000-26-000001",
            "tag": "Revenues",
        }
    provenance.update(overrides)
    field: dict[str, Any] = {
        "status": "measured",
        "raw": 1,
        "value": "1",
        "usd_millions": "0",
        "raw_unit": "USD",
        "derived": False,
        "provenance": provenance,
    }
    return field


def _derived(**overrides: Any) -> dict[str, Any]:
    provenance: dict[str, Any] = {
            "filed": "2026-12-01",
            "accepted_at": "2026-12-01T21:05:00.000Z",
            "unit": "USD",
            "pit_eligible": False,
            "backtest_eligible": False,
            "component_accessions": ["0000000000-26-000001", "0000000000-26-000002"],
            "component_tags": ["Revenues", "Revenues"],
            "component_filed": ["2026-12-01", "2026-12-01"],
            "component_accepted_at": ["2026-12-01T21:05:00.000Z", "2026-12-01T21:05:00.000Z"],
        }
    provenance.update(overrides)
    field: dict[str, Any] = {
        "status": "measured",
        "raw": 1,
        "value": "1",
        "usd_millions": "0",
        "raw_unit": "USD",
        "derived": True,
        "provenance": provenance,
    }
    return field


@pytest.mark.parametrize("module_name", ["candidate", "shard"])
def test_receipt_accepted_after_cutoff_is_rejected(module_name: str) -> None:
    module = _module(module_name)
    assert module._verify_receipts([_receipt()]) is None
    assert module._verify_receipts([_receipt(accepted_at=LATE)]) == "receipt_accepted_at_invalid"


@pytest.mark.parametrize("module_name", ["candidate", "shard"])
def test_measured_field_accepted_after_cutoff_is_rejected(module_name: str) -> None:
    module = _module(module_name)
    assert module._verify_measured_field("revenue", _direct()) is None
    assert module._verify_measured_field("revenue", _direct(accepted_at=LATE)) == "measured_accepted_at_invalid"


@pytest.mark.parametrize("module_name", ["candidate", "shard"])
def test_derived_component_clocks_after_cutoff_are_rejected(module_name: str) -> None:
    module = _module(module_name)
    assert module._verify_measured_field("revenue", _derived()) is None
    late_accepted = _derived(component_accepted_at=["2026-12-01T21:05:00.000Z", LATE])
    late_filed = _derived(component_filed=["2026-12-01", "2026-12-30"])
    assert module._verify_measured_field("revenue", late_accepted) == "derived_accepted_at_invalid"
    assert module._verify_measured_field("revenue", late_filed) == "measured_filed_invalid"


def _module(name: str) -> Any:
    if name == "candidate":
        from core import research_candidate_company_operating_history as module
    else:
        from core import research_shard_company_operating_history as module
    return module
