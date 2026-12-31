"""Read-only platform data-stream refresh status. Research only; no orders."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends

from platform_refresh import build_status
from webapp.route_helpers import require_api_key_if_set
from webapp.schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/platform/refresh",
    tags=["platform-refresh"],
    dependencies=[Depends(require_api_key_if_set)],
)


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/status", response_model=ApiResponse)
def platform_refresh_status() -> ApiResponse:
    try:
        return _ok(build_status())
    except Exception as exc:
        return _err("platform_refresh_status", exc)
