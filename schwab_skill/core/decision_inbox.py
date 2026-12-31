"""Decision inbox assembled from measured desk, scan, book, and filing inputs.

Human records stay on the research-desk store. Nothing here places or prepares
an order. Missing clocks stay null.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from core.json_shapes import dict_or_empty, list_or_empty
from core.point_in_time import knowable_day, known_by
from core.research_desk import TICKER_RE, desk_root, short_event_summary

DECISION_ACTIONS = ("acknowledge", "defer", "challenge", "watch", "pass")
MAX_RECORDS = 400
MAX_ITEMS = 24
DEFAULT_QUOTE_STALE_AFTER_SEC = 600
MAX_QUOTE_STALE_AFTER_SEC = 3600
FILING_AVAILABILITY_KEYS = ("source_available_at", "available_at", "availability_at")
UNVERIFIED_FILING_EVIDENCE = "Filing availability is Unknown. Stored filing date is not a verified release clock."


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _ticker(value: Any) -> str:
    symbol = _text(value).upper()
    return symbol if TICKER_RE.match(symbol) else ""


def parse_aware_timestamp(value: Any) -> datetime | None:
    """Parse a timezone-aware ISO timestamp. Naive or date-only values fail closed."""
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            return None
        return value.astimezone(timezone.utc)
    if not isinstance(value, str):
        return None
    raw = value.strip()
    if not raw or "T" not in raw:
        return None
    try:
        stamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        return None
    return stamp.astimezone(timezone.utc)


def _after(value: Any, evaluated_at: datetime | None) -> bool:
    """True when a stored clock is later than the evaluation clock.

    Date-only clocks compare as New York days. A missing clock is not evidence
    of a later record, so it returns False.
    """
    if evaluated_at is None:
        return False
    stamp = parse_aware_timestamp(value)
    if stamp is not None:
        return stamp > evaluated_at
    day = knowable_day(value)
    return day is not None and day > str(knowable_day(evaluated_at))


def _utc_iso(stamp: datetime) -> str:
    return stamp.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _evaluation_now(now: Any) -> datetime | None:
    if now is None:
        return datetime.now(timezone.utc)
    return parse_aware_timestamp(now)


def quote_clock_stale(health: dict[str, Any] | None, *, now: Any = None) -> bool | None:
    """Quote clock only. Health-deep cache `provenance.stale` is a different clock.

    Missing, date-only, naive, future, or invalid quote timestamps fail closed
    and never count as fresh. ``now`` is the evaluation clock; omit it only for
    the live backward-compatible path.
    """
    payload = dict_or_empty(health)
    if not payload:
        return None
    if payload.get("freshness") == "pending" or (
        isinstance(payload.get("provenance"), dict) and payload["provenance"].get("fallback") == "health_deep_pending"
    ):
        return None
    if payload.get("quote_ok") is False:
        return True
    quote_health = dict_or_empty(payload.get("quote_health"))
    as_of = quote_health.get("as_of")
    stamp = parse_aware_timestamp(as_of)
    if stamp is None:
        return None
    evaluation = _evaluation_now(now)
    if evaluation is None:
        return None
    if stamp > evaluation:
        return True
    budget = DEFAULT_QUOTE_STALE_AFTER_SEC
    provenance = dict_or_empty(payload.get("provenance"))
    raw_budget = provenance.get("stale_after_sec")
    try:
        if raw_budget is not None and int(raw_budget) > 0 and int(raw_budget) <= MAX_QUOTE_STALE_AFTER_SEC:
            budget = int(raw_budget)
    except (TypeError, ValueError):
        budget = DEFAULT_QUOTE_STALE_AFTER_SEC
    age = (evaluation - stamp).total_seconds()
    return age > budget


def _records_path(skill_dir: Path) -> Path:
    return desk_root(skill_dir) / "decision_records.json"


class DecisionRecordsUnreadable(ValueError):
    """The records file exists but cannot be trusted. Callers must not treat this as empty."""


def load_decision_records(skill_dir: Path) -> list[dict[str, Any]]:
    path = _records_path(skill_dir)
    if not path.is_file():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DecisionRecordsUnreadable("decision records could not be read") from exc
    rows = payload.get("records") if isinstance(payload, dict) else payload
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise DecisionRecordsUnreadable("decision records could not be read")
    return list(rows)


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
    path = _records_path(skill_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps({"records": rows[-MAX_RECORDS:]}, indent=2),
        encoding="utf-8",
    )
    tmp.replace(path)
    return stored


def _record_sort_key(row: dict[str, Any]) -> tuple[datetime, str]:
    stamp = parse_aware_timestamp(row.get("created_at"))
    if stamp is None:
        stamp = datetime.min.replace(tzinfo=timezone.utc)
    return stamp, _text(row.get("id"))


def _latest_by_ticker(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for row in records:
        ticker = _ticker(row.get("ticker"))
        if not ticker:
            continue
        stamp = parse_aware_timestamp(row.get("created_at"))
        if stamp is None:
            continue
        current = latest.get(ticker)
        if current is None or _record_sort_key(row) > _record_sort_key(current):
            latest[ticker] = row
    return latest


def _filing_availability_verified(event: dict[str, Any]) -> bool:
    return event.get("availability_verified") is True or _text(event.get("provenance_status")) == "verified"


def _filing_available_at(event: dict[str, Any] | None) -> datetime | None:
    payload = dict_or_empty(event)
    if not _filing_availability_verified(payload):
        return None
    for key in FILING_AVAILABILITY_KEYS:
        stamp = parse_aware_timestamp(payload.get(key))
        if stamp is not None:
            return stamp
    return None


def _select_verified_events(
    events: list[dict[str, Any]] | None,
    *,
    as_of: datetime | None,
) -> tuple[dict[str, dict[str, Any]], set[str]]:
    selected: dict[str, dict[str, Any]] = {}
    seen_tickers: set[str] = set()
    if as_of is None:
        for row in events or []:
            if isinstance(row, dict):
                ticker = _ticker(row.get("ticker"))
                if ticker:
                    seen_tickers.add(ticker)
        return selected, seen_tickers
    for row in events or []:
        if not isinstance(row, dict):
            continue
        ticker = _ticker(row.get("ticker"))
        if not ticker:
            continue
        seen_tickers.add(ticker)
        available_at = _filing_available_at(row)
        if available_at is None or available_at > as_of:
            continue
        current = selected.get(ticker)
        current_at = _filing_available_at(current) if current is not None else None
        row_key = (
            available_at,
            _text(row.get("accession") or row.get("event_key") or row.get("summary")),
        )
        current_key = (
            current_at or datetime.min.replace(tzinfo=timezone.utc),
            _text(
                (current or {}).get("accession") or (current or {}).get("event_key") or (current or {}).get("summary")
            ),
        )
        if current is None or row_key > current_key:
            selected[ticker] = row
    return selected, seen_tickers


NO_SOURCED_THESIS = "no sourced thesis yet"
ACCESSION_RE = re.compile(r"^\d{10}-\d{2}-\d{6}$")
DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
THESIS_SUMMARY_LIMIT = 200
# Screen dates and other date-only stamps are written as Chicago dates.
CHICAGO = ZoneInfo("America/Chicago")
FINDING_CLOCK_KEYS = ("as_of", "finding_date", "date", "stored_at", "created_at", "available_at")
FINDING_CLOCKS = ("as_of", "finding_date", "date", "stored_at")


def _date_only(value: Any) -> str | None:
    text = _text(value)
    if not DATE_ONLY_RE.fullmatch(text):
        return None
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return None
    return text


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _fmt_number(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text if text not in {"", "-0"} else "0"


def _filing_thesis_source(event: dict[str, Any] | None) -> dict[str, Any] | None:
    """Cite a verified, historically available filing event by accession, section, and date."""
    if not isinstance(event, dict):
        return None
    accession = _text(event.get("accession"))
    if not ACCESSION_RE.fullmatch(accession):
        return None
    available_at = _filing_available_at(event)
    if available_at is None:
        return None
    filing_date = _date_only(event.get("event_date"))
    section = _text(event.get("section_key")) or None
    form = _text(event.get("source")) or None
    summary = short_event_summary(event) or ""
    summary = " ".join(summary.split())[:THESIS_SUMMARY_LIMIT]
    section_text = f"section {section}" if section else "section Unknown"
    date_text = f"filing date {filing_date}" if filing_date else f"available {_utc_iso(available_at)}"
    line = f"Filing accession {accession}, {section_text}, {date_text}"
    if form:
        line += f" ({form})"
    if summary:
        line += f": {summary}"
    return {
        "kind": "filing",
        "accession": accession,
        "section": section,
        "form": form,
        "filing_date": filing_date,
        "available_at": _utc_iso(available_at),
        "summary": summary or None,
        "line": line + ".",
    }


def _floor_thesis_source(row: dict[str, Any] | None) -> dict[str, Any] | None:
    """Cite stored floor-screen values with the screen date. Unknown tiers are not cited."""
    if not isinstance(row, dict):
        return None
    screen_date = _date_only(row.get("screen_date"))
    if screen_date is None:
        return None
    tier = _text(row.get("tier"))
    if not tier or tier.lower() in {"insufficient_data", "unknown"}:
        return None
    parts = [f"tier {tier}"]
    hard_floor = _number(row.get("hard_floor"))
    if hard_floor is not None:
        floor_type = _text(row.get("hard_floor_type"))
        parts.append(f"hard floor {_fmt_number(hard_floor)}" + (f" ({floor_type})" if floor_type else ""))
    pct_above = _number(row.get("pct_above_floor"))
    if pct_above is not None:
        parts.append(f"{_fmt_number(pct_above)}% above floor")
    score = _number(row.get("score"))
    if score is not None:
        parts.append(f"score {_fmt_number(score)}")
    line = f"Floor screen dated {screen_date}: " + ", ".join(parts) + "."
    return {
        "kind": "floor_screen",
        "screen_date": screen_date,
        "tier": tier,
        "hard_floor": hard_floor,
        "hard_floor_type": _text(row.get("hard_floor_type")) or None,
        "pct_above_floor": pct_above,
        "score": score,
        "line": line,
    }


def _research_thesis_source(row: dict[str, Any] | None) -> dict[str, Any] | None:
    """Cite a stored research finding with its stored date."""
    if not isinstance(row, dict):
        return None
    finding = " ".join(_text(row.get("finding") or row.get("summary") or row.get("claim")).split())
    if not finding:
        return None
    stamp = None
    for key in FINDING_CLOCKS:
        stamp = _date_only(row.get(key))
        if stamp is None:
            aware = parse_aware_timestamp(row.get(key))
            stamp = local_date(aware) if aware is not None else None
        if stamp is not None:
            break
    if stamp is None:
        return None
    source = _text(row.get("source") or row.get("study") or row.get("finding_id")) or None
    line = f"Stored research finding dated {stamp}" + (f" ({source})" if source else "")
    line += f": {finding[:THESIS_SUMMARY_LIMIT]}."
    return {"kind": "research_finding", "date": stamp, "source": source, "finding": finding, "line": line}


def local_date(stamp: datetime) -> str:
    return stamp.astimezone(CHICAGO).date().isoformat()


def _finding_known_by(row: dict[str, Any], as_of: datetime) -> bool:
    """True only when every stamp on the finding is readable and at or before as_of."""
    for key in FINDING_CLOCK_KEYS:
        value = row.get(key)
        if value is None or value == "":
            continue
        day = _date_only(value)
        if day is not None:
            if day > local_date(as_of):
                return False
            continue
        stamp = parse_aware_timestamp(value)
        if stamp is None or stamp > as_of:
            return False
    return True


def _latest_floor_rows(
    rows: list[dict[str, Any]] | None,
    *,
    as_of: datetime | None,
) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    if as_of is None:
        return latest
    cutoff = str(knowable_day(as_of))
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        ticker = _ticker(row.get("ticker"))
        screen_date = _date_only(row.get("screen_date"))
        if not ticker or screen_date is None or screen_date > cutoff:
            continue
        current = latest.get(ticker)
        if current is None or screen_date > str(current.get("screen_date")):
            latest[ticker] = row
    return latest


def _findings_by_ticker(
    rows: list[dict[str, Any]] | None,
    *,
    as_of: datetime | None,
) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    if as_of is None:
        return grouped
    cutoff = str(knowable_day(as_of))
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        ticker = _ticker(row.get("ticker"))
        source = _research_thesis_source(row)
        if not ticker or source is None or not _finding_known_by(row, as_of) or not known_by(row, cutoff, *FINDING_CLOCK_KEYS):
            continue
        grouped.setdefault(ticker, []).append(row)
    return grouped


def build_sourced_thesis(
    *,
    filing_event: dict[str, Any] | None = None,
    floor_row: dict[str, Any] | None = None,
    research_findings: list[dict[str, Any]] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Build a thesis only from stored, cited evidence. Never falls back to template text."""
    sources: list[dict[str, Any]] = []
    filing = _filing_thesis_source(filing_event)
    if filing is not None:
        sources.append(filing)
    floor = _floor_thesis_source(floor_row)
    if floor is not None:
        sources.append(floor)
    for row in research_findings or []:
        found = _research_thesis_source(row)
        if found is not None:
            sources.append(found)
    if not sources:
        return NO_SOURCED_THESIS, []
    return " ".join(str(source["line"]) for source in sources), sources


def _filing_evidence(event: dict[str, Any] | None, *, ticker_had_event: bool, missing: str) -> str:
    if event is not None:
        return short_event_summary(event) or "Filing event stored."
    if ticker_had_event:
        return UNVERIFIED_FILING_EVIDENCE
    return missing


def _review_due(
    record: dict[str, Any] | None,
    scan_at: str | None,
    filing_available_at: datetime | None,
) -> bool:
    if record is None:
        return True
    decided = parse_aware_timestamp(record.get("created_at"))
    if decided is None:
        return True
    scan_stamp = parse_aware_timestamp(scan_at) if scan_at else None
    if scan_at and scan_stamp is None:
        return True
    if scan_stamp is not None and scan_stamp > decided:
        return True
    if filing_available_at is not None and filing_available_at > decided:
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
    filing_available_at: datetime | None = None,
    thesis_sources: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "id": item_id,
        "ticker": ticker,
        "kind": kind,
        "market_change": market_change,
        "thesis": thesis,
        "thesis_sources": list(thesis_sources or []),
        "thesis_sourced": bool(thesis_sources),
        "evidence": evidence,
        "risk_challenge": risk_challenge,
        "href": href,
        "company_href": f"/?screen=research&section=company&ticker={ticker}",
        "pending_href": "/?screen=operations&section=pending",
        "scan_at": scan_at,
        "event_date": event_date,
        "filing_available_at": _utc_iso(filing_available_at) if filing_available_at is not None else None,
        "last_decision": record,
        "review_due": _review_due(record, scan_at, filing_available_at),
        "places_order": False,
    }


def _unknown_readiness(*, reason: str, missing_fields: list[str] | None = None) -> dict[str, Any]:
    missing = list(missing_fields or [])
    return {
        "status": "unknown",
        "complete": False,
        "ready": False,
        "thesis_status": "unknown",
        "missing_fields": missing,
        "defects": [reason] if reason else [],
        "catalyst": None,
        "conviction": None,
        "trade_instruction": None,
        "sends_decision": False,
        "places_order": False,
    }


def _annotate_evidence(
    items: list[dict[str, Any]],
    *,
    as_of: datetime | None,
    filing_events: list[dict[str, Any]],
) -> dict[str, Any]:
    payload = {
        "status": "unknown",
        "ready": False,
        "as_of": _utc_iso(as_of) if as_of is not None else None,
        "as_of_valid": as_of is not None,
        "sends_decision": False,
        "places_order": False,
        "conviction": None,
        "alpha_rank": None,
        "promotion": False,
    }
    if as_of is None:
        for item in items:
            item["evidence_readiness"] = _unknown_readiness(
                reason="as_of_missing_or_not_timezone_aware",
                missing_fields=["as_of"],
            )
        payload["status"] = "as_of_invalid"
        return payload
    try:
        from core.decision_evidence import assess_decision_evidence, project_inbox_item
    except ImportError:
        for item in items:
            item["evidence_readiness"] = _unknown_readiness(reason="evidence_checker_unavailable")
        payload["status"] = "unknown"
        return payload

    assessment = assess_decision_evidence(
        [],
        as_of=_utc_iso(as_of),
        inbox_items=items,
        filing_events=filing_events,
    )
    projected_rows = list_or_empty(assessment.get("projected_inbox"))
    by_id: dict[str, dict[str, Any]] = {}
    for row in projected_rows:
        if not isinstance(row, dict):
            continue
        projected = dict_or_empty(row.get("projected"))
        inspection = dict_or_empty(row.get("inspection"))
        claim_id = _text(projected.get("claim_id") or projected.get("id"))
        if claim_id:
            by_id[claim_id] = inspection
    for item in items:
        projected = project_inbox_item(item)
        inspection = by_id.get(_text(item.get("id"))) or {}
        missing = list_or_empty(inspection.get("missing_fields"))
        defects = list_or_empty(inspection.get("defects"))
        ready = inspection.get("ready") is True
        item["evidence_readiness"] = {
            "status": "ready" if ready else "unknown",
            "complete": inspection.get("complete") is True,
            "ready": ready,
            "thesis_status": "unknown" if missing or not ready else "complete",
            "missing_fields": list(missing),
            "defects": list(defects),
            "projected_fields": sorted(key for key in projected if key != "runtime_shape"),
            "catalyst": None,
            "conviction": None,
            "trade_instruction": None,
            "sends_decision": False,
            "places_order": False,
        }
        if missing:
            item["evidence_readiness"]["thesis_status"] = "unknown"
            item["evidence_readiness"]["status"] = "unknown"
    payload["status"] = _text(assessment.get("status")) or "not_ready"
    payload["ready"] = False
    payload["as_of_valid"] = assessment.get("as_of_valid") is True
    return payload


def build_decision_inbox(
    *,
    last_scan: dict[str, Any] | None = None,
    portfolio: dict[str, Any] | None = None,
    pending: list[dict[str, Any]] | None = None,
    events: list[dict[str, Any]] | None = None,
    health: dict[str, Any] | None = None,
    heatmap: dict[str, Any] | None = None,
    records: list[dict[str, Any]] | None = None,
    as_of: Any = None,
    floor_screens: list[dict[str, Any]] | None = None,
    research_findings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    evaluated_at = parse_aware_timestamp(as_of) if as_of is not None else datetime.now(timezone.utc)
    scan = dict_or_empty(last_scan)
    if _after(scan.get("at") or scan.get("scan_completed_at"), evaluated_at):
        scan = {}
    records = [
        row for row in records or [] if isinstance(row, dict) and not _after(row.get("created_at"), evaluated_at)
    ]
    pending = [
        row for row in pending or [] if isinstance(row, dict) and not _after(row.get("created_at"), evaluated_at)
    ]
    book = dict_or_empty(portfolio)
    health_payload = dict_or_empty(health)
    heat = dict_or_empty(heatmap)
    if _after(heat.get("as_of"), evaluated_at):
        heat = {}
    scan_at = _text(scan.get("at") or scan.get("scan_completed_at")) or None
    scan_as_of = parse_aware_timestamp(scan_at) if scan_at else None
    evidence_as_of = evaluated_at if as_of is not None else scan_as_of
    quote_now = as_of if as_of is not None else None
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
    latest = _latest_by_ticker(records)
    items: list[dict[str, Any]] = []
    seen: set[str] = set()

    heat_rows = list_or_empty(heat.get("rows"))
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

    quote_stale = quote_clock_stale(health_payload, now=quote_now)
    health_state = _text(health_payload.get("connection_state") or health_payload.get("freshness")) or "Unknown"
    if quote_stale is True:
        risk_base = f"Quote health is stale or failed ({health_state})."
    elif quote_stale is None:
        risk_base = f"Health probe {health_state}."
    else:
        risk_base = f"Health probe {health_state}."

    event_by_ticker, event_tickers = _select_verified_events(events, as_of=evidence_as_of)
    floor_by_ticker = _latest_floor_rows(floor_screens, as_of=evidence_as_of)
    findings_by_ticker = _findings_by_ticker(research_findings, as_of=evidence_as_of)
    attached_events = list(event_by_ticker.values())

    for row in pending:
        ticker = _ticker(row.get("ticker") or row.get("symbol"))
        if not ticker or ticker in seen:
            continue
        status = _text(row.get("status") or row.get("state")).lower()
        if status and status not in {"pending", "queued", "staged", "open"}:
            continue
        seen.add(ticker)
        pending_event = event_by_ticker.get(ticker)
        pending_thesis, pending_sources = build_sourced_thesis(
            filing_event=pending_event,
            floor_row=floor_by_ticker.get(ticker),
            research_findings=findings_by_ticker.get(ticker),
        )
        items.append(
            _item(
                item_id=f"pending-{ticker}",
                ticker=ticker,
                kind="pending",
                market_change=market_change,
                thesis=pending_thesis,
                thesis_sources=pending_sources,
                evidence=f"Pending status {status or 'pending'}.",
                risk_challenge=f"{risk_base} Approval stays on the Today queue. This inbox does not place an order.",
                href="/?screen=operations&section=pending",
                scan_at=scan_at,
                event_date=_text((pending_event or {}).get("event_date")) or None,
                record=latest.get(ticker),
                filing_available_at=_filing_available_at(pending_event),
            )
        )

    attached_events = list(event_by_ticker.values())

    for ticker in holdings:
        if ticker in seen:
            continue
        seen.add(ticker)
        event = event_by_ticker.get(ticker)
        filing_available_at = _filing_available_at(event)
        event_date = _text((event or {}).get("event_date")) or None
        holding_thesis, holding_sources = build_sourced_thesis(
            filing_event=event,
            floor_row=floor_by_ticker.get(ticker),
            research_findings=findings_by_ticker.get(ticker),
        )
        items.append(
            _item(
                item_id=f"holding-{ticker}",
                ticker=ticker,
                kind="holding",
                market_change=market_change,
                thesis=holding_thesis,
                thesis_sources=holding_sources,
                evidence=_filing_evidence(
                    event,
                    ticker_had_event=ticker in event_tickers,
                    missing="No stored filing event for this holding.",
                ),
                risk_challenge=f"{risk_base} Confirm the holding thesis before any queue action.",
                href=f"/?screen=research&section=company&ticker={ticker}",
                scan_at=scan_at,
                event_date=event_date,
                record=latest.get(ticker),
                filing_available_at=filing_available_at,
            )
        )

    for row in scan_rows:
        ticker = _ticker(row.get("ticker") or row.get("symbol"))
        if not ticker or ticker in seen:
            continue
        seen.add(ticker)
        event = event_by_ticker.get(ticker)
        filing_available_at = _filing_available_at(event)
        event_date = _text((event or {}).get("event_date")) or None
        score = row.get("signal_score")
        filing_text = _filing_evidence(
            event,
            ticker_had_event=ticker in event_tickers,
            missing="No stored filing event.",
        )
        candidate_thesis, candidate_sources = build_sourced_thesis(
            filing_event=event,
            floor_row=floor_by_ticker.get(ticker),
            research_findings=findings_by_ticker.get(ticker),
        )
        items.append(
            _item(
                item_id=f"candidate-{ticker}",
                ticker=ticker,
                kind="candidate",
                market_change=market_change,
                thesis=candidate_thesis,
                thesis_sources=candidate_sources,
                evidence=(
                    (f"Stored signal score {score}." if score is not None else "Signal score is Unknown.")
                    + f" {filing_text}"
                ),
                risk_challenge=f"{risk_base} Open the company file and challenge the thesis before any queue action.",
                href=f"/?screen=research&section=company&ticker={ticker}",
                scan_at=scan_at,
                event_date=event_date,
                record=latest.get(ticker),
                filing_available_at=filing_available_at,
            )
        )

    evidence_assessment = _annotate_evidence(items, as_of=evidence_as_of, filing_events=attached_events)
    due = [item for item in items if item.get("review_due")]
    shown = items[:MAX_ITEMS]
    due_shown = [item for item in shown if item.get("review_due")]
    return {
        "read_only": False,
        "places_order": False,
        "sends_decision": False,
        "scan_at": scan_at,
        "quote_clock_stale": quote_stale,
        "headline": (
            f"{len(due)} inbox item{'s' if len(due) != 1 else ''} need review."
            if due
            else (
                "No measured inbox items are stored."
                if not items
                else "Recorded decisions are current versus stored clocks."
            )
        ),
        "items": shown,
        "item_count": len(items),
        "items_shown": len(shown),
        "items_capped": len(items) > MAX_ITEMS,
        "review_due_count": len(due),
        "review_due_count_shown": len(due_shown),
        "records": list(reversed(records))[:20],
        "evidence_assessment": evidence_assessment,
        "limitations": [
            "Human records do not approve, reject, or place orders.",
            "Missing scan, filing, or health clocks stay null.",
            "Plugin LIVE stays regime_v2_only.",
            "Inbox theses cite stored evidence only: a verified filing accession and section, a floor-screen value, or a stored research finding, each with its date.",
            "Items without stored evidence show 'no sourced thesis yet'. Missing catalyst, horizon, and falsifier stay Unknown.",
            "A stored filing date is not a verified availability or release clock.",
            "Review-due uses timezone-aware chronology. Date-only filing dates do not reopen a decision.",
            "Item rows are capped for display. item_count and review_due_count report totals.",
        ],
        "provenance": {
            "kind": "derived",
            "source": "last scan, portfolio, pending queue, filing intel, health, decision records",
            "as_of": _utc_iso(evidence_as_of) if evidence_as_of is not None else scan_at,
            "note": "Inbox rows use stored clocks only. This is not a live quote tape.",
        },
    }
