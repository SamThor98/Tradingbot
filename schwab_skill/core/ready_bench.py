"""Display-only Ready-Bench desk under B0_IWM rails.

Reads versioned config and cached daily bars. Never fetches paid data,
never opens a broker session, and never places or prepares an order.
"""

from __future__ import annotations

import csv
import json
import logging
import math
import os
import re
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from core.catalyst_tiers import DISPLAY_PLANNING_NOTE, parse_explicit_tier, stop_and_size_for_tier

LOG = logging.getLogger(__name__)

SCHEMA_ID = "ready_bench_v1"
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STALE_CALENDAR_DAYS = 4
PRICE_FOLDERS = ("eod", "eod_extra")
SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_DIR.parent
DEFAULT_CONFIG_PATH = SKILL_DIR / "config" / "ready_bench.json"
DEFAULT_COMPACT_DIR = REPO_ROOT / "data" / "eodhd" / "compact"
DEFAULT_PRICE_CACHE_DIR = SKILL_DIR / "price_cache"
DEFAULT_FILING_DB = SKILL_DIR / "webapp" / "webapp.db"

ZONE_BELOW_STOP = "below_stop"
ZONE_BELOW_FLOOR = "below_floor"
ZONE_BELOW_STARTER = "below_starter"
ZONE_IN_STARTER = "in_starter_zone"
ZONE_BETWEEN = "between_starter_and_add"
ZONE_AT_ADD = "at_or_above_add"
ZONE_UNAVAILABLE = "unavailable"

ZONE_META: dict[str, dict[str, str]] = {
    ZONE_BELOW_STOP: {"label": "Below stop", "color": "red"},
    ZONE_BELOW_FLOOR: {"label": "Below floor", "color": "amber"},
    ZONE_BELOW_STARTER: {"label": "Below starter", "color": "amber"},
    ZONE_IN_STARTER: {"label": "In starter zone", "color": "green"},
    ZONE_BETWEEN: {"label": "Between starter and add", "color": "blue"},
    ZONE_AT_ADD: {"label": "At or above add", "color": "teal"},
    ZONE_UNAVAILABLE: {"label": "Unavailable", "color": "muted"},
}

CASH_BANNER = "CASH — IWM below 200-day SMA"
UNAVAILABLE_BANNER = "CASH — IWM 200-day SMA unavailable"


def skill_dir() -> Path:
    return SKILL_DIR


def repo_root() -> Path:
    return REPO_ROOT


def config_path() -> Path:
    configured = (os.environ.get("READY_BENCH_CONFIG_PATH") or "").strip()
    return Path(configured) if configured else DEFAULT_CONFIG_PATH


def compact_dir() -> Path:
    configured = (os.environ.get("READY_BENCH_COMPACT_DIR") or "").strip()
    return Path(configured) if configured else DEFAULT_COMPACT_DIR


def price_cache_dir() -> Path:
    configured = (os.environ.get("READY_BENCH_PRICE_CACHE_DIR") or "").strip()
    return Path(configured) if configured else DEFAULT_PRICE_CACHE_DIR


def filing_db_path() -> Path:
    configured = (os.environ.get("READY_BENCH_FILING_DB") or "").strip()
    return Path(configured) if configured else DEFAULT_FILING_DB


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _positive(value: Any) -> float | None:
    number = _finite(value)
    if number is None or number <= 0:
        return None
    return number


def _parse_iso_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    if len(text) >= 10 and ISO_DATE_RE.fullmatch(text[:10]) and (len(text) == 10 or text[10] in {" ", "T"}):
        try:
            parsed = date.fromisoformat(text[:10])
        except ValueError:
            return None
        return parsed if parsed.isoformat() == text[:10] else None
    return None


def parse_as_of(value: str | date | None) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if value is None or str(value).strip() == "":
        from core.point_in_time import market_today

        return date.fromisoformat(market_today())
    parsed = _parse_iso_date(value)
    if parsed is not None:
        return parsed
    raise ValueError("as_of must be YYYY-MM-DD")


def _normalize_ticker(value: Any) -> str:
    symbol = str(value or "").strip().upper()
    return symbol if TICKER_RE.fullmatch(symbol) else ""


def load_config(path: Path | None = None) -> dict[str, Any]:
    target = path or config_path()
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"error": "ready_bench config missing", "bench": []}
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Ready-bench config unreadable: %s", exc)
        return {"error": "ready_bench config unreadable", "bench": []}
    if not isinstance(payload, dict):
        return {"error": "ready_bench config invalid", "bench": []}
    bench = payload.get("bench")
    if not isinstance(bench, list):
        payload = {**payload, "bench": []}
    return payload


def _safe_child(root: Path, *parts: str) -> Path | None:
    for part in parts:
        text = str(part)
        if not text or text in {".", ".."} or "/" in text or "\\" in text or ":" in text:
            return None
    try:
        candidate = root.joinpath(*parts)
        resolved = candidate.resolve()
        resolved.relative_to(root.resolve())
    except (OSError, ValueError):
        return None
    return candidate


def _candidate_bar_paths(ticker: str) -> list[Path]:
    symbol = _normalize_ticker(ticker)
    if not symbol:
        return []
    paths: list[Path] = []
    compact = compact_dir()
    for folder_name in PRICE_FOLDERS:
        for suffix in (".parquet", ".csv"):
            child = _safe_child(compact, folder_name, f"{symbol}{suffix}")
            if child is not None:
                paths.append(child)
    cache = price_cache_dir()
    for suffix in (".parquet", ".csv"):
        child = _safe_child(cache, f"{symbol}{suffix}")
        if child is not None:
            paths.append(child)
    return paths


def _read_csv_rows(path: Path) -> list[tuple[date, float]] | None:
    rows: list[tuple[date, float]] = []
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for raw in reader:
                stamp = _parse_iso_date(raw.get("date") or raw.get("Date"))
                close = _positive(raw.get("close") or raw.get("Close") or raw.get("adj_close") or raw.get("Adj Close"))
                if stamp is None or close is None:
                    continue
                rows.append((stamp, close))
    except OSError as exc:
        LOG.warning("Unreadable CSV bars %s: %s", path.name, exc)
        return None
    rows.sort(key=lambda item: item[0])
    return rows


def _read_parquet_rows(path: Path) -> list[tuple[date, float]] | None:
    try:
        import pandas as pd
    except Exception as exc:
        LOG.warning("pandas unavailable for parquet bars: %s", exc)
        return None
    try:
        frame = pd.read_parquet(path)
    except Exception as exc:
        LOG.warning("Unreadable parquet bars %s: %s", path.name, exc)
        return None
    if frame is None or frame.empty:
        return []
    if "date" not in frame.columns and "Date" not in frame.columns:
        frame = frame.reset_index()
    date_col = "date" if "date" in frame.columns else "Date" if "Date" in frame.columns else frame.columns[0]
    close_col = None
    for name in ("close", "Close", "adj_close", "Adj Close", "adj close"):
        if name in frame.columns:
            close_col = name
            break
    if close_col is None:
        return None
    rows: list[tuple[date, float]] = []
    for stamp_raw, close_raw in zip(frame[date_col].tolist(), frame[close_col].tolist(), strict=False):
        stamp = _parse_iso_date(stamp_raw)
        close = _positive(close_raw)
        if stamp is None or close is None:
            continue
        rows.append((stamp, close))
    rows.sort(key=lambda item: item[0])
    return rows


def load_daily_closes(ticker: str, as_of: date) -> dict[str, Any]:
    """Load cached closes on or before as_of. Missing files fail soft."""
    empty: dict[str, Any] = {
        "ticker": ticker,
        "closes": [],
        "last_close": None,
        "last_date": None,
        "source": None,
        "missing": True,
    }
    for path in _candidate_bar_paths(ticker):
        if not path.is_file():
            continue
        loaded = _read_parquet_rows(path) if path.suffix.lower() == ".parquet" else _read_csv_rows(path)
        if loaded is None:
            continue
        usable = [(stamp, close) for stamp, close in loaded if stamp <= as_of]
        if not usable:
            continue
        last_date, last_close = usable[-1]
        return {
            "ticker": ticker,
            "closes": usable,
            "last_close": last_close,
            "last_date": last_date.isoformat(),
            "source": path.name,
            "missing": False,
        }
    return empty


def sma(closes: list[tuple[date, float]], window: int) -> float | None:
    if window <= 0 or len(closes) < window:
        return None
    values = [close for _stamp, close in closes[-window:]]
    return sum(values) / float(window)


def _pct_from_price(price: float | None, level: float | None) -> float | None:
    if price is None or level is None or price <= 0:
        return None
    return 100.0 * (level / price - 1.0)


def _floor_level(entry: dict[str, Any]) -> float | None:
    floor = _positive(entry.get("floor"))
    if floor is not None:
        return floor
    return _positive(entry.get("floor_low"))


def _entry_tier(entry: dict[str, Any]) -> int | None:
    return parse_explicit_tier(entry.get("catalyst_tier"))


def _tier_plan(entry: dict[str, Any], rails: dict[str, Any]) -> dict[str, Any]:
    plan = stop_and_size_for_tier(_entry_tier(entry))
    tier = plan.get("tier")
    if tier == 1:
        rail_stop = _finite(rails.get("tier1_hard_stop_pct"))
        rail_scale = _finite(rails.get("tier1_size_scale"))
        if rail_stop is not None:
            plan["hard_stop_pct"] = rail_stop
        if rail_scale is not None:
            plan["size_scale_vs_normal"] = rail_scale
            starter = _finite(rails.get("starter_fraction")) or 0.5
            add = _finite(rails.get("add_fraction")) or 0.25
            plan["starter_fraction_adjusted"] = round(starter * rail_scale, 4)
            plan["add_fraction_adjusted"] = round(add * rail_scale, 4)
    else:
        rail_stop = _finite(rails.get("default_hard_stop_pct"))
        if rail_stop is None:
            rail_stop = _finite(rails.get("hard_stop_pct"))
        if rail_stop is not None:
            plan["hard_stop_pct"] = rail_stop
        plan["size_scale_vs_normal"] = 1.0
        starter = _finite(rails.get("starter_fraction")) or 0.5
        add = _finite(rails.get("add_fraction")) or 0.25
        plan["starter_fraction_adjusted"] = starter
        plan["add_fraction_adjusted"] = add
    risk_rule = _finite(rails.get("risk_per_trade_pct"))
    if risk_rule is not None:
        plan["risk_rule_pct"] = risk_rule
    _refresh_plan_explanation(plan, rails)
    return plan


def _refresh_plan_explanation(plan: dict[str, Any], rails: dict[str, Any]) -> None:
    hard_stop = _finite(plan.get("hard_stop_pct"))
    scale = _finite(plan.get("size_scale_vs_normal"))
    risk_rule = _finite(plan.get("risk_rule_pct"))
    default_stop = _finite(rails.get("default_hard_stop_pct"))
    if default_stop is None:
        default_stop = _finite(rails.get("hard_stop_pct"))
    if hard_stop is None:
        hard_stop = default_stop if default_stop is not None else -12.0
    if scale is None:
        scale = 1.0
    if risk_rule is None:
        risk_rule = 2.0
    if default_stop is None:
        default_stop = -12.0
    tier = plan.get("tier")
    if tier == 1:
        plan["explanation"] = (
            f"Tier 1 uses a {hard_stop:.0f}% hard stop and {scale:.2f}x size so dollar risk "
            f"matches a {default_stop:.0f}% stop at normal size ({risk_rule:.0f}% risk rule). "
            f"{DISPLAY_PLANNING_NOTE}."
        )
    elif tier in (2, 3, 4):
        plan["explanation"] = (
            f"Tier {tier} uses a {hard_stop:.0f}% hard stop and {scale:.2f}x normal starter size "
            f"({risk_rule:.0f}% risk rule). {DISPLAY_PLANNING_NOTE}."
        )
    else:
        plan["explanation"] = (
            f"Unclassified names use the default {hard_stop:.0f}% hard stop and {scale:.2f}x size "
            f"({risk_rule:.0f}% risk rule). {DISPLAY_PLANNING_NOTE}."
        )


def _rails_note(config: dict[str, Any]) -> str:
    tier1_stop = _finite(config.get("tier1_hard_stop_pct"))
    if tier1_stop is None:
        tier1_stop = -25.0
    tier1_scale = _finite(config.get("tier1_size_scale"))
    if tier1_scale is None:
        tier1_scale = 0.48
    default_stop = _finite(config.get("default_hard_stop_pct"))
    if default_stop is None:
        default_stop = _finite(config.get("hard_stop_pct"))
    if default_stop is None:
        default_stop = -12.0
    risk_rule = _finite(config.get("risk_per_trade_pct"))
    if risk_rule is None:
        risk_rule = 2.0
    return (
        f"Tier 1: {tier1_stop:.0f}% hard stop and {tier1_scale:.2f}x starter size so dollar risk "
        f"matches a {default_stop:.0f}% stop at normal size ({risk_rule:.0f}% risk rule). "
        f"Tiers 2-4: {default_stop:.0f}% and 1.0x. {DISPLAY_PLANNING_NOTE}."
    )


def _stop_level(entry: dict[str, Any], rails: dict[str, Any]) -> tuple[float | None, bool]:
    stop = _positive(entry.get("stop"))
    if stop is not None:
        return stop, False
    stop_high = _positive(entry.get("stop_high"))
    stop_low = _positive(entry.get("stop_low"))
    if stop_high is not None:
        return stop_high, False
    if stop_low is not None:
        return stop_low, False
    starter_low = _positive(entry.get("starter_low"))
    starter_high = _positive(entry.get("starter_high"))
    hard_stop_pct = _finite(_tier_plan(entry, rails).get("hard_stop_pct"))
    if hard_stop_pct is None:
        hard_stop_pct = _finite(rails.get("hard_stop_pct"))
    if starter_low is None or starter_high is None or hard_stop_pct is None:
        return None, False
    mid = (starter_low + starter_high) / 2.0
    derived = mid * (1.0 + hard_stop_pct / 100.0)
    return (derived if derived > 0 else None), True


def tier_stop_floor(entry: dict[str, Any], rails: dict[str, Any]) -> tuple[float | None, float | None]:
    """Lowest stop the tier rule allows, measured from the planned entry (starter low).

    Tier 1: -25% at 0.48x size. Tiers 2-4: -12%. Returns (floor_price, hard_stop_pct).
    """
    basis = _positive(entry.get("starter_low"))
    pct = _finite(_tier_plan(entry, rails).get("hard_stop_pct"))
    if basis is None or pct is None:
        return None, pct
    floor = basis * (1.0 + pct / 100.0)
    return (round(floor, 2) if floor > 0 else None), pct


def apply_tier_stop_rule(
    entry: dict[str, Any], rails: dict[str, Any], stop: float | None
) -> tuple[float | None, bool]:
    """Raise a configured stop that sits wider than the tier hard stop below the entry basis.

    A tighter structural stop is kept. Returns (stop, adjusted).
    """
    floor, _pct = tier_stop_floor(entry, rails)
    if stop is None or floor is None:
        return stop, False
    if stop < floor - 0.005:
        return floor, True
    return stop, False


def _add_levels(entry: dict[str, Any]) -> list[float]:
    levels: list[float] = []
    raw_adds = entry.get("adds")
    if isinstance(raw_adds, list):
        for item in raw_adds:
            number = _positive(item)
            if number is not None:
                levels.append(number)
    zone = entry.get("adds_zone")
    if isinstance(zone, list):
        for item in zone:
            number = _positive(item)
            if number is not None and number not in levels:
                levels.append(number)
    levels.sort()
    return levels


def classify_zone(
    last_close: float | None,
    *,
    floor: float | None,
    starter_low: float | None,
    starter_high: float | None,
    stop: float | None,
    adds: list[float],
) -> str:
    if last_close is None:
        return ZONE_UNAVAILABLE
    if stop is not None and last_close <= stop:
        return ZONE_BELOW_STOP
    if floor is not None and last_close < floor:
        return ZONE_BELOW_FLOOR
    if starter_low is not None and starter_high is not None and starter_low <= last_close <= starter_high:
        return ZONE_IN_STARTER
    if starter_low is not None and last_close < starter_low:
        return ZONE_BELOW_STARTER
    first_add = adds[0] if adds else None
    if first_add is not None and last_close >= first_add:
        return ZONE_AT_ADD
    return ZONE_BETWEEN


def zone_payload(zone: str) -> dict[str, str]:
    meta = ZONE_META.get(zone) or ZONE_META[ZONE_UNAVAILABLE]
    return {"id": zone if zone in ZONE_META else ZONE_UNAVAILABLE, "label": meta["label"], "color": meta["color"]}


def trading_days_between(start: date, end: date) -> int:
    if end == start:
        return 0
    step = 1 if end > start else -1
    cursor = start
    count = 0
    while cursor != end:
        cursor = cursor + timedelta(days=step)
        if cursor.weekday() < 5:
            count += step
    return count


def days_to_event(as_of: date, target: date | None, urgency_days: int) -> dict[str, Any]:
    if target is None:
        return {
            "target": None,
            "calendar_days": None,
            "trading_days": None,
            "urgent": False,
        }
    calendar_days = (target - as_of).days
    return {
        "target": target.isoformat(),
        "calendar_days": calendar_days,
        "trading_days": trading_days_between(as_of, target),
        "urgent": 0 <= calendar_days <= urgency_days,
    }


def sizing_plan_r(entry: dict[str, Any], rails: dict[str, Any], stop: float | None) -> dict[str, Any]:
    starter_low = _positive(entry.get("starter_low"))
    starter_high = _positive(entry.get("starter_high"))
    plan = _tier_plan(entry, rails)
    scale = _finite(plan.get("size_scale_vs_normal")) or 1.0
    starter_fraction = (_finite(rails.get("starter_fraction")) or 0.5) * scale
    add_fraction = (_finite(rails.get("add_fraction")) or 0.25) * scale
    rail_pct = _finite(rails.get("add_max_above_entry_pct"))
    if rail_pct is None:
        rail_pct = 20.0
    entry_price = starter_low
    risk_per_share = None
    if entry_price is not None and stop is not None and entry_price > stop:
        risk_per_share = entry_price - stop
    rail_price = entry_price * (1.0 + rail_pct / 100.0) if entry_price is not None else None
    adds_out: list[dict[str, Any]] = []
    for level in _add_levels(entry):
        pct_above = None
        if entry_price is not None and entry_price > 0:
            pct_above = 100.0 * (level / entry_price - 1.0)
        within = rail_price is not None and level <= rail_price + 1e-9
        adds_out.append(
            {
                "level": level,
                "pct_above_entry": pct_above,
                "within_add_rail": within,
            }
        )
    return {
        "entry": entry_price,
        "entry_basis": "starter_low",
        "starter_mid": ((starter_low + starter_high) / 2.0)
        if starter_low is not None and starter_high is not None
        else None,
        "stop": stop,
        "risk_per_share": risk_per_share,
        "starter_fraction": starter_fraction,
        "add_fraction": add_fraction,
        "size_scale_vs_normal": scale,
        "hard_stop_pct": plan.get("hard_stop_pct"),
        "risk_rule_pct": plan.get("risk_rule_pct"),
        "catalyst_tier": plan.get("tier"),
        "starter_risk_r": starter_fraction,
        "add_risk_r": add_fraction,
        "starter_risk_per_share": (starter_fraction * risk_per_share) if risk_per_share is not None else None,
        "add_risk_per_share": (add_fraction * risk_per_share) if risk_per_share is not None else None,
        "add_max_above_entry_pct": rail_pct,
        "add_rail_price": rail_price,
        "adds": adds_out,
        "all_adds_within_rail": all(item["within_add_rail"] for item in adds_out) if adds_out else None,
        "plan": rails.get("sizing_plan"),
    }


def _empty_filing(ticker: str) -> dict[str, Any]:
    return {
        "available": False,
        "event_count": 0,
        "latest_event_date": None,
        "latest_headline": None,
        "api_href": f"/api/filing-intel/ticker/{ticker}",
        "ui_anchor": "#filingIntelSection",
        "ui_href": f"/?screen=research&section=filings&ticker={ticker}",
    }


def load_filing_intel(ticker: str, db_path: Path | None = None) -> dict[str, Any]:
    payload = _empty_filing(ticker)
    path = db_path or filing_db_path()
    if not path.is_file():
        return payload
    try:
        uri = path.resolve().as_uri() + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
    except sqlite3.Error as exc:
        LOG.warning("Filing Intel store unavailable: %s", exc)
        return payload
    try:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "fi_events" not in tables:
            return payload
        count_row = conn.execute("SELECT COUNT(*) FROM fi_events WHERE ticker = ?", (ticker,)).fetchone()
        latest = conn.execute(
            "SELECT event_date, summary FROM fi_events WHERE ticker = ? ORDER BY event_date DESC, id DESC LIMIT 1",
            (ticker,),
        ).fetchone()
        payload["available"] = True
        payload["event_count"] = int(count_row[0] if count_row else 0)
        if latest:
            payload["latest_event_date"] = latest[0]
            payload["latest_headline"] = latest[1]
        return payload
    except sqlite3.Error as exc:
        LOG.warning("Filing Intel query failed for %s: %s", ticker, exc)
        return _empty_filing(ticker)
    finally:
        conn.close()


def _is_stale(last_date: str | None, as_of: date) -> bool:
    parsed = _parse_iso_date(last_date)
    if parsed is None:
        return True
    return (as_of - parsed).days >= STALE_CALENDAR_DAYS


def build_iwm_gate(as_of: date, rails: dict[str, Any]) -> dict[str, Any]:
    window = int(rails.get("sma_window") or 200)
    series = load_daily_closes(str(rails.get("benchmark") or "IWM"), as_of)
    last_close = series.get("last_close")
    sma200 = sma(series.get("closes") or [], window)
    pct_gap = None
    if last_close is not None and sma200:
        pct_gap = 100.0 * (float(last_close) / float(sma200) - 1.0)
    gate_open = False
    if last_close is None or sma200 is None:
        state = "CASH"
        banner = UNAVAILABLE_BANNER
    elif float(last_close) >= float(sma200):
        gate_open = True
        state = "RISK_ON"
        banner = None
    else:
        state = "CASH"
        banner = CASH_BANNER
    return {
        "ticker": str(rails.get("benchmark") or "IWM"),
        "last_close": last_close,
        "last_date": series.get("last_date"),
        "sma200": sma200,
        "pct_gap": pct_gap,
        "gate_open": gate_open,
        "state": state,
        "as_of": series.get("last_date") or as_of.isoformat(),
        "stale": _is_stale(series.get("last_date"), as_of) if not series.get("missing") else True,
        "missing": bool(series.get("missing")),
        "banner": banner,
        "rule": rails.get("gate"),
    }


def _next_add(last_close: float | None, adds: list[float]) -> float | None:
    if not adds:
        return None
    if last_close is None:
        return adds[0]
    for level in adds:
        if last_close < level:
            return level
    return adds[-1]


def build_row(entry: dict[str, Any], rails: dict[str, Any], as_of: date) -> dict[str, Any]:
    ticker = _normalize_ticker(entry.get("ticker"))
    series = load_daily_closes(ticker, as_of) if ticker else {"missing": True, "last_close": None, "last_date": None}
    last_close = series.get("last_close")
    floor = _floor_level(entry)
    stop, stop_derived = _stop_level(entry, rails)
    stop, stop_rule_adjusted = apply_tier_stop_rule(entry, rails, stop)
    adds = _add_levels(entry)
    starter_low = _positive(entry.get("starter_low"))
    starter_high = _positive(entry.get("starter_high"))
    zone_id = classify_zone(
        float(last_close) if last_close is not None else None,
        floor=floor,
        starter_low=starter_low,
        starter_high=starter_high,
        stop=stop,
        adds=adds,
    )
    target = _parse_iso_date(entry.get("trim_before") or entry.get("earnings_approx"))
    urgency_days = int(rails.get("urgency_calendar_days") or 10)
    next_add = _next_add(float(last_close) if last_close is not None else None, adds)
    dist_starter = None
    if last_close is not None and starter_low is not None and starter_high is not None:
        price = float(last_close)
        if starter_low <= price <= starter_high:
            dist_starter = 0.0
        elif price < starter_low:
            dist_starter = _pct_from_price(price, starter_low)
        else:
            dist_starter = _pct_from_price(price, starter_high)
    raw_tags = entry.get("tags")
    tags = [str(tag) for tag in raw_tags] if isinstance(raw_tags, list) else []
    last_date = series.get("last_date")
    last_date_text = last_date if isinstance(last_date, str) else None
    tier_plan = _tier_plan(entry, rails)
    return {
        "ticker": ticker,
        "catalyst_tier": tier_plan.get("tier"),
        "hard_stop_pct": tier_plan.get("hard_stop_pct"),
        "size_scale_vs_normal": tier_plan.get("size_scale_vs_normal"),
        "stop_and_sizing_plan": tier_plan,
        "tags": tags,
        "cyclical_exception": "Cyclical exception" in tags,
        "action_label": entry.get("action_label"),
        "floor": _finite(entry.get("floor")),
        "floor_low": _finite(entry.get("floor_low")),
        "floor_high": _finite(entry.get("floor_high")),
        "starter_low": starter_low,
        "starter_high": starter_high,
        "stop": _finite(entry.get("stop")),
        "stop_low": _finite(entry.get("stop_low")),
        "stop_high": _finite(entry.get("stop_high")),
        "stop_used": stop,
        "stop_derived": stop_derived,
        "stop_rule_adjusted": stop_rule_adjusted,
        "adds": [level for level in (_positive(item) for item in (entry.get("adds") or [])) if level is not None]
        if isinstance(entry.get("adds"), list)
        else [],
        "adds_zone": [
            level for level in (_positive(item) for item in (entry.get("adds_zone") or [])) if level is not None
        ]
        if isinstance(entry.get("adds_zone"), list)
        else [],
        "earnings_approx": entry.get("earnings_approx"),
        "trim_before": entry.get("trim_before"),
        "last_close": last_close,
        "last_date": last_date_text,
        "stale": _is_stale(last_date_text, as_of) if not series.get("missing") else True,
        "missing": bool(series.get("missing")),
        "zone_status": zone_payload(zone_id),
        "distances": {
            "floor_pct": _pct_from_price(float(last_close) if last_close is not None else None, floor),
            "starter_pct": dist_starter,
            "stop_pct": _pct_from_price(float(last_close) if last_close is not None else None, stop),
            "next_add_pct": _pct_from_price(float(last_close) if last_close is not None else None, next_add),
            "next_add": next_add,
        },
        "days_to_trim": days_to_event(as_of, target, urgency_days),
        "sizing_plan_r": sizing_plan_r(entry, rails, stop),
        "sector": _lookup_bench_sector(entry, ticker),
        "filing_intel": load_filing_intel(ticker) if ticker else _empty_filing(""),
    }



def _lookup_bench_sector(entry: dict[str, Any], ticker: str) -> str | None:
    raw = str(entry.get("sector") or "").strip()
    if raw:
        return raw
    if not ticker:
        return None
    profile_path = Path.home() / ".tradingbot" / "platform_data" / "secdata" / "profile" / f"{ticker}.json"
    if not profile_path.is_file():
        return None
    try:
        payload = json.loads(profile_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        return None
    if not isinstance(payload, dict):
        return None
    desc = str(payload.get("sic_description") or payload.get("sic_division") or "").strip()
    return desc or None


def rails_summary(config: dict[str, Any]) -> dict[str, Any]:
    return {
        "system": config.get("system"),
        "direction": config.get("direction"),
        "gate": config.get("gate"),
        "min_slots": config.get("min_slots"),
        "max_slots": config.get("max_slots"),
        "max_slots_label": config.get("max_slots_label") or "4-6",
        "hard_stop_pct": config.get("hard_stop_pct"),
        "risk_per_trade_pct": config.get("risk_per_trade_pct", 2.0),
        "default_hard_stop_pct": config.get("default_hard_stop_pct", config.get("hard_stop_pct")),
        "tier1_hard_stop_pct": config.get("tier1_hard_stop_pct", -25.0),
        "tier1_size_scale": config.get("tier1_size_scale", 0.48),
        "max_position_pct": config.get("max_position_pct"),
        "add_max_above_entry_pct": config.get("add_max_above_entry_pct"),
        "pre_earnings_trim": bool(config.get("pre_earnings_trim")),
        "sizing_plan": config.get("sizing_plan"),
        "schema_version": config.get("schema_version"),
        "rails_note": _rails_note(config),
    }


def build_ready_bench(*, as_of: str | date | None = None) -> dict[str, Any]:
    cutoff = parse_as_of(as_of)
    config = load_config()
    rails = rails_summary(config)
    rows = [build_row(entry, config, cutoff) for entry in config.get("bench") or [] if isinstance(entry, dict)]
    gate = build_iwm_gate(cutoff, config)
    return {
        "schema_id": SCHEMA_ID,
        "display_only": True,
        "execution_enabled": False,
        "as_of": cutoff.isoformat(),
        "config_error": config.get("error"),
        "rails": rails,
        "iwm_gate": gate,
        "cash_banner": gate.get("banner"),
        "rows": rows,
        "count": len(rows),
        "places_order": False,
        "promotion": False,
    }
