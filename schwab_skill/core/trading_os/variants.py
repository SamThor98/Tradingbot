"""One-change variants of Sam's breakout-plus-retest book."""

from __future__ import annotations

from typing import Any

from core.trading_os.sam_replay import SamReplaySpec

THEMES = ("tokenization", "cybersecurity", "defense", "government_news")


def baseline_spec(theme: str = "tokenization") -> dict[str, Any]:
    spec = SamReplaySpec(theme=theme)
    return spec.to_config()


def seed_jobs() -> list[dict[str, Any]]:
    jobs = []
    for theme in THEMES:
        jobs.append({"strategy": "sam_breakout_retest", "spec": baseline_spec(theme)})
    return jobs


def next_variants(parent: dict[str, Any], score: dict[str, Any]) -> list[dict[str, Any]]:
    """Propose a few one-factor children. Never mutates live trading config."""
    base = dict(parent)
    children: list[dict[str, Any]] = []
    band = float(base.get("retest_band") or 0.03)
    slots = int(base.get("book_slots") or 5)
    risk = float(base.get("max_risk_wide_gap_pct") or 2.0)
    base_days = int(base.get("base_days") or 63)

    ideas = [
        {**base, "retest_band": 0.025, "retest_band_pct": 2.5, "hypothesis": "tighter retest"},
        {**base, "retest_band": 0.035, "retest_band_pct": 3.5, "hypothesis": "looser retest"},
        {**base, "book_slots": 4, "hypothesis": "four-slot book"},
        {**base, "book_slots": 6, "hypothesis": "six-slot book"},
        {**base, "max_risk_wide_gap_pct": 1.5, "hypothesis": "tighter wide-gap cap"},
        {**base, "base_days": 50, "hypothesis": "shorter base"},
        {**base, "base_days": 80, "hypothesis": "longer base"},
    ]
    # Prefer the change that matches the miss.
    reasons = " ".join(score.get("reasons") or [])
    if "drawdown" in reasons:
        ideas = [ideas[4], ideas[2], ideas[0]] + ideas
    elif "trade" in reasons:
        ideas = [ideas[1], ideas[3], ideas[6]] + ideas

    seen = {fingerprint_key(base)}
    for idea in ideas:
        key = fingerprint_key(idea)
        if key in seen:
            continue
        if int(idea.get("book_slots") or slots) not in (4, 5, 6):
            continue
        if float(idea.get("max_risk_wide_gap_pct") or risk) > 2.0:
            continue
        if abs(float(idea.get("retest_band") or band) - band) > 0.02 and idea.get("hypothesis") not in {
            "tighter retest",
            "looser retest",
        }:
            continue
        seen.add(key)
        children.append(idea)
        if len(children) >= 3:
            break
    _ = base_days
    return children


def fingerprint_key(spec: dict[str, Any]) -> str:
    keys = (
        "theme",
        "base_days",
        "retest_band",
        "book_slots",
        "max_risk_wide_gap_pct",
        "entry_breakout_weight",
        "entry_retest_weight",
    )
    return "|".join(str(spec.get(k)) for k in keys)


def spec_from_dict(raw: dict[str, Any]) -> SamReplaySpec:
    allowed = {field.name for field in SamReplaySpec.__dataclass_fields__.values()}
    payload = {k: v for k, v in raw.items() if k in allowed}
    return SamReplaySpec(**payload)
