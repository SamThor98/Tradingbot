"""Read-only per-ticker personality stats. Display only; no orders."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Path

from core.stock_personality import compute_stock_personality, normalize_ticker

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["stock-personality"], dependencies=[Depends(_require_api_key_if_set)])

TICKER_PATH_PATTERN = r"^[A-Za-z][A-Za-z0-9.\-]{0,9}$"


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/api/stock-personality/{ticker}", response_model=ApiResponse)
def get_stock_personality(
    ticker: str = Path(..., pattern=TICKER_PATH_PATTERN, min_length=1, max_length=10),
    _auth: dict[str, str] = Depends(_require_api_key_if_set),
) -> ApiResponse:
    """Personality stats from local daily bars. Display only."""
    try:
        symbol = normalize_ticker(ticker)
        if not symbol:
            return ApiResponse(ok=False, error="invalid_ticker")
        from core.point_in_time import market_today

        return _ok(compute_stock_personality(symbol, as_of=market_today()))
    except Exception as exc:
        return _err("stock_personality", exc)
