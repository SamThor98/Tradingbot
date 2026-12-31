"""Research-only Signal Lab API. No orders, no broker calls."""

from __future__ import annotations

import logging
import os
import threading
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.signal_lab import (
    DEV_END,
    DEV_START,
    list_cached_tickers,
    list_signals,
    load_adapter_extras,
    resolve_lab_cache_dir,
    run_event_study,
)

from ..db import get_db
from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["signal-lab"], dependencies=[Depends(_require_api_key_if_set)])

SKILL_DIR = Path(__file__).resolve().parent.parent.parent
_SESSION_TESTS: dict[str, int] = {}
_SESSION_LOCK = threading.Lock()
_ALLOWED_UNIVERSES = {
    "cached",
    "all",
    "cache",
    "bench",
    "benchmark_watch",
    "watchlist",
    "scanner",
    "scan",
    "last_scan",
}


class SignalLabRunRequest(BaseModel):
    signal_ids: list[str] = Field(default_factory=list)
    universe: str = "cached"
    start: str | None = None
    end: str | None = None
    session_id: str | None = None
    cache_dir: str | None = Field(default=None, exclude=True)


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


def _local_user_id() -> str:
    return (os.getenv("WEB_LOCAL_USER_ID", "local") or "local").strip() or "local"


def _parse_day(value: str | None, default: date) -> date:
    text = str(value or "").strip()
    if not text:
        return default
    try:
        return date.fromisoformat(text[:10])
    except ValueError as exc:
        raise ValueError("Signal Lab dates must be YYYY-MM-DD.") from exc


def _bench_tickers(db: Session) -> list[str]:
    try:
        from webapp.models import FiWatchlist

        rows = db.query(FiWatchlist).filter(FiWatchlist.role == "bench").all()
        return sorted({str(row.ticker).strip().upper() for row in rows if row.ticker})
    except Exception as exc:
        LOG.warning("Signal Lab bench universe unavailable: %s", exc)
        return []


def _scanner_tickers(db: Session) -> list[str]:
    try:
        from webapp.models import AppState

        row = db.query(AppState).filter(AppState.user_id == _local_user_id(), AppState.key == "last_scan").first()
        payload = row.value_json if row is not None else {}
        if not isinstance(payload, dict):
            return []
        names: list[str] = []
        for key in ("signals", "shortlist_signals", "candidates"):
            block = payload.get(key) or []
            if not isinstance(block, list):
                continue
            for item in block:
                if isinstance(item, dict):
                    ticker = str(item.get("ticker") or item.get("symbol") or "").strip().upper()
                else:
                    ticker = str(item).strip().upper()
                if ticker:
                    names.append(ticker)
        return sorted(set(names))
    except Exception as exc:
        LOG.warning("Signal Lab scanner universe unavailable: %s", exc)
        return []


def _filing_events(db: Session) -> list[dict[str, Any]]:
    try:
        from webapp.models import FiEvent

        rows = db.query(FiEvent).all()
        return [{"ticker": row.ticker, "event_date": row.event_date, "change_type": row.change_type} for row in rows]
    except Exception as exc:
        LOG.warning("Signal Lab filing events unavailable: %s", exc)
        return []


def resolve_universe(universe: str, db: Session, cache_dir: Path | None) -> tuple[list[str], str | None]:
    key = str(universe or "cached").strip().lower()
    if key not in _ALLOWED_UNIVERSES:
        return [], f"unknown universe: {universe}"
    if key in {"bench", "benchmark_watch", "watchlist"}:
        names = _bench_tickers(db)
        if not names:
            return [], "no data yet: bench universe is empty"
        return names, None
    if key in {"scanner", "scan", "last_scan"}:
        names = _scanner_tickers(db)
        if not names:
            return [], "no data yet: last scan has no symbols"
        return names, None
    names = [t for t in list_cached_tickers(cache_dir) if t not in {"SPY", "IWM", "RSP", "QQQ", "VIX"}]
    if not names:
        return [], "no data yet: local bar cache has no symbols"
    return names, None


def _session_count(session_id: str | None) -> int:
    key = str(session_id or "default").strip() or "default"
    with _SESSION_LOCK:
        _SESSION_TESTS[key] = int(_SESSION_TESTS.get(key) or 0) + 1
        return _SESSION_TESTS[key]


@router.get("/api/signal-lab/signals", response_model=ApiResponse)
def get_signal_lab_signals(db: Session = Depends(get_db)) -> ApiResponse:
    try:
        extras = load_adapter_extras(SKILL_DIR, filing_events=_filing_events(db))
        cache_dir = resolve_lab_cache_dir(SKILL_DIR)
        return _ok(
            {
                "research_only": True,
                "orders": False,
                "signals": list_signals(SKILL_DIR, extras),
                "universes": ["bench", "scanner", "cached"],
                "default_window": {"start": DEV_START.isoformat(), "end": DEV_END.isoformat(), "label": "dev"},
                "holdout_start": "2020-01-01",
                "horizons": [5, 20, 60],
                "benchmarks": ["SPY", "IWM", "RSP"],
                "cache_dir": str(cache_dir) if cache_dir else None,
                "cached_ticker_count": len(list_cached_tickers(cache_dir)),
                "provenance": {
                    "source": "local_bar_cache",
                    "as_of": None,
                    "cache_dir": str(cache_dir) if cache_dir else None,
                },
            }
        )
    except Exception as exc:
        return _err("signal_lab_signals", exc)


@router.post("/api/signal-lab/run", response_model=ApiResponse)
def post_signal_lab_run(body: SignalLabRunRequest, db: Session = Depends(get_db)) -> ApiResponse:
    try:
        from config import get_signal_lab_timeout_sec, get_signal_lab_workers

        # Ignore client cache_dir. A request must not point the lab at an arbitrary folder.
        cache_dir = resolve_lab_cache_dir(SKILL_DIR)
        try:
            start = _parse_day(body.start, DEV_START)
            end = _parse_day(body.end, DEV_END)
        except ValueError as exc:
            return ApiResponse(ok=False, error=str(exc))
        if end < start:
            return ApiResponse(ok=False, error="Signal Lab window end is before start.")
        tickers, universe_error = resolve_universe(body.universe, db, cache_dir)
        extras = load_adapter_extras(SKILL_DIR, filing_events=_filing_events(db))
        session_tests = _session_count(body.session_id)
        if universe_error:
            if str(universe_error).startswith("unknown universe:"):
                return ApiResponse(ok=False, error=universe_error)
            payload = run_event_study(
                signal_ids=body.signal_ids or ["volume_breakout"],
                tickers=[],
                cache_dir=cache_dir,
                universe=body.universe,
                extras=extras,
                skill_dir=SKILL_DIR,
                session_tests=session_tests,
                workers=1,
                use_result_cache=False,
            )
            payload["reason"] = universe_error
            payload["status"] = "no data yet"
            return _ok(payload)
        payload = run_event_study(
            signal_ids=body.signal_ids,
            tickers=tickers,
            cache_dir=cache_dir,
            start=start,
            end=end,
            universe=str(body.universe or "cached"),
            extras=extras,
            skill_dir=SKILL_DIR,
            session_tests=session_tests,
            timeout_sec=get_signal_lab_timeout_sec(SKILL_DIR),
            workers=get_signal_lab_workers(SKILL_DIR),
        )
        return _ok(payload)
    except Exception as exc:
        return _err("signal_lab_run", exc)
