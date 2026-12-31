"""Wave-6 fixture/real partition tests. Synthetic inputs only; never scores returns."""

from __future__ import annotations

import hashlib
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from core.prospective_evidence import load_prospective_evidence
from core.prospective_readiness_adapter import (
    EDGE_PROSPECTIVE_AVAILABLE,
    adapt_prospective_readiness,
    event_partition_label,
    fixture_flag_kind,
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

SKILL = Path(__file__).resolve().parent.parent
NY = ZoneInfo("America/New_York")
FILL = date(2027, 1, 8)
PROTECTED = (
    SKILL / "signal_edge_ledger.json",
    SKILL / "phase1_progress_signal_gate.json",
    SKILL / "research" / "edge_preregistration_cycle4.json",
    SKILL / "research" / "edge_amendment_e1_m1_prospective.json",
    SKILL / "research" / "out" / "prospective" / "evidence_ledger.json",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _weekdays(start: date, n: int) -> list[date]:
    out: list[date] = []
    day = start
    while len(out) < n:
        if day.weekday() < 5:
            out.append(day)
        day += timedelta(days=1)
    return out


def _iso_z(stamp: datetime) -> str:
    return stamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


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


def _as_of_after_close(session: date) -> str:
    stamp = datetime(session.year, session.month, session.day, 16, 5, tzinfo=NY)
    return _iso_z(stamp)


def _event(*, fixture: object = True, event_id: str = "FIX-PART-1", ticker: str = "AAA") -> dict:
    row = {
        "event_id": event_id,
        "ticker": ticker,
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
        "fixture": fixture,
    }
    return row


def _peers(*, week: str = "2027-W01", feasible: bool = True) -> list[dict]:
    return [
        {
            "ticker": "BBB",
            "first_executable_week": week,
            "sector_etf": "XLK" if feasible else "XLF",
            "dollar_volume_quintile": 3,
            "qualifying_surprise": False,
        }
    ]


def _outcome_inputs(sessions: list[date], event: dict, *, peers: list[dict] | None = None) -> dict:
    return {
        "event": event,
        "cash_calendar": _bars(sessions),
        "ticker_bars": _bars(sessions),
        "spy_bars": _bars(sessions),
        "sector_bars": _bars(sessions),
        "peers": _peers() if peers is None else peers,
        "session_clocks": _clocks(sessions),
    }


def _assert_unmeasured(summary: dict) -> None:
    assert summary["status"] == "UNMEASURED"
    assert summary["promotion"] is False
    assert summary["returns_scored"] is False
    assert summary["primary_endpoint"] is None
    assert summary["confidence_score"] is None
    assert summary["plugin_live"] == "regime_v2_only"
    assert summary["counts_are_real_only"] is True
    assert summary["synthetic_peer_readiness"] is False
    assert summary["counts"]["real_measurable_events"] == summary["counts"]["measurable_events"]
    assert summary["counts"]["real_matured_events"] == summary["counts"]["matured_events"]


def test_fixture_flag_kind_and_partition_labels() -> None:
    assert fixture_flag_kind({"ticker": "AAA"}) == "malformed"
    assert fixture_flag_kind({"fixture": False}) == "real"
    assert fixture_flag_kind({"fixture": True}) == "fixture"
    assert fixture_flag_kind({"fixture": "true"}) == "malformed"
    assert fixture_flag_kind({"fixture": 1}) == "malformed"
    assert fixture_flag_kind({"fixture": None}) == "malformed"
    assert event_partition_label(real_n=0, fixture_n=2, malformed_n=0) == "fixture_only"
    assert event_partition_label(real_n=1, fixture_n=1, malformed_n=0) == "mixed"
    assert event_partition_label(real_n=1, fixture_n=0, malformed_n=1) == "malformed"
    assert event_partition_label(real_n=None, fixture_n=None, malformed_n=None) == "unknown"
    assert event_partition_label(real_n=0, fixture_n=0, malformed_n=0) == "empty"


def test_fixture_only_keeps_real_maturity_unknown() -> None:
    sessions = _weekdays(FILL, 25)
    event = _event()
    summary = adapt_prospective_readiness(
        {"consensus_snapshots": [], "events": [event]},
        as_of=_as_of_after_close(sessions[24]),
        outcome_inputs=_outcome_inputs(sessions, event),
    )
    _assert_unmeasured(summary)
    assert summary["event_partition"] == "fixture_only"
    assert summary["counts"]["real_events"] == 0
    assert summary["counts"]["fixture_events"] == 1
    assert summary["counts"]["measurable_events"] is None
    assert summary["counts"]["matured_events"] is None
    assert summary["counts"]["fixture_measurable_events"] == 1
    assert summary["counts"]["fixture_matured_events"] == 1
    assert summary["counts"]["real_peer_feasible_events"] is None
    assert summary["counts"]["fixture_peer_feasible_events"] == 1
    assert summary["events"][0]["fixture"] is True
    assert summary["events"][0]["peer_readiness_is_synthetic"] is True
    assert summary["events"][0]["returns_scored"] is False
    assert "no_real_observations_for_real_only_maturity" in summary["maturity_deferred_reasons"]


def test_mixed_book_counts_real_and_fixture_separately() -> None:
    sessions = _weekdays(FILL, 25)
    fixture_event = _event()
    real_event = _event(fixture=False, event_id="REAL-PART-1", ticker="CCC")
    summary = adapt_prospective_readiness(
        {"consensus_snapshots": [], "events": [fixture_event, real_event]},
        as_of=_as_of_after_close(sessions[24]),
        outcome_inputs=[
            _outcome_inputs(sessions, fixture_event),
            _outcome_inputs(sessions, real_event),
        ],
    )
    _assert_unmeasured(summary)
    assert summary["event_partition"] == "mixed"
    assert summary["counts"]["real_events"] == 1
    assert summary["counts"]["fixture_events"] == 1
    assert summary["counts"]["measurable_events"] == 1
    assert summary["counts"]["matured_events"] == 1
    assert summary["counts"]["real_measurable_events"] == 1
    assert summary["counts"]["real_matured_events"] == 1
    assert summary["counts"]["fixture_measurable_events"] == 1
    assert summary["counts"]["fixture_matured_events"] == 1
    assert summary["counts"]["real_peer_feasible_events"] == 1
    assert summary["counts"]["fixture_peer_feasible_events"] == 1
    flags = {row["event_id"]: row for row in summary["events"]}
    assert flags["FIX-PART-1"]["fixture"] is True
    assert flags["REAL-PART-1"]["fixture"] is False
    assert flags["REAL-PART-1"]["peer_readiness_is_synthetic"] is False
    assert flags["FIX-PART-1"]["returns_scored"] is False
    assert flags["REAL-PART-1"]["returns_scored"] is False


def test_real_assessed_zero_is_measured_not_unknown() -> None:
    sessions = _weekdays(FILL, 25)
    real_event = _event(fixture=False, event_id="REAL-PART-0", ticker="CCC")
    summary = adapt_prospective_readiness(
        {"consensus_snapshots": [], "events": [real_event]},
        as_of=_as_of_after_close(sessions[24]),
        outcome_inputs=_outcome_inputs(sessions, real_event, peers=_peers(feasible=False)),
    )
    _assert_unmeasured(summary)
    assert summary["event_partition"] == "real_only"
    assert summary["counts"]["real_events"] == 1
    assert summary["counts"]["measurable_events"] == 1
    assert summary["counts"]["matured_events"] == 0
    assert summary["counts"]["real_matured_events"] == 0
    assert summary["counts"]["fixture_matured_events"] is None
    assert summary["counts"]["real_peer_assessed_events"] == 1
    assert summary["counts"]["real_peer_feasible_events"] == 0
    assert summary["events"][0]["fixture"] is False
    assert summary["events"][0]["matured"] is False
    assert summary["maturity_deferred"] is True


def test_malformed_fixture_flag_fail_closed_real_counts() -> None:
    sessions = _weekdays(FILL, 25)
    malformed = _event(fixture="true", event_id="BAD-PART-1")
    real_event = _event(fixture=False, event_id="REAL-PART-1", ticker="CCC")
    summary = adapt_prospective_readiness(
        {"consensus_snapshots": [], "events": [malformed, real_event]},
        as_of=_as_of_after_close(sessions[24]),
        outcome_inputs=[
            _outcome_inputs(sessions, malformed),
            _outcome_inputs(sessions, real_event),
        ],
    )
    _assert_unmeasured(summary)
    assert summary["event_partition"] == "malformed"
    assert summary["counts"]["malformed_fixture_flag_events"] == 1
    assert summary["counts"]["real_events"] == 1
    assert summary["counts"]["fixture_events"] == 0
    assert summary["counts"]["measurable_events"] is None
    assert summary["counts"]["matured_events"] is None
    assert summary["counts"]["real_peer_assessed_events"] is None
    assert summary["maturity_deferred"] is True
    assert "malformed_fixture_flag" in summary["maturity_deferred_reasons"]
    kinds = {row["event_id"]: row["fixture_flag"] for row in summary["events"]}
    assert kinds["BAD-PART-1"] == "malformed"
    assert kinds["REAL-PART-1"] == "real"
    assert all(row["returns_scored"] is False for row in summary["events"])


def test_unknown_ledger_counts_stay_null_not_zero() -> None:
    missing = summarize_persisted_readiness(None, ledger_available=False)
    malformed = summarize_persisted_readiness(None, ledger_available=True, ledger_malformed=True)
    _assert_unmeasured(missing)
    _assert_unmeasured(malformed)
    for summary in (missing, malformed):
        assert summary["counts"]["real_events"] is None
        assert summary["counts"]["fixture_events"] is None
        assert summary["counts"]["measurable_events"] is None
        assert summary["counts"]["matured_events"] is None
        assert summary["counts"]["fixture_matured_events"] is None
        assert summary["counts"]["malformed_fixture_flag_events"] is None
        assert summary["event_partition"] == "unknown"


def test_clock_fail_closed_does_not_invent_real_maturity() -> None:
    sessions = _weekdays(FILL, 25)
    event = _event()
    inputs = _outcome_inputs(sessions, event)
    inputs.pop("session_clocks")
    summary = adapt_prospective_readiness(
        {"consensus_snapshots": [], "events": [event]},
        as_of=_as_of_after_close(sessions[24]),
        outcome_inputs=inputs,
    )
    _assert_unmeasured(summary)
    assert summary["maturity_deferred"] is True
    assert summary["counts"]["matured_events"] is None
    assert summary["counts"]["fixture_matured_events"] is None
    assert summary["session_clocks_supplied"] is False
    assert "regular_close_assumption_forbidden" in summary["maturity_deferred_reasons"]
    assert summary["events"] == []


def test_adapter_does_not_mutate_inputs_or_protected_artifacts() -> None:
    before = {str(path): _sha256(path) for path in PROTECTED}
    sessions = _weekdays(FILL, 25)
    event = _event()
    payload = {"consensus_snapshots": [], "events": [event], "updated_at": _as_of_after_close(sessions[24])}
    inputs = _outcome_inputs(sessions, event)
    original_payload = deepcopy(payload)
    original_inputs = deepcopy(inputs)
    summary = adapt_prospective_readiness(
        payload,
        as_of=payload["updated_at"],
        outcome_inputs=inputs,
    )
    _assert_unmeasured(summary)
    assert payload == original_payload
    assert inputs == original_inputs
    live = load_prospective_evidence(SKILL)
    assert live["readiness"]["counts"]["real_events"] == 0
    assert live["readiness"]["counts"]["matured_events"] is None
    assert live["readiness"]["counts"]["fixture_events"] == 0
    assert live["promotion"] is False
    assert {str(path): _sha256(path) for path in PROTECTED} == before


def test_missing_fixture_flag_never_counts_as_genuine() -> None:
    sessions = _weekdays(FILL, 25)
    missing = _event(fixture=False, event_id="MISSING-FLAG-1")
    missing.pop("fixture")
    summary = adapt_prospective_readiness(
        {"consensus_snapshots": [], "events": [missing]},
        as_of=_as_of_after_close(sessions[24]),
        outcome_inputs=_outcome_inputs(sessions, missing),
    )
    _assert_unmeasured(summary)
    assert summary["event_partition"] == "malformed"
    assert summary["counts"]["real_events"] == 0
    assert summary["counts"]["real_matured_events"] is None
    assert summary["counts"]["real_peer_assessed_events"] is None
    assert summary["events"][0]["fixture"] is None
    assert summary["events"][0]["peer_feasible"] is None
    assert summary["events"][0]["matured"] is False
