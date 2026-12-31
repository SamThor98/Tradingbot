"""SEC company evidence: pure logic, source pins, and ASGI routes.

Every payload is synthetic and lives in tmp_path. No network, no .env, no DB.
"""

from __future__ import annotations

import hashlib
import json
import os
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import cio_company_sources as sources
from core import cio_company_views as views
from core.cio_company_evidence import (
    annual_cash_conversion,
    calendar_row,
    company_financing,
    company_profit_bridge,
    earnings_releases,
    visible_filings,
)
from webapp.routes import research_company_evidence as routes
from webapp.security import get_current_user

CIK = "0000000042"
TODAY = "2026-12-30"
AS_OF = "2026-12-29"
REVENUE = "RevenueFromContractWithCustomerExcludingAssessedTax"
OCF = "NetCashProvidedByUsedInOperatingActivities"
CAPEX = "PaymentsToAcquirePropertyPlantAndEquipment"

QUARTER_ENDS = [f"{year}-{end}" for year in (2023, 2024, 2025, 2026) for end in ("03-31", "06-30", "09-30", "12-31")][
    :-1
]  # 2026 Q4 has not been reported


def _accession(kind: int, index: int) -> str:
    return f"{kind:010d}-26-{index:06d}"


def _report_day(end: str) -> str:
    return (date.fromisoformat(end) + timedelta(days=30)).isoformat()


class Filer:
    """Builds matching submissions and companyfacts for one synthetic company."""

    def __init__(self) -> None:
        self.filings: list[dict[str, str]] = []
        self.facts: dict[str, list[dict[str, Any]]] = {}
        for index, end in enumerate(QUARTER_ENDS):
            self._quarter(index, end)

    def file(
        self, accession: str, form: str, day: str, *, items: str = "", report: str = "", at: str = "21:05:00"
    ) -> None:
        self.filings.append(
            {
                "accessionNumber": accession,
                "form": form,
                "items": items,
                "filingDate": day,
                "reportDate": report,
                "acceptanceDateTime": f"{day}T{at}.000Z",
            }
        )

    def fact(self, tag: str, value: Any, index: int, *, end: str, start: str | None = None) -> None:
        """A fact as reported in the periodic filing for quarter ``index``."""
        row = {
            "end": end,
            "val": value,
            "accn": _accession(1, index),
            "form": "10-K" if QUARTER_ENDS[index].endswith("12-31") else "10-Q",
            "filed": _report_day(QUARTER_ENDS[index]),
        }
        if start:
            row["start"] = start
        self.facts.setdefault(tag, []).append(row)

    def drop(self, tag: str, index: int) -> None:
        self.facts[tag] = [row for row in self.facts[tag] if row["accn"] != _accession(1, index)]

    @staticmethod
    def revenue(index: int) -> int:
        return 1000 + 100 * (index // 4)

    @staticmethod
    def income(index: int) -> int:
        return 200 + 40 * (index // 4)

    def _quarter(self, index: int, end: str) -> None:
        year, position, day = end[:4], index % 4, _report_day(end)
        annual = position == 3
        self.file(_accession(2, index), "8-K", day, items="2.02,9.01", at="20:30:00")
        self.file(_accession(1, index), "10-K" if annual else "10-Q", day, report=end, at="21:05:00")
        year_start = f"{year}-01-01"
        quarter_start = [year_start, f"{year}-04-01", f"{year}-07-01", f"{year}-10-01"][position]
        for tag, value in ((REVENUE, self.revenue(index)), ("OperatingIncomeLoss", self.income(index))):
            if annual:
                self.fact(tag, value * 4, index, start=year_start, end=end)
                continue
            self.fact(tag, value, index, start=quarter_start, end=end)
            if position:
                self.fact(tag, value * (position + 1), index, start=year_start, end=end)
        for tag, value in ((OCF, 300), (CAPEX, 100), ("ProceedsFromIssuanceOfLongTermDebt", 50)):
            self.fact(tag, value * (position + 1), index, start=year_start, end=end)
        if annual:
            self.fact("NetIncomeLoss", 600, index, start=year_start, end=end)
        for tag, value in (
            ("CashAndCashEquivalentsAtCarryingValue", 500),
            ("LongTermDebtCurrent", 100),
            ("LongTermDebtNoncurrent", 700),
            ("LongTermDebt", 800),
            ("StockholdersEquity", 1600),
        ):
            self.fact(tag, value, index, end=end)

    def submissions(self) -> dict[str, Any]:
        rows = sorted(self.filings, key=lambda row: row["acceptanceDateTime"], reverse=True)
        keys = ("accessionNumber", "form", "items", "filingDate", "reportDate", "acceptanceDateTime")
        return {
            "cik": CIK,
            "tickers": ["TEST"],
            "filings": {"recent": {key: [row[key] for row in rows] for key in keys}, "files": []},
        }

    def companyfacts(self) -> dict[str, Any]:
        return {
            "cik": int(CIK),
            "facts": {"us-gaap": {tag: {"units": {"USD": rows}} for tag, rows in self.facts.items()}},
        }


@pytest.fixture
def filer() -> Filer:
    return Filer()


def _bridge(filer: Filer, as_of: str = AS_OF, **kwargs: Any) -> dict[str, Any]:
    return company_profit_bridge(filer.submissions(), filer.companyfacts(), as_of, **kwargs)


def _annual(filer: Filer, as_of: str = AS_OF) -> dict[str, Any]:
    return annual_cash_conversion(filer.submissions(), filer.companyfacts(), as_of)


def _financing(filer: Filer, as_of: str = AS_OF) -> dict[str, Any]:
    return company_financing(filer.submissions(), filer.companyfacts(), as_of)


# --- calendar ---------------------------------------------------------------


def test_calendar_estimates_window_from_last_years_same_quarter(filer: Filer) -> None:
    row = calendar_row(filer.submissions(), as_of=AS_OF, through=AS_OF)
    window = row["next_window"]
    # 2025 Q4 was released 2026-01-30; 364 days later is 2027-01-29.
    assert window["status"] == "estimated"
    assert window["basis"]["anchor_release"] == "2026-01-30"
    assert (window["start"], window["expected"], window["end"]) == ("2027-01-26", "2027-01-29", "2027-02-01")
    assert row["releases"][0]["released_session"] == "after_close"


def test_calendar_session_uses_new_york_time(filer: Filer) -> None:
    filer.filings = [row for row in filer.filings if row["accessionNumber"] != _accession(2, 14)]
    filer.file(_accession(2, 14), "8-K", "2026-10-30", items="2.02", at="11:00:00")
    assert calendar_row(filer.submissions(), as_of=AS_OF, through=AS_OF)["releases"][0]["released_session"] == (
        "before_open"
    )


def test_calendar_uses_last_release_before_the_report(filer: Filer) -> None:
    filer.file(_accession(3, 1), "8-K", "2026-10-08", items="2.02")  # preliminary results
    releases, pending = earnings_releases(visible_filings(filer.submissions(), AS_OF))
    assert releases[0]["released_on"] == "2026-10-30"
    assert pending is None


def test_calendar_reports_unknown_instead_of_guessing(filer: Filer) -> None:
    def reason(as_of: str = AS_OF, through: str = AS_OF) -> str:
        return calendar_row(filer.submissions(), as_of=as_of, through=through)["next_window"]["reason"]

    assert reason(as_of="2027-01-27") == "source_too_old_for_window"
    assert reason(as_of="2027-02-20", through="2027-02-20") == "expected_window_passed_without_release"
    filer.file(_accession(3, 1), "8-K", "2026-12-20", items="2.02")
    assert reason() == "newer_release_awaiting_periodic_report"
    filer.filings = [
        row for row in filer.filings if row["accessionNumber"] not in {_accession(3, 1), _accession(2, 12)}
    ]
    assert reason() == "release_history_incomplete"


def test_calendar_pending_release_carries_its_date_and_session(filer: Filer) -> None:
    filer.file(_accession(3, 1), "8-K", "2026-12-20", items="2.02", at="12:00:00")
    row = calendar_row(filer.submissions(), as_of=AS_OF, through=AS_OF)
    assert row["releases"][0]["released_on"] == "2026-10-30"
    assert (row["pending_release"]["released_on"], row["pending_release"]["released_session"]) == (
        "2026-12-20",
        "before_open",
    )


def test_calendar_keeps_the_estimate_when_the_source_is_one_day_behind(filer: Filer) -> None:
    def window(as_of: str, through: str) -> dict[str, Any]:
        return calendar_row(filer.submissions(), as_of=as_of, through=through)["next_window"]

    assert window("2027-01-27", "2027-01-26")["status"] == "estimated"
    assert window("2027-01-27", "2027-01-25")["reason"] == "source_too_old_for_window"
    stale = calendar_row(filer.submissions(), as_of="2026-12-31", through="2026-12-20")
    assert (stale["status"], stale["reason"], stale["next_window"]["reason"]) == (
        "partial",
        "source_behind_as_of",
        "source_too_old_for_window",
    )
    assert stale["next_window"]["status"] == "unknown"


# --- financing --------------------------------------------------------------


def test_financing_reports_balance_and_year_to_date_flows(filer: Filer) -> None:
    result = _financing(filer)
    row = result["rows"][0]
    flows = row["cash_flow_year_to_date"]
    assert result["status"] == "ok"
    assert (row["debt"]["value"], row["net_debt"]["value"], row["debt_to_equity"]) == (800, 300, 0.5)
    assert (flows["start"], flows["end"]) == ("2026-01-01", "2026-09-30")
    assert flows["debt_raised"]["value"] == 150
    assert flows["free_cash_flow"]["value"] == 600
    assert flows["stock_issued"] == {
        "status": "unknown",
        "value": None,
        "reason": "not_reported_in_filing",
        "concept": None,
    }


def test_financing_debt_that_does_not_add_up_is_unknown(filer: Filer) -> None:
    filer.drop("LongTermDebt", 14)
    filer.fact("LongTermDebt", 900, 14, end="2026-09-30")
    row = _financing(filer)["rows"][0]
    assert row["status"] == "partial"
    assert row["debt"]["reason"] == row["net_debt"]["reason"] == "debt_parts_do_not_add_up"
    assert row["debt_to_equity"] is None


def test_financing_does_not_double_count_commercial_paper(filer: Filer) -> None:
    filer.fact("CommercialPaper", 60, 14, end="2026-09-30")
    assert _financing(filer)["rows"][0]["debt"]["value"] == 860
    filer.fact("ShortTermBorrowings", 90, 14, end="2026-09-30")  # may already include the paper
    assert _financing(filer)["rows"][0]["debt"]["reason"] == "debt_parts_may_overlap"
    filer.fact("DebtCurrent", 250, 14, end="2026-09-30")  # 100 + 60 + 90 proves they are separate
    assert _financing(filer)["rows"][0]["debt"]["value"] == 950


def _amend(
    filer: Filer, tag: str, value: int, *, end: str, start: str | None = None, filed: str = "2026-12-01"
) -> None:
    """A different value for an already reported period, in a later 10-Q/A."""
    row = {"end": end, "val": value, "accn": _accession(5, 1), "form": "10-Q/A", "filed": filed}
    filer.facts[tag].append(row | ({"start": start} if start else {}))


@pytest.mark.parametrize(
    ("tag", "start", "key"),
    [
        ("CashAndCashEquivalentsAtCarryingValue", None, "cash"),
        ("LongTermDebtNoncurrent", None, "debt"),
        ("StockholdersEquity", None, "equity"),
        ("ProceedsFromIssuanceOfLongTermDebt", "2026-01-01", "debt_raised"),
        (OCF, "2026-01-01", "operating_cash_flow"),
    ],
)
def test_financing_marks_amended_amounts_unknown_once_visible(
    filer: Filer, tag: str, start: str | None, key: str
) -> None:
    _amend(filer, tag, 999, end="2026-09-30", start=start)

    def fact(as_of: str) -> dict[str, Any]:
        row = _financing(filer, as_of)["rows"][0]
        return row[key] if key in row else row["cash_flow_year_to_date"][key]

    assert fact("2026-11-30")["status"] == "measured"
    assert (fact(AS_OF)["value"], fact(AS_OF)["reason"]) == (None, "restated_in_later_filing")


def test_financing_lists_offering_filings_in_the_window(filer: Filer) -> None:
    filer.file(_accession(4, 1), "424B5", "2026-06-01")
    filer.file(_accession(4, 2), "S-3ASR", "2026-05-01")
    filer.file(_accession(4, 3), "8-K", "2026-04-01", items="2.03")
    filer.file(_accession(4, 4), "424B5", "2020-01-01")
    offerings = _financing(filer)["offerings"]
    assert offerings["count"] == 3
    assert offerings["counts_by_kind"] == {"prospectus": 1, "shelf_registration": 1, "debt_obligation": 1}
    assert _financing(filer, "2026-05-15")["offerings"]["count"] == 2


# --- profit bridge ----------------------------------------------------------


def test_bridge_splits_change_exactly_and_derives_q4(filer: Filer) -> None:
    result = _bridge(filer)
    rows = {row["period_end"]: row for row in result["rows"]}
    assert result["status"] == "ok"
    latest = rows["2026-09-30"]
    # Revenue 1200 -> 1300 at a 280/1200 margin; operating income 280 -> 320.
    assert latest["operating_income_change"] == 40
    assert latest["revenue_effect"] == 23
    assert latest["margin_effect"] == 17
    fourth = rows["2025-12-31"]
    assert fourth["fourth_quarter_derived"] is True
    assert fourth["revenue"]["value"] == 1200
    assert len(fourth["revenue"]["derived_from"]) == 2


def test_bridge_refuses_restated_prior_year(filer: Filer) -> None:
    filer.fact("OperatingIncomeLoss", 279, 14, start="2025-07-01", end="2025-09-30")
    row = _bridge(filer)["rows"][0]
    assert (row["status"], row["reason"]) == ("unknown", "operating_income_prior_period_restated")
    assert "revenue_effect" not in row


def test_bridge_marks_amended_quarters_unknown_once_visible(filer: Filer) -> None:
    def rows(as_of: str) -> dict[str, dict[str, Any]]:
        return {row["period_end"]: row for row in _bridge(filer, as_of)["rows"]}

    _amend(filer, "OperatingIncomeLoss", 250, start="2026-07-01", end="2026-09-30")
    assert rows("2026-11-30")["2026-09-30"]["status"] == "measured"
    assert rows(AS_OF)["2026-09-30"]["reason"] == "operating_income_restated_in_later_filing"


def test_bridge_marks_an_amended_prior_year_and_nine_months_unknown(filer: Filer) -> None:
    # The 2026 filings do not repeat either 2025 amount.
    _amend(filer, REVENUE, 1, start="2025-04-01", end="2025-06-30", filed="2025-12-01")
    _amend(filer, REVENUE, 2, start="2025-01-01", end="2025-09-30", filed="2025-12-01")
    rows = {row["period_end"]: row for row in _bridge(filer)["rows"]}
    assert rows["2026-06-30"]["reason"] == "revenue_prior_period_restated"
    assert rows["2025-12-31"]["reason"] == "revenue_restated_in_later_filing"


def test_bridge_tag_change_needs_a_matching_comparative(filer: Filer) -> None:
    filer.drop(REVENUE, 14)
    filer.fact("Revenues", 1300, 14, start="2026-07-01", end="2026-09-30")
    assert _bridge(filer)["rows"][0]["reason"] == "revenue_concept_changed_between_years"
    filer.fact("Revenues", 1200, 14, start="2025-07-01", end="2025-09-30")
    assert _bridge(filer)["rows"][0]["status"] == "measured"


def test_bridge_conflicting_revenue_tags_need_a_reviewed_concept(filer: Filer) -> None:
    for index in (10, 14):
        year = QUARTER_ENDS[index][:4]
        filer.fact("Revenues", 2000, index, start=f"{year}-07-01", end=f"{year}-09-30")
    assert _bridge(filer)["rows"][0]["reason"] == "revenue_related_tags_disagree"
    assert _bridge(filer, revenue_concept="Revenues")["rows"][0]["revenue"]["value"] == 2000


def test_bridge_never_substitutes_net_income(filer: Filer) -> None:
    del filer.facts["OperatingIncomeLoss"]
    result = _bridge(filer)
    assert (result["status"], result["reason"]) == ("unavailable", "operating_income_not_reported_in_filing")


@pytest.mark.parametrize("bad", [True, 1.5, float("nan"), "1300", None])
def test_non_integral_values_are_ignored(filer: Filer, bad: Any) -> None:
    filer.drop(REVENUE, 14)
    filer.fact(REVENUE, bad, 14, start="2026-07-01", end="2026-09-30")
    assert _bridge(filer)["rows"][0]["reason"] == "revenue_not_reported_in_filing"


# --- annual cash ------------------------------------------------------------


def test_annual_cash_uses_full_years_only(filer: Filer) -> None:
    result = _annual(filer)
    assert [row["period_end"] for row in result["rows"]] == ["2025-12-31", "2024-12-31", "2023-12-31"]
    row = result["rows"][0]
    assert (row["days"], row["operating_cash_flow"]["value"], row["free_cash_flow"]["value"]) == (365, 1200, 800)
    assert row["free_cash_flow_to_revenue"]["value"] == round(800 / 4800, 6)
    assert row["operating_cash_flow_to_net_income"]["value"] == 2.0


def test_annual_cash_marks_later_restatement_only_once_visible(filer: Filer) -> None:
    filer.fact(OCF, 999, 11, start="2024-01-01", end="2024-12-31")  # reprinted in the 2025 10-K
    before = {row["period_end"]: row for row in _annual(filer, "2025-12-31")["rows"]}
    after = {row["period_end"]: row for row in _annual(filer)["rows"]}
    assert before["2024-12-31"]["operating_cash_flow"]["value"] == 1200
    assert after["2024-12-31"]["operating_cash_flow"]["reason"] == "restated_in_later_filing"
    assert after["2024-12-31"]["free_cash_flow"]["value"] is None


def test_annual_ratio_to_a_loss_is_not_meaningful(filer: Filer) -> None:
    filer.drop("NetIncomeLoss", 11)
    filer.fact("NetIncomeLoss", -5, 11, start="2025-01-01", end="2025-12-31")
    row = _annual(filer)["rows"][0]
    assert row["operating_cash_flow_to_net_income"]["reason"] == "denominator_not_positive"


def test_as_of_hides_later_filings(filer: Filer) -> None:
    assert _bridge(filer, "2026-10-29")["rows"][0]["period_end"] == "2026-06-30"
    assert _bridge(filer, "2026-10-30")["rows"][0]["period_end"] == "2026-09-30"


# --- sources and routes -----------------------------------------------------


@pytest.fixture
def evidence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, filer: Filer) -> dict[str, Path]:
    """One pinned company on disk, reached only through the env overrides."""
    folder = tmp_path / "submissions"
    folder.mkdir()
    submissions = json.dumps(filer.submissions()).encode()
    facts = json.dumps(filer.companyfacts()).encode()
    path = folder / f"CIK{CIK}.json"
    path.write_bytes(submissions)
    archive = tmp_path / "companyfacts.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(f"CIK{CIK}.json", facts)
    pins = [sources.FilePin(hashlib.sha256(raw).hexdigest(), len(raw)) for raw in (submissions, facts)]
    company = sources.Company("TEST", CIK, "Test Co", "candidate", *pins)
    monkeypatch.setattr(sources, "COMPANIES", {"TEST": company})
    monkeypatch.setenv("TRADINGBOT_CIO_SEC_SUBMISSIONS_DIR", str(folder))
    monkeypatch.setenv("TRADINGBOT_CIO_COMPANYFACTS_ZIP", str(archive))
    monkeypatch.setenv("TRADINGBOT_CIO_FILING_INTEL_DIR", str(tmp_path / "filing_intel"))
    monkeypatch.setattr(views, "new_york_today", lambda: TODAY)
    return {"submissions": path, "zip": archive, "filing_intel": tmp_path / "filing_intel"}


@pytest.fixture
def operator() -> TestClient:
    app = FastAPI()
    app.include_router(routes.operator_router)
    app.dependency_overrides[routes._require_api_key_if_set] = lambda: {"actor": "test"}
    return TestClient(app)


COMPANY_PATHS = (routes.FINANCING_PATH, routes.BRIDGE_PATH, routes.ANNUAL_CASH_PATH)


def _data(client: TestClient, path: str) -> dict[str, Any]:
    response = client.get(path)
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    return body["data"]


@pytest.mark.parametrize("path", COMPANY_PATHS)
def test_company_routes_carry_as_of_and_research_flags(
    evidence: dict[str, Path], operator: TestClient, path: str
) -> None:
    data = _data(operator, f"{path}?ticker=test")
    assert data["status"] == "ok"
    assert data["as_of"] == data["source"]["through"] == AS_OF
    assert data["research_only"] is data["read_only"] is True
    assert data["promotion"] is data["pit_certified"] is data["backtest_eligible"] is False
    assert data["recommendation"] is None
    assert str(evidence["zip"].parent) not in json.dumps(data)


def test_calendar_and_universe_routes(evidence: dict[str, Path], operator: TestClient) -> None:
    calendar = _data(operator, routes.CALENDAR_PATH)
    assert (calendar["status"], calendar["as_of"], calendar["measured_count"]) == ("ok", TODAY, 1)
    assert calendar["rows"][0]["next_window"]["status"] == "estimated"
    assert [row["ticker"] for row in _data(operator, routes.UNIVERSE_PATH)["rows"]] == ["TEST"]


def test_calendar_marks_sources_that_end_before_as_of(evidence: dict[str, Path]) -> None:
    payload = views.build_calendar("2026-12-31", today="2026-12-31")
    assert (payload["status"], payload["reason"], payload["measured_count"]) == (
        "partial",
        "some_sources_behind_as_of",
        0,
    )
    row = payload["rows"][0]
    assert (row["status"], row["reason"], row["next_window"]["status"]) == (
        "partial",
        "source_behind_as_of",
        "unknown",
    )
    assert row["next_window"]["reason"] == "source_too_old_for_window"


@pytest.mark.parametrize(
    ("query", "status", "reason"),
    [
        ("ticker=NOPE", "invalid", "ticker_not_covered"),
        ("ticker=TEST&as_of=2026-1-1", "invalid", "invalid_as_of"),
        ("ticker=TEST&as_of=2027-01-01", "invalid", "as_of_in_future"),
        ("ticker=TEST&as_of=2026-12-30", "unavailable", "as_of_after_source_cutoff"),
        ("ticker=TEST&debug=1", "invalid", "unexpected_query_parameter"),
        ("ticker=TEST&ticker=TEST", "invalid", "unexpected_query_parameter"),
    ],
)
def test_bad_requests_close_with_a_reason(
    evidence: dict[str, Path], operator: TestClient, query: str, status: str, reason: str
) -> None:
    data = _data(operator, f"{routes.BRIDGE_PATH}?{query}")
    assert (data["status"], data["reason"], data["rows"]) == (status, reason, [])


@pytest.mark.parametrize(
    ("target", "action", "reason"),
    [
        ("submissions", "delete", "submissions_missing"),
        ("submissions", "change", "submissions_pin_mismatch"),
        ("zip", "delete", "companyfacts_missing"),
        ("zip", "change", "companyfacts_unreadable"),
    ],
)
def test_missing_or_changed_sources_fail_closed(
    evidence: dict[str, Path], operator: TestClient, target: str, action: str, reason: str
) -> None:
    if action == "delete":
        evidence[target].unlink()
    else:
        evidence[target].write_bytes(b"{}")
    for path in COMPANY_PATHS:
        data = _data(operator, f"{path}?ticker=TEST")
        assert (data["status"], data["reason"], data["rows"]) == ("unavailable", reason, [])
    if target == "submissions":
        calendar = _data(operator, routes.CALENDAR_PATH)
        assert (calendar["status"], calendar["rows"][0]["reason"]) == ("unavailable", reason)


def test_filing_intel_company_reads_cache_and_checks_identity(
    evidence: dict[str, Path], monkeypatch: pytest.MonkeyPatch, filer: Filer
) -> None:
    folder = evidence["filing_intel"] / "submissions"
    folder.mkdir(parents=True)
    path = folder / f"CIK{CIK}.json"
    path.write_text(json.dumps(filer.submissions()), encoding="utf-8")
    company = sources.Company("TEST", CIK, "Test Co", "filing_intel")
    source = sources.load_submissions(company)
    assert source.kind == sources.KIND_FILING_INTEL
    assert source.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(sources.EvidenceUnavailable, match="submissions_ticker_mismatch"):
        sources.load_submissions(sources.Company("OTHER", CIK, "Other", "filing_intel"))
    with pytest.raises(sources.EvidenceUnavailable, match="companyfacts_missing"):
        sources.load_facts(company)


@pytest.mark.parametrize(
    ("saved_at", "through"),
    [
        ("2026-12-29T10:38:00-05:00", "2026-12-28"),
        ("2026-12-29T21:59:00-05:00", "2026-12-28"),
        ("2026-12-29T22:00:00-05:00", "2026-12-29"),
        ("2026-07-02T01:00:00+00:00", "2026-06-30"),  # 9 PM July 1 in New York
    ],
)
def test_cached_file_covers_only_full_filing_days(
    evidence: dict[str, Path], filer: Filer, saved_at: str, through: str
) -> None:
    folder = evidence["filing_intel"] / "submissions"
    folder.mkdir(parents=True)
    path = folder / f"CIK{CIK}.json"
    path.write_text(json.dumps(filer.submissions()), encoding="utf-8")
    stamp = datetime.fromisoformat(saved_at).timestamp()
    os.utime(path, (stamp, stamp))
    assert sources.load_submissions(sources.Company("TEST", CIK, "Test Co", "filing_intel")).through == through


@pytest.mark.raw_auth
def test_operator_routes_require_the_api_key(evidence: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RENDER", "1")  # hosted branch: no local key file is read
    monkeypatch.setenv("WEB_API_KEY", "test-only-key")
    app = FastAPI()
    app.include_router(routes.operator_router)
    client = TestClient(app)
    for path in routes.VIEW_BY_PATH:
        assert client.get(f"{path}?ticker=TEST").status_code == 401
    assert client.get(routes.CALENDAR_PATH, headers={"X-API-Key": "test-only-key"}).status_code == 200


def test_tenant_routes_close_before_any_read(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("tenant route read a local source")

    for name in ("build_calendar", "build_company_view", "covered_companies"):
        monkeypatch.setattr(routes, name, forbidden)
    app = FastAPI()
    app.include_router(routes.tenant_router)
    assert TestClient(app).get(routes.CALENDAR_PATH).status_code in {401, 403}
    app.dependency_overrides[get_current_user] = lambda: object()
    client = TestClient(app)
    for path, view in routes.VIEW_BY_PATH.items():
        data = _data(client, path)
        assert (data["view"], data["status"], data["reason"]) == (view, "unavailable", "tenant_local_reads_forbidden")


def test_registry_is_well_formed() -> None:
    assert {"MSFT", "CAT", "AMZN", "AVGO", "AMD", "META", "GOOGL", "WMT"} <= set(sources.COMPANIES)
    for ticker, company in sources.COMPANIES.items():
        assert ticker == company.ticker
        assert len(company.cik) == 10 and company.cik.isdigit()
        assert company.pinned or company.group == "filing_intel"
