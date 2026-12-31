"""Operator GET handler for the isolated earnings calendar.

GET only. Unexpected query parameters fail closed. Does not capture or score.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import Request
from webapp.schemas import ApiResponse

from earnings_calendar import closed_payload, load_earnings_calendar

LOG = logging.getLogger(__name__)

ROUTE_PATH = "/api/research-desk/earnings-calendar"


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _json_payload(payload: Any) -> Any:
    return json.loads(json.dumps(payload, default=str))


def _query_present(request: Request) -> bool:
    query = request.scope.get("query_string") or b""
    if query:
        return True
    return bool(list(request.query_params.keys()))


def research_earnings_calendar(request: Request) -> ApiResponse:
    try:
        if _query_present(request):
            return _ok(
                _json_payload(
                    closed_payload(reason="unexpected_query_parameter", status="invalid")
                )
            )
        return _ok(_json_payload(load_earnings_calendar()))
    except Exception as exc:  # noqa: BLE001
        LOG.warning("research_earnings_calendar failed: %s", exc)
        return ApiResponse(ok=False, error="research_earnings_calendar failed.")
