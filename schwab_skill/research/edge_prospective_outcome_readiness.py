"""Prospective E1/M1 outcome-readiness. Research only.

Classifies candidate, eligible, measurable, and matured states from observed
cash sessions. Does not score live or historical returns, infer future market
sessions, or treat examined 2020-2026 history as a holdout.

When verified cash-session clocks are omitted, a session close is assumed at
16:00 America/New_York. That regular-close assumption is conservative for
early-close days and cannot certify same-day maturity before 16:00. Observed
bars are not a certified exchange calendar. Holidays and weekends are never
guessed.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
from datetime import date, datetime, time, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence
from zoneinfo import ZoneInfo

LOG = logging.getLogger(__name__)

SKILL_DIR = Path(__file__).resolve().parent.parent
AMENDMENT_PATH = SKILL_DIR / "research" / "edge_amendment_e1_m1_prospective.json"
PREREG_PATH = SKILL_DIR / "research" / "edge_preregistration_cycle4.json"
LOCKED_AMENDMENT_SHA256 = "489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a"
LOCKED_PREREG_SHA256 = "3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27"
PARENT_LOCK = datetime(2026, 12, 29, 19, 12, tzinfo=timezone.utc)
NY = ZoneInfo("America/New_York")
SESSION_OPEN = time(9, 30)
SESSION_EARLY_CLOSE = time(13, 0)
SESSION_CLOSE = time(16, 0)
REGULAR_CLOSE_ASSUMPTION = "16:00 America/New_York"
CLOCK_POLICY_REGULAR = "regular_close_assumption_16_00_america_new_york"
CLOCK_POLICY_VERIFIED = "verified_session_clocks"
CALENDAR_PROVENANCE = "observed_cash_bars_are_not_a_certified_exchange_calendar"
HORIZONS = (5, 20, 40, 65)
PRIMARY_HORIZON = 20
SAME_CLOCK_SESSION = 6
CONFIRM_END = 5
EARLY_BOOKS = (
    "E1_surprise_alone_early_entry",
    "M1_locked_original_clock",
)
SAME_CLOCK_BOOKS = (
    "E1_surprise_alone_same_clock",
    "M1_same_decision_clock",
)
CONTAMINATED_START = date(2015, 1, 2)
CONTAMINATED_END = date(2026, 12, 28)
UNMEASURED = "UNMEASURED"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assert_locks_unchanged() -> None:
    if sha256_file(PREREG_PATH) != LOCKED_PREREG_SHA256:
        raise ValueError("cycle-4 preregistration hash changed after lock")
    if sha256_file(AMENDMENT_PATH) != LOCKED_AMENDMENT_SHA256:
        raise ValueError("prospective amendment hash changed after lock")
    payload = json.loads(AMENDMENT_PATH.read_text(encoding="utf-8"))
    if payload.get("parent_locked_at") != "2026-12-29T19:12:00Z":
        raise ValueError("amendment parent lock mismatch")
    if payload.get("unchanged_from_parent_lock", {}).get("horizons_sessions") != list(HORIZONS):
        raise ValueError("locked horizons changed")
    if payload.get("unchanged_from_parent_lock", {}).get("fill_locked") != "open of the first executable session":
        raise ValueError("locked E1 fill changed")
    same_clock = (payload.get("methodological_extensions") or {}).get("M1_same_decision_clock") or {}
    if same_clock.get("entry") != "open of session 6, counting the first executable session as session 1":
        raise ValueError("locked M1 same-clock entry changed")


def parse_utc_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            return None
        return stamp.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None


def parse_aware_clock(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            return None
        return value.astimezone(timezone.utc)
    return parse_utc_timestamp(value)


def parse_session_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _finite_positive(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and float(value) > 0


def session_open_clock(session: date) -> datetime:
    return datetime.combine(session, SESSION_OPEN, tzinfo=NY).astimezone(timezone.utc)


def session_close_clock(session: date) -> datetime:
    """Regular-close assumption only. Not a certified early-close clock."""
    return datetime.combine(session, SESSION_CLOSE, tzinfo=NY).astimezone(timezone.utc)


def is_contaminated_development_date(session: date | None) -> bool:
    if session is None:
        return False
    return CONTAMINATED_START <= session <= CONTAMINATED_END


def is_prospective_holdout_availability(availability_ts: Any) -> bool:
    clock = parse_utc_timestamp(availability_ts)
    return bool(clock and clock > PARENT_LOCK)


def refuse_live_or_historical_scoring(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
    return {
        "computed": False,
        "returns": None,
        "status": UNMEASURED,
        "reason": "Outcome-readiness does not score live or historical returns.",
        "promotion_verdict": None,
        "confidence_score": None,
        "primary_endpoint": None,
        "holdout_2020_2026": False,
    }


def _iso_z(stamp: datetime | None) -> str | None:
    if stamp is None:
        return None
    return stamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _ny_date(stamp: datetime) -> date:
    return stamp.astimezone(NY).date()


def _ny_time(stamp: datetime) -> time:
    return stamp.astimezone(NY).time()


def _clock_on_session_date(stamp: datetime, session: date) -> bool:
    return _ny_date(stamp) == session


def parse_verified_session_clocks(
    session_clocks: Sequence[Mapping[str, Any]] | Mapping[str, Any] | None,
    *,
    as_of: datetime,
    observed_sessions: Sequence[date],
) -> dict[str, Any]:
    """Parse optional verified cash-session clocks. Fail closed on defects."""
    if session_clocks is None:
        return {
            "ok": True,
            "supplied": False,
            "verified": False,
            "policy": CLOCK_POLICY_REGULAR,
            "by_session": {},
            "reasons": [],
        }
    reasons: list[str] = []
    rows: Sequence[Any]
    if isinstance(session_clocks, Mapping):
        mapped: list[dict[str, Any]] = []
        for key, value in session_clocks.items():
            if isinstance(value, Mapping):
                row = dict(value)
                row.setdefault("session", key)
                mapped.append(row)
            else:
                reasons.append("session_clock_malformed")
        rows = mapped
    elif isinstance(session_clocks, Sequence) and not isinstance(session_clocks, (str, bytes)):
        rows = session_clocks
    else:
        return {
            "ok": False,
            "supplied": True,
            "verified": False,
            "policy": CLOCK_POLICY_VERIFIED,
            "by_session": {},
            "reasons": ["session_clocks_malformed"],
        }
    observed = set(observed_sessions)
    seen: dict[date, dict[str, Any]] = {}
    as_of_utc = as_of.astimezone(timezone.utc)
    for raw in rows:
        if not isinstance(raw, Mapping):
            reasons.append("session_clock_malformed")
            continue
        session = parse_session_date(raw.get("session") or raw.get("date"))
        if session is None:
            reasons.append("session_clock_unparseable_session")
            continue
        if raw.get("verified") is not True:
            reasons.append(f"session_clock_unverified_{session.isoformat()}")
            continue
        close_clock = parse_aware_clock(raw.get("close_ts") or raw.get("close_clock"))
        if close_clock is None:
            reasons.append(f"session_clock_malformed_close_{session.isoformat()}")
            continue
        if not _clock_on_session_date(close_clock, session):
            reasons.append(f"session_clock_close_date_mismatch_{session.isoformat()}")
            continue
        open_raw = raw.get("open_ts") if "open_ts" in raw else raw.get("open_clock")
        if open_raw is None:
            open_clock = session_open_clock(session)
        else:
            open_clock = parse_aware_clock(open_raw)
            if open_clock is None:
                reasons.append(f"session_clock_malformed_open_{session.isoformat()}")
                continue
            if not _clock_on_session_date(open_clock, session):
                reasons.append(f"session_clock_open_date_mismatch_{session.isoformat()}")
                continue
        if close_clock <= open_clock:
            reasons.append(f"session_clock_close_not_after_open_{session.isoformat()}")
            continue
        if session not in observed:
            reasons.append(f"session_clock_nonobserved_{session.isoformat()}")
            continue
        if session in seen:
            reasons.append(f"session_clock_duplicate_{session.isoformat()}")
            continue
        seen[session] = {
            "session": session,
            "open": open_clock,
            "close": close_clock,
            "verified": True,
            "source": raw.get("source") if isinstance(raw.get("source"), str) else None,
            "close_after_asof": close_clock > as_of_utc,
        }
    missing = [session for session in observed_sessions if session not in seen]
    if missing and not reasons:
        reasons.append("session_clock_missing_for_observed_session")
        reasons.extend(f"session_clock_missing_{session.isoformat()}" for session in missing)
    elif missing:
        reasons.extend(f"session_clock_missing_{session.isoformat()}" for session in missing)
    ok = not reasons
    return {
        "ok": ok,
        "supplied": True,
        "verified": ok,
        "policy": CLOCK_POLICY_VERIFIED,
        "by_session": seen if ok else {},
        "reasons": list(dict.fromkeys(reasons)),
    }


def resolve_session_clocks_for_bar(
    session: date,
    *,
    as_of: datetime,
    clock_book: Mapping[str, Any],
) -> dict[str, Any]:
    """Resolve open/close clocks for one observed session. Never guesses holidays."""
    reasons: list[str] = []
    regular_open = session_open_clock(session)
    regular_close = session_close_clock(session)
    if clock_book.get("supplied"):
        row = (clock_book.get("by_session") or {}).get(session)
        if not clock_book.get("ok") or not isinstance(row, Mapping):
            return {
                "open_clock": regular_open,
                "close_clock": regular_close,
                "close_policy": "uncertified",
                "close_ready": False,
                "same_day_close_uncertified": True,
                "reasons": ["session_clock_uncertified"],
            }
        open_clock = row["open"]
        close_clock = row["close"]
        close_ready = as_of >= close_clock
        if close_clock > as_of:
            close_ready = False
        return {
            "open_clock": open_clock,
            "close_clock": close_clock,
            "close_policy": CLOCK_POLICY_VERIFIED,
            "close_ready": close_ready,
            "same_day_close_uncertified": False,
            "reasons": reasons,
        }
    local_asof = as_of.astimezone(NY)
    same_day = local_asof.date() == session
    same_day_uncertified = bool(same_day and SESSION_EARLY_CLOSE <= local_asof.time() < SESSION_CLOSE)
    if same_day_uncertified:
        reasons.append("same_day_close_uncertified")
        reasons.append("early_close_clock_unverified")
    close_ready = as_of >= regular_close
    if same_day and as_of < regular_close:
        close_ready = False
    return {
        "open_clock": regular_open,
        "close_clock": regular_close,
        "close_policy": CLOCK_POLICY_REGULAR,
        "close_ready": close_ready,
        "same_day_close_uncertified": same_day_uncertified,
        "reasons": reasons,
    }


def _bar_session(row: Mapping[str, Any]) -> date | None:
    return parse_session_date(row.get("session") or row.get("date"))


def _opened_sessions(rows: Sequence[Mapping[str, Any]] | None, *, as_of: datetime) -> list[date]:
    if not rows:
        return []
    opened: list[date] = []
    seen: set[date] = set()
    for raw in rows:
        if not isinstance(raw, Mapping):
            continue
        session = _bar_session(raw)
        if session is None or session in seen:
            continue
        if session_open_clock(session) > as_of:
            continue
        seen.add(session)
        opened.append(session)
    return opened


def normalize_observed_bars(
    rows: Sequence[Mapping[str, Any]] | None,
    *,
    as_of: datetime,
    label: str,
    clock_book: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Keep only bars whose session is observable at as_of. Fail closed on defects."""
    reasons: list[str] = []
    book = clock_book or {
        "ok": True,
        "supplied": False,
        "verified": False,
        "policy": CLOCK_POLICY_REGULAR,
        "by_session": {},
        "reasons": [],
    }
    if rows is None:
        return {
            "ok": False,
            "label": label,
            "sessions": [],
            "by_session": {},
            "reasons": [f"{label}_bars_missing"],
            "duplicate_sessions": [],
            "ignored_after_asof": [],
        }
    seen: dict[date, dict[str, Any]] = {}
    duplicates: list[str] = []
    ignored: list[str] = []
    for raw in rows:
        if not isinstance(raw, Mapping):
            reasons.append(f"{label}_malformed_bar")
            continue
        session = _bar_session(raw)
        if session is None:
            reasons.append(f"{label}_unparseable_session")
            continue
        resolved = resolve_session_clocks_for_bar(session, as_of=as_of, clock_book=book)
        open_clock = resolved["open_clock"]
        if open_clock > as_of:
            ignored.append(session.isoformat())
            continue
        if session in seen:
            duplicates.append(session.isoformat())
            continue
        open_px = raw.get("open")
        close_px = raw.get("close")
        close_ready = bool(resolved["close_ready"])
        record = {
            "session": session,
            "open": float(open_px) if _finite_positive(open_px) else None,
            "close": float(close_px) if close_ready and _finite_positive(close_px) else None,
            "close_ready": close_ready,
            "open_ready": as_of >= open_clock and _finite_positive(open_px),
            "open_clock": open_clock,
            "close_clock": resolved["close_clock"],
            "close_policy": resolved["close_policy"],
            "same_day_close_uncertified": resolved["same_day_close_uncertified"],
            "stale": raw.get("stale") is True,
            "price_asof": parse_session_date(raw.get("price_asof")),
        }
        if record["stale"] or (record["price_asof"] is not None and record["price_asof"] < session):
            record["stale"] = True
        seen[session] = record
        for reason in resolved.get("reasons") or []:
            tagged = f"{label}_{reason}" if not str(reason).startswith(f"{label}_") else str(reason)
            if tagged not in reasons and reason not in reasons:
                reasons.append(str(reason) if label == "cash_calendar" else tagged)
    if duplicates:
        reasons.append(f"{label}_duplicate_sessions")
    sessions = sorted(seen)
    return {
        "ok": not reasons,
        "label": label,
        "sessions": sessions,
        "by_session": seen,
        "reasons": reasons,
        "duplicate_sessions": sorted(set(duplicates)),
        "ignored_after_asof": ignored,
    }


def observed_cash_sessions(calendar: Mapping[str, Any], *, as_of: datetime) -> list[date]:
    """Completed cash sessions only. Never invent a future session."""
    out: list[date] = []
    for session in calendar.get("sessions") or []:
        bar = (calendar.get("by_session") or {}).get(session)
        if not isinstance(bar, Mapping):
            continue
        close_clock = bar.get("close_clock")
        if not isinstance(close_clock, datetime) or close_clock.tzinfo is None:
            close_clock = session_close_clock(session)
        if as_of >= close_clock and bar.get("close_ready"):
            out.append(session)
    return out


def prior_completed_close(
    calendar: Mapping[str, Any],
    completed: Sequence[date],
    *,
    as_of: datetime,
) -> dict[str, Any] | None:
    """Last completed observed close. Timezone-aware. Never a future leak."""
    if not completed:
        return None
    session = completed[-1]
    bar = (calendar.get("by_session") or {}).get(session)
    if not isinstance(bar, Mapping):
        return None
    close_clock = bar.get("close_clock")
    if not isinstance(close_clock, datetime) or close_clock.tzinfo is None or close_clock.utcoffset() is None:
        return {
            "session": session.isoformat(),
            "close": None,
            "timezone_aware": False,
            "reason": "prior_close_clock_not_timezone_aware",
        }
    close_utc = close_clock.astimezone(timezone.utc)
    if close_utc > as_of.astimezone(timezone.utc):
        return {
            "session": session.isoformat(),
            "close": None,
            "timezone_aware": True,
            "reason": "prior_close_after_asof",
        }
    return {
        "session": session.isoformat(),
        "close": _iso_z(close_utc),
        "close_ny": close_clock.astimezone(NY).isoformat(),
        "timezone_aware": True,
        "policy": bar.get("close_policy"),
        "reason": None,
    }


def nth_observed_session(sessions: Sequence[date], start: date, n: int) -> date | None:
    if n < 1 or start not in sessions:
        return None
    idx = list(sessions).index(start) + (n - 1)
    if idx >= len(sessions):
        return None
    return sessions[idx]


def classify_event_stage(event: Mapping[str, Any]) -> dict[str, Any]:
    """Distinguish candidate, eligible, measurable. Maturity is assessed later."""
    reasons: list[str] = []
    ticker = event.get("ticker")
    fiscal = event.get("fiscal_period")
    identity_ok = isinstance(ticker, str) and bool(ticker.strip()) and isinstance(fiscal, str) and bool(fiscal.strip())
    if not identity_ok:
        reasons.append("missing_event_identity")
    candidate = identity_ok
    eligible = False
    measurable = False
    evidence = event.get("eligibility_evidence")
    if event.get("eligible") is True and isinstance(evidence, Mapping) and evidence.get("verified") is True:
        eligible = True
    elif event.get("fixture") is True and event.get("eligible") is True:
        eligible = True
    else:
        reasons.append("eligibility_unverified")
    availability = event.get("availability_ts") or event.get("announcement_ts")
    holdout = is_prospective_holdout_availability(availability)
    session = parse_session_date(event.get("first_executable_session"))
    if event.get("fixture") is not True:
        if not holdout:
            reasons.append("availability_not_after_parent_lock")
        if is_contaminated_development_date(session) or is_contaminated_development_date(
            parse_session_date(availability)
        ):
            reasons.append("examined_2020_2026_is_not_holdout")
    surprise_ok = event.get("surprise_status") == "MEASURED" or (
        isinstance(event.get("surprise"), Mapping) and event["surprise"].get("status") == "MEASURED"
    )
    fill_ok = session is not None
    announcement_ok = parse_utc_timestamp(event.get("announcement_ts")) is not None
    if eligible and surprise_ok and fill_ok and announcement_ok:
        if event.get("fixture") is True or holdout:
            measurable = True
        else:
            reasons.append("not_measurable_outside_prospective_holdout")
    else:
        if not surprise_ok:
            reasons.append("surprise_unmeasured")
        if not fill_ok:
            reasons.append("first_executable_session_missing")
        if not announcement_ok:
            reasons.append("announcement_clock_missing")
    stage = "none"
    if candidate:
        stage = "candidate"
    if eligible:
        stage = "eligible"
    if measurable:
        stage = "measurable"
    return {
        "candidate": candidate,
        "eligible": eligible,
        "measurable": measurable,
        "matured": False,
        "stage": stage,
        "holdout": holdout and event.get("fixture") is not True,
        "fixture": event.get("fixture") is True,
        "reasons": reasons,
    }


def _window_sessions(calendar_sessions: Sequence[date], fill: date, horizon: int) -> list[date] | None:
    if fill not in calendar_sessions:
        return None
    start = list(calendar_sessions).index(fill)
    end = start + horizon
    if end > len(calendar_sessions):
        return None
    return list(calendar_sessions[start:end])


def _series_covers(
    series: Mapping[str, Any],
    sessions: Sequence[date],
    *,
    need_open_on: date,
    need_close_on: date,
) -> list[str]:
    reasons: list[str] = []
    label = str(series.get("label") or "series")
    if series.get("duplicate_sessions"):
        reasons.append(f"{label}_duplicate_sessions")
    by_session = series.get("by_session") or {}
    for session in sessions:
        bar = by_session.get(session)
        if not isinstance(bar, Mapping):
            reasons.append(f"{label}_missing_bar_{session.isoformat()}")
            continue
        if bar.get("stale"):
            reasons.append(f"{label}_stale_price_{session.isoformat()}")
        if session == need_open_on and not bar.get("open_ready"):
            reasons.append(f"{label}_missing_open_{session.isoformat()}")
        if session == need_close_on and not bar.get("close_ready"):
            reasons.append(f"{label}_missing_close_{session.isoformat()}")
        if session not in (need_open_on, need_close_on) and not bar.get("close_ready"):
            reasons.append(f"{label}_incomplete_session_{session.isoformat()}")
        if bar.get("same_day_close_uncertified") and session == need_close_on:
            reasons.append("same_day_close_uncertified")
    return reasons


def _right_censored(
    ticker: Mapping[str, Any],
    calendar_sessions: Sequence[date],
    fill: date,
    horizon_session: date | None,
) -> bool:
    ticker_sessions = list(ticker.get("sessions") or [])
    if not ticker_sessions or fill not in calendar_sessions:
        return False
    last_ticker = ticker_sessions[-1]
    if horizon_session is None:
        return False
    later_cash = [session for session in calendar_sessions if session > last_ticker]
    return bool(later_cash) and last_ticker < horizon_session and horizon_session in calendar_sessions


def _bar_open_clock(series: Mapping[str, Any], session: date) -> datetime:
    bar = (series.get("by_session") or {}).get(session)
    if isinstance(bar, Mapping) and isinstance(bar.get("open_clock"), datetime):
        clock = bar["open_clock"]
        if clock.tzinfo is not None and clock.utcoffset() is not None:
            return clock.astimezone(timezone.utc)
    return session_open_clock(session)


def assess_book_horizon(
    *,
    book: str,
    horizon: int,
    first_executable: date,
    calendar_sessions: Sequence[date],
    ticker: Mapping[str, Any],
    spy: Mapping[str, Any],
    sector: Mapping[str, Any] | None,
    as_of: datetime,
    calendar: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    reasons: list[str] = []
    if horizon not in HORIZONS:
        return {
            "book": book,
            "horizon": horizon,
            "matured": False,
            "status": "invalid_horizon",
            "reasons": ["horizon_not_locked"],
        }
    fill_n = 1 if book in EARLY_BOOKS else SAME_CLOCK_SESSION
    fill = nth_observed_session(calendar_sessions, first_executable, fill_n)
    if fill is None:
        pending_reason = "first_executable_session_not_yet_observed" if fill_n == 1 else "session_six_not_yet_observed"
        return {
            "book": book,
            "horizon": horizon,
            "matured": False,
            "status": "pending",
            "fill_session": None,
            "horizon_session": None,
            "right_censored": False,
            "reasons": [pending_reason, "future_sessions_not_inferred"],
        }
    open_source = calendar if calendar is not None else ticker
    if book in SAME_CLOCK_BOOKS:
        confirm_end = nth_observed_session(calendar_sessions, first_executable, CONFIRM_END)
        if confirm_end is None:
            reasons.append("confirmation_window_incomplete")
        fill_bar = (ticker.get("by_session") or {}).get(fill)
        if not isinstance(fill_bar, Mapping) or not fill_bar.get("open_ready"):
            reasons.append("session_six_open_not_observed")
        if as_of < _bar_open_clock(open_source, fill):
            reasons.append("session_six_open_after_asof")
    horizon_session = nth_observed_session(calendar_sessions, fill, horizon)
    window = _window_sessions(calendar_sessions, fill, horizon)
    censored = _right_censored(ticker, calendar_sessions, fill, horizon_session)
    if horizon_session is None or window is None:
        status = "right_censored" if censored else "pending"
        extra = ["ticker_bars_ended_inside_horizon"] if censored else ["horizon_session_not_yet_observed"]
        same_day_pending = False
        last_open = None
        if calendar is not None:
            opened = list(calendar.get("sessions") or [])
            if opened:
                last_open = opened[-1]
                last_bar = (calendar.get("by_session") or {}).get(last_open)
                if isinstance(last_bar, Mapping) and last_bar.get("same_day_close_uncertified"):
                    same_day_pending = True
        extra_reasons = reasons + extra + ["future_sessions_not_inferred"]
        if same_day_pending:
            extra_reasons.extend(["same_day_close_uncertified", "early_close_clock_unverified"])
        return {
            "book": book,
            "horizon": horizon,
            "matured": False,
            "status": status,
            "fill_session": fill.isoformat(),
            "horizon_session": None,
            "right_censored": censored,
            "reasons": extra_reasons,
        }
    reasons.extend(_series_covers(ticker, window, need_open_on=fill, need_close_on=horizon_session))
    reasons.extend(_series_covers(spy, window, need_open_on=fill, need_close_on=horizon_session))
    if sector is None:
        reasons.append("sector_bars_missing")
    else:
        reasons.extend(_series_covers(sector, window, need_open_on=fill, need_close_on=horizon_session))
    if calendar is not None:
        reasons.extend(_series_covers(calendar, window, need_open_on=fill, need_close_on=horizon_session))
    if censored:
        reasons.append("ticker_bars_ended_inside_horizon")
    matured = not reasons and not censored
    if matured:
        status = "matured"
    elif censored:
        status = "right_censored"
    else:
        status = "blocked"
    return {
        "book": book,
        "horizon": horizon,
        "matured": matured,
        "status": status,
        "fill_session": fill.isoformat(),
        "horizon_session": horizon_session.isoformat(),
        "n_observed_sessions": len(window),
        "right_censored": censored,
        "reasons": list(dict.fromkeys(reasons)),
        "returns_scored": False,
    }


def assess_peer_input_feasibility(
    event: Mapping[str, Any],
    *,
    peers: Sequence[Mapping[str, Any]] | None,
    spy: Mapping[str, Any],
    sector: Mapping[str, Any] | None,
    window: Sequence[date] | None,
) -> dict[str, Any]:
    reasons: list[str] = []
    week = event.get("first_executable_week")
    sector_etf = event.get("sector_etf")
    quintile = event.get("dollar_volume_quintile")
    if not isinstance(week, str) or not week:
        reasons.append("first_executable_week_missing")
    if not isinstance(sector_etf, str) or not sector_etf:
        reasons.append("sector_etf_missing")
    if not isinstance(quintile, int) or isinstance(quintile, bool) or quintile < 1 or quintile > 5:
        reasons.append("dollar_volume_quintile_missing")
    if window is None:
        reasons.append("peer_window_unobserved")
    else:
        fill = window[0]
        horizon_session = window[-1]
        reasons.extend(_series_covers(spy, window, need_open_on=fill, need_close_on=horizon_session))
        if sector is None:
            reasons.append("sector_bars_missing")
        else:
            reasons.extend(_series_covers(sector, window, need_open_on=fill, need_close_on=horizon_session))
    matched = 0
    if peers is None:
        reasons.append("peer_universe_missing")
    else:
        for peer in peers:
            if not isinstance(peer, Mapping):
                continue
            if peer.get("ticker") == event.get("ticker"):
                continue
            if peer.get("qualifying_surprise") is True:
                continue
            if (
                peer.get("first_executable_week") == week
                and peer.get("sector_etf") == sector_etf
                and peer.get("dollar_volume_quintile") == quintile
            ):
                matched += 1
        if matched < 1:
            reasons.append("no_matched_peer")
    feasible = not reasons
    return {
        "feasible": feasible,
        "matched_peer_count": matched,
        "reasons": reasons,
        "invented_peers": False,
    }


def _clock_contract(
    clock_book: Mapping[str, Any],
    calendar: Mapping[str, Any],
    completed: Sequence[date],
    *,
    as_of: datetime,
) -> dict[str, Any]:
    same_day = False
    for bar in (calendar.get("by_session") or {}).values():
        if isinstance(bar, Mapping) and bar.get("same_day_close_uncertified"):
            same_day = True
            break
    return {
        "close_clock_policy": clock_book.get("policy"),
        "regular_close_assumption": REGULAR_CLOSE_ASSUMPTION,
        "regular_close_assumption_used": clock_book.get("supplied") is not True,
        "session_clocks_supplied": clock_book.get("supplied") is True,
        "session_clocks_verified": clock_book.get("verified") is True,
        "same_day_close_uncertified": same_day,
        "exchange_calendar_certified": False,
        "calendar_provenance": CALENDAR_PROVENANCE,
        "holiday_weekend_sessions_guessed": False,
        "future_sessions_inferred": False,
        "prior_completed_close": prior_completed_close(calendar, completed, as_of=as_of),
        "real_future_event_required": True,
    }


def assess_outcome_readiness(
    event: Mapping[str, Any],
    *,
    as_of: str | datetime,
    cash_calendar: Sequence[Mapping[str, Any]],
    ticker_bars: Sequence[Mapping[str, Any]],
    spy_bars: Sequence[Mapping[str, Any]],
    sector_bars: Sequence[Mapping[str, Any]] | None = None,
    peers: Sequence[Mapping[str, Any]] | None = None,
    books: Sequence[str] | None = None,
    horizons: Sequence[int] | None = None,
    session_clocks: Sequence[Mapping[str, Any]] | Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Assess whether locked E1/M1 outcomes can be measured. Never scores returns."""
    assert_locks_unchanged()
    as_of_clock = parse_aware_clock(as_of)
    if as_of_clock is None:
        return {
            "ok": False,
            "status": UNMEASURED,
            "reason": "as_of_must_be_timezone_aware",
            "returns_scored": False,
            "promotion": False,
            "promotion_verdict": None,
            "confidence_score": None,
        }
    as_of_clock = as_of_clock.astimezone(timezone.utc)
    stage = classify_event_stage(event)
    opened = _opened_sessions(cash_calendar, as_of=as_of_clock)
    clock_book = parse_verified_session_clocks(
        session_clocks,
        as_of=as_of_clock,
        observed_sessions=opened,
    )
    calendar = normalize_observed_bars(cash_calendar, as_of=as_of_clock, label="cash_calendar", clock_book=clock_book)
    ticker = normalize_observed_bars(ticker_bars, as_of=as_of_clock, label="ticker", clock_book=clock_book)
    spy = normalize_observed_bars(spy_bars, as_of=as_of_clock, label="spy", clock_book=clock_book)
    sector = (
        None
        if sector_bars is None
        else normalize_observed_bars(sector_bars, as_of=as_of_clock, label="sector", clock_book=clock_book)
    )
    completed = observed_cash_sessions(calendar, as_of=as_of_clock)
    first_executable = parse_session_date(event.get("first_executable_session"))
    selected_books = list(books or (EARLY_BOOKS + SAME_CLOCK_BOOKS))
    selected_horizons = list(horizons or HORIZONS)
    book_rows: list[dict[str, Any]] = []
    blockers = list(stage["reasons"])
    blockers.extend(clock_book.get("reasons") or [])
    for series in (calendar, ticker, spy, sector):
        if series is None:
            continue
        blockers.extend(series.get("reasons") or [])
    if first_executable is None:
        blockers.append("first_executable_session_missing")
    elif first_executable not in completed and first_executable not in (calendar.get("sessions") or []):
        blockers.append("first_executable_session_not_in_observed_calendar")
    for book in selected_books:
        if book not in EARLY_BOOKS and book not in SAME_CLOCK_BOOKS:
            book_rows.append(
                {
                    "book": book,
                    "matured": False,
                    "status": "unknown_book",
                    "reasons": ["book_not_locked"],
                }
            )
            continue
        if first_executable is None:
            for horizon in selected_horizons:
                book_rows.append(
                    {
                        "book": book,
                        "horizon": horizon,
                        "matured": False,
                        "status": "blocked",
                        "reasons": ["first_executable_session_missing"],
                    }
                )
            continue
        for horizon in selected_horizons:
            book_rows.append(
                assess_book_horizon(
                    book=book,
                    horizon=int(horizon),
                    first_executable=first_executable,
                    calendar_sessions=completed,
                    ticker=ticker,
                    spy=spy,
                    sector=sector,
                    as_of=as_of_clock,
                    calendar=calendar,
                )
            )
    primary_window = None
    if first_executable is not None:
        fill = nth_observed_session(completed, first_executable, 1)
        if fill is not None:
            primary_window = _window_sessions(completed, fill, PRIMARY_HORIZON)
    peers_ready = assess_peer_input_feasibility(
        event,
        peers=peers,
        spy=spy,
        sector=sector,
        window=primary_window,
    )
    matured_primary = [
        row
        for row in book_rows
        if row.get("horizon") == PRIMARY_HORIZON
        and row.get("book") in ("E1_surprise_alone_early_entry", "M1_same_decision_clock")
    ]
    clock_meta = _clock_contract(clock_book, calendar, completed, as_of=as_of_clock)
    matured = bool(
        stage["measurable"]
        and matured_primary
        and all(row.get("matured") for row in matured_primary)
        and not blockers
        and clock_book.get("ok")
        and not clock_meta["same_day_close_uncertified"]
    )
    if matured:
        stage = {**stage, "matured": True, "stage": "matured"}
    scoring = refuse_live_or_historical_scoring()
    prior = clock_meta["prior_completed_close"]
    if isinstance(prior, Mapping) and prior.get("reason"):
        blockers.append(str(prior["reason"]))
        matured = False
        stage = {**stage, "matured": False, "stage": "measurable" if stage["measurable"] else stage["stage"]}
    return {
        "ok": True,
        "event_id": event.get("event_id"),
        "ticker": event.get("ticker"),
        "as_of": as_of_clock.isoformat().replace("+00:00", "Z"),
        "stage": stage["stage"],
        "candidate": stage["candidate"],
        "eligible": stage["eligible"],
        "measurable": stage["measurable"],
        "matured": matured,
        "holdout": stage["holdout"],
        "fixture": stage["fixture"],
        "fixture_readiness_is_not_prospective_evidence": True,
        "examined_2020_2026_is_holdout": False,
        "observed_cash_sessions": [session.isoformat() for session in completed],
        "future_sessions_inferred": False,
        "books": book_rows,
        "peer_inputs": peers_ready,
        "blockers": list(dict.fromkeys(blockers)),
        "returns_scored": False,
        "scoring": scoring,
        "promotion": False,
        "promotion_verdict": None,
        "confidence_score": None,
        "primary_endpoint": None,
        "plugin_live": "regime_v2_only",
        "locked_fill_e1": "open of the first executable session",
        "locked_fill_m1_same_clock": "open of session 6, counting the first executable session as session 1",
        "horizons_sessions": list(HORIZONS),
        "close_clock_policy": clock_meta["close_clock_policy"],
        "regular_close_assumption": clock_meta["regular_close_assumption"],
        "regular_close_assumption_used": clock_meta["regular_close_assumption_used"],
        "session_clocks_supplied": clock_meta["session_clocks_supplied"],
        "session_clocks_verified": clock_meta["session_clocks_verified"],
        "same_day_close_uncertified": clock_meta["same_day_close_uncertified"],
        "exchange_calendar_certified": False,
        "calendar_provenance": CALENDAR_PROVENANCE,
        "holiday_weekend_sessions_guessed": False,
        "prior_completed_close": prior,
        "real_future_event_required": True,
        "note": (
            "Readiness uses only observed cash sessions at the as-of boundary. "
            "Missing bars, stale prices, duplicate sessions, and incomplete horizons stay unmatured. "
            "Censored outcomes are counted and never imputed. "
            "Omitted session clocks assume a 16:00 America/New_York regular close and cannot certify "
            "same-day maturity before that clock. Verified clocks may certify an exact observed close, "
            "including an early close. Observed bars are not a certified exchange calendar."
        ),
    }
