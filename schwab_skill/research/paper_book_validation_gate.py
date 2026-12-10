"""Walk-forward, slippage stress, and Monte Carlo gate for the clean paper replay.

This module does not place orders and does not read the locked rule file.
``DEPLOY_READY`` is false when closed-trade expectancy is below 0.3R, profit
factor is below 1.4, the closed-trade count is below 100, the 2x-slippage
expectancy is negative, the median out-of-sample expectancy is negative, or
the replay is still survivorship-biased or missing a historical sector map.
"""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

import numpy as np

EXPECTANCY_FLOOR_R = 0.3
PROFIT_FACTOR_FLOOR = 1.4
MIN_CLOSED_TRADES = 100
OOS_MIN_TRADES = 20
MC_DRAWS = 1000
MC_SEED = 42
CLEAN_PRICE_BASES = frozenset({"yahoo_split_adjusted", "unadjusted", "split_only"})


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def profit_factor(pnls: Sequence[float]) -> float | None:
    """Gross winning dollars over gross losing dollars. None when there is no loss and no win."""
    wins = 0.0
    losses = 0.0
    for raw in pnls:
        pnl = _finite(raw)
        if pnl is None or pnl == 0.0:
            continue
        if pnl > 0.0:
            wins += pnl
        else:
            losses += -pnl
    if losses > 0.0:
        return wins / losses
    if wins > 0.0:
        return math.inf
    return None


def expectancy_r(rs: Sequence[float]) -> float | None:
    clean = [value for value in (_finite(item) for item in rs) if value is not None]
    if not clean:
        return None
    return float(np.mean(np.asarray(clean, dtype=np.float64)))


def max_drawdown(equity: Sequence[float]) -> dict[str, float | None]:
    """Peak-to-trough on a realized equity curve. Percent uses the running peak."""
    peak = None
    worst_dollars = 0.0
    worst_pct = 0.0
    for raw in equity:
        value = _finite(raw)
        if value is None:
            continue
        if peak is None or value > peak:
            peak = value
        if peak is None or peak <= 0.0:
            continue
        drop = peak - value
        if drop > worst_dollars:
            worst_dollars = drop
            worst_pct = drop / peak
    if peak is None:
        return {"max_drawdown_dollars": None, "max_drawdown_pct": None}
    return {"max_drawdown_dollars": worst_dollars, "max_drawdown_pct": worst_pct}


def _year(value: Any) -> int | None:
    text = str(value or "")[:4]
    if len(text) < 4 or not text.isdigit():
        return None
    return int(text)


def walk_forward(trades: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Anchored calendar-year holdouts. Nothing is fitted; the rules are locked.

    A year is out of sample for that year only. The report lists every year
    that has at least one closed trade, including liquidations.
    """
    by_year: dict[int, list[Mapping[str, Any]]] = {}
    for trade in trades:
        year = _year(trade.get("entry_date"))
        if year is None:
            continue
        by_year.setdefault(year, []).append(trade)
    rows: list[dict[str, Any]] = []
    for year in sorted(by_year):
        group = by_year[year]
        rs = [float(item["r"]) for item in group]
        pnls = [float(item["pnl"]) for item in group]
        rows.append(
            {
                "year": year,
                "n_closed": len(group),
                "expectancy_r": expectancy_r(rs),
                "profit_factor": profit_factor(pnls),
                "oos": True,
                "design": "anchored_calendar_year_no_fit",
            }
        )
    return rows


def _drawdown_r(order: np.ndarray) -> float:
    equity = np.cumsum(order)
    peak = np.maximum.accumulate(np.concatenate((np.array([0.0]), equity)))[1:]
    drop = peak - equity
    if drop.size == 0:
        return 0.0
    return float(np.max(drop))


def monte_carlo(
    trades: Sequence[Mapping[str, Any]],
    *,
    draws: int = MC_DRAWS,
    seed: int = MC_SEED,
) -> dict[str, Any]:
    """Resample closed-trade order. Drawdown uses permutations. Expectancy uses bootstrap.

    Trade-order permutation does not change the mean R, so expectancy percentiles
    come from sampling trades with replacement. Both use a fixed seed.
    """
    rs = np.asarray([float(item["r"]) for item in trades], dtype=np.float64)
    rs = rs[np.isfinite(rs)]
    if rs.size == 0:
        return {
            "draws": int(draws),
            "seed": int(seed),
            "n": 0,
            "drawdown_r_percentiles": {},
            "expectancy_r_percentiles": {},
        }
    rng = np.random.default_rng(seed)
    n_draws = max(1, int(draws))
    dds = np.empty(n_draws, dtype=np.float64)
    means = np.empty(n_draws, dtype=np.float64)
    for i in range(n_draws):
        perm = rng.permutation(rs.size)
        dds[i] = _drawdown_r(rs[perm])
        take = rng.integers(0, rs.size, size=rs.size)
        means[i] = float(np.mean(rs[take]))
    pct = (5, 25, 50, 75, 95)

    def pack(values: np.ndarray) -> dict[str, float]:
        return {f"p{p}": float(np.percentile(values, p)) for p in pct}

    return {
        "draws": n_draws,
        "seed": int(seed),
        "n": int(rs.size),
        "method_drawdown": "permute_trade_order",
        "method_expectancy": "bootstrap_with_replacement",
        "drawdown_r_percentiles": pack(dds),
        "expectancy_r_percentiles": pack(means),
    }


def median_hold_days(trades: Sequence[Mapping[str, Any]]) -> float | None:
    holds = [value for value in (_finite(item.get("hold_days")) for item in trades) if value is not None]
    if not holds:
        return None
    return float(np.median(np.asarray(holds, dtype=np.float64)))


def top5_r_share(trades: Sequence[Mapping[str, Any]]) -> float | None:
    """Share of net R sitting in the five largest trades. None when net R is 0."""
    rs = [value for value in (_finite(item.get("r")) for item in trades) if value is not None]
    if not rs:
        return None
    total = float(np.sum(np.asarray(rs, dtype=np.float64)))
    if total == 0.0:
        return None
    largest = sorted(rs, reverse=True)[:5]
    return float(np.sum(np.asarray(largest, dtype=np.float64)) / total)


def numeric_pass_reasons(judged: Mapping[str, Any]) -> list[str]:
    """Gate reasons other than survivorship and today's sector map.

    Those two are properties of the cache, not of the exit variant.
    """
    ignore = {"survivorship_biased", "sector_map_not_historical", "price_basis_not_traded_or_split_only"}
    return [str(reason) for reason in judged.get("deploy_ready_reasons") or [] if str(reason) not in ignore]


def _median_oos(rows: Sequence[Mapping[str, Any]]) -> float | None:
    values = [
        float(row["expectancy_r"])
        for row in rows
        if int(row.get("n_closed") or 0) >= OOS_MIN_TRADES and _finite(row.get("expectancy_r")) is not None
    ]
    if not values:
        return None
    return float(np.median(np.asarray(values, dtype=np.float64)))


def judge_book(
    *,
    book: str,
    trades: Sequence[Mapping[str, Any]],
    equity: Sequence[float],
    stress_trades: Sequence[Mapping[str, Any]],
    survivorship_biased: bool,
    price_basis: str,
    sector_historical: bool | None,
) -> dict[str, Any]:
    """Machine-readable gate. ``deploy_ready`` is the ``DEPLOY_READY`` flag."""
    rs = [float(item["r"]) for item in trades]
    pnls = [float(item["pnl"]) for item in trades]
    exp = expectancy_r(rs)
    pf = profit_factor(pnls)
    stress_exp = expectancy_r([float(item["r"]) for item in stress_trades])
    windows = walk_forward(trades)
    oos_median = _median_oos(windows)
    mc = monte_carlo(trades)
    dd = max_drawdown(equity)
    reasons: list[str] = []
    if exp is None or exp < EXPECTANCY_FLOOR_R:
        reasons.append(f"expectancy_below_{EXPECTANCY_FLOOR_R}R")
    if pf is None or pf < PROFIT_FACTOR_FLOOR:
        reasons.append(f"profit_factor_below_{PROFIT_FACTOR_FLOOR}")
    if len(trades) < MIN_CLOSED_TRADES:
        reasons.append(f"fewer_than_{MIN_CLOSED_TRADES}_closed_trades")
    if stress_exp is None or stress_exp < 0.0:
        reasons.append("slippage_2x_expectancy_negative")
    if oos_median is None or oos_median < 0.0:
        reasons.append("walk_forward_median_oos_expectancy_negative_or_thin")
    if survivorship_biased:
        reasons.append("survivorship_biased")
    if price_basis not in CLEAN_PRICE_BASES:
        reasons.append("price_basis_not_traded_or_split_only")
    if book == "swing" and not sector_historical:
        reasons.append("sector_map_not_historical")
    return {
        "book": book,
        "n_closed": len(trades),
        "expectancy_r": exp,
        "profit_factor": pf,
        "max_drawdown_dollars": dd["max_drawdown_dollars"],
        "max_drawdown_pct": dd["max_drawdown_pct"],
        "stress_2x_n_closed": len(stress_trades),
        "stress_2x_expectancy_r": stress_exp,
        "stress_2x_profit_factor": profit_factor([float(item["pnl"]) for item in stress_trades]),
        "walk_forward": windows,
        "walk_forward_median_oos_expectancy_r": oos_median,
        "monte_carlo": mc,
        "DEPLOY_READY": not reasons,
        "deploy_ready_reasons": reasons,
    }
