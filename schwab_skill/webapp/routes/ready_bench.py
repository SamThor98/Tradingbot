"""Read-only Ready-Bench desk. Display only; no orders."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query

from core.ready_bench import build_ready_bench, parse_as_of

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["ready-bench"], dependencies=[Depends(_require_api_key_if_set)])


def _screener_candidates() -> list[dict[str, Any]]:
    """Read-only four-pillar bench feed. Never writes ready_bench.json."""
    try:
        from core.four_pillar_screener import load_latest_four_pillar_snapshot

        snapshot = load_latest_four_pillar_snapshot()
        feed = snapshot.get("bench_feed") or []
        return [row for row in feed if isinstance(row, dict)]
    except Exception as exc:
        LOG.warning("Ready Bench screener candidates unavailable: %s", exc)
        return []


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/api/ready-bench", response_model=ApiResponse)
def get_ready_bench(as_of: str | None = Query(default=None)) -> ApiResponse:
    try:
        if as_of is not None and str(as_of).strip():
            parse_as_of(as_of)
        payload = build_ready_bench(as_of=as_of)
        payload["screener_candidates"] = _screener_candidates()
        payload["screener_candidates_read_only"] = True
        payload["places_order"] = False
        return _ok(payload)
    except ValueError as exc:
        LOG.warning("ready_bench rejected as_of: %s", exc)
        return ApiResponse(ok=False, error="as_of must be YYYY-MM-DD")
    except Exception as exc:
        return _err("ready_bench", exc)
