"""Locked-rule parity and ablation accounting for the paper books.

These tests do not download prices and do not read the live book files.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from core.conviction_paper import (
    ARCHETYPE_BREAKOUT,
    ARCHETYPE_PULLBACK,
    ARCHETYPE_RUNNING,
    ARCHETYPE_TURN,
    chart_metrics,
    classify_metrics,
)
from core.swing_paper import evaluate_symbol, find_base
from research.paper_book_ablation import (
    ABSENT_GATES,
    THIN_TRADES,
    _base_panel,
    _conviction_codes,
    _empty_study,
    block_bootstrap_mean_diff,
    block_length,
    conviction_label,
    max_drawdown_from_zero,
    render_report,
    simulate_conviction,
    simulate_swing,
    symbol_feature_frame,
    top_moving_gates,
)


def _metrics(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "insufficient_history": False,
        "bars": 300,
        "close": 100.0,
        "above_sma50": True,
        "above_sma200": True,
        "off_high": -0.01,
        "off_close_high": -0.02,
        "r21": 0.10,
        "r63": 0.20,
        "r126": 0.90,
        "run_into_high": 0.40,
        "avg_dollar_volume": 20_000_000.0,
    }
    base.update(overrides)
    return base


def test_absent_gates_are_named_and_not_in_either_book() -> None:
    assert ABSENT_GATES == ("fundamentals", "earnings_distance", "regime_gate", "spy_relative_price")


def test_conviction_label_matches_classify_metrics() -> None:
    samples = [
        (_metrics(), ARCHETYPE_BREAKOUT, True, None),
        (_metrics(off_high=-0.02, r21=0.40, r126=0.70), ARCHETYPE_RUNNING, False, None),
        (
            _metrics(off_high=-0.22, off_close_high=-0.20, above_sma50=False, r21=-0.10, r126=0.40),
            ARCHETYPE_PULLBACK,
            True,
            None,
        ),
        (
            _metrics(off_high=-0.50, off_close_high=-0.45, r21=0.25, r63=-0.10, r126=0.05),
            ARCHETYPE_TURN,
            True,
            None,
        ),
        (
            _metrics(off_close_high=-0.40, r21=-0.30, above_sma50=False, run_into_high=1.20),
            None,
            False,
            "parabolic_breakdown",
        ),
        (_metrics(close=2.5), None, False, "below_price_floor"),
        (_metrics(avg_dollar_volume=1_000_000.0), None, False, "illiquid"),
        (_metrics(bars=100, insufficient_history=True), None, False, "insufficient_history"),
        (_metrics(off_high=-0.50, off_close_high=-0.08, r21=0.01, r126=0.10, r63=0.01), None, False, "no_archetype"),
    ]
    for metrics, expect_arch, expect_paper, expect_reason in samples:
        live = classify_metrics("AAA", metrics)
        archetype, paper, reason = conviction_label(metrics)
        assert archetype == live["archetype"] == expect_arch
        assert paper == bool(live["paper_entry"]) == expect_paper
        assert reason == live["reject_reason"] == expect_reason


def test_chart_metrics_breakout_agrees_and_feature_frame_matches() -> None:
    close = np.full(400, 40.0)
    close[-127:] = np.linspace(50.0, 100.0, 127)
    close[-22:] = np.linspace(90.0, 100.0, 22)
    high = close.copy()
    low = close * 0.99
    volume = np.full(400, 1_000_000.0)
    index = pd.bdate_range("2019-01-02", periods=400)
    frame = pd.DataFrame({"open": close, "high": high, "low": low, "close": close, "volume": volume}, index=index)
    asof = index[-1]
    metrics = chart_metrics(frame, asof)
    assert metrics is not None
    live = classify_metrics("AAA", metrics)
    archetype, paper, reason = conviction_label(metrics)
    assert live["archetype"] == ARCHETYPE_BREAKOUT
    assert archetype == ARCHETYPE_BREAKOUT
    assert paper is True and reason is None
    feat = symbol_feature_frame(frame)
    assert feat is not None
    row = feat.iloc[-1]
    assert abs(float(row["close"]) - float(metrics["close"])) < 1e-8
    assert abs(float(row["adv_incl"]) - float(metrics["avg_dollar_volume"])) < 1e-6
    assert abs(float(row["off_high"]) - float(metrics["off_high"])) < 1e-8
    assert abs(float(row["off_close"]) - float(metrics["off_close_high"])) < 1e-8
    assert abs(float(row["r21"]) - float(metrics["r21"])) < 1e-8
    assert abs(float(row["r126"]) - float(metrics["r126"])) < 1e-8
    assert abs(float(row["run_into_high"]) - float(metrics["run_into_high"])) < 1e-8
    assert bool(row["close"] > row["sma50"]) is bool(metrics["above_sma50"])


def test_vectorized_codes_match_the_scalar_label() -> None:
    calendar = pd.bdate_range("2024-06-03", periods=2)
    study = _empty_study(["AAA"], calendar.to_numpy(dtype="datetime64[D]"), ["XLK"], np.array([], dtype=np.int64))
    study.traded[0, 0] = True
    study.bars[0, 0] = 300
    study.close[0, 0] = 100.0
    study.adv_incl[0, 0] = 20_000_000.0
    study.off_high[0, 0] = -0.22
    study.off_close[0, 0] = -0.20
    study.r21[0, 0] = -0.10
    study.r63[0, 0] = 0.10
    study.r126[0, 0] = 0.40
    study.run_into_high[0, 0] = 0.2
    study.above50[0, 0] = False
    study.above200[0, 0] = True
    code = int(_conviction_codes(study, 0, set(), 252)[0])
    archetype, paper, reason = conviction_label(
        {
            "bars": 300,
            "close": 100.0,
            "adv_incl": 20_000_000.0,
            "off_high": -0.22,
            "off_close": -0.20,
            "r21": -0.10,
            "r63": 0.10,
            "r126": 0.40,
            "run_into_high": 0.2,
            "above50": False,
            "above200": True,
        }
    )
    assert archetype == ARCHETYPE_PULLBACK
    assert paper is True and reason is None
    assert code == 3


def test_running_charts_consume_cap_slots_without_a_story() -> None:
    calendar = pd.bdate_range("2024-06-03", periods=1)
    symbols = [f"B{i}" for i in range(5)] + [f"R{i}" for i in range(5)]
    study = _empty_study(symbols, calendar.to_numpy(dtype="datetime64[D]"), ["XLK"], np.array([], dtype=np.int64))
    study.traded[:, 0] = True
    study.bars[:, 0] = 300
    study.close[:, 0] = 100.0
    study.adv_incl[:, 0] = 20_000_000.0
    study.off_high[:, 0] = -0.01
    study.off_close[:, 0] = -0.01
    study.r126[:, 0] = 0.90
    study.run_into_high[:, 0] = 0.2
    study.r63[:, 0] = 0.2
    study.above50[:, 0] = True
    study.above200[:, 0] = True
    study.r21[:5, 0] = 0.10
    study.r21[5:, 0] = 0.40
    study.r126[5:, 0] = 0.70
    full = simulate_conviction(study)
    dropped = simulate_conviction(study, frozenset({"setup_running"}), variant="no_setup_running")
    assert full.n_entries == 3
    assert dropped.n_entries == 5
    assert full.n_open == 3


def test_max_pain_exit_uses_the_archetype_cut() -> None:
    calendar = pd.bdate_range("2024-06-03", periods=3)
    study = _empty_study(["AAA"], calendar.to_numpy(dtype="datetime64[D]"), ["XLK"], np.array([], dtype=np.int64))
    study.traded[0, :] = True
    study.bars[0, :] = 300
    study.close[0, :] = 100.0
    study.close[0, 1:] = 80.0
    study.adv_incl[0, 0] = 20_000_000.0
    study.off_high[0, 0] = -0.01
    study.off_close[0, 0] = -0.01
    study.r21[0, 0] = 0.10
    study.r63[0, 0] = 0.20
    study.r126[0, 0] = 0.90
    study.run_into_high[0, 0] = 0.2
    study.above50[0, 0] = True
    study.above200[0, 0] = True
    stats = simulate_conviction(study)
    assert stats.n_entries == 1
    assert stats.r.size == 1
    assert abs(float(stats.r[0]) - ((80.0 - 100.0) / 12.0)) < 1e-9
    assert stats.exit_kinds["max_pain"] == 1
    assert float(stats.hold[0]) == 1.0


def test_base_panel_matches_find_base_without_the_range_cap() -> None:
    rng = np.random.default_rng(4)
    n = 80
    close: np.ndarray = 50 + np.cumsum(rng.normal(0, 0.4, n))
    high = close + rng.uniform(0.1, 0.8, n)
    low = close - rng.uniform(0.1, 0.8, n)
    low = np.maximum(low, 1.0)
    panel_lo, panel_hi, panel_span, panel_len = _base_panel(high, low, 15, 40)
    frame = pd.DataFrame({"open": close, "high": high, "low": low, "close": close, "volume": np.full(n, 1e6)})
    for end in (20, 40, 79):
        window = frame.iloc[: end + 1]
        live = find_base(window, min_days=15, max_days=40, max_range=1e6)
        if live is None:
            assert not np.isfinite(panel_span[end])
            continue
        assert abs(float(panel_span[end]) - float(live["range"])) < 1e-8
        assert int(panel_len[end]) == int(live["days"])
        assert abs(float(panel_lo[end]) - float(live["low"])) < 1e-8
        assert abs(float(panel_hi[end]) - float(live["high"])) < 1e-8


def _swing_frame() -> tuple[pd.DataFrame, pd.Timestamp]:
    index = pd.bdate_range("2018-01-01", periods=420)
    fridays = index[index.weekday == 4]
    signal = fridays[-1]
    index = index[index <= signal]
    n = len(index)
    close = np.linspace(80.0, 100.0, n)
    high = close.copy()
    low = close * 0.995
    volume = np.full(n, 1_000_000.0)
    volume[-1] = 2_000_000.0
    frame = pd.DataFrame(
        {"open": close, "high": high, "low": low, "close": close, "volume": volume},
        index=index,
    )
    return frame, pd.Timestamp(signal)


def test_swing_replay_opens_the_same_friday_the_live_rule_qualifies() -> None:
    frame, signal = _swing_frame()
    live = evaluate_symbol(
        "AAA",
        frame,
        signal,
        sector_etf="XLK",
        sector_rank=1,
        sector_count=11,
        sector_scored=True,
        in_top_sector=True,
    )
    assert live["qualified"] is True, live["reject_reason"]
    from research.paper_book_ablation import assemble_study

    etf = frame.copy()
    study = assemble_study(
        {"AAA": frame, "XLK": etf, "SPY": frame},
        calendar=frame.index,
        sector_of={"AAA": "XLK"},
        etfs=["XLK"],
        stock_symbols=["AAA"],
    )
    stats = simulate_swing(study)
    assert stats.n_entries == 1
    quiet = simulate_swing(study, frozenset({"volume_multiple"}), variant="no_volume")
    # Earlier Fridays fail the 1.5x volume gate, so removing it adds entries.
    assert quiet.n_entries > stats.n_entries
    cheap = frame.copy()
    cheap["close"] = 2.0
    cheap["high"] = 2.0
    cheap["low"] = 1.9
    cheap["open"] = 2.0
    blocked = evaluate_symbol(
        "AAA",
        cheap,
        cheap.index[-1],
        sector_etf="XLK",
        sector_rank=1,
        sector_count=1,
        sector_scored=True,
        in_top_sector=True,
    )
    assert blocked["reject_reason"] == "below_min_price"


def test_drawdown_starts_the_peak_at_zero() -> None:
    equity = np.array([5.0, -2.0, 4.0])
    assert max_drawdown_from_zero(equity) == 7.0


def test_bootstrap_interval_covers_zero_for_the_same_sample_and_not_a_shift() -> None:
    rng = np.random.default_rng(1)
    base = rng.normal(0.0, 1.0, 80)
    same = block_bootstrap_mean_diff(base, base, n_boot=400, seed=3)
    assert same["low"] < 0.0 < same["high"]
    shifted = block_bootstrap_mean_diff(base + 2.0, base, n_boot=400, seed=3)
    assert shifted["low"] > 0.0
    assert block_length(100) == 10


def test_top_gates_ignore_thin_samples() -> None:
    rows = [
        {"variant": "full", "disabled": [], "compare_to": "full", "n_closed": 40, "delta_mean_r": None},
        {
            "variant": "no_liquidity",
            "disabled": ["liquidity"],
            "compare_to": "full",
            "n_closed": 40,
            "delta_mean_r": -0.4,
        },
        {
            "variant": "no_price_floor",
            "disabled": ["price_floor"],
            "compare_to": "full",
            "n_closed": 12,
            "delta_mean_r": 1.0,
        },
        {
            "variant": "no_near_high",
            "disabled": ["near_high"],
            "compare_to": "full",
            "n_closed": 40,
            "delta_mean_r": 0.1,
        },
    ]
    assert top_moving_gates(rows, k=2) == ["liquidity", "near_high"]
    assert THIN_TRADES == 30


def test_report_names_the_variant_and_the_thin_flag() -> None:
    text = render_report(
        {
            "meta": {
                "calendar_start": "1993-01-29",
                "calendar_end": "2026-12-08",
                "sessions": 10,
                "fridays": 2,
                "symbols": 3,
                "with_bars": 3,
                "with_sector": 3,
                "price_source": "fixture",
                "membership": "absent",
            },
            "n_boot": 10,
            "seed": 1,
            "conviction": [
                {
                    "variant": "full",
                    "n_closed": 4,
                    "thin": True,
                    "win_rate": 0.5,
                    "expectancy_r": 0.1,
                    "mean_return": 0.02,
                    "median_hold_days": 12,
                    "max_dd_dollars": 30,
                    "max_dd_r": 1.5,
                    "delta_mean_r": None,
                    "delta_ci_low": None,
                    "delta_ci_high": None,
                    "reading": "baseline",
                }
            ],
            "swing": [],
            "focus": {"conviction": [], "swing": []},
            "followups": {"conviction": [], "swing": []},
            "bias": ["Current members only."],
            "ledger_note": "No promotion.",
        }
    )
    assert "full" in text
    assert "Current members only." in text
    assert "fundamentals" in text
