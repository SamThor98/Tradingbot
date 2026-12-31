"""Read-only SEC research data APIs. Cache-first, fail-closed, no orders."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query

from core.secdata.service import (
    cluster_buys_payload,
    fundamentals_payload,
    insiders_payload,
    institutions_payload,
    profile_payload,
)

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)
router = APIRouter(tags=["secdata"], dependencies=[Depends(_require_api_key_if_set)])


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(message: str) -> ApiResponse:
    return ApiResponse(ok=False, error=message)


def _value_error(exc: ValueError) -> ApiResponse:
    if "as_of" in str(exc):
        return _err("secdata: invalid as_of")
    return _err("secdata: invalid ticker")


@router.get("/api/data/profile/{symbol}", response_model=ApiResponse)
def get_profile(symbol: str, as_of: str | None = Query(default=None)) -> ApiResponse:
    try:
        return _ok(profile_payload(symbol, as_of=as_of, allow_fetch=False))
    except ValueError as exc:
        return _value_error(exc)
    except Exception as exc:
        LOG.warning("secdata profile failed: %s", exc)
        return _err("secdata: profile failed")


@router.get("/api/data/insiders/cluster-buys", response_model=ApiResponse)
def get_cluster_buys(as_of: str | None = Query(default=None)) -> ApiResponse:
    try:
        return _ok(cluster_buys_payload(as_of=as_of))
    except ValueError as exc:
        return _value_error(exc)
    except Exception as exc:
        LOG.warning("secdata cluster-buys failed: %s", exc)
        return _err("secdata: cluster-buys failed")


@router.get("/api/data/insiders/{symbol}", response_model=ApiResponse)
def get_insiders(symbol: str, as_of: str | None = Query(default=None)) -> ApiResponse:
    try:
        return _ok(insiders_payload(symbol, as_of=as_of, allow_fetch=False))
    except ValueError as exc:
        return _value_error(exc)
    except Exception as exc:
        LOG.warning("secdata insiders failed: %s", exc)
        return _err("secdata: insiders failed")


@router.get("/api/data/institutions/{symbol}", response_model=ApiResponse)
def get_institutions(symbol: str, as_of: str | None = Query(default=None)) -> ApiResponse:
    try:
        return _ok(institutions_payload(symbol, as_of=as_of, allow_fetch=False))
    except ValueError as exc:
        return _value_error(exc)
    except Exception as exc:
        LOG.warning("secdata institutions failed: %s", exc)
        return _err("secdata: institutions failed")


@router.get("/api/data/fundamentals/{symbol}", response_model=ApiResponse)
def get_fundamentals(symbol: str, as_of: str | None = Query(default=None)) -> ApiResponse:
    try:
        return _ok(fundamentals_payload(symbol, as_of=as_of, allow_fetch=False))
    except ValueError as exc:
        return _value_error(exc)
    except Exception as exc:
        LOG.warning("secdata fundamentals failed: %s", exc)
        return _err("secdata: fundamentals failed")
