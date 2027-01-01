"""Read-only Ready Bench health API. Display only; no orders."""

from __future__ import annotations

import copy
import logging
import os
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
_cache: dict[str, Any] = {"at": 0.0, "payload": None, "key": None}

_KEY_ENVS = ("READY_BENCH_CONFIG_PATH", "CATALYST_TIERS_CONFIG_PATH")


def _cache_key() -> tuple[Any, ...]:
    """Config path plus mtime, so an edited bench, history or pillar-label file is not served stale."""
    key: list[Any] = []
    for name in _KEY_ENVS:
        path = os.environ.get(name, "")
        mtime = None
        if path:
            try:
                mtime = os.stat(path).st_mtime_ns
            except OSError:
                mtime = None
        key.extend((path, mtime))
    return tuple(key)


def _fresh(key: tuple[Any, ...]) -> bool:
    return (
        _cache["payload"] is not None
        and _cache["key"] == key
        and (time.monotonic() - _cache["at"]) < _CACHE_TTL_SEC
    )


_refresh_lock = threading.Lock()
_refreshing = False


def _refresh_bench_health_later() -> None:
    """Recompute bench health off the request path and replace the cached payload."""
    global _refreshing
    try:
        with _compute_lock:
            key = _cache_key()
            payload = compute_bench_health(persist_history=True)
            # Drop the result if the bench config changed while it was computing.
            if _cache_key() != key:
                return
            with _cache_lock:
                _cache["payload"] = payload
                _cache["at"] = time.monotonic()
                _cache["key"] = key
    except Exception as exc:
        LOG.warning("bench_health background refresh failed: %s", exc)
    finally:
        with _refresh_lock:
            _refreshing = False


def warm_bench_health() -> None:
    """Fill the bench-health cache in the background so the first Home load is not the cold compute."""
    # Tests expect synchronous, isolated requests.
    if os.getenv("PYTEST_CURRENT_TEST"):
        return
    threading.Thread(target=_refresh_bench_health_later, name="bench-health-warm", daemon=True).start()


def _cached_bench_health() -> dict[str, Any]:
    global _refreshing
    key = _cache_key()
    with _cache_lock:
        if _fresh(key):
            return copy.deepcopy(_cache["payload"])
        stale = _cache["payload"] if _cache["payload"] is not None and _cache["key"] == key else None
    if stale is not None and not os.getenv("PYTEST_CURRENT_TEST"):
        with _refresh_lock:
            start = not _refreshing
            if start:
                _refreshing = True
        if start:
            threading.Thread(target=_refresh_bench_health_later, name="bench-health-refresh", daemon=True).start()
        return copy.deepcopy(stale)
    with _compute_lock:
        key = _cache_key()
        with _cache_lock:
            if _fresh(key):
                return copy.deepcopy(_cache["payload"])
        payload = compute_bench_health(persist_history=True)
        with _cache_lock:
            _cache["payload"] = payload
            _cache["at"] = time.monotonic()
            _cache["key"] = key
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
