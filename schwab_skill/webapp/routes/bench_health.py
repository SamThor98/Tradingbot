"""Read-only Ready Bench health API. Display only; no orders."""

from __future__ import annotations

import copy
import logging
import threading
import time
from typing import Any

from fastapi import APIRouter, Depends, Query

from core.bench_health import compute_bench_health, filter_bench_health

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["bench-health"], dependencies=[Depends(_require_api_key_if_set)])

# Home, Ideas, Ticker and System all ask for bench health on load. Building it scores every
# bench name, so share one result for a short window and let concurrent callers wait on it.
_CACHE_TTL_SEC = 180.0
_cache_lock = threading.Lock()
_compute_lock = threading.Lock()
_cache: dict[str, Any] = {"at": 0.0, "payload": None}


def _cached_bench_health() -> dict[str, Any]:
    with _cache_lock:
        if _cache["payload"] is not None and (time.monotonic() - _cache["at"]) < _CACHE_TTL_SEC:
            return copy.deepcopy(_cache["payload"])
    with _compute_lock:
        with _cache_lock:
            if _cache["payload"] is not None and (time.monotonic() - _cache["at"]) < _CACHE_TTL_SEC:
                return copy.deepcopy(_cache["payload"])
        payload = compute_bench_health(persist_history=True)
        with _cache_lock:
            _cache["payload"] = payload
            _cache["at"] = time.monotonic()
        return copy.deepcopy(payload)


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
        payload = _cached_bench_health()
        filtered = filter_bench_health(payload, ticker=ticker, flipped_only=flipped_only)
        filtered["read_only"] = True
        filtered["display_only"] = True
        filtered["places_order"] = False
        return _ok(filtered)
    except Exception as exc:
        return _err("bench_health", exc)
