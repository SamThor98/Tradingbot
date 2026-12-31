"""Driver-study source adapter: allowlist, fail-closed tenant scope, no fill."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from core.driver_study_sources import (
    ALLOWLIST,
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    SCHEMA_ID,
    SECTOR_ETF_TICKERS,
    driver_study_source_contract,
    inventory_driver_study_sources,
    load_driver_study_daily_bars,
    load_driver_study_daily_bars_batch,
    load_monthly_sector_etf_series,
    to_driver_study_series,
)


def _write_bars(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(rows)
    if path.suffix.lower() == ".parquet":
        frame.to_parquet(path, index=False)
    else:
        frame.to_csv(path, index=False)


def _scope(compact_dir: Path) -> dict[str, str]:
    return {"compact_dir": str(compact_dir)}


def _seed_compact(root: Path) -> Path:
    compact = root / "compact"
    spy_rows = [
        {
            "date": "2026-01-02",
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.5,
            "volume": 10,
            "adjusted_close": 100.5,
        },
        {
            "date": "2026-01-05",
            "open": 100.5,
            "high": 102.0,
            "low": 100.0,
            "close": 101.0,
            "volume": 11,
            "adjusted_close": 101.0,
        },
        {
            "date": "2026-01-06",
            "open": 101.0,
            "high": 103.0,
            "low": 100.5,
            "close": 102.0,
            "volume": 12,
            "adjusted_close": 102.0,
        },
        {
            "date": "2026-02-02",
            "open": 102.0,
            "high": 104.0,
            "low": 101.5,
            "close": 103.0,
            "volume": 13,
            "adjusted_close": 103.0,
        },
        {
            "date": "2026-02-27",
            "open": 103.0,
            "high": 105.0,
            "low": 102.5,
            "close": 104.0,
            "volume": 14,
            "adjusted_close": 104.0,
        },
    ]
    _write_bars(compact / "eod_extra" / "SPY.parquet", spy_rows)
    aapl_rows = [
        {
            "date": "2026-01-02",
            "open": 10.0,
            "high": 10.5,
            "low": 9.8,
            "close": 10.2,
            "volume": 100,
            "adjusted_close": 9.1,
        },
        {
            "date": "2026-01-05",
            "open": 10.2,
            "high": 10.6,
            "low": 10.0,
            "close": 10.4,
            "volume": 110,
            "adjusted_close": 9.3,
        },
        {
            "date": "2026-01-06",
            "open": 10.4,
            "high": 10.8,
            "low": 10.2,
            "close": 10.6,
            "volume": 120,
            "adjusted_close": 9.5,
        },
        {
            "date": "2026-02-02",
            "open": 10.6,
            "high": 11.0,
            "low": 10.4,
            "close": 10.8,
            "volume": 130,
            "adjusted_close": 9.7,
        },
    ]
    _write_bars(compact / "eod" / "AAPL.parquet", aapl_rows)
    xle_rows = [
        {
            "date": "2026-01-02",
            "open": 50.0,
            "high": 51.0,
            "low": 49.0,
            "close": 50.5,
            "volume": 20,
            "adjusted_close": 50.5,
        },
        {
            "date": "2026-01-06",
            "open": 50.5,
            "high": 51.5,
            "low": 50.0,
            "close": 51.0,
            "volume": 21,
            "adjusted_close": 51.0,
        },
        {
            "date": "2026-02-27",
            "open": 51.0,
            "high": 52.0,
            "low": 50.5,
            "close": 51.5,
            "volume": 22,
            "adjusted_close": 51.5,
        },
    ]
    _write_bars(compact / "eod_extra" / "XLE.parquet", xle_rows)
    for ticker in SECTOR_ETF_TICKERS:
        if ticker == "XLE":
            continue
        _write_bars(
            compact / "eod_extra" / f"{ticker}.parquet",
            [
                {
                    "date": "2026-01-30",
                    "open": 20.0,
                    "high": 21.0,
                    "low": 19.5,
                    "close": 20.5,
                    "volume": 5,
                    "adjusted_close": 20.5,
                },
                {
                    "date": "2026-02-27",
                    "open": 20.5,
                    "high": 21.5,
                    "low": 20.0,
                    "close": 21.0,
                    "volume": 6,
                    "adjusted_close": 21.0,
                },
            ],
        )
    _write_bars(
        compact / "eod_extra" / "WTI.parquet",
        [
            {
                "date": "2026-01-02",
                "open": 2.0,
                "high": 2.1,
                "low": 1.9,
                "close": 2.0,
                "volume": 1,
                "adjusted_close": 2.0,
            }
        ],
    )
    return compact


def test_contract_documents_pure_json_signature() -> None:
    contract = driver_study_source_contract()
    assert contract["schema_id"] == SCHEMA_ID
    assert contract["defaults"]["audience"] == AUDIENCE_TENANT
    assert contract["defaults"]["fail_closed_without_scope"] is True
    assert "load_monthly_sector_etf_series" in contract["functions"]
    assert "USO" in ALLOWLIST
    assert "XLE" in ALLOWLIST
    assert "WTI" not in ALLOWLIST


def test_tenant_default_fail_closed_and_does_not_read_files(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("tenant default must not read cached bars")

    monkeypatch.setattr(pd, "read_parquet", _boom)
    monkeypatch.setattr(pd, "read_csv", _boom)
    payload = load_driver_study_daily_bars("SPY", as_of="2026-02-27")
    assert payload["status"] == "unavailable"
    assert payload["authorized"] is False
    assert payload["authorization"] == "not_authorized"
    assert payload["reason"] == "tenant_scope_required"
    assert payload["dates"] == []
    blob = json.dumps(payload)
    assert "TradingBot" not in blob
    assert "eodhd" not in blob
    monthly = load_monthly_sector_etf_series(as_of="2026-02-27")
    assert monthly["authorized"] is False
    inventory = inventory_driver_study_sources()
    assert inventory["authorized"] is False
    assert inventory["counts"] is None


def test_injected_scope_reads_allowlisted_daily_bars(tmp_path: Path) -> None:
    compact = _seed_compact(tmp_path)
    payload = load_driver_study_daily_bars(
        "AAPL",
        as_of="2026-02-02",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["status"] == "ok"
    assert payload["dates"] == ["2026-01-02", "2026-01-05", "2026-01-06", "2026-02-02"]
    assert payload["values"][0] == 10.2
    assert payload["provenance"]["sha256"]
    assert payload["provenance"]["relpath"] == "eod/AAPL.parquet"
    assert payload["provenance"]["abspath_omitted"] is True
    assert payload["quality"]["close_is_total_return"] is False
    assert payload["quality"]["total_return_distinct"] is True
    assert payload["forward_fill"] is False
    series = to_driver_study_series(payload)
    assert series["dates"] == payload["dates"]
    assert series["values"] == payload["values"]
    assert series["value_kind"] == "close"


def test_as_of_excludes_later_bars_without_fill(tmp_path: Path) -> None:
    compact = _seed_compact(tmp_path)
    payload = load_driver_study_daily_bars(
        "SPY",
        as_of="2026-01-05",
        data_scope=_scope(compact),
        audience=AUDIENCE_TENANT,
    )
    assert payload["status"] == "ok"
    assert payload["dates"] == ["2026-01-02", "2026-01-05"]
    assert payload["future_excluded"] == 3
    assert "2026-01-06" not in payload["dates"]


def test_missing_session_is_gap_not_forward_filled(tmp_path: Path) -> None:
    compact = _seed_compact(tmp_path)
    payload = load_driver_study_daily_bars(
        "XLE",
        as_of="2026-02-27",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["status"] == "ok"
    assert "2026-01-05" not in payload["dates"]
    assert payload["gaps"]["forward_fill"] is False
    assert payload["coverage"]["forward_filled"] == 0
    assert payload["gaps"]["missing_vs_spy_count"] >= 1
    assert "2026-01-05" in payload["gaps"]["missing_vs_spy_sample"]
    late = load_driver_study_daily_bars(
        "XLE",
        as_of="2026-02-27",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
        start="2026-02-01",
    )
    assert late["coverage"]["leading_spy_sessions_before_series"] >= 1
    assert payload["not_equivalent_to"] == "wti_physical_spot"
    assert "not WTI spot" in payload["label"]


def test_uso_missing_is_gap_and_not_replaced(tmp_path: Path) -> None:
    compact = _seed_compact(tmp_path)
    payload = load_driver_study_daily_bars(
        "USO",
        as_of="2026-02-27",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "uso_missing_not_wti_spot"
    assert payload["dates"] == []
    assert payload["not_equivalent_to"] == "wti_physical_spot"


def test_wti_equity_ticker_is_rejected(tmp_path: Path) -> None:
    compact = _seed_compact(tmp_path)
    payload = load_driver_study_daily_bars(
        "WTI",
        as_of="2026-02-27",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["status"] == "rejected"
    assert payload["reason"] == "false_oil_proxy_rejected"
    assert payload["dates"] == []


def test_duplicate_dates_are_rejected(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    _write_bars(
        compact / "eod" / "AAPL.csv",
        [
            {"date": "2026-01-02", "close": 10.0},
            {"date": "2026-01-02", "close": 10.5},
        ],
    )
    payload = load_driver_study_daily_bars(
        "AAPL",
        as_of="2026-01-02",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["status"] == "rejected"
    assert payload["reason"] == "duplicate_dates"


def test_nonpositive_close_is_rejected(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    _write_bars(
        compact / "eod" / "AAPL.csv",
        [
            {"date": "2026-01-02", "close": 10.0},
            {"date": "2026-01-05", "close": 0.0},
        ],
    )
    payload = load_driver_study_daily_bars(
        "AAPL",
        as_of="2026-01-05",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["status"] == "rejected"
    assert payload["reason"] == "nonpositive_or_invalid_close"


def test_invalid_date_is_rejected(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    _write_bars(
        compact / "eod" / "AAPL.csv",
        [
            {"date": "2026-01-02", "close": 10.0},
            {"date": "not-a-date", "close": 10.5},
        ],
    )
    payload = load_driver_study_daily_bars(
        "AAPL",
        as_of="2026-01-05",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["status"] == "rejected"
    assert payload["reason"] == "invalid_date"


def test_unknown_ticker_rejected_even_with_scope(tmp_path: Path) -> None:
    compact = _seed_compact(tmp_path)
    payload = load_driver_study_daily_bars(
        "ZZZZ",
        as_of="2026-02-27",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["status"] == "rejected"
    assert payload["reason"] == "ticker_not_allowlisted"


def test_monthly_sector_series_uses_last_session_and_price_only_caveat(tmp_path: Path) -> None:
    compact = _seed_compact(tmp_path)
    payload = load_monthly_sector_etf_series(
        as_of="2026-02-27",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["status"] == "ok"
    assert payload["price_only"] is True
    assert payload["etf_proxy"] is True
    assert payload["french_industry_dataset"] is False
    xle = payload["series"]["XLE"]
    assert [point["session_date"] for point in xle["points"]] == ["2026-01-06", "2026-02-27"]
    assert xle["points"][0]["month_end"] == "2026-01-31"
    assert xle["points"][1]["close"] == 51.5
    assert any("price-only" in caveat for caveat in payload["caveats"])
    assert payload["market"]["ticker"] == "SPY"
    assert payload["panel_rows"]


def test_complete_friday_month_is_not_flagged_incomplete(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    rows = [
        {"date": "2020-01-31", "close": 10.0, "adjusted_close": 10.0},
        {"date": "2020-02-28", "close": 11.0, "adjusted_close": 11.0},
    ]
    for ticker in ("SPY",) + SECTOR_ETF_TICKERS:
        _write_bars(compact / "eod_extra" / f"{ticker}.parquet", rows)
    payload = load_monthly_sector_etf_series(
        as_of="2020-02-28",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    last = payload["series"]["XLB"]["points"][-1]
    assert last["session_date"] == "2020-02-28"
    assert last["incomplete_trailing_month"] is False
    panel_last = [row for row in payload["panel_rows"] if row["group"] == "XLB"][-1]
    assert panel_last.get("incomplete_trailing_month") is False
    assert panel_last.get("return") == pytest.approx(0.1)


def test_incomplete_trailing_month_is_flagged_on_panel_rows(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    rows = [
        {"date": "2020-01-31", "close": 10.0, "adjusted_close": 10.0},
        {"date": "2020-02-14", "close": 11.0, "adjusted_close": 11.0},
    ]
    for ticker in ("SPY",) + SECTOR_ETF_TICKERS:
        _write_bars(compact / "eod_extra" / f"{ticker}.parquet", rows)
    payload = load_monthly_sector_etf_series(
        as_of="2020-02-14",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    point = payload["series"]["XLB"]["points"][-1]
    assert point["incomplete_trailing_month"] is True
    assert point["return"] is None
    panel_last = [row for row in payload["panel_rows"] if row["group"] == "XLB"][-1]
    assert panel_last.get("incomplete_trailing_month") is True
    assert panel_last.get("return") is None


def test_nonconsecutive_monthly_return_is_not_bridged(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    rows = [
        {"date": "2020-01-31", "close": 10.0, "adjusted_close": 10.0},
        {"date": "2020-03-31", "close": 12.0, "adjusted_close": 12.0},
    ]
    for ticker in ("SPY",) + SECTOR_ETF_TICKERS:
        _write_bars(compact / "eod_extra" / f"{ticker}.parquet", rows)
    payload = load_monthly_sector_etf_series(
        as_of="2020-03-31",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    march = payload["series"]["XLB"]["points"][-1]
    assert march["month"] == "2020-03"
    assert march["return"] is None
    assert march["nonconsecutive_month"] is True
    panel_last = [row for row in payload["panel_rows"] if row["group"] == "XLB"][-1]
    assert panel_last.get("return") is None


def test_as_of_suffix_is_invalid(tmp_path: Path) -> None:
    compact = _seed_compact(tmp_path)
    payload = load_driver_study_daily_bars(
        "SPY",
        as_of="2026-02-27 extra",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["status"] == "invalid"
    assert payload["reason"] == "invalid_as_of"
    assert payload["dates"] == []


def test_duplicate_batch_tickers_are_explicit(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    _write_bars(
        compact / "eod_extra" / "SPY.parquet",
        [{"date": "2020-02-14", "close": 10.0, "adjusted_close": 10.0}],
    )
    payload = load_driver_study_daily_bars_batch(
        ["SPY", "SPY", "spy"],
        as_of="2020-02-14",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["requested_count"] == 3
    assert payload["unique_requested_count"] == 1
    assert payload["loaded"] == 1
    assert payload["duplicate_tickers"] == ["SPY"]
    assert payload["status"] != "ok"


def test_batch_is_bounded(tmp_path: Path) -> None:
    compact = _seed_compact(tmp_path)
    tickers = ["AAPL", "SPY", "USO"] + [f"T{i}" for i in range(50)]
    payload = load_driver_study_daily_bars_batch(
        tickers,
        as_of="2026-02-27",
        data_scope=_scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["truncated_request"] is True
    assert payload["requested_count"] == 40
    assert payload["series"]["AAPL"]["status"] == "ok"
    assert payload["series"]["USO"]["status"] == "unavailable"


def test_inventory_counts_injected_allowlist(tmp_path: Path) -> None:
    compact = _seed_compact(tmp_path)
    payload = inventory_driver_study_sources(data_scope=_scope(compact), audience=AUDIENCE_OPERATOR)
    assert payload["status"] == "ok"
    assert payload["counts"]["liquid_present"] == 1
    assert payload["counts"]["sector_etf_present"] == 11
    assert payload["uso_present"] is False
    assert payload["xle_present"] is True
    assert payload["wti_equity_file_ignored"] is True
    assert "USO" in payload["missing"]
    assert "AAPL" in payload["present"]


def test_tenant_payload_omits_absolute_paths(tmp_path: Path) -> None:
    compact = _seed_compact(tmp_path)
    payload = load_driver_study_daily_bars(
        "SPY",
        as_of="2026-02-27",
        data_scope=_scope(compact),
        audience=AUDIENCE_TENANT,
    )
    blob = json.dumps(payload)
    assert str(compact) not in blob
    assert payload["provenance"]["relpath"] == "eod_extra/SPY.parquet"
    assert payload["authorized"] is True
