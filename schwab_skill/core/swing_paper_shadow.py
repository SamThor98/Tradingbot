"""One pre-registered 12-1 shadow for the swing paper book.

The live ranking is not changed. This module does not send Discord and does
not place, size, or route an order. The only momentum window is 252 sessions
ago to 21 sessions ago. Do not add other lookbacks here.
"""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any

import pandas as pd

from core.swing_paper import (
    MAX_NAMES_CAP,
    RANKING_ID,
    _asof_timestamp,
    _position_from_read,
    empty_book,
    normalize_bars,
    walk_position,
)

LOG = logging.getLogger(__name__)

# The only registered test. 12-1 is the close 21 sessions ago over the close 252 sessions ago.
MOMENTUM_12_1_START = 252
MOMENTUM_12_1_END = 21
SHADOW_TEST_ID = "swing_12_1_tiebreak_v1"
SHADOW_RANKING_ID = "base_range_asc,mom_12_1_desc_else_rs_126_desc,symbol_asc"
LOG_KEEP = 200


def rule_fingerprint() -> dict[str, Any]:
    return {
        "test_id": SHADOW_TEST_ID,
        "only_test": True,
        "start_sessions": MOMENTUM_12_1_START,
        "end_sessions": MOMENTUM_12_1_END,
        "definition": "close_21_sessions_ago / close_252_sessions_ago - 1",
        "ranking_id": SHADOW_RANKING_ID,
        "primary_key": "base_range_asc",
        "live_ranking_id": RANKING_ID,
        "fallback": "rs_126_desc",
        "alerts": "log_only",
        "open_cap": "same_as_live_swing",
        "side": "long",
    }


def shadow_book_path(skill_dir: Path | str) -> Path:
    return Path(skill_dir) / ".swing_paper_shadow_book.json"


def shadow_log_path(skill_dir: Path | str) -> Path:
    return Path(skill_dir) / ".swing_paper_shadow_log.json"


def momentum_12_1(close: pd.Series) -> float | None:
    """Return from 252 trading days ago to 21 trading days ago.

    ``close[t-21] / close[t-252] - 1``. The most recent 21 sessions are left out.
    Missing history returns None so the caller can fall back to the live secondary key.
    """
    if len(close) <= MOMENTUM_12_1_START:
        return None
    start = float(close.iloc[-1 - MOMENTUM_12_1_START])
    end = float(close.iloc[-1 - MOMENTUM_12_1_END])
    if start <= 0 or end <= 0 or not math.isfinite(start) or not math.isfinite(end):
        return None
    return end / start - 1.0


def annotate_momentum_12_1(
    reads: list[dict[str, Any]],
    bars_by_symbol: dict[str, pd.DataFrame],
    asof: Any,
) -> list[dict[str, Any]]:
    """Copy reads and attach 12-1. Does not change qualification or the live rank."""
    annotated: list[dict[str, Any]] = []
    for read in reads:
        row = dict(read)
        row["momentum_12_1"] = None
        row["momentum_12_1_fallback"] = False
        if not row.get("qualified"):
            annotated.append(row)
            continue
        frame = normalize_bars(bars_by_symbol.get(str(row.get("symbol") or "")))
        value = None
        if frame is not None:
            stamp = _asof_timestamp(asof, frame)
            window = frame.loc[:stamp]
            if not window.empty:
                value = momentum_12_1(window["close"].astype(float))
        row["momentum_12_1"] = value
        row["momentum_12_1_fallback"] = value is None
        annotated.append(row)
    return annotated


def rank_shadow_qualifiers(reads: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Same primary key as the live book. 12-1 replaces the 126-day return when it exists."""
    qualified = [read for read in reads if read.get("qualified")]

    def _key(read: dict[str, Any]) -> tuple[float, float, str]:
        mom = read.get("momentum_12_1")
        if mom is None:
            secondary = -float(read.get("relative_strength") or 0.0)
        else:
            secondary = -float(mom)
        return (float(read.get("base_range") or 0.0), secondary, str(read.get("symbol") or ""))

    qualified.sort(key=_key)
    return qualified


def _load_shadow_book(skill_dir: Path | str) -> dict[str, Any] | None:
    path = shadow_book_path(skill_dir)
    if not path.exists():
        return empty_book()
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Swing paper shadow book unreadable, leaving it untouched: %s", exc)
        return None
    if not isinstance(payload, dict):
        LOG.warning("Swing paper shadow book is not an object, leaving it untouched")
        return None
    payload.setdefault("positions", [])
    return payload


def _save_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True))
    tmp.replace(path)


def shadow_open_symbols(skill_dir: Path | str) -> list[str]:
    """Open shadow names, so a Friday pass can still read their prices. Fail soft."""
    from core.swing_paper import _clean_symbol

    loaded = _load_shadow_book(skill_dir)
    if loaded is None:
        return []
    symbols: list[str] = []
    for pos in loaded.get("positions") or []:
        if not isinstance(pos, dict) or pos.get("closed_date"):
            continue
        symbol = _clean_symbol(str(pos.get("symbol") or ""))
        if symbol and symbol not in symbols:
            symbols.append(symbol)
    return symbols


def update_shadow_book(
    book: dict[str, Any] | None,
    bars_by_symbol: dict[str, pd.DataFrame],
    reads: list[dict[str, Any]],
    *,
    asof: Any,
    max_names: int,
) -> dict[str, Any]:
    """Walk the shadow book and open up to the live cap. Does not send Discord."""
    state = empty_book()
    if isinstance(book, dict):
        state["positions"] = [dict(pos) for pos in book.get("positions") or [] if isinstance(pos, dict)]

    events: list[dict[str, Any]] = []
    for index, pos in enumerate(state["positions"]):
        if pos.get("closed_date"):
            continue
        symbol = str(pos.get("symbol") or "")
        bars = bars_by_symbol.get(symbol)
        if bars is None:
            continue
        updated, walked = walk_position(pos, bars, asof)
        state["positions"][index] = updated
        events.extend(walked)

    annotated = annotate_momentum_12_1(reads, bars_by_symbol, asof)
    ranked = rank_shadow_qualifiers(annotated)
    open_symbols = {
        str(pos.get("symbol"))
        for pos in state["positions"]
        if not pos.get("closed_date") and int(pos.get("shares_remaining") or 0) > 0
    }
    exited_now = {str(event.get("symbol")) for event in events if event.get("kind") != "partial"}
    cap = max(1, min(MAX_NAMES_CAP, int(max_names)))
    picks: list[dict[str, Any]] = []
    for read in ranked:
        symbol = str(read.get("symbol") or "")
        if symbol in open_symbols or symbol in exited_now:
            continue
        if read.get("close") is None or read.get("asof") is None:
            continue
        position = _position_from_read(read)
        position["momentum_12_1"] = read.get("momentum_12_1")
        position["momentum_12_1_fallback"] = bool(read.get("momentum_12_1_fallback"))
        position["rank_book"] = "swing_shadow"
        state["positions"].append(position)
        open_symbols.add(symbol)
        picks.append(read)
        if len(picks) >= cap:
            break

    fallbacks = [
        str(read.get("symbol"))
        for read in annotated
        if read.get("qualified") and read.get("momentum_12_1_fallback") and read.get("symbol")
    ]
    return {
        "book": state,
        "picks": [str(read.get("symbol")) for read in picks],
        "ranked": [str(read.get("symbol")) for read in ranked],
        "fallbacks": fallbacks,
        "events": events,
        "open_cap": cap,
    }


def _append_log(skill_dir: Path | str, row: dict[str, Any]) -> None:
    path = shadow_log_path(skill_dir)
    payload: dict[str, Any] = {"version": 1, "passes": []}
    if path.exists():
        try:
            loaded = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            LOG.warning("Swing paper shadow log unreadable, starting a new log: %s", exc)
            loaded = None
        if isinstance(loaded, dict) and isinstance(loaded.get("passes"), list):
            payload = loaded
    passes = [item for item in payload.get("passes") or [] if isinstance(item, dict)]
    passes.append(row)
    payload = {"version": 1, "passes": passes[-LOG_KEEP:]}
    _save_json(path, payload)


def commit_swing_shadow(
    skill_dir: Path | str,
    bars_by_symbol: dict[str, pd.DataFrame],
    live_result: dict[str, Any],
    *,
    max_names: int,
) -> dict[str, Any]:
    """Persist the shadow book, a compare log, and the honest ledger. Log only."""
    try:
        from core.paper_book_lock import warn_book_drift

        warn_book_drift("swing_shadow")
    except Exception as exc:
        LOG.warning("Swing paper shadow rule lock check failed: %s", exc)

    loaded = _load_shadow_book(skill_dir)
    if loaded is None:
        return {"ok": False, "reason": "shadow book unreadable"}
    updated = update_shadow_book(
        loaded,
        bars_by_symbol,
        list(live_result.get("reads") or []),
        asof=live_result.get("asof"),
        max_names=max_names,
    )
    _save_json(shadow_book_path(skill_dir), updated["book"])
    row = {
        "asof": live_result.get("asof"),
        "live_picks": list(live_result.get("paper_entries") or []),
        "shadow_picks": list(updated.get("picks") or []),
        "live_ranked": list(live_result.get("ranked") or []),
        "shadow_ranked": list(updated.get("ranked") or []),
        "fallbacks": list(updated.get("fallbacks") or []),
        "open_cap": updated.get("open_cap"),
        "discord": False,
        "test_id": SHADOW_TEST_ID,
    }
    _append_log(skill_dir, row)
    try:
        from core.paper_book_ledger import record_book

        record_book(skill_dir, "swing_shadow", updated["book"], bars_by_symbol, live_result.get("asof"))
    except Exception as exc:
        LOG.warning("Swing paper shadow ledger failed: %s", exc)
    LOG.info(
        "Swing paper 12-1 shadow: asof=%s live=%s shadow=%s fallbacks=%s",
        row["asof"],
        row["live_picks"],
        row["shadow_picks"],
        row["fallbacks"],
    )
    return {"ok": True, **row}
