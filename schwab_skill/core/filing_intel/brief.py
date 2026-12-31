"""Daily Filing Intelligence brief. Quiet unless something actionable changed."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from webapp.models import FiBriefLog, FiEvent, FiFloorScreen, FiWatchlist

from .changes import visible_events
from .store import utcnow

BASELINE_BRIEF_DATE = "baseline"


def _watch_roles(session: Session) -> dict[str, str]:
    return {row.ticker: row.role for row in session.scalars(select(FiWatchlist)).all()}


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def last_posted_brief(session: Session) -> FiBriefLog | None:
    rows = session.scalars(
        select(FiBriefLog).where(FiBriefLog.posted.is_(True)).order_by(FiBriefLog.created_at.desc())
    ).all()
    return rows[0] if rows else None


def brief_watermark(session: Session, now: datetime | None = None) -> datetime | None:
    """Items at or before this instant are treated as already briefed.

    After a successful post or an explicit baseline, the watermark is that
    row's stored instant. With no baseline and no posted brief, return None
    so history is not dumped.
    """
    posted = last_posted_brief(session)
    if posted is None:
        return None
    payload = posted.payload_json or {}
    raw = payload.get("watermark") if isinstance(payload, dict) else None
    if raw:
        try:
            parsed = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
            marked = _as_utc(parsed)
            if marked is not None:
                return marked
        except ValueError:
            pass
    return _as_utc(posted.created_at)


def baseline_screen_date(session: Session) -> str | None:
    posted = last_posted_brief(session)
    if posted is None:
        return None
    payload = posted.payload_json or {}
    if isinstance(payload, dict) and payload.get("screen_date"):
        return str(payload["screen_date"])
    return None


def _event_instant(row: FiEvent) -> datetime | None:
    created = _as_utc(row.created_at)
    if created is not None:
        return created
    if row.event_date:
        try:
            return datetime.fromisoformat(row.event_date).replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def _after_watermark(row: FiEvent, watermark: datetime) -> bool:
    instant = _event_instant(row)
    if instant is None:
        return False
    if instant <= watermark:
        return False
    event_date = str(row.event_date or "")
    if event_date and event_date < watermark.date().isoformat():
        return False
    return True


def _latest_screen_date(session: Session, brief_date: str) -> str | None:
    dates = [
        row.screen_date
        for row in session.scalars(select(FiFloorScreen)).all()
        if row.screen_date and row.screen_date <= brief_date
    ]
    return max(dates) if dates else None


def _prior_screen_date(session: Session, screen_date: str) -> str | None:
    dates = [
        row.screen_date
        for row in session.scalars(select(FiFloorScreen)).all()
        if row.screen_date and row.screen_date < screen_date
    ]
    return max(dates) if dates else None


def collect_brief_items(
    session: Session,
    brief_date: str,
    regime: dict[str, Any],
    *,
    now: datetime | None = None,
    watermark: datetime | None = None,
) -> dict[str, Any]:
    roles = _watch_roles(session)
    mark = watermark if watermark is not None else brief_watermark(session, now)
    screen_date = _latest_screen_date(session, brief_date)
    screens = (
        session.scalars(select(FiFloorScreen).where(FiFloorScreen.screen_date == screen_date)).all()
        if screen_date
        else []
    )
    prior_date = baseline_screen_date(session)
    if prior_date and prior_date > brief_date:
        prior_date = None
    if prior_date is None and screen_date:
        prior_date = _prior_screen_date(session, screen_date)
    prior = {
        row.ticker: row
        for row in (
            session.scalars(select(FiFloorScreen).where(FiFloorScreen.screen_date == prior_date)).all()
            if prior_date
            else []
        )
    }
    new_ready = []
    verdict_changes = []
    if mark is not None:
        for row in screens:
            previous = prior.get(row.ticker)
            entered = row.tier == "ready" and (previous is None or previous.tier != "ready")
            changed = previous is not None and previous.tier != row.tier
            if entered:
                new_ready.append(row)
            elif changed:
                verdict_changes.append(row)
    evaluated_at = _as_utc(now)
    events = [
        row
        for row in visible_events(session, brief_date)
        if evaluated_at is None or (_as_utc(row.created_at) or evaluated_at) <= evaluated_at
    ]
    watch_events = []
    dilution = []
    if mark is not None:
        watch_events = [
            row
            for row in events
            if roles.get(row.ticker) in {"bench", "watch"}
            and int(row.severity or 0) >= 3
            and _after_watermark(row, mark)
            and (row.event_date or "") <= brief_date
        ]
        dilution = [
            row
            for row in events
            if roles.get(row.ticker) in {"bench", "watch"}
            and row.change_type == "dilution_or_offering"
            and _after_watermark(row, mark)
            and (row.event_date or "") <= brief_date
        ]
    return {
        "new_ready": new_ready,
        "verdict_changes": verdict_changes,
        "events": watch_events,
        "dilution": dilution,
        "regime": regime,
        "watermark": mark.isoformat() if mark is not None else None,
        "screen_date": screen_date,
        "baseline_screen_date": prior_date,
    }


def should_post(items: dict[str, Any]) -> bool:
    return bool(items.get("new_ready") or items.get("verdict_changes") or items.get("events") or items.get("dilution"))


def build_embed(brief_date: str, items: dict[str, Any]) -> dict[str, Any] | None:
    if not should_post(items):
        return None
    regime = items.get("regime") or {}
    state = "OPEN" if regime.get("open") else "CLOSED: watchlist only"
    desc = f"IWM {regime.get('iwm_close')} vs 200d {regime.get('iwm_sma200')} ({regime.get('pct')}%) · Regime {state}"
    fields = []
    if items.get("new_ready"):
        lines = []
        for row in items["new_ready"][:8]:
            lines.append(f"{row.ticker} · ready · floor ${row.hard_floor} · chart floor {row.chart_floor_weeks}w")
        fields.append({"name": "New floor-screen names", "value": "\n".join(lines)[:1024], "inline": False})
    if items.get("verdict_changes"):
        lines = [f"{row.ticker} · {row.tier}" for row in items["verdict_changes"][:8]]
        fields.append({"name": "Floor-screen verdict changes", "value": "\n".join(lines)[:1024], "inline": False})
    if items.get("events"):
        lines = []
        for row in items["events"][:8]:
            lines.append(f"{row.ticker} · sev {row.severity} · {row.direction} · {row.summary} [{row.accession}]")
        fields.append({"name": "Bench and watchlist filing changes", "value": "\n".join(lines)[:1024], "inline": False})
    if items.get("dilution"):
        lines = [f"{row.ticker} · {row.summary}" for row in items["dilution"][:8]]
        fields.append({"name": "Dilution flags", "value": "\n".join(lines)[:1024], "inline": False})
    return {
        "title": f"Filing Intelligence · {brief_date}",
        "description": desc[:4096],
        "fields": fields,
        "footer": {"text": "Research only · not an order · SEC EDGAR"},
    }


def preview_brief(
    session: Session,
    brief_date: str,
    regime: dict[str, Any],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    items = collect_brief_items(session, brief_date, regime, now=now)
    embed = build_embed(brief_date, items)
    event_ids = [row.event_key for row in items["events"] + items["dilution"]]
    tickers = [row.ticker for row in items["new_ready"] + items.get("verdict_changes", [])]
    return {
        "posted": False,
        "embed": embed,
        "event_ids": event_ids,
        "tickers": tickers,
        "would_post": embed is not None,
        "watermark": items.get("watermark"),
        "screen_date": items.get("screen_date"),
    }


def record_brief(
    session: Session,
    brief_date: str,
    payload: dict[str, Any],
    *,
    posted: bool,
    reason: str,
    watermark: str | None = None,
) -> None:
    existing = session.get(FiBriefLog, brief_date)
    if existing and existing.posted:
        return
    stored = dict(payload)
    if watermark:
        stored["watermark"] = watermark
    session.merge(
        FiBriefLog(
            brief_date=brief_date,
            posted=posted,
            reason=reason,
            payload_json=stored,
            event_ids_json=payload.get("event_ids") or [],
            created_at=utcnow(),
        )
    )
    session.commit()


def set_brief_baseline(
    session: Session,
    *,
    now: datetime | None = None,
    brief_date: str | None = None,
) -> dict[str, Any]:
    """Record the current instant as the brief watermark without sending Discord."""
    current = _as_utc(now) or utcnow()
    as_of = brief_date or current.date().isoformat()
    screen_date = _latest_screen_date(session, as_of)
    payload: dict[str, Any] = {
        "posted": True,
        "sent": False,
        "baseline": True,
        "watermark": current.isoformat(),
        "screen_date": screen_date,
        "would_post": False,
        "event_ids": [],
    }
    session.merge(
        FiBriefLog(
            brief_date=BASELINE_BRIEF_DATE,
            posted=True,
            reason="baseline",
            payload_json=payload,
            event_ids_json=[],
            created_at=current,
        )
    )
    session.commit()
    return payload


def send_brief_embed(
    embed: dict[str, Any],
    *,
    skill_dir=None,
    sender: Callable[..., bool] | None = None,
) -> bool:
    from pathlib import Path

    from notifier import send_embed_alert

    post = sender or send_embed_alert
    env_path = Path(skill_dir) / ".env" if skill_dir else None
    try:
        return bool(post(embed, env_path=env_path) if env_path is not None else post(embed))
    except TypeError:
        return bool(post(embed))
