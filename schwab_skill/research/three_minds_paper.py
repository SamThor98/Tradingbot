"""Forward paper record for the locked three-minds book (research only).

No orders, no broker calls. The forward window starts on FORWARD_START, the first
session after the scored holdout ended (last bar 2026-12-18). Rules are the locked
``ThreeMindsSpec`` and the v2 exit, unchanged.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

FORWARD_START = date(2026, 12, 21)
METHODOLOGY_VERSION = "clean_replay_v1"
FILL_MODEL = "next_open_entry_gap_open_else_next_open"
LAST_SCORED_BAR = date(2026, 12, 18)
SNAPSHOT_NAME = "three_minds_paper.json"


def snapshot_path(skill_dir: Path) -> Path:
    return skill_dir / "research" / "out" / SNAPSHOT_NAME


def empty_snapshot(*, last_bar: date | None, reason: str) -> dict[str, Any]:
    return {
        "status": "waiting",
        "reason": reason,
        "forward_start": FORWARD_START.isoformat(),
        "last_scored_bar": LAST_SCORED_BAR.isoformat(),
        "last_bar": last_bar.isoformat() if last_bar else None,
        "rules": "locked three_minds, v2 exit, 15 bps per side",
        "methodology_version": METHODOLOGY_VERSION,
        "fill_model": FILL_MODEL,
        "score_path": "scripts.run_three_minds.score -> paper_book_clean_replay.run_clean_replay",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "n_closed": 0,
        "expectancy_r": None,
        "profit_factor": None,
        "net_r": 0.0,
        "open_positions": [],
        "signals": [],
        "trades": [],
    }


def write_snapshot(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def read_snapshot(path: Path) -> dict[str, Any]:
    if not path.exists():
        return empty_snapshot(last_bar=None, reason="No forward paper snapshot yet. Run the updater after the close.")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        return empty_snapshot(last_bar=None, reason="Paper snapshot was not an object.")
    closed = payload.get("n_closed")
    pf = payload.get("profit_factor")
    closed_n = _as_float(closed)
    pf_n = _as_float(pf)
    empty_book = closed_n == 0.0
    missing_count = closed is None
    if empty_book and pf_n == 0.0:
        payload = dict(payload)
        payload["profit_factor"] = None
        payload["profit_factor_status"] = "unavailable"
        payload["profit_factor_note"] = "Empty book is not a profit factor."
    elif missing_count and pf_n == 0.0:
        payload = dict(payload)
        payload["profit_factor"] = 0.0
        payload["profit_factor_status"] = "ambiguous"
        payload["profit_factor_note"] = (
            "Historical zero without a closed-trade count cannot be classified as empty or all-losing."
        )
    elif closed_n is not None and closed_n > 0.0 and pf_n == 0.0:
        payload = dict(payload)
        payload["profit_factor"] = 0.0
        payload["profit_factor_status"] = "zero"
    elif pf is None:
        payload = dict(payload)
        payload.setdefault("profit_factor_status", "unavailable")
    return payload


def _as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    return number
