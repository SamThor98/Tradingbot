"""Read-only Ready-Bench desk. Display only; no orders."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query

from core.ready_bench import build_ready_bench, parse_as_of

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["ready-bench"], dependencies=[Depends(_require_api_key_if_set)])


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/api/ready-bench", response_model=ApiResponse)
def get_ready_bench(as_of: str | None = Query(default=None)) -> ApiResponse:
    try:
        if as_of is not None and str(as_of).strip():
            parse_as_of(as_of)
        return _ok(build_ready_bench(as_of=as_of))
    except ValueError as exc:
        LOG.warning("ready_bench rejected as_of: %s", exc)
        return ApiResponse(ok=False, error="as_of must be YYYY-MM-DD")
    except Exception as exc:
        return _err("ready_bench", exc)
