"""Standalone frozen alpha-disposition evidence GET handler.

Preparation only for a future isolated preview endpoint. Not mounted.
The host must install the signed candidate preview guards before importing
this module. This handler does not import or install guards.
Operator GET uses the existing research-desk API-key dependency.
Tenant is unmounted. Header presence is not authentication.
The signed report123 envelope is served as-is. No assembler overrides.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any

SANDBOX_ROOT = Path(__file__).resolve().parent
SKILL_DIR = Path(__file__).resolve().parent.parent

if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))
if str(SANDBOX_ROOT) not in sys.path:
    sys.path.append(str(SANDBOX_ROOT))

from fastapi import APIRouter, Depends, Request  # noqa: E402
from webapp.route_helpers import (  # noqa: E402
    require_api_key_if_set as _require_api_key_if_set,
)
from webapp.schemas import ApiResponse  # noqa: E402

LOG = logging.getLogger(__name__)

ROUTE_PATH = "/api/research-desk/alpha-disposition-evidence"
SCHEMA_ID = "alpha_disposition_v1"
ABS_PATH_MARKERS = ("D:\\", "D:/", "C:\\", "C:/", "/Users/", "/home/", "/tmp/", "/var/")
INTEGRATION_MOUNTED = False
TENANT_REGISTERED = False

operator_router = APIRouter(
    tags=["research-desk-alpha-disposition-preparation"],
    dependencies=[Depends(_require_api_key_if_set)],
)


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception | str) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


def _json_payload(payload: Any) -> Any:
    return json.loads(json.dumps(payload, default=str))


def _contains_abs_path(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_contains_abs_path(item) for item in value.values())
    if isinstance(value, list):
        return any(_contains_abs_path(item) for item in value)
    if isinstance(value, str):
        return any(marker in value for marker in ABS_PATH_MARKERS)
    return False


def _closed_payload(*, reason: str, status: str) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "status": status,
        "reason": reason,
        "ok": False,
        "items": [],
        "sources": [],
        "counts": {
            "rejected": 0,
            "data_blocked": 0,
            "future_unmeasured": 0,
            "diagnostic_not_actionable": 0,
            "unknown": 0,
        },
        "cross_strategy_ranking": None,
        "no_cross_strategy_ranking": True,
        "no_new_performance_computation": True,
        "promotion": False,
        "alpha_claim": False,
        "profitability_claim": False,
        "mounted_route": False,
        "plugin_live": "regime_v2_only",
        "research_only": True,
        "read_only": True,
    }


def _query_present(request: Request) -> bool:
    query = request.scope.get("query_string") or b""
    if query:
        return True
    return bool(list(request.query_params.keys()))


@operator_router.get(ROUTE_PATH, response_model=ApiResponse)
def research_alpha_disposition_evidence(request: Request) -> ApiResponse:
    try:
        if _query_present(request):
            return _ok(
                _json_payload(
                    _closed_payload(
                        reason="unexpected_query_parameter", status="invalid"
                    )
                )
            )

        from alpha_disposition_loader import load_signed_envelope

        payload, load_error = load_signed_envelope()
        if load_error or payload is None:
            return _ok(
                _json_payload(
                    _closed_payload(
                        reason=load_error or "signed_envelope_unverified",
                        status="unavailable",
                    )
                )
            )
        if _contains_abs_path(payload):
            return _ok(
                _json_payload(
                    _closed_payload(reason="path_leak_blocked", status="unavailable")
                )
            )
        return _ok(_json_payload(payload))
    except Exception as exc:
        return _err("research_alpha_disposition_evidence", exc)
