"""Operator replies for a conviction-paper alert. No orders and no model calls.

✅ keeps or sets a story so a running-near-highs name can become a paper entry.
✏️ stores the one-line story. ❌ mutes the ticker.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from core.conviction_paper import _clean_symbol, empty_book, load_book, save_book, stories_path

_TICKER = re.compile(r"^[A-Za-z][A-Za-z0-9.\-]{0,9}$")
_STORY_CMD = re.compile(r"^/story\s+([A-Za-z][A-Za-z0-9.\-]{0,9})\s+(.+)$", re.IGNORECASE)


def parse_conviction_feedback(text: str, ticker_hint: str | None = None) -> dict[str, str] | None:
    """Parse a reply, reaction label, or `/story` command. None if it is not one."""
    raw = str(text or "").strip()
    if not raw:
        return None
    hinted = _clean_symbol(ticker_hint or "")
    command = _STORY_CMD.match(raw)
    if command:
        ticker = _clean_symbol(command.group(1))
        rest = command.group(2).strip()
        if ticker is None or not rest:
            return None
        lowered = rest.lower()
        if lowered in {"ok", "pass"}:
            return {"ticker": ticker, "action": "ok" if lowered == "ok" else "pass", "text": ""}
        return {"ticker": ticker, "action": "story", "text": rest}
    action = None
    rest = raw
    for emoji, name in (("✅", "ok"), ("❌", "pass"), ("✏️", "story")):
        if raw.startswith(emoji):
            action = name
            rest = raw[len(emoji) :].strip()
            break
    if action is None:
        return None
    ticker = hinted
    extra = rest
    if rest:
        first, _, tail = rest.partition(" ")
        if _TICKER.match(first):
            parsed = _clean_symbol(first)
            if parsed:
                ticker = parsed
                extra = tail.strip()
    if ticker is None:
        return None
    if action == "story" and not extra:
        return None
    return {"ticker": ticker, "action": action, "text": extra}


def ticker_from_alert_text(text: str) -> str | None:
    """First ticker on a paper alert field, such as ``ATEX · PAPER entry``."""
    for line in str(text or "").splitlines():
        head = line.split("·", 1)[0].strip()
        ticker = _clean_symbol(head)
        if ticker and ("PAPER" in line.upper() or "chart only" in line.lower()):
            return ticker
    match = re.search(r"\b([A-Z][A-Z0-9.\-]{0,9})\s+·\s+(?:PAPER entry|chart only)\b", text or "")
    if match:
        return _clean_symbol(match.group(1))
    return None


def _read_raw_stories(skill_dir: Path) -> dict[str, Any]:
    path = stories_path(skill_dir)
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _write_raw_stories(skill_dir: Path, payload: dict[str, Any]) -> None:
    path = stories_path(skill_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True))
    tmp.replace(path)


def _story_text(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        story = value.get("story")
        return story.strip() if isinstance(story, str) else ""
    return ""


def _as_object(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return dict(value)
    text = value.strip() if isinstance(value, str) else ""
    body: dict[str, Any] = {}
    if text:
        body["story"] = text
    return body


def apply_conviction_feedback(
    skill_dir: Path | str,
    ticker: str,
    action: str,
    text: str = "",
    *,
    today: date | None = None,
    mute_days: int | None = None,
) -> str:
    """Write a story or a mute. Returns the operator-facing note."""
    root = Path(skill_dir)
    symbol = _clean_symbol(ticker)
    if symbol is None:
        return "Not a ticker."
    kind = str(action or "").strip().lower()
    day = today or date.today()
    if kind == "pass":
        days = 30 if mute_days is None else int(mute_days)
        try:
            book = load_book(root)
        except (OSError, json.JSONDecodeError, ValueError):
            book = empty_book()
        muted = [item for item in book.get("muted") or [] if item.get("symbol") != symbol]
        muted.append({"symbol": symbol, "until": (day + timedelta(days=days)).isoformat()})
        book["muted"] = muted
        save_book(root, book)
        return f"PAPER mute {symbol} until {muted[-1]['until']}. Not an order."
    if kind not in {"ok", "story"}:
        return "Use ok, pass, or a one-line story."
    payload = _read_raw_stories(root)
    current = _as_object(payload.get(symbol))
    if kind == "story":
        story = str(text or "").strip()
        if not story:
            return "A one-line story is required."
        current["story"] = story
    else:
        existing = _story_text(payload.get(symbol))
        if not existing or existing.casefold() == "sam to confirm":
            current["story"] = "story holds"
        else:
            current["story"] = existing
    payload[symbol] = current
    _write_raw_stories(root, payload)
    return f"PAPER story saved for {symbol}: {current['story']}. Not an order."


def handle_conviction_text(
    skill_dir: Path | str,
    text: str,
    *,
    ticker_hint: str | None = None,
    today: date | None = None,
    mute_days: int | None = None,
) -> str | None:
    parsed = parse_conviction_feedback(text, ticker_hint)
    if parsed is None:
        return None
    return apply_conviction_feedback(
        skill_dir,
        parsed["ticker"],
        parsed["action"],
        parsed.get("text") or "",
        today=today,
        mute_days=mute_days,
    )
