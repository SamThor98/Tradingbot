"""Read-only data-stream health for the local dashboard."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter

from ..recovery_map import map_failure as _map_failure
from ..schemas import ApiResponse

router = APIRouter(tags=["data-health"])

SKILL_DIR = Path(__file__).resolve().parent.parent.parent


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    mapped = _map_failure(str(exc), source=endpoint)
    headline = f"{mapped.get('title', 'Error')}: {mapped.get('summary', 'Something went wrong.')}"
    raw = str(mapped.get("raw_error") or "").strip()
    summary = str(mapped.get("summary") or "")
    err_out = headline
    if raw and raw.lower() not in summary.lower():
        err_out = f"{headline} — {raw[:220]}"
    return ApiResponse(ok=False, error=err_out, data={"recovery": mapped})


@router.get("/api/data/health", response_model=ApiResponse)
def data_health() -> ApiResponse:
    try:
        from core.data_stream_health import build_data_stream_health

        return _ok(build_data_stream_health(SKILL_DIR))
    except Exception as exc:
        return _err("data_health", exc)
