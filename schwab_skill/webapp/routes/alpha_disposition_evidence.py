"""Operator-only alpha disposition evidence. Read-only and research-only.

There is no tenant route: the evidence is the operator's own local study record.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from core.alpha_disposition_evidence import closed_payload, load_alpha_disposition_evidence, parse_as_of

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["research-desk"], dependencies=[Depends(_require_api_key_if_set)])


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception | str) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/api/research-desk/alpha-disposition-evidence", response_model=ApiResponse)
def research_alpha_disposition_evidence(
    request: Request,
    as_of: str | None = Query(default=None, max_length=32),
) -> ApiResponse:
    """Disposition and evidence per alpha candidate.

    ``as_of`` is an optional cutoff. Evidence newer than the cutoff is withheld.
    """
    try:
        keys = [key for key, _value in request.query_params.multi_items()]
        if keys not in ([], ["as_of"]):
            return _ok(closed_payload("unexpected_query_parameter", status="invalid"))
        cutoff: date | None = None
        if as_of is not None:
            cutoff = parse_as_of(as_of)
            if cutoff is None:
                return _ok(closed_payload("invalid_as_of", status="invalid"))
        return _ok(load_alpha_disposition_evidence(cutoff))
    except Exception as exc:
        return _err("research_alpha_disposition_evidence", exc)
