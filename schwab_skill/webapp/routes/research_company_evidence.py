"""Read-only SEC company evidence: earnings calendar, financing, profit bridge, annual cash.

Operator routes use the existing research-desk API-key dependency and read local
files only. Tenant routes return a closed payload before any disk read.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from core.cio_company_evidence import (
    VIEW_ANNUAL_CASH,
    VIEW_BRIDGE,
    VIEW_CALENDAR,
    VIEW_FINANCING,
    envelope,
)
from core.cio_company_views import build_calendar, build_company_view, covered_companies

from ..models import User
from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse
from ..security import get_current_user

LOG = logging.getLogger(__name__)

UNIVERSE_PATH = "/api/research-desk/company-evidence-universe"
CALENDAR_PATH = "/api/research-desk/earnings-calendar"
FINANCING_PATH = "/api/research-desk/company-financing"
BRIDGE_PATH = "/api/research-desk/company-profit-bridge"
ANNUAL_CASH_PATH = "/api/research-desk/annual-cash-conversion"
VIEW_UNIVERSE = "company_evidence_universe"
VIEW_BY_PATH = {
    UNIVERSE_PATH: VIEW_UNIVERSE,
    CALENDAR_PATH: VIEW_CALENDAR,
    FINANCING_PATH: VIEW_FINANCING,
    BRIDGE_PATH: VIEW_BRIDGE,
    ANNUAL_CASH_PATH: VIEW_ANNUAL_CASH,
}

operator_router = APIRouter(tags=["research-company-evidence"], dependencies=[Depends(_require_api_key_if_set)])
tenant_router = APIRouter(tags=["research-company-evidence"])


def _unexpected_query(request: Request, allowed: frozenset[str]) -> bool:
    params = request.query_params
    return any(key not in allowed or len(params.getlist(key)) != 1 for key in params.keys())


def _respond(request: Request, view: str, allowed: frozenset[str], build: Callable[[], dict[str, Any]]) -> ApiResponse:
    if _unexpected_query(request, allowed):
        return ApiResponse(
            ok=True, data=envelope(view, status="invalid", reason="unexpected_query_parameter", as_of=None)
        )
    try:
        return ApiResponse(ok=True, data=build())
    except Exception as exc:
        LOG.exception("%s failed: %s", view, type(exc).__name__)
        return ApiResponse(ok=False, error=f"{view} failed.")


_CALENDAR_KEYS = frozenset({"as_of"})
_COMPANY_KEYS = frozenset({"ticker", "as_of"})


@operator_router.get(UNIVERSE_PATH, response_model=ApiResponse)
def company_evidence_universe(request: Request) -> ApiResponse:
    return _respond(
        request,
        VIEW_UNIVERSE,
        frozenset(),
        lambda: envelope(VIEW_UNIVERSE, status="ok", reason=None, as_of=None, rows=covered_companies()),
    )


@operator_router.get(CALENDAR_PATH, response_model=ApiResponse)
def earnings_calendar(request: Request, as_of: str | None = Query(None, max_length=32)) -> ApiResponse:
    return _respond(request, VIEW_CALENDAR, _CALENDAR_KEYS, lambda: build_calendar(as_of))


@operator_router.get(FINANCING_PATH, response_model=ApiResponse)
def company_financing(
    request: Request, ticker: str = Query(..., max_length=16), as_of: str | None = Query(None, max_length=32)
) -> ApiResponse:
    return _respond(request, VIEW_FINANCING, _COMPANY_KEYS, lambda: build_company_view(VIEW_FINANCING, ticker, as_of))


@operator_router.get(BRIDGE_PATH, response_model=ApiResponse)
def company_profit_bridge(
    request: Request, ticker: str = Query(..., max_length=16), as_of: str | None = Query(None, max_length=32)
) -> ApiResponse:
    return _respond(request, VIEW_BRIDGE, _COMPANY_KEYS, lambda: build_company_view(VIEW_BRIDGE, ticker, as_of))


@operator_router.get(ANNUAL_CASH_PATH, response_model=ApiResponse)
def annual_cash_conversion(
    request: Request, ticker: str = Query(..., max_length=16), as_of: str | None = Query(None, max_length=32)
) -> ApiResponse:
    return _respond(
        request, VIEW_ANNUAL_CASH, _COMPANY_KEYS, lambda: build_company_view(VIEW_ANNUAL_CASH, ticker, as_of)
    )


@tenant_router.get(UNIVERSE_PATH, response_model=ApiResponse)
@tenant_router.get(CALENDAR_PATH, response_model=ApiResponse)
@tenant_router.get(FINANCING_PATH, response_model=ApiResponse)
@tenant_router.get(BRIDGE_PATH, response_model=ApiResponse)
@tenant_router.get(ANNUAL_CASH_PATH, response_model=ApiResponse)
def tenant_company_evidence(request: Request, _user: User = Depends(get_current_user)) -> ApiResponse:
    view = VIEW_BY_PATH[request.scope["route"].path]
    return ApiResponse(
        ok=True, data=envelope(view, status="unavailable", reason="tenant_local_reads_forbidden", as_of=None)
    )
