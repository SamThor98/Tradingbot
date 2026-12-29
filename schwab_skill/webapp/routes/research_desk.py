"""Research desk API. Read-only market views plus local notes and library files."""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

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
        payload = row.value_json
        return payload if isinstance(payload, dict) else {}
    except Exception as exc:
        LOG.warning("research desk last_scan unavailable: %s", exc)
        return {}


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
    from datetime import datetime, timezone

    return datetime.fromtimestamp(stored_at, tz=timezone.utc).replace(microsecond=0).isoformat()


def _feed_meta(key: str, *, stale: bool, refreshing: bool, last_error: str | None, last_success_at: str | None) -> dict[str, Any]:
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
        from sqlalchemy import select

        from core.filing_intel.store import model_to_dict
        from webapp.models import FiEvent

        rows = db.scalars(select(FiEvent).order_by(FiEvent.event_date.desc()).limit(limit)).all()
        return [model_to_dict(row) for row in rows]
    except Exception as exc:
        LOG.warning("research desk filing events unavailable: %s", exc)
        return []
    finally:
        db.close()


def _floor_rows() -> list[dict[str, Any]] | None:
    db = _db()
    try:
        from sqlalchemy import select

        from core.filing_intel.store import model_to_dict
        from webapp.models import FiFloorScreen

        rows = db.scalars(select(FiFloorScreen).limit(300)).all()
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
    profile = sharadar.get("profile") if isinstance(sharadar.get("profile"), dict) else {}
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
            other_profile = (snap or {}).get("profile") if isinstance((snap or {}).get("profile"), dict) else {}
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

            from core.filing_intel.store import model_to_dict
            from webapp.models import FiCompany, FiEvent, FiFloorScreen

            company = db.scalar(select(FiCompany).where(FiCompany.ticker == symbol))
            floor = db.scalar(select(FiFloorScreen).where(FiFloorScreen.ticker == symbol))
            events = db.scalars(
                select(FiEvent).where(FiEvent.ticker == symbol).order_by(FiEvent.event_date.desc()).limit(12)
            ).all()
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
        return _ok(build_financing(events=events, bars_by_ticker=bars))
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
                    "id": "inbox",
                    "title": "Decision inbox",
                    "body": "Move from Today through evidence and a human record. Nothing here places an order.",
                },
            ],
        }
    )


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
                }
            )
        return out
    except Exception as exc:
        LOG.warning("decision inbox pending unavailable: %s", exc)
        return []


@router.get("/api/decision-inbox", response_model=ApiResponse)
def decision_inbox() -> ApiResponse:
    db = _db()
    try:
        from core.decision_inbox import build_decision_inbox, load_decision_records

        heatmap, heat_meta = _heatmap()
        portfolio, _book_stale = _portfolio()
        last_scan = _last_scan(db)
        payload = build_decision_inbox(
            last_scan=last_scan,
            portfolio=portfolio,
            pending=_pending_rows(db),
            events=_events(),
            heatmap=heatmap,
            records=load_decision_records(SKILL_DIR),
        )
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
