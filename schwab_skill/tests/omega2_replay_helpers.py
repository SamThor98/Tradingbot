"""Replay helpers shared by the omega2 and omega3 suites.

Kept free of ``hypothesis`` so suites without property tests still run on
machines where its native DLL is blocked.
"""

from __future__ import annotations

import pandas as pd

import backtest
from tests.test_omega2_temporal import _day

START_EQUITY = 100_000.0


def _limits(monkeypatch, *, slots: int = 10, equity: float = START_EQUITY, size: float = 0.05, risk: float = 0.0):
    monkeypatch.setattr(backtest, "get_backtest_portfolio_max_positions", lambda _sd: slots)
    monkeypatch.setattr(backtest, "get_backtest_portfolio_starting_equity", lambda _sd: equity)
    monkeypatch.setattr(backtest, "get_backtest_position_size_pct", lambda _sd: size)
    monkeypatch.setattr(backtest, "get_backtest_risk_per_trade_pct", lambda _sd: risk)
    monkeypatch.setattr(backtest, "_load_adaptive_guardrail_policy", lambda _sd: None)


def _replay(run, frames: dict[str, pd.DataFrame], start: int = 200, end: int = -1, **kw):
    first = next(iter(frames.values()))
    return run(frames, start=_day(first, start), end=_day(first, end), **kw)
