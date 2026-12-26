"""Fresh strategy ideas for the research loop. Tweaks wait until an idea beats the legacy winner."""

from __future__ import annotations

from typing import Any

from core.trading_os.sam_replay import SamReplaySpec

THEMES = ("tokenization", "cybersecurity", "defense", "government_news")

# Each idea changes entry, exit, universe, or filter. None of them loosen the risk floors.
IDEA_FAMILIES: tuple[dict[str, Any], ...] = (
    {
        "strategy": "idea_breakout_only",
        "theme": "tokenization",
        "entry_mode": "breakout_only",
        "exit_mode": "weekly_10w",
        "entry_filter": "none",
        "hypothesis": "Buy the breakout in full and skip the retest add.",
    },
    {
        "strategy": "idea_retest_only",
        "theme": "cybersecurity",
        "entry_mode": "retest_only",
        "exit_mode": "weekly_10w",
        "entry_filter": "none",
        "hypothesis": "Wait for the retest and skip the first breakout fill.",
    },
    {
        "strategy": "idea_sma10_pullback",
        "theme": "defense",
        "entry_mode": "sma10_pullback",
        "exit_mode": "weekly_10w",
        "entry_filter": "weekly_above_30w",
        "hypothesis": "Buy a pullback to the 10-week SMA while the weekly close holds the 30-week SMA.",
    },
    {
        "strategy": "idea_exit_30w",
        "theme": "tokenization",
        "entry_mode": "breakout_retest",
        "exit_mode": "weekly_30w",
        "entry_filter": "none",
        "hypothesis": "Keep the 50/50 entry and exit on a weekly close below the 30-week SMA.",
    },
    {
        "strategy": "idea_pivot_fail_exit",
        "theme": "government_news",
        "entry_mode": "breakout_retest",
        "exit_mode": "pivot_fail",
        "entry_filter": "weekly_above_30w",
        "hypothesis": "Exit when price closes back under the breakout pivot.",
        "strategy_kind": "event",
    },
    {
        "strategy": "idea_stage_filter_cyber",
        "theme": "cybersecurity",
        "entry_mode": "breakout_retest",
        "exit_mode": "weekly_10w",
        "entry_filter": "weekly_above_30w",
        "hypothesis": "Same entry and exit, but only when the weekly close is above the 30-week SMA.",
    },
)


def idea_spec(family: dict[str, Any]) -> dict[str, Any]:
    spec = SamReplaySpec(
        name=str(family["strategy"]),
        theme=str(family["theme"]),
        entry_mode=str(family["entry_mode"]),
        exit_mode=str(family["exit_mode"]),
        entry_filter=str(family["entry_filter"]),
        idea_id=str(family["strategy"]),
        max_risk_wide_gap_pct=2.0,
    )
    payload = spec.to_config()
    payload["hypothesis"] = family["hypothesis"]
    payload["idea_kind"] = "new"
    payload["start"] = "2018-01-01"
    return payload


def legacy_spec(theme: str = "tokenization") -> dict[str, Any]:
    spec = SamReplaySpec(theme=theme, idea_id="legacy_breakout_retest")
    payload = spec.to_config()
    payload["hypothesis"] = "Legacy Sam breakout-plus-retest book."
    payload["idea_kind"] = "legacy"
    payload["start"] = "2018-01-01"
    return payload


def seed_jobs() -> list[dict[str, Any]]:
    jobs = [{"strategy": "sam_breakout_retest", "spec": legacy_spec()}]
    for family in IDEA_FAMILIES:
        jobs.append({"strategy": family["strategy"], "spec": idea_spec(family)})
    return jobs
