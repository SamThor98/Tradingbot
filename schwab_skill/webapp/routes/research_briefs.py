"""Read-only one-page research briefs. Display only; no orders."""

from __future__ import annotations

import logging
import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from core.research_briefs import (
    build_research_brief,
    build_research_brief_list,
    normalize_ticker,
    parse_sam_confidence,
)

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
router = APIRouter(tags=["research-briefs"], dependencies=[Depends(_require_api_key_if_set)])


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/api/research-briefs", response_model=ApiResponse)
def list_research_briefs() -> ApiResponse:
    try:
        return _ok(build_research_brief_list())
    except Exception as exc:
        return _err("research_briefs_list", exc)


@router.get("/api/research-briefs/{ticker}", response_model=ApiResponse)
def get_research_brief(
    ticker: str = Path(..., min_length=1, max_length=10),
    sam_confidence: str | None = Query(default=None, max_length=16),
) -> ApiResponse:
    symbol = normalize_ticker(ticker)
    if symbol is None or not TICKER_RE.fullmatch(ticker.strip().upper()):
        raise HTTPException(status_code=400, detail="invalid_ticker")
    if ticker.strip() != symbol:
        raise HTTPException(status_code=400, detail="invalid_ticker")
    try:
        parse_sam_confidence(sam_confidence)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="invalid_sam_confidence") from exc
    try:
        return _ok(build_research_brief(symbol, sam_confidence=sam_confidence))
    except ValueError as exc:
        if str(exc) == "invalid_ticker":
            raise HTTPException(status_code=400, detail="invalid_ticker") from exc
        if str(exc) == "invalid_sam_confidence":
            raise HTTPException(status_code=400, detail="invalid_sam_confidence") from exc
        return _err("research_brief", exc)
    except Exception as exc:
        return _err("research_brief", exc)
