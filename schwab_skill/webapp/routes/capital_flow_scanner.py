"""Read-only capital-flow universe scanner API. Local bars only; no orders."""

from __future__ import annotations

import logging
import threading
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from core.capital_flow_scanner import (
    enrich_rows_with_market_context,
    filter_snapshot,
    in_close_blackout,
    load_latest_snapshot,
    next_nightly_ct,
    parse_iso_as_of,
    run_scan,
)

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["capital-flow-scanner"], dependencies=[Depends(_require_api_key_if_set)])
_RUN_LOCK = threading.Lock()


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


class RunBody(BaseModel):
    as_of: str | None = None
    workers: int | None = Field(default=None, ge=1, le=64)
    top: int | None = Field(default=None, ge=1, le=500)
    limit: int | None = Field(default=None, ge=1, le=500)


@router.get("/api/capital-flow-scanner", response_model=ApiResponse)
def get_capital_flow_scanner(
    limit: int | None = Query(default=50, ge=1, le=500),
    min_score: float | None = Query(default=None, ge=0, le=100),
    ticker: str | None = Query(default=None, max_length=10),
) -> ApiResponse:
    try:
        snapshot = load_latest_snapshot()  # TTL/mtime memo avoids re-parsing JSON on dashboard reloads
        filtered = filter_snapshot(snapshot, limit=limit, min_score=min_score, ticker=ticker)
        if isinstance(filtered.get("rows"), list):
            filtered["rows"] = enrich_rows_with_market_context(filtered["rows"])
        filtered["next_nightly_ct"] = next_nightly_ct()
        filtered["read_only"] = True
        return _ok(filtered)
    except Exception as exc:
        return _err("capital_flow_scanner", exc)


@router.post("/api/capital-flow-scanner/run", response_model=ApiResponse)
def run_capital_flow_scanner(body: RunBody | None = None) -> ApiResponse:
    payload = body or RunBody()
    if payload.as_of not in (None, "") and parse_iso_as_of(payload.as_of) is None:
        return ApiResponse(ok=False, error="invalid_as_of")
    if in_close_blackout():
        return ApiResponse(ok=False, error="close_blackout")
    if not _RUN_LOCK.acquire(blocking=False):
        snapshot = load_latest_snapshot()
        snapshot["status"] = "running"
        snapshot["reason"] = "scan_already_running"
        return _ok(snapshot)
    try:
        snapshot = run_scan(
            as_of=payload.as_of,
            workers=payload.workers if payload.workers is not None else 1,
            top=payload.top,
            persist=True,
        )
        limit = payload.limit if payload.limit is not None else (payload.top or 50)
        filtered = filter_snapshot(snapshot, limit=limit)
        filtered["next_nightly_ct"] = next_nightly_ct()
        filtered["read_only"] = True
        return _ok(filtered)
    except Exception as exc:
        return _err("capital_flow_scanner_run", exc)
    finally:
        _RUN_LOCK.release()
