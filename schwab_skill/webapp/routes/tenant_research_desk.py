"""SaaS Research desk routes. Tenant scan/book loaders; JWT required."""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session as OrmSession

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

from ..models import User
from ..schemas import ApiResponse
from ..security import get_current_user
from ..tenant_dashboard import _cockpit_scan_signal_groups, _load_state
from ..tenant_runtime import tenant_skill_dir, user_has_account_session
from .research_desk import (
    DecisionBody,
    NoteBody,
    _bars,
    _cached_sharadar,
    _holding_tickers,
    _pricing_payload,
    _scan_tickers,
    _sharadar_snapshot,
)

LOG = logging.getLogger(__name__)
router = APIRouter(tags=["research-desk"])
SKILL_DIR = Path(__file__).resolve().parent.parent.parent
_FEED_TTL_SEC = 45.0
_TENANT_HEATMAP: dict[str, tuple[float, Any]] = {}
_TENANT_HEATMAP_LOCK = threading.Lock()
_TENANT_HEATMAP_REFRESHING: set[str] = set()
_TENANT_HEATMAP_ERROR: dict[str, str | None] = {}
_TENANT_HEATMAP_SUCCESS: dict[str, str | None] = {}
_FILING_GAP = {
    "id": "filing_scope",
    "label": "Filing intel",
    "reason": "Filing intel tables are not tenant-scoped. Tenant desk views leave those rows empty.",
}


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception | str) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


def _db() -> OrmSession:
    from ..db import SessionLocal

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _desk_dir(user_id: str) -> Path:
    path = SKILL_DIR / ".runtime" / "research_desk" / "tenants" / str(user_id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _tenant_last_scan(db: OrmSession, user_id: str) -> dict[str, Any]:
    last_scan = _load_state(db, user_id, "last_scan", {})
    payload = dict(last_scan) if isinstance(last_scan, dict) else {}
    groups = _cockpit_scan_signal_groups(db, user_id, max_jobs=1)
    if groups:
        payload["signals"] = groups[0]
    return payload


def _iso_from_epoch(stored_at: float | None) -> str | None:
    if stored_at is None:
        return None
    from datetime import datetime, timezone

    return datetime.fromtimestamp(stored_at, tz=timezone.utc).replace(microsecond=0).isoformat()


def _tenant_heatmap_meta(user_id: str, *, stale: bool, refreshing: bool) -> dict[str, Any]:
    hit = _TENANT_HEATMAP.get(user_id)
    stored_at = hit[0] if hit else None
    age = (time.time() - stored_at) if stored_at is not None else None
    return {
        "stale": bool(stale),
        "age_sec": None if age is None else round(age, 1),
        "stored_at": _iso_from_epoch(stored_at),
        "last_success_at": _TENANT_HEATMAP_SUCCESS.get(user_id) or _iso_from_epoch(stored_at),
        "refresh_in_progress": bool(refreshing),
        "last_error": _TENANT_HEATMAP_ERROR.get(user_id),
        "ttl_sec": _FEED_TTL_SEC,
        "has_last_success": isinstance(hit[1], dict) and bool(hit[1]) if hit else False,
    }


def _fetch_tenant_heatmap(db: OrmSession, user_id: str) -> dict[str, Any]:
    if not user_has_account_session(db, user_id):
        return {}
    from schwab_auth import DualSchwabAuth
    from sector_strength import get_sector_heatmap

    with tenant_skill_dir(db, user_id) as skill_dir:
        with DualSchwabAuth(skill_dir=skill_dir, auto_refresh=False) as auth:
            payload = get_sector_heatmap(auth=auth, skill_dir=skill_dir)
    return payload if isinstance(payload, dict) else {}


def _refresh_tenant_heatmap_async(user_id: str) -> None:
    with _TENANT_HEATMAP_LOCK:
        if user_id in _TENANT_HEATMAP_REFRESHING:
            return
        _TENANT_HEATMAP_REFRESHING.add(user_id)

    def _run() -> None:
        db = _db_session()
        try:
            fresh = _fetch_tenant_heatmap(db, user_id)
            if fresh:
                _TENANT_HEATMAP[user_id] = (time.time(), fresh)
                _TENANT_HEATMAP_ERROR[user_id] = None
                _TENANT_HEATMAP_SUCCESS[user_id] = _iso_from_epoch(time.time())
            else:
                _TENANT_HEATMAP_ERROR[user_id] = "heatmap refresh returned no rows"
        except Exception as exc:
            _TENANT_HEATMAP_ERROR[user_id] = str(exc)
            LOG.warning("tenant research desk heatmap refresh failed: %s", exc)
        finally:
            db.close()
            with _TENANT_HEATMAP_LOCK:
                _TENANT_HEATMAP_REFRESHING.discard(user_id)

    threading.Thread(target=_run, name=f"tenant-heatmap-{user_id}", daemon=True).start()


def _db_session() -> OrmSession:
    from ..db import SessionLocal

    return SessionLocal()


def _tenant_heatmap(db: OrmSession, user_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    hit = _TENANT_HEATMAP.get(user_id)
    cached = hit[1] if hit else None
    stale = bool(hit and (time.time() - hit[0]) > _FEED_TTL_SEC)
    if isinstance(cached, dict) and not stale:
        return cached, _tenant_heatmap_meta(user_id, stale=False, refreshing=user_id in _TENANT_HEATMAP_REFRESHING)
    if isinstance(cached, dict):
        _refresh_tenant_heatmap_async(user_id)
        return cached, _tenant_heatmap_meta(user_id, stale=True, refreshing=True)
    try:
        fresh = _fetch_tenant_heatmap(db, user_id)
        if fresh:
            _TENANT_HEATMAP[user_id] = (time.time(), fresh)
            _TENANT_HEATMAP_ERROR[user_id] = None
            _TENANT_HEATMAP_SUCCESS[user_id] = _iso_from_epoch(time.time())
        return fresh, _tenant_heatmap_meta(user_id, stale=False, refreshing=False)
    except Exception as exc:
        _TENANT_HEATMAP_ERROR[user_id] = str(exc)
        LOG.warning("tenant research desk sectors unavailable: %s", exc)
        if isinstance(cached, dict):
            return cached, _tenant_heatmap_meta(user_id, stale=True, refreshing=False)
        return {}, _tenant_heatmap_meta(user_id, stale=False, refreshing=False)


def _attach_cache(payload: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    out = dict(payload)
    out["cache"] = meta
    out["stale"] = bool(meta.get("stale") or out.get("stale"))
    if not out.get("as_of"):
        out["as_of"] = meta.get("last_success_at") or meta.get("stored_at")
    gaps = list(out.get("source_gaps") or [])
    if not any(isinstance(item, dict) and item.get("id") == "filing_scope" for item in gaps):
        gaps.append(_FILING_GAP)
    out["source_gaps"] = gaps
    return out


def _tenant_portfolio(db: OrmSession, user_id: str) -> dict[str, Any]:
    if not user_has_account_session(db, user_id):
        return {}
    try:
        from execution import get_account_status

        from .._shared import build_portfolio_summary

        with tenant_skill_dir(db, user_id) as skill_dir:
            status = get_account_status(skill_dir=skill_dir)
            if isinstance(status, str) or not isinstance(status, dict):
                return {}
            summary = build_portfolio_summary(status)
            return summary if isinstance(summary, dict) else {}
    except Exception as exc:
        LOG.warning("tenant research desk portfolio unavailable: %s", exc)
        return {}


def _tenant_bars_map(db: OrmSession, user_id: str, tickers: list[str]) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    try:
        from schwab_auth import DualSchwabAuth

        with tenant_skill_dir(db, user_id) as skill_dir:
            with DualSchwabAuth(skill_dir=skill_dir, auto_refresh=False) as auth:
                seen: set[str] = set()
                for ticker in tickers:
                    symbol = str(ticker or "").upper().strip()
                    if not TICKER_RE.match(symbol) or symbol in seen:
                        continue
                    seen.add(symbol)
                    closes = closes_from_bars(_bars(symbol, fetch=False, skill_dir=skill_dir, auth=auth))
                    if closes:
                        out[symbol] = closes
    except Exception as exc:
        LOG.warning("tenant research desk bars unavailable: %s", exc)
    return out


def _tenant_pead_rows(db: OrmSession, user_id: str, tickers: list[str]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    try:
        from earnings_signal import _cached_earnings_rows, _resolve_pead_provider

        with tenant_skill_dir(db, user_id) as skill_dir:
            provider = _resolve_pead_provider(skill_dir)
            if provider == "off":
                return out
            for ticker in tickers:
                rows = _cached_earnings_rows(skill_dir, ticker, provider=provider)
                dated = [row for row in (rows or []) if isinstance(row, dict) and row.get("date")]
                if dated:
                    out[str(ticker).upper()] = dated
    except Exception as exc:
        LOG.warning("tenant research desk PEAD cache unavailable: %s", exc)
    return out


def _tenant_theme_stage2(db: OrmSession, user_id: str) -> dict[str, Any]:
    """Tenant map reads cached theme rows only. Live history stays off the list path."""
    _ = (db, user_id)
    return {}


@router.get("/api/research-desk/brief", response_model=ApiResponse)
def tenant_research_brief(
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(_db),
) -> ApiResponse:
    try:
        last_scan = _tenant_last_scan(db, user.id)
        portfolio = _tenant_portfolio(db, user.id)
        tickers = _holding_tickers(portfolio) + _scan_tickers(last_scan)
        heatmap, heat_meta = _tenant_heatmap(db, user.id)
        return _ok(
            _attach_cache(
                build_brief(
                    heatmap=heatmap,
                    last_scan=last_scan,
                    portfolio=portfolio,
                    events=[],
                    bars_for=_tenant_bars_map(db, user.id, tickers[:80]),
                    stale=bool(heat_meta.get("stale")),
                ),
                heat_meta,
            )
        )
    except Exception as exc:
        return _err("research_brief", exc)


@router.get("/api/research-desk/sectors", response_model=ApiResponse)
def tenant_research_sectors(
    etf: str | None = None,
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(_db),
) -> ApiResponse:
    try:
        last_scan = _tenant_last_scan(db, user.id)
        portfolio = _tenant_portfolio(db, user.id)
        tickers = _holding_tickers(portfolio) + _scan_tickers(last_scan)
        heatmap, heat_meta = _tenant_heatmap(db, user.id)
        return _ok(
            _attach_cache(
                build_sector_board(
                    heatmap=heatmap,
                    last_scan=last_scan,
                    bars_for=_tenant_bars_map(db, user.id, tickers[:80]),
                    selected=etf,
                    portfolio=portfolio,
                    holding_sectors={},
                    stale=bool(heat_meta.get("stale")),
                ),
                heat_meta,
            )
        )
    except Exception as exc:
        return _err("research_sectors", exc)


@router.get("/api/research-desk/screener", response_model=ApiResponse)
def tenant_research_screener(
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(_db),
) -> ApiResponse:
    try:
        last_scan = _tenant_last_scan(db, user.id)
        tickers = _scan_tickers(last_scan)
        sharadar = False
        snapshots: dict[str, dict[str, Any]] = {}
        try:
            from config import get_sharadar_enabled

            with tenant_skill_dir(db, user.id) as skill_dir:
                try:
                    sharadar = bool(get_sharadar_enabled(skill_dir))
                except Exception:
                    sharadar = False
                if sharadar:
                    for symbol in tickers[:40]:
                        cached = _cached_sharadar(symbol, skill_dir)
                        if cached:
                            snapshots[symbol] = cached
        except Exception as exc:
            LOG.warning("tenant research desk Sharadar unavailable: %s", exc)
            sharadar = False
            snapshots = {}
        payload = build_screener(
            last_scan=last_scan,
            floor_rows=[],
            bars_for=_tenant_bars_map(db, user.id, tickers[:40]),
            sharadar_enabled=sharadar,
            sharadar_snapshots=snapshots if sharadar else None,
        )
        gaps = list(payload.get("source_gaps") or [])
        gaps.append(_FILING_GAP)
        payload["source_gaps"] = gaps
        return _ok(payload)
    except Exception as exc:
        return _err("research_screener", exc)


@router.get("/api/research-desk/company/{ticker}", response_model=ApiResponse)
def tenant_research_company(
    ticker: str,
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(_db),
) -> ApiResponse:
    symbol = ticker.upper().strip()
    if not TICKER_RE.match(symbol):
        return ApiResponse(ok=False, error="invalid ticker")
    try:
        filing = None
        last_scan = _tenant_last_scan(db, user.id)
        bars = {}
        try:
            from schwab_auth import DualSchwabAuth

            with tenant_skill_dir(db, user.id) as skill_dir:
                with DualSchwabAuth(skill_dir=skill_dir, auto_refresh=False) as auth:
                    closes_live = closes_from_bars(_bars(symbol, fetch=True, skill_dir=skill_dir, auth=auth))
                    if closes_live:
                        bars[symbol] = closes_live
        except Exception as exc:
            LOG.warning("tenant research desk company bars unavailable: %s", exc)
        closes = bars.get(symbol) or []
        related = []
        sector = ""
        for row in last_scan.get("signals") or []:
            if isinstance(row, dict) and str(row.get("ticker") or "").upper() == symbol:
                sector = str(row.get("sector_etf") or "").upper()
        if sector:
            for row in last_scan.get("signals") or []:
                other = str((row or {}).get("ticker") or "").upper()
                if other and other != symbol and str((row or {}).get("sector_etf") or "").upper() == sector:
                    related.append(other)
        sharadar: dict[str, Any] = {}
        pricing: dict[str, Any] = {}
        peer_snapshots: dict[str, dict[str, Any]] = {}
        try:
            with tenant_skill_dir(db, user.id) as skill_dir:
                sharadar = _sharadar_snapshot(symbol, skill_dir)
                pricing = _pricing_payload(symbol, skill_dir)
                for peer in related[:8]:
                    cached = _cached_sharadar(peer, skill_dir)
                    if cached:
                        peer_snapshots[peer] = cached
        except Exception as exc:
            LOG.warning("tenant research desk company Sharadar/pricing unavailable: %s", exc)
        payload = build_company(
            ticker=symbol,
            last_scan=last_scan,
            filing=filing,
            closes=closes,
            related=related[:8],
            sharadar=sharadar,
            pricing=pricing,
            peer_snapshots=peer_snapshots,
            chart_available=bool(closes),
        )
        gaps = list(payload.get("source_gaps") or [])
        gaps.append(_FILING_GAP)
        payload["source_gaps"] = gaps
        return _ok(payload)
    except Exception as exc:
        return _err("research_company", exc)


@router.get("/api/research-desk/earnings", response_model=ApiResponse)
def tenant_research_earnings(
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(_db),
) -> ApiResponse:
    try:
        last_scan = _tenant_last_scan(db, user.id)
        tickers = _scan_tickers(last_scan)
        payload = build_earnings(
            floor_rows=[],
            bars_by_ticker={},
            pead_rows_by_ticker=_tenant_pead_rows(db, user.id, tickers),
        )
        gaps = list(payload.get("source_gaps") or [])
        gaps.append(_FILING_GAP)
        payload["source_gaps"] = gaps
        return _ok(payload)
    except Exception as exc:
        return _err("research_earnings", exc)


@router.get("/api/research-desk/financing", response_model=ApiResponse)
def tenant_research_financing(
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(_db),
) -> ApiResponse:
    try:
        payload = build_financing(events=[], bars_by_ticker={})
        gaps = list(payload.get("source_gaps") or [])
        gaps.append(_FILING_GAP)
        payload["source_gaps"] = gaps
        return _ok(payload)
    except Exception as exc:
        return _err("research_financing", exc)


@router.get("/api/research-desk/following", response_model=ApiResponse)
def tenant_research_following(
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(_db),
) -> ApiResponse:
    try:
        watchlist = {"bench": [], "watch": []}
        portfolio = _tenant_portfolio(db, user.id)
        last_scan = _tenant_last_scan(db, user.id)
        tickers = _holding_tickers(portfolio) + _scan_tickers(last_scan)
        payload = build_following(
            watchlist=watchlist,
            portfolio=portfolio,
            last_scan=last_scan,
            bars_for=_tenant_bars_map(db, user.id, tickers[:80]),
        )
        gaps = list(payload.get("source_gaps") or [])
        gaps.append(_FILING_GAP)
        payload["source_gaps"] = gaps
        return _ok(payload)
    except Exception as exc:
        return _err("research_following", exc)


@router.get("/api/research-desk/map", response_model=ApiResponse)
def tenant_research_map(
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(_db),
) -> ApiResponse:
    try:
        heatmap, heat_meta = _tenant_heatmap(db, user.id)
        return _ok(
            _attach_cache(
                build_market_map(
                    heatmap=heatmap,
                    last_scan=_tenant_last_scan(db, user.id),
                    theme_stage2=_tenant_theme_stage2(db, user.id),
                    stale=bool(heat_meta.get("stale")),
                ),
                heat_meta,
            )
        )
    except Exception as exc:
        return _err("research_map", exc)


@router.get("/api/research-desk/notes", response_model=ApiResponse)
def tenant_research_notes(user: User = Depends(get_current_user)) -> ApiResponse:
    try:
        return _ok(notes_view(_desk_dir(user.id)))
    except Exception as exc:
        return _err("research_notes", exc)


@router.post("/api/research-desk/notes", response_model=ApiResponse)
def tenant_research_notes_add(body: NoteBody, user: User = Depends(get_current_user)) -> ApiResponse:
    try:
        return _ok(save_note(_desk_dir(user.id), body.model_dump()))
    except ValueError as exc:
        return ApiResponse(ok=False, error=str(exc))
    except Exception as exc:
        return _err("research_notes_add", exc)


@router.get("/api/research-desk/library", response_model=ApiResponse)
def tenant_research_library(
    q: str = Query(default="", max_length=120),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    try:
        return _ok(list_library(_desk_dir(user.id), q))
    except Exception as exc:
        return _err("research_library", exc)


@router.post("/api/research-desk/library", response_model=ApiResponse)
async def tenant_research_library_upload(
    request: Request,
    filename: str = Query(default="upload.txt", max_length=180),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    try:
        data = await request.body()
        return _ok(save_library_file(_desk_dir(user.id), filename, data))
    except ValueError as exc:
        return ApiResponse(ok=False, error=str(exc))
    except Exception as exc:
        return _err("research_library_upload", exc)


@router.get("/api/research-desk/edge", response_model=ApiResponse)
def tenant_research_edge(user: User = Depends(get_current_user)) -> ApiResponse:
    _ = user
    try:
        return _ok(load_edge_dossier(SKILL_DIR))
    except Exception as exc:
        return _err("research_edge", exc)


@router.get("/api/research-desk/guide", response_model=ApiResponse)
def tenant_research_guide(user: User = Depends(get_current_user)) -> ApiResponse:
    _ = user
    from .research_desk import research_guide

    return research_guide()


def _tenant_pending(db: OrmSession, user_id: str) -> list[dict[str, Any]]:
    try:
        from ..models import PendingTrade

        rows = db.query(PendingTrade).filter(PendingTrade.user_id == user_id).limit(50).all()
        return [
            {
                "ticker": getattr(row, "ticker", None),
                "status": getattr(row, "status", None),
                "side": getattr(row, "side", None),
            }
            for row in rows
        ]
    except Exception as exc:
        LOG.warning("tenant decision inbox pending unavailable: %s", exc)
        return []


@router.get("/api/decision-inbox", response_model=ApiResponse)
def tenant_decision_inbox(
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(_db),
) -> ApiResponse:
    try:
        from core.decision_inbox import build_decision_inbox, load_decision_records

        heatmap, heat_meta = _tenant_heatmap(db, user.id)
        payload = build_decision_inbox(
            last_scan=_tenant_last_scan(db, user.id),
            portfolio=_tenant_portfolio(db, user.id),
            pending=_tenant_pending(db, user.id),
            events=[],
            heatmap=heatmap,
            records=load_decision_records(_desk_dir(user.id)),
        )
        payload["cache"] = heat_meta
        limitations = list(payload.get("limitations") or [])
        limitations.append(_FILING_GAP["reason"])
        payload["limitations"] = limitations
        return _ok(payload)
    except Exception as exc:
        return _err("decision_inbox", exc)


@router.post("/api/decision-inbox", response_model=ApiResponse)
def tenant_decision_inbox_record(
    body: DecisionBody,
    user: User = Depends(get_current_user),
) -> ApiResponse:
    try:
        from core.decision_inbox import save_decision_record

        return _ok(save_decision_record(_desk_dir(user.id), body.model_dump()))
    except ValueError as exc:
        return ApiResponse(ok=False, error=str(exc))
    except Exception as exc:
        return _err("decision_inbox_record", exc)
