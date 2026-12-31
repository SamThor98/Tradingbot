"""Read-only Ready-Bench desk. Display only; no orders."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query

from core.four_pillar_screener import load_latest_four_pillar_snapshot
from core.four_pillars_config import pillar_label_payload
from core.ready_bench import build_ready_bench, parse_as_of

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["ready-bench"], dependencies=[Depends(_require_api_key_if_set)])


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
        snapshot = load_latest_four_pillar_snapshot()
        payload["four_pillar_candidates"] = list(snapshot.get("bench_feed") or [])
        payload["four_pillar_status"] = snapshot.get("status")
        payload["four_pillar_as_of"] = snapshot.get("as_of")
        payload.update(pillar_label_payload())
        payload["places_order"] = False
        return _ok(payload)
    except ValueError as exc:
        LOG.warning("ready_bench rejected as_of: %s", exc)
        return ApiResponse(ok=False, error="as_of must be YYYY-MM-DD")
    except Exception as exc:
        return _err("ready_bench", exc)
