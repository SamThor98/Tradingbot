"""Filesystem layout for TradingBot OS run folders."""

from __future__ import annotations

import os
import re
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2]
_SAFE = re.compile(r"[^a-zA-Z0-9._-]+")


def strategies_root(skill_dir: Path | None = None) -> Path:
    override = (os.getenv("OS_STRATEGIES_DIR") or "").strip()
    if override:
        return Path(override)
    return (skill_dir or SKILL_DIR) / "strategies"


def purge_root(skill_dir: Path | None = None) -> Path:
    return strategies_root(skill_dir) / "_purge"


def loop_dir(skill_dir: Path | None = None) -> Path:
    return strategies_root(skill_dir) / "_loop"


def safe_slug(value: str, fallback: str = "unnamed") -> str:
    text = _SAFE.sub("-", (value or "").strip()).strip("-._")
    return text[:80] or fallback


def run_folder(
    strategy: str,
    run_date: str,
    run_id: str,
    *,
    skill_dir: Path | None = None,
    purged: bool = False,
) -> Path:
    root = purge_root(skill_dir) if purged else strategies_root(skill_dir)
    return root / safe_slug(strategy) / f"{run_date}_{safe_slug(run_id)}"
