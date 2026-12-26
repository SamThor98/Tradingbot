"""Load the keep/purge bar and score one run against it.

Keep rule (Sam, 2026-12-26):
- Safety floors always apply. Realized max drawdown and bootstrap p95 drawdown
  must both stay under the 30% limit.
- Among runs that clear those floors, keep a run when its average R is within
  ``keep_within_best_pct`` of the best average R from an earlier run of that strategy.
- A strategy's first run never passes, because best-so-far cannot be itself.
- Ready-for-small-live is a separate flag in ``live_gate.py``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.trading_os.paths import SKILL_DIR

BAR_PATH = SKILL_DIR / "os_bar.json"

_DEFAULTS: dict[str, Any] = {
    "version": 4,
    "keep_metric": "avg_r",
    "keep_within_best_pct": 10.0,
    "max_drawdown_pct": 30.0,
    "max_risk_wide_gap_pct": 2.0,
    "min_trades": 30,
    "min_years": 3.0,
    "regime_bonus_r": 0.05,
    "small_live_slot_fraction": 0.25,
    "legacy_strategy": "sam_breakout_retest",
    "book_slots": 5,
    "book_slots_min": 4,
    "book_slots_max": 6,
    "equal_weight": True,
    "entry_breakout_weight": 0.5,
    "entry_retest_weight": 0.5,
    "retest_band_pct": 3.0,
    "require_config_recorded": True,
    "require_data_range_recorded": True,
    "require_code_version_recorded": True,
    "require_book_match": False,
    "force_entry_split": False,
    "entry_split_exempt_kinds": ["event", "catalyst"],
    "bootstrap_samples": 400,
    "bootstrap_percentile": 95,
    "bootstrap_seed": 7,
    "live_is_start": "2012-01-01",
    "live_is_end": "2019-12-31",
    "live_min_avg_r": 0.30,
    "live_min_profit_factor": 1.40,
    "live_min_trades": 100,
    "live_slippage_multiple": 2.0,
    "slippage_r_per_side": 0.05,
    "live_min_positive_years": 5,
    "live_year_count": 8,
    "live_drop_top_trades": 5,
    "live_oos_start": "2020-01-01",
    "live_oos_min_avg_r": 0.20,
    "live_oos_min_profit_factor": 1.25,
    "purge_retention_days": 14,
    "progress_report_hours": 6,
    "max_jobs_per_day": 24,
}


def load_bar(path: Path | None = None) -> dict[str, Any]:
    target = path or BAR_PATH
    data = dict(_DEFAULTS)
    if target.is_file():
        raw = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            data.update(raw)
    return data


def _num(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    return number


def keep_threshold(best: float, pct: float) -> float:
    """Lowest expectancy that is still within ``pct`` of ``best``.

    Works for a negative best: 10% worse than -2.0 is -2.2.
    """
    return float(best) - (float(pct) / 100.0) * abs(float(best))


def data_years(provenance: dict[str, Any] | None, config: dict[str, Any] | None = None) -> float | None:
    provenance = provenance or {}
    config = config or {}
    start = provenance.get("data_start") or config.get("start")
    end = provenance.get("data_end") or config.get("end")
    if not start or not end:
        return None
    try:
        from datetime import date

        start_d = date.fromisoformat(str(start)[:10])
        end_d = date.fromisoformat(str(end)[:10])
    except ValueError:
        return None
    days = (end_d - start_d).days
    if days < 0:
        return None
    return round(days / 365.25, 2)


def rank_score(metrics: dict[str, Any], bar: dict[str, Any] | None = None) -> float | None:
    """Average R plus a regime bonus. The bonus never gates a keep."""
    rules = bar or load_bar()
    avg_r = _num(metrics.get("avg_r"))
    if avg_r is None:
        return None
    bonus = 0.0
    if metrics.get("bull_and_bear_ok"):
        bonus = float(rules.get("regime_bonus_r") or 0.0)
    return avg_r + bonus


def safety_reasons(
    metrics: dict[str, Any],
    *,
    config: dict[str, Any] | None = None,
    provenance: dict[str, Any] | None = None,
    bar: dict[str, Any] | None = None,
) -> list[str]:
    """Absolute floors. A miss here is never kept, even if expectancy is the best."""
    rules = bar or load_bar()
    config = config or {}
    provenance = provenance or {}
    reasons: list[str] = []

    dd = _num(metrics.get("max_drawdown_pct"))
    max_dd = float(rules["max_drawdown_pct"])
    if dd is None:
        reasons.append("max drawdown is missing")
    elif dd > max_dd:
        reasons.append(f"max drawdown {dd:.2f}% is worse than the {max_dd:.0f}% limit")

    boot = _num(metrics.get("bootstrap_p95_drawdown_pct"))
    if boot is None:
        reasons.append("bootstrap p95 drawdown is missing")
    elif boot > max_dd:
        reasons.append(f"bootstrap p95 drawdown {boot:.2f}% is worse than the {max_dd:.0f}% limit")

    trades = _num(metrics.get("n_trades"))
    min_trades = int(rules["min_trades"])
    if trades is None:
        reasons.append("trade count is missing")
    elif trades < min_trades:
        reasons.append(f"only {int(trades)} trades; need at least {min_trades}")

    if _num(metrics.get("avg_r")) is None:
        reasons.append("average R is missing")

    years = _num(metrics.get("data_years"))
    if years is None:
        years = data_years(provenance, config)
    min_years = float(rules.get("min_years") or 0.0)
    if years is None:
        reasons.append("data length in years is missing")
    elif years + 1e-9 < min_years:
        reasons.append(f"only {years:.2f} years of data; need at least {min_years:.1f}")

    risk = _num(config.get("max_risk_wide_gap_pct"))
    cap = float(rules["max_risk_wide_gap_pct"])
    if risk is not None and risk > cap + 1e-9:
        reasons.append(f"wide-gap risk cap {risk:.2f}% is looser than {cap:.2f}%")

    if rules.get("require_config_recorded") and not config:
        reasons.append("config was not recorded")
    if rules.get("require_data_range_recorded"):
        start = provenance.get("data_start") or config.get("start")
        end = provenance.get("data_end") or config.get("end")
        if not start or not end:
            reasons.append("data range was not recorded")
    if rules.get("require_code_version_recorded") and not provenance.get("code_version"):
        reasons.append("code version was not recorded")

    kind = str(config.get("strategy_kind") or config.get("idea_kind") or "").lower()
    exempt = {str(item).lower() for item in (rules.get("entry_split_exempt_kinds") or [])}
    force_split = bool(rules.get("require_book_match") or rules.get("force_entry_split"))
    if force_split and kind not in exempt:
        slots = _num(config.get("book_slots") if config.get("book_slots") is not None else metrics.get("book_slots"))
        lo = int(rules["book_slots_min"])
        hi = int(rules["book_slots_max"])
        if slots is None:
            reasons.append("book slot count was not recorded")
        elif not (lo <= int(slots) <= hi):
            reasons.append(f"book has {int(slots)} slots; Sam's book is {lo}-{hi} names")
        if rules.get("equal_weight") and config.get("equal_weight") is False:
            reasons.append("book is not equal-weight")
        bw = _num(config.get("entry_breakout_weight"))
        rw = _num(config.get("entry_retest_weight"))
        if bw is not None and abs(bw - float(rules["entry_breakout_weight"])) > 1e-6:
            reasons.append("entry is not the 50/50 breakout-plus-retest split")
        if rw is not None and abs(rw - float(rules["entry_retest_weight"])) > 1e-6:
            reasons.append("entry is not the 50/50 breakout-plus-retest split")
    return reasons


def score_run(
    metrics: dict[str, Any],
    *,
    config: dict[str, Any] | None = None,
    provenance: dict[str, Any] | None = None,
    bar: dict[str, Any] | None = None,
    best_expectancy: float | None = None,
    best_score: float | None = None,
) -> dict[str, Any]:
    """Return keep/fail plus the reasons. Missing metrics fail closed."""
    rules = bar or load_bar()
    reasons = safety_reasons(metrics, config=config, provenance=provenance, bar=rules)
    dd = _num(metrics.get("max_drawdown_pct"))
    max_dd = float(rules["max_drawdown_pct"])
    exp = _num(metrics.get("expectancy_pct"))
    avg_r = _num(metrics.get("avg_r"))
    pct = float(rules.get("keep_within_best_pct") or 10.0)
    metric_name = str(rules.get("keep_metric") or "avg_r")
    prior_best = best_score if best_score is not None else best_expectancy

    if not reasons and prior_best is None:
        reasons.append("first run cannot pass; best so far cannot be itself")
    elif not reasons and prior_best is not None and avg_r is not None:
        threshold = keep_threshold(prior_best, pct)
        if avg_r + 1e-12 < threshold:
            reasons.append(
                f"average R {avg_r:.2f} is more than {pct:.0f}% behind the best "
                f"{prior_best:.2f}R for this strategy"
            )

    passed = not reasons
    return {
        "passed": passed,
        "safety_ok": not safety_reasons(metrics, config=config, provenance=provenance, bar=rules),
        "reasons": reasons,
        "bar_version": rules.get("version"),
        "keep_metric": metric_name,
        "keep_within_best_pct": pct,
        "best_expectancy": prior_best,
        "best_score": prior_best,
        "avg_r": avg_r,
        "expectancy_pct": exp,
        "max_drawdown_pct": dd,
        "drawdown_limit_pct": max_dd,
        "drawdown_ok": dd is not None and dd <= max_dd,
        "data_years": data_years(provenance, config),
        "rank_score": rank_score(metrics, rules),
        "regime_bonus": bool(metrics.get("bull_and_bear_ok")),
    }
