"""Standalone reconciled-WMT operating-history GET handler.

Preparation only for a future isolated preview endpoint. Not mounted.
The host must install the signed candidate preview guards before importing
this module. This handler does not import or install guards.
Operator GET uses the existing research-desk API-key dependency.
Tenant is unmounted. Header presence is not authentication.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

SANDBOX_ROOT = Path(__file__).resolve().parent
SKILL_DIR = Path(__file__).resolve().parent.parent

if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))
if str(SANDBOX_ROOT) not in sys.path:
    sys.path.append(str(SANDBOX_ROOT))

from fastapi import APIRouter, Depends, Query, Request  # noqa: E402
from webapp.route_helpers import (  # noqa: E402
    require_api_key_if_set as _require_api_key_if_set,
)
from webapp.schemas import ApiResponse  # noqa: E402

LOG = logging.getLogger(__name__)

ROUTE_PATH = "/api/research-desk/reconciled-wmt-operating-history"
CANDIDATE_ROUTE_PATH = "/api/research-desk/candidate-company-operating-history"
SCHEMA_ID = "research_company_operating_history_v1"
REVIEWED_AS_OF = "2026-12-29"
REVIEWED_TICKER = "WMT"
ALLOWED_QUERY_KEYS = frozenset({"ticker", "as_of"})
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ABS_PATH_MARKERS = ("D:\\", "D:/", "C:\\", "C:/", "/Users/", "/home/", "/tmp/", "/var/")
INTEGRATION_MOUNTED = False
TENANT_REGISTERED = False
PRESERVED_KEYS = ("operating_income", "net_income", "operating_cash_flow", "capex")

operator_router = APIRouter(
    tags=["research-desk-reconciled-wmt-preparation"],
    dependencies=[Depends(_require_api_key_if_set)],
)


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception | str) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


def _json_payload(payload: Any) -> Any:
    return json.loads(json.dumps(payload, default=str))


def _query_param_text(value: Any, default: str) -> str:
    if isinstance(value, str):
        return value
    fallback = getattr(value, "default", default)
    if fallback is None or fallback is ...:
        return default
    return str(fallback)


def _unexpected_query_keys(request: Request, allowed: frozenset[str]) -> bool:
    params = request.query_params
    for key in params.keys():
        if key not in allowed:
            return True
        if len(params.getlist(key)) != 1:
            return True
    return False


def _parse_as_of(value: Any) -> str | None:
    text = _query_param_text(value, "").strip()
    if not ISO_DATE_RE.fullmatch(text):
        return None
    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        return None
    return parsed.isoformat() if parsed.isoformat() == text else None


def _parse_wmt_ticker(value: Any) -> str | None:
    text = _query_param_text(value, "").strip().upper()
    if not TICKER_RE.fullmatch(text):
        return None
    return text if text == REVIEWED_TICKER else None


def _contains_abs_path(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_contains_abs_path(item) for item in value.values())
    if isinstance(value, list):
        return any(_contains_abs_path(item) for item in value)
    if isinstance(value, str):
        return any(marker in value for marker in ABS_PATH_MARKERS)
    return False


def _closed_payload(
    *,
    ticker: str | None,
    as_of: str | None,
    audience: str,
    reason: str,
    status: str,
    authorized: bool,
    authorization: str,
) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "audience": audience,
        "as_of": as_of,
        "status": status,
        "reason": reason,
        "ok": False,
        "authorized": authorized,
        "authorization": authorization,
        "ticker": ticker,
        "identity": None,
        "quarters": [],
        "quarter_count": 0,
        "receipts": [],
        "vintage": "latest_vintage_non_pit",
        "pit_certified": False,
        "pit_eligible": False,
        "backtest_eligible": False,
        "consensus": None,
        "recommendation": None,
        "valuation": None,
        "alpha": None,
        "promotion": False,
        "production_integration": False,
        "source_profile": None,
        "mapping_caption": None,
        "net_sales_equivalent": False,
        "warnings": [reason],
        "provenance": {"abspath_omitted": True, "local_reads": False},
        "research_only": True,
        "read_only": True,
    }


def _force_non_promotion(payload: dict[str, Any]) -> dict[str, Any]:
    payload["promotion"] = False
    payload["pit_certified"] = False
    payload["pit_eligible"] = False
    payload["backtest_eligible"] = False
    payload["production_integration"] = False
    payload["alpha"] = None
    payload["recommendation"] = None
    payload["net_sales_equivalent"] = False
    return payload


def _strip_runtime_fields(payload: dict[str, Any]) -> dict[str, Any]:
    cleaned = dict(payload)
    cleaned.pop("elapsed_ms", None)
    return cleaned


def _matches_signed_result(payload: dict[str, Any], signed: dict[str, Any]) -> bool:
    live = _strip_runtime_fields(payload)
    expected = _strip_runtime_fields(signed)
    for key in (
        "schema_id",
        "audience",
        "as_of",
        "status",
        "ok",
        "authorized",
        "authorization",
        "ticker",
        "identity",
        "quarters",
        "quarter_count",
        "receipts",
        "base_receipt_count",
        "new_receipt_count",
        "receipt_count",
        "source_profile",
        "mapping_caption",
        "mapping_tag",
        "net_sales_equivalent",
        "pit_certified",
        "pit_eligible",
        "backtest_eligible",
        "promotion",
        "production_integration",
        "alpha",
        "recommendation",
    ):
        if live.get(key) != expected.get(key):
            return False
    return True


def _response_pins_ok(payload: dict[str, Any]) -> bool:
    if payload.get("schema_id") != SCHEMA_ID:
        return False
    if (
        payload.get("ticker") != REVIEWED_TICKER
        or payload.get("as_of") != REVIEWED_AS_OF
    ):
        return False
    if payload.get("audience") != "operator":
        return False
    if payload.get("authorization") != "canonical_quarantine":
        return False
    if payload.get("source_profile") != "wmt_reconciled_quarantine":
        return False
    if payload.get("status") != "ok" or payload.get("ok") is not True:
        return False
    if payload.get("quarter_count") != 12 or len(payload.get("quarters") or []) != 12:
        return False
    if payload.get("receipt_count") != 78 or len(payload.get("receipts") or []) != 78:
        return False
    if (
        payload.get("base_receipt_count") != 60
        or payload.get("new_receipt_count") != 18
    ):
        return False
    if payload.get("mapping_caption") != "Total revenues":
        return False
    if payload.get("mapping_tag") != "Revenues":
        return False
    if payload.get("net_sales_equivalent") is not False:
        return False
    if payload.get("promotion") is not False:
        return False
    if (
        payload.get("pit_certified") is not False
        or payload.get("pit_eligible") is not False
    ):
        return False
    if payload.get("backtest_eligible") is not False:
        return False
    if payload.get("production_integration") is not False:
        return False
    if payload.get("alpha") is not None or payload.get("recommendation") is not None:
        return False
    for row in payload.get("quarters") or []:
        revenue = row.get("revenue") or {}
        margin = row.get("operating_margin") or {}
        if revenue.get("status") != "measured" or not isinstance(
            revenue.get("raw"), int
        ):
            return False
        if margin.get("status") != "measured" or margin.get("raw") in (None, ""):
            return False
        if revenue.get("raw") == 186757000000:
            return False
    latest = (payload.get("quarters") or [{}])[0]
    if latest.get("end") != "2026-10-31":
        return False
    if latest.get("revenue", {}).get("raw") != 188835000000:
        return False
    if latest.get("operating_income", {}).get("raw") != 7770000000:
        return False
    if latest.get("operating_margin", {}).get("raw") != "0.0411470331":
        return False
    return True


@operator_router.get(ROUTE_PATH, response_model=ApiResponse)
def research_reconciled_wmt_operating_history(
    request: Request,
    ticker: str = Query(..., max_length=16),
    as_of: str = Query(..., max_length=32),
) -> ApiResponse:
    try:
        if _unexpected_query_keys(request, ALLOWED_QUERY_KEYS):
            return _ok(
                _json_payload(
                    _closed_payload(
                        ticker=None,
                        as_of=None,
                        audience="operator",
                        reason="unexpected_query_parameter",
                        status="invalid",
                        authorized=True,
                        authorization="canonical_quarantine",
                    )
                )
            )
        parsed_as_of = _parse_as_of(as_of)
        parsed_ticker = _parse_wmt_ticker(ticker)
        if parsed_as_of is None:
            return _ok(
                _json_payload(
                    _closed_payload(
                        ticker=parsed_ticker,
                        as_of=None,
                        audience="operator",
                        reason="invalid_as_of",
                        status="invalid",
                        authorized=True,
                        authorization="canonical_quarantine",
                    )
                )
            )
        if parsed_as_of != REVIEWED_AS_OF:
            return _ok(
                _json_payload(
                    _closed_payload(
                        ticker=parsed_ticker,
                        as_of=parsed_as_of,
                        audience="operator",
                        reason="as_of_not_reviewed_cutoff",
                        status="invalid",
                        authorized=True,
                        authorization="canonical_quarantine",
                    )
                )
            )
        if parsed_ticker is None:
            return _ok(
                _json_payload(
                    _closed_payload(
                        ticker=None,
                        as_of=parsed_as_of,
                        audience="operator",
                        reason="ticker_not_reviewed",
                        status="rejected",
                        authorized=True,
                        authorization="canonical_quarantine",
                    )
                )
            )

        from wmt_reconciled_dispatch import (
            assemble_reconciled_wmt_history,
            load_signed_result,
        )

        payload = assemble_reconciled_wmt_history(parsed_ticker, parsed_as_of)
        enveloped = _force_non_promotion(
            dict(payload) if isinstance(payload, dict) else {}
        )
        if enveloped.get("status") != "ok" or enveloped.get("ok") is not True:
            if _contains_abs_path(enveloped):
                return _ok(
                    _json_payload(
                        _closed_payload(
                            ticker=parsed_ticker,
                            as_of=parsed_as_of,
                            audience="operator",
                            reason="path_leak_blocked",
                            status="unavailable",
                            authorized=False,
                            authorization="not_authorized",
                        )
                    )
                )
            enveloped["quarters"] = []
            enveloped["receipts"] = []
            enveloped["quarter_count"] = 0
            enveloped["receipt_count"] = 0
            return _ok(_json_payload(enveloped))
        signed, signed_error = load_signed_result()
        if (
            signed_error
            or signed is None
            or not _matches_signed_result(enveloped, signed)
        ):
            return _ok(
                _json_payload(
                    _closed_payload(
                        ticker=parsed_ticker,
                        as_of=parsed_as_of,
                        audience="operator",
                        reason="reviewed_result_pin_mismatch",
                        status="unavailable",
                        authorized=False,
                        authorization="not_authorized",
                    )
                )
            )
        if not _response_pins_ok(enveloped):
            return _ok(
                _json_payload(
                    _closed_payload(
                        ticker=parsed_ticker,
                        as_of=parsed_as_of,
                        audience="operator",
                        reason="reviewed_source_pin_mismatch",
                        status="unavailable",
                        authorized=False,
                        authorization="not_authorized",
                    )
                )
            )
        if _contains_abs_path(enveloped):
            return _ok(
                _json_payload(
                    _closed_payload(
                        ticker=parsed_ticker,
                        as_of=parsed_as_of,
                        audience="operator",
                        reason="path_leak_blocked",
                        status="unavailable",
                        authorized=False,
                        authorization="not_authorized",
                    )
                )
            )
        return _ok(_json_payload(enveloped))
    except Exception as exc:
        return _err("research_reconciled_wmt_operating_history", exc)
