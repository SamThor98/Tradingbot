"""Wave-4 prospective clock adapter tests. Fixture inputs only."""

from __future__ import annotations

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
    documented_session_clocks,
    inspect_locked_digests,
)

NY = ZoneInfo("America/New_York")
FILL = date(2027, 1, 8)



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


def _clocks(
    sessions: list[date],
    *,
    close_hour: int = 16,
    close_minute: int = 0,
    verified: bool = True,
    close_overrides: dict[date, datetime] | None = None,
) -> list[dict]:
    close_overrides = close_overrides or {}
    rows = []
    for session in sessions:
        open_clock = datetime(session.year, session.month, session.day, 9, 30, tzinfo=NY)
        close_clock = close_overrides.get(
            session,
            datetime(session.year, session.month, session.day, close_hour, close_minute, tzinfo=NY),
        )
        rows.append(
            {
                "session": session.isoformat(),
                "open_ts": _iso_z(open_clock),
                "close_ts": _iso_z(close_clock) if isinstance(close_clock, datetime) else close_clock,
                "verified": verified,
                "source": "synthetic_fixture",
            }
        )
    return rows


def _as_of_after_close(session: date) -> str:
    stamp = datetime(session.year, session.month, session.day, 16, 5, tzinfo=NY)
    return _iso_z(stamp)


def _event(**overrides: object) -> dict:
    row = {
        "event_id": "FIX-CLOCK-1",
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
    row.update(overrides)
    return row


def _peers(*, week: str = "2027-W01") -> list[dict]:
    return [
        {
            "ticker": "BBB",
            "first_executable_week": week,
            "sector_etf": "XLK",
            "dollar_volume_quintile": 3,
            "qualifying_surprise": False,
        }
    ]


def _outcome_inputs(sessions: list[date], **overrides: object) -> dict:
    payload: dict[str, object] = {
        "event": _event(),
        "cash_calendar": _bars(sessions),
        "ticker_bars": _bars(sessions),
        "spy_bars": _bars(sessions),
        "sector_bars": _bars(sessions),
        "peers": _peers(),
        "session_clocks": _clocks(sessions),
    }
    payload.update(overrides)
    return payload


def _adapt(sessions: list[date], as_of: str, **overrides: object) -> dict:
    inputs = _outcome_inputs(sessions)
    inputs.update(overrides)
    return adapt_prospective_readiness(
        {"consensus_snapshots": [], "events": [inputs["event"]]},
        as_of=as_of,
        outcome_inputs=inputs,
    )


def _assert_unmeasured(summary: dict) -> None:
    assert summary["status"] == "UNMEASURED"
    assert summary["promotion"] is False
    assert summary["promotion_verdict"] is None
    assert summary["confidence_score"] is None
    assert summary["primary_endpoint"] is None
    assert summary["returns_scored"] is False
    assert summary["plugin_live"] == "regime_v2_only"
    assert summary["regular_close_assumption_used"] is False
    assert summary["exchange_calendar_certified"] is False
    assert summary["calendar_inferred_from_price_bars"] is False
    assert summary["counts"]["issuer_receipts_genuine_verified"] in (None, 0)
    assert summary["counts_are_real_only"] is True
    assert summary["synthetic_peer_readiness"] is False
    assert summary["counts"]["measurable_events"] is None
    assert summary["counts"]["matured_events"] is None
    assert summary["counts"]["real_measurable_events"] is None
    assert summary["counts"]["real_matured_events"] is None


def test_documented_clocks_are_not_inferred_from_price_bars() -> None:
    sessions = _weekdays(FILL, 25)
    bars_only = {
        "event": _event(),
        "cash_calendar": _bars(sessions),
        "ticker_bars": _bars(sessions),
        "spy_bars": _bars(sessions),
        "sector_bars": _bars(sessions),
        "peers": _peers(),
    }
    clocks, reasons = documented_session_clocks(bars_only)
    assert clocks is None
    assert "verified_session_clocks_missing" in reasons
    summary = adapt_prospective_readiness(
        {"consensus_snapshots": [], "events": [_event()]},
        as_of=_as_of_after_close(sessions[24]),
        outcome_inputs=bars_only,
    )
    _assert_unmeasured(summary)
    assert summary["maturity_deferred"] is True
    assert summary["counts"]["matured_events"] is None
    assert summary["session_clocks_supplied"] is False
    assert "verified_session_clocks_missing" in summary["maturity_deferred_reasons"]
    assert "regular_close_assumption_forbidden" in summary["maturity_deferred_reasons"]
    assert summary["events"] == []


def test_verified_clocks_can_assess_fixture_maturity_without_scoring() -> None:
    sessions = _weekdays(FILL, 25)
    summary = _adapt(sessions, _as_of_after_close(sessions[24]))
    _assert_unmeasured(summary)
    assert summary["maturity_deferred"] is False
    assert summary["counts"]["fixture_measurable_events"] == 1
    assert summary["counts"]["fixture_matured_events"] == 1
    assert summary["session_clocks_verified"] is True
    assert summary["close_clock_policy"] == "verified_session_clocks"
    assert summary["events"][0]["fixture"] is True
    assert summary["events"][0]["matured"] is True
    assert summary["events"][0]["fixture_readiness_is_not_prospective_evidence"] is True
    assert summary["events"][0]["returns_scored"] is False
    assert summary["counts"]["real_events"] == 0
    assert summary["primary_endpoint"] is None


def test_same_day_1305_fails_closed_without_verified_early_close() -> None:
    sessions = _weekdays(FILL, 25)
    horizon_day = sessions[24]
    as_of = _iso_z(datetime(horizon_day.year, horizon_day.month, horizon_day.day, 13, 5, tzinfo=NY))
    missing = _outcome_inputs(sessions)
    missing.pop("session_clocks")
    omitted = adapt_prospective_readiness(
        {"consensus_snapshots": [], "events": [_event()]},
        as_of=as_of,
        outcome_inputs=missing,
    )
    _assert_unmeasured(omitted)
    assert omitted["maturity_deferred"] is True
    assert omitted["counts"]["matured_events"] is None

    regular = _adapt(sessions, as_of)
    _assert_unmeasured(regular)
    assert regular["counts"]["fixture_matured_events"] == 0
    assert regular["events"][0]["matured"] is False
    assert regular["session_clocks_verified"] is True


def test_verified_early_close_can_certify_same_day_fixture_maturity() -> None:
    sessions = _weekdays(FILL, 25)
    horizon_day = sessions[24]
    clocks = _clocks(
        sessions,
        close_overrides={horizon_day: datetime(horizon_day.year, horizon_day.month, horizon_day.day, 13, 0, tzinfo=NY)},
    )
    as_of = _iso_z(datetime(horizon_day.year, horizon_day.month, horizon_day.day, 13, 5, tzinfo=NY))
    summary = _adapt(sessions, as_of, session_clocks=clocks)
    _assert_unmeasured(summary)
    assert summary["session_clocks_verified"] is True
    assert summary["counts"]["fixture_matured_events"] == 1
    assert summary["events"][0]["matured"] is True
    before = _iso_z(datetime(horizon_day.year, horizon_day.month, horizon_day.day, 12, 59, tzinfo=NY))
    pending = _adapt(sessions, before, session_clocks=clocks)
    assert pending["counts"]["fixture_matured_events"] == 0
    assert pending["events"][0]["matured"] is False


def test_malformed_unverified_and_invalid_maps_fail_closed() -> None:
    sessions = _weekdays(FILL, 25)
    as_of = _as_of_after_close(sessions[24])

    naive = _clocks(sessions)
    naive[0]["close_ts"] = "2027-01-08T16:00:00"
    naive_summary = _adapt(sessions, as_of, session_clocks=naive)
    _assert_unmeasured(naive_summary)
    assert naive_summary["counts"]["fixture_matured_events"] == 0
    assert naive_summary["session_clocks_verified"] is False
    assert naive_summary["maturity_deferred"] is True

    unverified = _adapt(sessions, as_of, session_clocks=_clocks(sessions, verified=False))
    assert unverified["counts"]["fixture_matured_events"] == 0
    assert unverified["maturity_deferred"] is True

    malformed = _adapt(sessions, as_of, session_clocks="16:00")
    assert malformed["counts"]["fixture_matured_events"] == 0
    assert malformed["maturity_deferred"] is True

    incomplete = _adapt(sessions, as_of, session_clocks=_clocks(sessions[:-1]))
    assert incomplete["counts"]["fixture_matured_events"] == 0
    assert incomplete["maturity_deferred"] is True

    mapped = {row["session"]: row for row in _clocks(sessions)}
    mapped_summary = _adapt(sessions, as_of, session_clocks=mapped)
    assert mapped_summary["counts"]["fixture_matured_events"] == 1
    assert mapped_summary["session_clocks_verified"] is True


def test_dst_utc_asof_uses_verified_new_york_close() -> None:
    winter = _weekdays(date(2027, 1, 8), 25)
    winter_day = winter[24]
    assert winter_day == date(2027, 2, 11)
    winter_before = _adapt(winter, "2027-02-11T20:30:00Z")
    assert winter_before["counts"]["fixture_matured_events"] == 0
    winter_after = _adapt(winter, "2027-02-11T21:05:00Z")
    assert winter_after["counts"]["fixture_matured_events"] == 1
    assert winter_after["events"][0]["session_clocks_verified"] is True

    summer = _weekdays(date(2027, 7, 9), 25)
    summer_day = summer[24]
    summer_event = _event(
        first_executable_session=summer[0].isoformat(),
        first_executable_week="2027-W27",
        announcement_ts="2027-07-09T13:00:00Z",
        availability_ts="2027-07-09T13:00:00Z",
    )
    summer_before = _adapt(
        summer,
        "2027-08-12T19:30:00Z",
        event=summer_event,
        session_clocks=_clocks(summer),
        peers=_peers(week="2027-W27"),
    )
    assert summer_day == date(2027, 8, 12)
    assert summer_before["counts"]["fixture_matured_events"] == 0
    summer_after = _adapt(
        summer,
        "2027-08-12T20:05:00Z",
        event=summer_event,
        session_clocks=_clocks(summer),
        peers=_peers(week="2027-W27"),
    )
    assert summer_after["counts"]["fixture_matured_events"] == 1


def test_dst_transition_verified_clocks_stay_timezone_aware() -> None:
    sessions = _weekdays(date(2027, 3, 11), 25)
    event = _event(
        first_executable_session="2027-03-11",
        first_executable_week="2027-W10",
        announcement_ts="2027-03-11T13:00:00Z",
        availability_ts="2027-03-11T13:00:00Z",
    )
    friday = date(2027, 3, 12)
    monday = date(2027, 3, 15)
    assert friday in sessions and monday in sessions
    friday_ready = _adapt(
        sessions,
        "2027-03-12T21:05:00Z",
        event=event,
        session_clocks=_clocks(sessions),
        cash_calendar=_bars(sessions),
        peers=_peers(week="2027-W10"),
    )
    _assert_unmeasured(friday_ready)
    monday_before = _adapt(
        sessions,
        "2027-03-15T19:30:00Z",
        event=event,
        session_clocks=_clocks(sessions),
        peers=_peers(week="2027-W10"),
    )
    assert monday_before["counts"]["fixture_matured_events"] == 0
    after_horizon = _adapt(
        sessions,
        _as_of_after_close(sessions[24]),
        event=event,
        session_clocks=_clocks(sessions),
        peers=_peers(week="2027-W10"),
    )
    assert after_horizon["counts"]["fixture_matured_events"] == 1
    assert after_horizon["events"][0]["session_clocks_verified"] is True


def test_future_availability_and_future_asof_fail_closed() -> None:
    sessions = _weekdays(FILL, 25)
    as_of = _as_of_after_close(sessions[24])
    future_event = _event(availability_ts="2027-03-01T21:00:00Z", announcement_ts="2027-03-01T21:00:00Z")
    future = _adapt(sessions, as_of, event=future_event)
    _assert_unmeasured(future)
    assert future["maturity_deferred"] is True
    assert "availability_after_as_of" in future["maturity_deferred_reasons"]
    assert future["counts"]["matured_events"] is None

    naive_event = _event(availability_ts="2027-01-08T13:00:00", announcement_ts="2027-01-08T13:00:00")
    naive = _adapt(sessions, as_of, event=naive_event)
    assert "availability_clock_invalid" in naive["maturity_deferred_reasons"]

    persisted = adapt_prospective_readiness(
        {
            "consensus_snapshots": [],
            "events": [_event()],
            "updated_at": "2027-02-11T21:05:00Z",
        },
        as_of="2027-02-12T21:05:00Z",
        outcome_inputs=_outcome_inputs(sessions),
    )
    assert persisted["maturity_deferred"] is True
    assert "as_of_after_persisted_evidence_clock" in persisted["maturity_deferred_reasons"]
    assert persisted["counts"]["matured_events"] is None


def test_unknown_peer_readiness_fails_closed() -> None:
    sessions = _weekdays(FILL, 25)
    as_of = _as_of_after_close(sessions[24])
    unmatched = _adapt(
        sessions,
        as_of,
        peers=[
            {
                "ticker": "BBB",
                "first_executable_week": "2027-W01",
                "sector_etf": "XLF",
                "dollar_volume_quintile": 3,
                "qualifying_surprise": False,
            }
        ],
    )
    _assert_unmeasured(unmatched)
    assert unmatched["counts"]["fixture_matured_events"] == 0
    assert unmatched["counts"]["fixture_peer_feasible_events"] == 0
    assert unmatched["counts"]["fixture_peer_assessed_events"] == 1
    assert unmatched["counts"]["real_peer_assessed_events"] is None
    assert unmatched["events"][0]["peer_feasible"] is False
    assert unmatched["events"][0]["peer_readiness_is_synthetic"] is True
    assert unmatched["events"][0]["matured"] is False
    assert "peer_readiness_unknown" in unmatched["maturity_deferred_reasons"]
    assert unmatched["maturity_deferred"] is True


def test_conflicting_clock_maps_fail_closed() -> None:
    sessions = _weekdays(FILL, 25)
    as_of = _as_of_after_close(sessions[24])
    inputs = _outcome_inputs(sessions)
    other = deepcopy(_clocks(sessions))
    other[-1]["close_ts"] = _iso_z(datetime(sessions[-1].year, sessions[-1].month, sessions[-1].day, 13, 0, tzinfo=NY))
    summary = adapt_prospective_readiness(
        {"consensus_snapshots": [], "events": [_event()], "session_clocks": other},
        as_of=as_of,
        outcome_inputs=inputs,
    )
    _assert_unmeasured(summary)
    assert summary["maturity_deferred"] is True
    assert "session_clocks_conflict" in summary["maturity_deferred_reasons"]
    assert summary["counts"]["matured_events"] is None


def _write_fixture_ledger(skill_root: Path, snapshot_count: int) -> Path:
    """Write a deterministic prospective ledger under a throwaway skill root."""
    out = skill_root / "research" / "out" / "prospective"
    out.mkdir(parents=True, exist_ok=True)
    ledger = out / "evidence_ledger.json"
    ledger.write_text(
        json.dumps(
            {
                "consensus_snapshots": [
                    {"ticker": f"FIX{index}", "fixture": True} for index in range(snapshot_count)
                ],
                "events": [],
                "updated_at": "2026-12-29T21:00:00Z",
            }
        ),
        encoding="utf-8",
    )
    return ledger


def test_fixture_loader_still_unmeasured_without_persisted_clocks(tmp_path: Path) -> None:
    _write_fixture_ledger(tmp_path, 3)
    live = load_prospective_evidence(tmp_path)
    readiness = live["readiness"]
    _assert_unmeasured(readiness)
    assert live["enrollment"]["consensus_snapshots"] == 3
    assert live["enrollment"]["candidate_events"] == 0
    assert readiness["counts"]["real_events"] == 0
    assert readiness["counts"]["matured_events"] is None
    assert readiness["counts"]["fixture_matured_events"] is None
    assert readiness["session_clocks_supplied"] is False
    assert "verified_session_clocks" in readiness["missing"]
    assert live["promotion"] is False
