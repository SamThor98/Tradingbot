"""Earnings dates from 8-K Item 2.02 and close-to-close gap stats."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from core.point_in_time import knowable_day

NY = ZoneInfo("America/New_York")


def _parse_accepted(raw: str) -> datetime | None:
    text = (raw or "").strip()
    if not text:
        return None
    try:
        if text.endswith("Z"):
            return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(NY)
        if "T" in text:
            dt = datetime.fromisoformat(text)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=NY)
            return dt.astimezone(NY)
        return datetime.fromisoformat(text[:10]).replace(tzinfo=NY)
    except ValueError:
        return None


def reaction_offset(accepted: datetime) -> int:
    minutes = accepted.hour * 60 + accepted.minute
    if minutes < 9 * 60 + 30:
        return 0
    return 1


def earnings_filings(filings: list[dict[str, Any]], as_of: str | None = None) -> list[dict[str, Any]]:
    rows = []
    cutoff = date.fromisoformat(as_of).isoformat() if as_of else None
    for row in filings:
        form = str(row.get("form") or "")
        items = str(row.get("items") or "")
        filed = str(row.get("filing_date") or "")
        if cutoff and (not filed or filed > cutoff):
            continue
        if form.startswith("8-K") and "2.02" in items:
            rows.append(row)
    rows.sort(key=lambda r: str(r.get("filing_date") or ""))
    return rows


def gap_stats(
    filings: list[dict[str, Any]],
    bars: pd.DataFrame,
    last_n: int = 8,
    as_of: str | None = None,
) -> dict[str, Any]:
    if bars is None or bars.empty:
        return {"avg_abs_gap": None, "worst_gap": None, "n": 0, "moves": []}
    closes = bars["close"]
    moves = []
    for row in earnings_filings(filings, as_of=as_of)[-last_n:]:
        accepted = _parse_accepted(str(row.get("accepted_at") or row.get("filing_date") or ""))
        if accepted is None:
            continue
        offset = reaction_offset(accepted)
        day = pd.Timestamp(accepted.date())
        sessions = closes.index[closes.index >= day]
        if offset == 0:
            reaction_idx = sessions[:1]
        else:
            reaction_idx = closes.index[closes.index > day][:1]
        if len(reaction_idx) == 0:
            continue
        reaction_day = reaction_idx[0]
        prior = closes.index[closes.index < reaction_day]
        if len(prior) == 0:
            continue
        prev_close = float(closes.loc[prior[-1]])
        rx_close = float(closes.loc[reaction_day])
        if prev_close == 0:
            continue
        moves.append(100.0 * (rx_close / prev_close - 1.0))
    if not moves:
        return {"avg_abs_gap": None, "worst_gap": None, "n": 0, "moves": []}
    return {
        "avg_abs_gap": sum(abs(m) for m in moves) / len(moves),
        "worst_gap": min(moves),
        "n": len(moves),
        "moves": moves,
    }


def _release_day(row: dict[str, Any]) -> str | None:
    """New York day the 8-K Item 2.02 was accepted, else the filing date."""
    return knowable_day(row.get("accepted_at")) or knowable_day(str(row.get("filing_date") or "")[:10] or None)


def estimate_next_earnings(filings: list[dict[str, Any]], as_of: str) -> dict[str, Any]:
    rows = [row for row in earnings_filings(filings, as_of=as_of) if (day := _release_day(row)) is not None and day <= as_of]
    if not rows:
        return {"next_earnings_date": None, "next_earnings_estimated": True}
    last = rows[-1]
    last_day = date.fromisoformat(_release_day(last) or str(last.get("filing_date"))[:10])
    nxt = last_day + timedelta(days=364)
    while nxt.weekday() >= 5:
        nxt += timedelta(days=1)
    as_of_d = date.fromisoformat(as_of)
    while nxt < as_of_d:
        nxt += timedelta(days=364)
        while nxt.weekday() >= 5:
            nxt += timedelta(days=1)
    return {"next_earnings_date": nxt.isoformat(), "next_earnings_estimated": True}


def trim_flags(stats: dict[str, Any]) -> bool:
    worst = stats.get("worst_gap")
    avg = stats.get("avg_abs_gap")
    if worst is not None and worst <= -12:
        return True
    if avg is not None and avg >= 10:
        return True
    return False
