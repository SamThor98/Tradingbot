"""SaaS Research desk routes. Tenant scan/book loaders; JWT required."""

from __future__ import annotations

import logging
import threading
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session as OrmSession

from core.driver_study_delivery import deliver_driver_study_payload, deliver_industry_study_payload
from core.driver_study_service import (
    tenant_driver_studies_unavailable,
    tenant_industry_study_unavailable,
)
from core.point_in_time import market_today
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
    scan_known_now,
    stored_utc_iso,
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
_PROSPECTIVE_GAP_REASON = (
    "Prospective evidence is operator-scoped. "
    "The tenant desk is not authorized to read the local research ledger or private artifacts."
)
_PROSPECTIVE_GAP = {
    "id": "prospective_scope",
    "label": "Prospective evidence",
    "reason": _PROSPECTIVE_GAP_REASON,
}
_HISTORICAL_GAP_REASON = (
    "Historical edge evidence is operator-scoped. "
    "The tenant desk is not authorized to read the local research dossier or private artifacts."
)
_HISTORICAL_GAP = {
    "id": "historical_scope",
    "label": "Historical edge evidence",
    "reason": _HISTORICAL_GAP_REASON,
}
_TENANT_INBOX_FILING_AVAILABILITY_KEYS = ("source_available_at", "available_at", "availability_at")
_TENANT_INBOX_UNVERIFIED_FILING_LIMITATION = (
    "Stored filing rows lack a verified timezone-aware availability clock. "
    "Date-only filing dates are not release timestamps."
)
_TENANT_INBOX_UNKNOWN_COUNTS_HEADLINE = "Inbox counts are Unknown because a tenant source is unavailable."
_TENANT_INBOX_PROVENANCE_SOURCE = (
    "tenant last scan, tenant portfolio, tenant pending queue, tenant health cache, tenant decision records"
)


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


def _cached_tenant_health(user_id: str) -> dict[str, Any]:
    """Peek the tenant status probe cache. Do not start a live Schwab quote from the inbox."""
    try:
        from ..tenant_dashboard import _health_snapshot_cache, _health_snapshot_cache_lock

        with _health_snapshot_cache_lock:
            cached = _health_snapshot_cache.get(user_id)
            snap = dict(cached[1]) if cached is not None and isinstance(cached[1], dict) else {}
        if not snap:
            return {}
        quote_ok = bool(snap.get("quote_ok"))
        return {
            "quote_ok": quote_ok,
            "quote_health": snap.get("quote_health") if isinstance(snap.get("quote_health"), dict) else {},
            "connection_state": snap.get("connection_state") or ("connected" if quote_ok else "unverified"),
            "market_token_ok": snap.get("market_token_ok"),
            "account_token_ok": snap.get("account_token_ok"),
        }
    except Exception as exc:
        LOG.warning("tenant decision inbox health cache unavailable: %s", exc)
        return {}


def _tenant_last_scan(db: OrmSession, user_id: str) -> dict[str, Any]:
    last_scan = _load_state(db, user_id, "last_scan", {})
    payload = dict(scan_known_now(last_scan))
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
            floor_rows=None,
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
            today=market_today(),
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
        payload = build_financing(events=[], bars_by_ticker={}, today=market_today())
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
        watchlist: dict[str, Any] = {"bench": [], "watch": []}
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


def _tenant_historical_unavailable_payload() -> dict[str, Any]:
    """Fail closed. Do not read the operator-global historical dossier."""
    return {
        "read_only": True,
        "status": "unavailable",
        "headline": _HISTORICAL_GAP_REASON,
        "authorized": False,
        "authorization": "not_authorized",
        "promotion": False,
        "plugin_live": "regime_v2_only",
        "verdict": None,
        "strongest_candidate": None,
        "candidate_evidence": None,
        "blockers": [],
        "invalidation": [],
        "book_diagnosis": None,
        "survivors_development": [],
        "survivors_examined_positive": [],
        "study_id": None,
        "generated_at": None,
        "inspectable": False,
        "floors": None,
        "holdout_note": "UNMEASURED is not a pass.",
        "universe_classification": None,
        "coverage": None,
        "sample_scope": None,
        "cycle": None,
        "amendment_id": None,
        "preregistration_sha256": None,
        "hypothesis_rows": [],
        "experiment_ledger": None,
        "limitations": [_HISTORICAL_GAP_REASON],
        "source_gaps": [dict(_HISTORICAL_GAP)],
        "provenance": {
            "kind": "unavailable",
            "source": None,
            "as_of": None,
            "note": _HISTORICAL_GAP_REASON,
        },
    }


@router.get("/api/research-desk/edge", response_model=ApiResponse)
def tenant_research_edge(user: User = Depends(get_current_user)) -> ApiResponse:
    _ = user
    try:
        return _ok(_tenant_historical_unavailable_payload())
    except Exception as exc:
        return _err("research_edge", exc)


def _tenant_prospective_unavailable_payload() -> dict[str, Any]:
    """Fail closed. Do not read the operator-global prospective ledger."""
    return {
        "read_only": True,
        "status": "unavailable",
        "headline": _PROSPECTIVE_GAP_REASON,
        "authorized": False,
        "authorization": "not_authorized",
        "promotion": False,
        "promotion_verdict": None,
        "confidence_score": None,
        "plugin_live": "regime_v2_only",
        "parent_locked_at": None,
        "cycle2_dossier_preserved": None,
        "cycle2_endpoint": "/api/research-desk/edge",
        "cycle4_diagnostic": None,
        "amendment_id": None,
        "amendment_locked_at": None,
        "capture_status": None,
        "capture_authorized": None,
        "ledger_available": False,
        "capture_report_available": False,
        "genuine_surprise_observable": None,
        "genuine_surprise_status": None,
        "enrollment": None,
        "missing_fields": None,
        "required_fields": None,
        "operator_request": None,
        "fixture_protocol": None,
        "primary_endpoint": None,
        "holdout_note": "UNMEASURED is not a pass.",
        "source_gaps": [dict(_PROSPECTIVE_GAP)],
        "provenance": {
            "kind": "unavailable",
            "source": None,
            "ledger_updated_at": None,
            "last_capture_at": None,
            "audit_at": None,
            "note": _PROSPECTIVE_GAP_REASON,
        },
    }


@router.get("/api/research-desk/prospective-evidence", response_model=ApiResponse)
def tenant_research_prospective_evidence(user: User = Depends(get_current_user)) -> ApiResponse:
    _ = user
    try:
        return _ok(_tenant_prospective_unavailable_payload())
    except Exception as exc:
        return _err("research_prospective_evidence", exc)


@router.get("/api/research-desk/driver-studies", response_model=ApiResponse)
def tenant_research_driver_studies(
    frequency: str = Query(default="daily", max_length=16),
    view: str = Query(default="summary", max_length=16),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    _ = (frequency, view, user)
    try:
        return _ok(deliver_driver_study_payload(tenant_driver_studies_unavailable(), view="summary"))
    except Exception as exc:
        return _err("research_driver_studies", exc)


@router.get("/api/research-desk/industry-study", response_model=ApiResponse)
def tenant_research_industry_study(
    dataset: str = Query(default="local_sector_etf_proxy", max_length=64),
    view: str = Query(default="summary", max_length=16),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    _ = (dataset, view, user)
    try:
        return _ok(deliver_industry_study_payload(tenant_industry_study_unavailable(), view="summary"))
    except Exception as exc:
        return _err("research_industry_study", exc)


@router.get("/api/research-desk/foundations", response_model=ApiResponse)
def tenant_research_foundations(user: User = Depends(get_current_user)) -> ApiResponse:
    _ = user
    try:
        from core.research_foundations import assemble_research_foundations

        payload = assemble_research_foundations(audience="tenant")
        return _ok(payload)
    except Exception as exc:
        return _err("research_foundations", exc)


@router.get("/api/research-desk/source-coverage", response_model=ApiResponse)
def tenant_research_source_coverage(user: User = Depends(get_current_user)) -> ApiResponse:
    _ = user
    try:
        from core.research_source_coverage import build_research_source_coverage

        payload = build_research_source_coverage(audience="tenant")
        return _ok(payload)
    except Exception as exc:
        return _err("research_source_coverage", exc)


@router.get("/api/research-desk/guide", response_model=ApiResponse)
def tenant_research_guide(user: User = Depends(get_current_user)) -> ApiResponse:
    _ = user
    from .research_desk import research_guide

    return research_guide()


@router.get("/api/research-desk/market-terrain", response_model=ApiResponse)
def tenant_research_market_terrain(
    horizon: int = Query(default=1),
    selected: str | None = Query(default=None, max_length=16),
    as_of: str | None = Query(default=None, max_length=32),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    _ = (selected, user)
    try:
        from core.market_terrain import build_market_terrain_payload

        cutoff = as_of if isinstance(as_of, str) and as_of.strip() else market_today()
        horizon_n = horizon if isinstance(horizon, int) else 1
        payload = build_market_terrain_payload(cutoff, audience="tenant", horizon=horizon_n)
        return _ok(payload)
    except Exception as exc:
        return _err("research_market_terrain", exc)


@router.get("/api/research-desk/valuation-prefill", response_model=ApiResponse)
def tenant_research_valuation_prefill(
    ticker: str = Query(default="", max_length=16),
    as_of: str | None = Query(default=None, max_length=32),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    _ = user
    try:
        from core.valuation_workbook_sources import assemble_valuation_prefill

        symbol = ticker if isinstance(ticker, str) else ""
        cutoff = as_of if isinstance(as_of, str) and as_of.strip() else market_today()
        payload = assemble_valuation_prefill(symbol, cutoff, None, audience="tenant")
        return _ok(payload)
    except Exception as exc:
        return _err("research_valuation_prefill", exc)


def _tenant_pending(db: OrmSession, user_id: str) -> list[dict[str, Any]]:
    rows, _known = _tenant_inbox_pending(db, user_id)
    return rows


def _tenant_inbox_request_as_of() -> datetime:
    """One timezone-aware evaluation clock for a single tenant inbox GET."""
    return datetime.now(timezone.utc).replace(microsecond=0)


def _tenant_inbox_as_of_utc(as_of: datetime) -> datetime | None:
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        return None
    return as_of.astimezone(timezone.utc)


def _tenant_inbox_filing_verified(row: dict[str, Any]) -> bool:
    return row.get("availability_verified") is True or str(row.get("provenance_status") or "").strip() == "verified"


def _tenant_inbox_filing_available_at(row: dict[str, Any]) -> datetime | None:
    """Return a verified timezone-aware availability clock. Date-only values fail closed."""
    from core.decision_inbox import parse_aware_timestamp

    if not _tenant_inbox_filing_verified(row):
        return None
    for key in _TENANT_INBOX_FILING_AVAILABILITY_KEYS:
        stamp = parse_aware_timestamp(row.get(key))
        if stamp is not None:
            return stamp
    return None


def _tenant_inbox_filing_rows() -> list[dict[str, Any]]:
    """Filing intel tables are not tenant-scoped. Do not read operator or other-tenant rows."""
    return []


def _tenant_inbox_filings_for_as_of(
    events: list[dict[str, Any]] | None,
    as_of: datetime,
) -> list[dict[str, Any]]:
    """Copy filing rows for inbox assembly without inventing verified clocks."""
    evaluation = _tenant_inbox_as_of_utc(as_of)
    prepared: list[dict[str, Any]] = []
    for row in events or []:
        if not isinstance(row, dict):
            continue
        copied = dict(row)
        available_at = _tenant_inbox_filing_available_at(copied)
        historically_available = evaluation is not None and available_at is not None and available_at <= evaluation
        if _tenant_inbox_filing_verified(copied) and not historically_available:
            copied["availability_verified"] = False
            if str(copied.get("provenance_status") or "").strip() == "verified":
                copied["provenance_status"] = "unverified"
        prepared.append(copied)
    return prepared


def _label_unverified_tenant_inbox_filings(
    payload: dict[str, Any],
    events: list[dict[str, Any]],
    as_of: datetime,
) -> None:
    if not events:
        return
    evaluation = _tenant_inbox_as_of_utc(as_of)
    for row in events:
        if not isinstance(row, dict):
            continue
        stamp = _tenant_inbox_filing_available_at(row)
        if evaluation is not None and stamp is not None and stamp <= evaluation:
            return
    limitations = list(payload.get("limitations") or [])
    if _TENANT_INBOX_UNVERIFIED_FILING_LIMITATION not in limitations:
        limitations.append(_TENANT_INBOX_UNVERIFIED_FILING_LIMITATION)
    payload["limitations"] = limitations


def _tenant_inbox_scan(db: OrmSession, user_id: str) -> tuple[dict[str, Any], bool]:
    try:
        payload = _tenant_last_scan(db, user_id)
        return (payload if isinstance(payload, dict) else {}), True
    except Exception as exc:
        LOG.warning("tenant decision inbox scan unavailable: %s", exc)
        return {}, False


def _tenant_inbox_book(db: OrmSession, user_id: str) -> tuple[dict[str, Any], bool]:
    """Tenant book only. Missing session or a failed load stays unknown, not zero."""
    try:
        if not user_has_account_session(db, user_id):
            return {}, False
        from execution import get_account_status

        from .._shared import build_portfolio_summary

        with tenant_skill_dir(db, user_id) as skill_dir:
            status = get_account_status(skill_dir=skill_dir)
            if isinstance(status, str) or not isinstance(status, dict):
                return {}, False
            summary = build_portfolio_summary(status)
            if not isinstance(summary, dict):
                return {}, False
            return summary, True
    except Exception as exc:
        LOG.warning("tenant decision inbox portfolio unavailable: %s", exc)
        return {}, False


def _tenant_inbox_pending(db: OrmSession, user_id: str) -> tuple[list[dict[str, Any]], bool]:
    try:
        from ..models import PendingTrade

        rows = db.query(PendingTrade).filter(PendingTrade.user_id == user_id).limit(50).all()
        return (
            [
                {
                    "ticker": getattr(row, "ticker", None),
                    "status": getattr(row, "status", None),
                    "side": getattr(row, "side", None),
                    "created_at": stored_utc_iso(getattr(row, "created_at", None)),
                }
                for row in rows
            ],
            True,
        )
    except Exception as exc:
        LOG.warning("tenant decision inbox pending unavailable: %s", exc)
        return [], False


def _tenant_inbox_records(user_id: str) -> tuple[list[dict[str, Any]], bool]:
    from core.decision_inbox import load_decision_records

    try:
        desk_dir = _desk_dir(user_id)
        rows = load_decision_records(desk_dir)
        return (rows if isinstance(rows, list) else []), True
    except Exception as exc:
        LOG.warning("tenant decision inbox records unavailable: %s", exc)
        return [], False


def _null_unknown_tenant_inbox_counts(payload: dict[str, Any], *, sources_known: bool) -> None:
    if sources_known:
        return
    payload["item_count"] = None
    payload["review_due_count"] = None
    payload["review_due_count_shown"] = None
    payload["items_capped"] = None
    payload["headline"] = _TENANT_INBOX_UNKNOWN_COUNTS_HEADLINE


def _attach_tenant_inbox_scope(payload: dict[str, Any]) -> None:
    gaps = list(payload.get("source_gaps") or [])
    if not any(isinstance(item, dict) and item.get("id") == "filing_scope" for item in gaps):
        gaps.append(dict(_FILING_GAP))
    payload["source_gaps"] = gaps
    provenance = dict(payload.get("provenance") or {})
    provenance["source"] = _TENANT_INBOX_PROVENANCE_SOURCE
    payload["provenance"] = provenance
    limitations = list(payload.get("limitations") or [])
    if _FILING_GAP["reason"] not in limitations:
        limitations.append(_FILING_GAP["reason"])
    payload["limitations"] = limitations


@router.get("/api/decision-inbox", response_model=ApiResponse)
def tenant_decision_inbox(
    user: User = Depends(get_current_user),
    db: OrmSession = Depends(_db),
) -> ApiResponse:
    try:
        from core.decision_inbox import build_decision_inbox

        as_of = _tenant_inbox_request_as_of()
        heatmap, heat_meta = _tenant_heatmap(db, user.id)
        last_scan, scan_known = _tenant_inbox_scan(db, user.id)
        portfolio, book_known = _tenant_inbox_book(db, user.id)
        pending, pending_known = _tenant_inbox_pending(db, user.id)
        records, records_known = _tenant_inbox_records(user.id)
        events = _tenant_inbox_filings_for_as_of(_tenant_inbox_filing_rows(), as_of)
        payload = build_decision_inbox(
            last_scan=last_scan,
            portfolio=portfolio,
            pending=pending,
            events=events,
            health=_cached_tenant_health(user.id),
            heatmap=heatmap,
            records=records,
            as_of=as_of,
        )
        _label_unverified_tenant_inbox_filings(payload, events, as_of)
        payload["cache"] = heat_meta
        _attach_tenant_inbox_scope(payload)
        _null_unknown_tenant_inbox_counts(
            payload,
            sources_known=scan_known and book_known and pending_known and records_known,
        )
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


_TENANT_CIO_GAP_REASON = (
    "CIO evidence readiness is operator-scoped. "
    "The tenant desk is not authorized to read operator artifacts or private research paths."
)


def _tenant_cio_closed_envelope(payload: dict[str, Any]) -> dict[str, Any]:
    out = dict(payload)
    out["audience"] = "tenant"
    out["authorized"] = False
    out["authorization"] = "not_authorized"
    out["research_only"] = True
    out["read_only"] = True
    out["promotion"] = False
    out["alpha_claim"] = False
    out["profitability_claim"] = False
    out["qualification"] = out.get("qualification", False)
    if "status" not in out or out.get("status") in (None, ""):
        out["status"] = "unavailable"
    return out


def _tenant_industry_total_return_unavailable_payload() -> dict[str, Any]:
    from core.industry_total_return_evidence import load_industry_total_return_evidence

    payload = load_industry_total_return_evidence(audience="tenant")
    closed = _tenant_cio_closed_envelope(payload if isinstance(payload, dict) else {})
    closed["status"] = closed.get("status") or "rejected"
    closed["reason"] = closed.get("reason") or "tenant_access_denied"
    closed["matched"] = None
    closed["receipts"] = None
    closed["coverage_notes"] = None
    closed["prior_price_only_178"] = None
    return closed


def _tenant_data_repair_unavailable_payload() -> dict[str, Any]:
    from core.research_data_repair_readiness import (
        build_research_data_repair_readiness,
        compact_research_data_repair_diagnostic,
    )

    payload = build_research_data_repair_readiness(audience="tenant")
    compact = compact_research_data_repair_diagnostic(payload)
    compact["reason"] = payload.get("reason") or "tenant_fail_closed"
    compact["measured"] = {}
    compact["hash_checks"] = {"passed": 0, "failed": 0, "missing": 0, "files": []}
    compact["hash_mismatches"] = []
    compact["can_promote"] = False
    compact["status"] = payload.get("status") or "FAIL_CLOSED"
    compact["qualification"] = payload.get("qualification") or "NOT_CERTIFIED"
    return _tenant_cio_closed_envelope(compact)


def _tenant_prospective_readiness_unavailable_payload() -> dict[str, Any]:
    return _tenant_cio_closed_envelope(
        {
            "schema_id": "edge_prospective_readiness_audit_v1",
            "status": "unavailable",
            "reason": "tenant_access_denied",
            "headline": _TENANT_CIO_GAP_REASON,
            "n_consensus_snapshots": None,
            "n_legacy_snapshots": None,
            "n_receipt_verified_snapshots": None,
            "n_verified_snapshots": None,
            "n_events": None,
            "real_events_stored": None,
            "n_event_observations": None,
            "n_completed_horizons": None,
            "e1_status": "UNMEASURED",
            "m1_status": "UNMEASURED",
            "genuine_surprise_observable": None,
            "primary_endpoint": None,
            "confidence_score": None,
            "prerequisites": [],
            "source_receipts": [],
            "limitations": [_TENANT_CIO_GAP_REASON],
            "plugin_live": "regime_v2_only",
        }
    )


@router.get("/api/research-desk/industry-total-return-evidence", response_model=ApiResponse)
def tenant_research_industry_total_return_evidence(user: User = Depends(get_current_user)) -> ApiResponse:
    _ = user
    try:
        return _ok(_tenant_industry_total_return_unavailable_payload())
    except Exception as exc:
        return _err("research_industry_total_return_evidence", exc)


@router.get("/api/research-desk/data-repair-readiness", response_model=ApiResponse)
def tenant_research_data_repair_readiness(user: User = Depends(get_current_user)) -> ApiResponse:
    _ = user
    try:
        return _ok(_tenant_data_repair_unavailable_payload())
    except Exception as exc:
        return _err("research_data_repair_readiness", exc)


@router.get("/api/research-desk/prospective-readiness-audit", response_model=ApiResponse)
def tenant_research_prospective_readiness_audit(user: User = Depends(get_current_user)) -> ApiResponse:
    _ = user
    try:
        return _ok(_tenant_prospective_readiness_unavailable_payload())
    except Exception as exc:
        return _err("research_prospective_readiness_audit", exc)


def _tenant_query_text(value: Any, default: str = "") -> str:
    if isinstance(value, str):
        return value
    fallback = getattr(value, "default", default)
    if fallback is None or fallback is ...:
        return default
    return str(fallback)


def _tenant_watchlist_query_tickers(raw: Any) -> list[str]:
    text = _tenant_query_text(raw, "")
    if not text.strip():
        return []
    return [part.strip() for part in text.split(",")]


def _tenant_watchlist_unavailable_payload(*, tickers: Any, as_of: Any) -> dict[str, Any]:
    from core.research_watchlist_market_data import assemble_watchlist_market_data

    payload = assemble_watchlist_market_data(
        _tenant_watchlist_query_tickers(tickers),
        _tenant_query_text(as_of, ""),
        None,
        audience="tenant",
    )
    closed = _tenant_cio_closed_envelope(payload if isinstance(payload, dict) else {})
    closed["status"] = closed.get("status") or "unavailable"
    closed["reason"] = closed.get("reason") or "tenant_local_reads_forbidden"
    closed["tickers"] = []
    closed["rows"] = []
    closed["count"] = 0
    closed["measured_count"] = 0
    closed["benchmark"] = None
    return closed


def _tenant_macro_unavailable_payload(*, as_of: Any) -> dict[str, Any]:
    from core.research_macro_sources import build_research_macro_sources

    payload = build_research_macro_sources(_tenant_query_text(as_of, ""), None, audience="tenant")
    closed = _tenant_cio_closed_envelope(payload if isinstance(payload, dict) else {})
    closed["status"] = closed.get("status") or "unavailable"
    closed["reason"] = closed.get("reason") or "tenant_local_reads_forbidden"
    closed["series"] = []
    closed["measured_count"] = 0
    closed["retrieved_at"] = None
    return closed


@router.get("/api/research-desk/watchlist-market-data", response_model=ApiResponse)
def tenant_research_watchlist_market_data(
    tickers: str = Query(..., max_length=320),
    as_of: str = Query(..., max_length=32),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    _ = user
    try:
        return _ok(_tenant_watchlist_unavailable_payload(tickers=tickers, as_of=as_of))
    except Exception as exc:
        return _err("research_watchlist_market_data", exc)


@router.get("/api/research-desk/macro-sources", response_model=ApiResponse)
def tenant_research_macro_sources(
    as_of: str = Query(..., max_length=32),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    _ = user
    try:
        return _ok(_tenant_macro_unavailable_payload(as_of=as_of))
    except Exception as exc:
        return _err("research_macro_sources", exc)


def _tenant_cached_screener_as_of(value: Any) -> str | None:
    text = _tenant_query_text(value, "").strip()
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        return None
    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        return None
    return parsed.isoformat() if parsed.isoformat() == text else None


def _tenant_cached_screener_unavailable_payload(*, as_of: Any) -> dict[str, Any]:
    closed = _tenant_cio_closed_envelope(
        {
            "schema_id": "research_cached_screener_v1",
            "as_of": _tenant_cached_screener_as_of(as_of),
            "status": "unavailable",
            "reason": "tenant_local_reads_forbidden",
            "promotion": False,
            "places_order": False,
            "price_only": True,
            "historical_qualification": False,
            "present_certified_membership": False,
            "rows": [],
            "rejected": [],
            "counts": {},
        }
    )
    closed["status"] = "unavailable"
    closed["reason"] = "tenant_local_reads_forbidden"
    closed["rows"] = []
    closed["rejected"] = []
    closed["counts"] = {}
    return closed


@router.get("/api/research-desk/cached-screener", response_model=ApiResponse)
def tenant_research_cached_screener(
    as_of: str = Query(..., max_length=32),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    _ = user
    try:
        return _ok(_tenant_cached_screener_unavailable_payload(as_of=as_of))
    except Exception as exc:
        return _err("research_cached_screener", exc)


def _tenant_operating_history_as_of(value: Any) -> str | None:
    text = _tenant_query_text(value, "").strip()
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        return None
    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        return None
    return parsed.isoformat() if parsed.isoformat() == text else None


def _tenant_operating_history_ticker(value: Any) -> str | None:
    text = _tenant_query_text(value, "").strip().upper()
    return text if text in {"AAPL", "NVDA", "CVX"} else None


def _tenant_company_operating_history_unavailable_payload(*, ticker: Any, as_of: Any) -> dict[str, Any]:
    closed = _tenant_cio_closed_envelope(
        {
            "schema_id": "research_company_operating_history_v1",
            "ok": False,
            "ticker": _tenant_operating_history_ticker(ticker),
            "as_of": _tenant_operating_history_as_of(as_of),
            "status": "unavailable",
            "reason": "tenant_local_reads_forbidden",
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
            "warnings": ["tenant_local_reads_forbidden"],
            "provenance": {"abspath_omitted": True, "local_reads": False},
        }
    )
    closed["status"] = "unavailable"
    closed["reason"] = "tenant_local_reads_forbidden"
    closed["quarters"] = []
    closed["receipts"] = []
    closed["quarter_count"] = None
    closed["recommendation"] = None
    closed["promotion"] = False
    closed["pit_certified"] = False
    closed["pit_eligible"] = False
    closed["backtest_eligible"] = False
    return closed


def _tenant_unexpected_query_keys(request: Request, allowed: frozenset[str]) -> bool:
    params = request.query_params
    for key in params.keys():
        if key not in allowed:
            return True
        if len(params.getlist(key)) != 1:
            return True
    return False


@router.get("/api/research-desk/company-operating-history", response_model=ApiResponse)
def tenant_research_company_operating_history(
    request: Request,
    ticker: str = Query(..., max_length=16),
    as_of: str = Query(..., max_length=32),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    _ = user
    try:
        if _tenant_unexpected_query_keys(request, frozenset({"ticker", "as_of"})):
            return _ok(
                _tenant_company_operating_history_unavailable_payload(ticker=None, as_of=None)
                | {"reason": "unexpected_query_parameter", "status": "invalid"}
            )
        return _ok(_tenant_company_operating_history_unavailable_payload(ticker=ticker, as_of=as_of))
    except Exception as exc:
        return _err("research_company_operating_history", exc)


def _tenant_relationship_study_tickers(value: Any) -> list[str] | None:
    text = _tenant_query_text(value, "").strip()
    if not text:
        return None
    ordered: list[str] = []
    seen: set[str] = set()
    for part in text.split(","):
        symbol = part.strip().upper()
        if not symbol or symbol not in {"AAPL", "NVDA", "CVX", "CAT", "WMT", "SPY"} or symbol in seen:
            return None
        seen.add(symbol)
        ordered.append(symbol)
    return ordered or None


def _tenant_relationship_study_unavailable_payload(*, tickers: Any, as_of: Any) -> dict[str, Any]:
    reviewed = ["AAPL", "NVDA", "CVX", "CAT", "WMT", "SPY"]
    parsed_tickers = _tenant_relationship_study_tickers(tickers)
    closed = _tenant_cio_closed_envelope(
        {
            "schema_id": "research_relationship_study_v1",
            "tickers": parsed_tickers or [],
            "as_of": _tenant_operating_history_as_of(as_of),
            "status": "unavailable",
            "reason": "tenant_local_reads_forbidden",
            "count": None,
            "universe": {
                "kind": "constrained_five_name_study",
                "allowlist": reviewed,
                "accepted_universe": reviewed,
                "requested": parsed_tickers or [],
                "benchmark": "SPY",
            },
            "series": [],
            "pairs": [],
            "matrix": {"tickers": [], "raw": [], "residual": [], "down_market": [], "missing_is_null": True},
            "promotion": False,
            "places_order": False,
            "trade_rank": False,
            "causal_claim": False,
            "price_only": True,
            "abspath_omitted": True,
        }
    )
    closed["status"] = "unavailable"
    closed["reason"] = "tenant_local_reads_forbidden"
    closed["count"] = None
    closed["pairs"] = []
    closed["series"] = []
    closed["trade_rank"] = False
    closed["causal_claim"] = False
    closed["promotion"] = False
    return closed


@router.get("/api/research-desk/relationship-study", response_model=ApiResponse)
def tenant_research_relationship_study(
    request: Request,
    tickers: str = Query(..., max_length=64),
    as_of: str = Query(..., max_length=32),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    _ = user
    try:
        if _tenant_unexpected_query_keys(request, frozenset({"tickers", "as_of"})):
            closed = _tenant_relationship_study_unavailable_payload(tickers=None, as_of=None)
            closed["status"] = "invalid"
            closed["reason"] = "unexpected_query_parameter"
            closed["tickers"] = []
            closed["as_of"] = None
            return _ok(closed)
        return _ok(_tenant_relationship_study_unavailable_payload(tickers=tickers, as_of=as_of))
    except Exception as exc:
        return _err("research_relationship_study", exc)


def _tenant_tail_risk_tickers(value: Any) -> list[str] | None:
    text = _tenant_query_text(value, "").strip()
    if not text:
        return None
    ordered: list[str] = []
    seen: set[str] = set()
    for part in text.split(","):
        symbol = part.strip().upper()
        if not symbol or symbol not in {"AAPL", "NVDA", "CVX", "CAT", "WMT"} or symbol in seen:
            return None
        seen.add(symbol)
        ordered.append(symbol)
    return ordered or None


def _tenant_tail_risk_evidence_unavailable_payload(*, tickers: Any, as_of: Any) -> dict[str, Any]:
    parsed_tickers = _tenant_tail_risk_tickers(tickers)
    closed = _tenant_cio_closed_envelope(
        {
            "schema_id": "research_tail_risk_evidence_v1",
            "tickers": parsed_tickers or [],
            "as_of": _tenant_operating_history_as_of(as_of),
            "status": "unavailable",
            "reason": "tenant_local_reads_forbidden",
            "count": None,
            "measured_count": None,
            "benchmark": None,
            "rows": [],
            "windows": [],
            "forward_fill": False,
            "forward_var": False,
            "historic_close_price_tails": True,
            "risk_capacity": False,
            "order_size": False,
            "alpha": False,
            "price_only": True,
            "promotion": False,
            "places_order": False,
            "abspath_omitted": True,
        }
    )
    closed["status"] = "unavailable"
    closed["reason"] = "tenant_local_reads_forbidden"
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


@router.get("/api/research-desk/tail-risk-evidence", response_model=ApiResponse)
def tenant_research_tail_risk_evidence(
    request: Request,
    tickers: str = Query(..., max_length=64),
    as_of: str = Query(..., max_length=32),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    _ = user
    try:
        if _tenant_unexpected_query_keys(request, frozenset({"tickers", "as_of"})):
            closed = _tenant_tail_risk_evidence_unavailable_payload(tickers=None, as_of=None)
            closed["status"] = "invalid"
            closed["reason"] = "unexpected_query_parameter"
            closed["tickers"] = []
            closed["as_of"] = None
            return _ok(closed)
        return _ok(_tenant_tail_risk_evidence_unavailable_payload(tickers=tickers, as_of=as_of))
    except Exception as exc:
        return _err("research_tail_risk_evidence", exc)


def _tenant_benchmark_qualification_unavailable_payload(*, as_of: Any) -> dict[str, Any]:
    closed = _tenant_cio_closed_envelope(
        {
            "schema_id": "research_benchmark_qualification_evidence_v1",
            "ok": False,
            "as_of": _tenant_operating_history_as_of(as_of),
            "status": "unavailable",
            "reason": "tenant_local_reads_forbidden",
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
            "abspath_omitted": True,
            "network": False,
            "promotion": False,
            "alpha_claim": False,
        }
    )
    closed["status"] = "unavailable"
    closed["reason"] = "tenant_local_reads_forbidden"
    closed["qualification"] = False
    closed["same_window_returns"] = None
    closed["lean_strict"] = None
    closed["promotion"] = False
    closed["alpha_claim"] = False
    return closed


@router.get("/api/research-desk/benchmark-qualification-evidence", response_model=ApiResponse)
def tenant_research_benchmark_qualification_evidence(
    request: Request,
    as_of: str = Query(..., max_length=32),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    _ = user
    try:
        if _tenant_unexpected_query_keys(request, frozenset({"as_of"})):
            closed = _tenant_benchmark_qualification_unavailable_payload(as_of=None)
            closed["status"] = "invalid"
            closed["reason"] = "unexpected_query_parameter"
            closed["as_of"] = None
            return _ok(closed)
        return _ok(_tenant_benchmark_qualification_unavailable_payload(as_of=as_of))
    except Exception as exc:
        return _err("research_benchmark_qualification_evidence", exc)
