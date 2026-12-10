"""Paper-only conviction book.

Sam confirmed this book on 2026-11-29. It is a handful of liquid long-only
names, held for months. Chart shapes are labeled alternatives, not one score,
and not the daily 2–8 week swing scanner.

Nothing in this module places, sizes, or routes an order. Discord alerts are
sent only when ``CONVICTION_PAPER_ALERTS_ENABLED`` is on. That flag defaults
off. Company stories are never invented and no model is called. If a story is
not already written down for the operator, the line is "Sam to confirm".

The default universe is the scanner's S&P 1500 watchlist. A name that list
does not contain cannot be surfaced. Daily bars are read from the existing
backtest price cache when that directory is set. The scanner does not leave
its own bars on disk, so a cache miss uses the same daily-history fetch the
bot already has, capped at 1500 names, and only when alerts are enabled.
"""

from __future__ import annotations

import json
import logging
import math
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

import pandas as pd

LOG = logging.getLogger(__name__)

ARCHETYPE_BREAKOUT = "breakout_at_highs"
ARCHETYPE_PULLBACK = "leader_pullback"
ARCHETYPE_TURN = "turn_off_lows"
ARCHETYPE_RUNNING = "running_near_highs"

ARCHETYPE_LABELS = {
    ARCHETYPE_BREAKOUT: "breakout at highs",
    ARCHETYPE_PULLBACK: "leader pullback",
    ARCHETYPE_TURN: "turn off the lows",
    ARCHETYPE_RUNNING: "already running near highs",
}

ARCHETYPE_ORDER = (
    ARCHETYPE_BREAKOUT,
    ARCHETYPE_PULLBACK,
    ARCHETYPE_TURN,
    ARCHETYPE_RUNNING,
)

# A year of daily bars so the 52-week high is actually a year.
MIN_BARS = 252
ADV_DAYS = 50
SMA_FAST = 50
SMA_SLOW = 200
R21 = 21
R63 = 63
RS_LOOKBACK = 126
# 50-day average of close * volume. Not market cap and not index membership.
DEFAULT_MIN_AVG_DOLLAR_VOLUME = 5_000_000.0
DEFAULT_MIN_PRICE = 3.0
DEFAULT_MAX_NAMES = 5
MAX_NAMES_CAP = 8
RANKING_ID = "archetype_round_robin_then_dollar_volume_desc"
EXIT_ID = "max_pain_close_or_never_worked"
ADDS_ID = "suggestion_only_first_buy_stop_unchanged"
SCHEDULE_ID = "weekdays_16:25_america_new_york"
RUNNING_REQUIRES_EXPLICIT_STORY = True

# Hard reject: a leader that already went parabolic and is breaking down.
# "About 40% off the high" and "about a -28% month", under the 50-day.
PARABOLIC_RUN = 1.0
BREAKDOWN_OFF_CLOSE = 0.38
BREAKDOWN_MONTH = -0.25

# Breakout at/near the highs after a real run (about a double). The recent
# month is up, but not already a vertical chase.
BREAKOUT_OFF_HIGH = 0.05
BREAKOUT_R126 = 0.80
BREAKOUT_R21_MAX = 0.30

# Leader pullback: 15–30% under the 52-week closing high, below the 50-day,
# still above the 200-day. The recent month is the pullback, not a crash.
PULLBACK_OFF_MIN = 0.15
PULLBACK_OFF_MAX = 0.30
PULLBACK_R21_MIN = -0.20
PULLBACK_R126 = 0.25

# Turn off the lows: a deep drawdown, with the turn already in the price.
TURN_OFF_CLOSE = 0.40
TURN_R21 = 0.20

# Already running near the highs. Chart match only, unless the story is explicit.
RUNNING_OFF_HIGH = 0.10
RUNNING_R21 = 0.30
RUNNING_R126 = 0.50

# Hold plan. Max pain is per name, 10–20% from the first paper buy.
WORKING_GAIN = 0.08
NEVER_WORKED_DAYS = 60
NEVER_WORKED_MFE = 0.08
CUT_COOLDOWN_DAYS = 30
STORY_ALERT_COOLDOWN_DAYS = 30
MAX_PAIN_MIN = 10.0
MAX_PAIN_MAX = 20.0
_ARCHETYPE_DEFAULT_PAIN = {
    ARCHETYPE_BREAKOUT: 12.0,
    ARCHETYPE_PULLBACK: 15.0,
    ARCHETYPE_TURN: 15.0,
    ARCHETYPE_RUNNING: 20.0,
}

PAPER_CAVEAT = "PAPER only. Not a live order. This book is not a proven SPY-beating mechanical system."
HOLD_PLAN = (
    "Hold for months. Add only if it is working. "
    "Each name has its own max pain, 10–20% from the first paper buy. "
    "Sit through a dip until that max pain. A smaller dip is not a cut. "
    "A name held for months that never got going is still a paper cut."
)
STORY_UNCONFIRMED = "Sam to confirm"
_SYMBOL_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
_NY = ZoneInfo("America/New_York")


def rule_fingerprint() -> dict[str, Any]:
    """Ranking, entry, and exit constants this module actually uses.

    Compared with ``paper_book_rules_v1.json``. A mismatch is a warning.
    The spec file is not rewritten from here.
    """
    return {
        "ranking_id": RANKING_ID,
        "archetype_order": list(ARCHETYPE_ORDER),
        "min_bars": MIN_BARS,
        "adv_days": ADV_DAYS,
        "sma_fast": SMA_FAST,
        "sma_slow": SMA_SLOW,
        "r21": R21,
        "r63": R63,
        "r126": RS_LOOKBACK,
        "min_price_default": DEFAULT_MIN_PRICE,
        "min_avg_dollar_volume_default": DEFAULT_MIN_AVG_DOLLAR_VOLUME,
        "max_names_default": DEFAULT_MAX_NAMES,
        "max_names_cap": MAX_NAMES_CAP,
        "parabolic_run": PARABOLIC_RUN,
        "breakdown_off_close": BREAKDOWN_OFF_CLOSE,
        "breakdown_month": BREAKDOWN_MONTH,
        "breakout_off_high": BREAKOUT_OFF_HIGH,
        "breakout_r126": BREAKOUT_R126,
        "breakout_r21_max": BREAKOUT_R21_MAX,
        "pullback_off_min": PULLBACK_OFF_MIN,
        "pullback_off_max": PULLBACK_OFF_MAX,
        "pullback_r21_min": PULLBACK_R21_MIN,
        "pullback_r126": PULLBACK_R126,
        "turn_off_close": TURN_OFF_CLOSE,
        "turn_r21": TURN_R21,
        "running_off_high": RUNNING_OFF_HIGH,
        "running_r21": RUNNING_R21,
        "running_r126": RUNNING_R126,
        "running_requires_explicit_story": RUNNING_REQUIRES_EXPLICIT_STORY,
        "max_pain_breakout": _ARCHETYPE_DEFAULT_PAIN[ARCHETYPE_BREAKOUT],
        "max_pain_pullback": _ARCHETYPE_DEFAULT_PAIN[ARCHETYPE_PULLBACK],
        "max_pain_turn": _ARCHETYPE_DEFAULT_PAIN[ARCHETYPE_TURN],
        "max_pain_running": _ARCHETYPE_DEFAULT_PAIN[ARCHETYPE_RUNNING],
        "max_pain_min": MAX_PAIN_MIN,
        "max_pain_max": MAX_PAIN_MAX,
        "working_gain": WORKING_GAIN,
        "never_worked_days": NEVER_WORKED_DAYS,
        "never_worked_mfe": NEVER_WORKED_MFE,
        "cut_cooldown_days": CUT_COOLDOWN_DAYS,
        "story_alert_cooldown_days": STORY_ALERT_COOLDOWN_DAYS,
        "side": "long",
        "adds": ADDS_ID,
        "exit_id": EXIT_ID,
        "schedule": SCHEDULE_ID,
    }


def conviction_paper_job_due(now: datetime, last_key: int | None) -> tuple[bool, int]:
    """Weekday 16:25 America/New_York. A naive datetime is treated as that zone."""
    moment = now.astimezone(_NY) if now.tzinfo is not None else now
    key = moment.day * 10000 + moment.hour * 60 + moment.minute
    due = moment.weekday() < 5 and moment.hour == 16 and moment.minute == 25 and key != last_key
    return due, key


def _warn_locked_rules() -> None:
    try:
        from core.paper_book_lock import warn_book_drift

        warn_book_drift("conviction")
    except Exception as exc:
        LOG.warning("Conviction paper rule lock check failed: %s", exc)


def book_path(skill_dir: Path | str) -> Path:
    return Path(skill_dir) / ".conviction_paper_book.json"


def stories_path(skill_dir: Path | str) -> Path:
    return Path(skill_dir) / "conviction_paper_stories.json"


def universe_path(skill_dir: Path | str) -> Path:
    return Path(skill_dir) / "conviction_paper_universe.txt"


def empty_book() -> dict[str, Any]:
    return {"version": 1, "positions": [], "alerted": [], "muted": []}


def normalize_bars(bars: pd.DataFrame | None) -> pd.DataFrame | None:
    """Daily OHLCV with a naive midnight index. Same columns the price fetcher returns."""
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
    if base <= 0:
        return None
    return float(close.iloc[-1]) / base - 1.0


def _pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.0%}"


def _clean_symbol(symbol: str) -> str | None:
    text = str(symbol or "").strip().upper()
    if not _SYMBOL_RE.match(text):
        return None
    return text


def story_for(symbol: str, stories: dict[str, str] | None) -> tuple[str, bool]:
    """Operator-written story only. Anything else stays unconfirmed."""
    raw = ""
    if stories:
        raw = str(stories.get(symbol) or stories.get(symbol.upper()) or "").strip()
    if not raw or raw.casefold() == STORY_UNCONFIRMED.casefold():
        return STORY_UNCONFIRMED, False
    return raw, True


def _parse_story_value(value: Any) -> tuple[str | None, float | None]:
    """A string is a story. An object may also carry ``max_pain_pct``."""
    if isinstance(value, str):
        text = value.strip()
        return (text or None), None
    if not isinstance(value, dict):
        return None, None
    story = value.get("story")
    text = story.strip() if isinstance(story, str) and story.strip() else None
    pain = value.get("max_pain_pct")
    if isinstance(pain, bool) or not isinstance(pain, (int, float)):
        return text, None
    return text, float(pain)


def load_story_file(skill_dir: Path | str) -> dict[str, dict[str, Any]]:
    """Operator file. Missing file is empty. Stories are not invented."""
    path = stories_path(skill_dir)
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Conviction paper stories file unreadable: %s", exc)
        return {}
    if not isinstance(payload, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for key, value in payload.items():
        symbol = _clean_symbol(str(key))
        if symbol is None:
            continue
        text, pain = _parse_story_value(value)
        if text is None and pain is None:
            continue
        out[symbol] = {"story": text, "max_pain_pct": pain}
    return out


def load_stories(skill_dir: Path | str) -> dict[str, str]:
    records = load_story_file(skill_dir)
    return {symbol: str(rec["story"]) for symbol, rec in records.items() if rec.get("story")}


def load_max_pain_overrides(skill_dir: Path | str) -> dict[str, float]:
    records = load_story_file(skill_dir)
    return {
        symbol: float(rec["max_pain_pct"]) for symbol, rec in records.items() if rec.get("max_pain_pct") is not None
    }


def clamp_max_pain_pct(value: float) -> float:
    return max(MAX_PAIN_MIN, min(MAX_PAIN_MAX, float(value)))


def max_pain_defaults_from_config(skill_dir: Path | str | None = None) -> dict[str, float]:
    from config import (
        get_conviction_paper_max_pain_breakout,
        get_conviction_paper_max_pain_pullback,
        get_conviction_paper_max_pain_running,
        get_conviction_paper_max_pain_turn,
    )

    root = Path(skill_dir) if skill_dir is not None else None
    return {
        ARCHETYPE_BREAKOUT: get_conviction_paper_max_pain_breakout(root),
        ARCHETYPE_PULLBACK: get_conviction_paper_max_pain_pullback(root),
        ARCHETYPE_TURN: get_conviction_paper_max_pain_turn(root),
        ARCHETYPE_RUNNING: get_conviction_paper_max_pain_running(root),
    }


def max_pain_pct_for(
    symbol: str,
    archetype: str | None,
    overrides: dict[str, float] | None = None,
    defaults: dict[str, float] | None = None,
) -> float:
    """Per-name max pain. A file value wins, then the archetype default. Always 10–20."""
    if overrides and symbol in overrides and overrides[symbol] is not None:
        try:
            return clamp_max_pain_pct(float(overrides[symbol]))
        except (TypeError, ValueError):
            pass
    table = defaults or _ARCHETYPE_DEFAULT_PAIN
    raw = table.get(str(archetype or ""), _ARCHETYPE_DEFAULT_PAIN.get(str(archetype or ""), 15.0))
    try:
        return clamp_max_pain_pct(float(raw))
    except (TypeError, ValueError):
        return 15.0


def paper_cut_price(entry_price: float, max_pain_pct: float) -> float | None:
    """Close below this price is through max pain. Rounded to cents so the alert matches the cut.

    None when that cent is not strictly below the entry. A one-cent name at 10%
    pain rounds ``0.009`` back to ``0.01``, which is not a long stop.
    """
    try:
        entry = float(entry_price)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(entry) or entry <= 0:
        return None
    try:
        pain = clamp_max_pain_pct(max_pain_pct) / 100.0
    except (TypeError, ValueError):
        return None
    cut = round(entry * (1.0 - pain), 2)
    if not math.isfinite(cut) or cut <= 0 or cut >= entry:
        return None
    return cut


def max_pain_alert_line(entry_price: float, max_pain_pct: float) -> str:
    pain = clamp_max_pain_pct(max_pain_pct)
    cut = paper_cut_price(entry_price, pain)
    shown = f"{pain:.0f}" if abs(pain - round(pain)) < 1e-9 else f"{pain:g}"
    if cut is None:
        return f"Max pain {shown}% · paper cut omitted because it would not sit below the entry"
    return f"Max pain {shown}% · paper cut below {cut:.2f}"


def resolve_universe(
    skill_dir: Path | str,
    explicit: list[str] | None = None,
    *,
    scan_universe: list[str] | None = None,
) -> list[str]:
    """Tickers to read.

    A non-empty explicit list, ``CONVICTION_PAPER_UNIVERSE``, or
    ``conviction_paper_universe.txt`` wins. An empty explicit list is not a
    request to scan nothing: the sleeve then uses the scanner's S&P 1500
    watchlist. ``scan_universe`` replaces that loader in tests.
    """
    override = _explicit_universe(skill_dir, explicit)
    if override is not None:
        return override
    if scan_universe is not None:
        return _unique_symbols(scan_universe)
    return _unique_symbols(_scanner_watchlist())


def _explicit_universe(skill_dir: Path | str, explicit: list[str] | None) -> list[str] | None:
    """Non-empty operator override, or None when nothing explicit was set."""
    if explicit:
        cleaned = _unique_symbols(explicit)
        if cleaned:
            return cleaned
    try:
        from config import get_conviction_paper_universe

        raw = get_conviction_paper_universe(Path(skill_dir))
    except Exception as exc:
        LOG.warning("Conviction paper universe config failed: %s", exc)
        raw = ""
    if raw:
        cleaned = _unique_symbols(re.split(r"[\s,]+", raw))
        if cleaned:
            return cleaned
    path = universe_path(skill_dir)
    if not path.exists():
        return None
    try:
        lines = path.read_text().splitlines()
    except OSError as exc:
        LOG.warning("Conviction paper universe file unreadable: %s", exc)
        return None
    symbols: list[str] = []
    for line in lines:
        text = line.split("#", 1)[0].strip()
        if text:
            symbols.append(text)
    cleaned = _unique_symbols(symbols)
    if cleaned:
        return cleaned
    return None


def _scanner_watchlist() -> list[str]:
    """Same S&P 1500 list the daily scanner loads. Does not place orders."""
    try:
        from watchlist_loader import load_full_watchlist

        loaded = load_full_watchlist()
    except Exception as exc:
        LOG.warning("Conviction paper watchlist load failed: %s", exc)
        return []
    return [str(symbol) for symbol in loaded]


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


def chart_metrics(
    bars: pd.DataFrame,
    asof: date | datetime | pd.Timestamp | str | None = None,
) -> dict[str, Any] | None:
    """Features from daily bars on or before ``asof``. No future bar is used."""
    frame = normalize_bars(bars)
    if frame is None:
        return None
    stamp = _asof_timestamp(asof, frame)
    window = frame.loc[:stamp]
    if len(window) < MIN_BARS:
        return {
            "asof": stamp.date().isoformat(),
            "insufficient_history": True,
            "bars": int(len(window)),
        }
    close = window["close"].astype(float)
    high = window["high"].astype(float)
    volume = window["volume"].astype(float)
    last = float(close.iloc[-1])
    sma50 = float(close.tail(SMA_FAST).mean())
    sma200 = float(close.tail(SMA_SLOW).mean()) if len(close) >= SMA_SLOW else None
    high_52 = float(high.tail(MIN_BARS).max())
    close_window = close.tail(MIN_BARS)
    high_close = float(close_window.max())
    high_close_at = close_window.idxmax()
    loc = close.index.get_loc(high_close_at)
    if isinstance(loc, slice):
        loc = int(loc.start)
    run_into_high = None
    if isinstance(loc, int) and loc >= RS_LOOKBACK:
        prior = float(close.iloc[loc - RS_LOOKBACK])
        if prior > 0:
            run_into_high = high_close / prior - 1.0
    dollar = (close * volume).tail(ADV_DAYS)
    return {
        "asof": stamp.date().isoformat(),
        "insufficient_history": False,
        "bars": int(len(window)),
        "close": last,
        "sma50": sma50,
        "sma200": sma200,
        "above_sma50": bool(last > sma50),
        "above_sma200": bool(sma200 is not None and last > sma200),
        "off_high": last / high_52 - 1.0 if high_52 > 0 else None,
        "off_close_high": last / high_close - 1.0 if high_close > 0 else None,
        "r21": _return(close, R21),
        "r63": _return(close, R63),
        "r126": _return(close, RS_LOOKBACK),
        "run_into_high": run_into_high,
        "avg_dollar_volume": float(dollar.mean()) if len(dollar) else 0.0,
    }


def _finite(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number


def classify_metrics(
    symbol: str,
    metrics: dict[str, Any],
    *,
    stories: dict[str, str] | None = None,
    min_avg_dollar_volume: float = DEFAULT_MIN_AVG_DOLLAR_VOLUME,
    min_price: float = DEFAULT_MIN_PRICE,
) -> dict[str, Any]:
    """Label one chart. The first matching rule wins. There is no blended score."""
    story, explicit = story_for(symbol, stories)
    base = {
        "symbol": symbol,
        "asof": metrics.get("asof"),
        "archetype": None,
        "paper_entry": False,
        "reject_reason": None,
        "story": story,
        "story_explicit": explicit,
        "close": metrics.get("close"),
        "avg_dollar_volume": metrics.get("avg_dollar_volume"),
        "chart_line": "",
        "side": "long",
        "metrics": metrics,
    }
    if metrics.get("insufficient_history"):
        base["reject_reason"] = "insufficient_history"
        base["chart_line"] = "Not enough daily history to see a year of price."
        return base
    close = _finite(metrics.get("close"))
    if close is not None and close < float(min_price):
        base["reject_reason"] = "below_price_floor"
        base["chart_line"] = f"Latest close {close:.2f} is below the ${float(min_price):.2f} price floor."
        return base
    adv = _finite(metrics.get("avg_dollar_volume")) or 0.0
    if adv < float(min_avg_dollar_volume):
        base["reject_reason"] = "illiquid"
        base["chart_line"] = (
            f"Liquidity filter failed. 50-day average dollar volume is ${adv / 1_000_000:.1f}M, "
            f"under the ${float(min_avg_dollar_volume) / 1_000_000:.1f}M floor."
        )
        return base

    off_high = _finite(metrics.get("off_high"))
    off_close = _finite(metrics.get("off_close_high"))
    r21 = _finite(metrics.get("r21"))
    r63 = _finite(metrics.get("r63"))
    r126 = _finite(metrics.get("r126"))
    run = _finite(metrics.get("run_into_high"))
    above50 = bool(metrics.get("above_sma50"))
    above200 = bool(metrics.get("above_sma200"))

    if (
        off_close is not None
        and r21 is not None
        and run is not None
        and off_close <= -BREAKDOWN_OFF_CLOSE
        and r21 <= BREAKDOWN_MONTH
        and not above50
        and run >= PARABOLIC_RUN
    ):
        base["reject_reason"] = "parabolic_breakdown"
        base["chart_line"] = (
            "Hard reject. This leader already went parabolic and is breaking down: "
            f"about {abs(off_close):.0%} under the 52-week closing high, "
            f"one-month {_pct(r21)}, below the 50-day."
        )
        return base

    archetype = None
    if (
        off_high is not None
        and r21 is not None
        and r126 is not None
        and off_high >= -BREAKOUT_OFF_HIGH
        and above50
        and above200
        and r126 >= BREAKOUT_R126
        and 0.0 <= r21 < BREAKOUT_R21_MAX
    ):
        archetype = ARCHETYPE_BREAKOUT
        base["chart_line"] = (
            "Breakout at the highs after a real run. "
            f"Within {abs(off_high):.0%} of the 52-week high, above the 50-day and 200-day, "
            f"six-month {_pct(r126)}, one-month {_pct(r21)}."
        )
    elif (
        off_high is not None
        and r21 is not None
        and r126 is not None
        and off_high >= -RUNNING_OFF_HIGH
        and above50
        and above200
        and r21 >= RUNNING_R21
        and r126 >= RUNNING_R126
    ):
        archetype = ARCHETYPE_RUNNING
        base["chart_line"] = (
            "Already running near the highs. "
            f"Within {abs(off_high):.0%} of the 52-week high, above the 50-day and 200-day, "
            f"one-month {_pct(r21)}, six-month {_pct(r126)}. Not an automatic buy."
        )
    elif (
        off_close is not None
        and r21 is not None
        and r126 is not None
        and -PULLBACK_OFF_MAX <= off_close <= -PULLBACK_OFF_MIN
        and not above50
        and above200
        and PULLBACK_R21_MIN <= r21 < 0.0
        and r126 >= PULLBACK_R126
    ):
        archetype = ARCHETYPE_PULLBACK
        base["chart_line"] = (
            "Leader pullback. "
            f"{abs(off_close):.0%} under the 52-week closing high, below the 50-day, "
            f"still above the 200-day, one-month {_pct(r21)}, six-month {_pct(r126)}."
        )
    elif (
        off_close is not None
        and r21 is not None
        and r63 is not None
        and off_close <= -TURN_OFF_CLOSE
        and r21 >= TURN_R21
        and r63 < 0.0
        and above50
        and above200
    ):
        archetype = ARCHETYPE_TURN
        base["chart_line"] = (
            "Turn off the lows. "
            f"{abs(off_close):.0%} under the 52-week closing high, back above the 50-day and 200-day, "
            f"one-month {_pct(r21)}, three-month {_pct(r63)}."
        )

    if archetype is None:
        base["reject_reason"] = "no_archetype"
        base["chart_line"] = "No conviction-book chart on this daily history."
        return base

    base["archetype"] = archetype
    if archetype == ARCHETYPE_RUNNING and RUNNING_REQUIRES_EXPLICIT_STORY:
        base["paper_entry"] = explicit
        if not explicit:
            base["chart_line"] += " Story is not confirmed, so this is not a paper entry."
    else:
        base["paper_entry"] = True
    return base


def evaluate_symbol(
    symbol: str,
    bars: pd.DataFrame,
    asof: date | datetime | pd.Timestamp | str | None = None,
    *,
    stories: dict[str, str] | None = None,
    min_avg_dollar_volume: float = DEFAULT_MIN_AVG_DOLLAR_VOLUME,
    min_price: float = DEFAULT_MIN_PRICE,
) -> dict[str, Any]:
    cleaned = _clean_symbol(symbol)
    if cleaned is None:
        return {
            "symbol": str(symbol),
            "asof": None,
            "archetype": None,
            "paper_entry": False,
            "reject_reason": "invalid_symbol",
            "story": STORY_UNCONFIRMED,
            "story_explicit": False,
            "close": None,
            "avg_dollar_volume": None,
            "chart_line": "Not a plain stock ticker.",
            "side": "long",
            "metrics": {},
        }
    metrics = chart_metrics(bars, asof)
    if metrics is None:
        return {
            "symbol": cleaned,
            "asof": None,
            "archetype": None,
            "paper_entry": False,
            "reject_reason": "no_bars",
            "story": story_for(cleaned, stories)[0],
            "story_explicit": story_for(cleaned, stories)[1],
            "close": None,
            "avg_dollar_volume": None,
            "chart_line": "No daily bars.",
            "side": "long",
            "metrics": {},
        }
    return classify_metrics(
        cleaned,
        metrics,
        stories=stories,
        min_avg_dollar_volume=min_avg_dollar_volume,
        min_price=min_price,
    )


def select_handful(reads: list[dict[str, Any]], max_names: int = DEFAULT_MAX_NAMES) -> list[dict[str, Any]]:
    """At most ``max_names`` charts. One label at a time, more liquid names first inside a label.

    Liquidity is only the tie-break. It is not a blended chart score.
    """
    cap = max(1, int(max_names))
    groups: dict[str, list[dict[str, Any]]] = {key: [] for key in ARCHETYPE_ORDER}
    for read in reads:
        archetype = read.get("archetype")
        if archetype not in groups or read.get("reject_reason"):
            continue
        groups[archetype].append(read)
    for bucket in groups.values():
        bucket.sort(key=lambda item: float(item.get("avg_dollar_volume") or 0.0), reverse=True)
    selected: list[dict[str, Any]] = []
    while len(selected) < cap:
        added = False
        for archetype in ARCHETYPE_ORDER:
            bucket = groups[archetype]
            if not bucket or len(selected) >= cap:
                continue
            selected.append(bucket.pop(0))
            added = True
        if not added:
            break
    return selected


def _parse_day(value: str) -> date:
    return date.fromisoformat(str(value)[:10])


def assess_position(position: dict[str, Any], bars: pd.DataFrame, asof: pd.Timestamp) -> dict[str, Any]:
    """Working vs failing for an open paper position. Suggestions only. No orders."""
    frame = normalize_bars(bars)
    updated = dict(position)
    if frame is None:
        updated["note"] = "No daily bars, so the paper position was not updated."
        return updated
    stamp = _asof_timestamp(asof, frame)
    window = frame.loc[:stamp]
    if window.empty:
        updated["note"] = "No daily bars on or before this date."
        return updated
    entry_price = float(position["entry_price"])
    entry_day = _parse_day(str(position["entry_date"]))
    held = window.loc[pd.Timestamp(entry_day) :]
    closes = held["close"].astype(float) if not held.empty else window["close"].tail(1).astype(float)
    last = float(window["close"].iloc[-1])
    sma200 = float(window["close"].tail(200).mean()) if len(window) >= 200 else None
    peak = max(float(closes.max()), entry_price)
    trough = min(float(closes.min()), entry_price)
    ret = last / entry_price - 1.0
    mfe = peak / entry_price - 1.0
    mae = trough / entry_price - 1.0
    days = (stamp.date() - entry_day).days
    above200 = bool(sma200 is not None and last > sma200)
    pain = max_pain_pct_for(
        str(position.get("symbol") or ""),
        str(position.get("archetype") or "") or None,
        None,
        None,
    )
    if position.get("max_pain_pct") is not None:
        try:
            pain = clamp_max_pain_pct(float(position["max_pain_pct"]))
        except (TypeError, ValueError):
            pass
    cut = paper_cut_price(entry_price, pain)
    pain_line = max_pain_alert_line(entry_price, pain)
    status = "open"
    suggestion = "hold"
    note = f"Open paper position. {pain_line}. A smaller dip is not a paper cut."

    if cut is not None and last < cut:
        status = "failing"
        suggestion = "paper_cut"
        note = (
            f"Down {_pct(ret)} from the first paper buy {entry_price:.2f}. "
            f"{pain_line}. That close is through max pain. Paper cut. Not an order."
        )
    elif days >= NEVER_WORKED_DAYS and mfe < NEVER_WORKED_MFE and ret < 0.0:
        status = "never_worked"
        suggestion = "paper_cut"
        note = (
            f"Held {days} days and it never got going (best close {_pct(mfe)}, now {_pct(ret)}). "
            f"{pain_line}. A long hold is not a reason to keep it. Paper cut. Not an order."
        )
    elif ret >= WORKING_GAIN and (sma200 is None or above200):
        status = "working"
        suggestion = "consider_add"
        note = (
            f"Working: {_pct(ret)} from the paper close {entry_price:.2f}. "
            f"Consider a paper add. Not an order. {pain_line}."
        )
    elif last < entry_price:
        status = "working_dip" if mfe >= WORKING_GAIN else "early_dip"
        suggestion = "sit"
        note = f"Down {_pct(ret)} from the first paper buy. {pain_line}. A smaller dip is not a paper cut."
    elif ret > 0.0:
        status = "open"
        suggestion = "hold"
        note = f"Up {_pct(ret)} from the paper entry. Hold. Add only once it is clearly working. {pain_line}."

    updated.update(
        {
            "status": status,
            "suggestion": suggestion,
            "days_held": int(days),
            "return_pct": ret,
            "mfe_pct": mfe,
            "mae_pct": mae,
            "last_close": last,
            "last_asof": stamp.date().isoformat(),
            "above_sma200": above200,
            "max_pain_pct": pain,
            "cut_price": cut,
            "note": note,
            "side": "long",
        }
    )
    if suggestion == "paper_cut":
        updated["closed_date"] = stamp.date().isoformat()
    return updated


def _open_positions(book: dict[str, Any]) -> list[dict[str, Any]]:
    return [pos for pos in book.get("positions") or [] if not pos.get("closed_date")]


def _in_cut_cooldown(book: dict[str, Any], symbol: str, asof: pd.Timestamp) -> bool:
    cutoff = asof.date() - timedelta(days=CUT_COOLDOWN_DAYS)
    for pos in book.get("positions") or []:
        if pos.get("symbol") != symbol or not pos.get("closed_date"):
            continue
        if str(pos.get("suggestion")) != "paper_cut":
            continue
        closed = _parse_day(str(pos["closed_date"]))
        if closed >= cutoff:
            return True
    return False


def _recently_alerted(book: dict[str, Any], symbol: str, archetype: str, asof: pd.Timestamp) -> bool:
    cutoff = asof.date() - timedelta(days=STORY_ALERT_COOLDOWN_DAYS)
    for item in book.get("alerted") or []:
        if item.get("symbol") != symbol or item.get("archetype") != archetype:
            continue
        try:
            stamped = _parse_day(str(item.get("asof")))
        except ValueError:
            continue
        if stamped >= cutoff:
            return True
    return False


def _new_position(read: dict[str, Any]) -> dict[str, Any]:
    return {
        "symbol": read["symbol"],
        "side": "long",
        "archetype": read["archetype"],
        "entry_date": read["asof"],
        "entry_price": float(read["close"]),
        "story": read.get("story") or STORY_UNCONFIRMED,
        "status": "open",
        "suggestion": "hold",
        "days_held": 0,
        "return_pct": 0.0,
        "mfe_pct": 0.0,
        "mae_pct": 0.0,
        "last_close": float(read["close"]),
        "last_asof": read["asof"],
        "above_sma200": None,
        "note": "Paper entry opened at the daily close. Not an order.",
        "suggested_adds": [],
        "closed_date": None,
        "entry_alerted": False,
        "max_pain_pct": read.get("max_pain_pct"),
        "cut_price": read.get("cut_price"),
    }


def _muted_symbols(book: dict[str, Any], asof: pd.Timestamp) -> set[str]:
    active: set[str] = set()
    for item in book.get("muted") or []:
        symbol = _clean_symbol(str(item.get("symbol") or ""))
        if symbol is None:
            continue
        try:
            until = _parse_day(str(item.get("until") or ""))
        except ValueError:
            continue
        if until >= asof.date():
            active.add(symbol)
    return active


def _attach_facts(
    row: dict[str, Any],
    fact_lookup: Callable[..., dict[str, str] | None] | None,
    bars: Any,
    asof: pd.Timestamp,
) -> None:
    if fact_lookup is None:
        return
    try:
        extra = fact_lookup(
            str(row.get("symbol") or ""), bars, asof.date().isoformat(), row.get("close") or row.get("entry_price")
        )
    except Exception as exc:
        LOG.warning("Conviction fact lookup failed for %s: %s", row.get("symbol"), exc)
        return
    if not isinstance(extra, dict):
        return
    if extra.get("fact_block"):
        row["fact_block"] = str(extra["fact_block"])
    if extra.get("earnings_line"):
        row["earnings_line"] = str(extra["earnings_line"])


def _attach_max_pain(
    row: dict[str, Any],
    *,
    overrides: dict[str, float] | None,
    defaults: dict[str, float] | None,
) -> dict[str, Any]:
    out = dict(row)
    price = out.get("entry_price", out.get("close"))
    if price is None:
        return out
    pain = max_pain_pct_for(str(out.get("symbol") or ""), out.get("archetype"), overrides, defaults)
    out["max_pain_pct"] = pain
    out["cut_price"] = paper_cut_price(float(price), pain)
    return out


def _envelope_entries(
    state: dict[str, Any],
    reads: list[dict[str, Any]],
    bars_by_symbol: dict[str, pd.DataFrame],
    stamp: pd.Timestamp,
    open_symbols: set[str],
    *,
    max_names: int,
    max_pain_overrides: dict[str, float] | None,
    max_pain_defaults: dict[str, float] | None,
    fact_lookup: Callable[..., dict[str, str] | None] | None,
    envelope: Any,
    regime_bars: dict[str, pd.DataFrame] | None,
    diagnostics: dict[str, Any],
) -> tuple[list[dict[str, Any]], str | None]:
    """Walk the locked rank order. Skip names the envelope rejects. Do not retune signals."""
    from core.paper_risk_envelope import (
        atr_asof,
        evaluate_kill_switch,
        kill_switch_notice,
        open_heat_dollars,
        size_entry,
    )

    diagnostics["risk_envelope_enabled"] = 1
    diagnostics["risk_envelope_blocked_kill_switch"] = 0
    diagnostics["risk_envelope_blocked_heat"] = 0
    diagnostics["risk_envelope_blocked_size"] = 0
    ordered = select_handful(reads, max_names=max_names)
    kill = evaluate_kill_switch(regime_bars if regime_bars is not None else bars_by_symbol, stamp, envelope)
    heat_dollars = open_heat_dollars(state["positions"], swing=False)
    new_entries: list[dict[str, Any]] = []
    skipped: list[str] = []
    cap = max(1, int(max_names))
    for raw_read in ordered:
        if len(new_entries) >= cap:
            break
        if not raw_read.get("paper_entry"):
            continue
        symbol = str(raw_read.get("symbol") or "")
        if symbol in open_symbols or _in_cut_cooldown(state, symbol, stamp):
            continue
        if raw_read.get("close") is None or raw_read.get("asof") is None:
            continue
        read = _attach_max_pain(raw_read, overrides=max_pain_overrides, defaults=max_pain_defaults)
        stop = read.get("cut_price")
        if stop is None:
            continue
        if kill.blocked:
            diagnostics["risk_envelope_blocked_kill_switch"] += 1
            skipped.append(symbol)
            continue
        decision = size_entry(
            entry=float(read["close"]),
            stop=float(stop),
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
            skipped.append(symbol)
            continue
        _attach_facts(read, fact_lookup, bars_by_symbol.get(symbol), stamp)
        read["risk_envelope"] = decision.as_dict()
        read["risk_envelope_line"] = decision.line
        pos = _new_position(read)
        pos["risk_envelope"] = decision.as_dict()
        state["positions"].append(pos)
        open_symbols.add(symbol)
        new_entries.append(read)
        state["alerted"].append(
            {"symbol": symbol, "archetype": str(read.get("archetype") or ""), "asof": read["asof"]}
        )
        heat_dollars += decision.risk_dollars
    notice = None
    if kill.blocked or skipped:
        heat_frac = heat_dollars / float(envelope.account_equity) if float(envelope.account_equity) > 0 else 0.0
        if kill.blocked:
            notice = kill_switch_notice(kill, heat_frac, envelope)
        else:
            notice = (
                "Paper risk envelope skipped "
                + ", ".join(skipped)
                + ". The locked handful is not refilled. Not an order."
            )
    return new_entries, notice


def apply_daily_pass(
    book: dict[str, Any] | None,
    bars_by_symbol: dict[str, pd.DataFrame],
    *,
    asof: date | datetime | pd.Timestamp | str | None = None,
    stories: dict[str, str] | None = None,
    max_names: int = DEFAULT_MAX_NAMES,
    min_avg_dollar_volume: float = DEFAULT_MIN_AVG_DOLLAR_VOLUME,
    max_pain_overrides: dict[str, float] | None = None,
    max_pain_defaults: dict[str, float] | None = None,
    min_price: float = DEFAULT_MIN_PRICE,
    fact_lookup: Callable[..., dict[str, str] | None] | None = None,
    risk_dollars: float = 1000.0,
    envelope: Any | None = None,
    regime_bars: dict[str, pd.DataFrame] | None = None,
) -> dict[str, Any]:
    """Update the paper book from one day's bars and build the alert payload.

    Does not write the book, send Discord, or call a broker.
    ``risk_dollars`` is printed on entry alerts only. It does not size an order.
    ``envelope`` may skip a new entry and attach a suggested share count. It
    does not change archetype, stop, or exit rules. Omit it to keep the locked path.
    """
    _warn_locked_rules()
    state = empty_book()
    if isinstance(book, dict):
        state["version"] = 1
        state["positions"] = [dict(pos) for pos in book.get("positions") or []]
        state["alerted"] = [dict(item) for item in book.get("alerted") or []]
        state["muted"] = [dict(item) for item in book.get("muted") or []]

    normalized_frames = [got for got in (normalize_bars(frame) for frame in bars_by_symbol.values()) if got is not None]
    if normalized_frames:
        stamp = _asof_timestamp(asof, normalized_frames[0])
    elif asof is not None:
        stamp = _asof_timestamp(asof, pd.DataFrame({"close": [1.0]}, index=[pd.Timestamp("2000-01-03")]))
    else:
        stamp = pd.Timestamp(datetime.now(_NY).date())

    position_updates: list[dict[str, Any]] = []
    for pos in state["positions"]:
        if pos.get("closed_date"):
            continue
        symbol = str(pos.get("symbol") or "")
        bars = bars_by_symbol.get(symbol)
        if bars is None:
            continue
        before = (pos.get("status"), pos.get("suggestion"))
        stamped = _attach_max_pain(pos, overrides=max_pain_overrides, defaults=max_pain_defaults)
        pos.clear()
        pos.update(stamped)
        refreshed = assess_position(pos, bars, stamp)
        if (
            refreshed.get("suggestion") == "consider_add"
            and before[1] != "consider_add"
            and int(refreshed.get("days_held") or 0) > 0
        ):
            adds = list(refreshed.get("suggested_adds") or [])
            adds.append(
                {
                    "date": refreshed.get("last_asof"),
                    "price": refreshed.get("last_close"),
                    "kind": "consider_add",
                }
            )
            refreshed["suggested_adds"] = adds
        pos.clear()
        pos.update(refreshed)
        _attach_facts(pos, fact_lookup, bars, stamp)
        after = (pos.get("status"), pos.get("suggestion"))
        if after != before and int(pos.get("days_held") or 0) > 0:
            position_updates.append(dict(pos))

    diagnostics = {
        "considered": 0,
        "insufficient_history": 0,
        "illiquid": 0,
        "parabolic_breakdown": 0,
        "no_archetype": 0,
        "no_bars": 0,
        "invalid_symbol": 0,
        "below_price_floor": 0,
        "muted": 0,
        ARCHETYPE_BREAKOUT: 0,
        ARCHETYPE_PULLBACK: 0,
        ARCHETYPE_TURN: 0,
        ARCHETYPE_RUNNING: 0,
        "paper_entries": 0,
        "story_confirms": 0,
    }
    muted = _muted_symbols(state, stamp)
    reads: list[dict[str, Any]] = []
    for symbol, bars in bars_by_symbol.items():
        read = evaluate_symbol(
            symbol,
            bars,
            stamp,
            stories=stories,
            min_avg_dollar_volume=min_avg_dollar_volume,
            min_price=min_price,
        )
        reads.append(read)
        diagnostics["considered"] += 1
        if str(read.get("symbol") or "") in muted:
            read["reject_reason"] = "muted"
            read["paper_entry"] = False
            diagnostics["muted"] += 1
            continue
        reason = read.get("reject_reason")
        if reason in diagnostics:
            diagnostics[str(reason)] += 1
        archetype = read.get("archetype")
        if archetype in diagnostics:
            diagnostics[str(archetype)] += 1

    selected = select_handful(reads, max_names)
    open_symbols = {str(pos.get("symbol")) for pos in _open_positions(state)}
    new_entries: list[dict[str, Any]] = []
    story_confirms: list[dict[str, Any]] = []
    envelope_on = envelope is not None and bool(getattr(envelope, "enabled", False))
    envelope_notice: str | None = None
    if envelope_on:
        new_entries, envelope_notice = _envelope_entries(
            state,
            reads,
            bars_by_symbol,
            stamp,
            open_symbols,
            max_names=max_names,
            max_pain_overrides=max_pain_overrides,
            max_pain_defaults=max_pain_defaults,
            fact_lookup=fact_lookup,
            envelope=envelope,
            regime_bars=regime_bars,
            diagnostics=diagnostics,
        )
    else:
        for raw_read in selected:
            read = _attach_max_pain(raw_read, overrides=max_pain_overrides, defaults=max_pain_defaults)
            symbol = str(read["symbol"])
            _attach_facts(read, fact_lookup, bars_by_symbol.get(symbol), stamp)
            archetype = str(read.get("archetype") or "")
            if read.get("paper_entry"):
                if symbol in open_symbols or _in_cut_cooldown(state, symbol, stamp):
                    continue
                if read.get("close") is None or read.get("asof") is None:
                    continue
                pos = _new_position(read)
                state["positions"].append(pos)
                open_symbols.add(symbol)
                new_entries.append(read)
                state["alerted"].append({"symbol": symbol, "archetype": archetype, "asof": read["asof"]})
                continue
            if archetype != ARCHETYPE_RUNNING:
                continue
            if _recently_alerted(state, symbol, archetype, stamp):
                continue
            story_confirms.append(read)
            state["alerted"].append(
                {"symbol": symbol, "archetype": archetype, "asof": str(read.get("asof") or stamp.date())}
            )
    if envelope_on:
        for raw_read in selected:
            read = _attach_max_pain(raw_read, overrides=max_pain_overrides, defaults=max_pain_defaults)
            archetype = str(read.get("archetype") or "")
            if read.get("paper_entry") or archetype != ARCHETYPE_RUNNING:
                continue
            symbol = str(read["symbol"])
            if _recently_alerted(state, symbol, archetype, stamp):
                continue
            _attach_facts(read, fact_lookup, bars_by_symbol.get(symbol), stamp)
            story_confirms.append(read)
            state["alerted"].append(
                {"symbol": symbol, "archetype": archetype, "asof": str(read.get("asof") or stamp.date())}
            )

    diagnostics["paper_entries"] = len(new_entries)
    diagnostics["story_confirms"] = len(story_confirms)
    state["alerted"] = _prune_alerted(state["alerted"], stamp)
    embed = build_embed(
        new_entries,
        story_confirms,
        position_updates,
        risk_dollars=risk_dollars,
        envelope_notice=envelope_notice,
    )
    return {
        "book": state,
        "asof": stamp.date().isoformat(),
        "embed": embed,
        "mobile_text": format_mobile_text(embed) if embed else "",
        "diagnostics": diagnostics,
        "paper_entries": [read["symbol"] for read in new_entries],
        "story_confirms": [read["symbol"] for read in story_confirms],
        "position_updates": [pos["symbol"] for pos in position_updates],
        "selected": [read["symbol"] for read in selected],
    }


def _prune_alerted(alerted: list[dict[str, Any]], asof: pd.Timestamp) -> list[dict[str, Any]]:
    cutoff = asof.date() - timedelta(days=90)
    kept: list[dict[str, Any]] = []
    for item in alerted:
        try:
            stamped = _parse_day(str(item.get("asof")))
        except ValueError:
            continue
        if stamped >= cutoff:
            kept.append(item)
    return kept


def _field(name: str, value: str) -> dict[str, Any]:
    return {"name": name, "value": value, "inline": False}


def _pain_line_for_close(row: dict[str, Any], price_key: str) -> str:
    price = float(row.get(price_key) or 0)
    if row.get("max_pain_pct") is None:
        pain = max_pain_pct_for(str(row.get("symbol") or ""), row.get("archetype"))
    else:
        pain = float(row["max_pain_pct"])
    return max_pain_alert_line(price, pain)


def _share_line_for_close(row: dict[str, Any], price_key: str, risk_dollars: float) -> str:
    from core.paper_display import paper_share_line

    price = float(row.get(price_key) or 0)
    if row.get("max_pain_pct") is None:
        pain = max_pain_pct_for(str(row.get("symbol") or ""), row.get("archetype"))
    else:
        pain = float(row["max_pain_pct"])
    return paper_share_line(price, paper_cut_price(price, pain), risk_dollars)


def build_embed(
    new_entries: list[dict[str, Any]],
    story_confirms: list[dict[str, Any]],
    position_updates: list[dict[str, Any]],
    *,
    risk_dollars: float = 1000.0,
    envelope_notice: str | None = None,
) -> dict[str, Any] | None:
    if not new_entries and not story_confirms and not position_updates and not envelope_notice:
        return None
    fields: list[dict[str, Any]] = []
    for read in new_entries:
        label = ARCHETYPE_LABELS.get(str(read.get("archetype")), str(read.get("archetype")))
        fields.append(
            _field(
                f"{read['symbol']} · PAPER entry",
                (
                    f"{label}\n"
                    f"Paper reference close {float(read['close']):.2f} on {read['asof']}.\n"
                    f"{read.get('chart_line')}\n"
                    f"{_pain_line_for_close(read, 'close')}\n"
                    f"{_share_line_for_close(read, 'close', risk_dollars)}\n"
                    + (f"{read['risk_envelope_line']}\n" if read.get("risk_envelope_line") else "")
                    + (f"{read['earnings_line']}\n" if read.get("earnings_line") else "")
                    + f"Story: {read.get('story') or STORY_UNCONFIRMED}"
                ),
            )
        )
        if read.get("fact_block"):
            fields.append(_field(f"{read['symbol']} · facts", str(read["fact_block"])))
    for read in story_confirms:
        label = ARCHETYPE_LABELS.get(str(read.get("archetype")), str(read.get("archetype")))
        fields.append(
            _field(
                f"{read['symbol']} · chart only",
                (
                    f"{label}\n"
                    f"Close {float(read['close']):.2f} on {read['asof']}.\n"
                    f"{read.get('chart_line')}\n"
                    f"{_pain_line_for_close(read, 'close')}\n"
                    + (f"{read['earnings_line']}\n" if read.get("earnings_line") else "")
                    + "Story: Sam to confirm. Not a paper entry until that story is explicit."
                ),
            )
        )
        if read.get("fact_block"):
            fields.append(_field(f"{read['symbol']} · facts", str(read["fact_block"])))
    for pos in position_updates:
        fields.append(
            _field(
                f"{pos['symbol']} · day {pos.get('days_held')} · {pos.get('status')}",
                (
                    f"{pos.get('note')}\n"
                    f"{_pain_line_for_close(pos, 'entry_price')}\n"
                    f"Suggestion: {pos.get('suggestion')}. PAPER. Not an order."
                ),
            )
        )
        if pos.get("fact_block"):
            fields.append(_field(f"{pos['symbol']} · facts", str(pos["fact_block"])))
    if envelope_notice:
        fields.append(_field("Paper risk envelope", envelope_notice))
    return {
        "title": "PAPER · Conviction book",
        "description": f"{PAPER_CAVEAT}\n\n{HOLD_PLAN}",
        "color": 0xC27C0E,
        "fields": fields[:25],
        "footer": {"text": "Paper sleeve · not a live order · not a proven SPY-beating system"},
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
        LOG.warning("Conviction paper book unreadable, leaving it untouched: %s", exc)
        raise
    if not isinstance(payload, dict):
        raise ValueError("conviction paper book is not an object")
    payload.setdefault("positions", [])
    payload.setdefault("alerted", [])
    return payload


def save_book(skill_dir: Path | str, book: dict[str, Any]) -> None:
    path = book_path(skill_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(book, indent=2, sort_keys=True))
    tmp.replace(path)


def deliver_conviction_paper_alerts(
    skill_dir: Path | str,
    *,
    now: datetime | None = None,
    bars_by_symbol: dict[str, pd.DataFrame] | None = None,
    fetch_bars: Callable[[str, datetime], pd.DataFrame] | None = None,
    send_embed: Callable[[dict[str, Any]], bool] | None = None,
    universe: list[str] | None = None,
    scan_universe: list[str] | None = None,
    fact_lookup: Callable[..., dict[str, str] | None] | None = None,
) -> dict[str, Any]:
    """Run one paper pass and, only when the flag is on, send one Discord embed.

    When the flag is off this returns before any price fetch or webhook call.
    """
    root = Path(skill_dir)
    from config import (
        get_conviction_paper_alerts_enabled,
        get_conviction_paper_max_names,
        get_conviction_paper_min_avg_dollar_volume,
        get_conviction_paper_min_price,
        get_paper_alert_risk_dollars,
    )

    if not get_conviction_paper_alerts_enabled(root):
        return {
            "enabled": False,
            "sent": False,
            "reason": "CONVICTION_PAPER_ALERTS_ENABLED is off",
            "paper_entries": 0,
            "story_confirms": 0,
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
            "story_confirms": 0,
            "position_updates": 0,
        }
    history_stats = {
        "universe_size": 0,
        "cache_hits": 0,
        "network_fetches": 0,
        "skipped_over_fetch_cap": 0,
    }
    if bars_by_symbol is None:
        symbols = resolve_universe(root, universe, scan_universe=scan_universe)
        history_stats["universe_size"] = len(symbols)
        open_symbols: list[str] = []
        for pos in _open_positions(book):
            symbol = _clean_symbol(str(pos.get("symbol") or ""))
            if symbol and symbol not in symbols and symbol not in open_symbols:
                open_symbols.append(symbol)
        if not symbols and not open_symbols:
            LOG.info("Conviction paper enabled but the scan watchlist is empty")
            return {
                "enabled": True,
                "sent": False,
                "reason": "scan watchlist empty",
                "paper_entries": 0,
                "story_confirms": 0,
                "position_updates": 0,
                "diagnostics": history_stats,
            }
        from config import get_conviction_paper_max_history_fetch

        bars_by_symbol, history_stats = _load_bars(
            root,
            symbols,
            open_symbols,
            moment,
            fetch_bars=fetch_bars,
            max_network=get_conviction_paper_max_history_fetch(root),
        )
        history_stats["universe_size"] = len(symbols)

    story_records = load_story_file(root)
    story_text = {symbol: str(rec["story"]) for symbol, rec in story_records.items() if rec.get("story")}
    pain_overrides = {
        symbol: float(rec["max_pain_pct"])
        for symbol, rec in story_records.items()
        if rec.get("max_pain_pct") is not None
    }
    result = apply_daily_pass(
        book,
        bars_by_symbol,
        asof=moment,
        stories=story_text,
        max_names=get_conviction_paper_max_names(root),
        min_avg_dollar_volume=get_conviction_paper_min_avg_dollar_volume(root),
        max_pain_overrides=pain_overrides,
        max_pain_defaults=max_pain_defaults_from_config(root),
        min_price=get_conviction_paper_min_price(root),
        fact_lookup=fact_lookup,
        risk_dollars=get_paper_alert_risk_dollars(root),
        envelope=_paper_envelope(root),
        regime_bars=_regime_bars(root, bars_by_symbol, fetch_bars or _default_fetch, moment),
    )
    embed = result.get("embed")
    sent = False
    if embed:
        sender = send_embed or _default_send
        try:
            sent = bool(sender(embed))
        except Exception as exc:
            LOG.warning("Conviction paper Discord send failed: %s", exc)
            sent = False
    if embed and not sent:
        # A failed send must not swallow the alert. Drop today's new paper
        # entries and story markers so the next pass can try again.
        asof_key = str(result.get("asof") or "")
        retry = set(result.get("paper_entries") or []) | set(result.get("story_confirms") or [])
        kept_positions = []
        for pos in result["book"]["positions"]:
            opened_today = str(pos.get("entry_date")) == asof_key and str(pos.get("symbol")) in retry
            if opened_today and not pos.get("entry_alerted"):
                continue
            kept_positions.append(pos)
        result["book"]["positions"] = kept_positions
        result["book"]["alerted"] = [
            item
            for item in result["book"]["alerted"]
            if not (str(item.get("asof")) == asof_key and str(item.get("symbol")) in retry)
        ]
    elif sent:
        asof_key = str(result.get("asof") or "")
        opened = set(result.get("paper_entries") or [])
        for pos in result["book"]["positions"]:
            if str(pos.get("symbol")) in opened and str(pos.get("entry_date")) == asof_key:
                pos["entry_alerted"] = True
    save_book(root, result["book"])
    try:
        from core.paper_book_ledger import record_book

        record_book(root, "conviction", result["book"], bars_by_symbol, result.get("asof"))
    except Exception as exc:
        LOG.warning("Conviction paper ledger failed: %s", exc)
    return {
        "enabled": True,
        "sent": sent,
        "reason": None if embed else "nothing new to alert",
        "asof": result.get("asof"),
        "paper_entries": len(result.get("paper_entries") or []),
        "story_confirms": len(result.get("story_confirms") or []),
        "position_updates": len(result.get("position_updates") or []),
        "symbols": {
            "paper_entries": result.get("paper_entries") or [],
            "story_confirms": result.get("story_confirms") or [],
            "position_updates": result.get("position_updates") or [],
        },
        "mobile_text": result.get("mobile_text") or "",
        "diagnostics": {**(result.get("diagnostics") or {}), **history_stats},
    }


def _load_bars(
    skill_dir: Path,
    symbols: list[str],
    open_symbols: list[str],
    moment: datetime,
    *,
    fetch_bars: Callable[[str, datetime], pd.DataFrame] | None,
    max_network: int,
) -> tuple[dict[str, pd.DataFrame], dict[str, int]]:
    """Price-cache first. Network only for misses, and only up to ``max_network``.

    Open paper names are read even past the cap so a held name can still be
    updated. The scanner does not store the bars it just downloaded.
    """
    ordered: list[str] = []
    seen: set[str] = set()
    for symbol in list(open_symbols) + list(symbols):
        if symbol in seen:
            continue
        seen.add(symbol)
        ordered.append(symbol)
    open_set = set(open_symbols)
    fetcher = fetch_bars or _default_fetch
    bars: dict[str, pd.DataFrame] = {}
    cache_hits = 0
    network_fetches = 0
    skipped = 0
    for symbol in ordered:
        cached = _cached_daily_bars(skill_dir, symbol)
        if cached is not None:
            bars[symbol] = cached
            cache_hits += 1
            continue
        if symbol not in open_set and network_fetches >= max_network:
            skipped += 1
            continue
        try:
            bars[symbol] = fetcher(symbol, moment)
        except Exception as exc:
            LOG.warning("Conviction paper history failed for %s: %s", symbol, exc)
            bars[symbol] = pd.DataFrame()
        network_fetches += 1
    return bars, {
        "universe_size": len(symbols),
        "cache_hits": cache_hits,
        "network_fetches": network_fetches,
        "skipped_over_fetch_cap": skipped,
    }


def _cached_daily_bars(skill_dir: Path, symbol: str) -> pd.DataFrame | None:
    """Bars already on disk in the backtest price cache. No network."""
    try:
        from config import get_backtest_price_cache_dir

        raw = get_backtest_price_cache_dir(skill_dir)
    except Exception as exc:
        LOG.warning("Conviction paper price-cache config failed: %s", exc)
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
        LOG.warning("Conviction paper price-cache read failed for %s: %s", symbol, exc)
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
    fetch_bars: Callable[[str, datetime], pd.DataFrame],
    moment: datetime,
) -> dict[str, pd.DataFrame] | None:
    """SPY, QQQ, and VIX bars for the kill switch. No fetch while the envelope is off."""
    from core.paper_risk_envelope import REGIME_SYMBOLS

    if not _paper_envelope(skill_dir).enabled:
        return None
    out: dict[str, pd.DataFrame] = {}
    for symbol in REGIME_SYMBOLS:
        frame = None if bars_by_symbol is None else bars_by_symbol.get(symbol)
        if frame is None:
            try:
                frame = fetch_bars(symbol, moment)
            except Exception as exc:
                LOG.warning("Paper risk envelope regime read failed for %s: %s", symbol, exc)
                frame = None
        if frame is not None:
            out[symbol] = frame
    return out


def _default_fetch(symbol: str, moment: datetime) -> pd.DataFrame:
    """Ordinary daily history. Same fetcher the bot already uses. No order calls.

    900 calendar days covers a 52-week high plus the run into that high.
    This runs only after the alert flag is on and the on-disk price cache misses.
    """
    from market_data import get_daily_history

    return get_daily_history(symbol, days=900, end_date=moment.date())


def _default_send(embed: dict[str, Any]) -> bool:
    from notifier import send_embed_alert

    return bool(send_embed_alert(embed))
