"""Read-only prospective readiness audit tests. Fixture inputs only."""

from __future__ import annotations

import ast
import json
from datetime import datetime, timezone
from pathlib import Path

from core.prospective_ledger_helpers import hash_consensus_snapshot
from research.edge_prospective_readiness_audit import (
    FORBIDDEN_OUTPUT_KEYS,
    LOCKED_AMENDMENT_SHA256,
    LOCKED_PREREG_SHA256,
    MISSING,
    UNKNOWN,
    UNMEASURED,
    audit_prospective_readiness,
    sha256_file,
)

SKILL = Path(__file__).resolve().parent.parent
AUDIT_SOURCE = SKILL / "research" / "edge_prospective_readiness_audit.py"
LIVE_LEDGER = SKILL / "research" / "out" / "prospective" / "evidence_ledger.json"
ASOF = datetime(2026, 12, 29, 22, 0, tzinfo=timezone.utc)
UNPUBLISHED_EDGE_MODULES = frozenset(
    {
        "research.edge_prospective_ledger",
        "research.edge_discovery",
        "research.edge_prospective_capture",
        "research.edge_prospective_protocol",
        "research.edge_cycle4_expectations",
    }
)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_protocol_sources(skill: Path) -> None:
    research = skill / "research"
    research.mkdir(parents=True, exist_ok=True)
    (research / "edge_prospective_capture.py").write_text(
        "\n".join(
            [
                '"release_clock_verified": False',
                '"basis_proven_same": False',
                "finnhub_calendar_non_gaap",
                '"eligible": None',
                "def _already_snapshotted():",
                "    return False",
                "def default_finnhub_calendar():",
                "    return {}",
                "def default_sec_submissions():",
                "    return {}",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (research / "edge_prospective_ledger.py").write_text(
        "def snapshot_receipt_verified(row):\n    return False\nbasis_proven_same = True\nevent_observations = []\n",
        encoding="utf-8",
    )
    (research / "edge_prospective_protocol.py").write_text(
        "def refuse_live_or_historical_scoring():\n    return {}\n",
        encoding="utf-8",
    )
    (research / "edge_cycle4_expectations.py").write_text(
        "missing_true_announcement_timestamp = True\nif str(vintage_ts) >= str(announcement_ts):\n    pass\n",
        encoding="utf-8",
    )


def _copy_locks(skill: Path) -> None:
    research = skill / "research"
    research.mkdir(parents=True, exist_ok=True)
    for name in (
        "edge_preregistration_cycle4.json",
        "edge_amendment_e1_m1_prospective.json",
        "edge_prospective_outcome_readiness.py",
    ):
        src = SKILL / "research" / name
        if src.is_file():
            (research / name).write_bytes(src.read_bytes())
        elif name.endswith(".json"):
            _write_json(research / name, {"locked_at": "2026-12-29T19:12:00Z", "fixture": True})
    _write_protocol_sources(skill)


def _empty_ledger(*, fixture: bool, status: str | None = None) -> dict:
    return {
        "schema_id": "edge_discovery_v2_expectations_evidence_v1",
        "append_only": True,
        "fixture": bool(fixture),
        "status": status or ("fixture_only" if fixture else "capture"),
        "capture_authorized": False,
        "paid_apis_called": False,
        "real_events_stored": 0,
        "parent_locked_at": "2026-12-29T19:12:00Z",
        "consensus_snapshots": [],
        "events": [],
    }


def _append_consensus_snapshot(ledger: dict, snapshot: dict) -> dict:
    fixture = bool(snapshot.get("fixture") or ledger.get("fixture"))
    hashed = hash_consensus_snapshot({**dict(snapshot), "fixture": fixture})
    record = {
        **hashed,
        "capture_id": snapshot.get("capture_id") or hashed["vintage_id"],
        "record_type": "consensus_snapshot",
        "vendor_hour": snapshot.get("vendor_hour"),
        "earnings_date": snapshot.get("earnings_date"),
        "eligible": snapshot.get("eligible"),
    }
    ledger.setdefault("consensus_snapshots", []).append(record)
    return record


def _write_ledger(path: Path, ledger: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")


def _auth(**overrides: object) -> dict:
    payload = {
        "authorized": True,
        "authorized_at": "2026-12-29T21:07:00Z",
        "providers": [
            "finnhub_calendar_earnings",
            "sec_edgar_submissions",
            "eodhd_compact_local",
        ],
        "maximum_cost_usd": 0,
        "paid_upgrade": False,
        "new_vendor": False,
        "scheduler_registered": False,
        "live_orders": False,
        "promotion": False,
        "plugin_live": "regime_v2_only",
    }
    payload.update(overrides)
    return payload


def _legacy_snapshot(**overrides: object) -> dict:
    row = {
        "ticker": "AAA",
        "fiscal_period": "2026Q4",
        "estimate_eps": 1.25,
        "estimate_revenue": 10.0,
        "eps_basis": "undocumented_finnhub",
        "source": "finnhub_calendar_earnings",
        "snapshot_ts": "2026-12-29T21:10:26Z",
        "vendor_hour": "amc",
        "earnings_date": "2027-01-05",
        "eligible": True,
        "fixture": False,
    }
    row.update(overrides)
    return row


def _market(**overrides: object) -> dict:
    payload = {
        "compact_dir_exists": True,
        "spy": {"exists": True, "last_session": "2026-12-29", "n_rows": 10, "duplicate_index": False},
        "sector_etf_files_present": 11,
        "sector_etf_files_expected": 11,
        "n_tickers": 1,
        "n_ticker_bars_present": 1,
        "n_ticker_bars_missing": 0,
        "n_ticker_bars_short": 0,
        "n_ticker_bars_duplicate_index": 0,
        "ticker_bar_last_sessions": {"2026-12-29": 1},
        "n_strong_cik": 1,
        "n_missing_strong_cik": 0,
        "missing_cik_how": {},
        "n_sector_mapped": 1,
        "n_sector_missing": 0,
        "n_member_on_capture_asof": 1,
        "n_member_on_earnings_date": 1,
        "future_sessions_inferred": False,
        "exchange_calendar_certified": False,
    }
    payload.update(overrides)
    return payload


def _skill_with_ledger(tmp_path: Path, ledger: dict, *, auth: dict | None = None) -> Path:
    skill = tmp_path / "skill"
    _copy_locks(skill)
    out = skill / "research" / "out" / "prospective"
    _write_ledger(out / "evidence_ledger.json", ledger)
    _write_json(out / "operator_authorization.json", auth or _auth())
    _write_json(
        out / "last_capture_run.json",
        {
            "captured_at": "2026-12-29T21:10:26Z",
            "snapshots_added": 1,
            "events_added": 0,
            "promotion": False,
        },
    )
    _write_json(out / "setup_lock.json", {"promotion": False})
    return skill


def test_audit_module_does_not_import_unpublished_edge_modules() -> None:
    tree = ast.parse(AUDIT_SOURCE.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    leaked = sorted(
        name for name in imported if name in UNPUBLISHED_EDGE_MODULES or name.startswith("research.edge_discovery")
    )
    assert leaked == []
    source = AUDIT_SOURCE.read_text(encoding="utf-8")
    assert "from research.edge_prospective_ledger" not in source
    assert "from research.edge_discovery" not in source
    assert "import research.edge_prospective_ledger" not in source
    assert "import research.edge_discovery" not in source


def test_null_event_observations_are_not_zero(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    _append_consensus_snapshot(ledger, {**_legacy_snapshot(), "fixture": True})
    assert "event_observations" not in ledger
    skill = _skill_with_ledger(tmp_path, ledger)
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market())
    assert payload["n_events"] == 0
    assert payload["n_event_observations"] is None
    assert payload["n_completed_horizons"] is None
    assert payload["real_events_stored"] == 0


def test_missing_ledger_counts_are_null_not_zero(tmp_path: Path) -> None:
    skill = tmp_path / "skill"
    _copy_locks(skill)
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market(n_tickers=0))
    assert payload["n_consensus_snapshots"] is None
    assert payload["n_events"] is None
    assert payload["n_event_observations"] is None
    assert payload["n_receipt_verified_snapshots"] is None
    assert payload["n_completed_horizons"] is None
    assert payload["ledger_read_error"] == "missing"
    assert payload["reason"] == "prospective_ledger_missing"
    assert payload["prospective_files_present"] is False
    assert payload["status"] == UNMEASURED
    assert payload["promotion"] is False


def test_missing_protocol_sources_do_not_crash(tmp_path: Path) -> None:
    skill = tmp_path / "skill"
    (skill / "research").mkdir(parents=True)
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market(n_tickers=0))
    protocol = payload["protocol_source"]
    assert protocol["protocol_source_available"] is False
    assert protocol["capture_hardcodes_release_clock_unverified"] is True
    assert protocol["capture_hardcodes_basis_unproven"] is True
    timing = next(item for item in payload["prerequisites"] if item["id"] == "timing")
    assert "protocol_source_files_missing" in timing["gaps"]
    assert payload["status"] == UNMEASURED
    assert payload["reason"] == "prospective_ledger_missing"


def test_zero_estimate_is_preserved_separately_from_null(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    _append_consensus_snapshot(ledger, {**_legacy_snapshot(estimate_eps=0.0), "fixture": True})
    skill = _skill_with_ledger(tmp_path, ledger)
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market())
    basis = next(item for item in payload["prerequisites"] if item["id"] == "eps_basis")
    assert basis["evidence"]["n_estimate_zero"] == 1
    assert basis["evidence"]["n_estimate_null"] == 0


def test_legacy_snapshot_fails_receipt_and_basis(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    _append_consensus_snapshot(ledger, {**_legacy_snapshot(), "fixture": True})
    skill = _skill_with_ledger(tmp_path, ledger)
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market())
    receipt = next(item for item in payload["prerequisites"] if item["id"] == "event_receipt")
    basis = next(item for item in payload["prerequisites"] if item["id"] == "eps_basis")
    timing = next(item for item in payload["prerequisites"] if item["id"] == "timing")
    assert payload["n_receipt_verified_snapshots"] == 0
    assert receipt["status"] == MISSING
    assert "stored_snapshots_fail_receipt_verification" in receipt["gaps"]
    assert basis["status"] == MISSING
    assert "stored_snapshots_undocumented_eps_basis" in basis["gaps"]
    assert "vendor_hour_is_not_a_release_clock" in timing["gaps"]
    assert payload["status"] == UNMEASURED
    assert payload["e1_status"] == UNMEASURED
    assert payload["m1_status"] == UNMEASURED
    assert payload["promotion"] is False
    assert payload["promotion_verdict"] is None
    assert payload["returns_scored"] is False
    assert payload["prospective_files_present"] is True
    assert payload["reason"] is None


def test_duplicate_ticker_period_revisions_are_detected(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    _append_consensus_snapshot(ledger, {**_legacy_snapshot(), "fixture": True})
    _append_consensus_snapshot(
        ledger,
        {**_legacy_snapshot(snapshot_ts="2026-12-30T14:00:00Z", estimate_eps=1.30), "fixture": True},
    )
    skill = _skill_with_ledger(tmp_path, ledger)
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market())
    revisions = next(item for item in payload["prerequisites"] if item["id"] == "duplicate_revisions")
    assert revisions["evidence"]["n_duplicate_ticker_period"] == 1
    assert "duplicate_ticker_period_snapshots_present" in revisions["gaps"]


def test_missing_cik_is_an_identity_gap(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    _append_consensus_snapshot(ledger, {**_legacy_snapshot(), "fixture": True})
    skill = _skill_with_ledger(tmp_path, ledger)
    payload = audit_prospective_readiness(
        skill_dir=skill,
        as_of=ASOF,
        local_market=_market(n_strong_cik=0, n_missing_strong_cik=1, missing_cik_how={"unmatched": 1}),
    )
    identity = next(item for item in payload["prerequisites"] if item["id"] == "identity")
    assert identity["status"] != "MET"
    assert "snapshot_identity_missing_strong_cik" in identity["gaps"]


def test_diagnostic_omits_raw_consensus_and_credentials(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    _append_consensus_snapshot(ledger, {**_legacy_snapshot(), "fixture": True})
    skill = _skill_with_ledger(tmp_path, ledger)
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market())
    blob = json.dumps(payload)
    for key in FORBIDDEN_OUTPUT_KEYS:
        assert f'"{key}"' not in blob
    assert "1.25" not in blob
    assert "FINNHUB_API_KEY" not in blob
    assert payload["env_read"] is False
    assert payload["network_called"] is False
    assert payload["paid_apis_called"] is False
    receipts = payload["source_receipts"]
    assert receipts
    assert all("sha256" in row for row in receipts)
    assert all("estimate_eps" not in row for row in receipts)


def test_audit_does_not_mutate_ledger(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    _append_consensus_snapshot(ledger, {**_legacy_snapshot(), "fixture": True})
    skill = _skill_with_ledger(tmp_path, ledger)
    path = skill / "research" / "out" / "prospective" / "evidence_ledger.json"
    before = sha256_file(path)
    audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market())
    assert sha256_file(path) == before


def test_source_rights_do_not_require_env(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    skill = _skill_with_ledger(tmp_path, ledger, auth=_auth(scheduler_registered=False))
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market(n_tickers=0))
    rights = next(item for item in payload["prerequisites"] if item["id"] == "source_rights")
    assert rights["evidence"]["authorized"] is True
    assert rights["evidence"]["maximum_cost_usd"] == 0
    assert "os_scheduler_not_registered" in rights["gaps"]
    assert payload["env_read"] is False


def test_protocol_source_flags_unverified_release_and_basis(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    skill = _skill_with_ledger(tmp_path, ledger)
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market(n_tickers=0))
    protocol = payload["protocol_source"]
    assert protocol["protocol_source_available"] is True
    assert protocol["capture_hardcodes_release_clock_unverified"] is True
    assert protocol["capture_hardcodes_basis_unproven"] is True
    assert protocol["protocol_refuses_live_scoring"] is True
    assert protocol["classifier_compares_timestamp_strings"] is True


def test_live_locks_and_counts_when_checkout_ledger_present() -> None:
    if not LIVE_LEDGER.is_file():
        return
    before = sha256_file(LIVE_LEDGER)
    payload = audit_prospective_readiness(skill_dir=SKILL, as_of=ASOF)
    assert sha256_file(LIVE_LEDGER) == before
    assert payload["preregistration_sha256"] == LOCKED_PREREG_SHA256
    assert payload["amendment_sha256"] == LOCKED_AMENDMENT_SHA256
    assert payload["locks_unchanged"] is True
    assert payload["n_consensus_snapshots"] == 56
    assert payload["n_events"] == 0
    assert payload["real_events_stored"] == 0
    assert payload["n_event_observations"] is None
    assert payload["n_receipt_verified_snapshots"] == 0
    assert payload["n_malformed_snapshots"] == 0
    assert payload["n_completed_horizons"] is None
    assert payload["next_calendar_weekday_is_verified_exchange_session"] is False
    assert payload["capture_asof_from_rows"] == "2026-12-29"
    assert payload["status"] == UNMEASURED
    assert payload["promotion"] is False
    blob = json.dumps(payload)
    for key in FORBIDDEN_OUTPUT_KEYS:
        assert f'"{key}"' not in blob
    live = json.loads(LIVE_LEDGER.read_text(encoding="utf-8"))
    sample = (live.get("consensus_snapshots") or [{}])[0]
    estimate = sample.get("estimate_eps")
    if estimate not in (None, 0, 0.0):
        assert str(estimate) not in blob


def test_malformed_ledger_is_unknown_not_empty_book(tmp_path: Path) -> None:
    skill = tmp_path / "skill"
    _copy_locks(skill)
    path = skill / "research" / "out" / "prospective" / "evidence_ledger.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not-json", encoding="utf-8")
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market(n_tickers=0))
    assert payload["ledger_read_error"] == "malformed"
    assert payload["reason"] == "prospective_ledger_malformed"
    assert payload["n_consensus_snapshots"] is None
    assert payload["n_events"] is None
    identity = next(item for item in payload["prerequisites"] if item["id"] == "identity")
    assert identity["status"] == UNKNOWN


def test_malformed_snapshot_rows_are_unknown_not_dropped(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    _append_consensus_snapshot(ledger, {**_legacy_snapshot(), "fixture": True})
    ledger["consensus_snapshots"].append("broken-row")
    skill = _skill_with_ledger(tmp_path, ledger)
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market())
    assert payload["n_consensus_snapshots"] == 2
    assert payload["n_malformed_snapshots"] == 1
    identity = next(item for item in payload["prerequisites"] if item["id"] == "identity")
    receipt = next(item for item in payload["prerequisites"] if item["id"] == "event_receipt")
    assert identity["status"] == UNKNOWN
    assert "malformed_snapshots_present" in identity["gaps"]
    assert receipt["status"] == UNKNOWN


def test_self_flag_basis_proven_same_is_not_proof(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    record = _append_consensus_snapshot(ledger, {**_legacy_snapshot(), "fixture": True})
    record["basis_proven_same"] = True
    skill = _skill_with_ledger(tmp_path, ledger)
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market())
    basis = next(item for item in payload["prerequisites"] if item["id"] == "eps_basis")
    assert basis["evidence"]["n_self_flag_basis_proven_same"] == 1
    assert basis["evidence"]["n_issuer_reconciled_basis"] == 0
    assert "self_flag_basis_proven_same_is_not_proof" in basis["gaps"]
    assert basis["status"] == MISSING


def test_nonempty_outcomes_are_not_completed_horizons(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    _append_consensus_snapshot(ledger, {**_legacy_snapshot(), "fixture": True})
    ledger["events"] = [
        {
            "ticker": "AAA",
            "fiscal_period": "2026Q4",
            "fixture": False,
            "status": UNMEASURED,
            "outcomes": {"5": {"ret": 0.01}},
        }
    ]
    ledger["real_events_stored"] = 1
    skill = _skill_with_ledger(tmp_path, ledger)
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market())
    horizon = next(item for item in payload["prerequisites"] if item["id"] == "completed_horizon_benchmark")
    assert payload["n_completed_horizons"] is None
    assert horizon["evidence"]["n_events_with_outcomes"] == 1
    assert horizon["evidence"]["n_completed_horizons"] is None
    assert "nonempty_outcomes_are_not_completed_horizons" in horizon["gaps"]


def test_capture_date_comes_from_snapshot_rows_not_hardcoded(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    _append_consensus_snapshot(
        ledger,
        {**_legacy_snapshot(snapshot_ts="2026-12-30T15:00:00Z"), "fixture": True},
    )
    skill = _skill_with_ledger(tmp_path, ledger)
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market())
    assert payload["capture_dates_from_rows"] == ["2026-12-30"]
    assert payload["capture_asof_from_rows"] == "2026-12-30"
    identity = next(item for item in payload["prerequisites"] if item["id"] == "identity")
    assert identity["evidence"]["n_member_on_earnings_date"] is None
    assert identity["evidence"]["future_pit_membership_assumed"] is False


def test_next_weekday_is_calendar_only(tmp_path: Path) -> None:
    ledger = _empty_ledger(fixture=True, status="fixture_only")
    skill = _skill_with_ledger(tmp_path, ledger)
    payload = audit_prospective_readiness(skill_dir=skill, as_of=ASOF, local_market=_market(n_tickers=0))
    assert payload["next_calendar_weekday"] == "2026-12-30"
    assert payload["next_calendar_weekday_is_verified_exchange_session"] is False
    assert "next_trading_morning" not in payload
    horizon = next(item for item in payload["prerequisites"] if item["id"] == "completed_horizon_benchmark")
    assert "next_calendar_weekday_is_not_verified_exchange_session" in horizon["gaps"]
