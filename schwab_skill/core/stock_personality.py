"""Read-only per-ticker personality stats from local daily OHLCV bars.

Display and research only. Reads compact EOD and price-cache files. Never
fetches Schwab, never starts a recorder, and never places orders. Minute
bars are used only when a local read-only intraday cache is present;
otherwise every payload sets ``intraday_source`` to ``daily_fallback``.
"""

from __future__ import annotations

import csv
import logging
import math
import os
import re
import stat
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
WINDOWS: tuple[int, ...] = (20, 60)
PIVOT_RADIUS = 2
HOLD_SESSIONS = 5
SMA_FAST = 20
SMA_SLOW = 50
GAP_EVENT_PCT = 1.0
TOUCH_BAND = 0.005
PULLBACK_TIGHT_MAX = 3.0
PULLBACK_NORMAL_MAX = 6.0
MAX_PRICE_ROWS = 20_000
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
COMPACT_ENV = "STOCK_PERSONALITY_COMPACT_DIR"
PRICE_CACHE_ENV = "STOCK_PERSONALITY_PRICE_CACHE_DIR"
COMPACT_RELATIVE = Path("data") / "eodhd" / "compact"
PRICE_FOLDERS = ("eod", "eod_extra")
INTRADAY_TODO = "TODO: wire read-only intraday/minute bar history when available"
INTRADAY_SOURCE_DAILY = "daily_fallback"
BENCH_TICKERS: tuple[str, ...] = ("NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM")
REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = Path(__file__).resolve().parents[1]
DEFAULT_COMPACT_ROOT = (REPO_ROOT / COMPACT_RELATIVE).resolve()
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FORBIDDEN_PATH_TOKENS: tuple[str, ...] = (
    ".env",
    "secret",
    "credential",
    "token",
    "oauth",
    "apikey",
    "api_key",
    "password",
)


def normalize_ticker(value: Any) -> str:
    """Return an uppercase ticker or empty string when the value is invalid."""
    if not isinstance(value, str) and not isinstance(value, int):
        return ""
    symbol = str(value).strip().upper()
    return symbol if TICKER_RE.fullmatch(symbol) else ""


def _parse_as_of(value: str | date | datetime | None) -> date | None:
    if value is None or value == "":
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


def _default_as_of() -> date:
    try:
        from core.point_in_time import market_today

        return date.fromisoformat(market_today())
    except Exception:
        return date.today()


def _clip_bars_as_of(bars: list[dict[str, Any]], as_of: date | None) -> list[dict[str, Any]]:
    if as_of is None:
        return bars
    cutoff = as_of.isoformat()
    return [bar for bar in bars if str(bar.get("date") or "") <= cutoff]


def compute_stock_personality(
    ticker: str,
    *,
    bars: Sequence[Mapping[str, Any]] | None = None,
    compact_dir: Path | str | None = None,
    price_cache_dir: Path | str | None = None,
    intraday_dir: Path | str | None = None,
    windows: Sequence[int] = WINDOWS,
    as_of: str | date | datetime | None = None,
) -> dict[str, Any]:
    """Compute display-only personality stats for one ticker.

    ``bars`` skips disk when a caller (Research Briefs, Ready Bench, tests)
    already has daily OHLCV rows. Otherwise bars come from local compact
    EOD / price-cache files only.
    """
    symbol = normalize_ticker(ticker)
    payload = _empty_payload(symbol or str(ticker or "").strip().upper())
    if not symbol:
        payload["status"] = "invalid"
        payload["reason"] = "invalid_ticker"
        payload["personality_summary"] = "Ticker is not a valid symbol."
        return payload

    source = "injected_bars"
    loaded: list[dict[str, Any]] | None
    cutoff = _parse_as_of(as_of)
    if bars is not None:
        loaded = _normalize_bar_rows(bars)
        if loaded is None:
            payload["status"] = "unavailable"
            payload["reason"] = "bars_unreadable"
            payload["personality_summary"] = f"Daily bars for {symbol} could not be read."
            return payload
        loaded = _clip_bars_as_of(loaded, cutoff)
    else:
        loaded, source, reason = load_daily_ohlcv(
            symbol,
            compact_dir=compact_dir,
            price_cache_dir=price_cache_dir,
            as_of=cutoff or _default_as_of(),
        )
        if loaded is None:
            payload["status"] = "unavailable"
            payload["reason"] = reason or "price_file_missing"
            payload["personality_summary"] = f"No local daily bars for {symbol}."
            payload["bar_source"] = source
            return payload

    if len(loaded) < 2:
        payload["status"] = "unavailable"
        payload["reason"] = "insufficient_bars"
        payload["personality_summary"] = f"Not enough daily bars for {symbol}."
        payload["bar_source"] = source
        payload["bar_count"] = len(loaded)
        return payload

    # Live Schwab minute history exists in market_data.get_intraday_history_with_meta,
    # but this display path only reads a local cache. None is wired, so daily bars
    # stand in and the TODO stays on the payload.
    intraday_source, used_intraday = _resolve_intraday_source(symbol, intraday_dir=intraday_dir)
    window_ids = tuple(int(item) for item in windows if int(item) > 1) or WINDOWS
    dimensions: dict[str, dict[str, Any]] = {
        "level_behavior": {},
        "pullback_depth": {},
        "gap_behavior": {},
        "close_location": {},
    }
    for window in window_ids:
        key = f"{window}d"
        dimensions["level_behavior"][key] = _level_behavior(loaded, window)
        dimensions["pullback_depth"][key] = _pullback_depth(loaded, window)
        dimensions["gap_behavior"][key] = _gap_behavior(loaded, window)
        dimensions["close_location"][key] = _close_location(loaded, window)

    summary = _personality_summary(dimensions)
    last = loaded[-1]
    payload.update(
        {
            "status": "ok",
            "reason": None,
            "ticker": symbol,
            "bar_source": source,
            "bar_count": len(loaded),
            "as_of": last["date"],
            "windows": list(window_ids),
            "level_behavior": dimensions["level_behavior"],
            "pullback_depth": dimensions["pullback_depth"],
            "gap_behavior": dimensions["gap_behavior"],
            "close_location": dimensions["close_location"],
            "personality_summary": summary,
            "intraday_source": intraday_source,
            "intraday_todo": None if used_intraday else INTRADAY_TODO,
            "intraday_bars_used": used_intraday,
            "display_only": True,
            "places_order": False,
            "bench_tickers": list(BENCH_TICKERS),
        }
    )
    return payload


def load_daily_ohlcv(
    ticker: str,
    *,
    compact_dir: Path | str | None = None,
    price_cache_dir: Path | str | None = None,
    as_of: str | date | datetime | None = None,
) -> tuple[list[dict[str, Any]] | None, str, str | None]:
    """Load local daily OHLCV. Returns ``(bars, source, reason)``."""
    symbol = normalize_ticker(ticker)
    if not symbol:
        return None, "none", "invalid_ticker"
    cutoff = _parse_as_of(as_of)

    compact_root = _resolve_compact_root(compact_dir)
    if compact_root is not None:
        path, reason = _resolve_compact_file(compact_root, symbol)
        if path is not None:
            bars = _read_ohlcv_file(path)
            if bars is None:
                return None, "compact", "price_file_unreadable"
            return _clip_bars_as_of(bars, cutoff), f"compact:{path.parent.name}", None
        if reason and reason not in {"price_file_missing", "compact_eod_missing"}:
            return None, "compact", reason

    cache_root = _resolve_price_cache_root(price_cache_dir)
    if cache_root is not None:
        path, reason = _resolve_cache_file(cache_root, symbol)
        if path is not None:
            bars = _read_ohlcv_file(path)
            if bars is None:
                return None, "price_cache", "price_file_unreadable"
            return _clip_bars_as_of(bars, cutoff), "price_cache", None
        if reason and reason != "price_file_missing":
            return None, "price_cache", reason

    return None, "none", "price_file_missing"


def _empty_payload(ticker: str) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "status": "unavailable",
        "reason": None,
        "bar_source": None,
        "bar_count": 0,
        "as_of": None,
        "windows": list(WINDOWS),
        "level_behavior": {},
        "pullback_depth": {},
        "gap_behavior": {},
        "close_location": {},
        "personality_summary": "",
        "intraday_source": INTRADAY_SOURCE_DAILY,
        "intraday_todo": INTRADAY_TODO,
        "intraday_bars_used": False,
        "display_only": True,
        "places_order": False,
        "bench_tickers": list(BENCH_TICKERS),
    }


def _resolve_intraday_source(
    ticker: str,
    *,
    intraday_dir: Path | str | None = None,
) -> tuple[str, bool]:
    """Local minute cache is not wired. Never call Schwab or a recorder."""
    del ticker, intraday_dir
    return INTRADAY_SOURCE_DAILY, False


def _resolve_compact_root(compact_dir: Path | str | None) -> Path | None:
    raw = compact_dir if compact_dir not in (None, "") else os.environ.get(COMPACT_ENV)
    if raw not in (None, ""):
        return _safe_dir(Path(str(raw)))
    if DEFAULT_COMPACT_ROOT.is_dir():
        return DEFAULT_COMPACT_ROOT
    skill_compact = SKILL_DIR / COMPACT_RELATIVE
    if skill_compact.is_dir():
        return skill_compact.resolve()
    return None


def _resolve_price_cache_root(price_cache_dir: Path | str | None) -> Path | None:
    raw = price_cache_dir if price_cache_dir not in (None, "") else os.environ.get(PRICE_CACHE_ENV)
    if raw not in (None, ""):
        return _safe_dir(Path(str(raw)))
    for candidate in (REPO_ROOT / "price_cache", SKILL_DIR / "price_cache"):
        if candidate.is_dir():
            return candidate.resolve()
    return None


def _safe_dir(path: Path) -> Path | None:
    if ".." in path.parts or _path_forbidden(path) or _is_reparse_or_symlink(path):
        return None
    try:
        resolved = path.resolve()
    except OSError:
        return None
    if not resolved.is_dir() or _path_forbidden(resolved) or _is_reparse_or_symlink(resolved):
        return None
    return resolved


def _resolve_compact_file(compact_root: Path, ticker: str) -> tuple[Path | None, str | None]:
    matches: list[Path] = []
    search_folders = [compact_root / name for name in PRICE_FOLDERS]
    search_folders.append(compact_root)
    extra_cache = compact_root / "price_cache"
    if extra_cache.is_dir():
        search_folders.append(extra_cache)
    for folder in search_folders:
        if not folder.exists():
            continue
        if _is_reparse_or_symlink(folder) or not folder.is_dir():
            return None, "price_file_symlink"
        for suffix in (".parquet", ".csv"):
            filename = f"{ticker}{suffix}"
            original = _exact_child(folder, filename)
            if original is None:
                continue
            if _is_reparse_or_symlink(original) or not _is_regular_file(original):
                return None, "price_file_symlink"
            matches.append(original)
    if not matches:
        eod = compact_root / "eod"
        if not eod.is_dir():
            return None, "compact_eod_missing"
        return None, "price_file_missing"
    if len(matches) > 1:
        # Prefer eod over eod_extra over a flat compact root.
        ranked = sorted(matches, key=lambda item: _compact_rank(compact_root, item))
        return ranked[0], None
    return matches[0], None


def _compact_rank(compact_root: Path, path: Path) -> int:
    try:
        relative = path.parent.resolve().relative_to(compact_root.resolve())
    except ValueError:
        return 9
    label = relative.as_posix()
    if label == "eod":
        return 0
    if label == "eod_extra":
        return 1
    if label == "price_cache":
        return 2
    return 3


def _resolve_cache_file(cache_root: Path, ticker: str) -> tuple[Path | None, str | None]:
    matches: list[Path] = []
    for suffix in (".parquet", ".csv"):
        filename = f"{ticker}{suffix}"
        original = _exact_child(cache_root, filename)
        if original is None:
            continue
        if _is_reparse_or_symlink(original) or not _is_regular_file(original):
            return None, "price_file_symlink"
        matches.append(original)
    if not matches:
        return None, "price_file_missing"
    return matches[0], None


def _read_ohlcv_file(path: Path) -> list[dict[str, Any]] | None:
    suffix = path.suffix.lower()
    rows: list[dict[str, Any]] = []
    try:
        if suffix == ".csv":
            with path.open(encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                for idx, row in enumerate(reader):
                    if idx >= MAX_PRICE_ROWS:
                        return None
                    rows.append(dict(row))
        elif suffix == ".parquet":
            import pandas as pd

            frame = pd.read_parquet(path)
            if len(frame) > MAX_PRICE_ROWS:
                return None
            if "date" not in frame.columns and "Date" not in frame.columns:
                frame = frame.reset_index()
            rows = frame.to_dict(orient="records")
        else:
            return None
    except Exception as exc:
        LOG.warning("Unreadable personality bars %s: %s", path.name, exc)
        return None
    return _normalize_bar_rows(rows)


def _normalize_bar_rows(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]] | None:
    parsed: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in rows:
        if not isinstance(raw, Mapping):
            return None
        stamp = _parse_bar_date(_mapping_get(raw, "date", "Date", "datetime", "Datetime"))
        open_px = _finite_price(_mapping_get(raw, "open", "Open"))
        high_px = _finite_price(_mapping_get(raw, "high", "High"))
        low_px = _finite_price(_mapping_get(raw, "low", "Low"))
        close_px = _finite_price(_mapping_get(raw, "close", "Close"))
        volume = _finite_volume(_mapping_get(raw, "volume", "Volume"))
        if stamp is None or open_px is None or high_px is None or low_px is None or close_px is None:
            return None
        if high_px < low_px:
            return None
        if not (low_px <= open_px <= high_px and low_px <= close_px <= high_px):
            return None
        key = stamp.isoformat()
        if key in seen:
            return None
        seen.add(key)
        parsed.append(
            {
                "date": key,
                "open": open_px,
                "high": high_px,
                "low": low_px,
                "close": close_px,
                "volume": volume,
            }
        )
    parsed.sort(key=lambda item: item["date"])
    return parsed


def _mapping_get(row: Mapping[str, Any], *keys: str) -> Any:
    lowered = {str(key).strip().lower(): value for key, value in row.items()}
    for key in keys:
        if key in row:
            return row[key]
        found = lowered.get(key.lower())
        if found is not None:
            return found
    return None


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


def _finite_price(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def _finite_volume(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number < 0:
        return None
    return number


def _window_bars(bars: Sequence[Mapping[str, Any]], window: int) -> list[Mapping[str, Any]]:
    if window <= 0:
        return list(bars)
    return list(bars[-window:])


def _sma_at(bars: Sequence[Mapping[str, Any]], index: int, length: int) -> float | None:
    if index + 1 < length or length <= 0:
        return None
    closes = [float(bars[i]["close"]) for i in range(index - length + 1, index + 1)]
    return sum(closes) / float(length)


def _pivot_highs(bars: Sequence[Mapping[str, Any]], radius: int = PIVOT_RADIUS) -> list[int]:
    found: list[int] = []
    last = len(bars) - 1
    for idx in range(radius, last - radius + 1):
        high = float(bars[idx]["high"])
        if all(high > float(bars[idx - offset]["high"]) for offset in range(1, radius + 1)) and all(
            high >= float(bars[idx + offset]["high"]) for offset in range(1, radius + 1)
        ):
            found.append(idx)
    return found


def _pivot_lows(bars: Sequence[Mapping[str, Any]], radius: int = PIVOT_RADIUS) -> list[int]:
    found: list[int] = []
    last = len(bars) - 1
    for idx in range(radius, last - radius + 1):
        low = float(bars[idx]["low"])
        if all(low < float(bars[idx - offset]["low"]) for offset in range(1, radius + 1)) and all(
            low <= float(bars[idx + offset]["low"]) for offset in range(1, radius + 1)
        ):
            found.append(idx)
    return found


def _prior_pivot_high(bars: Sequence[Mapping[str, Any]], pivots: Sequence[int], index: int) -> float | None:
    confirmed = [pivot for pivot in pivots if pivot + PIVOT_RADIUS < index]
    if not confirmed:
        return None
    return float(bars[confirmed[-1]]["high"])


def _level_behavior(bars: Sequence[Mapping[str, Any]], window: int) -> dict[str, Any]:
    sample = _window_bars(bars, window)
    empty = {
        "window": window,
        "status": "insufficient",
        "pivot_high_count": 0,
        "pivot_low_count": 0,
        "sma_20": None,
        "sma_50": None,
        "breakout_count": 0,
        "breakout_follow_through_rate": None,
        "rejection_count": 0,
        "rejection_rate": None,
        "touch_count": 0,
        "avg_post_touch_return_pct": None,
    }
    if len(bars) < 3:
        return empty

    pivots_high = _pivot_highs(bars)
    pivots_low = _pivot_lows(bars)
    start = max(0, len(bars) - window)
    breakouts = 0
    holds = 0
    measurable_breakouts = 0
    attempts = 0
    rejections = 0
    post_returns: list[float] = []

    for idx in range(start, len(bars)):
        prior_high = _prior_pivot_high(bars, pivots_high, idx)
        high = float(bars[idx]["high"])
        close = float(bars[idx]["close"])
        if prior_high is not None and high > prior_high:
            attempts += 1
            if close <= prior_high:
                rejections += 1
        if prior_high is not None and close > prior_high:
            breakouts += 1
            future = bars[idx + 1 : idx + 1 + HOLD_SESSIONS]
            # A hold needs five later closes. Breakouts still inside that
            # window are counted, but they are not scored as failed holds.
            if len(future) == HOLD_SESSIONS:
                measurable_breakouts += 1
                if all(float(bar["close"]) > prior_high for bar in future):
                    holds += 1
        touched = _touched_level(bars, idx, pivots_high, pivots_low)
        if touched and idx + HOLD_SESSIONS < len(bars):
            later = float(bars[idx + HOLD_SESSIONS]["close"])
            if close > 0:
                post_returns.append((later / close - 1.0) * 100.0)

    last_idx = len(bars) - 1
    window_highs = [pivot for pivot in pivots_high if pivot >= start]
    window_lows = [pivot for pivot in pivots_low if pivot >= start]
    follow = (holds / measurable_breakouts) if measurable_breakouts else None
    reject = (rejections / attempts) if attempts else None
    status = "ok" if len(sample) >= min(window, 5) else "insufficient"
    return {
        "window": window,
        "status": status,
        "pivot_high_count": len(window_highs),
        "pivot_low_count": len(window_lows),
        "sma_20": _round(_sma_at(bars, last_idx, SMA_FAST)),
        "sma_50": _round(_sma_at(bars, last_idx, SMA_SLOW)),
        "breakout_count": breakouts,
        "breakout_follow_through_rate": _round_rate(follow),
        "rejection_count": rejections,
        "rejection_rate": _round_rate(reject),
        "touch_count": len(post_returns),
        "avg_post_touch_return_pct": _round(_mean(post_returns)),
        "sample_bars": len(sample),
    }


def _touched_level(
    bars: Sequence[Mapping[str, Any]],
    index: int,
    pivots_high: Sequence[int],
    pivots_low: Sequence[int],
) -> bool:
    bar = bars[index]
    high = float(bar["high"])
    low = float(bar["low"])
    close = float(bar["close"])
    levels: list[float] = []
    prior_high = _prior_pivot_high(bars, pivots_high, index)
    if prior_high is not None:
        levels.append(prior_high)
    confirmed_lows = [pivot for pivot in pivots_low if pivot + PIVOT_RADIUS < index]
    if confirmed_lows:
        levels.append(float(bars[confirmed_lows[-1]]["low"]))
    sma20 = _sma_at(bars, index, SMA_FAST)
    sma50 = _sma_at(bars, index, SMA_SLOW)
    if sma20 is not None:
        levels.append(sma20)
    if sma50 is not None:
        levels.append(sma50)
    for level in levels:
        if level <= 0:
            continue
        band = level * TOUCH_BAND
        if low - band <= level <= high + band:
            return True
        if abs(close - level) <= band:
            return True
    return False


def _pullback_depth(bars: Sequence[Mapping[str, Any]], window: int) -> dict[str, Any]:
    start = max(0, len(bars) - window)
    ranges: list[float] = []
    pullbacks_5: list[float] = []
    pullbacks_20: list[float] = []
    for idx in range(start, len(bars)):
        high = float(bars[idx]["high"])
        low = float(bars[idx]["low"])
        close = float(bars[idx]["close"])
        if close > 0:
            ranges.append((high - low) / close * 100.0)
        sma20 = _sma_at(bars, idx, SMA_FAST)
        uptrend = sma20 is not None and close >= sma20
        if not uptrend:
            continue
        swing_5 = _swing_high(bars, idx, 5)
        swing_20 = _swing_high(bars, idx, 20)
        if swing_5 and swing_5 > 0 and close < swing_5:
            pullbacks_5.append((swing_5 - low) / swing_5 * 100.0)
        if swing_20 and swing_20 > 0 and close < swing_20:
            pullbacks_20.append((swing_20 - low) / swing_20 * 100.0)

    typical = _mean(ranges)
    median_20 = _median(pullbacks_20)
    p75_20 = _percentile(pullbacks_20, 0.75)
    classification = _classify_pullback(median_20 if median_20 is not None else _median(pullbacks_5))
    status = "ok" if ranges else "insufficient"
    return {
        "window": window,
        "status": status,
        "typical_range_pct": _round(typical),
        "avg_pullback_from_5d_high_pct": _round(_mean(pullbacks_5)),
        "avg_pullback_from_20d_high_pct": _round(_mean(pullbacks_20)),
        "median_pullback_pct": _round(median_20 if median_20 is not None else _median(pullbacks_5)),
        "p75_pullback_pct": _round(p75_20 if p75_20 is not None else _percentile(pullbacks_5, 0.75)),
        "classification": classification,
        "sample_bars": len(ranges),
        "uptrend_pullback_count": len(pullbacks_20) or len(pullbacks_5),
    }


def _swing_high(bars: Sequence[Mapping[str, Any]], index: int, lookback: int) -> float | None:
    start = max(0, index - lookback + 1)
    if start > index:
        return None
    return max(float(bars[i]["high"]) for i in range(start, index + 1))


def _classify_pullback(median_pct: float | None) -> str | None:
    if median_pct is None:
        return None
    if median_pct <= PULLBACK_TIGHT_MAX:
        return "tight"
    if median_pct <= PULLBACK_NORMAL_MAX:
        return "normal"
    return "wide/whippy"


def _gap_behavior(bars: Sequence[Mapping[str, Any]], window: int) -> dict[str, Any]:
    start = max(1, len(bars) - window)
    gaps: list[float] = []
    gap_ups = 0
    event_gap_ups = 0
    gap_and_go = 0
    gap_fade = 0
    for idx in range(start, len(bars)):
        prev_close = float(bars[idx - 1]["close"])
        open_px = float(bars[idx]["open"])
        close_px = float(bars[idx]["close"])
        if prev_close <= 0:
            continue
        gap_pct = (open_px - prev_close) / prev_close * 100.0
        gaps.append(gap_pct)
        if gap_pct > 0:
            gap_ups += 1
        if gap_pct >= GAP_EVENT_PCT:
            event_gap_ups += 1
            if close_px > open_px:
                gap_and_go += 1
            elif close_px < open_px:
                gap_fade += 1
    sessions = len(gaps)
    status = "ok" if sessions else "insufficient"
    return {
        "window": window,
        "status": status,
        "avg_abs_gap_pct": _round(_mean([abs(item) for item in gaps])),
        "gap_up_frequency": _round_rate((gap_ups / sessions) if sessions else None),
        "gap_up_count": gap_ups,
        "gap_event_count": event_gap_ups,
        "gap_and_go_rate": _round_rate((gap_and_go / event_gap_ups) if event_gap_ups else None),
        "gap_fade_rate": _round_rate((gap_fade / event_gap_ups) if event_gap_ups else None),
        "gap_and_go_count": gap_and_go,
        "gap_fade_count": gap_fade,
        "sample_bars": sessions,
    }


def _close_location_value(bar: Mapping[str, Any]) -> float:
    high = float(bar["high"])
    low = float(bar["low"])
    close = float(bar["close"])
    span = high - low
    if span <= 0:
        return 0.5
    value = (close - low) / span
    if value < 0:
        return 0.0
    if value > 1:
        return 1.0
    return value


def _close_location(bars: Sequence[Mapping[str, Any]], window: int) -> dict[str, Any]:
    start = max(0, len(bars) - window)
    values: list[float] = []
    up_values: list[float] = []
    down_values: list[float] = []
    top = 0
    bottom = 0
    for idx in range(start, len(bars)):
        clv = _close_location_value(bars[idx])
        values.append(clv)
        if clv >= 0.75:
            top += 1
        if clv <= 0.25:
            bottom += 1
        if idx == 0:
            continue
        prev_close = float(bars[idx - 1]["close"])
        close = float(bars[idx]["close"])
        if close > prev_close:
            up_values.append(clv)
        elif close < prev_close:
            down_values.append(clv)
    sessions = len(values)
    status = "ok" if sessions else "insufficient"
    return {
        "window": window,
        "status": status,
        "mean_clv": _round(_mean(values), 6),
        "top_quartile_pct": _round((top / sessions) * 100.0 if sessions else None),
        "bottom_quartile_pct": _round((bottom / sessions) * 100.0 if sessions else None),
        "up_day_mean_clv": _round(_mean(up_values), 6),
        "down_day_mean_clv": _round(_mean(down_values), 6),
        "sample_bars": sessions,
    }


def _personality_summary(dimensions: Mapping[str, Mapping[str, Any]]) -> str:
    pullback = (dimensions.get("pullback_depth") or {}).get("20d") or {}
    location = (dimensions.get("close_location") or {}).get("20d") or {}
    levels = (dimensions.get("level_behavior") or {}).get("20d") or {}
    gaps = (dimensions.get("gap_behavior") or {}).get("20d") or {}
    parts: list[str] = []

    klass = pullback.get("classification")
    if klass == "tight":
        parts.append("Tight pullbacks")
    elif klass == "normal":
        parts.append("Normal pullbacks")
    elif klass == "wide/whippy":
        parts.append("Wide, whippy pullbacks")

    top = location.get("top_quartile_pct")
    bottom = location.get("bottom_quartile_pct")
    mean_clv = location.get("mean_clv")
    if isinstance(top, (int, float)) and top >= 40:
        parts.append("strong upper-quartile closes")
    elif isinstance(bottom, (int, float)) and bottom >= 40:
        parts.append("frequent lower-quartile closes")
    elif isinstance(mean_clv, (int, float)) and mean_clv >= 0.6:
        parts.append("closes tend to finish in the upper half of the range")
    elif isinstance(mean_clv, (int, float)) and mean_clv <= 0.4:
        parts.append("closes tend to finish in the lower half of the range")

    follow = levels.get("breakout_follow_through_rate")
    reject = levels.get("rejection_rate")
    if isinstance(follow, (int, float)) and follow >= 0.6:
        parts.append("tends to hold breakouts")
    elif isinstance(reject, (int, float)) and reject >= 0.5:
        parts.append("often rejects key-level breaks")
    elif isinstance(follow, (int, float)) and follow < 0.4:
        parts.append("breakouts often fail to hold")

    go_rate = gaps.get("gap_and_go_rate")
    fade_rate = gaps.get("gap_fade_rate")
    if isinstance(go_rate, (int, float)) and go_rate >= 0.6:
        parts.append("gap-ups tend to follow through")
    elif isinstance(fade_rate, (int, float)) and fade_rate >= 0.6:
        parts.append("gap-ups tend to fade")

    if not parts:
        return "Mixed daily personality; not enough measured sessions for a firm label."
    text = ", ".join(parts)
    return text[0].upper() + text[1:] + "."


def _mean(values: Sequence[float]) -> float | None:
    if not values:
        return None
    return sum(values) / float(len(values))


def _median(values: Sequence[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def _percentile(values: Sequence[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * pct
    low = int(math.floor(rank))
    high = int(math.ceil(rank))
    if low == high:
        return ordered[low]
    weight = rank - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight


def _round(value: float | None, digits: int = 4) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(float(value), digits)


def _round_rate(value: float | None) -> float | None:
    return _round(value, 4)


def _path_forbidden(path: Path) -> bool:
    lowered = str(path).replace("\\", "/").lower()
    return any(token in lowered for token in FORBIDDEN_PATH_TOKENS)


def _exact_child(folder: Path, filename: str) -> Path | None:
    if _is_reparse_or_symlink(folder) or not folder.is_dir():
        return None
    try:
        names = os.listdir(folder)
    except OSError:
        return None
    if filename not in names:
        return None
    return folder / filename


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
