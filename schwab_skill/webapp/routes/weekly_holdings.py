"""Read-only 10-week SMA monitor for holdings the portfolio screen already shows."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query

from core.weekly_bars import WEEKLY_HISTORY_CALENDAR_DAYS
from core.weekly_holdings import (
    build_weekly_holdings_monitor,
    equity_symbols_from_summary,
    parse_symbol_query,
)

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["weekly-holdings"], dependencies=[Depends(_require_api_key_if_set)])

SKILL_DIR = Path(__file__).resolve().parent.parent.parent


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/api/weekly-holdings", response_model=ApiResponse)
def get_weekly_holdings(symbols: str | None = Query(default=None)) -> ApiResponse:
    """Last weekly close versus the 10-week SMA. Display only.

    With no ``symbols`` query, holdings come from the Schwab account status
    the portfolio table uses. A query lists the manual book's tickers.
    """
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

        def history_for(symbol: str):
            return get_daily_history(
                symbol,
                days=WEEKLY_HISTORY_CALENDAR_DAYS,
                auth=auth,
                skill_dir=SKILL_DIR,
                extended_history=True,
            )

        return _ok(build_weekly_holdings_monitor(requested, history_for))
    except Exception as exc:
        return _err("weekly_holdings", exc)
