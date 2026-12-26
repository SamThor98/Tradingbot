"""Plain-language result card after a backtest finishes."""

from __future__ import annotations

from typing import Any

ACTIVE_STRATEGIES = (
    "sam_breakout_retest",
    "stage2_v2",
    "stage2_v4",
    "tokenization",
    "cybersecurity",
    "defense",
    "government_news",
)


def relevance_for(strategy: str, config: dict[str, Any] | None = None) -> str:
    name = (strategy or "").strip().lower()
    theme = str((config or {}).get("theme") or "").lower()
    if name in ACTIVE_STRATEGIES or theme in ACTIVE_STRATEGIES:
        return "This run is on an active Sam strategy or theme."
    if "breakout" in name or "retest" in name or "stage2" in name:
        return "This run is close to the live Stage 2 breakout book."
    return "This run is research. It does not change the live scanner by itself."


def next_step_for(score: dict[str, Any], metrics: dict[str, Any], strategy: str) -> str:
    if score.get("passed"):
        return (
            "Keep this run. Re-check it on a later date range before treating it as the strategy "
            "you will execute. Promotion still needs your signature."
        )
    reasons = score.get("reasons") or []
    dd = metrics.get("max_drawdown_pct")
    limit = score.get("drawdown_limit_pct")
    if dd is not None and limit is not None and float(dd) > float(limit):
        return "Drawdown broke the 30% limit. Next test: fewer names at once, or skip wide-gap entries sooner."
    if any("50/50" in str(r) or "slots" in str(r) for r in reasons):
        return "Re-run with Sam's book: 5 equal slots and a 50/50 breakout-plus-retest entry."
    if any("trade" in str(r) for r in reasons):
        return "Too few trades to trust. Widen the date range or the theme universe, then re-run."
    if any("behind the best" in str(r) for r in reasons):
        return "This run's expectancy is more than 10% behind the best run for this strategy. Try one tighter variant."
    if any("expectancy" in str(r) or "profit factor" in str(r) for r in reasons):
        return "The average trade is not paying. Next variant: stricter retest (closer to the pivot) or skip extended names."
    return f"Review {strategy} against the bar, then queue one change only."


def build_summary(
    *,
    strategy: str,
    metrics: dict[str, Any],
    score: dict[str, Any],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "strategy": strategy,
        "passed": bool(score.get("passed")),
        "reasons": list(score.get("reasons") or []),
        "win_rate_pct": metrics.get("win_rate_pct"),
        "expectancy_pct": metrics.get("expectancy_pct"),
        "max_drawdown_pct": metrics.get("max_drawdown_pct"),
        "drawdown_limit_pct": score.get("drawdown_limit_pct"),
        "drawdown_ok": score.get("drawdown_ok"),
        "profit_factor": metrics.get("profit_factor"),
        "n_trades": metrics.get("n_trades"),
        "relevance": relevance_for(strategy, config),
        "next_step": next_step_for(score, metrics, strategy),
        "promote": False,
    }
