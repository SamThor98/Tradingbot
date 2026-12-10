"""Paper-only swing book.

Sam confirmed these rules on 2026-11-30. They are not proven. ``rules_as_coded``
is the exact rule text this module implements. Nothing here places, sizes, or
routes an order, and nothing calls a model.

Discord runs only when ``SWING_PAPER_ALERTS_ENABLED`` is on. That flag defaults
off. While it is off this module's delivery entry point does not load the
watchlist, read prices, or call Discord.
"""

from __future__ import annotations

import json
import logging
import math
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

import pandas as pd

LOG = logging.getLogger(__name__)

MIN_BARS = 252
RS_LOOKBACK = 126
SECTOR_LOOKBACKS = (63, 126)
SMA_FAST = 50
SMA_SLOW = 200
SMA_SLOPE_BARS = 20
TRAIL_SMA = 21
TIME_STOP_DAYS = 56
PARTIAL_R = 2
TIME_STOP_R = 1
SHARES = 3
PARTIAL_SELL = 1
STOP_CUSHION = 0.01
ADV_DAYS = 50
VOLUME_AVG_DAYS = 50
HISTORY_DAYS = 900

DEFAULT_MAX_NAMES = 3
MAX_NAMES_CAP = 5
DEFAULT_MIN_PRICE = 3.0
DEFAULT_MIN_AVG_DOLLAR_VOLUME = 5_000_000.0
DEFAULT_TOP_SECTORS = 3
TOP_SECTORS_CAP = 11
DEFAULT_MAX_BASE_RANGE = 0.15
DEFAULT_NEAR_HIGH_PCT = 0.05
DEFAULT_VOLUME_MULTIPLE = 1.5
DEFAULT_STOP_MIN_PCT = 0.07
DEFAULT_STOP_MAX_PCT = 0.10
DEFAULT_BASE_MIN_DAYS = 15
DEFAULT_BASE_MAX_DAYS = 40
DEFAULT_MAX_HISTORY_FETCH = 1500
MAX_HISTORY_FETCH_CAP = 1500
RANKING_ID = "base_range_asc,rs_126_desc,symbol_asc"
EXIT_ID = "stop_then_2r_partial_then_sma21_else_56d_time_stop"
ADDS_ID = "none"
SCHEDULE_ID = "friday_16:30_america_new_york"
PRICE_SOURCE_ID = "cache_then_get_daily_history_no_yfinance"

KIND_PARTIAL = "partial"
KIND_TRAILED = "trailed_out"
KIND_TIME = "time_stop"
KIND_STOPPED = "stopped"

KIND_LABELS = {
    KIND_PARTIAL: "partial hit",
    KIND_TRAILED: "trailed out",
    KIND_TIME: "time stop",
    KIND_STOPPED: "stopped",
}

PAPER_CAVEAT = "PAPER only. Not a live order. System Sam confirmed these rules; they are not proven."
PAPER_FOOTER = "Paper sleeve · not a live order · not proven"
_SYMBOL_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
_NY = ZoneInfo("America/New_York")


def rules_as_coded() -> str:
    """Exact rules this file implements. Not a backtest and not a claim of edge."""
    return "\n".join(
        [
            "Paper swing book. System Sam confirmed these rules on 2026-11-30. They are not proven.",
            "Locked copy: core/paper_book_rules_v1.json, lock date 2026-11-30.",
            "If this ranking, entry, or exit code drifts from that file, a warning is logged.",
            "The locked file is not rewritten and these rules are not tuned from results.",
            "Nothing here places, sizes, or routes an order. No model is called.",
            "A 12-1 momentum shadow may be logged beside this book. It does not change this ranking.",
            "These thresholds were not searched. A count of hits is a fit check, not evidence the book beats SPY.",
            "",
            "Schedule: Friday 16:30 America/New_York, only when SWING_PAPER_ALERTS_ENABLED is on.",
            "With that flag off the job does not load the watchlist, read prices, or send Discord.",
            "",
            "Universe: watchlist_loader.load_full_watchlist, the scanner's S&P 1500 list.",
            f"Signal-day close >= ${DEFAULT_MIN_PRICE:.0f}.",
            (
                f"Liquidity: average of close times volume over the {ADV_DAYS} sessions before the signal day "
                f">= ${DEFAULT_MIN_AVG_DOLLAR_VOLUME:,.0f}. The signal day is not in that average."
            ),
            "",
            "Bars: BACKTEST_PRICE_CACHE_DIR first ({TICKER}.parquet or {TICKER}.csv).",
            (
                f"On a miss, and only when the flag is on, market_data.get_daily_history for {HISTORY_DAYS} "
                "calendar days. That is a price read, not an order."
            ),
            (
                f"Network reads of sector ETFs and new watchlist names stop at SWING_PAPER_MAX_HISTORY_FETCH "
                f"(default {DEFAULT_MAX_HISTORY_FETCH}, ceiling {MAX_HISTORY_FETCH_CAP}). "
                "Open paper names are still read past that cap. Sector ETFs are requested before new names."
            ),
            "",
            "Sector map: .sector_map_cache.json key sector_etf_by_ticker when that file is present,",
            "or an explicit map passed in. This sleeve does not call yfinance.",
            (
                f"Each sector ETF with bars is scored as the average of its {SECTOR_LOOKBACKS[0]}-trading-day "
                f"return and its {SECTOR_LOOKBACKS[1]}-trading-day return. A missing leg is dropped. "
                "An ETF with neither leg is unranked."
            ),
            (
                f"Rank 1 is the highest score. A tie breaks by ETF symbol A to Z. "
                f"Keep names whose ETF is in the top {DEFAULT_TOP_SECTORS} "
                f"(SWING_PAPER_TOP_SECTORS, cap {TOP_SECTORS_CAP}). A name with no mapped ETF is skipped."
            ),
            "",
            "Setup, all on the signal session. That session must have a daily bar on the pass date:",
            f"- At least {MIN_BARS} daily bars.",
            (
                f"- Close within {DEFAULT_NEAR_HIGH_PCT:.0%} of the 52-week high. The high is the maximum daily "
                f"high of the last {MIN_BARS} sessions, including the signal session."
            ),
            (
                f"- Close strictly above the {SMA_FAST}-day and {SMA_SLOW}-day simple moving averages, "
                "computed on the raw closes."
            ),
            (
                f"- Both averages are rising: today's average is strictly above the same average from "
                f"{SMA_SLOPE_BARS} trading days earlier."
            ),
            (
                f"- Base: windows of {DEFAULT_BASE_MIN_DAYS} to {DEFAULT_BASE_MAX_DAYS} trading sessions ending "
                "the session before the signal day, with (max high - min low) / min low "
                f"<= {DEFAULT_MAX_BASE_RANGE:.0%}. The base is the tightest window. The same range keeps the "
                "shorter window. One window exists per length."
            ),
            "- The signal close is strictly above that base high.",
            (
                f"- Signal volume >= {DEFAULT_VOLUME_MULTIPLE:g} times the average volume of the prior "
                f"{VOLUME_AVG_DAYS} sessions. The signal day is not in that average."
            ),
            "",
            (
                "Rank qualifiers by base range ascending, then by the stock's own "
                f"{RS_LOOKBACK}-trading-day close-to-close return descending, then by symbol A to Z. "
                "Relative strength is that return. It is not a residual versus SPY."
            ),
            (
                f"The pass opens at most {DEFAULT_MAX_NAMES} new names (SWING_PAPER_MAX_NAMES, hard cap "
                f"{MAX_NAMES_CAP}) that are not already open and did not paper-exit on this same pass."
            ),
            "",
            (
                "Stop: one cent under the base low, rounded to the cent with Python round (half even). "
                "The reference close is the signal close rounded to the cent. "
                "Distance is (reference close - that stop) / reference close."
            ),
            f"- Distance > {DEFAULT_STOP_MAX_PCT:.0%}: skip the setup.",
            (
                f"- Distance < {DEFAULT_STOP_MIN_PCT:.0%}: paper stop is the reference close times "
                f"{1.0 - DEFAULT_STOP_MIN_PCT:.2f}, rounded to the cent."
            ),
            "- Otherwise the one-cent-under-base-low stop is the paper stop.",
            (
                "Entry alerts also print a paper-display share count: "
                "floor(PAPER_ALERT_RISK_DOLLARS / (reference close - stop)), default $1,000. "
                "That count is not an order and is not sent to a broker."
            ),
            (
                "R is the reference close minus the stop actually used. +1R and +2R add one and two R "
                "to the reference close, then round to the cent."
            ),
            "",
            (
                "Paper exits, each session after the entry session. The Friday job walks every session "
                "since the last run. The first matching rule wins:"
            ),
            '- Close at or under the stop: paper-exit the open portion ("stopped"). This still applies after the partial.',
            (
                f"- Else, before a partial, close at or above +{PARTIAL_R}R: paper-sell one third of three "
                '("partial") at that close. That same session does not trail.'
            ),
            (
                f"- Else, after the partial, close strictly below the {TRAIL_SMA}-day simple average of the close: "
                'paper-exit the remaining two thirds ("trailed out").'
            ),
            (
                f"- Else, before a partial, the session is at least {TIME_STOP_DAYS} calendar days after the "
                f"entry date and no close from the entry through that session has reached +{TIME_STOP_R}R: "
                'paper-exit ("time stop").'
            ),
        ]
    )


def rule_fingerprint() -> dict[str, Any]:
    """Ranking, entry, and exit constants this module actually uses.

    Compared with ``paper_book_rules_v1.json``. A mismatch is a warning.
    The spec file is not rewritten from here.
    """
    return {
        "ranking_id": RANKING_ID,
        "min_bars": MIN_BARS,
        "rs_lookback": RS_LOOKBACK,
        "sector_lookbacks": list(SECTOR_LOOKBACKS),
        "sma_fast": SMA_FAST,
        "sma_slow": SMA_SLOW,
        "sma_slope_bars": SMA_SLOPE_BARS,
        "trail_sma": TRAIL_SMA,
        "time_stop_days": TIME_STOP_DAYS,
        "partial_r": PARTIAL_R,
        "time_stop_r": TIME_STOP_R,
        "shares": SHARES,
        "partial_sell": PARTIAL_SELL,
        "stop_cushion": STOP_CUSHION,
        "adv_days": ADV_DAYS,
        "volume_avg_days": VOLUME_AVG_DAYS,
        "max_names_default": DEFAULT_MAX_NAMES,
        "max_names_cap": MAX_NAMES_CAP,
        "min_price_default": DEFAULT_MIN_PRICE,
        "min_avg_dollar_volume_default": DEFAULT_MIN_AVG_DOLLAR_VOLUME,
        "top_sectors_default": DEFAULT_TOP_SECTORS,
        "max_base_range_default": DEFAULT_MAX_BASE_RANGE,
        "near_high_pct_default": DEFAULT_NEAR_HIGH_PCT,
        "volume_multiple_default": DEFAULT_VOLUME_MULTIPLE,
        "stop_min_pct_default": DEFAULT_STOP_MIN_PCT,
        "stop_max_pct_default": DEFAULT_STOP_MAX_PCT,
        "base_min_days_default": DEFAULT_BASE_MIN_DAYS,
        "base_max_days_default": DEFAULT_BASE_MAX_DAYS,
        "side": "long",
        "adds": ADDS_ID,
        "exit_id": EXIT_ID,
        "schedule": SCHEDULE_ID,
        "price_source": PRICE_SOURCE_ID,
    }


def _warn_locked_rules() -> None:
    try:
        from core.paper_book_lock import warn_book_drift

        warn_book_drift("swing")
    except Exception as exc:
        LOG.warning("Swing paper rule lock check failed: %s", exc)


def book_path(skill_dir: Path | str) -> Path:
    return Path(skill_dir) / ".swing_paper_book.json"


def empty_book() -> dict[str, Any]:
    return {"version": 1, "positions": []}


def normalize_bars(bars: pd.DataFrame | None) -> pd.DataFrame | None:
    """Daily OHLCV with a naive midnight index."""
    if bars is None or not isinstance(bars, pd.DataFrame) or bars.empty:
        return None
    frame = bars.copy()
    frame.columns = [str(col).strip().lower() for col in frame.columns]
    if "date" in frame.columns and not isinstance(frame.index, pd.DatetimeIndex):
        frame = frame.set_index("date")
    needed = ("open", "high", "low", "close", "volume")
    if any(col not in frame.columns for col in needed):
        return None
    idx = pd.DatetimeIndex(pd.to_datetime(frame.index, errors="coerce"))
    if idx.tz is not None:
        idx = idx.tz_convert("UTC").tz_localize(None)
    frame.index = idx.normalize()
    frame = frame.loc[frame.index.notna(), list(needed)].apply(pd.to_numeric, errors="coerce")
    frame = frame.dropna(subset=["close"])
    frame = frame[frame["close"] > 0]
    if frame.empty:
        return None
    frame = frame.sort_index()
    frame = frame[~frame.index.duplicated(keep="last")]
    return frame


def _asof_timestamp(asof: date | datetime | pd.Timestamp | str | None, frame: pd.DataFrame) -> pd.Timestamp:
    if asof is None:
        return pd.Timestamp(frame.index[-1]).normalize()
    if isinstance(asof, datetime):
        if asof.tzinfo is not None:
            asof = asof.astimezone(_NY)
        stamp = pd.Timestamp(asof.date())
    else:
        stamp = pd.Timestamp(asof)
    if stamp.tzinfo is not None:
        stamp = stamp.tz_convert("UTC").tz_localize(None)
    return stamp.normalize()


def _return(close: pd.Series, bars_back: int) -> float | None:
    if len(close) <= bars_back:
        return None
    base = float(close.iloc[-1 - bars_back])
    last = float(close.iloc[-1])
    if base <= 0 or last <= 0:
        return None
    return last / base - 1.0


def _clean_symbol(symbol: str) -> str | None:
    text = str(symbol or "").strip().upper()
    if not _SYMBOL_RE.match(text):
        return None
    return text


def _unique_symbols(symbols: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for symbol in symbols:
        cleaned = _clean_symbol(symbol)
        if cleaned is None or cleaned in seen:
            continue
        seen.add(cleaned)
        out.append(cleaned)
    return out


def _parse_day(value: str) -> date:
    return date.fromisoformat(str(value)[:10])


def _cents(value: float) -> float:
    return round(float(value), 2)


def swing_paper_job_due(now: datetime, last_key: int | None) -> tuple[bool, int]:
    """Friday 16:30 America/New_York. A naive datetime is treated as that zone."""
    moment = now.astimezone(_NY) if now.tzinfo is not None else now
    key = moment.day * 10000 + moment.hour * 60 + moment.minute
    due = moment.weekday() == 4 and moment.hour == 16 and moment.minute == 30 and key != last_key
    return due, key


def load_sector_map(skill_dir: Path | str) -> dict[str, str]:
    """Ticker to sector ETF from the scanner cache. Does not call yfinance or write the cache."""
    path = Path(skill_dir) / ".sector_map_cache.json"
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Swing paper sector map unreadable: %s", exc)
        return {}
    mapping = payload.get("sector_etf_by_ticker") if isinstance(payload, dict) else None
    if not isinstance(mapping, dict):
        return {}
    out: dict[str, str] = {}
    for key, value in mapping.items():
        symbol = _clean_symbol(str(key))
        etf = _clean_symbol(str(value)) if isinstance(value, str) else None
        if symbol and etf:
            out[symbol] = etf
    return out


def default_sector_etfs() -> list[str]:
    from sector_strength import SECTOR_ETFS

    return sorted({str(symbol).upper() for symbol in SECTOR_ETFS})


def resolve_universe(
    skill_dir: Path | str,
    explicit: list[str] | None = None,
    *,
    scan_universe: list[str] | None = None,
) -> list[str]:
    """Tickers to read. An explicit list wins. Otherwise the scanner watchlist.

    ``scan_universe`` replaces the watchlist loader in tests. An empty explicit
    list is not a request to scan nothing.
    """
    if explicit:
        cleaned = _unique_symbols(explicit)
        if cleaned:
            return cleaned
    if scan_universe is not None:
        return _unique_symbols(scan_universe)
    return _unique_symbols(_scanner_watchlist())


def _scanner_watchlist() -> list[str]:
    try:
        from watchlist_loader import load_full_watchlist

        loaded = load_full_watchlist()
    except Exception as exc:
        LOG.warning("Swing paper watchlist load failed: %s", exc)
        return []
    return [str(symbol) for symbol in loaded]


def _blank(symbol: str, asof: str | None, reason: str, line: str) -> dict[str, Any]:
    return {
        "symbol": symbol,
        "asof": asof,
        "qualified": False,
        "reject_reason": reason,
        "side": "long",
        "close": None,
        "chart_line": line,
        "sector_etf": None,
        "sector_rank": None,
        "sector_count": 0,
        "base_low": None,
        "base_high": None,
        "base_days": None,
        "base_range": None,
        "relative_strength": None,
        "stop_price": None,
        "stop_pct": None,
        "stop_basis": None,
        "target_1r": None,
        "target_2r": None,
    }


def find_base(
    frame: pd.DataFrame,
    *,
    min_days: int = DEFAULT_BASE_MIN_DAYS,
    max_days: int = DEFAULT_BASE_MAX_DAYS,
    max_range: float = DEFAULT_MAX_BASE_RANGE,
) -> dict[str, Any] | None:
    """Tightest prior window. The last row of ``frame`` is the signal session and is excluded."""
    if len(frame) < min_days + 1:
        return None
    prior = frame.iloc[:-1]
    best: tuple[float, int, float, float] | None = None
    upper = max(min_days, max_days)
    for length in range(min_days, upper + 1):
        if len(prior) < length:
            break
        chunk = prior.iloc[-length:]
        hi = float(chunk["high"].max())
        lo = float(chunk["low"].min())
        if lo <= 0 or hi < lo:
            continue
        span = (hi - lo) / lo
        if span > max_range + 1e-12:
            continue
        if best is None or span < best[0] - 1e-12 or (abs(span - best[0]) <= 1e-12 and length < best[1]):
            best = (span, length, hi, lo)
    if best is None:
        return None
    span, length, hi, lo = best
    return {"days": length, "high": hi, "low": lo, "range": span}


def stop_for_base(
    entry: float,
    base_low: float,
    *,
    stop_min_pct: float = DEFAULT_STOP_MIN_PCT,
    stop_max_pct: float = DEFAULT_STOP_MAX_PCT,
) -> dict[str, Any]:
    """Paper stop under the base low, forced into the 7–10% band or skipped."""
    reference = _cents(entry)
    raw = _cents(float(base_low) - STOP_CUSHION)
    if reference <= 0 or raw <= 0 or raw >= reference:
        return {"ok": False, "reason": "stop_invalid", "entry": reference, "raw_stop": raw}
    distance = (reference - raw) / reference
    if distance > stop_max_pct + 1e-9:
        return {
            "ok": False,
            "reason": "stop_too_wide",
            "entry": reference,
            "raw_stop": raw,
            "raw_distance": distance,
        }
    if distance < stop_min_pct - 1e-9:
        stop = _cents(reference * (1.0 - stop_min_pct))
        basis = "min_floor"
    else:
        stop = raw
        basis = "base_low"
    if stop <= 0 or stop >= reference:
        return {"ok": False, "reason": "stop_invalid", "entry": reference, "raw_stop": raw}
    risk = reference - stop
    return {
        "ok": True,
        "reason": None,
        "entry": reference,
        "stop_price": stop,
        "stop_pct": risk / reference,
        "stop_basis": basis,
        "target_1r": _cents(reference + risk),
        "target_2r": _cents(reference + (PARTIAL_R * risk)),
        "raw_stop": raw,
        "raw_distance": distance,
    }


def _sma(close: pd.Series, window: int) -> float | None:
    if len(close) < window:
        return None
    return float(close.iloc[-window:].mean())


def _rising(close: pd.Series, window: int) -> bool | None:
    if len(close) < window + SMA_SLOPE_BARS:
        return None
    now = _sma(close, window)
    prev = _sma(close.iloc[:-SMA_SLOPE_BARS], window)
    if now is None or prev is None:
        return None
    return now > prev


def rank_sectors(
    bars_by_symbol: dict[str, pd.DataFrame],
    asof: date | datetime | pd.Timestamp | str | None,
    etfs: list[str],
) -> list[dict[str, Any]]:
    """Strongest sector ETF first. Unscored ETFs are omitted."""
    ranked: list[dict[str, Any]] = []
    for etf in sorted({_clean_symbol(symbol) or "" for symbol in etfs} - {""}):
        frame = normalize_bars(bars_by_symbol.get(etf))
        if frame is None:
            continue
        stamp = _asof_timestamp(asof, frame)
        window = frame.loc[:stamp]
        if window.empty:
            continue
        close = window["close"].astype(float)
        legs = [value for value in (_return(close, lookback) for lookback in SECTOR_LOOKBACKS) if value is not None]
        if not legs:
            continue
        ranked.append({"symbol": etf, "score": sum(legs) / len(legs), "legs": len(legs)})
    ranked.sort(key=lambda row: (-float(row["score"]), str(row["symbol"])))
    count = len(ranked)
    for index, row in enumerate(ranked, start=1):
        row["rank"] = index
        row["count"] = count
    return ranked


def evaluate_symbol(
    symbol: str,
    bars: pd.DataFrame,
    asof: date | datetime | pd.Timestamp | str | None = None,
    *,
    sector_etf: str | None = None,
    sector_rank: int | None = None,
    sector_count: int = 0,
    sector_scored: bool = False,
    in_top_sector: bool = False,
    min_price: float = DEFAULT_MIN_PRICE,
    min_avg_dollar_volume: float = DEFAULT_MIN_AVG_DOLLAR_VOLUME,
    max_base_range: float = DEFAULT_MAX_BASE_RANGE,
    near_high_pct: float = DEFAULT_NEAR_HIGH_PCT,
    volume_multiple: float = DEFAULT_VOLUME_MULTIPLE,
    stop_min_pct: float = DEFAULT_STOP_MIN_PCT,
    stop_max_pct: float = DEFAULT_STOP_MAX_PCT,
    base_days_min: int = DEFAULT_BASE_MIN_DAYS,
    base_days_max: int = DEFAULT_BASE_MAX_DAYS,
) -> dict[str, Any]:
    """One name on one signal day. The first failing gate sets ``reject_reason``."""
    cleaned = _clean_symbol(symbol)
    if cleaned is None:
        return _blank(str(symbol), None, "invalid_symbol", "Not a plain stock ticker.")
    frame = normalize_bars(bars)
    if frame is None:
        return _blank(cleaned, None, "no_bars", "No daily bars.")
    stamp = _asof_timestamp(asof, frame)
    window = frame.loc[:stamp]
    asof_text = stamp.date().isoformat()
    if window.empty:
        return _blank(cleaned, asof_text, "no_bars", "No daily bars on or before this date.")
    if pd.Timestamp(window.index[-1]).date() != stamp.date():
        return _blank(cleaned, asof_text, "no_signal_bar", "No daily bar on the pass date, so there is no paper entry.")
    if len(window) < MIN_BARS:
        row = _blank(cleaned, asof_text, "insufficient_history", "Not enough daily history for a 52-week high.")
        row["bars"] = int(len(window))
        return row

    close = window["close"].astype(float)
    high = window["high"].astype(float)
    volume = window["volume"].astype(float)
    raw_close = float(close.iloc[-1])
    if raw_close < float(min_price):
        row = _blank(
            cleaned, asof_text, "below_min_price", f"Close {raw_close:.2f} is under the ${float(min_price):.2f} floor."
        )
        row["close"] = _cents(raw_close)
        return row
    prior = window.iloc[-(ADV_DAYS + 1) : -1]
    adv = float((prior["close"].astype(float) * prior["volume"].astype(float)).mean()) if len(prior) else 0.0
    if not math.isfinite(adv):
        adv = 0.0
    if adv < float(min_avg_dollar_volume):
        row = _blank(
            cleaned,
            asof_text,
            "illiquid",
            (
                f"50-session average dollar volume is ${adv / 1_000_000:.1f}M, "
                f"under the ${float(min_avg_dollar_volume) / 1_000_000:.1f}M floor."
            ),
        )
        row["close"] = _cents(raw_close)
        row["avg_dollar_volume"] = adv
        return row

    etf = _clean_symbol(sector_etf) if sector_etf else None
    row = _blank(cleaned, asof_text, "", "")
    row["close"] = _cents(raw_close)
    row["avg_dollar_volume"] = adv
    row["sector_etf"] = etf
    row["sector_rank"] = sector_rank
    row["sector_count"] = int(sector_count)
    if etf is None:
        row["reject_reason"] = "no_sector"
        row["chart_line"] = "No sector ETF on the scanner map, so the name is not in a top sector."
        return row
    if not sector_scored:
        row["reject_reason"] = "sector_unranked"
        row["chart_line"] = f"Sector {etf} has no 3-month or 6-month return on this pass."
        return row
    if not in_top_sector:
        row["reject_reason"] = "sector_not_top"
        row["chart_line"] = f"Sector {etf} rank {sector_rank} of {sector_count} is outside the top sector cut."
        return row

    high_52 = float(high.iloc[-MIN_BARS:].max())
    if high_52 <= 0 or raw_close < high_52 * (1.0 - float(near_high_pct)) - 1e-9:
        off = None if high_52 <= 0 else raw_close / high_52 - 1.0
        row["reject_reason"] = "not_near_high"
        row["chart_line"] = f"Close is {off:.1%} versus the 52-week high." if off is not None else "No 52-week high."
        return row

    sma50 = _sma(close, SMA_FAST)
    sma200 = _sma(close, SMA_SLOW)
    if sma50 is None or sma200 is None or raw_close <= sma50 or raw_close <= sma200:
        row["reject_reason"] = "below_sma"
        row["chart_line"] = "Close is not above both the 50-day and the 200-day average."
        return row
    rising50 = _rising(close, SMA_FAST)
    rising200 = _rising(close, SMA_SLOW)
    if not rising50 or not rising200:
        row["reject_reason"] = "sma_not_rising"
        row["chart_line"] = "The 50-day and 200-day averages are not both rising versus 20 sessions ago."
        return row

    base = find_base(window, min_days=base_days_min, max_days=base_days_max, max_range=max_base_range)
    if base is None:
        row["reject_reason"] = "no_tight_base"
        row["chart_line"] = "No 3- to 8-week base is tight enough."
        return row
    row["base_low"] = float(base["low"])
    row["base_high"] = float(base["high"])
    row["base_days"] = int(base["days"])
    row["base_range"] = float(base["range"])
    if raw_close <= float(base["high"]):
        row["reject_reason"] = "not_above_base"
        row["chart_line"] = "Close is not above the tight base high."
        return row

    prior_volume = volume.iloc[-(VOLUME_AVG_DAYS + 1) : -1]
    avg_volume = float(prior_volume.mean()) if len(prior_volume) else 0.0
    if not math.isfinite(avg_volume):
        avg_volume = 0.0
    signal_volume = float(volume.iloc[-1])
    if avg_volume <= 0 or signal_volume + 1e-9 < float(volume_multiple) * avg_volume:
        row["reject_reason"] = "volume_light"
        row["chart_line"] = (
            f"Breakout volume is under {float(volume_multiple):g} times the prior {VOLUME_AVG_DAYS}-session average."
        )
        return row

    relative = _return(close, RS_LOOKBACK)
    if relative is None:
        row["reject_reason"] = "no_relative_strength"
        row["chart_line"] = "Not enough history for a six-month return."
        return row
    row["relative_strength"] = float(relative)

    decision = stop_for_base(
        raw_close,
        float(base["low"]),
        stop_min_pct=stop_min_pct,
        stop_max_pct=stop_max_pct,
    )
    row["close"] = decision.get("entry")
    row["stop_basis"] = decision.get("stop_basis")
    row["raw_stop"] = decision.get("raw_stop")
    row["raw_distance"] = decision.get("raw_distance")
    if not decision.get("ok"):
        row["reject_reason"] = str(decision.get("reason") or "stop_invalid")
        if row["reject_reason"] == "stop_too_wide":
            distance = float(decision.get("raw_distance") or 0.0)
            row["chart_line"] = f"Base-low stop would be {distance:.1%} under the close, past the 10% cap."
        else:
            row["chart_line"] = "The base does not produce a stop under the close."
        return row

    row["qualified"] = True
    row["reject_reason"] = None
    row["stop_price"] = decision["stop_price"]
    row["stop_pct"] = decision["stop_pct"]
    row["stop_basis"] = decision["stop_basis"]
    row["target_1r"] = decision["target_1r"]
    row["target_2r"] = decision["target_2r"]
    row["chart_line"] = (
        f"Tight base {float(base['range']):.1%} over {int(base['days'])} sessions, "
        f"six-month {relative:+.0%}, sector {etf} rank {sector_rank} of {sector_count}."
    )
    return row


def rank_qualifiers(reads: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Tightest base first, then higher 126-day return, then symbol."""
    qualified = [read for read in reads if read.get("qualified")]
    qualified.sort(
        key=lambda read: (
            float(read.get("base_range") or 0.0),
            -float(read.get("relative_strength") or 0.0),
            str(read.get("symbol") or ""),
        )
    )
    return qualified


def _position_from_read(read: dict[str, Any]) -> dict[str, Any]:
    return {
        "symbol": read["symbol"],
        "side": "long",
        "entry_date": read["asof"],
        "entry_price": float(read["close"]),
        "stop_price": float(read["stop_price"]),
        "stop_pct": float(read["stop_pct"]),
        "stop_basis": read.get("stop_basis"),
        "target_1r": float(read["target_1r"]),
        "target_2r": float(read["target_2r"]),
        "base_low": float(read["base_low"]),
        "base_high": float(read["base_high"]),
        "base_days": int(read["base_days"]),
        "base_range": float(read["base_range"]),
        "relative_strength": float(read["relative_strength"]),
        "sector_etf": read.get("sector_etf"),
        "sector_rank": read.get("sector_rank"),
        "sector_count": read.get("sector_count"),
        "shares_remaining": SHARES,
        "status": "open",
        "partial_date": None,
        "partial_price": None,
        "closed_date": None,
        "exit_price": None,
        "exit_kind": None,
        "last_asof": read["asof"],
        "last_close": float(read["close"]),
        "best_close": float(read["close"]),
    }


def walk_position(
    position: dict[str, Any],
    bars: pd.DataFrame,
    asof: date | datetime | pd.Timestamp | str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Apply paper exits on sessions after ``last_asof``. Does not place an order."""
    pos = dict(position)
    frame = normalize_bars(bars)
    if frame is None:
        return pos, []
    stamp = _asof_timestamp(asof, frame)
    window = frame.loc[:stamp]
    if window.empty:
        return pos, []
    try:
        entry_day = _parse_day(str(pos["entry_date"]))
        last_day = _parse_day(str(pos.get("last_asof") or pos["entry_date"]))
        stop = float(pos["stop_price"])
        target_1r = float(pos["target_1r"])
        target_2r = float(pos["target_2r"])
        shares = int(pos.get("shares_remaining") or 0)
    except (KeyError, TypeError, ValueError):
        LOG.warning("Swing paper position missing stop fields: %s", pos.get("symbol"))
        return pos, []
    if shares <= 0 or pos.get("closed_date"):
        return pos, []

    sma = window["close"].astype(float).rolling(TRAIL_SMA).mean()
    events: list[dict[str, Any]] = []
    best = float(pos.get("best_close") or pos.get("entry_price") or 0.0)
    for ts, row in window.iterrows():
        session = pd.Timestamp(ts).date()
        if session <= last_day:
            continue
        px = _cents(float(row["close"]))
        if px <= 0:
            continue
        best = max(best, px)
        sma_raw = sma.loc[ts]
        sma_value = float(sma_raw) if pd.notna(sma_raw) else None
        held_days = (session - entry_day).days
        kind = None
        shares_before = shares
        if px <= stop:
            kind = KIND_STOPPED
            shares = 0
        elif shares == SHARES and px >= target_2r:
            kind = KIND_PARTIAL
            shares = SHARES - PARTIAL_SELL
        elif shares < SHARES and sma_value is not None and px < sma_value:
            kind = KIND_TRAILED
            shares = 0
        elif shares == SHARES and held_days >= TIME_STOP_DAYS and best < target_1r:
            kind = KIND_TIME
            shares = 0

        pos["last_close"] = px
        pos["last_asof"] = session.isoformat()
        pos["best_close"] = best
        pos["shares_remaining"] = shares
        if kind is None:
            continue
        if kind == KIND_PARTIAL:
            pos["status"] = "partial"
            pos["partial_date"] = session.isoformat()
            pos["partial_price"] = px
        else:
            pos["status"] = kind
            pos["closed_date"] = session.isoformat()
            pos["exit_price"] = px
            pos["exit_kind"] = kind
            pos["shares_remaining"] = 0
        events.append(
            {
                "symbol": pos.get("symbol"),
                "kind": kind,
                "date": session.isoformat(),
                "close": px,
                "stop_price": stop,
                "target_1r": target_1r,
                "target_2r": target_2r,
                "sma21": None if sma_value is None else float(sma_value),
                "best_close": best,
                "entry_date": entry_day.isoformat(),
                "entry_price": float(pos.get("entry_price") or 0.0),
                "shares_before": shares_before,
                "sector_etf": pos.get("sector_etf"),
                "sector_rank": pos.get("sector_rank"),
                "sector_count": pos.get("sector_count"),
            }
        )
        if shares <= 0:
            break
    pos["best_close"] = best
    return pos, events


def _diagnostics() -> dict[str, int]:
    keys = (
        "considered",
        "insufficient_history",
        "below_min_price",
        "illiquid",
        "no_sector",
        "sector_unranked",
        "sector_not_top",
        "not_near_high",
        "below_sma",
        "sma_not_rising",
        "no_tight_base",
        "not_above_base",
        "volume_light",
        "stop_too_wide",
        "stop_invalid",
        "no_relative_strength",
        "no_bars",
        "invalid_symbol",
        "no_signal_bar",
        "qualifiers",
        "paper_entries",
        "partial",
        "trailed_out",
        "time_stop",
        "stopped",
        "sectors_ranked",
    )
    return {key: 0 for key in keys}


def apply_weekly_pass(
    book: dict[str, Any] | None,
    bars_by_symbol: dict[str, pd.DataFrame],
    *,
    asof: date | datetime | pd.Timestamp | str | None = None,
    sector_by_symbol: dict[str, str] | None = None,
    max_names: int = DEFAULT_MAX_NAMES,
    min_price: float = DEFAULT_MIN_PRICE,
    min_avg_dollar_volume: float = DEFAULT_MIN_AVG_DOLLAR_VOLUME,
    top_sectors: int = DEFAULT_TOP_SECTORS,
    max_base_range: float = DEFAULT_MAX_BASE_RANGE,
    near_high_pct: float = DEFAULT_NEAR_HIGH_PCT,
    volume_multiple: float = DEFAULT_VOLUME_MULTIPLE,
    stop_min_pct: float = DEFAULT_STOP_MIN_PCT,
    stop_max_pct: float = DEFAULT_STOP_MAX_PCT,
    base_days_min: int = DEFAULT_BASE_MIN_DAYS,
    base_days_max: int = DEFAULT_BASE_MAX_DAYS,
    sector_etfs: list[str] | None = None,
    risk_dollars: float = 1000.0,
    envelope: Any | None = None,
    regime_bars: dict[str, pd.DataFrame] | None = None,
) -> dict[str, Any]:
    """Update the paper book and build one alert payload. Does not write or send.

    ``risk_dollars`` is printed on entry alerts only. It does not size an order.
    ``envelope`` may skip a new entry and attach a suggested share count. It
    does not change the base, stop, partial, trail, or time stop. Omit it to
    keep the locked path.
    """
    _warn_locked_rules()
    state = empty_book()
    if isinstance(book, dict):
        state["positions"] = [dict(pos) for pos in book.get("positions") or []]

    normalized = [got for got in (normalize_bars(frame) for frame in bars_by_symbol.values()) if got is not None]
    if asof is not None:
        anchor = normalized[0] if normalized else pd.DataFrame({"close": [1.0]}, index=[pd.Timestamp("2000-01-03")])
        stamp = _asof_timestamp(asof, anchor)
    elif normalized:
        stamp = pd.Timestamp(normalized[0].index[-1]).normalize()
    else:
        stamp = pd.Timestamp(datetime.now(_NY).date())

    events: list[dict[str, Any]] = []
    for index, pos in enumerate(state["positions"]):
        if pos.get("closed_date"):
            continue
        symbol = str(pos.get("symbol") or "")
        bars = bars_by_symbol.get(symbol)
        if bars is None:
            continue
        updated, walked = walk_position(pos, bars, stamp)
        state["positions"][index] = updated
        events.extend(walked)

    etf_universe = sector_etfs if sector_etfs is not None else default_sector_etfs()
    etf_set = {cleaned for cleaned in (_clean_symbol(symbol) for symbol in etf_universe) if cleaned}
    sector_rows = rank_sectors(bars_by_symbol, stamp, sorted(etf_set))
    by_etf = {str(row["symbol"]): row for row in sector_rows}
    mapping = {
        cleaned: etf
        for key, value in (sector_by_symbol or {}).items()
        if (cleaned := _clean_symbol(str(key))) and (etf := _clean_symbol(str(value)))
    }
    top_cut = max(1, int(top_sectors))
    top = {str(row["symbol"]) for row in sector_rows[:top_cut]}

    diagnostics = _diagnostics()
    diagnostics["sectors_ranked"] = len(sector_rows)
    reads: list[dict[str, Any]] = []
    for symbol, bars in bars_by_symbol.items():
        cleaned = _clean_symbol(str(symbol))
        if cleaned is None or cleaned in etf_set:
            continue
        etf = mapping.get(cleaned)
        sector_row = by_etf.get(etf or "")
        read = evaluate_symbol(
            cleaned,
            bars,
            stamp,
            sector_etf=etf,
            sector_rank=None if sector_row is None else int(sector_row["rank"]),
            sector_count=0 if sector_row is None else int(sector_row["count"]),
            sector_scored=sector_row is not None,
            in_top_sector=bool(etf and etf in top),
            min_price=min_price,
            min_avg_dollar_volume=min_avg_dollar_volume,
            max_base_range=max_base_range,
            near_high_pct=near_high_pct,
            volume_multiple=volume_multiple,
            stop_min_pct=stop_min_pct,
            stop_max_pct=stop_max_pct,
            base_days_min=base_days_min,
            base_days_max=base_days_max,
        )
        reads.append(read)
        diagnostics["considered"] += 1
        reason = read.get("reject_reason")
        if reason in diagnostics:
            diagnostics[str(reason)] += 1

    ranked = rank_qualifiers(reads)
    diagnostics["qualifiers"] = len(ranked)
    open_symbols = {
        str(pos.get("symbol"))
        for pos in state["positions"]
        if not pos.get("closed_date") and int(pos.get("shares_remaining") or 0) > 0
    }
    exited_now = {str(event.get("symbol")) for event in events if event.get("kind") != KIND_PARTIAL}
    cap = max(1, min(MAX_NAMES_CAP, int(max_names)))
    new_entries: list[dict[str, Any]] = []
    envelope_on = envelope is not None and bool(getattr(envelope, "enabled", False))
    envelope_notice: str | None = None
    kill = None
    heat_dollars = 0.0
    if envelope_on:
        from core.paper_risk_envelope import evaluate_kill_switch, open_heat_dollars

        diagnostics["risk_envelope_enabled"] = 1
        diagnostics["risk_envelope_blocked_kill_switch"] = 0
        diagnostics["risk_envelope_blocked_heat"] = 0
        diagnostics["risk_envelope_blocked_size"] = 0
        kill = evaluate_kill_switch(regime_bars if regime_bars is not None else bars_by_symbol, stamp, envelope)
        heat_dollars = open_heat_dollars(state["positions"], swing=True)
    eligible: list[dict[str, Any]] = []
    for read in ranked:
        symbol = str(read["symbol"])
        if symbol in open_symbols or symbol in exited_now:
            continue
        if read.get("close") is None or read.get("asof") is None:
            continue
        eligible.append(read)
        if len(eligible) >= cap:
            break
    skipped_envelope: list[str] = []
    for read in eligible:
        symbol = str(read["symbol"])
        if envelope_on:
            from core.paper_risk_envelope import atr_asof, size_entry

            if kill is None or kill.blocked:
                diagnostics["risk_envelope_blocked_kill_switch"] += 1
                skipped_envelope.append(symbol)
                continue
            decision = size_entry(
                entry=float(read["close"]),
                stop=float(read["stop_price"]),
                atr=atr_asof(bars_by_symbol.get(symbol), stamp, int(envelope.atr_window)),
                heat_dollars=heat_dollars,
                settings=envelope,
                kill=kill,
            )
            if not decision.accepted:
                if decision.reason == "heat_cap":
                    diagnostics["risk_envelope_blocked_heat"] += 1
                else:
                    diagnostics["risk_envelope_blocked_size"] += 1
                skipped_envelope.append(symbol)
                continue
            read["risk_envelope"] = decision.as_dict()
            read["risk_envelope_line"] = decision.line
            heat_dollars += decision.risk_dollars
        pos = _position_from_read(read)
        if read.get("risk_envelope"):
            pos["risk_envelope"] = read["risk_envelope"]
        state["positions"].append(pos)
        open_symbols.add(symbol)
        new_entries.append(read)
    if envelope_on and (skipped_envelope or (kill is not None and kill.blocked)):
        from core.paper_risk_envelope import kill_switch_notice

        heat_frac = heat_dollars / float(envelope.account_equity) if float(envelope.account_equity) > 0 else 0.0
        if kill is not None and kill.blocked:
            envelope_notice = kill_switch_notice(kill, heat_frac, envelope)
        else:
            envelope_notice = (
                "Paper risk envelope skipped "
                + ", ".join(skipped_envelope)
                + ". The locked handful is not refilled. Not an order."
            )

    diagnostics["paper_entries"] = len(new_entries)
    for event in events:
        kind = str(event.get("kind") or "")
        if kind in diagnostics:
            diagnostics[kind] += 1
    embed = build_embed(new_entries, events, risk_dollars=risk_dollars, envelope_notice=envelope_notice)
    return {
        "book": state,
        "asof": stamp.date().isoformat(),
        "embed": embed,
        "mobile_text": format_mobile_text(embed) if embed else "",
        "diagnostics": diagnostics,
        "paper_entries": [str(read["symbol"]) for read in new_entries],
        "position_updates": [str(event.get("symbol")) for event in events],
        "events": events,
        "ranked": [str(read["symbol"]) for read in ranked],
        "reads": reads,
        "sectors": sector_rows,
    }


def _field(name: str, value: str) -> dict[str, Any]:
    text = value if len(value) <= 1000 else value[:997] + "..."
    return {"name": name[:250], "value": text, "inline": False}


def _entry_value(read: dict[str, Any], risk_dollars: float) -> str:
    if read.get("stop_basis") == "min_floor":
        stop_line = (
            f"Stop {float(read['stop_price']):.2f} ({float(read['stop_pct']):.1%} below the reference close). "
            "The base low was inside 7%, so the paper stop is the 7% floor."
        )
    else:
        stop_line = (
            f"Stop {float(read['stop_price']):.2f} ({float(read['stop_pct']):.1%} below the reference close), "
            "one cent under the base low."
        )
    return (
        f"Sector {read.get('sector_etf')} rank {read.get('sector_rank')} of {read.get('sector_count')}\n"
        f"Paper reference close {float(read['close']):.2f} on {read.get('asof')}.\n"
        f"{stop_line}\n"
        f"{_paper_share_line(read, risk_dollars)}\n"
        + (f"{read['risk_envelope_line']}\n" if read.get("risk_envelope_line") else "")
        + f"2R target {float(read['target_2r']):.2f}. Paper-sell one third there.\n"
        "Trail the remaining two thirds on a close below the 21-day average.\n"
        f"Time stop: paper-exit after 8 weeks (56 calendar days) if the close never reached "
        f"+1R ({float(read['target_1r']):.2f})."
    )


def _event_value(event: dict[str, Any]) -> str:
    kind = str(event.get("kind") or "")
    px = float(event.get("close") or 0.0)
    day = event.get("date")
    if kind == KIND_PARTIAL:
        body = (
            f"Close {px:.2f} on {day} reached the 2R target {float(event['target_2r']):.2f}.\n"
            "Paper-sold one third. Two thirds remain.\n"
            "Trail: paper-exit the rest on a close below the 21-day average."
        )
    elif kind == KIND_TRAILED:
        sma = event.get("sma21")
        sma_text = f"{float(sma):.2f}" if sma is not None else "n/a"
        body = (
            f"Close {px:.2f} on {day} is below the 21-day average {sma_text}.\n"
            "The remaining two thirds are paper-exited."
        )
    elif kind == KIND_TIME:
        body = (
            f"8 weeks after {event.get('entry_date')} the best close was {float(event.get('best_close') or 0):.2f}, "
            f"under +1R at {float(event['target_1r']):.2f}.\n"
            f"Paper-exit at the close {px:.2f}."
        )
    else:
        portion = (
            "the remaining two thirds" if int(event.get("shares_before") or SHARES) < SHARES else "the paper position"
        )
        body = (
            f"Close {px:.2f} on {day} is at or under the stop {float(event['stop_price']):.2f}.\nPaper-exit {portion}."
        )
    return body + "\nNot a live order. Not proven."


def _paper_share_line(read: dict[str, Any], risk_dollars: float) -> str:
    from core.paper_display import paper_share_line

    return paper_share_line(float(read["close"]), float(read["stop_price"]), risk_dollars)


def build_embed(
    new_entries: list[dict[str, Any]],
    events: list[dict[str, Any]],
    *,
    risk_dollars: float = 1000.0,
    envelope_notice: str | None = None,
) -> dict[str, Any] | None:
    if not new_entries and not events and not envelope_notice:
        return None
    fields: list[dict[str, Any]] = []
    for read in new_entries:
        fields.append(_field(f"{read['symbol']} · PAPER entry", _entry_value(read, risk_dollars)))
    if envelope_notice:
        fields.append(_field("Paper risk envelope", envelope_notice))
    for event in events:
        label = KIND_LABELS.get(str(event.get("kind")), str(event.get("kind")))
        fields.append(_field(f"{event.get('symbol')} · {label}", _event_value(event)))
    return {
        "title": "PAPER · Swing book",
        "description": PAPER_CAVEAT,
        "color": 0x1F6F8B,
        "fields": fields[:25],
        "footer": {"text": PAPER_FOOTER},
    }


def format_mobile_text(embed: dict[str, Any] | None) -> str:
    if not embed:
        return ""
    lines = [str(embed.get("title") or ""), str(embed.get("description") or "")]
    for field in embed.get("fields") or []:
        lines.append("")
        lines.append(str(field.get("name") or ""))
        lines.append(str(field.get("value") or ""))
    footer = embed.get("footer") or {}
    if isinstance(footer, dict) and footer.get("text"):
        lines.append("")
        lines.append(str(footer["text"]))
    return "\n".join(lines).strip()


def load_book(skill_dir: Path | str) -> dict[str, Any]:
    path = book_path(skill_dir)
    if not path.exists():
        return empty_book()
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Swing paper book unreadable, leaving it untouched: %s", exc)
        raise
    if not isinstance(payload, dict):
        raise ValueError("swing paper book is not an object")
    payload.setdefault("positions", [])
    return payload


def save_book(skill_dir: Path | str, book: dict[str, Any]) -> None:
    path = book_path(skill_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(book, indent=2, sort_keys=True))
    tmp.replace(path)


def deliver_swing_paper_alerts(
    skill_dir: Path | str,
    *,
    now: datetime | None = None,
    bars_by_symbol: dict[str, pd.DataFrame] | None = None,
    fetch_bars: Callable[[str, datetime], pd.DataFrame] | None = None,
    send_embed: Callable[[dict[str, Any]], bool] | None = None,
    universe: list[str] | None = None,
    scan_universe: list[str] | None = None,
    sector_by_symbol: dict[str, str] | None = None,
    sector_etfs: list[str] | None = None,
) -> dict[str, Any]:
    """One Friday pass. When the flag is off, return before any price read or webhook."""
    root = Path(skill_dir)
    from config import get_swing_paper_alerts_enabled

    if not get_swing_paper_alerts_enabled(root):
        return {
            "enabled": False,
            "sent": False,
            "reason": "SWING_PAPER_ALERTS_ENABLED is off",
            "paper_entries": 0,
            "position_updates": 0,
        }

    moment = now or datetime.now(_NY)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=_NY)
    try:
        book = load_book(root)
    except (OSError, json.JSONDecodeError, ValueError):
        return {
            "enabled": True,
            "sent": False,
            "reason": "paper book unreadable",
            "paper_entries": 0,
            "position_updates": 0,
        }

    from config import (
        get_paper_alert_risk_dollars,
        get_swing_paper_base_max_days,
        get_swing_paper_base_min_days,
        get_swing_paper_max_base_range,
        get_swing_paper_max_history_fetch,
        get_swing_paper_max_names,
        get_swing_paper_min_avg_dollar_volume,
        get_swing_paper_min_price,
        get_swing_paper_near_high_pct,
        get_swing_paper_stop_max_pct,
        get_swing_paper_stop_min_pct,
        get_swing_paper_top_sectors,
        get_swing_paper_volume_multiple,
    )

    history_stats = {
        "universe_size": 0,
        "cache_hits": 0,
        "network_fetches": 0,
        "skipped_over_fetch_cap": 0,
    }
    etfs = sector_etfs if sector_etfs is not None else default_sector_etfs()
    if bars_by_symbol is None:
        symbols = resolve_universe(root, universe, scan_universe=scan_universe)
        history_stats["universe_size"] = len(symbols)
        open_symbols: list[str] = []
        for pos in book.get("positions") or []:
            if pos.get("closed_date"):
                continue
            symbol = _clean_symbol(str(pos.get("symbol") or ""))
            if symbol and symbol not in open_symbols:
                open_symbols.append(symbol)
        try:
            from core.swing_paper_shadow import shadow_open_symbols

            for symbol in shadow_open_symbols(root):
                if symbol not in open_symbols:
                    open_symbols.append(symbol)
        except Exception as exc:
            LOG.warning("Swing paper shadow names were not added to the price read: %s", exc)
        if not symbols and not open_symbols:
            LOG.info("Swing paper enabled but the scan watchlist is empty")
            return {
                "enabled": True,
                "sent": False,
                "reason": "scan watchlist empty",
                "paper_entries": 0,
                "position_updates": 0,
                "diagnostics": history_stats,
            }
        bars_by_symbol, history_stats = _load_bars(
            root,
            symbols,
            open_symbols,
            etfs,
            moment,
            fetch_bars=fetch_bars,
            max_network=get_swing_paper_max_history_fetch(root),
        )
        history_stats["universe_size"] = len(symbols)

    if sector_by_symbol is None:
        sector_by_symbol = load_sector_map(root)
    result = apply_weekly_pass(
        book,
        bars_by_symbol,
        asof=moment,
        sector_by_symbol=sector_by_symbol,
        max_names=get_swing_paper_max_names(root),
        min_price=get_swing_paper_min_price(root),
        min_avg_dollar_volume=get_swing_paper_min_avg_dollar_volume(root),
        top_sectors=get_swing_paper_top_sectors(root),
        max_base_range=get_swing_paper_max_base_range(root),
        near_high_pct=get_swing_paper_near_high_pct(root),
        volume_multiple=get_swing_paper_volume_multiple(root),
        stop_min_pct=get_swing_paper_stop_min_pct(root),
        stop_max_pct=get_swing_paper_stop_max_pct(root),
        base_days_min=get_swing_paper_base_min_days(root),
        base_days_max=get_swing_paper_base_max_days(root),
        sector_etfs=etfs,
        risk_dollars=get_paper_alert_risk_dollars(root),
        envelope=_paper_envelope(root),
        regime_bars=_regime_bars(root, bars_by_symbol, fetch_bars, moment),
    )
    embed = result.get("embed")
    sent = False
    if embed:
        sender = send_embed or _default_send
        try:
            sent = bool(sender(embed))
        except Exception as exc:
            LOG.warning("Swing paper Discord send failed: %s", exc)
            sent = False
        if not sent:
            return {
                "enabled": True,
                "sent": False,
                "reason": "discord send failed",
                "asof": result.get("asof"),
                "paper_entries": len(result.get("paper_entries") or []),
                "position_updates": len(result.get("position_updates") or []),
                "symbols": {
                    "paper_entries": result.get("paper_entries") or [],
                    "position_updates": result.get("position_updates") or [],
                },
                "mobile_text": result.get("mobile_text") or "",
                "diagnostics": {**(result.get("diagnostics") or {}), **history_stats},
            }
    save_book(root, result["book"])
    try:
        from core.paper_book_ledger import record_book

        record_book(root, "swing", result["book"], bars_by_symbol, result.get("asof"))
    except Exception as exc:
        LOG.warning("Swing paper ledger failed: %s", exc)
    try:
        from core.swing_paper_shadow import commit_swing_shadow

        commit_swing_shadow(
            root,
            bars_by_symbol,
            result,
            max_names=get_swing_paper_max_names(root),
        )
    except Exception as exc:
        LOG.warning("Swing paper shadow failed: %s", exc)
    return {
        "enabled": True,
        "sent": sent,
        "reason": None if embed else "nothing new to alert",
        "asof": result.get("asof"),
        "paper_entries": len(result.get("paper_entries") or []),
        "position_updates": len(result.get("position_updates") or []),
        "symbols": {
            "paper_entries": result.get("paper_entries") or [],
            "position_updates": result.get("position_updates") or [],
        },
        "mobile_text": result.get("mobile_text") or "",
        "diagnostics": {**(result.get("diagnostics") or {}), **history_stats},
    }


def _load_bars(
    skill_dir: Path,
    symbols: list[str],
    open_symbols: list[str],
    sector_etfs: list[str],
    moment: datetime,
    *,
    fetch_bars: Callable[[str, datetime], pd.DataFrame] | None,
    max_network: int,
) -> tuple[dict[str, pd.DataFrame], dict[str, int]]:
    """Cache first. The network cap skips new names after it is exhausted.

    Open paper names do not consume the cap and are still fetched when the cap
    is already full, so a held name can update. Sector ETFs are requested
    before new watchlist names.
    """
    fetcher = fetch_bars or (lambda symbol, when: _default_fetch(symbol, when, skill_dir))
    bars: dict[str, pd.DataFrame] = {}
    cache_hits = 0
    capped_fetches = 0
    open_fetches = 0
    skipped = 0

    def take(symbol: str, *, exempt: bool) -> None:
        nonlocal cache_hits, capped_fetches, open_fetches, skipped
        if symbol in bars:
            return
        cached = _cached_daily_bars(skill_dir, symbol)
        if cached is not None:
            bars[symbol] = cached
            cache_hits += 1
            return
        if not exempt and capped_fetches >= max_network:
            skipped += 1
            return
        try:
            bars[symbol] = fetcher(symbol, moment)
        except Exception as exc:
            LOG.warning("Swing paper history failed for %s: %s", symbol, exc)
            bars[symbol] = pd.DataFrame()
        if exempt:
            open_fetches += 1
        else:
            capped_fetches += 1

    for symbol in open_symbols:
        take(symbol, exempt=True)
    for symbol in sector_etfs:
        cleaned = _clean_symbol(symbol)
        if cleaned:
            take(cleaned, exempt=False)
    for symbol in symbols:
        take(symbol, exempt=False)
    return bars, {
        "universe_size": len(symbols),
        "cache_hits": cache_hits,
        "network_fetches": open_fetches + capped_fetches,
        "skipped_over_fetch_cap": skipped,
    }


def _cached_daily_bars(skill_dir: Path, symbol: str) -> pd.DataFrame | None:
    try:
        from config import get_backtest_price_cache_dir

        raw = get_backtest_price_cache_dir(skill_dir)
    except Exception as exc:
        LOG.warning("Swing paper price-cache config failed: %s", exc)
        return None
    if not str(raw or "").strip():
        return None
    try:
        from backtest import read_price_cache_frame, resolve_price_cache_dir

        cache_dir = resolve_price_cache_dir(raw, skill_dir)
        if cache_dir is None or not cache_dir.is_dir():
            return None
        frame = read_price_cache_frame(cache_dir, symbol)
    except Exception as exc:
        LOG.warning("Swing paper price-cache read failed for %s: %s", symbol, exc)
        return None
    if frame is None or frame.empty:
        return None
    return frame


def _paper_envelope(skill_dir: Path) -> Any:
    from core.paper_risk_envelope import settings_from_config

    return settings_from_config(skill_dir)


def _regime_bars(
    skill_dir: Path,
    bars_by_symbol: dict[str, pd.DataFrame] | None,
    fetch_bars: Callable[[str, datetime], pd.DataFrame] | None,
    moment: datetime,
) -> dict[str, pd.DataFrame] | None:
    """SPY, QQQ, and VIX for the kill switch. No fetch while the envelope is off."""
    from core.paper_risk_envelope import REGIME_SYMBOLS

    if not _paper_envelope(skill_dir).enabled:
        return None

    def _fetch(symbol: str) -> pd.DataFrame | None:
        try:
            if fetch_bars is not None:
                return fetch_bars(symbol, moment)
            return _default_fetch(symbol, moment, skill_dir)
        except Exception as exc:
            LOG.warning("Paper risk envelope regime read failed for %s: %s", symbol, exc)
            return None

    out: dict[str, pd.DataFrame] = {}
    for symbol in REGIME_SYMBOLS:
        frame = None if bars_by_symbol is None else bars_by_symbol.get(symbol)
        if frame is None:
            frame = _fetch(symbol)
        if frame is not None:
            out[symbol] = frame
    return out


def _default_fetch(symbol: str, moment: datetime, skill_dir: Path) -> pd.DataFrame:
    """Daily history only. No order call. Runs only after the alert flag is on and the cache misses."""
    from market_data import get_daily_history

    return get_daily_history(symbol, days=HISTORY_DAYS, skill_dir=skill_dir, end_date=moment.date())


def _default_send(embed: dict[str, Any]) -> bool:
    from notifier import send_embed_alert

    return bool(send_embed_alert(embed))


def render_fit_report(result: dict[str, Any], *, title: str, note: str) -> str:
    """One-pass counts and one alert. Not a search over the thresholds."""
    diagnostics = result.get("diagnostics") or {}
    lines = [
        f"# {title}",
        "",
        note,
        "",
        "## Rules as coded",
        "",
        rules_as_coded(),
        "",
        "## Counts",
        "",
        f"As of {result.get('asof')}.",
        f"Names considered: {diagnostics.get('considered', 0)}.",
        f"Qualifiers: {diagnostics.get('qualifiers', 0)}.",
        f"Paper entries: {', '.join(result.get('paper_entries') or []) or 'none'}.",
        f"Ranked qualifiers: {', '.join(result.get('ranked') or []) or 'none'}.",
        f"Sectors ranked: {diagnostics.get('sectors_ranked', 0)}.",
    ]
    for key in (
        "below_min_price",
        "illiquid",
        "no_sector",
        "sector_unranked",
        "sector_not_top",
        "not_near_high",
        "below_sma",
        "sma_not_rising",
        "no_tight_base",
        "not_above_base",
        "volume_light",
        "stop_too_wide",
        "insufficient_history",
        "no_signal_bar",
    ):
        count = int(diagnostics.get(key) or 0)
        if count:
            lines.append(f"{key}: {count}.")
    lines.extend(
        [
            "",
            "| Symbol | Result | Close | Stop | Base range | 126-day return | Sector |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    reads = sorted(result.get("reads") or [], key=lambda row: str(row.get("symbol")))
    for read in reads:
        result_text = "qualifier" if read.get("qualified") else str(read.get("reject_reason") or "")
        close = read.get("close")
        stop = read.get("stop_price")
        span = read.get("base_range")
        rs = read.get("relative_strength")
        sector = read.get("sector_etf") or ""
        rank = read.get("sector_rank")
        sector_text = f"{sector} rank {rank}" if sector and rank else sector or ""
        lines.append(
            "| {symbol} | {result} | {close} | {stop} | {span} | {rs} | {sector} |".format(
                symbol=read.get("symbol"),
                result=result_text,
                close="" if close is None else f"{float(close):.2f}",
                stop="" if stop is None else f"{float(stop):.2f}",
                span="" if span is None else f"{float(span):.1%}",
                rs="" if rs is None else f"{float(rs):+.1%}",
                sector=sector_text,
            )
        )
    sample = str(result.get("mobile_text") or "").strip()
    lines.extend(
        [
            "",
            "## Sample alert",
            "",
            "Formatter output from this single pass. Fixture prices are constructed. Not a live order and not a market quote.",
            "",
            "```",
            sample or "(no alert on this pass)",
            "```",
            "",
        ]
    )
    return "\n".join(lines)
