"""Read-only platform data-stream completeness and freshness API."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends

from webapp.platform_data_health_service import inspect_platform_data_health

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/platform/data-health",
    tags=["platform-data-health"],
    dependencies=[Depends(_require_api_key_if_set)],
)


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("", response_model=ApiResponse)
@router.get("/", response_model=ApiResponse)
def platform_data_health() -> ApiResponse:
    try:
        return _ok(inspect_platform_data_health())
    except Exception as exc:
        return _err("platform_data_health", exc)
