"""Read-only Ready Bench health from local bars, zones, and four-pillar snapshots.

Display and research only. Reads local caches and Sam-editable config, spends
$0, never places orders, and never fetches paid data. Missing inputs stay
unmeasured. Pillar flips are never fabricated when yesterday's snapshot is
absent.
"""

from __future__ import annotations

import json
import logging
import math
import os
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from core.capital_flow_scanner import chicago_now
from core.four_pillar_screener import (
    BENCH_PATH_ENV,
    load_latest_four_pillar_snapshot,
    load_ready_bench_tickers,
    score_candidate,
)
from core.research_briefs import BENCH_TICKERS, load_cached_bars, normalize_ticker

LOG = logging.getLogger(__name__)

SCHEMA_ID = "bench_health_v1"
HISTORY_SCHEMA_ID = "bench_health_history_v1"
SKILL_DIR = Path(__file__).resolve().parents[1]
HISTORY_ENV = "BENCH_HEALTH_HISTORY_PATH"
PILLARS_CONFIG_ENV = "FOUR_PILLARS_CONFIG_PATH"
DEFAULT_HISTORY_RELATIVE = Path("state") / "bench_health_history.json"
DEFAULT_BENCH_RELATIVE = Path("config") / "ready_bench.json"
DEFAULT_PILLARS_RELATIVE = Path("config") / "four_pillars.json"
CATALYST_TIERS_RELATIVE = Path("config") / "catalyst_tiers.json"
DEFAULT_PILLAR4_LABEL = "Business about to inflect"
NEAR_STOP_PCT = 3.0
URGENT_CALENDAR_DAYS = 5
PILLAR_STATE_KEYS: tuple[str, ...] = ("p1_flow", "p2_price", "p3_catalyst", "p4_inflect")
PILLAR_KEY_ALIASES: dict[str, tuple[str, ...]] = {
    "p1_flow": ("p1_flow", "p1"),
    "p2_price": ("p2_price", "p2"),
    "p3_catalyst": ("p3_catalyst", "p3"),
    "p4_inflect": ("p4_inflect", "p4_quality", "p4"),
}
DEFAULT_PILLAR_LABELS: dict[str, str] = {
    "p1_flow": "Capital flows in",
    "p2_price": "Price action confirms",
    "p3_catalyst": "Catalyst significance",
    "p4_inflect": DEFAULT_PILLAR4_LABEL,
}
ZONE_STATUSES: tuple[str, ...] = (
    "in_buy_zone",
    "above_buy_zone",
    "below_stop",
    "near_stop",
    "at_trim_target",
    "unmeasured",
)
COUNTDOWN_STATES: tuple[str, ...] = ("overdue", "urgent_le_5d", "upcoming", "unscheduled")
CAVEATS: tuple[str, ...] = (
    "Research and display only. Not a trade recommendation.",
    "Reads local daily bars and Ready Bench config. Missing inputs stay unmeasured. Paid data is never fetched.",
    "Pillar flips compare today's four-pillar state with the most recent prior trading snapshot. Missing yesterday stays uncompared.",
    "Pillar 4 label is config-driven. Default label is Business about to inflect.",
)

BarsLoader = Callable[[str], tuple[list[dict[str, Any]], str | None]]
PillarLoader = Callable[[str], dict[str, Any]]


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _round(value: float | None, digits: int = 2) -> float | None:
    if value is None:
        return None
    return round(float(value), digits)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _normalize_symbol(value: Any) -> str | None:
    if not isinstance(value, str):
        value = str(value or "")
    return normalize_ticker(value.strip().upper()) if value else None


def parse_as_of(value: date | datetime | str | None = None) -> date:
    if value is None:
        return chicago_now().date()
    if isinstance(value, datetime):
        return chicago_now(value).date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return chicago_now().date()
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return chicago_now().date()


def parse_iso_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def bench_config_path_from_env(override: str | Path | None = None) -> Path:
    raw = override if override not in (None, "") else os.environ.get(BENCH_PATH_ENV)
    if raw not in (None, ""):
        return Path(str(raw))
    return SKILL_DIR / DEFAULT_BENCH_RELATIVE


def history_path_from_env(override: str | Path | None = None) -> Path:
    raw = override if override not in (None, "") else os.environ.get(HISTORY_ENV)
    if raw not in (None, ""):
        return Path(str(raw))
    return SKILL_DIR / DEFAULT_HISTORY_RELATIVE


def pillars_config_candidates(override: str | Path | None = None) -> list[Path]:
    found: list[Path] = []
    raw = override if override not in (None, "") else os.environ.get(PILLARS_CONFIG_ENV)
    if raw not in (None, ""):
        found.append(Path(str(raw)))
    found.append(SKILL_DIR / DEFAULT_PILLARS_RELATIVE)
    found.append(SKILL_DIR / CATALYST_TIERS_RELATIVE)
    return found


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("JSON unreadable at %s: %s", path.name, exc)
        return None


def _label_from_payload(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    for key in ("pillar_4_label", "p4_label", "pillar4_label"):
        text = str(payload.get(key) or "").strip()
        if text:
            return text
    labels = payload.get("labels")
    if isinstance(labels, dict):
        for key in ("p4_inflect", "p4", "pillar_4", "pillar4"):
            text = str(labels.get(key) or "").strip()
            if text:
                return text
    pillars = payload.get("pillars")
    if isinstance(pillars, dict):
        for key in ("p4_inflect", "p4", "pillar_4", "quality_growth_business"):
            row = pillars.get(key)
            if isinstance(row, dict):
                text = str(row.get("label") or row.get("name") or "").strip()
                if text:
                    return text
            elif isinstance(row, str) and row.strip():
                return row.strip()
    elif isinstance(pillars, list):
        for row in pillars:
            if not isinstance(row, dict):
                continue
            ident = str(row.get("id") or row.get("key") or "").strip()
            if ident in {"p4_inflect", "p4", "pillar_4", "quality_growth_business", "p4_quality"}:
                text = str(row.get("label") or row.get("name") or "").strip()
                if text:
                    return text
    pillar4 = payload.get("pillar_4") or payload.get("pillar4")
    if isinstance(pillar4, dict):
        text = str(pillar4.get("label") or pillar4.get("name") or "").strip()
        if text:
            return text
    elif isinstance(pillar4, str) and pillar4.strip():
        return pillar4.strip()
    return None


def load_pillar4_label(path: str | Path | None = None) -> str:
    for candidate in pillars_config_candidates(path):
        if not candidate.is_file():
            continue
        label = _label_from_payload(_read_json(candidate))
        if label:
            return label
    return DEFAULT_PILLAR4_LABEL


def load_pillar_labels(path: str | Path | None = None) -> dict[str, str]:
    labels = dict(DEFAULT_PILLAR_LABELS)
    labels["p4_inflect"] = load_pillar4_label(path)
    for candidate in pillars_config_candidates(path):
        if not candidate.is_file():
            continue
        payload = _read_json(candidate)
        if not isinstance(payload, dict):
            continue
        labels_raw = payload.get("labels")
        raw_labels: dict[str, Any] = labels_raw if isinstance(labels_raw, dict) else {}
        pillars = payload.get("pillars")
        for key in ("p1_flow", "p2_price", "p3_catalyst"):
            text = str(raw_labels.get(key) or "").strip()
            if not text and isinstance(pillars, dict):
                row = pillars.get(key)
                if isinstance(row, dict):
                    text = str(row.get("label") or row.get("name") or "").strip()
                elif isinstance(row, str):
                    text = row.strip()
            if text:
                labels[key] = text
        break
    return labels


def _zone_pair(raw: Any) -> tuple[float | None, float | None]:
    if isinstance(raw, dict):
        low = _finite(raw.get("low") if raw.get("low") is not None else raw.get("buy_low"))
        high = _finite(raw.get("high") if raw.get("high") is not None else raw.get("buy_high"))
        return low, high
    if isinstance(raw, (list, tuple)) and len(raw) >= 2:
        return _finite(raw[0]), _finite(raw[1])
    return None, None


def _entry_from_row(row: dict[str, Any]) -> tuple[float | None, float | None]:
    low, high = _zone_pair(row.get("entry_zone") or row.get("buy_zone"))
    if low is None:
        low = _finite(row.get("buy_zone_low") or row.get("entry_low") or row.get("buy_low"))
    if high is None:
        high = _finite(row.get("buy_zone_high") or row.get("entry_high") or row.get("buy_high"))
    if low is not None and high is not None and low > high:
        low, high = high, low
    return low, high


def empty_bench_row(ticker: str) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "entry_zone_low": None,
        "entry_zone_high": None,
        "stop_price": None,
        "trim_target": None,
        "target_price": None,
        "trim_date": None,
        "earnings_date": None,
    }


def _row_from_mapping(ticker: str, raw: dict[str, Any] | None) -> dict[str, Any]:
    row = empty_bench_row(ticker)
    payload = raw if isinstance(raw, dict) else {}
    low, high = _entry_from_row(payload)
    stop = _finite(payload.get("stop_price") if payload.get("stop_price") is not None else payload.get("stop"))
    trim = _finite(
        payload.get("trim_target")
        if payload.get("trim_target") is not None
        else payload.get("target_price")
        if payload.get("target_price") is not None
        else payload.get("trim_price")
    )
    row["entry_zone_low"] = low
    row["entry_zone_high"] = high
    row["stop_price"] = stop
    row["trim_target"] = trim
    row["target_price"] = trim
    row["trim_date"] = parse_iso_date(payload.get("trim_date"))
    row["earnings_date"] = parse_iso_date(payload.get("earnings_date"))
    if isinstance(row["trim_date"], date):
        row["trim_date"] = row["trim_date"].isoformat()
    if isinstance(row["earnings_date"], date):
        row["earnings_date"] = row["earnings_date"].isoformat()
    return row


def _iter_bench_items(payload: Any) -> list[tuple[str, dict[str, Any]]]:
    found: list[tuple[str, dict[str, Any]]] = []
    seen: set[str] = set()

    def _add(item: Any) -> None:
        if isinstance(item, str):
            symbol = _normalize_symbol(item)
            mapping: dict[str, Any] = {}
        elif isinstance(item, dict):
            symbol = _normalize_symbol(item.get("ticker") or item.get("symbol"))
            mapping = item
        else:
            return
        if not symbol or symbol in seen:
            return
        seen.add(symbol)
        found.append((symbol, mapping))

    if isinstance(payload, list):
        for item in payload:
            _add(item)
        return found
    if not isinstance(payload, dict):
        return found
    names = payload.get("names") or payload.get("members") or payload.get("bench")
    if isinstance(names, list):
        for item in names:
            _add(item)
    by_ticker = payload.get("by_ticker") or payload.get("zones")
    if isinstance(by_ticker, dict):
        for key, item in by_ticker.items():
            symbol = _normalize_symbol(key)
            if not symbol:
                continue
            mapping = item if isinstance(item, dict) else {}
            if symbol in seen:
                for idx, (existing, current) in enumerate(found):
                    if existing == symbol:
                        merged = dict(current)
                        merged.update(mapping)
                        found[idx] = (symbol, merged)
                        break
            else:
                seen.add(symbol)
                found.append((symbol, mapping))
    for key in ("tickers", "ready_bench", "symbols"):
        raw = payload.get(key)
        if isinstance(raw, list):
            for item in raw:
                _add(item)
    return found


def load_ready_bench_config(path: str | Path | None = None) -> dict[str, Any]:
    target = bench_config_path_from_env(path)
    rows: list[dict[str, Any]] = []
    source = "default"
    if target.is_file():
        payload = _read_json(target)
        items = _iter_bench_items(payload)
        if items:
            rows = [_row_from_mapping(ticker, mapping) for ticker, mapping in items]
            source = str(target)
    if not rows:
        tickers = load_ready_bench_tickers(path) or list(BENCH_TICKERS)
        rows = [empty_bench_row(ticker) for ticker in tickers]
        source = "default"
    return {
        "path": str(target),
        "source": source,
        "rows": rows,
        "tickers": [str(row["ticker"]) for row in rows],
        "config_present": target.is_file(),
    }


def last_bar_on_or_before(
    bars: list[dict[str, Any]] | None,
    as_of: date,
) -> dict[str, Any] | None:
    chosen: dict[str, Any] | None = None
    cutoff = as_of.isoformat()
    for row in bars or []:
        if not isinstance(row, dict):
            continue
        stamp = str(row.get("date") or "")[:10]
        close = _finite(row.get("close"))
        if not stamp or close is None or stamp > cutoff:
            continue
        if chosen is None or stamp >= str(chosen.get("date") or ""):
            chosen = {"date": stamp, "close": close}
    return chosen


def pct_distance(last_close: float | None, level: float | None) -> float | None:
    close = _finite(last_close)
    target = _finite(level)
    if close is None or target is None or close == 0:
        return None
    return _round(((target - close) / close) * 100.0)


def classify_zone_status(
    last_close: float | None,
    *,
    entry_low: float | None,
    entry_high: float | None,
    stop_price: float | None,
    trim_target: float | None,
) -> str:
    close = _finite(last_close)
    low = _finite(entry_low)
    high = _finite(entry_high)
    stop = _finite(stop_price)
    trim = _finite(trim_target)
    if close is None or (low is None and high is None and stop is None and trim is None):
        return "unmeasured"
    if stop is not None and close < stop:
        return "below_stop"
    if trim is not None and close >= trim:
        return "at_trim_target"
    if low is not None and high is not None and low <= close <= high:
        return "in_buy_zone"
    if stop is not None:
        near_band = stop * (1.0 + NEAR_STOP_PCT / 100.0)
        if close <= near_band:
            return "near_stop"
        if low is not None and close < low:
            return "near_stop"
    if high is not None and close > high:
        return "above_buy_zone"
    if low is not None and close < low:
        return "near_stop"
    if high is None and low is None and stop is not None:
        return "above_buy_zone" if trim is None or close < trim else "at_trim_target"
    return "unmeasured"


def compare_zones(
    last_close: float | None,
    last_bar_date: str | None,
    bench_row: dict[str, Any],
) -> dict[str, Any]:
    low = _finite(bench_row.get("entry_zone_low"))
    high = _finite(bench_row.get("entry_zone_high"))
    stop = _finite(bench_row.get("stop_price"))
    trim = _finite(bench_row.get("trim_target") if bench_row.get("trim_target") is not None else bench_row.get("target_price"))
    status = classify_zone_status(
        last_close,
        entry_low=low,
        entry_high=high,
        stop_price=stop,
        trim_target=trim,
    )
    return {
        "last_close": _round(_finite(last_close), 4),
        "last_bar_date": last_bar_date,
        "entry_zone": {"low": _round(low, 4), "high": _round(high, 4)},
        "entry_zone_low": _round(low, 4),
        "entry_zone_high": _round(high, 4),
        "stop_price": _round(stop, 4),
        "trim_target": _round(trim, 4),
        "target_price": _round(trim, 4),
        "zone_status": status,
        "pct_to_stop": pct_distance(last_close, stop),
        "pct_to_buy_low": pct_distance(last_close, low),
        "pct_to_trim_target": pct_distance(last_close, trim),
    }


def _weekday_count(start_exclusive: date, end_inclusive: date) -> int:
    if end_inclusive <= start_exclusive:
        return 0
    count = 0
    cursor = start_exclusive + timedelta(days=1)
    while cursor <= end_inclusive:
        if cursor.weekday() < 5:
            count += 1
        cursor += timedelta(days=1)
    return count


def trading_days_between(as_of: date, target: date) -> int:
    if target == as_of:
        return 0
    if target > as_of:
        return _weekday_count(as_of, target)
    return -_weekday_count(target, as_of)


def countdown_target_date(bench_row: dict[str, Any]) -> date | None:
    trim = parse_iso_date(bench_row.get("trim_date"))
    earnings = parse_iso_date(bench_row.get("earnings_date"))
    if trim is not None:
        return trim
    return earnings


def days_to_trim_countdown(bench_row: dict[str, Any], as_of: date) -> dict[str, Any]:
    target = countdown_target_date(bench_row)
    if target is None:
        return {
            "trim_date": bench_row.get("trim_date"),
            "earnings_date": bench_row.get("earnings_date"),
            "countdown_date": None,
            "calendar_days_to_trim": None,
            "trading_days_to_trim": None,
            "countdown_state": "unscheduled",
        }
    calendar_days = (target - as_of).days
    trading_days = trading_days_between(as_of, target)
    if calendar_days < 0:
        state = "overdue"
    elif calendar_days <= URGENT_CALENDAR_DAYS:
        state = "urgent_le_5d"
    else:
        state = "upcoming"
    return {
        "trim_date": bench_row.get("trim_date"),
        "earnings_date": bench_row.get("earnings_date"),
        "countdown_date": target.isoformat(),
        "calendar_days_to_trim": calendar_days,
        "trading_days_to_trim": trading_days,
        "countdown_state": state,
    }


def normalize_pillar_state(value: Any) -> str:
    if isinstance(value, dict):
        raw = value.get("state") or value.get("status")
    else:
        raw = value
    text = str(raw or "").strip().lower()
    if text in {"pass", "fail", "unmeasured"}:
        return text
    if text in {"true", "1", "passed"}:
        return "pass"
    if text in {"false", "0", "failed"}:
        return "fail"
    return "unmeasured"


def extract_pillar_states(payload: dict[str, Any] | None) -> dict[str, str]:
    source: dict[str, Any] = payload if isinstance(payload, dict) else {}
    nested_raw = source.get("pillar_states")
    nested: dict[str, Any] = nested_raw if isinstance(nested_raw, dict) else source
    out: dict[str, str] = {}
    for key in PILLAR_STATE_KEYS:
        found: Any = None
        for alias in PILLAR_KEY_ALIASES[key]:
            if alias in nested:
                found = nested.get(alias)
                break
            if alias in source:
                found = source.get(alias)
                break
        out[key] = normalize_pillar_state(found)
    return out


def flip_direction(previous: str, current: str) -> str:
    if current == "pass" and previous != "pass":
        return "upgraded"
    if previous == "pass" and current != "pass":
        return "downgraded"
    return "changed"


def detect_pillar_flips(
    today_states: dict[str, str],
    yesterday_states: dict[str, str] | None,
    *,
    labels: dict[str, str] | None = None,
    compared_to_date: str | None = None,
) -> dict[str, Any]:
    pillar_labels = labels or load_pillar_labels()
    if not yesterday_states:
        return {
            "pillar_flips": [],
            "any_pillar_flipped": False,
            "compared_to_date": None,
            "comparison_status": "no_prior_snapshot",
        }
    flips: list[dict[str, Any]] = []
    for key in PILLAR_STATE_KEYS:
        previous = normalize_pillar_state(yesterday_states.get(key))
        current = normalize_pillar_state(today_states.get(key))
        if previous == current:
            continue
        flips.append(
            {
                "pillar_key": key,
                "pillar_label": pillar_labels.get(key) or DEFAULT_PILLAR_LABELS[key],
                "previous": previous,
                "current": current,
                "direction": flip_direction(previous, current),
            }
        )
    return {
        "pillar_flips": flips,
        "any_pillar_flipped": bool(flips),
        "compared_to_date": compared_to_date,
        "comparison_status": "compared",
    }


def empty_history() -> dict[str, Any]:
    return {"schema_id": HISTORY_SCHEMA_ID, "snapshots": {}}


def load_bench_health_history(path: str | Path | None = None) -> dict[str, Any]:
    target = history_path_from_env(path)
    if not target.is_file():
        return empty_history()
    payload = _read_json(target)
    if not isinstance(payload, dict):
        return empty_history()
    snapshots = payload.get("snapshots")
    if not isinstance(snapshots, dict):
        snapshots = {}
    cleaned: dict[str, Any] = {}
    for stamp, rows in snapshots.items():
        day = parse_iso_date(stamp)
        if day is None or not isinstance(rows, dict):
            continue
        cleaned[day.isoformat()] = {
            str(ticker).upper(): extract_pillar_states(states if isinstance(states, dict) else {})
            for ticker, states in rows.items()
            if _normalize_symbol(ticker)
        }
    return {"schema_id": HISTORY_SCHEMA_ID, "snapshots": cleaned}


def persist_bench_health_history(history: dict[str, Any], path: str | Path | None = None) -> Path:
    target = history_path_from_env(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(json.dumps(history, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(target)
    return target


def prior_snapshot_date(history: dict[str, Any], as_of: date) -> str | None:
    snapshots_raw = history.get("snapshots")
    snapshots: dict[str, Any] = snapshots_raw if isinstance(snapshots_raw, dict) else {}
    prior = [stamp for stamp in snapshots if parse_iso_date(stamp) is not None and str(stamp) < as_of.isoformat()]
    return max(prior) if prior else None


def _snapshot_states_by_ticker(snapshot: dict[str, Any] | None) -> dict[str, dict[str, str]]:
    rows = []
    if isinstance(snapshot, dict):
        rows = [row for row in (snapshot.get("rows") or snapshot.get("candidates") or []) if isinstance(row, dict)]
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        symbol = _normalize_symbol(row.get("ticker"))
        if symbol:
            out[symbol] = extract_pillar_states(row)
    return out


def default_pillar_loader(
    snapshot: dict[str, Any] | None = None,
) -> PillarLoader:
    cached = _snapshot_states_by_ticker(snapshot if snapshot is not None else load_latest_four_pillar_snapshot())

    def _load(ticker: str) -> dict[str, Any]:
        if ticker in cached:
            return dict(cached[ticker])
        try:
            scored = score_candidate(ticker)
        except Exception as exc:
            LOG.warning("Four-pillar score unavailable for %s: %s", ticker, exc)
            return {key: "unmeasured" for key in PILLAR_STATE_KEYS}
        return extract_pillar_states(scored)

    return _load


def default_bars_loader(ticker: str) -> tuple[list[dict[str, Any]], str | None]:
    try:
        return load_cached_bars(ticker)
    except Exception as exc:
        LOG.warning("Cached bars unavailable for %s: %s", ticker, exc)
        return [], None


def build_bench_health_item(
    bench_row: dict[str, Any],
    *,
    as_of: date,
    bars_loader: BarsLoader,
    pillar_loader: PillarLoader,
    yesterday_states: dict[str, str] | None,
    compared_to_date: str | None,
    labels: dict[str, str],
) -> dict[str, Any]:
    ticker = str(bench_row.get("ticker") or "")
    bars, source = bars_loader(ticker)
    last = last_bar_on_or_before(bars, as_of)
    last_close = last.get("close") if last else None
    last_bar_date = str(last.get("date")) if last else None
    zones = compare_zones(last_close, last_bar_date, bench_row)
    countdown = days_to_trim_countdown(bench_row, as_of)
    today_states = extract_pillar_states(pillar_loader(ticker))
    flips = detect_pillar_flips(
        today_states,
        yesterday_states,
        labels=labels,
        compared_to_date=compared_to_date,
    )
    chips = [
        {
            "pillar_key": key,
            "pillar_label": labels.get(key) or DEFAULT_PILLAR_LABELS[key],
            "state": today_states[key],
        }
        for key in PILLAR_STATE_KEYS
    ]
    return {
        "ticker": ticker,
        **zones,
        **countdown,
        "pillar_states": today_states,
        "pillar_chips": chips,
        **flips,
        "bars_source": source,
        "display_only": True,
        "places_order": False,
        "promotion": False,
    }


def summarize_bench_health(items: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "total": len(items),
        "flipped_count": sum(1 for row in items if row.get("any_pillar_flipped")),
        "near_stop_count": sum(1 for row in items if row.get("zone_status") in {"near_stop", "below_stop"}),
        "urgent_trim_count": sum(
            1 for row in items if row.get("countdown_state") in {"overdue", "urgent_le_5d"}
        ),
    }


def filter_bench_health(
    payload: dict[str, Any],
    *,
    ticker: str | None = None,
    flipped_only: bool = False,
) -> dict[str, Any]:
    items = [row for row in (payload.get("items") or []) if isinstance(row, dict)]
    symbol = _normalize_symbol(ticker) if ticker else None
    if ticker and symbol is None:
        items = []
    elif symbol:
        items = [row for row in items if str(row.get("ticker") or "") == symbol]
    if flipped_only:
        items = [row for row in items if bool(row.get("any_pillar_flipped"))]
    out = dict(payload)
    out["items"] = items
    out["filtered_count"] = len(items)
    out["filters"] = {"ticker": symbol, "flipped_only": bool(flipped_only)}
    return out


def compute_bench_health(
    as_of: date | datetime | str | None = None,
    persist_history: bool = True,
    *,
    bench_path: str | Path | None = None,
    history_path: str | Path | None = None,
    pillars_config_path: str | Path | None = None,
    bars_loader: BarsLoader | None = None,
    pillar_loader: PillarLoader | None = None,
    snapshot: dict[str, Any] | None = None,
) -> dict[str, Any]:
    day = parse_as_of(as_of)
    config = load_ready_bench_config(bench_path)
    labels = load_pillar_labels(pillars_config_path)
    history = load_bench_health_history(history_path)
    prior_date = prior_snapshot_date(history, day)
    prior_rows = {}
    if prior_date:
        raw_prior = (history.get("snapshots") or {}).get(prior_date) or {}
        if isinstance(raw_prior, dict):
            prior_rows = raw_prior
    load_bars = bars_loader or default_bars_loader
    load_pillars = pillar_loader or default_pillar_loader(snapshot)
    items: list[dict[str, Any]] = []
    today_snapshot: dict[str, dict[str, str]] = {}
    for bench_row in config["rows"]:
        ticker = str(bench_row.get("ticker") or "")
        yesterday = None
        compared_to = None
        if prior_date and ticker in prior_rows:
            yesterday = extract_pillar_states(prior_rows.get(ticker) if isinstance(prior_rows.get(ticker), dict) else {})
            compared_to = prior_date
        item = build_bench_health_item(
            bench_row,
            as_of=day,
            bars_loader=load_bars,
            pillar_loader=load_pillars,
            yesterday_states=yesterday,
            compared_to_date=compared_to,
            labels=labels,
        )
        items.append(item)
        today_snapshot[ticker] = dict(item.get("pillar_states") or {})
    if persist_history:
        snapshots = dict(history.get("snapshots") or {})
        snapshots[day.isoformat()] = today_snapshot
        history = {"schema_id": HISTORY_SCHEMA_ID, "snapshots": snapshots, "updated_at": _utc_now_iso()}
        try:
            persist_bench_health_history(history, history_path)
        except OSError as exc:
            LOG.warning("Bench health history persist failed: %s", exc)
    comparison_status = "compared" if prior_date else "no_prior_snapshot"
    return {
        "schema_id": SCHEMA_ID,
        "as_of": day.isoformat(),
        "generated_at": _utc_now_iso(),
        "items": items,
        "summary": summarize_bench_health(items),
        "pillar_labels": labels,
        "comparison_status": comparison_status,
        "compared_to_date": prior_date,
        "bench_source": config.get("source"),
        "config_present": bool(config.get("config_present")),
        "read_only": True,
        "display_only": True,
        "promotion": False,
        "places_order": False,
        "llm_spend_usd": 0.0,
        "caveats": list(CAVEATS),
    }
