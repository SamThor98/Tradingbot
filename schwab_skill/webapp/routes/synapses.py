"""Read-only cross-stream synapse API. Research display only; no orders."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query

from research.synapse_engine import HONESTY_NOTICE, normalize_symbol, parse_as_of, scan_symbol, scan_universe

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/platform/synapses",
    tags=["platform-synapses"],
    dependencies=[Depends(_require_api_key_if_set)],
)


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(message: str) -> ApiResponse:
    return ApiResponse(ok=False, error=message)


@router.get("", response_model=ApiResponse)
@router.get("/", response_model=ApiResponse)
def list_synapses(
    kind: str | None = Query(default=None, max_length=16),
    limit: int = Query(default=50, ge=1, le=200),
    as_of: str | None = Query(default=None, max_length=32),
) -> ApiResponse:
    """Universe scan across cached/bench tickers."""
    try:
        if as_of is not None and parse_as_of(as_of) is None:
            return _err("invalid_as_of")
        payload = scan_universe(as_of=as_of, kind=kind, limit=limit)
        if not payload.get("ok"):
            return _err(str(payload.get("error") or "synapse_scan_failed"))
        payload["honesty_notice"] = HONESTY_NOTICE
        return _ok(payload)
    except Exception as exc:
        LOG.warning("list_synapses failed: %s", exc)
        return _err("synapses failed.")


@router.get("/{symbol}", response_model=ApiResponse)
def get_symbol_synapses(
    symbol: str,
    as_of: str | None = Query(default=None, max_length=32),
) -> ApiResponse:
    """Per-ticker synapse breakdown."""
    try:
        ticker = normalize_symbol(symbol)
        if ticker is None:
            return _err("invalid_symbol")
        if as_of is not None and parse_as_of(as_of) is None:
            return _err("invalid_as_of")
        payload = scan_symbol(ticker, as_of=as_of)
        if not payload.get("ok"):
            return _err(str(payload.get("error") or "synapse_scan_failed"))
        payload["honesty_notice"] = HONESTY_NOTICE
        return _ok(payload)
    except Exception as exc:
        LOG.warning("get_symbol_synapses failed: %s", exc)
        return _err("synapses failed.")
