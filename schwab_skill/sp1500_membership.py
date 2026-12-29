"""
Historical large-cap universe membership.

Canonical drop path:

    schwab_skill/data/sp1500_membership.csv

Existing local sources, used only after schema validation:

    data/eodhd/compact/membership_sp1500.csv   (S&P 500/400/600 spells)
    schwab_skill/data/sp500_pit_ticker_start_end.csv  (S&P 500, MIT-licensed)

Open ``end_date`` means still member as-of file publication. Dates are ISO.
This module never invents membership rows. Missing files stay labeled as
live-watchlist fallback, not point-in-time validated.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, FrozenSet

SKILL_DIR = Path(__file__).resolve().parent
REPO_ROOT = SKILL_DIR.parent
DEFAULT_MEMBERSHIP_PATH = SKILL_DIR / "data" / "sp1500_membership.csv"
EODHD_SP1500_PATH = REPO_ROOT / "data" / "eodhd" / "compact" / "membership_sp1500.csv"
SP500_PIT_PATH = SKILL_DIR / "data" / "sp500_pit_ticker_start_end.csv"

UNIVERSE_VERIFIED_PIT = "verified_point_in_time"
UNIVERSE_PARTIAL_PIT = "partial_historical_membership"
UNIVERSE_STATIC = "static_historical_universe"
UNIVERSE_CURRENT_USED_HISTORICALLY = "current_membership_used_historically"
UNIVERSE_LIVE_WATCHLIST = "live_watchlist_fallback"
UNIVERSE_UNKNOWN = "unknown_historical_membership"


def candidate_membership_paths() -> list[Path]:
    return [DEFAULT_MEMBERSHIP_PATH, EODHD_SP1500_PATH, SP500_PIT_PATH]


def resolve_membership_path(path: Path | None = None) -> Path | None:
    if path is not None:
        return path if path.exists() else None
    for candidate in candidate_membership_paths():
        if candidate.exists():
            return candidate
    return None


def validate_membership_file(path: Path) -> dict[str, Any]:
    """Validate schema and coverage. Does not invent missing rows."""
    report: dict[str, Any] = {
        "path": str(path),
        "ok": False,
        "row_count": 0,
        "indexes": [],
        "min_start": None,
        "max_end": None,
        "open_ended": 0,
        "open_start": 0,
        "errors": [],
    }
    if not path.exists():
        report["errors"].append("file_missing")
        return report
    indexes: set[str] = set()
    min_start: date | None = None
    max_end: date | None = None
    rows = 0
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            fields = {str(name or "").strip().lower() for name in (reader.fieldnames or [])}
            if "ticker" not in fields and "Ticker" not in (reader.fieldnames or []):
                report["errors"].append("missing_ticker_column")
                return report
            for row in reader:
                sym = str(row.get("ticker") or row.get("Ticker") or "").strip().upper()
                if not sym:
                    continue
                sd = str(row.get("start_date") or row.get("start") or "").strip()[:10]
                ed = str(row.get("end_date") or row.get("end") or "").strip()[:10]
                try:
                    start = date.fromisoformat(sd) if sd else date.min
                except ValueError:
                    report["errors"].append(f"bad_start:{sym}")
                    continue
                if ed:
                    try:
                        end = date.fromisoformat(ed)
                    except ValueError:
                        report["errors"].append(f"bad_end:{sym}")
                        continue
                else:
                    end = date.max
                    report["open_ended"] = int(report["open_ended"]) + 1
                if end < start:
                    report.setdefault("skipped_invalid_rows", []).append(f"end_before_start:{sym}")
                    continue
                rows += 1
                if not sd:
                    report["open_start"] = int(report["open_start"]) + 1
                idx = str(row.get("index") or row.get("Index") or "").strip().lower()
                if idx:
                    indexes.add(idx)
                min_start = start if min_start is None else min(min_start, start)
                if end != date.max:
                    max_end = end if max_end is None else max(max_end, end)
    except OSError as exc:
        report["errors"].append(f"unreadable:{exc}")
        return report
    report["row_count"] = rows
    report["indexes"] = sorted(indexes)
    report["min_start"] = None if min_start is None else min_start.isoformat()
    report["max_end"] = None if max_end is None else max_end.isoformat()
    report["ok"] = rows > 0 and not report["errors"]
    return report


@dataclass(frozen=True)
class MembershipSource:
    path: Path | None
    universe_type: str
    provenance: str
    validation: dict[str, Any]
    coverage_note: str


def resolve_membership_source(path: Path | None = None) -> MembershipSource:
    resolved = resolve_membership_path(path)
    if resolved is None:
        return MembershipSource(
            path=None,
            universe_type=UNIVERSE_LIVE_WATCHLIST,
            provenance="no local membership file",
            validation={"ok": False, "errors": ["file_missing"]},
            coverage_note="No point-in-time membership file is available. Live watchlist fallback is survivorship-biased.",
        )
    validation = validate_membership_file(resolved)
    indexes = set(validation.get("indexes") or [])
    if not validation.get("ok"):
        return MembershipSource(
            path=resolved,
            universe_type=UNIVERSE_UNKNOWN,
            provenance=str(resolved),
            validation=validation,
            coverage_note="Membership file failed validation and is not treated as point-in-time.",
        )
    if resolved == SP500_PIT_PATH or indexes == {"sp500"}:
        universe_type = UNIVERSE_PARTIAL_PIT
        note = "S&P 500 historical membership only. S&P 400/600 history is absent."
    elif {"sp500", "sp400", "sp600"} <= indexes or resolved == DEFAULT_MEMBERSHIP_PATH:
        universe_type = UNIVERSE_VERIFIED_PIT if validation.get("ok") else UNIVERSE_UNKNOWN
        note = (
            "Local S&P 1500 spell file. Coverage depends on the file's revision date. "
            "Delisted names without bars remain survivorship-biased."
        )
        if resolved == EODHD_SP1500_PATH:
            note = (
                "EODHD compact S&P 1500 spells, maintained by the weekly Wikipedia membership check. "
                "This is partial operational history, not a vendor-certified PIT master. "
                "A blank start_date means membership predates the 2012-04 history start. "
                "Delisted names without bars remain survivorship-biased."
            )
            universe_type = UNIVERSE_PARTIAL_PIT
    else:
        universe_type = UNIVERSE_PARTIAL_PIT
        note = "Historical membership file is present with incomplete index coverage."
    return MembershipSource(
        path=resolved,
        universe_type=universe_type,
        provenance=str(resolved),
        validation=validation,
        coverage_note=note,
    )


def tickers_overlapping(start: date, end: date, path: Path | None = None) -> FrozenSet[str] | None:
    book = load_membership_book(path)
    if book is None:
        return None
    out: set[str] = set()
    for symbol, spans in book.intervals.items():
        if any(span_start <= end and span_end >= start for span_start, span_end in spans):
            out.add(symbol)
    return frozenset(out)


def tickers_as_of(as_of: date, path: Path | None = None) -> FrozenSet[str] | None:
    csv_path = resolve_membership_path(path)
    if csv_path is None or not csv_path.exists():
        return None
    out: set[str] = set()
    try:
        with csv_path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                sym = str(row.get("ticker") or row.get("Ticker") or "").strip().upper()
                if not sym:
                    continue
                sd = str(row.get("start_date") or row.get("start") or "").strip()[:10]
                ed = str(row.get("end_date") or row.get("end") or "").strip()[:10]
                try:
                    start = date.fromisoformat(sd) if sd else date.min
                except ValueError:
                    continue
                if ed:
                    try:
                        end = date.fromisoformat(ed)
                    except ValueError:
                        continue
                else:
                    end = date.max
                if start <= as_of <= end:
                    out.add(sym)
    except OSError:
        return None
    return frozenset(out)


class MembershipBook:
    """Point-in-time intervals from the same CSV ``tickers_as_of`` reads.

    A symbol with no row is not a member. An empty ``end_date`` means the
    name was still a member when the file was published. This does not invent
    delisted price history. Callers that lack bars for a closed interval are
    still survivorship-biased.
    """

    def __init__(self, intervals: dict[str, list[tuple[date, date]]]) -> None:
        self.intervals = intervals

    @property
    def symbols(self) -> frozenset[str]:
        return frozenset(self.intervals)

    @property
    def closed_symbols(self) -> frozenset[str]:
        closed: set[str] = set()
        for symbol, spans in self.intervals.items():
            if any(end != date.max for _start, end in spans):
                closed.add(symbol)
        return frozenset(closed)

    def allows(self, symbol: str, as_of: date) -> bool:
        spans = self.intervals.get(str(symbol).strip().upper())
        if not spans:
            return False
        return any(start <= as_of <= end for start, end in spans)

    def members_as_of(self, as_of: date) -> frozenset[str]:
        """Symbols whose spell covers ``as_of``. Later spells never contribute."""
        return frozenset(symbol for symbol in self.intervals if self.allows(symbol, as_of))


def load_membership_book(path: Path | None = None) -> MembershipBook | None:
    """Load every interval. ``None`` when the file is missing or unreadable."""
    csv_path = resolve_membership_path(path)
    if csv_path is None or not csv_path.exists():
        return None
    intervals: dict[str, list[tuple[date, date]]] = {}
    try:
        with csv_path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                sym = str(row.get("ticker") or row.get("Ticker") or "").strip().upper()
                if not sym:
                    continue
                sd = str(row.get("start_date") or row.get("start") or "").strip()[:10]
                ed = str(row.get("end_date") or row.get("end") or "").strip()[:10]
                try:
                    start = date.fromisoformat(sd) if sd else date.min
                except ValueError:
                    continue
                if ed:
                    try:
                        end = date.fromisoformat(ed)
                    except ValueError:
                        continue
                else:
                    end = date.max
                if end < start:
                    continue
                intervals.setdefault(sym, []).append((start, end))
    except OSError:
        return None
    return MembershipBook(intervals)
