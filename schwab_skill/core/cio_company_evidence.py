"""Earnings dates, financing, profit bridge, and annual cash from SEC filings.

Pure logic over two SEC payloads: ``submissions`` (filing index) and
``companyfacts`` (XBRL facts). Research only: no network, no scoring, no orders.

Rules shared by every view:

* only filings filed and accepted on or before ``as_of`` are visible;
* a number must come from the original 10-Q or 10-K for its own period;
* missing, conflicting, or restated facts are reported as unknown with a reason.

The companyfacts archive holds the latest vintage, so nothing here is certified
point-in-time and nothing here may feed a backtest.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from fractions import Fraction
from typing import Any
from zoneinfo import ZoneInfo

from core.filing_intel.dilution import OFFERING_FORMS, SHELF_FORMS

NEW_YORK = ZoneInfo("America/New_York")
SCHEMA_ID = "research_company_evidence_v1"
VIEW_CALENDAR = "earnings_calendar"
VIEW_FINANCING = "company_financing"
VIEW_BRIDGE = "company_profit_bridge"
VIEW_ANNUAL_CASH = "annual_cash_conversion"

PERIODIC_FORMS = frozenset({"10-Q", "10-K"})
ACCESSION_RE = re.compile(r"^\d{10}-\d{2}-\d{6}$")
QUARTER_DAYS = (70, 110)
YEAR_DAYS = (350, 380)
YEAR_TO_DATE_MAX_DAYS = 290
MAX_QUARTERS = 8
MAX_YEARS = 5
OFFERING_LOOKBACK_DAYS = 1095
MAX_OFFERING_ROWS = 60
MIN_WINDOW_MARGIN_DAYS = 3
MAX_WINDOW_MARGIN_DAYS = 21

REVENUE_TAGS = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
)
OPERATING_INCOME_TAGS = ("OperatingIncomeLoss",)
NET_INCOME_TAGS = ("NetIncomeLoss",)
OPERATING_CASH_TAGS = ("NetCashProvidedByUsedInOperatingActivities",)
CAPEX_TAGS = ("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets")
CASH_TAGS = ("CashAndCashEquivalentsAtCarryingValue",)
PARENT_EQUITY_TAGS = ("StockholdersEquity",)
TOTAL_EQUITY_TAGS = ("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",)
LEASE_MIXED_DEBT_TAGS = (
    "LongTermDebtAndCapitalLeaseObligations",
    "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities",
)
# Payments and proceeds that a filer reports as positive amounts.
FINANCING_FLOW_TAGS: dict[str, tuple[str, ...]] = {
    "debt_raised": (
        "ProceedsFromIssuanceOfLongTermDebt",
        "ProceedsFromDebtNetOfIssuanceCosts",
        "ProceedsFromIssuanceOfDebt",
        "ProceedsFromIssuanceOfSeniorLongTermDebt",
        "ProceedsFromConvertibleNotesPayable",
    ),
    "debt_repaid": ("RepaymentsOfLongTermDebt", "RepaymentsOfDebt", "RepaymentsOfSeniorDebt"),
    "stock_issued": ("ProceedsFromIssuanceOfCommonStock",),
    "stock_repurchased": ("PaymentsForRepurchaseOfCommonStock",),
}
FINANCING_ITEMS = {"2.03": "debt_obligation", "3.02": "unregistered_equity"}

BASE_CAVEATS = (
    "Research only. Not a recommendation, forecast, or trading signal.",
    "SEC companyfacts is a latest-vintage archive, so these figures are not certified point-in-time.",
)


@dataclass(frozen=True)
class Filing:
    accession: str
    form: str
    items: tuple[str, ...]
    filed: str
    report_end: str | None
    accepted_at: str
    accepted: datetime  # New York time

    @property
    def accepted_date(self) -> date:
        return self.accepted.date()


def parse_date(value: Any) -> str | None:
    """Exact ``YYYY-MM-DD`` or None."""
    if not isinstance(value, str) or len(value) != 10:
        return None
    try:
        return value if date.fromisoformat(value).isoformat() == value else None
    except ValueError:
        return None


def _whole_usd(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def _days(start: str, end: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


def measured(value: int, *, concept: str | None = None, **extra: Any) -> dict[str, Any]:
    return {"status": "measured", "value": value, "reason": None, "concept": concept, **extra}


def unknown(reason: str) -> dict[str, Any]:
    return {"status": "unknown", "value": None, "reason": reason, "concept": None}


def envelope(
    view: str,
    *,
    status: str,
    reason: str | None,
    as_of: str | None,
    ticker: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """Response shell shared by measured and closed payloads."""
    return {
        "schema_id": SCHEMA_ID,
        "view": view,
        "status": status,
        "reason": reason,
        "as_of": as_of,
        "ticker": ticker,
        "rows": [],
        "research_only": True,
        "read_only": True,
        "promotion": False,
        "recommendation": None,
        "pit_certified": False,
        "backtest_eligible": False,
        "caveats": list(BASE_CAVEATS),
        **extra,
    }


def _coverage(rows: list[dict[str, Any]], empty_reason: str) -> tuple[str, str | None]:
    """Overall status for rows that each carry ``status`` and ``reason``."""
    good = sum(1 for row in rows if row["status"] == "measured")
    if rows and good == len(rows):
        return "ok", None
    if any(row["status"] in {"measured", "partial"} for row in rows):
        return "partial", "some_periods_unknown"
    if not rows:
        return "unavailable", empty_reason
    return "unavailable", Counter(str(row["reason"]) for row in rows).most_common(1)[0][0]


# --- filing index -----------------------------------------------------------


def visible_filings(submissions: dict[str, Any], as_of: str) -> list[Filing]:
    """Filings filed and accepted (New York date) on or before ``as_of``, newest first."""
    recent = (submissions.get("filings") or {}).get("recent") or {}
    names = ("accessionNumber", "form", "items", "filingDate", "reportDate", "acceptanceDateTime")
    columns = [recent.get(name) for name in names]
    if not all(isinstance(column, list) for column in columns) or len({len(c) for c in columns if c is not None}) != 1:
        return []
    cutoff = date.fromisoformat(as_of)
    rows: dict[str, Filing] = {}
    for accession, form, items, filed_raw, report_raw, accepted_raw in zip(*[c or [] for c in columns], strict=True):
        filed = parse_date(filed_raw)
        if filed is None or not ACCESSION_RE.fullmatch(str(accession)):
            continue
        try:
            accepted = datetime.fromisoformat(str(accepted_raw).replace("Z", "+00:00"))
        except ValueError:
            continue
        if accepted.tzinfo is None:
            continue
        accepted = accepted.astimezone(NEW_YORK)
        if filed > as_of or accepted.date() > cutoff:
            continue
        rows[str(accession)] = Filing(
            accession=str(accession),
            form=str(form or ""),
            items=tuple(part.strip() for part in str(items or "").split(",") if part.strip()),
            filed=filed,
            report_end=parse_date(report_raw),
            accepted_at=str(accepted_raw),
            accepted=accepted,
        )
    return sorted(rows.values(), key=lambda row: (row.accepted, row.accession), reverse=True)


def periodic_filings(filings: list[Filing], forms: frozenset[str] = PERIODIC_FORMS) -> list[Filing]:
    """Original 10-Q/10-K per period end, newest period first."""
    first: dict[str, Filing] = {}
    for filing in reversed(filings):
        if filing.form in forms and filing.report_end is not None:
            first.setdefault(filing.report_end, filing)
    return [first[end] for end in sorted(first, reverse=True)]


def _receipt(filing: Filing) -> dict[str, Any]:
    return {
        "accession": filing.accession,
        "form": filing.form,
        "filed": filing.filed,
        "accepted_at": filing.accepted_at,
    }


# --- XBRL facts -------------------------------------------------------------


def us_gaap(facts: dict[str, Any]) -> dict[str, Any]:
    node = (facts.get("facts") or {}).get("us-gaap")
    return node if isinstance(node, dict) else {}


def _usd_rows(gaap: dict[str, Any], tag: str) -> list[dict[str, Any]]:
    rows = ((gaap.get(tag) or {}).get("units") or {}).get("USD")
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def _reported(
    gaap: dict[str, Any],
    tag: str,
    filing: Filing,
    end: str,
    *,
    days: tuple[int, int] | None,
    start: str | None = None,
) -> list[tuple[str | None, int]]:
    """(start, value) pairs this filing reports for ``tag`` ending on ``end``.

    ``days`` is None for balance-sheet facts, else the allowed duration range.
    """
    found: set[tuple[str | None, int]] = set()
    for row in _usd_rows(gaap, tag):
        if row.get("accn") != filing.accession or row.get("form") != filing.form or row.get("end") != end:
            continue
        value = _whole_usd(row.get("val"))
        if value is None:
            continue
        if days is None:
            if "start" not in row:
                found.add((None, value))
            continue
        begin = parse_date(row.get("start"))
        if begin is None or (start is not None and begin != start):
            continue
        if days[0] <= _days(begin, end) <= days[1]:
            found.add((begin, value))
    return sorted(found, key=lambda item: (item[0] or "", item[1]))


def pick(
    gaap: dict[str, Any],
    tags: tuple[str, ...],
    filing: Filing,
    end: str,
    *,
    days: tuple[int, int] | None,
    start: str | None = None,
) -> dict[str, Any]:
    """One unambiguous value across equivalent tags, or unknown with a reason."""
    hits: list[tuple[str, str | None, int]] = []
    for tag in tags:
        rows = _reported(gaap, tag, filing, end, days=days, start=start)
        if len(rows) > 1:
            return unknown("conflicting_facts_in_filing")
        hits.extend((tag, begin, value) for begin, value in rows)
    if not hits:
        return unknown("not_reported_in_filing")
    if len({(begin, value) for _tag, begin, value in hits}) != 1:
        return unknown("related_tags_disagree")
    tag, begin, value = hits[0]
    return measured(value, concept=tag, start=begin, end=end)


def unless_restated(gaap: dict[str, Any], found: dict[str, Any], as_of: str) -> dict[str, Any]:
    """``found``, or unknown when a 10-Q/10-K filed by ``as_of`` reports another value for its period.

    A row with no filing date counts too, because it cannot be shown to be later.
    """
    if found["status"] != "measured":
        return found
    for row in _usd_rows(gaap, found["concept"]):
        if row.get("start") != found["start"] or row.get("end") != found["end"]:
            continue
        if not str(row.get("form") or "").startswith(("10-Q", "10-K")) or str(row.get("filed") or "") > as_of:
            continue
        if _whole_usd(row.get("val")) != found["value"]:
            return unknown("restated_in_later_filing")
    return found


def _revenue_tags(reviewed_concept: str | None) -> tuple[str, ...]:
    return (reviewed_concept,) if reviewed_concept else REVENUE_TAGS


# --- earnings calendar ------------------------------------------------------


def _session(accepted: datetime) -> str:
    clock = accepted.time()
    if clock < time(9, 30):
        return "before_open"
    return "after_close" if clock >= time(16, 0) else "during_session"


def earnings_releases(filings: list[Filing]) -> tuple[list[dict[str, Any]], Filing | None]:
    """Match each 10-Q/10-K to its Item 2.02 8-K. Also return a later unmatched release.

    Companies sometimes file preliminary results first, so the last Item 2.02
    filing before the periodic report is the one used.
    """
    announcements = [row for row in filings if row.form == "8-K" and "2.02" in row.items]
    periodic = periodic_filings(filings)
    rows: list[dict[str, Any]] = []
    for filing in periodic[: MAX_QUARTERS + 1]:
        period_end = date.fromisoformat(filing.report_end or filing.filed)
        latest = filing.accepted_date + timedelta(days=1)
        match = next((row for row in announcements if period_end < row.accepted_date <= latest), None)
        rows.append(
            {
                "period_end": filing.report_end,
                "report_form": filing.form,
                "report_filed": filing.filed,
                "report_accession": filing.accession,
                "released_on": match.accepted_date.isoformat() if match else None,
                "released_session": _session(match.accepted) if match else None,
                "release_accession": match.accession if match else None,
                "release_accepted_at": match.accepted_at if match else None,
                "reason": None if match else "no_item_2_02_filing_found",
            }
        )
    pending = None
    if periodic and announcements and announcements[0].accepted_date > periodic[0].accepted_date + timedelta(days=1):
        pending = announcements[0]
    return rows, pending


def _window_unknown(reason: str) -> dict[str, Any]:
    return {"status": "unknown", "reason": reason, "start": None, "end": None, "expected": None, "basis": None}


def next_release_window(
    releases: list[dict[str, Any]], pending: Filing | None, *, as_of: str, through: str
) -> dict[str, Any]:
    """Estimate the next release from last year's date for the same quarter.

    The width is the largest year-over-year shift this company has shown, so the
    window reflects its own history. It is an estimate, never a confirmed date.
    """
    if pending is not None:
        return _window_unknown("newer_release_awaiting_periodic_report")
    if len(releases) < 5:
        return _window_unknown("insufficient_release_history")
    recent = releases[:5]
    if any(row["released_on"] is None for row in recent):
        return _window_unknown("release_history_incomplete")
    ends = [row["period_end"] for row in recent]
    if any(not 80 <= _days(older, newer) <= 105 for newer, older in zip(ends, ends[1:], strict=False)):
        return _window_unknown("reporting_periods_not_consecutive")
    shifts = [
        abs(_days(older["released_on"], newer["released_on"]) - 364)
        for newer, older in zip(releases, releases[4:], strict=False)
        if newer["released_on"] and older["released_on"]
    ]
    margin = max(MIN_WINDOW_MARGIN_DAYS, *shifts)
    if margin > MAX_WINDOW_MARGIN_DAYS:
        return _window_unknown("release_dates_too_irregular")
    anchor = releases[3]
    expected = date.fromisoformat(anchor["released_on"]) + timedelta(days=364)
    start, end = expected - timedelta(days=margin), expected + timedelta(days=margin)
    today = date.fromisoformat(as_of)
    # A file saved today covers filings through yesterday, so a one-day gap is current.
    # A larger gap can hide a release that already happened, even before the window opens.
    if _days(through, as_of) > 1:
        return _window_unknown("source_too_old_for_window")
    if end < today:
        return _window_unknown("expected_window_passed_without_release")
    return {
        "status": "estimated",
        "reason": None,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "expected": expected.isoformat(),
        "basis": {
            "method": "same_quarter_last_year_plus_364_days",
            "anchor_release": anchor["released_on"],
            "anchor_period_end": anchor["period_end"],
            "margin_days": margin,
            "year_over_year_samples": len(shifts),
        },
    }


def calendar_row(submissions: dict[str, Any], *, as_of: str, through: str) -> dict[str, Any]:
    """Release history and next estimated window for one company."""
    filings = visible_filings(submissions, as_of)
    releases, pending = earnings_releases(filings)
    if not any(row["released_on"] for row in releases):
        return {
            "status": "unavailable",
            "reason": "no_earnings_releases_found",
            "next_window": _window_unknown("no_earnings_releases_found"),
            "releases": [],
            "pending_release": None,
        }
    stale = _days(through, as_of) > 1
    return {
        "status": "partial" if stale else "ok",
        "reason": "source_behind_as_of" if stale else None,
        "next_window": next_release_window(releases, pending, as_of=as_of, through=through),
        "releases": releases[:MAX_QUARTERS],
        "pending_release": {
            **_receipt(pending),
            "released_on": pending.accepted_date.isoformat(),
            "released_session": _session(pending.accepted),
        }
        if pending
        else None,
    }


# --- company financing ------------------------------------------------------


def total_debt(gaap: dict[str, Any], filing: Filing, end: str, as_of: str) -> dict[str, Any]:
    """Total debt only when the reported pieces add up without overlap."""
    restated = False

    def value(tag: str) -> int | None:
        nonlocal restated
        found = pick(gaap, (tag,), filing, end, days=None)
        restated = restated or unless_restated(gaap, found, as_of)["status"] != found["status"]
        return found["value"]

    total, current, noncurrent = (
        value("LongTermDebt"),
        value("LongTermDebtCurrent"),
        value("LongTermDebtNoncurrent"),
    )
    commercial, short_term, debt_current = (
        value("CommercialPaper"),
        value("ShortTermBorrowings"),
        value("DebtCurrent"),
    )
    if restated:
        return unknown("restated_in_later_filing")
    short = (commercial or 0) + (short_term or 0)
    if current is not None and noncurrent is not None:
        if total is not None and total != current + noncurrent:
            return unknown("debt_parts_do_not_add_up")
        if total is None and short_term is not None and short_term == current:
            return unknown("debt_parts_may_overlap")
        if debt_current is not None and debt_current != current + short:
            return unknown("debt_parts_may_overlap")
        # Commercial paper is usually part of short-term borrowings. Only the
        # current-debt total can show that a filer reports them side by side.
        if commercial and short_term and debt_current is None:
            return unknown("debt_parts_may_overlap")
        return measured(current + noncurrent + short, concept="LongTermDebtCurrent+LongTermDebtNoncurrent+short_term")
    others = (current, noncurrent, commercial, short_term, debt_current)
    lease_mixed = any(value(tag) is not None for tag in LEASE_MIXED_DEBT_TAGS)
    if total is not None and not lease_mixed and all(item is None for item in others):
        return measured(total, concept="LongTermDebt")
    return unknown("debt_total_not_identifiable")


def _cash_flows(gaap: dict[str, Any], filing: Filing, end: str, as_of: str) -> dict[str, Any]:
    """Cash flows for the fiscal year to date, exactly as the filing reports them."""
    annual = filing.form == "10-K"
    starts = {
        begin
        for tag in OPERATING_CASH_TAGS
        for begin, _value in _reported(
            gaap, tag, filing, end, days=YEAR_DAYS if annual else (QUARTER_DAYS[0], YEAR_TO_DATE_MAX_DAYS)
        )
        if begin is not None
    }
    keys = ("operating_cash_flow", "capex", *FINANCING_FLOW_TAGS)
    if not starts:
        missing = unknown("cash_flow_period_not_reported")
        return {"start": None, "end": end, "days": None, **{key: missing for key in keys}, "free_cash_flow": missing}
    start = min(starts)
    span = (_days(start, end), _days(start, end))
    flows: dict[str, Any] = {
        "operating_cash_flow": pick(gaap, OPERATING_CASH_TAGS, filing, end, days=span, start=start),
        "capex": pick(gaap, CAPEX_TAGS, filing, end, days=span, start=start),
    }
    for key, tags in FINANCING_FLOW_TAGS.items():
        flows[key] = pick(gaap, tags, filing, end, days=span, start=start)
    flows = {key: unless_restated(gaap, found, as_of) for key, found in flows.items()}
    for key in ("capex", *FINANCING_FLOW_TAGS):
        if flows[key]["status"] == "measured" and flows[key]["value"] < 0:
            flows[key] = unknown("unexpected_negative_amount")
    flows["free_cash_flow"] = _difference(flows["operating_cash_flow"], flows["capex"])
    return {"start": start, "end": end, "days": _days(start, end), **flows}


def _difference(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    for item in (left, right):
        if item["status"] != "measured":
            return unknown(item["reason"])
    return measured(left["value"] - right["value"])


def financing_row(gaap: dict[str, Any], filing: Filing, as_of: str) -> dict[str, Any]:
    end = filing.report_end or ""
    cash = unless_restated(gaap, pick(gaap, CASH_TAGS, filing, end, days=None), as_of)
    debt = total_debt(gaap, filing, end, as_of)
    equity = pick(gaap, PARENT_EQUITY_TAGS, filing, end, days=None)
    if equity["reason"] == "not_reported_in_filing":
        equity = pick(gaap, TOTAL_EQUITY_TAGS, filing, end, days=None)
    equity = unless_restated(gaap, equity, as_of)
    core = (cash, debt, equity)
    good = sum(1 for item in core if item["status"] == "measured")
    ratio = None
    if debt["value"] is not None and equity["value"] is not None and equity["value"] > 0:
        ratio = round(debt["value"] / equity["value"], 4)
    return {
        "status": "measured" if good == len(core) else "partial" if good else "unknown",
        "reason": next((item["reason"] for item in core if item["reason"]), None),
        "period_end": end,
        "cash": cash,
        "debt": debt,
        "net_debt": _difference(debt, cash),
        "equity": equity,
        "debt_to_equity": ratio,
        "cash_flow_year_to_date": _cash_flows(gaap, filing, end, as_of),
        "receipt": _receipt(filing),
    }


def offering_filings(submissions: dict[str, Any], filings: list[Filing], as_of: str) -> dict[str, Any]:
    """Shelf registrations, prospectuses, and financing 8-Ks from the last three years."""
    since = (date.fromisoformat(as_of) - timedelta(days=OFFERING_LOOKBACK_DAYS)).isoformat()
    rows = []
    for filing in filings:
        if filing.filed < since:
            continue
        kinds = [kind for item, kind in FINANCING_ITEMS.items() if filing.form == "8-K" and item in filing.items]
        if filing.form in SHELF_FORMS:
            kinds = ["shelf_registration"]
        elif filing.form in OFFERING_FORMS:
            kinds = ["prospectus"]
        if kinds:
            rows.append({**_receipt(filing), "kinds": kinds, "items": list(filing.items)})
    recent = (submissions.get("filings") or {}).get("recent") or {}
    oldest = min((day for day in recent.get("filingDate") or [] if parse_date(day)), default=None)
    older_files = bool((submissions.get("filings") or {}).get("files"))
    complete = oldest is not None and (oldest <= since or not older_files)
    return {
        "since": since if complete else oldest,
        "history_complete": complete,
        "count": len(rows),
        "counts_by_kind": dict(Counter(kind for row in rows for kind in row["kinds"])),
        "rows": rows[:MAX_OFFERING_ROWS],
        "rows_truncated": len(rows) > MAX_OFFERING_ROWS,
    }


def company_financing(submissions: dict[str, Any], facts: dict[str, Any], as_of: str) -> dict[str, Any]:
    filings = visible_filings(submissions, as_of)
    gaap = us_gaap(facts)
    rows = [financing_row(gaap, filing, as_of) for filing in periodic_filings(filings)[:MAX_QUARTERS]]
    status, reason = _coverage(rows, "no_periodic_filings_found")
    return {
        "status": status,
        "reason": reason,
        "rows": rows,
        "offerings": offering_filings(submissions, filings, as_of),
        "caveats": [
            *BASE_CAVEATS,
            "Cash-flow amounts cover the fiscal year to date, not a single quarter.",
            "A prospectus can cover debt or stock. The filing index does not say which, or how much was sold.",
            "Stock issued can include employee purchase plans.",
        ],
    }


# --- profit bridge ----------------------------------------------------------


def _quarter_value(
    gaap: dict[str, Any],
    tags: tuple[str, ...],
    filing: Filing,
    periodic: list[Filing],
    *,
    restated_by: str | None,
) -> dict[str, Any]:
    """Single-quarter value. Q4 is the 10-K year less the Q3 10-Q nine months.

    With ``restated_by``, an amount that a report filed by then changed is unknown.
    """

    def checked(found: dict[str, Any]) -> dict[str, Any]:
        return unless_restated(gaap, found, restated_by) if restated_by else found

    end = filing.report_end or ""
    if filing.form == "10-Q":
        return {**checked(pick(gaap, tags, filing, end, days=QUARTER_DAYS)), "derived": False}
    year = checked(pick(gaap, tags, filing, end, days=YEAR_DAYS))
    if year["status"] != "measured":
        return year
    prior = next(
        (
            row
            for row in periodic
            if row.form == "10-Q"
            and row.report_end
            and QUARTER_DAYS[0] <= _days(row.report_end, end) <= QUARTER_DAYS[1]
        ),
        None,
    )
    if prior is None or prior.report_end is None:
        return unknown("third_quarter_report_missing")
    nine = pick(
        gaap, (year["concept"],), prior, prior.report_end, days=(240, YEAR_TO_DATE_MAX_DAYS), start=year["start"]
    )
    if nine["status"] != "measured":
        return unknown("nine_month_amount_missing")
    if checked(nine)["status"] != "measured":
        return unknown("restated_in_later_filing")
    start = (date.fromisoformat(prior.report_end) + timedelta(days=1)).isoformat()
    return measured(
        year["value"] - nine["value"],
        concept=year["concept"],
        start=start,
        end=end,
        derived=True,
        derived_from=[filing.accession, prior.accession],
    )


def _same_basis(
    gaap: dict[str, Any],
    current: dict[str, Any],
    prior: dict[str, Any],
    filing: Filing,
    prior_filing: Filing,
) -> str | None:
    """Reason the two periods are not comparable, or None.

    The current filing repeats the prior-year figure. If it repeats a different
    number, the prior period was restated. If the tag changed, that repeated
    figure is what proves both tags mean the same line.
    """
    prior_end = prior_filing.report_end or ""
    days = QUARTER_DAYS if filing.form == "10-Q" else YEAR_DAYS
    original = pick(gaap, (prior["concept"],), prior_filing, prior_end, days=days)
    repeated = pick(gaap, (current["concept"],), filing, prior_end, days=days)
    if repeated["reason"] == "conflicting_facts_in_filing":
        return "prior_period_comparative_conflict"
    if repeated["status"] == "measured":
        return None if repeated["value"] == original["value"] else "prior_period_restated"
    return None if current["concept"] == prior["concept"] else "concept_changed_between_years"


def bridge_row(
    gaap: dict[str, Any], filing: Filing, periodic: list[Filing], revenue_tags: tuple[str, ...], as_of: str
) -> dict[str, Any]:
    end = filing.report_end or ""
    row: dict[str, Any] = {
        "status": "unknown",
        "reason": None,
        "period_end": end,
        "prior_period_end": None,
        "receipt": _receipt(filing),
        "prior_receipt": None,
    }
    prior_filing = next(
        (
            item
            for item in periodic
            if item.form == filing.form and item.report_end and 354 <= _days(item.report_end, end) <= 376
        ),
        None,
    )
    if prior_filing is None:
        return {**row, "reason": "prior_year_report_missing"}
    row["prior_period_end"] = prior_filing.report_end
    row["prior_receipt"] = _receipt(prior_filing)
    values: dict[str, dict[str, Any]] = {}
    for name, tags in (("revenue", revenue_tags), ("operating_income", OPERATING_INCOME_TAGS)):
        current = _quarter_value(gaap, tags, filing, periodic, restated_by=as_of)
        prior = _quarter_value(gaap, tags, prior_filing, periodic, restated_by=None)
        for item in (current, prior):
            if item["status"] != "measured":
                return {**row, "reason": f"{name}_{item['reason']}"}
        mismatch = _same_basis(gaap, current, prior, filing, prior_filing)
        if mismatch is None:
            # An amendment counts even when the current filing does not repeat the prior year.
            again = _quarter_value(gaap, tags, prior_filing, periodic, restated_by=as_of)
            mismatch = None if again["status"] == "measured" else "prior_period_restated"
        if mismatch:
            return {**row, "reason": f"{name}_{mismatch}"}
        values[name], values[f"prior_{name}"] = current, prior
    revenue, prior_revenue = values["revenue"]["value"], values["prior_revenue"]["value"]
    income, prior_income = values["operating_income"]["value"], values["prior_operating_income"]["value"]
    if revenue <= 0 or prior_revenue <= 0:
        return {**row, "reason": "revenue_not_positive"}
    change = income - prior_income
    prior_margin, margin = Fraction(prior_income, prior_revenue), Fraction(income, revenue)
    revenue_effect = round(Fraction(revenue - prior_revenue) * prior_margin)
    return {
        **row,
        "status": "measured",
        **values,
        "operating_income_change": change,
        "revenue_effect": revenue_effect,
        "margin_effect": change - revenue_effect,
        "revenue_growth_pct": round(float(Fraction(revenue - prior_revenue, prior_revenue) * 100), 2),
        "margin_pct": round(float(margin * 100), 2),
        "prior_margin_pct": round(float(prior_margin * 100), 2),
        "margin_change_bp": round(float((margin - prior_margin) * 10_000), 1),
        "fourth_quarter_derived": filing.form == "10-K",
    }


def company_profit_bridge(
    submissions: dict[str, Any], facts: dict[str, Any], as_of: str, *, revenue_concept: str | None = None
) -> dict[str, Any]:
    periodic = periodic_filings(visible_filings(submissions, as_of))
    gaap = us_gaap(facts)
    tags = _revenue_tags(revenue_concept)
    rows = [bridge_row(gaap, filing, periodic, tags, as_of) for filing in periodic[:MAX_QUARTERS]]
    status, reason = _coverage(rows, "no_periodic_filings_found")
    return {
        "status": status,
        "reason": reason,
        "rows": rows,
        "caveats": [
            *BASE_CAVEATS,
            "Operating income change = revenue change at last year's margin, plus margin change on this year's revenue.",
            "The split is arithmetic. It does not say what caused the change.",
            "Fourth quarters are the 10-K year less the nine months in the third-quarter 10-Q.",
        ],
    }


# --- annual cash conversion -------------------------------------------------


def _annual_value(
    gaap: dict[str, Any],
    tags: tuple[str, ...],
    filing: Filing,
    as_of: str,
    visible_accessions: set[str] | None = None,
) -> dict[str, Any]:
    """Original full-year value, unknown if a later 10-K reports a different one."""
    end = filing.report_end or ""
    found = pick(gaap, tags, filing, end, days=YEAR_DAYS)
    if found["status"] != "measured":
        return found
    for row in _usd_rows(gaap, found["concept"]):
        same_period = row.get("start") == found["start"] and row.get("end") == end
        accn = str(row.get("accn") or "")
        visible = accn in visible_accessions if visible_accessions is not None else str(row.get("filed") or "") <= as_of
        if same_period and str(row.get("form") or "").startswith("10-K") and visible:
            if _whole_usd(row.get("val")) != found["value"]:
                return unknown("restated_in_later_filing")
    return found


def _ratio(top: dict[str, Any], bottom: dict[str, Any]) -> dict[str, Any]:
    for item in (top, bottom):
        if item["status"] != "measured":
            return unknown(item["reason"])
    if bottom["value"] <= 0:
        return unknown("denominator_not_positive")
    return {**measured(0), "value": round(top["value"] / bottom["value"], 6)}


def annual_cash_row(
    gaap: dict[str, Any],
    filing: Filing,
    as_of: str,
    revenue_tags: tuple[str, ...],
    visible_accessions: set[str] | None = None,
) -> dict[str, Any]:
    cash = _annual_value(gaap, OPERATING_CASH_TAGS, filing, as_of, visible_accessions)
    capex = _annual_value(gaap, CAPEX_TAGS, filing, as_of, visible_accessions)
    if capex["status"] == "measured" and capex["value"] < 0:
        capex = unknown("unexpected_negative_amount")
    revenue = _annual_value(gaap, revenue_tags, filing, as_of, visible_accessions)
    income = _annual_value(gaap, NET_INCOME_TAGS, filing, as_of, visible_accessions)
    values = [cash, capex, revenue, income]
    starts = {item["start"] for item in values if item["status"] == "measured"}
    if len(starts) > 1:
        values = [unknown("fiscal_year_start_mismatch")] * 4
        starts = set()
    cash, capex, revenue, income = values
    free = _difference(cash, capex)
    good = sum(1 for item in values if item["status"] == "measured")
    start = next(iter(starts), None)
    return {
        "status": "measured" if good == len(values) else "partial" if good else "unknown",
        "reason": next((item["reason"] for item in values if item["reason"]), None),
        "period_start": start,
        "period_end": filing.report_end,
        "days": _days(start, filing.report_end) + 1 if start and filing.report_end else None,
        "operating_cash_flow": cash,
        "capex": capex,
        "free_cash_flow": free,
        "revenue": revenue,
        "net_income": income,
        "free_cash_flow_to_revenue": _ratio(free, revenue),
        "operating_cash_flow_to_net_income": _ratio(cash, income),
        "receipt": _receipt(filing),
    }


def annual_cash_conversion(
    submissions: dict[str, Any], facts: dict[str, Any], as_of: str, *, revenue_concept: str | None = None
) -> dict[str, Any]:
    visible = visible_filings(submissions, as_of)
    filings = periodic_filings(visible, frozenset({"10-K"}))[:MAX_YEARS]
    gaap = us_gaap(facts)
    accessions = {row.accession for row in visible}
    rows = [
        annual_cash_row(gaap, filing, as_of, _revenue_tags(revenue_concept), accessions) for filing in filings
    ]
    status, reason = _coverage(rows, "no_annual_reports_found")
    return {
        "status": status,
        "reason": reason,
        "rows": rows,
        "caveats": [
            *BASE_CAVEATS,
            "Full fiscal years from original 10-K filings only. No quarterly or trailing-twelve-month amounts.",
            "Free cash flow here is operating cash flow less tagged capital spending, not a company-reported measure.",
        ],
    }
