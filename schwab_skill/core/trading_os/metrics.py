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


def trade_r_multiple(trade: dict[str, Any]) -> float | None:
    direct = _finite(trade.get("r_multiple") if trade.get("r_multiple") is not None else trade.get("r"))
    if direct is not None:
        return direct
    entry = _finite(trade.get("entry_price"))
    exit_px = _finite(trade.get("exit_price"))
    stop = _finite(trade.get("stop_price") if trade.get("stop_price") is not None else trade.get("stop"))
    if entry is None or exit_px is None or stop is None:
        return None
    risk = entry - stop
    if risk <= 0:
        return None
    return (exit_px - entry) / risk


def bootstrap_p95_drawdown_pct(
    returns_pct: list[float],
    *,
    samples: int,
    percentile: float,
    seed: int,
    starting_equity: float = 100_000.0,
) -> float | None:
    if len(returns_pct) < 2 or samples <= 0:
        return None
    import random

    rng = random.Random(seed)
    drawdowns: list[float] = []
    for _ in range(samples):
        equity = starting_equity
        path = [equity]
        for _ in returns_pct:
            equity *= 1.0 + (rng.choice(returns_pct) / 100.0)
            path.append(equity)
        drawdowns.append(max_drawdown_pct(path))
    drawdowns.sort()
    rank = min(len(drawdowns) - 1, max(0, int(round((percentile / 100.0) * (len(drawdowns) - 1)))))
    return round(drawdowns[rank], 4)


def _returns_pct(trades: list[dict[str, Any]]) -> list[float | None]:
    """Per-trade returns in percent.

    Dashboard backtests store fractional ``net_return`` (0.05 = 5%). OS trades
    use percent ``return_pct``. The unit of ``net_return`` is decided once for
    the whole book so a large winner is not read on a different scale.
    """
    raw: list[tuple[float | None, bool]] = []
    for trade in trades:
        pct = trade.get("return_pct")
        if pct is not None:
            raw.append((_finite(pct), False))
        else:
            raw.append((_finite(trade.get("net_return")), True))
    sizes = sorted(abs(v) for v, is_net in raw if is_net and v is not None)
    fractional = bool(sizes) and sizes[(len(sizes) - 1) // 2] <= 2.0
    return [v * 100.0 if (v is not None and is_net and fractional) else v for v, is_net in raw]


def metrics_from_trades(
    trades: list[dict[str, Any]],
    equity_curve: list[dict[str, Any]] | None = None,
    *,
    book_slots: int | None = None,
) -> dict[str, Any]:
    returns = [ret for ret in _returns_pct(trades) if ret is not None]

    wins = [r for r in returns if r > 0]
    losses = [r for r in returns if r <= 0]
    n = len(returns)
    win_rate = (100.0 * len(wins) / n) if n else None
    expectancy = (sum(returns) / n) if n else None
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    no_losing_trades = bool(n and gross_loss == 0 and gross_win > 0)
    if n == 0 or gross_loss <= 0:
        profit_factor = None
    else:
        profit_factor = gross_win / gross_loss

    equity_vals: list[float] = []
    for point in equity_curve or []:
        eq = _finite(point.get("equity") if isinstance(point, dict) else point)
        if eq is not None:
            equity_vals.append(eq)
    dd = max_drawdown_pct(equity_vals) if equity_vals else None
    r_values = [r for r in (trade_r_multiple(trade) for trade in trades) if r is not None]
    avg_r = (sum(r_values) / len(r_values)) if r_values else None
    from core.trading_os.bar import load_bar

    bar = load_bar()
    boot = bootstrap_p95_drawdown_pct(
        returns,
        samples=int(bar.get("bootstrap_samples") or 400),
        percentile=float(bar.get("bootstrap_percentile") or 95),
        seed=int(bar.get("bootstrap_seed") or 7),
        starting_equity=equity_vals[0] if equity_vals else 100_000.0,
    )

    return {
        "n_trades": n,
        "win_rate_pct": None if win_rate is None else round(win_rate, 2),
        "expectancy_pct": None if expectancy is None else round(expectancy, 4),
        "avg_r": None if avg_r is None else round(avg_r, 4),
        "profit_factor": None if profit_factor is None else round(float(profit_factor), 4),
        "no_losing_trades": no_losing_trades,
        "max_drawdown_pct": dd if equity_vals else None,
        "bootstrap_p95_drawdown_pct": boot,
        "book_slots": book_slots,
        "ending_equity": equity_vals[-1] if equity_vals else None,
        "starting_equity": equity_vals[0] if equity_vals else None,
    }


def regime_split(trades: list[dict[str, Any]]) -> dict[str, Any]:
    """Bonus input: did the book make money in both up years and down years?

    A year is bull if the median trade return that year is >= 0, else bear.
    Missing years stay unknown. This never fails a run by itself.
    """
    by_year: dict[str, list[float]] = {}
    for trade, ret in zip(trades, _returns_pct(trades), strict=True):
        stamp = str(trade.get("exit_date") or trade.get("entry_date") or "")
        if ret is None or len(stamp) < 4:
            continue
        by_year.setdefault(stamp[:4], []).append(ret)
    bull: list[float] = []
    bear: list[float] = []
    for values in by_year.values():
        ordered = sorted(values)
        mid = ordered[len(ordered) // 2]
        if mid >= 0:
            bull.extend(values)
        else:
            bear.extend(values)
    bull_exp = (sum(bull) / len(bull)) if bull else None
    bear_exp = (sum(bear) / len(bear)) if bear else None
    both = bull_exp is not None and bear_exp is not None and bull_exp > 0 and bear_exp > 0
    return {
        "bull_expectancy_pct": None if bull_exp is None else round(bull_exp, 4),
        "bear_expectancy_pct": None if bear_exp is None else round(bear_exp, 4),
        "bull_and_bear_ok": both,
    }


def downsample_equity(curve: list[dict[str, Any]], limit: int = 240) -> list[dict[str, Any]]:
    if len(curve) <= limit:
        return curve
    step = max(1, len(curve) // limit)
    sampled = curve[::step]
    if sampled[-1] is not curve[-1]:
        sampled.append(curve[-1])
    return sampled
