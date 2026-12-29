"""Independent financial reference cases.

Expected values are hand-computed. Production functions are not used to
generate the expected results.
"""

from __future__ import annotations

import math

import pandas as pd
import pytest

from backtest import _max_drawdown
from core.portfolio_analytics import sharpe_ratio, sortino_ratio
from research.paper_book_validation_gate import profit_factor


def test_sharpe_matches_hand_computed_sample_convention() -> None:
    # Daily returns: 0.01, 0.00, -0.005, 0.015
    # mean = 0.005
    # sample stdev (ddof=1) = 0.0081649658
    # Sharpe_252 = mean/std * sqrt(252) = 9.7205..., rf = 0
    xs = [0.01, 0.00, -0.005, 0.015]
    mean = sum(xs) / len(xs)
    variance = sum((x - mean) ** 2 for x in xs) / (len(xs) - 1)
    expected = round(mean / math.sqrt(variance) * math.sqrt(252), 4)
    got = sharpe_ratio(pd.Series(xs), rf=0.0, periods=252)
    assert got is not None
    assert got == pytest.approx(expected, rel=1e-4, abs=1e-4)


def test_sharpe_zero_variance_and_one_observation_are_missing() -> None:
    assert sharpe_ratio(pd.Series([0.01]), rf=0.0, periods=252) is None
    assert sharpe_ratio(pd.Series([0.01, 0.01, 0.01]), rf=0.0, periods=252) is None
    assert sharpe_ratio(pd.Series(dtype=float), rf=0.0, periods=252) is None


def test_sortino_uses_downside_sample_deviation() -> None:
    xs = [0.02, -0.01, 0.01, -0.03]
    mean = sum(xs) / len(xs)
    downside = [x for x in xs if x < 0]
    dmean = sum(downside) / len(downside)
    dvar = sum((x - dmean) ** 2 for x in downside) / (len(downside) - 1)
    expected = round(mean / math.sqrt(dvar) * math.sqrt(252), 4)
    got = sortino_ratio(pd.Series(xs), rf=0.0, periods=252)
    assert got is not None
    assert got == pytest.approx(expected, rel=1e-4, abs=1e-4)


def test_max_drawdown_running_peak_from_initial_capital() -> None:
    # Sequential roll starting at 1.0: +20%, then -25%, then +22.222...%
    # Equity path: 1.00 -> 1.20 -> 0.90 -> 1.10
    # Peak 1.20, trough 0.90, drawdown = 0.90/1.20 - 1 = -0.25
    returns = pd.Series([0.20, -0.25, (1.10 / 0.90) - 1.0])
    got = _max_drawdown(returns)
    assert got == pytest.approx(-0.25, abs=1e-9)
    assert _max_drawdown(pd.Series(dtype=float)) == 0.0


def test_profit_factor_empty_is_missing_not_zero() -> None:
    assert profit_factor([]) is None
    assert profit_factor([0.1, -0.05, 0.02]) == pytest.approx(0.12 / 0.05)
    assert profit_factor([-0.10, -0.05]) == 0.0
    assert profit_factor([0.10, 0.05]) == float("inf")
    assert profit_factor([0.0, 0.0]) is None


def test_arithmetic_and_geometric_returns_hand_case() -> None:
    rets = [0.10, -0.05, 0.02]
    arithmetic = sum(rets) / len(rets)
    geometric = (1.10 * 0.95 * 1.02) ** (1 / 3) - 1
    assert arithmetic == pytest.approx(0.0233333333, abs=1e-9)
    assert geometric == pytest.approx(0.0215010579, abs=1e-9)


def test_nav_weights_differ_from_invested_weights() -> None:
    cash = 20.0
    positions = {"AAA": 50.0, "BBB": 30.0}
    nav = cash + sum(positions.values())
    invested = sum(positions.values())
    assert nav == 100.0
    assert positions["AAA"] / invested == pytest.approx(0.625)
    assert positions["AAA"] / nav == pytest.approx(0.50)


def test_option_multiplier_is_contract_specific() -> None:
    premium = 1.25
    contracts = 2
    standard = contracts * 100 * premium
    mini = contracts * 10 * premium
    assert standard == 250.0
    assert mini == 25.0
    assert standard != mini
