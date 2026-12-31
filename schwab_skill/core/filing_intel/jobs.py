"""Filing Intelligence job entry points shared by CLI, API, and scheduler."""

from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session

from config import (
    get_filing_intel_allow_price_fetch,
    get_filing_intel_brief_time_ct,
    get_filing_intel_discord_enabled,
    get_filing_intel_enabled,
    get_filing_intel_llm_enabled,
    get_filing_intel_llm_max_calls,
    get_filing_intel_llm_nightly_usd,
    get_filing_intel_nightly_time_ct,
    get_sec_user_agent,
)
from webapp.models import FiBriefLog, FiRun

from .brief import preview_brief, record_brief, send_brief_embed, set_brief_baseline
from .changes import (
    _PERMANENT_RETRY_REASONS,
    _TRANSIENT_RETRY_REASONS,
    RETRY_LIMIT,
    canonicalize_clock,
    process_changes,
    retry_summaries,
    summary_event_counts,
)
from .floor_screen import regime_from_iwm
from .llm import persistent_budget_state
from .pipeline import run_live_ingest, run_screen, seed_from_fixtures, watchlist_tickers
from .prices import load_daily_bars
from .settings import CHICAGO, Clock, in_blackout, parse_hhmm
from .store import make_session, seed_watchlist, utcnow

LOG = logging.getLogger(__name__)

NIGHTLY_SLOT = "filing_intel_nightly"
BRIEF_SLOT = "filing_intel_brief"
BRIEF_WINDOW_MINUTES = 45
# Read from os.environ only, by core.llm_endpoint.resolve_llm_endpoint.
LLM_ENV_KEYS = (
    "LLM_MODEL_NAME",
    "LLM_BASE_URL",
    "XAI_API_KEY",
    "MIROFISH_API_KEY",
    "OPENAI_API_KEY",
    "OPENAI_KEY",
)


@contextmanager
def _llm_env(skill_dir: Path) -> Iterator[None]:
    """Expose only the LLM routing keys from ``.env``, for the length of one job.

    The scheduler lives for days. Promoting all of ``.env`` into ``os.environ``
    would freeze every setting at its first value, because process env wins:
    turning FILING_INTEL_ENABLED off in the file would then do nothing.
    A nonempty process value still wins, as in the dashboard.
    """
    from config import _load_env

    file_env = _load_env(skill_dir)
    added: dict[str, str | None] = {}
    for key in LLM_ENV_KEYS:
        value = str(file_env.get(key) or "").strip()
        if value and not (os.environ.get(key) or "").strip():
            added[key] = os.environ.get(key)
            os.environ[key] = value
    try:
        yield
    finally:
        for key, previous in added.items():
            if previous is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = previous


def _session_for(skill_dir: Path, db_url: str | None = None) -> Session:
    if db_url:
        return make_session(db_url)
    from webapp.db import DATABASE_URL

    return make_session(DATABASE_URL)


@contextmanager
def _read_only_session(db_url: str | None = None) -> Iterator[Session]:
    """Open an existing database without creating tables, seeding, or writing."""
    if db_url is None:
        from webapp.db import DATABASE_URL

        db_url = DATABASE_URL
    url = make_url(db_url)
    if url.get_backend_name() == "sqlite":
        path = Path(url.database or "")
        if not path.is_file():
            raise FileNotFoundError("Filing Intelligence database does not exist")
        url = URL.create("sqlite", database=f"file:{path.resolve().as_posix()}", query={"mode": "ro", "uri": "true"})
    elif url.get_backend_name() != "postgresql":
        raise ValueError("Unsupported database for read-only Filing Intelligence diagnostics")
    engine = create_engine(url, future=True)
    try:
        with Session(engine) as session:
            if url.get_backend_name() == "postgresql":
                session.execute(text("SET TRANSACTION READ ONLY"))
            yield session
    finally:
        engine.dispose()


def summary_recovery_status(session: Session) -> dict[str, Any]:
    counts = summary_event_counts(session)
    last_retry = None
    rows = (
        session.query(FiRun)
        .filter(FiRun.job.in_(["nightly", "retry-summaries"]))
        .order_by(FiRun.id.desc())
        .limit(40)
        .all()
    )
    for row in rows:
        retry = (row.details_json or {}).get("summary_retry")
        if isinstance(retry, dict):
            last_retry = {
                "job": row.job,
                "finished_at": row.finished_at.isoformat() if row.finished_at else None,
                **retry,
            }
            break
    return {**counts, "last_retry": last_retry}


def llm_budget_status(session: Session, skill_dir: Path, *, now: datetime | None = None) -> dict[str, Any]:
    return {
        **persistent_budget_state(session, now=now),
        "max_usd": min(1.0, get_filing_intel_llm_nightly_usd(skill_dir)),
        "max_calls": min(400, get_filing_intel_llm_max_calls(skill_dir)),
    }


def doctor_status(*, skill_dir: Path, db_url: str | None = None) -> dict[str, Any]:
    """No model calls, data fetches, seed writes, migrations, or secret values."""
    from sqlalchemy import inspect

    from core.llm_endpoint import resolve_llm_endpoint

    endpoint = resolve_llm_endpoint()
    result: dict[str, Any] = {
        "status": "ok",
        "llm_available": bool(endpoint.api_key and get_filing_intel_llm_enabled(skill_dir)),
        "llm_provider": endpoint.provider,
        "enabled": get_filing_intel_enabled(skill_dir),
        "llm_enabled": get_filing_intel_llm_enabled(skill_dir),
        "discord_enabled": get_filing_intel_discord_enabled(skill_dir),
        "allow_price_fetch": get_filing_intel_allow_price_fetch(skill_dir),
        "edgar_user_agent_configured": bool(get_sec_user_agent(skill_dir)),
        "model_calls_made": 0,
        "writes": False,
    }
    try:
        with _read_only_session(db_url) as session:
            tables = inspect(session.connection()).get_table_names()
            result["migration"] = (
                session.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
                if "alembic_version" in tables
                else []
            )
            result["summary_recovery"] = summary_recovery_status(session)
            result["llm_budget"] = llm_budget_status(session, skill_dir)
            times = last_run_times(session)
            # Historic run reasons may contain raw provider exception text.
            result["last_runs"] = {
                job: {key: value for key, value in run.items() if key != "reason"}
                for job, run in times["last_runs"].items()
            }
            result["last_brief_posted"] = times["last_brief_posted"]
    except Exception as exc:
        # DB exceptions may interpolate a connection URI or credentials.
        result.update(status="failed", reason=f"database_read_failed:{type(exc).__name__}")
    return result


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


def _as_of_status(result: dict[str, Any]) -> str:
    """A job that did nothing because its cutoff was malformed did not succeed."""
    return "failed" if result.get("as_of_valid") is False else "ok"


_RETRY_SUM_KEYS = (
    "retry_attempted",
    "retry_upgraded",
    "retry_failed",
    "retry_deferred",
    "retry_busy",
    "llm_calls",
    "llm_cache_hits",
)
_RETRY_SNAPSHOT_KEYS = (
    "retry_candidates",
    "retry_exhausted",
    "retry_unmatched",
    "retry_stopped",
    "fallback_count",
    "ai_event_count",
)


def _merge_retry_pass(base: dict[str, Any], follow: dict[str, Any]) -> None:
    """Add attempt counters from a later drain pass without recounting leftover snapshots."""
    for key in _RETRY_SUM_KEYS:
        base[key] = int(base.get(key) or 0) + int(follow.get(key) or 0)
    base["llm_cost_usd"] = float(base.get("llm_cost_usd") or 0.0) + float(follow.get("llm_cost_usd") or 0.0)
    for key in _RETRY_SNAPSHOT_KEYS:
        if key in follow:
            base[key] = follow.get(key)
    reasons = dict(base.get("retry_fail_reasons") or {})
    for reason, count in (follow.get("retry_fail_reasons") or {}).items():
        reasons[reason] = int(reasons.get(reason) or 0) + int(count or 0)
    base["retry_fail_reasons"] = reasons
    base["retry_fail_class"] = {
        "transient": sum(count for reason, count in reasons.items() if reason in _TRANSIENT_RETRY_REASONS),
        "permanent": sum(count for reason, count in reasons.items() if reason in _PERMANENT_RETRY_REASONS),
    }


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
    as_of = as_of or clock.chicago().date().isoformat()
    as_of_clock = canonicalize_clock(as_of)
    if not as_of_clock["ok"]:
        return {
            "status": "failed",
            "job": job,
            "reason": "malformed_as_of",
            "as_of_valid": False,
            "as_of": as_of,
        }
    if dry_run and job == "retry-summaries":
        try:
            with _read_only_session(db_url) as session:
                retry = retry_summaries(session, skill_dir=skill_dir, dry_run=True, as_of=as_of)
                return {"status": _as_of_status(retry), "job": job, "dry_run": True, "writes": False, **retry}
        except Exception as exc:
            return {"status": "failed", "job": job, "reason": f"database_read_failed:{type(exc).__name__}"}
    session = _session_for(skill_dir, db_url)
    if job != "retry-summaries":
        seed_watchlist(session)
    chosen = [t.upper() for t in (tickers or watchlist_tickers(session))]
    if dry_run:
        preview: dict[str, Any] = {
            "status": "ok",
            "job": job,
            "dry_run": True,
            "as_of": as_of,
            "writes": False,
            "tickers": chosen,
        }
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
        if job == "retry-summaries":
            retry = retry_summaries(session, skill_dir=skill_dir, use_llm=use_llm, as_of=as_of)
            payload = {"status": _as_of_status(retry), "job": job, "dry_run": False, **retry}
            _log_run(
                session,
                job=job,
                started_at=started,
                status=str(payload["status"]),
                reason=retry.get("reason"),
                llm_calls=int(retry.get("llm_calls") or 0),
                llm_cost_usd=float(retry.get("llm_cost_usd") or 0.0),
                details={"summary_retry": retry},
            )
            session.close()
            return payload
        if job == "changes":
            changes = process_changes(
                session, skill_dir=skill_dir, tickers=chosen, as_of=as_of, use_llm=use_llm, full=full
            )
            payload = {"status": _as_of_status(changes), "job": job, "dry_run": False, **changes}
            _log_run(
                session,
                job=job,
                started_at=started,
                status=str(payload["status"]),
                reason=changes.get("reason"),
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
            retry = retry_summaries(session, skill_dir=skill_dir, use_llm=use_llm, as_of=as_of, before=started)
            # Drain remaining older fallbacks while the shared nightly cap still
            # has room. retry_summaries already stops on cap, outage, or the
            # 100-candidate batch limit; a second pass covers leftovers after a
            # full batch that did not exhaust the dollar/call budget.
            drain_passes = 1
            last_attempted = int(retry.get("retry_attempted") or 0)
            while (
                drain_passes < 4
                and retry.get("retry_stopped") is None
                and last_attempted >= RETRY_LIMIT
                and int(retry.get("fallback_count") or 0) > 0
                and retry.get("as_of_valid") is not False
            ):
                follow = retry_summaries(session, skill_dir=skill_dir, use_llm=use_llm, as_of=as_of, before=started)
                drain_passes += 1
                last_attempted = int(follow.get("retry_attempted") or 0)
                _merge_retry_pass(retry, follow)
                if last_attempted == 0:
                    break
            retry["drain_passes"] = drain_passes
            calls = int(changes.get("llm_calls") or 0) + int(retry.get("llm_calls") or 0)
            cost = float(changes.get("llm_cost_usd") or 0.0) + float(retry.get("llm_cost_usd") or 0.0)
            LOG.info(
                "Filing Intelligence nightly fallback_count=%s retry_attempted=%s retry_upgraded=%s retry_failed=%s retry_exhausted=%s fail_reasons=%s",
                retry.get("fallback_count"),
                retry.get("retry_attempted"),
                retry.get("retry_upgraded"),
                retry.get("retry_failed"),
                retry.get("retry_exhausted"),
                retry.get("retry_fail_reasons"),
            )
            rows = run_screen(session, fixture_dir=None, skill_dir=skill_dir, as_of=as_of, tickers=chosen)
            no_bars = [row["screen"]["ticker"] for row in rows if (row.get("chart") or {}).get("reason") == "no_bars"]
            nightly_status = (
                "failed" if changes.get("as_of_valid") is False or retry.get("as_of_valid") is False else "ok"
            )
            payload = {
                "status": nightly_status,
                "job": job,
                "dry_run": False,
                "ingest": ingest,
                "changes": changes,
                "summary_retry": retry,
                "fallback_count": retry.get("fallback_count"),
                "rows": len(rows),
                "no_bars": no_bars,
                "llm_calls": calls,
                "llm_cost_usd": cost,
            }
            if nightly_status == "failed":
                payload["reason"] = "malformed_as_of"
                payload["as_of_valid"] = False
            _log_run(
                session,
                job="nightly",
                started_at=started,
                status=nightly_status,
                requests=int(ingest.get("requests") or 0),
                filings_new=int(ingest.get("filings_new") or 0),
                llm_calls=calls,
                llm_cost_usd=cost,
                details={
                    "rows": len(rows),
                    "no_bars": no_bars,
                    "filings_new": ingest.get("filings_new"),
                    "changes": changes,
                    "summary_retry": retry,
                    "fallback_count": retry.get("fallback_count"),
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
            with _llm_env(skill_dir):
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
