"""Read-only IWM gate tile. Display only; no orders, no scan changes."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query

from core.iwm_gate import DEFAULT_HISTORY_DAYS, MAX_HISTORY_DAYS, MIN_HISTORY_DAYS, build_iwm_gate

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["iwm-gate"], dependencies=[Depends(_require_api_key_if_set)])


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/api/iwm-gate", response_model=ApiResponse)
def get_iwm_gate(
    history_days: int = Query(default=DEFAULT_HISTORY_DAYS, ge=MIN_HISTORY_DAYS, le=MAX_HISTORY_DAYS),
) -> ApiResponse:
    try:
        return _ok(build_iwm_gate(history_days=history_days))
    except Exception as exc:
        return _err("iwm_gate", exc)
