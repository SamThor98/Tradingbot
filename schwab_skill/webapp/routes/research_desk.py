"""Research desk API. Read-only market views plus local notes and library files."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core import cio_evidence_paths as _cio_paths
from core.decision_inbox import parse_aware_timestamp
from core.driver_study_delivery import deliver_driver_study_payload, deliver_industry_study_payload
from core.driver_study_service import build_driver_study_payload, build_industry_study_payload
from core.point_in_time import accepted_after, clip_bars, knowable_day, market_today
from core.prospective_evidence import load_prospective_evidence
from core.research_desk import (
    TICKER_RE,
    build_brief,
    build_company,
    build_earnings,
    build_financing,
    build_following,
    build_market_map,
    build_screener,
    build_sector_board,
    closes_from_bars,
    list_library,
    load_edge_dossier,
    notes_view,
    save_library_file,
    save_note,
)

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)
router = APIRouter(tags=["research-desk"], dependencies=[Depends(_require_api_key_if_set)])
SKILL_DIR = Path(__file__).resolve().parent.parent.parent
_FEED_TTL_SEC = 45.0
_FEED_CACHE: dict[str, tuple[float, Any]] = {}
_BAR_CACHE: dict[str, tuple[float, Any]] = {}
_HEATMAP_LOCK = threading.Lock()
_HEATMAP_REFRESHING = False
_HEATMAP_LAST_ERROR: str | None = None
_HEATMAP_LAST_SUCCESS_AT: str | None = None
_THEME_LOCK = threading.Lock()
_THEME_REFRESHING = False
_THEME_LAST_ERROR: str | None = None
_THEME_LAST_SUCCESS_AT: str | None = None
_REPO_ROOT = SKILL_DIR.parent
_SOURCE_COVERAGE_TTL_SEC = 45.0
_SOURCE_COVERAGE_CACHE: dict[str, tuple[float, Any]] = {}
_SOURCE_COVERAGE_LOCK = threading.Lock()
_MARKET_TERRAIN_TTL_SEC = 45.0
_MARKET_TERRAIN_CACHE: dict[str, tuple[float, Any]] = {}
_MARKET_TERRAIN_LOCK = threading.Lock()
_MARKET_TERRAIN_HORIZONS = frozenset({1, 5, 20})
_VALUATION_PREFILL_TTL_SEC = 45.0
_VALUATION_PREFILL_CACHE: dict[str, tuple[float, Any]] = {}
_VALUATION_PREFILL_LOCK = threading.Lock()
_SOURCE_COVERAGE_DIR_KEYS = (
    "compact_dir",
    "us_all_compact_dir",
    "price_cache_dir",
    "sec_dir",
    "filing_intel_dir",
)
_SOURCE_COVERAGE_FILE_KEYS = (
    "earnings_cache_path",
    "sp500_pit_path",
)
_SOURCE_COVERAGE_CANDIDATES: dict[str, Path] = {
    "compact_dir": _REPO_ROOT / "data" / "eodhd" / "compact",
    "us_all_compact_dir": _REPO_ROOT / "data" / "eodhd" / "us_all" / "compact",
    "price_cache_dir": _REPO_ROOT / "price_cache",
    "sec_dir": _REPO_ROOT / "data" / "sec",
    "filing_intel_dir": SKILL_DIR / ".filing_intel",
    "earnings_cache_path": SKILL_DIR / ".earnings_cache.json",
    "sp500_pit_path": SKILL_DIR / "data" / "sp500_pit_ticker_start_end.csv",
}
_SKILL_SCOPED_SOURCE_KEYS = frozenset({"filing_intel_dir", "earnings_cache_path", "sp500_pit_path"})


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception | str) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


def _db() -> Session:
    from webapp.db import SessionLocal

    return SessionLocal()


def _cache_get(store: dict[str, tuple[float, Any]], key: str) -> tuple[Any, bool]:
    hit = store.get(key)
    if not hit:
        return None, False
    stored_at, payload = hit
    age = time.time() - stored_at
    if age <= _FEED_TTL_SEC:
        return payload, False
    return payload, True


def _cache_put(store: dict[str, tuple[float, Any]], key: str, payload: Any) -> Any:
    store[key] = (time.time(), payload)
    return payload


def _last_scan(db: Session) -> dict[str, Any]:
    try:
        import os

        from webapp.models import AppState

        user_id = (os.getenv("WEB_LOCAL_USER_ID", "local") or "local").strip() or "local"
        row = db.query(AppState).filter(AppState.user_id == user_id, AppState.key == "last_scan").first()
        if row is None:
            return {}
        return scan_known_now(row.value_json)
    except Exception as exc:
        LOG.warning("research desk last_scan unavailable: %s", exc)
        return {}


def scan_known_now(payload: Any) -> dict[str, Any]:
    """The stored scan, or nothing when its completion clock is in the future."""
    if not isinstance(payload, dict):
        return {}
    raw = payload.get("at") or payload.get("scan_completed_at")
    clock = parse_aware_timestamp(raw)
    if clock is not None and clock > datetime.now(timezone.utc):
        return {}
    day = knowable_day(raw)
    return {} if day is not None and day > market_today() else payload


def _equity_ticker(value: Any) -> str:
    symbol = str(value or "").upper().strip()
    return symbol if TICKER_RE.match(symbol) else ""


def _fetch_heatmap() -> dict[str, Any]:
    from sector_strength import get_sector_heatmap
    from webapp.main import get_shared_auth

    payload = get_sector_heatmap(auth=get_shared_auth(), skill_dir=SKILL_DIR)
    return payload if isinstance(payload, dict) else {}


def _iso_from_epoch(stored_at: float | None) -> str | None:
    if stored_at is None:
        return None
    return datetime.fromtimestamp(stored_at, tz=timezone.utc).replace(microsecond=0).isoformat()


def _feed_meta(
    key: str, *, stale: bool, refreshing: bool, last_error: str | None, last_success_at: str | None
) -> dict[str, Any]:
    hit = _FEED_CACHE.get(key)
    stored_at = hit[0] if hit else None
    age = (time.time() - stored_at) if stored_at is not None else None
    return {
        "stale": bool(stale),
        "age_sec": None if age is None else round(age, 1),
        "stored_at": _iso_from_epoch(stored_at),
        "last_success_at": last_success_at or _iso_from_epoch(stored_at),
        "refresh_in_progress": bool(refreshing),
        "last_error": last_error,
        "ttl_sec": _FEED_TTL_SEC,
        "has_last_success": isinstance(hit[1], dict) and bool(hit[1]) if hit else False,
    }


def _attach_cache(payload: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    out = dict(payload)
    out["cache"] = meta
    out["stale"] = bool(meta.get("stale") or out.get("stale"))
    if not out.get("as_of"):
        out["as_of"] = meta.get("last_success_at") or meta.get("stored_at")
    provenance = dict(out.get("provenance") or {})
    provenance["cache"] = meta
    if not provenance.get("as_of"):
        provenance["as_of"] = out.get("as_of")
    out["provenance"] = provenance
    return out


def _refresh_heatmap_async() -> None:
    global _HEATMAP_REFRESHING
    with _HEATMAP_LOCK:
        if _HEATMAP_REFRESHING:
            return
        _HEATMAP_REFRESHING = True

    def _run() -> None:
        global _HEATMAP_REFRESHING, _HEATMAP_LAST_ERROR, _HEATMAP_LAST_SUCCESS_AT
        try:
            fresh = _fetch_heatmap()
            if fresh:
                _cache_put(_FEED_CACHE, "heatmap", fresh)
                _HEATMAP_LAST_ERROR = None
                _HEATMAP_LAST_SUCCESS_AT = _iso_from_epoch(time.time())
            else:
                _HEATMAP_LAST_ERROR = "heatmap refresh returned no rows"
        except Exception as exc:
            _HEATMAP_LAST_ERROR = str(exc)
            LOG.warning("research desk heatmap refresh failed: %s", exc)
        finally:
            with _HEATMAP_LOCK:
                _HEATMAP_REFRESHING = False

    threading.Thread(target=_run, name="research-desk-heatmap", daemon=True).start()


def _heatmap() -> tuple[dict[str, Any], dict[str, Any]]:
    global _HEATMAP_LAST_ERROR, _HEATMAP_LAST_SUCCESS_AT
    cached, stale = _cache_get(_FEED_CACHE, "heatmap")
    if isinstance(cached, dict) and not stale:
        return cached, _feed_meta(
            "heatmap",
            stale=False,
            refreshing=_HEATMAP_REFRESHING,
            last_error=_HEATMAP_LAST_ERROR,
            last_success_at=_HEATMAP_LAST_SUCCESS_AT,
        )
    if isinstance(cached, dict):
        _refresh_heatmap_async()
        return cached, _feed_meta(
            "heatmap",
            stale=True,
            refreshing=True,
            last_error=_HEATMAP_LAST_ERROR,
            last_success_at=_HEATMAP_LAST_SUCCESS_AT,
        )
    try:
        fresh = _cache_put(_FEED_CACHE, "heatmap", _fetch_heatmap())
        _HEATMAP_LAST_ERROR = None
        _HEATMAP_LAST_SUCCESS_AT = _iso_from_epoch(time.time())
        return fresh, _feed_meta(
            "heatmap",
            stale=False,
            refreshing=False,
            last_error=None,
            last_success_at=_HEATMAP_LAST_SUCCESS_AT,
        )
    except Exception as exc:
        _HEATMAP_LAST_ERROR = str(exc)
        LOG.warning("research desk sectors unavailable: %s", exc)
        if isinstance(cached, dict):
            return cached, _feed_meta(
                "heatmap",
                stale=True,
                refreshing=False,
                last_error=_HEATMAP_LAST_ERROR,
                last_success_at=_HEATMAP_LAST_SUCCESS_AT,
            )
        return {}, _feed_meta(
            "heatmap",
            stale=False,
            refreshing=False,
            last_error=_HEATMAP_LAST_ERROR,
            last_success_at=_HEATMAP_LAST_SUCCESS_AT,
        )


def _portfolio() -> tuple[dict[str, Any], bool]:
    cached, stale = _cache_get(_FEED_CACHE, "portfolio")
    if isinstance(cached, dict) and not stale:
        return cached, False
    try:
        from execution import get_account_status
        from webapp.main import _build_portfolio_summary, get_shared_auth

        status = get_account_status(auth=get_shared_auth(), skill_dir=SKILL_DIR)
        if isinstance(status, str) or not isinstance(status, dict):
            if isinstance(cached, dict):
                return cached, True
            return {}, False
        summary = _build_portfolio_summary(status)
        fresh = summary if isinstance(summary, dict) else {}
        return _cache_put(_FEED_CACHE, "portfolio", fresh), False
    except Exception as exc:
        LOG.warning("research desk portfolio unavailable: %s", exc)
        if isinstance(cached, dict):
            return cached, True
        return {}, False


def _events(limit: int = 80) -> list[dict[str, Any]]:
    db = _db()
    try:
        from core.filing_intel.changes import visible_events
        from core.filing_intel.store import model_to_dict

        return [model_to_dict(row) for row in visible_events(db, market_today(), limit=limit)]
    except Exception as exc:
        LOG.warning("research desk filing events unavailable: %s", exc)
        return []
    finally:
        db.close()


def _floor_rows() -> list[dict[str, Any]] | None:
    db = _db()
    try:
        from sqlalchemy import and_, func, select

        from core.filing_intel.store import model_to_dict
        from webapp.models import FiFloorScreen

        latest = (
            select(FiFloorScreen.ticker, func.max(FiFloorScreen.screen_date).label("day"))
            .where(FiFloorScreen.screen_date <= market_today())
            .group_by(FiFloorScreen.ticker)
            .subquery()
        )
        rows = db.scalars(
            select(FiFloorScreen)
            .join(
                latest,
                and_(FiFloorScreen.ticker == latest.c.ticker, FiFloorScreen.screen_date == latest.c.day),
            )
            .order_by(FiFloorScreen.ticker)
        ).all()
        return [model_to_dict(row) for row in rows]
    except Exception as exc:
        LOG.warning("research desk floor screen unavailable: %s", exc)
        return None
    finally:
        db.close()


def _watchlist() -> dict[str, Any]:
    db = _db()
    try:
        from sqlalchemy import select

        from core.filing_intel.store import model_to_dict, seed_watchlist
        from webapp.models import FiWatchlist

        seed_watchlist(db)
        rows = db.scalars(select(FiWatchlist)).all()
        return {
            "bench": [model_to_dict(row) for row in rows if row.role == "bench"],
            "watch": [model_to_dict(row) for row in rows if row.role == "watch"],
        }
    except Exception as exc:
        LOG.warning("research desk watchlist unavailable: %s", exc)
        return {}
    finally:
        db.close()


def _normalize_history(frame: Any):
    from core.filing_intel.prices import _normalize

    return _normalize(frame)


def _bar_cache_key(skill_dir: Path, ticker: str) -> str:
    return f"{Path(skill_dir).resolve()}::{ticker}"


def _bars(ticker: str, *, fetch: bool = True, skill_dir: Path | None = None, auth: Any = None):
    """Daily bars through today. Every desk view, operator or tenant, reads prices here."""
    return clip_bars(_stored_bars(ticker, fetch=fetch, skill_dir=skill_dir, auth=auth), market_today())


def _stored_bars(ticker: str, *, fetch: bool, skill_dir: Path | None, auth: Any):
    from core.filing_intel.prices import load_daily_bars

    sd = skill_dir or SKILL_DIR
    symbol = str(ticker or "").upper().strip()
    cache_key = _bar_cache_key(sd, symbol)
    cached, stale = _cache_get(_BAR_CACHE, cache_key)
    if cached is not None and not stale:
        return cached
    frame = load_daily_bars(symbol, skill_dir=sd, allow_fetch=False)
    if frame is not None and not getattr(frame, "empty", True):
        return _cache_put(_BAR_CACHE, cache_key, frame)
    if not fetch:
        return frame
    try:
        from market_data import get_daily_history_with_meta
        from schwab_auth import DualSchwabAuth

        session = auth if auth is not None else DualSchwabAuth(skill_dir=sd)
        hist, _meta = get_daily_history_with_meta(
            symbol,
            days=365,
            auth=session,
            skill_dir=sd,
        )
        fetched = _normalize_history(hist)
        if fetched is not None and not getattr(fetched, "empty", True):
            return _cache_put(_BAR_CACHE, cache_key, fetched)
        return fetched
    except Exception as exc:
        LOG.warning("research desk bars fetch failed for %s: %s", symbol, exc)
        if cached is not None:
            return cached
        return frame


def _bars_map(tickers: list[str], *, fetch: bool = False) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    seen: set[str] = set()
    for ticker in tickers:
        symbol = _equity_ticker(ticker)
        if not symbol or symbol in seen:
            continue
        seen.add(symbol)
        closes = closes_from_bars(_bars(symbol, fetch=fetch))
        if closes:
            out[symbol] = closes
    return out


def _scan_tickers(last_scan: dict[str, Any]) -> list[str]:
    tickers: list[str] = []
    for row in (last_scan.get("signals") or []) + (last_scan.get("shortlist_signals") or []):
        if isinstance(row, dict):
            symbol = _equity_ticker(row.get("ticker") or row.get("symbol"))
            if symbol and symbol not in tickers:
                tickers.append(symbol)
    return tickers


def _holding_tickers(portfolio: dict[str, Any]) -> list[str]:
    tickers: list[str] = []
    for row in portfolio.get("positions") or []:
        if isinstance(row, dict):
            symbol = _equity_ticker(row.get("underlying") or row.get("ticker") or row.get("symbol"))
            if symbol and symbol not in tickers:
                tickers.append(symbol)
    return tickers


def _holding_sectors(portfolio: dict[str, Any]) -> dict[str, str]:
    mapped: dict[str, str] = {}
    try:
        from sector_strength import get_ticker_sector_etf
    except Exception:
        return mapped
    for symbol in _holding_tickers(portfolio):
        try:
            etf = get_ticker_sector_etf(symbol, skill_dir=SKILL_DIR)
        except Exception:
            etf = None
        if etf:
            mapped[symbol] = str(etf).upper()
    return mapped


def _pead_rows(tickers: list[str]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    try:
        from earnings_signal import _cached_earnings_rows, _resolve_pead_provider

        provider = _resolve_pead_provider(SKILL_DIR)
        if provider == "off":
            return out
        for ticker in tickers:
            rows = _cached_earnings_rows(SKILL_DIR, ticker, provider=provider)
            if not rows:
                continue
            dated = [row for row in rows if isinstance(row, dict) and row.get("date")]
            if dated:
                out[ticker] = dated
    except Exception as exc:
        LOG.warning("research desk PEAD cache unavailable: %s", exc)
    return out


def _cached_sharadar(ticker: str, skill_dir: Path | None = None) -> dict[str, Any] | None:
    try:
        from config import get_sharadar_cache_hours
        from sharadar_data import _cached_payload

        sd = skill_dir or SKILL_DIR
        return _cached_payload(sd, ticker, success_ttl_hours=get_sharadar_cache_hours(sd))
    except Exception as exc:
        LOG.warning("research desk cached Sharadar unavailable for %s: %s", ticker, exc)
        return None


def _sharadar_snapshot(ticker: str, skill_dir: Path | None = None) -> dict[str, Any]:
    try:
        from sharadar_data import get_sharadar_research_snapshot

        payload = get_sharadar_research_snapshot(ticker, skill_dir=skill_dir or SKILL_DIR)
        return payload if isinstance(payload, dict) else {}
    except Exception as exc:
        LOG.warning("research desk Sharadar snapshot unavailable for %s: %s", ticker, exc)
        return {}


def _pricing_payload(ticker: str, skill_dir: Path | None = None) -> dict[str, Any]:
    try:
        from core.companyfacts.service import pricing_payload

        payload = pricing_payload(ticker, skill_dir=skill_dir or SKILL_DIR, ingest_on_miss=False)
        return payload if isinstance(payload, dict) else {}
    except Exception as exc:
        LOG.warning("research desk pricing unavailable for %s: %s", ticker, exc)
        return {}


def _fetch_theme_stage2() -> dict[str, Any]:
    from core.horizon_strategies import STAGE_A_DEFAULT_HISTORY_DAYS
    from core.theme_stage2 import build_theme_stage2_view
    from market_data import get_daily_history
    from schwab_auth import DualSchwabAuth

    auth = DualSchwabAuth(skill_dir=SKILL_DIR)

    def history_for(symbol: str):
        return get_daily_history(
            symbol,
            days=STAGE_A_DEFAULT_HISTORY_DAYS,
            auth=auth,
            skill_dir=SKILL_DIR,
        )

    payload = build_theme_stage2_view(history_for, skill_dir=SKILL_DIR)
    return payload if isinstance(payload, dict) else {}


def _refresh_theme_async() -> None:
    global _THEME_REFRESHING
    with _THEME_LOCK:
        if _THEME_REFRESHING:
            return
        _THEME_REFRESHING = True

    def _run() -> None:
        global _THEME_REFRESHING, _THEME_LAST_ERROR, _THEME_LAST_SUCCESS_AT
        try:
            fresh = _fetch_theme_stage2()
            if fresh:
                _cache_put(_FEED_CACHE, "theme_stage2", fresh)
                _THEME_LAST_ERROR = None
                _THEME_LAST_SUCCESS_AT = _iso_from_epoch(time.time())
            else:
                _THEME_LAST_ERROR = "theme Stage 2 refresh returned no rows"
        except Exception as exc:
            _THEME_LAST_ERROR = str(exc)
            LOG.warning("research desk theme Stage 2 refresh failed: %s", exc)
        finally:
            with _THEME_LOCK:
                _THEME_REFRESHING = False

    threading.Thread(target=_run, name="research-desk-theme", daemon=True).start()


def _theme_stage2(*, fetch: bool = False) -> tuple[dict[str, Any], dict[str, Any]]:
    """List views read the theme cache only. A stale cache is returned while refresh runs."""
    global _THEME_LAST_ERROR, _THEME_LAST_SUCCESS_AT
    cached, stale = _cache_get(_FEED_CACHE, "theme_stage2")
    if isinstance(cached, dict) and not stale:
        return cached, _feed_meta(
            "theme_stage2",
            stale=False,
            refreshing=_THEME_REFRESHING,
            last_error=_THEME_LAST_ERROR,
            last_success_at=_THEME_LAST_SUCCESS_AT,
        )
    if isinstance(cached, dict):
        _refresh_theme_async()
        return cached, _feed_meta(
            "theme_stage2",
            stale=True,
            refreshing=True,
            last_error=_THEME_LAST_ERROR,
            last_success_at=_THEME_LAST_SUCCESS_AT,
        )
    if not fetch:
        _refresh_theme_async()
        return {}, _feed_meta(
            "theme_stage2",
            stale=False,
            refreshing=True,
            last_error=_THEME_LAST_ERROR,
            last_success_at=_THEME_LAST_SUCCESS_AT,
        )
    try:
        fresh = _cache_put(_FEED_CACHE, "theme_stage2", _fetch_theme_stage2())
        _THEME_LAST_ERROR = None
        _THEME_LAST_SUCCESS_AT = _iso_from_epoch(time.time())
        return fresh, _feed_meta(
            "theme_stage2",
            stale=False,
            refreshing=False,
            last_error=None,
            last_success_at=_THEME_LAST_SUCCESS_AT,
        )
    except Exception as exc:
        _THEME_LAST_ERROR = str(exc)
        LOG.warning("research desk theme Stage 2 unavailable: %s", exc)
        return cached if isinstance(cached, dict) else {}, _feed_meta(
            "theme_stage2",
            stale=bool(cached),
            refreshing=False,
            last_error=_THEME_LAST_ERROR,
            last_success_at=_THEME_LAST_SUCCESS_AT,
        )


def _journal_notes(db: Session) -> list[dict[str, Any]]:
    try:
        from webapp.models import BookJournalNote

        rows = db.query(BookJournalNote).limit(50).all()
        out = []
        for row in rows:
            out.append(
                {
                    "id": getattr(row, "id", None),
                    "symbol": getattr(row, "symbol", None),
                    "body": getattr(row, "body", None) or getattr(row, "note", None),
                    "note_date": str(getattr(row, "note_date", "") or ""),
                }
            )
        return out
    except Exception:
        return []


def _related_tickers(
    symbol: str, last_scan: dict[str, Any], portfolio: dict[str, Any], sharadar: dict[str, Any]
) -> list[str]:
    related: list[str] = []
    sector = ""
    industry = ""
    for row in last_scan.get("signals") or []:
        if isinstance(row, dict) and str(row.get("ticker") or "").upper() == symbol:
            sector = str(row.get("sector_etf") or "").upper()
    profile: Any = sharadar.get("profile") if isinstance(sharadar.get("profile"), dict) else {}
    industry = str(profile.get("industry") or profile.get("famaindustry") or "").strip().lower()
    if sector:
        for row in last_scan.get("signals") or []:
            other = str((row or {}).get("ticker") or "").upper()
            if other and other != symbol and str((row or {}).get("sector_etf") or "").upper() == sector:
                related.append(other)
    for holding in _holding_tickers(portfolio):
        if holding != symbol and holding not in related:
            try:
                from sector_strength import get_ticker_sector_etf

                if sector and str(get_ticker_sector_etf(holding, skill_dir=SKILL_DIR) or "").upper() == sector:
                    related.append(holding)
            except Exception:
                continue
    if industry:
        for other in list(related):
            snap = _cached_sharadar(other)
            other_profile: Any = (snap or {}).get("profile") if isinstance((snap or {}).get("profile"), dict) else {}
            other_industry = (
                str(other_profile.get("industry") or other_profile.get("famaindustry") or "").strip().lower()
            )
            if other_industry and other_industry != industry:
                related = [item for item in related if item != other]
    return related[:8]


class NoteBody(BaseModel):
    column: str = Field(min_length=3, max_length=24)
    body: str = Field(min_length=3, max_length=4000)
    ticker: str | None = None
    sector: str | None = None
    source: str | None = None


class DecisionBody(BaseModel):
    ticker: str = Field(min_length=1, max_length=10)
    action: str = Field(min_length=3, max_length=24)
    note: str = Field(min_length=3, max_length=4000)
    item_id: str | None = None
    challenge: str | None = None
    scan_at: str | None = None


@router.get("/api/research-desk/brief", response_model=ApiResponse)
def research_brief() -> ApiResponse:
    db = _db()
    try:
        heatmap, heat_meta = _heatmap()
        portfolio, book_stale = _portfolio()
        last_scan = _last_scan(db)
        tickers = _holding_tickers(portfolio) + _scan_tickers(last_scan)
        heat_stale = bool(heat_meta.get("stale"))
        return _ok(
            _attach_cache(
                build_brief(
                    heatmap=heatmap,
                    last_scan=last_scan,
                    portfolio=portfolio,
                    events=_events(),
                    bars_for=_bars_map(tickers[:80], fetch=False),
                    stale=heat_stale or book_stale,
                ),
                heat_meta,
            )
        )
    except Exception as exc:
        return _err("research_brief", exc)
    finally:
        db.close()


@router.get("/api/research-desk/sectors", response_model=ApiResponse)
def research_sectors(etf: str | None = None) -> ApiResponse:
    db = _db()
    try:
        last_scan = _last_scan(db)
        portfolio, book_stale = _portfolio()
        heatmap, heat_meta = _heatmap()
        tickers = _holding_tickers(portfolio) + _scan_tickers(last_scan)
        heat_stale = bool(heat_meta.get("stale"))
        return _ok(
            _attach_cache(
                build_sector_board(
                    heatmap=heatmap,
                    last_scan=last_scan,
                    bars_for=_bars_map(tickers[:80], fetch=False),
                    selected=etf,
                    portfolio=portfolio,
                    holding_sectors=_holding_sectors(portfolio),
                    stale=heat_stale or book_stale,
                ),
                heat_meta,
            )
        )
    except Exception as exc:
        return _err("research_sectors", exc)
    finally:
        db.close()


@router.get("/api/research-desk/screener", response_model=ApiResponse)
def research_screener() -> ApiResponse:
    db = _db()
    try:
        last_scan = _last_scan(db)
        tickers = _scan_tickers(last_scan)
        sharadar = False
        try:
            from config import get_sharadar_enabled

            sharadar = bool(get_sharadar_enabled(SKILL_DIR))
        except Exception:
            sharadar = False
        snapshots: dict[str, dict[str, Any]] = {}
        if sharadar:
            for symbol in tickers[:40]:
                cached = _cached_sharadar(symbol)
                if cached:
                    snapshots[symbol] = cached
        return _ok(
            build_screener(
                last_scan=last_scan,
                floor_rows=_floor_rows(),
                bars_for=_bars_map(tickers[:40], fetch=False),
                sharadar_enabled=sharadar,
                sharadar_snapshots=snapshots if sharadar else None,
            )
        )
    except Exception as exc:
        return _err("research_screener", exc)
    finally:
        db.close()


@router.get("/api/research-desk/company/{ticker}", response_model=ApiResponse)
def research_company(ticker: str) -> ApiResponse:
    symbol = ticker.upper().strip()
    if not TICKER_RE.match(symbol):
        return ApiResponse(ok=False, error="invalid ticker")
    db = _db()
    try:
        filing = None
        try:
            from sqlalchemy import select

            from core.filing_intel.changes import visible_events
            from core.filing_intel.store import model_to_dict
            from webapp.models import FiCompany, FiFloorScreen

            today = market_today()
            company = db.scalar(select(FiCompany).where(FiCompany.ticker == symbol))
            floor = db.scalar(
                select(FiFloorScreen)
                .where(FiFloorScreen.ticker == symbol, FiFloorScreen.screen_date <= today)
                .order_by(FiFloorScreen.screen_date.desc())
            )
            events = visible_events(db, today, ticker=symbol, limit=12)
            if company is not None or floor is not None or events:
                filing = {
                    "next_earnings_date": getattr(floor, "next_earnings_date", None),
                    "next_earnings_estimated": getattr(floor, "next_earnings_estimated", None),
                    "events": [model_to_dict(row) for row in events],
                }
        except Exception as exc:
            LOG.warning("research desk company filing unavailable: %s", exc)
        last_scan = _last_scan(db)
        portfolio, _stale = _portfolio()
        bars = _bars(symbol, fetch=True)
        closes = closes_from_bars(bars)
        sharadar = _sharadar_snapshot(symbol)
        related = _related_tickers(symbol, last_scan, portfolio, sharadar)
        peer_snapshots = {}
        for peer in related:
            cached = _cached_sharadar(peer)
            if cached:
                peer_snapshots[peer] = cached
        return _ok(
            build_company(
                ticker=symbol,
                last_scan=last_scan,
                filing=filing,
                closes=closes,
                related=related,
                sharadar=sharadar,
                pricing=_pricing_payload(symbol),
                peer_snapshots=peer_snapshots,
                chart_available=bool(closes),
            )
        )
    except Exception as exc:
        return _err("research_company", exc)
    finally:
        db.close()


@router.get("/api/research-desk/earnings", response_model=ApiResponse)
def research_earnings() -> ApiResponse:
    try:
        floor = _floor_rows() or []
        bars = {}
        tickers = []
        for row in floor:
            symbol = _equity_ticker(row.get("ticker"))
            if symbol:
                tickers.append(symbol)
                bars[symbol] = _bars(symbol, fetch=False)
        return _ok(
            build_earnings(
                floor_rows=floor,
                bars_by_ticker=bars,
                pead_rows_by_ticker=_pead_rows(tickers),
                today=market_today(),
            )
        )
    except Exception as exc:
        return _err("research_earnings", exc)


@router.get("/api/research-desk/financing", response_model=ApiResponse)
def research_financing() -> ApiResponse:
    try:
        events = _events(limit=120)
        bars = {}
        for row in events:
            symbol = _equity_ticker(row.get("ticker"))
            if symbol and symbol not in bars:
                bars[symbol] = _bars(symbol, fetch=False)
        return _ok(build_financing(events=events, bars_by_ticker=bars, today=market_today()))
    except Exception as exc:
        return _err("research_financing", exc)


@router.get("/api/research-desk/following", response_model=ApiResponse)
def research_following() -> ApiResponse:
    db = _db()
    try:
        watchlist = _watchlist()
        portfolio, _stale = _portfolio()
        last_scan = _last_scan(db)
        tickers = []
        for role in ("bench", "watch"):
            for item in watchlist.get(role) or []:
                symbol = _equity_ticker((item or {}).get("ticker") if isinstance(item, dict) else item)
                if symbol:
                    tickers.append(symbol)
        tickers = _holding_tickers(portfolio) + tickers
        tickers.extend(_scan_tickers(last_scan))
        return _ok(
            build_following(
                watchlist=watchlist,
                portfolio=portfolio,
                last_scan=last_scan,
                bars_for=_bars_map(tickers[:80], fetch=False),
            )
        )
    except Exception as exc:
        return _err("research_following", exc)
    finally:
        db.close()


@router.get("/api/research-desk/map", response_model=ApiResponse)
def research_map() -> ApiResponse:
    db = _db()
    try:
        heatmap, heat_meta = _heatmap()
        themes, theme_meta = _theme_stage2(fetch=False)
        heat_stale = bool(heat_meta.get("stale") or theme_meta.get("stale"))
        payload = _attach_cache(
            build_market_map(
                heatmap=heatmap,
                last_scan=_last_scan(db),
                theme_stage2=themes,
                stale=heat_stale,
            ),
            heat_meta,
        )
        payload["theme_cache"] = theme_meta
        return _ok(payload)
    except Exception as exc:
        return _err("research_map", exc)
    finally:
        db.close()


@router.get("/api/research-desk/notes", response_model=ApiResponse)
def research_notes() -> ApiResponse:
    db = _db()
    try:
        return _ok(notes_view(SKILL_DIR, _journal_notes(db)))
    except Exception as exc:
        return _err("research_notes", exc)
    finally:
        db.close()


@router.post("/api/research-desk/notes", response_model=ApiResponse)
def research_notes_add(body: NoteBody) -> ApiResponse:
    try:
        return _ok(save_note(SKILL_DIR, body.model_dump()))
    except ValueError as exc:
        return ApiResponse(ok=False, error=str(exc))
    except Exception as exc:
        return _err("research_notes_add", exc)


@router.get("/api/research-desk/library", response_model=ApiResponse)
def research_library(q: str = Query(default="", max_length=120)) -> ApiResponse:
    try:
        return _ok(list_library(SKILL_DIR, q))
    except Exception as exc:
        return _err("research_library", exc)


@router.post("/api/research-desk/library", response_model=ApiResponse)
async def research_library_upload(
    request: Request,
    filename: str = Query(default="upload.txt", max_length=180),
) -> ApiResponse:
    try:
        data = await request.body()
        return _ok(save_library_file(SKILL_DIR, filename, data))
    except ValueError as exc:
        return ApiResponse(ok=False, error=str(exc))
    except Exception as exc:
        return _err("research_library_upload", exc)


@router.get("/api/research-desk/edge", response_model=ApiResponse)
def research_edge() -> ApiResponse:
    try:
        return _ok(load_edge_dossier(SKILL_DIR))
    except Exception as exc:
        return _err("research_edge", exc)


@router.get("/api/research-desk/prospective-evidence", response_model=ApiResponse)
def research_prospective_evidence() -> ApiResponse:
    try:
        return _ok(load_prospective_evidence(SKILL_DIR))
    except Exception as exc:
        return _err("research_prospective_evidence", exc)


def _query_param_text(value: Any, default: str) -> str:
    if isinstance(value, str):
        return value
    fallback = getattr(value, "default", default)
    if fallback is None or fallback is ...:
        return default
    return str(fallback)


def _study_delivery_view(view: Any) -> str | None:
    raw = _query_param_text(view, "summary").strip().lower() or "summary"
    if raw in {"summary", "full"}:
        return raw
    return None


@router.get("/api/research-desk/driver-studies", response_model=ApiResponse)
def research_driver_studies(
    frequency: str = Query(default="daily", max_length=16),
    as_of: str | None = Query(default=None, max_length=32),
    view: str = Query(default="summary", max_length=16),
) -> ApiResponse:
    try:
        delivery_view = _study_delivery_view(view)
        if delivery_view is None:
            return ApiResponse(ok=False, error="view must be summary or full")
        payload = build_driver_study_payload(frequency=frequency, as_of=as_of, skill_dir=SKILL_DIR)
        if payload.get("status") == "invalid":
            return ApiResponse(ok=False, error=str(payload.get("detail") or payload.get("reason") or "invalid"))
        return _ok(deliver_driver_study_payload(payload, view=delivery_view))
    except Exception as exc:
        return _err("research_driver_studies", exc)


@router.get("/api/research-desk/industry-study", response_model=ApiResponse)
def research_industry_study(
    dataset: str = Query(default="local_sector_etf_proxy", max_length=64),
    signal: str = Query(default="momentum", max_length=32),
    lookback: int = Query(default=12, ge=1, le=36),
    skip: int = Query(default=1, ge=0, le=12),
    trading_bps: float | None = Query(default=None, ge=0, le=200),
    trading_cost_bps: float | None = Query(default=None, ge=0, le=200),
    borrow_bps: float | None = Query(default=None, ge=0, le=500),
    annual_borrow_bps: float | None = Query(default=None, ge=0, le=500),
    start: str | None = Query(default=None, max_length=10, alias="from"),
    end: str | None = Query(default=None, max_length=10, alias="through"),
    as_of: str | None = Query(default=None, max_length=32),
    view: str = Query(default="summary", max_length=16),
) -> ApiResponse:
    try:
        delivery_view = _study_delivery_view(view)
        if delivery_view is None:
            return ApiResponse(ok=False, error="view must be summary or full")
        payload = build_industry_study_payload(
            dataset=dataset,
            signal=signal,
            lookback=lookback,
            skip=skip,
            trading_cost_bps=10.0
            if trading_cost_bps is None and trading_bps is None
            else (trading_cost_bps if trading_cost_bps is not None else trading_bps),
            annual_borrow_bps=50.0
            if annual_borrow_bps is None and borrow_bps is None
            else (annual_borrow_bps if annual_borrow_bps is not None else borrow_bps),
            start=start,
            end=end,
            as_of=as_of,
            skill_dir=SKILL_DIR,
        )
        if payload.get("status") == "invalid":
            return ApiResponse(ok=False, error=str(payload.get("detail") or payload.get("reason") or "invalid"))
        return _ok(deliver_industry_study_payload(payload, view=delivery_view))
    except Exception as exc:
        return _err("research_industry_study", exc)


def _json_payload(payload: Any) -> Any:
    return json.loads(json.dumps(payload, default=str))


def _path_inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return False
    return True


def operator_research_source_scope() -> dict[str, str]:
    """Return allowlisted operator cache paths that exist inside this repo."""
    scope: dict[str, str] = {}
    repo = _REPO_ROOT.resolve()
    skill = SKILL_DIR.resolve()
    for key, candidate in _SOURCE_COVERAGE_CANDIDATES.items():
        try:
            resolved = candidate.resolve()
        except OSError:
            LOG.warning("Could not resolve research source path for %s", key)
            continue
        if not _path_inside(resolved, repo):
            LOG.warning("Rejected research source path outside repo for %s", key)
            continue
        if key in _SKILL_SCOPED_SOURCE_KEYS and not _path_inside(resolved, skill):
            LOG.warning("Rejected research source path outside skill dir for %s", key)
            continue
        if key in _SOURCE_COVERAGE_DIR_KEYS:
            if resolved.is_dir():
                scope[key] = str(resolved)
            continue
        if key in _SOURCE_COVERAGE_FILE_KEYS and resolved.is_file():
            scope[key] = str(resolved)
    return scope


def _cached_source_coverage(as_of: str) -> dict[str, Any]:
    from core.research_source_coverage import build_research_source_coverage

    scope = operator_research_source_scope()
    cache_key = f"{as_of}::{json.dumps(scope, sort_keys=True)}"
    with _SOURCE_COVERAGE_LOCK:
        hit = _SOURCE_COVERAGE_CACHE.get(cache_key)
        if hit is not None:
            stored_at, payload = hit
            if time.time() - stored_at <= _SOURCE_COVERAGE_TTL_SEC:
                return payload
        payload = build_research_source_coverage(
            data_scope=scope,
            audience="operator",
            as_of=as_of,
        )
        encoded = _json_payload(payload)
        _SOURCE_COVERAGE_CACHE[cache_key] = (time.time(), encoded)
        if len(_SOURCE_COVERAGE_CACHE) > 8:
            oldest = min(_SOURCE_COVERAGE_CACHE.items(), key=lambda item: item[1][0])[0]
            if oldest != cache_key:
                _SOURCE_COVERAGE_CACHE.pop(oldest, None)
        return encoded


@router.get("/api/research-desk/foundations", response_model=ApiResponse)
def research_foundations() -> ApiResponse:
    try:
        from core.research_foundations import assemble_research_foundations

        payload = assemble_research_foundations(skill_dir=SKILL_DIR, audience="operator")
        return _ok(_json_payload(payload))
    except Exception as exc:
        return _err("research_foundations", exc)


@router.get("/api/research-desk/source-coverage", response_model=ApiResponse)
def research_source_coverage(as_of: str | None = None) -> ApiResponse:
    try:
        cutoff = str(as_of or "").strip()
        if cutoff:
            from core.market_terrain import parse_iso_as_of as parse_coverage_as_of

            parsed = parse_coverage_as_of(cutoff)
            if parsed is None:
                return ApiResponse(ok=False, error="as_of must be an exact YYYY-MM-DD date")
            as_of_text = parsed.isoformat()
        else:
            as_of_text = market_today()
        return _ok(_cached_source_coverage(as_of_text))
    except Exception as exc:
        return _err("research_source_coverage", exc)


@router.get("/api/research-desk/guide", response_model=ApiResponse)
def research_guide() -> ApiResponse:
    return _ok(
        {
            "read_only": True,
            "steps": [
                {
                    "id": "brief",
                    "title": "Brief",
                    "body": "See what changed across sectors, the last scan, and the book.",
                },
                {
                    "id": "map",
                    "title": "Map",
                    "body": "Rank sectors by measured vs-SPY. Open a sector to drill into names.",
                },
                {
                    "id": "sectors",
                    "title": "Sectors",
                    "body": "Open a sector to see last-scan and holding names with 1/5/20 session returns.",
                },
                {
                    "id": "screener",
                    "title": "Screener",
                    "body": "Ready screens count only names the local stores can measure.",
                },
                {
                    "id": "company",
                    "title": "Company",
                    "body": "Open a ticker for Sharadar financials, the Schwab chart, filings, then Quick check.",
                },
                {
                    "id": "notes",
                    "title": "Notes",
                    "body": "Record a published view, a filing observation, or an inside view.",
                },
                {
                    "id": "edge",
                    "title": "Edge: historical and prospective evidence",
                    "body": (
                        "Historical no_survivor and diagnostic results are examined evidence, not a holdout or "
                        "promotion. Prospective data-readiness is separate: stored zero stays zero; missing is Unknown; "
                        "UNMEASURED is not a pass. Tenant historical and prospective evidence are unavailable. Nothing here places an order."
                    ),
                    "href": "/?screen=research&section=edge",
                },
                {
                    "id": "inbox",
                    "title": "Decision inbox",
                    "body": "Move from Today through evidence and a human record. Nothing here places an order.",
                },
            ],
        }
    )


def operator_market_terrain_scope() -> dict[str, str]:
    """Inject only the verified compact_dir from the fixed operator source scope."""
    compact = operator_research_source_scope().get("compact_dir")
    if not compact:
        return {}
    path = Path(compact)
    if not _path_inside(path, _REPO_ROOT) or not path.is_dir():
        return {}
    return {"compact_dir": str(path.resolve())}


def _market_terrain_selected_allowlist() -> frozenset[str]:
    from core.driver_study_sources import SECTOR_ETF_TICKERS, THEME_PROXY_TICKERS

    return frozenset({"SPY", *SECTOR_ETF_TICKERS, *THEME_PROXY_TICKERS})


def _parse_market_terrain_horizon(value: Any) -> int | None:
    raw = value
    if not isinstance(raw, (int, str)):
        raw = getattr(value, "default", 1)
    try:
        horizon = int(str(raw).strip())
    except (TypeError, ValueError):
        return None
    if horizon not in _MARKET_TERRAIN_HORIZONS:
        return None
    return horizon


def _parse_market_terrain_selected(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        default = getattr(value, "default", None)
        if default is None or default is ...:
            return None
        value = default
    text = str(value or "").strip().upper()
    return text or None


def _cached_market_terrain(*, as_of: str, horizon: int, selected: str | None) -> dict[str, Any]:
    from core.market_terrain import build_market_terrain_payload

    scope = operator_market_terrain_scope()
    cache_key = f"{as_of}::{horizon}::{selected or ''}::{json.dumps(scope, sort_keys=True)}"
    with _MARKET_TERRAIN_LOCK:
        hit = _MARKET_TERRAIN_CACHE.get(cache_key)
        if hit is not None:
            stored_at, payload = hit
            if time.time() - stored_at <= _MARKET_TERRAIN_TTL_SEC:
                return payload
        payload = build_market_terrain_payload(
            as_of,
            scope,
            audience="operator",
            horizon=horizon,
            selected=selected,
            include_themes=True,
        )
        encoded = _json_payload(payload)
        _MARKET_TERRAIN_CACHE[cache_key] = (time.time(), encoded)
        if len(_MARKET_TERRAIN_CACHE) > 8:
            oldest = min(_MARKET_TERRAIN_CACHE.items(), key=lambda item: item[1][0])[0]
            if oldest != cache_key:
                _MARKET_TERRAIN_CACHE.pop(oldest, None)
        return encoded


@router.get("/api/research-desk/market-terrain", response_model=ApiResponse)
def research_market_terrain(
    horizon: int = Query(default=1),
    selected: str | None = Query(default=None, max_length=16),
    as_of: str | None = Query(default=None, max_length=32),
) -> ApiResponse:
    try:
        horizon_n = _parse_market_terrain_horizon(horizon)
        if horizon_n is None:
            return ApiResponse(ok=False, error="horizon must be 1, 5, or 20")
        selected_symbol = _parse_market_terrain_selected(selected)
        if selected_symbol and selected_symbol not in _market_terrain_selected_allowlist():
            return ApiResponse(ok=False, error="selected ticker is not in the terrain allowlist")
        cutoff = _query_param_text(as_of, "") if as_of is not None else ""
        if cutoff:
            from core.market_terrain import parse_iso_as_of as parse_terrain_as_of

            parsed = parse_terrain_as_of(cutoff)
            if parsed is None:
                return ApiResponse(ok=False, error="as_of must be an exact YYYY-MM-DD date")
            as_of_text = parsed.isoformat()
        else:
            as_of_text = market_today()
        return _ok(_cached_market_terrain(as_of=as_of_text, horizon=horizon_n, selected=selected_symbol))
    except Exception as exc:
        return _err("research_market_terrain", exc)


def operator_valuation_prefill_scope() -> dict[str, str]:
    """Inject only verified compact_dir and companyfacts.zip inside this repo."""
    source = operator_research_source_scope()
    scope: dict[str, str] = {}
    compact = source.get("compact_dir")
    if compact:
        compact_path = Path(compact)
        if _path_inside(compact_path, _REPO_ROOT) and compact_path.is_dir():
            scope["compact_dir"] = str(compact_path.resolve())
    sec_dir = source.get("sec_dir")
    if sec_dir:
        zip_path = Path(sec_dir) / "companyfacts.zip"
        try:
            resolved = zip_path.resolve()
        except OSError:
            resolved = zip_path
        if resolved.name == "companyfacts.zip" and _path_inside(resolved, _REPO_ROOT) and resolved.is_file():
            scope["companyfacts_zip"] = str(resolved)
    return scope


def _cached_valuation_prefill(*, ticker: str, as_of: str) -> dict[str, Any]:
    from core.valuation_workbook_sources import assemble_valuation_prefill

    scope = operator_valuation_prefill_scope()
    cache_key = f"{ticker}::{as_of}::{json.dumps(scope, sort_keys=True)}"
    with _VALUATION_PREFILL_LOCK:
        hit = _VALUATION_PREFILL_CACHE.get(cache_key)
        if hit is not None:
            stored_at, payload = hit
            if time.time() - stored_at <= _VALUATION_PREFILL_TTL_SEC:
                return payload
        payload = assemble_valuation_prefill(ticker, as_of, scope, audience="operator")
        encoded = _json_payload(payload)
        _VALUATION_PREFILL_CACHE[cache_key] = (time.time(), encoded)
        if len(_VALUATION_PREFILL_CACHE) > 8:
            oldest = min(_VALUATION_PREFILL_CACHE.items(), key=lambda item: item[1][0])[0]
            if oldest != cache_key:
                _VALUATION_PREFILL_CACHE.pop(oldest, None)
        return encoded


@router.get("/api/research-desk/valuation-prefill", response_model=ApiResponse)
def research_valuation_prefill(
    ticker: str = Query(default="", max_length=16),
    as_of: str | None = Query(default=None, max_length=32),
) -> ApiResponse:
    try:
        from core.valuation_workbook_sources import ALLOWLIST, parse_iso_as_of

        symbol = _query_param_text(ticker, "").strip().upper()
        cutoff_raw = _query_param_text(as_of, "") if as_of is not None else ""
        if not symbol:
            return ApiResponse(ok=False, error="ticker is required")
        if symbol not in ALLOWLIST:
            return ApiResponse(ok=False, error="ticker is not in the valuation prefill allowlist")
        if cutoff_raw:
            parsed = parse_iso_as_of(cutoff_raw)
            if parsed is None:
                return ApiResponse(ok=False, error="as_of must be an exact YYYY-MM-DD date")
            as_of_text = parsed.isoformat()
        else:
            as_of_text = market_today()
        return _ok(_cached_valuation_prefill(ticker=symbol, as_of=as_of_text))
    except Exception as exc:
        return _err("research_valuation_prefill", exc)


def stored_utc_iso(value: Any) -> str | None:
    """Database timestamps are UTC. SQLite returns them without a zone."""
    if not isinstance(value, datetime):
        return None
    stamp = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc).isoformat()


def _pending_rows(db: Session) -> list[dict[str, Any]]:
    try:
        import os

        from webapp.models import PendingTrade

        user_id = (os.getenv("WEB_LOCAL_USER_ID", "local") or "local").strip() or "local"
        rows = (
            db.query(PendingTrade)
            .filter((PendingTrade.user_id == user_id) | (PendingTrade.user_id.is_(None)))
            .limit(50)
            .all()
        )
        out = []
        for row in rows:
            out.append(
                {
                    "ticker": getattr(row, "ticker", None) or getattr(row, "symbol", None),
                    "status": getattr(row, "status", None),
                    "side": getattr(row, "side", None),
                    "created_at": stored_utc_iso(getattr(row, "created_at", None)),
                }
            )
        return out
    except Exception as exc:
        LOG.warning("decision inbox pending unavailable: %s", exc)
        return []


def _cached_health_deep() -> dict[str, Any]:
    """Read the local health-deep cache. Do not start a new quote probe from the inbox."""
    try:
        from webapp import main as local_main

        with local_main._health_deep_lock:
            cached = local_main._health_deep_cache.get("payload")
            return dict(cached) if isinstance(cached, dict) else {}
    except Exception as exc:
        LOG.warning("decision inbox health cache unavailable: %s", exc)
        return {}


_INBOX_FILING_AVAILABILITY_KEYS = ("source_available_at", "available_at", "availability_at")
_INBOX_UNVERIFIED_FILING_LIMITATION = (
    "Stored filing rows lack a verified timezone-aware availability clock. "
    "Date-only filing dates are not release timestamps."
)


def _inbox_request_as_of() -> datetime:
    """One timezone-aware evaluation clock for a single inbox GET."""
    return datetime.now(timezone.utc).replace(microsecond=0)


def _inbox_as_of_utc(as_of: datetime) -> datetime | None:
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        return None
    return as_of.astimezone(timezone.utc)


def _inbox_filing_verified(row: dict[str, Any]) -> bool:
    return row.get("availability_verified") is True or str(row.get("provenance_status") or "").strip() == "verified"


def _inbox_filing_available_at(row: dict[str, Any]) -> datetime | None:
    """Return a verified timezone-aware availability clock. Date-only values fail closed."""
    from core.decision_inbox import parse_aware_timestamp

    if not _inbox_filing_verified(row):
        return None
    for key in _INBOX_FILING_AVAILABILITY_KEYS:
        stamp = parse_aware_timestamp(row.get(key))
        if stamp is not None:
            return stamp
    return None


_INBOX_FLOOR_LIMIT = 5000


def _inbox_events_for_as_of(
    events: list[dict[str, Any]] | None,
    as_of: datetime,
) -> list[dict[str, Any]]:
    """Copy filing rows for inbox assembly without inventing verified clocks.

    ``event_date`` and ``created_at`` are not availability. A verified claim is
    kept only when a timezone-aware availability timestamp exists at or before
    ``as_of``. Other rows stay present so missing verification stays labeled.
    """
    evaluation = _inbox_as_of_utc(as_of)
    prepared: list[dict[str, Any]] = []
    for row in events or []:
        if not isinstance(row, dict):
            continue
        copied = dict(row)
        available_at = _inbox_filing_available_at(copied)
        historically_available = evaluation is not None and available_at is not None and available_at <= evaluation
        if _inbox_filing_verified(copied) and not historically_available:
            copied["availability_verified"] = False
            if str(copied.get("provenance_status") or "").strip() == "verified":
                copied["provenance_status"] = "unverified"
        prepared.append(copied)
    return prepared


def _inbox_floor_rows(as_of: datetime) -> list[dict[str, Any]] | None:
    """Latest stored screen per ticker at or before ``as_of``. None means the read failed."""
    db = _db()
    try:
        from sqlalchemy import and_, func, select

        from core.decision_inbox import local_date
        from core.filing_intel.store import model_to_dict
        from webapp.models import FiFloorScreen

        latest = (
            select(FiFloorScreen.ticker, func.max(FiFloorScreen.screen_date).label("day"))
            .where(FiFloorScreen.screen_date <= local_date(as_of))
            .group_by(FiFloorScreen.ticker)
            .subquery()
        )
        rows = db.scalars(
            select(FiFloorScreen)
            .join(latest, and_(FiFloorScreen.ticker == latest.c.ticker, FiFloorScreen.screen_date == latest.c.day))
            .order_by(FiFloorScreen.screen_date.desc(), FiFloorScreen.ticker)
            .limit(_INBOX_FLOOR_LIMIT)
        ).all()
        return [model_to_dict(row) for row in rows]
    except Exception as exc:
        LOG.warning("decision inbox floor screens unavailable: %s", exc)
        return None
    finally:
        db.close()


def _label_unverified_inbox_filings(
    payload: dict[str, Any],
    events: list[dict[str, Any]],
    as_of: datetime,
) -> None:
    if not events:
        return
    evaluation = _inbox_as_of_utc(as_of)
    for row in events:
        if not isinstance(row, dict):
            continue
        stamp = _inbox_filing_available_at(row)
        if evaluation is not None and stamp is not None and stamp <= evaluation:
            return
    limitations = list(payload.get("limitations") or [])
    if _INBOX_UNVERIFIED_FILING_LIMITATION not in limitations:
        limitations.append(_INBOX_UNVERIFIED_FILING_LIMITATION)
    payload["limitations"] = limitations


@router.get("/api/decision-inbox", response_model=ApiResponse)
def decision_inbox() -> ApiResponse:
    db = _db()
    try:
        from core.decision_inbox import build_decision_inbox, load_decision_records

        as_of = _inbox_request_as_of()
        heatmap, heat_meta = _heatmap()
        portfolio, _book_stale = _portfolio()
        last_scan = _last_scan(db)
        events = _inbox_events_for_as_of(_events(), as_of)
        floor_screens = _inbox_floor_rows(as_of)
        payload = build_decision_inbox(
            last_scan=last_scan,
            portfolio=portfolio,
            pending=_pending_rows(db),
            events=events,
            health=_cached_health_deep(),
            heatmap=heatmap,
            records=load_decision_records(SKILL_DIR),
            as_of=as_of,
            floor_screens=floor_screens,
        )
        if floor_screens is None:
            payload["limitations"].append("Floor screens could not be read. Theses may be missing floor evidence.")
        _label_unverified_inbox_filings(payload, events, as_of)
        payload["cache"] = heat_meta
        return _ok(payload)
    except Exception as exc:
        return _err("decision_inbox", exc)
    finally:
        db.close()


@router.post("/api/decision-inbox", response_model=ApiResponse)
def decision_inbox_record(body: DecisionBody) -> ApiResponse:
    try:
        from core.decision_inbox import save_decision_record

        return _ok(save_decision_record(SKILL_DIR, body.model_dump()))
    except ValueError as exc:
        return ApiResponse(ok=False, error=str(exc))
    except Exception as exc:
        return _err("decision_inbox_record", exc)


_FILE_ATTRIBUTE_REPARSE_POINT = 0x400
_DATA_REPAIR_EXTERNAL_DIRS: dict[str, Path] = {
    "membership_dir": Path(os.environ.get("TRADINGBOT_CIO_EVIDENCE_ROOT") or (_REPO_ROOT / "data" / "cio_evidence" / "alpha_evidence")) / "membership_repair_candidates",
    "quarantine_dir": Path(os.environ.get("TRADINGBOT_CIO_EVIDENCE_ROOT") or (_REPO_ROOT / "data" / "cio_evidence" / "alpha_evidence")) / "data_integrity_quarantine",
    "symbol_chain_dir": Path(os.environ.get("TRADINGBOT_CIO_EVIDENCE_ROOT") or (_REPO_ROOT / "data" / "cio_evidence" / "alpha_evidence")) / "symbol_chain_candidates",
    "acceptance_dir": Path(os.environ.get("TRADINGBOT_CIO_EVIDENCE_ROOT") or (_REPO_ROOT / "data" / "cio_evidence" / "alpha_evidence")) / "data_acceptance_contract",
    "spy_benchmark_dir": Path(os.environ.get("TRADINGBOT_CIO_SPY_BENCHMARK_DIR") or (_REPO_ROOT / "data" / "cio_evidence" / "spy_benchmark")),
    "price_repair_dir": Path(os.environ.get("TRADINGBOT_CIO_PRICE_REPAIR_DIR") or (_REPO_ROOT / "data" / "cio_evidence" / "price_repair")),
}
_PROSPECTIVE_AUDIT_DROP_KEYS = frozenset(
    {
        "tickers",
        "ticker_list",
        "cik",
        "ciks",
        "cik_list",
        "estimate_eps",
        "estimate_revenue",
        "actual_eps",
        "consensus_eps",
        "calendar_row",
        "compact_dir",
        "skill_dir",
        "diagnostic_path",
        "n_estimate_null",
        "n_estimate_zero",
        "n_strong_cik",
        "n_missing_strong_cik",
        "missing_cik_how",
        "secondary_unverified_anchors",
        "candidate_v2_duplicates_2015_01_02",
    }
)
_DATA_REPAIR_DROP_MEASURED = frozenset(
    {
        "secondary_unverified_anchors",
        "candidate_v2_duplicates_2015_01_02",
        "reuse_inventory_tickers",
    }
)
_WATCHLIST_TICKERS_MAX_LEN = 320
_MACRO_EVIDENCE_DIR = Path(os.environ.get("TRADINGBOT_CIO_MACRO_EVIDENCE_DIR") or (_REPO_ROOT / "data" / "cio_evidence" / "macro_evidence"))
_WATCHLIST_COMPACT_RELATIVE = Path("data") / "eodhd" / "compact"
_CACHED_SCREENER_SNAPSHOT_DIR = Path(os.environ.get("TRADINGBOT_CIO_SCREENER_DIR") or (_REPO_ROOT / "data" / "cio_evidence" / "screener"))
_OPERATING_HISTORY_AS_OF = "2026-12-29"
_OPERATING_HISTORY_TICKERS = frozenset({"AAPL", "NVDA", "CVX"})
_OPERATING_HISTORY_COMPACT_DIR = _cio_paths.compact_dir()
_OPERATING_HISTORY_COMPANYFACTS_ZIP = _cio_paths.companyfacts_zip()
_OPERATING_HISTORY_SUBMISSIONS_DIR = (
    _cio_paths.validation_artifacts_dir() / "omega2" / "report93_company_operating_history" / "sec_submissions"
)
_RELATIONSHIP_STUDY_AS_OF = "2026-12-29"
_RELATIONSHIP_STUDY_FIVE = ("AAPL", "NVDA", "CVX", "CAT", "WMT")
_RELATIONSHIP_STUDY_REVIEWED = frozenset({"AAPL", "NVDA", "CVX", "CAT", "WMT", "SPY"})
_RELATIONSHIP_STUDY_COMPACT_DIR = _cio_paths.compact_dir()
_TAIL_RISK_AS_OF = "2026-12-29"
_TAIL_RISK_FIVE = ("AAPL", "NVDA", "CVX", "CAT", "WMT")
_TAIL_RISK_TICKERS = frozenset(_TAIL_RISK_FIVE)
_TAIL_RISK_COMPACT_DIR = _cio_paths.compact_dir()
_BENCHMARK_QUAL_AS_OF = "2026-12-29"
_BENCHMARK_QUAL_ROOT = Path(os.environ.get("TRADINGBOT_CIO_BENCHMARK_QUAL_DIR") or (_REPO_ROOT / "data" / "cio_evidence" / "benchmark_qual"))
_ABS_PATH_MARKERS = ("D:\\", "D:/", "C:\\", "C:/", "/Users/", "/home/", "/tmp/", "/var/")


def _plain_existing_dir(candidate: Path) -> Path | None:
    """Return a resolved directory only when it is a plain, non-redirected dir."""
    import os
    import stat

    try:
        st = os.lstat(candidate)
    except OSError:
        return None
    if stat.S_ISLNK(st.st_mode):
        return None
    attrs = int(getattr(st, "st_file_attributes", 0) or 0)
    if attrs & _FILE_ATTRIBUTE_REPARSE_POINT:
        return None
    if not stat.S_ISDIR(st.st_mode):
        return None
    try:
        resolved = candidate.resolve()
    except OSError:
        return None
    return resolved if resolved.is_dir() else None


def _plain_path_and_parents(candidate: Path, *, stop: Path) -> bool:
    """Reject a path or ancestor that is a symlink, junction, or other reparse point."""
    import os
    import stat

    current = candidate
    for _ in range(32):
        try:
            info = os.lstat(current)
        except OSError:
            return False
        if stat.S_ISLNK(info.st_mode):
            return False
        attrs = int(getattr(info, "st_file_attributes", 0) or 0)
        if attrs & _FILE_ATTRIBUTE_REPARSE_POINT:
            return False
        if current == stop:
            return True
        parent = current.parent
        if parent == current:
            return False
        current = parent
    return False


def _trusted_compact_scope(candidate: Path, trusted_root: Path) -> dict[str, str]:
    """Inject the reviewed compact root only when it matches the core trusted path."""
    if not _plain_path_and_parents(candidate, stop=_REPO_ROOT):
        return {}
    compact = _plain_existing_dir(candidate)
    if compact is None or not _path_inside(compact, _REPO_ROOT):
        return {}
    try:
        trusted = trusted_root.resolve()
    except OSError:
        return {}
    if compact != trusted:
        return {}
    if _plain_existing_dir(compact / "eod") is None:
        return {}
    extra = compact / "eod_extra"
    if extra.exists() and _plain_existing_dir(extra) is None:
        return {}
    return {"compact_dir": str(compact)}


def _plain_existing_file(candidate: Path) -> Path | None:
    """Return a resolved file only when it is a plain, non-redirected file."""
    import os
    import stat

    try:
        st = os.lstat(candidate)
    except OSError:
        return None
    if stat.S_ISLNK(st.st_mode):
        return None
    attrs = int(getattr(st, "st_file_attributes", 0) or 0)
    if attrs & _FILE_ATTRIBUTE_REPARSE_POINT:
        return None
    if not stat.S_ISREG(st.st_mode):
        return None
    try:
        resolved = candidate.resolve()
    except OSError:
        return None
    return resolved if resolved.is_file() else None


def operator_data_repair_evidence_scope() -> dict[str, str]:
    """Inject the fixed compact evidence allowlist. No caller path is accepted."""
    from core.research_data_repair_readiness import ALLOWED_SCOPE_KEYS

    compact = operator_research_source_scope().get("compact_dir")
    compact_path = _plain_existing_dir(Path(compact)) if compact else None
    if compact_path is None or not _path_inside(compact_path, _REPO_ROOT):
        return {}
    scope: dict[str, str] = {"compact_dir": str(compact_path)}
    for key, candidate in _DATA_REPAIR_EXTERNAL_DIRS.items():
        resolved = _plain_existing_dir(candidate)
        if resolved is None:
            return {}
        scope[key] = str(resolved)
    if set(scope) != set(ALLOWED_SCOPE_KEYS):
        return {}
    return scope


def _cio_readiness_envelope(
    payload: dict[str, Any],
    *,
    audience: str,
    authorized: bool,
    authorization: str,
) -> dict[str, Any]:
    out = dict(payload)
    out["audience"] = audience
    out["authorized"] = bool(authorized)
    out["authorization"] = authorization
    out["research_only"] = True
    out["read_only"] = True
    out["promotion"] = False
    out["alpha_claim"] = False
    out["profitability_claim"] = False
    if "qualification" not in out:
        out["qualification"] = False
    if "status" not in out or out.get("status") in (None, ""):
        out["status"] = "unavailable"
    return out


def _contains_abs_path(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_contains_abs_path(item) for item in value.values())
    if isinstance(value, list):
        return any(_contains_abs_path(item) for item in value)
    if isinstance(value, str):
        return any(marker in value for marker in _ABS_PATH_MARKERS)
    return False


def _drop_audit_leaks(value: Any) -> Any:
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            name = str(key)
            if name in _PROSPECTIVE_AUDIT_DROP_KEYS:
                continue
            out[name] = _drop_audit_leaks(item)
        return out
    if isinstance(value, list):
        return [_drop_audit_leaks(item) for item in value]
    return value


def compact_operator_prospective_readiness_audit(raw: dict[str, Any]) -> dict[str, Any]:
    """Keep the compact audit counts. Drop estimates, CIK lists, and secret paths."""
    cleaned = _drop_audit_leaks(raw if isinstance(raw, dict) else {})
    if not isinstance(cleaned, dict):
        cleaned = {}
    cleaned["n_legacy_snapshots"] = cleaned.get("n_consensus_snapshots")
    cleaned["n_verified_snapshots"] = cleaned.get("n_receipt_verified_snapshots")
    n_snap = cleaned.get("n_consensus_snapshots")
    n_verified = cleaned.get("n_receipt_verified_snapshots")
    cleaned["legacy_unverified"] = not (
        isinstance(n_snap, int)
        and not isinstance(n_snap, bool)
        and isinstance(n_verified, int)
        and not isinstance(n_verified, bool)
        and n_snap > 0
        and n_verified == n_snap
    )
    return _cio_readiness_envelope(
        cleaned,
        audience="operator",
        authorized=True,
        authorization="operator",
    )


def _data_repair_route_payload(payload: dict[str, Any], *, audience: str, authorized: bool) -> dict[str, Any]:
    from core.research_data_repair_readiness import compact_research_data_repair_diagnostic

    compact = compact_research_data_repair_diagnostic(payload)
    compact["reason"] = payload.get("reason")
    compact["audience"] = audience
    compact["hash_mismatches"] = list(payload.get("hash_mismatches") or [])
    compact["can_promote"] = False
    compact["qualification"] = payload.get("qualification") or compact.get("qualification")
    compact["status"] = payload.get("status") or compact.get("status")
    compact["measured"] = _verified_repair_measured(compact)
    authorization = "operator" if authorized else "not_authorized"
    return _cio_readiness_envelope(
        compact,
        audience=audience,
        authorized=authorized,
        authorization=authorization,
    )


@router.get("/api/research-desk/industry-total-return-evidence", response_model=ApiResponse)
def research_industry_total_return_evidence() -> ApiResponse:
    try:
        from core.industry_total_return_evidence import load_industry_total_return_evidence

        payload = load_industry_total_return_evidence(audience="operator")
        authorized = bool(payload.get("authorized") is True and payload.get("audience") == "operator")
        enveloped = _cio_readiness_envelope(
            payload if isinstance(payload, dict) else {},
            audience="operator",
            authorized=authorized,
            authorization="operator" if authorized else "not_authorized",
        )
        return _ok(_json_payload(enveloped))
    except Exception as exc:
        return _err("research_industry_total_return_evidence", exc)


@router.get("/api/research-desk/data-repair-readiness", response_model=ApiResponse)
def research_data_repair_readiness() -> ApiResponse:
    try:
        from core.research_data_repair_readiness import build_research_data_repair_readiness

        scope = operator_data_repair_evidence_scope()
        payload = build_research_data_repair_readiness(
            evidence_scope=scope or None,
            audience="operator",
            as_of=market_today(),
        )
        hash_checks = payload.get("hash_checks") if isinstance(payload, dict) else {}
        authorized = bool(scope) and isinstance(hash_checks, dict)
        return _ok(_json_payload(_data_repair_route_payload(payload, audience="operator", authorized=authorized)))
    except Exception as exc:
        return _err("research_data_repair_readiness", exc)


@router.get("/api/research-desk/prospective-readiness-audit", response_model=ApiResponse)
def research_prospective_readiness_audit() -> ApiResponse:
    try:
        try:
            from research.edge_prospective_readiness_audit import audit_prospective_readiness
        except ImportError:
            unavailable = _cio_readiness_envelope(
                {
                    "schema_id": "edge_prospective_readiness_audit_v1",
                    "status": "unavailable",
                    "available": False,
                    "reason": "prospective_audit_module_unavailable",
                    "n_consensus_snapshots": None,
                    "n_legacy_snapshots": None,
                    "n_receipt_verified_snapshots": None,
                    "n_verified_snapshots": None,
                    "n_events": None,
                    "real_events_stored": None,
                    "n_event_observations": None,
                    "e1_status": "UNMEASURED",
                    "m1_status": "UNMEASURED",
                },
                audience="operator",
                authorized=False,
                authorization="not_authorized",
            )
            return _ok(_json_payload(unavailable))

        compact_dir = operator_market_terrain_scope().get("compact_dir")
        compact_path = _plain_existing_dir(Path(compact_dir)) if compact_dir else None
        if compact_path is None or not _path_inside(compact_path, _REPO_ROOT):
            closed = _cio_readiness_envelope(
                {
                    "schema_id": "edge_prospective_readiness_audit_v1",
                    "status": "unavailable",
                    "reason": "compact_dir_unverified",
                    "n_consensus_snapshots": None,
                    "n_legacy_snapshots": None,
                    "n_receipt_verified_snapshots": None,
                    "n_verified_snapshots": None,
                    "n_events": None,
                    "real_events_stored": None,
                    "n_event_observations": None,
                    "e1_status": "UNMEASURED",
                    "m1_status": "UNMEASURED",
                },
                audience="operator",
                authorized=False,
                authorization="not_authorized",
            )
            return _ok(_json_payload(closed))
        raw = audit_prospective_readiness(skill_dir=SKILL_DIR, compact_dir=compact_path)
        if not isinstance(raw, dict):
            raw = {
                "schema_id": "edge_prospective_readiness_audit_v1",
                "status": "unavailable",
                "reason": "prospective_audit_payload_invalid",
                "n_consensus_snapshots": None,
                "n_events": None,
            }
        elif raw.get("ledger_read_error") == "missing" and not raw.get("reason"):
            raw = {**raw, "reason": "prospective_ledger_missing"}
        elif raw.get("ledger_read_error") == "malformed" and not raw.get("reason"):
            raw = {**raw, "reason": "prospective_ledger_malformed"}
        payload = compact_operator_prospective_readiness_audit(raw)
        if _contains_abs_path(payload):
            return _ok(
                _json_payload(
                    _cio_readiness_envelope(
                        {
                            "schema_id": "edge_prospective_readiness_audit_v1",
                            "status": "invalid",
                            "reason": "path_leak_blocked",
                            "n_consensus_snapshots": None,
                            "n_events": None,
                        },
                        audience="operator",
                        authorized=False,
                        authorization="not_authorized",
                    )
                )
            )
        return _ok(_json_payload(payload))
    except Exception as exc:
        return _err("research_prospective_readiness_audit", exc)


def _verified_repair_measured(compact: dict[str, Any]) -> dict[str, Any]:
    measured_in: Any = compact.get("measured") if isinstance(compact.get("measured"), dict) else {}
    measured = {key: value for key, value in measured_in.items() if key not in _DATA_REPAIR_DROP_MEASURED}
    hash_checks: Any = compact.get("hash_checks") if isinstance(compact.get("hash_checks"), dict) else {}
    failed = int(hash_checks.get("failed") or 0)
    missing = int(hash_checks.get("missing") or 0)
    hashed = hash_checks.get("hashed")
    verified = hash_checks.get("verified")
    unverified = failed > 0 or missing > 0
    if hashed is not None and verified is not None and hashed != verified:
        unverified = True
    if unverified:
        return {key: None for key in measured}
    return measured


def operator_watchlist_compact_scope() -> dict[str, str]:
    """Inject the verified repo compact root. Callers cannot supply a directory."""
    from core.research_watchlist_market_data import TRUSTED_COMPACT_ROOT

    candidate = _REPO_ROOT / _WATCHLIST_COMPACT_RELATIVE
    verified = _plain_existing_dir(candidate)
    if verified is None or not _path_inside(verified, _REPO_ROOT):
        return {}
    try:
        trusted = TRUSTED_COMPACT_ROOT.resolve()
    except OSError:
        return {}
    if verified != trusted:
        return {}
    if _plain_existing_dir(verified / "eod") is None:
        return {}
    extra = verified / "eod_extra"
    if extra.exists() and _plain_existing_dir(extra) is None:
        return {}
    return {"compact_dir": str(verified)}


def operator_macro_evidence_scope() -> dict[str, str]:
    """Inject the fixed isolated FRED evidence directory. No caller directory."""
    verified = _plain_existing_dir(_MACRO_EVIDENCE_DIR)
    if verified is None:
        return {}
    return {"evidence_dir": str(verified)}


def _watchlist_query_tickers(raw: Any) -> list[str]:
    text = _query_param_text(raw, "")
    if not text.strip():
        return []
    return [part.strip() for part in text.split(",")]


def _watchlist_identity_ok(payload: dict[str, Any], *, as_of: str, tickers: list[str]) -> bool:
    from core.research_watchlist_market_data import parse_iso_as_of

    cutoff = parse_iso_as_of(as_of)
    if cutoff is None:
        return payload.get("as_of") == as_of
    if payload.get("as_of") != cutoff.isoformat():
        return False
    if payload.get("status") in {"rejected", "invalid"}:
        return True
    if payload.get("authorized") is not True:
        return True
    requested: list[str] = []
    seen: set[str] = set()
    for item in tickers:
        symbol = str(item).strip().upper()
        if not symbol or symbol in seen:
            continue
        seen.add(symbol)
        requested.append(symbol)
    echoed = payload.get("tickers")
    if echoed != requested:
        return False
    rows: Any = payload.get("rows") if isinstance(payload.get("rows"), list) else []
    if [row.get("ticker") for row in rows if isinstance(row, dict)] != requested:
        return False
    return True


def _closed_watchlist_payload(*, as_of: Any, reason: str, authorized: bool) -> dict[str, Any]:
    from core.research_watchlist_market_data import assemble_watchlist_market_data

    payload = assemble_watchlist_market_data([], as_of, None, audience="operator")
    closed = _cio_readiness_envelope(
        payload if isinstance(payload, dict) else {},
        audience="operator",
        authorized=authorized,
        authorization="operator" if authorized else "not_authorized",
    )
    closed["status"] = "unavailable"
    closed["reason"] = reason
    closed["tickers"] = []
    closed["rows"] = []
    closed["count"] = 0
    closed["measured_count"] = 0
    closed["benchmark"] = None
    return closed


def _closed_macro_payload(*, as_of: Any, reason: str, authorized: bool) -> dict[str, Any]:
    from core.research_macro_sources import build_research_macro_sources

    payload = build_research_macro_sources(as_of, None, audience="operator")
    closed = _cio_readiness_envelope(
        payload if isinstance(payload, dict) else {},
        audience="operator",
        authorized=authorized,
        authorization="operator" if authorized else "not_authorized",
    )
    closed["status"] = "unavailable"
    closed["reason"] = reason
    closed["series"] = []
    closed["measured_count"] = 0
    closed["retrieved_at"] = None
    return closed


@router.get("/api/research-desk/watchlist-market-data", response_model=ApiResponse)
def research_watchlist_market_data(
    tickers: str = Query(..., max_length=_WATCHLIST_TICKERS_MAX_LEN),
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    try:
        from core.research_watchlist_market_data import assemble_watchlist_market_data

        cutoff = _query_param_text(as_of, "")
        requested = _watchlist_query_tickers(tickers)
        scope = operator_watchlist_compact_scope()
        if not scope:
            return _ok(
                _json_payload(
                    _closed_watchlist_payload(as_of=cutoff, reason="compact_dir_unverified", authorized=False)
                )
            )
        payload = assemble_watchlist_market_data(requested, cutoff, scope, audience="operator")
        enveloped = _cio_readiness_envelope(
            payload if isinstance(payload, dict) else {},
            audience="operator",
            authorized=bool(payload.get("authorized") is True),
            authorization="operator" if payload.get("authorized") is True else "not_authorized",
        )
        if not _watchlist_identity_ok(enveloped, as_of=cutoff, tickers=requested):
            return _ok(
                _json_payload(
                    _closed_watchlist_payload(as_of=cutoff, reason="response_identity_mismatch", authorized=False)
                )
            )
        if _contains_abs_path(enveloped):
            return _ok(
                _json_payload(_closed_watchlist_payload(as_of=cutoff, reason="path_leak_blocked", authorized=False))
            )
        return _ok(_json_payload(enveloped))
    except Exception as exc:
        return _err("research_watchlist_market_data", exc)


@router.get("/api/research-desk/macro-sources", response_model=ApiResponse)
def research_macro_sources(as_of: str = Query(..., max_length=32)) -> ApiResponse:
    try:
        from core.research_macro_sources import build_research_macro_sources, parse_iso_as_of

        cutoff = _query_param_text(as_of, "")
        scope = operator_macro_evidence_scope()
        if not scope:
            return _ok(
                _json_payload(_closed_macro_payload(as_of=cutoff, reason="evidence_dir_unverified", authorized=False))
            )
        payload = build_research_macro_sources(cutoff, scope, audience="operator")
        enveloped = _cio_readiness_envelope(
            payload if isinstance(payload, dict) else {},
            audience="operator",
            authorized=bool(payload.get("authorized") is True),
            authorization="operator" if payload.get("authorized") is True else "not_authorized",
        )
        parsed = parse_iso_as_of(cutoff)
        expected_as_of = parsed.isoformat() if parsed is not None else cutoff
        if enveloped.get("as_of") != expected_as_of:
            return _ok(
                _json_payload(
                    _closed_macro_payload(as_of=cutoff, reason="response_identity_mismatch", authorized=False)
                )
            )
        if _contains_abs_path(enveloped):
            return _ok(_json_payload(_closed_macro_payload(as_of=cutoff, reason="path_leak_blocked", authorized=False)))
        return _ok(_json_payload(enveloped))
    except Exception as exc:
        return _err("research_macro_sources", exc)


def operator_cached_screener_scope() -> dict[str, str]:
    """Inject the verified fixed snapshot directory. Callers cannot supply a directory."""
    from core.research_cached_screener import TRUSTED_SNAPSHOT_ROOT

    verified = _plain_existing_dir(_CACHED_SCREENER_SNAPSHOT_DIR)
    if verified is None:
        return {}
    try:
        trusted = TRUSTED_SNAPSHOT_ROOT.resolve()
    except OSError:
        return {}
    if verified != trusted:
        return {}
    snapshot_file = verified / "snapshot.json"
    metadata_file = verified / "metadata.json"
    if not snapshot_file.is_file() or not metadata_file.is_file():
        return {}
    return {"snapshot_dir": str(verified)}


def _closed_cached_screener_payload(*, as_of: Any, reason: str, authorized: bool) -> dict[str, Any]:
    from core.research_cached_screener import load_cached_screener_snapshot, parse_iso_as_of

    parsed = parse_iso_as_of(as_of) if isinstance(as_of, str) else None
    safe_as_of = parsed.isoformat() if parsed is not None else None
    payload = load_cached_screener_snapshot(None, audience="operator", as_of=safe_as_of)
    closed = _cio_readiness_envelope(
        payload if isinstance(payload, dict) else {},
        audience="operator",
        authorized=authorized,
        authorization="operator" if authorized else "not_authorized",
    )
    closed["status"] = "unavailable" if closed.get("status") != "invalid" else "invalid"
    if reason:
        closed["reason"] = reason
    closed["as_of"] = safe_as_of
    closed["rows"] = []
    closed["rejected"] = []
    closed["counts"] = {}
    return closed


@router.get("/api/research-desk/cached-screener", response_model=ApiResponse)
def research_cached_screener(as_of: str = Query(..., max_length=32)) -> ApiResponse:
    try:
        from core.research_cached_screener import FIXED_AS_OF, load_cached_screener_snapshot, parse_iso_as_of

        cutoff = _query_param_text(as_of, "")
        parsed = parse_iso_as_of(cutoff)
        if parsed is None:
            closed = _closed_cached_screener_payload(
                as_of=None,
                reason="invalid_as_of",
                authorized=True,
            )
            closed["status"] = "invalid"
            closed["as_of"] = None
            return _ok(_json_payload(closed))
        if parsed.isoformat() != FIXED_AS_OF:
            closed = _closed_cached_screener_payload(
                as_of=parsed.isoformat(),
                reason="as_of_must_be_fixed_cutoff",
                authorized=True,
            )
            closed["status"] = "invalid"
            return _ok(_json_payload(closed))
        scope = operator_cached_screener_scope()
        if not scope:
            return _ok(
                _json_payload(
                    _closed_cached_screener_payload(
                        as_of=parsed.isoformat(),
                        reason="snapshot_dir_unverified",
                        authorized=False,
                    )
                )
            )
        payload = load_cached_screener_snapshot(scope, audience="operator", as_of=parsed.isoformat())
        enveloped = _cio_readiness_envelope(
            payload if isinstance(payload, dict) else {},
            audience="operator",
            authorized=bool(payload.get("authorized") is True),
            authorization="operator" if payload.get("authorized") is True else "not_authorized",
        )
        expected_as_of = parsed.isoformat()
        if enveloped.get("status") not in {"invalid"} and enveloped.get("as_of") != expected_as_of:
            return _ok(
                _json_payload(
                    _closed_cached_screener_payload(
                        as_of=cutoff,
                        reason="response_identity_mismatch",
                        authorized=False,
                    )
                )
            )
        if _contains_abs_path(enveloped):
            return _ok(
                _json_payload(
                    _closed_cached_screener_payload(
                        as_of=cutoff,
                        reason="path_leak_blocked",
                        authorized=False,
                    )
                )
            )
        return _ok(_json_payload(enveloped))
    except Exception as exc:
        return _err("research_cached_screener", exc)


def _unexpected_query_keys(request: Request, allowed: frozenset[str]) -> bool:
    params = request.query_params
    for key in params.keys():
        if key not in allowed:
            return True
        if len(params.getlist(key)) != 1:
            return True
    return False


def _operating_history_query_as_of(value: Any) -> str | None:
    text = _query_param_text(value, "").strip()
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        return None
    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        return None
    return parsed.isoformat() if parsed.isoformat() == text else None


def _operating_history_query_ticker(value: Any) -> str | None:
    text = _query_param_text(value, "").strip().upper()
    return text if text in _OPERATING_HISTORY_TICKERS else None


def operator_company_operating_history_scope() -> dict[str, str]:
    """Inject the reviewed compact, companyfacts ZIP, and saved submissions paths."""
    compact = _plain_existing_dir(_OPERATING_HISTORY_COMPACT_DIR)
    zip_path = _plain_existing_file(_OPERATING_HISTORY_COMPANYFACTS_ZIP)
    submissions = _plain_existing_dir(_OPERATING_HISTORY_SUBMISSIONS_DIR)
    if compact is None or zip_path is None or submissions is None:
        return {}
    if zip_path.name != "companyfacts.zip":
        return {}
    if _plain_existing_file(compact / "cik_map.csv") is None:
        return {}
    return {
        "compact_dir": str(compact),
        "companyfacts_zip": str(zip_path),
        "submissions_dir": str(submissions),
        "source_profile": "reviewed_live",
    }


def _closed_company_operating_history_payload(
    *,
    ticker: str | None,
    as_of: str | None,
    reason: str,
    authorized: bool,
    status: str,
) -> dict[str, Any]:
    closed = _cio_readiness_envelope(
        {
            "schema_id": "research_company_operating_history_v1",
            "ok": False,
            "ticker": ticker,
            "as_of": as_of,
            "status": status,
            "reason": reason,
            "identity": None,
            "quarters": [],
            "quarter_count": None,
            "receipts": [],
            "vintage": "latest_vintage_non_pit",
            "pit_certified": False,
            "pit_eligible": False,
            "backtest_eligible": False,
            "consensus": None,
            "recommendation": None,
            "valuation": None,
            "alpha": None,
            "source_profile": None,
            "warnings": [reason],
            "provenance": {"abspath_omitted": True, "local_reads": False},
        },
        audience="operator",
        authorized=authorized,
        authorization="operator" if authorized else "not_authorized",
    )
    closed["quarters"] = []
    closed["receipts"] = []
    closed["quarter_count"] = None
    closed["recommendation"] = None
    closed["promotion"] = False
    closed["pit_certified"] = False
    closed["pit_eligible"] = False
    closed["backtest_eligible"] = False
    return closed


def _operating_history_response_pins_ok(payload: dict[str, Any], ticker: str) -> bool:
    from core.research_company_operating_history import REVIEWED_PINS

    pin = REVIEWED_PINS.get(ticker) or {}
    provenance: Any = payload.get("provenance") if isinstance(payload.get("provenance"), dict) else {}
    companyfacts: Any = provenance.get("companyfacts") if isinstance(provenance.get("companyfacts"), dict) else {}
    submissions: Any = provenance.get("submissions") if isinstance(provenance.get("submissions"), dict) else {}
    identity: Any = payload.get("identity") if isinstance(payload.get("identity"), dict) else {}
    return (
        payload.get("source_profile") == "reviewed_live"
        and identity.get("cik") == pin.get("cik")
        and companyfacts.get("sha256") == pin.get("member_sha256")
        and companyfacts.get("bytes") == pin.get("member_bytes")
        and submissions.get("sha256") == pin.get("submissions_sha256")
        and submissions.get("bytes") == pin.get("submissions_bytes")
        and companyfacts.get("extracted") is False
    )


@router.get("/api/research-desk/company-operating-history", response_model=ApiResponse)
def research_company_operating_history(
    request: Request,
    ticker: str = Query(..., max_length=16),
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    try:
        if _unexpected_query_keys(request, frozenset({"ticker", "as_of"})):
            return _ok(
                _json_payload(
                    _closed_company_operating_history_payload(
                        ticker=None,
                        as_of=None,
                        reason="unexpected_query_parameter",
                        authorized=True,
                        status="invalid",
                    )
                )
            )
        parsed_as_of = _operating_history_query_as_of(as_of)
        parsed_ticker = _operating_history_query_ticker(ticker)
        if parsed_as_of is None:
            return _ok(
                _json_payload(
                    _closed_company_operating_history_payload(
                        ticker=parsed_ticker,
                        as_of=None,
                        reason="invalid_as_of",
                        authorized=True,
                        status="invalid",
                    )
                )
            )
        if parsed_as_of != _OPERATING_HISTORY_AS_OF:
            return _ok(
                _json_payload(
                    _closed_company_operating_history_payload(
                        ticker=parsed_ticker,
                        as_of=parsed_as_of,
                        reason="as_of_must_be_fixed_cutoff",
                        authorized=True,
                        status="invalid",
                    )
                )
            )
        if parsed_ticker is None:
            return _ok(
                _json_payload(
                    _closed_company_operating_history_payload(
                        ticker=None,
                        as_of=parsed_as_of,
                        reason="ticker_not_reviewed",
                        authorized=True,
                        status="rejected",
                    )
                )
            )
        scope = operator_company_operating_history_scope()
        if not scope:
            return _ok(
                _json_payload(
                    _closed_company_operating_history_payload(
                        ticker=parsed_ticker,
                        as_of=parsed_as_of,
                        reason="source_scope_unverified",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        from core.research_company_operating_history import assemble_company_operating_history

        payload = assemble_company_operating_history(
            parsed_ticker,
            parsed_as_of,
            scope,
            audience="operator",
        )
        enveloped = _cio_readiness_envelope(
            payload if isinstance(payload, dict) else {},
            audience="operator",
            authorized=bool(payload.get("authorized") is True),
            authorization="operator" if payload.get("authorized") is True else "not_authorized",
        )
        if enveloped.get("ticker") != parsed_ticker or enveloped.get("as_of") != parsed_as_of:
            return _ok(
                _json_payload(
                    _closed_company_operating_history_payload(
                        ticker=parsed_ticker,
                        as_of=parsed_as_of,
                        reason="response_identity_mismatch",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        if enveloped.get("status") not in {"ok", "partial"}:
            return _ok(
                _json_payload(
                    _closed_company_operating_history_payload(
                        ticker=parsed_ticker,
                        as_of=parsed_as_of,
                        reason=str(enveloped.get("reason") or "unavailable"),
                        authorized=bool(enveloped.get("authorized") is True),
                        status=str(enveloped.get("status") or "unavailable"),
                    )
                )
            )
        if not _operating_history_response_pins_ok(enveloped, parsed_ticker):
            return _ok(
                _json_payload(
                    _closed_company_operating_history_payload(
                        ticker=parsed_ticker,
                        as_of=parsed_as_of,
                        reason="reviewed_source_pin_mismatch",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        if accepted_after(enveloped, parsed_as_of):
            return _ok(
                _json_payload(
                    _closed_company_operating_history_payload(
                        ticker=parsed_ticker,
                        as_of=parsed_as_of,
                        reason="filing_accepted_after_as_of",
                        authorized=True,
                        status="unavailable",
                    )
                )
            )
        if _contains_abs_path(enveloped):
            return _ok(
                _json_payload(
                    _closed_company_operating_history_payload(
                        ticker=parsed_ticker,
                        as_of=parsed_as_of,
                        reason="path_leak_blocked",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        enveloped["recommendation"] = None
        enveloped["promotion"] = False
        enveloped["pit_eligible"] = False
        enveloped["backtest_eligible"] = False
        return _ok(_json_payload(enveloped))
    except Exception as exc:
        return _err("research_company_operating_history", exc)


def _relationship_study_query_tickers(raw: Any) -> list[str] | None:
    text = _query_param_text(raw, "").strip()
    if not text:
        return None
    ordered: list[str] = []
    seen: set[str] = set()
    for part in text.split(","):
        symbol = part.strip().upper()
        if not symbol or symbol not in _RELATIONSHIP_STUDY_REVIEWED or symbol in seen:
            return None
        seen.add(symbol)
        ordered.append(symbol)
    if not ordered or len(ordered) > 6:
        return None
    return ordered


def operator_relationship_study_scope() -> dict[str, str]:
    """Inject the verified compact root. Callers cannot supply a directory."""
    from core.research_relationship_study import TRUSTED_COMPACT_ROOT

    return _trusted_compact_scope(_RELATIONSHIP_STUDY_COMPACT_DIR, TRUSTED_COMPACT_ROOT)



_PIN_STATE_KEYS = (
    "pin_state",
    "reverify_required",
    "pin_notice",
    "pin_manifest_version",
    "pin_mismatches",
)


def _copy_pin_state(closed: dict[str, Any], source: dict[str, Any]) -> dict[str, Any]:
    """Keep the explicit price-pin state when a closed core payload is re-wrapped."""
    if source.get("pin_state") == "data_refreshed_reverify_required":
        for key in _PIN_STATE_KEYS:
            if key in source:
                closed[key] = source[key]
    return closed


def _closed_relationship_study_payload(
    *,
    tickers: list[str] | None,
    as_of: str | None,
    reason: str,
    authorized: bool,
    status: str,
) -> dict[str, Any]:
    reviewed = ["AAPL", "NVDA", "CVX", "CAT", "WMT", "SPY"]
    closed = _cio_readiness_envelope(
        {
            "schema_id": "research_relationship_study_v1",
            "tickers": tickers or [],
            "as_of": as_of,
            "status": status,
            "reason": reason,
            "count": None,
            "universe": {
                "kind": "constrained_five_name_study",
                "historical_qualification": False,
                "allowlist": reviewed,
                "accepted_universe": reviewed,
                "requested": tickers or [],
                "benchmark": "SPY",
                "five_name_study": list(_RELATIONSHIP_STUDY_FIVE),
                "not_a_trade_rank": True,
            },
            "window": {},
            "coverage": {},
            "series": [],
            "pairs": [],
            "matrix": {"tickers": [], "raw": [], "residual": [], "down_market": [], "missing_is_null": True},
            "promotion": False,
            "places_order": False,
            "trade_rank": False,
            "causal_claim": False,
            "price_only": True,
            "forward_fill": False,
            "abspath_omitted": True,
        },
        audience="operator",
        authorized=authorized,
        authorization="operator" if authorized else "not_authorized",
    )
    closed["count"] = None
    closed["pairs"] = []
    closed["series"] = []
    closed["trade_rank"] = False
    closed["causal_claim"] = False
    closed["promotion"] = False
    return closed


def _sanitize_relationship_universe(universe: Any) -> Any:
    reviewed = ["AAPL", "NVDA", "CVX", "CAT", "WMT", "SPY"]
    if not isinstance(universe, dict):
        return universe
    cleaned = dict(universe)
    cleaned["allowlist"] = list(reviewed)
    cleaned["accepted_universe"] = list(reviewed)
    cleaned.pop("liquid_issuers", None)
    return cleaned


def _sanitize_relationship_study_payload(payload: dict[str, Any]) -> dict[str, Any]:
    payload["universe"] = _sanitize_relationship_universe(payload.get("universe"))
    renderer = payload.get("renderer")
    if isinstance(renderer, dict):
        renderer = dict(renderer)
        renderer["universe"] = _sanitize_relationship_universe(renderer.get("universe"))
        payload["renderer"] = renderer
    payload["trade_rank"] = False
    payload["causal_claim"] = False
    payload["promotion"] = False
    payload["alpha_claim"] = False
    return payload


@router.get("/api/research-desk/relationship-study", response_model=ApiResponse)
def research_relationship_study(
    request: Request,
    tickers: str = Query(..., max_length=64),
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    try:
        if _unexpected_query_keys(request, frozenset({"tickers", "as_of"})):
            return _ok(
                _json_payload(
                    _closed_relationship_study_payload(
                        tickers=None,
                        as_of=None,
                        reason="unexpected_query_parameter",
                        authorized=True,
                        status="invalid",
                    )
                )
            )
        parsed_as_of = _operating_history_query_as_of(as_of)
        parsed_tickers = _relationship_study_query_tickers(tickers)
        if parsed_as_of is None:
            return _ok(
                _json_payload(
                    _closed_relationship_study_payload(
                        tickers=parsed_tickers,
                        as_of=None,
                        reason="invalid_as_of",
                        authorized=True,
                        status="invalid",
                    )
                )
            )
        if parsed_as_of != _RELATIONSHIP_STUDY_AS_OF:
            return _ok(
                _json_payload(
                    _closed_relationship_study_payload(
                        tickers=parsed_tickers,
                        as_of=parsed_as_of,
                        reason="as_of_must_be_fixed_cutoff",
                        authorized=True,
                        status="invalid",
                    )
                )
            )
        if parsed_tickers is None:
            return _ok(
                _json_payload(
                    _closed_relationship_study_payload(
                        tickers=None,
                        as_of=parsed_as_of,
                        reason="ticker_not_reviewed",
                        authorized=True,
                        status="rejected",
                    )
                )
            )
        scope = operator_relationship_study_scope()
        if not scope:
            return _ok(
                _json_payload(
                    _closed_relationship_study_payload(
                        tickers=parsed_tickers,
                        as_of=parsed_as_of,
                        reason="compact_dir_unverified",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        from core.research_relationship_study import TRUSTED_COMPACT_ROOT, assemble_relationship_study

        if Path(scope["compact_dir"]).resolve() != TRUSTED_COMPACT_ROOT:
            return _ok(
                _json_payload(
                    _closed_relationship_study_payload(
                        tickers=parsed_tickers,
                        as_of=parsed_as_of,
                        reason="compact_dir_unverified",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )

        payload = assemble_relationship_study(parsed_tickers, parsed_as_of, scope, audience="operator")
        enveloped = _sanitize_relationship_study_payload(
            _cio_readiness_envelope(
                payload if isinstance(payload, dict) else {},
                audience="operator",
                authorized=bool(payload.get("authorized") is True),
                authorization="operator" if payload.get("authorized") is True else "not_authorized",
            )
        )
        closed_no_rows = (
            enveloped.get("status") not in {"ok", "partial"}
            and not (enveloped.get("pairs") or [])
            and not (enveloped.get("series") or [])
        )
        if closed_no_rows:
            core_as_of = enveloped.get("as_of")
            if core_as_of not in {parsed_as_of, None}:
                return _ok(
                    _json_payload(
                        _closed_relationship_study_payload(
                            tickers=parsed_tickers,
                            as_of=parsed_as_of,
                            reason="response_identity_mismatch",
                            authorized=False,
                            status="unavailable",
                        )
                    )
                )
            if _contains_abs_path(enveloped):
                return _ok(
                    _json_payload(
                        _closed_relationship_study_payload(
                            tickers=parsed_tickers,
                            as_of=parsed_as_of,
                            reason="path_leak_blocked",
                            authorized=False,
                            status="unavailable",
                        )
                    )
                )
            return _ok(
                _json_payload(
                    _copy_pin_state(
                        _closed_relationship_study_payload(
                            tickers=parsed_tickers,
                            as_of=parsed_as_of,
                            reason=str(enveloped.get("reason") or "unavailable"),
                            authorized=bool(enveloped.get("authorized") is True),
                            status=str(enveloped.get("status") or "unavailable"),
                        ),
                        enveloped,
                    )
                )
            )
        if enveloped.get("tickers") != parsed_tickers or enveloped.get("as_of") != parsed_as_of:
            return _ok(
                _json_payload(
                    _closed_relationship_study_payload(
                        tickers=parsed_tickers,
                        as_of=parsed_as_of,
                        reason="response_identity_mismatch",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        if _contains_abs_path(enveloped):
            return _ok(
                _json_payload(
                    _closed_relationship_study_payload(
                        tickers=parsed_tickers,
                        as_of=parsed_as_of,
                        reason="path_leak_blocked",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        return _ok(_json_payload(enveloped))
    except Exception as exc:
        return _err("research_relationship_study", exc)


def _tail_risk_query_tickers(raw: Any) -> list[str] | None:
    text = _query_param_text(raw, "").strip()
    if not text:
        return None
    ordered: list[str] = []
    seen: set[str] = set()
    for part in text.split(","):
        symbol = part.strip().upper()
        if not symbol or symbol not in _TAIL_RISK_TICKERS or symbol in seen:
            return None
        seen.add(symbol)
        ordered.append(symbol)
    if not ordered or len(ordered) > 5:
        return None
    return ordered


def operator_tail_risk_evidence_scope() -> dict[str, str]:
    """Inject the verified compact root. Callers cannot supply a directory."""
    from core.research_tail_risk_evidence import TRUSTED_COMPACT_ROOT

    return _trusted_compact_scope(_TAIL_RISK_COMPACT_DIR, TRUSTED_COMPACT_ROOT)


def _closed_tail_risk_evidence_payload(
    *,
    tickers: list[str] | None,
    as_of: str | None,
    reason: str,
    authorized: bool,
    status: str,
) -> dict[str, Any]:
    closed = _cio_readiness_envelope(
        {
            "schema_id": "research_tail_risk_evidence_v1",
            "tickers": tickers or [],
            "as_of": as_of,
            "status": status,
            "reason": reason,
            "count": None,
            "measured_count": None,
            "benchmark": None,
            "rows": [],
            "windows": [],
            "calendar_holes": [],
            "price_basis": None,
            "forward_fill": False,
            "forward_var": False,
            "historic_close_price_tails": True,
            "risk_capacity": False,
            "order_size": False,
            "alpha": False,
            "correlations": False,
            "price_only": True,
            "promotion": False,
            "places_order": False,
            "abspath_omitted": True,
        },
        audience="operator",
        authorized=authorized,
        authorization="operator" if authorized else "not_authorized",
    )
    closed["count"] = None
    closed["measured_count"] = None
    closed["rows"] = []
    closed["benchmark"] = None
    closed["forward_var"] = False
    closed["risk_capacity"] = False
    closed["order_size"] = False
    closed["alpha"] = False
    closed["promotion"] = False
    return closed


def _sanitize_tail_risk_evidence_payload(payload: dict[str, Any]) -> dict[str, Any]:
    payload["forward_var"] = False
    payload["risk_capacity"] = False
    payload["order_size"] = False
    payload["alpha"] = False
    payload["promotion"] = False
    payload["alpha_claim"] = False
    payload["places_order"] = False
    return payload


@router.get("/api/research-desk/tail-risk-evidence", response_model=ApiResponse)
def research_tail_risk_evidence(
    request: Request,
    tickers: str = Query(..., max_length=64),
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    try:
        if _unexpected_query_keys(request, frozenset({"tickers", "as_of"})):
            return _ok(
                _json_payload(
                    _closed_tail_risk_evidence_payload(
                        tickers=None,
                        as_of=None,
                        reason="unexpected_query_parameter",
                        authorized=True,
                        status="invalid",
                    )
                )
            )
        parsed_as_of = _operating_history_query_as_of(as_of)
        parsed_tickers = _tail_risk_query_tickers(tickers)
        if parsed_as_of is None:
            return _ok(
                _json_payload(
                    _closed_tail_risk_evidence_payload(
                        tickers=parsed_tickers,
                        as_of=None,
                        reason="invalid_as_of",
                        authorized=True,
                        status="invalid",
                    )
                )
            )
        if parsed_as_of != _TAIL_RISK_AS_OF:
            return _ok(
                _json_payload(
                    _closed_tail_risk_evidence_payload(
                        tickers=parsed_tickers,
                        as_of=parsed_as_of,
                        reason="as_of_must_be_fixed_cutoff",
                        authorized=True,
                        status="invalid",
                    )
                )
            )
        if parsed_tickers is None:
            return _ok(
                _json_payload(
                    _closed_tail_risk_evidence_payload(
                        tickers=None,
                        as_of=parsed_as_of,
                        reason="ticker_not_reviewed",
                        authorized=True,
                        status="rejected",
                    )
                )
            )
        scope = operator_tail_risk_evidence_scope()
        if not scope:
            return _ok(
                _json_payload(
                    _closed_tail_risk_evidence_payload(
                        tickers=parsed_tickers,
                        as_of=parsed_as_of,
                        reason="compact_dir_unverified",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        from core.research_tail_risk_evidence import TRUSTED_COMPACT_ROOT, assemble_tail_risk_evidence

        if Path(scope["compact_dir"]).resolve() != TRUSTED_COMPACT_ROOT:
            return _ok(
                _json_payload(
                    _closed_tail_risk_evidence_payload(
                        tickers=parsed_tickers,
                        as_of=parsed_as_of,
                        reason="compact_dir_unverified",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        payload = assemble_tail_risk_evidence(parsed_tickers, parsed_as_of, scope, audience="operator")
        enveloped = _sanitize_tail_risk_evidence_payload(
            _cio_readiness_envelope(
                payload if isinstance(payload, dict) else {},
                audience="operator",
                authorized=bool(payload.get("authorized") is True),
                authorization="operator" if payload.get("authorized") is True else "not_authorized",
            )
        )
        closed_no_rows = (
            enveloped.get("status") not in {"ok", "partial"}
            and not (enveloped.get("rows") or [])
            and enveloped.get("benchmark") in (None, {})
        )
        if closed_no_rows:
            core_as_of = enveloped.get("as_of")
            if core_as_of not in {parsed_as_of, None}:
                return _ok(
                    _json_payload(
                        _closed_tail_risk_evidence_payload(
                            tickers=parsed_tickers,
                            as_of=parsed_as_of,
                            reason="response_identity_mismatch",
                            authorized=False,
                            status="unavailable",
                        )
                    )
                )
            if _contains_abs_path(enveloped):
                return _ok(
                    _json_payload(
                        _closed_tail_risk_evidence_payload(
                            tickers=parsed_tickers,
                            as_of=parsed_as_of,
                            reason="path_leak_blocked",
                            authorized=False,
                            status="unavailable",
                        )
                    )
                )
            return _ok(
                _json_payload(
                    _copy_pin_state(
                        _closed_tail_risk_evidence_payload(
                            tickers=parsed_tickers,
                            as_of=parsed_as_of,
                            reason=str(enveloped.get("reason") or "unavailable"),
                            authorized=bool(enveloped.get("authorized") is True),
                            status=str(enveloped.get("status") or "unavailable"),
                        ),
                        enveloped,
                    )
                )
            )
        if enveloped.get("tickers") != parsed_tickers or enveloped.get("as_of") != parsed_as_of:
            return _ok(
                _json_payload(
                    _closed_tail_risk_evidence_payload(
                        tickers=parsed_tickers,
                        as_of=parsed_as_of,
                        reason="response_identity_mismatch",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        if _contains_abs_path(enveloped):
            return _ok(
                _json_payload(
                    _closed_tail_risk_evidence_payload(
                        tickers=parsed_tickers,
                        as_of=parsed_as_of,
                        reason="path_leak_blocked",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        return _ok(_json_payload(enveloped))
    except Exception as exc:
        return _err("research_tail_risk_evidence", exc)


def operator_benchmark_qualification_scope() -> dict[str, str]:
    """Inject the reviewed quarantine root. Callers cannot supply a directory."""
    from core.research_benchmark_qualification_evidence import CANONICAL_ROOT

    candidate = _BENCHMARK_QUAL_ROOT
    stop = Path(candidate.anchor) if candidate.anchor else candidate
    if not _plain_path_and_parents(candidate, stop=stop):
        return {}
    verified = _plain_existing_dir(candidate)
    if verified is None:
        return {}
    try:
        trusted = Path(str(CANONICAL_ROOT)).resolve()
    except OSError:
        return {}
    if verified != trusted:
        return {}
    return {"benchmark_independent_dir": str(verified)}


def _closed_benchmark_qualification_payload(
    *,
    as_of: str | None,
    reason: str,
    authorized: bool,
    status: str,
) -> dict[str, Any]:
    closed = _cio_readiness_envelope(
        {
            "schema_id": "research_benchmark_qualification_evidence_v1",
            "ok": False,
            "as_of": as_of,
            "status": status,
            "reason": reason,
            "qualification": False,
            "certification": False,
            "tolerance_waived": False,
            "nav_economic_corroboration": {"status": "unmeasured", "measured": False},
            "daily_market_qualification": {
                "status": "blocked",
                "qualified": False,
                "missing_sessions": None,
            },
            "same_window_returns": None,
            "lean_strict": None,
            "official_market_closes": [],
            "missing_market": None,
            "source_clocks": {},
            "hash_checks": {
                "passed": None,
                "failed": None,
                "missing": None,
                "verified": None,
                "expected": 18,
                "files": [],
            },
            "hash_mismatches": [],
            "blockers": [reason, "daily_market_qualification_blocked"],
            "abspath_omitted": True,
            "network": False,
            "promotion": False,
            "alpha_claim": False,
        },
        audience="operator",
        authorized=authorized,
        authorization="operator" if authorized else "not_authorized",
    )
    closed["qualification"] = False
    closed["certification"] = False
    closed["tolerance_waived"] = False
    closed["same_window_returns"] = None
    closed["lean_strict"] = None
    closed["promotion"] = False
    closed["alpha_claim"] = False
    return closed


def _sanitize_benchmark_qualification_payload(payload: dict[str, Any]) -> dict[str, Any]:
    payload["qualification"] = False
    payload["certification"] = False
    payload["tolerance_waived"] = False
    payload["promotion"] = False
    payload["alpha_claim"] = False
    payload["network"] = False
    return payload


@router.get("/api/research-desk/benchmark-qualification-evidence", response_model=ApiResponse)
def research_benchmark_qualification_evidence(
    request: Request,
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    try:
        if _unexpected_query_keys(request, frozenset({"as_of"})):
            return _ok(
                _json_payload(
                    _closed_benchmark_qualification_payload(
                        as_of=None,
                        reason="unexpected_query_parameter",
                        authorized=True,
                        status="invalid",
                    )
                )
            )
        parsed_as_of = _operating_history_query_as_of(as_of)
        if parsed_as_of is None:
            return _ok(
                _json_payload(
                    _closed_benchmark_qualification_payload(
                        as_of=None,
                        reason="invalid_as_of",
                        authorized=True,
                        status="invalid",
                    )
                )
            )
        if parsed_as_of != _BENCHMARK_QUAL_AS_OF:
            return _ok(
                _json_payload(
                    _closed_benchmark_qualification_payload(
                        as_of=parsed_as_of,
                        reason="as_of_must_be_fixed_cutoff",
                        authorized=True,
                        status="invalid",
                    )
                )
            )
        scope = operator_benchmark_qualification_scope()
        if not scope:
            return _ok(
                _json_payload(
                    _closed_benchmark_qualification_payload(
                        as_of=parsed_as_of,
                        reason="canonical_root_unavailable",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        from core.research_benchmark_qualification_evidence import (
            CANONICAL_ROOT,
            build_research_benchmark_qualification_evidence,
        )

        if Path(scope["benchmark_independent_dir"]).resolve() != Path(str(CANONICAL_ROOT)).resolve():
            return _ok(
                _json_payload(
                    _closed_benchmark_qualification_payload(
                        as_of=parsed_as_of,
                        reason="scope_not_canonical",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        payload = build_research_benchmark_qualification_evidence(
            evidence_scope=scope,
            audience="operator",
            as_of=parsed_as_of,
            fixture_mode=False,
        )
        enveloped = _sanitize_benchmark_qualification_payload(
            _cio_readiness_envelope(
                payload if isinstance(payload, dict) else {},
                audience="operator",
                authorized=bool(payload.get("authorized") is True),
                authorization="operator" if payload.get("authorized") is True else "not_authorized",
            )
        )
        if enveloped.get("as_of") != parsed_as_of:
            return _ok(
                _json_payload(
                    _closed_benchmark_qualification_payload(
                        as_of=parsed_as_of,
                        reason="response_identity_mismatch",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        if _contains_abs_path(enveloped):
            return _ok(
                _json_payload(
                    _closed_benchmark_qualification_payload(
                        as_of=parsed_as_of,
                        reason="path_leak_blocked",
                        authorized=False,
                        status="unavailable",
                    )
                )
            )
        if enveloped.get("status") not in {"BLOCKED_NOT_QUALIFIED"}:
            closed = _closed_benchmark_qualification_payload(
                as_of=parsed_as_of,
                reason=str(enveloped.get("reason") or "unavailable"),
                authorized=bool(enveloped.get("authorized") is True),
                status=str(enveloped.get("status") or "unavailable"),
            )
            hash_checks = enveloped.get("hash_checks")
            if isinstance(hash_checks, dict):
                closed["hash_checks"] = hash_checks
            mismatches = enveloped.get("hash_mismatches")
            if isinstance(mismatches, list):
                closed["hash_mismatches"] = mismatches
            return _ok(_json_payload(closed))
        return _ok(_json_payload(enveloped))
    except Exception as exc:
        return _err("research_benchmark_qualification_evidence", exc)
