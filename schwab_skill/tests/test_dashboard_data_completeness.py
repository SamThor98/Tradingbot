"""Regression tests for dashboard data-pipeline completeness fixes."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from core.capital_flow_scanner import enrich_rows_with_market_context, score_bars
from core.data_stream_health import _existing_row
from webapp.backtest_hub import (
    _HUB_SUMMARY_KEEP,
    compact_result_summary_for_hub,
    result_metrics_summary,
)
from webapp.platform_data_health_service import MAX_JSON_BYTES, _read_json


def test_platform_data_health_allows_large_sec_and_earnings_json(tmp_path: Path) -> None:
    assert MAX_JSON_BYTES >= 32_000_000
    big = tmp_path / "large.json"
    # > 8 MB valid JSON should not be flagged damaged
    payload = {"items": ["x" * 1000] * 9000}
    big.write_text(json.dumps(payload), encoding="utf-8")
    assert big.stat().st_size > 8_000_000
    res = _read_json(big)
    assert res["damaged"] is False
    assert res["missing"] is False
    assert isinstance(res["payload"], dict)


def test_data_stream_health_falls_back_as_of_to_last_refresh_date() -> None:
    now = dt.datetime(2027, 1, 1, 14, 0, tzinfo=dt.timezone(dt.timedelta(hours=-6)))
    row = _existing_row(
        "earnings",
        {"last_refresh": "2026-12-31T18:53:22-06:00", "row_count": 10, "as_of": None},
        now=now,
        expected="Weekdays 18:10 America/Chicago",
        next_run=None,
    )
    assert row["as_of"] == "2026-12-31"
    assert row["freshness"] == "fresh"


def test_capital_flow_score_bars_includes_price_change_and_stage2() -> None:
    start = dt.date(2025, 1, 1)
    bars = []
    for i in range(260):
        close = 10.0 + i * 0.1
        bars.append(
            {
                "date": start + dt.timedelta(days=i),
                "open": close - 0.05,
                "high": close + 0.1,
                "low": close - 0.1,
                "close": close,
                "volume": 500_000 + (i % 5) * 10_000,
            }
        )
    scored = score_bars("TEST", bars)
    assert scored is not None
    assert scored["last_close"] == round(bars[-1]["close"], 4)
    assert scored["change_pct"] is not None and scored["change_pct"] > 0
    assert scored["ret_20d_pct"] is not None and scored["ret_20d_pct"] > 0
    assert scored["stage2"] is True


def test_enrich_rows_with_market_context_preserves_existing_values() -> None:
    rows = [{"ticker": "ZZZZZ", "last_close": 12.34, "change_pct": 1.5, "sector": "Software"}]
    out = enrich_rows_with_market_context(rows)
    assert out[0]["last_close"] == 12.34
    assert out[0]["change_pct"] == 1.5
    assert out[0]["sector"] == "Software"


def test_backtest_hub_computes_and_keeps_sharpe_and_alpha_vs_spy() -> None:
    assert "sharpe_ratio" in _HUB_SUMMARY_KEEP
    assert "alpha_vs_spy_pct" in _HUB_SUMMARY_KEEP
    curve = [
        {"date": f"2025-01-{day:02d}T00:00:00", "equity": 100000.0 * (1.0 + 0.005 * idx + (0.001 if idx % 2 else -0.0005))}
        for idx, day in enumerate(range(2, 18))
    ]
    result = {
        "start_date": "2025-01-02",
        "end_date": "2025-01-17",
        "total_trades": 12,
        "win_rate_net": 58.3,
        "total_return_net_pct": 8.2,
        "cagr_net_pct": 12.4,
        "max_drawdown_net_pct": -3.1,
        "profit_factor_net": 1.55,
        "equity_curve": curve,
    }
    summary = result_metrics_summary(result)
    assert summary is not None
    assert isinstance(summary["sharpe_ratio"], float)
    assert summary["sharpe_ratio"] > 0
    compact = compact_result_summary_for_hub(summary)
    assert compact is not None
    assert compact["sharpe_ratio"] == summary["sharpe_ratio"]
