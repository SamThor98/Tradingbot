"""AMD tagged cash-scope GET route. Operator comes from the trusted peer only."""

from __future__ import annotations

from fastapi import Request
from webapp.schemas import ApiResponse

import amd_tagged_cash_scopes as amd

ROUTE = "/api/research-desk/amd-tagged-cash-scopes"
HOST = "127.0.0.1"


def query_items_ok(items: list[tuple[str, str]]) -> bool:
    if len(items) != 2:
        return False
    keys = [key for key, _value in items]
    return (
        keys.count("ticker") == 1
        and keys.count("as_of") == 1
        and set(keys)
        == {
            "ticker",
            "as_of",
        }
    )


def research_amd_tagged_cash_scopes(request: Request) -> ApiResponse:
    operator = request.client is not None and request.client.host == HOST
    items = list(request.query_params.multi_items())
    if not query_items_ok(items):
        return ApiResponse(
            ok=True, data=amd.closed("unexpected_query_parameter"), error=None
        )
    query = {key: value for key, value in items}
    if query.get("ticker") != "AMD" or query.get("as_of") != "2026-12-29":
        return ApiResponse(ok=True, data=amd.closed("scope_not_reviewed"), error=None)
    data = amd.load_scopes(
        query.get("ticker"),
        query.get("as_of"),
        operator=operator is True,
        audience="operator",
        query=query,
    )
    return ApiResponse(ok=True, data=data, error=None)
