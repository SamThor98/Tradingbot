"""Retest status for a known breakout level. Display only.

A pullback that comes within ``RETEST_BAND_PCT`` of the initial breakout
level and closes back above it is a bounce. A close below the level is a
failed retest. Otherwise there is no retest yet. A missing level stays
unknown. This module does not invent a level from raw prices and does not
place orders.
"""

from __future__ import annotations

import logging
import math
from typing import Any

import pandas as pd

LOG = logging.getLogger(__name__)

RETEST_BAND_PCT = 0.03
RETEST_HISTORY_DAYS = 365

BOUNCE = "bounce"
FAILED = "failed retest"
NONE = "no retest yet"
UNKNOWN = "breakout level unknown"
UNAVAILABLE = "unavailable"

_LABELS = {
    BOUNCE: "Bounce (bullish)",
    FAILED: "Failed retest (bearish)",
    NONE: "No retest yet",
    UNKNOWN: "Breakout level unknown",
    UNAVAILABLE: "Price history unavailable",
}

_LEVEL_KEYS = ("breakout_level", "initial_breakout_level", "pivot", "prior_high")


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


def known_breakout_level(row: dict[str, Any] | None) -> float | None:
    """Level already stored on a holding or scan row, including the scanner's prior high.

    ``breakout_buffer_pct`` is ``(price - prior_high) / prior_high``, so the
    prior high is ``price / (1 + buffer)`` when both fields are present.
    """
    if not isinstance(row, dict):
        return None
    for key in _LEVEL_KEYS:
        level = _positive(row.get(key))
        if level is not None:
            return level
    shadow = row.get("entry_timing_shadow")
    if isinstance(shadow, dict):
        for key in _LEVEL_KEYS:
            level = _positive(shadow.get(key))
            if level is not None:
                return level
        buffer = _finite(shadow.get("breakout_buffer_pct"))
        price = _positive(row.get("price") if row.get("price") is not None else row.get("current_price"))
        if buffer is not None and price is not None and (1.0 + buffer) > 0:
            level = price / (1.0 + buffer)
            if math.isfinite(level) and level > 0:
                return level
    return None


def classify_retest(level: float | None, bars: list[dict[str, Any]] | None) -> str:
    """Sam's retest status for bars after the first close above ``level``."""
    if _positive(level) is None:
        return UNKNOWN
    assert level is not None
    series: list[tuple[float, float]] = []
    for bar in bars or []:
        if not isinstance(bar, dict):
            continue
        low = _finite(bar.get("low"))
        close = _finite(bar.get("close"))
        if low is None or close is None:
            continue
        series.append((low, close))
    start = next((index for index, (_low, close) in enumerate(series) if close > level), None)
    if start is None:
        return NONE
    after = series[start + 1 :]
    if not after:
        return NONE
    band = level * (1.0 + RETEST_BAND_PCT)
    touched = any(low <= band for low, _close in after)
    last_close = after[-1][1]
    if last_close < level:
        return FAILED
    if touched and last_close > level:
        return BOUNCE
    return NONE


def bars_from_daily(frame: pd.DataFrame | None) -> list[dict[str, float]]:
    if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
        return []
    if "low" not in frame.columns or "close" not in frame.columns:
        return []
    bars: list[dict[str, float]] = []
    for low, close in zip(frame["low"].tolist(), frame["close"].tolist()):
        low_f = _finite(low)
        close_f = _finite(close)
        if low_f is None or close_f is None:
            continue
        bars.append({"low": low_f, "close": close_f})
    return bars


def status_label(status: str) -> str:
    return _LABELS.get(status, _LABELS[UNKNOWN])


def subjects_from(holding_symbols: list[str], scan_payloads: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Holdings first, then scan-only names. A scan level fills in a holding that has none."""
    ordered: dict[str, dict[str, Any]] = {}
    for raw in holding_symbols:
        symbol = str(raw or "").strip().upper()
        if not symbol or symbol in ordered:
            continue
        ordered[symbol] = {
            "symbol": symbol,
            "sources": ["holding"],
            "breakout_level": None,
            "source_row": None,
        }
    for payload in scan_payloads:
        if not isinstance(payload, dict):
            continue
        symbol = str(payload.get("ticker") or payload.get("symbol") or "").strip().upper()
        if not symbol:
            continue
        level = known_breakout_level(payload)
        current = ordered.get(symbol)
        if current is None:
            ordered[symbol] = {
                "symbol": symbol,
                "sources": ["scan"],
                "breakout_level": level,
                "source_row": payload,
            }
            continue
        if "scan" not in current["sources"]:
            current["sources"].append("scan")
        if current["breakout_level"] is None and level is not None:
            current["breakout_level"] = level
            current["source_row"] = payload
    return list(ordered.values())


def build_retest_view(subjects: list[dict[str, Any]], history_for) -> dict[str, Any]:
    """One daily fetch per symbol that already has a breakout level."""
    rows: list[dict[str, Any]] = []
    for subject in subjects:
        symbol = str(subject.get("symbol") or "").upper()
        level = _positive(subject.get("breakout_level"))
        if level is None:
            level = known_breakout_level(subject.get("source_row"))
        status = UNKNOWN
        if level is not None:
            try:
                frame = history_for(symbol)
            except Exception as exc:
                LOG.warning("Retest history failed for %s: %s", symbol, exc)
                frame = None
            bars = bars_from_daily(frame)
            status = UNAVAILABLE if not bars else classify_retest(level, bars)
        rows.append(
            {
                "symbol": symbol,
                "sources": list(subject.get("sources") or []),
                "breakout_level": None if level is None else round(level, 4),
                "status": status,
                "label": status_label(status),
                "band_pct": RETEST_BAND_PCT,
            }
        )
    return {"read_only": True, "band_pct": RETEST_BAND_PCT, "rows": rows}
