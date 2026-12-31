"""Valuation workbook prefill: allowlist, cutoff, fail-closed tenant, no fake inputs."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any, TypedDict

import pytest

from core.valuation_workbook_sources import (
    ALLOWLIST,
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    SCHEMA_ID,
    assemble_valuation_prefill,
    parse_iso_as_of,
    valuation_workbook_source_contract,
)

AS_OF = "2024-06-15"
CIK = "0000320193"


class _DurationFiling(TypedDict):
    start: str
    end: str
    filed: str
    accn: str
    fy: int


class _InstantFiling(TypedDict):
    end: str
    filed: str
    accn: str
    fy: int
    frame: str


def _fact(
    *,
    val: float | int,
    end: str,
    filed: str,
    accn: str,
    form: str = "10-K",
    fp: str = "FY",
    fy: int = 2023,
    start: str | None = None,
    frame: str | None = "CY2023",
) -> dict[str, object]:
    row: dict[str, object] = {
        "end": end,
        "val": val,
        "accn": accn,
        "fy": fy,
        "fp": fp,
        "form": form,
        "filed": filed,
        "frame": frame,
    }
    if start is not None:
        row["start"] = start
    return row


def _usd(rows: list[dict[str, object]]) -> dict[str, object]:
    return {"units": {"USD": rows}}


def _shares(rows: list[dict[str, object]]) -> dict[str, object]:
    return {"units": {"shares": rows}}


def _payload(**overrides: object) -> dict[str, Any]:
    annual = _DurationFiling(
        start="2022-10-01",
        end="2023-09-30",
        filed="2023-11-03",
        accn="0000320193-23-000106",
        fy=2023,
    )
    instant = _InstantFiling(
        end="2023-09-30", filed="2023-11-03", accn="0000320193-23-000106", fy=2023, frame="CY2023Q3I"
    )
    facts = {
        "dei": {
            "EntityCommonStockSharesOutstanding": _shares(
                [
                    _fact(
                        val=15_000_000_000,
                        end="2023-10-20",
                        filed="2023-11-03",
                        accn="0000320193-23-000106",
                        frame="CY2023Q3I",
                    )
                ]
            )
        },
        "us-gaap": {
            "RevenueFromContractWithCustomerExcludingAssessedTax": _usd([_fact(val=383_285_000_000, **annual)]),
            "OperatingIncomeLoss": _usd([_fact(val=114_301_000_000, **annual)]),
            "GrossProfit": _usd([_fact(val=169_148_000_000, **annual)]),
            "CashAndCashEquivalentsAtCarryingValue": _usd([_fact(val=29_965_000_000, **instant)]),
            "LongTermDebtNoncurrent": _usd([_fact(val=95_281_000_000, **instant)]),
            "LongTermDebtCurrent": _usd([_fact(val=9_822_000_000, **instant)]),
            "LongTermDebt": _usd([_fact(val=105_103_000_000, **instant)]),
            "ShortTermBorrowings": _usd([_fact(val=1_000_000_000, **instant)]),
            "CommercialPaper": _usd([_fact(val=5_985_000_000, **instant)]),
            "WeightedAverageNumberOfDilutedSharesOutstanding": _shares([_fact(val=15_812_547_000, **annual)]),
        },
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


def _write_prices(compact: Path, ticker: str = "AAPL") -> None:
    eod = compact / "eod"
    eod.mkdir(parents=True, exist_ok=True)
    (eod / f"{ticker}.csv").write_text(
        "date,close\n2024-06-13,190.0\n2024-06-14,191.5\n2024-06-17,200.0\n",
        encoding="utf-8",
    )


def _scope(
    tmp_path: Path, payload: dict[str, object] | None = None, members: dict[str, object] | None = None
) -> dict[str, str]:
    compact = tmp_path / "compact"
    compact.mkdir(parents=True, exist_ok=True)
    _write_cik_map(compact)
    _write_prices(compact)
    zip_path = tmp_path / "companyfacts.zip"
    _write_zip(zip_path, members or {f"CIK{CIK}.json": payload or _payload()})
    return {"compact_dir": str(compact), "companyfacts_zip": str(zip_path)}


def _assemble(tmp_path: Path, **kwargs: Any) -> dict:
    scope = kwargs.pop("scope", None) or _scope(tmp_path)
    return assemble_valuation_prefill(
        str(kwargs.pop("ticker", "AAPL")),
        kwargs.pop("as_of", AS_OF),
        scope,
        audience=str(kwargs.pop("audience", AUDIENCE_OPERATOR)),
    )


def test_contract_lists_allowlist_and_forbids_valuation() -> None:
    contract = valuation_workbook_source_contract()
    assert contract["schema_id"] == SCHEMA_ID
    assert contract["allowlist"] == list(ALLOWLIST)
    assert len(contract["allowlist"]) == 40
    assert contract["defaults"]["audience"] == AUDIENCE_TENANT
    assert contract["defaults"]["tenant_local_reads"] is False
    assert "wacc" in contract["does_not_return"]
    assert contract["ui"]["host_must_not_treat_null_as_zero"] is True


def test_strict_as_of_rejects_trailing_junk() -> None:
    assert parse_iso_as_of("2024-06-15") is not None
    assert parse_iso_as_of("2024-06-15 extra") is None
    assert parse_iso_as_of("2024-06-15T00:00:00") is None


def test_tenant_default_fail_closed_and_does_not_read(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def _boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("tenant must not read local files")

    scope = _scope(tmp_path)
    monkeypatch.setattr(zipfile, "ZipFile", _boom)
    monkeypatch.setattr(Path, "open", _boom)
    payload = assemble_valuation_prefill("AAPL", AS_OF, scope, audience=AUDIENCE_TENANT)
    assert payload["status"] == "unavailable"
    assert payload["authorized"] is False
    assert payload["reason"] == "tenant_local_reads_forbidden"
    assert payload["candidates"] == {}
    assert payload["valuation"] is None
    defaulted = assemble_valuation_prefill("AAPL", AS_OF, None)
    assert defaulted["reason"] == "tenant_local_reads_forbidden"


def test_operator_without_scope_fail_closed() -> None:
    payload = assemble_valuation_prefill("AAPL", AS_OF, None, audience=AUDIENCE_OPERATOR)
    assert payload["reason"] == "data_scope_required"
    assert payload["authorized"] is False


def test_happy_path_measured_candidates_and_exact_millions(tmp_path: Path) -> None:
    payload = _assemble(tmp_path)
    assert payload["schema_id"] == SCHEMA_ID
    assert payload["ok"] is True
    assert payload["valuation"] is None
    assert payload["assumptions"] is None
    assert payload["recommendation"] is None
    revenue = payload["candidates"]["baseRevenue"]
    assert revenue["status"] == "measured"
    assert revenue["raw"] == 383_285_000_000
    assert revenue["usd_millions"] == "383285"
    assert revenue["provenance"]["tag"] == "RevenueFromContractWithCustomerExcludingAssessedTax"
    assert revenue["provenance"]["start"] == "2022-10-01"
    assert revenue["provenance"]["end"] == "2023-09-30"
    assert revenue["provenance"]["accn"] == "0000320193-23-000106"
    assert revenue["provenance"]["filed"] == "2023-11-03"
    income = payload["candidates"]["operatingIncome"]
    assert income["provenance"]["accn"] == revenue["provenance"]["accn"]
    assert income["provenance"]["end"] == revenue["provenance"]["end"]
    margin = payload["candidates"]["operatingMargin"]
    assert margin["status"] == "measured"
    assert margin["raw_unit"] == "decimal"
    assert payload["candidates"]["grossMargin"]["status"] == "measured"
    cash = payload["candidates"]["cash"]
    assert cash["usd_millions"] == "29965"
    debt = payload["candidates"]["debt"]
    # noncurrent + current LTD; LongTermDebt overlaps and is not added twice.
    # Short-term is ShortTermBorrowings + CommercialPaper when both are tagged.
    assert payload["candidates"]["debtLongTerm"]["raw"] == 105_103_000_000
    assert payload["candidates"]["debtShortTerm"]["raw"] == 6_985_000_000
    assert debt["status"] == "measured"
    assert debt["raw"] == 112_088_000_000
    cover = payload["candidates"]["coverShares"]
    assert cover["raw"] == 15_000_000_000
    assert cover["share_millions"] == "15000"
    assert cover["current_share_count"] is True
    diluted = payload["candidates"]["dilutedSharesWeightedAverage"]
    assert diluted["current_share_count"] is False
    assert diluted["raw"] == 15_812_547_000
    price = payload["candidates"]["pricePerShare"]
    assert price["price_date"] == "2024-06-14"
    assert price["value"] == 191.5
    assert payload["candidates"]["otherClaims"]["status"] == "unmeasured"
    assert payload["candidates"]["otherClaims"]["value"] is None
    assert payload["share_price_basis"]["mismatch"] is True
    assert payload["share_price_basis"]["corporate_action_equivalence_certified"] is False
    assert payload["host_apply"]["automatic_workbook_write"] is False
    assert payload["host_apply"]["share_auto_apply"] is False
    assert payload["host_apply"]["other_claims_auto_apply"] is False
    assert cover["auto_apply"] is False
    assert cover["apply_block_reason"] == "share_price_basis_mismatch"
    assert payload["candidates"]["otherClaims"]["auto_apply"] is False
    assert revenue["auto_apply"] is True
    blob = json.dumps(payload)
    assert payload["assumptions"] is None
    assert payload["valuation"] is None
    assert str(tmp_path) not in blob


def test_non_future_filters_filed_and_price_after_cutoff(tmp_path: Path) -> None:
    payload_doc = _payload()
    gaap = payload_doc["facts"]["us-gaap"]
    gaap["RevenueFromContractWithCustomerExcludingAssessedTax"]["units"]["USD"].append(
        _fact(
            val=999_000_000_000,
            start="2023-10-01",
            end="2024-09-28",
            filed="2024-11-01",
            accn="0000320193-24-000123",
            fy=2024,
        )
    )
    gaap["OperatingIncomeLoss"]["units"]["USD"].append(
        _fact(
            val=111_000_000_000,
            start="2023-10-01",
            end="2024-09-28",
            filed="2024-11-01",
            accn="0000320193-24-000123",
            fy=2024,
        )
    )
    payload = _assemble(tmp_path, scope=_scope(tmp_path, payload_doc), as_of="2024-06-15")
    assert payload["candidates"]["baseRevenue"]["raw"] == 383_285_000_000
    assert payload["candidates"]["pricePerShare"]["price_date"] == "2024-06-14"
    later = _assemble(tmp_path, scope=_scope(tmp_path, payload_doc), as_of="2024-11-02")
    assert later["candidates"]["baseRevenue"]["raw"] == 999_000_000_000
    assert later["candidates"]["pricePerShare"]["price_date"] == "2024-06-17"


def test_quarter_duration_with_fy_flag_is_rejected(tmp_path: Path) -> None:
    payload_doc = _payload()
    gaap = payload_doc["facts"]["us-gaap"]
    gaap["RevenueFromContractWithCustomerExcludingAssessedTax"] = _usd(
        [
            _fact(
                val=90_000_000_000,
                start="2023-07-02",
                end="2023-09-30",
                filed="2023-11-03",
                accn="0000320193-23-000106",
                frame="CY2023Q3",
            )
        ]
    )
    payload = _assemble(tmp_path, scope=_scope(tmp_path, payload_doc))
    assert payload["candidates"]["baseRevenue"]["status"] == "unmeasured"
    assert payload["candidates"]["baseRevenue"]["value"] is None


def test_duplicate_same_value_kept_conflict_unmeasured(tmp_path: Path) -> None:
    payload_doc = _payload()
    rows = payload_doc["facts"]["us-gaap"]["RevenueFromContractWithCustomerExcludingAssessedTax"]["units"]["USD"]
    rows.append(
        _fact(
            val=383_285_000_000,
            start="2022-10-01",
            end="2023-09-30",
            filed="2023-11-03",
            accn="0000320193-23-000106",
        )
    )
    kept = _assemble(tmp_path, scope=_scope(tmp_path, payload_doc))
    assert kept["candidates"]["baseRevenue"]["status"] == "measured"

    payload_doc = _payload()
    rows = payload_doc["facts"]["us-gaap"]["RevenueFromContractWithCustomerExcludingAssessedTax"]["units"]["USD"]
    rows.append(
        _fact(
            val=1,
            start="2022-10-01",
            end="2023-09-30",
            filed="2023-11-03",
            accn="0000320193-23-000106",
        )
    )
    conflicted = _assemble(tmp_path, scope=_scope(tmp_path, payload_doc))
    assert conflicted["candidates"]["baseRevenue"]["status"] == "conflict"
    assert conflicted["candidates"]["baseRevenue"]["value"] is None


def test_mismatched_units_are_not_used(tmp_path: Path) -> None:
    payload_doc = _payload()
    payload_doc["facts"]["us-gaap"]["RevenueFromContractWithCustomerExcludingAssessedTax"] = {
        "units": {
            "EUR": [_fact(val=1, start="2022-10-01", end="2023-09-30", filed="2023-11-03", accn="0000320193-23-000106")]
        }
    }
    payload = _assemble(tmp_path, scope=_scope(tmp_path, payload_doc))
    # EUR-only units are rejected; later aliases are absent, so the field stays unused.
    assert payload["candidates"]["baseRevenue"]["status"] == "invalid_unit"
    assert payload["candidates"]["baseRevenue"]["raw"] is None
    assert payload["candidates"]["baseRevenue"]["auto_apply"] is False


def test_missing_debt_is_unmeasured_not_zero(tmp_path: Path) -> None:
    payload_doc = _payload()
    gaap = payload_doc["facts"]["us-gaap"]
    for tag in (
        "LongTermDebtNoncurrent",
        "LongTermDebtCurrent",
        "LongTermDebt",
        "ShortTermBorrowings",
        "CommercialPaper",
        "DebtCurrent",
    ):
        gaap.pop(tag, None)
    payload = _assemble(tmp_path, scope=_scope(tmp_path, payload_doc))
    assert payload["candidates"]["cash"]["status"] == "measured"
    assert payload["candidates"]["debt"]["status"] == "unmeasured"
    assert payload["candidates"]["debt"]["value"] is None
    assert payload["candidates"]["debt"]["raw"] is None
    assert payload["candidates"]["otherClaims"]["value"] is None


def test_incomplete_long_term_current_portion_unknown(tmp_path: Path) -> None:
    payload_doc = _payload()
    gaap = payload_doc["facts"]["us-gaap"]
    gaap.pop("LongTermDebtCurrent")
    gaap.pop("LongTermDebt")
    payload = _assemble(tmp_path, scope=_scope(tmp_path, payload_doc))
    assert payload["candidates"]["debtLongTerm"]["status"] == "unmeasured"
    assert payload["candidates"]["debt"]["status"] == "unmeasured"


def test_mixed_accession_operating_income_not_paired(tmp_path: Path) -> None:
    payload_doc = _payload()
    payload_doc["facts"]["us-gaap"]["OperatingIncomeLoss"] = _usd(
        [
            _fact(
                val=114_301_000_000,
                start="2022-10-01",
                end="2023-09-30",
                filed="2023-11-03",
                accn="0000320193-23-999999",
            )
        ]
    )
    payload = _assemble(tmp_path, scope=_scope(tmp_path, payload_doc))
    assert payload["candidates"]["operatingIncome"]["status"] == "unmeasured"
    assert payload["candidates"]["operatingMargin"]["status"] == "unmeasured"


def test_path_traversal_ticker_and_scope_rejected(tmp_path: Path) -> None:
    scope = _scope(tmp_path)
    traversal = assemble_valuation_prefill("../AAPL", AS_OF, scope, audience=AUDIENCE_OPERATOR)
    assert traversal["status"] == "rejected"
    escaped = assemble_valuation_prefill(
        "AAPL",
        AS_OF,
        {"compact_dir": str(tmp_path / "compact"), "companyfacts_zip": str(tmp_path / ".." / "companyfacts.zip")},
        audience=AUDIENCE_OPERATOR,
    )
    # Resolved parent zip is missing or not the injected file; fail closed.
    assert escaped["ok"] is False
    sneaky = assemble_valuation_prefill(
        "AAPL",
        AS_OF,
        {**scope, "cik": "0000034088"},
        audience=AUDIENCE_OPERATOR,
    )
    assert sneaky["reason"] == "invalid_scope"


def test_zip_member_path_traversal_is_ignored(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    compact.mkdir()
    _write_cik_map(compact)
    _write_prices(compact)
    zip_path = tmp_path / "companyfacts.zip"
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr("../CIK0000320193.json", json.dumps(_payload()))
        archive.writestr("nested/CIK0000320193.json", json.dumps(_payload()))
    payload = assemble_valuation_prefill(
        "AAPL",
        AS_OF,
        {"compact_dir": str(compact), "companyfacts_zip": str(zip_path)},
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["ok"] is False
    assert payload["reason"] == "companyfacts_member_missing"


def test_ten_q_and_eps_are_not_used_as_annual_revenue(tmp_path: Path) -> None:
    payload_doc = _payload()
    gaap = payload_doc["facts"]["us-gaap"]
    gaap["RevenueFromContractWithCustomerExcludingAssessedTax"] = _usd(
        [
            _fact(
                val=90_000_000_000,
                start="2023-07-02",
                end="2023-09-30",
                filed="2023-08-04",
                accn="0000320193-23-000077",
                form="10-Q",
                fp="Q3",
                frame="CY2023Q3",
            )
        ]
    )
    gaap["EarningsPerShareDiluted"] = {
        "units": {
            "USD/shares": [
                _fact(
                    val=6.13,
                    start="2022-10-01",
                    end="2023-09-30",
                    filed="2023-11-03",
                    accn="0000320193-23-000106",
                )
            ]
        }
    }
    payload = _assemble(tmp_path, scope=_scope(tmp_path, payload_doc))
    assert payload["candidates"]["baseRevenue"]["status"] == "unmeasured"


def test_stale_preferred_revenue_concept_yields_to_newer_period(tmp_path: Path) -> None:
    payload_doc = _payload()
    gaap = payload_doc["facts"]["us-gaap"]
    gaap["Revenues"] = _usd(
        [
            _fact(
                val=400_000_000_000,
                start="2023-10-01",
                end="2024-09-28",
                filed="2024-11-01",
                accn="0000320193-24-000123",
                fy=2024,
                frame="CY2024",
            )
        ]
    )
    gaap["OperatingIncomeLoss"]["units"]["USD"].append(
        _fact(
            val=120_000_000_000,
            start="2023-10-01",
            end="2024-09-28",
            filed="2024-11-01",
            accn="0000320193-24-000123",
            fy=2024,
            frame="CY2024",
        )
    )
    payload = _assemble(tmp_path, scope=_scope(tmp_path, payload_doc), as_of="2024-11-02")
    revenue = payload["candidates"]["baseRevenue"]
    assert revenue["provenance"]["tag"] == "Revenues"
    assert revenue["raw"] == 400_000_000_000
    assert payload["candidates"]["operatingIncome"]["raw"] == 120_000_000_000
    assert "revenue_concept_fallback_newer_period" in payload["warnings"]


def test_unallowlisted_ticker_rejected(tmp_path: Path) -> None:
    payload = assemble_valuation_prefill("SPY", AS_OF, _scope(tmp_path), audience=AUDIENCE_OPERATOR)
    assert payload["status"] == "rejected"
    assert payload["reason"] == "ticker_not_allowlisted"


def test_alias_same_period_accession_conflict_fails_closed(tmp_path: Path) -> None:
    payload_doc = _payload()
    gaap = payload_doc["facts"]["us-gaap"]
    gaap["Revenues"] = _usd(
        [
            _fact(
                val=1,
                start="2022-10-01",
                end="2023-09-30",
                filed="2023-11-03",
                accn="0000320193-23-000106",
            )
        ]
    )
    payload = _assemble(tmp_path, scope=_scope(tmp_path, payload_doc))
    revenue = payload["candidates"]["baseRevenue"]
    assert revenue["status"] == "conflict"
    assert revenue["value"] is None
    assert "alias_same_period_accession_conflict" in payload["warnings"]
    assert revenue["auto_apply"] is False


def test_older_alias_conflict_does_not_shadow_newest_clean_fact(tmp_path: Path) -> None:
    payload_doc = _payload()
    gaap = payload_doc["facts"]["us-gaap"]
    rows = gaap["RevenueFromContractWithCustomerExcludingAssessedTax"]["units"]["USD"]
    rows.extend(
        [
            _fact(
                val=100,
                start="2021-10-01",
                end="2022-09-30",
                filed="2022-11-03",
                accn="0000320193-22-000108",
                fy=2022,
                frame="CY2022",
            ),
            _fact(
                val=200,
                start="2021-10-01",
                end="2022-09-30",
                filed="2022-11-03",
                accn="0000320193-22-000108",
                fy=2022,
                frame="CY2022",
            ),
        ]
    )
    payload = _assemble(tmp_path, scope=_scope(tmp_path, payload_doc))
    revenue = payload["candidates"]["baseRevenue"]
    assert revenue["status"] == "measured"
    assert revenue["raw"] == 383_285_000_000
    assert revenue["provenance"]["end"] == "2023-09-30"


def test_stale_period_blocks_automatic_apply(tmp_path: Path) -> None:
    payload = _assemble(tmp_path, as_of="2026-06-15")
    revenue = payload["candidates"]["baseRevenue"]
    assert revenue["status"] == "measured"
    assert revenue["stale"] is True
    assert revenue["applicable"] is False
    assert revenue["auto_apply"] is False
    assert revenue["apply_block_reason"] == "period_age_exceeds_18_months"
    assert payload["host_apply"]["stale_period"] is True
    assert "annual_period_stale_over_18_months" in payload["warnings"]
    assert payload["valuation"] is None


def test_actual_nvda_latest_annual_alias_smoke() -> None:
    zip_path = Path(r"D:/TradingBot/data/sec/companyfacts.zip")
    compact = Path(r"D:/TradingBot/data/eodhd/compact")
    if not zip_path.is_file() or not (compact / "cik_map.csv").is_file():
        pytest.skip("authorized local companyfacts zip or compact cik_map is unavailable")
    payload = assemble_valuation_prefill(
        "NVDA",
        "2026-12-29",
        {"compact_dir": str(compact), "companyfacts_zip": str(zip_path)},
        audience=AUDIENCE_OPERATOR,
    )
    revenue = payload["candidates"]["baseRevenue"]
    income = payload["candidates"]["operatingIncome"]
    assert revenue["status"] == "measured"
    assert revenue["raw"] == 215_938_000_000
    assert revenue["usd_millions"] == "215938"
    assert revenue["provenance"]["tag"] == "Revenues"
    assert revenue["provenance"]["end"] == "2026-01-25"
    assert revenue["provenance"]["filed"] == "2026-02-25"
    assert revenue["provenance"]["accn"] == "0001045810-26-000021"
    assert income["status"] == "measured"
    assert income["raw"] == 130_387_000_000
    assert income["provenance"]["end"] == revenue["provenance"]["end"]
    assert income["provenance"]["accn"] == revenue["provenance"]["accn"]
    margin = payload["candidates"]["operatingMargin"]
    assert margin["status"] == "measured"
    diluted = payload["candidates"]["dilutedSharesWeightedAverage"]
    assert diluted["status"] == "measured"
    assert diluted["provenance"]["end"] == "2026-01-25"
    assert diluted["provenance"]["accn"] == "0001045810-26-000021"
    assert diluted["current_share_count"] is False
    assert payload["candidates"]["coverShares"]["auto_apply"] is False
    assert payload["candidates"]["otherClaims"]["status"] == "unmeasured"
    assert payload["valuation"] is None
    assert payload["assumptions"] is None
    assert revenue["stale"] is False
