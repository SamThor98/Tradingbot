"""Read-only BLS CPI GET handler. Query rejected before disk."""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import Request
from webapp.schemas import ApiResponse

from inflation_cpi import CUTOFF, assemble_inflation_cpi, closed_payload

LOG = logging.getLogger(__name__)
ROUTE_PATH = "/api/research-desk/inflation-cpi"
ALLOWED_QUERY_KEYS = frozenset({"as_of"})


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _json_payload(payload: Any) -> Any:
    return json.loads(json.dumps(payload, default=str))


def unexpected_query(request: Request) -> bool:
    params = request.query_params
    keys = list(params.keys())
    unique = set(keys)
    if not unique.issubset(ALLOWED_QUERY_KEYS):
        return True
    if len(keys) != len(unique):
        return True
    for key in unique:
        if len(params.getlist(key)) != 1:
            return True
    return False


def research_inflation_cpi(request: Request) -> ApiResponse:
    try:
        if unexpected_query(request):
            return _ok(
                _json_payload(
                    closed_payload(
                        status="invalid",
                        reason="unexpected_query_parameter",
                        as_of=None,
                    )
                )
            )
        as_of = str(request.query_params.get("as_of") or CUTOFF)
        return _ok(_json_payload(assemble_inflation_cpi(as_of)))
    except Exception as exc:  # noqa: BLE001
        LOG.warning("%s failed: %s", ROUTE_PATH, type(exc).__name__)
        return _ok(
            _json_payload(
                closed_payload(status="unavailable", reason="unavailable", as_of=None)
            )
        )
