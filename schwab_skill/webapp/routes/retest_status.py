"""Read-only retest status for holdings and the latest scan. No orders."""

from __future__ import annotations

import logging
import os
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


@router.get("/api/retest-status", response_model=ApiResponse)
def get_retest_status(
    symbols: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> ApiResponse:
    """Retest status where a breakout level is already known. Display only."""
    try:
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

        return _ok(build_retest_view(subjects, history_for))
    except Exception as exc:
        return _err("retest_status", exc)
