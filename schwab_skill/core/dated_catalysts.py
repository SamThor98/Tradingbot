"""Config-driven dated catalyst countdowns for the Ready Bench and ticker pages.

Display and research only. Dated events live in ``config/ready_bench.json`` under
``dated_catalysts`` (ticker, event, date, type, tier, source_url, verified).
Bench names without an explicit dated event fall back to their bench plan date
(``earnings_approx`` or ``trim_before``), marked as an estimate. Tiers come from
the event itself, or from the bench entry's ``catalyst_tier``.

This module does not place orders or change a scan.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from core.ready_bench import load_config

CENTRAL = ZoneInfo("America/Chicago")
RED_WITHIN_DAYS = 7
AMBER_WITHIN_DAYS = 30
TIER_SHORT = {1: "T1 Binary", 2: "T2 Major", 3: "T3 Minor", 4: "T4 Noise"}


def today_central() -> date:
    return datetime.now(CENTRAL).date()


def _iso(value: Any) -> date | None:
    text = str(value or "").strip()[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def urgency_for(days: int | None) -> str:
    if days is None:
        return "none"
    if days < 0:
        return "past"
    if days <= RED_WITHIN_DAYS:
        return "red"
    if days <= AMBER_WITHIN_DAYS:
        return "amber"
    return "normal"


def _tier(value: Any, fallback: Any = None) -> int | None:
    for candidate in (value, fallback):
        try:
            tier = int(candidate)
        except (TypeError, ValueError):
            continue
        if 1 <= tier <= 4:
            return tier
    return None


def _explicit_events(config: dict[str, Any]) -> list[dict[str, Any]]:
    rows = config.get("dated_catalysts")
    out: list[dict[str, Any]] = []
    if not isinstance(rows, list):
        return out
    for row in rows:
        if not isinstance(row, dict):
            continue
        ticker = str(row.get("ticker") or "").strip().upper()
        when = _iso(row.get("date"))
        if not ticker or when is None:
            continue
        out.append(
            {
                "ticker": ticker,
                "event": str(row.get("event") or "").strip() or "Catalyst",
                "date": when.isoformat(),
                "type": str(row.get("type") or "catalyst").strip(),
                "tier": _tier(row.get("tier")),
                "source_url": str(row.get("source_url") or "").strip(),
                "verified": bool(row.get("verified", False)),
                "estimated": bool(row.get("estimated", False)),
                "note": str(row.get("note") or "").strip(),
                "origin": "dated_catalysts",
            }
        )
    return out


def _bench_plan_events(config: dict[str, Any], covered: set[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for entry in config.get("bench") or []:
        if not isinstance(entry, dict):
            continue
        ticker = str(entry.get("ticker") or "").strip().upper()
        if not ticker or ticker in covered:
            continue
        label = str(entry.get("action_label") or "").strip()
        earnings = _iso(entry.get("earnings_approx"))
        trim = _iso(entry.get("trim_before"))
        when = earnings or trim
        if when is None:
            continue
        kind = "earnings" if earnings else ("earnings" if "earn" in label.lower() else "trim")
        out.append(
            {
                "ticker": ticker,
                "event": label or f"{kind} {when.isoformat()}",
                "date": when.isoformat(),
                "type": kind,
                "tier": _tier(entry.get("catalyst_tier")),
                "source_url": "",
                "verified": False,
                "estimated": True,
                "note": "Bench plan date (estimated).",
                "origin": "bench_plan",
            }
        )
    return out


def _stamp(event: dict[str, Any], as_of: date, bench_tiers: dict[str, int | None]) -> dict[str, Any]:
    when = date.fromisoformat(event["date"])
    days = (when - as_of).days
    tier = event.get("tier") if event.get("tier") is not None else bench_tiers.get(event["ticker"])
    return {
        **event,
        "tier": tier,
        "tier_label": TIER_SHORT.get(tier or 0, ""),
        "days_until": days,
        "urgency": urgency_for(days),
        "past": days < 0,
    }


def build_countdown(
    *,
    as_of: date | None = None,
    ticker: str | None = None,
    config_path: Path | None = None,
    include_past: bool = False,
) -> dict[str, Any]:
    as_of = as_of or today_central()
    config = load_config(config_path)
    bench_tiers: dict[str, int | None] = {}
    bench_order: list[str] = []
    for entry in config.get("bench") or []:
        if isinstance(entry, dict) and entry.get("ticker"):
            sym = str(entry["ticker"]).strip().upper()
            bench_tiers[sym] = _tier(entry.get("catalyst_tier"))
            bench_order.append(sym)

    explicit = _explicit_events(config)
    covered = {e["ticker"] for e in explicit}
    events = [_stamp(e, as_of, bench_tiers) for e in explicit + _bench_plan_events(config, covered)]
    if not include_past:
        events = [e for e in events if not e["past"]]
    want = str(ticker or "").strip().upper()
    if want:
        events = [e for e in events if e["ticker"] == want]
    events.sort(key=lambda e: (e["date"], e["ticker"], e["event"]))

    next_by_ticker: dict[str, dict[str, Any]] = {}
    for sym in sorted({e["ticker"] for e in events}):
        mine = [e for e in events if e["ticker"] == sym and not e["past"]]
        verified = [e for e in mine if e["verified"]]
        pick = verified[0] if verified else (mine[0] if mine else None)
        if pick is not None:
            next_by_ticker[sym] = pick

    upcoming = [e for e in events if not e["past"] and (e["verified"] or e["estimated"])]
    upcoming.sort(key=lambda e: (e["days_until"], 0 if e["verified"] else 1, e["ticker"]))
    return {
        "as_of": as_of.isoformat(),
        "timezone": "America/Chicago",
        "events": events,
        "next_by_ticker": next_by_ticker,
        "next_up": upcoming[:8],
        "thresholds": {"red_within_days": RED_WITHIN_DAYS, "amber_within_days": AMBER_WITHIN_DAYS},
        "read_only": True,
        "places_order": False,
    }


def events_for_ticker(ticker: str, *, as_of: date | None = None) -> list[dict[str, Any]]:
    """Explicit dated events (including unverified) for one ticker, soonest first."""
    sym = str(ticker or "").strip().upper()
    payload = build_countdown(as_of=as_of, ticker=sym, include_past=True)
    return [e for e in payload["events"] if e.get("origin") == "dated_catalysts"]
