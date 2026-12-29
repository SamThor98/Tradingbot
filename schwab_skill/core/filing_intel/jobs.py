"""Filing Intelligence job entry points shared by CLI, API, and scheduler."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from config import (
    get_filing_intel_brief_time_ct,
    get_filing_intel_discord_enabled,
    get_filing_intel_enabled,
    get_filing_intel_nightly_time_ct,
    get_sec_user_agent,
)
from webapp.models import FiBriefLog, FiRun

from .brief import preview_brief, record_brief, send_brief_embed, set_brief_baseline
from .changes import process_changes
from .floor_screen import regime_from_iwm
from .pipeline import run_live_ingest, run_screen, seed_from_fixtures, watchlist_tickers
from .prices import load_daily_bars
from .settings import CHICAGO, Clock, in_blackout, parse_hhmm
from .store import make_session, seed_watchlist, utcnow

LOG = logging.getLogger(__name__)

NIGHTLY_SLOT = "filing_intel_nightly"
BRIEF_SLOT = "filing_intel_brief"
BRIEF_WINDOW_MINUTES = 45


def _session_for(skill_dir: Path, db_url: str | None = None) -> Session:
    if db_url:
        return make_session(db_url)
    from webapp.db import DATABASE_URL

    return make_session(DATABASE_URL)


def _log_run(
    session: Session,
    *,
    job: str,
    started_at: datetime,
    status: str,
    reason: str | None = None,
    requests: int = 0,
    filings_new: int = 0,
    llm_calls: int = 0,
    llm_cost_usd: float = 0.0,
    details: dict[str, Any] | None = None,
) -> None:
    session.add(
        FiRun(
            job=job[:16],
            started_at=started_at,
            finished_at=utcnow(),
            status=status[:16],
            reason=(reason or "")[:120] or None,
            requests=requests,
            filings_new=filings_new,
            llm_calls=int(llm_calls or 0),
            llm_cost_usd=float(llm_cost_usd or 0.0),
            details_json=details or {},
        )
    )
    session.commit()


def next_weekday_slot(now_ct: datetime, hhmm: str) -> datetime:
    hour, minute = parse_hhmm(hhmm)
    candidate = now_ct.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if now_ct >= candidate or candidate.weekday() >= 5:
        candidate = candidate + timedelta(days=1)
    while candidate.weekday() >= 5:
        candidate = candidate + timedelta(days=1)
    return candidate.replace(hour=hour, minute=minute, second=0, microsecond=0)


def schedule_status(skill_dir: Path, now_ct: datetime | None = None) -> dict[str, Any]:
    current = now_ct or datetime.now(CHICAGO)
    if current.tzinfo is None:
        current = current.replace(tzinfo=CHICAGO)
    current = current.astimezone(CHICAGO)
    nightly = get_filing_intel_nightly_time_ct(skill_dir)
    brief = get_filing_intel_brief_time_ct(skill_dir)
    return {
        "nightly_time_ct": nightly,
        "brief_time_ct": brief,
        "next_nightly_ct": next_weekday_slot(current, nightly).isoformat(),
        "next_brief_ct": next_weekday_slot(current, brief).isoformat(),
    }


def last_run_times(session: Session) -> dict[str, Any]:
    rows = session.query(FiRun).order_by(FiRun.id.desc()).limit(40).all()
    last: dict[str, Any] = {}
    for row in rows:
        if row.job not in last:
            last[row.job] = {
                "started_at": row.started_at.isoformat() if row.started_at else None,
                "finished_at": row.finished_at.isoformat() if row.finished_at else None,
                "status": row.status,
                "reason": row.reason,
            }
    posted = (
        session.query(FiBriefLog).filter(FiBriefLog.posted.is_(True)).order_by(FiBriefLog.created_at.desc()).first()
    )
    last_brief = None
    if posted is not None:
        last_brief = {
            "brief_date": posted.brief_date,
            "posted": True,
            "reason": posted.reason,
            "created_at": posted.created_at.isoformat() if posted.created_at else None,
        }
    return {"last_runs": last, "last_brief_posted": last_brief}


def run_nightly(
    *,
    skill_dir: Path,
    dry_run: bool = False,
    as_of: str | None = None,
    db_url: str | None = None,
    fixture_dir: Path | None = None,
    clock: Clock | None = None,
    force: bool = False,
    tickers: list[str] | None = None,
    use_llm: bool = True,
    fetch_docs: bool = True,
    full: bool = False,
) -> dict[str, Any]:
    return run_job(
        "nightly",
        skill_dir=skill_dir,
        dry_run=dry_run,
        as_of=as_of,
        db_url=db_url,
        fixture_dir=fixture_dir,
        clock=clock,
        force=force,
        tickers=tickers,
        use_llm=use_llm,
        fetch_docs=fetch_docs,
        full=full,
    )


def set_baseline(
    *,
    skill_dir: Path,
    db_url: str | None = None,
    clock: Clock | None = None,
    as_of: str | None = None,
) -> dict[str, Any]:
    clock = clock or Clock()
    session = _session_for(skill_dir, db_url)
    seed_watchlist(session)
    payload = set_brief_baseline(session, now=clock.now(), brief_date=as_of or clock.chicago().date().isoformat())
    session.close()
    return {"status": "ok", "job": "brief", "baseline": True, "sent": False, **payload}


def run_brief(
    *,
    skill_dir: Path,
    dry_run: bool = False,
    send: bool = False,
    as_of: str | None = None,
    db_url: str | None = None,
    fixture_dir: Path | None = None,
    clock: Clock | None = None,
    force: bool = False,
    sender=None,
) -> dict[str, Any]:
    return run_job(
        "brief",
        skill_dir=skill_dir,
        dry_run=dry_run,
        as_of=as_of,
        db_url=db_url,
        fixture_dir=fixture_dir,
        clock=clock,
        force=force,
        send=send,
        sender=sender,
    )


def run_job(
    job: str,
    *,
    skill_dir: Path,
    dry_run: bool = True,
    as_of: str | None = None,
    db_url: str | None = None,
    fixture_dir: Path | None = None,
    clock: Clock | None = None,
    force: bool = False,
    tickers: list[str] | None = None,
    days: int | None = None,
    use_llm: bool = True,
    fetch_docs: bool = True,
    send: bool = False,
    sender=None,
    full: bool = False,
) -> dict[str, Any]:
    clock = clock or Clock()
    now_ct = clock.chicago()
    started = utcnow()
    if in_blackout(now_ct) and not force:
        return {"status": "skipped", "reason": "blocked_window", "job": job}
    live = not dry_run
    if job != "brief" and not get_filing_intel_enabled(skill_dir) and live and fixture_dir is None:
        return {"status": "skipped", "reason": "filing_intel_disabled", "job": job}
    if (
        not get_sec_user_agent(skill_dir)
        and fixture_dir is None
        and job in {"ingest", "universe", "backfill", "nightly"}
    ):
        if live:
            return {"status": "skipped", "reason": "edgar_user_agent_missing", "job": job, "requests": 0}
    session = _session_for(skill_dir, db_url)
    seed_watchlist(session)
    as_of = as_of or clock.chicago().date().isoformat()
    chosen = [t.upper() for t in (tickers or watchlist_tickers(session))]
    if dry_run:
        preview = {"status": "ok", "job": job, "dry_run": True, "as_of": as_of, "writes": False, "tickers": chosen}
        if job == "brief":
            iwm = load_daily_bars("IWM", skill_dir=skill_dir, as_of=as_of, fixture_dir=fixture_dir)
            preview["brief"] = preview_brief(session, as_of, regime_from_iwm(iwm), now=clock.now())
        session.close()
        return preview
    try:
        if fixture_dir is not None and job in {"ingest", "backfill", "nightly", "screen", "changes"}:
            result = seed_from_fixtures(session, fixture_dir, skill_dir=skill_dir, as_of=as_of, tickers=tickers)
            payload = {"status": "ok", "job": job, "dry_run": False, **result}
            _log_run(
                session, job=job if job != "nightly" else "nightly", started_at=started, status="ok", details=payload
            )
            session.close()
            return payload
        if job in {"ingest", "backfill"}:
            ingest = run_live_ingest(
                session,
                skill_dir=skill_dir,
                tickers=chosen,
                fetch_docs=fetch_docs,
                backfill_days=days,
            )
            payload = {"status": ingest.get("status") or "ok", "job": job, "dry_run": False, **ingest}
            _log_run(
                session,
                job=job,
                started_at=started,
                status=str(payload["status"]),
                reason=ingest.get("reason"),
                requests=int(ingest.get("requests") or 0),
                filings_new=int(ingest.get("filings_new") or 0),
                details=payload,
            )
            session.close()
            return payload
        if job == "changes":
            changes = process_changes(
                session, skill_dir=skill_dir, tickers=chosen, as_of=as_of, use_llm=use_llm, full=full
            )
            payload = {"status": "ok", "job": job, "dry_run": False, **changes}
            _log_run(
                session,
                job=job,
                started_at=started,
                status="ok",
                llm_calls=int(changes.get("llm_calls") or 0),
                llm_cost_usd=float(changes.get("llm_cost_usd") or 0.0),
                details=payload,
            )
            session.close()
            return payload
        if job == "screen":
            rows = run_screen(session, fixture_dir=None, skill_dir=skill_dir, as_of=as_of, tickers=chosen)
            no_bars = [row["screen"]["ticker"] for row in rows if (row.get("chart") or {}).get("reason") == "no_bars"]
            payload = {"status": "ok", "job": job, "dry_run": False, "rows": len(rows), "no_bars": no_bars}
            _log_run(session, job=job, started_at=started, status="ok", details=payload)
            session.close()
            return payload
        if job == "nightly":
            ingest = run_live_ingest(
                session,
                skill_dir=skill_dir,
                tickers=chosen,
                fetch_docs=fetch_docs,
                backfill_days=days,
            )
            if ingest.get("status") == "skipped":
                payload = {"status": "skipped", "job": job, "dry_run": False, **ingest}
                _log_run(
                    session,
                    job="nightly",
                    started_at=started,
                    status="skipped",
                    reason=str(ingest.get("reason") or ""),
                    details=payload,
                )
                session.close()
                return payload
            changes = process_changes(
                session, skill_dir=skill_dir, tickers=chosen, as_of=as_of, use_llm=use_llm, full=full
            )
            rows = run_screen(session, fixture_dir=None, skill_dir=skill_dir, as_of=as_of, tickers=chosen)
            no_bars = [row["screen"]["ticker"] for row in rows if (row.get("chart") or {}).get("reason") == "no_bars"]
            payload = {
                "status": "ok",
                "job": job,
                "dry_run": False,
                "ingest": ingest,
                "changes": changes,
                "rows": len(rows),
                "no_bars": no_bars,
                "llm_calls": int(changes.get("llm_calls") or 0),
                "llm_cost_usd": float(changes.get("llm_cost_usd") or 0.0),
            }
            _log_run(
                session,
                job="nightly",
                started_at=started,
                status="ok",
                requests=int(ingest.get("requests") or 0),
                filings_new=int(ingest.get("filings_new") or 0),
                llm_calls=int(changes.get("llm_calls") or 0),
                llm_cost_usd=float(changes.get("llm_cost_usd") or 0.0),
                details={
                    "rows": len(rows),
                    "no_bars": no_bars,
                    "filings_new": ingest.get("filings_new"),
                    "changes": changes,
                },
            )
            session.close()
            return payload
        if job == "brief":
            if not get_filing_intel_enabled(skill_dir) and fixture_dir is None:
                session.close()
                return {"status": "skipped", "reason": "filing_intel_disabled", "job": job}
            iwm = load_daily_bars("IWM", skill_dir=skill_dir, as_of=as_of, fixture_dir=fixture_dir)
            preview = preview_brief(session, as_of, regime_from_iwm(iwm), now=clock.now())
            posted = False
            reason = "quiet"
            if preview["would_post"]:
                want_send = send or get_filing_intel_discord_enabled(skill_dir)
                if want_send and preview.get("embed"):
                    posted = send_brief_embed(preview["embed"], skill_dir=skill_dir, sender=sender)
                    reason = "posted" if posted else "discord_failed"
                else:
                    reason = "discord_disabled"
            watermark = clock.now().isoformat() if posted or not preview["would_post"] else preview.get("watermark")
            if posted:
                watermark = clock.now().isoformat()
            record_brief(
                session,
                as_of,
                preview,
                posted=posted,
                reason=reason,
                watermark=watermark if posted else None,
            )
            payload = {"status": "ok", "job": job, "dry_run": False, **preview, "posted": posted, "reason": reason}
            _log_run(session, job="brief", started_at=started, status="ok", reason=reason, details={"posted": posted})
            session.close()
            return payload
        session.close()
        return {"status": "skipped", "reason": "unknown_job", "job": job}
    except Exception as exc:
        LOG.warning("Filing Intelligence job %s failed: %s", job, exc)
        try:
            _log_run(session, job=job, started_at=started, status="failed", reason=str(exc)[:120])
        except Exception:
            pass
        session.close()
        return {"status": "failed", "reason": str(exc), "job": job}


def _minutes(hhmm: str) -> int:
    hour, minute = parse_hhmm(hhmm)
    return hour * 60 + minute


def nightly_due(now_ct: datetime, nightly_hhmm: str) -> bool:
    return (now_ct.hour * 60 + now_ct.minute) >= _minutes(nightly_hhmm)


def brief_due(now_ct: datetime, brief_hhmm: str, nightly_hhmm: str | None = None) -> bool:
    minutes = now_ct.hour * 60 + now_ct.minute
    start = _minutes(brief_hhmm)
    end = start + BRIEF_WINDOW_MINUTES
    if nightly_hhmm:
        end = min(end, _minutes(nightly_hhmm))
    return start <= minutes <= end


def brief_missed(now_ct: datetime, brief_hhmm: str) -> bool:
    minutes = now_ct.hour * 60 + now_ct.minute
    return minutes > _minutes(brief_hhmm) + BRIEF_WINDOW_MINUTES


def tick_filing_intel(
    skill_dir: Path,
    now_ct: datetime | None = None,
    *,
    db_url: str | None = None,
    sender=None,
) -> dict[str, Any]:
    current = now_ct or datetime.now(CHICAGO)
    if current.tzinfo is None:
        current = current.replace(tzinfo=CHICAGO)
    current = current.astimezone(CHICAGO)
    if not get_filing_intel_enabled(skill_dir):
        return {"skipped": True, "reason": "filing_intel_disabled"}
    if in_blackout(current):
        return {"skipped": True, "reason": "blocked_window"}
    if current.weekday() >= 5:
        return {"skipped": True, "reason": "weekend"}
    from core.ops_automation import claim_slot

    day: date = current.date()
    nightly_time = get_filing_intel_nightly_time_ct(skill_dir)
    brief_time = get_filing_intel_brief_time_ct(skill_dir)
    ran: dict[str, Any] = {}
    clock = Clock(now_fn=lambda: current)
    if nightly_due(current, nightly_time):
        if not claim_slot(skill_dir, NIGHTLY_SLOT, day):
            ran["nightly"] = {"skipped": True, "reason": "slot_claimed"}
        else:
            ran["nightly"] = run_nightly(
                skill_dir=skill_dir,
                dry_run=False,
                db_url=db_url,
                clock=clock,
            )
    if brief_due(current, brief_time, nightly_time):
        if not claim_slot(skill_dir, BRIEF_SLOT, day):
            ran["brief"] = {"skipped": True, "reason": "slot_claimed"}
        else:
            ran["brief"] = run_brief(
                skill_dir=skill_dir,
                dry_run=False,
                send=get_filing_intel_discord_enabled(skill_dir),
                db_url=db_url,
                clock=clock,
                sender=sender,
            )
    elif brief_missed(current, brief_time):
        if claim_slot(skill_dir, BRIEF_SLOT, day):
            ran["brief"] = {"skipped": True, "reason": "brief_missed", "posted": False}
        elif not ran:
            ran["brief"] = {"skipped": True, "reason": "slot_claimed"}
    if not ran:
        return {"skipped": True, "reason": "scheduler_idle_until_slot"}
    return {"skipped": False, "jobs": ran}
