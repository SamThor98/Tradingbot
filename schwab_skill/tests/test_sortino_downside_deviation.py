"""Regression: portfolio_analytics.sortino_ratio uses true downside deviation."""
from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
import pytest

from core.portfolio_analytics import sortino_ratio

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "sortino_portfolio_2021_2024.csv"


def _downside_deviation(excess: pd.Series) -> float:
    return math.sqrt(float((excess.clip(upper=0.0) ** 2).mean()))


def test_sortino_matches_empyrical_on_2021_2024_portfolio_fixture():
    rets = pd.read_csv(FIXTURE)["ret"]
    assert len(rets) == 1004
    got = sortino_ratio(rets)
    assert got is not None
    # empyrical-reloaded sortino_ratio on this 35/35/30 AAPL/MSFT/NVDA portfolio, 2021-2024
    assert got == pytest.approx(1.8353, abs=5e-5)
    expected = float(rets.mean()) / _downside_deviation(rets) * math.sqrt(252)
    assert got == pytest.approx(expected, abs=5e-5)


def test_sortino_not_inflated_when_losses_are_nearly_constant():
    edge = pd.Series([0.03, -0.020, 0.025, -0.0201, 0.035, -0.0199] * 20)
    got = sortino_ratio(edge)
    expected = float(edge.mean()) / _downside_deviation(edge) * math.sqrt(252)
    assert got == pytest.approx(expected, rel=1e-4)
    # The old downside.std(ddof=1) formula inflated this case more than 5x.
    old = float(edge[edge < 0].std(ddof=1))
    assert old < _downside_deviation(edge) / 5


def test_sortino_none_when_no_downside():
    assert sortino_ratio(pd.Series([0.01, 0.02, 0.03])) is None
