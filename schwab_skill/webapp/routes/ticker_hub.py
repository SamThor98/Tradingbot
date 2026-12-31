"""Read-only ticker hub API. Research only; no orders."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query

from webapp.ticker_hub_service import (
    SECTION_ORDER,
    build_ticker_hub,
    load_hub_section,
    normalize_as_of,
    normalize_ticker,
    search_tickers,
)

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)
router = APIRouter(tags=["ticker-hub"], dependencies=[Depends(_require_api_key_if_set)])


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(message: str) -> ApiResponse:
    return ApiResponse(ok=False, error=message)


@router.get("/api/ticker-hub/search", response_model=ApiResponse)
def ticker_hub_search(
    q: str = Query(default="", max_length=32),
    limit: int = Query(default=20, ge=1, le=50),
) -> ApiResponse:
    try:
        return _ok(search_tickers(q, limit=limit))
    except Exception as exc:
        LOG.warning("ticker hub search failed: %s", exc)
        return _err("ticker hub search failed")


@router.get("/api/ticker-hub/{symbol}/section/{section_id}", response_model=ApiResponse)
def ticker_hub_section(
    symbol: str,
    section_id: str,
    as_of: str | None = Query(default=None, max_length=10),
) -> ApiResponse:
    ticker = normalize_ticker(symbol)
    if not ticker:
        return _err("invalid ticker")
    if section_id not in SECTION_ORDER:
        return _err("invalid section")
    if as_of is not None and (len(as_of) != 10 or as_of[4] != "-" or as_of[7] != "-"):
        return _err("invalid as_of")
    try:
        return _ok(load_hub_section(ticker, section_id, as_of=as_of))
    except ValueError as exc:
        return _err(str(exc))
    except Exception as exc:
        LOG.warning("ticker hub section %s failed for %s: %s", section_id, ticker, exc)
        return _err("ticker hub section failed")


@router.get("/api/ticker-hub/{symbol}", response_model=ApiResponse)
def ticker_hub(symbol: str, as_of: str | None = Query(default=None, max_length=10)) -> ApiResponse:
    ticker = normalize_ticker(symbol)
    if not ticker:
        return _err("invalid ticker")
    cutoff = None
    if as_of is not None:
        try:
            cutoff = normalize_as_of(as_of)
        except ValueError:
            return _err("invalid as_of")
    try:
        return _ok(build_ticker_hub(ticker, as_of=cutoff))
    except ValueError as exc:
        return _err(str(exc))
    except Exception as exc:
        LOG.warning("ticker hub failed for %s: %s", ticker, exc)
        return _err("ticker hub failed")
