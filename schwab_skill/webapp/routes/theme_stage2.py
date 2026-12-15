"""Read-only theme and sector Stage 2 panel. No writes, no orders, no scan changes."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends

from core.horizon_strategies import STAGE_A_DEFAULT_HISTORY_DAYS
from core.theme_stage2 import build_theme_stage2_view

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["theme-stage2"], dependencies=[Depends(_require_api_key_if_set)])

SKILL_DIR = Path(__file__).resolve().parent.parent.parent


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/api/theme-stage2", response_model=ApiResponse)
def get_theme_stage2() -> ApiResponse:
    try:
        from market_data import get_daily_history
        from schwab_auth import DualSchwabAuth

        auth = DualSchwabAuth(skill_dir=SKILL_DIR)

        def history_for(symbol: str):
            return get_daily_history(
                symbol,
                days=STAGE_A_DEFAULT_HISTORY_DAYS,
                auth=auth,
                skill_dir=SKILL_DIR,
            )

        return _ok(build_theme_stage2_view(history_for, skill_dir=SKILL_DIR))
    except Exception as exc:
        return _err("theme_stage2", exc)
