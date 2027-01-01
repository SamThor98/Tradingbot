"""Read-only heartbeat for scheduled jobs the operator already runs.

The panel reports the last successful run it can see in files this app
already writes: Chicago-dated scheduler logs, the book export status file,
the operator-notify stamp, the tab-agent digest files, and the forward-paper
ledger when that directory is on this machine. It does not start jobs, place
orders, or change schedules.

A job is missed when its latest expected window is over and no success is
recorded at or after that window. That is the "the PC was off" case.
"""

from __future__ import annotations

import csv
import logging
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

LOG = logging.getLogger(__name__)
_HEARTBEAT_TTL_SEC = 15.0
_heartbeat_lock = threading.Lock()
_heartbeat_cache: dict[str, tuple[float, dict[str, Any]]] = {}

NY = ZoneInfo("America/New_York")
CHICAGO = ZoneInfo("America/Chicago")
GRACE = timedelta(minutes=45)
_TAIL_BYTES = 2_000_000
_LOG_DAYS = 21

# Same default root as research.stage2_forward.ROOT_DEFAULT. Imported here as
# a path only so this read does not load the research stack.
_FORWARD_ROOT = Path("/workspace/tb_forward_paper")

_TS_RE = re.compile(
    r"^(?P<day>\d{4}-\d{2}-\d{2})[ T](?P<hms>\d{2}:\d{2}:\d{2})(?:,\d+)?(?:\s+(?P<zone>[A-Za-z]{2,5}))?"
)
_LINE_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:,\d+)?(?:\s+[A-Za-z]{2,5})?)"
    r"\s+\|\s+(?P<level>[A-Z]+)\s+\|[^|]*\|[^|]*\|\s*(?P<msg>.*)$"
)
_ZONE_NAMES = {
    "CT": CHICAGO,
    "CST": CHICAGO,
    "CDT": CHICAGO,
    "ET": NY,
    "EST": NY,
    "EDT": NY,
    "UTC": timezone.utc,
    "GMT": timezone.utc,
}


def _parse_clock(text: str, *, default_zone: ZoneInfo | timezone = CHICAGO) -> datetime | None:
    match = _TS_RE.match(text.strip())
    if match is None:
        return None
    naive = datetime.strptime(f"{match.group('day')} {match.group('hms')}", "%Y-%m-%d %H:%M:%S")
    zone_name = (match.group("zone") or "").upper()
    zone = _ZONE_NAMES.get(zone_name, default_zone)
    return naive.replace(tzinfo=zone)


def _parse_iso(value: str | None, *, default_zone: ZoneInfo | timezone = CHICAGO) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return _parse_clock(text, default_zone=default_zone)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=default_zone)
    return parsed


def _tail_text(path: Path) -> str:
    try:
        size = path.stat().st_size
    except OSError:
        return ""
    try:
        with path.open("rb") as handle:
            if size > _TAIL_BYTES:
                handle.seek(size - _TAIL_BYTES)
            raw = handle.read()
    except OSError as exc:
        LOG.warning("Heartbeat could not read %s: %s", path.name, exc)
        return ""
    return raw.decode("utf-8", errors="replace")


def _log_files(skill_dir: Path) -> list[Path]:
    logs = skill_dir / "logs"
    dated: list[Path] = []
    if logs.is_dir():
        dated = sorted(path for path in logs.glob("main_scheduler_*.log") if not path.name.endswith(".err.log"))
    dated = dated[-_LOG_DAYS:]
    rotating = skill_dir / "trading_bot.log"
    if rotating.is_file():
        dated.append(rotating)
    return dated


def _log_corpus(skill_dir: Path) -> list[tuple[str, str]]:
    """Read each heartbeat log tail once. Callers scan markers against this corpus."""
    return [(path.name, _tail_text(path)) for path in _log_files(skill_dir)]


def _successes_from_corpus(
    corpus: list[tuple[str, str]], marker: str, failure_marker: str
) -> list[tuple[datetime, str]]:
    found: list[tuple[datetime, str]] = []
    for name, text in corpus:
        for line in text.splitlines():
            parsed = _LINE_RE.match(line.strip())
            if parsed is None:
                continue
            if parsed.group("level") != "INFO":
                continue
            message = parsed.group("msg")
            if failure_marker in message or marker not in message:
                continue
            stamp = _parse_clock(parsed.group("ts"))
            if stamp is None:
                continue
            found.append((stamp, name))
    return found


def _successes_from_logs(skill_dir: Path, marker: str, failure_marker: str) -> list[tuple[datetime, str]]:
    return _successes_from_corpus(_log_corpus(skill_dir), marker, failure_marker)


def _latest(pairs: list[tuple[datetime, str]]) -> tuple[datetime, str] | None:
    if not pairs:
        return None
    return max(pairs, key=lambda item: item[0])


def _previous_slot(now: datetime, zone: ZoneInfo, weekdays: set[int], hour: int, minute: int) -> datetime:
    local = now.astimezone(zone)
    slot = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if slot > local:
        slot -= timedelta(days=1)
    while slot.weekday() not in weekdays:
        slot -= timedelta(days=1)
    return slot


def _judge(
    now: datetime,
    slot: datetime,
    success: datetime | None,
    *,
    enabled: bool,
    visible: bool = True,
) -> str:
    if not visible:
        return "not_visible"
    if not enabled:
        return "disabled"
    if success is not None and success.astimezone(slot.tzinfo) >= slot:
        return "ok"
    if now.astimezone(slot.tzinfo) < slot + GRACE:
        return "waiting"
    return "missed"


def _detail(status: str, slot: datetime, success: datetime | None, source: str, extra: str) -> str:
    slot_text = slot.strftime("%Y-%m-%d %H:%M %Z")
    if status == "disabled":
        return extra or "This job is turned off, so a quiet window is not a miss."
    if status == "not_visible":
        return extra
    if status == "ok" and success is not None:
        when = success.astimezone(slot.tzinfo).strftime("%Y-%m-%d %H:%M %Z")
        via = f" ({source})" if source else ""
        return f"Last success {when}{via}, covering the {slot_text} window."
    if status == "waiting":
        return f"The {slot_text} window is still open. No success is recorded yet."
    return f"No success since the {slot_text} window. The computer may have been off, or the scheduler was not running."


def _row(
    *,
    job_id: str,
    label: str,
    expected: str,
    now: datetime,
    zone: ZoneInfo,
    weekdays: set[int],
    hour: int,
    minute: int,
    success: datetime | None,
    source: str,
    enabled: bool = True,
    visible: bool = True,
    extra: str = "",
) -> dict[str, Any]:
    slot = _previous_slot(now, zone, weekdays, hour, minute)
    status = _judge(now, slot, success, enabled=enabled, visible=visible)
    return {
        "id": job_id,
        "label": label,
        "expected": expected,
        "status": status,
        "last_success": success.isoformat() if success is not None else None,
        "source": source or None,
        "window_start": slot.isoformat(),
        "detail": _detail(status, slot, success, source, extra),
    }


def _enabled(getter_name: str, skill_dir: Path) -> tuple[bool, str]:
    try:
        import config

        getter = getattr(config, getter_name)
        return bool(getter(skill_dir)), ""
    except Exception as exc:
        LOG.warning("Heartbeat could not read %s: %s", getter_name, exc)
        return True, f"Could not read {getter_name}: {exc}"


def _export_success(skill_dir: Path) -> tuple[datetime, str] | None:
    try:
        from core.book_export import read_export_status

        status = read_export_status(skill_dir)
    except Exception as exc:
        LOG.warning("Heartbeat could not read export status: %s", exc)
        status = {}
    if status.get("ok") is True:
        stamp = _parse_iso(str(status.get("finished_at") or ""), default_zone=timezone.utc)
        if stamp is not None:
            return stamp, "exports/book_ytd_export_status.json"
    return None


def _weekly_stamp(skill_dir: Path) -> tuple[datetime, str] | None:
    try:
        from core.operator_notify_state import WEEKLY_DIGEST, load_sent

        day = load_sent(skill_dir).get(WEEKLY_DIGEST)
    except Exception as exc:
        LOG.warning("Heartbeat could not read operator notify state: %s", exc)
        return None
    if not day:
        return None
    try:
        stamp = datetime.strptime(str(day)[:10], "%Y-%m-%d").replace(hour=18, minute=0, tzinfo=NY)
    except ValueError:
        return None
    return stamp, ".operator_notify_sent.json"


def _digest_file_success(skill_dir: Path) -> tuple[datetime, str] | None:
    folder = skill_dir / ".tab_agent_digest"
    if not folder.is_dir():
        return None
    newest: tuple[float, Path] | None = None
    for path in folder.glob("*.json"):
        try:
            modified = path.stat().st_mtime
        except OSError:
            continue
        if newest is None or modified > newest[0]:
            newest = (modified, path)
    if newest is None:
        return None
    stamp = datetime.fromtimestamp(newest[0], tz=timezone.utc)
    return stamp, f".tab_agent_digest/{newest[1].name}"


def _forward_success(skill_dir: Path) -> tuple[datetime, str] | None:
    roots = (
        _FORWARD_ROOT,
        skill_dir / "forward_paper",
        skill_dir.parent / "tb_forward_paper",
        skill_dir.parent / "data" / "stage2_forward_paper",
    )
    for root in roots:
        path = root / "ledger" / "runs.csv"
        if not path.is_file():
            continue
        try:
            with path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
        except OSError as exc:
            LOG.warning("Heartbeat could not read forward ledger: %s", exc)
            return None
        chosen: tuple[datetime, str] | None = None
        for row in rows:
            if str(row.get("mode") or "").strip().lower() == "dry_run":
                continue
            recorded = _parse_iso(row.get("recorded_on"))
            if recorded is None and row.get("as_of"):
                recorded = _parse_iso(f"{str(row.get('as_of'))[:10]} 18:15:00")
            if recorded is None:
                continue
            if chosen is None or recorded > chosen[0]:
                chosen = (recorded, "ledger/runs.csv")
        return chosen
    return None


def _forward_visible(skill_dir: Path) -> bool:
    roots = (
        _FORWARD_ROOT,
        skill_dir / "forward_paper",
        skill_dir.parent / "tb_forward_paper",
        skill_dir.parent / "data" / "stage2_forward_paper",
    )
    return any((root / "ledger" / "runs.csv").is_file() for root in roots)


def _pick(*candidates: tuple[datetime, str] | None) -> tuple[datetime | None, str]:
    present = [item for item in candidates if item is not None]
    if not present:
        return None, ""
    best = max(present, key=lambda item: item[0])
    return best[0], best[1]


def build_job_heartbeat(skill_dir: Path | str, now: datetime | None = None) -> dict[str, Any]:
    """One row per scheduled job. ``now`` is injectable for tests."""
    root = Path(skill_dir)
    cache_key = str(root.resolve()) if now is None else ""
    if cache_key:
        with _heartbeat_lock:
            hit = _heartbeat_cache.get(cache_key)
            if hit and (time.monotonic() - hit[0]) < _HEARTBEAT_TTL_SEC:
                return hit[1]
    clock = now or datetime.now(NY)
    if clock.tzinfo is None:
        clock = clock.replace(tzinfo=NY)
    weekdays = {0, 1, 2, 3, 4}

    afternoon_on, afternoon_note = _enabled("get_conviction_paper_alerts_enabled", root)
    export_on, export_note = _enabled("get_book_ytd_export_enabled", root)
    try:
        from config import get_book_ytd_export_hhmm

        export_hour, export_minute = get_book_ytd_export_hhmm(root)
    except Exception:
        export_hour, export_minute = 16, 30

    corpus = _log_corpus(root)
    morning_at, morning_src = _pick(
        _latest(_successes_from_corpus(corpus, "Signal scan:", "Signal scan failed"))
    )
    afternoon_at, afternoon_src = _pick(
        _latest(_successes_from_corpus(corpus, "Conviction paper:", "Conviction paper failed"))
    )
    export_at, export_src = _pick(
        _export_success(root),
        _latest(_successes_from_corpus(corpus, "Book YTD export: ok=True", "Book YTD export failed")),
    )
    weekly_at, weekly_src = _pick(
        _weekly_stamp(root),
        _latest(_successes_from_corpus(corpus, "Weekly digest sent", "Weekly digest failed")),
    )
    digest_at, digest_src = _pick(
        _digest_file_success(root),
        _latest(_successes_from_corpus(corpus, "Tab agent digest:", "Tab agent digest failed")),
    )
    forward_at, forward_src = (None, "")
    forward_seen = _forward_visible(root)
    if forward_seen:
        found = _forward_success(root)
        if found is not None:
            forward_at, forward_src = found

    rows = [
        _row(
            job_id="morning_scan",
            label="Morning scan",
            expected="Weekdays 09:30 America/New_York",
            now=clock,
            zone=NY,
            weekdays=weekdays,
            hour=9,
            minute=30,
            success=morning_at,
            source=morning_src,
        ),
        _row(
            job_id="afternoon_scan",
            label="3:25 PM CT scan",
            expected="Weekdays 16:25 America/New_York (15:25 America/Chicago), conviction paper",
            now=clock,
            zone=NY,
            weekdays=weekdays,
            hour=16,
            minute=25,
            success=afternoon_at,
            source=afternoon_src,
            enabled=afternoon_on,
            extra=afternoon_note or "CONVICTION_PAPER_ALERTS_ENABLED is off, so this paper scan does not run.",
        ),
        _row(
            job_id="schwab_export",
            label="Schwab book export",
            expected=f"Weekdays {export_hour:02d}:{export_minute:02d} America/New_York",
            now=clock,
            zone=NY,
            weekdays=weekdays,
            hour=export_hour,
            minute=export_minute,
            success=export_at,
            source=export_src,
            enabled=export_on,
            extra=export_note or "BOOK_YTD_EXPORT_ENABLED is off.",
        ),
        _row(
            job_id="weekly_digest",
            label="Weekly digest",
            expected="Sundays 18:00 America/New_York",
            now=clock,
            zone=NY,
            weekdays={6},
            hour=18,
            minute=0,
            success=weekly_at,
            source=weekly_src,
        ),
        _row(
            job_id="tab_agent_digest",
            label="Tab-agent digest",
            expected="Weekdays 16:00 America/New_York",
            now=clock,
            zone=NY,
            weekdays=weekdays,
            hour=16,
            minute=0,
            success=digest_at,
            source=digest_src,
        ),
        _row(
            job_id="forward_tracker",
            label="Forward tracker",
            expected="Weekdays 18:15 America/Chicago, when the forward ledger is on this machine",
            now=clock,
            zone=CHICAGO,
            weekdays=weekdays,
            hour=18,
            minute=15,
            success=forward_at,
            source=forward_src,
            visible=forward_seen,
            extra=(
                "Forward ledger not found. Looked for ledger/runs.csv under "
                "/workspace/tb_forward_paper, forward_paper, tb_forward_paper, and data/stage2_forward_paper."
            ),
        ),
    ]
    missed = [row["label"] for row in rows if row["status"] == "missed"]
    payload = {
        "as_of": clock.isoformat(),
        "clock_note": (
            "Scheduler log times without a zone are read as America/Chicago, matching the Chicago-dated scheduler logs."
        ),
        "read_only": True,
        "missed_count": len(missed),
        "missed_labels": missed,
        "jobs": rows,
    }
    if cache_key:
        with _heartbeat_lock:
            _heartbeat_cache[cache_key] = (time.monotonic(), payload)
    return payload
