"""Property-based checks of profit factor, drawdown, serialization and weights."""

from __future__ import annotations

import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pandas as pd
import pytest

# A blocked DLL raises ImportError, which importorskip re-raises by default since pytest 9.1.
pytest.importorskip("hypothesis", exc_type=ImportError)

from hypothesis import example, given
from hypothesis import strategies as st

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

import backtest  # noqa: E402
from core import portfolio_analytics as pa  # noqa: E402
from core import portfolio_analytics_service as svc  # noqa: E402
from core import portfolio_risk_advanced as adv  # noqa: E402
from core import tab_agent_objective  # noqa: E402
from core.backtest_study import screen_utility  # noqa: E402
from core.backtest_trade_tape import compact_trade_row  # noqa: E402
from core.contracts.portfolio import ClosedTradeMetrics, PortfolioRiskState, Position  # noqa: E402
from core.paper_book_ledger import max_drawdown as ledger_drawdown  # noqa: E402
from core.portfolio_allocator import scale_sleeve_bundle  # noqa: E402
from core.portfolio_equity_snapshot import _positions_payload  # noqa: E402
from core.providers.portfolio_provider import PortfolioProvider  # noqa: E402
from core.scoring_analog import _safe_pf  # noqa: E402
from core.scoring_metrics import _bucket_profit_factor, _return_bucket, portfolio_curve_by_date  # noqa: E402
from core.setup_rule_search import _max_drawdown as setup_drawdown  # noqa: E402
from core.sleeve_weights import vol_target_weights  # noqa: E402
from core.trading_os import metrics as os_metrics  # noqa: E402
from core.trading_os.live_gate import _stats as live_stats  # noqa: E402
from tests.test_next_open_clock import _ohlc  # noqa: E402
from tests.test_omega2_properties import START_EQUITY, _limits, _replay, _simulate, cents, money, prop  # noqa: E402
from tests.test_omega2_temporal import replay  # noqa: E402,F401
from webapp import backtest_hub, backtest_leaderboard, backtest_outcomes  # noqa: E402
from webapp._shared import build_portfolio_risk_analytics, build_portfolio_summary  # noqa: E402
from webapp.db import _json_serializer  # noqa: E402

_MISSING = st.sampled_from((None, float("nan"), "", "n/a"))
_LOSS = money(-0.5, -0.001)
_RET = money(-0.5, 0.5)


@pytest.fixture(autouse=True)
def _no_bootstrap(monkeypatch):
    monkeypatch.setattr(os_metrics, "bootstrap_p95_drawdown_pct", lambda *a, **k: None)


def _packets(returns: list[float]) -> list[dict[str, Any]]:
    return [
        {"ticker": f"P{i}", "created_at": "2024-01-02", "outcome": {"realized_return_pct": r * 100.0}}
        for i, r in enumerate(returns)
    ]


def _pf(returns: list[float]) -> float:
    wins = sum(r for r in returns if r > 0)
    losses = -sum(r for r in returns if r < 0)
    return wins / losses


def _drawdown(path: list[float]) -> float:
    """Worst fractional decline from the running peak, as a non-positive number."""
    peak, worst = path[0], 0.0
    for value in path:
        peak = max(peak, value)
        worst = min(worst, value / peak - 1.0)
    return worst


def _compound(returns: list[float]) -> list[float]:
    path = [1.0]
    for r in returns:
        path.append(path[-1] * (1.0 + r))
    return path


# ---------------------------------------------------------------------------
# Profit factor
# ---------------------------------------------------------------------------


@prop(30)
@given(missing=st.lists(_MISSING, max_size=6))
def test_empty_books_have_no_profit_factor(missing) -> None:
    rows = [{"ticker": "AAA", "net_return": m, "r_multiple": m} for m in missing]
    assert pa.trade_performance_pack(rows)["profit_factor"] is None
    assert os_metrics.metrics_from_trades(rows)["profit_factor"] is None
    assert live_stats(rows)["profit_factor"] is None
    assert _bucket_profit_factor(pd.Series(missing, dtype=object)) is None
    assert _safe_pf(missing) is None
    assert _simulate([])["profit_factor_dollar"] is None
    summary = backtest_hub.result_metrics_summary({"total_trades": 0, "profit_factor_net": 0.0})
    assert summary["profit_factor_net"] is None
    assert backtest_leaderboard._finite_pf(summary) is None


@prop(6)
@given(base=cents(20, 200), empty_window=st.booleans())
def test_empty_replay_has_no_profit_factor(replay, monkeypatch, base, empty_window) -> None:  # noqa: F811
    _limits(monkeypatch)
    frame = _ohlc(204, open_px=base, close_px=base)
    if empty_window:
        out, _ = replay({"AAA": frame}, start="2030-01-01", end="2030-02-01")
    else:
        out, _ = _replay(replay, {"AAA": frame}, start=200, end=200)
    assert out["total_trades"] == 0 and out["sample_status"] == "empty"
    assert out["profit_factor"] is None and out["profit_factor_net"] is None
    stored = json.loads(_json_serializer(out))
    assert backtest_hub.result_metrics_summary(stored)["profit_factor_net"] is None


@prop(40)
@given(losses=st.lists(_LOSS, min_size=1, max_size=10))
def test_all_losing_books_keep_zero_profit_factor(losses) -> None:
    rows = [{"net_return": r, "r_multiple": r} for r in losses]
    pack = pa.trade_performance_pack(_packets(losses))
    assert pack["profit_factor"] == 0.0
    assert ClosedTradeMetrics(**pack).model_dump(mode="json")["profit_factor"] == 0.0
    assert os_metrics.metrics_from_trades(rows)["profit_factor"] == 0.0
    assert live_stats(rows)["profit_factor"] == 0.0
    assert _bucket_profit_factor(pd.Series(losses)) == 0.0
    assert _return_bucket(pd.Series(losses), min_trades=1)["profit_factor"] == 0.0
    assert _safe_pf(losses) == 0.0
    trades = [
        {"ticker": f"S{i}", "entry_date": "2024-01-02", "exit_date": "2024-01-03", "net_return": r}
        for i, r in enumerate(losses)
    ]
    assert _simulate(trades, slots=10, size=0.05)["profit_factor_dollar"] == 0.0
    summary = backtest_hub.result_metrics_summary({"total_trades": len(losses), "profit_factor_net": 0.0})
    assert summary["profit_factor_net"] == 0.0
    assert backtest_hub.compact_result_summary_for_hub(summary)["profit_factor_net"] == 0.0
    assert backtest_leaderboard._finite_pf(summary) == 0.0


@prop(6)
@given(base=cents(20, 200), drop=money(0.06, 0.3))
def test_all_losing_replay_keeps_zero_profit_factor(replay, monkeypatch, base, drop) -> None:  # noqa: F811
    _limits(monkeypatch)
    frame = _ohlc(202, open_px=base, close_px=base)
    frame.iloc[201, frame.columns.get_loc("close")] = round(base * (1 - drop), 2)
    frame.iloc[201, frame.columns.get_loc("low")] = round(base * (1 - drop), 2) - 0.5
    out, _ = _replay(replay, {"AAA": frame})
    assert out["total_trades"] == 1 and out["trades"][0]["net_return"] < 0
    assert out["profit_factor"] == 0.0 and out["profit_factor_net"] == 0.0


@prop(60)
@given(returns=st.lists(_RET, min_size=1, max_size=12), loss=_LOSS)
@example(returns=[0.05], loss=-0.01)
def test_profit_factor_matches_its_definition(returns, loss) -> None:
    returns = [*returns, loss]
    expected = _pf(returns)
    assert pa.trade_performance_pack(_packets(returns))["profit_factor"] == pytest.approx(expected, abs=2e-6)
    rows = [{"net_return": r, "entry_date": "2024-01-02"} for r in returns]
    assert pa.trade_performance_pack(rows)["profit_factor"] == pytest.approx(expected, abs=2e-6)
    assert os_metrics.metrics_from_trades(rows)["profit_factor"] == pytest.approx(expected, abs=1e-4)
    assert _bucket_profit_factor(pd.Series(returns)) == pytest.approx(expected)
    assert _safe_pf(returns) == pytest.approx(expected, abs=1e-4)


@prop(20)
@given(n=st.integers(1, 5))
def test_all_flat_book_has_no_profit_factor(n) -> None:
    rows = [{"net_return": 0.0} for _ in range(n)]
    assert os_metrics.metrics_from_trades(rows)["profit_factor"] is None
    assert pa.trade_performance_pack(_packets([0.0] * n))["profit_factor"] is None
    assert _bucket_profit_factor(pd.Series([0.0] * n)) is None


@prop(20)
@given(big=money(2.1, 5.0), loss=_LOSS)
def test_large_fractional_winner_keeps_its_unit(big, loss) -> None:
    rows = [{"net_return": big, "exit_date": "2024-01-02"}, {"net_return": loss, "exit_date": "2025-01-02"}]
    assert os_metrics.metrics_from_trades(rows)["profit_factor"] == pytest.approx(big / -loss, abs=1e-4)
    split = os_metrics.regime_split(rows)
    assert split["bull_expectancy_pct"] == pytest.approx(big * 100.0, abs=1e-4)
    assert split["bear_expectancy_pct"] == pytest.approx(loss * 100.0, abs=1e-4)


# ---------------------------------------------------------------------------
# Serialization of missing values
# ---------------------------------------------------------------------------


@prop(40)
@given(missing=_MISSING, key=st.sampled_from(("signal_score", "rank_score", "p_up_calibrated", "expected_return_40d")))
def test_missing_trade_fields_stay_missing(missing, key) -> None:
    fields = backtest._score_fields_for_trade({key: missing, "price": missing, "sma_200": missing})
    stored = json.loads(_json_serializer(fields))
    assert stored[key] != 0 and stored[key] != 0.0
    assert stored["close_vs_sma200_pct"] is None and stored["entry_sma_200"] is None
    assert compact_trade_row({"ticker": "AAA", "net_return": missing}) is None


@prop(40)
@given(
    missing=st.sampled_from((None, float("nan"), float("inf"))),
    key=st.sampled_from(
        ("win_rate_net", "total_return_net_pct", "cagr_net_pct", "max_drawdown_net_pct", "profit_factor_net")
    ),
)
def test_missing_run_metrics_stay_null(missing, key) -> None:
    result = {"total_trades": 40, key: missing}
    stored = json.loads(_json_serializer(result))
    summary = backtest_hub.result_metrics_summary(stored)
    assert summary[key] is None
    compact = backtest_hub.compact_result_summary_for_hub(summary)
    assert compact.get(key) is None
    row = SimpleNamespace(id="r1", status="success", error_message=None, created_at=None)
    item = backtest_hub.serialize_run(row, result=stored, spec={})
    assert item["result_summary"][key] is None
    tiles = backtest_outcomes.build_short_briefing(outcome={}, briefing={}, result=stored)["tiles"]
    assert tiles.get(key) is None


@prop(30)
@given(missing=_MISSING)
def test_missing_metric_inputs_are_not_zero(missing) -> None:
    empty = os_metrics.metrics_from_trades([{"net_return": missing}], [{"equity": missing}])
    for key in ("win_rate_pct", "expectancy_pct", "avg_r", "profit_factor", "max_drawdown_pct", "ending_equity"):
        assert empty[key] is None
    stats = pa.drawdown_stats([{"equity": missing}])
    assert stats["max_drawdown_pct"] is None and stats["total_return_pct"] is None
    pack = pa.trade_performance_pack([{"net_return": missing}])
    for key in ("profit_factor", "win_rate", "expectancy_pct", "sharpe", "max_drawdown_pct", "total_return_pct"):
        assert pack[key] is None
    state = PortfolioRiskState(positions=[Position(ticker="AAA")])
    payload = json.loads(json.dumps(_positions_payload(state)))[0]
    assert payload["market_value"] is None and payload["weight_pct"] is None


@prop(4)
@given(base=cents(20, 200))
def test_replay_trade_keeps_unavailable_inputs_null(replay, monkeypatch, base) -> None:  # noqa: F811
    _limits(monkeypatch)
    frame = _ohlc(203, open_px=base, close_px=base)
    out, _ = _replay(replay, {"AAA": frame})
    trade = json.loads(_json_serializer(out))["trades"][0]
    for key in ("forensic_sloan", "forensic_beneish", "forensic_altman", "pead_surprise_pct", "entry_sma_200"):
        assert trade[key] is None


# ---------------------------------------------------------------------------
# Drawdown
# ---------------------------------------------------------------------------

_PATH = st.lists(money(1.0, 1_000.0), min_size=2, max_size=30)


@prop(80)
@given(path=_PATH)
def test_equity_drawdown_matches_peak_to_trough(path) -> None:
    expected = _drawdown(path)
    curve = [{"date": str(i), "equity": v} for i, v in enumerate(path)]
    stats = pa.drawdown_stats(curve)
    assert stats["max_drawdown_pct"] == pytest.approx(expected * 100.0, abs=1e-4)
    assert stats["current_drawdown_pct"] == pytest.approx((path[-1] / max(path) - 1.0) * 100.0, abs=1e-4)
    assert os_metrics.max_drawdown_pct(path) == pytest.approx(-expected * 100.0, abs=1e-4)
    assert tab_agent_objective.drawdown_stats(path)["max_drawdown"] == pytest.approx(expected, abs=1e-6)
    serialized = backtest._serialize_equity_curves([(str(i), v) for i, v in enumerate(path)], path[0])
    assert min(r["drawdown_pct"] for r in serialized["drawdown_curve"]) == pytest.approx(expected * 100.0, abs=1e-3)
    peak, worst = 0.0, 0.0
    for v in path:
        peak = max(peak, v)
        worst = max(worst, peak - v)
    assert ledger_drawdown(path) == worst


@prop(60)
@given(returns=st.lists(_RET, min_size=1, max_size=15))
@example(returns=[-0.1, 0.0])
def test_return_drawdown_starts_from_initial_capital(returns) -> None:
    expected = _drawdown(_compound(returns))
    assert backtest._max_drawdown(pd.Series(returns)) == pytest.approx(expected, abs=1e-12)
    days = np.arange(len(returns))
    assert setup_drawdown(days, np.array(returns)) == pytest.approx(-expected, abs=1e-12)
    frame = pd.DataFrame({"entry_date": days, "score": 1.0, "ret": returns})
    assert portfolio_curve_by_date(frame, "score", ret_col="ret")["max_drawdown"] == pytest.approx(expected)
    series = pd.Series(returns, index=pd.bdate_range("2024-01-02", periods=len(returns)))
    curve = svc._synthetic_equity_curve(series, starting_equity=START_EQUITY)
    assert pa.drawdown_stats(curve)["max_drawdown_pct"] == pytest.approx(expected * 100.0, abs=1e-3)


@prop(40)
@given(returns=st.lists(_RET, min_size=1, max_size=10))
def test_aggregate_book_drawdown_follows_its_curve(returns) -> None:
    base = date(2024, 1, 2)
    trades = [
        {
            "ticker": f"S{i}",
            "entry_date": (base + timedelta(days=2 * i)).isoformat(),
            "exit_date": (base + timedelta(days=2 * i + 1)).isoformat(),
            "net_return": r,
        }
        for i, r in enumerate(returns)
    ]
    sim = _simulate(trades, slots=1, size=1.0)
    path = [v for _d, v in sim["equity_curve"]]
    assert path == pytest.approx([START_EQUITY * v for v in _compound(returns)])
    assert sim["max_drawdown_net_pct"] == pytest.approx(_drawdown(path) * 100.0, abs=1e-4)


@prop(6)
@given(base=cents(20, 200), moves=st.lists(st.integers(-40, 40), min_size=6, max_size=6))
def test_replay_drawdown_follows_its_curve(replay, monkeypatch, base, moves) -> None:  # noqa: F811
    from tests.test_omega2_properties import _path

    _limits(monkeypatch)
    frame = _path(base, moves, [0] * len(moves))
    out, _ = _replay(replay, {"AAA": frame})
    path = [r["equity"] for r in out["equity_curve"]]
    assert out["max_drawdown_net_pct"] == pytest.approx(_drawdown(path) * 100.0, abs=0.006)


@prop(40)
@given(anchor=money(0.0, 40.0), worse=money(0.5, 40.0))
def test_study_penalizes_a_deeper_replay_drawdown(anchor, worse) -> None:
    base = {"total_trades": 50, "profit_factor_net": 1.5, "max_drawdown_net_pct": -anchor}
    deeper = {**base, "max_drawdown_net_pct": -(anchor + worse)}
    shallower = {**base, "max_drawdown_net_pct": -anchor / 2}
    assert screen_utility(deeper, base) < screen_utility(base, base)
    assert screen_utility(shallower, base) == screen_utility(base, base)


# ---------------------------------------------------------------------------
# Position weights
# ---------------------------------------------------------------------------


def _account(equity: float, values: list[float], cash: float | None = 0.0) -> dict[str, Any]:
    return {
        "accounts": [
            {
                "securitiesAccount": {
                    "currentBalances": {"liquidationValue": equity, "cashBalance": cash},
                    "positions": [
                        {"instrument": {"symbol": f"W{i}"}, "longQuantity": 10, "marketValue": v}
                        for i, v in enumerate(values)
                    ],
                }
            }
        ]
    }


_WEIGHTS = st.lists(money(0.001, 0.6), min_size=2, max_size=8)


@prop(60)
@given(equity=money(10_000, 1e7), weights=_WEIGHTS)
@example(equity=100_000.0, weights=[0.5, 0.01])
def test_account_weights_use_equity_as_denominator(equity, weights) -> None:
    values = [equity * w for w in weights]
    state = PortfolioProvider.normalize_account(_account(equity, values), sector_lookup=lambda _t: "XLK")
    for pos, value in zip(state.positions, values, strict=True):
        assert pos.weight_pct == pytest.approx(value / equity * 100.0, abs=1e-4)
    gross = sum(values) / equity * 100.0
    assert state.exposure.gross_pct == pytest.approx(gross, abs=1e-4)
    assert state.exposure.by_sector["XLK"] == pytest.approx(gross, abs=1e-4)
    assert state.concentration.top1_pct == pytest.approx(max(values) / equity * 100.0, abs=1e-4)

    shares = pa.normalize_weights(svc._weights_from_state(state))
    total = sum(values)
    assert sum(shares.values()) == pytest.approx(1.0)
    for i, value in enumerate(values):
        assert shares[f"W{i}"] == pytest.approx(value / total, abs=1e-4)


@prop(40)
@given(weights=_WEIGHTS)
@example(weights=[0.5, 0.01])
def test_weight_normalization_keeps_relative_sizes(weights) -> None:
    pct = {f"W{i}": w * 100.0 for i, w in enumerate(weights)}
    pct["ANCHOR"] = 20.0
    total = sum(pct.values())
    frac = pa.normalize_weights(pct, renormalize=False)
    assert frac == pytest.approx({k: v / 100.0 for k, v in pct.items()})
    shares = pa.normalize_weights(pct)
    assert shares == pytest.approx({k: v / total for k, v in pct.items()})
    hhi = sum((v / total) ** 2 for v in pct.values())
    assert adv.effective_n(pct) == pytest.approx(1.0 / hhi, abs=0.051)


@prop(30)
@given(equity=money(10_000, 1e7), weights=st.lists(money(0.001, 0.015), min_size=1, max_size=4))
def test_stress_weights_stay_in_percent_of_equity(equity, weights) -> None:
    state = PortfolioProvider.normalize_account(_account(equity, [equity * w for w in weights]))
    rows = adv.single_name_stress([p.model_dump() for p in state.positions], equity=equity)
    assert rows[0]["weight_pct"] == pytest.approx(max(weights) * 100.0, abs=0.006)
    countries = {p.ticker: {"country": "CN"} for p in state.positions}
    fx = adv.fx_stress_by_country([p.model_dump() for p in state.positions], countries, equity=equity, shock_map={})
    assert fx["non_usd_weight_pct"] == pytest.approx(sum(weights) * 100.0, abs=0.006)


@prop(30)
@given(vols=st.lists(money(0.005, 1.5), min_size=2, max_size=6), cap=money(0.05, 1.0), mult=money(0.1, 1.0))
@example(vols=[0.02, 1.0], cap=0.5, mult=1.0)
def test_sleeve_weights_are_inverse_volatility_shares(vols, cap, mult) -> None:
    rows = [{"ticker": f"V{i}", "realized_vol": v} for i, v in enumerate(vols)]
    raw = vol_target_weights(rows)
    inv = [1.0 / v for v in vols]
    for i, value in enumerate(inv):
        assert raw[f"V{i}"] == pytest.approx(value / sum(inv))
    scaled = scale_sleeve_bundle(raw, sleeve_cap=cap, risk_mult=mult)
    assert sum(scaled.values()) == pytest.approx(cap * mult)


@prop(20)
@given(values=st.lists(money(100, 100_000), min_size=1, max_size=6))
def test_dashboard_weights_use_total_market_value(monkeypatch, values) -> None:
    import sector_strength

    monkeypatch.setattr(sector_strength, "get_ticker_sector_etf", lambda *_a, **_k: None)
    summary = build_portfolio_summary(_account(sum(values), values))
    total = summary["total_market_value"]
    assert total == pytest.approx(sum(values), abs=0.05)
    risk = build_portfolio_risk_analytics(summary, skill_dir=SKILL_DIR)
    for row in risk["positions_weighted"]:
        assert row["weight_pct"] == pytest.approx(row["market_value"] / total * 100.0, abs=0.006)


@prop(20)
@given(equity=money(1_000, 1e6))
def test_zero_cash_balance_is_preserved(equity) -> None:
    state = PortfolioProvider.normalize_account(_account(equity, [equity], cash=0.0))
    assert state.cash == 0.0
    missing = PortfolioProvider.normalize_account(_account(equity, [equity], cash=None))
    assert missing.cash is None


def test_weights_without_equity_are_unknown() -> None:
    state = PortfolioProvider.normalize_account(_account(None, [1_000.0]))  # type: ignore[arg-type]
    assert state.positions[0].weight_pct is None
    assert state.exposure.gross_pct is None
    assert svc._weights_from_state(state) == {}
    assert math.isfinite(state.positions[0].market_value)
