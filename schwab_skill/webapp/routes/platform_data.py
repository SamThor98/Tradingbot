"""Read-only free market-data APIs: short interest, earnings, macro supplement, SIC RS.

Operator routes read the platform cache only and fail closed with no data yet.
Network refresh belongs to scripts/refresh_platform_mktdata.py. Tenant routes
fail closed without local reads. Research only; no orders.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query

from core.platform_data import invalid, normalize_ticker, parse_as_of
from core.platform_earnings import earnings_for_symbol, upcoming_earnings
from core.platform_macro_supplement import build_macro_supplement
from core.platform_sector_strength import build_sector_strength
from core.platform_short_interest import short_interest_for_symbol, short_interest_movers

from ..models import User
from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse
from ..security import get_current_user

LOG = logging.getLogger(__name__)

operator_router = APIRouter(tags=["platform-data"], dependencies=[Depends(_require_api_key_if_set)])
tenant_router = APIRouter(tags=["platform-data"])


def _ok(data: Any) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _bad_ticker(stream: str) -> ApiResponse:
    return _ok(invalid(stream=stream, reason="invalid_symbol"))


def _bad_as_of(stream: str) -> ApiResponse:
    return _ok(invalid(stream=stream, reason="invalid_as_of"))


@operator_router.get("/api/data/short-interest-movers", response_model=ApiResponse)
def short_interest_movers_route(
    as_of: str | None = Query(None, max_length=32),
    limit: int = Query(25, ge=1, le=100),
) -> ApiResponse:
    if as_of is not None and parse_as_of(as_of) is None:
        return _bad_as_of("short_interest")
    try:
        return _ok(short_interest_movers(as_of=as_of, limit=limit))
    except Exception as exc:
        LOG.warning("short_interest_movers failed: %s", exc)
        return ApiResponse(ok=False, error="short_interest_movers failed.")


@operator_router.get("/api/data/short-interest/{symbol}", response_model=ApiResponse)
def short_interest_symbol_route(symbol: str, as_of: str | None = Query(None, max_length=32)) -> ApiResponse:
    ticker = normalize_ticker(symbol)
    if ticker is None:
        return _bad_ticker("short_interest")
    if as_of is not None and parse_as_of(as_of) is None:
        return _bad_as_of("short_interest")
    try:
        return _ok(short_interest_for_symbol(ticker, as_of=as_of))
    except Exception as exc:
        LOG.warning("short_interest failed: %s", exc)
        return ApiResponse(ok=False, error="short_interest failed.")


@operator_router.get("/api/data/earnings-upcoming", response_model=ApiResponse)
def earnings_upcoming_route(as_of: str | None = Query(None, max_length=32)) -> ApiResponse:
    if as_of is not None and parse_as_of(as_of) is None:
        return _bad_as_of("earnings")
    try:
        return _ok(upcoming_earnings(as_of=as_of))
    except Exception as exc:
        LOG.warning("earnings_upcoming failed: %s", exc)
        return ApiResponse(ok=False, error="earnings_upcoming failed.")


@operator_router.get("/api/data/earnings/{symbol}", response_model=ApiResponse)
def earnings_symbol_route(symbol: str, as_of: str | None = Query(None, max_length=32)) -> ApiResponse:
    ticker = normalize_ticker(symbol)
    if ticker is None:
        return _bad_ticker("earnings")
    if as_of is not None and parse_as_of(as_of) is None:
        return _bad_as_of("earnings")
    try:
        return _ok(earnings_for_symbol(ticker, as_of=as_of))
    except Exception as exc:
        LOG.warning("earnings failed: %s", exc)
        return ApiResponse(ok=False, error="earnings failed.")


@operator_router.get("/api/data/macro", response_model=ApiResponse)
def macro_supplement_route(as_of: str | None = Query(None, max_length=32)) -> ApiResponse:
    if as_of is not None and parse_as_of(as_of) is None:
        return _bad_as_of("macro_supplement")
    try:
        return _ok(build_macro_supplement(as_of=as_of))
    except Exception as exc:
        LOG.warning("macro_supplement failed: %s", exc)
        return ApiResponse(ok=False, error="macro_supplement failed.")


@operator_router.get("/api/data/sector-strength", response_model=ApiResponse)
def sector_strength_route(as_of: str | None = Query(None, max_length=32)) -> ApiResponse:
    if as_of is not None and parse_as_of(as_of) is None:
        return _bad_as_of("sector_strength")
    try:
        return _ok(build_sector_strength(as_of=as_of))
    except Exception as exc:
        LOG.warning("sector_strength failed: %s", exc)
        return ApiResponse(ok=False, error="sector_strength failed.")


def _tenant_closed(stream: str) -> ApiResponse:
    return _ok(
        {
            "status": "unavailable",
            "reason": "tenant_local_reads_forbidden",
            "stream": stream,
            "message": "no data yet",
        }
    )


@tenant_router.get("/api/data/short-interest-movers", response_model=ApiResponse)
@tenant_router.get("/api/data/short-interest/{symbol}", response_model=ApiResponse)
def tenant_short_interest(symbol: str | None = None, _user: User = Depends(get_current_user)) -> ApiResponse:
    _ = symbol
    return _tenant_closed("short_interest")


@tenant_router.get("/api/data/earnings-upcoming", response_model=ApiResponse)
@tenant_router.get("/api/data/earnings/{symbol}", response_model=ApiResponse)
def tenant_earnings(symbol: str | None = None, _user: User = Depends(get_current_user)) -> ApiResponse:
    _ = symbol
    return _tenant_closed("earnings")


@tenant_router.get("/api/data/macro", response_model=ApiResponse)
def tenant_macro(_user: User = Depends(get_current_user)) -> ApiResponse:
    return _tenant_closed("macro_supplement")


@tenant_router.get("/api/data/sector-strength", response_model=ApiResponse)
def tenant_sector_strength(_user: User = Depends(get_current_user)) -> ApiResponse:
    return _tenant_closed("sector_strength")
