"""Deterministic 8-K classification with optional LLM refinement."""

from __future__ import annotations

import re
from typing import Any

from sec_enrichment import _parse_items_field

from .settings import event_key

ITEM_DEFAULTS = {
    "1.01": ("material_agreement", "neutral", 2),
    "1.02": ("material_agreement", "neutral", 2),
    "1.03": ("other", "bearish", 5),
    "2.01": ("merger_or_termination", "neutral", 3),
    "2.02": ("earnings_release", "neutral", 2),
    "2.03": ("debt_increase", "bearish", 3),
    "2.04": ("debt_increase", "bearish", 3),
    "2.05": ("impairment_or_restructuring", "bearish", 3),
    "2.06": ("impairment_or_restructuring", "bearish", 3),
    "3.01": ("other", "bearish", 4),
    "3.02": ("dilution_or_offering", "bearish", 4),
    "4.01": ("other", "neutral", 3),
    "4.02": ("restatement_or_controls", "bearish", 5),
    "5.02": ("management_change", "neutral", 2),
    "7.01": ("other", "neutral", 1),
    "8.01": ("other", "neutral", 1),
}

BUYBACK_RE = re.compile(
    r"(?i)(?:repurchase|buyback).{0,80}\$?\s*([0-9]+(?:\.[0-9]+)?)\s*(million|billion)?"
    r"|\$?\s*([0-9]+(?:\.[0-9]+)?)\s*(million|billion).{0,40}(?:repurchase|buyback)"
)
CEO_CFO_RE = re.compile(
    r"(?i)\b(chief executive officer|chief financial officer|\bceo\b|\bcfo\b).{0,40}(resign|depart|terminat|step(?:s|ped)? down)"
)


def parse_buyback_amount(text: str) -> float | None:
    blob = re.sub(r"\s+", " ", text or "")
    loose = re.search(
        r"(?i)(?:repurchase|buyback).{0,160}\$\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)\s*(million|billion)?",
        blob,
    )
    if not loose:
        loose = re.search(
            r"(?i)\$\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)\s*(million|billion).{0,80}(?:repurchase|buyback)",
            blob,
        )
    if not loose:
        return None
    value = float(loose.group(1).replace(",", ""))
    unit = (loose.group(2) or "").lower()
    if unit == "billion":
        value *= 1_000_000_000
    elif unit == "million" or value < 10_000:
        value *= 1_000_000
    return value


def classify_8k(
    *,
    ticker: str,
    cik: str,
    accession: str,
    filing_date: str,
    items: str | list[str] | None,
    text: str,
    exhibit_text: str = "",
) -> list[dict[str, Any]]:
    parsed = _parse_items_field(items)
    blob = f"{text or ''}\n{exhibit_text or ''}"
    events: list[dict[str, Any]] = []
    tags: list[str] = []
    amount = parse_buyback_amount(blob)
    if amount and re.search(r"(?i)repurchase|buyback", blob):
        tags.append("buyback")
        quote = ""
        for line in blob.splitlines():
            if re.search(r"(?i)repurchase|buyback", line):
                quote = line.strip()[:400]
                break
        events.append(
            {
                "event_key": event_key(accession, "8k", None, "buyback", "text"),
                "ticker": ticker,
                "cik": cik,
                "accession": accession,
                "event_date": filing_date,
                "source": "8k",
                "section_key": None,
                "change_type": "buyback",
                "direction": "bullish",
                "severity": 3,
                "summary": f"Buyback authorization ${amount:,.0f}"[:300],
                "evidence": quote or blob[:400],
                "amount_usd": amount,
                "tags_json": ["buyback"],
                "llm_used": False,
            }
        )
    for item in parsed:
        if item == "9.01" and len(parsed) == 1:
            continue
        change_type, direction, severity = ITEM_DEFAULTS.get(item, ("other", "neutral", 1))
        if item == "5.02" and CEO_CFO_RE.search(blob):
            severity = 4
            direction = "bearish"
        if item in {"7.01", "8.01"} and "buyback" in tags:
            continue
        if item == "9.01":
            continue
        events.append(
            {
                "event_key": event_key(accession, "8k", None, change_type, item),
                "ticker": ticker,
                "cik": cik,
                "accession": accession,
                "event_date": filing_date,
                "source": "8k",
                "section_key": None,
                "change_type": change_type,
                "direction": direction,
                "severity": severity,
                "summary": f"8-K Item {item}"[:300],
                "evidence": (blob[:400] if blob else f"Item {item}"),
                "amount_usd": amount if change_type == "buyback" else None,
                "tags_json": tags or [change_type],
                "llm_used": False,
            }
        )
    return events
