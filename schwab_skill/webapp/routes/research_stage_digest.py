"""Research Desk reads: weekly stage per watchlist name, and the alpha digest.

Operator-only GETs over local files. No market-data calls, no writes, no
scanner, scoring, gate, or order access. The SaaS app does not mount these.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Request

from core.cio_evidence_paths import compact_dir
from core.point_in_time import knowable_day
from core.research_alpha_digest import build_alpha_digest, closed_alpha_digest
from core.research_weekly_stage import build_weekly_stage, closed_weekly_stage

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse
from .research_desk import (
    _cio_readiness_envelope,
    _contains_abs_path,
    _db,
    _err,
    _json_payload,
    _ok,
    _unexpected_query_keys,
)

LOG = logging.getLogger(__name__)
router = APIRouter(tags=["research-desk"], dependencies=[Depends(_require_api_key_if_set)])

WEEKLY_STAGE_PATH = "/api/research-desk/weekly-stage"
ALPHA_DIGEST_PATH = "/api/research-desk/alpha-digest"
_TICKERS_MAX_LEN = 700
_NEW_YORK = ZoneInfo("America/New_York")


def _enveloped(payload: dict[str, Any]) -> ApiResponse:
    authorized = payload.get("authorized") is True
    return _ok(
        _json_payload(
            _cio_readiness_envelope(
                payload,
                audience="operator",
                authorized=authorized,
                authorization="operator" if authorized else "not_authorized",
            )
        )
    )


def _saved_watchlist() -> dict[str, str] | None:
    """Bench and watch names already stored, by role. Unlike Following, never seeds rows."""
    db = _db()
    try:
        from sqlalchemy import select

        from webapp.models import FiWatchlist

        rows = db.scalars(select(FiWatchlist).order_by(FiWatchlist.role, FiWatchlist.ticker)).all()
        return {str(row.ticker).strip().upper(): str(row.role) for row in rows}
    except Exception as exc:
        LOG.warning("weekly stage watchlist unavailable: %s", type(exc).__name__)
        return None
    finally:
        db.close()


@router.get(WEEKLY_STAGE_PATH, response_model=ApiResponse)
def research_weekly_stage(
    request: Request,
    as_of: str | None = Query(default=None, max_length=32),
    tickers: str | None = Query(default=None, max_length=_TICKERS_MAX_LEN),
) -> ApiResponse:
    """Weekly stage for ``tickers``, or for the saved watchlist when omitted."""
    try:
        if _unexpected_query_keys(request, frozenset({"as_of", "tickers"})):
            return _enveloped(closed_weekly_stage(reason="unexpected_query", status="invalid", authorized=True))
        roles: dict[str, str] | None = None
        if tickers is None:
            roles = _saved_watchlist()
            if roles is None:
                return _enveloped(closed_weekly_stage(reason="watchlist_unavailable", authorized=True))
            names = list(roles)
        else:
            names = [part.strip() for part in tickers.split(",") if part.strip()]
        payload = build_weekly_stage(
            names,
            as_of,
            {"compact_dir": str(compact_dir())},
            today=datetime.now(_NEW_YORK).date(),
            audience="operator",
            roles=roles,
        )
        if _contains_abs_path(payload):
            payload = closed_weekly_stage(reason="path_leak_blocked")
        return _enveloped(payload)
    except Exception as exc:
        return _err("research_weekly_stage", exc)


@router.get(ALPHA_DIGEST_PATH, response_model=ApiResponse)
def research_alpha_digest(
    request: Request,
    as_of: str | None = Query(default=None, max_length=32),
) -> ApiResponse:
    """The reviewed alpha digest, with each figure rechecked against its source."""
    try:
        if _unexpected_query_keys(request, frozenset({"as_of"})):
            return _enveloped({**closed_alpha_digest("unexpected_query"), "status": "invalid"})
        cutoff = None
        if as_of is not None:
            cutoff = knowable_day(as_of)
            if cutoff != as_of:
                return _enveloped({**closed_alpha_digest("invalid_as_of"), "status": "invalid"})
        payload = build_alpha_digest(audience="operator", as_of=cutoff)
        if _contains_abs_path(payload):
            payload = closed_alpha_digest("path_leak_blocked", authorized=False)
        return _enveloped(payload)
    except Exception as exc:
        return _err("research_alpha_digest", exc)
