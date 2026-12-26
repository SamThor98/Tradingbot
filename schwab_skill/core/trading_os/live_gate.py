"""Ready-for-small-live flag. Separate from the catalog keep/purge rule.

Proposed by the central agent. Awaiting Sam's confirmation.
"""

from __future__ import annotations

from typing import Any

from core.trading_os.bar import load_bar


def _num(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number


def trade_r(trade: dict[str, Any]) -> float | None:
    direct = _num(trade.get("r_multiple") if trade.get("r_multiple") is not None else trade.get("r"))
    if direct is not None:
        return direct
    entry = _num(trade.get("entry_price"))
    exit_px = _num(trade.get("exit_price"))
    stop = _num(trade.get("stop_price") if trade.get("stop_price") is not None else trade.get("stop"))
    if entry is None or exit_px is None or stop is None:
        return None
    risk = entry - stop
    if risk <= 0:
        return None
    return (exit_px - entry) / risk


def _year(trade: dict[str, Any]) -> str | None:
    stamp = str(trade.get("exit_date") or trade.get("entry_date") or "")
    if len(stamp) < 4 or not stamp[:4].isdigit():
        return None
    return stamp[:4]


def _in_window(trade: dict[str, Any], start: str, end: str | None) -> bool:
    stamp = str(trade.get("exit_date") or trade.get("entry_date") or "")[:10]
    if len(stamp) < 10:
        return False
    if stamp < start:
        return False
    if end and stamp > end:
        return False
    return True


def _stats(trades: list[dict[str, Any]], *, slip_r: float = 0.0) -> dict[str, Any]:
    values: list[float] = []
    for trade in trades:
        r_value = trade_r(trade)
        if r_value is None:
            continue
        values.append(r_value - slip_r)
    n = len(values)
    wins = [v for v in values if v > 0]
    losses = [v for v in values if v <= 0]
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    if n == 0:
        pf = None
    elif gross_loss == 0:
        pf = None if gross_win <= 0 else 99.0
    else:
        pf = gross_win / gross_loss
    return {
        "n_trades": n,
        "avg_r": None if n == 0 else sum(values) / n,
        "profit_factor": pf,
        "sum_r": sum(values),
    }


def evaluate_live(trades: list[dict[str, Any]], bar: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return the live flag and the reasons it is off. Missing slices fail closed."""
    rules = bar or load_bar()
    reasons: list[str] = []
    is_start = str(rules["live_is_start"])
    is_end = str(rules["live_is_end"])
    oos_start = str(rules["live_oos_start"])
    slip = float(rules["slippage_r_per_side"]) * 2.0 * float(rules["live_slippage_multiple"])

    ins = [t for t in trades if _in_window(t, is_start, is_end)]
    oos = [t for t in trades if _in_window(t, oos_start, None)]
    base = _stats(ins)
    slipped = _stats(ins, slip_r=slip)
    oos_stats = _stats(oos)

    if base["n_trades"] < int(rules["live_min_trades"]):
        reasons.append(f"in-sample trades {base['n_trades']} < {int(rules['live_min_trades'])}")
    if base["avg_r"] is None or base["avg_r"] < float(rules["live_min_avg_r"]):
        reasons.append(f"in-sample average R {base['avg_r']} < {float(rules['live_min_avg_r']):.2f}")
    if base["profit_factor"] is None or base["profit_factor"] < float(rules["live_min_profit_factor"]):
        reasons.append(f"in-sample profit factor {base['profit_factor']} < {float(rules['live_min_profit_factor']):.2f}")
    if slipped["avg_r"] is None or slipped["avg_r"] <= 0:
        reasons.append("in-sample average R is not positive at 2x slippage")

    years = [str(y) for y in range(int(is_start[:4]), int(is_end[:4]) + 1)]
    positive_years = 0
    for year in years:
        year_stats = _stats([t for t in ins if _year(t) == year])
        if year_stats["avg_r"] is not None and year_stats["avg_r"] > 0:
            positive_years += 1
    if positive_years < int(rules["live_min_positive_years"]):
        reasons.append(
            f"positive in {positive_years} of {int(rules['live_year_count'])} in-sample years; "
            f"need {int(rules['live_min_positive_years'])}"
        )

    ranked = sorted((trade_r(t) for t in ins if trade_r(t) is not None), reverse=True)
    drop_n = int(rules["live_drop_top_trades"])
    trimmed = ranked[drop_n:]
    trimmed_avg = (sum(trimmed) / len(trimmed)) if trimmed else None
    if trimmed_avg is None or trimmed_avg <= 0:
        reasons.append(f"in-sample average R is not positive after dropping the top {drop_n} trades")

    if oos_stats["avg_r"] is None or oos_stats["avg_r"] < float(rules["live_oos_min_avg_r"]):
        reasons.append(f"out-of-sample average R {oos_stats['avg_r']} < {float(rules['live_oos_min_avg_r']):.2f}")
    if oos_stats["profit_factor"] is None or oos_stats["profit_factor"] < float(rules["live_oos_min_profit_factor"]):
        reasons.append(
            f"out-of-sample profit factor {oos_stats['profit_factor']} < {float(rules['live_oos_min_profit_factor']):.2f}"
        )

    ready = not reasons
    return {
        "ready_for_small_live": ready,
        "reasons": reasons,
        "in_sample": base,
        "in_sample_2x_slippage": slipped,
        "out_of_sample": oos_stats,
        "positive_years": positive_years,
        "trimmed_avg_r": trimmed_avg,
    }
