"""Read-only reconciled net-income routes for the local operator dashboard.

Three paths share one handler and one core module. Each path serves only its
reviewed tickers. There is no tenant router: the SaaS app does not expose these.
"""

from __future__ import annotations

import logging
import re
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Request

from core.reconciled_net_income import REVIEWED_AS_OF, assemble_reconciled_net_income, closed_payload

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

NET_INCOME_PATH = "/api/research-desk/reconciled-net-income-operating-history"
WMT_PATH = "/api/research-desk/reconciled-wmt-operating-history"
CVX_PATH = "/api/research-desk/reconciled-cvx-operating-history"
ROUTE_TICKERS: dict[str, frozenset[str]] = {
    NET_INCOME_PATH: frozenset({"CAT", "AVGO"}),
    WMT_PATH: frozenset({"WMT"}),
    CVX_PATH: frozenset({"CVX"}),
}
ISO_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")

operator_router = APIRouter(
    tags=["research-desk-reconciled-net-income"],
    dependencies=[Depends(_require_api_key_if_set)],
)


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception | str) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


def _valid_date(text: str) -> bool:
    if not ISO_DATE_RE.fullmatch(text):
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _response(request: Request, tickers: frozenset[str]) -> dict[str, Any]:
    """Validate the raw query before any file is read. Rejected input is never echoed."""
    params = request.query_params.multi_items()
    keys = [key for key, _ in params]
    if len(set(keys)) != len(keys) or not {"ticker"} <= set(keys) <= {"ticker", "as_of"}:
        return closed_payload("unexpected_query_parameter", status="invalid")
    query = dict(params)
    ticker = query["ticker"].strip().upper()
    if ticker not in tickers:
        return closed_payload("ticker_not_reviewed", status="rejected")
    as_of = query.get("as_of", REVIEWED_AS_OF).strip()
    if not _valid_date(as_of):
        return closed_payload("invalid_as_of", status="invalid", ticker=ticker)
    return assemble_reconciled_net_income(ticker, as_of)


@operator_router.get(NET_INCOME_PATH, response_model=ApiResponse)
@operator_router.get(WMT_PATH, response_model=ApiResponse)
@operator_router.get(CVX_PATH, response_model=ApiResponse)
def research_reconciled_net_income(request: Request) -> ApiResponse:
    try:
        return _ok(_response(request, ROUTE_TICKERS[request.url.path]))
    except Exception as exc:
        return _err("research_reconciled_net_income", exc)
