#!/usr/bin/env python3
"""Measure historical data coverage against membership spells and recover gaps into a sidecar store.

Default mode is read-only over the existing stores. ``--recover-sharadar``, ``--recover-pm``,
and ``--recover-integrity`` fetch from sources the system already uses and write only under
``validation_artifacts/omega2/``. Existing caches are never modified.

    python scripts/report_data_coverage.py
    python scripts/report_data_coverage.py --recover-sharadar --recover-pm --probe-schwab
    python scripts/report_data_coverage.py --recover-integrity --no-report
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import os
import pickle
import re
import shutil
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

import numpy as np
import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SKILL_DIR.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

LOG = logging.getLogger("report_data_coverage")

OUT_DIR = SKILL_DIR / "validation_artifacts" / "omega2"
RECOVERY_DIR = OUT_DIR / "recovered"
INTEGRITY_INPUT_DIR = OUT_DIR / "data_integrity_inputs"
FROZEN_UNIVERSE_PATH = SKILL_DIR / "experiments" / "pm_ab_frozen_universe_2024-01-01.json"
INTEGRITY_WINDOW_DAYS = 420
MEGA_CAP_TECH = ("AAPL", "MSFT", "GOOGL", "AMZN", "META", "NVDA", "TSLA")

RESEARCH_START = "2015-01-01"
FULL_START = "2000-01-03"
MIDCAP_HISTORY_START = "2012-04-02"
WARMUP_SESSIONS = 252
FULL_COVER = 0.98
ERAS = (
    ("late_bull", "2015-01-01", "2017-12-31"),
    ("volatility_chop", "2018-01-01", "2019-12-31"),
    ("crash_recovery", "2020-01-01", "2021-12-31"),
    ("bear_rates", "2022-01-01", "2023-12-31"),
    ("recent_current", "2024-01-01", "2099-12-31"),
)
EPOCH = np.datetime64("1970-01-01", "D")

CORPORATE_ACTIONS = (
    "split",
    "adrratiosplit",
    "delisted",
    "listed",
    "tickerchangefrom",
    "tickerchangeto",
    "namechangefrom",
    "namechangeto",
    "acquisitionby",
    "acquisitionof",
    "acquisitioncash",
    "acquisitionstock",
    "acquisitionelectcash",
    "acquisitionelectstock",
    "mergerfrom",
    "mergerto",
    "spinoff",
    "spunofffrom",
    "spinoffdividend",
    "bankruptcyliquidation",
    "regulatorydelisting",
    "voluntarydelisting",
    "relation",
    "exchangefrom",
    "exchangeto",
    "spacmerger",
)
FAILURE_ACTIONS = ("bankruptcyliquidation", "regulatorydelisting")
ACQUISITION_ACTIONS = ("acquisitionby", "mergerto")
FUNDAMENTAL_FIELDS = (
    "ticker,dimension,date,calendardate,reportperiod,fiscalperiod,lastupdated,eps,epsdil,revenueusd,"
    "netinc,assets,equityusd,sharesbas,marketcap,gp,ncfo"
)
NAME_STOP = {
    "INC", "CORP", "CORPORATION", "CO", "COMPANY", "LTD", "LIMITED", "PLC", "HOLDINGS", "HOLDING", "GROUP",
    "THE", "CL", "CLASS", "A", "B", "C", "NEW", "LLC", "LP", "NV", "SA", "AG", "COM", "COMMON", "STOCK",
}  # fmt: skip


# ---------------------------------------------------------------- helpers


def day_num(value: str | date | datetime) -> int:
    return int((np.datetime64(str(value)[:10], "D") - EPOCH).astype(int))


def day_str(value: int | None) -> str | None:
    if value is None:
        return None
    return str(EPOCH + np.timedelta64(int(value), "D"))


def pct(n: float, d: float) -> float:
    return round(100.0 * float(n) / float(d), 2) if d else 0.0


def base_code(code: str) -> str:
    """Strip an EODHD ``_old``/``_old2`` suffix and normalise share-class punctuation."""
    text = str(code or "").strip().upper()
    text = re.sub(r"_OLD\d*$", "", text)
    return text.replace(".", "-").replace("/", "-")


def norm_name(text: Any) -> str:
    raw = re.sub(r"[^A-Z0-9 ]", " ", str(text or "").upper().replace("&", " AND "))
    return " ".join(tok for tok in raw.split() if tok not in NAME_STOP)


def names_agree(a: Any, b: Any) -> bool:
    left, right = norm_name(a).split(), norm_name(b).split()
    if not left or not right:
        return False
    return left[0] == right[0] or len(set(left) & set(right)) >= 2


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return [{k: (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(handle)]


def read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    os.replace(tmp, path)


def backup_existing(path: Path) -> str | None:
    """Copy an existing file or directory aside before it is replaced."""
    if not path.exists():
        return None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = path.with_name(f"{path.name}.bak-{stamp}")
    if path.is_dir():
        shutil.copytree(path, target)
    else:
        shutil.copy2(path, target)
    return str(target)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def mark_readonly(root: Path) -> None:
    """Best-effort freeze so a preserved bundle is not rewritten in place."""
    paths = [root, *root.rglob("*")] if root.is_dir() else [root]
    for path in paths:
        try:
            path.chmod(path.stat().st_mode & ~0o222)
        except OSError as exc:
            LOG.warning("Could not mark %s read-only: %s", path, exc)


def freeze_integrity_bundle(src: Path, dest: Path) -> str | None:
    """Copy the current integrity bundle to ``dest`` and leave that copy unchanged."""
    if not src.exists():
        return None
    if dest.exists():
        return str(dest)
    shutil.copytree(src, dest)
    mark_readonly(dest)
    return str(dest)


def latest_completed_session_day(now: datetime | None = None) -> date:
    from core.providers.market_provider import last_completed_session

    stamp = now or datetime.now(timezone.utc)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return last_completed_session(stamp)


def history_end_bound(end_day: date) -> datetime:
    """Inclusive UTC end of ``end_day``. Midnight would drop that session's daily bar."""
    return datetime(end_day.year, end_day.month, end_day.day, 23, 59, 59, tzinfo=timezone.utc)


def frozen_integrity_dir(end_date: str) -> Path:
    stamp = str(end_date or "unknown").replace("-", "")
    return OUT_DIR / f"data_integrity_inputs_frozen_{stamp}"


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


# ---------------------------------------------------------------- membership


@dataclass
class Spell:
    code: str
    start: int | None
    end: int | None
    index: str = "sp500"
    name: str = ""
    delisted: bool | None = None
    excluded: bool = False

    @property
    def key(self) -> str:
        return self.code.upper()


def load_spells(path: Path, *, excluded: bool = False) -> tuple[list[Spell], list[str]]:
    spells: list[Spell] = []
    invalid: list[str] = []
    for row in read_csv_rows(path):
        code = row.get("ticker") or row.get("code") or ""
        if not code:
            continue
        try:
            start = day_num(row["start_date"]) if row.get("start_date") else None
            end = day_num(row["end_date"]) if row.get("end_date") else None
        except ValueError:
            invalid.append(f"bad_date:{code}")
            continue
        if start is not None and end is not None and end < start:
            invalid.append(f"end_before_start:{code}")
            continue
        flag = row.get("is_delisted_flag")
        spells.append(
            Spell(
                code=code,
                start=start,
                end=end,
                index=(row.get("index") or "sp500").lower(),
                name=row.get("name", ""),
                delisted=None if flag is None else flag.lower() == "true",
                excluded=excluded,
            )
        )
    return spells, invalid


def spell_window(spell: Spell, lo: int, hi: int) -> tuple[int, int] | None:
    """Clip a spell to ``[lo, hi]``. A blank start begins at the index history floor."""
    start = spell.start
    if start is None:
        start = day_num(MIDCAP_HISTORY_START) if spell.index in {"sp400", "sp600"} else lo
    end = hi if spell.end is None else spell.end
    a, b = max(start, lo), min(end, hi)
    return (a, b) if a <= b else None


# ---------------------------------------------------------------- bars


@dataclass
class Bars:
    days: np.ndarray
    close: np.ndarray

    @property
    def first(self) -> int:
        return int(self.days[0])

    @property
    def last(self) -> int:
        return int(self.days[-1])


def read_bars(path: Path) -> Bars | None:
    import pyarrow.parquet as pq

    try:
        schema = pq.read_schema(path).names
        date_col = "Date" if "Date" in schema else "date"
        close_col = "adjusted_close" if "adjusted_close" in schema else "close"
        table = pq.read_table(path, columns=[date_col, close_col])
    except Exception as exc:
        LOG.warning("Unreadable bars %s: %s", path, exc)
        return None
    if table.num_rows == 0:
        return None
    raw = table.column(date_col).to_pandas()
    days = pd.to_datetime(raw).to_numpy().astype("datetime64[D]").astype(np.int32)
    close = pd.to_numeric(table.column(close_col).to_pandas(), errors="coerce").to_numpy(dtype=np.float64)
    keep = np.isfinite(close) & (close > 0)
    days, close = days[keep], close[keep]
    if days.size == 0:
        return None
    order = np.argsort(days, kind="stable")
    days, close = days[order], close[order]
    uniq = np.concatenate([days[1:] != days[:-1], [True]])
    return Bars(days[uniq], close[uniq])


class BarStore:
    def __init__(self, name: str, root: Path) -> None:
        self.name = name
        self.root = root
        self.files: dict[str, Path] = {}
        if root.is_dir():
            for entry in os.scandir(root):
                if entry.name.endswith(".parquet"):
                    self.files[entry.name[: -len(".parquet")].upper()] = Path(entry.path)
        self.cache: dict[str, Bars | None] = {}

    def __contains__(self, code: str) -> bool:
        return code.upper() in self.files

    def get(self, code: str) -> Bars | None:
        key = code.upper()
        if key not in self.files:
            return None
        if key not in self.cache:
            self.cache[key] = read_bars(self.files[key])
        return self.cache[key]

    def preload(self, codes: Iterable[str], workers: int = 16) -> None:
        todo = sorted({c.upper() for c in codes if c.upper() in self.files and c.upper() not in self.cache})
        if not todo:
            return
        with ThreadPoolExecutor(workers) as pool:
            for key, bars in zip(todo, pool.map(lambda k: read_bars(self.files[k]), todo)):
                self.cache[key] = bars


def covered_mask(calendar: np.ndarray, bars: Bars | None) -> np.ndarray:
    if bars is None:
        return np.zeros(calendar.size, dtype=bool)
    pos = np.searchsorted(bars.days, calendar)
    pos_c = np.minimum(pos, bars.days.size - 1)
    return bars.days[pos_c] == calendar


def classify_coverage(bars_present: bool, covered: int, total: int) -> str:
    if not bars_present:
        return "missing_file"
    if total <= 0:
        return "outside_window"
    if covered <= 0:
        return "no_overlap"
    if covered / total >= FULL_COVER:
        return "full"
    return "partial"


def warmup_bars(bars: Bars | None, start: int) -> int:
    if bars is None:
        return 0
    return int(np.searchsorted(bars.days, start))


def trailing_return(bars: Bars | None, end: int, sessions: int = 252) -> float | None:
    """Return over the ``sessions`` bars ending on or before ``end``."""
    if bars is None:
        return None
    idx = int(np.searchsorted(bars.days, end, side="right")) - 1
    if idx < sessions or end - int(bars.days[idx]) > 10:
        return None
    return float(bars.close[idx] / bars.close[idx - sessions] - 1.0)


def return_agreement(a: Bars | None, b: Bars | None, lo: int, hi: int) -> float | None:
    """Share of shared sessions whose daily returns agree within 1 point; low values suggest different securities."""
    if a is None or b is None:
        return None
    common, ia, ib = np.intersect1d(a.days, b.days, return_indices=True)
    keep = (common >= lo) & (common <= hi)
    if keep.sum() < 30:
        return None
    ra, rb = np.diff(np.log(a.close[ia[keep]])), np.diff(np.log(b.close[ib[keep]]))
    return float(np.mean(np.abs(ra - rb) <= 0.01))


def build_calendar(stores: dict[str, BarStore]) -> tuple[np.ndarray, np.ndarray]:
    """Trading calendar and a chained SPY close from the longest local SPY series."""
    series: list[Bars] = []
    for name in ("price_cache", "compact_eod_extra", "us_all_compact"):
        store = stores.get(name)
        bars = store.get("SPY") if store else None
        if bars is not None:
            series.append(bars)
    if not series:
        raise SystemExit("No local SPY series available to build a trading calendar")
    days, close = series[0].days.copy(), series[0].close.copy()
    for other in series[1:]:
        common = np.intersect1d(days, other.days)
        if common.size == 0:
            continue
        anchor = common[-1]
        scale = close[np.searchsorted(days, anchor)] / other.close[np.searchsorted(other.days, anchor)]
        tail = other.days > days[-1]
        days = np.concatenate([days, other.days[tail]])
        close = np.concatenate([close, other.close[tail] * scale])
    return days.astype(np.int32), close


def regime_labels(close: np.ndarray, window: int = 200) -> np.ndarray:
    sma = pd.Series(close).rolling(window, min_periods=window).mean().to_numpy()
    out = np.full(close.size, "unknown", dtype=object)
    known = np.isfinite(sma)
    out[known & (close > sma)] = "spy_above_200sma"
    out[known & (close <= sma)] = "spy_below_200sma"
    return out


# ---------------------------------------------------------------- local aliases


@dataclass
class AliasBook:
    """Local evidence that another file holds the same security."""

    renames: dict[str, str] = field(default_factory=dict)
    duplicates: dict[str, str] = field(default_factory=dict)
    old_variants: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))

    @classmethod
    def build(cls, stores: dict[str, BarStore], compact: Path, us_all: Path) -> AliasBook:
        book = cls()
        tm_path = compact / "ticker_map.parquet"
        if tm_path.exists():
            tm = pd.read_parquet(tm_path)
            for row in tm.itertuples():
                if str(row.match).startswith("manual_rename") and isinstance(row.eod_symbol, str):
                    book.renames[str(row.code).upper()] = row.eod_symbol.rsplit(".", 1)[0].upper()
        summary = (read_json(us_all / "build_summary.json", {}) or {}).get("summary") or {}
        for dropped, kept in summary.get("duplicates") or []:
            book.duplicates[str(dropped).upper()] = str(kept).upper()
        for store in stores.values():
            for key in store.files:
                if "_OLD" in key:
                    book.old_variants[base_code(key)].add(key)
        return book

    def candidates(self, code: str) -> list[tuple[str, str]]:
        key = code.upper()
        out: list[tuple[str, str]] = []
        norm = base_code(key)
        if "_OLD" in key:
            return out
        if norm != key:
            out.append((norm, "share_class_normalised"))
        for variant in sorted(self.old_variants.get(norm, ())):
            if variant != key:
                out.append((variant, "old_suffix_file"))
        if key in self.renames or norm in self.renames:
            out.append((self.renames.get(key) or self.renames[norm], "ticker_map_manual_rename"))
        if key in self.duplicates or norm in self.duplicates:
            out.append((self.duplicates.get(key) or self.duplicates[norm], "us_all_duplicate_listing"))
        return out


# ---------------------------------------------------------------- Sharadar identity


def plain_symbol(code: Any) -> str:
    return re.sub(r"(?<=[A-Z])\d+$", "", str(code or "").upper().replace(".", "-"))


class SharadarIndex:
    """Resolve a historical membership ticker to one Sharadar security using dated ticker changes."""

    def __init__(self, tickers: pd.DataFrame, actions: pd.DataFrame | None = None) -> None:
        self.rows: dict[str, dict[str, Any]] = {}
        self.by_symbol: dict[str, list[tuple[str, str, int, int]]] = defaultdict(list)
        for rec in tickers.to_dict("records"):
            ticker = str(rec.get("ticker") or "").upper()
            if not ticker or not rec.get("firstpricedate") or not rec.get("lastpricedate"):
                continue
            if "Preferred" in str(rec.get("category") or ""):
                continue
            rec["first"] = day_num(rec["firstpricedate"])
            rec["last"] = day_num(rec["lastpricedate"])
            self.rows[ticker] = rec
        changes: dict[str, list[tuple[int, str]]] = defaultdict(list)
        if actions is not None and not actions.empty:
            moved = actions[actions["action"] == "tickerchangefrom"]
            for ticker, old, when in zip(moved["ticker"], moved["contraticker"], moved["date"]):
                t = str(ticker).upper()
                if t in self.rows and isinstance(old, str) and old not in ("", "N/A"):
                    changes[t].append((day_num(when), plain_symbol(old)))
        for ticker, rec in self.rows.items():
            sym = plain_symbol(ticker)
            how = "exact" if sym == ticker.replace(".", "-") else "reuse_suffix"
            since = rec["first"]
            for when, old in sorted(changes.get(ticker, [])):
                self.by_symbol[old].append((ticker, "ticker_change", since, when))
                since = when
            self.by_symbol[sym].append((ticker, how, since, rec["last"]))
            if since > rec["first"]:
                self.by_symbol[sym].append((ticker, "retroactive_current_ticker", rec["first"], rec["last"]))
            for related in str(rec.get("relatedtickers") or "").split():
                self.by_symbol[plain_symbol(related)].append((ticker, "related_ticker", rec["first"], rec["last"]))

    def resolve(self, spell: Spell, lo: int, hi: int) -> dict[str, Any]:
        window = spell_window(spell, lo, hi)
        if window is None:
            return {"status": "outside_window"}
        a, b = window
        span = max(1, b - a + 1)
        name = "" if spell.excluded else spell.name
        tiers: dict[int, dict[str, tuple[float, str, str]]] = defaultdict(dict)
        for ticker, how, s0, s1 in self.by_symbol.get(base_code(spell.code), []):
            rec = self.rows[ticker]
            price_share = (min(b, rec["last"]) - max(a, rec["first"]) + 1) / span
            if price_share < 0.5 and not (spell.end is None and rec["last"] >= hi - 10):
                continue
            sym_overlap = min(b, s1, rec["last"]) - max(a, s0, rec["first"]) + 1
            if sym_overlap <= 0:
                continue
            sym_share = sym_overlap / span
            if how == "related_ticker":
                if not name or not names_agree(name, rec.get("name")):
                    continue
                tier = 2
            elif how == "retroactive_current_ticker":
                tier = 1
            else:
                if sym_share < 0.5:
                    continue
                tier = 0
            prior = tiers[tier].get(ticker)
            if prior is None or sym_share > prior[0]:
                tiers[tier][ticker] = (sym_share, ticker, how)
        if not tiers:
            return {"status": "unresolved"}
        pool = list(tiers[min(tiers)].values())
        if "_OLD" in spell.key and len(pool) > 1:
            gone = [s for s in pool if self.rows[s[1]].get("isdelisted") == "Y"]
            pool = gone or pool
        if len(pool) > 1 and name:
            named = [s for s in pool if names_agree(name, self.rows[s[1]].get("name"))]
            pool = named or pool
        if len(pool) > 1:
            return {"status": "ambiguous", "candidates": sorted(s[1] for s in pool)}
        share, ticker, how = pool[0]
        rec = self.rows[ticker]
        return {
            "status": "resolved",
            "ticker": ticker,
            "permaticker": str(rec.get("permaticker") or ""),
            "how": how,
            "overlap_share": round(share, 3),
            "name": rec.get("name"),
            "isdelisted": rec.get("isdelisted") == "Y",
            "firstpricedate": rec.get("firstpricedate"),
            "lastpricedate": rec.get("lastpricedate"),
        }


def match_sp500_events(spells: list[Spell], events: pd.DataFrame, tolerance: int = 5) -> dict[int, dict[str, Any]]:
    """Pair ended S&P 500 spells with Sharadar removal events on nearly the same date."""
    out: dict[int, dict[str, Any]] = {}
    if events is None or events.empty:
        return out
    removed = events[events["action"] == "removed"].to_dict("records")
    by_day: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for rec in removed:
        by_day[day_num(rec["date"])].append(rec)
    ended = [(i, s) for i, s in enumerate(spells) if s.end is not None and s.index == "sp500"]
    used: set[tuple[str, str]] = set()
    for i, spell in ended:
        near = [r for d in range(spell.end - tolerance, spell.end + tolerance + 1) for r in by_day.get(d, [])]
        hits = [
            r for r in near if re.sub(r"\d+$", "", str(r["ticker"]).upper()).replace(".", "-") == base_code(spell.code)
        ]
        if len(hits) == 1:
            out[i] = hits[0]
            used.add((hits[0]["date"], hits[0]["ticker"]))
    for i, spell in ended:
        if i in out:
            continue
        near = [
            r
            for d in range(spell.end - 1, spell.end + 2)
            for r in by_day.get(d, [])
            if (r["date"], r["ticker"]) not in used
        ]
        rivals = [j for j, s in ended if j not in out and abs(s.end - spell.end) <= 1]
        if len(near) == 1 and len(rivals) == 1:
            out[i] = near[0]
            used.add((near[0]["date"], near[0]["ticker"]))
    return out


def resolve_spells(
    spells: list[Spell], index: SharadarIndex, events: pd.DataFrame | None, lo: int, hi: int
) -> list[dict[str, Any]]:
    paired = match_sp500_events(spells, events) if events is not None else {}
    out = []
    for i, spell in enumerate(spells):
        res = index.resolve(spell, lo, hi)
        event = paired.get(i) if spell.index == "sp500" else None
        if event is not None:
            ticker = str(event["ticker"]).upper()
            rec = index.rows.get(ticker)
            if rec is not None:
                res = {
                    "status": "resolved",
                    "ticker": ticker,
                    "permaticker": str(rec.get("permaticker") or ""),
                    "how": "sp500_removal_event",
                    "name": rec.get("name"),
                    "isdelisted": rec.get("isdelisted") == "Y",
                    "firstpricedate": rec.get("firstpricedate"),
                    "lastpricedate": rec.get("lastpricedate"),
                    "removal_note": event.get("note"),
                }
        out.append(res)
    return out


def outcome_class(ticker: str, isdelisted: bool, actions_by_ticker: dict[str, set[str]]) -> str:
    acts = actions_by_ticker.get(ticker, set())
    if not isdelisted:
        return "still_listed"
    if acts & set(FAILURE_ACTIONS):
        return "bankruptcy_or_regulatory_delisting"
    if acts & set(ACQUISITION_ACTIONS):
        return "acquired_or_merged"
    if isdelisted:
        return "delisted_other_or_before_action_window"
    return "still_listed"


# ---------------------------------------------------------------- recovery: Sharadar


class Deadline:
    def __init__(self, seconds: float) -> None:
        self.end = time.monotonic() + seconds

    def expired(self) -> bool:
        return time.monotonic() >= self.end


class SharadarClient:
    def __init__(self, skill_dir: Path, deadline: Deadline) -> None:
        import requests

        from config import get_sharadar_api_base, get_sharadar_api_key

        key = get_sharadar_api_key(skill_dir)
        if not key:
            raise RuntimeError("missing_sharadar_api_key")
        self.base = get_sharadar_api_base(skill_dir).rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({"x-api-key": key, "Accept": "application/json"})
        self.deadline = deadline
        self.calls = 0
        self.errors: Counter[str] = Counter()

    def page(self, table: str, params: dict[str, Any], max_pages: int = 60) -> list[dict[str, Any]] | None:
        from sharadar_data import parse_table_rows

        rows: list[dict[str, Any]] = []
        limit = 10000
        for n in range(max_pages):
            if self.deadline.expired():
                self.errors["deadline"] += 1
                return None
            query = {**params, "limit": limit, "skip": n * limit, "format": "json"}
            body = None
            for attempt in range(4):
                self.calls += 1
                try:
                    resp = self.session.get(f"{self.base}/data/{table}", params=query, timeout=60)
                except Exception as exc:
                    status = type(exc).__name__
                    time.sleep(1 + attempt)
                    continue
                status = str(resp.status_code)
                if resp.status_code == 200:
                    body = resp.json()
                    break
                if resp.status_code in (401, 403):
                    self.errors[f"http_{status}"] += 1
                    raise RuntimeError(f"sharadar_http_{status}")
                if resp.status_code == 429 or resp.status_code >= 500:
                    time.sleep(2 * (attempt + 1))
                    continue
                break
            if body is None:
                self.errors[f"{table}:{status}"] += 1
                return None
            batch = parse_table_rows(body)
            rows.extend(batch)
            if len(batch) < limit:
                return rows
        self.errors[f"{table}:max_pages"] += 1
        return None


def ticker_batches(tickers: list[str], max_chars: int = 190, max_count: int = 30) -> list[list[str]]:
    """Group tickers within Sharadar's per-request limits (30 tickers, 200 characters)."""
    batches: list[list[str]] = []
    current: list[str] = []
    size = 0
    for ticker in tickers:
        if current and (size + len(ticker) + 1 > max_chars or len(current) >= max_count):
            batches.append(current)
            current, size = [], 0
        current.append(ticker)
        size += len(ticker) + 1
    if current:
        batches.append(current)
    return batches


def _frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    for col in frame.columns:
        if frame[col].dtype == object:
            sample = frame[col].dropna()
            if not sample.empty and not all(isinstance(v, str) for v in sample.head(50)):
                frame[col] = frame[col].map(
                    lambda v: None if v is None or (isinstance(v, float) and np.isnan(v)) else str(v)
                )
    return frame


def sharadar_bars_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    frame["date"] = pd.to_datetime(frame["date"])
    for col in ("open", "high", "low", "close", "volume", "closeadj", "closeunadj"):
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame = frame.rename(columns={"closeadj": "adjusted_close", "closeunadj": "close_unadjusted"})
    cols = ["open", "high", "low", "close", "volume", "adjusted_close", "close_unadjusted"]
    return frame.drop_duplicates("date").set_index("date").sort_index()[cols].rename_axis("Date")


def recover_sharadar(layout: Layout, budget_s: float, out: Path) -> dict[str, Any]:
    deadline = Deadline(budget_s)
    client = SharadarClient(SKILL_DIR, deadline)
    backup = backup_existing(out)
    out.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    manifest: dict[str, Any] = {
        "source": "sharadar_direct_api",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "backup_of_previous": backup,
        "price_basis": "open/high/low/close split-adjusted; adjusted_close total-return; close_unadjusted raw",
        "license": "Sharadar subscription data; keep out of version control and do not redistribute",
        "tables": {},
    }
    probe = client.page("stocks", {"ticker": "AAPL", "from": "1990-01-01", "to": today, "sort": "date.asc"})
    if not probe:
        raise RuntimeError("sharadar_probe_failed")
    floor = min(r["date"] for r in probe)
    manifest["history_floor"] = floor
    window = {"from": floor, "to": today}

    def save(name: str, rows: list[dict[str, Any]] | None) -> pd.DataFrame:
        if rows is None:
            manifest["tables"][name] = {"status": "failed"}
            return pd.DataFrame()
        frame = _frame(rows)
        frame.to_parquet(out / f"{name}.parquet", index=False)
        manifest["tables"][name] = {"status": "ok", "rows": len(frame)}
        LOG.info("Sharadar %s rows=%s", name, len(frame))
        return frame

    save("tickers", client.page("tickers", {"table": "stocks"}))
    save("sp500", client.page("sp500", {**window, "action": "added,removed,current"}))
    hist_day = (pd.Timestamp(floor) + pd.offsets.QuarterEnd(0)).date().isoformat()
    save("sp500_first_snapshot", client.page("sp500", {"from": hist_day, "to": hist_day, "action": "historical"}))
    action_rows: list[dict[str, Any]] = []
    failed_years = []
    for year in range(int(floor[:4]), date.today().year + 1):
        got = client.page(
            "actions",
            {"from": max(floor, f"{year}-01-01"), "to": f"{year}-12-31", "action": ",".join(CORPORATE_ACTIONS)},
        )
        if got is None:
            failed_years.append(year)
        else:
            action_rows.extend(got)
    save("actions", action_rows)
    manifest["tables"]["actions"]["failed_years"] = failed_years
    manifest["tables"]["actions"]["excluded_types"] = ["dividend"]

    manifest["tables"]["us_all_tail"] = recover_us_all_tail(client, layout, out, today)
    return fill_sharadar_securities(client, layout, out, manifest)


def fill_sharadar_securities(
    client: SharadarClient, layout: Layout, out: Path, manifest: dict[str, Any]
) -> dict[str, Any]:
    """Fetch fundamentals and missing price files for every security resolved from membership spells."""
    floor, today = manifest["history_floor"], date.today().isoformat()
    window = {"from": floor, "to": today}
    index = SharadarIndex(pd.read_parquet(out / "tickers.parquet"), pd.read_parquet(out / "actions.parquet"))
    sp500 = pd.read_parquet(out / "sp500.parquet")
    lo, hi = day_num(floor), day_num(today)
    mapped: dict[str, int] = {}
    for spells in load_universes(layout).values():
        for spell, res in zip(spells, resolve_spells(spells, index, sp500, lo, hi)):
            if res.get("status") != "resolved":
                continue
            t = res["ticker"]
            priority = 0 if (spell.excluded or spell.end is not None) else 1
            mapped[t] = min(priority, mapped.get(t, 9))
    manifest["mapped_securities"] = len(mapped)

    fund_rows: list[dict[str, Any]] = []
    failed = 0
    with ThreadPoolExecutor(6) as pool:
        for got in pool.map(
            lambda b: client.page(
                "fundamentals", {**window, "ticker": ",".join(b), "dimension": "ARQ", "fields": FUNDAMENTAL_FIELDS}
            ),
            ticker_batches(sorted(mapped)),
        ):
            if got is None:
                failed += 1
            fund_rows.extend(got or [])
    fund = _frame(fund_rows)
    fund.to_parquet(out / "fundamentals_arq.parquet", index=False)
    manifest["tables"]["fundamentals_arq"] = {
        "status": "partial" if failed else "ok",
        "rows": len(fund),
        "failed_batches": failed,
    }
    LOG.info("Sharadar fundamentals_arq rows=%s", len(fund))

    price_dir = out / "prices"
    price_dir.mkdir(exist_ok=True)
    ended = sorted(t for t, p in mapped.items() if p == 0)
    if not (price_dir / "SPY.parquet").exists():
        spy = client.page("funds", {**window, "ticker": "SPY"})
        if spy:
            sharadar_bars_frame(spy).to_parquet(price_dir / "SPY.parquet")
    todo = [t for t in ended if not (price_dir / f"{t}.parquet").exists()]

    def fetch_prices(batch: list[str]) -> int:
        got = client.page("stocks", {**window, "ticker": ",".join(batch)})
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in got or []:
            grouped[str(row["ticker"]).upper()].append(row)
        for ticker, rows in grouped.items():
            sharadar_bars_frame(rows).to_parquet(price_dir / f"{ticker}.parquet")
        return len(grouped)

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(fetch_prices, [todo[i : i + 3] for i in range(0, len(todo), 3)]))
    written = sum(1 for t in ended if (price_dir / f"{t}.parquet").exists())
    manifest["tables"]["prices"] = {
        "status": "ok" if written == len(ended) else "partial",
        "requested": len(ended),
        "written": written,
        "scope": "every resolved security with an ended or excluded membership spell inside the Sharadar window",
    }
    manifest["api_calls"] = int(manifest.get("api_calls") or 0) + client.calls
    manifest["errors"] = dict(client.errors)
    manifest["deadline_hit"] = client.deadline.expired()
    write_json(out / "manifest.json", manifest)
    return manifest


def recover_us_all_tail(client: SharadarClient, layout: Layout, out: Path, today: str) -> dict[str, Any]:
    """Fetch whole-market sessions after the us_all end and keep codes whose overlap close agrees."""
    summary = read_json(layout.us_all / "build_summary.json", {}) or {}
    per = summary.get("per_code") or {}
    lasts = [v["last"] for v in per.values() if v and v.get("last")]
    if not lasts:
        return {"status": "no_us_all_summary"}
    anchor = max(lasts)
    live = [
        c
        for c, v in per.items()
        if v and v.get("last") == anchor and (layout.us_all / "compact" / f"{c}.parquet").exists()
    ]
    rows = client.page("stocks", {"from": anchor, "to": today})
    if not rows:
        return {"status": "failed", "anchor": anchor}
    frame = pd.DataFrame(rows)
    frame["ticker"] = frame["ticker"].str.upper()
    for col in ("open", "high", "low", "close", "volume", "closeadj", "closeunadj"):
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    anchor_close = frame[frame["date"] == anchor].set_index("ticker")["close"].to_dict()

    def check(code: str) -> tuple[str, str, float] | None:
        sym = code.upper().replace("-", ".")
        ref = anchor_close.get(sym)
        if ref is None or not ref:
            return None
        path = layout.us_all / "compact" / f"{code}.parquet"
        try:
            stored = float(pd.read_parquet(path, columns=["close"])["close"].iloc[-1])
        except Exception:
            return None
        return code, sym, stored / ref

    with ThreadPoolExecutor(16) as pool:
        checked = [c for c in pool.map(check, live) if c is not None]
    accepted = {sym: code for code, sym, ratio in checked if abs(ratio - 1.0) <= 0.02}
    tail = frame[(frame["date"] > anchor) & frame["ticker"].isin(accepted)].copy()
    tail.insert(0, "code", tail["ticker"].map(accepted))
    tail.to_parquet(out / "us_all_tail.parquet", index=False)
    return {
        "status": "ok",
        "anchor": anchor,
        "us_all_codes_live_at_anchor": len(live),
        "matched_symbol": len(checked),
        "accepted_overlap_within_2pct": len(accepted),
        "rejected_overlap_mismatch": len(checked) - len(accepted),
        "sessions": sorted(tail["date"].unique().tolist()),
        "rows": len(tail),
    }


# ---------------------------------------------------------------- recovery: Polymarket


def _parse_ts(value: Any) -> datetime | None:
    if not value:
        return None
    text = str(value).strip().replace(" ", "T").replace("Z", "+00:00")
    if re.search(r"[+-]\d\d$", text):
        text += ":00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _json_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    try:
        parsed = json.loads(value or "[]")
    except (TypeError, ValueError):
        return []
    return parsed if isinstance(parsed, list) else []


def pm_event_matches(event: dict[str, Any], ticker: str) -> bool:
    """Require the ticker in parentheses in the title and a finance/equities tag."""
    title = str(event.get("title") or "")
    if f"({ticker})" not in title:
        return False
    tags = {str(t.get("slug") or "").lower() for t in event.get("tags") or [] if isinstance(t, dict)}
    return bool(tags & {"equities", "stocks", "finance", "earnings"})


def pm_market_span(market: dict[str, Any]) -> tuple[datetime, datetime] | None:
    begin = _parse_ts(market.get("startDate") or market.get("createdAt"))
    ends = [d for d in (_parse_ts(market.get("endDate")), _parse_ts(market.get("closedTime"))) if d is not None]
    if begin is None or not ends or min(ends) <= begin:
        return None
    return begin, min(ends)


def pick_pm_market(event: dict[str, Any]) -> dict[str, Any] | None:
    """Choose the longest-lived market of an event; end-of-life volume is not used."""
    markets = [
        m
        for m in event.get("markets") or []
        if isinstance(m, dict) and _json_list(m.get("clobTokenIds")) and pm_market_span(m) is not None
    ]
    if not markets:
        return None

    def rank(m: dict[str, Any]) -> tuple[float, int]:
        a, b = pm_market_span(m)
        return (-(b - a).total_seconds(), int(m.get("id") or 0))

    return min(markets, key=rank)


def select_pm_markets(
    events: list[dict[str, Any]],
    start: datetime,
    end: datetime,
    cap: int,
    covered: set[date] | None = None,
    skip: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Greedy time cover over market lifetimes: earnings first, then long-lived markets."""
    scored = []
    for event in events:
        market = pick_pm_market(event)
        if market is None or str(market.get("id")) in (skip or set()):
            continue
        a, b = pm_market_span(market)
        if b <= start or a >= end:
            continue
        tags = {str(t.get("slug") or "").lower() for t in event.get("tags") or [] if isinstance(t, dict)}
        life = (min(b, end) - max(a, start)).total_seconds()
        scored.append((0 if "earnings" in tags else 1, -life, str(market.get("id")), market, a, b))
    scored.sort(key=lambda s: s[:3])
    chosen: list[dict[str, Any]] = []
    seen = set(covered or ())
    for _p, _l, _i, market, a, b in scored:
        lo, hi = max(a, start).date(), min(b, end).date()
        span = {lo + timedelta(days=k) for k in range((hi - lo).days)}
        if not span or span <= seen:
            continue
        seen |= span
        chosen.append(market)
        if len(chosen) >= cap:
            break
    return chosen


def pm_snapshots(ticker: str, market: dict[str, Any], history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Turn price-history buckets into point-in-time snapshots stamped at bucket close."""
    ends = [d for d in (_parse_ts(market.get("endDate")), _parse_ts(market.get("closedTime"))) if d is not None]
    if not ends:
        return []
    resolution = min(ends)
    outcomes = _json_list(market.get("outcomes"))
    out = []
    for point in history:
        try:
            ts = int(point["timestamp"])
            price = float(point["price"])
            width = int(point.get("resolution_seconds") or 0)
        except (KeyError, TypeError, ValueError):
            continue
        if width <= 0 or not 0.0 <= price <= 1.0:
            continue
        observed = datetime.fromtimestamp(ts + width, tz=timezone.utc)
        if observed >= resolution:
            continue
        stamp = observed.isoformat()
        out.append(
            {
                "ticker": ticker,
                "event_id": f"polymarket_{market.get('id')}",
                "event_name": str(market.get("question") or ""),
                "implied_probability": price,
                "updated_ts": stamp,
                "snapshot_ts": stamp,
                "resolution_ts": resolution.isoformat(),
                "liquidity": None,
                "spread": None,
                "volume": None,
                "provider": "polymarket",
                "match_confidence": 0.9,
                "outcome": str(outcomes[0]) if outcomes else None,
            }
        )
    return out


def recover_schwab_history(
    tickers: list[str],
    start_day: date,
    end_day: date,
    out: Path,
) -> dict[str, Any]:
    """Fetch Schwab daily bars for the frozen universe. No yfinance fallback, no synthetic rows."""
    os.environ["SCHWAB_AUTO_REFRESH"] = "0"
    os.environ["SCHWAB_ONLY_DATA"] = "true"
    from market_data import get_daily_history_with_meta
    from schwab_auth import DualSchwabAuth
    from scripts.refresh_backtest_bars import TokenReloader

    auth = DualSchwabAuth(skill_dir=SKILL_DIR, auto_refresh=False)
    TokenReloader(auth).reload()
    out.mkdir(parents=True, exist_ok=True)
    per_ticker: dict[str, Any] = {}
    missing: list[str] = []
    for ticker in tickers:
        frame, meta = get_daily_history_with_meta(
            ticker=ticker,
            days=5000,
            auth=auth,
            skill_dir=SKILL_DIR,
            start_date=start_day.isoformat(),
            end_date=history_end_bound(end_day),
            extended_history=True,
        )
        provider = str(meta.get("provider") or "unknown")
        rows = 0
        first = last = None
        path = out / f"{ticker}.parquet"
        if frame is not None and not frame.empty and provider == "schwab":
            window = frame.loc[(frame.index >= start_day.isoformat()) & (frame.index <= end_day.isoformat())]
            if window is not None and not window.empty:
                window.to_parquet(path)
                rows = int(len(window))
                first = str(window.index[0])[:10]
                last = str(window.index[-1])[:10]
        if rows <= 0 or last is None or last < end_day.isoformat():
            missing.append(ticker)
        per_ticker[ticker] = {
            "provider": provider,
            "fallback_reason": meta.get("fallback_reason"),
            "rows": rows,
            "first": first,
            "last": last,
            "sha256": file_sha256(path) if path.exists() else None,
        }
        time.sleep(0.35)
    summary = {
        "source": "schwab_pricehistory",
        "start_date": start_day.isoformat(),
        "end_date": end_day.isoformat(),
        "tickers": tickers,
        "covered": sum(1 for row in per_ticker.values() if row["rows"] > 0),
        "missing_or_short": missing,
        "per_ticker": per_ticker,
    }
    digest = hashlib.sha256()
    for ticker in tickers:
        path = out / f"{ticker}.parquet"
        digest.update(ticker.encode("utf-8"))
        if path.exists():
            digest.update(path.read_bytes())
    summary["sha256"] = digest.hexdigest()
    write_json(out / "summary.json", summary)
    return summary


def recover_pm(budget_s: float, out: Path, end_day: date) -> dict[str, Any]:
    import requests

    deadline = Deadline(budget_s)
    source_universe = FROZEN_UNIVERSE_PATH
    universe = read_json(source_universe)
    if not isinstance(universe, dict) or not universe.get("tickers"):
        raise RuntimeError("frozen_universe_missing")
    tickers = [str(t).upper() for t in universe["tickers"]]
    start_day = end_day - timedelta(days=INTEGRITY_WINDOW_DAYS)
    start = datetime(start_day.year, start_day.month, start_day.day, tzinfo=timezone.utc)
    end = datetime(end_day.year, end_day.month, end_day.day, tzinfo=timezone.utc) + timedelta(days=1)
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0 (research data coverage)"})
    errors: Counter[str] = Counter()

    def get(url: str, **params: Any) -> Any:
        for attempt in range(3):
            if deadline.expired():
                errors["deadline"] += 1
                return None
            try:
                resp = session.get(url, params=params, timeout=30)
            except Exception as exc:
                errors[type(exc).__name__] += 1
                time.sleep(1 + attempt)
                continue
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code == 429 or resp.status_code >= 500:
                time.sleep(2 * (attempt + 1))
                continue
            errors[f"http_{resp.status_code}"] += 1
            return None
        errors["retries_exhausted"] += 1
        return None

    def events_for(ticker: str) -> list[dict[str, Any]]:
        found: dict[str, dict[str, Any]] = {}
        for closed in ("true", "false"):
            for offset in range(0, 2000, 100):
                page = get(
                    "https://gamma-api.polymarket.com/events",
                    tag_slug=ticker.lower(),
                    closed=closed,
                    limit=100,
                    offset=offset,
                )
                if not isinstance(page, list) or not page:
                    break
                for event in page:
                    if pm_event_matches(event, ticker):
                        found[str(event.get("id"))] = event
                if len(page) < 100:
                    break
        search = get(
            "https://gamma-api.polymarket.com/public-search", q=ticker, limit_per_type=50, keep_closed_markets=1
        )
        for event in (search.get("events") or []) if isinstance(search, dict) else []:
            if pm_event_matches(event, ticker):
                found.setdefault(str(event.get("id")), event)
        return list(found.values())

    with ThreadPoolExecutor(5) as pool:
        per_ticker = dict(zip(tickers, pool.map(events_for, tickers)))

    diag: dict[str, Any] = {
        t: {"events_found": len(per_ticker[t]), "markets_selected": 0, "snapshots": 0} for t in tickers
    }

    def history(job: tuple[str, dict[str, Any]]) -> list[dict[str, Any]]:
        ticker, market = job
        token = _json_list(market.get("clobTokenIds"))[0]
        body = get(
            "https://data-api.polymarket.com/v2/prices-history", token_id=token, interval="max", bucket_seconds=43200
        )
        if not isinstance(body, dict):
            return []
        return pm_snapshots(ticker, market, body.get("data") or [])

    snapshots: list[dict[str, Any]] = []
    observed: dict[str, set[date]] = defaultdict(set)
    tried: dict[str, set[str]] = defaultdict(set)
    with ThreadPoolExecutor(8) as pool:
        for _round in range(3):
            jobs: list[tuple[str, dict[str, Any]]] = []
            for ticker in tickers:
                markets = select_pm_markets(per_ticker[ticker], start, end, 80, observed[ticker], tried[ticker])
                jobs.extend((ticker, m) for m in markets)
            if not jobs or deadline.expired():
                break
            for (ticker, market), rows in zip(jobs, pool.map(history, jobs)):
                tried[ticker].add(str(market.get("id")))
                diag[ticker]["markets_selected"] += 1
                diag[ticker]["snapshots"] += len(rows)
                snapshots.extend(rows)
                if rows:
                    first = _parse_ts(rows[0]["updated_ts"]).date()
                    last = _parse_ts(rows[0]["resolution_ts"]).date()
                    observed[ticker].update(first + timedelta(days=k) for k in range((last - first).days))
    if not snapshots:
        raise RuntimeError("no_polymarket_snapshots")
    snapshots.sort(key=lambda r: (r["ticker"], r["updated_ts"]))

    backup = backup_existing(out)
    out.mkdir(parents=True, exist_ok=True)
    universe_path = out / "universe.json"
    write_json(universe_path, {"as_of": universe["as_of"], "tickers": tickers})
    snap_path = out / "pm_historical.json"
    snap_path.write_text(json.dumps(snapshots), encoding="utf-8")
    synthetic = sum(
        1 for row in snapshots if str(row.get("event_id") or "").lower().startswith(("synth_", "synthetic_"))
    )
    if synthetic:
        raise RuntimeError(f"synthetic_pm_rows:{synthetic}")
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "universe_file": "universe.json",
        "pm_historical_file": "pm_historical.json",
        "start_date": start_day.isoformat(),
        "end_date": end_day.isoformat(),
        "universe_source": rel(source_universe),
        "pm_source": "polymarket gamma events + data-api v2 prices-history",
        "pm_rows": len(snapshots),
        "universe_sha256": file_sha256(universe_path),
        "pm_sha256": file_sha256(snap_path),
        "synthetic_pm_rows": 0,
        "point_in_time": "updated_ts is the close of each 12h price bucket; current liquidity/spread/volume omitted",
        "per_ticker": diag,
        "errors": dict(errors),
        "deadline_hit": deadline.expired(),
        "backup_of_previous": backup,
    }
    write_json(out / "manifest.json", manifest)
    return manifest


def recover_integrity_inputs(budget_s: float, out: Path, end_day: date) -> dict[str, Any]:
    """Rebuild the integrity bundle through ``end_day`` and keep the previous bundle frozen."""
    prior = read_json(out / "manifest.json", {}) or {}
    frozen = None
    if out.exists() and prior.get("end_date"):
        frozen = freeze_integrity_bundle(out, frozen_integrity_dir(str(prior["end_date"])))
    universe = read_json(FROZEN_UNIVERSE_PATH)
    if not isinstance(universe, dict) or not universe.get("tickers"):
        raise RuntimeError("frozen_universe_missing")
    tickers = [str(t).upper() for t in universe["tickers"]]
    start_day = end_day - timedelta(days=INTEGRITY_WINDOW_DAYS)
    pm_budget = max(60.0, budget_s * 0.75)
    manifest = recover_pm(pm_budget, out, end_day)
    schwab = recover_schwab_history(tickers, start_day, end_day, out / "schwab_history")
    universe_path = out / "universe.json"
    snap_path = out / "pm_historical.json"
    manifest.update(
        {
            "latest_completed_session": end_day.isoformat(),
            "history_source": "schwab_pricehistory",
            "schwab_history_dir": "schwab_history",
            "schwab_history_sha256": schwab.get("sha256"),
            "schwab_covered": schwab.get("covered"),
            "schwab_missing_or_short": schwab.get("missing_or_short"),
            "universe_sha256": file_sha256(universe_path),
            "pm_sha256": file_sha256(snap_path),
            "frozen_previous_bundle": frozen,
            "mega_cap_tech": list(MEGA_CAP_TECH),
        }
    )
    write_json(out / "manifest.json", manifest)
    return manifest


# ---------------------------------------------------------------- Schwab probe


def probe_schwab(spells: list[Spell], budget_s: float, out: Path, sample: int = 40) -> dict[str, Any]:
    """Ask Schwab for a deterministic sample of delisted ended members without refreshing tokens."""
    os.environ["SCHWAB_AUTO_REFRESH"] = "0"
    os.environ["SCHWAB_ONLY_DATA"] = "true"
    from market_data import get_daily_history_with_meta
    from schwab_auth import DualSchwabAuth
    from scripts.refresh_backtest_bars import TokenReloader

    auth = DualSchwabAuth(skill_dir=SKILL_DIR, auto_refresh=False)
    TokenReloader(auth).reload()
    lo = day_num(RESEARCH_START)
    pool = sorted(
        {
            s.code: s for s in spells if s.delisted and s.end is not None and s.end > lo + 400 and "_" not in s.code
        }.values(),
        key=lambda s: hashlib.sha1(s.code.encode()).hexdigest(),
    )[:sample]
    deadline = Deadline(budget_s)
    control, meta = get_daily_history_with_meta(
        "AAPL", auth=auth, skill_dir=SKILL_DIR, start_date="2019-01-01", end_date="2019-12-31", extended_history=True
    )
    if control is None or control.empty:
        result = {"status": "unavailable", "reason": str(meta.get("fallback_reason") or "empty_control")}
        write_json(out, result)
        return result
    rows = []
    for spell in pool:
        if deadline.expired():
            break
        start, end = day_str(max(lo, spell.end - 365)), day_str(spell.end)
        frame, meta = get_daily_history_with_meta(
            spell.code.replace("-", "/"),
            auth=auth,
            skill_dir=SKILL_DIR,
            start_date=start,
            end_date=end,
            extended_history=True,
        )
        n = 0
        if frame is not None and not frame.empty:
            n = int(((frame.index >= start) & (frame.index <= end)).sum())
        rows.append({"ticker": spell.code, "start": start, "end": end, "bars": n, "error": meta.get("fallback_reason")})
        time.sleep(0.6)
    result = {
        "status": "ok",
        "probed_at": datetime.now(timezone.utc).isoformat(),
        "control_aapl_2019_bars": int(len(control)),
        "sample": len(rows),
        "with_bars": sum(1 for r in rows if r["bars"] > 0),
        "without_bars": sum(1 for r in rows if r["bars"] == 0),
        "rows": rows,
    }
    write_json(out, result)
    return result


# ---------------------------------------------------------------- measurement


@dataclass
class Layout:
    repo: Path = REPO_ROOT
    skill: Path = SKILL_DIR
    recovery: Path = RECOVERY_DIR

    @property
    def compact(self) -> Path:
        return self.repo / "data" / "eodhd" / "compact"

    @property
    def us_all(self) -> Path:
        return self.repo / "data" / "eodhd" / "us_all"

    @property
    def sec(self) -> Path:
        return self.repo / "data" / "sec"

    def stores(self) -> dict[str, BarStore]:
        return {
            "compact_eod": BarStore("compact_eod", self.compact / "eod"),
            "compact_eod_extra": BarStore("compact_eod_extra", self.compact / "eod_extra"),
            "us_all_compact": BarStore("us_all_compact", self.us_all / "compact"),
            "us_all_eod": BarStore("us_all_eod", self.us_all / "eod"),
            "price_cache": BarStore("price_cache", self.repo / "price_cache"),
        }


def load_universes(layout: Layout) -> dict[str, list[Spell]]:
    pit, _ = load_spells(layout.skill / "data" / "sp500_pit_ticker_start_end.csv")
    sp1500, _ = load_spells(layout.compact / "membership_spells.csv")
    excluded, _ = load_spells(layout.compact / "excluded_spells.csv", excluded=True)
    return {"sp500_pit": pit, "sp1500_compact": sp1500 + excluded}


def best_local(
    code: str, stores: dict[str, BarStore], cal: np.ndarray, aliases: AliasBook | None
) -> tuple[np.ndarray, str | None, str | None, Bars | None]:
    """Pick the single local series that covers the most of ``cal`` for ``code``."""
    options = [(code.upper(), "exact")] + (aliases.candidates(code) if aliases else [])
    best = (np.zeros(cal.size, dtype=bool), None, None, None)
    best_n = -1
    for sym, how in options:
        for name, store in stores.items():
            bars = store.get(sym)
            if bars is None:
                continue
            mask = covered_mask(cal, bars)
            n = int(mask.sum())
            if n > best_n:
                best, best_n = (mask, f"{name}:{sym}", how, bars), n
    return best


def measure_universe(
    spells: list[Spell],
    calendar: np.ndarray,
    regimes: np.ndarray,
    lo: int,
    hi: int,
    source: Callable[[int, Spell, np.ndarray], tuple[np.ndarray, Bars | None]],
) -> dict[str, Any]:
    total = np.zeros(calendar.size, dtype=np.int64)
    have = np.zeros(calendar.size, dtype=np.int64)
    classes: Counter[str] = Counter()
    by_index: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    by_exit_year: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    by_status: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    by_delisted: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    warm_short = 0
    per_spell: list[dict[str, Any]] = []
    for i, spell in enumerate(spells):
        window = spell_window(spell, lo, hi)
        if window is None:
            continue
        a, b = np.searchsorted(calendar, window[0]), np.searchsorted(calendar, window[1], side="right")
        if b <= a:
            continue
        seg = calendar[a:b]
        mask, bars = source(i, spell, seg)
        n, c = int(seg.size), int(mask.sum())
        total[a:b] += 1
        have[a:b] += mask
        cls = classify_coverage(bars is not None, c, n)
        classes[cls] += 1
        status = "open" if spell.end is None else "ended"
        if spell.excluded:
            status = "excluded_at_build"
        exit_key = "open" if spell.end is None else day_str(spell.end)[:4]
        dl = "unknown" if spell.delisted is None else ("delisted" if spell.delisted else "not_delisted")
        for bucket, key in ((by_index, spell.index), (by_exit_year, exit_key), (by_status, status), (by_delisted, dl)):
            bucket[key][0] += n
            bucket[key][1] += c
        warm = warmup_bars(bars, int(seg[0]))
        if warm < WARMUP_SESSIONS:
            warm_short += 1
        per_spell.append(
            {
                "i": i,
                "ticker": spell.code,
                "index": spell.index,
                "start": day_str(spell.start),
                "end": day_str(spell.end),
                "status": status,
                "sessions": n,
                "covered": c,
                "class": cls,
                "warmup_bars": warm,
            }
        )

    def table(bucket: dict[str, list[int]]) -> dict[str, Any]:
        return {
            k: {"sessions": v[0], "missing_sessions": v[0] - v[1], "coverage_pct": pct(v[1], v[0])}
            for k, v in sorted(bucket.items())
        }

    years = (EPOCH + calendar.astype("timedelta64[D]")).astype("datetime64[Y]").astype(int) + 1970
    by_year = {str(y): [int(total[years == y].sum()), int(have[years == y].sum())] for y in np.unique(years[total > 0])}
    by_era = {}
    for name, s, e in ERAS:
        sel = (calendar >= day_num(s)) & (calendar <= day_num(e))
        if total[sel].sum():
            by_era[name] = [int(total[sel].sum()), int(have[sel].sum())]
    by_regime = {
        r: [int(total[regimes == r].sum()), int(have[regimes == r].sum())]
        for r in ("spy_above_200sma", "spy_below_200sma")
        if total[regimes == r].sum()
    }
    t_all, h_all = int(total.sum()), int(have.sum())
    return {
        "window": [day_str(lo), day_str(hi)],
        "spells": len(per_spell),
        "securities": len({p["ticker"] for p in per_spell}),
        "member_sessions": t_all,
        "covered_sessions": h_all,
        "missing_sessions": t_all - h_all,
        "coverage_pct": pct(h_all, t_all),
        "spell_classes": dict(classes),
        "spells_with_short_warmup": warm_short,
        "by_trading_year": table(by_year),
        "by_era": table(by_era),
        "by_regime": table(by_regime),
        "by_index": table(by_index),
        "by_membership_status": table(by_status),
        "by_membership_exit_year": table(by_exit_year),
        "by_delisted_flag": table(by_delisted),
        "_per_spell": per_spell,
    }


def strip_private(block: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in block.items() if not k.startswith("_")}


def top_exclusions(block: dict[str, Any], limit: int = 40) -> list[dict[str, Any]]:
    rows = [p for p in block["_per_spell"] if p["covered"] < p["sessions"]]
    rows.sort(key=lambda p: p["covered"] - p["sessions"])
    return [{k: v for k, v in p.items() if k != "i"} for p in rows[:limit]]


def return_stats(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"n": 0}
    arr = np.asarray(values)
    return {
        "n": int(arr.size),
        "median_pct": round(100 * float(np.median(arr)), 2),
        "mean_pct": round(100 * float(arr.mean()), 2),
        "share_below_minus_30pct": pct(int((arr < -0.30).sum()), arr.size),
    }


# ---------------------------------------------------------------- section builders


def us_all_section(layout: Layout, stores: dict[str, BarStore], calendar: np.ndarray) -> dict[str, Any]:
    cands = read_csv_rows(layout.us_all / "meta" / "candidates.csv")
    listing = {r["Code"]: r.get("listing", "") for r in cands}
    state = {r["code"]: r for r in read_jsonl(layout.us_all / "meta" / "pull_state.jsonl")}
    summary = read_json(layout.us_all / "build_summary.json", {}) or {}
    per = {
        k: v
        for k, v in (summary.get("per_code") or {}).items()
        if v and v.get("rows") and k.upper() in stores["us_all_compact"]
    }
    dupes = {d for d, _ in (summary.get("summary") or {}).get("duplicates") or []}
    funnel: dict[str, Counter[str]] = defaultdict(Counter)
    for code, kind in listing.items():
        f = funnel[kind]
        f["candidates"] += 1
        st = (state.get(code) or {}).get("status", "not_pulled")
        f[f"pull_{st}"] += 1
        if code in per:
            f["built"] += 1
        elif code in dupes:
            f["duplicate_listing_dropped"] += 1
        elif st == "ok":
            f["dropped_in_cleaning"] += 1
    non_common = re.compile(r"-(W|WS|WT|U|UN|R|P[A-Z]?|P-[A-Z])$|\.U$")
    last = max((v["last"] for v in per.values()), default=None)
    missing_sessions = []
    if last:
        missing_sessions = [day_str(d) for d in calendar[calendar > day_num(last)]]
    yearly = {}
    for year in range(2009, 2027):
        mid = f"{year}-07-01"
        live = [c for c, v in per.items() if v["first"] <= mid <= v["last"]]
        yearly[str(year)] = {
            "codes_with_bars_mid_year": len(live),
            "later_delisted": sum(1 for c in live if listing.get(c) == "delisted"),
        }
    gap_cut = [c for c, v in per.items() if v.get("gap_dropped_bars")]
    return {
        "candidates": len(cands),
        "raw_files": len(stores["us_all_eod"].files),
        "built_files": len(stores["us_all_compact"].files),
        "funnel_by_listing": {k: dict(v) for k, v in funnel.items()},
        "history_floor": "2009-01-01",
        "last_bar": last,
        "sessions_behind_local_calendar": missing_sessions,
        "codes_live_at_last_bar": sum(1 for v in per.values() if v.get("last") == last),
        "warrant_unit_right_preferred_like_codes_built": sum(1 for c in per if non_common.search(c.upper())),
        "old_suffix_codes_built": sum(1 for c in per if "_old" in c.lower()),
        "names_with_gap_cuts": len(gap_cut),
        "gap_dropped_bars": int(sum(per[c].get("gap_dropped_bars", 0) for c in gap_cut)),
        "names_with_big_jumps": sum(1 for v in per.values() if v.get("big_jumps")),
        "inferred_splits": int(sum(v.get("splits", 0) for v in per.values())),
        "mid_year_breadth": yearly,
        "update_path_issue": (
            "scripts/update_us_all_session.py starts after the last SPY bar in the ETF cache, which "
            "refresh_backtest_bars.py already advances, so us_all is never caught up; EODHD_API_KEY is also unset."
        ),
    }


def identifier_section(layout: Layout, stores: dict[str, BarStore], aliases: AliasBook) -> dict[str, Any]:
    out: dict[str, Any] = {}
    tm_path = layout.compact / "ticker_map.parquet"
    if tm_path.exists():
        tm = pd.read_parquet(tm_path)
        out["compact_ticker_map"] = {
            "rows": len(tm),
            "match": {str(k): int(v) for k, v in tm["match"].value_counts().items()},
            "with_isin": int(tm["isin"].notna().sum()),
            "listing_status": {
                str(k): int(v) for k, v in tm["listing_status"].fillna("unknown").value_counts().items()
            },
            "note": "One row per code; no validity dates, so a reused ticker has a single identifier.",
        }
    cc = read_csv_rows(layout.compact / "cik_map.csv")
    all_uc = read_csv_rows(layout.us_all / "cik_map.csv")
    uc = [r for r in all_uc if r["code"].upper() in stores["us_all_compact"]]
    out["us_all_cik_map_rows_without_built_file"] = len(all_uc) - len(uc)

    def cik_table(rows: list[dict[str, str]], key: str) -> dict[str, Any]:
        groups: dict[str, list[dict[str, str]]] = defaultdict(list)
        for r in rows:
            groups[r.get(key, "")].append(r)
        return {
            g: {
                "rows": len(v),
                "with_cik": sum(1 for r in v if r.get("cik")),
                "with_cik_pct": pct(sum(1 for r in v if r.get("cik")), len(v)),
                "how": dict(Counter(r.get("how", "") for r in v)),
            }
            for g, v in groups.items()
        }

    out["compact_cik_map_by_delisted"] = cik_table(cc, "delisted")
    out["us_all_cik_map_by_listing"] = cik_table(uc, "listing")
    out["old_suffix_files"] = {n: sum(1 for k in s.files if "_OLD" in k) for n, s in stores.items()}
    out["local_alias_evidence"] = {
        "manual_renames": len(aliases.renames),
        "us_all_duplicate_listings": len(aliases.duplicates),
        "bases_with_old_suffix_files": len(aliases.old_variants),
    }
    excluded = read_csv_rows(layout.compact / "excluded_spells.csv")
    out["excluded_spell_names_are_unreliable"] = {
        "rows": len(excluded),
        "examples": [f"{r['code']}: {r['name']}" for r in excluded if r["code"] in {"EMC", "MON", "S", "STI", "ALTR"}],
        "note": "Several excluded spells carry the name of a later company that reused the ticker.",
    }
    out["persistent_identifier_available_locally"] = False
    return out


def corporate_action_section(layout: Layout) -> dict[str, Any]:
    build = read_json(layout.compact / "build_summary.json", {}) or {}
    actions_dir = layout.us_all / "actions"
    div_files = list(actions_dir.glob("div_*.json")) if actions_dir.is_dir() else []
    nonempty = sum(1 for p in div_files if p.stat().st_size > 2)
    refresh = layout.compact / "refresh"
    return {
        "compact": {
            "inferred_splits_applied": build.get("applied_splits"),
            "split_event_table_present": False,
            "dividend_event_table_present": False,
            "merger_spinoff_delisting_table_present": False,
            "names_with_residual_3x_jumps": len(build.get("big_jumps") or []),
            "names_with_dropped_bad_prints": len(build.get("bad_print_bars") or []),
            "refresh_splits_detected": len(read_csv_rows(refresh / "splits_detected.csv")),
            "refresh_special_dividend_adjustments": len(read_csv_rows(refresh / "dividend_adjustments.csv")),
            "refresh_readjust_flags": sorted((read_json(refresh / "readjust_flags.json", {}) or {}).keys()),
            "note": "Splits are inferred where raw and adjusted close disagree by more than 25%; smaller splits are not adjusted.",
        },
        "us_all": {
            "dividend_files": len(div_files),
            "dividend_files_nonempty": nonempty,
            "distribution_events": len(read_json(layout.us_all / "distribution_events.json", []) or []),
            "split_event_table_present": False,
            "note": "Dividends were fetched only for codes with a one-day drop above 70%; failed fetches are stored as empty lists.",
        },
        "raw_eodhd_pull_location": "/workspace/eodhd-data (remote box; actions/{splits,dividends}.parquet are not on this machine)",
    }


def fundamentals_section(layout: Layout, universes: dict[str, list[Spell]], lo: int, hi: int) -> dict[str, Any]:
    out: dict[str, Any] = {"files": {}}
    filed: dict[str, dict[str, np.ndarray]] = {}
    for name in ("eps_facts", "eps_facts_us_all", "balance_facts"):
        path = layout.sec / f"{name}.parquet"
        if not path.exists():
            out["files"][name] = {"present": False}
            continue
        frame = pd.read_parquet(path, columns=["cik", "filed"])
        days = pd.to_datetime(frame["filed"]).to_numpy().astype("datetime64[D]").astype(np.int32)
        ciks = frame["cik"].astype(str).str.zfill(10).to_numpy()
        order = np.lexsort((days, ciks))
        ciks, days = ciks[order], days[order]
        keys, starts = np.unique(ciks, return_index=True)
        ends = np.append(starts[1:], ciks.size)
        filed[name] = {k: np.unique(days[s:e]) for k, s, e in zip(keys, starts, ends)}
        out["files"][name] = {
            "present": True,
            "rows": int(len(frame)),
            "ciks": int(keys.size),
            "first_filed": day_str(int(days.min())),
            "last_filed": day_str(int(days.max())),
        }
    zip_path = layout.sec / "companyfacts.zip"
    out["companyfacts_zip_present"] = zip_path.exists()
    cik_of = {
        r["code"].upper(): r["cik"].zfill(10) for r in read_csv_rows(layout.compact / "cik_map.csv") if r.get("cik")
    }

    def spell_cov(spells: list[Spell], table: dict[str, np.ndarray]) -> dict[str, Any]:
        groups: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
        for spell in spells:
            window = spell_window(spell, lo, hi)
            if window is None:
                continue
            g = "excluded_at_build" if spell.excluded else ("delisted" if spell.delisted else "not_delisted")
            groups[g][0] += 1
            cik = cik_of.get(spell.key)
            if not cik:
                continue
            groups[g][1] += 1
            arr = table.get(cik)
            if arr is None:
                continue
            # Usable when a filing exists within the 200 days before the window start.
            pos = np.searchsorted(arr, window[0], side="right")
            if pos and window[0] - int(arr[pos - 1]) <= 200:
                groups[g][2] += 1
        return {
            g: {"spells": v[0], "with_cik": v[1], "filing_known_at_window_start": v[2], "pct": pct(v[2], v[0])}
            for g, v in groups.items()
        }

    for name in ("eps_facts", "balance_facts"):
        if name in filed:
            out[f"sp1500_{name}_coverage"] = spell_cov(universes["sp1500_compact"], filed[name])
    on_disk = BarStore("us_all_compact", layout.us_all / "compact").files
    uc = [r for r in read_csv_rows(layout.us_all / "cik_map.csv") if r["code"].upper() in on_disk]
    eps_u = filed.get("eps_facts_us_all", {})
    by_listing: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in uc:
        g = by_listing[r.get("listing", "")]
        g[0] += 1
        if r.get("cik") and r["cik"].zfill(10) in eps_u:
            g[1] += 1
    out["us_all_eps_coverage_by_listing"] = {
        k: {"codes": v[0], "with_eps_facts": v[1], "pct": pct(v[1], v[0])} for k, v in by_listing.items()
    }
    out["note"] = "SEC XBRL companyfacts begin in 2009; facts carry filing dates and are usable point in time."
    return out


# ---------------------------------------------------------------- main report


def load_recovered(layout: Layout) -> dict[str, Any] | None:
    root = layout.recovery / "sharadar"
    manifest = read_json(root / "manifest.json")
    if not manifest or not (root / "tickers.parquet").exists():
        return None

    def table(name: str) -> pd.DataFrame:
        path = root / f"{name}.parquet"
        return pd.read_parquet(path) if path.exists() else pd.DataFrame()

    tickers, actions, sp500 = table("tickers"), table("actions"), table("sp500")
    by_ticker: dict[str, set[str]] = defaultdict(set)
    if not actions.empty:
        for t, a in zip(actions["ticker"], actions["action"]):
            by_ticker[str(t).upper()].add(str(a))
    return {
        "manifest": manifest,
        "tickers": tickers,
        "actions": actions,
        "sp500": sp500,
        "fundamentals": table("fundamentals_arq"),
        "index": SharadarIndex(tickers, actions),
        "actions_by_ticker": by_ticker,
        "prices": BarStore("sharadar", root / "prices"),
    }


def survivorship_block(
    spells: list[Spell],
    resolved: list[dict[str, Any]],
    measured: dict[str, Any],
    rec: dict[str, Any],
    floor: int,
) -> dict[str, Any]:
    groups: dict[str, list[dict[str, Any]]] = {"covered": [], "omitted": []}
    for p in measured["_per_spell"]:
        spell = spells[p["i"]]
        if spell.end is None or spell.end <= floor:
            continue
        res = resolved[p["i"]]
        row = {"res": res, "spell": spell, "p": p}
        (groups["covered"] if p["class"] == "full" else groups["omitted"]).append(row)
    spy = rec["prices"].get("SPY")
    out: dict[str, Any] = {}
    for g, rows in groups.items():
        ok = [r for r in rows if r["res"].get("status") == "resolved"]
        outcomes = Counter(
            outcome_class(r["res"]["ticker"], r["res"]["isdelisted"], rec["actions_by_ticker"]) for r in ok
        )
        rets, excess = [], []
        by_outcome: dict[str, list[float]] = defaultdict(list)
        for r in ok:
            end = r["spell"].end
            value = trailing_return(rec["prices"].get(r["res"]["ticker"]), end)
            if value is None:
                continue
            rets.append(value)
            by_outcome[outcome_class(r["res"]["ticker"], r["res"]["isdelisted"], rec["actions_by_ticker"])].append(
                value
            )
            bench = trailing_return(spy, end)
            if bench is not None:
                excess.append(value - bench)
        out[g] = {
            "ended_spells": len(rows),
            "resolved": len(ok),
            "outcomes": dict(outcomes),
            "outcome_pct": {k: pct(v, len(ok)) for k, v in outcomes.items()},
            "pre_exit_252_session_return": return_stats(rets),
            "pre_exit_252_session_excess_vs_spy": return_stats(excess),
            "pre_exit_return_by_outcome": {k: return_stats(v) for k, v in by_outcome.items()},
        }
    return out


def build_report(layout: Layout, cache_path: Path | None = None) -> dict[str, Any]:
    stores = layout.stores()
    aliases = AliasBook.build(stores, layout.compact, layout.us_all)
    universes = load_universes(layout)
    codes = {s.key for spells in universes.values() for s in spells}
    wanted = set(codes)
    for c in codes:
        wanted.update(sym for sym, _ in aliases.candidates(c))
    wanted.add("SPY")

    cached = None
    if cache_path is not None and cache_path.exists():
        try:
            cached = pickle.loads(cache_path.read_bytes())
        except Exception:
            cached = None
    signature = {n: (len(s.files), s.root.stat().st_mtime if s.root.is_dir() else 0) for n, s in stores.items()}
    if cached and cached.get("signature") == signature:
        for n, s in stores.items():
            s.cache.update({k: (Bars(*v) if v is not None else None) for k, v in cached["bars"].get(n, {}).items()})
    for s in stores.values():
        LOG.info("Loading %s", s.name)
        s.preload(wanted)
    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        packed = {
            n: {k: ((b.days, b.close) if b is not None else None) for k, b in s.cache.items()}
            for n, s in stores.items()
        }
        cache_path.write_bytes(pickle.dumps({"signature": signature, "bars": packed}))

    calendar, spy_close = build_calendar(stores)
    regimes = regime_labels(spy_close)
    hi = int(calendar[-1])
    lo = day_num(RESEARCH_START)
    rec = load_recovered(layout)

    def exact_source(i: int, spell: Spell, seg: np.ndarray):
        mask, _src, _how, bars = best_local(spell.code, stores, seg, None)
        return mask, bars

    def alias_source(i: int, spell: Spell, seg: np.ndarray):
        mask, _src, _how, bars = best_local(spell.code, stores, seg, aliases)
        return mask, bars

    def store_source(name: str):
        def fn(i: int, spell: Spell, seg: np.ndarray):
            bars = stores[name].get(spell.code)
            return covered_mask(seg, bars), bars

        return fn

    report: dict[str, Any] = {
        "artifact": "omega2_data_coverage",
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "calendar": {"first": day_str(int(calendar[0])), "last": day_str(hi), "sessions": int(calendar.size)},
        "method": {
            "unit": "member-sessions: trading sessions on which a security is an index member",
            "full_cover_threshold": FULL_COVER,
            "warmup_sessions": WARMUP_SESSIONS,
            "blank_start": f"sp400/sp600 begin at {MIDCAP_HISTORY_START}; sp500 begins at the evaluation window start",
            "local_series": "the single local file covering the most sessions of each spell; series are not spliced",
            "regime": "SPY close above or below its 200-session average",
        },
        "stores": {n: {"path": rel(s.root), "files": len(s.files)} for n, s in stores.items()},
    }

    # Wave-5 comparable headline.
    pit = universes["sp500_pit"]
    ended_unique = sorted({s.key for s in pit if s.end is not None})
    exact_missing = [c for c in ended_unique if not any(st.get(c) is not None for st in stores.values())]
    alias_rescued = [
        c for c in exact_missing if any(sym in st for sym, _ in aliases.candidates(c) for st in stores.values())
    ]
    report["sp500_pit_ended_unique_file_presence"] = {
        "ended_unique": len(ended_unique),
        "exact_file_present": len(ended_unique) - len(exact_missing),
        "exact_file_missing": len(exact_missing),
        "missing_but_local_alias_file_exists": len(alias_rescued),
        "missing_tickers": exact_missing,
    }

    report["membership"] = {}
    measured_all: dict[str, dict[str, Any]] = {}
    for uname, spells in universes.items():
        block: dict[str, Any] = {
            "spells_total": len(spells),
            "excluded_at_build": sum(1 for s in spells if s.excluded),
            "blank_start_spells": sum(1 for s in spells if s.start is None),
        }
        full = measure_universe(spells, calendar, regimes, day_num(FULL_START), hi, exact_source)
        exact = measure_universe(spells, calendar, regimes, lo, hi, exact_source)
        alias = measure_universe(spells, calendar, regimes, lo, hi, alias_source)
        block["full_history_exact_local"] = strip_private(full)
        block["research_window_exact_local"] = strip_private(exact)
        block["research_window_alias_local"] = strip_private(alias)
        block["research_window_by_store"] = {}
        for sname in stores:
            m = measure_universe(spells, calendar, regimes, lo, hi, store_source(sname))
            block["research_window_by_store"][sname] = {
                k: m[k] for k in ("coverage_pct", "missing_sessions", "spell_classes", "spells_with_short_warmup")
            }
            measured_all[f"{uname}:{sname}"] = m
        block["largest_exclusions_exact_local"] = top_exclusions(exact)
        measured_all[uname] = exact
        measured_all[f"{uname}:alias"] = alias
        report["membership"][uname] = block

    report["membership"]["sp500_pit"]["latest_recorded_exit"] = day_str(max(s.end for s in pit if s.end is not None))
    _, invalid = load_spells(layout.compact / "membership_spells.csv")
    report["membership"]["sp1500_compact"]["invalid_rows"] = invalid
    changes = read_csv_rows(layout.compact / "membership_changes_log.csv")
    report["membership"]["sp1500_compact"]["weekly_check_changes"] = {
        "rows": len(changes),
        "dated_by_detection": sum(1 for r in changes if "detection" in r.get("note", "")),
    }
    r3k = read_csv_rows(layout.compact / "membership_russell3000.csv")
    report["membership"]["russell3000"] = {
        "rows": len(r3k),
        "history": "forward-only from the 2026-12-09 IWV snapshot; no historical membership",
    }

    report["us_all"] = us_all_section(layout, stores, calendar)
    report["identifiers"] = identifier_section(layout, stores, aliases)
    report["corporate_actions"] = corporate_action_section(layout)
    report["fundamentals"] = fundamentals_section(layout, universes, lo, hi)

    if rec is not None:
        floor = day_num(rec["manifest"]["history_floor"])
        rlo = max(lo, floor)
        rblock: dict[str, Any] = {"manifest": rec["manifest"], "universes": {}}
        fund = rec["fundamentals"]
        fund_days: dict[str, np.ndarray] = {}
        if not fund.empty:
            for t, grp in fund.groupby("ticker"):
                fund_days[str(t).upper()] = np.sort(
                    pd.to_datetime(grp["date"]).to_numpy().astype("datetime64[D]").astype(np.int32)
                )
        for uname, spells in universes.items():
            resolved = resolve_spells(spells, rec["index"], rec["sp500"], rlo, hi)
            long_res = resolve_spells(spells, rec["index"], rec["sp500"], day_num(FULL_START), hi)

            conflicts: list[dict[str, Any]] = []
            checked = [0]

            def combined(
                i: int, spell: Spell, seg: np.ndarray, resolved=resolved, conflicts=conflicts, checked=checked
            ):
                mask, src, how, bars = best_local(spell.code, stores, seg, aliases)
                res = resolved[i]
                if res.get("status") == "resolved":
                    sb = rec["prices"].get(res["ticker"])
                    if sb is not None:
                        smask = covered_mask(seg, sb)
                        agree = return_agreement(bars, sb, int(seg[0]), int(seg[-1]))
                        if agree is not None:
                            checked[0] += 1
                            if agree < 0.8:
                                conflicts.append(
                                    {
                                        "ticker": spell.code,
                                        "local": src,
                                        "how": how,
                                        "sharadar": res["ticker"],
                                        "return_agreement": round(agree, 3),
                                    }
                                )
                                return smask, sb
                        if smask.sum() > mask.sum():
                            return smask, sb
                return mask, bars

            rec["prices"].preload(r["ticker"] for r in resolved if r.get("status") == "resolved")
            before = measure_universe(spells, calendar, regimes, rlo, hi, exact_source)
            after = measure_universe(spells, calendar, regimes, rlo, hi, combined)
            in_window = [resolved[p["i"]] for p in before["_per_spell"]]
            fcov = 0
            for p in before["_per_spell"]:
                res = resolved[p["i"]]
                arr = fund_days.get(res.get("ticker", ""))
                w = spell_window(spells[p["i"]], rlo, hi)
                if arr is not None and w is not None:
                    at = min(w[1], max(w[0], floor + 200))
                    pos = np.searchsorted(arr, at, side="right")
                    if pos and at - int(arr[pos - 1]) <= 200:
                        fcov += 1
            ended_long = [r for s, r in zip(spells, long_res) if s.end is not None and s.end >= day_num(FULL_START)]
            pre_floor: dict[str, Counter[str]] = {"covered": Counter(), "omitted": Counter()}
            early = measure_universe(spells, calendar, regimes, day_num(FULL_START), floor - 1, exact_source)
            for p in early["_per_spell"]:
                spell = spells[p["i"]]
                if spell.end is None or spell.end >= floor:
                    continue
                res = long_res[p["i"]]
                bucket = pre_floor["covered" if p["class"] == "full" else "omitted"]
                bucket["spells"] += 1
                if res.get("status") == "resolved":
                    bucket["resolved"] += 1
                    bucket["delisted"] += int(bool(res["isdelisted"]))
            rblock["universes"][uname] = {
                "identity_resolution_in_sharadar_window": dict(Counter(r["status"] for r in in_window)),
                "identity_resolution_method": dict(
                    Counter(r.get("how") for r in in_window if r["status"] == "resolved")
                ),
                "ended_spells_since_2000_identity": dict(Counter(r["status"] for r in ended_long)),
                "before_exact_local": strip_private(before),
                "after_alias_plus_sharadar": strip_private(after),
                "remaining_exclusions": top_exclusions(after, 30),
                "local_vs_sharadar_identity": {
                    "checked": checked[0],
                    "conflicts": len(conflicts),
                    "examples": conflicts,
                },
                "fundamentals_arq_coverage": {
                    "spells": len(in_window),
                    "covered": fcov,
                    "pct": pct(fcov, len(in_window)),
                    "rule": "an as-reported quarterly filing in the 200 days before the spell's first evaluated date (at least 200 days after the Sharadar floor)",
                },
                "survivorship": survivorship_block(spells, resolved, before, rec, floor),
                "survivorship_before_sharadar_floor": {
                    g: {**dict(c), "delisted_pct_of_resolved": pct(c["delisted"], c["resolved"])}
                    for g, c in pre_floor.items()
                },
            }
            if uname == "sp1500_compact":
                rblock["universes"][uname]["survivorship_vs_compact_eod"] = survivorship_block(
                    spells,
                    resolved,
                    measure_universe(spells, calendar, regimes, rlo, hi, store_source("compact_eod")),
                    rec,
                    floor,
                )

                def backtest_like(i: int, spell: Spell, seg: np.ndarray, resolved=resolved):
                    cached_bars = stores["price_cache"].get(spell.code)
                    if cached_bars is not None:
                        return covered_mask(seg, cached_bars), cached_bars
                    res = resolved[i]
                    if (
                        res.get("status") == "resolved"
                        and not res["isdelisted"]
                        and res["ticker"].replace(".", "-") == base_code(spell.code)
                    ):
                        mask, bars = exact_source(i, spell, seg)
                        return mask, bars
                    return np.zeros(seg.size, dtype=bool), None

                bt = measure_universe(spells, calendar, regimes, rlo, hi, backtest_like)
                rblock["universes"][uname]["backtest_effective_estimate"] = {
                    "assumption": "price_cache hit, or a still-listed security trading under the same ticker; delisted and renamed tickers return nothing from Schwab",
                    **strip_private(bt),
                }
                rblock["universes"][uname]["survivorship_vs_backtest_estimate"] = survivorship_block(
                    spells, resolved, bt, rec, floor
                )
            measured_all[f"{uname}:after"] = after
        snap_path = layout.recovery / "sharadar" / "sp500_first_snapshot.parquet"
        if snap_path.exists():
            snap = pd.read_parquet(snap_path)
            if not snap.empty:
                when = day_num(snap["date"].iloc[0])
                members = set(snap["ticker"].str.upper())
                recon: dict[str, Any] = {"date": day_str(when), "sharadar_members": len(members)}
                for uname, spells in universes.items():
                    live = [
                        s
                        for s in spells
                        if s.index == "sp500"
                        and (s.start is None or s.start <= when)
                        and (s.end is None or s.end > when)
                    ]
                    res = resolve_spells(live, rec["index"], None, when, when + 1)
                    ids = {r["ticker"] for r in res if r.get("status") == "resolved"}
                    recon[uname] = {
                        "local_members": len(live),
                        "matched": len(ids & members),
                        "only_in_sharadar": len(members - ids),
                    }
                rblock["sp500_membership_reconciliation"] = recon
        missing_set = set(exact_missing)
        miss_res = [
            r
            for s, r in zip(pit, resolve_spells(pit, rec["index"], rec["sp500"], day_num(FULL_START), hi))
            if s.key in missing_set and s.end is not None
        ]
        rblock["sp500_pit_missing_exact_identity"] = {
            "spells": len(miss_res),
            "status": dict(Counter(r["status"] for r in miss_res)),
            "delisted_among_resolved": sum(1 for r in miss_res if r.get("isdelisted")),
            "ended_before_sharadar_floor": sum(
                1 for s in pit if s.key in missing_set and s.end is not None and s.end < floor
            ),
        }
        acts = rec["actions"]
        rblock["corporate_action_counts"] = (
            {str(k): int(v) for k, v in acts["action"].value_counts().items()} if not acts.empty else {}
        )
        tk = rec["tickers"]
        rblock["security_master"] = {
            "rows": len(tk),
            "delisted": int((tk["isdelisted"] == "Y").sum()),
            "with_cusip": int(tk["cusips"].notna().sum()),
            "with_figi": int(tk["figi"].notna().sum()),
            "with_cik": int(tk["secfilings"].fillna("").str.contains("CIK=").sum()),
        }
        breadth = {}
        common = tk[tk["category"].fillna("").str.contains("Common")]
        for year in range(2009, 2027):
            mid = f"{year}-07-01"
            live = common[(common["firstpricedate"] <= mid) & (common["lastpricedate"] >= mid)]
            breadth[str(year)] = {
                "sharadar_common": len(live),
                "us_all_built": report["us_all"]["mid_year_breadth"][str(year)]["codes_with_bars_mid_year"],
            }
        rblock["us_all_breadth_vs_sharadar"] = breadth
        report["recovery"] = rblock
    else:
        report["recovery"] = {"status": "not_run"}

    probe = read_json(layout.recovery / "schwab_delisted_probe.json")
    report["schwab_delisted_probe"] = probe or {"status": "not_run"}
    report["strategy_impact"] = strategy_section(layout, report, measured_all, stores)
    report["availability_matrix"] = matrix_section(report)
    report["acquisition_spec"] = acquisition_spec()
    return report


def strategy_section(
    layout: Layout, report: dict[str, Any], m: dict[str, dict[str, Any]], stores: dict[str, BarStore]
) -> list[dict[str, Any]]:
    from config import get_backtest_price_cache_dir

    cache_dir = get_backtest_price_cache_dir(layout.skill)
    sp = m["sp1500_compact"]
    comp = m["sp1500_compact:compact_eod"]
    cache = m["sp1500_compact:price_cache"]
    tm = read_json(layout.skill / "research" / "out" / "three_minds.json", {}) or {}
    tmu = read_json(layout.skill / "research" / "out" / "three_minds_us_all.json", {}) or {}
    legacy = (
        read_json(
            layout.skill
            / "validation_artifacts"
            / "multi_era_backtest_schwab_only_control_legacy_aug_sp1500_full.json",
            {},
        )
        or {}
    )
    probe = report["schwab_delisted_probe"]
    per = (read_json(layout.us_all / "build_summary.json", {}) or {}).get("per_code") or {}
    old_codes = sum(1 for c in per if c != c.upper() and c.upper() in stores["us_all_compact"])
    return [
        {
            "strategy": "backtest.py multi-era (sp1500 preset)",
            "inputs": f"BACKTEST_PRICE_CACHE_DIR={cache_dir or '(unset)'}; Schwab otherwise",
            "coverage_pct": cache["coverage_pct"],
            "coverage_basis": "configured price cache only, 2015 onward",
            "legacy_run_exclusions": [
                {"era": r.get("era"), "universe_size": r.get("universe_size"), "excluded": r.get("excluded_count")}
                for r in legacy.get("results") or []
            ],
            "schwab_delisted_probe": {k: probe.get(k) for k in ("status", "sample", "with_bars", "without_bars")},
            "effective_estimate_coverage_pct": (
                ((report.get("recovery") or {}).get("universes") or {})
                .get("sp1500_compact", {})
                .get("backtest_effective_estimate", {})
                .get("coverage_pct")
            ),
            "impact": "Historical members outside the small cache depend on Schwab, which largely lacks delisted histories; excluded_spells.csv names never enter the universe.",
        },
        {
            "strategy": "three_minds (sp1500 compact)",
            "inputs": "data/eodhd/compact/eod + membership_sp1500.csv + eps_facts.parquet",
            "coverage_pct": comp["coverage_pct"],
            "coverage_basis": "compact_eod against kept and excluded spells, 2015 onward",
            "stored_eps": tm.get("eps"),
            "impact": "Excluded spells and partial histories are absent; only three hand-listed distribution drops are handled.",
        },
        {
            "strategy": "three_minds_us_all / stage2_v2-v4 us_all",
            "inputs": "data/eodhd/us_all/compact + cik_map.csv + sec/sic.jsonl",
            "stored_meta": tmu.get("meta"),
            "stored_eps": tmu.get("eps"),
            "codes_with_lowercase_suffix": old_codes,
            "impact": "Names without a CIK get no SIC group or EPS; run_three_minds_us_all uppercases codes before a case-sensitive per_code lookup, dropping _old codes.",
        },
        {
            "strategy": "invented_edge_swarm",
            "inputs": "data/eodhd/compact + balance_facts.parquet",
            "coverage_pct": comp["coverage_pct"],
            "impact": "Same membership and price gaps as three_minds, plus balance-sheet fact gaps.",
        },
        {
            "strategy": "prediction_market overlay A/B",
            "inputs": "frozen 20-ticker universe + historical PM snapshots",
            "impact": "Real equity prediction markets begin around late 2025 and are sparse outside mega-cap tech.",
        },
        {
            "strategy": "all local stores combined (sp1500)",
            "coverage_pct": sp["coverage_pct"],
            "impact": "Upper bound on what existing local files can support without new data.",
        },
    ]


def matrix_section(report: dict[str, Any]) -> list[dict[str, Any]]:
    pit = report["membership"]["sp500_pit"]
    sp = report["membership"]["sp1500_compact"]
    ua = report["us_all"]
    rec = report.get("recovery") or {}
    has_rec = "universes" in rec
    rows = [
        {
            "dataset": "S&P 500 PIT membership prices",
            "source": "schwab_skill/data/sp500_pit_ticker_start_end.csv",
            "loaded": True,
            "coverage_pct": pit["research_window_exact_local"]["coverage_pct"],
            "full_history_coverage_pct": pit["full_history_exact_local"]["coverage_pct"],
            "status": "partial",
        },
        {
            "dataset": "S&P 1500 membership prices",
            "source": "data/eodhd/compact/membership_spells.csv + excluded_spells.csv",
            "loaded": True,
            "coverage_pct": sp["research_window_exact_local"]["coverage_pct"],
            "status": "partial",
        },
        {
            "dataset": "us_all daily bars",
            "source": "data/eodhd/us_all/compact",
            "loaded": ua["built_files"] > 0,
            "period": f"2009-01-01 to {ua['last_bar']}",
            "status": "partial_and_stale" if ua["sessions_behind_local_calendar"] else "partial",
        },
        {
            "dataset": "Historical security identifiers",
            "source": "data/eodhd/compact/ticker_map.parquet, cik_map.csv",
            "loaded": True,
            "status": "partial_no_validity_dates",
        },
        {
            "dataset": "Corporate actions",
            "source": "inferred from adjusted close; us_all/actions subset",
            "loaded": True,
            "status": "incomplete",
        },
        {
            "dataset": "Historical fundamentals",
            "source": "data/sec/*.parquet",
            "loaded": any(v.get("present") for v in report["fundamentals"]["files"].values()),
            "status": "partial",
        },
        {
            "dataset": "Russell 3000 membership",
            "source": "data/eodhd/compact/membership_russell3000.csv",
            "loaded": report["membership"]["russell3000"]["rows"] > 0,
            "status": "forward_only",
        },
    ]
    if has_rec:
        floor = rec["manifest"].get("history_floor")
        for uname, label in (("sp500_pit", "S&P 500 PIT"), ("sp1500_compact", "S&P 1500")):
            u = rec["universes"][uname]
            rows.append(
                {
                    "dataset": f"{label} prices with Sharadar recovery",
                    "source": "validation_artifacts/omega2/recovered/sharadar",
                    "loaded": True,
                    "period": f"{floor} onward",
                    "coverage_pct": u["after_alias_plus_sharadar"]["coverage_pct"],
                    "status": "recovered_sidecar_not_wired",
                }
            )
    return rows


def acquisition_spec() -> dict[str, Any]:
    return {
        "required_fields": {
            "security_master": [
                "permanent_id",
                "ticker_history",
                "name_history",
                "cusip",
                "figi",
                "isin",
                "cik",
                "exchange",
                "share_class",
                "security_type",
                "first_trade_date",
                "last_trade_date",
                "delist_reason",
            ],
            "daily_bars": [
                "permanent_id",
                "date",
                "open",
                "high",
                "low",
                "close_raw",
                "close_split_adjusted",
                "close_total_return",
                "volume",
                "adjustment_factor",
            ],
            "index_membership": [
                "index",
                "permanent_id",
                "ticker_at_time",
                "announcement_date",
                "effective_start",
                "effective_end",
                "weight",
            ],
            "corporate_actions": [
                "permanent_id",
                "ex_date",
                "announce_date",
                "type",
                "ratio",
                "cash_amount",
                "counterparty_id",
            ],
            "fundamentals": [
                "permanent_id",
                "fiscal_period_end",
                "filing_timestamp",
                "as_reported_values",
                "restatement_flag",
            ],
        },
        "historical_period": "1998-01-01 to present for S&P 500; 2010-01-01 to present for S&P 400/600 and all US common stocks",
        "identifier_requirements": "A permanent security id that survives ticker changes and reuse, with dated ticker-to-id mappings and a CIK crosswalk.",
        "corporate_action_requirements": "Explicit split, dividend, spin-off, merger, and ticker-change events so adjustments can be audited and recomputed.",
        "delisting_treatment": "Keep delisted securities with their final bars, delisting reason, and a delisting return or terminal value.",
        "point_in_time_requirements": "Membership by effective date with announcement date; fundamentals as originally reported keyed by filing timestamp; no backfilled restatements.",
        "licensing_constraints": "Confirm internal research use, storage, derived-output display, and any SaaS redistribution rights before purchase. Do not commit vendor data.",
        "integration_plan": [
            "Land vendor data in a versioned sidecar store keyed by permanent id.",
            "Build a dated ticker-to-id resolver and use it in sp1500_membership.py and the backtest cache loader.",
            "Reconcile against existing EODHD and Schwab bars on overlapping dates before switching.",
            "Gate backtests on measured member-session coverage per era.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_DIR / "data_coverage.json")
    parser.add_argument("--recover-sharadar", action="store_true")
    parser.add_argument(
        "--topup-sharadar", action="store_true", help="Fill fundamentals and missing prices in an existing sidecar"
    )
    parser.add_argument("--recover-pm", action="store_true")
    parser.add_argument(
        "--recover-integrity",
        action="store_true",
        help="Freeze the current integrity bundle, then rebuild Schwab history and Polymarket snapshots",
    )
    parser.add_argument("--probe-schwab", action="store_true")
    parser.add_argument("--budget-seconds", type=float, default=840.0)
    parser.add_argument("--no-report", action="store_true")
    parser.add_argument(
        "--bar-index-cache", type=Path, default=None, help="Optional pickle cache of loaded bar indexes"
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    layout = Layout()
    started = time.monotonic()

    def left(share: float) -> float:
        return max(30.0, min(args.budget_seconds * share, args.budget_seconds - (time.monotonic() - started)))

    if args.recover_integrity:
        end_day = latest_completed_session_day()
        m = recover_integrity_inputs(left(0.7), INTEGRITY_INPUT_DIR, end_day)
        LOG.info("Integrity recovery rows=%s end=%s", m["pm_rows"], m["end_date"])
    elif args.recover_pm:
        end_day = latest_completed_session_day()
        m = recover_pm(left(0.25), INTEGRITY_INPUT_DIR, end_day)
        LOG.info("PM recovery rows=%s", m["pm_rows"])
    if args.probe_schwab:
        spells, _ = load_spells(layout.compact / "membership_spells.csv")
        r = probe_schwab(spells, left(0.1), layout.recovery / "schwab_delisted_probe.json")
        LOG.info("Schwab probe %s", {k: v for k, v in r.items() if k != "rows"})
    if args.recover_sharadar:
        m = recover_sharadar(layout, left(1.0), layout.recovery / "sharadar")
        LOG.info("Sharadar recovery calls=%s", m["api_calls"])
    if args.topup_sharadar:
        root = layout.recovery / "sharadar"
        manifest = read_json(root / "manifest.json")
        if not manifest:
            raise SystemExit("No Sharadar sidecar to top up")
        manifest["fundamentals_backup"] = backup_existing(root / "fundamentals_arq.parquet")
        fill_sharadar_securities(SharadarClient(SKILL_DIR, Deadline(left(1.0))), layout, root, manifest)
    if args.no_report:
        return 0
    report = build_report(layout, args.bar_index_cache)
    integrity = read_json(INTEGRITY_INPUT_DIR / "manifest.json")
    report["data_integrity_inputs"] = integrity or {"status": "absent"}
    runs = sorted((SKILL_DIR / "validation_artifacts").glob("data_integrity_omega2_*.json"))
    if runs:
        latest = read_json(runs[-1], {}) or {}
        report["data_integrity_latest_run"] = {
            "artifact": rel(runs[-1]),
            **{
                k: latest.get(k)
                for k in (
                    "status",
                    "passed",
                    "skipped",
                    "start_date",
                    "end_date",
                    "gate_failures",
                    "history_coverage",
                    "pm_coverage",
                )
            },
        }
    write_json(args.out, report)
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
