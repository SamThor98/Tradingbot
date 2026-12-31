"""Reconcile reported quarterly net income to the original 10-Q/10-K filings.

Research-only and read-only. One generic engine serves every reviewed ticker;
everything issuer-specific (which statement line, which XBRL tag, which
filings) lives in a small reviewed pin file.

For each quarter the engine compares two independent readings of one fact:

* ``statement_value``: the amount printed on the income statement of the
  original filing.
* ``companyfacts_value``: the amount SEC companyfacts reports for the same
  accession, tag, and period.

Equal readings are ``reconciled``. Different readings are a ``mismatch`` and no
value is served. A statement amount counts only when its filing was fetched and
hashed. A pin without original filing text can only be ``xbrl_only``.
Q4 is the annual amount minus the first three quarters, and only when those
three quarters add up to the nine-month amount printed in the Q3 filing.

Pins are loaded from ``TRADINGBOT_CIO_RECONCILED_NET_INCOME_DIR`` or, by
default, ``core/pins/reconciled_net_income``. A missing, altered, or malformed
pin closes the view with an explicit reason. No network, no ``.env``, no writes.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any

from core.point_in_time import known_by

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_reconciled_net_income_v1"
PIN_SCHEMA_ID = "reconciled_net_income_pin_v1"
PIN_DIR_ENV = "TRADINGBOT_CIO_RECONCILED_NET_INCOME_DIR"
DEFAULT_PIN_DIR = Path(__file__).resolve().parent / "pins" / "reconciled_net_income"
MAX_PIN_BYTES = 256_000
REVIEWED_AS_OF = "2026-12-29"

# Ticker -> SHA-256 of the reviewed pin content (see pin_content_sha256).
REVIEWED_PINS: dict[str, str] = {
    "CAT": "a0e79d7417726ebc374eda79a9898d0d9c3b0ab8eef2dceeffac999c7b7417aa",
    "AVGO": "b59f3e27c789343759e1ba10c08a93c6c603c20e96bcb65a8ca0bd0338247f7b",
    "WMT": "250508f05c98ca424c891dda898d9dafa924e32aab340c890e7209f6b2c94666",
    "CVX": "682308e260a6cbbe4530c8fe9821abff34ca2331b9962d715b64a0b51d717efa",
}

RECONCILED = "reconciled"
XBRL_ONLY = "xbrl_only"
MISMATCH = "mismatch"
UNAVAILABLE = "unavailable"

Q4_RULE = "annual_minus_first_three_quarters"
NO_STATEMENT_TEXT = "original_filing_text_not_available_locally"


class PinError(ValueError):
    """A pin is missing, altered, or malformed. The message is a public reason code."""


def pin_dir() -> Path:
    override = (os.environ.get(PIN_DIR_ENV) or "").strip()
    return Path(override) if override else DEFAULT_PIN_DIR


def pin_content_sha256(pin: Mapping[str, Any]) -> str:
    """Hash parsed content, so git line-ending conversion cannot break a pin."""
    canonical = json.dumps(pin, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def load_pin(ticker: str) -> dict[str, Any]:
    """Load one reviewed pin, or raise PinError with a public reason code."""
    expected = REVIEWED_PINS.get(ticker)
    if expected is None:
        raise PinError("ticker_not_reviewed")
    path = pin_dir() / f"{ticker.lower()}.v1.json"
    try:
        if not path.is_file():
            raise PinError("pin_missing")
        if path.stat().st_size > MAX_PIN_BYTES:
            raise PinError("pin_too_large")
        pin = json.loads(path.read_text(encoding="utf-8"))
    except PinError:
        raise
    except (OSError, ValueError) as exc:
        raise PinError("pin_unreadable") from exc
    if not isinstance(pin, dict):
        raise PinError("pin_unreadable")
    if pin_content_sha256(pin) != expected:
        raise PinError("pin_content_mismatch")
    return pin


def assemble_reconciled_net_income(ticker: str, as_of: str) -> dict[str, Any]:
    """Return the reconciled history for one ticker, or a closed payload."""
    if ticker not in REVIEWED_PINS:
        return closed_payload("ticker_not_reviewed", status="rejected", as_of=as_of)
    if as_of != REVIEWED_AS_OF:
        return closed_payload("as_of_not_reviewed_cutoff", status="invalid", ticker=ticker, as_of=as_of)
    try:
        pin = load_pin(ticker)
        if pin.get("ticker") != ticker or pin.get("as_of") != as_of:
            raise PinError("pin_identity_mismatch")
        return reconcile_pin(pin)
    except PinError as exc:
        LOG.warning("Reconciled net income closed for %s: %s", ticker, exc)
        return closed_payload(str(exc), status="unavailable", ticker=ticker, as_of=as_of)


def closed_payload(
    reason: str,
    *,
    status: str,
    ticker: str | None = None,
    as_of: str | None = None,
) -> dict[str, Any]:
    return {
        **_research_flags(),
        "ok": False,
        "status": status,
        "reason": reason,
        "ticker": ticker,
        "as_of": as_of,
        "reviewed_as_of": REVIEWED_AS_OF,
        "identity": None,
        "primary_line": None,
        "comparison_lines": [],
        "quarters": [],
        "quarter_count": 0,
        "counts": {RECONCILED: 0, XBRL_ONLY: 0, MISMATCH: 0, UNAVAILABLE: 0},
        "filings": [],
        "caveats": [],
        "provenance": None,
    }


def reconcile_pin(pin: Mapping[str, Any]) -> dict[str, Any]:
    """Pure reconciliation of one pin. Raises PinError when the pin is malformed."""
    filings, facts = _validated(pin)
    needs_statement = pin["statement_text_available"]
    primary, *comparisons = pin["lines"]
    quarters: list[dict[str, Any]] = []
    counts = {RECONCILED: 0, XBRL_ONLY: 0, MISMATCH: 0, UNAVAILABLE: 0}
    for spec in pin["quarters"]:
        points = {
            line["line_id"]: _quarter_point(line, spec, filings, facts, needs_statement=needs_statement)
            for line in pin["lines"]
        }
        net_income = points.pop(primary["line_id"])
        counts[net_income["status"]] += 1
        quarters.append(
            {
                "fiscal_year": spec["fiscal_year"],
                "fiscal_period": spec["fiscal_period"],
                "start": spec["start"],
                "end": spec["end"],
                "net_income": net_income,
                "comparisons": points,
            }
        )
    comparison_mismatch = any(
        point["status"] == MISMATCH for quarter in quarters for point in quarter["comparisons"].values()
    )
    status, reason = _overall(counts, len(quarters), comparison_mismatch=comparison_mismatch)
    return {
        **_research_flags(),
        "ok": status != UNAVAILABLE,
        "status": status,
        "reason": reason,
        "ticker": pin["ticker"],
        "as_of": pin["as_of"],
        "reviewed_as_of": REVIEWED_AS_OF,
        "identity": {"cik": pin["cik"], "entity_name": pin["entity_name"]},
        "primary_line": dict(primary),
        "comparison_lines": [dict(line) for line in comparisons],
        "quarters": quarters,
        "quarter_count": len(quarters),
        "counts": counts,
        "filings": [dict(filing) for filing in pin["filings"]],
        "caveats": list(pin["caveats"]),
        "provenance": {
            "pin_version": pin["version"],
            "pin_sha256": pin_content_sha256(pin),
            "companyfacts_member": pin["companyfacts"]["member"],
            "companyfacts_sha256": pin["companyfacts"]["sha256"],
            "statement_text_available": needs_statement,
        },
    }


def _research_flags() -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "read_only": True,
        "research_only": True,
        "vintage": "latest_vintage_non_pit",
        "pit_certified": False,
        "pit_eligible": False,
        "backtest_eligible": False,
        "promotion": False,
        "alpha": None,
        "recommendation": None,
    }


def _overall(counts: Mapping[str, int], total: int, *, comparison_mismatch: bool) -> tuple[str, str | None]:
    if counts[RECONCILED] == total:
        return ("partial", "comparison_line_differs") if comparison_mismatch else ("ok", None)
    if counts[RECONCILED] + counts[XBRL_ONLY] == 0:
        return UNAVAILABLE, "no_quarter_could_be_reconciled"
    if counts[MISMATCH]:
        return "partial", "filing_and_companyfacts_differ"
    if counts[UNAVAILABLE]:
        return "partial", "some_quarters_unavailable"
    return "partial", NO_STATEMENT_TEXT


FactKey = tuple[str, str, str, str]


def _quarter_point(
    line: Mapping[str, Any],
    spec: Mapping[str, Any],
    filings: Mapping[str, Mapping[str, Any]],
    facts: Mapping[FactKey, Mapping[str, Any]],
    *,
    needs_statement: bool,
) -> dict[str, Any]:
    def read(accession: str, start: str, end: str) -> dict[str, Any]:
        return _reading(line, accession, start, end, filings, facts, needs_statement=needs_statement)

    if spec["fiscal_period"] != "Q4":
        return {**read(spec["accession"], spec["start"], spec["end"]), "derived": False, "derivation": None}

    year_start = spec["fiscal_year_start"]
    legs = [read(leg["accession"], leg["start"], leg["end"]) for leg in spec["legs"]]
    annual = read(spec["accession"], year_start, spec["end"])
    third = spec["legs"][-1]
    nine_month = read(third["accession"], year_start, third["end"])
    parts = [annual, *legs, nine_month]

    status, reason, value = RECONCILED, None, None
    leg_sum: int | None = None
    if any(part["status"] == MISMATCH for part in parts):
        status, reason = MISMATCH, "q4_component_filing_and_companyfacts_differ"
    elif any(part["value"] is None for part in parts):
        status = UNAVAILABLE
        reason = next(part["reason"] for part in parts if part["value"] is None)
    else:
        leg_sum = sum(leg["value"] for leg in legs)
        if leg_sum != nine_month["value"]:
            status, reason = UNAVAILABLE, "first_three_quarters_do_not_match_nine_month_total"
        else:
            value = annual["value"] - leg_sum
            if any(part["status"] == XBRL_ONLY for part in parts):
                status, reason = XBRL_ONLY, NO_STATEMENT_TEXT
    return {
        "status": status,
        "reason": reason,
        "value": value,
        "unit": "USD",
        # A filer does not print Q4 on its own, so there is no single printed amount to show.
        "statement_value": None,
        "companyfacts_value": None,
        "difference": None,
        "citation": annual["citation"],
        "derived": True,
        "derivation": {
            "rule": Q4_RULE,
            "annual": annual,
            "quarters": legs,
            "nine_month": nine_month,
            "first_three_sum": leg_sum,
        },
    }


def _reading(
    line: Mapping[str, Any],
    accession: str,
    start: str,
    end: str,
    filings: Mapping[str, Mapping[str, Any]],
    facts: Mapping[FactKey, Mapping[str, Any]],
    *,
    needs_statement: bool,
) -> dict[str, Any]:
    fact = facts.get((line["line_id"], accession, start, end), {})
    statement = fact.get("statement_value")
    reported = fact.get("companyfacts_value")
    difference = statement - reported if statement is not None and reported is not None else None

    value: int | None = None
    if needs_statement and not filings[accession]["sha256"]:
        status, reason = UNAVAILABLE, "original_filing_not_fetched"
    elif difference == 0:
        status, reason, value = RECONCILED, None, statement
    elif difference is not None:
        status, reason = MISMATCH, "filing_and_companyfacts_differ"
    elif needs_statement and statement is None:
        status, reason = UNAVAILABLE, "line_not_printed_in_filing"
    elif reported is None:
        status, reason = UNAVAILABLE, "companyfacts_value_missing"
    else:
        status, reason, value = XBRL_ONLY, NO_STATEMENT_TEXT, reported
    return {
        "status": status,
        "reason": reason,
        "value": value,
        "unit": "USD",
        "statement_value": statement,
        "companyfacts_value": reported,
        "difference": difference,
        "citation": _citation(line, filings[accession], fact, start, end),
    }


def _citation(
    line: Mapping[str, Any],
    filing: Mapping[str, Any],
    fact: Mapping[str, Any],
    start: str,
    end: str,
) -> dict[str, Any]:
    section = fact.get("section")
    return {
        "accession": filing["accession"],
        "form": filing["form"],
        "section": section,
        "section_reason": None if section else "statement_section_not_verified",
        "caption": fact.get("caption"),
        "tag": line["tag"],
        "period": {"start": start, "end": end},
        "filed": filing["filed"],
        "accepted_at": filing["accepted_at"],
        "url": filing["url"],
        "document_sha256": filing["sha256"],
    }


def _validated(
    pin: Mapping[str, Any],
) -> tuple[dict[str, Mapping[str, Any]], dict[FactKey, Mapping[str, Any]]]:
    """Check structure and dates, then index filings and facts."""
    try:
        if pin["schema_id"] != PIN_SCHEMA_ID:
            raise PinError("pin_schema_invalid")
        cutoff = _iso(pin["as_of"])
        filings: dict[str, Mapping[str, Any]] = {}
        for filing in pin["filings"]:
            clocks = ("filed", "accepted_at") if filing["accepted_at"] else ("filed",)
            if not known_by(filing, cutoff.isoformat(), *clocks):
                raise PinError("filing_after_cutoff")
            if filing["accession"] in filings:
                raise PinError("pin_duplicate_filing")
            filings[filing["accession"]] = filing
        line_ids = [line["line_id"] for line in pin["lines"]]
        if not line_ids or line_ids[0] != "net_income" or len(set(line_ids)) != len(line_ids):
            raise PinError("pin_lines_invalid")
        has_text = pin["statement_text_available"]
        if type(has_text) is not bool:
            raise PinError("pin_schema_invalid")
        facts: dict[FactKey, Mapping[str, Any]] = {}
        for fact in pin["facts"]:
            key = (fact["line_id"], fact["accession"], fact["start"], fact["end"])
            if key in facts or fact["line_id"] not in line_ids or fact["accession"] not in filings:
                raise PinError("pin_facts_invalid")
            if _iso(fact["start"]) >= _iso(fact["end"]) or _iso(fact["end"]) > cutoff:
                raise PinError("pin_facts_invalid")
            for name in ("statement_value", "companyfacts_value"):
                if fact[name] is not None and type(fact[name]) is not int:
                    raise PinError("pin_facts_invalid")
            # A printed amount is evidence only with the place it was printed.
            if fact["statement_value"] is not None and not (has_text and fact["caption"] and fact["section"]):
                raise PinError("pin_facts_invalid")
            facts[key] = fact
        ends = [_iso(spec["end"]) for spec in pin["quarters"]]
        if not ends or ends != sorted(set(ends), reverse=True):
            raise PinError("pin_quarters_invalid")
        for spec in pin["quarters"]:
            used = [spec["accession"]]
            if spec["fiscal_period"] == "Q4":
                if len(spec["legs"]) != 3:
                    raise PinError("pin_quarters_invalid")
                used += [leg["accession"] for leg in spec["legs"]]
            if any(accession not in filings for accession in used):
                raise PinError("pin_quarters_invalid")
    except PinError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise PinError("pin_schema_invalid") from exc
    return filings, facts


def _iso(value: Any) -> date:
    return date.fromisoformat(value)
