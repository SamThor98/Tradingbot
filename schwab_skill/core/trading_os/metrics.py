"""Compute the OS metrics Sam asked to see after every backtest."""

from __future__ import annotations

from typing import Any


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number


def max_drawdown_pct(equity: list[float]) -> float:
    peak = None
    worst = 0.0
    for value in equity:
        if peak is None or value > peak:
            peak = value
        if peak and peak > 0:
            dd = (peak - value) / peak * 100.0
            if dd > worst:
                worst = dd
    return round(worst, 4)


def metrics_from_trades(
    trades: list[dict[str, Any]],
    equity_curve: list[dict[str, Any]] | None = None,
    *,
    book_slots: int | None = None,
) -> dict[str, Any]:
    returns: list[float] = []
    for trade in trades:
        ret = _finite(trade.get("return_pct") if trade.get("return_pct") is not None else trade.get("net_return"))
        if ret is None:
            continue
        # Dashboard backtests store fractional returns (0.05 = 5%). OS trades use percent.
        if abs(ret) <= 2.0 and trade.get("return_pct") is None and trade.get("net_return") is not None:
            ret = ret * 100.0
        returns.append(ret)

    wins = [r for r in returns if r > 0]
    losses = [r for r in returns if r <= 0]
    n = len(returns)
    win_rate = (100.0 * len(wins) / n) if n else None
    expectancy = (sum(returns) / n) if n else None
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    no_losing_trades = bool(n and gross_loss == 0 and gross_win > 0)
    if n == 0:
        profit_factor = None
    elif no_losing_trades:
        profit_factor = None
    else:
        profit_factor = gross_win / gross_loss

    equity_vals: list[float] = []
    for point in equity_curve or []:
        eq = _finite(point.get("equity") if isinstance(point, dict) else point)
        if eq is not None:
            equity_vals.append(eq)
    dd = max_drawdown_pct(equity_vals) if equity_vals else None

    return {
        "n_trades": n,
        "win_rate_pct": None if win_rate is None else round(win_rate, 2),
        "expectancy_pct": None if expectancy is None else round(expectancy, 4),
        "profit_factor": None if profit_factor is None else round(float(profit_factor), 4),
        "no_losing_trades": no_losing_trades,
        "max_drawdown_pct": dd if equity_vals else None,
        "book_slots": book_slots,
        "ending_equity": equity_vals[-1] if equity_vals else None,
        "starting_equity": equity_vals[0] if equity_vals else None,
    }


def downsample_equity(curve: list[dict[str, Any]], limit: int = 240) -> list[dict[str, Any]]:
    if len(curve) <= limit:
        return curve
    step = max(1, len(curve) // limit)
    sampled = curve[::step]
    if sampled[-1] is not curve[-1]:
        sampled.append(curve[-1])
    return sampled
