"""Read-only four-pillar candidate screener API. Display only; no orders, no Discord."""

from __future__ import annotations

import logging
import threading
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from core.capital_flow_scanner import in_close_blackout
from core.four_pillar_screener import (
    discord_hook_enabled,
    filter_four_pillar_snapshot,
    load_latest_four_pillar_snapshot,
    run_four_pillar_screen,
)
from core.four_pillars_config import pillar_label_payload

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["four-pillar-screener"], dependencies=[Depends(_require_api_key_if_set)])
_RUN_LOCK = threading.Lock()


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/api/four-pillar-screener", response_model=ApiResponse)
def get_four_pillar_screener(
    min_pillars: int | None = Query(default=None, ge=0, le=4),
    tier: int | None = Query(default=None, ge=1, le=4),
    bench_only: bool = Query(default=False),
    hide_instant_pass: bool = Query(default=False),
) -> ApiResponse:
    try:
        snapshot = load_latest_four_pillar_snapshot()
        filtered = filter_four_pillar_snapshot(
            snapshot,
            min_pillars=min_pillars,
            tier=tier,
            bench_only=bench_only,
            hide_instant_pass=hide_instant_pass,
        )
        filtered["read_only"] = True
        filtered["discord_hook_enabled"] = bool(discord_hook_enabled())
        filtered["places_order"] = False
        filtered.update(pillar_label_payload())
        return _ok(filtered)
    except Exception as exc:
        return _err("four_pillar_screener", exc)


@router.post("/api/four-pillar-screener/run", response_model=ApiResponse)
def run_four_pillar_screener() -> ApiResponse:
    if in_close_blackout():
        raise HTTPException(status_code=409, detail="close_blackout")
    if not _RUN_LOCK.acquire(blocking=False):
        snapshot = load_latest_four_pillar_snapshot()
        snapshot["status"] = "running"
        snapshot["reason"] = "screen_already_running"
        snapshot["discord_hook_enabled"] = bool(discord_hook_enabled())
        snapshot.update(pillar_label_payload())
        return _ok(snapshot)
    try:
        snapshot = run_four_pillar_screen(persist=True, refuse_blackout=True)
        if snapshot.get("reason") == "close_blackout":
            raise HTTPException(status_code=409, detail="close_blackout")
        snapshot["read_only"] = True
        snapshot["discord_hook_enabled"] = bool(discord_hook_enabled())
        snapshot["places_order"] = False
        snapshot["discord_send"] = {"sent": False, "enabled": False, "reason": "route_never_sends"}
        snapshot.update(pillar_label_payload())
        return _ok(snapshot)
    except HTTPException:
        raise
    except Exception as exc:
        return _err("four_pillar_screener_run", exc)
    finally:
        _RUN_LOCK.release()
