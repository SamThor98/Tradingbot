"""Read-only Stage 2 v4 forward paper scorecard. Paper and display only."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends

from core.stage2_forward_scorecard import load_scorecard

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["stage2-forward-scorecard"], dependencies=[Depends(_require_api_key_if_set)])


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/api/stage2-forward-scorecard", response_model=ApiResponse)
def get_stage2_forward_scorecard() -> ApiResponse:
    try:
        return _ok(load_scorecard())
    except Exception as exc:
        return _err("stage2_forward_scorecard", exc)
