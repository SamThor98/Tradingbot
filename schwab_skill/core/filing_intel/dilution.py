"""Shelf, offering, ATM, and share-count dilution flags."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .settings import event_key

SHELF_FORMS = {"S-3", "S-3ASR", "S-3/A", "F-3", "F-3ASR", "POSASR"}
OFFERING_FORMS = {"424B1", "424B2", "424B3", "424B4", "424B5", "424B7", "S-1", "S-1/A"}


def _filed_on_or_before(row: dict[str, Any], as_of: str) -> bool:
    filed = str(row.get("filing_date") or "")
    return bool(filed) and filed <= as_of


def detect_dilution(
    filings: list[dict[str, Any]],
    *,
    ticker: str,
    cik: str,
    as_of: str,
    lookback_days: int = 1095,
) -> list[dict[str, Any]]:
    as_of = date.fromisoformat(as_of).isoformat()
    cutoff_shelf = (date.fromisoformat(as_of) - timedelta(days=lookback_days)).isoformat()
    cutoff_offer = (date.fromisoformat(as_of) - timedelta(days=365)).isoformat()
    events: list[dict[str, Any]] = []
    for row in filings:
        if not _filed_on_or_before(row, as_of):
            continue
        form = str(row.get("form") or "")
        filed = str(row.get("filing_date") or "")
        accession = str(row.get("accession") or "")
        items = str(row.get("items") or "")
        text = str(row.get("text") or "")
        if not filed or filed > as_of:
            continue
        if form in SHELF_FORMS and filed >= cutoff_shelf:
            events.append(_event(ticker, cik, accession, filed, "shelf filing", 3, form))
        offering = form in OFFERING_FORMS and filed >= cutoff_offer
        item_302 = "3.02" in items and filed >= cutoff_offer
        atm = ("at the market" in text.lower() or "sales agreement" in text.lower()) and filed >= cutoff_offer
        if offering or item_302 or atm:
            severity = 4
            summary = "ATM or sales agreement" if atm else f"Offering {form or 'Item 3.02'}"
            events.append(_event(ticker, cik, accession, filed, summary, severity, form or "8-K"))
    return events


def _event(ticker: str, cik: str, accession: str, filed: str, summary: str, severity: int, form: str) -> dict[str, Any]:
    return {
        "event_key": event_key(accession, "shelf", None, "dilution_or_offering", form),
        "ticker": ticker,
        "cik": cik,
        "accession": accession,
        "event_date": filed,
        "source": "shelf",
        "section_key": None,
        "change_type": "dilution_or_offering",
        "direction": "bearish",
        "severity": severity,
        "summary": summary[:300],
        "evidence": f"{form} filed {filed}"[:400],
        "amount_usd": None,
        "tags_json": ["dilution"],
        "llm_used": False,
    }


def shelf_hits(filings: list[dict[str, Any]], as_of: str, days: int) -> list[dict[str, Any]]:
    as_of = date.fromisoformat(as_of).isoformat()
    cutoff = (date.fromisoformat(as_of) - timedelta(days=days)).isoformat()
    return [
        {"form": row.get("form"), "filing_date": row.get("filing_date"), "accession": row.get("accession")}
        for row in filings
        if str(row.get("form") or "") in SHELF_FORMS
        and _filed_on_or_before(row, as_of)
        and str(row.get("filing_date") or "") >= cutoff
    ]
