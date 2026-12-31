"""Read-only Filing Intelligence API. Research only; no orders."""

from __future__ import annotations

import logging
import re
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from config import get_filing_intel_discord_enabled, get_filing_intel_enabled
from core.catalyst_tiers import enrich_filing_intel_event
from core.filing_intel.changes import available_as_of, canonicalize_clock, visible_events
from core.filing_intel.floor_screen import regime_from_iwm
from core.filing_intel.jobs import last_run_times, llm_budget_status, run_job, schedule_status, summary_recovery_status
from core.filing_intel.prices import load_daily_bars
from core.filing_intel.qa import ask
from core.filing_intel.settings import Clock, in_blackout, skill_root
from core.filing_intel.store import model_to_dict, seed_watchlist
from core.point_in_time import market_today
from webapp.models import FiCompany, FiEvent, FiFiling, FiFloorScreen, FiFundamentals, FiRun, FiWatchlist

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)
router = APIRouter(tags=["filing-intel"], dependencies=[Depends(_require_api_key_if_set)])
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(message: str) -> ApiResponse:
    return ApiResponse(ok=False, error=message)


def _filings_by_accession(db: Session, accessions: list[str]) -> dict[str, FiFiling]:
    unique = [item for item in dict.fromkeys(accessions) if item]
    if not unique:
        return {}
    rows = db.scalars(select(FiFiling).where(FiFiling.accession.in_(unique))).all()
    return {row.accession: row for row in rows}


def _enrich_event_payload(payload: dict[str, Any], filing: FiFiling | None) -> dict[str, Any]:
    form_type = filing.form if filing is not None else None
    items = filing.items if filing is not None else None
    return enrich_filing_intel_event(payload, form_type=form_type, items=items)


def _db() -> Session:
    from webapp.db import SessionLocal

    return SessionLocal()


class AskBody(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    tickers: list[str] | None = None


class RunBody(BaseModel):
    job: str
    dry_run: bool = False
    send: bool = False
    tickers: list[str] | None = None
    full: bool = False


class WatchBody(BaseModel):
    role: str
    note: str | None = None


@router.get("/api/filing-intel/status", response_model=ApiResponse)
def filing_intel_status() -> ApiResponse:
    db = _db()
    try:
        runs = db.scalars(select(FiRun).order_by(FiRun.id.desc()).limit(8)).all()
        iwm = load_daily_bars("IWM", skill_dir=skill_root(), as_of=market_today())
        regime = regime_from_iwm(iwm)
        from core.llm_endpoint import resolve_llm_endpoint

        endpoint = resolve_llm_endpoint()
        root = skill_root()
        times = last_run_times(db)
        schedule = schedule_status(root, Clock().chicago())
        recovery = summary_recovery_status(db)
        return _ok(
            {
                "enabled": get_filing_intel_enabled(root),
                "discord_enabled": get_filing_intel_discord_enabled(root),
                "last_runs": [model_to_dict(row) for row in runs],
                "last_run_times": times["last_runs"],
                "last_brief_posted": times["last_brief_posted"],
                "next_nightly_ct": schedule["next_nightly_ct"],
                "next_brief_ct": schedule["next_brief_ct"],
                "nightly_time_ct": schedule["nightly_time_ct"],
                "brief_time_ct": schedule["brief_time_ct"],
                "regime": regime,
                "llm_available": bool(endpoint.api_key),
                "llm_budget": llm_budget_status(db, root),
                "summary_recovery": recovery,
                "counts": {
                    "companies": db.query(FiCompany).count(),
                    "universe": db.query(FiCompany).filter(FiCompany.in_universe.is_(True)).count(),
                    "filings": db.query(FiFiling).count(),
                    "events": db.query(FiEvent).count(),
                    "fallback_events": recovery["fallback_count"],
                    "ai_summary_events": recovery["ai_event_count"],
                },
            }
        )
    except Exception as exc:
        LOG.warning("filing_intel status failed: %s", exc)
        return _err("filing_intel: status failed")
    finally:
        db.close()


@router.get("/api/filing-intel/floor-screen", response_model=ApiResponse)
def filing_intel_floor_screen(
    date: str | None = None,
    tier: str | None = None,
    role: str | None = None,
    include_fail: bool = False,
    limit: int = Query(default=200, ge=1, le=500),
) -> ApiResponse:
    if date and not DATE_RE.match(date):
        return _err("filing_intel: invalid date")
    if tier and tier not in {"ready", "base_watch", "fail", "insufficient_data"}:
        return _err("filing_intel: invalid tier")
    today = market_today()
    db = _db()
    try:
        screen_date = date or db.scalar(
            select(func.max(FiFloorScreen.screen_date)).where(FiFloorScreen.screen_date <= today)
        )
        query = select(FiFloorScreen).where(FiFloorScreen.screen_date <= today)
        if screen_date:
            query = query.where(FiFloorScreen.screen_date == screen_date)
        rows = db.scalars(query.order_by(FiFloorScreen.ticker).limit(limit)).all()
        roles = {row.ticker: row.role for row in db.scalars(select(FiWatchlist)).all()}
        out = []
        for row in rows:
            if tier and row.tier != tier:
                continue
            if not include_fail and row.tier == "fail":
                continue
            if role and roles.get(row.ticker) != role:
                continue
            payload = model_to_dict(row)
            payload["role"] = roles.get(row.ticker, "none")
            fund = db.get(FiFundamentals, {"ticker": row.ticker, "as_of": row.screen_date})
            concepts = (fund.concepts_used_json or {}) if fund is not None else {}
            payload["ttm_fcf"] = fund.ttm_fcf if fund is not None else concepts.get("ttm_fcf")
            payload["through_cycle_fcf"] = concepts.get("through_cycle_fcf")
            payload["through_cycle_fcf_years"] = concepts.get("through_cycle_fcf_years")
            payload["cyclical"] = bool(concepts.get("cyclical"))
            fcf_rule = next((item for item in (row.rules_json or []) if item.get("rule") == "fcf_positive"), None)
            payload["fcf_rule_reason"] = (fcf_rule or {}).get("reason")
            out.append(payload)
        iwm = load_daily_bars("IWM", skill_dir=skill_root(), as_of=min(date, today) if date else today)
        return _ok({"screen_date": screen_date, "regime": regime_from_iwm(iwm), "rows": out})
    except Exception as exc:
        LOG.warning("filing_intel floor screen failed: %s", exc)
        return _err("filing_intel: floor screen failed")
    finally:
        db.close()


@router.get("/api/filing-intel/events", response_model=ApiResponse)
def filing_intel_events(
    ticker: str | None = None,
    role: str | None = None,
    min_severity: int = Query(default=1, ge=1, le=5),
    source: str | None = None,
    since: str | None = None,
    limit: int = Query(default=100, ge=1, le=300),
) -> ApiResponse:
    if ticker and not TICKER_RE.match(ticker.upper()):
        return _err("filing_intel: invalid ticker")
    db = _db()
    try:
        rows = visible_events(db, market_today(), limit=limit)
        roles = {row.ticker: row.role for row in db.scalars(select(FiWatchlist)).all()}
        events = []
        for row in rows:
            if ticker and row.ticker != ticker.upper():
                continue
            if role and roles.get(row.ticker) != role:
                continue
            if int(row.severity or 0) < min_severity:
                continue
            if source and row.source != source:
                continue
            if since and (row.event_date or "") < since:
                continue
            events.append(row)
        filings = _filings_by_accession(db, [row.accession for row in events])
        enriched = [_enrich_event_payload(model_to_dict(row), filings.get(row.accession)) for row in events]
        return _ok({"events": enriched})
    except Exception as exc:
        LOG.warning("filing_intel events failed: %s", exc)
        return _err("filing_intel: events failed")
    finally:
        db.close()


@router.get("/api/filing-intel/ticker/{ticker}", response_model=ApiResponse)
def filing_intel_ticker(ticker: str, days: int = Query(default=365, ge=1, le=2000)) -> ApiResponse:
    symbol = ticker.upper()
    if not TICKER_RE.match(symbol):
        return _err("filing_intel: invalid ticker")
    today = market_today()
    today_clock = canonicalize_clock(today)
    db = _db()
    try:
        company = db.scalar(select(FiCompany).where(FiCompany.ticker == symbol))
        if company is None:
            return _err("filing_intel: unknown ticker")
        fundamentals = db.scalar(
            select(FiFundamentals)
            .where(FiFundamentals.ticker == symbol, FiFundamentals.as_of <= today)
            .order_by(FiFundamentals.as_of.desc())
        )
        screen = db.scalar(
            select(FiFloorScreen)
            .where(FiFloorScreen.ticker == symbol, FiFloorScreen.screen_date <= today)
            .order_by(FiFloorScreen.screen_date.desc())
        )
        filings = db.scalars(
            select(FiFiling).where(FiFiling.ticker == symbol).order_by(FiFiling.filing_date.desc())
        ).all()
        filings = [filing for filing in filings if available_as_of(filing, today_clock)]
        events = visible_events(db, today, ticker=symbol)
        filings_by_acc = {filing.accession: filing for filing in filings}
        missing = [event.accession for event in events if event.accession not in filings_by_acc]
        filings_by_acc.update(_filings_by_accession(db, missing))
        by_acc: dict[str, list[dict[str, Any]]] = {}
        for event in events:
            payload = _enrich_event_payload(model_to_dict(event), filings_by_acc.get(event.accession))
            by_acc.setdefault(event.accession, []).append(payload)
        timeline = []
        for filing in filings:
            timeline.append(
                {
                    "accession": filing.accession,
                    "form": filing.form,
                    "filing_date": filing.filing_date,
                    "items": filing.items,
                    "url": filing.filing_url,
                    "events": by_acc.get(filing.accession, []),
                }
            )
        recent_events = [
            _enrich_event_payload(model_to_dict(event), filings_by_acc.get(event.accession)) for event in events[:3]
        ]
        plan_line = "1/2 position in starter zone, +1/4 on breakout or retest of the add level."
        return _ok(
            {
                "ticker": symbol,
                "company": model_to_dict(company),
                "fundamentals": model_to_dict(fundamentals) if fundamentals else None,
                "floor_screen": model_to_dict(screen) if screen else None,
                "trade_plan": {
                    "starter_low": screen.starter_low if screen else None,
                    "starter_high": screen.starter_high if screen else None,
                    "stop_price": screen.stop_price if screen else None,
                    "add_trigger": screen.add_trigger if screen else None,
                    "plan_line": plan_line,
                },
                "timeline": timeline,
                "filings_block": {
                    "events": recent_events,
                    "tier": screen.tier if screen else None,
                    "plan_line": plan_line,
                },
            }
        )
    except Exception as exc:
        LOG.warning("filing_intel ticker failed: %s", exc)
        return _err("filing_intel: ticker failed")
    finally:
        db.close()


@router.get("/api/filing-intel/watchlist", response_model=ApiResponse)
def filing_intel_watchlist() -> ApiResponse:
    db = _db()
    try:
        seed_watchlist(db)
        rows = db.scalars(select(FiWatchlist)).all()
        return _ok(
            {
                "bench": [model_to_dict(row) for row in rows if row.role == "bench"],
                "watch": [model_to_dict(row) for row in rows if row.role == "watch"],
            }
        )
    finally:
        db.close()


@router.put("/api/filing-intel/watchlist/{ticker}", response_model=ApiResponse)
def filing_intel_watchlist_put(ticker: str, body: WatchBody) -> ApiResponse:
    symbol = ticker.upper()
    if not TICKER_RE.match(symbol) or body.role not in {"bench", "watch", "none"}:
        return _err("filing_intel: invalid watchlist update")
    db = _db()
    try:
        row = db.get(FiWatchlist, symbol)
        if body.role == "none":
            if row is not None:
                db.delete(row)
        elif row is None:
            db.add(FiWatchlist(ticker=symbol, role=body.role, note=body.note))
        else:
            row.role = body.role
            row.note = body.note
        db.commit()
        return filing_intel_watchlist()
    finally:
        db.close()


@router.post("/api/filing-intel/ask", response_model=ApiResponse)
def filing_intel_ask(body: AskBody) -> ApiResponse:
    db = _db()
    try:
        result = ask(db, body.question, tickers=body.tickers, skill_dir=skill_root())
        return _ok(result)
    except Exception as exc:
        LOG.warning("filing_intel ask failed: %s", exc)
        return _err("filing_intel: ask failed")
    finally:
        db.close()


@router.post("/api/filing-intel/run", response_model=ApiResponse)
def filing_intel_run(body: RunBody) -> ApiResponse:
    if body.job not in {"ingest", "changes", "screen", "brief", "nightly", "backfill"}:
        return _err("filing_intel: invalid job")
    if in_blackout(Clock().chicago()):
        return _err("blocked_window")
    result = run_job(
        body.job,
        skill_dir=skill_root(),
        dry_run=bool(body.dry_run),
        send=bool(body.send),
        tickers=body.tickers,
        full=bool(body.full),
    )
    return _ok(result)
