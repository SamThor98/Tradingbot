"""Separate read-only CVX annual tagged cash route. Reject extra/repeated queries before disk."""
from __future__ import annotations
from fastapi import Request
from webapp.schemas import ApiResponse
from cvx_annual_cash_static import assemble, closed

ROUTE = "/api/research-desk/cvx-annual-cash"


def query_ok(params) -> bool:
    return set(params.keys()) == {"ticker", "as_of"} and all(len(params.getlist(k)) == 1 for k in ("ticker", "as_of"))


def research_cvx_annual_cash(request: Request) -> ApiResponse:
    try:
        if not query_ok(request.query_params):
            return ApiResponse(ok=True, data=closed("invalid", "unexpected_query_parameter"))
        return ApiResponse(ok=True, data=assemble(request.query_params.get("ticker"), request.query_params.get("as_of")))
    except Exception:
        return ApiResponse(ok=True, data=closed("unavailable", "unavailable"))
