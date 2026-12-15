"""Read-only catalyst-call scorecard.

The main number is the mean excess return over SPY across the 20 sessions
after each event. That mean is a first read only once 24 calls have resolved.
This module does not fetch prices, place orders, or change a scan.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

FIRST_READ_RESOLVED = 24
WINDOW_SESSIONS = 20

_CALL_KEYS = ("calls", "journal", "entries")


def cumulative_return(returns: list[float]) -> float:
    """Compound a list of simple session returns."""
    wealth = 1.0
    for value in returns:
        wealth *= 1.0 + float(value)
    return wealth - 1.0


def excess_over_spy(stock_returns: list[float], spy_returns: list[float]) -> float | None:
    """Stock cumulative return minus SPY cumulative return over the first 20 sessions.

    Fewer than 20 paired sessions is unresolved. Extra sessions are ignored.
    """
    paired = min(len(stock_returns), len(spy_returns))
    if paired < WINDOW_SESSIONS:
        return None
    stock = [float(value) for value in stock_returns[:WINDOW_SESSIONS]]
    spy = [float(value) for value in spy_returns[:WINDOW_SESSIONS]]
    return cumulative_return(stock) - cumulative_return(spy)


def _skill_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def _safe_json_path(path: Path) -> bool:
    name = path.name.lower()
    if name.startswith(".env"):
        return False
    return path.suffix.lower() == ".json"


def candidate_paths(skill_dir: Path | None = None) -> list[Path]:
    root = skill_dir or _skill_dir()
    paths: list[Path] = []
    configured = os.environ.get("CATALYST_SCORECARD_PATH", "").strip()
    if configured:
        paths.append(Path(configured))
    paths.extend(
        [
            root / "data" / "catalyst_scorecard.json",
            root / "data" / "catalyst_journal.json",
            root.parent / "Brain" / "catalyst-scorecard.json",
            root.parent / "Brain" / "catalyst-journal.json",
        ]
    )
    return paths


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        if number != number or number in (float("inf"), float("-inf")):
            return None
        return number
    return None


def _returns(value: Any) -> list[float]:
    if not isinstance(value, list):
        return []
    out: list[float] = []
    for item in value:
        number = _number(item)
        if number is None:
            return []
        out.append(number)
    return out


def _text(row: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = row.get(key)
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return ""


def normalize_call(row: dict[str, Any]) -> dict[str, Any]:
    stock = _returns(row.get("stock_returns") or row.get("name_returns"))
    spy = _returns(row.get("spy_returns"))
    computed = excess_over_spy(stock, spy) if stock and spy else None
    if "sessions_observed" in row:
        sessions = _number(row.get("sessions_observed"))
    else:
        sessions = _number(row.get("sessions"))
    excess: float | None
    if computed is not None:
        excess = computed
        observed = WINDOW_SESSIONS
    else:
        if "excess_return_20d" in row:
            excess = _number(row.get("excess_return_20d"))
        elif "excess_return" in row:
            excess = _number(row.get("excess_return"))
        else:
            excess = _number(row.get("excess"))
        if sessions is not None:
            observed = int(sessions)
        elif excess is not None:
            observed = WINDOW_SESSIONS
        else:
            observed = 0
    explicit_unresolved = row.get("resolved") is False
    resolved = not explicit_unresolved and excess is not None and observed >= WINDOW_SESSIONS
    return {
        "ticker": _text(row, "ticker", "symbol").upper(),
        "event_date": _text(row, "event_date", "date", "as_of"),
        "event": _text(row, "event", "catalyst", "note") or "catalyst",
        "call": _text(row, "call", "side"),
        "excess_return_20d": excess if resolved else None,
        "sessions": observed if observed else 0,
        "resolved": resolved,
    }


def _rows_from_payload(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        for key in _CALL_KEYS:
            value = payload.get(key)
            if isinstance(value, list):
                return [row for row in value if isinstance(row, dict)]
    return []


def _empty(source: str | None = None) -> dict[str, Any]:
    return {
        "empty": True,
        "error": "",
        "source": source,
        "call_count": 0,
        "resolved_count": 0,
        "first_read_at": FIRST_READ_RESOLVED,
        "window_sessions": WINDOW_SESSIONS,
        "ready": False,
        "mean_excess_return_20d": None,
        "calls": [],
    }


def summarize_calls(rows: list[dict[str, Any]], source: str | None = None) -> dict[str, Any]:
    calls = [normalize_call(row) for row in rows]
    calls = [row for row in calls if row["ticker"] or row["event_date"]]
    resolved = [row for row in calls if row["resolved"] and row["excess_return_20d"] is not None]
    ready = len(resolved) >= FIRST_READ_RESOLVED
    mean = None
    if ready:
        mean = sum(float(row["excess_return_20d"]) for row in resolved) / len(resolved)
    return {
        "empty": len(calls) == 0,
        "error": "",
        "source": source,
        "call_count": len(calls),
        "resolved_count": len(resolved),
        "first_read_at": FIRST_READ_RESOLVED,
        "window_sessions": WINDOW_SESSIONS,
        "ready": ready,
        "mean_excess_return_20d": mean,
        "calls": calls,
    }


def load_scorecard(skill_dir: Path | None = None) -> dict[str, Any]:
    """Load the first usable journal. Missing files are an empty scorecard."""
    root = skill_dir or _skill_dir()
    configured = os.environ.get("CATALYST_SCORECARD_PATH", "").strip()
    paths = candidate_paths(root)
    if configured:
        chosen = paths[0]
        if not _safe_json_path(chosen):
            payload = _empty()
            payload["empty"] = False
            payload["error"] = "Catalyst scorecard path must be a JSON file."
            return payload
        if not chosen.is_file():
            payload = _empty(str(chosen))
            payload["empty"] = False
            payload["error"] = "Catalyst scorecard file was set but is not there."
            return payload
        return _read_file(chosen)
    for path in paths:
        if not _safe_json_path(path) or not path.is_file():
            continue
        return _read_file(path)
    return _empty()


def _read_file(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        result = _empty(path.name)
        result["empty"] = False
        result["error"] = f"Could not read {path.name}."
        return result
    summary = summarize_calls(_rows_from_payload(payload), source=path.name)
    return summary
