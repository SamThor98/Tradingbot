"""Offline driver-study integration: synthetic cache, direct routes, no HTTPX."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pandas as pd
import pytest

from core.driver_study_service import (
    ALTERNATIVE_MEASURED_COHORT,
    INTENDED_DEFAULT_TICKERS,
    build_driver_study_payload,
    build_industry_study_payload,
    panel_rows_from_monthly_points,
    tenant_driver_studies_unavailable,
    tenant_industry_study_unavailable,
)
from core.driver_study_sources import ALLOWLIST, SECTOR_ETF_TICKERS

SERVICE = Path(__file__).resolve().parent.parent / "core" / "driver_study_service.py"
OPERATOR = Path(__file__).resolve().parent.parent / "webapp" / "routes" / "research_desk.py"
TENANT = Path(__file__).resolve().parent.parent / "webapp" / "routes" / "tenant_research_desk.py"


def _write_bars(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(path, index=False)


def _session_rows(start: date, n: int, px0: float, drift: float, shock: float = 0.0) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    day = start
    price = px0
    written = 0
    while written < n:
        if day.weekday() < 5:
            phase = (written * (3 + int(shock * 10))) % 11
            wave = shock * ((phase - 5) * 0.0015)
            price = price * (1.0 + drift + wave)
            rows.append(
                {
                    "date": day.isoformat(),
                    "open": price,
                    "high": price,
                    "low": price,
                    "close": price,
                    "volume": 1000,
                    "adjusted_close": price,
                }
            )
            written += 1
        day += timedelta(days=1)
    return rows


def _seed_driver_cache(root: Path) -> Path:
    compact = root / "compact"
    start = date(2024, 1, 2)
    files = {
        "SPY": (100.0, 0.0010, 0.2),
        "XLE": (80.0, 0.0014, 1.0),
        "CVX": (90.0, 0.0015, 1.3),
        "XOM": (85.0, 0.0013, 0.8),
        "CAT": (75.0, 0.0008, 0.3),
        "GE": (60.0, 0.0006, -0.2),
        "WMT": (55.0, 0.0004, 0.1),
        "COP": (70.0, 0.0012, 0.5),
    }
    for ticker, (px0, drift, shock) in files.items():
        folder = compact / ("eod_extra" if ticker in {"SPY", "XLE"} else "eod")
        _write_bars(folder / f"{ticker}.parquet", _session_rows(start, 280, px0, drift, shock))
    return compact


def _month_end_rows(year: int, month: int, close: float) -> dict[str, object]:
    if month == 12:
        stamp = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        stamp = date(year, month + 1, 1) - timedelta(days=1)
    return {
        "date": stamp.isoformat(),
        "open": close,
        "high": close,
        "low": close,
        "close": close,
        "volume": 1000,
        "adjusted_close": close,
    }


def _seed_industry_cache(root: Path, *, gap: bool = False, incomplete_last: bool = True) -> Path:
    compact = root / "compact"
    months: list[tuple[int, int]] = []
    year, month = 2023, 1
    for _ in range(30):
        months.append((year, month))
        month += 1
        if month == 13:
            month = 1
            year += 1
    if gap:
        months = [item for item in months if item != (2024, 3)]
    for idx, ticker in enumerate(SECTOR_ETF_TICKERS):
        rows = []
        close = 50.0 + idx
        for year, month in months:
            close *= 1.01 + (idx * 0.0005)
            rows.append(_month_end_rows(year, month, close))
        if incomplete_last:
            rows.append(
                {
                    "date": "2025-07-15",
                    "open": close,
                    "high": close,
                    "low": close,
                    "close": close * 1.001,
                    "volume": 1000,
                    "adjusted_close": close * 1.001,
                }
            )
        _write_bars(compact / "eod_extra" / f"{ticker}.parquet", rows)
    spy_rows = [_month_end_rows(year, month, 100.0 + i) for i, (year, month) in enumerate(months)]
    _write_bars(compact / "eod_extra" / "SPY.parquet", spy_rows)
    return compact


def test_intended_defaults_missing_from_allowlist_use_labeled_alternative(tmp_path: Path) -> None:
    compact = _seed_driver_cache(tmp_path)
    payload = build_driver_study_payload(
        frequency="daily",
        as_of="2025-02-28",
        data_scope={"compact_dir": str(compact)},
        use_cache=False,
    )
    assert payload["cohort"]["intended"] == list(INTENDED_DEFAULT_TICKERS)
    missing = [ticker for ticker in INTENDED_DEFAULT_TICKERS if ticker not in ALLOWLIST]
    assert missing == ["COP", "EOG", "VLO", "DAL"]
    assert payload["cohort"]["kind"] == "allowlisted_measured_alternative"
    assert payload["cohort"]["selected"] == list(ALTERNATIVE_MEASURED_COHORT)
    assert payload["cohort"]["point_in_time"] is False
    assert payload["cohort"]["oil_spot"] is False
    assert "not PIT" in payload["cohort"]["label"]
    assert {gap["ticker"] for gap in payload["cohort"]["allowlist_gaps"]} == set(missing)
    assert payload["driver"]["id"] == "XLE"
    assert payload["driver"]["uso_present"] is False
    assert "not WTI spot" in payload["driver"]["label"]
    assert "oil sensitivity" not in json.dumps(payload).lower()
    assert payload["period"]["common_period_fabricated"] is False
    assert payload["period"]["sample_scope"] == "per_stock"
    measured = [row for row in payload["exposures"] if row.get("coefficient") is not None]
    assert {row["ticker"] for row in measured} == {"CVX", "XOM", "CAT", "GE", "WMT"}
    assert payload["compute"]["rolling_exported"] == "full"
    assert payload["compute"]["cohort_cap"] == 5
    for row in measured:
        assert row["name"]
        assert row["role"]
        assert row["unit"] == "pct"
        assert row["partial_r2"] is not None
        assert row["holdout"]["improvement_unit"] == "fraction"
        assert row["holdout"]["rmse_unit"] == "pp"
        assert "rmse_lagged_driver" in row["holdout"]
        assert "rmse_baseline" in row["holdout"]
        assert row["sample_start"]
        assert row["sample_end"]
        assert row["n"]
        assert row["rolling_complete"] is True
        assert row["rolling_n"] == len(row["rolling"])
        if row["n"] and row["n"] >= 60:
            assert row["rolling_n"] == row["n"] - 60 + 1
        if row["rolling"]:
            point = row["rolling"][0]
            assert point["end"]
            assert "ci95_low" in point
            assert "coefficient" in point
            assert row["rolling"][-1]["end"] == row["sample_end"]
    assert payload["network"] is False
    assert payload["portfolio_read"] is False
    assert payload["promotion"] is False


def test_as_of_suffix_is_invalid(tmp_path: Path) -> None:
    compact = _seed_driver_cache(tmp_path)
    payload = build_driver_study_payload(
        frequency="daily",
        as_of="2025-02-28 extra",
        data_scope={"compact_dir": str(compact)},
        use_cache=False,
    )
    assert payload["status"] == "invalid"
    industry = build_industry_study_payload(
        dataset="local_sector_etf_proxy",
        as_of="2025-02-28 extra",
        data_scope={"compact_dir": str(compact)},
        use_cache=False,
    )
    assert industry["status"] == "invalid"


def test_complete_friday_month_is_kept_when_calendar_end_is_weekend(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    months: list[tuple[int, int]] = []
    year, month = 2019, 1
    for _ in range(14):
        months.append((year, month))
        month += 1
        if month == 13:
            month = 1
            year += 1
    for idx, ticker in enumerate(("SPY",) + SECTOR_ETF_TICKERS):
        rows = []
        close = 40.0 + idx
        for year, month in months:
            close *= 1.002 + 0.001 * idx
            if month == 12:
                stamp = date(year + 1, 1, 1) - timedelta(days=1)
            else:
                stamp = date(year, month + 1, 1) - timedelta(days=1)
            while stamp.weekday() >= 5:
                stamp -= timedelta(days=1)
            rows.append({"date": stamp.isoformat(), "close": close, "adjusted_close": close})
        _write_bars(compact / "eod_extra" / f"{ticker}.parquet", rows)
    payload = build_industry_study_payload(
        dataset="local_sector_etf_proxy",
        signal="momentum",
        lookback=3,
        skip=0,
        trading_cost_bps=0.0,
        annual_borrow_bps=0.0,
        as_of="2020-02-28",
        data_scope={"compact_dir": str(compact)},
        use_cache=False,
    )
    assert "2020-02" in (payload.get("mapping") or {}).get("months", [])
    assert payload.get("ok") is True


def test_invalid_frequency_and_weekly_path(tmp_path: Path) -> None:
    compact = _seed_driver_cache(tmp_path)
    bad = build_driver_study_payload(
        frequency="hourly",
        as_of="2025-02-28",
        data_scope={"compact_dir": str(compact)},
        use_cache=False,
    )
    assert bad["status"] == "invalid"
    weekly = build_driver_study_payload(
        frequency="weekly",
        as_of="2025-02-28",
        data_scope={"compact_dir": str(compact)},
        use_cache=False,
    )
    assert weekly["frequency"] == "weekly"
    assert weekly["driver"]["id"] == "XLE"


def test_monthly_mapping_skips_null_excludes_incomplete_and_rejects_gaps() -> None:
    series = {
        "XLE": {
            "points": [
                {"month": "2024-01", "month_end": "2024-01-31", "close": 10.0, "return": None},
                {"month": "2024-02", "month_end": "2024-02-29", "close": 11.0, "return": 0.1},
                {
                    "month": "2024-03",
                    "month_end": "2024-03-31",
                    "close": 12.0,
                    "return": 0.09,
                    "incomplete_trailing_month": True,
                },
            ]
        }
    }
    rows, meta = panel_rows_from_monthly_points(series)
    assert meta["skipped_first_null"] == 1
    assert meta["excluded_incomplete"] == 1
    assert len(rows) == 1
    assert rows[0].month_end.isoformat() == "2024-02-29"
    gapped = {
        "XLE": {
            "points": [
                {"month": "2024-01", "month_end": "2024-01-31", "close": 10.0, "return": None},
                {"month": "2024-03", "month_end": "2024-03-31", "close": 12.0, "return": 0.2},
            ]
        }
    }
    rows, meta = panel_rows_from_monthly_points(gapped)
    assert rows == []
    assert meta["bridged_gaps"][0]["reason"] == "nonconsecutive_months"


def test_industry_rejects_csv_and_maps_actual_equity(tmp_path: Path) -> None:
    compact = _seed_industry_cache(tmp_path)
    denied = build_industry_study_payload(
        dataset="csv",
        data_scope={"compact_dir": str(compact)},
        as_of="2025-07-20",
        use_cache=False,
    )
    assert denied["status"] == "invalid"
    assert denied["reason"] == "dataset_not_allowed"
    payload = build_industry_study_payload(
        dataset="local_sector_etf_proxy",
        signal="momentum",
        lookback=6,
        skip=1,
        trading_cost_bps=10,
        annual_borrow_bps=50,
        as_of="2025-07-20",
        data_scope={"compact_dir": str(compact)},
        use_cache=False,
    )
    assert payload["ok"] is True
    assert payload["profitability_claim"] is False
    assert payload["promotion"] is False
    assert payload["source"]["etf_proxy"] is True
    assert payload["result"]["metrics"]["ending_equity_net"] == payload["summary"]["ending_equity_net"]
    assert payload["result"]["series"]
    assert payload["result"]["series"][0]["date"]
    assert payload["mapping"]["excluded_incomplete"] >= 1
    months = payload["mapping"]["months"]
    assert "2025-07" not in months


def test_industry_gap_fail_closed(tmp_path: Path) -> None:
    compact = _seed_industry_cache(tmp_path, gap=True, incomplete_last=False)
    payload = build_industry_study_payload(
        dataset="local_sector_etf_proxy",
        lookback=6,
        skip=1,
        as_of="2025-06-30",
        data_scope={"compact_dir": str(compact)},
        use_cache=False,
    )
    assert payload["ok"] is False
    assert payload["reason"] == "nonconsecutive_months"


def test_direct_operator_and_tenant_routes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    compact = _seed_driver_cache(tmp_path)
    from webapp.routes import research_desk as operator
    from webapp.routes import tenant_research_desk as tenant

    monkeypatch.setattr(
        "core.driver_study_service.operator_compact_dir",
        lambda skill_dir=None: compact,
    )
    bad = operator.research_driver_studies(frequency="hourly")
    assert bad.ok is False
    ok = operator.research_driver_studies(frequency="daily", as_of="2025-02-28")
    assert ok.ok is True
    assert ok.data["driver"]["id"] == "XLE"
    denied = operator.research_industry_study(dataset="../secret.csv")
    assert denied.ok is False

    user = SimpleNamespace(id="tenant-a", email="tenant-a@example.test", auth_provider="supabase")
    tenant_driver = tenant.tenant_research_driver_studies(user=cast(Any, user))
    tenant_industry = tenant.tenant_research_industry_study(user=cast(Any, user))
    assert tenant_driver.ok is True
    assert tenant_driver.data["status"] == "unavailable"
    assert tenant_driver.data["authorized"] is False
    assert tenant_driver.data["exposures"] == []
    assert tenant_driver.data["private_artifacts"] == []
    blob = json.dumps(tenant_driver.data) + json.dumps(tenant_industry.data)
    assert "eodhd" not in blob
    assert "CVX" not in blob
    assert str(compact) not in blob
    assert tenant_industry.data["status"] == "unavailable"


def test_unavailable_helpers_and_owned_sources_stay_offline() -> None:
    driver = tenant_driver_studies_unavailable()
    industry = tenant_industry_study_unavailable()
    assert driver["private_artifacts"] == []
    assert industry["authorized"] is False
    service = SERVICE.read_text(encoding="utf-8")
    operator = OPERATOR.read_text(encoding="utf-8")
    tenant = TENANT.read_text(encoding="utf-8")
    for blob in (service, operator, tenant):
        assert "load_dotenv" not in blob
    assert "DualSchwabAuth" not in service
    assert "requests." not in service
    assert "/api/research-desk/driver-studies" in operator
    assert "/api/research-desk/industry-study" in operator
    assert "tenant_driver_studies_unavailable" in tenant
    assert "build_driver_study_payload" not in tenant
    assert "load_driver_study_daily_bars" not in tenant


def _plant_later_bars(compact: Path, after: str) -> None:
    day = date.fromisoformat(after)
    later = pd.DataFrame(
        [
            {
                "date": (day + timedelta(days=offset)).isoformat(),
                "close": 9999.0 * offset,
                "adjusted_close": 9999.0 * offset,
            }
            for offset in range(1, 40)
        ]
    )
    for path in compact.rglob("*.parquet"):
        frame = pd.read_parquet(path)
        frame = frame[frame["date"] <= after]
        pd.concat([frame, later], ignore_index=True).to_parquet(path, index=False)


def test_bars_after_as_of_do_not_change_driver_or_industry_results(tmp_path: Path) -> None:
    clean = _seed_driver_cache(tmp_path / "clean")
    planted = _seed_driver_cache(tmp_path / "planted")
    _plant_later_bars(planted, "2024-12-31")

    def _driver(compact: Path) -> Any:
        return build_driver_study_payload(
            frequency="daily", as_of="2024-12-31", data_scope={"compact_dir": str(compact)}, use_cache=False
        )["exposures"]

    exposures = _driver(planted)
    assert any(row.get("coefficient") is not None for row in exposures)
    assert exposures == _driver(clean)

    clean_industry = _seed_industry_cache(tmp_path / "clean_industry")
    planted_industry = _seed_industry_cache(tmp_path / "planted_industry")
    _plant_later_bars(planted_industry, "2025-05-31")

    def _industry(compact: Path) -> Any:
        payload = build_industry_study_payload(
            dataset="local_sector_etf_proxy",
            lookback=6,
            skip=1,
            as_of="2025-05-31",
            data_scope={"compact_dir": str(compact)},
            use_cache=False,
        )
        assert payload["ok"] is True
        return payload["result"]["series"], payload["result"]["metrics"], payload["mapping"]["months"]

    assert _industry(planted_industry) == _industry(clean_industry)
