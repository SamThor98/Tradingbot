"""Read-only Ready Bench health API. Display only; no orders."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query

from core.bench_health import compute_bench_health, filter_bench_health

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["bench-health"], dependencies=[Depends(_require_api_key_if_set)])


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/api/bench-health", response_model=ApiResponse)
def get_bench_health(
    ticker: str | None = Query(default=None),
    flipped_only: bool = Query(default=False),
) -> ApiResponse:
    try:
        payload = compute_bench_health(persist_history=True)
        filtered = filter_bench_health(payload, ticker=ticker, flipped_only=flipped_only)
        filtered["read_only"] = True
        filtered["display_only"] = True
        filtered["places_order"] = False
        return _ok(filtered)
    except Exception as exc:
        return _err("bench_health", exc)
