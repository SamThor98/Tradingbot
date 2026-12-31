"""Read-only catalyst impact API. Research only; no orders."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query

from core.catalyst_calendar import load_calendar_snapshot
from core.catalyst_impact import build_catalyst_impact_report

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)
router = APIRouter(tags=["catalyst-impact"], dependencies=[Depends(_require_api_key_if_set)])


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/api/catalyst-impact", response_model=ApiResponse)
def get_catalyst_impact(
    ticker: str | None = Query(default=None),
    tier: int | None = Query(default=None),
    materiality: str | None = Query(default=None),
    only_measured: bool = Query(default=False),
) -> ApiResponse:
    try:
        snapshot = load_calendar_snapshot()
        report = build_catalyst_impact_report(
            snapshot,
            ticker=ticker,
            tier=tier,
            materiality=materiality,
            only_measured=only_measured,
            persist=True,
        )
        payload = {
            "items": report.get("items") or [],
            "summary": report.get("summary") or {},
            "pillar_4_label": report.get("pillar_4_label"),
            "as_of": report.get("as_of"),
            "caveats": report.get("caveats") or [],
            "cache_hit": bool(snapshot.get("cache_hit")),
            "read_only": True,
            "spend_usd": 0,
        }
        return _ok(payload)
    except Exception as exc:
        return _err("catalyst_impact", exc)
