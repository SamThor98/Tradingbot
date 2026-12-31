"""Read-only forward catalyst calendar API. Research only; no orders."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query

from core.catalyst_calendar import (
    DEFAULT_DAYS_AHEAD,
    apply_pillar4_calendar_fields,
    close_blackout_active,
    filter_calendar_events,
    load_calendar_snapshot,
    refresh_calendar_snapshot,
)

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)
router = APIRouter(tags=["catalyst-calendar"], dependencies=[Depends(_require_api_key_if_set)])

BLACKOUT_NOTE = (
    "Close blackout (3:00-4:45 PM CT): returning the cached catalyst calendar instead of a heavy public-source refresh."
)


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


def _snapshot_for_request(*, refresh: bool) -> dict[str, Any]:
    cached = load_calendar_snapshot()
    has_cache = bool(cached.get("cache_hit"))
    if refresh and close_blackout_active():
        cached["cache_hit"] = has_cache
        cached["blackout_note"] = BLACKOUT_NOTE
        cached["note"] = BLACKOUT_NOTE
        return cached
    if refresh or not has_cache:
        fresh = refresh_calendar_snapshot()
        fresh["cache_hit"] = False
        return fresh
    cached["cache_hit"] = True
    return cached


@router.get("/api/catalyst-calendar", response_model=ApiResponse)
def get_catalyst_calendar(
    ticker: str | None = Query(default=None),
    tier: int | None = Query(default=None),
    days_ahead: int = Query(default=DEFAULT_DAYS_AHEAD, ge=0, le=366),
    universe: str | None = Query(default=None),
    refresh: bool = Query(default=False),
) -> ApiResponse:
    try:
        snapshot = apply_pillar4_calendar_fields(_snapshot_for_request(refresh=refresh))
        filtered = filter_calendar_events(
            snapshot,
            ticker=ticker,
            tier=tier,
            days_ahead=days_ahead,
            universe=universe,
        )
        payload = {
            "events": filtered.get("events") or [],
            "counts": filtered.get("counts") or {},
            "sources": snapshot.get("sources") or [],
            "dropped_low_tier_count": int(snapshot.get("dropped_low_tier_count") or 0),
            "as_of": snapshot.get("as_of"),
            "cache_hit": bool(snapshot.get("cache_hit")),
            "note": snapshot.get("note") or "",
            "blackout_note": snapshot.get("blackout_note") or "",
            "read_only": True,
            "pillar_4_label": filtered.get("pillar_4_label") or snapshot.get("pillar_4_label") or "",
            "pillar_labels": filtered.get("pillar_labels") or snapshot.get("pillar_labels") or {},
        }
        return _ok(payload)
    except Exception as exc:
        return _err("catalyst_calendar", exc)
