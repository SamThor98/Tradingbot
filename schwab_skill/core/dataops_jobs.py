"""Wave-6 data-stream scheduler jobs. Disabled unless the matching flag is on.

Jobs call documented refresh entry points from ``docs/platform/data_api.md``.
Missing modules fail closed: the tick records ``unavailable`` and does not
invent rows. This module never places orders and never restarts the scheduler.
"""

from __future__ import annotations

import importlib
import json
import logging
from calendar import monthrange
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from core.filing_intel.settings import CHICAGO, in_blackout, parse_hhmm
from core.ops_automation import chicago_now, claim_slot

LOG = logging.getLogger(__name__)

RefreshFn = Callable[..., Any]

# Canonical import paths. Extra candidates keep this working if a sibling
# slice lands the same function under a nearby module name.
REFRESH_IMPORTS: dict[str, tuple[tuple[str, str], ...]] = {
    "form4": (
        ("core.platform_refresh_adapters", "refresh_form4"),
        ("core.platform_data", "refresh_form4"),
        ("core.secdata.form4", "refresh_form4"),
        ("core.secdata_form4", "refresh_form4"),
        ("research.secdata.form4", "refresh_form4"),
    ),
    "form13f": (
        ("core.platform_refresh_adapters", "refresh_13f"),
        ("core.platform_data", "refresh_13f"),
        ("core.secdata.institutions", "refresh_13f"),
        ("core.secdata_13f", "refresh_13f"),
        ("research.secdata.institutions", "refresh_13f"),
    ),
    "xbrl": (
        ("core.platform_refresh_adapters", "refresh_xbrl_fundamentals"),
        ("core.platform_data", "refresh_xbrl_fundamentals"),
        ("core.secdata.fundamentals", "refresh_xbrl_fundamentals"),
        ("core.secdata_xbrl", "refresh_xbrl_fundamentals"),
        ("research.secdata.fundamentals", "refresh_xbrl_fundamentals"),
    ),
    "finra_si": (
        ("core.platform_refresh_adapters", "refresh_short_interest"),
        ("core.platform_data", "refresh_short_interest"),
        ("core.mktdata.short_interest", "refresh_short_interest"),
        ("core.mktdata_short_interest", "refresh_short_interest"),
        ("research.mktdata.short_interest", "refresh_short_interest"),
    ),
    "earnings": (
        ("core.platform_refresh_adapters", "refresh_earnings_dates"),
        ("core.platform_data", "refresh_earnings_dates"),
        ("core.mktdata.earnings", "refresh_earnings_dates"),
        ("core.mktdata_earnings", "refresh_earnings_dates"),
        ("research.mktdata.earnings", "refresh_earnings_dates"),
    ),
    "fred": (
        ("core.platform_refresh_adapters", "refresh_fred_macro"),
        ("core.platform_data", "refresh_fred_macro"),
        ("core.mktdata.fred", "refresh_fred_macro"),
        ("core.mktdata_fred", "refresh_fred_macro"),
        ("research.mktdata.fred", "refresh_fred_macro"),
    ),
    "sector_strength": (
        ("core.platform_refresh_adapters", "refresh_sector_strength"),
        ("core.platform_data", "refresh_sector_strength"),
        ("core.mktdata.sector_strength", "refresh_sector_strength"),
        ("core.mktdata_sector_strength", "refresh_sector_strength"),
        ("research.mktdata.sector_strength", "refresh_sector_strength"),
    ),
    "precompute": (
        ("core.platform_refresh_adapters", "refresh_universe_features"),
        ("core.platform_data", "refresh_universe_features"),
        ("core.feature_store", "refresh_universe_features"),
        ("core.feature_store", "run_precompute"),
        ("scripts.precompute_universe_features", "refresh_universe_features"),
    ),
}

STREAM_ORDER = (
    "form4",
    "form13f",
    "xbrl",
    "finra_si",
    "earnings",
    "fred",
    "sector_strength",
    "precompute",
)

THIRTEENF_MONTHS = (2, 5, 8, 11)
THIRTEENF_DAY = 16


def status_dir(cache_dir: Path) -> Path:
    return Path(cache_dir) / "dataops"


def status_path(cache_dir: Path, stream_id: str) -> Path:
    return status_dir(cache_dir) / f"{stream_id}.json"


def load_stream_status(cache_dir: Path, stream_id: str) -> dict[str, Any] | None:
    path = status_path(cache_dir, stream_id)
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Dataops status unreadable for %s: %s", stream_id, exc)
        return {"status": "error", "last_error": "status file unreadable"}
    return payload if isinstance(payload, dict) else None


def write_stream_status(cache_dir: Path, stream_id: str, payload: dict[str, Any]) -> None:
    folder = status_dir(cache_dir)
    folder.mkdir(parents=True, exist_ok=True)
    path = status_path(cache_dir, stream_id)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")
    tmp.replace(path)


def resolve_refresh(stream_id: str) -> tuple[RefreshFn | None, str]:
    """Return the first importable refresh callable, or (None, reason)."""
    last_error = "module_unavailable"
    for module_name, attr in REFRESH_IMPORTS.get(stream_id, ()):
        try:
            module = importlib.import_module(module_name)
        except ImportError:
            continue
        except Exception as exc:
            last_error = f"{module_name}: {exc}"
            LOG.warning("Dataops import failed for %s: %s", module_name, exc)
            continue
        fn = getattr(module, attr, None)
        if callable(fn):
            return fn, f"{module_name}.{attr}"
    return None, last_error


def _call_refresh(fn: RefreshFn, *, cache_dir: Path, skill_dir: Path, now: datetime) -> Any:
    try:
        return fn(cache_dir=cache_dir, skill_dir=skill_dir, as_of=now)
    except TypeError:
        try:
            return fn(cache_dir=cache_dir, skill_dir=skill_dir)
        except TypeError:
            return fn(cache_dir)


def normalize_refresh_result(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {"ok": True, "row_count": None, "as_of": None, "source": None, "error": None}
    error = raw.get("error") or raw.get("last_error")
    ok = bool(raw.get("ok", error in (None, "")))
    if error:
        ok = False
    row_count = raw.get("row_count")
    if row_count is None:
        row_count = raw.get("items_updated", raw.get("rows"))
    return {
        "ok": ok,
        "row_count": row_count,
        "as_of": raw.get("as_of"),
        "source": raw.get("source"),
        "error": None if ok else (str(error) if error else "refresh_failed"),
    }


def _at_or_after(now: datetime, hhmm: str) -> bool:
    hour, minute = parse_hhmm(hhmm)
    return (now.hour, now.minute) >= (hour, minute)


def last_calendar_day(day: date) -> date:
    return date(day.year, day.month, monthrange(day.year, day.month)[1])


def thirteenf_slot_day(day: date) -> date | None:
    if day.month in THIRTEENF_MONTHS and day.day >= THIRTEENF_DAY:
        return date(day.year, day.month, THIRTEENF_DAY)
    return None


def finra_slot_key(day: date) -> str | None:
    if day.day >= 15 and day.day < last_calendar_day(day).day:
        return f"{day.year:04d}-{day.month:02d}-15"
    if day == last_calendar_day(day) or day.day == last_calendar_day(day).day:
        return f"{day.year:04d}-{day.month:02d}-end"
    return None


def _claim_day(stream_id: str, slot_key: str, today: date) -> date:
    if stream_id == "form13f" and "-Q" in slot_key:
        year_s, quarter_s = slot_key.split("-Q", 1)
        month = {1: 2, 2: 5, 3: 8, 4: 11}.get(int(quarter_s), 2)
        return date(int(year_s), month, THIRTEENF_DAY)
    if stream_id == "finra_si":
        if slot_key.endswith("-15"):
            year_s, month_s, _ = slot_key.split("-")
            return date(int(year_s), int(month_s), 15)
        if slot_key.endswith("-end"):
            year_s, month_s, _ = slot_key.split("-")
            return last_calendar_day(date(int(year_s), int(month_s), 1))
    try:
        return date.fromisoformat(slot_key[:10])
    except ValueError:
        return today


def stream_enabled(stream_id: str, skill_dir: Path) -> bool:
    from config import (
        get_dataops_13f_enabled,
        get_dataops_earnings_enabled,
        get_dataops_finra_si_enabled,
        get_dataops_form4_enabled,
        get_dataops_fred_enabled,
        get_dataops_precompute_enabled,
        get_dataops_sector_strength_enabled,
        get_dataops_xbrl_enabled,
    )

    getters = {
        "form4": get_dataops_form4_enabled,
        "form13f": get_dataops_13f_enabled,
        "xbrl": get_dataops_xbrl_enabled,
        "finra_si": get_dataops_finra_si_enabled,
        "earnings": get_dataops_earnings_enabled,
        "fred": get_dataops_fred_enabled,
        "sector_strength": get_dataops_sector_strength_enabled,
        "precompute": get_dataops_precompute_enabled,
    }
    getter = getters.get(stream_id)
    return bool(getter(skill_dir)) if getter else False


def stream_time_ct(stream_id: str, skill_dir: Path) -> str:
    from config import (
        get_dataops_13f_time_ct,
        get_dataops_earnings_time_ct,
        get_dataops_finra_si_time_ct,
        get_dataops_form4_time_ct,
        get_dataops_fred_time_ct,
        get_dataops_precompute_time_ct,
        get_dataops_sector_strength_time_ct,
        get_dataops_xbrl_time_ct,
    )

    getters = {
        "form4": get_dataops_form4_time_ct,
        "form13f": get_dataops_13f_time_ct,
        "xbrl": get_dataops_xbrl_time_ct,
        "finra_si": get_dataops_finra_si_time_ct,
        "earnings": get_dataops_earnings_time_ct,
        "fred": get_dataops_fred_time_ct,
        "sector_strength": get_dataops_sector_strength_time_ct,
        "precompute": get_dataops_precompute_time_ct,
    }
    getter = getters.get(stream_id)
    return getter(skill_dir) if getter else "18:00"


def stream_due(stream_id: str, now: datetime, skill_dir: Path) -> tuple[bool, str]:
    """Whether this stream's window is open. Slot key is unique per cadence."""
    current = chicago_now(now)
    hhmm = stream_time_ct(stream_id, skill_dir)
    day = current.date()
    if not _at_or_after(current, hhmm):
        return False, ""
    if stream_id in {"form4", "earnings", "sector_strength", "precompute"}:
        if current.weekday() >= 5:
            return False, ""
        return True, day.isoformat()
    if stream_id == "fred":
        return True, day.isoformat()
    if stream_id == "xbrl":
        if current.weekday() != 6:
            return False, ""
        return True, day.isoformat()
    if stream_id == "form13f":
        slot_day = thirteenf_slot_day(day)
        if slot_day is None:
            return False, ""
        return True, f"{slot_day.year:04d}-Q{((slot_day.month - 1) // 3) + 1}"
    if stream_id == "finra_si":
        key = finra_slot_key(day)
        if key is None:
            # Catch up after the 15th until month-end, and on the last day.
            if day.day > 15:
                return True, f"{day.year:04d}-{day.month:02d}-15"
            return False, ""
        return True, key
    return False, ""


def next_run_ct(stream_id: str, now: datetime, skill_dir: Path) -> datetime:
    current = chicago_now(now)
    hhmm = stream_time_ct(stream_id, skill_dir)
    hour, minute = parse_hhmm(hhmm)

    def stamp(day: date) -> datetime:
        return datetime(day.year, day.month, day.day, hour, minute, tzinfo=CHICAGO)

    if stream_id == "fred":
        candidate = stamp(current.date())
        if current >= candidate:
            candidate = stamp(current.date() + timedelta(days=1))
        return candidate
    if stream_id == "xbrl":
        day = current.date()
        days_ahead = (6 - day.weekday()) % 7
        candidate = stamp(day + timedelta(days=days_ahead))
        if current >= candidate:
            candidate = stamp(candidate.date() + timedelta(days=7))
        return candidate
    if stream_id == "form13f":
        year = current.year
        for month in THIRTEENF_MONTHS:
            candidate = stamp(date(year, month, THIRTEENF_DAY))
            if current < candidate:
                return candidate
        return stamp(date(year + 1, 2, THIRTEENF_DAY))
    if stream_id == "finra_si":
        day = current.date()
        mid = date(day.year, day.month, 15)
        end = last_calendar_day(day)
        for target in (mid, end):
            candidate = stamp(target)
            if current < candidate:
                return candidate
        nxt = date(day.year + (1 if day.month == 12 else 0), 1 if day.month == 12 else day.month + 1, 15)
        return stamp(nxt)
    # Weekday evening jobs.
    day = current.date()
    candidate = stamp(day)
    if current >= candidate or day.weekday() >= 5:
        day = day + timedelta(days=1)
        while day.weekday() >= 5:
            day = day + timedelta(days=1)
        candidate = stamp(day)
    return candidate


def expected_label(stream_id: str, skill_dir: Path) -> str:
    hhmm = stream_time_ct(stream_id, skill_dir)
    labels = {
        "form4": f"Weekdays {hhmm} America/Chicago",
        "form13f": f"Quarterly {THIRTEENF_DAY} Feb/May/Aug/Nov {hhmm} America/Chicago",
        "xbrl": f"Sundays {hhmm} America/Chicago",
        "finra_si": f"15th and month-end {hhmm} America/Chicago",
        "earnings": f"Weekdays {hhmm} America/Chicago",
        "fred": f"Daily {hhmm} America/Chicago",
        "sector_strength": f"Weekdays {hhmm} America/Chicago",
        "precompute": f"Weekdays {hhmm} America/Chicago (after 18:00)",
    }
    return labels.get(stream_id, hhmm)


def run_stream(
    stream_id: str,
    *,
    skill_dir: Path,
    cache_dir: Path,
    now: datetime,
    refresh_fn: RefreshFn | None = None,
) -> dict[str, Any]:
    started = chicago_now(now)
    fn = refresh_fn
    source = "injected"
    if fn is None:
        fn, source = resolve_refresh(stream_id)
    if fn is None:
        payload = {
            "stream": stream_id,
            "status": "unavailable",
            "ok": False,
            "last_refresh": None,
            "row_count": None,
            "last_error": "no data yet: refresh module is not installed",
            "as_of": None,
            "source": source,
            "updated_at": started.isoformat(),
        }
        write_stream_status(cache_dir, stream_id, payload)
        return payload
    try:
        raw = _call_refresh(fn, cache_dir=cache_dir, skill_dir=skill_dir, now=started)
        result = normalize_refresh_result(raw)
    except Exception as exc:
        LOG.warning("Dataops refresh failed for %s: %s", stream_id, exc)
        result = {"ok": False, "row_count": None, "as_of": None, "source": source, "error": str(exc)}
    payload = {
        "stream": stream_id,
        "status": "ok" if result["ok"] else "error",
        "ok": result["ok"],
        "last_refresh": started.isoformat() if result["ok"] else None,
        "row_count": result["row_count"],
        "last_error": result["error"],
        "as_of": result["as_of"],
        "source": result["source"] or source,
        "updated_at": started.isoformat(),
    }
    if not result["ok"]:
        previous = load_stream_status(cache_dir, stream_id) or {}
        payload["last_refresh"] = previous.get("last_refresh")
        if payload["row_count"] is None:
            payload["row_count"] = previous.get("row_count")
    write_stream_status(cache_dir, stream_id, payload)
    return payload


def tick_dataops(skill_dir: Path, now: datetime | None = None) -> dict[str, Any]:
    """Run due, enabled data-stream jobs once per cadence slot."""
    from config import get_dataops_cache_dir

    root = Path(skill_dir)
    current = chicago_now(now)
    cache_dir = get_dataops_cache_dir(root)
    jobs: dict[str, Any] = {}
    if in_blackout(current):
        return {"skipped": True, "reason": "blackout", "jobs": jobs, "now_ct": current.isoformat()}

    ran = False
    for stream_id in STREAM_ORDER:
        if not stream_enabled(stream_id, root):
            jobs[stream_id] = {"skipped": True, "reason": "disabled"}
            continue
        due, slot_key = stream_due(stream_id, current, root)
        if not due:
            jobs[stream_id] = {"skipped": True, "reason": "not_due"}
            continue
        slot_name = f"dataops_{stream_id}_{slot_key}"
        claim_day = _claim_day(stream_id, slot_key, current.date())
        if not claim_slot(root, slot_name, claim_day):
            jobs[stream_id] = {"skipped": True, "reason": "slot_claimed"}
            continue
        result = run_stream(stream_id, skill_dir=root, cache_dir=cache_dir, now=current)
        jobs[stream_id] = result
        ran = True
        LOG.info("Dataops %s finished: status=%s", stream_id, result.get("status"))
    return {
        "skipped": not ran,
        "reason": None if ran else "idle",
        "jobs": jobs,
        "now_ct": current.isoformat(),
        "cache_dir": str(cache_dir),
    }
