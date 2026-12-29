"""Decision inbox assembled from measured desk, scan, book, and filing inputs.

Human records stay on the research-desk store. Nothing here places or prepares
an order. Missing clocks stay null.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.research_desk import TICKER_RE, desk_root, short_event_summary

DECISION_ACTIONS = ("acknowledge", "defer", "challenge", "watch", "pass")
MAX_RECORDS = 400


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _ticker(value: Any) -> str:
    symbol = _text(value).upper()
    return symbol if TICKER_RE.match(symbol) else ""


def _records_path(skill_dir: Path) -> Path:
    return desk_root(skill_dir) / "decision_records.json"


def load_decision_records(skill_dir: Path) -> list[dict[str, Any]]:
    path = _records_path(skill_dir)
    if not path.is_file():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    rows = payload.get("records") if isinstance(payload, dict) else payload
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def save_decision_record(skill_dir: Path, record: dict[str, Any]) -> dict[str, Any]:
    action = _text(record.get("action")).lower()
    if action not in DECISION_ACTIONS:
        raise ValueError("action must be acknowledge, defer, challenge, watch, or pass")
    ticker = _ticker(record.get("ticker"))
    if not ticker:
        raise ValueError("ticker is required")
    note = _text(record.get("note"))
    if len(note) < 3:
        raise ValueError("decision note is too short")
    rows = load_decision_records(skill_dir)
    stored = {
        "id": _text(record.get("id")) or f"decision-{len(rows) + 1}-{int(datetime.now(timezone.utc).timestamp())}",
        "item_id": _text(record.get("item_id")) or None,
        "ticker": ticker,
        "action": action,
        "note": note[:4000],
        "challenge": _text(record.get("challenge")) or None,
        "scan_at": _text(record.get("scan_at")) or None,
        "created_at": _now(),
        "places_order": False,
    }
    rows.append(stored)
    _records_path(skill_dir).write_text(
        json.dumps({"records": rows[-MAX_RECORDS:]}, indent=2),
        encoding="utf-8",
    )
    return stored


def _latest_by_ticker(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for row in records:
        ticker = _ticker(row.get("ticker"))
        if ticker:
            latest[ticker] = row
    return latest


def _review_due(record: dict[str, Any] | None, scan_at: str | None, event_date: str | None) -> bool:
    if record is None:
        return True
    decided = _text(record.get("created_at"))
    if scan_at and decided and scan_at > decided:
        return True
    if event_date and decided and event_date > decided[:10]:
        return True
    return False


def _item(
    *,
    item_id: str,
    ticker: str,
    kind: str,
    market_change: str,
    thesis: str,
    evidence: str,
    risk_challenge: str,
    href: str,
    scan_at: str | None,
    event_date: str | None,
    record: dict[str, Any] | None,
) -> dict[str, Any]:
    return {
        "id": item_id,
        "ticker": ticker,
        "kind": kind,
        "market_change": market_change,
        "thesis": thesis,
        "evidence": evidence,
        "risk_challenge": risk_challenge,
        "href": href,
        "company_href": f"/?screen=research&section=company&ticker={ticker}",
        "pending_href": "/?screen=operations&section=pending",
        "scan_at": scan_at,
        "event_date": event_date,
        "last_decision": record,
        "review_due": _review_due(record, scan_at, event_date),
        "places_order": False,
    }


def build_decision_inbox(
    *,
    last_scan: dict[str, Any] | None = None,
    portfolio: dict[str, Any] | None = None,
    pending: list[dict[str, Any]] | None = None,
    events: list[dict[str, Any]] | None = None,
    health: dict[str, Any] | None = None,
    heatmap: dict[str, Any] | None = None,
    records: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    scan = last_scan if isinstance(last_scan, dict) else {}
    book = portfolio if isinstance(portfolio, dict) else {}
    health_payload = health if isinstance(health, dict) else {}
    heat = heatmap if isinstance(heatmap, dict) else {}
    scan_at = _text(scan.get("at") or scan.get("scan_completed_at")) or None
    holdings = []
    for row in book.get("positions") or []:
        if isinstance(row, dict):
            symbol = _ticker(row.get("underlying") or row.get("ticker") or row.get("symbol"))
            if symbol and symbol not in holdings:
                holdings.append(symbol)
    scan_names = []
    scan_rows = []
    for row in (scan.get("signals") or []) + (scan.get("shortlist_signals") or []):
        if isinstance(row, dict):
            symbol = _ticker(row.get("ticker") or row.get("symbol"))
            if symbol and symbol not in scan_names:
                scan_names.append(symbol)
                scan_rows.append(row)
    latest = _latest_by_ticker(records or [])
    items: list[dict[str, Any]] = []
    seen: set[str] = set()

    heat_rows = heat.get("rows") if isinstance(heat.get("rows"), list) else []
    lead_sector = None
    if heat_rows:
        ranked = [row for row in heat_rows if isinstance(row, dict)]
        ranked.sort(key=lambda row: float(row.get("vs_spy") or -9999), reverse=True)
        lead_sector = ranked[0] if ranked else None
    market_change = (
        f"{_text(lead_sector.get('name') or lead_sector.get('etf'))} vs SPY {lead_sector.get('vs_spy')}"
        if isinstance(lead_sector, dict)
        else "Sector heatmap is not loaded. Market change stays Unknown."
    )

    quote_stale = health_payload.get("provenance", {}).get("stale") is True or health_payload.get("quote_ok") is False
    health_state = _text(health_payload.get("connection_state") or health_payload.get("freshness")) or "Unknown"
    risk_base = (
        f"Quote health is stale or failed ({health_state})."
        if quote_stale
        else f"Health probe {health_state}."
    )

    for row in pending or []:
        if not isinstance(row, dict):
            continue
        ticker = _ticker(row.get("ticker") or row.get("symbol"))
        if not ticker or ticker in seen:
            continue
        status = _text(row.get("status") or row.get("state")).lower()
        if status and status not in {"pending", "queued", "staged", "open"}:
            continue
        seen.add(ticker)
        items.append(
            _item(
                item_id=f"pending-{ticker}",
                ticker=ticker,
                kind="pending",
                market_change=market_change,
                thesis="A pending approval is stored. Rank is not a trade instruction.",
                evidence=f"Pending status {status or 'pending'}.",
                risk_challenge=f"{risk_base} Approval stays on the Today queue. This inbox does not place an order.",
                href="/?screen=operations&section=pending",
                scan_at=scan_at,
                event_date=None,
                record=latest.get(ticker),
            )
        )

    event_by_ticker: dict[str, dict[str, Any]] = {}
    for row in events or []:
        if isinstance(row, dict):
            ticker = _ticker(row.get("ticker"))
            if ticker and ticker not in event_by_ticker:
                event_by_ticker[ticker] = row

    for ticker in holdings:
        if ticker in seen:
            continue
        seen.add(ticker)
        event = event_by_ticker.get(ticker)
        event_date = _text((event or {}).get("event_date")) or None
        on_scan = ticker in scan_names
        items.append(
            _item(
                item_id=f"holding-{ticker}",
                ticker=ticker,
                kind="holding",
                market_change=market_change,
                thesis=(
                    "Holding is also on the last scan."
                    if on_scan
                    else "Holding is on the current book. No last-scan row is stored for this name."
                ),
                evidence=(
                    short_event_summary(event) or "Filing event stored."
                    if event
                    else "No stored filing event for this holding."
                ),
                risk_challenge=f"{risk_base} Confirm the holding thesis before any queue action.",
                href=f"/?screen=research&section=company&ticker={ticker}",
                scan_at=scan_at,
                event_date=event_date,
                record=latest.get(ticker),
            )
        )

    for row in scan_rows:
        ticker = _ticker(row.get("ticker") or row.get("symbol"))
        if not ticker or ticker in seen:
            continue
        seen.add(ticker)
        event = event_by_ticker.get(ticker)
        event_date = _text((event or {}).get("event_date")) or None
        score = row.get("signal_score")
        items.append(
            _item(
                item_id=f"candidate-{ticker}",
                ticker=ticker,
                kind="candidate",
                market_change=market_change,
                thesis="Last-scan candidate. Rank is not a trade instruction.",
                evidence=(
                    f"Stored signal score {score}."
                    if score is not None
                    else "Signal score is Unknown."
                )
                + (
                    f" {short_event_summary(event)}."
                    if event
                    else " No stored filing event."
                ),
                risk_challenge=f"{risk_base} Open the company file and challenge the thesis before any queue action.",
                href=f"/?screen=research&section=company&ticker={ticker}",
                scan_at=scan_at,
                event_date=event_date,
                record=latest.get(ticker),
            )
        )

    due = [item for item in items if item.get("review_due")]
    return {
        "read_only": False,
        "places_order": False,
        "scan_at": scan_at,
        "headline": (
            f"{len(due)} inbox item{'s' if len(due) != 1 else ''} need review."
            if due
            else ("No measured inbox items are stored." if not items else "Recorded decisions are current versus stored clocks.")
        ),
        "items": items[:24],
        "review_due_count": len(due),
        "records": list(reversed(records or []))[:20],
        "limitations": [
            "Human records do not approve, reject, or place orders.",
            "Missing scan, filing, or health clocks stay null.",
            "Plugin LIVE stays regime_v2_only.",
        ],
        "provenance": {
            "kind": "derived",
            "source": "last scan, portfolio, pending queue, filing intel, health, decision records",
            "as_of": scan_at,
            "note": "Inbox rows use stored clocks only. This is not a live quote tape.",
        },
    }
