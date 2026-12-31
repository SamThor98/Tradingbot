"""Read-only prospective E1/M1 evidence-readiness audit.

Inspects locked protocol source, stored research-only records, and local
identity/benchmark files. Does not call market or Finnhub APIs, score
outcomes, mutate the evidence ledger, or authorize promotion.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import math
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Mapping
from zoneinfo import ZoneInfo

from core.prospective_ledger_helpers import hash_consensus_snapshot, snapshot_receipt_verified
from research.edge_prospective_outcome_readiness import parse_utc_timestamp

LOG = logging.getLogger(__name__)

SKILL_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SKILL_DIR.parent
NY = ZoneInfo("America/New_York")
PARENT_LOCK = datetime(2026, 12, 29, 19, 12, tzinfo=timezone.utc)
PARENT_LOCK_TS = "2026-12-29T19:12:00Z"
LOCKED_PREREG_SHA256 = "3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27"
LOCKED_AMENDMENT_SHA256 = "489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a"
LOCKED_LEDGER_SHA256 = "fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f"
SCHEMA_ID = "edge_prospective_readiness_audit_v1"
UNMEASURED = "UNMEASURED"
MET = "MET"
MISSING = "MISSING"
PARTIAL = "PARTIAL"
UNKNOWN = "UNKNOWN"
PLUGIN_LIVE = "regime_v2_only"
HORIZONS = (5, 20, 40, 65)
SECTOR_ETFS = ("XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC")
STRONG_CIK_HOW = frozenset({"symbol+name", "name_exact"})
FORBIDDEN_OUTPUT_KEYS = frozenset(
    {
        "estimate_eps",
        "estimate_revenue",
        "actual_eps",
        "consensus_eps",
        "updated_estimate_eps",
        "calendar_row",
        "epsEstimate",
        "epsActual",
        "revenueEstimate",
        "revenueActual",
        "api_key",
        "token",
        "password",
        "secret",
        "authorization",
        "FINNHUB_API_KEY",
        "SCHWAB_APP_KEY",
        "SCHWAB_CLIENT_ID",
    }
)
FIXED_DIAGNOSTIC_PATH = (
    SKILL_DIR / "validation_artifacts" / "omega2" / "report82_prospective_readiness" / "diagnostic_redteam.json"
)
SOURCE_FILES = (
    ("research/edge_preregistration_cycle4.json", "locked_preregistration"),
    ("research/edge_amendment_e1_m1_prospective.json", "locked_amendment"),
    ("research/out/prospective/evidence_ledger.json", "live_evidence_ledger"),
    ("research/out/prospective/last_capture_run.json", "last_capture_run"),
    ("research/out/prospective/operator_authorization.json", "operator_authorization"),
    ("research/out/prospective/setup_lock.json", "setup_lock"),
    ("research/edge_prospective_capture.py", "capture_source"),
    ("research/edge_prospective_ledger.py", "ledger_source"),
    ("research/edge_prospective_protocol.py", "protocol_source"),
    ("research/edge_cycle4_expectations.py", "surprise_classifier_source"),
    ("research/edge_prospective_outcome_readiness.py", "outcome_readiness_source"),
)


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _iso_utc(stamp: datetime | None = None) -> str:
    value = stamp or datetime.now(timezone.utc)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _read_json(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    if not path.is_file():
        return None, "missing"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Unreadable JSON %s: %s", path.name, exc)
        return None, "malformed"
    if not isinstance(payload, dict):
        return None, "malformed"
    return payload, None


def _count_or_null(container: Mapping[str, Any] | None, key: str) -> int | None:
    if container is None or key not in container:
        return None
    value = container.get(key)
    if value is None:
        return None
    if isinstance(value, list):
        return len(value)
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def _finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _has_clock(value: Any) -> bool:
    text = str(value or "").strip()
    return bool(text) and ("T" in text or ":" in text) and len(text) > 10


def _next_calendar_weekday(day: date) -> date:
    nxt = date.fromordinal(day.toordinal() + 1)
    while nxt.weekday() >= 5:
        nxt = date.fromordinal(nxt.toordinal() + 1)
    return nxt


def _capture_dates_from_rows(snapshots: list[Any] | None) -> list[str] | None:
    if snapshots is None:
        return None
    dates: set[str] = set()
    for row in snapshots:
        if not isinstance(row, dict):
            continue
        stamp = parse_utc_timestamp(row.get("snapshot_ts"))
        if stamp is None:
            continue
        dates.add(stamp.astimezone(NY).date().isoformat())
    return sorted(dates)


def _sanitize(value: Any) -> Any:
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            if str(key) in FORBIDDEN_OUTPUT_KEYS:
                continue
            out[str(key)] = _sanitize(item)
        return out
    if isinstance(value, list):
        return [_sanitize(item) for item in value]
    return value


def _contains_forbidden(value: Any) -> bool:
    if isinstance(value, dict):
        if any(str(key) in FORBIDDEN_OUTPUT_KEYS for key in value):
            return True
        return any(_contains_forbidden(item) for item in value.values())
    if isinstance(value, list):
        return any(_contains_forbidden(item) for item in value)
    return False


def source_receipts(skill_dir: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for rel, role in SOURCE_FILES:
        path = skill_dir / rel
        digest = sha256_file(path)
        rows.append(
            {
                "path": rel.replace("\\", "/"),
                "role": role,
                "exists": path.is_file(),
                "sha256": digest,
                "bytes": path.stat().st_size if path.is_file() else None,
            }
        )
    return rows


def _read_text_if_present(path: Path) -> str | None:
    if not path.is_file():
        return None
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        LOG.warning("Unreadable protocol source %s: %s", path.name, exc)
        return None


def _source_has(text: str | None, needle: str) -> bool:
    return text is not None and needle in text


def inspect_protocol_source(skill_dir: Path) -> dict[str, Any]:
    """Inspect unpublished protocol sources when present. Missing files fail closed."""
    sources = {
        "capture_source": skill_dir / "research" / "edge_prospective_capture.py",
        "ledger_source": skill_dir / "research" / "edge_prospective_ledger.py",
        "protocol_source": skill_dir / "research" / "edge_prospective_protocol.py",
        "surprise_classifier_source": skill_dir / "research" / "edge_cycle4_expectations.py",
    }
    texts = {role: _read_text_if_present(path) for role, path in sources.items()}
    missing = [role for role, text in texts.items() if text is None]
    capture = texts["capture_source"]
    ledger = texts["ledger_source"]
    protocol = texts["protocol_source"]
    classifier = texts["surprise_classifier_source"]
    capture_missing = capture is None
    ledger_missing = ledger is None
    protocol_missing = protocol is None
    classifier_missing = classifier is None
    return {
        "protocol_source_available": not missing,
        "protocol_source_missing": missing,
        # Absent unpublished sources cannot prove the capture/protocol gaps are closed.
        "capture_hardcodes_release_clock_unverified": capture_missing
        or _source_has(capture, '"release_clock_verified": False'),
        "capture_hardcodes_basis_unproven": capture_missing or _source_has(capture, '"basis_proven_same": False'),
        "capture_writes_endpoint_basis_label": _source_has(capture, "finnhub_calendar_non_gaap"),
        "capture_snapshot_eligibility_unknown": capture_missing or _source_has(capture, '"eligible": None'),
        "capture_day_level_snapshot_dedup": capture_missing or _source_has(capture, "def _already_snapshotted"),
        "ledger_requires_receipt_verified_snapshot": _source_has(ledger, "snapshot_receipt_verified"),
        "ledger_requires_basis_proven_same": _source_has(ledger, "basis_proven_same"),
        "ledger_event_observations_append_only": _source_has(ledger, "event_observations"),
        "protocol_refuses_live_scoring": protocol_missing or _source_has(protocol, "refuse_live_or_historical_scoring"),
        "classifier_compares_timestamp_strings": classifier_missing
        or _source_has(classifier, "str(vintage_ts) >= str(announcement_ts)"),
        "classifier_rejects_date_only_announcement": _source_has(classifier, "missing_true_announcement_timestamp"),
        "paid_api_default_fetchers_present": _source_has(capture, "def default_finnhub_calendar")
        and _source_has(capture, "def default_sec_submissions"),
        "ledger_source_available": not ledger_missing,
    }


def _authorization_status(payload: Mapping[str, Any] | None) -> dict[str, Any]:
    if payload is None:
        return {
            "status": MISSING,
            "authorized": None,
            "maximum_cost_usd": None,
            "paid_upgrade": None,
            "new_vendor": None,
            "scheduler_registered": None,
            "live_orders": None,
            "promotion": None,
            "plugin_live": None,
            "providers_match_signed_set": None,
        }
    providers = payload.get("providers")
    provider_ok = isinstance(providers, list) and set(providers) == {
        "finnhub_calendar_earnings",
        "sec_edgar_submissions",
        "eodhd_compact_local",
    }
    authorized = (
        payload.get("authorized") is True
        and payload.get("maximum_cost_usd") == 0
        and payload.get("paid_upgrade") is False
        and payload.get("new_vendor") is False
        and payload.get("live_orders") is False
        and payload.get("promotion") is False
        and payload.get("plugin_live") == PLUGIN_LIVE
        and provider_ok
    )
    return {
        "status": MET if authorized else MISSING,
        "authorized": payload.get("authorized") if "authorized" in payload else None,
        "maximum_cost_usd": payload.get("maximum_cost_usd") if "maximum_cost_usd" in payload else None,
        "paid_upgrade": payload.get("paid_upgrade") if "paid_upgrade" in payload else None,
        "new_vendor": payload.get("new_vendor") if "new_vendor" in payload else None,
        "scheduler_registered": payload.get("scheduler_registered") if "scheduler_registered" in payload else None,
        "live_orders": payload.get("live_orders") if "live_orders" in payload else None,
        "promotion": payload.get("promotion") if "promotion" in payload else None,
        "plugin_live": payload.get("plugin_live") if "plugin_live" in payload else None,
        "providers_match_signed_set": provider_ok,
        "authorized_at": payload.get("authorized_at") if "authorized_at" in payload else None,
    }


def _snapshot_audit(snapshots: list[Any] | None) -> dict[str, Any]:
    if snapshots is None:
        return {
            "n_snapshots": None,
            "n_malformed_snapshots": None,
            "n_receipt_verified": None,
            "n_hash_mismatch": None,
            "n_after_parent_lock": None,
            "n_naive_or_invalid_clock": None,
            "n_undocumented_basis": None,
            "n_endpoint_basis_label": None,
            "n_issuer_reconciled_basis": None,
            "n_self_flag_basis_proven_same": None,
            "n_vendor_hour_clock": None,
            "n_vendor_hour_blank": None,
            "n_duplicate_ticker_period": None,
            "n_unique_ticker_period": None,
            "n_eligible_true": None,
            "n_eligible_false": None,
            "n_eligible_null": None,
            "n_estimate_null": None,
            "n_estimate_zero": None,
            "earnings_date_min": None,
            "earnings_date_max": None,
            "snapshot_ts_unique": None,
            "basis_values": None,
        }
    malformed = sum(1 for row in snapshots if not isinstance(row, dict))
    rows = [row for row in snapshots if isinstance(row, dict)]
    identities: dict[tuple[str, str], int] = {}
    hash_mismatch = 0
    receipt_ok = 0
    after_lock = 0
    bad_clock = 0
    undocumented = 0
    endpoint_label = 0
    issuer_basis = 0
    self_flag_basis = 0
    hour_clock = 0
    hour_blank = 0
    eligible_true = 0
    eligible_false = 0
    eligible_null = 0
    eps_null = 0
    eps_zero = 0
    dates: list[str] = []
    stamps: set[str] = set()
    basis_values: dict[str, int] = {}
    for row in rows:
        ticker = str(row.get("ticker") or "").upper()
        period = str(row.get("fiscal_period") or "")
        identities[(ticker, period)] = identities.get((ticker, period), 0) + 1
        hashed = hash_consensus_snapshot(row)
        if hashed.get("consensus_sha256") != row.get("consensus_sha256"):
            hash_mismatch += 1
        if snapshot_receipt_verified(row):
            receipt_ok += 1
        stamp = parse_utc_timestamp(row.get("snapshot_ts"))
        if stamp is None:
            bad_clock += 1
        elif stamp > PARENT_LOCK:
            after_lock += 1
        basis = row.get("eps_basis")
        basis_key = "null" if basis is None else str(basis)
        basis_values[basis_key] = basis_values.get(basis_key, 0) + 1
        basis_text = str(basis or "").strip().lower()
        if not basis_text or basis_text.startswith(("undocumented", "unknown", "unverified")):
            undocumented += 1
        elif basis_text == "finnhub_calendar_non_gaap":
            endpoint_label += 1
        if row.get("basis_proven_same") is True:
            self_flag_basis += 1
        hour = row.get("vendor_hour")
        if hour in (None, ""):
            hour_blank += 1
        elif _has_clock(hour):
            hour_clock += 1
        if "eligible" not in row or row.get("eligible") is None:
            eligible_null += 1
        elif row.get("eligible") is True:
            eligible_true += 1
        elif row.get("eligible") is False:
            eligible_false += 1
        if "estimate_eps" not in row or row.get("estimate_eps") is None:
            eps_null += 1
        elif row.get("estimate_eps") == 0:
            eps_zero += 1
        earn = row.get("earnings_date")
        dates.append(earn if isinstance(earn, str) and earn else "")
        if isinstance(row.get("snapshot_ts"), str):
            stamps.add(row["snapshot_ts"])
    duplicate_groups = sum(1 for count in identities.values() if count > 1)
    return {
        "n_snapshots": len(snapshots),
        "n_malformed_snapshots": malformed,
        "n_receipt_verified": receipt_ok,
        "n_hash_mismatch": hash_mismatch,
        "n_after_parent_lock": after_lock,
        "n_naive_or_invalid_clock": bad_clock,
        "n_undocumented_basis": undocumented,
        "n_endpoint_basis_label": endpoint_label,
        "n_issuer_reconciled_basis": issuer_basis,
        "n_self_flag_basis_proven_same": self_flag_basis,
        "n_vendor_hour_clock": hour_clock,
        "n_vendor_hour_blank": hour_blank,
        "n_duplicate_ticker_period": duplicate_groups,
        "n_unique_ticker_period": len(identities),
        "n_eligible_true": eligible_true,
        "n_eligible_false": eligible_false,
        "n_eligible_null": eligible_null,
        "n_estimate_null": eps_null,
        "n_estimate_zero": eps_zero,
        "earnings_date_min": min(dates) if dates else None,
        "earnings_date_max": max(dates) if dates else None,
        "snapshot_ts_unique": sorted(stamps) if stamps else [],
        "basis_values": basis_values,
        "tickers": [str(row.get("ticker") or "").upper() for row in rows],
        "earnings_dates": dates,
    }


def _event_audit(ledger: Mapping[str, Any] | None) -> dict[str, Any]:
    if ledger is None:
        return {
            "n_events": None,
            "n_event_observations": None,
            "real_events_stored": None,
            "n_fixture_events": None,
            "n_unmeasured_events": None,
            "n_events_with_outcomes": None,
            "n_completed_horizons": None,
            "n_release_clock_verified": None,
            "n_basis_proven_same": None,
            "n_self_flag_basis_proven_same": None,
        }
    events = ledger.get("events") if "events" in ledger else None
    observations = ledger.get("event_observations") if "event_observations" in ledger else None
    event_rows = [row for row in events if isinstance(row, dict)] if isinstance(events, list) else None
    real_rows = [row for row in event_rows if not row.get("fixture")] if event_rows is not None else None
    n_unmeasured = None
    n_outcomes = None
    n_release = None
    n_basis = None
    n_fixture = None
    if real_rows is not None and event_rows is not None:
        n_fixture = sum(1 for row in event_rows if row.get("fixture"))
        n_unmeasured = sum(
            1
            for row in real_rows
            if row.get("status") == UNMEASURED or (row.get("surprise") or {}).get("status") == UNMEASURED
        )
        n_outcomes = sum(1 for row in real_rows if row.get("outcomes") not in (None, {}, []))
        n_release = sum(1 for row in real_rows if row.get("release_clock_verified") is True)
        n_basis = sum(1 for row in real_rows if row.get("basis_proven_same") is True)
    return {
        "n_events": None if event_rows is None else len(event_rows),
        "n_event_observations": None
        if observations is None
        else len(observations)
        if isinstance(observations, list)
        else None,
        "real_events_stored": ledger.get("real_events_stored") if "real_events_stored" in ledger else None,
        "n_fixture_events": n_fixture,
        "n_unmeasured_events": n_unmeasured,
        "n_events_with_outcomes": n_outcomes,
        "n_completed_horizons": None,
        "n_release_clock_verified": n_release,
        "n_basis_proven_same": 0 if n_basis is not None else None,
        "n_self_flag_basis_proven_same": n_basis,
    }


def _parquet_last_session(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"exists": False, "last_session": None, "n_rows": None, "duplicate_index": None}
    import pandas as pd

    frame = pd.read_parquet(path)
    if frame.empty:
        return {"exists": True, "last_session": None, "n_rows": 0, "duplicate_index": False}
    index = frame.index
    last = pd.Timestamp(index[-1]).date().isoformat()
    return {
        "exists": True,
        "last_session": last,
        "n_rows": int(len(frame)),
        "duplicate_index": bool(index.has_duplicates) if hasattr(index, "has_duplicates") else None,
    }


def _as_membership_date(value: Any) -> date | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    text = str(value).strip()
    if not text or text.lower() in {"nan", "nat", "none"}:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _load_membership_rows(path: Path) -> list[tuple[str, date | None, date | None]]:
    rows: list[tuple[str, date | None, date | None]] = []
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            ticker = str(row.get("ticker") or "").strip().upper()
            if not ticker:
                continue
            rows.append(
                (
                    ticker,
                    _as_membership_date(row.get("start_date")),
                    _as_membership_date(row.get("end_date")),
                )
            )
    return rows


def _members_on(membership: list[tuple[str, date | None, date | None]], day: date) -> set[str]:
    out: set[str] = set()
    for ticker, start, end in membership:
        if start is not None and day < start:
            continue
        if end is not None and day > end:
            continue
        out.add(ticker)
    return out


def inspect_local_market(
    *,
    compact_dir: Path,
    tickers: list[str],
    earnings_dates: list[str],
    capture_asof: date | None = None,
) -> dict[str, Any]:
    spy = _parquet_last_session(compact_dir / "eod_extra" / "SPY.parquet")
    sector_files = {
        etf: (compact_dir / "eod_extra" / f"{etf}.parquet").is_file()
        or (compact_dir / "eod" / f"{etf}.parquet").is_file()
        for etf in SECTOR_ETFS
    }
    bars_have = 0
    bars_missing = 0
    bars_short = 0
    bars_dup = 0
    last_dates: dict[str, int] = {}
    for ticker in tickers:
        meta = _parquet_last_session(compact_dir / "eod" / f"{ticker}.parquet")
        if not meta["exists"]:
            bars_missing += 1
            continue
        bars_have += 1
        if meta.get("n_rows") is not None and meta["n_rows"] < 252:
            bars_short += 1
        if meta.get("duplicate_index") is True:
            bars_dup += 1
        last = meta.get("last_session")
        if last:
            last_dates[last] = last_dates.get(last, 0) + 1

    cik_strong = 0
    cik_missing = 0
    cik_how_missing: dict[str, int] = {}
    cik_path = compact_dir / "cik_map.csv"
    if cik_path.is_file() and tickers:
        import pandas as pd

        frame = pd.read_csv(cik_path)
        strong: set[str] = set()
        how_by_code: dict[str, str] = {}
        for row in frame.itertuples(index=False):
            code = str(getattr(row, "code", "") or "").strip().upper()
            how = str(getattr(row, "how", "") or "")
            cik = getattr(row, "cik", None)
            if code:
                how_by_code[code] = how
            if how not in STRONG_CIK_HOW:
                continue
            if not code or cik is None or (isinstance(cik, float) and cik != cik):
                continue
            strong.add(code)
        for ticker in tickers:
            if ticker in strong:
                cik_strong += 1
            else:
                cik_missing += 1
                how = how_by_code.get(ticker, "absent_from_cik_map")
                cik_how_missing[how] = cik_how_missing.get(how, 0) + 1
    elif tickers:
        cik_missing = len(tickers)

    sector_mapped = 0
    sector_missing = 0
    sector_path = compact_dir / "sector_map.csv"
    sector_map: dict[str, str] = {}
    if sector_path.is_file():
        import pandas as pd

        frame = pd.read_csv(sector_path)
        for row in frame.itertuples(index=False):
            code = str(getattr(row, "code", "") or "").strip().upper()
            etf = str(getattr(row, "etf", "") or "").strip().upper()
            if code and etf:
                sector_map[code] = etf
        for ticker in tickers:
            if sector_map.get(ticker):
                sector_mapped += 1
            else:
                sector_missing += 1
    elif tickers:
        sector_missing = len(tickers)

    member_asof = None
    member_on_earnings = None
    membership_path = compact_dir / "membership_sp1500.csv"
    if membership_path.is_file() and tickers:
        try:
            membership = _load_membership_rows(membership_path)
        except (OSError, csv.Error) as exc:
            LOG.warning("Unreadable membership file %s: %s", membership_path.name, exc)
            membership = None
        if capture_asof is None or membership is None:
            member_asof = None
            member_on_earnings = None
        else:
            members = _members_on(membership, capture_asof)
            member_asof = sum(1 for ticker in tickers if ticker in members)
            member_on_earnings = None

    return {
        "compact_dir_exists": compact_dir.is_dir(),
        "spy": spy,
        "sector_etf_files_present": sum(1 for present in sector_files.values() if present),
        "sector_etf_files_expected": len(SECTOR_ETFS),
        "n_tickers": len(tickers) if tickers else 0,
        "n_ticker_bars_present": bars_have if tickers else (0 if tickers == [] else None),
        "n_ticker_bars_missing": bars_missing if tickers else (0 if tickers == [] else None),
        "n_ticker_bars_short": bars_short if tickers else (0 if tickers == [] else None),
        "n_ticker_bars_duplicate_index": bars_dup if tickers else (0 if tickers == [] else None),
        "ticker_bar_last_sessions": last_dates,
        "n_strong_cik": cik_strong if tickers else (0 if tickers == [] else None),
        "n_missing_strong_cik": cik_missing if tickers else (0 if tickers == [] else None),
        "missing_cik_how": cik_how_missing,
        "n_sector_mapped": sector_mapped if tickers else (0 if tickers == [] else None),
        "n_sector_missing": sector_missing if tickers else (0 if tickers == [] else None),
        "n_member_on_capture_asof": member_asof,
        "n_member_on_earnings_date": member_on_earnings,
        "capture_asof_from_rows": None if capture_asof is None else capture_asof.isoformat(),
        "future_pit_membership_assumed": False,
        "future_sessions_inferred": False,
        "exchange_calendar_certified": False,
    }


def _prerequisite(
    ident: str,
    status: str,
    *,
    gaps: list[str],
    evidence: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        "id": ident,
        "status": status,
        "met": status == MET,
        "gaps": gaps,
        "evidence": dict(evidence),
    }


def audit_prospective_readiness(
    *,
    skill_dir: Path | None = None,
    compact_dir: Path | None = None,
    as_of: datetime | None = None,
    local_market: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a compact read-only readiness diagnostic. Never scores returns."""
    skill = Path(skill_dir) if skill_dir is not None else SKILL_DIR
    compact = Path(compact_dir) if compact_dir is not None else REPO_ROOT / "data" / "eodhd" / "compact"
    observed = as_of or datetime.now(timezone.utc)
    if observed.tzinfo is None:
        observed = observed.replace(tzinfo=timezone.utc)
    asof_day = observed.astimezone(NY).date()
    next_calendar_weekday = _next_calendar_weekday(asof_day)

    receipts = source_receipts(skill)
    receipt_map = {row["path"]: row for row in receipts}
    ledger, ledger_err = _read_json(skill / "research" / "out" / "prospective" / "evidence_ledger.json")
    auth, auth_err = _read_json(skill / "research" / "out" / "prospective" / "operator_authorization.json")
    last_capture, capture_err = _read_json(skill / "research" / "out" / "prospective" / "last_capture_run.json")
    prereg, prereg_err = _read_json(skill / "research" / "edge_preregistration_cycle4.json")
    amendment, amendment_err = _read_json(skill / "research" / "edge_amendment_e1_m1_prospective.json")

    protocol = inspect_protocol_source(skill)
    snapshots = None if ledger is None or "consensus_snapshots" not in ledger else ledger.get("consensus_snapshots")
    if snapshots is not None and not isinstance(snapshots, list):
        snapshots = None
    snap = _snapshot_audit(snapshots if isinstance(snapshots, list) else None)
    events = _event_audit(ledger)
    auth_status = _authorization_status(auth)
    capture_dates = _capture_dates_from_rows(snapshots if isinstance(snapshots, list) else None)
    capture_asof = None
    if capture_dates is not None and len(capture_dates) == 1:
        capture_asof = date.fromisoformat(capture_dates[0])

    tickers = list(snap.pop("tickers", []) or [])
    earnings_dates = list(snap.pop("earnings_dates", []) or [])
    if local_market is None:
        market = inspect_local_market(
            compact_dir=compact,
            tickers=tickers,
            earnings_dates=earnings_dates,
            capture_asof=capture_asof,
        )
    else:
        market = dict(local_market)
        market.setdefault("future_pit_membership_assumed", False)
        market.setdefault("n_member_on_earnings_date", None)

    prereg_hash = receipt_map["research/edge_preregistration_cycle4.json"]["sha256"]
    amendment_hash = receipt_map["research/edge_amendment_e1_m1_prospective.json"]["sha256"]
    ledger_hash = receipt_map["research/out/prospective/evidence_ledger.json"]["sha256"]
    locks_ok = prereg_hash == LOCKED_PREREG_SHA256 and amendment_hash == LOCKED_AMENDMENT_SHA256

    identity_gaps: list[str] = []
    if snap["n_snapshots"] is None:
        identity_status = UNKNOWN
        identity_gaps.append("consensus_snapshots_unavailable")
    else:
        if market.get("n_missing_strong_cik"):
            identity_gaps.append("snapshot_identity_missing_strong_cik")
        if market.get("n_sector_missing"):
            identity_gaps.append("snapshot_identity_missing_sector_map")
        if capture_dates is None or not capture_dates:
            identity_gaps.append("capture_date_unavailable_from_rows")
        elif len(capture_dates) != 1:
            identity_gaps.append("multiple_capture_dates_from_rows")
        if market.get("n_member_on_capture_asof") is None and snap["n_snapshots"]:
            identity_gaps.append("capture_asof_membership_unknown")
        if snap["n_malformed_snapshots"]:
            identity_gaps.append("malformed_snapshots_present")
        if snap["n_hash_mismatch"]:
            identity_gaps.append("consensus_digest_mismatch")
        identity_status = (
            MET if not identity_gaps and snap["n_snapshots"] > 0 else (PARTIAL if snap["n_snapshots"] else MISSING)
        )
        if snap["n_malformed_snapshots"]:
            identity_status = UNKNOWN
        if snap["n_snapshots"] == 0:
            identity_gaps.append("no_consensus_snapshots")
            identity_status = MISSING

    timing_gaps: list[str] = []
    if snap["n_snapshots"] is None:
        timing_status = UNKNOWN
        timing_gaps.append("snapshot_clocks_unavailable")
    else:
        if snap["n_naive_or_invalid_clock"]:
            timing_gaps.append("snapshot_clock_invalid")
        if snap["n_after_parent_lock"] != snap["n_snapshots"]:
            timing_gaps.append("snapshot_not_strictly_after_parent_lock")
        if snap["n_vendor_hour_clock"] == 0:
            timing_gaps.append("vendor_hour_is_not_a_release_clock")
        if events["n_events"] == 0:
            timing_gaps.append("no_announced_event_clock")
        if events["n_release_clock_verified"] in (0, None) and (events["n_events"] or 0) >= 0:
            if events["n_events"] == 0:
                timing_gaps.append("release_clock_unverified_no_events")
            elif not events["n_release_clock_verified"]:
                timing_gaps.append("release_clock_unverified")
        if protocol["classifier_compares_timestamp_strings"]:
            timing_gaps.append("classifier_timestamp_string_compare")
        if protocol["capture_hardcodes_release_clock_unverified"]:
            timing_gaps.append("capture_cannot_verify_release_clock")
        timing_status = MISSING if timing_gaps else MET
    if protocol.get("protocol_source_available") is False:
        timing_gaps.append("protocol_source_files_missing")
        if timing_status == MET:
            timing_status = MISSING

    basis_gaps: list[str] = []
    if snap["n_snapshots"] is None:
        basis_status = UNKNOWN
        basis_gaps.append("eps_basis_unavailable")
    else:
        if snap["n_undocumented_basis"]:
            basis_gaps.append("stored_snapshots_undocumented_eps_basis")
        if snap["n_issuer_reconciled_basis"] == 0:
            basis_gaps.append("issuer_level_eps_basis_unreconciled")
        if snap["n_self_flag_basis_proven_same"]:
            basis_gaps.append("self_flag_basis_proven_same_is_not_proof")
        if protocol["capture_hardcodes_basis_unproven"]:
            basis_gaps.append("capture_cannot_prove_issuer_basis")
        if snap["n_endpoint_basis_label"] and snap["n_issuer_reconciled_basis"] == 0:
            basis_gaps.append("endpoint_basis_label_is_not_issuer_reconciliation")
        basis_status = MISSING if basis_gaps else MET

    rights_gaps: list[str] = []
    if auth_err:
        rights_gaps.append("operator_authorization_" + auth_err)
    if auth_status["status"] != MET:
        rights_gaps.append("signed_zero_cost_authorization_incomplete")
    if auth_status.get("scheduler_registered") is False:
        rights_gaps.append("os_scheduler_not_registered")
    if auth_status.get("scheduler_registered") is None and auth is not None:
        rights_gaps.append("scheduler_registration_unknown")
    rights_status = MET if not rights_gaps else (PARTIAL if auth_status["status"] == MET else MISSING)

    revision_gaps: list[str] = []
    if snap["n_duplicate_ticker_period"] is None:
        revision_status = UNKNOWN
        revision_gaps.append("revision_inventory_unavailable")
    else:
        if snap["n_duplicate_ticker_period"]:
            revision_gaps.append("duplicate_ticker_period_snapshots_present")
        if events["n_event_observations"] is None:
            revision_gaps.append("event_observations_key_absent")
        if protocol["capture_day_level_snapshot_dedup"]:
            revision_gaps.append("next_session_capture_will_append_new_vintages")
        revision_status = PARTIAL if revision_gaps else MET
        if snap["n_duplicate_ticker_period"] == 0 and events["n_events"] == 0:
            # No conflicting revisions stored; later vintages are still expected.
            revision_status = PARTIAL if revision_gaps else MET

    receipt_gaps: list[str] = []
    if snap["n_receipt_verified"] is None:
        receipt_status = UNKNOWN
        receipt_gaps.append("snapshot_receipts_unavailable")
    else:
        if snap["n_malformed_snapshots"]:
            receipt_gaps.append("malformed_snapshots_present")
        if snap["n_receipt_verified"] != snap["n_snapshots"]:
            receipt_gaps.append("stored_snapshots_fail_receipt_verification")
        if events["n_events"] == 0:
            receipt_gaps.append("no_event_receipts_stored")
        if events["n_events_with_outcomes"] not in (None, 0) and events["n_events"] == 0:
            receipt_gaps.append("outcomes_present_without_events")
        receipt_status = UNKNOWN if snap["n_malformed_snapshots"] else (MISSING if receipt_gaps else MET)

    horizon_gaps: list[str] = []
    n_events = events["n_events"]
    completed_horizons = None
    if n_events in (None, 0):
        horizon_gaps.append("completed_horizon_unobservable_without_events")
    if events["n_events_with_outcomes"] not in (None, 0):
        horizon_gaps.append("nonempty_outcomes_are_not_completed_horizons")
    spy_last = (market.get("spy") or {}).get("last_session")
    if not (market.get("spy") or {}).get("exists"):
        horizon_gaps.append("spy_benchmark_file_missing")
    if market.get("sector_etf_files_present") != market.get("sector_etf_files_expected"):
        horizon_gaps.append("sector_benchmark_files_incomplete")
    if market.get("n_ticker_bars_missing"):
        horizon_gaps.append("snapshot_ticker_bars_missing")
    if spy_last and spy_last < next_calendar_weekday.isoformat():
        horizon_gaps.append("no_observed_session_after_asof_for_horizons")
    horizon_gaps.append("next_calendar_weekday_is_not_verified_exchange_session")
    if market.get("exchange_calendar_certified") is False:
        horizon_gaps.append("observed_spy_bars_are_not_certified_calendar")
    horizon_status = MISSING if horizon_gaps else MET

    prerequisites = [
        _prerequisite(
            "identity",
            identity_status,
            gaps=identity_gaps,
            evidence={
                "n_snapshots": snap["n_snapshots"],
                "n_unique_ticker_period": snap["n_unique_ticker_period"],
                "n_hash_mismatch": snap["n_hash_mismatch"],
                "n_strong_cik": market.get("n_strong_cik"),
                "n_missing_strong_cik": market.get("n_missing_strong_cik"),
                "missing_cik_how": market.get("missing_cik_how"),
                "n_sector_mapped": market.get("n_sector_mapped"),
                "n_malformed_snapshots": snap["n_malformed_snapshots"],
                "n_member_on_capture_asof": market.get("n_member_on_capture_asof"),
                "n_member_on_earnings_date": None,
                "capture_dates_from_rows": capture_dates,
                "future_pit_membership_assumed": False,
            },
        ),
        _prerequisite(
            "timing",
            timing_status,
            gaps=timing_gaps,
            evidence={
                "parent_locked_at": PARENT_LOCK_TS,
                "n_after_parent_lock": snap["n_after_parent_lock"],
                "n_naive_or_invalid_clock": snap["n_naive_or_invalid_clock"],
                "snapshot_ts_unique": snap["snapshot_ts_unique"],
                "n_vendor_hour_clock": snap["n_vendor_hour_clock"],
                "n_vendor_hour_blank": snap["n_vendor_hour_blank"],
                "earnings_date_min": snap["earnings_date_min"],
                "earnings_date_max": snap["earnings_date_max"],
                "n_release_clock_verified": events["n_release_clock_verified"],
            },
        ),
        _prerequisite(
            "eps_basis",
            basis_status,
            gaps=basis_gaps,
            evidence={
                "basis_values": snap["basis_values"],
                "n_undocumented_basis": snap["n_undocumented_basis"],
                "n_endpoint_basis_label": snap["n_endpoint_basis_label"],
                "n_issuer_reconciled_basis": snap["n_issuer_reconciled_basis"],
                "n_self_flag_basis_proven_same": snap["n_self_flag_basis_proven_same"],
                "n_estimate_null": snap["n_estimate_null"],
                "n_estimate_zero": snap["n_estimate_zero"],
            },
        ),
        _prerequisite(
            "source_rights",
            rights_status,
            gaps=rights_gaps,
            evidence=auth_status,
        ),
        _prerequisite(
            "duplicate_revisions",
            revision_status,
            gaps=revision_gaps,
            evidence={
                "n_duplicate_ticker_period": snap["n_duplicate_ticker_period"],
                "n_event_observations": events["n_event_observations"],
                "n_events": events["n_events"],
            },
        ),
        _prerequisite(
            "event_receipt",
            receipt_status,
            gaps=receipt_gaps,
            evidence={
                "n_snapshots": snap["n_snapshots"],
                "n_receipt_verified": snap["n_receipt_verified"],
                "n_events": events["n_events"],
                "real_events_stored": events["real_events_stored"],
                "n_event_observations": events["n_event_observations"],
            },
        ),
        _prerequisite(
            "completed_horizon_benchmark",
            horizon_status,
            gaps=horizon_gaps,
            evidence={
                "locked_horizons_sessions": list(HORIZONS),
                "n_completed_horizons": completed_horizons,
                "n_events_with_outcomes": events["n_events_with_outcomes"],
                "spy_last_session": spy_last,
                "sector_etf_files_present": market.get("sector_etf_files_present"),
                "n_ticker_bars_present": market.get("n_ticker_bars_present"),
                "n_ticker_bars_missing": market.get("n_ticker_bars_missing"),
                "next_calendar_weekday": next_calendar_weekday.isoformat(),
                "next_calendar_weekday_is_verified_exchange_session": False,
                "future_sessions_inferred": False,
            },
        ),
    ]

    stored_earn_on_next = None
    if snap["n_snapshots"] is not None:
        stored_earn_on_next = sum(1 for day in earnings_dates if day == next_calendar_weekday.isoformat())
    earliest = snap["earnings_date_min"]
    days_until_earliest = None
    if earliest:
        days_until_earliest = (date.fromisoformat(earliest) - asof_day).days

    failure_modes = []
    for item in prerequisites:
        for gap in item["gaps"]:
            failure_modes.append({"prerequisite": item["id"], "gap": gap, "status": item["status"]})
    if protocol["capture_hardcodes_release_clock_unverified"]:
        failure_modes.append(
            {
                "prerequisite": "event_receipt",
                "gap": "first_real_filing_will_enroll_unmeasured_until_issuer_original_clock",
                "status": MISSING,
            }
        )
    if snap["n_eligible_true"] not in (None, 0) or snap["n_eligible_false"] not in (None, 0):
        failure_modes.append(
            {
                "prerequisite": "identity",
                "gap": "stored_snapshot_eligibility_is_capture_day_not_verified_pre_event",
                "status": PARTIAL,
            }
        )

    e1_status = UNMEASURED
    m1_status = UNMEASURED
    diagnostic = {
        "schema_id": SCHEMA_ID,
        "audited_at": _iso_utc(observed),
        "asof_america_new_york": asof_day.isoformat(),
        "next_calendar_weekday": next_calendar_weekday.isoformat(),
        "next_calendar_weekday_is_verified_exchange_session": False,
        "capture_dates_from_rows": capture_dates,
        "capture_asof_from_rows": None if capture_asof is None else capture_asof.isoformat(),
        "status": UNMEASURED,
        "e1_status": e1_status,
        "m1_status": m1_status,
        "genuine_surprise_observable": False,
        "promotion": False,
        "promotion_verdict": None,
        "confidence_score": None,
        "primary_endpoint": None,
        "returns_scored": False,
        "paid_apis_called": False,
        "network_called": False,
        "env_read": False,
        "ledger_mutated": False,
        "plugin_live": PLUGIN_LIVE,
        "locks_unchanged": locks_ok,
        "parent_locked_at": PARENT_LOCK_TS,
        "preregistration_sha256": prereg_hash,
        "amendment_sha256": amendment_hash,
        "evidence_ledger_sha256": ledger_hash,
        "locked_preregistration_sha256": LOCKED_PREREG_SHA256,
        "locked_amendment_sha256": LOCKED_AMENDMENT_SHA256,
        "prereg_read_error": prereg_err,
        "amendment_read_error": amendment_err,
        "ledger_read_error": ledger_err,
        "reason": None
        if ledger_err is None
        else ("prospective_ledger_missing" if ledger_err == "missing" else "prospective_ledger_malformed"),
        "prospective_files_present": ledger is not None,
        "authorization_read_error": auth_err,
        "last_capture_read_error": capture_err,
        "prereg_locked_at": None if prereg is None else prereg.get("locked_at"),
        "amendment_locked_at": None if amendment is None else amendment.get("locked_at"),
        "ledger_status": None if ledger is None else ledger.get("status"),
        "ledger_updated_at": None if ledger is None else ledger.get("updated_at"),
        "ledger_fixture": None if ledger is None else ledger.get("fixture"),
        "n_consensus_snapshots": snap["n_snapshots"],
        "n_malformed_snapshots": snap["n_malformed_snapshots"],
        "n_receipt_verified_snapshots": snap["n_receipt_verified"],
        "n_events": events["n_events"],
        "real_events_stored": events["real_events_stored"],
        "n_event_observations": events["n_event_observations"],
        "n_completed_horizons": completed_horizons,
        "last_capture_at": None if last_capture is None else last_capture.get("captured_at"),
        "last_capture_snapshots_added": None
        if last_capture is None
        else last_capture.get("snapshots_added")
        if "snapshots_added" in last_capture
        else None,
        "last_capture_events_added": None
        if last_capture is None
        else last_capture.get("events_added")
        if "events_added" in last_capture
        else None,
        "earliest_stored_earnings_date": earliest,
        "days_until_earliest_stored_earnings_date": days_until_earliest,
        "stored_earnings_on_next_calendar_weekday": stored_earn_on_next,
        "prerequisites": prerequisites,
        "actionable_failure_modes": failure_modes,
        "protocol_source": protocol,
        "source_receipts": receipts,
        "note": (
            "Read-only research diagnostic. Stored hashed snapshots are not measured E1/M1 evidence. "
            "UNMEASURED is not a pass. Fixture scores are not prospective evidence. No promotion."
        ),
    }
    sanitized = _sanitize(diagnostic)
    if _contains_forbidden(sanitized):
        raise RuntimeError("readiness diagnostic leaked a forbidden field")
    blob = json.dumps(sanitized, sort_keys=True)
    if re.search(r"FINNHUB_API_KEY|SCHWAB_APP_KEY|api[_-]?key", blob, flags=re.I):
        raise RuntimeError("readiness diagnostic leaked a credential label")
    LOG.info(
        "Prospective readiness audit status=%s snapshots=%s events=%s",
        sanitized.get("status"),
        sanitized.get("n_consensus_snapshots"),
        sanitized.get("n_events"),
    )
    return sanitized


def write_fixed_diagnostic(payload: Mapping[str, Any]) -> str:
    path = FIXED_DIAGNOSTIC_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    created = False
    try:
        fd = os.open(path, flags, 0o644)
        created = True
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, indent=2, sort_keys=False, allow_nan=False) + "\n")
    except Exception:
        if created and path.exists():
            path.unlink()
        raise
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Read-only prospective evidence readiness audit")
    parser.add_argument("--skill-dir", type=Path, default=SKILL_DIR)
    parser.add_argument("--compact-dir", type=Path, default=None)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    payload = audit_prospective_readiness(skill_dir=args.skill_dir, compact_dir=args.compact_dir)
    if args.write:
        digest = write_fixed_diagnostic(payload)
        payload = {**payload, "diagnostic_sha256": digest, "diagnostic_path": str(FIXED_DIAGNOSTIC_PATH)}
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
