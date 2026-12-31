"""Quarterly operating history: original filed cutoff, YTD derivation, fail-closed tenant."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any, TypedDict

import pytest

from core.research_company_operating_history import (
    ALLOWLIST,
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    SCHEMA_ID,
    assemble_company_operating_history,
    parse_iso_as_of,
    research_company_operating_history_contract,
)

AS_OF = "2024-12-31"
CIK = "0000320193"


class _AnnualFiling(TypedDict):
    start: str
    end: str
    filed: str
    accn: str
    form: str
    fp: str
    fy: int


def _fact(
    *,
    val: float | int,
    start: str,
    end: str,
    filed: str,
    accn: str,
    form: str,
    fp: str,
    fy: int,
    frame: str | None = None,
) -> dict[str, object]:
    return {
        "start": start,
        "end": end,
        "val": val,
        "accn": accn,
        "fy": fy,
        "fp": fp,
        "form": form,
        "filed": filed,
        "frame": frame,
    }


def _usd(rows: list[dict[str, object]], extra_units: dict[str, list] | None = None) -> dict[str, object]:
    units: dict[str, object] = {"USD": rows}
    if extra_units:
        units.update(extra_units)
    return {"units": units}


def _dei_row(*, end: str, filed: str, accn: str, form: str, fp: str, fy: int) -> dict[str, object]:
    return {"end": end, "val": end, "accn": accn, "fy": fy, "fp": fp, "form": form, "filed": filed}


def _dei_originals() -> dict[str, object]:
    rows = [
        _dei_row(end="2022-12-31", filed="2023-02-03", accn="0000320193-23-000006", form="10-Q", fp="Q1", fy=2023),
        _dei_row(end="2023-04-01", filed="2023-05-05", accn="0000320193-23-000064", form="10-Q", fp="Q2", fy=2023),
        _dei_row(end="2023-07-01", filed="2023-08-04", accn="0000320193-23-000077", form="10-Q", fp="Q3", fy=2023),
        _dei_row(end="2023-09-30", filed="2023-11-03", accn="0000320193-23-000106", form="10-K", fp="FY", fy=2023),
        _dei_row(end="2023-12-30", filed="2024-02-02", accn="0000320193-24-000006", form="10-Q", fp="Q1", fy=2024),
        _dei_row(end="2024-03-30", filed="2024-05-03", accn="0000320193-24-000069", form="10-Q", fp="Q2", fy=2024),
        _dei_row(end="2024-06-29", filed="2024-08-02", accn="0000320193-24-000081", form="10-Q", fp="Q3", fy=2024),
        _dei_row(end="2024-09-28", filed="2024-11-01", accn="0000320193-24-000123", form="10-K", fp="FY", fy=2024),
    ]
    return {"units": {"dei": rows}}


def _quarter_rows() -> dict[str, list[dict[str, object]]]:
    """Two fiscal years of original prints plus a later restated comparative."""
    # FY2023: Q1-Q3 original, FY annual, cash-flow YTD.
    specs = [
        ("Q1", "2022-10-01", "2022-12-31", "2023-02-03", "0000320193-23-000006", 100, 40, 30, 20, 5, 90, 90),
        ("Q2", "2023-01-01", "2023-04-01", "2023-05-05", "0000320193-23-000064", 110, 44, 33, None, None, 180, 181),
        ("Q3", "2023-04-02", "2023-07-01", "2023-08-04", "0000320193-23-000077", 120, 48, 36, None, None, 270, 272),
    ]
    revenue = []
    oi = []
    ni = []
    ocf = []
    capex = []
    ytd_ocf = {"Q1": 20, "Q2": 45, "Q3": 75}
    ytd_capex = {"Q1": 5, "Q2": 12, "Q3": 20}
    ytd_end = {"Q1": "2022-12-31", "Q2": "2023-04-01", "Q3": "2023-07-01"}
    ytd_start = "2022-10-01"
    for fp, start, end, filed, accn, rev, opi, net, _c, _k, _d1, _d2 in specs:
        revenue.append(_fact(val=rev, start=start, end=end, filed=filed, accn=accn, form="10-Q", fp=fp, fy=2023))
        oi.append(_fact(val=opi, start=start, end=end, filed=filed, accn=accn, form="10-Q", fp=fp, fy=2023))
        ni.append(_fact(val=net, start=start, end=end, filed=filed, accn=accn, form="10-Q", fp=fp, fy=2023))
        ocf_start = ytd_start if fp != "Q1" else start
        ocf.append(
            _fact(
                val=ytd_ocf[fp],
                start=ocf_start,
                end=ytd_end[fp],
                filed=filed,
                accn=accn,
                form="10-Q",
                fp=fp,
                fy=2023,
            )
        )
        capex.append(
            _fact(
                val=ytd_capex[fp],
                start=ocf_start,
                end=ytd_end[fp],
                filed=filed,
                accn=accn,
                form="10-Q",
                fp=fp,
                fy=2023,
            )
        )
        if fp != "Q1":
            revenue.append(
                _fact(
                    val={"Q2": 210, "Q3": 330}[fp],
                    start=ytd_start,
                    end=end,
                    filed=filed,
                    accn=accn,
                    form="10-Q",
                    fp=fp,
                    fy=2023,
                )
            )
    # Later comparative reprint of Q1 with restated revenue, filed after original.
    revenue.append(
        _fact(
            val=90,
            start="2022-10-01",
            end="2022-12-31",
            filed="2024-02-02",
            accn="0000320193-24-000006",
            form="10-Q",
            fp="Q1",
            fy=2024,
        )
    )
    annual = _AnnualFiling(
        start="2022-10-01",
        end="2023-09-30",
        filed="2023-11-03",
        accn="0000320193-23-000106",
        form="10-K",
        fp="FY",
        fy=2023,
    )
    revenue.append(_fact(val=460, **annual))
    oi.append(_fact(val=184, **annual))
    ni.append(_fact(val=138, **annual))
    ocf.append(_fact(val=100, **annual))
    capex.append(_fact(val=28, **annual))

    # FY2024 Q1-Q3 so the history can exceed a handful of quarters when combined with FY2023.
    fy24 = [
        ("Q1", "2023-10-01", "2023-12-30", "2024-02-02", "0000320193-24-000006", 130, 52, 39, 25, 6),
        ("Q2", "2023-12-31", "2024-03-30", "2024-05-03", "0000320193-24-000069", 140, 56, 42, None, None),
        ("Q3", "2024-03-31", "2024-06-29", "2024-08-02", "0000320193-24-000081", 150, 60, 45, None, None),
    ]
    ytd_ocf_24 = {"Q1": 25, "Q2": 55, "Q3": 90}
    ytd_capex_24 = {"Q1": 6, "Q2": 14, "Q3": 23}
    for fp, start, end, filed, accn, rev, opi, net, _c, _k in fy24:
        revenue.append(_fact(val=rev, start=start, end=end, filed=filed, accn=accn, form="10-Q", fp=fp, fy=2024))
        oi.append(_fact(val=opi, start=start, end=end, filed=filed, accn=accn, form="10-Q", fp=fp, fy=2024))
        ni.append(_fact(val=net, start=start, end=end, filed=filed, accn=accn, form="10-Q", fp=fp, fy=2024))
        ocf_start = "2023-10-01" if fp != "Q1" else start
        ocf.append(
            _fact(val=ytd_ocf_24[fp], start=ocf_start, end=end, filed=filed, accn=accn, form="10-Q", fp=fp, fy=2024)
        )
        capex.append(
            _fact(val=ytd_capex_24[fp], start=ocf_start, end=end, filed=filed, accn=accn, form="10-Q", fp=fp, fy=2024)
        )
    annual24 = _AnnualFiling(
        start="2023-10-01",
        end="2024-09-28",
        filed="2024-11-01",
        accn="0000320193-24-000123",
        form="10-K",
        fp="FY",
        fy=2024,
    )
    revenue.append(_fact(val=580, **annual24))
    oi.append(_fact(val=232, **annual24))
    ni.append(_fact(val=174, **annual24))
    ocf.append(_fact(val=120, **annual24))
    capex.append(_fact(val=32, **annual24))
    return {
        "revenue": revenue,
        "oi": oi,
        "ni": ni,
        "ocf": ocf,
        "capex": capex,
    }


def _payload(**overrides: object) -> dict[str, Any]:
    rows = _quarter_rows()
    facts = {
        "us-gaap": {
            "RevenueFromContractWithCustomerExcludingAssessedTax": _usd(rows["revenue"]),
            "OperatingIncomeLoss": _usd(rows["oi"]),
            "NetIncomeLoss": _usd(rows["ni"]),
            "NetCashProvidedByUsedInOperatingActivities": _usd(rows["ocf"]),
            "PaymentsToAcquirePropertyPlantAndEquipment": _usd(rows["capex"]),
        },
        "dei": {"DocumentPeriodEndDate": _dei_originals()},
    }
    payload = {"cik": 320193, "entityName": "Apple Inc.", "facts": facts}
    payload.update(overrides)
    return payload


def _write_zip(path: Path, members: dict[str, object]) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        for name, payload in members.items():
            archive.writestr(name, json.dumps(payload))


def _write_cik_map(compact: Path, rows: list[tuple[str, str]] | None = None) -> None:
    lines = ["code,cik,how,sp_names,sec_name,indices,delisted,active_now"]
    for code, cik in rows or [("AAPL", CIK)]:
        lines.append(f"{code},{cik},symbol+name,{code},{code},sp500,False,True")
    (compact / "cik_map.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _scope(tmp_path: Path, payload: dict[str, object] | None = None) -> dict[str, str]:
    compact = tmp_path / "compact"
    compact.mkdir(parents=True, exist_ok=True)
    _write_cik_map(compact)
    zip_path = tmp_path / "companyfacts.zip"
    _write_zip(zip_path, {f"CIK{CIK}.json": payload or _payload()})
    return {
        "compact_dir": str(compact),
        "companyfacts_zip": str(zip_path),
        "source_profile": "test_fixture",
    }


def _assemble(tmp_path: Path, **kwargs: Any) -> dict:
    payload_doc = kwargs.pop("payload", None)
    as_of = str(kwargs.pop("as_of", AS_OF))
    ticker = str(kwargs.pop("ticker", "AAPL"))
    audience = str(kwargs.pop("audience", AUDIENCE_OPERATOR))
    scope = kwargs.pop("scope", None)
    if scope is None:
        scope = _scope(tmp_path, payload_doc if isinstance(payload_doc, dict) else None)
    return assemble_company_operating_history(ticker, as_of, scope, audience=audience)


def _quarter(payload: dict, end: str) -> dict:
    for row in payload["quarters"]:
        if row["end"] == end:
            return row
    raise AssertionError(f"missing quarter ending {end}")


def test_contract_and_parse_as_of() -> None:
    contract = research_company_operating_history_contract()
    assert contract["schema_id"] == SCHEMA_ID
    assert contract["defaults"]["audience"] == AUDIENCE_TENANT
    assert contract["pit_certified"] is False
    assert contract["promotion"] is False
    assert "AAPL" in ALLOWLIST
    assert parse_iso_as_of("2024-12-31") is not None
    assert parse_iso_as_of("2024-12-31T00:00:00") is None
    assert parse_iso_as_of("2024-13-01") is None


def test_tenant_fail_closed_without_local_reads(tmp_path: Path) -> None:
    payload = assemble_company_operating_history("AAPL", AS_OF, _scope(tmp_path), audience=AUDIENCE_TENANT)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_local_reads_forbidden"
    assert payload["authorized"] is False
    assert payload["quarters"] == []
    assert payload["provenance"]["local_reads"] is False
    assert payload["consensus"] is None
    assert payload["recommendation"] is None


def test_original_print_preferred_over_later_restatement(tmp_path: Path) -> None:
    payload = _assemble(tmp_path)
    q1 = _quarter(payload, "2022-12-31")
    assert q1["revenue"]["status"] == "measured"
    assert q1["revenue"]["raw"] == 100
    assert q1["revenue"]["provenance"]["accn"] == "0000320193-23-000006"
    assert q1["revenue"]["provenance"]["filed"] == "2023-02-03"
    assert q1["revenue"]["provenance"]["original"] is True
    assert "later_restatement_ignored" in payload["warnings"]


def test_as_of_cutoff_hides_later_filings(tmp_path: Path) -> None:
    payload = _assemble(tmp_path, as_of="2023-04-15")
    ends = [row["end"] for row in payload["quarters"]]
    assert "2023-04-01" not in ends
    assert "2022-12-31" in ends
    q1 = _quarter(payload, "2022-12-31")
    assert q1["revenue"]["raw"] == 100


def test_ytd_cash_flow_is_derived_not_treated_as_quarter(tmp_path: Path) -> None:
    payload = _assemble(tmp_path)
    q2 = _quarter(payload, "2023-04-01")
    assert q2["operating_cash_flow"]["status"] == "measured"
    assert q2["operating_cash_flow"]["raw"] == 25
    assert q2["operating_cash_flow"]["derived"] is True
    assert q2["operating_cash_flow"]["derivation"] == "derived_ytd_minus_prior_same_fiscal_year"
    q3 = _quarter(payload, "2023-07-01")
    assert q3["operating_cash_flow"]["raw"] == 30
    assert q3["operating_cash_flow"]["derived"] is True
    q1 = _quarter(payload, "2022-12-31")
    assert q1["operating_cash_flow"]["raw"] == 20
    assert q1["operating_cash_flow"]["derived"] is False


def test_q4_derived_annual_minus_first_three(tmp_path: Path) -> None:
    payload = _assemble(tmp_path)
    q4 = _quarter(payload, "2023-09-30")
    assert q4["fiscal_period"] == "Q4"
    assert q4["revenue"]["status"] == "measured"
    assert q4["revenue"]["raw"] == 130
    assert q4["revenue"]["derived"] is True
    assert q4["revenue"]["derivation"] == "derived_q4_annual_minus_first_three"
    assert q4["operating_cash_flow"]["raw"] == 25
    assert q4["capex"]["raw"] == 8
    assert q4["operating_margin"]["status"] == "measured"


def test_missing_stays_unknown(tmp_path: Path) -> None:
    doc = _payload()
    del doc["facts"]["us-gaap"]["OperatingIncomeLoss"]
    payload = _assemble(tmp_path, payload=doc)
    q1 = _quarter(payload, "2022-12-31")
    assert q1["operating_income"]["status"] == "unmeasured"
    assert q1["operating_income"]["raw"] is None
    assert q1["operating_margin"]["status"] == "unmeasured"
    assert q1["revenue"]["raw"] == 100


def test_impossible_fiscal_dates_rejected(tmp_path: Path) -> None:
    doc = _payload()
    rows = doc["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"]
    rows.append(
        _fact(
            val=1,
            start="2024-02-31",
            end="2024-03-30",
            filed="2024-05-03",
            accn="0000320193-24-000069",
            form="10-Q",
            fp="Q2",
            fy=2024,
        )
    )
    rows.append(
        _fact(
            val=2,
            start="2024-06-29",
            end="2024-03-31",
            filed="2024-08-02",
            accn="0000320193-24-000081",
            form="10-Q",
            fp="Q3",
            fy=2024,
        )
    )
    payload = _assemble(tmp_path, payload=doc)
    assert "impossible_fiscal_dates_rejected" in payload["warnings"]
    q2 = _quarter(payload, "2024-03-30")
    assert q2["net_income"]["raw"] == 42


def test_unit_conflict_fail_closed(tmp_path: Path) -> None:
    doc = _payload()
    doc["facts"]["us-gaap"]["NetIncomeLoss"] = _usd(
        doc["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"],
        extra_units={
            "EUR": [
                {
                    "val": 1,
                    "start": "2022-10-01",
                    "end": "2022-12-31",
                    "filed": "2023-02-03",
                    "accn": "0000320193-23-000006",
                    "form": "10-Q",
                    "fp": "Q1",
                    "fy": 2023,
                }
            ]
        },
    )
    payload = _assemble(tmp_path, payload=doc)
    q1 = _quarter(payload, "2022-12-31")
    assert q1["net_income"]["status"] in {"unmeasured", "invalid_unit", "conflict"}
    assert q1["net_income"]["raw"] is None
    assert q1["revenue"]["status"] == "measured"


def test_alias_conflict_fail_closed(tmp_path: Path) -> None:
    doc = _payload()
    doc["facts"]["us-gaap"]["Revenues"] = _usd(
        [
            _fact(
                val=999,
                start="2022-10-01",
                end="2022-12-31",
                filed="2023-02-03",
                accn="0000320193-23-000006",
                form="10-Q",
                fp="Q1",
                fy=2023,
            )
        ]
    )
    payload = _assemble(tmp_path, payload=doc)
    q1 = _quarter(payload, "2022-12-31")
    assert q1["revenue"]["status"] == "conflict"
    assert q1["revenue"]["raw"] is None
    assert q1["operating_margin"]["status"] == "unmeasured"


def test_receipts_include_accession_tag_period(tmp_path: Path) -> None:
    payload = _assemble(tmp_path)
    assert payload["receipts"]
    assert any(item["accn"] == "0000320193-23-000006" for item in payload["receipts"])
    q1 = _quarter(payload, "2022-12-31")
    assert q1["revenue"]["provenance"]["tag"] == "RevenueFromContractWithCustomerExcludingAssessedTax"
    assert payload["quarter_count"] <= 12
    assert payload["pit_certified"] is False
    assert payload["alpha"] is None
    dumped = json.dumps(payload)
    assert str(tmp_path) not in dumped


def test_actual_aapl_nvda_cvx_smoke() -> None:
    zip_path = Path(r"D:/TradingBot/data/sec/companyfacts.zip")
    compact = Path(r"D:/TradingBot/data/eodhd/compact")
    submissions = Path(
        r"D:/TradingBot/schwab_skill/validation_artifacts/omega2/report93_company_operating_history/sec_submissions"
    )
    if not zip_path.is_file() or not (compact / "cik_map.csv").is_file():
        pytest.skip("authorized local companyfacts zip or compact cik_map is unavailable")
    if not (submissions / "CIK0000320193.json").is_file():
        pytest.skip("official SEC submissions evidence for AAPL/NVDA/CVX is unavailable")
    scope = {
        "compact_dir": str(compact.resolve()),
        "companyfacts_zip": str(zip_path.resolve()),
        "submissions_dir": str(submissions.resolve()),
        "source_profile": "reviewed_live",
    }
    aapl = assemble_company_operating_history("AAPL", "2026-12-29", scope, audience=AUDIENCE_OPERATOR)
    nvda = assemble_company_operating_history("NVDA", "2026-12-29", scope, audience=AUDIENCE_OPERATOR)
    cvx = assemble_company_operating_history("CVX", "2026-12-29", scope, audience=AUDIENCE_OPERATOR)
    for payload, cik in ((aapl, "0000320193"), (nvda, "0001045810"), (cvx, "0000093410")):
        assert payload["identity"]["cik"] == cik
        assert payload["provenance"]["companyfacts"]["extracted"] is False
        assert payload["provenance"]["companyfacts"]["bytes"] <= 16_000_000
        assert payload["provenance"]["submissions"]["hashed_exact_parsed_bytes"] is True
        assert payload["quarter_count"] <= 12
        assert payload["pit_certified"] is False
        assert payload["consensus"] is None
        assert payload["recommendation"] is None
        assert payload["alpha"] is None
        assert payload["identity"]["identity_basis"] == "latest_known_cik_map"
        assert payload["identity"]["historical_pit"] is False
        assert payload["identity"]["how"] == "symbol+name"
        assert payload["promotion"] is False
        assert payload["source_profile"] == "reviewed_live"
        assert payload["pit_eligible"] is False
        assert payload["backtest_eligible"] is False
        assert payload["provenance"]["report_end_source"] == "sec_submissions_reportDate"
        if payload["status"] == "unavailable":
            assert payload["reason"] == "no_measured_quarterly_drivers"
            assert payload["quarters"] == []
            continue
        assert payload["status"] in {"ok", "partial"}
        assert payload["quarter_count"] == 12
        assert payload["quarters"]
        assert payload["receipts"]
        assert all(item.get("accepted_at") for item in payload["receipts"])
        assert all(item.get("availability_basis") == "intraday_acceptance" for item in payload["receipts"])
        latest = payload["quarters"][0]
        measured = [
            latest[key]
            for key in ("revenue", "operating_margin", "net_income", "operating_cash_flow", "capex")
            if latest[key]["status"] == "measured"
        ]
        assert measured
        for field in measured:
            filed = (field.get("provenance") or {}).get("filed")
            assert filed is None or filed <= "2026-12-29"
