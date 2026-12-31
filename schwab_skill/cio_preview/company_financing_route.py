"""Operator GET handler for measured company financing. Read-only."""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import Request
from webapp.schemas import ApiResponse

from company_financing import REVIEWED_AS_OF, build_company_financing, closed_payload

LOG = logging.getLogger(__name__)
ROUTE_PATH = "/api/research-desk/company-financing"
ALLOWED_QUERY_KEYS = frozenset({"ticker", "as_of"})


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _json_payload(payload: Any) -> Any:
    return json.loads(json.dumps(payload, default=str))


def _unexpected_query_keys(request: Request) -> bool:
    params = request.query_params
    keys = set(params.keys())
    if "ticker" not in keys:
        return True
    if not keys.issubset(ALLOWED_QUERY_KEYS):
        return True
    for key in keys:
        if len(params.getlist(key)) != 1:
            return True
    return False


def research_company_financing(request: Request) -> ApiResponse:
    try:
        if _unexpected_query_keys(request):
            return _ok(
                _json_payload(
                    closed_payload(
                        ticker=None,
                        as_of=None,
                        status="invalid",
                        reason="unexpected_query_parameter",
                    )
                )
            )
        ticker = str(request.query_params.get("ticker") or "")
        as_of = str(request.query_params.get("as_of") or REVIEWED_AS_OF)
        return _ok(_json_payload(build_company_financing(ticker, as_of)))
    except Exception as exc:  # noqa: BLE001
        LOG.warning("%s failed: %s", ROUTE_PATH, exc)
        return ApiResponse(ok=False, error=f"{ROUTE_PATH} failed.")
