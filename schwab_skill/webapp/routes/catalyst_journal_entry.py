"""Catalyst journal entry routes. Display/research logging only; no orders."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Path, Query

from core.catalyst_journal_entry import (
    JournalEntryError,
    append_journal_entry,
    list_recent_entries,
    prefill_journal_entry,
)
from core.discretionary_call_scorecard import build_scorecard
from core.discretionary_calls import (
    DiscretionaryCallError,
    append_call,
    call_defaults,
    list_calls,
)
from core.four_pillars_config import pillar_4_label, pillar_labels
from core.research_briefs import TICKER_RE, normalize_ticker

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)
router = APIRouter(tags=["catalyst-journal-entry"], dependencies=[Depends(_require_api_key_if_set)])

_CALL_ERRORS = {
    "invalid_ticker": "Ticker",
    "date_must_be_yyyy_mm_dd": "Date",
    "date_cannot_be_future": "Date",
    "stop_tier_must_be_1_to_4": "Stop",
    "catalyst_type_required": "Catalyst",
    "catalyst_type_too_long": "Catalyst",
    "entry_must_be_numeric": "Entry",
    "entry_must_be_positive": "Entry",
    "note_too_long": "Note",
    "client_token_invalid": "Could not log",
    "payload_must_be_object": "Could not log",
}


def _plain_call_error(exc: Exception) -> str:
    text = str(exc)
    if text in _CALL_ERRORS:
        return _CALL_ERRORS[text]
    if text.endswith("_score_must_be_1_to_5") or text.endswith("_confidence_must_be_high_medium_or_low"):
        return "Score and confidence"
    if text.startswith("calls_"):
        return "Could not log"
    return "Could not log"


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


def _require_ticker(ticker: str) -> str:
    symbol = normalize_ticker(ticker)
    if symbol is None or not TICKER_RE.fullmatch(ticker.strip().upper()):
        raise HTTPException(status_code=400, detail="invalid_ticker")
    if ticker.strip() != symbol:
        raise HTTPException(status_code=400, detail="invalid_ticker")
    return symbol


@router.get("/api/catalyst-journal/prefill/{ticker}", response_model=ApiResponse)
def get_catalyst_journal_prefill(
    ticker: str = Path(..., min_length=1, max_length=10),
    catalyst: str | None = Query(default=None, max_length=500),
) -> ApiResponse:
    symbol = _require_ticker(ticker)
    try:
        return _ok(prefill_journal_entry(symbol, catalyst_text=catalyst))
    except JournalEntryError as exc:
        if str(exc) == "invalid_ticker":
            raise HTTPException(status_code=400, detail="invalid_ticker") from exc
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        if str(exc) == "invalid_ticker":
            raise HTTPException(status_code=400, detail="invalid_ticker") from exc
        return _err("catalyst_journal_prefill", exc)
    except Exception as exc:
        return _err("catalyst_journal_prefill", exc)


@router.post("/api/catalyst-journal/entries", response_model=ApiResponse, status_code=201)
def post_catalyst_journal_entry(payload: dict[str, Any] = Body(...)) -> ApiResponse:
    try:
        saved = append_journal_entry(payload)
        return _ok(
            {
                "entry": saved,
                "entry_id": saved.get("entry_id"),
                "ticker": saved.get("ticker"),
                "logged_at": saved.get("logged_at"),
                "places_order": False,
            }
        )
    except JournalEntryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        return _err("catalyst_journal_append", exc)


@router.get("/api/catalyst-journal/call-defaults", response_model=ApiResponse)
def get_discretionary_call_defaults(ticker: str | None = Query(default=None, max_length=10)) -> ApiResponse:
    try:
        return _ok(call_defaults(ticker))
    except DiscretionaryCallError as exc:
        raise HTTPException(status_code=400, detail=_plain_call_error(exc)) from exc
    except Exception as exc:
        return _err("discretionary_call_defaults", exc)


@router.post("/api/catalyst-journal/calls", response_model=ApiResponse, status_code=201)
def post_discretionary_call(payload: dict[str, Any] = Body(...)) -> ApiResponse:
    try:
        saved = append_call(payload)
        return _ok(
            {
                "entry": saved,
                "entry_id": saved.get("entry_id"),
                "ticker": saved.get("ticker"),
                "logged_at": saved.get("logged_at"),
                "places_order": False,
            }
        )
    except DiscretionaryCallError as exc:
        raise HTTPException(status_code=400, detail=_plain_call_error(exc)) from exc
    except Exception as exc:
        return _err("discretionary_call_append", exc)


@router.get("/api/catalyst-journal/calls", response_model=ApiResponse)
def get_discretionary_calls(limit: int = Query(default=50, ge=1, le=500)) -> ApiResponse:
    try:
        entries = list_calls(limit=limit)
        return _ok({"entries": entries, "count": len(entries), "places_order": False})
    except DiscretionaryCallError as exc:
        raise HTTPException(status_code=400, detail=_plain_call_error(exc)) from exc
    except Exception as exc:
        return _err("discretionary_call_list", exc)


@router.get("/api/catalyst-journal/discretionary-scorecard", response_model=ApiResponse)
def get_discretionary_scorecard() -> ApiResponse:
    try:
        return _ok(build_scorecard())
    except Exception as exc:
        return _err("discretionary_scorecard", exc)


@router.get("/api/catalyst-journal/entries", response_model=ApiResponse)
def get_catalyst_journal_entries(limit: int = Query(default=20, ge=1, le=200)) -> ApiResponse:
    try:
        entries = list_recent_entries(limit=limit)
        return _ok(
            {
                "entries": entries,
                "count": len(entries),
                "places_order": False,
                "pillar_labels": pillar_labels(),
                "pillar_4_label": pillar_4_label(),
            }
        )
    except JournalEntryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        return _err("catalyst_journal_list", exc)
