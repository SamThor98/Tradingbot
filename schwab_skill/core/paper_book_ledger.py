"""Honest ledger for the locked paper books.

Scores only entries on or after the lock date. Does not tune rules.
A book with fewer than the locked closed-trade count has no verdict.
"""

from __future__ import annotations

import json
import logging
import math
import statistics
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

LOG = logging.getLogger(__name__)

LEDGER_NAMES = {
    "conviction": ".conviction_paper_ledger.json",
    "swing": ".swing_paper_ledger.json",
    "swing_shadow": ".swing_paper_shadow_ledger.json",
}
_SWING_KINDS = {"swing", "swing_shadow"}
INSUFFICIENT = "insufficient sample"
SAMPLE_READY = "sample ready"


def ledger_path(skill_dir: Path | str, book: str) -> Path:
    name = LEDGER_NAMES.get(book)
    if name is None:
        raise KeyError(book)
    return Path(skill_dir) / name


def sharpe_from_equity(curve: list[float]) -> float | None:
    """Annualized dollar Sharpe. None until there are two daily changes with a spread.

    ``curve`` is paper equity in dollars, starting at 0. The ratio uses the
    sample standard deviation (ddof=1) of the session-to-session changes and
    multiplies by sqrt(252). No risk-free rate is subtracted.
    """
    if len(curve) < 3:
        return None
    changes = [curve[index] - curve[index - 1] for index in range(1, len(curve))]
    if len(changes) < 2:
        return None
    deviation = statistics.stdev(changes)
    if not math.isfinite(deviation) or deviation == 0:
        return None
    value = statistics.mean(changes) / deviation * math.sqrt(252)
    if not math.isfinite(value):
        return None
    return value


def max_drawdown(curve: list[float]) -> float:
    """Largest peak-to-trough drop in dollars. The running peak starts at 0."""
    peak = 0.0
    worst = 0.0
    for value in curve:
        if not math.isfinite(value):
            continue
        peak = max(peak, value)
        worst = max(worst, peak - value)
    return worst


def _parse_day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _opening_shares(kind: str) -> int:
    if kind in _SWING_KINDS:
        from core.swing_paper import SHARES

        return int(SHARES)
    return 1


def _partial_shares(kind: str) -> int:
    if kind in _SWING_KINDS:
        from core.swing_paper import PARTIAL_SELL

        return int(PARTIAL_SELL)
    return 0


def _stop(kind: str, pos: dict[str, Any], entry: float) -> float | None:
    if kind == "conviction":
        if pos.get("cut_price") is not None:
            try:
                return float(pos["cut_price"])
            except (TypeError, ValueError):
                return None
        pain = pos.get("max_pain_pct")
        if pain is None:
            return None
        try:
            return round(entry * (1.0 - float(pain) / 100.0), 2)
        except (TypeError, ValueError):
            return None
    try:
        return float(pos["stop_price"])
    except (KeyError, TypeError, ValueError):
        return None


def _is_closed(pos: dict[str, Any]) -> bool:
    return bool(pos.get("closed_date"))


def _exit_price(pos: dict[str, Any]) -> float | None:
    for key in ("exit_price", "last_close"):
        if pos.get(key) is None:
            continue
        try:
            return float(pos[key])
        except (TypeError, ValueError):
            return None
    return None


def _realized_pnl(kind: str, pos: dict[str, Any], entry: float) -> float | None:
    if not _is_closed(pos):
        return None
    exit_px = _exit_price(pos)
    if exit_px is None:
        return None
    if kind not in _SWING_KINDS:
        return exit_px - entry
    opening = _opening_shares(kind)
    sold = _partial_shares(kind)
    partial = pos.get("partial_price")
    if partial is not None:
        try:
            partial_px = float(partial)
        except (TypeError, ValueError):
            return None
        return sold * (partial_px - entry) + (opening - sold) * (exit_px - entry)
    return opening * (exit_px - entry)


def _session_closes(bars: Any, asof: Any) -> list[tuple[date, float]]:
    from core.swing_paper import _asof_timestamp, normalize_bars

    frame = normalize_bars(bars)
    if frame is None:
        return []
    stamp = _asof_timestamp(asof, frame) if asof is not None else frame.index[-1]
    window = frame.loc[:stamp]
    closes: list[tuple[date, float]] = []
    for ts, row in window.iterrows():
        try:
            px = float(row["close"])
        except (KeyError, TypeError, ValueError):
            continue
        if px > 0 and math.isfinite(px):
            closes.append((_pd_date(ts), px))
    return closes


def _pd_date(ts: Any) -> date:
    return pd.Timestamp(ts).date()


def _coarse_marks(entry_day: date, closed_day: date | None, realized: float | None) -> dict[str, float]:
    marks = {entry_day.isoformat(): 0.0}
    if closed_day is not None and realized is not None:
        marks[closed_day.isoformat()] = realized
    return marks


def _conviction_marks(
    pos: dict[str, Any],
    bars: Any,
    asof: Any,
    entry: float,
    entry_day: date,
    realized: float | None,
) -> dict[str, float]:
    closed_day = _parse_day(pos.get("closed_date")) if _is_closed(pos) else None
    closes = _session_closes(bars, asof) if bars is not None else []
    if not closes:
        return _coarse_marks(entry_day, closed_day, realized)
    marks = {entry_day.isoformat(): 0.0}
    for session, px in closes:
        if session <= entry_day:
            continue
        if closed_day is not None and session > closed_day:
            break
        if closed_day is not None and session == closed_day and realized is not None:
            marks[session.isoformat()] = realized
            break
        marks[session.isoformat()] = (px - entry) * _opening_shares("conviction")
    if closed_day is not None and realized is not None:
        marks[closed_day.isoformat()] = realized
    return marks


def _swing_marks(
    pos: dict[str, Any],
    bars: Any,
    asof: Any,
    entry: float,
    stop: float,
    entry_day: date,
    realized: float | None,
) -> dict[str, float]:
    from core.swing_paper import KIND_PARTIAL, PARTIAL_R, SHARES, _cents, normalize_bars, walk_position

    closed_day = _parse_day(pos.get("closed_date")) if _is_closed(pos) else None
    if bars is None or normalize_bars(bars) is None:
        return _coarse_marks(entry_day, closed_day, realized)
    risk = entry - stop
    fresh = {
        "symbol": pos.get("symbol"),
        "entry_date": entry_day.isoformat(),
        "entry_price": entry,
        "stop_price": stop,
        "target_1r": float(pos.get("target_1r") or _cents(entry + risk)),
        "target_2r": float(pos.get("target_2r") or _cents(entry + (PARTIAL_R * risk))),
        "shares_remaining": SHARES,
        "last_asof": entry_day.isoformat(),
        "best_close": entry,
        "closed_date": None,
    }
    _updated, events = walk_position(fresh, bars, asof if asof is not None else entry_day.isoformat())
    event_on = {str(event.get("date")): event for event in events}
    marks = {entry_day.isoformat(): 0.0}
    shares = SHARES
    booked = 0.0
    done = False
    bound = _parse_day(asof) if asof is not None else None
    for session, px in _session_closes(bars, asof):
        if session <= entry_day or done:
            continue
        if bound is not None and session > bound:
            break
        if closed_day is not None and session > closed_day:
            break
        event = event_on.get(session.isoformat())
        if event and event.get("kind") == KIND_PARTIAL:
            fill = float(event.get("close") or px)
            booked += _partial_shares("swing") * (fill - entry)
            shares = SHARES - _partial_shares("swing")
            marks[session.isoformat()] = booked + shares * (fill - entry)
        elif event:
            fill = float(event.get("close") or px)
            booked += shares * (fill - entry)
            shares = 0
            marks[session.isoformat()] = booked
            done = True
        else:
            marks[session.isoformat()] = booked + shares * (px - entry)
    if closed_day is not None and realized is not None:
        marks = {day: pnl for day, pnl in marks.items() if day <= closed_day.isoformat()}
        marks[closed_day.isoformat()] = realized
        marks.setdefault(entry_day.isoformat(), 0.0)
    return marks


def _position_record(
    kind: str,
    pos: dict[str, Any],
    bars: Any,
    asof: Any,
    lock: date,
) -> dict[str, Any] | None:
    if not isinstance(pos, dict):
        return None
    entry_day = _parse_day(pos.get("entry_date"))
    if entry_day is None or entry_day < lock:
        return None
    try:
        entry = float(pos["entry_price"])
    except (KeyError, TypeError, ValueError):
        LOG.warning("Paper ledger skipped %s: missing entry price", pos.get("symbol"))
        return None
    if not math.isfinite(entry) or entry <= 0:
        return None
    stop = _stop(kind, pos, entry)
    if stop is None or not math.isfinite(stop) or stop <= 0 or stop >= entry:
        LOG.warning("Paper ledger skipped %s: stop is not below the entry", pos.get("symbol"))
        return None
    opening = _opening_shares(kind)
    planned = opening * (entry - stop)
    realized = _realized_pnl(kind, pos, entry)
    trade_r = None
    if realized is not None and planned > 0 and math.isfinite(realized):
        trade_r = realized / planned
    if kind == "conviction":
        marks = _conviction_marks(pos, bars, asof, entry, entry_day, realized)
    else:
        marks = _swing_marks(pos, bars, asof, entry, stop, entry_day, realized)
    return {
        "id": f"{pos.get('symbol')}|{entry_day.isoformat()}",
        "symbol": pos.get("symbol"),
        "entry_date": entry_day.isoformat(),
        "entry_price": entry,
        "stop": stop,
        "opening_shares": opening,
        "planned_risk": planned,
        "closed_date": pos.get("closed_date") if _is_closed(pos) else None,
        "r": trade_r,
        "realized_pnl": realized,
        "marks": marks,
    }


def _equity_points(records: list[dict[str, Any]]) -> list[tuple[str, float]]:
    dates: set[str] = set()
    for record in records:
        dates.update(str(day) for day in (record.get("marks") or {}))
    points: list[tuple[str, float]] = []
    for day in sorted(dates):
        total = 0.0
        for record in records:
            if str(record.get("entry_date")) > day:
                continue
            latest: tuple[str, float] | None = None
            for mark_day, pnl in (record.get("marks") or {}).items():
                text = str(mark_day)
                if text <= day and (latest is None or text > latest[0]):
                    try:
                        latest = (text, float(pnl))
                    except (TypeError, ValueError):
                        continue
            if latest is not None:
                total += latest[1]
        points.append((day, total))
    return points


def _metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    closed = [record for record in records if record.get("closed_date") and record.get("r") is not None]
    rs = [float(record["r"]) for record in closed]
    wins = [value for value in rs if value > 0]
    curve = [value for _day, value in _equity_points(records)]
    if not curve:
        curve = [0.0]
    return {
        "sharpe": sharpe_from_equity(curve),
        "win_rate": (len(wins) / len(rs)) if rs else None,
        "average_r": (sum(rs) / len(rs)) if rs else None,
        "worst_closed_r": min(rs) if rs else None,
        "max_drawdown": max_drawdown(curve),
        "closed_trades": len(rs),
        "scored_entries": len(records),
    }


def score_book(
    kind: str,
    positions: list[Any],
    bars_by_symbol: dict[str, Any] | None,
    asof: Any,
    *,
    lock: date,
    min_closed: int,
) -> dict[str, Any]:
    """Score one book. Entries before ``lock`` are ignored."""
    bars_by_symbol = bars_by_symbol or {}
    records: list[dict[str, Any]] = []
    for pos in positions:
        try:
            symbol = str(pos.get("symbol") or "") if isinstance(pos, dict) else ""
            bars = bars_by_symbol.get(symbol)
            record = _position_record(kind, pos, bars, asof, lock)
        except Exception as exc:
            LOG.warning("Paper ledger skipped a position: %s", exc)
            continue
        if record is not None:
            records.append(record)
    records = _keep_first_id(records)
    metrics = _metrics(records)
    closed = int(metrics["closed_trades"])
    if closed < int(min_closed):
        status = INSUFFICIENT
        verdict = None
    else:
        status = SAMPLE_READY
        verdict = {"promote": False, "auto_tune": False, **metrics}
    return {
        "status": status,
        "verdict": verdict,
        "metrics": metrics,
        "positions": records,
        "equity_curve": [{"date": day, "equity": value} for day, value in _equity_points(records)],
    }


def _keep_first_id(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per ``symbol|entry_date``. A second copy would add the same P/L twice."""
    seen: set[str] = set()
    kept: list[dict[str, Any]] = []
    for record in records:
        row_id = str(record.get("id") or "")
        if row_id and row_id in seen:
            LOG.warning("Paper ledger kept the first %s and skipped a duplicate row", row_id)
            continue
        if row_id:
            seen.add(row_id)
        kept.append(record)
    return kept


def _load_prior(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Paper ledger unreadable, scoring from the book again: %s", exc)
        return {}
    return payload if isinstance(payload, dict) else {}


def _fill_missing_marks(records: list[dict[str, Any]], prior: dict[str, Any]) -> None:
    """Keep older session marks when this pass's bars do not cover them.

    A fresh mark on the same date replaces the stored one. This does not
    change a rule. It only keeps the equity curve from dropping history.
    """
    previous = {
        str(item.get("id")): item for item in prior.get("positions") or [] if isinstance(item, dict) and item.get("id")
    }
    for record in records:
        older = previous.get(str(record.get("id")))
        if not isinstance(older, dict) or not isinstance(older.get("marks"), dict):
            continue
        merged = {str(day): value for day, value in older["marks"].items()}
        merged.update({str(day): value for day, value in (record.get("marks") or {}).items()})
        record["marks"] = merged


def record_book(
    skill_dir: Path | str,
    kind: str,
    book: dict[str, Any] | None,
    bars_by_symbol: dict[str, Any] | None,
    asof: Any,
) -> dict[str, Any]:
    """Update one local ledger. Failures are logged and returned, not raised."""
    try:
        return _record_book(skill_dir, kind, book, bars_by_symbol, asof)
    except Exception as exc:
        LOG.warning("Paper book ledger failed for %s: %s", kind, exc)
        return {"ok": False, "book": kind, "status": INSUFFICIENT, "verdict": None}


def _record_book(
    skill_dir: Path | str,
    kind: str,
    book: dict[str, Any] | None,
    bars_by_symbol: dict[str, Any] | None,
    asof: Any,
) -> dict[str, Any]:
    if kind not in LEDGER_NAMES:
        LOG.warning("Paper book ledger ignored unknown book: %s", kind)
        return {"ok": False, "book": kind, "status": INSUFFICIENT, "verdict": None}
    from core.paper_book_lock import load_spec

    spec = load_spec()
    tracker = spec.get("honest_tracker") or {}
    lock = date.fromisoformat(str(spec.get("lock_date")))
    min_closed = int(tracker.get("min_closed_trades") or 30)
    positions = book.get("positions") if isinstance(book, dict) else []
    if not isinstance(positions, list):
        positions = []
    scored = score_book(kind, positions, bars_by_symbol, asof, lock=lock, min_closed=min_closed)
    path = ledger_path(skill_dir, kind)
    _fill_missing_marks(scored["positions"], _load_prior(path))
    # Marks may have been restored. Recompute the curve and the ratios that use it.
    refreshed = _metrics(scored["positions"])
    closed = int(refreshed["closed_trades"])
    if closed < min_closed:
        status = INSUFFICIENT
        verdict = None
    else:
        status = SAMPLE_READY
        verdict = {"promote": False, "auto_tune": False, **refreshed}
    payload = {
        "version": 1,
        "book": kind,
        "spec_id": spec.get("spec_id"),
        "lock_date": spec.get("lock_date"),
        "starting_equity": 0,
        "auto_tune": False,
        "sharpe_convention": tracker.get("sharpe_convention"),
        "drawdown_convention": tracker.get("drawdown_convention"),
        "r_convention": tracker.get("r_convention"),
        "min_closed_trades": min_closed,
        "status": status,
        "verdict": verdict,
        "metrics": refreshed,
        "equity_curve": [{"date": day, "equity": value} for day, value in _equity_points(scored["positions"])],
        "positions": scored["positions"],
        "updated_asof": None if asof is None else str(asof)[:10],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True))
    tmp.replace(path)
    return {"ok": True, "book": kind, "status": status, "verdict": verdict, "metrics": refreshed}
