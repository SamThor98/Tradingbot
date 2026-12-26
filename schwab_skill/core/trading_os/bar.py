"""Load the keep/purge bar and score one run against it."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.trading_os.paths import SKILL_DIR

BAR_PATH = SKILL_DIR / "os_bar.json"

_DEFAULTS: dict[str, Any] = {
    "version": 1,
    "max_drawdown_pct": 30.0,
    "book_slots": 5,
    "book_slots_min": 4,
    "book_slots_max": 6,
    "equal_weight": True,
    "entry_breakout_weight": 0.5,
    "entry_retest_weight": 0.5,
    "retest_band_pct": 3.0,
    "max_risk_wide_gap_pct": 2.0,
    "min_trades": 12,
    "min_profit_factor": 1.2,
    "min_expectancy_pct": 0.0,
    "min_win_rate_pct": 35.0,
    "require_config_recorded": True,
    "require_data_range_recorded": True,
    "require_code_version_recorded": True,
    "require_book_match": True,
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


def score_run(
    metrics: dict[str, Any],
    *,
    config: dict[str, Any] | None = None,
    provenance: dict[str, Any] | None = None,
    bar: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return pass/fail plus the reasons. Missing metrics fail closed."""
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

    trades = _num(metrics.get("n_trades"))
    min_trades = int(rules["min_trades"])
    if trades is None:
        reasons.append("trade count is missing")
    elif trades < min_trades:
        reasons.append(f"only {int(trades)} trades; need at least {min_trades}")

    pf = _num(metrics.get("profit_factor"))
    min_pf = float(rules["min_profit_factor"])
    if metrics.get("no_losing_trades") and _num(metrics.get("n_trades")):
        pass
    elif pf is None:
        reasons.append("profit factor is missing")
    elif pf < min_pf:
        reasons.append(f"profit factor {pf:.2f} is below {min_pf:.2f}")

    exp = _num(metrics.get("expectancy_pct"))
    min_exp = float(rules["min_expectancy_pct"])
    if exp is None:
        reasons.append("expectancy is missing")
    elif exp < min_exp:
        reasons.append(f"expectancy {exp:.2f}% is below {min_exp:.2f}%")

    win = _num(metrics.get("win_rate_pct"))
    min_win = float(rules["min_win_rate_pct"])
    if win is None:
        reasons.append("win rate is missing")
    elif win < min_win:
        reasons.append(f"win rate {win:.1f}% is below {min_win:.1f}%")

    if rules.get("require_config_recorded") and not config:
        reasons.append("config was not recorded")
    if rules.get("require_data_range_recorded"):
        start = provenance.get("data_start") or config.get("start")
        end = provenance.get("data_end") or config.get("end")
        if not start or not end:
            reasons.append("data range was not recorded")
    if rules.get("require_code_version_recorded") and not provenance.get("code_version"):
        reasons.append("code version was not recorded")

    if rules.get("require_book_match"):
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
        risk = _num(config.get("max_risk_wide_gap_pct"))
        cap = float(rules["max_risk_wide_gap_pct"])
        if risk is not None and risk > cap + 1e-9:
            reasons.append(f"wide-gap risk cap {risk:.2f}% is looser than {cap:.2f}%")

    passed = not reasons
    return {
        "passed": passed,
        "reasons": reasons,
        "bar_version": rules.get("version"),
        "max_drawdown_pct": dd,
        "drawdown_limit_pct": max_dd,
        "drawdown_ok": dd is not None and dd <= max_dd,
    }
