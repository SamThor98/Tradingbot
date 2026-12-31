"""Report 93 red-team: restatement leakage, YTD, cutoff, tenant, units."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

from core.research_company_operating_history import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    assemble_company_operating_history,
)

AS_OF = "2024-12-31"
CIK = "0000320193"


def _fact(**kwargs: object) -> dict[str, object]:
    row = {
        "val": kwargs["val"],
        "start": kwargs["start"],
        "end": kwargs["end"],
        "filed": kwargs["filed"],
        "accn": kwargs["accn"],
        "form": kwargs["form"],
        "fp": kwargs["fp"],
        "fy": kwargs["fy"],
    }
    return row


def _dei_row(*, end: str, filed: str, accn: str, form: str, fp: str, fy: int) -> dict[str, object]:
    return {"end": end, "val": end, "accn": accn, "fy": fy, "fp": fp, "form": form, "filed": filed}


def _submissions_payload(
    *,
    cik: str = CIK,
    rows: list[dict[str, str]] | None = None,
) -> dict[str, object]:
    rows = rows or []
    return {
        "cik": cik,
        "name": "Apple Inc.",
        "filings": {
            "recent": {
                "accessionNumber": [row["accn"] for row in rows],
                "form": [row["form"] for row in rows],
                "filingDate": [row["filed"] for row in rows],
                "reportDate": [row["report_end"] for row in rows],
                "acceptanceDateTime": [
                    row["accepted_at"] if "accepted_at" in row else f"{row['filed']}T16:00:00.000Z" for row in rows
                ],
            },
            "files": [],
        },
    }


def _write_scope(
    tmp_path: Path,
    facts: dict,
    *,
    dei: list[dict[str, object]] | None = None,
    cik_rows: str | None = None,
    members: dict[str, object] | None = None,
    submissions: dict[str, object] | None = None,
) -> dict[str, str]:
    compact = tmp_path / "compact"
    compact.mkdir(parents=True, exist_ok=True)
    (compact / "cik_map.csv").write_text(
        cik_rows
        or (
            "code,cik,how,sp_names,sec_name,indices,delisted,active_now\n"
            f"AAPL,{CIK},symbol+name,AAPL,AAPL,sp500,False,True\n"
        ),
        encoding="utf-8",
    )
    zip_path = tmp_path / "companyfacts.zip"
    payload = {
        "cik": 320193,
        "entityName": "Apple Inc.",
        "facts": {
            "us-gaap": facts,
            "dei": {"DocumentPeriodEndDate": {"units": {"dei": dei or []}}},
        },
    }
    with zipfile.ZipFile(zip_path, "w") as archive:
        if members is None:
            archive.writestr(f"CIK{CIK}.json", json.dumps(payload))
        else:
            for name, body in members.items():
                archive.writestr(name, json.dumps(body) if not isinstance(body, (bytes, str)) else body)
    scope = {
        "compact_dir": str(compact.resolve()),
        "companyfacts_zip": str(zip_path.resolve()),
        "source_profile": "test_fixture",
    }
    if submissions is not None:
        submissions_dir = tmp_path / "submissions"
        submissions_dir.mkdir(parents=True, exist_ok=True)
        (submissions_dir / f"CIK{CIK}.json").write_text(json.dumps(submissions), encoding="utf-8")
        scope["submissions_dir"] = str(submissions_dir.resolve())
    return scope


def test_later_restatement_does_not_leak_into_original_quarter(tmp_path: Path) -> None:
    facts = {
        "RevenueFromContractWithCustomerExcludingAssessedTax": {
            "units": {
                "USD": [
                    _fact(
                        val=100,
                        start="2022-10-01",
                        end="2022-12-31",
                        filed="2023-02-03",
                        accn="0000320193-23-000006",
                        form="10-Q",
                        fp="Q1",
                        fy=2023,
                    ),
                    _fact(
                        val=1,
                        start="2022-10-01",
                        end="2022-12-31",
                        filed="2024-02-02",
                        accn="0000320193-24-000006",
                        form="10-Q",
                        fp="Q1",
                        fy=2024,
                    ),
                ]
            }
        }
    }
    payload = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        _write_scope(
            tmp_path,
            facts,
            dei=[
                _dei_row(
                    end="2022-12-31", filed="2023-02-03", accn="0000320193-23-000006", form="10-Q", fp="Q1", fy=2023
                ),
                _dei_row(
                    end="2023-12-30", filed="2024-02-02", accn="0000320193-24-000006", form="10-Q", fp="Q1", fy=2024
                ),
            ],
        ),
        audience=AUDIENCE_OPERATOR,
    )
    q1 = payload["quarters"][0]
    assert q1["revenue"]["raw"] == 100
    assert q1["revenue"]["provenance"]["filed"] == "2023-02-03"
    assert q1["revenue"]["raw"] != 1


def test_ytd_only_without_prior_quarter_stays_unknown(tmp_path: Path) -> None:
    facts = {
        "NetCashProvidedByUsedInOperatingActivities": {
            "units": {
                "USD": [
                    _fact(
                        val=45,
                        start="2022-10-01",
                        end="2023-04-01",
                        filed="2023-05-05",
                        accn="0000320193-23-000064",
                        form="10-Q",
                        fp="Q2",
                        fy=2023,
                    )
                ]
            }
        }
    }
    payload = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        _write_scope(
            tmp_path,
            facts,
            dei=[
                _dei_row(
                    end="2023-04-01", filed="2023-05-05", accn="0000320193-23-000064", form="10-Q", fp="Q2", fy=2023
                )
            ],
        ),
        audience=AUDIENCE_OPERATOR,
    )
    if payload["quarters"]:
        row = payload["quarters"][0]
        assert row["operating_cash_flow"]["status"] == "unmeasured"
        assert row["operating_cash_flow"]["raw"] is None
        assert row["start"] != "2022-10-01" or row["fiscal_period"] == "Q1"
        assert row["operating_cash_flow"]["reason"] in {
            "ytd_flow_not_a_quarter",
            "original_quarterly_fact_unavailable",
            "q4_derivation_unavailable",
        }
    else:
        assert payload["status"] == "unavailable"
        assert payload["reason"] == "no_measured_quarterly_drivers"


def test_tenant_and_extra_scope_fail_closed(tmp_path: Path) -> None:
    scope = _write_scope(tmp_path, {})
    tenant = assemble_company_operating_history("AAPL", AS_OF, scope, audience=AUDIENCE_TENANT)
    assert tenant["reason"] == "tenant_local_reads_forbidden"
    assert tenant["quarters"] == []
    extra = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        {**scope, "cik": CIK},
        audience=AUDIENCE_OPERATOR,
    )
    assert extra["status"] == "unavailable"
    assert extra["reason"] == "invalid_scope"


Q1_DEI = [_dei_row(end="2022-12-31", filed="2023-02-03", accn="0000320193-23-000006", form="10-Q", fp="Q1", fy=2023)]


def _q1_revenue(val: int = 100) -> dict[str, object]:
    return _fact(
        val=val,
        start="2022-10-01",
        end="2022-12-31",
        filed="2023-02-03",
        accn="0000320193-23-000006",
        form="10-Q",
        fp="Q1",
        fy=2023,
    )


def test_future_units_and_rows_do_not_suppress_earlier_usd(tmp_path: Path) -> None:
    future_usd = [
        _fact(
            val=idx,
            start="2025-01-01",
            end="2025-03-31",
            filed="2025-05-01",
            accn="0000320193-25-000010",
            form="10-Q",
            fp="Q1",
            fy=2025,
        )
        for idx in range(8001)
    ]
    facts = {
        "RevenueFromContractWithCustomerExcludingAssessedTax": {
            "units": {
                "USD": [_q1_revenue(), *future_usd],
                "EUR": [
                    _fact(
                        val=1,
                        start="2025-01-01",
                        end="2025-03-31",
                        filed="2025-05-01",
                        accn="0000320193-25-000010",
                        form="10-Q",
                        fp="Q1",
                        fy=2025,
                    )
                ],
            }
        }
    }
    payload = assemble_company_operating_history(
        "AAPL",
        "2023-04-15",
        _write_scope(tmp_path, facts, dei=Q1_DEI),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["quarters"]
    assert payload["quarters"][0]["revenue"]["raw"] == 100
    assert payload["quarters"][0]["revenue"]["status"] == "measured"
    assert "RevenueFromContractWithCustomerExcludingAssessedTax_too_many_rows" not in payload["warnings"]
    assert "RevenueFromContractWithCustomerExcludingAssessedTax_unit_mismatch" not in payload["warnings"]


def test_missing_report_end_metadata_fail_closed(tmp_path: Path) -> None:
    facts = {"RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue()]}}}
    payload = assemble_company_operating_history(
        "AAPL", AS_OF, _write_scope(tmp_path, facts, dei=[]), audience=AUDIENCE_OPERATOR
    )
    assert payload["status"] == "unavailable"
    assert payload["quarters"] == []
    assert "report_period_metadata_missing" in payload["warnings"]


def test_filed_before_fact_end_rejected(tmp_path: Path) -> None:
    facts = {
        "RevenueFromContractWithCustomerExcludingAssessedTax": {
            "units": {
                "USD": [
                    _fact(
                        val=100,
                        start="2022-10-01",
                        end="2022-12-31",
                        filed="2022-12-01",
                        accn="0000320193-23-000006",
                        form="10-Q",
                        fp="Q1",
                        fy=2023,
                    )
                ]
            }
        }
    }
    payload = assemble_company_operating_history(
        "AAPL", AS_OF, _write_scope(tmp_path, facts, dei=Q1_DEI), audience=AUDIENCE_OPERATOR
    )
    assert payload["quarters"] == []
    assert "impossible_fiscal_dates_rejected" in payload["warnings"]


def test_unrelated_q3_does_not_unlock_q4(tmp_path: Path) -> None:
    facts = {
        "RevenueFromContractWithCustomerExcludingAssessedTax": {
            "units": {
                "USD": [
                    _fact(
                        val=80,
                        start="2022-04-02",
                        end="2022-07-01",
                        filed="2022-08-05",
                        accn="0000320193-22-000070",
                        form="10-Q",
                        fp="Q3",
                        fy=2022,
                    ),
                    _fact(
                        val=460,
                        start="2022-10-01",
                        end="2023-09-30",
                        filed="2023-11-03",
                        accn="0000320193-23-000106",
                        form="10-K",
                        fp="FY",
                        fy=2023,
                    ),
                ]
            }
        }
    }
    dei = [
        _dei_row(end="2022-07-01", filed="2022-08-05", accn="0000320193-22-000070", form="10-Q", fp="Q3", fy=2022),
        _dei_row(end="2023-09-30", filed="2023-11-03", accn="0000320193-23-000106", form="10-K", fp="FY", fy=2023),
    ]
    payload = assemble_company_operating_history(
        "AAPL", AS_OF, _write_scope(tmp_path, facts, dei=dei), audience=AUDIENCE_OPERATOR
    )
    ends = [row["end"] for row in payload["quarters"]]
    assert "2023-09-30" not in ends
    assert all(row["fiscal_period"] != "Q4" or row["end"] != "2023-09-30" for row in payload["quarters"])


def test_ytd_window_does_not_use_fy_start_as_quarter_start(tmp_path: Path) -> None:
    facts = {
        "NetCashProvidedByUsedInOperatingActivities": {
            "units": {
                "USD": [
                    _fact(
                        val=20,
                        start="2022-10-01",
                        end="2022-12-31",
                        filed="2023-02-03",
                        accn="0000320193-23-000006",
                        form="10-Q",
                        fp="Q1",
                        fy=2023,
                    ),
                    _fact(
                        val=45,
                        start="2022-10-01",
                        end="2023-04-01",
                        filed="2023-05-05",
                        accn="0000320193-23-000064",
                        form="10-Q",
                        fp="Q2",
                        fy=2023,
                    ),
                ]
            }
        }
    }
    dei = [
        *Q1_DEI,
        _dei_row(end="2023-04-01", filed="2023-05-05", accn="0000320193-23-000064", form="10-Q", fp="Q2", fy=2023),
    ]
    payload = assemble_company_operating_history(
        "AAPL", AS_OF, _write_scope(tmp_path, facts, dei=dei), audience=AUDIENCE_OPERATOR
    )
    q2 = next(row for row in payload["quarters"] if row["end"] == "2023-04-01")
    assert q2["start"] == "2023-01-01"
    assert q2["operating_cash_flow"]["raw"] == 25
    assert q2["operating_cash_flow"]["derived"] is True
    assert "0000320193-23-000006" in q2["operating_cash_flow"]["provenance"]["component_accessions"]
    assert "0000320193-23-000064" in q2["operating_cash_flow"]["provenance"]["component_accessions"]


def test_differing_tags_are_not_derived(tmp_path: Path) -> None:
    facts = {
        "Revenues": {
            "units": {
                "USD": [
                    _q1_revenue(100),
                ]
            }
        },
        "RevenueFromContractWithCustomerExcludingAssessedTax": {
            "units": {
                "USD": [
                    _fact(
                        val=210,
                        start="2022-10-01",
                        end="2023-04-01",
                        filed="2023-05-05",
                        accn="0000320193-23-000064",
                        form="10-Q",
                        fp="Q2",
                        fy=2023,
                    )
                ]
            }
        },
    }
    dei = [
        *Q1_DEI,
        _dei_row(end="2023-04-01", filed="2023-05-05", accn="0000320193-23-000064", form="10-Q", fp="Q2", fy=2023),
    ]
    payload = assemble_company_operating_history(
        "AAPL", AS_OF, _write_scope(tmp_path, facts, dei=dei), audience=AUDIENCE_OPERATOR
    )
    q2 = next(row for row in payload["quarters"] if row["end"] == "2023-04-01")
    assert q2["revenue"]["status"] != "measured"
    assert q2["revenue"]["raw"] is None


def test_operating_margin_availability_uses_later_constituent_filing(tmp_path: Path) -> None:
    facts = {
        "RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue(100)]}},
        "OperatingIncomeLoss": {
            "units": {
                "USD": [
                    _fact(
                        val=40,
                        start="2022-10-01",
                        end="2022-12-31",
                        filed="2023-02-10",
                        accn="0000320193-23-000099",
                        form="10-Q",
                        fp="Q1",
                        fy=2023,
                    )
                ]
            }
        },
    }
    dei = [
        *Q1_DEI,
        _dei_row(end="2022-12-31", filed="2023-02-10", accn="0000320193-23-000099", form="10-Q", fp="Q1", fy=2023),
    ]
    payload = assemble_company_operating_history(
        "AAPL", AS_OF, _write_scope(tmp_path, facts, dei=dei), audience=AUDIENCE_OPERATOR
    )
    margin = payload["quarters"][0]["operating_margin"]
    assert margin["status"] == "measured"
    assert margin["provenance"]["filed"] == "2023-02-10"
    assert margin["provenance"]["availability_filed"] == "2023-02-10"
    assert margin["provenance"]["numerator_accn"] == "0000320193-23-000099"
    assert margin["provenance"]["denominator_accn"] == "0000320193-23-000006"


def test_identity_rejects_unmatched_ambiguous_blank_and_weak(tmp_path: Path) -> None:
    facts = {"RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue()]}}}
    cases = [
        ("AAPL,,symbol+name,AAPL,AAPL,sp500,False,True\n", "cik_blank_or_invalid"),
        ("AAPL,0000320193,unmatched,AAPL,AAPL,sp500,False,True\n", "cik_unmapped"),
        ("AAPL,0000320193,ambiguous,AAPL,AAPL,sp500,False,True\n", "cik_ambiguous"),
        ("AAPL,0000320193,name_exact,AAPL,AAPL,sp500,False,True\n", "cik_mapping_not_strong"),
        (
            "AAPL,0000320193,symbol+name,AAPL,AAPL,sp500,False,True\n"
            "AAPL,0000000001,symbol+name,AAPL,AAPL,sp500,False,True\n",
            "cik_ambiguous",
        ),
    ]
    header = "code,cik,how,sp_names,sec_name,indices,delisted,active_now\n"
    for idx, (rows, reason) in enumerate(cases):
        case_dir = tmp_path / f"id{idx}"
        case_dir.mkdir()
        payload = assemble_company_operating_history(
            "AAPL",
            AS_OF,
            _write_scope(case_dir, facts, dei=Q1_DEI, cik_rows=header + rows),
            audience=AUDIENCE_OPERATOR,
        )
        assert payload["reason"] == reason
        assert payload["quarters"] == []


def test_duplicate_zip_members_and_relative_scope_rejected(tmp_path: Path) -> None:
    facts = {"RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue()]}}}
    body = {
        "cik": 320193,
        "entityName": "Apple Inc.",
        "facts": {"us-gaap": facts, "dei": {"DocumentPeriodEndDate": {"units": {"dei": Q1_DEI}}}},
    }
    scope = _write_scope(tmp_path, facts, dei=Q1_DEI)
    zip_path = Path(scope["companyfacts_zip"])
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr(f"CIK{CIK}.json", json.dumps(body))
        archive.writestr(f"CIK{CIK}.json", json.dumps(body))
    payload = assemble_company_operating_history("AAPL", AS_OF, scope, audience=AUDIENCE_OPERATOR)
    assert payload["reason"] == "duplicate_zip_member"
    relative = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        {"compact_dir": "compact", "companyfacts_zip": "companyfacts.zip"},
        audience=AUDIENCE_OPERATOR,
    )
    assert relative["reason"] == "invalid_scope"


def test_cik_map_byte_bound_and_exact_hash(tmp_path: Path) -> None:
    facts = {"RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue()]}}}
    scope = _write_scope(tmp_path, facts, dei=Q1_DEI)
    payload = assemble_company_operating_history("AAPL", AS_OF, scope, audience=AUDIENCE_OPERATOR)
    raw = Path(scope["compact_dir"], "cik_map.csv").read_bytes()
    assert payload["provenance"]["cik_map"]["sha256"] == hashlib.sha256(raw).hexdigest()
    assert payload["provenance"]["cik_map"]["hashed_exact_parsed_bytes"] is True
    huge = tmp_path / "huge"
    huge.mkdir()
    header = "code,cik,how,sp_names,sec_name,indices,delisted,active_now\n"
    (huge / "compact").mkdir()
    (huge / "compact" / "cik_map.csv").write_bytes((header + ("X" * 2_000_100)).encode("utf-8"))
    zip_path = huge / "companyfacts.zip"
    zip_path.write_bytes(Path(scope["companyfacts_zip"]).read_bytes())
    oversized = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        {
            "compact_dir": str((huge / "compact").resolve()),
            "companyfacts_zip": str(zip_path.resolve()),
            "source_profile": "test_fixture",
        },
        audience=AUDIENCE_OPERATOR,
    )
    assert oversized["reason"] == "cik_map_too_large"


def test_comparative_reprint_is_not_original_without_matching_report_end(tmp_path: Path) -> None:
    facts = {
        "RevenueFromContractWithCustomerExcludingAssessedTax": {
            "units": {
                "USD": [
                    _fact(
                        val=1,
                        start="2022-10-01",
                        end="2022-12-31",
                        filed="2024-02-02",
                        accn="0000320193-24-000006",
                        form="10-Q",
                        fp="Q1",
                        fy=2024,
                    )
                ]
            }
        }
    }
    dei = [_dei_row(end="2023-12-30", filed="2024-02-02", accn="0000320193-24-000006", form="10-Q", fp="Q1", fy=2024)]
    payload = assemble_company_operating_history(
        "AAPL", AS_OF, _write_scope(tmp_path, facts, dei=dei), audience=AUDIENCE_OPERATOR
    )
    assert payload["quarters"] == []
    assert payload["status"] == "unavailable"


def test_submissions_report_date_certifies_original_print(tmp_path: Path) -> None:
    facts = {"RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue()]}}}
    payload = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        _write_scope(
            tmp_path,
            facts,
            dei=[],
            submissions=_submissions_payload(
                rows=[
                    {"accn": "0000320193-23-000006", "form": "10-Q", "filed": "2023-02-03", "report_end": "2022-12-31"}
                ]
            ),
        ),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["quarters"]
    assert payload["quarters"][0]["revenue"]["raw"] == 100
    assert payload["provenance"]["report_end_source"] == "sec_submissions_reportDate"
    assert payload["provenance"]["submissions"]["hashed_exact_parsed_bytes"] is True


def test_submissions_comparative_reprint_is_not_original(tmp_path: Path) -> None:
    facts = {
        "RevenueFromContractWithCustomerExcludingAssessedTax": {
            "units": {
                "USD": [
                    _fact(
                        val=1,
                        start="2022-10-01",
                        end="2022-12-31",
                        filed="2024-02-02",
                        accn="0000320193-24-000006",
                        form="10-Q",
                        fp="Q1",
                        fy=2024,
                    )
                ]
            }
        }
    }
    payload = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        _write_scope(
            tmp_path,
            facts,
            dei=[],
            submissions=_submissions_payload(
                rows=[
                    {"accn": "0000320193-24-000006", "form": "10-Q", "filed": "2024-02-02", "report_end": "2023-12-30"}
                ]
            ),
        ),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["quarters"] == []
    assert payload["status"] == "unavailable"


def test_submissions_cross_cik_missing_report_date_revision_and_cutoff(tmp_path: Path) -> None:
    facts = {"RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue()]}}}
    cross = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        _write_scope(
            tmp_path / "cross",
            facts,
            dei=[],
            submissions=_submissions_payload(
                cik="0001045810",
                rows=[
                    {"accn": "0000320193-23-000006", "form": "10-Q", "filed": "2023-02-03", "report_end": "2022-12-31"}
                ],
            ),
        ),
        audience=AUDIENCE_OPERATOR,
    )
    assert cross["reason"] == "submissions_cik_mismatch"

    missing = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        _write_scope(
            tmp_path / "missing",
            facts,
            dei=[],
            submissions=_submissions_payload(
                rows=[{"accn": "0000320193-23-000006", "form": "10-Q", "filed": "2023-02-03", "report_end": ""}]
            ),
        ),
        audience=AUDIENCE_OPERATOR,
    )
    assert missing["quarters"] == []
    assert "submissions_report_date_missing" in missing["warnings"]

    revision = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        _write_scope(
            tmp_path / "rev",
            facts,
            dei=[],
            submissions=_submissions_payload(
                rows=[
                    {
                        "accn": "0000320193-23-000006",
                        "form": "10-Q/A",
                        "filed": "2023-02-03",
                        "report_end": "2022-12-31",
                    }
                ]
            ),
        ),
        audience=AUDIENCE_OPERATOR,
    )
    assert revision["quarters"] == []
    assert "submissions_revision_ignored" in revision["warnings"]

    cutoff = assemble_company_operating_history(
        "AAPL",
        "2023-01-15",
        _write_scope(
            tmp_path / "cut",
            facts,
            dei=[],
            submissions=_submissions_payload(
                rows=[
                    {"accn": "0000320193-23-000006", "form": "10-Q", "filed": "2023-02-03", "report_end": "2022-12-31"}
                ]
            ),
        ),
        audience=AUDIENCE_OPERATOR,
    )
    assert cutoff["quarters"] == []


def test_submissions_filing_date_mismatch_and_dei_conflict(tmp_path: Path) -> None:
    facts = {"RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue()]}}}
    mismatch = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        _write_scope(
            tmp_path / "mismatch",
            facts,
            dei=[],
            submissions=_submissions_payload(
                rows=[
                    {"accn": "0000320193-23-000006", "form": "10-Q", "filed": "2023-02-04", "report_end": "2022-12-31"}
                ]
            ),
        ),
        audience=AUDIENCE_OPERATOR,
    )
    assert mismatch["quarters"] == []

    conflict = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        _write_scope(
            tmp_path / "conflict",
            facts,
            dei=Q1_DEI,
            submissions=_submissions_payload(
                rows=[
                    {"accn": "0000320193-23-000006", "form": "10-Q", "filed": "2023-02-03", "report_end": "2022-12-30"}
                ]
            ),
        ),
        audience=AUDIENCE_OPERATOR,
    )
    assert conflict["quarters"] == []
    assert "report_period_metadata_conflict" in conflict["warnings"]


def test_missing_source_profile_and_unreviewed_ticker_fail_closed(tmp_path: Path) -> None:
    facts = {"RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue()]}}}
    scope = _write_scope(tmp_path, facts, dei=Q1_DEI)
    missing = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        {key: value for key, value in scope.items() if key != "source_profile"},
        audience=AUDIENCE_OPERATOR,
    )
    assert missing["reason"] == "invalid_scope"
    outside = assemble_company_operating_history("MSFT", AS_OF, scope, audience=AUDIENCE_OPERATOR)
    assert outside["reason"] == "ticker_not_reviewed"
    assert outside["quarters"] == []


def test_reviewed_live_rejects_unpinned_hashes(tmp_path: Path) -> None:
    facts = {"RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue()]}}}
    scope = _write_scope(
        tmp_path,
        facts,
        dei=[],
        submissions=_submissions_payload(
            rows=[{"accn": "0000320193-23-000006", "form": "10-Q", "filed": "2023-02-03", "report_end": "2022-12-31"}]
        ),
    )
    scope["source_profile"] = "reviewed_live"
    payload = assemble_company_operating_history("AAPL", AS_OF, scope, audience=AUDIENCE_OPERATOR)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "reviewed_companyfacts_hash_mismatch"
    assert payload["quarters"] == []
    assert payload["pit_eligible"] is False
    assert payload["backtest_eligible"] is False


def test_dei_invalid_value_does_not_fall_back_to_context_end(tmp_path: Path) -> None:
    facts = {"RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue()]}}}
    dei = [
        {
            "end": "2022-12-31",
            "val": "not-a-date",
            "accn": "0000320193-23-000006",
            "fy": 2023,
            "fp": "Q1",
            "form": "10-Q",
            "filed": "2023-02-03",
        }
    ]
    payload = assemble_company_operating_history(
        "AAPL", AS_OF, _write_scope(tmp_path, facts, dei=dei), audience=AUDIENCE_OPERATOR
    )
    assert payload["quarters"] == []
    assert "dei_report_end_value_invalid" in payload["warnings"]


def test_acceptance_timestamp_preserved_including_utc_date_shift(tmp_path: Path) -> None:
    facts = {"RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue()]}}}
    payload = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        _write_scope(
            tmp_path,
            facts,
            dei=[],
            submissions=_submissions_payload(
                rows=[
                    {
                        "accn": "0000320193-23-000006",
                        "form": "10-Q",
                        "filed": "2023-02-03",
                        "report_end": "2022-12-31",
                        "accepted_at": "2023-02-02T23:01:30.000Z",
                    }
                ]
            ),
        ),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["quarters"]
    receipt = payload["receipts"][0]
    assert receipt["accn"] == "0000320193-23-000006"
    assert receipt["filed"] == "2023-02-03"
    assert receipt["accepted_at"] == "2023-02-02T23:01:30.000Z"
    assert receipt["availability_date_only"] == "2023-02-03"
    assert receipt["availability_intraday"] == "2023-02-02T23:01:30.000Z"
    assert receipt["availability_basis"] == "intraday_acceptance"
    assert receipt["pit_eligible"] is False
    assert receipt["backtest_eligible"] is False
    assert payload["quarters"][0]["revenue"]["provenance"]["accepted_at"] == "2023-02-02T23:01:30.000Z"


def test_missing_and_invalid_acceptance_fail_closed(tmp_path: Path) -> None:
    facts = {"RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue()]}}}
    missing = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        _write_scope(
            tmp_path / "missing",
            facts,
            dei=[],
            submissions=_submissions_payload(
                rows=[
                    {
                        "accn": "0000320193-23-000006",
                        "form": "10-Q",
                        "filed": "2023-02-03",
                        "report_end": "2022-12-31",
                        "accepted_at": "",
                    }
                ]
            ),
        ),
        audience=AUDIENCE_OPERATOR,
    )
    assert missing["quarters"] == []
    assert "submissions_acceptance_missing" in missing["warnings"]

    invalid = assemble_company_operating_history(
        "AAPL",
        AS_OF,
        _write_scope(
            tmp_path / "invalid",
            facts,
            dei=[],
            submissions=_submissions_payload(
                rows=[
                    {
                        "accn": "0000320193-23-000006",
                        "form": "10-Q",
                        "filed": "2023-02-03",
                        "report_end": "2022-12-31",
                        "accepted_at": "2023-02-03 16:00:00",
                    }
                ]
            ),
        ),
        audience=AUDIENCE_OPERATOR,
    )
    assert invalid["quarters"] == []
    assert "submissions_acceptance_invalid" in invalid["warnings"]


def test_conflicting_period_starts_fail_closed(tmp_path: Path) -> None:
    facts = {
        "RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [_q1_revenue()]}},
        "NetIncomeLoss": {
            "units": {
                "USD": [
                    _fact(
                        val=30,
                        start="2022-10-02",
                        end="2022-12-31",
                        filed="2023-02-03",
                        accn="0000320193-23-000006",
                        form="10-Q",
                        fp="Q1",
                        fy=2023,
                    )
                ]
            }
        },
    }
    payload = assemble_company_operating_history(
        "AAPL", AS_OF, _write_scope(tmp_path, facts, dei=Q1_DEI), audience=AUDIENCE_OPERATOR
    )
    assert "period_start_conflict" in payload["warnings"]
    assert all(row["end"] != "2022-12-31" or row["fiscal_period"] != "Q1" for row in payload["quarters"])


def test_q2_fy_fallback_and_fiscal_year_mismatch_rejected(tmp_path: Path) -> None:
    dei = [
        _dei_row(end="2022-12-31", filed="2023-02-03", accn="0000320193-23-000006", form="10-Q", fp="Q1", fy=2023),
        _dei_row(end="2023-04-01", filed="2023-05-05", accn="0000320193-23-000064", form="10-Q", fp="Q2", fy=2023),
        _dei_row(end="2023-07-01", filed="2023-08-04", accn="0000320193-23-000077", form="10-Q", fp="Q3", fy=2023),
        _dei_row(end="2023-09-30", filed="2023-11-03", accn="0000320193-23-000106", form="10-K", fp="FY", fy=2023),
    ]
    fy_fallback = {
        "RevenueFromContractWithCustomerExcludingAssessedTax": {
            "units": {
                "USD": [
                    _q1_revenue(),
                    _fact(
                        val=110,
                        start="2023-01-01",
                        end="2023-04-01",
                        filed="2023-05-05",
                        accn="0000320193-23-000064",
                        form="10-Q",
                        fp="FY",
                        fy=2023,
                    ),
                    _fact(
                        val=120,
                        start="2023-04-02",
                        end="2023-07-01",
                        filed="2023-08-04",
                        accn="0000320193-23-000077",
                        form="10-Q",
                        fp="Q3",
                        fy=2023,
                    ),
                    _fact(
                        val=460,
                        start="2022-10-01",
                        end="2023-09-30",
                        filed="2023-11-03",
                        accn="0000320193-23-000106",
                        form="10-K",
                        fp="FY",
                        fy=2023,
                    ),
                ]
            }
        }
    }
    fallback = assemble_company_operating_history(
        "AAPL", AS_OF, _write_scope(tmp_path / "fallback", fy_fallback, dei=dei), audience=AUDIENCE_OPERATOR
    )
    q2_fallback = [row for row in fallback["quarters"] if row["end"] == "2023-04-01"]
    assert all(row["revenue"]["status"] != "measured" for row in q2_fallback)
    q4_rows = [row for row in fallback["quarters"] if row["fiscal_period"] == "Q4"]
    assert all(row["revenue"]["status"] != "measured" for row in q4_rows)

    mismatch_dei = [
        *dei,
        _dei_row(end="2023-04-01", filed="2023-05-06", accn="0000320193-23-000065", form="10-Q", fp="Q2", fy=2024),
    ]
    mismatched = {
        "RevenueFromContractWithCustomerExcludingAssessedTax": {
            "units": {
                "USD": [
                    _q1_revenue(),
                    _fact(
                        val=110,
                        start="2023-01-01",
                        end="2023-04-01",
                        filed="2023-05-05",
                        accn="0000320193-23-000064",
                        form="10-Q",
                        fp="Q2",
                        fy=2023,
                    ),
                ]
            }
        },
        "NetIncomeLoss": {
            "units": {
                "USD": [
                    _fact(
                        val=33,
                        start="2023-01-01",
                        end="2023-04-01",
                        filed="2023-05-06",
                        accn="0000320193-23-000065",
                        form="10-Q",
                        fp="Q2",
                        fy=2024,
                    )
                ]
            }
        },
    }
    mismatch = assemble_company_operating_history(
        "AAPL", AS_OF, _write_scope(tmp_path / "fy", mismatched, dei=mismatch_dei), audience=AUDIENCE_OPERATOR
    )
    q2_rows = [row for row in mismatch["quarters"] if row["end"] == "2023-04-01"]
    assert q2_rows
    assert any(row["revenue"]["status"] == "measured" and row["net_income"]["status"] != "measured" for row in q2_rows)
    assert any(row["net_income"].get("reason") == "fiscal_label_mismatch" for row in q2_rows)


def test_q4_keeps_annual_minus_first_three_and_labels_nine_month_residual(tmp_path: Path) -> None:
    dei = [
        _dei_row(end="2022-12-31", filed="2023-02-03", accn="0000320193-23-000006", form="10-Q", fp="Q1", fy=2023),
        _dei_row(end="2023-04-01", filed="2023-05-05", accn="0000320193-23-000064", form="10-Q", fp="Q2", fy=2023),
        _dei_row(end="2023-07-01", filed="2023-08-04", accn="0000320193-23-000077", form="10-Q", fp="Q3", fy=2023),
        _dei_row(end="2023-09-30", filed="2023-11-03", accn="0000320193-23-000106", form="10-K", fp="FY", fy=2023),
    ]
    facts = {
        "NetIncomeLoss": {
            "units": {
                "USD": [
                    _fact(
                        val=10,
                        start="2022-10-01",
                        end="2022-12-31",
                        filed="2023-02-03",
                        accn="0000320193-23-000006",
                        form="10-Q",
                        fp="Q1",
                        fy=2023,
                    ),
                    _fact(
                        val=20,
                        start="2023-01-01",
                        end="2023-04-01",
                        filed="2023-05-05",
                        accn="0000320193-23-000064",
                        form="10-Q",
                        fp="Q2",
                        fy=2023,
                    ),
                    _fact(
                        val=30,
                        start="2023-04-02",
                        end="2023-07-01",
                        filed="2023-08-04",
                        accn="0000320193-23-000077",
                        form="10-Q",
                        fp="Q3",
                        fy=2023,
                    ),
                    _fact(
                        val=61,
                        start="2022-10-01",
                        end="2023-07-01",
                        filed="2023-08-04",
                        accn="0000320193-23-000077",
                        form="10-Q",
                        fp="Q3",
                        fy=2023,
                    ),
                    _fact(
                        val=100,
                        start="2022-10-01",
                        end="2023-09-30",
                        filed="2023-11-03",
                        accn="0000320193-23-000106",
                        form="10-K",
                        fp="FY",
                        fy=2023,
                    ),
                ]
            }
        }
    }
    payload = assemble_company_operating_history(
        "AAPL", AS_OF, _write_scope(tmp_path, facts, dei=dei), audience=AUDIENCE_OPERATOR
    )
    q4 = next(row for row in payload["quarters"] if row["fiscal_period"] == "Q4")
    assert q4["net_income"]["raw"] == 40
    assert q4["net_income"]["derivation"] == "derived_q4_annual_minus_first_three"
    provenance = q4["net_income"]["provenance"]
    assert provenance["derivation_basis"] == "annual_minus_first_three"
    assert provenance["alternate_basis"] == "annual_minus_nine_month"
    assert provenance["alternate_raw"] == 39
    assert provenance["rounding_residual_raw"] == 1
    assert provenance["method_switched"] is False
    assert "source_rounding_residual_vs_nine_month" in q4["net_income"]["warnings"]
