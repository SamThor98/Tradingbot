"""Read-only Pillar 1 capital-flow universe scanner.

Reads local daily OHLCV parquet caches only. Never fetches paid data, never
opens a broker session, and never places orders. Snapshots are written to a
local JSON path that must stay out of git.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import stat
import tempfile
import threading
import time as time_mod
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

LOG = logging.getLogger(__name__)

SCHEMA_ID = "capital_flow_scan_v1"
SCANNER_VERSION = "capital_flow_scan_v1"
SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_DIR.parent
CHICAGO = ZoneInfo("America/Chicago")

MIN_BARS = 60
HOLD_SESSIONS = 5
PIVOT_WING = 3
SHALLOW_PULLBACK = 0.03
HEAVY_UP_MULT = 1.5
TINY_UNIVERSE = 8
SCAN_CHUNK_SIZE = 32
SNAPSHOT_MEMO_TTL_SEC = 15.0
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FILE_ATTRIBUTE_REPARSE_POINT = 0x400

BLACKOUT_START = time(15, 0)
BLACKOUT_END_EXCLUSIVE = time(16, 46)
NIGHTLY_AFTER = time(18, 0)

DEFAULT_COMPACT_RELATIVE = Path("data") / "eodhd" / "compact"
DEFAULT_OUTPUT_NAME = "capital_flow_scan_latest.json"
STATE_NAME = "capital_flow_scan_state.json"
CACHE_NAME = ".capital_flow_scan_cache.json"

_SNAPSHOT_LOCK = threading.Lock()
_SNAPSHOT_MEMO: dict[str, Any] = {
    "path": None,
    "mtime_ns": None,
    "size": None,
    "stored_at": 0.0,
    "payload": None,
    "hits": 0,
    "misses": 0,
}

CAVEATS: tuple[str, ...] = (
    "Read-only local daily bars. Not a trade recommendation.",
    "Pillar 1 scores rank capital-flow evidence; they do not place orders.",
    "Missing cache files stay missing. Paid data is never fetched.",
)


def chicago_now(now: datetime | None = None) -> datetime:
    current = now or datetime.now(CHICAGO)
    if current.tzinfo is None:
        current = current.replace(tzinfo=CHICAGO)
    return current.astimezone(CHICAGO)


def in_close_blackout(now: datetime | None = None) -> bool:
    """True during 3:00-4:45 PM America/Chicago, inclusive of the 4:45 PM minute."""
    current = chicago_now(now)
    clock = current.timetz().replace(tzinfo=None)
    return BLACKOUT_START <= clock < BLACKOUT_END_EXCLUSIVE


def nightly_window_open(now: datetime | None = None) -> bool:
    """Nightly scans run after 6:00 PM CT and never during the close blackout."""
    current = chicago_now(now)
    if in_close_blackout(current):
        return False
    clock = current.timetz().replace(tzinfo=None)
    return clock >= NIGHTLY_AFTER


def parse_iso_as_of(value: str | date | datetime | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not ISO_DATE_RE.fullmatch(text):
        return None
    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == text else None


def compact_dir_from_env(override: str | Path | None = None) -> Path | None:
    raw = override if override not in (None, "") else os.environ.get("CAPITAL_FLOW_SCAN_COMPACT_DIR")
    if raw not in (None, ""):
        path = Path(str(raw))
        return path if path.is_dir() else None
    trusted = (REPO_ROOT / DEFAULT_COMPACT_RELATIVE).resolve()
    return trusted if trusted.is_dir() else None


def price_cache_dir_from_env(override: str | Path | None = None) -> Path | None:
    raw = override if override not in (None, "") else os.environ.get("CAPITAL_FLOW_SCAN_PRICE_CACHE_DIR")
    if raw not in (None, ""):
        path = Path(str(raw))
        return path if path.is_dir() else None
    default = SKILL_DIR / "price_cache"
    return default if default.is_dir() else None


def output_path_from_env(override: str | Path | None = None) -> Path:
    raw = override if override not in (None, "") else os.environ.get("CAPITAL_FLOW_SCAN_OUTPUT_PATH")
    if raw not in (None, ""):
        return Path(str(raw))
    return SKILL_DIR / "data" / DEFAULT_OUTPUT_NAME


def state_path_for(output_path: Path) -> Path:
    return output_path.with_name(STATE_NAME)


def cache_path_from_env(
    override: str | Path | None = None,
    output_path: str | Path | None = None,
) -> Path:
    raw = override if override not in (None, "") else os.environ.get("CAPITAL_FLOW_SCAN_CACHE_PATH")
    if raw not in (None, ""):
        return Path(str(raw))
    target = Path(output_path) if output_path not in (None, "") else output_path_from_env()
    return target.with_name(CACHE_NAME)


def clear_snapshot_memo() -> None:
    with _SNAPSHOT_LOCK:
        _SNAPSHOT_MEMO["path"] = None
        _SNAPSHOT_MEMO["mtime_ns"] = None
        _SNAPSHOT_MEMO["size"] = None
        _SNAPSHOT_MEMO["stored_at"] = 0.0
        _SNAPSHOT_MEMO["payload"] = None
        _SNAPSHOT_MEMO["hits"] = 0
        _SNAPSHOT_MEMO["misses"] = 0


def snapshot_memo_stats() -> dict[str, int]:
    with _SNAPSHOT_LOCK:
        return {"hits": int(_SNAPSHOT_MEMO["hits"]), "misses": int(_SNAPSHOT_MEMO["misses"])}


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _positive(value: Any) -> float | None:
    number = _finite(value)
    if number is None or number <= 0:
        return None
    return number


def _parse_bar_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    if len(text) >= 10 and ISO_DATE_RE.fullmatch(text[:10]) and (len(text) == 10 or text[10] in {" ", "T"}):
        try:
            parsed = date.fromisoformat(text[:10])
        except ValueError:
            return None
        return parsed if parsed.isoformat() == text[:10] else None
    return None


def _normalize_ticker(value: Any) -> str:
    symbol = str(value or "").strip().upper()
    if "\x00" in symbol or "/" in symbol or "\\" in symbol or ".." in symbol:
        return ""
    return symbol if TICKER_RE.fullmatch(symbol) else ""


def _is_reparse_or_symlink(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
        info = path.lstat()
    except OSError:
        return False
    attributes = int(getattr(info, "st_file_attributes", 0) or 0)
    return bool(attributes & FILE_ATTRIBUTE_REPARSE_POINT)


def _is_regular_file(path: Path) -> bool:
    try:
        if _is_reparse_or_symlink(path):
            return False
        mode = path.lstat().st_mode
    except OSError:
        return False
    return stat.S_ISREG(mode)


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f"{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        Path(tmp_name).replace(path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def load_ohlcv_bars(path: Path, as_of: date | None = None) -> list[dict[str, Any]]:
    """Load dated OHLCV rows from a local parquet file. Unreadable files return []."""
    try:
        import pandas as pd
    except Exception as exc:  # pragma: no cover - pandas is a project dependency
        LOG.warning("pandas unavailable for capital-flow scan: %s", exc)
        return []
    try:
        frame = pd.read_parquet(path)
    except Exception as exc:
        LOG.warning("Unreadable capital-flow cache %s: %s", path.name, exc)
        return []
    if frame is None or frame.empty:
        return []
    frame = frame.copy()
    frame.columns = [str(col).strip() for col in frame.columns]
    lower = {str(col).strip().lower(): col for col in frame.columns}
    if "date" not in lower and "datetime" not in lower:
        frame = frame.reset_index()
        frame.columns = [str(col).strip() for col in frame.columns]
        lower = {str(col).strip().lower(): col for col in frame.columns}
    date_col = lower.get("date") or lower.get("datetime") or frame.columns[0]
    needed = ("open", "high", "low", "close", "volume")
    if any(name not in lower for name in needed):
        return []
    by_date: dict[str, dict[str, Any]] = {}
    for idx in range(len(frame)):
        stamp = _parse_bar_date(frame.iloc[idx][date_col])
        if stamp is None:
            continue
        if as_of is not None and stamp > as_of:
            continue
        open_px = _positive(frame.iloc[idx][lower["open"]])
        high_px = _positive(frame.iloc[idx][lower["high"]])
        low_px = _positive(frame.iloc[idx][lower["low"]])
        close_px = _positive(frame.iloc[idx][lower["close"]])
        volume = _finite(frame.iloc[idx][lower["volume"]])
        if open_px is None or high_px is None or low_px is None or close_px is None or volume is None or volume < 0:
            continue
        if high_px < low_px:
            continue
        if not (low_px <= open_px <= high_px and low_px <= close_px <= high_px):
            continue
        key = stamp.isoformat()
        by_date[key] = {
            "date": stamp,
            "open": open_px,
            "high": high_px,
            "low": low_px,
            "close": close_px,
            "volume": volume,
        }
    bars = [by_date[key] for key in sorted(by_date)]
    return bars


def _window(bars: list[dict[str, Any]], length: int) -> list[dict[str, Any]]:
    if length <= 0:
        return []
    return bars[-length:] if len(bars) >= length else list(bars)


def _avg(values: list[float]) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)


def _up_down_volume_ratio(bars: list[dict[str, Any]], length: int) -> float | None:
    window = _window(bars, length + 1)
    if len(window) < 2:
        return None
    up = 0.0
    down = 0.0
    start = max(1, len(window) - length)
    for idx in range(start, len(window)):
        prev_close = window[idx - 1]["close"]
        close = window[idx]["close"]
        volume = window[idx]["volume"]
        if close > prev_close:
            up += volume
        elif close < prev_close:
            down += volume
    if down <= 0:
        return None if up <= 0 else 99.0
    return up / down


def _volume_stats(bars: list[dict[str, Any]]) -> dict[str, float | int | None]:
    avg_50 = _avg([bar["volume"] for bar in _window(bars, 50)])
    last_20 = bars[-21:] if len(bars) >= 21 else bars
    up_vols: list[float] = []
    heavy = 0
    if len(last_20) >= 2:
        for idx in range(1, len(last_20)):
            if last_20[idx]["close"] > last_20[idx - 1]["close"]:
                up_vols.append(last_20[idx]["volume"])
                if avg_50 and last_20[idx]["volume"] >= HEAVY_UP_MULT * avg_50:
                    heavy += 1
    avg_up = _avg(up_vols)
    up_vs = None if avg_50 in (None, 0) or avg_up is None else avg_up / avg_50
    return {
        "avg_volume_50d": avg_50,
        "up_vol_vs_50d_avg": up_vs,
        "heavy_up_days_20d": heavy,
    }


def _accum_dist(bars: list[dict[str, Any]], length: int) -> tuple[int, int]:
    window = bars[-(length + 1) :] if len(bars) >= length + 1 else bars
    accum = 0
    dist = 0
    for idx in range(1, len(window)):
        prev = window[idx - 1]
        cur = window[idx]
        if cur["close"] > prev["close"] and cur["volume"] > prev["volume"]:
            accum += 1
        elif cur["close"] < prev["close"] and cur["volume"] > prev["volume"]:
            dist += 1
    return accum, dist


def _pivot_highs(bars: list[dict[str, Any]], wing: int = PIVOT_WING) -> list[tuple[int, float]]:
    pivots: list[tuple[int, float]] = []
    if len(bars) < wing * 2 + 1:
        return pivots
    last_confirmable = len(bars) - HOLD_SESSIONS - 1
    for idx in range(wing, min(len(bars) - wing, last_confirmable + 1)):
        high = bars[idx]["high"]
        left = [bars[j]["high"] for j in range(idx - wing, idx)]
        right = [bars[j]["high"] for j in range(idx + 1, idx + wing + 1)]
        if high >= max(left) and high > max(right):
            pivots.append((idx, high))
    return pivots


def _avg_volume_through(bars: list[dict[str, Any]], idx: int, length: int = 50) -> float:
    """50-day average volume as of ``idx``, using only bars available that session."""
    start = max(0, idx - length + 1)
    return _avg([bars[j]["volume"] for j in range(start, idx + 1)]) or 0.0


def detect_level_absorption(bars: list[dict[str, Any]]) -> dict[str, Any]:
    """Flag pivot/base highs broken on above-average volume that hold for N sessions."""
    empty: dict[str, Any] = {
        "absorbed_levels_count": 0,
        "top_absorbed_level": None,
        "ease_score": 0.0,
        "absorbed_levels": [],
    }
    if len(bars) < MIN_BARS:
        return empty
    absorbed: list[dict[str, Any]] = []
    seen_levels: set[float] = set()
    for pivot_idx, level in _pivot_highs(bars):
        rounded = round(level, 4)
        if rounded in seen_levels:
            continue
        breakout_idx = None
        breakout_avg = 0.0
        search_end = len(bars) - HOLD_SESSIONS
        for idx in range(pivot_idx + 1, search_end):
            bar = bars[idx]
            avg_then = _avg_volume_through(bars, idx)
            if bar["close"] > level and (avg_then <= 0 or bar["volume"] > avg_then):
                breakout_idx = idx
                breakout_avg = avg_then
                break
        if breakout_idx is None:
            continue
        hold = bars[breakout_idx : breakout_idx + HOLD_SESSIONS + 1]
        if len(hold) < HOLD_SESSIONS + 1:
            continue
        if any(item["close"] < level for item in hold):
            continue
        min_low = min(item["low"] for item in hold)
        if min_low < level * (1.0 - SHALLOW_PULLBACK):
            continue
        seen_levels.add(rounded)
        thrust = (hold[0]["close"] / level) - 1.0
        pullback = 0.0 if level <= 0 else max(0.0, (level - min_low) / level)
        vol_ratio = 0.0 if breakout_avg <= 0 else hold[0]["volume"] / breakout_avg
        absorbed.append(
            {
                "level": level,
                "breakout_date": hold[0]["date"].isoformat(),
                "hold_sessions": HOLD_SESSIONS,
                "min_low": min_low,
                "thrust": thrust,
                "pullback": pullback,
                "volume_ratio": vol_ratio,
            }
        )
    if not absorbed:
        return empty
    ease_parts = []
    for item in absorbed:
        hold_pts = 40.0
        shallow_pts = max(0.0, 30.0 * (1.0 - min(1.0, item["pullback"] / SHALLOW_PULLBACK)))
        vol_pts = min(30.0, 15.0 * max(0.0, item["volume_ratio"] - 1.0) + 15.0)
        ease_parts.append(min(100.0, hold_pts + shallow_pts + vol_pts))
    top = max(item["level"] for item in absorbed)
    return {
        "absorbed_levels_count": len(absorbed),
        "top_absorbed_level": top,
        "ease_score": round(sum(ease_parts) / len(ease_parts), 2),
        "absorbed_levels": absorbed,
    }


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _scale(value: float | None, low: float, high: float) -> float:
    if value is None or high <= low:
        return 0.0
    return _clamp((value - low) / (high - low), 0.0, 1.0)


def composite_flow_score(metrics: dict[str, Any]) -> tuple[float, int]:
    ratio_20 = metrics.get("up_down_vol_ratio_20d")
    ratio_50 = metrics.get("up_down_vol_ratio_50d")
    up_vs = metrics.get("up_vol_vs_50d_avg")
    heavy = float(metrics.get("heavy_up_days_20d") or 0)
    accum_20 = float(metrics.get("accum_days_20d") or 0)
    dist_20 = float(metrics.get("dist_days_20d") or 0)
    accum_50 = float(metrics.get("accum_days_50d") or 0)
    dist_50 = float(metrics.get("dist_days_50d") or 0)
    ease = float(metrics.get("ease_score") or 0.0)
    absorbed = float(metrics.get("absorbed_levels_count") or 0)

    ratio_pts = 20.0 * (0.6 * _scale(ratio_20, 0.6, 2.0) + 0.4 * _scale(ratio_50, 0.6, 2.0))
    up_pts = 15.0 * _scale(up_vs, 0.8, 1.8)
    heavy_pts = 10.0 * _scale(heavy, 0.0, 5.0)
    net_20 = accum_20 - dist_20
    net_50 = accum_50 - dist_50
    accum_pts = 20.0 * (0.6 * _scale(net_20, -6.0, 8.0) + 0.4 * _scale(net_50, -10.0, 12.0))
    ease_pts = 25.0 * _scale(ease, 0.0, 100.0) + min(10.0, absorbed * 3.0)
    score = _clamp(ratio_pts + up_pts + heavy_pts + accum_pts + ease_pts, 0.0, 100.0)
    if score >= 80:
        pillar = 5
    elif score >= 60:
        pillar = 4
    elif score >= 40:
        pillar = 3
    elif score >= 20:
        pillar = 2
    else:
        pillar = 1
    return round(score, 2), pillar


def score_bars(ticker: str, bars: list[dict[str, Any]]) -> dict[str, Any] | None:
    if len(bars) < MIN_BARS:
        return None
    vol = _volume_stats(bars)
    accum_20, dist_20 = _accum_dist(bars, 20)
    accum_50, dist_50 = _accum_dist(bars, 50)
    absorption = detect_level_absorption(bars)
    metrics: dict[str, Any] = {
        "ticker": ticker,
        "as_of": bars[-1]["date"].isoformat(),
        "bars": len(bars),
        "up_down_vol_ratio_20d": _round_or_none(_up_down_volume_ratio(bars, 20)),
        "up_down_vol_ratio_50d": _round_or_none(_up_down_volume_ratio(bars, 50)),
        "up_vol_vs_50d_avg": _round_or_none(vol["up_vol_vs_50d_avg"]),
        "heavy_up_days_20d": int(vol["heavy_up_days_20d"] or 0),
        "accum_days_20d": accum_20,
        "dist_days_20d": dist_20,
        "accum_days_50d": accum_50,
        "dist_days_50d": dist_50,
        "absorbed_levels_count": absorption["absorbed_levels_count"],
        "top_absorbed_level": _round_or_none(absorption["top_absorbed_level"]),
        "ease_score": absorption["ease_score"],
        "price_only": True,
        "promotion": False,
        "places_order": False,
    }
    closes = [_finite(b.get("close")) for b in bars]
    last_close = closes[-1] if closes else None
    prev_close = closes[-2] if len(closes) >= 2 else None
    change_pct = None
    if last_close is not None and prev_close is not None and prev_close > 0:
        change_pct = round(((last_close / prev_close) - 1.0) * 100.0, 2)
    ret_20d_pct = None
    if len(closes) >= 21 and last_close is not None and closes[-21] is not None and closes[-21] > 0:
        ret_20d_pct = round(((last_close / closes[-21]) - 1.0) * 100.0, 2)
    stage2 = None
    if len(closes) >= 200 and last_close is not None:
        c50 = [c for c in closes[-50:] if c is not None]
        c150 = [c for c in closes[-150:] if c is not None]
        c200 = [c for c in closes[-200:] if c is not None]
        highs = [_finite(b.get("high")) or _finite(b.get("close")) for b in bars[-252:]]
        valid_highs = [h for h in highs if h is not None]
        if len(c50) == 50 and len(c150) == 150 and len(c200) == 200 and valid_highs:
            sma50 = sum(c50) / 50.0
            sma150 = sum(c150) / 150.0
            sma200 = sum(c200) / 200.0
            stage2 = bool(last_close > sma50 > sma150 > sma200 and last_close >= 0.75 * max(valid_highs))
    metrics["last_close"] = _round_or_none(last_close)
    metrics["change_pct"] = change_pct
    metrics["ret_20d_pct"] = ret_20d_pct
    metrics["stage2"] = stage2
    flow_score, pillar = composite_flow_score(metrics)
    metrics["flow_score"] = flow_score
    metrics["pillar1_score"] = pillar
    return metrics


def _round_or_none(value: Any, digits: int = 4) -> float | None:
    number = _finite(value)
    if number is None:
        return None
    return round(number, digits)


def score_ticker_job(job: dict[str, Any]) -> dict[str, Any] | None:
    """Top-level worker for Windows spawn. Safe to pickle."""
    ticker = _normalize_ticker(job.get("ticker"))
    path = Path(str(job.get("path") or ""))
    as_of = parse_iso_as_of(job.get("as_of"))
    if not ticker or not _is_regular_file(path):
        return None
    bars = load_ohlcv_bars(path, as_of=as_of)
    return score_bars(ticker, bars)


def score_ticker_batch(jobs: list[dict[str, Any]]) -> list[dict[str, Any] | None]:
    """Score a chunk of tickers in one process to cut Windows spawn IPC."""
    return [score_ticker_job(job) for job in jobs]


def _iter_parquet_files(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    files: list[Path] = []
    for name in names:
        if not name.lower().endswith(".parquet"):
            continue
        path = folder / name
        if _is_regular_file(path):
            files.append(path)
    return files


def discover_universe(
    compact_dir: Path | None,
    price_cache_dir: Path | None,
) -> list[dict[str, str]]:
    """Return unique tickers and local parquet paths. Compact files win over price_cache."""
    found: dict[str, str] = {}

    def _ingest(folder: Path | None) -> None:
        if folder is None:
            return
        for path in _iter_parquet_files(folder):
            ticker = _normalize_ticker(path.stem)
            if not ticker or ticker in found:
                continue
            found[ticker] = str(path)

    if compact_dir is not None:
        eod = compact_dir / "eod"
        extra = compact_dir / "eod_extra"
        if eod.is_dir() or extra.is_dir():
            _ingest(eod)
            _ingest(extra)
        else:
            _ingest(compact_dir)
    _ingest(price_cache_dir)
    return [{"ticker": ticker, "path": found[ticker]} for ticker in sorted(found)]


def _resolve_workers(requested: int | None, universe_size: int) -> int:
    if requested is None:
        env_raw = (os.environ.get("CAPITAL_FLOW_SCAN_WORKERS") or "").strip()
        requested = int(env_raw) if env_raw.isdigit() else (os.cpu_count() or 1)
    workers = max(1, int(requested))
    if workers == 1 or universe_size <= TINY_UNIVERSE:
        return 1
    cpu = os.cpu_count() or 1
    return max(1, min(workers, cpu, universe_size))


def _chunk_jobs(jobs: list[dict[str, Any]], size: int = SCAN_CHUNK_SIZE) -> list[list[dict[str, Any]]]:
    chunk = max(25, min(int(size), 50))
    return [jobs[idx : idx + chunk] for idx in range(0, len(jobs), chunk)]


def _file_fingerprint(path: Path) -> tuple[int, int] | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    return int(stat.st_mtime_ns), int(stat.st_size)


def _cache_entry_key(ticker: str, as_of: str | None) -> str:
    return f"{ticker}|{as_of or ''}"


def _empty_scan_cache() -> dict[str, Any]:
    return {"scanner_version": SCANNER_VERSION, "entries": {}}


def _read_scan_cache(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return _empty_scan_cache()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Capital-flow scan cache unreadable: %s", exc)
        return _empty_scan_cache()
    if not isinstance(payload, dict):
        return _empty_scan_cache()
    if str(payload.get("scanner_version") or "") != SCANNER_VERSION:
        return _empty_scan_cache()
    entries = payload.get("entries")
    if not isinstance(entries, dict):
        return _empty_scan_cache()
    return {"scanner_version": SCANNER_VERSION, "entries": entries}


def _write_scan_cache(path: Path, cache: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(cache, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def _cache_lookup(
    cache: dict[str, Any],
    *,
    ticker: str,
    as_of: str | None,
    fingerprint: tuple[int, int] | None,
) -> tuple[bool, dict[str, Any] | None]:
    if fingerprint is None:
        return False, None
    entries = cache.get("entries")
    if not isinstance(entries, dict):
        return False, None
    entry = entries.get(_cache_entry_key(ticker, as_of))
    if not isinstance(entry, dict):
        return False, None
    mtime_ns, size = fingerprint
    if int(entry.get("mtime_ns") or -1) != mtime_ns or int(entry.get("size") or -1) != size:
        return False, None
    if str(entry.get("scanner_version") or "") != SCANNER_VERSION:
        return False, None
    row = entry.get("row")
    if row is None:
        return True, None
    if not isinstance(row, dict):
        return False, None
    # Rows cached before score_bars() recorded stage and the 20-day return
    # must be rescored so the next saved scan persists those fields.
    if "stage2" not in row or "ret_20d_pct" not in row:
        return False, None
    copied = dict(row)
    copied.pop("rank", None)
    return True, copied


def _cache_store(
    cache: dict[str, Any],
    *,
    ticker: str,
    as_of: str | None,
    fingerprint: tuple[int, int] | None,
    row: dict[str, Any] | None,
) -> None:
    if fingerprint is None:
        return
    entries = cache.setdefault("entries", {})
    if not isinstance(entries, dict):
        cache["entries"] = {}
        entries = cache["entries"]
    stored = None if row is None else {key: value for key, value in row.items() if key != "rank"}
    mtime_ns, size = fingerprint
    entries[_cache_entry_key(ticker, as_of)] = {
        "ticker": ticker,
        "as_of": as_of,
        "mtime_ns": mtime_ns,
        "size": size,
        "scanner_version": SCANNER_VERSION,
        "row": stored,
    }


def _score_jobs(jobs: list[dict[str, Any]], workers: int) -> list[dict[str, Any] | None]:
    if not jobs:
        return []
    if workers <= 1:
        return [score_ticker_job(job) for job in jobs]
    cpu = os.cpu_count() or 1
    # Default full-universe scans use every core; explicit --workers stays honored.
    pool_workers = cpu if int(workers) >= cpu else max(1, min(int(workers), cpu))
    chunks = _chunk_jobs(jobs)
    scored: list[dict[str, Any] | None] = []
    with ProcessPoolExecutor(max_workers=pool_workers) as pool:
        for batch in pool.map(score_ticker_batch, chunks):
            scored.extend(batch)
    return scored


def _score_jobs_cached(
    jobs: list[dict[str, Any]],
    workers: int,
    *,
    cache_path: Path | None,
    use_disk_cache: bool,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    stats = {"cache_hits": 0, "cache_misses": 0}
    cache = _read_scan_cache(cache_path) if use_disk_cache and cache_path is not None else _empty_scan_cache()
    hits: list[dict[str, Any]] = []
    miss_jobs: list[dict[str, Any]] = []
    fingerprints: dict[str, tuple[int, int] | None] = {}
    as_of_by_ticker: dict[str, str | None] = {}
    for job in jobs:
        ticker = _normalize_ticker(job.get("ticker"))
        as_of = job.get("as_of")
        as_of_text = str(as_of) if as_of not in (None, "") else None
        path = Path(str(job.get("path") or ""))
        fingerprint = _file_fingerprint(path)
        fingerprints[ticker] = fingerprint
        as_of_by_ticker[ticker] = as_of_text
        if use_disk_cache:
            hit, row = _cache_lookup(cache, ticker=ticker, as_of=as_of_text, fingerprint=fingerprint)
            if hit:
                stats["cache_hits"] += 1
                if row is not None:
                    hits.append(row)
                continue
        stats["cache_misses"] += 1
        miss_jobs.append(job)
    miss_workers = 1 if not miss_jobs else _resolve_workers(workers, len(miss_jobs))
    miss_rows = _score_jobs(miss_jobs, miss_workers)
    scored_by_ticker: dict[str, dict[str, Any] | None] = {}
    for job, row in zip(miss_jobs, miss_rows, strict=True):
        ticker = _normalize_ticker(job.get("ticker"))
        scored_by_ticker[ticker] = row
        if use_disk_cache:
            _cache_store(
                cache,
                ticker=ticker,
                as_of=as_of_by_ticker.get(ticker),
                fingerprint=fingerprints.get(ticker),
                row=row,
            )
    if use_disk_cache and cache_path is not None and miss_jobs:
        try:
            cache["scanner_version"] = SCANNER_VERSION
            _write_scan_cache(cache_path, cache)
        except OSError as exc:
            LOG.warning("Capital-flow scan cache write failed: %s", exc)
    rows = list(hits)
    for row in scored_by_ticker.values():
        if row is not None:
            rows.append(row)
    return rows, stats


MAX_STALE_TRADING_DAYS = 5


def fresh_scan_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep rows at most five NYSE sessions behind the newest scored bar."""
    from core.providers.market_provider import is_session

    if not rows:
        return []
    dates = [_parse_bar_date(row.get("as_of")) for row in rows]
    valid = [day for day in dates if day is not None]
    if not valid:
        return []
    newest = max(valid)
    cutoff = newest
    sessions = 0
    while sessions < MAX_STALE_TRADING_DAYS:
        cutoff -= timedelta(days=1)
        if is_session(cutoff):
            sessions += 1
    return [row for row, day in zip(rows, dates, strict=True) if day is not None and day >= cutoff]


def rank_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ranked = sorted(
        rows,
        key=lambda row: (
            -int(row.get("pillar1_score") or 0),
            -float(row.get("flow_score") or 0.0),
            str(row.get("ticker") or ""),
        ),
    )
    for idx, row in enumerate(ranked, start=1):
        row["rank"] = idx
    return ranked


def empty_snapshot(*, reason: str = "unrun") -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "status": "unrun" if reason == "unrun" else reason,
        "reason": reason,
        "as_of": None,
        "generated_at": None,
        "universe_count": 0,
        "scored_count": 0,
        "workers": 0,
        "rows": [],
        "price_only": True,
        "promotion": False,
        "places_order": False,
        "source": "local_compact_cache",
        "caveats": list(CAVEATS),
    }


def filter_snapshot(
    snapshot: dict[str, Any],
    *,
    limit: int | None = None,
    min_score: float | None = None,
    ticker: str | None = None,
) -> dict[str, Any]:
    rows = list(snapshot.get("rows") or [])
    if ticker:
        symbol = _normalize_ticker(ticker)
        rows = [row for row in rows if symbol and str(row.get("ticker") or "") == symbol]
    if min_score is not None:
        rows = [row for row in rows if float(row.get("flow_score") or 0.0) >= float(min_score)]
    if limit is not None:
        cap = max(1, min(int(limit), 500))
        rows = rows[:cap]
    out = dict(snapshot)
    out["rows"] = rows
    out["filtered_count"] = len(rows)
    return out


def _copy_snapshot(payload: dict[str, Any]) -> dict[str, Any]:
    copied = dict(payload)
    rows = payload.get("rows")
    copied["rows"] = [dict(row) if isinstance(row, dict) else row for row in rows] if isinstance(rows, list) else []
    caveats = payload.get("caveats")
    if isinstance(caveats, list):
        copied["caveats"] = list(caveats)
    return copied


def _read_snapshot_file(target: Path) -> dict[str, Any]:
    if not target.is_file():
        return empty_snapshot(reason="unrun")
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Capital-flow snapshot unreadable: %s", exc)
        return empty_snapshot(reason="unreadable")
    if not isinstance(payload, dict):
        return empty_snapshot(reason="invalid")
    payload.setdefault("schema_id", SCHEMA_ID)
    payload.setdefault("rows", [])
    payload.setdefault("price_only", True)
    payload.setdefault("promotion", False)
    payload.setdefault("places_order", False)
    payload.setdefault("caveats", list(CAVEATS))
    return payload


def load_latest_snapshot(path: Path | None = None) -> dict[str, Any]:
    target = path or output_path_from_env()
    fingerprint = _file_fingerprint(target)
    mtime_ns = fingerprint[0] if fingerprint is not None else None
    size = fingerprint[1] if fingerprint is not None else None
    now = time_mod.monotonic()
    key = str(target)
    with _SNAPSHOT_LOCK:
        memo_payload = _SNAPSHOT_MEMO.get("payload")
        age = now - float(_SNAPSHOT_MEMO.get("stored_at") or 0.0)
        if (
            isinstance(memo_payload, dict)
            and _SNAPSHOT_MEMO.get("path") == key
            and _SNAPSHOT_MEMO.get("mtime_ns") == mtime_ns
            and _SNAPSHOT_MEMO.get("size") == size
            and age <= SNAPSHOT_MEMO_TTL_SEC
        ):
            _SNAPSHOT_MEMO["hits"] = int(_SNAPSHOT_MEMO.get("hits") or 0) + 1
            return _copy_snapshot(memo_payload)
        _SNAPSHOT_MEMO["misses"] = int(_SNAPSHOT_MEMO.get("misses") or 0) + 1
    payload = _read_snapshot_file(target)
    with _SNAPSHOT_LOCK:
        _SNAPSHOT_MEMO["path"] = key
        _SNAPSHOT_MEMO["mtime_ns"] = mtime_ns
        _SNAPSHOT_MEMO["size"] = size
        _SNAPSHOT_MEMO["stored_at"] = time_mod.monotonic()
        _SNAPSHOT_MEMO["payload"] = _copy_snapshot(payload)
    return _copy_snapshot(payload)


def persist_snapshot(snapshot: dict[str, Any], path: Path | None = None) -> Path:
    target = path or output_path_from_env()
    _atomic_write_text(target, json.dumps(snapshot, indent=2, sort_keys=True))
    clear_snapshot_memo()
    return target


def run_scan(
    *,
    as_of: str | date | None = None,
    workers: int | None = None,
    top: int | None = None,
    compact_dir: str | Path | None = None,
    price_cache_dir: str | Path | None = None,
    output_path: str | Path | None = None,
    persist: bool = True,
    cache_path: str | Path | None = None,
    use_disk_cache: bool = True,
) -> dict[str, Any]:
    if as_of not in (None, ""):
        cutoff = parse_iso_as_of(as_of)
        if cutoff is None:
            raise ValueError("invalid_as_of")
    else:
        cutoff = None
    compact = compact_dir_from_env(compact_dir)
    cache = price_cache_dir_from_env(price_cache_dir)
    universe = discover_universe(compact, cache)
    jobs = [
        {"ticker": item["ticker"], "path": item["path"], "as_of": cutoff.isoformat() if cutoff else None}
        for item in universe
    ]
    worker_count = _resolve_workers(workers, len(jobs))
    resolved_output = Path(output_path) if output_path not in (None, "") else None
    resolved_cache = cache_path_from_env(cache_path, resolved_output) if use_disk_cache else None
    scored_rows, cache_stats = _score_jobs_cached(
        jobs,
        workers if workers is not None else worker_count,
        cache_path=resolved_cache,
        use_disk_cache=use_disk_cache,
    )
    fresh_rows = fresh_scan_rows(scored_rows)
    scored = rank_rows(fresh_rows)
    as_of_stamp = cutoff.isoformat() if cutoff else None
    if as_of_stamp is None and scored:
        as_of_stamp = max(str(row.get("as_of") or "") for row in scored) or None
    snapshot = {
        "schema_id": SCHEMA_ID,
        "scanner_version": SCANNER_VERSION,
        "status": "ok" if scored else "empty",
        "reason": None if scored else "no_scored_tickers",
        "as_of": as_of_stamp,
        "generated_at": datetime.now(CHICAGO).isoformat(timespec="seconds"),
        "universe_count": len(universe),
        "scored_count": len(scored),
        "stale_excluded_count": len(scored_rows) - len(fresh_rows),
        "workers": worker_count,
        "chunk_size": SCAN_CHUNK_SIZE,
        "cache_hits": cache_stats["cache_hits"],
        "cache_misses": cache_stats["cache_misses"],
        "rows": scored,
        "price_only": True,
        "promotion": False,
        "places_order": False,
        "source": "local_compact_cache",
        "compact_dir_configured": compact is not None,
        "caveats": list(CAVEATS),
    }
    if persist:
        persist_snapshot(snapshot, resolved_output)
    if top is not None:
        clipped = [dict(row) for row in scored[: max(1, int(top))]]
        for idx, row in enumerate(clipped, start=1):
            row["rank"] = idx
        snapshot = dict(snapshot)
        snapshot["rows"] = clipped
    return snapshot


def _read_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def tick_nightly_scan(
    skill_dir: Path | None = None,
    now_ct: datetime | None = None,
    *,
    force: bool = False,
) -> dict[str, Any]:
    """Safe read-only nightly hook. Never runs during 3:00-4:45 PM CT."""
    del skill_dir  # reserved for scheduler signature parity
    current = chicago_now(now_ct)
    if in_close_blackout(current):
        return {"skipped": True, "reason": "close_blackout"}
    if not force and not nightly_window_open(current):
        return {"skipped": True, "reason": "before_nightly_window"}
    if current.weekday() >= 5 and not force:
        return {"skipped": True, "reason": "weekend"}
    output = output_path_from_env()
    state_file = state_path_for(output)
    try:
        state = _read_state(state_file)
        day = current.date().isoformat()
        if not force and state.get("last_run_date") == day:
            return {"skipped": True, "reason": "already_ran", "last_run_date": day}
        snapshot = run_scan(persist=True)
        _atomic_write_text(
            state_file,
            json.dumps({"last_run_date": day, "generated_at": snapshot.get("generated_at")}, indent=2),
        )
    except Exception as exc:
        LOG.warning("Capital-flow nightly scan failed: %s", exc)
        return {"skipped": True, "reason": "scan_failed"}
    return {
        "skipped": False,
        "reason": None,
        "scored_count": snapshot.get("scored_count"),
        "as_of": snapshot.get("as_of"),
    }


def next_nightly_ct(now: datetime | None = None) -> str:
    current = chicago_now(now)
    candidate = current.replace(hour=18, minute=0, second=0, microsecond=0)
    if current >= candidate:
        candidate = candidate + timedelta(days=1)
    while candidate.weekday() >= 5:
        candidate = candidate + timedelta(days=1)
    return candidate.isoformat(timespec="minutes")


def _load_profile_sector(ticker: str) -> str | None:
    profile_path = Path.home() / ".tradingbot" / "platform_data" / "secdata" / "profile" / f"{ticker}.json"
    if not profile_path.is_file():
        return None
    try:
        payload = json.loads(profile_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        return None
    if not isinstance(payload, dict):
        return None
    desc = str(payload.get("sic_description") or payload.get("sic_division") or "").strip()
    return desc or None


def enrich_rows_with_market_context(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Enrich scanner rows with latest close, 1d change %, and SEC SIC sector from local stores."""
    if not rows:
        return rows
    need_prices = [
        str(r.get("ticker") or "").upper()
        for r in rows
        if r.get("ticker") and (r.get("last_close") is None or r.get("change_pct") is None)
    ]
    price_map: dict[str, tuple[float | None, float | None]] = {}
    duckdb_path = Path("C:/TB_data/datalayer/tb.duckdb")
    if need_prices and duckdb_path.is_file():
        try:
            import duckdb

            con = duckdb.connect(str(duckdb_path), read_only=True)
            try:
                placeholders = ",".join(["?"] * len(need_prices))
                sql = (
                    f"SELECT ticker, session_date, close FROM v_schwab_recent_prices "
                    f"WHERE ticker IN ({placeholders}) ORDER BY ticker, session_date DESC"
                )
                by_t: dict[str, list[float]] = {}
                for t, _dt, c in con.execute(sql, need_prices).fetchall():
                    val = _finite(c)
                    if val is None or val <= 0:
                        continue
                    lst = by_t.setdefault(str(t).upper(), [])
                    if len(lst) < 2:
                        lst.append(val)
                for t, vals in by_t.items():
                    last_c = round(vals[0], 4)
                    chg = round(((vals[0] / vals[1]) - 1.0) * 100.0, 2) if len(vals) >= 2 and vals[1] > 0 else None
                    price_map[t] = (last_c, chg)
            finally:
                con.close()
        except Exception:
            pass
    enriched: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        t = str(item.get("ticker") or "").upper()
        if t in price_map:
            last_c, chg = price_map[t]
            if item.get("last_close") is None and last_c is not None:
                item["last_close"] = last_c
            if item.get("change_pct") is None and chg is not None:
                item["change_pct"] = chg
        if not item.get("sector") and t:
            sec = _load_profile_sector(t)
            if sec:
                item["sector"] = sec
        enriched.append(item)
    _fill_stage_and_return(enriched)
    return enriched


_BAR_METRIC_MEMO: dict[str, tuple[tuple[int, int] | None, dict[str, Any]]] = {}


def _bar_path_for(ticker: str) -> Path | None:
    compact = compact_dir_from_env()
    candidates: list[Path] = []
    if compact is not None:
        candidates.extend([compact / "eod" / f"{ticker}.parquet", compact / "eod_extra" / f"{ticker}.parquet", compact / f"{ticker}.parquet"])
    price_cache = price_cache_dir_from_env()
    if price_cache is not None:
        candidates.append(price_cache / f"{ticker}.parquet")
    for path in candidates:
        if path.is_file():
            return path
    return None



def _load_ohlcv_bars_fast(path: Path, as_of: date | None = None) -> list[dict[str, Any]]:
    """Columnar read of local daily bars. Falls back to load_ohlcv_bars."""
    try:
        import pyarrow.parquet as pq

        table = pq.read_table(path)
        data = table.to_pydict()
    except Exception:
        return load_ohlcv_bars(path, as_of=as_of)
    lower = {str(col).strip().lower(): col for col in data}
    date_col = lower.get("date") or lower.get("datetime")
    needed = ("open", "high", "low", "close", "volume")
    if date_col is None or any(name not in lower for name in needed):
        return load_ohlcv_bars(path, as_of=as_of)
    by_date: dict[str, dict[str, Any]] = {}
    dates = data[date_col]
    opens = data[lower["open"]]
    highs = data[lower["high"]]
    lows = data[lower["low"]]
    closes = data[lower["close"]]
    volumes = data[lower["volume"]]
    for idx in range(len(dates)):
        stamp = _parse_bar_date(dates[idx])
        if stamp is None:
            continue
        if as_of is not None and stamp > as_of:
            continue
        open_px = _positive(opens[idx])
        high_px = _positive(highs[idx])
        low_px = _positive(lows[idx])
        close_px = _positive(closes[idx])
        volume = _finite(volumes[idx])
        if open_px is None or high_px is None or low_px is None or close_px is None or volume is None or volume < 0:
            continue
        if high_px < low_px:
            continue
        if not (low_px <= open_px <= high_px and low_px <= close_px <= high_px):
            continue
        by_date[stamp.isoformat()] = {
            "date": stamp,
            "open": open_px,
            "high": high_px,
            "low": low_px,
            "close": close_px,
            "volume": volume,
        }
    return [by_date[key] for key in sorted(by_date)]



def _stage_and_return_from_bars(bars: list[dict[str, Any]]) -> dict[str, Any]:
    """Same stage2 and ret_20d_pct rules as score_bars(), without the flow-score work."""
    if len(bars) < MIN_BARS:
        return {}
    closes = [_finite(b.get("close")) for b in bars]
    last_close = closes[-1] if closes else None
    ret_20d_pct = None
    if len(closes) >= 21 and last_close is not None and closes[-21] is not None and closes[-21] > 0:
        ret_20d_pct = round(((last_close / closes[-21]) - 1.0) * 100.0, 2)
    stage2 = None
    if len(closes) >= 200 and last_close is not None:
        c50 = [c for c in closes[-50:] if c is not None]
        c150 = [c for c in closes[-150:] if c is not None]
        c200 = [c for c in closes[-200:] if c is not None]
        highs = [_finite(b.get("high")) or _finite(b.get("close")) for b in bars[-252:]]
        valid_highs = [h for h in highs if h is not None]
        if len(c50) == 50 and len(c150) == 150 and len(c200) == 200 and valid_highs:
            sma50 = sum(c50) / 50.0
            sma150 = sum(c150) / 150.0
            sma200 = sum(c200) / 200.0
            stage2 = bool(last_close > sma50 > sma150 > sma200 and last_close >= 0.75 * max(valid_highs))
    return {"stage2": stage2, "ret_20d_pct": ret_20d_pct}


def _fill_stage_and_return(rows: list[dict[str, Any]]) -> None:
    """Read-only recompute of stage2 and ret_20d_pct for saved rows scored before score_bars() added them."""
    for item in rows:
        if "stage2" in item and "ret_20d_pct" in item:
            continue
        ticker = str(item.get("ticker") or "").upper()
        if not ticker:
            continue
        path = _bar_path_for(ticker)
        if path is None:
            continue
        fingerprint = _file_fingerprint(path)
        memo = _BAR_METRIC_MEMO.get(ticker)
        if memo is not None and memo[0] == fingerprint:
            metrics = memo[1]
        else:
            as_of = parse_iso_as_of(item.get("as_of"))
            bars = _load_ohlcv_bars_fast(path, as_of=as_of)
            metrics = _stage_and_return_from_bars(bars) if bars else {}
            _BAR_METRIC_MEMO[ticker] = (fingerprint, metrics)
        if "stage2" not in item and "stage2" in metrics:
            item["stage2"] = metrics["stage2"]
        if "ret_20d_pct" not in item and "ret_20d_pct" in metrics:
            item["ret_20d_pct"] = metrics["ret_20d_pct"]
