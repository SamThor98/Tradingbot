"""Completed-bar scan-quality labels. No live scan and no orders."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from core.scan_quality import (
    build_scan_quality_artifact,
    label_signal_on_completed_bars,
    mark_cohorts_to_close,
    write_scan_quality_artifact,
)


def _bars(n: int = 260, start: str = "2025-01-02") -> pd.DataFrame:
    idx = pd.bdate_range(start, periods=n)
    close = [50.0 + i * 0.15 for i in range(n)]
    high = [c * 1.01 for c in close]
    low = [c * 0.99 for c in close]
    return pd.DataFrame(
        {"open": close, "high": high, "low": low, "close": close, "volume": [1_000_000.0] * n},
        index=idx,
    )


def test_label_marks_provisional_when_completed_bar_fails(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("stage_analysis.is_stage_2", lambda *a, **k: False)
    monkeypatch.setattr(
        "core.horizon_strategies.evaluate_weekly_swing",
        lambda *a, **k: {"triggered": False, "meta": {"reason": "completed-week weekly_swing failed"}},
    )
    row = {"ticker": "AAA", "strategy_ids": ["trend_breakout", "weekly_swing"], "signal_score": 61}
    labeled = label_signal_on_completed_bars(
        row,
        _bars(),
        skill_dir=tmp_path,
        now=datetime(2026, 1, 9, 21, 0, tzinfo=timezone.utc),
    )
    assert labeled["label"] == "provisional"
    assert labeled["tb_confirmed"] is False
    assert labeled["ws_confirmed"] is False


def test_blocked_scan_withholds_confirmed_list(tmp_path: Path) -> None:
    artifact = build_scan_quality_artifact(
        skill_dir=tmp_path,
        scan_payload={
            "job_id": "abc",
            "signals_found": 0,
            "signals": [],
            "diagnostics": {
                "scan_blocked": 1,
                "scan_blocked_reason": "bear_regime_spy_below_200sma",
                "data_quality": "ok",
                "scan_timeframe": "weekly",
            },
        },
        data_quality={"data_quality": "ok", "reasons": []},
        history_fn=lambda ticker: _bars(),
        now=datetime(2026, 12, 18, 14, 0, tzinfo=timezone.utc),
    )
    assert artifact["scan_blocked"] is True
    assert artifact["confirmed"] == []
    assert artifact["executable"] is False
    path = write_scan_quality_artifact(tmp_path, artifact)
    assert path.is_file()


def test_degraded_quality_is_surfaced_verbatim(tmp_path: Path) -> None:
    artifact = build_scan_quality_artifact(
        skill_dir=tmp_path,
        scan_payload={
            "job_id": "abc",
            "signals_found": 1,
            "signals": [{"ticker": "AAA", "strategy_ids": ["weekly_swing"]}],
            "diagnostics": {"data_quality": "degraded", "data_quality_reasons": ["sec_cache_stale_age_h_30"]},
        },
        data_quality={"data_quality": "degraded", "reasons": ["sec_cache_stale_age_h_30"]},
        history_fn=lambda ticker: _bars(),
    )
    assert artifact["data_quality"] == "degraded"
    assert artifact["data_quality_reasons"] == ["sec_cache_stale_age_h_30"]
    assert artifact["confirmed"] == []
    assert artifact["executable"] is False


def test_cohort_mark_uses_entry_and_spy_closes() -> None:
    idx = pd.bdate_range("2026-12-01", periods=5)
    name = pd.DataFrame(
        {
            "open": [10, 10, 11, 11, 12],
            "high": [10, 10, 11, 11, 12],
            "low": [10, 10, 11, 11, 12],
            "close": [10, 10, 11, 11, 12],
            "volume": [1, 1, 1, 1, 1],
        },
        index=idx,
    )
    spy = pd.DataFrame(
        {
            "open": [100, 100, 101, 101, 102],
            "high": [100, 100, 101, 101, 102],
            "low": [100, 100, 101, 101, 102],
            "close": [100, 100, 101, 101, 102],
            "volume": [1, 1, 1, 1, 1],
        },
        index=idx,
    )
    payload = mark_cohorts_to_close(
        [{"day": "2026-12-01", "tickers": ["AAA"]}],
        history_fn=lambda ticker: name,
        spy_history=spy,
        now=datetime(2026, 12, 8, 21, 0, tzinfo=timezone.utc),
    )
    row = payload["cohorts"][0]["names"][0]
    assert row["ticker"] == "AAA"
    assert row["entry_close"] == 10
    assert row["last_close"] == 12
