"""Read-only catalyst-call scorecard.

The main number is the mean excess return over SPY across the 20 sessions
after each event. That mean is a first read only once 24 calls have resolved.
CSV journals also report a Brier score on resolved bullish odds. Theme-watch
rows are listed separately and never enter the score. Optional pillar scores,
Sam confidence, and Pillar 1 sub-item marks default to empty on older files.
This module does not fetch prices, place orders, or change a scan.
"""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
from typing import Any

from core.catalyst_tiers import (
    PILLAR4_CSV_KEY,
    PILLAR4_LEGACY_CSV_KEYS,
    classify_catalyst_tier,
)

FIRST_READ_RESOLVED = 24
WINDOW_SESSIONS = 20
BRIER_COIN_FLIP = 0.25
THEME_WATCH = "theme_watch"

_CALL_KEYS = ("calls", "journal", "entries")
_TRUE_TOKENS = frozenset({"true", "1", "yes", "y", "t"})
_FALSE_TOKENS = frozenset({"false", "0", "no", "n", "f"})
_JOURNAL_SUFFIXES = frozenset({".json", ".csv"})
_CONFIDENCE_WORDS = frozenset({"low", "medium", "high"})
_PILLAR_HIGH_MIN = 4.0
_PILLAR_SCORE_MAX = 5.0
_PILLAR_KEYS = (
    "pillar_capital_flows",
    "pillar_price_action",
    "pillar_catalyst_significance",
    PILLAR4_CSV_KEY,
)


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


def _safe_journal_path(path: Path) -> bool:
    parts = [part.lower() for part in path.parts]
    if any(part.startswith(".env") or part in {".secrets", "secrets"} for part in parts):
        return False
    name = path.name.lower()
    if name.startswith(".env") or "secret" in name:
        return False
    return path.suffix.lower() in _JOURNAL_SUFFIXES


def candidate_paths(skill_dir: Path | None = None) -> list[Path]:
    root = skill_dir or _skill_dir()
    paths: list[Path] = []
    csv_configured = os.environ.get("CATALYST_JOURNAL_CSV_PATH", "").strip()
    if csv_configured:
        paths.append(Path(csv_configured))
    configured = os.environ.get("CATALYST_SCORECARD_PATH", "").strip()
    if configured:
        paths.append(Path(configured))
    paths.extend(
        [
            root / "data" / "catalyst_journal.csv",
            root / "data" / "catalyst_scorecard.json",
            root / "data" / "catalyst_journal.json",
            root.parent / "Brain" / "catalyst-scorecard.json",
            root.parent / "Brain" / "catalyst-journal.json",
            root.parent / "playbook" / "catalyst_journal.csv",
            root / "playbook" / "catalyst_journal.csv",
        ]
    )
    if skill_dir is None:
        paths.append(Path("/workspace/playbook/catalyst_journal.csv"))
    seen: set[str] = set()
    out: list[Path] = []
    for path in paths:
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        out.append(path)
    return out


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        if number != number or number in (float("inf"), float("-inf")):
            return None
        return number
    return None


def _parse_float(value: Any) -> float | None:
    parsed = _number(value)
    if parsed is not None:
        return parsed
    if isinstance(value, bool) or value is None:
        return None
    text = str(value).strip().replace("%", "").replace(",", "")
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _pct_points_to_decimal(value: Any) -> float | None:
    """CSV ``*_pct`` columns are percentage points (4.2 means 4.2%)."""
    number = _parse_float(value)
    if number is None:
        return None
    return number / 100.0


def _decimal_to_pct_points(value: float | None) -> float | None:
    if value is None:
        return None
    return float(value) * 100.0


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


def _is_theme_watch(row: dict[str, Any]) -> bool:
    return _text(row, "entry_type").lower() == THEME_WATCH


def _compact_number(number: float) -> int | float:
    if number == int(number):
        return int(number)
    return number


def _pillar_score(value: Any) -> int | float | None:
    if isinstance(value, bool) or value is None:
        return None
    number = _parse_float(value)
    if number is None:
        return None
    return _compact_number(number)


def _high_mark(number: float) -> bool:
    return _PILLAR_HIGH_MIN <= number <= _PILLAR_SCORE_MAX


def _sam_confidence(value: Any) -> tuple[int | float | str | None, bool]:
    if isinstance(value, bool) or value is None:
        return None, False
    if isinstance(value, (int, float)):
        number = _number(value)
        if number is None:
            return None, False
        return _compact_number(number), _high_mark(number)
    text = str(value).strip()
    if not text:
        return None, False
    lowered = text.lower()
    if lowered in _CONFIDENCE_WORDS:
        return lowered, lowered == "high"
    number = _parse_float(text)
    if number is None:
        return text, False
    return _compact_number(number), _high_mark(number)


def _p1_mark(value: Any) -> int | float | str | bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        number = _number(value)
        return None if number is None else _compact_number(number)
    text = str(value).strip()
    if not text:
        return None
    number = _parse_float(text)
    if number is not None:
        return _compact_number(number)
    return text


def _tier_fields(row: dict[str, Any]) -> dict[str, Any]:
    classified = classify_catalyst_tier(
        catalyst_type=_text(row, "catalyst_type") or None,
        text=_text(row, "catalyst_detail", "event", "notes", "catalyst") or None,
        explicit_tier=row.get("catalyst_tier"),
    )
    label = classified.get("short_label") if classified.get("tier") is not None else classified.get("tier_label")
    return {
        "catalyst_tier": classified.get("tier"),
        "catalyst_tier_label": label or "Unclassified",
        "dip_buy_banned": bool(classified.get("dip_buy_banned")),
        "pillar3_eligible": bool(classified.get("pillar3_eligible")),
        "counts_as_catalyst": bool(classified.get("counts_as_catalyst")),
    }


def _all_four_high(fields: dict[str, Any], *, theme_watch: bool) -> bool:
    if theme_watch:
        return False
    if fields.get("catalyst_tier") == 4:
        return False
    for key in _PILLAR_KEYS:
        score = fields.get(key)
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            return False
        if not _high_mark(float(score)):
            return False
    return bool(fields.get("high_confidence"))


def _p4_score(row: dict[str, Any]) -> int | float | None:
    primary = _pillar_score(row.get(PILLAR4_CSV_KEY))
    if primary is not None:
        return primary
    for key in PILLAR4_LEGACY_CSV_KEYS:
        legacy = _pillar_score(row.get(key))
        if legacy is not None:
            return legacy
    return None


def _pillar_fields(row: dict[str, Any], *, theme_watch: bool) -> dict[str, Any]:
    confidence, high_confidence = _sam_confidence(row.get("sam_confidence"))
    p4 = _p4_score(row)
    fields: dict[str, Any] = {
        "pillar_capital_flows": _pillar_score(row.get("pillar_capital_flows")),
        "pillar_price_action": _pillar_score(row.get("pillar_price_action")),
        "pillar_catalyst_significance": _pillar_score(row.get("pillar_catalyst_significance")),
        PILLAR4_CSV_KEY: p4,
        "pillar_quality_growth": p4,
        "sam_confidence": confidence,
        "high_confidence": high_confidence,
        "p1_heavy_up_volume": _p1_mark(row.get("p1_heavy_up_volume")),
        "p1_key_levels_eaten": _p1_mark(row.get("p1_key_levels_eaten")),
        "p1_insider_form4": _p1_mark(row.get("p1_insider_form4")),
        "p1_stock_personality": _p1_mark(row.get("p1_stock_personality")),
        **_tier_fields(row),
    }
    fields["all_four_high"] = _all_four_high(fields, theme_watch=theme_watch)
    return fields


def _empty_pillar_fields() -> dict[str, Any]:
    return {
        "pillar_capital_flows": None,
        "pillar_price_action": None,
        "pillar_catalyst_significance": None,
        PILLAR4_CSV_KEY: None,
        "pillar_quality_growth": None,
        "sam_confidence": None,
        "high_confidence": False,
        "p1_heavy_up_volume": None,
        "p1_key_levels_eaten": None,
        "p1_insider_form4": None,
        "p1_stock_personality": None,
        "all_four_high": False,
        "catalyst_tier": None,
        "catalyst_tier_label": "Unclassified",
        "dip_buy_banned": False,
        "pillar3_eligible": False,
        "counts_as_catalyst": False,
    }


def _outcome_bit(value: Any) -> float | None:
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        number = float(value)
        if number == 1.0:
            return 1.0
        if number == 0.0:
            return 0.0
        return None
    text = str(value or "").strip().lower()
    if text in _TRUE_TOKENS:
        return 1.0
    if text in _FALSE_TOKENS:
        return 0.0
    return None


def _odds_probability(value: Any) -> float | None:
    number = _parse_float(value)
    if number is None:
        return None
    if number < 0.0 or number > 100.0:
        return None
    return number / 100.0


def _looks_like_journal_row(row: dict[str, Any]) -> bool:
    keys = {str(key).strip().lower() for key in row}
    markers = {
        "entry_id",
        "entry_type",
        "odds_bullish_pct",
        "excess_20d_vs_spy_pct",
        "ret_20d_pct",
        "outcome_bullish",
        "date_logged",
    }
    return bool(keys & markers)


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
    theme_watch = _is_theme_watch(row)
    return {
        "ticker": _text(row, "ticker", "symbol").upper(),
        "event_date": _text(row, "event_date", "date", "as_of"),
        "event": _text(row, "event", "catalyst", "note") or "catalyst",
        "call": _text(row, "call", "side"),
        "excess_return_20d": excess if resolved else None,
        "sessions": observed if observed else 0,
        "resolved": resolved,
        "entry_type": _text(row, "entry_type") or "call",
        "theme_watch": theme_watch,
        **_pillar_fields(row, theme_watch=theme_watch),
    }


def _csv_excess_decimal(row: dict[str, Any]) -> float | None:
    direct = _pct_points_to_decimal(row.get("excess_20d_vs_spy_pct"))
    if direct is not None:
        return direct
    stock = _pct_points_to_decimal(row.get("ret_20d_pct"))
    spy = _pct_points_to_decimal(row.get("spy_ret_20d_pct"))
    if stock is None or spy is None:
        return None
    return stock - spy


def normalize_journal_entry(row: dict[str, Any]) -> dict[str, Any]:
    csv_excess = _csv_excess_decimal(row)
    odds = _parse_float(row.get("odds_bullish_pct"))
    theme_watch = _is_theme_watch(row)
    ticker = _text(row, "ticker", "symbol").upper()
    date_logged = _text(row, "date_logged", "entry_date", "event_date", "date")
    detail = _text(row, "catalyst_detail", "catalyst_type", "event", "notes") or "catalyst"
    if csv_excess is not None:
        resolved = row.get("resolved") is not False
        excess = csv_excess if resolved else None
        sessions = WINDOW_SESSIONS if resolved else 0
    else:
        # JSON scorecards still use decimal excess_return_20d or session returns.
        # Journal markers such as entry_type must not drop those resolved calls.
        legacy = normalize_call(row)
        resolved = bool(legacy.get("resolved"))
        excess = legacy.get("excess_return_20d") if resolved else None
        sessions = int(legacy.get("sessions") or 0)
        if not ticker:
            ticker = str(legacy.get("ticker") or "")
        if not date_logged:
            date_logged = str(legacy.get("event_date") or "")
        if detail == "catalyst":
            detail = str(legacy.get("event") or "catalyst")
    return {
        "entry_id": _text(row, "entry_id", "id"),
        "entry_type": _text(row, "entry_type") or "call",
        "date_logged": date_logged,
        "ticker": ticker,
        "catalyst_type": _text(row, "catalyst_type"),
        "catalyst_detail": _text(row, "catalyst_detail"),
        "expected_date_or_window": _text(row, "expected_date_or_window"),
        "odds_bullish_pct": odds,
        "bought": _text(row, "bought"),
        "outcome": _text(row, "outcome"),
        "outcome_bullish": _text(row, "outcome_bullish"),
        "outcome_bit": _outcome_bit(row.get("outcome_bullish")),
        "excess_return_20d": excess if resolved else None,
        "excess_20d_vs_spy_pct": _decimal_to_pct_points(excess) if resolved else None,
        "resolved": resolved,
        "theme_watch": theme_watch,
        "event_date": date_logged,
        "event": detail,
        "call": _text(row, "bought", "call", "side"),
        "sessions": sessions,
        "sidecar_only": bool(row.get("sidecar_only") in (True, "true", "True", "1", 1)),
        **_pillar_fields(row, theme_watch=theme_watch),
    }


def _entry_from_call(call: dict[str, Any]) -> dict[str, Any]:
    excess = call.get("excess_return_20d") if call.get("resolved") else None
    return {
        "entry_id": "",
        "entry_type": call.get("entry_type") or "call",
        "date_logged": call.get("event_date") or "",
        "ticker": call.get("ticker") or "",
        "catalyst_type": "",
        "catalyst_detail": call.get("event") or "",
        "expected_date_or_window": "",
        "odds_bullish_pct": None,
        "bought": call.get("call") or "",
        "outcome": "",
        "outcome_bullish": "",
        "excess_20d_vs_spy_pct": _decimal_to_pct_points(excess) if excess is not None else None,
        "resolved": bool(call.get("resolved")),
        **{key: call.get(key, default) for key, default in _empty_pillar_fields().items()},
    }


def _public_pillar_fields(entry: dict[str, Any]) -> dict[str, Any]:
    defaults = _empty_pillar_fields()
    return {key: entry.get(key, default) for key, default in defaults.items()}


def _public_entry(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "entry_id": entry.get("entry_id") or "",
        "entry_type": entry.get("entry_type") or "call",
        "date_logged": entry.get("date_logged") or "",
        "ticker": entry.get("ticker") or "",
        "catalyst_type": entry.get("catalyst_type") or "",
        "catalyst_detail": entry.get("catalyst_detail") or "",
        "expected_date_or_window": entry.get("expected_date_or_window") or "",
        "odds_bullish_pct": entry.get("odds_bullish_pct"),
        "bought": entry.get("bought") or "",
        "outcome": entry.get("outcome") or "",
        "outcome_bullish": entry.get("outcome_bullish") or "",
        "excess_20d_vs_spy_pct": entry.get("excess_20d_vs_spy_pct"),
        "resolved": bool(entry.get("resolved")),
        **_public_pillar_fields(entry),
    }


def _call_from_entry(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "ticker": entry.get("ticker") or "",
        "event_date": entry.get("date_logged") or entry.get("event_date") or "",
        "event": entry.get("event") or entry.get("catalyst_detail") or "catalyst",
        "call": entry.get("call") or "",
        "excess_return_20d": entry.get("excess_return_20d") if entry.get("resolved") else None,
        "sessions": entry.get("sessions") or 0,
        "resolved": bool(entry.get("resolved")),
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


def _brier(entries: list[dict[str, Any]]) -> tuple[float | None, int]:
    scores: list[float] = []
    for entry in entries:
        if entry.get("theme_watch") or not entry.get("resolved"):
            continue
        probability = _odds_probability(entry.get("odds_bullish_pct"))
        outcome = entry.get("outcome_bit")
        if outcome is None:
            outcome = _outcome_bit(entry.get("outcome_bullish"))
        if probability is None or outcome is None:
            continue
        scores.append((probability - float(outcome)) ** 2)
    if not scores:
        return None, 0
    return sum(scores) / len(scores), len(scores)


def _hit_rate(resolved: list[dict[str, Any]]) -> float | None:
    if not resolved:
        return None
    hits = 0
    counted = 0
    for row in resolved:
        outcome = row.get("outcome_bit")
        if outcome is None:
            outcome = _outcome_bit(row.get("outcome_bullish"))
        if outcome is not None:
            counted += 1
            if outcome >= 1.0:
                hits += 1
            continue
        excess = row.get("excess_return_20d")
        if excess is None:
            continue
        counted += 1
        if float(excess) > 0.0:
            hits += 1
    if counted == 0:
        return None
    return hits / counted


def _empty_bucket() -> dict[str, Any]:
    return {
        "count": 0,
        "resolved_count": 0,
        "mean_excess_20d_vs_spy_pct": None,
        "brier": None,
        "brier_count": 0,
    }


def _empty_split() -> dict[str, Any]:
    return {
        "all_four_high": _empty_bucket(),
        "not_all_four_high": _empty_bucket(),
    }


def _bucket_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    resolved = [row for row in rows if row.get("resolved") and row.get("excess_return_20d") is not None]
    mean_pct = None
    if resolved:
        mean = sum(float(row["excess_return_20d"]) for row in resolved) / len(resolved)
        mean_pct = _decimal_to_pct_points(mean)
    brier, brier_count = _brier(rows)
    return {
        "count": len(rows),
        "resolved_count": len(resolved),
        "mean_excess_20d_vs_spy_pct": mean_pct,
        "brier": brier,
        "brier_count": brier_count,
    }


def _all_four_high_split(scored: list[dict[str, Any]]) -> dict[str, Any]:
    high_rows = [row for row in scored if row.get("all_four_high") and not row.get("theme_watch")]
    other_rows = [row for row in scored if not row.get("all_four_high") and not row.get("theme_watch")]
    return {
        "all_four_high": _bucket_stats(high_rows),
        "not_all_four_high": _bucket_stats(other_rows),
    }


def _empty(source: str | None = None) -> dict[str, Any]:
    payload = {
        "empty": True,
        "error": "",
        "source": source,
        "source_kind": None,
        "call_count": 0,
        "resolved_count": 0,
        "first_read_at": FIRST_READ_RESOLVED,
        "first_read_threshold": FIRST_READ_RESOLVED,
        "first_read_ready": False,
        "remaining_for_first_read": FIRST_READ_RESOLVED,
        "window_sessions": WINDOW_SESSIONS,
        "ready": False,
        "mean_excess_return_20d": None,
        "mean_excess_20d_vs_spy_pct": None,
        "excess_return_unit": "decimal",
        "excess_pct_unit": "percentage_points",
        "brier": None,
        "brier_count": 0,
        "brier_coin_flip": BRIER_COIN_FLIP,
        "hit_rate": None,
        "calls": [],
        "entries": [],
        "theme_watches": {"count": 0, "entries": []},
        "theme_watch_count": 0,
        "all_four_high_split": _empty_split(),
    }
    return payload


def _finalize(
    *,
    scored: list[dict[str, Any]],
    theme_watches: list[dict[str, Any]],
    source: str | None,
    source_kind: str | None,
) -> dict[str, Any]:
    aggregate_rows = [row for row in scored if not row.get("sidecar_only")]
    resolved = [row for row in aggregate_rows if row.get("resolved") and row.get("excess_return_20d") is not None]
    ready = len(resolved) >= FIRST_READ_RESOLVED
    mean = None
    if ready:
        mean = sum(float(row["excess_return_20d"]) for row in resolved) / len(resolved)
    brier, brier_count = _brier(aggregate_rows)
    public_entries = [_public_entry(row) for row in scored]
    public_themes = [_public_entry(row) for row in theme_watches]
    calls = [_call_from_entry(row) if "date_logged" in row else row for row in scored]
    # JSON normalize_call rows already look like calls; keep that shape.
    if scored and "event_date" in scored[0] and "date_logged" not in scored[0]:
        calls = [
            {
                "ticker": row.get("ticker") or "",
                "event_date": row.get("event_date") or "",
                "event": row.get("event") or "catalyst",
                "call": row.get("call") or "",
                "excess_return_20d": row.get("excess_return_20d") if row.get("resolved") else None,
                "sessions": row.get("sessions") or 0,
                "resolved": bool(row.get("resolved")),
            }
            for row in scored
        ]
        public_entries = [_entry_from_call(row) for row in scored]
    remaining = max(0, FIRST_READ_RESOLVED - len(resolved))
    empty = len(scored) == 0 and len(theme_watches) == 0
    return {
        "empty": empty,
        "error": "",
        "source": source,
        "source_kind": source_kind,
        "call_count": len(scored),
        "resolved_count": len(resolved),
        "first_read_at": FIRST_READ_RESOLVED,
        "first_read_threshold": FIRST_READ_RESOLVED,
        "first_read_ready": ready,
        "remaining_for_first_read": remaining,
        "window_sessions": WINDOW_SESSIONS,
        "ready": ready,
        "mean_excess_return_20d": mean,
        "mean_excess_20d_vs_spy_pct": _decimal_to_pct_points(mean),
        "excess_return_unit": "decimal",
        "excess_pct_unit": "percentage_points",
        "brier": brier,
        "brier_count": brier_count,
        "brier_coin_flip": BRIER_COIN_FLIP,
        "hit_rate": _hit_rate(resolved),
        "calls": calls,
        "entries": public_entries,
        "theme_watches": {"count": len(public_themes), "entries": public_themes},
        "theme_watch_count": len(public_themes),
        "all_four_high_split": _all_four_high_split(aggregate_rows),
    }


def summarize_calls(rows: list[dict[str, Any]], source: str | None = None) -> dict[str, Any]:
    if rows and all(_looks_like_journal_row(row) for row in rows):
        return summarize_journal(rows, source=source, source_kind="json")
    scored: list[dict[str, Any]] = []
    theme_watches: list[dict[str, Any]] = []
    for raw in rows:
        call = normalize_call(raw)
        if not (call["ticker"] or call["event_date"]):
            continue
        if call.get("theme_watch"):
            theme_watches.append(
                {
                    **_entry_from_call(call),
                    "entry_type": THEME_WATCH,
                    "catalyst_detail": call.get("event") or "",
                    "resolved": bool(call.get("resolved")),
                    "excess_return_20d": call.get("excess_return_20d"),
                    "theme_watch": True,
                    "outcome_bit": None,
                    "odds_bullish_pct": _parse_float(raw.get("odds_bullish_pct")),
                    "outcome_bullish": _text(raw, "outcome_bullish"),
                    **_pillar_fields(raw, theme_watch=True),
                }
            )
            continue
        scored.append(call)
    return _finalize(scored=scored, theme_watches=theme_watches, source=source, source_kind="json")


def summarize_journal(
    rows: list[dict[str, Any]],
    source: str | None = None,
    source_kind: str | None = "csv",
) -> dict[str, Any]:
    scored: list[dict[str, Any]] = []
    theme_watches: list[dict[str, Any]] = []
    for raw in rows:
        entry = normalize_journal_entry(raw)
        if not (entry["ticker"] or entry["date_logged"] or entry["entry_id"]):
            continue
        if entry["theme_watch"]:
            theme_watches.append(entry)
            continue
        scored.append(entry)
    return _finalize(scored=scored, theme_watches=theme_watches, source=source, source_kind=source_kind)


def _configured_path() -> tuple[str, Path] | None:
    csv_configured = os.environ.get("CATALYST_JOURNAL_CSV_PATH", "").strip()
    if csv_configured:
        return "CATALYST_JOURNAL_CSV_PATH", Path(csv_configured)
    configured = os.environ.get("CATALYST_SCORECARD_PATH", "").strip()
    if configured:
        return "CATALYST_SCORECARD_PATH", Path(configured)
    return None


def load_scorecard(skill_dir: Path | None = None) -> dict[str, Any]:
    """Load the first usable journal. Missing files are an empty scorecard."""
    root = skill_dir or _skill_dir()
    configured = _configured_path()
    if configured:
        _env_name, chosen = configured
        if not _safe_journal_path(chosen):
            payload = _empty()
            payload["empty"] = False
            payload["error"] = "Catalyst scorecard path must be a JSON or CSV file."
            return payload
        if not chosen.is_file():
            payload = _empty(str(chosen))
            payload["empty"] = False
            payload["error"] = "Catalyst scorecard file was set but is not there."
            return payload
        return _read_file(chosen)
    for path in candidate_paths(root if skill_dir is not None else None):
        if not _safe_journal_path(path) or not path.is_file():
            continue
        return _read_file(path)
    return _empty()


def _read_csv(path: Path) -> dict[str, Any]:
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            rows = [dict(row) for row in reader if isinstance(row, dict)]
    except (OSError, UnicodeError, csv.Error):
        result = _empty(path.name)
        result["empty"] = False
        result["error"] = f"Could not read {path.name}."
        return result
    try:
        from core.discretionary_calls import merged_journal_rows

        rows = merged_journal_rows(csv_path=path)
    except Exception:
        pass
    return summarize_journal(rows, source=path.name, source_kind="csv")


def _read_file(path: Path) -> dict[str, Any]:
    if path.suffix.lower() == ".csv":
        return _read_csv(path)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        result = _empty(path.name)
        result["empty"] = False
        result["error"] = f"Could not read {path.name}."
        return result
    summary = summarize_calls(_rows_from_payload(payload), source=path.name)
    return summary
