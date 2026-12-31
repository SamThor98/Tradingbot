"""Point-in-time integrity: a future-dated record must never appear.

Each test injects one record whose knowable-at clock is after the requested
cutoff and asserts that record is absent from the view. Hermetic: tmp_path
only, no network, no live DB, no .env, no writes under research/out.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from core.cio_company_evidence import (
    annual_cash_conversion,
    calendar_row,
    company_financing,
    company_profit_bridge,
    visible_filings,
)
from core.companyfacts.extract import extract_statements
from core.decision_inbox import build_decision_inbox
from core.driver_study_sources import load_driver_study_daily_bars
from core.filing_intel.brief import collect_brief_items
from core.filing_intel.changes import visible_events
from core.filing_intel.fundamentals import latest_instant
from core.filing_intel.qa import retrieve_passages
from core.filing_intel.store import make_session
from core.market_terrain import build_market_terrain_payload
from core.point_in_time import accepted_after, clip_bars, knowable_day, market_today
from core.prospective_evidence import load_prospective_evidence
from core.reconciled_net_income import PinError, reconcile_pin
from core.research_alpha_digest import build_alpha_digest
from core.research_company_operating_history import _submissions_period_index
from core.research_desk import build_brief, build_earnings, build_financing
from core.research_macro_canonical import build_macro_canonical
from core.research_macro_sources import build_research_macro_sources
from core.research_source_coverage import AUDIENCE_OPERATOR, build_research_source_coverage
from core.research_weekly_stage import build_weekly_stage
from core.valuation_workbook_sources import _parse_common_point
from webapp.models import FiCompany, FiEvent, FiFiling, FiWatchlist

AS_OF = "2026-12-29"
FUTURE_DAY = "2026-12-30"
FUTURE_ACCEPT = "2026-12-30T05:00:00.000Z"  # 00:00 New York on 2026-12-30
KNOWN_ACCEPT = "2026-12-29T21:05:00.000Z"
PIN = Path(__file__).parent / "fixtures" / "reconciled_net_income" / "synthetic_pin.json"
FACTS = Path(__file__).parent / "fixtures" / "companyfacts_aapl_subset.json"


def _bars(days: list[str], closes: list[float] | None = None) -> pd.DataFrame:
    values = closes or [100.0 + index for index in range(len(days))]
    frame = pd.DataFrame({"close": values}, index=pd.to_datetime(days))
    return frame


def _submissions(*rows: dict[str, str]) -> dict[str, Any]:
    keys = ("accessionNumber", "form", "items", "filingDate", "reportDate", "acceptanceDateTime")
    return {"filings": {"recent": {key: [row[key] for row in rows] for key in keys}}}


def _filing(
    accession: str,
    form: str,
    filed: str,
    accepted: str,
    *,
    report: str = "",
    items: str = "",
) -> dict[str, str]:
    return {
        "accessionNumber": accession,
        "form": form,
        "items": items,
        "filingDate": filed,
        "reportDate": report,
        "acceptanceDateTime": accepted,
    }


def _session(tmp_path: Path):
    return make_session(f"sqlite:///{tmp_path / 'fi.db'}")


def _store_company(session, ticker: str = "TEST", cik: str = "0000000042") -> None:
    session.add(FiCompany(cik=cik, ticker=ticker, name="Test Co"))
    session.commit()


def test_market_today_is_the_new_york_calendar_day() -> None:
    assert market_today() == datetime.now(timezone.utc).astimezone(ZoneInfo("America/New_York")).date().isoformat()


def test_price_bars_after_as_of_are_clipped() -> None:
    clipped = clip_bars(_bars(["2026-12-28", "2026-12-29", FUTURE_DAY]), AS_OF)
    assert [str(stamp)[:10] for stamp in clipped.index] == ["2026-12-28", "2026-12-29"]


def test_company_evidence_hides_filing_accepted_after_as_of() -> None:
    known = _filing("0000000042-26-000001", "10-Q", AS_OF, KNOWN_ACCEPT, report="2026-09-30")
    late = _filing("0000000042-26-000002", "10-Q", AS_OF, FUTURE_ACCEPT, report="2026-09-30")
    visible = visible_filings(_submissions(known, late), AS_OF)
    assert [row.accession for row in visible] == ["0000000042-26-000001"]


def test_earnings_calendar_hides_release_accepted_after_as_of() -> None:
    report = _filing("0000000042-26-000011", "10-Q", "2026-10-30", "2026-10-30T21:05:00.000Z", report="2026-09-30")
    known = _filing("0000000042-26-000012", "8-K", "2026-10-30", "2026-10-30T20:30:00.000Z", items="2.02")
    future = _filing("0000000042-26-000013", "8-K", AS_OF, FUTURE_ACCEPT, items="2.02")
    row = calendar_row(_submissions(report, known, future), as_of=AS_OF, through=AS_OF)
    accessions = {item.get("release_accession") for item in row["releases"]}
    assert "0000000042-26-000013" not in accessions
    pending = row.get("pending_release") or {}
    assert pending.get("accession") != "0000000042-26-000013"


def test_company_financing_hides_offering_accepted_after_as_of() -> None:
    known = _filing("0000000042-26-000021", "8-K", "2026-11-02", "2026-11-02T21:05:00.000Z", items="2.03")
    future = _filing("0000000042-26-000022", "8-K", AS_OF, FUTURE_ACCEPT, items="2.03")
    payload = company_financing(_submissions(known, future), {"facts": {"us-gaap": {}}}, AS_OF)
    blob = json.dumps(payload)
    assert "0000000042-26-000022" not in blob


def test_profit_bridge_hides_quarter_accepted_after_as_of() -> None:
    known = _filing("0000000042-26-000031", "10-Q", "2026-10-30", "2026-10-30T21:05:00.000Z", report="2026-09-30")
    future = _filing("0000000042-26-000032", "10-Q", AS_OF, FUTURE_ACCEPT, report="2026-12-31")
    payload = company_profit_bridge(_submissions(known, future), {"facts": {"us-gaap": {}}}, AS_OF)
    ends = {row.get("period_end") for row in payload["rows"]}
    assert "2026-12-31" not in ends


def test_annual_cash_ignores_restatement_accepted_after_as_of() -> None:
    original = _filing("0000000042-26-000041", "10-K", "2026-02-15", "2026-02-15T21:05:00.000Z", report="2025-12-31")
    restated = _filing("0000000042-26-000042", "10-K", AS_OF, FUTURE_ACCEPT, report="2025-12-31")
    facts = {
        "facts": {
            "us-gaap": {
                tag: {
                    "units": {
                        "USD": [
                            {
                                "start": "2025-01-01",
                                "end": "2025-12-31",
                                "val": value,
                                "accn": original["accessionNumber"],
                                "form": "10-K",
                                "filed": original["filingDate"],
                            },
                            {
                                "start": "2025-01-01",
                                "end": "2025-12-31",
                                "val": value + 1,
                                "accn": restated["accessionNumber"],
                                "form": "10-K",
                                "filed": restated["filingDate"],
                            },
                        ]
                    }
                }
                for tag, value in (
                    ("NetCashProvidedByUsedInOperatingActivities", 300),
                    ("PaymentsToAcquirePropertyPlantAndEquipment", 100),
                    ("RevenueFromContractWithCustomerExcludingAssessedTax", 1000),
                    ("NetIncomeLoss", 200),
                )
            }
        }
    }
    payload = annual_cash_conversion(_submissions(original, restated), facts, AS_OF)
    assert payload["rows"]
    assert payload["rows"][0]["operating_cash_flow"]["status"] == "measured"
    assert payload["rows"][0]["operating_cash_flow"]["value"] == 300
    assert payload["rows"][0]["reason"] != "restated_in_later_filing"


def test_reconciled_net_income_rejects_acceptance_after_as_of() -> None:
    pin = json.loads(PIN.read_text(encoding="utf-8"))
    pin["filings"][3]["accepted_at"] = FUTURE_ACCEPT
    with pytest.raises(PinError, match="^filing_after_cutoff$"):
        reconcile_pin(pin)


def test_operating_history_route_guard_rejects_future_acceptance() -> None:
    submissions = _submissions(
        _filing("0000320193-26-000099", "10-Q", AS_OF, FUTURE_ACCEPT, report="2026-09-26"),
    )
    index, _warnings = _submissions_period_index(submissions, date.fromisoformat(AS_OF))
    leaked = {"receipts": [{"accepted_at": row.get("accepted_at")} for row in index.values()]}
    assert accepted_after(leaked, AS_OF) is True
    assert accepted_after({"receipts": [{"accepted_at": KNOWN_ACCEPT}]}, AS_OF) is False


def test_macro_canonical_hides_release_published_after_as_of(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_research_macro_canonical import fake_fetch

    from core import macro_canonical_refresh as refresh
    from core import research_macro_canonical as macro

    root = tmp_path / "macro"
    results = refresh.refresh_macro_canonical(root, fetch=fake_fetch(), today=date(2026, 12, 30))
    assert all(line.startswith("ok") for line in results.values()), results
    monkeypatch.setenv(macro.EVIDENCE_DIR_ENV, str(root))
    payload = build_macro_canonical("2026-12-22", audience="operator")
    gdp = next(row for row in payload["sources"] if row["id"] == "bea_gdp")
    assert gdp["status"] == "unavailable"
    assert gdp["reason"] == "published_after_as_of"
    assert gdp["table"] is None


def test_macro_sources_hide_observation_and_vintage_after_as_of(tmp_path: Path) -> None:
    from test_research_macro_sources import _evidence, _scope, _series

    root = _evidence(tmp_path)
    payload = build_research_macro_sources(AS_OF, _scope(root), audience="operator")
    ten = _series(payload, "DGS10")
    assert ten.get("observation_date") != FUTURE_DAY
    assert ten.get("level") != 9.99
    meta = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
    meta["retrieved_clock_utc"] = "2026-12-31T12:00:00Z"
    (root / "metadata.json").write_text(json.dumps(meta) + "\n", encoding="utf-8")
    late = build_research_macro_sources(AS_OF, _scope(root), audience="operator")
    assert late["reason"] == "vintage_retrieved_after_as_of"


def test_desk_earnings_hide_future_pead_and_bars() -> None:
    payload = build_earnings(
        floor_rows=[{"ticker": "PLAB", "next_earnings_date": "2027-02-24", "next_earnings_estimated": True}],
        bars_by_ticker={"PLAB": _bars(["2026-12-09", "2026-12-10", FUTURE_DAY], [10.0, 11.0, 99.0])},
        pead_rows_by_ticker={
            "PLAB": [
                {"date": "2026-12-09", "actual_eps": 1.2, "estimate_eps": 1.1},
                {"date": FUTURE_DAY, "actual_eps": 9.9, "estimate_eps": 9.0},
            ]
        },
        today=AS_OF,
    )
    row = payload["rows"][0]
    assert row["earnings_date"] == "2026-12-09"
    assert row["actual"] == 1.2
    assert row["reaction_1s"] == pytest.approx(10.0)


def test_desk_financing_hides_future_event_and_bars() -> None:
    payload = build_financing(
        events=[
            {"ticker": "AAPL", "change_type": "atm", "event_date": "2026-12-01", "accession": "known"},
            {"ticker": "AAPL", "change_type": "atm", "event_date": FUTURE_DAY, "accession": "future"},
        ],
        bars_by_ticker={
            "AAPL": _bars(
                ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-07", "2026-12-08", FUTURE_DAY],
                [10.0, 10.0, 10.0, 10.0, 10.0, 11.0, 99.0],
            )
        },
        today=AS_OF,
    )
    assert [row["accession"] for row in payload["rows"]] == ["known"]
    assert payload["rows"][0]["reaction_5s"] == pytest.approx(10.0)


def test_cio_brief_hides_future_filing_event() -> None:
    payload = build_brief(
        last_scan={"signals": [{"ticker": "JAKK"}]},
        events=[
            {"ticker": "JAKK", "event_date": "2026-12-28", "summary": "Buyback"},
            {"ticker": "JAKK", "event_date": FUTURE_DAY, "summary": "Future offering"},
        ],
        as_of=AS_OF,
    )
    blob = json.dumps(payload)
    assert "Future offering" not in blob
    assert "2026-12-28" in blob


def test_inbox_hides_future_scan_record_pending_finding_and_heatmap() -> None:
    payload = build_decision_inbox(
        last_scan={"at": "2026-12-30T12:00:00Z", "signals": [{"ticker": "FUTR", "signal_score": 90}]},
        pending=[{"ticker": "PEND", "status": "pending", "created_at": "2026-12-30T12:00:00Z"}],
        records=[{"ticker": "RECD", "action": "watch", "created_at": "2026-12-30T12:00:00Z"}],
        research_findings=[{"ticker": "FIND", "finding": "late note", "as_of": FUTURE_DAY}],
        heatmap={"as_of": "2026-12-30T12:00:00Z", "rows": [{"etf": "XLK", "vs_spy": 1.0}]},
        events=[
            {
                "ticker": "JAKK",
                "event_date": "2026-12-28",
                "summary": "FUTURE FILING",
                "source_available_at": "2026-12-30T00:00:00Z",
            }
        ],
        as_of="2026-12-29T21:00:00Z",
    )
    blob = json.dumps(payload)
    for token in ("FUTR", "PEND", "RECD", "FIND", "late note", "FUTURE FILING"):
        assert token not in blob


def test_filing_intel_events_hide_filing_accepted_after_as_of(tmp_path: Path) -> None:
    session = _session(tmp_path)
    _store_company(session)
    session.add(
        FiFiling(
            accession="known",
            cik="0000000042",
            ticker="TEST",
            form="8-K",
            filing_date="2026-12-28",
            accepted_at="2026-12-28T21:05:00.000Z",
        )
    )
    session.add(
        FiFiling(
            accession="future",
            cik="0000000042",
            ticker="TEST",
            form="8-K",
            filing_date=AS_OF,
            accepted_at=FUTURE_ACCEPT,
        )
    )
    session.add(
        FiEvent(
            event_key="known-event",
            ticker="TEST",
            cik="0000000042",
            accession="known",
            event_date="2026-12-28",
            source="diff",
            change_type="other",
            summary="known",
        )
    )
    session.add(
        FiEvent(
            event_key="future-event",
            ticker="TEST",
            cik="0000000042",
            accession="future",
            event_date=AS_OF,
            source="diff",
            change_type="other",
            summary="future",
        )
    )
    session.commit()
    rows = visible_events(session, AS_OF)
    assert [row.accession for row in rows] == ["known"]
    session.close()


def test_filing_intel_fundamentals_hide_fact_filed_after_cutoff() -> None:
    ns = {
        "CashAndCashEquivalentsAtCarryingValue": {
            "units": {
                "USD": [
                    {"end": "2026-09-30", "val": 10, "form": "10-Q", "filed": "2026-10-30"},
                    {"end": "2026-12-31", "val": 99, "form": "10-Q", "filed": FUTURE_DAY},
                    {"end": "2026-12-31", "val": 77, "form": "10-Q"},
                ]
            }
        }
    }
    latest = latest_instant(ns, ("CashAndCashEquivalentsAtCarryingValue",), cutoff=AS_OF)
    assert latest is not None
    assert latest["val"] == 10


def test_filing_qa_hides_filing_accepted_after_as_of(tmp_path: Path) -> None:
    session = _session(tmp_path)
    _store_company(session)
    known_path = tmp_path / "known.txt"
    future_path = tmp_path / "future.txt"
    known_path.write_text("The company discussed a buyback authorization in this annual report.", encoding="utf-8")
    future_path.write_text("SECRET FUTURE BUYBACK LANGUAGE THAT MUST NOT BE RETRIEVED.", encoding="utf-8")
    session.add(
        FiFiling(
            accession="known-qa",
            cik="0000000042",
            ticker="TEST",
            form="10-K",
            filing_date="2026-12-28",
            accepted_at="2026-12-28T21:05:00.000Z",
            text_path=str(known_path),
        )
    )
    session.add(
        FiFiling(
            accession="future-qa",
            cik="0000000042",
            ticker="TEST",
            form="10-K",
            filing_date=AS_OF,
            accepted_at=FUTURE_ACCEPT,
            text_path=str(future_path),
        )
    )
    session.commit()
    passages = retrieve_passages(session, "buyback", tickers=["TEST"], as_of=AS_OF)
    blob = json.dumps(passages)
    assert "SECRET FUTURE BUYBACK" not in blob
    assert any(row["accession"] == "known-qa" for row in passages)
    session.close()


def test_filing_brief_hides_event_accepted_after_brief_date(tmp_path: Path) -> None:
    session = _session(tmp_path)
    _store_company(session)
    session.add(FiWatchlist(ticker="TEST", role="watch", added_at=datetime(2026, 12, 1, tzinfo=timezone.utc)))
    session.add(
        FiFiling(
            accession="future-brief",
            cik="0000000042",
            ticker="TEST",
            form="8-K",
            filing_date=AS_OF,
            accepted_at=FUTURE_ACCEPT,
        )
    )
    session.add(
        FiEvent(
            event_key="future-brief-event",
            ticker="TEST",
            cik="0000000042",
            accession="future-brief",
            event_date=AS_OF,
            source="diff",
            change_type="dilution_or_offering",
            severity=5,
            summary="future dilution",
            created_at=datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc),
        )
    )
    session.commit()
    items = collect_brief_items(
        session,
        AS_OF,
        {"label": "ok"},
        now=datetime(2026, 12, 29, 21, 0, tzinfo=timezone.utc),
        watermark=datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    assert items["dilution"] == []
    session.close()


def test_weekly_stage_hides_bar_after_as_of(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    days = pd.bdate_range("2026-01-02", AS_OF).strftime("%Y-%m-%d").tolist()
    for ticker, folder in (("SPY", "eod_extra"), ("UP", "eod")):
        target = compact / folder
        target.mkdir(parents=True, exist_ok=True)
        rows = ["date,close"] + [f"{day},{100 + index}" for index, day in enumerate(days)]
        rows.append(f"{FUTURE_DAY},999")
        (target / f"{ticker}.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    payload = build_weekly_stage(
        ["UP"],
        AS_OF,
        {"compact_dir": str(compact)},
        today=date(2026, 12, 30),
        audience="operator",
    )
    blob = json.dumps(payload)
    assert "999" not in blob
    assert payload["as_of"] == AS_OF
    assert payload["rows"][0]["last_bar"] <= AS_OF


def test_source_coverage_hides_bar_after_as_of(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    (compact / "eod").mkdir(parents=True)
    (compact / "eod_extra").mkdir(parents=True)
    frame = pd.DataFrame(
        {"close": [10.0, 11.0, 99.0], "adjusted_close": [10.0, 11.0, 99.0]},
        index=pd.to_datetime(["2026-12-28", AS_OF, FUTURE_DAY]),
    )
    frame.index.name = "date"
    frame.to_parquet(compact / "eod" / "AAPL.parquet")
    for ticker in ("SPY", "QQQ", "IWM", "XLE", "VIX"):
        frame.to_parquet(compact / "eod_extra" / f"{ticker}.parquet")
    payload = build_research_source_coverage(
        data_scope={"compact_dir": str(compact)},
        audience=AUDIENCE_OPERATOR,
        as_of=AS_OF,
    )
    sources = {row["id"]: row for row in payload.get("sources") or []}
    last_bar = (sources.get("compact_benchmarks") or {}).get("last_bar")
    assert last_bar is None or last_bar <= AS_OF
    driver_last = (sources.get("driver_allowlist") or {}).get("last_bar")
    assert driver_last is None or driver_last <= AS_OF


def test_driver_study_bars_hide_session_after_as_of(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    target = compact / "eod_extra"
    target.mkdir(parents=True)
    (target / "SPY.csv").write_text(
        "date,close\n2026-12-28,100\n2026-12-29,101\n2026-12-30,999\n",
        encoding="utf-8",
    )
    payload = load_driver_study_daily_bars(
        "SPY",
        as_of=AS_OF,
        data_scope={"compact_dir": str(compact)},
        audience="operator",
    )
    blob = json.dumps(payload)
    assert "999" not in blob
    assert FUTURE_DAY not in blob


def test_market_terrain_hides_bar_after_as_of(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    extra = compact / "eod_extra"
    extra.mkdir(parents=True)
    for ticker in ("SPY", "QQQ", "IWM"):
        (extra / f"{ticker}.csv").write_text(
            "date,close\n2026-12-26,100\n2026-12-29,101\n2026-12-30,999\n",
            encoding="utf-8",
        )
    payload = build_market_terrain_payload(
        AS_OF,
        {"compact_dir": str(compact)},
        audience="operator",
        horizon=1,
    )
    blob = json.dumps(payload)
    assert "999" not in blob


def test_valuation_prefill_drops_fact_filed_after_as_of() -> None:
    known = _parse_common_point(
        {
            "form": "10-K",
            "filed": "2026-02-15",
            "val": 10,
            "accn": "0000000042-26-000001",
            "end": "2025-12-31",
            "start": "2025-01-01",
        },
        concept="Revenues",
        as_of=date.fromisoformat(AS_OF),
        usd=True,
    )
    future = _parse_common_point(
        {
            "form": "10-K",
            "filed": FUTURE_DAY,
            "val": 99,
            "accn": "0000000042-26-000002",
            "end": "2025-12-31",
            "start": "2025-01-01",
        },
        concept="Revenues",
        as_of=date.fromisoformat(AS_OF),
        usd=True,
    )
    assert known is not None
    assert future is None


def test_alpha_digest_withheld_before_sealed_as_of() -> None:
    payload = build_alpha_digest(audience="operator", as_of="2026-12-29")
    assert payload["reason"] == "digest_after_as_of"
    assert payload["headline"] is None
    assert payload["sections"]["measured"] == []


def test_prospective_evidence_hides_future_event(tmp_path: Path) -> None:
    out = tmp_path / "research" / "out" / "prospective"
    out.mkdir(parents=True)
    (out / "evidence_ledger.json").write_text(
        json.dumps(
            {
                "status": "ok",
                "capture_authorized": False,
                "events": [
                    {"ticker": "KNOWN", "fiscal_period": "2026Q3", "available_at": "2026-12-28T21:00:00Z"},
                    {"ticker": "FUTURE", "fiscal_period": "2026Q4", "available_at": "2026-12-30T21:00:00Z"},
                ],
                "consensus_snapshots": [
                    {"ticker": "KNOWN", "available_at": "2026-12-28T21:00:00Z"},
                    {"ticker": "FUTURE", "available_at": "2026-12-30T21:00:00Z"},
                ],
            }
        ),
        encoding="utf-8",
    )
    payload = load_prospective_evidence(tmp_path, as_of=AS_OF)
    assert payload["enrollment"]["candidate_events"] == 1
    assert payload["enrollment"]["consensus_snapshots"] == 1
    assert "FUTURE" not in json.dumps(payload["enrollment"])


def test_companyfacts_extract_hides_fact_filed_after_today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("core.companyfacts.extract.market_today", lambda: "2024-01-01")
    facts = json.loads(FACTS.read_text(encoding="utf-8"))
    rows = facts["facts"]["us-gaap"]["NetCashProvidedByUsedInOperatingActivities"]["units"]["USD"]
    rows.append(
        {
            "end": "2023-09-30",
            "val": 1,
            "accn": "future",
            "fy": 2023,
            "fp": "FY",
            "form": "10-K/A",
            "filed": "2024-02-01",
        }
    )
    statements = extract_statements(facts, ticker="AAPL")
    assert all(point.filed <= "2024-01-01" for point in statements.operating_cf)
    assert all(point.val != 1 for point in statements.operating_cf)


def test_knowable_day_uses_new_york_for_aware_acceptance() -> None:
    assert knowable_day(FUTURE_ACCEPT) == FUTURE_DAY
    assert knowable_day("2026-12-30T04:59:00.000Z") == AS_OF


def _write_csv(path: Path, rows: list[tuple[str, float]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["date,close"] + [f"{stamp},{close}" for stamp, close in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_desk_scan_hides_date_only_future_completion() -> None:
    from webapp.routes.research_desk import scan_known_now

    live_future = (date.fromisoformat(market_today()) + timedelta(days=1)).isoformat()
    assert scan_known_now({"at": live_future, "signals": [{"ticker": "FUTR"}]}) == {}
    kept = scan_known_now({"at": "2020-01-02T21:00:00Z", "signals": [{"ticker": "KEEP"}]})
    assert kept["signals"][0]["ticker"] == "KEEP"


def test_cio_brief_drops_undated_filing_event() -> None:
    payload = build_brief(
        last_scan={"signals": [{"ticker": "JAKK"}]},
        events=[{"ticker": "JAKK", "summary": "UNDATED OFFERING"}],
        as_of=AS_OF,
    )
    assert "UNDATED OFFERING" not in json.dumps(payload)


def test_dilution_hides_shelf_filed_after_as_of() -> None:
    from core.filing_intel.dilution import detect_dilution, shelf_hits

    filings = [
        {"form": "S-3", "filing_date": "2026-11-02", "accession": "known-shelf", "items": "", "text": ""},
        {"form": "S-3", "filing_date": FUTURE_DAY, "accession": "future-shelf", "items": "", "text": ""},
        {"form": "8-K", "filing_date": FUTURE_DAY, "accession": "future-atm", "items": "3.02", "text": "at the market"},
    ]
    events = detect_dilution(filings, ticker="TEST", cik="0000000042", as_of=AS_OF)
    hits = shelf_hits(filings, AS_OF, 1095)
    blob = json.dumps({"events": events, "hits": hits})
    assert "future-shelf" not in blob
    assert "future-atm" not in blob
    assert "known-shelf" in blob


def test_next_earnings_ignores_release_accepted_after_as_of() -> None:
    from core.filing_intel.earnings import estimate_next_earnings

    known = estimate_next_earnings(
        [{"form": "8-K", "items": "2.02", "filing_date": "2026-10-30", "accepted_at": "2026-10-30T20:30:00.000Z"}],
        AS_OF,
    )
    leaked = estimate_next_earnings(
        [
            {"form": "8-K", "items": "2.02", "filing_date": "2026-10-30", "accepted_at": "2026-10-30T20:30:00.000Z"},
            {"form": "8-K", "items": "2.02", "filing_date": AS_OF, "accepted_at": FUTURE_ACCEPT},
        ],
        AS_OF,
    )
    assert leaked == known
    assert leaked["next_earnings_date"] != FUTURE_DAY


def test_driver_study_default_cutoff_is_new_york_today(monkeypatch: pytest.MonkeyPatch) -> None:
    from core.driver_study_service import _as_of_date, build_driver_study_payload

    monkeypatch.setattr("core.driver_study_service.market_today", lambda: AS_OF)
    defaulted = _as_of_date(None)
    assert defaulted is not None
    assert defaulted.isoformat() == AS_OF
    live_future = (date.fromisoformat(market_today()) + timedelta(days=1)).isoformat()
    future = build_driver_study_payload(frequency="daily", as_of=live_future, data_scope={"compact_dir": "unused"})
    assert future["reason"] == "as_of_in_future"


def test_industry_series_hides_session_after_as_of(tmp_path: Path) -> None:
    from core.driver_study_sources import load_monthly_sector_etf_series

    compact = tmp_path / "compact"
    extra = compact / "eod_extra"
    extra.mkdir(parents=True)
    for ticker in ("SPY", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY"):
        _write_csv(extra / f"{ticker}.csv", [("2026-12-28", 100.0), (AS_OF, 101.0), (FUTURE_DAY, 999.0)])
        (compact / "eod").mkdir(parents=True, exist_ok=True)
        _write_csv(compact / "eod" / f"{ticker}.csv", [("2026-12-28", 100.0), (AS_OF, 101.0), (FUTURE_DAY, 999.0)])
    payload = load_monthly_sector_etf_series(
        as_of=AS_OF,
        data_scope={"compact_dir": str(compact)},
        audience="operator",
    )
    blob = json.dumps(payload)
    assert "999" not in blob
    assert FUTURE_DAY not in blob


def test_watchlist_hides_close_after_as_of(tmp_path: Path) -> None:
    from core.research_watchlist_market_data import assemble_watchlist_market_data

    compact = tmp_path / "compact"
    rows = [("2026-12-28", 100.0), (AS_OF, 101.0), (FUTURE_DAY, 999.0)]
    _write_csv(compact / "eod_extra" / "SPY.csv", rows)
    _write_csv(compact / "eod" / "AAA.csv", rows)
    payload = assemble_watchlist_market_data(["AAA"], AS_OF, {"compact_dir": str(compact)}, audience="operator")
    blob = json.dumps(payload)
    assert "999" not in blob
    assert payload["rows"][0]["close_date"] <= AS_OF


def test_relationship_study_hides_close_after_fixed_cutoff(tmp_path: Path) -> None:
    from core.research_relationship_study import assemble_relationship_study

    compact = tmp_path / "compact"
    rows = [("2026-12-28", 100.0), (AS_OF, 101.0), (FUTURE_DAY, 999.0)]
    for ticker, folder in (("SPY", "eod_extra"), ("AAPL", "eod"), ("NVDA", "eod")):
        _write_csv(compact / folder / f"{ticker}.csv", rows)
    payload = assemble_relationship_study(
        ["AAPL", "NVDA"],
        AS_OF,
        {"compact_dir": str(compact)},
        audience="operator",
    )
    assert "999" not in json.dumps(payload)
    wrong = assemble_relationship_study(["AAPL", "NVDA"], FUTURE_DAY, {"compact_dir": str(compact)}, audience="operator")
    assert wrong["reason"] == "as_of_must_be_fixed_cutoff"


def test_tail_risk_hides_close_after_fixed_cutoff(tmp_path: Path) -> None:
    from core.research_tail_risk_evidence import assemble_tail_risk_evidence

    compact = tmp_path / "compact"
    rows = [("2026-12-28", 100.0), (AS_OF, 101.0), (FUTURE_DAY, 999.0)]
    _write_csv(compact / "eod_extra" / "SPY.csv", rows)
    _write_csv(compact / "eod" / "AAPL.csv", rows)
    payload = assemble_tail_risk_evidence(["AAPL"], AS_OF, {"compact_dir": str(compact)}, audience="operator")
    assert "999" not in json.dumps(payload)
    wrong = assemble_tail_risk_evidence(["AAPL"], FUTURE_DAY, {"compact_dir": str(compact)}, audience="operator")
    assert wrong["reason"] == "as_of_must_be_fixed_cutoff"


def test_cached_screener_rejects_as_of_other_than_fixed_cutoff() -> None:
    from core.research_cached_screener import load_cached_screener_snapshot

    payload = load_cached_screener_snapshot({"snapshot_dir": "unused"}, audience="operator", as_of=FUTURE_DAY)
    assert payload["reason"] == "as_of_must_be_fixed_cutoff"
    assert payload.get("rows") in (None, [])


def test_benchmark_qualification_rejects_as_of_other_than_fixed_cutoff() -> None:
    from core.research_benchmark_qualification_evidence import build_research_benchmark_qualification_evidence

    payload = build_research_benchmark_qualification_evidence(as_of=FUTURE_DAY, audience="operator")
    assert payload["reason"] == "wrong_cutoff"


def test_alpha_disposition_withholds_evidence_clock_after_as_of() -> None:
    from core.alpha_disposition_evidence import build_payload

    envelope = {
        "sources": [
            {
                "id": "late",
                "source_clock": FUTURE_DAY,
                "filesystem_mtime_utc": "2026-12-30T18:00:00Z",
            }
        ],
        "items": [{"id": "FUTURE-ITEM", "source_ids": ["late"]}],
        "counts": {},
        "gate": None,
        "ledger_quote": None,
    }
    payload = build_payload(
        envelope,
        envelope_sha256="0" * 64,
        source_states={"late": "unchanged"},
        requested_as_of=date.fromisoformat(AS_OF),
    )
    assert payload["reason"] == "evidence_after_as_of"
    assert "FUTURE-ITEM" not in json.dumps(payload)


def test_macro_brief_hides_release_published_after_as_of(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_research_macro_canonical import fake_fetch

    from core import macro_canonical_refresh as refresh
    from core.research_macro_canonical import build_macro_brief

    root = tmp_path / "macro"
    results = refresh.refresh_macro_canonical(root, fetch=fake_fetch(), today=date(2026, 12, 30))
    assert all(line.startswith("ok") for line in results.values()), results
    payload = build_macro_brief("2026-12-22", audience="operator", evidence_dir=root)
    blob = json.dumps(payload)
    assert "published_after_as_of" in blob
    gdp = None
    for section in payload.get("sections") or []:
        for group in section.get("groups") or []:
            if group.get("id") == "bea_gdp":
                gdp = group
    assert gdp is not None
    assert gdp["status"] == "unavailable"
    assert gdp["reason"] == "published_after_as_of"


def test_data_repair_snapshot_does_not_surface_future_bar(tmp_path: Path) -> None:
    from core.research_data_repair_readiness import build_research_data_repair_readiness

    payload = build_research_data_repair_readiness(
        snapshot={
            "as_of": AS_OF,
            "measured": {"spy": {"close_date": FUTURE_DAY, "close": 999}},
        },
        audience="operator",
        as_of=AS_OF,
        fixture_mode=True,
    )
    blob = json.dumps(payload)
    assert payload.get("as_of") in {AS_OF, None} or str(payload.get("as_of") or "") <= AS_OF
    if "999" in blob:
        assert payload.get("status") != "ok"
