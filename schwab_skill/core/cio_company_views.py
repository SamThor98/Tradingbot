"""Load local SEC sources and build the CIO company-evidence payloads.

This is the only join between ``cio_company_sources`` (files) and
``cio_company_evidence`` (pure logic). A missing or unverified source closes the
view with its reason code; it never falls back to another company or period.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from datetime import datetime
from typing import Any

from core import cio_company_sources as sources
from core.cio_company_evidence import (
    BASE_CAVEATS,
    NEW_YORK,
    VIEW_ANNUAL_CASH,
    VIEW_BRIDGE,
    VIEW_CALENDAR,
    VIEW_FINANCING,
    annual_cash_conversion,
    calendar_row,
    company_financing,
    company_profit_bridge,
    envelope,
    parse_date,
)
from core.cio_company_sources import Company, EvidenceUnavailable, SourceFile

CALENDAR_CAVEATS = (
    BASE_CAVEATS[0],
    "Release dates are the New York acceptance dates of 8-K Item 2.02 filings.",
    "The next window is an estimate from last year's dates. The company has not confirmed it.",
)


def new_york_today() -> str:
    return datetime.now(NEW_YORK).date().isoformat()


def covered_companies() -> list[dict[str, Any]]:
    return [
        {"ticker": company.ticker, "name": company.name, "group": company.group, "reviewed_source": company.pinned}
        for company in sources.COMPANIES.values()
    ]


def _source(source: SourceFile) -> dict[str, Any]:
    return {"kind": source.kind, "sha256": source.sha256, "through": source.through}


def _as_of_problem(as_of: str | None, today: str) -> str | None:
    if as_of is None:
        return None
    if parse_date(as_of) is None:
        return "invalid_as_of"
    return "as_of_in_future" if as_of > today else None


def build_calendar(as_of: str | None = None, *, today: str | None = None) -> dict[str, Any]:
    """Earnings release history and next estimated window for every covered company."""
    now = today or new_york_today()
    problem = _as_of_problem(as_of, now)
    if problem:
        return envelope(VIEW_CALENDAR, status="invalid", reason=problem, as_of=None)
    cutoff = as_of or now
    rows: list[dict[str, Any]] = []
    for company in sources.COMPANIES.values():
        row: dict[str, Any] = {"ticker": company.ticker, "name": company.name, "group": company.group}
        try:
            source = sources.load_submissions(company)
        except EvidenceUnavailable as exc:
            row.update(
                status="unavailable",
                reason=exc.reason,
                next_window=None,
                releases=[],
                pending_release=None,
                source=None,
            )
        else:
            row.update(calendar_row(source.payload, as_of=cutoff, through=source.through), source=_source(source))
        rows.append(row)
    rows.sort(key=lambda row: ((row["next_window"] or {}).get("expected") or "9999", row["ticker"]))
    good = sum(1 for row in rows if row["status"] == "ok")
    usable = sum(1 for row in rows if row["status"] in {"ok", "partial"})
    if good == len(rows) and rows:
        status, reason = "ok", None
    elif usable:
        status, reason = "partial", "some_companies_unavailable" if usable < len(rows) else "some_sources_behind_as_of"
    else:
        status = "unavailable"
        reason = Counter(row["reason"] for row in rows).most_common(1)[0][0] if rows else "no_companies_covered"
    return envelope(
        VIEW_CALENDAR,
        status=status,
        reason=reason,
        as_of=cutoff,
        rows=rows,
        measured_count=good,
        company_count=len(rows),
        caveats=list(CALENDAR_CAVEATS),
    )


def _financing(company: Company, submissions: dict[str, Any], facts: dict[str, Any], as_of: str) -> dict[str, Any]:
    return company_financing(submissions, facts, as_of)


def _bridge(company: Company, submissions: dict[str, Any], facts: dict[str, Any], as_of: str) -> dict[str, Any]:
    return company_profit_bridge(submissions, facts, as_of, revenue_concept=company.revenue_concept)


def _annual(company: Company, submissions: dict[str, Any], facts: dict[str, Any], as_of: str) -> dict[str, Any]:
    return annual_cash_conversion(submissions, facts, as_of, revenue_concept=company.revenue_concept)


_BUILDERS: dict[str, Callable[[Company, dict[str, Any], dict[str, Any], str], dict[str, Any]]] = {
    VIEW_FINANCING: _financing,
    VIEW_BRIDGE: _bridge,
    VIEW_ANNUAL_CASH: _annual,
}


def build_company_view(view: str, ticker: str, as_of: str | None = None, *, today: str | None = None) -> dict[str, Any]:
    """One company view. ``as_of`` defaults to the last day both sources cover."""
    builder = _BUILDERS[view]
    company = sources.COMPANIES.get(ticker.strip().upper())
    if company is None:
        return envelope(view, status="invalid", reason="ticker_not_covered", as_of=None)
    identity = {"ticker": company.ticker, "name": company.name, "cik": company.cik, "group": company.group}
    problem = _as_of_problem(as_of, today or new_york_today())
    if problem:
        return envelope(view, status="invalid", reason=problem, as_of=None, **identity)
    try:
        submissions = sources.load_submissions(company)
        facts = sources.load_facts(company)
    except EvidenceUnavailable as exc:
        return envelope(view, status="unavailable", reason=exc.reason, as_of=as_of, **identity)
    through = min(submissions.through, facts.through)
    provenance = {"submissions": _source(submissions), "companyfacts": _source(facts), "through": through}
    if as_of is not None and as_of > through:
        return envelope(
            view,
            status="unavailable",
            reason="as_of_after_source_cutoff",
            as_of=as_of,
            source=provenance,
            **identity,
        )
    cutoff = as_of or through
    result = builder(company, submissions.payload, facts.payload, cutoff)
    return envelope(view, as_of=cutoff, source=provenance, **identity, **result)
