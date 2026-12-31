"""Read-only retest status for holdings and the latest scan. No orders."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from core.retest_status import RETEST_HISTORY_DAYS, build_retest_view, subjects_from
from core.weekly_holdings import equity_symbols_from_summary, parse_symbol_query

from ..db import get_db
from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["retest-status"], dependencies=[Depends(_require_api_key_if_set)])

SKILL_DIR = Path(__file__).resolve().parent.parent.parent
_RETEST_TTL_SEC = 60.0
_SNAPSHOT_DIR = SKILL_DIR / ".runtime" / "retest_snapshots"
_retest_lock = threading.Lock()
_retest_cache: dict[str, tuple[float, Any]] = {}
_retest_refreshing: set[str] = set()
_retest_disk_loaded: set[str] = set()


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


def _local_user_id() -> str:
    return (os.getenv("WEB_LOCAL_USER_ID", "local") or "local").strip() or "local"


def load_latest_scan_payloads(db: Session, user_id: str) -> list[dict[str, Any]]:
    from ..models import ScanResult

    latest = db.query(ScanResult).filter(ScanResult.user_id == user_id).order_by(ScanResult.created_at.desc()).first()
    if latest is None:
        return []
    rows = db.query(ScanResult).filter(ScanResult.user_id == user_id, ScanResult.job_id == latest.job_id).all()
    payloads: list[dict[str, Any]] = []
    for row in rows:
        payload = dict(row.payload_json) if isinstance(row.payload_json, dict) else {}
        payload.setdefault("ticker", row.ticker)
        payloads.append(payload)
    return payloads


def _snapshot_path(cache_key: str) -> Path:
    safe = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in cache_key)[:80] or "default"
    return _SNAPSHOT_DIR / f"{safe}.json"


def _read_snapshot(cache_key: str) -> dict[str, Any] | None:
    path = _snapshot_path(cache_key)
    try:
        if not path.exists():
            return None
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def _write_snapshot(cache_key: str, payload: dict[str, Any]) -> None:
    try:
        _SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        _snapshot_path(cache_key).write_text(json.dumps(payload, default=str), encoding="utf-8")
    except Exception:
        pass


def _hydrate_disk(cache_key: str) -> None:
    with _retest_lock:
        if cache_key in _retest_disk_loaded:
            return
        _retest_disk_loaded.add(cache_key)
        if cache_key in _retest_cache:
            return
    snap = _read_snapshot(cache_key)
    if not isinstance(snap, dict):
        return
    with _retest_lock:
        _retest_cache.setdefault(cache_key, (0.0, snap))


def _pending_payload() -> dict[str, Any]:
    return {
        "rows": [],
        "band_pct": 0.03,
        "read_only": True,
        "freshness": "pending",
        "cache_age_sec": None,
        "note": "Retest compute is running in the background. This panel does not trade.",
    }


def _compute_retest_payload(symbols: str | None, db: Session) -> dict[str, Any] | ApiResponse:
    from market_data import get_daily_history
    from schwab_auth import DualSchwabAuth

    auth = DualSchwabAuth(skill_dir=SKILL_DIR)
    requested = parse_symbol_query(symbols)
    if requested is None:
        from execution import get_account_status

        from .._shared import build_portfolio_summary

        status_data = get_account_status(auth=auth, skill_dir=SKILL_DIR)
        if isinstance(status_data, str):
            return ApiResponse(ok=False, error=status_data)
        requested = equity_symbols_from_summary(build_portfolio_summary(status_data))
    scan_payloads = load_latest_scan_payloads(db, _local_user_id())
    subjects = subjects_from(requested, scan_payloads)

    def history_for(symbol: str):
        return get_daily_history(
            symbol,
            days=RETEST_HISTORY_DAYS,
            auth=auth,
            skill_dir=SKILL_DIR,
            extended_history=False,
        )

    payload = build_retest_view(subjects, history_for)
    return payload if isinstance(payload, dict) else {"rows": [], "band_pct": 0.03, "read_only": True}


def _store(cache_key: str, payload: dict[str, Any]) -> None:
    with _retest_lock:
        _retest_cache[cache_key] = (time.monotonic(), payload)
    _write_snapshot(cache_key, payload)


def _start_refresh(cache_key: str, symbols: str | None) -> None:
    with _retest_lock:
        if cache_key in _retest_refreshing:
            return
        _retest_refreshing.add(cache_key)

    def _refresh() -> None:
        db2 = None
        try:
            db_gen = get_db()
            db2 = next(db_gen)
            built = _compute_retest_payload(symbols, db2)
            if isinstance(built, dict):
                _store(cache_key, built)
        except Exception as exc:
            LOG.warning("retest background refresh failed: %s", exc)
            with _retest_lock:
                hit = _retest_cache.get(cache_key)
                if not (hit and isinstance(hit[1], dict) and hit[1].get("rows") is not None):
                    _retest_cache[cache_key] = (
                        time.monotonic(),
                        {
                            "rows": [],
                            "source": "error",
                            "freshness": "error",
                            "error": "Retest refresh failed.",
                            "band_pct": 0.03,
                        },
                    )
        finally:
            closer = getattr(db2, "close", None)
            if callable(closer):
                closer()
            with _retest_lock:
                _retest_refreshing.discard(cache_key)

    threading.Thread(target=_refresh, daemon=True, name="retest-refresh").start()


@router.get("/api/retest-status", response_model=ApiResponse)
def get_retest_status(
    symbols: str | None = Query(default=None),
    wait: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> ApiResponse:
    """Retest status where a breakout level is already known. Display only."""
    try:
        cache_key = (symbols or "").strip().upper() or "__portfolio__"
        _hydrate_disk(cache_key)
        now = time.monotonic()
        with _retest_lock:
            hit = _retest_cache.get(cache_key)
            error_hit = bool(
                hit
                and isinstance(hit[1], dict)
                and (hit[1].get("source") == "error" or hit[1].get("freshness") == "error")
            )
            if hit and error_hit:
                payload = dict(hit[1])
                payload["freshness"] = "error"
        if error_hit:
            _start_refresh(cache_key, symbols)
            return _ok(payload)
        with _retest_lock:
            hit = _retest_cache.get(cache_key)
            if hit and hit[0] > 0 and (now - hit[0]) < _RETEST_TTL_SEC:
                payload = dict(hit[1]) if isinstance(hit[1], dict) else hit[1]
                if isinstance(payload, dict):
                    payload["freshness"] = "cached"
                    payload["cache_age_sec"] = round(now - hit[0], 3)
                return _ok(payload)
            stale = hit[1] if hit else None
            stale_at = hit[0] if hit else 0.0
        if isinstance(stale, dict):
            _start_refresh(cache_key, symbols)
            payload = dict(stale)
            payload["freshness"] = "stale"
            payload["cache_age_sec"] = round(now - stale_at, 3) if stale_at else None
            return _ok(payload)
        if wait:
            built = _compute_retest_payload(symbols, db)
            if isinstance(built, ApiResponse):
                return built
            _store(cache_key, built)
            out = dict(built)
            out["freshness"] = "fresh"
            return _ok(out)
        _start_refresh(cache_key, symbols)
        return _ok(_pending_payload())
    except Exception as exc:
        return _err("retest_status", exc)
