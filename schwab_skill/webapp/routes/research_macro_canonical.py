"""Macro release tables and the macro brief for the Research Desk.

Both GETs read the saved snapshot and never fetch. The tenant router returns
the same closed envelope for every request without touching the disk.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from core.research_macro_canonical import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    build_macro_brief,
    build_macro_canonical,
)

from ..models import User
from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse
from ..security import get_current_user

LOG = logging.getLogger(__name__)

CANONICAL_PATH = "/api/research-desk/macro-canonical"
BRIEF_PATH = "/api/research-desk/macro-brief"
ABS_PATH_MARKERS = ("D:\\", "D:/", "C:\\", "C:/", "/Users/", "/home/", "/tmp/", "/var/")

operator_router = APIRouter(tags=["research-desk"], dependencies=[Depends(_require_api_key_if_set)])
tenant_router = APIRouter(tags=["research-desk"])


def _respond(
    name: str, build: Callable[..., dict[str, Any]], request: Request, as_of: str, audience: str
) -> ApiResponse:
    try:
        # A misspelled or repeated parameter is rejected, not ignored.
        exact_query = list(request.query_params.multi_items()) == [("as_of", as_of)]
        payload = build(as_of if exact_query else None, audience=audience)
        if not exact_query and audience == AUDIENCE_OPERATOR:
            payload["reason"] = "unexpected_query_parameter"
        text = json.dumps(payload)
        if any(json.dumps(marker)[1:-1] in text for marker in ABS_PATH_MARKERS):
            raise ValueError("response contained a local path")
        return ApiResponse(ok=True, data=payload)
    except Exception as exc:
        LOG.warning("%s failed: %s", name, exc)
        return ApiResponse(ok=False, error=f"{name} failed.")


@operator_router.get(CANONICAL_PATH, response_model=ApiResponse)
def research_macro_canonical(request: Request, as_of: str = Query(..., max_length=32)) -> ApiResponse:
    return _respond("research_macro_canonical", build_macro_canonical, request, as_of, AUDIENCE_OPERATOR)


@operator_router.get(BRIEF_PATH, response_model=ApiResponse)
def research_macro_brief(request: Request, as_of: str = Query(..., max_length=32)) -> ApiResponse:
    return _respond("research_macro_brief", build_macro_brief, request, as_of, AUDIENCE_OPERATOR)


@tenant_router.get(CANONICAL_PATH, response_model=ApiResponse)
def tenant_research_macro_canonical(
    request: Request, as_of: str = Query(..., max_length=32), user: User = Depends(get_current_user)
) -> ApiResponse:
    _ = user
    return _respond("research_macro_canonical", build_macro_canonical, request, as_of, AUDIENCE_TENANT)


@tenant_router.get(BRIEF_PATH, response_model=ApiResponse)
def tenant_research_macro_brief(
    request: Request, as_of: str = Query(..., max_length=32), user: User = Depends(get_current_user)
) -> ApiResponse:
    _ = user
    return _respond("research_macro_brief", build_macro_brief, request, as_of, AUDIENCE_TENANT)
