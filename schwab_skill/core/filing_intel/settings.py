"""Injectable clock, cache paths, and Filing Intelligence settings."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

CHICAGO = ZoneInfo("America/Chicago")
NEW_YORK = ZoneInfo("America/New_York")
UTC = timezone.utc

NowFn = Callable[[], datetime]


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass
class Clock:
    """Injectable clock. Tests freeze `now`."""

    now_fn: NowFn = utcnow

    def now(self) -> datetime:
        current = self.now_fn()
        if current.tzinfo is None:
            current = current.replace(tzinfo=UTC)
        return current.astimezone(UTC)

    def chicago(self) -> datetime:
        return self.now().astimezone(CHICAGO)

    def new_york(self) -> datetime:
        return self.now().astimezone(NEW_YORK)


def skill_root(skill_dir: Path | None = None) -> Path:
    if skill_dir is not None:
        return Path(skill_dir)
    return Path(__file__).resolve().parents[2]


def cache_root(skill_dir: Path | None = None) -> Path:
    return skill_root(skill_dir) / ".filing_intel"


def ensure_cache_dirs(skill_dir: Path | None = None) -> Path:
    root = cache_root(skill_dir)
    for name in ("submissions", "facts", "filings", "sections", "daily_index", "pending"):
        (root / name).mkdir(parents=True, exist_ok=True)
    return root


def safe_cache_path(root: Path, *parts: str) -> Path:
    """Join cache parts and reject path escape."""
    root = root.resolve()
    candidate = root.joinpath(*parts).resolve()
    if root not in candidate.parents and candidate != root:
        raise ValueError("cache path escaped filing intel root")
    return candidate


def as_of_cutoff(as_of: date | str | None, clock: Clock | None = None) -> datetime:
    """End of the Chicago calendar date, capped at the actual run time."""
    clock = clock or Clock()
    now = clock.now()
    if as_of is None:
        return now
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    end_local = datetime.combine(as_of, time(23, 59, 59), tzinfo=CHICAGO)
    end_utc = end_local.astimezone(UTC)
    return min(end_utc, now)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def event_key(accession: str, source: str, section_key: str | None, change_type: str, locator: str) -> str:
    raw = "|".join(
        [
            str(accession or ""),
            str(source or ""),
            str(section_key or ""),
            str(change_type or ""),
            str(locator or ""),
        ]
    )
    return sha256_text(raw)


def in_blackout(now_ct: datetime | None = None) -> bool:
    current = now_ct or datetime.now(CHICAGO)
    if current.tzinfo is None:
        current = current.replace(tzinfo=CHICAGO)
    current = current.astimezone(CHICAGO)
    if current.weekday() >= 5:
        return False
    minutes = current.hour * 60 + current.minute
    return 15 * 60 <= minutes < 16 * 60 + 45


def parse_hhmm(value: str) -> tuple[int, int]:
    hour, minute = value.split(":")
    return int(hour), int(minute)


def add_days(day: date, days: int) -> date:
    return day + timedelta(days=days)
