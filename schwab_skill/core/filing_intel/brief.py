"""Daily Filing Intelligence brief. Quiet unless something actionable changed."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from webapp.models import FiBriefLog, FiEvent, FiFloorScreen, FiWatchlist


def _watch_roles(session: Session) -> dict[str, str]:
    return {row.ticker: row.role for row in session.scalars(select(FiWatchlist)).all()}


def collect_brief_items(session: Session, brief_date: str, regime: dict[str, Any]) -> dict[str, Any]:
    roles = _watch_roles(session)
    screens = session.scalars(select(FiFloorScreen).where(FiFloorScreen.screen_date == brief_date)).all()
    new_ready = [row for row in screens if row.tier == "ready" and row.is_new_entrant]
    events = session.scalars(select(FiEvent).where(FiEvent.event_date <= brief_date)).all()
    watch_events = [
        row for row in events if roles.get(row.ticker) in {"bench", "watch"} and int(row.severity or 0) >= 3
    ]
    dilution = [
        row
        for row in events
        if roles.get(row.ticker) in {"bench", "watch"} and row.change_type == "dilution_or_offering"
    ]
    clusters = [
        row for row in events if roles.get(row.ticker) in {"bench", "watch"} and "cluster" in (row.tags_json or [])
    ]
    return {
        "new_ready": new_ready,
        "events": watch_events,
        "dilution": dilution,
        "clusters": clusters,
        "regime": regime,
    }


def should_post(items: dict[str, Any]) -> bool:
    return bool(items["new_ready"] or items["events"] or items["dilution"] or items["clusters"])


def build_embed(brief_date: str, items: dict[str, Any]) -> dict[str, Any] | None:
    if not should_post(items):
        return None
    regime = items.get("regime") or {}
    state = "OPEN" if regime.get("open") else "CLOSED: watchlist only"
    desc = f"IWM {regime.get('iwm_close')} vs 200d {regime.get('iwm_sma200')} ({regime.get('pct')}%) · Regime {state}"
    fields = []
    if items["new_ready"]:
        lines = []
        for row in items["new_ready"][:8]:
            lines.append(f"{row.ticker} · ready · floor ${row.hard_floor} · chart floor {row.chart_floor_weeks}w")
        fields.append({"name": "New floor-screen names", "value": "\n".join(lines)[:1024], "inline": False})
    if items["events"]:
        lines = []
        for row in items["events"][:8]:
            lines.append(f"{row.ticker} · sev {row.severity} · {row.direction} · {row.summary} [{row.accession}]")
        fields.append({"name": "Bench and watchlist filing changes", "value": "\n".join(lines)[:1024], "inline": False})
    if items["dilution"]:
        lines = [f"{row.ticker} · {row.summary}" for row in items["dilution"][:8]]
        fields.append({"name": "Dilution flags", "value": "\n".join(lines)[:1024], "inline": False})
    return {
        "title": f"Filing Intelligence · {brief_date}",
        "description": desc[:4096],
        "fields": fields,
        "footer": {"text": "Research only · not an order · SEC EDGAR"},
    }


def preview_brief(session: Session, brief_date: str, regime: dict[str, Any]) -> dict[str, Any]:
    items = collect_brief_items(session, brief_date, regime)
    embed = build_embed(brief_date, items)
    event_ids = [row.event_key for row in items["events"] + items["dilution"] + items["clusters"]]
    return {"posted": False, "embed": embed, "event_ids": event_ids, "would_post": embed is not None}


def record_brief(session: Session, brief_date: str, payload: dict[str, Any], *, posted: bool, reason: str) -> None:
    existing = session.get(FiBriefLog, brief_date)
    if existing and existing.posted:
        return
    session.merge(
        FiBriefLog(
            brief_date=brief_date,
            posted=posted,
            reason=reason,
            payload_json=payload,
            event_ids_json=payload.get("event_ids") or [],
        )
    )
    session.commit()
