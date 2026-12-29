"""Filing Intelligence job entry points shared by CLI, API, and scheduler."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from config import get_filing_intel_discord_enabled, get_filing_intel_enabled, get_sec_user_agent

from .brief import preview_brief, record_brief
from .floor_screen import regime_from_iwm
from .pipeline import EVAL_TICKERS, run_screen, seed_from_fixtures
from .prices import load_daily_bars
from .settings import CHICAGO, Clock, in_blackout
from .store import make_session, seed_watchlist

LOG = logging.getLogger(__name__)


def _session_for(skill_dir: Path, db_url: str | None = None) -> Session:
    if db_url:
        return make_session(db_url)
    from webapp.db import DATABASE_URL

    return make_session(DATABASE_URL)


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
) -> dict[str, Any]:
    clock = clock or Clock()
    now_ct = clock.chicago()
    if in_blackout(now_ct) and not force:
        return {"status": "skipped", "reason": "blocked_window", "job": job}
    if job != "brief" and not get_filing_intel_enabled(skill_dir) and not dry_run and fixture_dir is None:
        return {"status": "skipped", "reason": "filing_intel_disabled", "job": job}
    if not get_sec_user_agent(skill_dir) and fixture_dir is None and job in {"ingest", "universe", "backfill"}:
        return {"status": "skipped", "reason": "edgar_user_agent_missing", "job": job, "requests": 0}
    session = _session_for(skill_dir, db_url)
    seed_watchlist(session)
    as_of = as_of or clock.chicago().date().isoformat()
    if dry_run:
        preview = {"status": "ok", "job": job, "dry_run": True, "as_of": as_of, "writes": False}
        if job == "brief":
            iwm = load_daily_bars("IWM", skill_dir=skill_dir, as_of=as_of, fixture_dir=fixture_dir)
            preview["brief"] = preview_brief(session, as_of, regime_from_iwm(iwm))
        session.close()
        return preview
    if fixture_dir is not None:
        result = seed_from_fixtures(session, fixture_dir, skill_dir=skill_dir, as_of=as_of)
        session.close()
        return {"status": "ok", "job": job, "dry_run": False, **result}
    if job == "screen":
        rows = run_screen(session, fixture_dir=None, skill_dir=skill_dir, as_of=as_of, tickers=EVAL_TICKERS)
        session.close()
        return {"status": "ok", "job": job, "rows": len(rows)}
    if job == "brief":
        if not get_filing_intel_enabled(skill_dir) or not get_filing_intel_discord_enabled(skill_dir):
            session.close()
            return {"status": "skipped", "reason": "brief_disabled", "job": job}
        iwm = load_daily_bars("IWM", skill_dir=skill_dir, as_of=as_of, fixture_dir=fixture_dir)
        preview = preview_brief(session, as_of, regime_from_iwm(iwm))
        record_brief(
            session, as_of, preview, posted=False, reason="quiet" if not preview["would_post"] else "preview_only"
        )
        session.close()
        return {"status": "ok", "job": job, **preview}
    session.close()
    return {"status": "skipped", "reason": "job_not_run_live", "job": job}


def tick_filing_intel(skill_dir: Path, now_ct: datetime | None = None) -> dict[str, Any]:
    current = now_ct or datetime.now(CHICAGO)
    if not get_filing_intel_enabled(skill_dir):
        return {"skipped": True, "reason": "filing_intel_disabled"}
    if in_blackout(current):
        return {"skipped": True, "reason": "blocked_window"}
    return {"skipped": True, "reason": "scheduler_idle_until_slot"}
