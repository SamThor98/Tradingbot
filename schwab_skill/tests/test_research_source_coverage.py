"""Research source coverage: fail-closed tenant scope, unknown vs zero, no network."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from core.research_source_coverage import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    SCHEMA_ID,
    SECTION_BENCHMARK,
    SECTION_DRIVERS,
    SECTION_EARNINGS,
    SECTION_PIT,
    SECTION_PRICE,
    SECTION_SEC,
    build_research_source_coverage,
    research_source_coverage_contract,
)

SRC = Path(__file__).resolve().parents[1] / "core" / "research_source_coverage.py"


def _write_bars(path: Path, rows: list[dict[str, object]], *, date_index: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(rows)
    if date_index:
        frame["date"] = pd.to_datetime(frame["date"])
        frame = frame.set_index("date")
    frame.to_parquet(path)


def _seed_operator_scope(root: Path) -> dict[str, str]:
    compact = root / "compact"
    (compact / "eod").mkdir(parents=True)
    (compact / "eod_extra").mkdir(parents=True)
    (compact / "refresh").mkdir(parents=True)
    export = compact / "export" / "2026-12-29"
    export.mkdir(parents=True)
    _write_bars(
        compact / "eod" / "AAPL.parquet",
        [
            {"date": "2026-12-26", "open": 1, "high": 1, "low": 1, "close": 10.0, "volume": 1, "adjusted_close": 10.2},
            {"date": "2026-12-29", "open": 1, "high": 1, "low": 1, "close": 10.5, "volume": 1, "adjusted_close": 10.7},
        ],
    )
    for ticker, last, first in (
        ("SPY", "2026-12-29", "2026-12-26"),
        ("QQQ", "2026-12-29", "2026-12-26"),
        ("IWM", "2026-12-29", "2026-12-28"),
        ("XLE", "2026-12-29", "2026-12-26"),
        ("VIX", "2026-12-29", "2026-12-26"),
    ):
        _write_bars(
            compact / "eod_extra" / f"{ticker}.parquet",
            [
                {
                    "date": first,
                    "open": 1,
                    "high": 1,
                    "low": 1,
                    "close": 100.0,
                    "volume": 1,
                    "adjusted_close": 100.0,
                },
                {
                    "date": last,
                    "open": 1,
                    "high": 1,
                    "low": 1,
                    "close": 101.0,
                    "volume": 1,
                    "adjusted_close": 101.0,
                },
            ],
        )
    (compact / "refresh" / "status.json").write_text(
        json.dumps(
            {
                "last_run_end": "2026-12-29T18:04:14-06:00",
                "latest_bar_date": "2026-12-29",
                "universe_size": 4,
                "tickers_updated": 3,
                "failures_count": 0,
                "universe_by_source": {"sp": 2, "etf": 1, "r3000": 1},
                "stale_active": [],
            }
        ),
        encoding="utf-8",
    )
    (export / "manifest.json").write_text(
        json.dumps({"session": "2026-12-29", "missing": 1, "written": "2026-12-29T18:04:14-06:00"}),
        encoding="utf-8",
    )
    (compact / "build_summary.json").write_text(
        json.dumps({"tickers": 1, "no_file": ["ZZZ:missing"], "price_basis": "split-adjusted, not dividend-adjusted"}),
        encoding="utf-8",
    )
    (compact / "membership_sp1500.csv").write_text(
        "ticker,start_date,end_date,index\nAAA,,2020-01-01,sp500\nBBB,2016-01-01,,sp500\nCCC,2021-01-02,2020-01-01,sp400\n",
        encoding="utf-8",
    )
    (compact / "membership_sp500.csv").write_text(
        "ticker,start_date,end_date,index\nAAA,2000-01-01,,sp500\n",
        encoding="utf-8",
    )
    (compact / "membership_russell3000.csv").write_text(
        "ticker,start_date,end_date,index,name\nAAA,,,r3000,Alpha\n",
        encoding="utf-8",
    )
    (compact / "excluded_spells.csv").write_text(
        "index,code,name,start_date,end_date\nsp500,OLD,Old Co,2012-01-01,2013-01-01\n",
        encoding="utf-8",
    )
    (compact / "cik_map.csv").write_text(
        "code,cik,how\nAAA,0001,symbol\nBBB,,none\n",
        encoding="utf-8",
    )
    (compact / "sector_map.csv").write_text(
        "code,etf,source,sic\nAAA,XLK,gics_today,\nBBB,,missing,\n",
        encoding="utf-8",
    )

    us_all = root / "us_all"
    us_all.mkdir()
    _write_bars(
        us_all / "AAPL.parquet",
        [{"date": "2026-12-18", "open": 1, "high": 1, "low": 1, "close": 9.0, "volume": 1, "adjusted_close": 9.1}],
        date_index=False,
    )

    price_cache = root / "price_cache"
    price_cache.mkdir()
    _write_bars(
        price_cache / "SPY.parquet",
        [
            {"date": "2026-11-17", "open": 1, "high": 1, "low": 1, "close": 100.0, "volume": 1},
            {"date": "2026-12-24", "open": 1, "high": 1, "low": 1, "close": 101.0, "volume": 1},
        ],
        date_index=False,
    )
    (price_cache / "_meta.json").write_text(
        json.dumps(
            {
                "source": "Yahoo Finance via yfinance",
                "auto_adjust": True,
                "fetched_at": "2026-11-18T13:11:52",
                "tickers": {"SPY": {"rows": 2, "first": "2026-11-17", "last": "2026-11-17"}},
            }
        ),
        encoding="utf-8",
    )
    (price_cache / "AAPL.parquet").write_bytes((price_cache / "SPY.parquet").read_bytes())

    sec = root / "sec"
    sec.mkdir()
    pd.DataFrame(
        {
            "cik": ["1", "1", "2"],
            "concept": ["EPS", "EPS", "EPS"],
            "filed": ["2026-12-01", "2026-12-18", "2026-12-10"],
            "value": [1.0, 1.1, 0.0],
        }
    ).to_parquet(sec / "eps_facts.parquet", index=False)

    filing = root / "filing_intel"
    for name in ("submissions", "facts", "filings", "sections", "daily_index", "pending"):
        (filing / name).mkdir(parents=True)
    (filing / "submissions" / "CIK0001.json").write_text("{}", encoding="utf-8")
    (filing / "facts" / "CIK0001.json").write_text("{}", encoding="utf-8")
    (filing / "pending" / "a.json").write_text("{}", encoding="utf-8")

    earnings = root / ".earnings_cache.json"
    earnings.write_text(
        json.dumps(
            {
                "AAA": {
                    "provider": "finnhub",
                    "stored_at": 1798555496.940883,
                    "rows": [
                        {"date": "2026-12-01", "estimate_eps": 1.2, "actual_eps": 1.3, "source": "yfinance"},
                        {"date": "2026-12-15", "estimate_eps": 0, "actual_eps": None, "source": "calendar/earnings"},
                    ],
                }
            }
        ),
        encoding="utf-8",
    )
    pit = root / "sp500_pit.csv"
    pit.write_text("ticker,start_date,end_date\nAAA,2000-01-01,\n", encoding="utf-8")
    return {
        "compact_dir": str(compact),
        "us_all_compact_dir": str(us_all),
        "price_cache_dir": str(price_cache),
        "sec_dir": str(sec),
        "filing_intel_dir": str(filing),
        "earnings_cache_path": str(earnings),
        "sp500_pit_path": str(pit),
    }


def test_contract_documents_later_route_and_forbids_live_checks() -> None:
    contract = research_source_coverage_contract()
    assert contract["schema_id"] == SCHEMA_ID
    assert contract["network"] is False
    assert contract["live_check"] is False
    assert contract["predictive_validity"] is False
    assert contract["tenant_reads_disk"] is False
    assert contract["integration"]["route_later"] == "GET /api/research-desk/source-coverage"
    assert "source-coverage" in contract["integration"]["nav_aliases_later"]


def test_tenant_default_fail_closed_without_reading_disk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    scope = _seed_operator_scope(tmp_path)
    reads: list[str] = []
    original = Path.read_text

    def wrapped(self: Path, *args: Any, **kwargs: Any) -> str:
        reads.append(str(self))
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", wrapped)
    payload = build_research_source_coverage(data_scope=scope, audience=AUDIENCE_TENANT, as_of="2026-12-29")
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_scope_required"
    assert payload["authorized"] is False
    assert payload["network"] is False
    assert payload["live_check"] is False
    assert reads == []
    dumped = json.dumps(payload)
    assert str(tmp_path) not in dumped
    assert "compact_dir" not in dumped


def test_operator_without_scope_is_unavailable() -> None:
    payload = build_research_source_coverage(audience=AUDIENCE_OPERATOR, as_of="2026-12-29")
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "data_scope_required"
    assert payload["counts"]["checked"] == 0


def test_measured_zero_stays_zero_and_missing_stays_unknown(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    payload = build_research_source_coverage(
        data_scope=scope,
        audience=AUDIENCE_OPERATOR,
        as_of="2026-12-29",
    )
    assert payload["authorized"] is True
    assert payload["schema_id"] == SCHEMA_ID
    assert payload["predictive_validity"] is False
    assert payload["impact_validation"]["status"] == "not_run"
    assert payload["impact_validation"]["profit_factor"] is None
    compact = next(row for row in payload["sources"] if row["id"] == "eodhd_compact")
    assert compact["coverage"]["failures_count"] == 0
    assert compact["coverage"]["stale_active"] == 0
    assert compact["coverage"]["export_missing"] == 1
    filing = next(row for row in payload["sources"] if row["id"] == "filing_intel_cache")
    assert filing["coverage"]["daily_index"] == 0
    assert filing["coverage"]["submissions"] == 1
    earnings = next(row for row in payload["sources"] if row["id"] == "earnings_cache")
    assert earnings["coverage"]["rows_with_hour"] == 0
    assert earnings["coverage"]["rows_with_basis"] == 0
    assert earnings["coverage"]["rows_with_estimate"] == 2
    drivers = next(row for row in payload["sources"] if row["id"] == "driver_allowlist")
    assert "USO" in drivers["coverage"]["missing_tickers"]
    assert drivers["coverage"]["present"] >= 5
    dumped = json.dumps(payload)
    assert str(tmp_path) not in dumped
    assert payload["abspath_omitted"] is True


def test_stale_us_all_and_price_cache_meta_mismatch(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    payload = build_research_source_coverage(
        data_scope=scope,
        audience=AUDIENCE_OPERATOR,
        as_of="2026-12-29",
    )
    us_all = next(row for row in payload["sources"] if row["id"] == "eodhd_us_all")
    assert us_all["status"] == "stale"
    assert us_all["last_bar"] == "2026-12-18"
    cache = next(row for row in payload["sources"] if row["id"] == "backtest_price_cache")
    assert cache["coverage"]["meta_spy_last"] == "2026-11-17"
    assert cache["coverage"]["measured_spy_last"] == "2026-12-24"
    assert cache["status"] in {"stale", "partial"}
    spy = next(row for row in payload["sources"] if row["id"] == "price_cache_spy")
    assert spy["last_bar"] == "2026-12-24"
    assert spy["price_basis"] == "total_return_adjusted"


def test_pit_blank_starts_and_sec_partial_coverage(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    payload = build_research_source_coverage(
        data_scope=scope,
        audience=AUDIENCE_OPERATOR,
        as_of="2026-12-29",
    )
    pit = next(row for row in payload["sources"] if row["id"] == "membership_sp1500")
    assert pit["coverage"]["rows"] == 3
    assert pit["coverage"]["blank_start"] == 1
    assert pit["coverage"]["inverted"] == 1
    assert pit["status"] == "partial"
    russell = next(row for row in payload["sources"] if row["id"] == "membership_russell3000")
    assert russell["coverage"]["blank_start"] == 1
    cik = next(row for row in payload["sources"] if row["id"] == "cik_map")
    assert cik["coverage"]["blank_cik"] == 1
    assert cik["coverage"]["with_cik"] == 1
    facts = next(row for row in payload["sources"] if row["id"] == "sec_xbrl_facts")
    assert facts["coverage"]["filed_max"] == "2026-12-18"
    assert facts["status"] == "stale"
    sections = payload["sections"]
    assert set(sections) == {
        SECTION_PRICE,
        SECTION_PIT,
        SECTION_SEC,
        SECTION_EARNINGS,
        SECTION_DRIVERS,
        SECTION_BENCHMARK,
    }


def test_missing_injected_file_is_missing_not_zero(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    Path(scope["earnings_cache_path"]).unlink()
    payload = build_research_source_coverage(
        data_scope=scope,
        audience=AUDIENCE_OPERATOR,
        as_of="2026-12-29",
    )
    earnings = next(row for row in payload["sources"] if row["id"] == "earnings_cache")
    assert earnings["status"] == "missing"
    assert earnings["coverage"] == {}
    assert payload["counts"]["missing"] >= 1


def test_unchecked_when_scope_key_omitted(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    payload = build_research_source_coverage(
        data_scope={"compact_dir": scope["compact_dir"]},
        audience=AUDIENCE_OPERATOR,
        as_of="2026-12-29",
    )
    earnings = next(row for row in payload["sources"] if row["id"] == "earnings_cache")
    assert earnings["checked"] is False
    assert earnings["status"] == "unchecked"
    assert payload["counts"]["unchecked"] >= 1


def test_forbidden_env_and_unknown_scope_keys_rejected(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text("SECRET=1\n", encoding="utf-8")
    payload = build_research_source_coverage(
        data_scope={"earnings_cache_path": str(env_path)},
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["status"] == "invalid"
    assert payload["reason"] == "forbidden_path"
    payload = build_research_source_coverage(
        data_scope={"compact_dir": str(tmp_path), "not_allowed": "x"},
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["reason"] == "scope_key_not_allowlisted"


def test_tenant_snapshot_strips_paths_and_rejects_operator_snapshot() -> None:
    operator_snapshot = {
        "audience": "operator",
        "operator_artifact": True,
        "sources": [
            {
                "id": "eodhd_compact",
                "section": "price_cache",
                "label": "Compact",
                "checked": True,
                "status": "ok",
                "relpath": "D:/secret/compact",
                "original_url": "javascript:alert(1)",
                "coverage": {"eod_files": 0, "abspath": "D:/secret"},
            }
        ],
    }
    denied = build_research_source_coverage(snapshot=operator_snapshot, audience=AUDIENCE_TENANT)
    assert denied["authorized"] is False
    assert denied["reason"] == "tenant_operator_artifact_forbidden"

    tenant_snapshot = {
        "audience": "tenant",
        "tenant_scoped": True,
        "status": "partial",
        "sources": [
            {
                "id": "tenant_prices",
                "section": "price_cache",
                "role": "pricing",
                "label": "Tenant cache",
                "checked": True,
                "status": "ok",
                "relpath": "tenant/prices",
                "original_url": "https://www.sec.gov/edgar/search/",
                "coverage": {"files": 0, "missing": None},
            }
        ],
        "uncovered": [{"id": "pit_gics_history", "section": "pit_membership", "reason": "not_stored", "manual": True}],
    }
    payload = build_research_source_coverage(snapshot=tenant_snapshot, audience=AUDIENCE_TENANT, as_of="2026-12-29")
    assert payload["authorized"] is True
    source = payload["sources"][0]
    assert source["coverage"]["files"] == 0
    assert source["coverage"]["missing"] is None
    assert source["relpath"] is None
    assert source["original_url"] == "https://www.sec.gov/edgar/search/"
    assert payload["manual_sources"][0]["id"] == "pit_gics_history"


def test_module_does_not_import_network_config_or_secrets() -> None:
    text = SRC.read_text(encoding="utf-8")
    forbidden = (
        "import requests",
        "import urllib",
        "import socket",
        "import config",
        "from config",
        "load_dotenv",
        "schwab-py",
        "schwab.client",
    )
    lowered = text.lower()
    assert "never reads ``.env``" in text
    for token in forbidden:
        assert token not in lowered
    assert "http://" not in text


def _by_id(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {row["id"]: row for row in payload["sources"]}


def _operator(scope: dict[str, str], as_of: Any) -> dict[str, Any]:
    return build_research_source_coverage(data_scope=scope, audience=AUDIENCE_OPERATOR, as_of=as_of)


def _append_bar(path: Path, day: str, close: float, adjusted: float | None = None) -> None:
    frame = pd.read_parquet(path)
    row: dict[str, Any] = {column: 1 for column in frame.columns}
    row["close"] = close
    if "adjusted_close" in frame.columns:
        row["adjusted_close"] = close if adjusted is None else adjusted
    if "date" in frame.columns:
        row["date"] = day
        frame = pd.concat([frame, pd.DataFrame([row])], ignore_index=True)
    else:
        frame.loc[pd.Timestamp(day)] = row
    frame.to_parquet(path)


def _append_line(path: Path, line: str) -> None:
    path.write_text(path.read_text(encoding="utf-8") + line + "\n", encoding="utf-8")


def _plant_later_data(scope: dict[str, str]) -> None:
    """Add records dated 2026-12-30 to every dated store."""
    compact = Path(scope["compact_dir"])
    _append_bar(compact / "eod" / "AAPL.parquet", "2026-12-30", 99.0)
    for ticker in ("SPY", "QQQ", "IWM", "XLE", "VIX"):
        _append_bar(compact / "eod_extra" / f"{ticker}.parquet", "2026-12-30", 99.0, 55.0)
    _write_bars(compact / "eod_extra" / "USO.parquet", [{"date": "2026-12-30", "close": 70.0, "adjusted_close": 70.0}])
    _append_bar(Path(scope["us_all_compact_dir"]) / "AAPL.parquet", "2026-12-30", 99.0)
    _append_bar(Path(scope["price_cache_dir"]) / "SPY.parquet", "2026-12-30", 99.0)
    later_export = compact / "export" / "2026-12-30"
    later_export.mkdir()
    (later_export / "manifest.json").write_text(
        json.dumps({"session": "2026-12-30", "missing": 77, "written": "2026-12-30T18:04:14-06:00"}), encoding="utf-8"
    )
    _append_line(compact / "membership_sp1500.csv", "NEW,2026-12-30,,sp500")
    _append_line(compact / "membership_sp500.csv", "NEW,2026-12-30,,sp500")
    _append_line(Path(scope["sp500_pit_path"]), "NEW,2026-12-30,")
    facts = Path(scope["sec_dir"]) / "eps_facts.parquet"
    later = pd.DataFrame({"cik": ["9"], "concept": ["EPS"], "filed": ["2026-12-30"], "value": [5.0]})
    pd.concat([pd.read_parquet(facts), later], ignore_index=True).to_parquet(facts, index=False)
    cache = Path(scope["earnings_cache_path"])
    entries = json.loads(cache.read_text(encoding="utf-8"))
    entries["NEW"] = {"provider": "later", "stored_at": "2026-12-30T12:00:00", "rows": [{"source": "later"}]}
    cache.write_text(json.dumps(entries), encoding="utf-8")


def _comparable(row: dict[str, Any]) -> dict[str, Any]:
    # last_check and sha256 describe the file on disk, not the data shown as of the cutoff.
    clean = {key: value for key, value in row.items() if key != "last_check"}
    if row["id"] == "sec_xbrl_facts":
        files = [{k: v for k, v in item.items() if k != "sha256"} for item in row["coverage"]["files"]]
        clean["coverage"] = {**row["coverage"], "files": files}
    # Directory counts are undated inventory, and the plant adds one file here.
    if row["id"] == "eodhd_compact":
        clean["coverage"] = {**row["coverage"], "eod_extra_files": None}
    return clean


def _dates_in(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [day for key, item in value.items() if key != "last_check" for day in _dates_in(item)]
    if isinstance(value, list):
        return [day for item in value for day in _dates_in(item)]
    return re.findall(r"\d{4}-\d{2}-\d{2}", value) if isinstance(value, str) else []


def test_records_after_as_of_do_not_change_the_view(tmp_path: Path) -> None:
    clean = _seed_operator_scope(tmp_path / "clean")
    planted = _seed_operator_scope(tmp_path / "planted")
    _plant_later_data(planted)
    before = _by_id(_operator(clean, "2026-12-29"))
    after = _by_id(_operator(planted, "2026-12-29"))
    assert set(before) == set(after)
    changed = [key for key in before if _comparable(before[key]) != _comparable(after[key])]
    assert changed == []
    # The planted records are real: one day later they are all visible.
    next_day = _by_id(_operator(planted, "2026-12-30"))
    assert next_day["eodhd_us_all"]["last_bar"] == "2026-12-30"
    assert next_day["price_cache_spy"]["last_bar"] == "2026-12-30"
    assert next_day["sec_xbrl_facts"]["coverage"]["filed_max"] == "2026-12-30"
    assert next_day["membership_sp500"]["coverage"]["rows"] == 2
    assert next_day["earnings_cache"]["coverage"]["tickers"] == 2
    assert next_day["compact_benchmarks"]["coverage"]["benchmarks"][0]["adjusted_close_distinct"] is True
    assert "USO" not in next_day["driver_allowlist"]["coverage"]["missing_tickers"]


def test_refresh_after_as_of_is_withheld_and_bars_are_measured(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    payload = _operator(scope, "2026-12-28")
    compact = _by_id(payload)["eodhd_compact"]
    assert compact["last_bar"] == "2026-12-26"
    assert compact["last_success"] is None
    assert compact["status"] == "stale"
    assert compact["coverage"]["universe_size"] is None
    assert compact["coverage"]["export_missing"] is None
    assert "withheld" in compact["notes"]


def test_early_as_of_shows_no_later_date_and_reports_missing(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    payload = _operator(scope, "2026-11-20")
    assert payload["as_of"] == "2026-11-20"
    late = [(row["id"], day) for row in payload["sources"] for day in _dates_in(row) if day > "2026-11-20"]
    assert late == []
    rows = _by_id(payload)
    assert rows["eodhd_compact"]["reason"] == "no_bars_on_or_before_as_of"
    assert rows["eodhd_us_all"]["reason"] == "no_bars_on_or_before_as_of"
    assert rows["sec_xbrl_facts"]["reason"] == "no_filings_on_or_before_as_of"
    assert rows["earnings_cache"]["reason"] == "no_entries_stored_on_or_before_as_of"
    for source_id in ("eodhd_compact", "eodhd_us_all", "sec_xbrl_facts", "earnings_cache"):
        assert rows[source_id]["status"] == "missing"
    assert rows["driver_allowlist"]["coverage"]["present"] == 0
    assert rows["price_cache_spy"]["last_bar"] == "2026-11-17"
    assert rows["price_cache_spy"]["coverage"]["n"] == 1


def test_membership_exit_after_as_of_stays_open(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    Path(scope["sp500_pit_path"]).write_text(
        "ticker,start_date,end_date\nAAA,2000-01-01,2026-12-30\nBBB,2000-01-01,2020-01-01\n", encoding="utf-8"
    )
    assert _by_id(_operator(scope, "2026-12-29"))["sp500_pit_history"]["coverage"]["blank_end"] == 1
    assert _by_id(_operator(scope, "2026-12-30"))["sp500_pit_history"]["coverage"]["blank_end"] == 0


def test_as_of_defaults_to_today_only_when_omitted(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    from core.point_in_time import market_today

    assert _operator(scope, None)["as_of"] == market_today()
    for bad in ("2026-02-30", "12/29/2026", "2026-12-29 extra", "today"):
        rejected = _operator(scope, bad)
        assert rejected["status"] == "invalid", bad
        assert rejected["reason"] == "invalid_as_of"
        assert "sources" not in rejected


def test_snapshot_after_as_of_is_closed() -> None:
    snapshot = {
        "tenant_scoped": True,
        "sources": [{"id": "tenant_prices", "section": SECTION_PRICE, "status": "ok", "last_bar": "2026-12-29"}],
    }
    late = build_research_source_coverage(snapshot=snapshot, audience=AUDIENCE_TENANT, as_of="2026-12-28")
    assert late["reason"] == "snapshot_after_as_of"
    assert "tenant_prices" not in json.dumps(late)
    same_day = build_research_source_coverage(snapshot=snapshot, audience=AUDIENCE_TENANT, as_of="2026-12-29")
    assert same_day["authorized"] is True


def test_route_passes_the_requested_as_of(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import research_desk as operator

    scope = _seed_operator_scope(tmp_path)
    monkeypatch.setattr(operator, "operator_research_source_scope", lambda: scope)
    monkeypatch.setattr(operator, "_SOURCE_COVERAGE_CACHE", {})
    current = operator.research_source_coverage()
    from core.point_in_time import market_today

    assert current.data["as_of"] == market_today()
    past = operator.research_source_coverage(as_of="2026-12-28")
    assert past.ok is True
    assert past.data["as_of"] == "2026-12-28"
    assert _by_id(past.data)["compact_benchmarks"]["last_bar"] == "2026-12-28"
    assert _by_id(current.data)["compact_benchmarks"]["last_bar"] == "2026-12-29"
    bad = operator.research_source_coverage(as_of="2026-12-28x")
    assert bad.ok is False
    assert "as_of" in str(bad.error)


# --- review r1 regressions -------------------------------------------------


def _write_export(compact: Path, session: str, *, missing: int, written: str | None) -> None:
    folder = compact / "export" / session
    folder.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {"session": session, "missing": missing}
    if written is not None:
        manifest["written"] = written
    (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_newest_export_is_used_when_many_exports_exist(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    compact = Path(scope["compact_dir"])
    for day in pd.date_range("2026-10-01", periods=60):
        _write_export(compact, day.date().isoformat(), missing=9, written=f"{day.date().isoformat()}T18:00:00")
    assert _by_id(_operator(scope, "2026-12-29"))["eodhd_compact"]["coverage"]["export_missing"] == 1


def test_export_rewritten_after_as_of_is_not_shown(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    compact = Path(scope["compact_dir"])
    _write_export(compact, "2026-12-26", missing=3, written="2026-12-26T18:00:00")
    _write_export(compact, "2026-12-28", missing=77, written="2026-12-30T09:00:00")
    assert _by_id(_operator(scope, "2026-12-28"))["eodhd_compact"]["coverage"]["export_missing"] == 3
    # The older export's session must not hide bars that are present through the cutoff.
    _append_bar(compact / "eod" / "AAPL.parquet", "2026-12-28", 10.4)
    assert _by_id(_operator(scope, "2026-12-28"))["eodhd_compact"]["last_bar"] == "2026-12-28"
    _write_export(compact, "2026-12-28", missing=77, written=None)
    assert _by_id(_operator(scope, "2026-12-28"))["eodhd_compact"]["coverage"]["export_missing"] == 3


@pytest.mark.parametrize("stamp", [None, "", "12/30/2026"], ids=["absent", "blank", "not-iso"])
def test_undated_summaries_are_withheld_for_a_past_as_of(tmp_path: Path, stamp: str | None) -> None:
    scope = _seed_operator_scope(tmp_path)
    compact = Path(scope["compact_dir"])
    refresh = json.loads((compact / "refresh" / "status.json").read_text(encoding="utf-8"))
    build = json.loads((compact / "build_summary.json").read_text(encoding="utf-8"))
    refresh.pop("last_run_end")
    if stamp is not None:
        refresh["last_run_end"] = stamp
        build["built"] = stamp
    (compact / "refresh" / "status.json").write_text(json.dumps(refresh), encoding="utf-8")
    (compact / "build_summary.json").write_text(json.dumps(build), encoding="utf-8")
    row = _by_id(_operator(scope, "2026-12-29"))["eodhd_compact"]
    assert row["coverage"]["universe_size"] is None
    assert row["coverage"]["build_tickers"] is None
    assert row["last_bar"] == "2026-12-29", "bars are measured when the summary is withheld"
    today = _by_id(_operator(scope, None))["eodhd_compact"]
    assert today["coverage"]["universe_size"] == 4
    assert today["coverage"]["build_tickers"] == 1


def test_compact_without_metadata_measures_bars_and_empty_store_is_missing(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    compact = Path(scope["compact_dir"])
    (compact / "refresh" / "status.json").unlink()
    (compact / "export" / "2026-12-29" / "manifest.json").unlink()
    row = _by_id(_operator(scope, "2026-12-29"))["eodhd_compact"]
    assert row["last_bar"] == "2026-12-29"
    (compact / "eod" / "AAPL.parquet").unlink()
    empty = _by_id(_operator(scope, "2026-12-29"))["eodhd_compact"]
    assert empty["coverage"]["eod_files"] == 0
    assert empty["status"] == "missing"


@pytest.mark.parametrize("kind", ["corrupt", "undated", "empty"])
def test_files_without_readable_bar_dates_are_never_ok(tmp_path: Path, kind: str) -> None:
    scope = _seed_operator_scope(tmp_path)
    compact = Path(scope["compact_dir"])
    (compact / "refresh" / "status.json").unlink()
    (compact / "export" / "2026-12-29" / "manifest.json").unlink()
    targets = [
        compact / "eod" / "AAPL.parquet",
        *(compact / "eod_extra").glob("*.parquet"),
        Path(scope["us_all_compact_dir"]) / "AAPL.parquet",
        *Path(scope["price_cache_dir"]).glob("*.parquet"),
    ]
    for path in targets:
        if kind == "corrupt":
            path.write_bytes(b"not parquet")
        else:
            # A plain RangeIndex is not a date, so it must not be read as 1970.
            pd.DataFrame({"close": [1.0, 2.0] if kind == "undated" else []}).to_parquet(path)
    rows = _by_id(_operator(scope, "2026-12-29"))
    for source_id in ("eodhd_compact", "eodhd_us_all", "backtest_price_cache", "compact_benchmarks"):
        assert rows[source_id]["status"] == "partial", source_id
        assert rows[source_id]["last_bar"] is None, source_id
    assert rows["price_cache_spy"]["status"] == "missing"
    assert rows["price_cache_spy"]["coverage"]["present"] is False
    assert rows["driver_allowlist"]["coverage"]["present"] == 0
    assert "SPY" in rows["driver_allowlist"]["coverage"]["missing_tickers"]
    assert rows["compact_benchmarks"]["coverage"]["missing"] == ["SPY", "QQQ", "IWM"]


def test_capitalised_date_column_is_a_bar_date(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    path = Path(scope["us_all_compact_dir"]) / "AAPL.parquet"
    pd.DataFrame({"Date": ["2026-12-18", "2026-12-30"], "close": [1.0, 2.0]}).to_parquet(path)
    row = _by_id(_operator(scope, "2026-12-29"))["eodhd_us_all"]
    assert (row["last_bar"], row["coverage"]["sample_bars"]) == ("2026-12-18", 1)


def test_undated_bars_are_not_counted_as_known(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    path = Path(scope["us_all_compact_dir"]) / "AAPL.parquet"
    pd.DataFrame({"date": ["2026-12-18", None, "junk"], "close": [1.0, 2.0, 3.0]}).to_parquet(path)
    assert _by_id(_operator(scope, "2026-12-29"))["eodhd_us_all"]["coverage"]["sample_bars"] == 1


def test_non_iso_membership_dates_are_unverified_not_known(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    Path(scope["sp500_pit_path"]).write_text(
        "ticker,start_date,end_date\nAAA,2000-01-01,\nNEW,12/30/2026,\nBAD,2000-01-01,01/05/2027\n", encoding="utf-8"
    )
    row = _by_id(_operator(scope, "2026-12-29"))["sp500_pit_history"]
    assert row["status"] == "partial"
    assert row["coverage"]["unparseable_dates"] == 2
    assert row["coverage"]["rows"] == 2, "a spell with an unreadable start cannot be shown to predate the cutoff"


def test_non_iso_filing_dates_are_not_known_at_a_past_as_of(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    facts = Path(scope["sec_dir"]) / "eps_facts.parquet"
    pd.DataFrame({"cik": ["1", "2"], "filed": ["2026-12-18", "12/30/2026"], "value": [1.0, 2.0]}).to_parquet(facts)
    row = _by_id(_operator(scope, "2026-12-29"))["sec_xbrl_facts"]
    assert row["coverage"]["rows_total"] == 1
    assert row["coverage"]["filed_max"] == "2026-12-18"
    pd.DataFrame({"cik": ["1"], "value": [1.0]}).to_parquet(facts)
    undated = _by_id(_operator(scope, None))["sec_xbrl_facts"]
    assert undated["status"] == "partial"
    assert undated["last_success"] is None


def test_sec_facts_read_only_the_columns_they_use(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    scope = _seed_operator_scope(tmp_path)
    asked: list[Any] = []
    original = pd.read_parquet

    def recording(path: Any, *args: Any, **kwargs: Any) -> Any:
        if Path(path).name == "eps_facts.parquet":
            asked.append(kwargs.get("columns"))
        return original(path, *args, **kwargs)

    monkeypatch.setattr(pd, "read_parquet", recording)
    _operator(scope, "2026-12-29")
    assert asked and all(set(columns or ["all"]) == {"cik", "filed"} for columns in asked)


def test_empty_cik_map_is_missing_not_ok(tmp_path: Path) -> None:
    scope = _seed_operator_scope(tmp_path)
    (Path(scope["compact_dir"]) / "cik_map.csv").write_text("code,cik,how\n", encoding="utf-8")
    assert _by_id(_operator(scope, "2026-12-29"))["cik_map"]["status"] == "missing"


@pytest.mark.parametrize(
    "source",
    [
        {"last_bar": "2026-12-01", "coverage": {"benchmarks": [{"ticker": "SPY", "last": "2026-12-29"}]}},
        {"last_bar": "2026-12-01", "coverage": {"filed_max": "2026-12-29"}},
        {"last_bar": "12/29/2026"},
        {"last_success": "yesterday"},
    ],
    ids=["nested-row", "nested-key", "last-bar-not-iso", "last-success-not-iso"],
)
def test_snapshot_with_later_or_unreadable_content_is_closed(source: dict[str, Any]) -> None:
    snapshot = {
        "tenant_scoped": True,
        "sources": [{"id": "tenant_prices", "section": SECTION_PRICE, "status": "ok", **source}],
    }
    late = build_research_source_coverage(snapshot=snapshot, audience=AUDIENCE_TENANT, as_of="2026-12-28")
    assert late["reason"] == "snapshot_after_as_of"
    assert "tenant_prices" not in json.dumps(late)
