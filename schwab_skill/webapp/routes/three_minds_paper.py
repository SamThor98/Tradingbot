"""Read-only forward paper record for the locked three-minds book. No orders."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends

from research.three_minds_paper import read_snapshot, snapshot_path

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)
router = APIRouter(tags=["three-minds-paper"], dependencies=[Depends(_require_api_key_if_set)])
SKILL_DIR = Path(__file__).resolve().parent.parent.parent


@router.get("/api/three-minds-paper", response_model=ApiResponse)
def three_minds_paper() -> ApiResponse:
    try:
        return ApiResponse(ok=True, data=read_snapshot(snapshot_path(SKILL_DIR)))
    except Exception as exc:
        LOG.warning("three-minds paper snapshot failed: %s", exc)
        return ApiResponse(ok=False, error="three-minds paper snapshot failed.")
