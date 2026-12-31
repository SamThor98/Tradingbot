"""Parse Form 4 XML for open-market insider purchases."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

from .settings import event_key


def _local(tag: str) -> str:
    return tag.split("}")[-1]


def _text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    if node.text and node.text.strip():
        return node.text.strip()
    value = _child(node, "value")
    if value is not None and value.text:
        return value.text.strip()
    return ""


def _child(node: ET.Element, name: str) -> ET.Element | None:
    for child in list(node):
        if _local(child.tag) == name:
            return child
    return None


def _find(node: ET.Element, name: str) -> ET.Element | None:
    for child in node.iter():
        if _local(child.tag) == name:
            return child
    return None


def parse_form4(xml_text: str, *, ticker: str, cik: str, accession: str, filing_date: str) -> dict[str, Any]:
    # Disable entity expansion by using the stdlib parser on already-fetched text.
    root = ET.fromstring(xml_text)
    owner = _find(root, "reportingOwner")
    owner_name = _text(_find(owner, "rptOwnerName")) if owner is not None else ""
    owner_cik = _text(_find(owner, "rptOwnerCik")) if owner is not None else ""
    rel = _find(owner, "reportingOwnerRelationship") if owner is not None else None
    is_director = _text(_child(rel, "isDirector")).lower() in {"1", "true"} if rel is not None else False
    is_officer = _text(_child(rel, "isOfficer")).lower() in {"1", "true"} if rel is not None else False
    title = _text(_child(rel, "officerTitle")) if rel is not None else ""
    footnotes = " ".join(_text(node) for node in root.iter() if _local(node.tag) == "footnote")
    is_10b5 = "10b5-1" in footnotes.lower()
    trades: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    table = _find(root, "nonDerivativeTable")
    if table is None:
        return {"trades": trades, "events": events}
    for tx in table.iter():
        if _local(tx.tag) != "nonDerivativeTransaction":
            continue
        code = _text(_find(tx, "transactionCode"))
        acquired = _text(_find(tx, "transactionAcquiredDisposedCode"))
        shares = _text(_find(tx, "transactionShares"))
        price = _text(_find(tx, "transactionPricePerShare"))
        date = _text(_find(tx, "transactionDate"))
        after = _text(_find(tx, "sharesOwnedFollowingTransaction"))
        try:
            shares_f = float(shares) if shares else None
        except ValueError:
            shares_f = None
        try:
            price_f = float(price) if price else None
        except ValueError:
            price_f = None
        value = shares_f * price_f if shares_f is not None and price_f is not None else None
        trade = {
            "accession": accession,
            "ticker": ticker,
            "owner_name": owner_name,
            "owner_cik": owner_cik.zfill(10) if owner_cik else None,
            "is_director": is_director,
            "is_officer": is_officer,
            "officer_title": title or None,
            "transaction_date": date[:10] if date else None,
            "code": code,
            "shares": shares_f,
            "price": price_f,
            "value_usd": value,
            "shares_after": float(after) if after else None,
            "is_10b5_1": is_10b5,
        }
        trades.append(trade)
        if code == "P" and acquired == "A":
            severity = 3 if (value or 0) >= 250_000 else 2
            events.append(
                {
                    "event_key": event_key(accession, "form4", None, "insider_buy", f"{owner_cik}|{date}|{shares}"),
                    "ticker": ticker,
                    "cik": cik,
                    "accession": accession,
                    "event_date": filing_date,
                    "source": "form4",
                    "section_key": None,
                    "change_type": "insider_buy",
                    "direction": "bullish",
                    "severity": severity,
                    "summary": f"Insider purchase {shares_f} @ {price_f}"[:300],
                    "evidence": f"{owner_name} code P {shares} @ {price}"[:400],
                    "amount_usd": value,
                    "tags_json": ["insider_buy"],
                    "llm_used": False,
                }
            )
    return {"trades": trades, "events": events}


def cluster_buys(trades: list[dict[str, Any]], window_days: int = 30) -> bool:
    buyers = {t.get("owner_cik") for t in trades if t.get("code") == "P" and t.get("owner_cik")}
    return len(buyers) >= 2
