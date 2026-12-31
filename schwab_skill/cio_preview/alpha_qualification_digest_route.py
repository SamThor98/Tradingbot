"""Fixed named GET for the sealed qualification digest.

Operator peer is supplied by the host from the loopback client, never from
caller audience, query, or body. Query and non-peer reject before any I/O.
"""

from __future__ import annotations

from typing import Any

from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from qualification_digest_static import closed_payload, qualification_digest_get

ROUTE_PATH = "/api/research-desk/alpha-qualification-digest"
JSON_MIME = "application/json; charset=utf-8"


def research_alpha_qualification_digest(
    request: Request,
    *,
    operator_authorized: bool,
) -> Response:
    query_items = list(request.query_params.multi_items())
    if query_items:
        return JSONResponse(
            closed_payload(status="rejected", reason="query_rejected"),
            status_code=400,
            media_type=JSON_MIME,
        )
    if operator_authorized is not True:
        return JSONResponse(
            closed_payload(status="rejected", reason="operator_peer_required"),
            status_code=403,
            media_type=JSON_MIME,
        )
    status, body = qualification_digest_get(audience="operator")
    if status == 200 and isinstance(body, (bytes, bytearray)):
        return Response(content=bytes(body), media_type=JSON_MIME, status_code=200)
    payload: dict[str, Any]
    if isinstance(body, dict):
        payload = body
    else:
        payload = closed_payload(status="unavailable", reason="digest_unavailable")
        status = 404
    return JSONResponse(payload, status_code=int(status), media_type=JSON_MIME)
