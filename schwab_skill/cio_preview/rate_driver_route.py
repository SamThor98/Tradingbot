"""Operator GET handler for the fixed DGS10 rate-driver study. Read-only."""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import Request
from webapp.schemas import ApiResponse

from rate_driver import FIXED_AS_OF, assemble_rate_driver, closed_payload

LOG = logging.getLogger(__name__)
ROUTE_PATH = "/api/research-desk/rate-driver"
ALLOWED_QUERY_KEYS = frozenset({"as_of"})


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _json_payload(payload: Any) -> Any:
    return json.loads(json.dumps(payload, default=str))


def _unexpected_query_keys(request: Request) -> bool:
    params = request.query_params
    keys = set(params.keys())
    if not keys.issubset(ALLOWED_QUERY_KEYS):
        return True
    for key in keys:
        if len(params.getlist(key)) != 1:
            return True
    return False


def research_rate_driver(request: Request) -> ApiResponse:
    try:
        if _unexpected_query_keys(request):
            return _ok(
                _json_payload(
                    closed_payload(
                        status="invalid",
                        reason="unexpected_query_parameter",
                        as_of=None,
                    )
                )
            )
        as_of = str(request.query_params.get("as_of") or FIXED_AS_OF)
        return _ok(_json_payload(assemble_rate_driver(as_of)))
    except Exception as exc:  # noqa: BLE001
        LOG.warning("%s failed: %s", ROUTE_PATH, exc)
        return ApiResponse(ok=False, error=f"{ROUTE_PATH} failed.")
