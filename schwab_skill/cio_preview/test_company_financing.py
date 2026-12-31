"""Financing route tests. Direct ASGI and local pins only."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

import pytest

import test_preview as tp
from company_financing import REVIEWED_AS_OF, build_company_financing
from test_preview_driver_cache import ROUTES

PARENT = Path(r"D:/TradingBot_cio_calendar_driver_nav_final_20261230")
PARENT_OUT = PARENT / "out" / "calendar_driver_nav_final"
FINANCING_PARENT = Path(r"D:/TradingBot_cio_financing_data_20261230")
SEMICAP_TICKERS = ("AMAT", "LRCX", "KLAC", "ACMR", "AEHR")
ORIGINAL_TICKERS = ("AAPL", "NVDA", "CVX")
ASOF = REVIEWED_AS_OF
VOLATILE = frozenset(
    {
        "elapsed_ms",
        "elapsed_sec",
        "audited_at",
        "checked_at",
        "last_check",
        "session_clock_now_et",
    }
)
CONTRACT_KEYS = {
    "read_only",
    "research_only",
    "promotion",
    "qualification",
    "status",
    "ticker",
    "as_of",
    "rows",
    "reason",
}
ROW_KEYS = {
    "period_end",
    "fiscal_period",
    "cash_usd",
    "debt_usd",
    "net_debt_usd",
    "equity_usd",
    "debt_equity",
    "operating_cash_flow_usd",
    "capex_usd",
    "free_cash_flow_usd",
    "receipts",
    "reason",
}


def drop(payload: object, keys: frozenset[str]) -> object:
    if isinstance(payload, dict):
        return {
            key: drop(value, keys) for key, value in payload.items() if key not in keys
        }
    if isinstance(payload, list):
        return [drop(item, keys) for item in payload]
    return payload


def _fixture_dir(tmp_path: Path) -> Path:
    root = tmp_path / "fixture"
    root.mkdir()
    return root


def _write_fixture(
    root: Path,
    *,
    cash_conflict: bool = False,
    overlap_debt: bool = False,
    ytd_cash_flow: bool = False,
    future_filed: bool = False,
    restated_cash: bool = False,
    nonpositive_equity: bool = False,
) -> tuple[Path, Path, dict]:
    cik = "0000320193"
    member = f"CIK{cik}.json"
    accn = "0000320193-26-000006"
    later = "0000320193-26-000099"
    end = "2025-12-27"
    filed = "2026-01-30"
    accepted = "2026-01-30T11:01:32.000Z"
    cash_val = 100.0
    facts = {
        "CashAndCashEquivalentsAtCarryingValue": {
            "units": {
                "USD": [
                    {
                        "end": end,
                        "val": cash_val,
                        "accn": accn,
                        "fy": 2026,
                        "fp": "Q1",
                        "form": "10-Q",
                        "filed": filed,
                    }
                ]
            }
        },
        "LongTermDebt": {
            "units": {
                "USD": [
                    {
                        "end": end,
                        "val": 50.0,
                        "accn": accn,
                        "fy": 2026,
                        "fp": "Q1",
                        "form": "10-Q",
                        "filed": filed,
                    }
                ]
            }
        },
        "LongTermDebtCurrent": {
            "units": {
                "USD": [
                    {
                        "end": end,
                        "val": 10.0,
                        "accn": accn,
                        "fy": 2026,
                        "fp": "Q1",
                        "form": "10-Q",
                        "filed": filed,
                    }
                ]
            }
        },
        "LongTermDebtNoncurrent": {
            "units": {
                "USD": [
                    {
                        "end": end,
                        "val": 40.0,
                        "accn": accn,
                        "fy": 2026,
                        "fp": "Q1",
                        "form": "10-Q",
                        "filed": filed,
                    }
                ]
            }
        },
        "StockholdersEquity": {
            "units": {
                "USD": [
                    {
                        "end": end,
                        "val": 0.0 if nonpositive_equity else 80.0,
                        "accn": accn,
                        "fy": 2026,
                        "fp": "Q1",
                        "form": "10-Q",
                        "filed": filed,
                    }
                ]
            }
        },
        "NetCashProvidedByUsedInOperatingActivities": {
            "units": {
                "USD": [
                    {
                        "start": "2025-09-28",
                        "end": end,
                        "val": 20.0,
                        "accn": accn,
                        "fy": 2026,
                        "fp": "Q1",
                        "form": "10-Q",
                        "filed": filed,
                    }
                ]
            }
        },
        "PaymentsToAcquirePropertyPlantAndEquipment": {
            "units": {
                "USD": [
                    {
                        "start": "2025-09-28",
                        "end": end,
                        "val": 5.0,
                        "accn": accn,
                        "fy": 2026,
                        "fp": "Q1",
                        "form": "10-Q",
                        "filed": filed,
                    }
                ]
            }
        },
    }
    if cash_conflict:
        facts["CashAndCashEquivalentsAtCarryingValue"]["units"]["USD"].append(
            {
                "end": end,
                "val": 999.0,
                "accn": accn,
                "fy": 2026,
                "fp": "Q1",
                "form": "10-Q",
                "filed": filed,
            }
        )
    if overlap_debt:
        facts["DebtCurrent"] = {
            "units": {
                "USD": [
                    {
                        "end": end,
                        "val": 99.0,
                        "accn": accn,
                        "fy": 2026,
                        "fp": "Q1",
                        "form": "10-Q",
                        "filed": filed,
                    }
                ]
            }
        }
    if ytd_cash_flow:
        facts["NetCashProvidedByUsedInOperatingActivities"]["units"]["USD"][0][
            "start"
        ] = "2025-03-30"
        facts["PaymentsToAcquirePropertyPlantAndEquipment"]["units"]["USD"][0][
            "start"
        ] = "2025-03-30"
    if restated_cash:
        facts["CashAndCashEquivalentsAtCarryingValue"]["units"]["USD"].append(
            {
                "end": end,
                "val": 1.0,
                "accn": later,
                "fy": 2026,
                "fp": "Q2",
                "form": "10-Q",
                "filed": "2026-05-01",
            }
        )
    extra_filings = []
    for i, report in enumerate(("2025-09-27", "2025-06-28", "2025-03-29")):
        extra_accn = f"0000320193-25-00000{i + 1}"
        extra_filings.append(
            (
                extra_accn,
                "10-Q" if i else "10-K",
                "2025-10-31",
                report,
                "2025-10-31T10:01:26.000Z",
            )
        )
        for concept, val in (
            ("CashAndCashEquivalentsAtCarryingValue", 90.0),
            ("LongTermDebt", 50.0),
            ("LongTermDebtCurrent", 10.0),
            ("LongTermDebtNoncurrent", 40.0),
            ("StockholdersEquity", 70.0),
        ):
            facts[concept]["units"]["USD"].append(
                {
                    "end": report,
                    "val": val,
                    "accn": extra_accn,
                    "fy": 2025,
                    "fp": "FY" if i == 0 else f"Q{3 - i}",
                    "form": "10-K" if i == 0 else "10-Q",
                    "filed": "2025-10-31",
                }
            )
    submissions = {
        "cik": cik,
        "filings": {
            "recent": {
                "accessionNumber": [accn] + [item[0] for item in extra_filings],
                "form": ["10-Q"] + [item[1] for item in extra_filings],
                "filingDate": [filed] + [item[2] for item in extra_filings],
                "reportDate": [end] + [item[3] for item in extra_filings],
                "acceptanceDateTime": [accepted] + [item[4] for item in extra_filings],
            }
        },
    }
    if future_filed:
        submissions["filings"]["recent"]["accessionNumber"].insert(0, later)
        submissions["filings"]["recent"]["form"].insert(0, "10-Q")
        submissions["filings"]["recent"]["filingDate"].insert(0, "2026-12-30")
        submissions["filings"]["recent"]["reportDate"].insert(0, "2026-03-28")
        submissions["filings"]["recent"]["acceptanceDateTime"].insert(
            0, "2026-12-30T10:00:00.000Z"
        )
    if restated_cash:
        submissions["filings"]["recent"]["accessionNumber"].insert(0, later)
        submissions["filings"]["recent"]["form"].insert(0, "10-Q")
        submissions["filings"]["recent"]["filingDate"].insert(0, "2026-05-01")
        submissions["filings"]["recent"]["reportDate"].insert(0, "2026-03-28")
        submissions["filings"]["recent"]["acceptanceDateTime"].insert(
            0, "2026-05-01T10:01:00.000Z"
        )
    zip_path = root / "companyfacts.zip"
    sub_dir = root / "subs"
    sub_dir.mkdir()
    payload = {"cik": int(cik), "facts": {"us-gaap": facts}}
    raw = json.dumps(payload).encode("utf-8")
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr(member, raw)
    (sub_dir / member).write_text(json.dumps(submissions), encoding="utf-8")
    pins = {
        "AAPL": {
            "cik": cik,
            "submissions_sha256": "unused",
            "submissions_bytes": 0,
            "member_sha256": hashlib.sha256(raw).hexdigest(),
            "member_bytes": len(raw),
        }
    }
    return zip_path, sub_dir, pins


def test_actual_three_names_contract() -> None:
    for ticker in ("AAPL", "NVDA", "CVX"):
        payload = build_company_financing(ticker, ASOF)
        assert CONTRACT_KEYS.issubset(payload)
        assert payload["read_only"] is True
        assert payload["research_only"] is True
        assert payload["promotion"] is False
        assert payload["qualification"] is False
        assert payload["ticker"] == ticker
        assert payload["as_of"] == ASOF
        assert payload["status"] in {"ok", "partial"}
        assert 4 <= len(payload["rows"]) <= 8
        for row in payload["rows"]:
            assert ROW_KEYS.issubset(row)
            assert row["period_end"] <= ASOF
            if row["equity_usd"] is not None and row["equity_usd"] <= 0:
                assert row["debt_equity"] is None
            if row["debt_usd"] is None or row["cash_usd"] is None:
                assert row["net_debt_usd"] is None
            else:
                assert row["net_debt_usd"] == row["debt_usd"] - row["cash_usd"]
            if row["operating_cash_flow_usd"] is None or row["capex_usd"] is None:
                assert row["free_cash_flow_usd"] is None
            for receipts in row["receipts"].values():
                for receipt in receipts:
                    assert receipt["filed"] <= ASOF
                    assert receipt["accepted_at"].endswith("Z")
                    assert receipt["unit"] == "USD"
                    assert receipt["source_sha256"]


def test_independent_recompute_aapl_latest() -> None:
    payload = build_company_financing("AAPL", ASOF)
    latest = payload["rows"][0]
    with zipfile.ZipFile(r"D:/TradingBot/data/sec/companyfacts.zip") as archive:
        facts = json.loads(archive.read("CIK0000320193.json"))["facts"]["us-gaap"]
    accn = latest["accession"]
    end = latest["period_end"]

    def instant(concept: str) -> float:
        hits = [
            row["val"]
            for row in facts[concept]["units"]["USD"]
            if row.get("accn") == accn and row.get("end") == end and "start" not in row
        ]
        assert len(set(hits)) == 1
        return float(hits[0])

    cash = instant("CashAndCashEquivalentsAtCarryingValue")
    ltd = instant("LongTermDebt")
    current = instant("LongTermDebtCurrent")
    noncurrent = instant("LongTermDebtNoncurrent")
    commercial = instant("CommercialPaper")
    equity = instant("StockholdersEquity")
    assert ltd == current + noncurrent
    assert latest["cash_usd"] == cash
    assert latest["debt_usd"] == ltd + commercial
    assert latest["equity_usd"] == equity
    assert latest["net_debt_usd"] == latest["debt_usd"] - cash
    assert latest["debt_equity"] == latest["debt_usd"] / equity
    assert latest["operating_cash_flow_usd"] is None
    assert latest["free_cash_flow_usd"] is None


def test_asgi_three_names_and_rejects() -> None:
    for ticker in ("AAPL", "NVDA", "CVX"):
        status, body = tp.asgi_json(
            "GET", f"/api/research-desk/company-financing?ticker={ticker}&as_of={ASOF}"
        )
        assert status == 200 and body["ok"] is True
        assert body["data"]["ticker"] == ticker
        assert body["data"]["status"] in {"ok", "partial"}
    status, body = tp.asgi_json(
        "GET", "/api/research-desk/company-financing?ticker=MSFT"
    )
    assert status == 200 and body["data"]["status"] == "invalid"
    status, body = tp.asgi_json(
        "GET", "/api/research-desk/company-financing?ticker=AAPL&as_of=2026-12-28"
    )
    assert body["data"]["reason"] == "as_of_must_be_fixed_cutoff"
    status, body = tp.asgi_json(
        "GET",
        "/api/research-desk/company-financing?ticker=AAPL&source_profile=reviewed_live",
    )
    assert body["data"]["reason"] == "unexpected_query_parameter"


def test_twenty_six_route_diff_against_nav_final() -> None:
    mismatches = []
    compared = 0
    for url in ROUTES:
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True, url
        stem = url.split("?")[0].split("/")[-1]
        parent = json.loads((PARENT_OUT / f"{stem}.json").read_text(encoding="utf-8"))
        compared += 1
        if drop(body, VOLATILE) != drop(parent, VOLATILE):
            mismatches.append(url)
    cal_status, cal_body = tp.asgi_json("GET", "/api/research-desk/earnings-calendar")
    assert cal_status == 200 and cal_body["ok"] is True
    parent_cal = json.loads(
        (PARENT_OUT / "earnings-calendar.json").read_text(encoding="utf-8")
    )
    compared += 1
    if drop(cal_body, VOLATILE) != drop(parent_cal, VOLATILE):
        mismatches.append("/api/research-desk/earnings-calendar")
    for name in ("AMAT", "LRCX", "KLAC", "ACMR", "AEHR"):
        url = f"/api/research-desk/candidate-company-operating-history?ticker={name}&as_of={ASOF}"
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True
        ref = json.loads(
            (PARENT / "out" / "combined_asgi" / f"{name}.json").read_text(
                encoding="utf-8"
            )
        )
        compared += 1
        if body["data"] != ref["data"]:
            mismatches.append(url)
    assert compared == 26
    assert mismatches == []


@pytest.mark.parametrize(
    "kwargs,check",
    [
        ({"cash_conflict": True}, "cash"),
        ({"overlap_debt": True}, "debt"),
        ({"ytd_cash_flow": True}, "cf"),
        ({"future_filed": True}, "future"),
        ({"restated_cash": True}, "restate"),
        ({"nonpositive_equity": True}, "equity"),
    ],
)
def test_adversarial_fixtures(tmp_path: Path, kwargs: dict, check: str) -> None:
    zip_path, sub_dir, pins = _write_fixture(_fixture_dir(tmp_path), **kwargs)
    payload = build_company_financing(
        "AAPL",
        ASOF,
        zip_path=zip_path,
        submissions_dir=sub_dir,
        pins=pins,
        require_pins=False,
    )
    assert payload["status"] in {"ok", "partial"}
    latest = payload["rows"][0]
    if check == "cash":
        assert latest["cash_usd"] is None
    elif check == "debt":
        assert latest["debt_usd"] is None
    elif check == "cf":
        assert latest["operating_cash_flow_usd"] is None
        assert latest["free_cash_flow_usd"] is None
    elif check == "future":
        assert all(
            row["period_end"] != "2026-03-28" or row["filed"] <= ASOF
            for row in payload["rows"]
        )
        assert all(row["filed"] <= ASOF for row in payload["rows"])
    elif check == "restate":
        original = next(
            row for row in payload["rows"] if row["period_end"] == "2025-12-27"
        )
        assert original["cash_usd"] == 100.0
    elif check == "equity":
        assert latest["equity_usd"] == 0.0
        assert latest["debt_equity"] is None


def test_parent_nav_final_untouched() -> None:
    digest = hashlib.sha256((PARENT / "RELEASE_REPORT.md").read_bytes()).hexdigest()
    assert digest == "edd5e1a59c40f2dd44162820260c6cf98d8abc7dfde72de1e52f35c1527220b1"
    assert (PARENT / "RELEASE_REPORT.md").stat().st_size == 3444


def test_parent_financing_untouched_and_original_three_stable() -> None:
    report = FINANCING_PARENT / "RELEASE_REPORT.md"
    manifest = FINANCING_PARENT / "SOURCE_MANIFEST.json"
    assert hashlib.sha256(report.read_bytes()).hexdigest() == (
        "df43e9f17f3135061765677eae0b626e59e65589804493bb1fc225fd32196260"
    )
    assert report.stat().st_size == 4095
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == (
        "b7abdded6e65e55accf38a62c04eb21b0b4dae778fce31eb527bf3d88cc74581"
    )
    assert manifest.stat().st_size == 3105
    for ticker in ORIGINAL_TICKERS:
        payload = build_company_financing(ticker, ASOF)
        sealed = json.loads(
            (FINANCING_PARENT / "out" / f"company-financing-{ticker}.json").read_text(
                encoding="utf-8"
            )
        )["data"]
        assert payload == sealed


def _assert_contract(payload: dict, ticker: str) -> None:
    assert CONTRACT_KEYS.issubset(payload)
    assert payload["read_only"] is True
    assert payload["research_only"] is True
    assert payload["promotion"] is False
    assert payload["qualification"] is False
    assert payload["ticker"] == ticker
    assert payload["as_of"] == ASOF
    assert payload["status"] in {"ok", "partial"}
    assert 4 <= len(payload["rows"]) <= 8
    for row in payload["rows"]:
        assert ROW_KEYS.issubset(row)
        assert row["period_end"] <= ASOF
        if row["equity_usd"] is not None and row["equity_usd"] <= 0:
            assert row["debt_equity"] is None
        if row["debt_usd"] is None or row["cash_usd"] is None:
            assert row["net_debt_usd"] is None
        else:
            assert row["net_debt_usd"] == row["debt_usd"] - row["cash_usd"]
        if row["operating_cash_flow_usd"] is None or row["capex_usd"] is None:
            assert row["free_cash_flow_usd"] is None
        if row["fiscal_period"].endswith("FY"):
            assert row["form"] == "10-K"
        for receipts in row["receipts"].values():
            for receipt in receipts:
                assert receipt["filed"] <= ASOF
                assert receipt["accepted_at"].endswith("Z")
                assert receipt["unit"] == "USD"
                assert receipt["source_sha256"]
                assert receipt["accession"] == row["accession"]


def test_semicap_five_names_contract() -> None:
    for ticker in SEMICAP_TICKERS:
        _assert_contract(build_company_financing(ticker, ASOF), ticker)


def _instant(facts: dict, concept: str, accn: str, end: str) -> float | None:
    rows = ((facts.get(concept) or {}).get("units") or {}).get("USD") or []
    hits = [
        row["val"]
        for row in rows
        if row.get("accn") == accn and row.get("end") == end and "start" not in row
    ]
    values = set(hits)
    if len(values) != 1:
        return None
    return float(hits[0])


def test_independent_recompute_semicap_latest() -> None:
    expected = {
        "AMAT": "0000006951",
        "LRCX": "0000707549",
        "KLAC": "0000319201",
        "ACMR": "0001680062",
        "AEHR": "0001040470",
    }
    with zipfile.ZipFile(r"D:/TradingBot/data/sec/companyfacts.zip") as archive:
        members = {
            ticker: json.loads(archive.read(f"CIK{cik}.json"))["facts"]["us-gaap"]
            for ticker, cik in expected.items()
        }
    amat = build_company_financing("AMAT", ASOF)["rows"][0]
    facts = members["AMAT"]
    cash = _instant(
        facts,
        "CashAndCashEquivalentsAtCarryingValue",
        amat["accession"],
        amat["period_end"],
    )
    current = _instant(
        facts, "LongTermDebtCurrent", amat["accession"], amat["period_end"]
    )
    noncurrent = _instant(
        facts, "LongTermDebtNoncurrent", amat["accession"], amat["period_end"]
    )
    short_term = _instant(
        facts, "ShortTermBorrowings", amat["accession"], amat["period_end"]
    )
    equity = _instant(
        facts, "StockholdersEquity", amat["accession"], amat["period_end"]
    )
    assert amat["cash_usd"] == cash
    assert amat["debt_usd"] == current + noncurrent + short_term
    assert amat["equity_usd"] == equity
    assert amat["net_debt_usd"] == amat["debt_usd"] - cash
    lrcx = build_company_financing("LRCX", ASOF)["rows"][0]
    facts = members["LRCX"]
    assert lrcx["cash_usd"] == _instant(
        facts,
        "CashAndCashEquivalentsAtCarryingValue",
        lrcx["accession"],
        lrcx["period_end"],
    )
    assert (
        _instant(
            facts,
            "LongTermDebtAndCapitalLeaseObligations",
            lrcx["accession"],
            lrcx["period_end"],
        )
        is not None
    )
    assert lrcx["debt_usd"] is None
    assert lrcx["net_debt_usd"] is None
    klac = build_company_financing("KLAC", ASOF)["rows"][0]
    facts = members["KLAC"]
    ltd = _instant(facts, "LongTermDebt", klac["accession"], klac["period_end"])
    assert (
        _instant(facts, "LongTermDebtCurrent", klac["accession"], klac["period_end"])
        is None
    )
    assert klac["debt_usd"] == ltd
    assert klac["cash_usd"] == _instant(
        facts,
        "CashAndCashEquivalentsAtCarryingValue",
        klac["accession"],
        klac["period_end"],
    )
    acmr = build_company_financing("ACMR", ASOF)["rows"][0]
    facts = members["ACMR"]
    ltd = _instant(facts, "LongTermDebt", acmr["accession"], acmr["period_end"])
    current = _instant(
        facts, "LongTermDebtCurrent", acmr["accession"], acmr["period_end"]
    )
    noncurrent = _instant(
        facts, "LongTermDebtNoncurrent", acmr["accession"], acmr["period_end"]
    )
    short_term = _instant(
        facts, "ShortTermBorrowings", acmr["accession"], acmr["period_end"]
    )
    assert ltd == current + noncurrent
    assert acmr["debt_usd"] == ltd + short_term
    aehr = build_company_financing("AEHR", ASOF)["rows"][0]
    facts = members["AEHR"]
    assert aehr["cash_usd"] == _instant(
        facts,
        "CashAndCashEquivalentsAtCarryingValue",
        aehr["accession"],
        aehr["period_end"],
    )
    assert aehr["debt_usd"] is None
    assert aehr["equity_usd"] == _instant(
        facts, "StockholdersEquity", aehr["accession"], aehr["period_end"]
    )
    assert aehr["operating_cash_flow_usd"] is not None
    assert aehr["free_cash_flow_usd"] == (
        aehr["operating_cash_flow_usd"] - aehr["capex_usd"]
    )


def test_asgi_semicap_names_and_unsupported() -> None:
    for ticker in SEMICAP_TICKERS:
        status, body = tp.asgi_json(
            "GET", f"/api/research-desk/company-financing?ticker={ticker}&as_of={ASOF}"
        )
        assert status == 200 and body["ok"] is True
        assert body["data"]["ticker"] == ticker
        assert body["data"]["status"] in {"ok", "partial"}
        assert 4 <= len(body["data"]["rows"]) <= 8
    status, body = tp.asgi_json(
        "GET", "/api/research-desk/company-financing?ticker=MSFT"
    )
    assert status == 200 and body["data"]["status"] == "invalid"
    assert body["data"]["reason"] == "ticker_not_reviewed"
    status, body = tp.asgi_json(
        "GET", "/api/research-desk/company-financing?ticker=AMD"
    )
    assert body["data"]["reason"] == "ticker_not_reviewed"
