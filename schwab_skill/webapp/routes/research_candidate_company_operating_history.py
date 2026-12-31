"""Candidate company operating-history routes for eight reviewed companies.

The operator router is registered on the local dashboard app. The tenant router is
registered on the SaaS app and returns a static closed envelope.
Operator GET uses the existing research-desk API-key dependency. Tenant GET
returns a static closed envelope before adapter import or disk reads.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from core.point_in_time import accepted_after

from ..models import User
from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse
from ..security import get_current_user

LOG = logging.getLogger(__name__)

ROUTE_PATH = "/api/research-desk/candidate-company-operating-history"
SCHEMA_ID = "research_company_operating_history_v1"
REVIEWED_AS_OF = "2026-12-29"
FIRST5_TICKERS = frozenset({"MSFT", "CAT", "AMZN", "AVGO", "AMD"})
SHARD3_TICKERS = frozenset({"META", "GOOGL", "WMT"})
REVIEWED_TICKERS = FIRST5_TICKERS | SHARD3_TICKERS
ALLOWED_QUERY_KEYS = frozenset({"ticker", "as_of"})
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ABS_PATH_MARKERS = ("D:\\", "D:/", "C:\\", "C:/", "/Users/", "/home/", "/tmp/", "/var/")
INTEGRATION_MOUNTED = True

operator_router = APIRouter(
    tags=["research-desk-candidate-history-preparation"],
    dependencies=[Depends(_require_api_key_if_set)],
)
tenant_router = APIRouter(tags=["research-desk-candidate-history-preparation"])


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


def _parse_reviewed_ticker(value: Any) -> str | None:
    text = _query_param_text(value, "").strip().upper()
    if not TICKER_RE.fullmatch(text):
        return None
    return text if text in REVIEWED_TICKERS else None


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
    return payload


def _response_pins_ok(payload: dict[str, Any], ticker: str, as_of: str) -> bool:
    from core.research_candidate_history_dispatch import expected_source_profile

    if payload.get("schema_id") != SCHEMA_ID:
        return False
    if payload.get("ticker") != ticker or payload.get("as_of") != as_of:
        return False
    if payload.get("audience") != "operator":
        return False
    if payload.get("authorization") != "canonical_quarantine":
        return False
    if payload.get("source_profile") != expected_source_profile(ticker):
        return False
    if payload.get("status") not in {"ok", "partial"}:
        return False
    if payload.get("ok") is not True:
        return False
    if payload.get("quarter_count") != 12 or len(payload.get("quarters") or []) != 12:
        return False
    if payload.get("promotion") is not False:
        return False
    if payload.get("pit_certified") is not False or payload.get("pit_eligible") is not False:
        return False
    if payload.get("backtest_eligible") is not False:
        return False
    if payload.get("production_integration") is not False:
        return False
    if payload.get("alpha") is not None or payload.get("recommendation") is not None:
        return False
    return True


@operator_router.get(ROUTE_PATH, response_model=ApiResponse)
def research_candidate_company_operating_history(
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
        parsed_ticker = _parse_reviewed_ticker(ticker)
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

        from core.research_candidate_history_dispatch import assemble_reviewed_candidate_history

        payload = assemble_reviewed_candidate_history(parsed_ticker, parsed_as_of)
        enveloped = _force_non_promotion(dict(payload) if isinstance(payload, dict) else {})
        if enveloped.get("status") not in {"ok", "partial"}:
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
            return _ok(_json_payload(enveloped))
        if not _response_pins_ok(enveloped, parsed_ticker, parsed_as_of):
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
        if accepted_after(enveloped, parsed_as_of):
            return _ok(
                _json_payload(
                    _closed_payload(
                        ticker=parsed_ticker,
                        as_of=parsed_as_of,
                        audience="operator",
                        reason="filing_accepted_after_as_of",
                        status="unavailable",
                        authorized=True,
                        authorization="canonical_quarantine",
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
        return _err("research_candidate_company_operating_history", exc)


@tenant_router.get(ROUTE_PATH, response_model=ApiResponse)
def tenant_research_candidate_company_operating_history(
    request: Request,
    ticker: str = Query(..., max_length=16),
    as_of: str = Query(..., max_length=32),
    user: User = Depends(get_current_user),
) -> ApiResponse:
    _ = user
    try:
        if _unexpected_query_keys(request, ALLOWED_QUERY_KEYS):
            return _ok(
                _json_payload(
                    _closed_payload(
                        ticker=None,
                        as_of=None,
                        audience="tenant",
                        reason="unexpected_query_parameter",
                        status="invalid",
                        authorized=False,
                        authorization="not_authorized",
                    )
                )
            )
        return _ok(
            _json_payload(
                _closed_payload(
                    ticker=_parse_reviewed_ticker(ticker),
                    as_of=_parse_as_of(as_of),
                    audience="tenant",
                    reason="tenant_local_reads_forbidden",
                    status="unavailable",
                    authorized=False,
                    authorization="not_authorized",
                )
            )
        )
    except Exception as exc:
        return _err("research_candidate_company_operating_history", exc)
