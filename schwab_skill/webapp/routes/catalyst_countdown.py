"""Read-only dated catalyst countdown API. Research only; no orders."""

from __future__ import annotations

import logging
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query

from core.dated_catalysts import build_countdown

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)
router = APIRouter(tags=["catalyst-countdown"], dependencies=[Depends(_require_api_key_if_set)])


@router.get("/api/catalyst-countdown", response_model=ApiResponse)
def get_catalyst_countdown(
    ticker: str | None = Query(default=None),
    as_of: str | None = Query(default=None),
    include_past: bool = Query(default=False),
) -> ApiResponse:
    try:
        day: date | None = None
        if as_of is not None and str(as_of).strip():
            day = date.fromisoformat(str(as_of).strip()[:10])
        payload: dict[str, Any] = build_countdown(as_of=day, ticker=ticker, include_past=include_past)
        return ApiResponse(ok=True, data=payload)
    except ValueError:
        return ApiResponse(ok=False, error="as_of must be an ISO date (YYYY-MM-DD).")
    except Exception as exc:  # pragma: no cover - defensive
        LOG.warning("catalyst_countdown failed: %s", exc)
        return ApiResponse(ok=False, error="catalyst_countdown failed.")
