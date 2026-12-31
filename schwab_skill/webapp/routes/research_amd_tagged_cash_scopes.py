"""Read-only AMD tagged cash-scopes routes for operator and tenant apps."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from core.research_amd_tagged_cash_scopes import (
    AS_OF,
    closed,
    load_amd_tagged_cash_scopes,
    unexpected_query,
)
from webapp.route_helpers import require_api_key_if_set as _require_api_key_if_set
from webapp.schemas import ApiResponse

from ..security import get_current_user

ROUTE = "/api/research-desk/amd-tagged-cash-scopes"
TENANT_ROUTE = "/api/tenant/research-desk/amd-tagged-cash-scopes"

operator_router = APIRouter(
    tags=["research-desk"],
    dependencies=[Depends(_require_api_key_if_set)],
)

tenant_router = APIRouter(tags=["tenant-research-desk"])


@operator_router.get(ROUTE, response_model=ApiResponse)
def research_amd_tagged_cash_scopes(
    request: Request,
    ticker: str = Query(..., min_length=1, max_length=16),
    as_of: str = Query(default=AS_OF, min_length=10, max_length=10),
) -> ApiResponse:
    query = dict(request.query_params)
    if unexpected_query(query):
        return ApiResponse(ok=True, data=closed("unexpected_query_parameter"), error=None)
    data = load_amd_tagged_cash_scopes(
        ticker=ticker.strip().upper(),
        as_of=as_of.strip(),
        operator_authorized=True,
    )
    return ApiResponse(ok=True, data=data, error=None)


@tenant_router.get(TENANT_ROUTE, response_model=ApiResponse)
def tenant_research_amd_tagged_cash_scopes(
    request: Request,
    ticker: str = Query(..., min_length=1, max_length=16),
    as_of: str = Query(default=AS_OF, min_length=10, max_length=10),
    user: object = Depends(get_current_user),
) -> ApiResponse:
    _ = (request, ticker, as_of, user)
    return ApiResponse(ok=True, data=closed("tenant_local_reads_forbidden"), error=None)
