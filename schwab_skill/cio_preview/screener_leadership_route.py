"""Read-only cached-screener leadership GET. Tenant and extra query fail closed."""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import Request
from webapp.schemas import ApiResponse

from screener_leadership import FIXED_AS_OF, load_leadership_snapshot

LOG = logging.getLogger(__name__)
ROUTE_PATH = "/api/research-desk/cached-screener-leadership"
ALLOWED_QUERY_KEYS = frozenset({"as_of"})


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _json_payload(payload: Any) -> Any:
    return json.loads(json.dumps(payload, default=str))


def unexpected_query(request: Request) -> bool:
    params = request.query_params
    keys = list(params.keys())
    unique = set(keys)
    if unique != ALLOWED_QUERY_KEYS:
        return True
    if len(keys) != len(unique):
        return True
    return any(len(params.getlist(key)) != 1 for key in unique)


def research_cached_screener_leadership(request: Request) -> ApiResponse:
    try:
        if unexpected_query(request):
            return _ok(
                _json_payload(
                    load_leadership_snapshot(audience="operator", as_of=None)
                    | {"status": "invalid", "reason": "unexpected_query_parameter", "as_of": None}
                )
            )
        as_of = str(request.query_params.get("as_of") or "")
        payload = load_leadership_snapshot(audience="operator", as_of=as_of)
        if payload.get("as_of") not in {FIXED_AS_OF, None}:
            payload = load_leadership_snapshot(audience="operator", as_of=None)
            payload["reason"] = "response_identity_mismatch"
        return _ok(_json_payload(payload))
    except Exception as exc:  # noqa: BLE001
        LOG.warning("%s failed: %s", ROUTE_PATH, type(exc).__name__)
        return _ok(
            _json_payload(
                load_leadership_snapshot(audience="tenant", as_of=FIXED_AS_OF)
                | {"reason": "unavailable"}
            )
        )
