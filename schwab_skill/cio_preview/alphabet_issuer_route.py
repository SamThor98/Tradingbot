"""Read-only Alphabet issuer candidate GET handlers. Query rejected before disk."""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import Request
from webapp.schemas import ApiResponse

from alphabet_issuer_static import CUTOFF, build_alphabet_issuer, closed_payload

LOG = logging.getLogger(__name__)
OPERATING_PATH = "/api/research-desk/alphabet-issuer-operating-history"
FINANCING_PATH = "/api/research-desk/alphabet-issuer-financing"
ALLOWED_QUERY_KEYS = frozenset({"ticker", "as_of"})


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _json_payload(payload: Any) -> Any:
    return json.loads(json.dumps(payload, default=str))


def unexpected_query(request: Request) -> bool:
    params = request.query_params
    keys = list(params.keys())
    unique = set(keys)
    if "ticker" not in unique:
        return True
    if not unique.issubset(ALLOWED_QUERY_KEYS):
        return True
    if len(keys) != len(unique):
        return True
    for key in unique:
        if len(params.getlist(key)) != 1:
            return True
    return False


def _handle(request: Request, route_path: str) -> ApiResponse:
    try:
        if unexpected_query(request):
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
        as_of = str(request.query_params.get("as_of") or CUTOFF)
        return _ok(_json_payload(build_alphabet_issuer(ticker, as_of)))
    except Exception as exc:  # noqa: BLE001
        LOG.warning("%s failed: %s", route_path, type(exc).__name__)
        return _ok(
            _json_payload(
                closed_payload(
                    ticker=None,
                    as_of=None,
                    status="unavailable",
                    reason="unavailable",
                )
            )
        )


def research_alphabet_issuer_operating_history(request: Request) -> ApiResponse:
    return _handle(request, OPERATING_PATH)


def research_alphabet_issuer_financing(request: Request) -> ApiResponse:
    return _handle(request, FINANCING_PATH)
