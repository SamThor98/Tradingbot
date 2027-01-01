"""Read-only ticker hub: join every local research stream for one name.

Each section loads independently and fails closed with a clear empty state.
Missing caches stay missing. This module never fetches paid data, never
opens a broker session, and never places orders.
"""

from __future__ import annotations

import logging
import math
import re
import threading
import time
from datetime import date
from pathlib import Path
from typing import Any, Callable

from core.point_in_time import market_today

LOG = logging.getLogger(__name__)

TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
SKILL_DIR = Path(__file__).resolve().parents[1]
CACHE_TTL_SEC = 30.0
NO_DATA = "No data yet"
SCHEMA_ID = "ticker_hub_v1"

SECTION_ORDER: tuple[str, ...] = (
    "price_action",
    "capital_flow",
    "four_pillar_brief",
    "catalysts",
    "filing_intel",
    "xbrl_inflection",
    "insiders",
    "institutions",
    "short_interest",
    "earnings",
    "sic_profile",
    "company_history",
    "journal",
    "bench",
    "peers",
    "synapses",
)

SECTION_META: dict[str, dict[str, str]] = {
    "price_action": {
        "title": "Price chart and key levels",
        "why": "Price action shows whether the tape is confirming a thesis: trend versus the 50- and 200-day lines, and whether key levels are holding.",
    },
    "capital_flow": {
        "title": "Capital flow and personality",
        "why": "Heavy up-day volume and a stock's short-timeframe personality show whether capital is actually flowing in.",
    },
    "four_pillar_brief": {
        "title": "Four-pillar brief",
        "why": "Sam's four pillars — capital flow, price confirmation, catalyst significance, and business inflection — are the thesis checklist.",
    },
    "catalysts": {
        "title": "Catalysts and tiers",
        "why": "Tier 1 and 2 events can move a business. Tier 4 noise should not drive a thesis.",
    },
    "filing_intel": {
        "title": "Filing Intel",
        "why": "What changed in SEC filings, including stored AI summaries, is the primary document trail.",
    },
    "xbrl_inflection": {
        "title": "XBRL fundamentals and inflection",
        "why": "Quarterly revenue, margins, and losses show whether the business is about to inflect.",
    },
    "insiders": {
        "title": "Insider transactions",
        "why": "Open-market insider buying is a low-weight Pillar 1 input. Absence is not a sell signal.",
    },
    "company_history": {
        "title": "Company history and theses",
        "why": "Operating history and recorded theses keep the story grounded in what the company actually reported.",
    },
    "journal": {
        "title": "Journal entries",
        "why": "Prior took/passed decisions record what was already considered for this name.",
    },
    "bench": {
        "title": "Bench status and levels",
        "why": "Ready-bench membership, starter zone, stop, and add levels are the stored research plan, not an order.",
    },
    "peers": {
        "title": "SIC industry peers",
        "why": "Related names in the same SIC industry help compare a thesis against the rest of the group.",
    },
    "institutions": {
        "title": "13F holder changes",
        "why": "Quarterly 13F filings show whether large institutions added or cut the name. The data is delayed.",
    },
    "short_interest": {
        "title": "FINRA short interest",
        "why": "Shares short and days-to-cover show crowding. A falling short interest can confirm covering, not a buy signal by itself.",
    },
    "earnings": {
        "title": "Earnings dates",
        "why": "Confirmed and estimated earnings dates tell you when the next fundamental print can change the thesis.",
    },
    "sic_profile": {
        "title": "SIC sector and industry",
        "why": "The SEC SIC code places the company in an industry so you can compare it with peers rather than the whole market.",
    },
    "synapses": {
        "title": "Cross-stream synapses",
        "why": "Named rules compare cached streams. A synapse is a research question, not proven alpha.",
    },
}

TIER_KEYWORDS: tuple[tuple[int, tuple[str, ...]], ...] = (
    (
        1,
        (
            "phase 3",
            "phase iii",
            "pdufa",
            "fda approval",
            "fda decision",
            "buyout",
            "acquisition",
            "merger",
            "tender offer",
        ),
    ),
    (2, ("earnings", "guidance", "outlook", "phase 2", "phase ii", "contract", "customer win")),
    (3, ("investor day", "analyst day", "conference")),
    (4, ("price target", "price-target", "upgrade", "downgrade", "initiates coverage")),
)

_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_CACHE_LOCK = threading.Lock()
_BUILD_LOCKS: dict[str, list[Any]] = {}
CACHE_MAX_ENTRIES = 32


def _store_ticker_hub(cache_key: str, now: float, payload: dict[str, Any]) -> None:
    with _CACHE_LOCK:
        current = time.monotonic()
        for key in [k for k, (stored, _) in _CACHE.items() if current - stored > CACHE_TTL_SEC]:
            del _CACHE[key]
        _CACHE.pop(cache_key, None)
        _CACHE[cache_key] = (now, payload)
        while len(_CACHE) > CACHE_MAX_ENTRIES:
            del _CACHE[next(iter(_CACHE))]


def normalize_ticker(value: Any) -> str:
    symbol = str(value or "").strip().upper()
    return symbol if TICKER_RE.fullmatch(symbol) else ""


def normalize_as_of(value: Any) -> str:
    today = market_today()
    if value is None or str(value).strip() == "":
        return today
    text = str(value).strip()
    try:
        stamp = date.fromisoformat(text).isoformat()
    except ValueError as exc:
        raise ValueError("invalid as_of") from exc
    if stamp > today:
        raise ValueError("invalid as_of")
    return stamp


def _like_literal(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def clear_ticker_hub_cache() -> None:
    with _CACHE_LOCK:
        _CACHE.clear()


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _round(value: float | None, digits: int = 4) -> float | None:
    if value is None:
        return None
    return round(value, digits)


def _as_of_from_index(stamp: Any) -> str | None:
    if stamp is None:
        return None
    if hasattr(stamp, "date"):
        try:
            return stamp.date().isoformat()
        except Exception:
            return str(stamp)[:10]
    text = str(stamp)[:10]
    return text if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text) else None


def empty_section(
    section_id: str, *, message: str = NO_DATA, as_of: str | None = None, source: str | None = None
) -> dict[str, Any]:
    meta = SECTION_META[section_id]
    return {
        "id": section_id,
        "title": meta["title"],
        "why": meta["why"],
        "status": "no_data",
        "as_of": as_of,
        "source": source,
        "message": message,
        "data": None,
    }


def ok_section(
    section_id: str,
    data: dict[str, Any],
    *,
    as_of: str | None,
    source: str,
    status: str = "ok",
    message: str | None = None,
) -> dict[str, Any]:
    meta = SECTION_META[section_id]
    return {
        "id": section_id,
        "title": meta["title"],
        "why": meta["why"],
        "status": status,
        "as_of": as_of,
        "source": source,
        "message": message,
        "data": data,
    }


def _load_section(section_id: str, loader: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        payload = loader()
        if not isinstance(payload, dict) or payload.get("id") != section_id:
            return empty_section(section_id, message="Section payload was invalid.")
        return payload
    except Exception as exc:
        LOG.warning("ticker hub section %s failed: %s", section_id, exc)
        return empty_section(section_id, message="This stream could not be loaded.")


def _bars_frame(ticker: str, as_of: str, fixture_dir: Path | None = None) -> tuple[Any, str | None]:
    from core.filing_intel.prices import load_daily_bars_with_source

    frame, source = load_daily_bars_with_source(
        ticker,
        skill_dir=SKILL_DIR,
        as_of=as_of,
        fixture_dir=fixture_dir,
        allow_fetch=False,
    )
    return frame, source


def _ohlc_ok(open_px: float | None, high: float | None, low: float | None, close: float) -> bool:
    if high is not None and low is not None and high < low:
        return False
    if high is not None and close > high:
        return False
    if low is not None and close < low:
        return False
    if open_px is not None and high is not None and open_px > high:
        return False
    if open_px is not None and low is not None and open_px < low:
        return False
    return True


def _frame_rows(frame: Any) -> list[dict[str, Any]]:
    if frame is None or getattr(frame, "empty", True):
        return []
    rows: list[dict[str, Any]] = []
    for stamp, row in frame.iterrows():
        close = _finite(row.get("close"))
        if close is None:
            continue
        open_px = _finite(row.get("open"))
        high = _finite(row.get("high"))
        low = _finite(row.get("low"))
        if not _ohlc_ok(open_px, high, low, close):
            continue
        rows.append(
            {
                "date": _as_of_from_index(stamp),
                "open": open_px,
                "high": high,
                "low": low,
                "close": close,
                "volume": _finite(row.get("volume")),
            }
        )
    return rows


def _sma(values: list[float], window: int) -> float | None:
    if len(values) < window:
        return None
    return math.fsum(values[-window:]) / window


def _return_over(closes: list[float], sessions: int) -> float | None:
    if len(closes) <= sessions or closes[-1 - sessions] == 0:
        return None
    return (closes[-1] / closes[-1 - sessions]) - 1.0


def load_price_action(ticker: str, as_of: str, *, fixture_dir: Path | None = None) -> dict[str, Any]:
    frame, source = _bars_frame(ticker, as_of, fixture_dir)
    rows = _frame_rows(frame)
    if not rows:
        return empty_section("price_action", source=source)
    closes = [float(row["close"]) for row in rows]
    last = rows[-1]
    sma50 = _sma(closes, 50)
    sma200 = _sma(closes, 200)
    window_20 = rows[-20:] if len(rows) >= 20 else rows
    window_252 = rows[-252:] if len(rows) >= 252 else rows
    highs_20 = [row["high"] for row in window_20 if row.get("high") is not None]
    lows_20 = [row["low"] for row in window_20 if row.get("low") is not None]
    highs_52 = [row["high"] for row in window_252 if row.get("high") is not None]
    lows_52 = [row["low"] for row in window_252 if row.get("low") is not None]
    series = rows[-252:]
    data = {
        "last_close": last["close"],
        "last_date": last["date"],
        "sma50": _round(sma50, 4),
        "sma200": _round(sma200, 4),
        "distance_sma50_pct": _round(((last["close"] / sma50) - 1.0) * 100.0, 2) if sma50 else None,
        "distance_sma200_pct": _round(((last["close"] / sma200) - 1.0) * 100.0, 2) if sma200 else None,
        "return_1m": _round(_return_over(closes, 21), 4),
        "return_3m": _round(_return_over(closes, 63), 4),
        "return_6m": _round(_return_over(closes, 126), 4),
        "levels": {
            "high_20d": max(highs_20) if highs_20 else None,
            "low_20d": min(lows_20) if lows_20 else None,
            "high_52w": max(highs_52) if highs_52 else None,
            "low_52w": min(lows_52) if lows_52 else None,
        },
        "bars": series,
        "bar_count": len(rows),
    }
    status = "ok" if sma50 is not None else "partial"
    return ok_section("price_action", data, as_of=last["date"], source=source or "local_bar_cache", status=status)


def _up_down_volume_ratio(rows: list[dict[str, Any]], length: int = 20) -> float | None:
    window = rows[-length:] if len(rows) >= length else rows
    if len(window) < 5:
        return None
    up = 0.0
    down = 0.0
    prev = None
    for row in window:
        close = row.get("close")
        volume = row.get("volume") or 0.0
        if prev is not None and close is not None:
            if close > prev:
                up += volume
            elif close < prev:
                down += volume
        prev = close
    if down <= 0:
        return None if up <= 0 else 99.0
    return up / down


def _accumulation_days(rows: list[dict[str, Any]], length: int = 20) -> int | None:
    window = rows[-length:] if len(rows) >= length else rows
    if len(window) < 5:
        return None
    volumes = [row.get("volume") or 0.0 for row in window]
    avg = sum(volumes) / len(volumes) if volumes else 0.0
    count = 0
    prev = None
    for row in window:
        close = row.get("close")
        volume = row.get("volume") or 0.0
        if prev is not None and close is not None and close > prev and avg > 0 and volume >= 1.2 * avg:
            count += 1
        prev = close
    return count


def _personality_from_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    window = rows[-20:] if len(rows) >= 20 else rows
    if len(window) < 8:
        return {"summary": None, "gap_fill_rate": None, "median_pullback_pct": None}
    gaps = 0
    filled = 0
    pullbacks: list[float] = []
    peak = window[0]["close"]
    for idx, row in enumerate(window):
        close = row["close"]
        if close > peak:
            peak = close
        if peak:
            pullbacks.append(((peak - close) / peak) * 100.0)
        if idx == 0:
            continue
        prev_close = window[idx - 1]["close"]
        open_px = row.get("open")
        if prev_close and open_px and abs((open_px / prev_close) - 1.0) >= 0.01:
            gaps += 1
            low = row.get("low") or close
            high = row.get("high") or close
            if open_px > prev_close and low <= prev_close:
                filled += 1
            elif open_px < prev_close and high >= prev_close:
                filled += 1
    median_pb = sorted(pullbacks)[len(pullbacks) // 2] if pullbacks else None
    fill_rate = (filled / gaps) if gaps else None
    if median_pb is not None and median_pb <= 3:
        summary = "Tight pullbacks; dips have been shallow."
    elif median_pb is not None and median_pb <= 6:
        summary = "Normal pullbacks; the name usually retraces a few percent."
    elif median_pb is not None:
        summary = "Wide pullbacks; the tape has been loose."
    else:
        summary = None
    return {
        "summary": summary,
        "gap_fill_rate": _round(fill_rate, 3),
        "median_pullback_pct": _round(median_pb, 2),
        "window": len(window),
    }


def load_capital_flow(ticker: str, as_of: str, *, fixture_dir: Path | None = None) -> dict[str, Any]:
    frame, source = _bars_frame(ticker, as_of, fixture_dir)
    rows = _frame_rows(frame)
    wave5_flow = None
    wave5_personality = None
    try:
        from core.capital_flow_scanner import score_bars

        wave5_flow = score_bars(ticker, rows)
    except Exception:
        wave5_flow = None
    try:
        from core.stock_personality import compute_stock_personality

        wave5_personality = compute_stock_personality(ticker, bars=rows)
    except Exception:
        wave5_personality = None
    if not rows and not wave5_flow and not wave5_personality:
        return empty_section("capital_flow", source=source)
    ratio = None
    accum = None
    score = None
    if isinstance(wave5_flow, dict):
        ratio = _finite(wave5_flow.get("up_down_volume_ratio") or wave5_flow.get("ud_vol_ratio"))
        accum = wave5_flow.get("accumulation_days")
        score = wave5_flow.get("score") or wave5_flow.get("flow_score")
    if ratio is None:
        ratio = _up_down_volume_ratio(rows)
    if accum is None:
        accum = _accumulation_days(rows)
    personality = wave5_personality if isinstance(wave5_personality, dict) else _personality_from_rows(rows)
    last_date = rows[-1]["date"] if rows else as_of
    data = {
        "up_down_volume_ratio": _round(ratio, 3),
        "accumulation_days": accum,
        "flow_score": score,
        "personality": personality,
        "wave5_flow_used": bool(wave5_flow),
        "wave5_personality_used": bool(wave5_personality),
    }
    status = "ok" if ratio is not None else "partial"
    return ok_section("capital_flow", data, as_of=last_date, source=source or "local_bar_cache", status=status)


def _keyword_in_text(keyword: str, blob: str) -> bool:
    needle = str(keyword or "").strip().lower()
    if not needle or not blob:
        return False
    pattern = rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])"
    for match in re.finditer(pattern, blob):
        rest = blob[match.end() : match.end() + 8]
        if needle in {"phase 2", "phase-2", "phase ii"} and (
            rest.startswith("/") or rest.startswith("-3") or rest.startswith("/3")
        ):
            continue
        if needle == "conference" and rest.startswith(" call"):
            continue
        if needle == "upgrade" and rest.startswith(" cycle"):
            continue
        return True
    return False


def classify_catalyst_tier(text: str | None, *, form_type: str | None = None) -> dict[str, Any]:
    try:
        from core.catalyst_tiers import classify_catalyst_tier as wave5_classify

        classified = wave5_classify(text=text, form_type=form_type)
        if isinstance(classified, dict) and classified.get("tier"):
            return classified
    except Exception:
        pass
    blob = f"{text or ''} {form_type or ''}".lower()
    labels = {1: "T1 Binary", 2: "T2 Major", 3: "T3 Minor", 4: "T4 Noise"}
    if re.search(r"(?<![a-z0-9])phase[\s-]*2[\s/-]+3(?![a-z0-9])", blob) or re.search(
        r"(?<![a-z0-9])phase[\s-]*ii[\s/-]+iii(?![a-z0-9])", blob
    ):
        return {"tier": 1, "label": labels[1], "source": "keyword"}
    for tier, keywords in TIER_KEYWORDS:
        if any(_keyword_in_text(keyword, blob) for keyword in keywords):
            return {"tier": tier, "label": labels[tier], "source": "keyword"}
    if (form_type or "").upper() in {"8-K", "10-Q", "10-K"}:
        return {"tier": 2, "label": "T2 Major", "source": "form"}
    return {"tier": None, "label": "Unclassified", "source": "none"}


def _db_session():
    from webapp.db import SessionLocal

    return SessionLocal()


def load_filing_intel(ticker: str, as_of: str) -> dict[str, Any]:
    from sqlalchemy import select

    from core.filing_intel.changes import visible_events
    from core.filing_intel.store import model_to_dict
    from webapp.models import FiCompany, FiFiling

    db = _db_session()
    try:
        company = db.scalar(select(FiCompany).where(FiCompany.ticker == ticker))
        events = visible_events(db, as_of, ticker=ticker)
        filings = db.scalars(
            select(FiFiling).where(FiFiling.ticker == ticker).order_by(FiFiling.filing_date.desc()).limit(12)
        ).all()
        filings = [row for row in filings if (row.filing_date or "") <= as_of]
        if company is None and not events and not filings:
            return empty_section("filing_intel", source="filing_intel_store")
        event_rows = []
        for event in events[:20]:
            payload = model_to_dict(event)
            event_rows.append(
                {
                    "event_date": payload.get("event_date"),
                    "summary": payload.get("summary"),
                    "severity": payload.get("severity"),
                    "source": payload.get("source"),
                    "llm_used": bool(payload.get("llm_used")),
                    "change_type": payload.get("change_type"),
                    "accession": payload.get("accession"),
                }
            )
        latest = event_rows[0]["event_date"] if event_rows else (filings[0].filing_date if filings else None)
        data = {
            "company": model_to_dict(company) if company is not None else None,
            "events": event_rows,
            "filings": [
                {
                    "form": row.form,
                    "filing_date": row.filing_date,
                    "accession": row.accession,
                    "url": row.filing_url,
                }
                for row in filings
            ],
            "ai_summary_count": sum(1 for row in event_rows if row.get("llm_used")),
        }
        status = "ok" if event_rows or filings else "partial"
        return ok_section("filing_intel", data, as_of=latest, source="filing_intel_store", status=status)
    finally:
        db.close()


def _dated_catalyst_items(ticker: str) -> list[dict[str, Any]]:
    """Config-driven dated catalysts (e.g. ETON PDUFA dates) with days-to-event."""
    try:
        from core.dated_catalysts import events_for_ticker

        out: list[dict[str, Any]] = []
        for ev in events_for_ticker(ticker):
            out.append(
                {
                    "date": ev.get("date"),
                    "title": ev.get("event"),
                    "tier": ev.get("tier"),
                    "tier_label": ev.get("tier_label") or "Scheduled",
                    "source": ticker,
                    "event_type": ev.get("type"),
                    "days_until": ev.get("days_until"),
                    "urgency": ev.get("urgency"),
                    "verified": ev.get("verified"),
                    "estimated": ev.get("estimated"),
                    "source_url": ev.get("source_url"),
                    "note": ev.get("note"),
                    "scheduled": True,
                }
            )
        return out
    except Exception as exc:
        LOG.debug("ticker hub dated catalysts skipped: %s", exc)
        return []


def load_catalysts(ticker: str, as_of: str) -> dict[str, Any]:
    filing = load_filing_intel(ticker, as_of)
    items: list[dict[str, Any]] = []
    dated = _dated_catalyst_items(ticker)
    if filing.get("status") != "no_data" and isinstance(filing.get("data"), dict):
        for event in filing["data"].get("events") or []:
            classified = classify_catalyst_tier(str(event.get("summary") or ""), form_type=None)
            items.append(
                {
                    "date": event.get("event_date"),
                    "title": event.get("summary") or event.get("change_type") or "Filing event",
                    "tier": classified.get("tier"),
                    "tier_label": classified.get("label") or classified.get("short_label"),
                    "source": "filing_intel",
                }
            )
        for filing_row in filing["data"].get("filings") or []:
            if str(filing_row.get("form") or "").upper() in {"8-K", "10-Q", "10-K"}:
                classified = classify_catalyst_tier(filing_row.get("form"), form_type=filing_row.get("form"))
                items.append(
                    {
                        "date": filing_row.get("filing_date"),
                        "title": f"{filing_row.get('form')} filing",
                        "tier": classified.get("tier"),
                        "tier_label": classified.get("label") or classified.get("short_label"),
                        "source": "filing",
                    }
                )
    try:
        from core.cio_company_views import build_calendar

        calendar = build_calendar(as_of)
        for row in calendar.get("companies") or calendar.get("rows") or []:
            if str(row.get("ticker") or "").upper() != ticker:
                continue
            next_date = row.get("next_estimated") or row.get("next_date") or row.get("estimated_next")
            if next_date:
                items.append(
                    {
                        "date": str(next_date)[:10],
                        "title": "Earnings (estimated)" if row.get("estimated", True) else "Earnings",
                        "tier": 2,
                        "tier_label": "T2 Major",
                        "source": "earnings_calendar",
                    }
                )
    except Exception as exc:
        LOG.debug("ticker hub earnings calendar skipped: %s", exc)
    db = _db_session()
    try:
        from sqlalchemy import select

        from webapp.models import FiFloorScreen

        screen = db.scalar(
            select(FiFloorScreen)
            .where(FiFloorScreen.ticker == ticker, FiFloorScreen.screen_date <= as_of)
            .order_by(FiFloorScreen.screen_date.desc())
        )
        if screen is not None and screen.next_earnings_date:
            items.append(
                {
                    "date": screen.next_earnings_date,
                    "title": "Earnings (estimated)" if screen.next_earnings_estimated else "Earnings",
                    "tier": 2,
                    "tier_label": "T2 Major",
                    "source": "floor_screen",
                }
            )
    except Exception as exc:
        LOG.debug("ticker hub floor-screen earnings skipped: %s", exc)
    finally:
        db.close()
    if not items and not dated:
        return empty_section("catalysts", source="filing_intel_store")
    items.sort(key=lambda row: str(row.get("date") or ""), reverse=True)
    latest = items[0].get("date") if items else None
    dated_upcoming = sorted(
        [d for d in dated if not (isinstance(d.get("days_until"), int) and d["days_until"] < 0)],
        key=lambda d: str(d.get("date") or ""),
    )
    dated_past = [d for d in dated if d not in dated_upcoming]
    merged = dated_upcoming + items[:25] + dated_past
    return ok_section("catalysts", {"items": merged}, as_of=latest, source="filing_intel_store")


def _quarter_trend(quarters: list[dict[str, Any]]) -> dict[str, Any]:
    revenues = [_finite(row.get("revenue") or row.get("revenue_usd")) for row in quarters]
    revenues = [value for value in revenues if value is not None]
    margins = [_finite(row.get("gross_margin") or row.get("gross_margin_pct")) for row in quarters]
    margins = [value for value in margins if value is not None]
    incomes = [_finite(row.get("net_income") or row.get("net_income_usd")) for row in quarters]
    incomes = [value for value in incomes if value is not None]
    revenue_accel = None
    if len(revenues) >= 3:
        revenue_accel = revenues[-1] > revenues[-2] > revenues[-3]
    margin_turn = None
    if len(margins) >= 2:
        margin_turn = margins[-1] > margins[-2]
    losses_narrowing = None
    if len(incomes) >= 2 and incomes[-1] < 0:
        losses_narrowing = incomes[-1] > incomes[-2]
    return {
        "revenue_accelerating": revenue_accel,
        "margins_turning_up": margin_turn,
        "losses_narrowing": losses_narrowing,
        "quarter_count": len(quarters),
    }


def load_xbrl_inflection(ticker: str, as_of: str) -> dict[str, Any]:
    try:
        from core.secdata.service import fundamentals_payload

        payload = fundamentals_payload(ticker, as_of=as_of, allow_fetch=False)
        quarters = [row for row in (payload.get("quarters") or []) if isinstance(row, dict)]
        if not _wave6_unavailable(payload) and quarters:
            latest = payload.get("latest") if isinstance(payload.get("latest"), dict) else quarters[-1]
            trend = _quarter_trend(quarters)
            inflection = payload.get("inflection") if isinstance(payload.get("inflection"), dict) else {}
            data = {
                "snapshot": {
                    "as_of": payload.get("as_of"),
                    "period_end": latest.get("period_end") or latest.get("end"),
                    "ttm_revenue": latest.get("revenue") or latest.get("ttm_revenue"),
                    "revenue_yoy_pct": _as_pct(latest.get("revenue_yoy") or latest.get("revenue_yoy_pct")),
                    "gross_margin_pct": _as_pct(latest.get("gross_margin") or latest.get("gross_margin_pct")),
                    "operating_margin_pct": _as_pct(
                        latest.get("operating_margin") or latest.get("operating_margin_pct")
                    ),
                    "ttm_net_income": latest.get("net_income") or latest.get("ttm_net_income"),
                    "shares_diluted": latest.get("shares_outstanding")
                    or latest.get("shares")
                    or latest.get("shares_diluted"),
                    "shares_yoy_pct": _as_pct(latest.get("shares_yoy") or latest.get("shares_yoy_pct")),
                },
                "quarters": [
                    {
                        "period_end": row.get("period_end") or row.get("end"),
                        "revenue": row.get("revenue") or row.get("revenue_usd"),
                        "gross_margin": _as_pct(row.get("gross_margin") or row.get("gross_margin_pct")),
                        "operating_margin": _as_pct(row.get("operating_margin") or row.get("operating_margin_pct")),
                        "net_income": row.get("net_income") or row.get("net_income_usd"),
                    }
                    for row in quarters[-8:]
                ],
                "trend": trend,
                "inflection": inflection,
            }
            return ok_section(
                "xbrl_inflection",
                data,
                as_of=payload.get("as_of") or payload.get("accepted_at") or as_of,
                source=str(payload.get("source") or "sec_edgar_companyfacts"),
            )
    except Exception as exc:
        LOG.debug("ticker hub secdata fundamentals skipped: %s", exc)
    from sqlalchemy import select

    from core.filing_intel.store import model_to_dict
    from webapp.models import FiFundamentals

    quarters: list[dict[str, Any]] = []
    history_as_of = None
    try:
        from core.research_candidate_history_dispatch import assemble_reviewed_candidate_history

        if as_of >= "2026-12-29":
            history = assemble_reviewed_candidate_history(ticker, "2026-12-29")
            if isinstance(history, dict) and history.get("quarters"):
                quarters = [row for row in history.get("quarters") or [] if isinstance(row, dict)]
                history_as_of = history.get("as_of")
    except Exception as exc:
        LOG.debug("ticker hub candidate history skipped: %s", exc)
    if not quarters:
        try:
            from core.research_company_operating_history import assemble_company_operating_history
            from webapp.routes.research_desk import operator_company_operating_history_scope

            scope = operator_company_operating_history_scope()
            if scope:
                history = assemble_company_operating_history(ticker, as_of, scope, audience="operator")
                if isinstance(history, dict) and history.get("quarters"):
                    quarters = [row for row in history.get("quarters") or [] if isinstance(row, dict)]
                    history_as_of = history.get("as_of")
        except Exception as exc:
            LOG.debug("ticker hub frozen history skipped: %s", exc)

    db = _db_session()
    try:
        fund = db.scalar(
            select(FiFundamentals)
            .where(FiFundamentals.ticker == ticker, FiFundamentals.as_of <= as_of)
            .order_by(FiFundamentals.as_of.desc())
        )
        snapshot = model_to_dict(fund) if fund is not None else None
    finally:
        db.close()

    if not quarters and not snapshot:
        return empty_section("xbrl_inflection", source="fi_fundamentals")
    trend = _quarter_trend(quarters)
    data = {
        "snapshot": {
            "as_of": snapshot.get("as_of") if snapshot else None,
            "period_end": snapshot.get("period_end") if snapshot else None,
            "ttm_revenue": snapshot.get("ttm_revenue") if snapshot else None,
            "revenue_yoy_pct": snapshot.get("revenue_yoy_pct") if snapshot else None,
            "gross_margin_pct": snapshot.get("gross_margin_pct") if snapshot else None,
            "operating_margin_pct": snapshot.get("operating_margin_pct") if snapshot else None,
            "ttm_net_income": snapshot.get("ttm_net_income") if snapshot else None,
            "shares_diluted": snapshot.get("shares_diluted") if snapshot else None,
            "shares_yoy_pct": snapshot.get("shares_yoy_pct") if snapshot else None,
        }
        if snapshot
        else None,
        "quarters": [
            {
                "period_end": row.get("period_end") or row.get("end"),
                "revenue": row.get("revenue") or row.get("revenue_usd"),
                "gross_margin": row.get("gross_margin") or row.get("gross_margin_pct"),
                "operating_margin": row.get("operating_margin") or row.get("operating_margin_pct"),
                "net_income": row.get("net_income") or row.get("net_income_usd"),
            }
            for row in quarters[-8:]
        ],
        "trend": trend,
    }
    as_of_stamp = history_as_of or (snapshot.get("as_of") if snapshot else None)
    status = "ok" if quarters else "partial"
    message = None if quarters else "Latest XBRL snapshot is stored. Quarterly inflection needs more stored quarters."
    return ok_section(
        "xbrl_inflection",
        data,
        as_of=as_of_stamp,
        source="sec_xbrl_store",
        status=status,
        message=message,
    )


def _as_pct(value: Any) -> float | None:
    number = _finite(value)
    if number is None:
        return None
    return number * 100.0 if abs(number) <= 2 else number


def _wave6_unavailable(payload: dict[str, Any] | None) -> bool:
    if not isinstance(payload, dict):
        return True
    status = str(payload.get("status") or "")
    return status in {"", "no_data_yet", "invalid", "no_data"}


def load_insiders(ticker: str, as_of: str) -> dict[str, Any]:
    try:
        from core.secdata.service import insiders_payload

        payload = insiders_payload(ticker, as_of=as_of, allow_fetch=False)
        if not _wave6_unavailable(payload) and payload.get("transactions"):
            cluster = payload.get("cluster_buy")
            detected = bool(cluster.get("detected")) if isinstance(cluster, dict) else bool(cluster)
            return ok_section(
                "insiders",
                {
                    "transactions": list(payload.get("transactions") or [])[:30],
                    "cluster_buy": detected,
                    "cluster": cluster if isinstance(cluster, dict) else None,
                },
                as_of=payload.get("as_of") or payload.get("accepted_at") or as_of,
                source=str(payload.get("source") or "sec_edgar_form4"),
            )
    except Exception as exc:
        LOG.debug("ticker hub secdata insiders skipped: %s", exc)
    loaders: list[Callable[[], Any]] = []
    try:
        from core.platform_streams.sec_form4 import load_form4_for_ticker

        loaders.append(lambda: load_form4_for_ticker(ticker, as_of=as_of))
    except Exception:
        pass
    try:
        from core.sec_form4 import load_insider_transactions

        loaders.append(lambda: load_insider_transactions(ticker, as_of=as_of))
    except Exception:
        pass
    for loader in loaders:
        try:
            payload = loader()
        except Exception as exc:
            LOG.debug("ticker hub insider loader failed: %s", exc)
            continue
        if not payload:
            continue
        rows = payload.get("transactions") if isinstance(payload, dict) else payload
        if not rows:
            continue
        as_of_stamp = payload.get("as_of") if isinstance(payload, dict) else as_of
        return ok_section(
            "insiders",
            {
                "transactions": rows[:30],
                "cluster_buy": (
                    bool((payload.get("cluster_buy") or {}).get("detected"))
                    if isinstance(payload, dict) and isinstance(payload.get("cluster_buy"), dict)
                    else bool(payload.get("cluster_buy"))
                    if isinstance(payload, dict)
                    else False
                ),
            },
            as_of=as_of_stamp,
            source="sec_form4_store",
        )
    return empty_section("insiders", source="sec_form4_store", message="No insider Form 4 store is available yet.")


def load_company_history(ticker: str, as_of: str) -> dict[str, Any]:
    from sqlalchemy import select

    from core.filing_intel.store import model_to_dict
    from core.research_desk import load_notes
    from webapp.models import FiCompany

    db = _db_session()
    try:
        company = db.scalar(select(FiCompany).where(FiCompany.ticker == ticker))
        company_payload = model_to_dict(company) if company is not None else None
    finally:
        db.close()
    notes = [
        row
        for row in load_notes(SKILL_DIR)
        if str(row.get("ticker") or "").upper() == ticker and _note_visible_as_of(row, as_of)
    ]
    history = None
    try:
        from core.research_candidate_history_dispatch import assemble_reviewed_candidate_history

        candidate = assemble_reviewed_candidate_history(ticker, "2026-12-29") if as_of >= "2026-12-29" else None
        if isinstance(candidate, dict) and candidate.get("ok"):
            history = {
                "status": candidate.get("status"),
                "quarter_count": candidate.get("quarter_count") or len(candidate.get("quarters") or []),
                "as_of": candidate.get("as_of"),
            }
    except Exception as exc:
        LOG.debug("ticker hub company history skipped: %s", exc)
    if company_payload is None and not notes and history is None:
        return empty_section("company_history", source="filing_intel_store")
    data = {
        "name": (company_payload or {}).get("name"),
        "sic": (company_payload or {}).get("sic"),
        "cik": (company_payload or {}).get("cik"),
        "operating_history": history,
        "theses": [
            {
                "column": row.get("column"),
                "body": row.get("body"),
                "created_at": row.get("created_at"),
                "source": row.get("source"),
            }
            for row in notes[:12]
        ],
    }
    as_of_stamp = (history or {}).get("as_of") or as_of
    status = "ok" if history or notes else "partial"
    return ok_section("company_history", data, as_of=as_of_stamp, source="research_notes", status=status)


def _note_visible_as_of(row: dict[str, Any], as_of: str) -> bool:
    stamp = str(row.get("created_at") or "")[:10]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", stamp):
        return False
    return stamp <= as_of


def _journal_entry_as_of(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    decision_date = str(row.get("decision_date") or "")
    payload = {
        "ticker": row.get("ticker"),
        "decision": row.get("decision"),
        "decision_date": decision_date,
        "catalyst_type": row.get("catalyst_type"),
        "reason": row.get("reason"),
    }
    scored_day = str(row.get("scored_at") or "")[:10]
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", scored_day) and scored_day <= as_of:
        payload["ret_10d"] = row.get("ret_10d")
        payload["ret_30d"] = row.get("ret_30d")
        payload["below_10w_sma_date"] = row.get("below_10w_sma_date")
        payload["scored_at"] = row.get("scored_at")
    return payload


def load_journal(ticker: str, as_of: str) -> dict[str, Any]:
    from core.trading_os.journal import list_journal

    db = _db_session()
    try:
        rows = [
            row
            for row in list_journal(db, skill_dir=SKILL_DIR, score=False)
            if str(row.get("ticker") or "").upper() == ticker
        ]
    finally:
        db.close()
    rows = [row for row in rows if str(row.get("decision_date") or "") <= as_of]
    if not rows:
        return empty_section("journal", source="os_catalyst_journal")
    latest = max(str(row.get("decision_date") or "") for row in rows)
    entries = [_journal_entry_as_of(row, as_of) for row in rows[:20]]
    return ok_section("journal", {"entries": entries}, as_of=latest or None, source="os_catalyst_journal")


def load_bench(ticker: str, as_of: str) -> dict[str, Any]:
    from sqlalchemy import select

    from core.filing_intel.store import model_to_dict
    from webapp.models import FiFloorScreen, FiWatchlist

    db = _db_session()
    try:
        watch = db.get(FiWatchlist, ticker)
        screen = db.scalar(
            select(FiFloorScreen)
            .where(FiFloorScreen.ticker == ticker, FiFloorScreen.screen_date <= as_of)
            .order_by(FiFloorScreen.screen_date.desc())
        )
        if watch is None and screen is None:
            return empty_section("bench", source="fi_floor_screen")
        screen_payload = model_to_dict(screen) if screen is not None else None
        data = {
            "role": watch.role if watch is not None else "none",
            "note": watch.note if watch is not None else None,
            "tier": screen_payload.get("tier") if screen_payload else None,
            "starter_low": screen_payload.get("starter_low") if screen_payload else None,
            "starter_high": screen_payload.get("starter_high") if screen_payload else None,
            "stop_price": screen_payload.get("stop_price") if screen_payload else None,
            "add_trigger": screen_payload.get("add_trigger") if screen_payload else None,
            "next_earnings_date": screen_payload.get("next_earnings_date") if screen_payload else None,
            "pre_earnings_trim_date": screen_payload.get("pre_earnings_trim_date") if screen_payload else None,
            "action": screen_payload.get("action") if screen_payload else None,
            "screen_date": screen_payload.get("screen_date") if screen_payload else None,
        }
        as_of_stamp = data.get("screen_date") or as_of
        status = "ok" if screen_payload else "partial"
        return ok_section("bench", data, as_of=as_of_stamp, source="fi_floor_screen", status=status)
    finally:
        db.close()


def load_sic_profile(ticker: str, as_of: str) -> dict[str, Any]:
    try:
        from core.secdata.service import profile_payload

        payload = profile_payload(ticker, as_of=as_of, allow_fetch=False)
        if not _wave6_unavailable(payload) and payload.get("sic"):
            return ok_section(
                "sic_profile",
                {
                    "sic": payload.get("sic"),
                    "sic_description": payload.get("sic_description"),
                    "sic_division": payload.get("sic_division"),
                    "name": payload.get("name"),
                    "cik": payload.get("cik"),
                    "exchanges": payload.get("exchanges") or [],
                },
                as_of=payload.get("as_of") or payload.get("accepted_at") or as_of,
                source=str(payload.get("source") or "sec_edgar_submissions"),
            )
    except Exception as exc:
        LOG.debug("ticker hub secdata profile skipped: %s", exc)
    from sqlalchemy import select

    from webapp.models import FiCompany

    db = _db_session()
    try:
        company = db.scalar(select(FiCompany).where(FiCompany.ticker == ticker))
        if company is None or not (company.sic or "").strip():
            return empty_section("sic_profile", source="fi_companies")
        return ok_section(
            "sic_profile",
            {
                "sic": company.sic,
                "sic_description": None,
                "sic_division": None,
                "name": company.name,
                "cik": company.cik,
                "exchanges": [],
            },
            as_of=as_of,
            source="fi_companies",
            status="partial",
        )
    finally:
        db.close()


def load_institutions(ticker: str, as_of: str) -> dict[str, Any]:
    try:
        from core.secdata.service import institutions_payload

        payload = institutions_payload(ticker, as_of=as_of, allow_fetch=False)
        if _wave6_unavailable(payload):
            return empty_section("institutions", source="sec_edgar_13f_data_sets")
        return ok_section(
            "institutions",
            {
                "period": payload.get("period"),
                "prior_period": payload.get("prior_period"),
                "holder_count": payload.get("holder_count"),
                "holder_count_change": payload.get("holder_count_change"),
                "shares": payload.get("shares"),
                "shares_change": payload.get("shares_change"),
                "holders": list(payload.get("holders") or [])[:12],
                "changes": payload.get("changes") or {},
            },
            as_of=payload.get("as_of") or payload.get("accepted_at") or as_of,
            source=str(payload.get("source") or "sec_edgar_13f_data_sets"),
        )
    except Exception as exc:
        LOG.debug("ticker hub 13F skipped: %s", exc)
        return empty_section("institutions", source="sec_edgar_13f_data_sets")


def load_short_interest(ticker: str, as_of: str) -> dict[str, Any]:
    try:
        from core.platform_short_interest import short_interest_for_symbol

        payload = short_interest_for_symbol(ticker, as_of=as_of)
        if _wave6_unavailable(payload) or not isinstance(payload.get("row"), dict):
            return empty_section("short_interest", source="finra_short_interest")
        row = payload["row"]
        return ok_section(
            "short_interest",
            {
                "settlement_date": payload.get("settlement_date"),
                "shares_short": row.get("shares_short") or row.get("short_interest"),
                "days_to_cover": row.get("days_to_cover"),
                "change_pct": row.get("change_percent")
                or row.get("change_pct")
                or row.get("short_interest_change_pct"),
                "prior_settlement_date": payload.get("prior_settlement_date"),
            },
            as_of=payload.get("as_of") or payload.get("settlement_date") or as_of,
            source=str(payload.get("source") or "finra_short_interest"),
        )
    except Exception as exc:
        LOG.debug("ticker hub short interest skipped: %s", exc)
        return empty_section("short_interest", source="finra_short_interest")


def load_earnings(ticker: str, as_of: str) -> dict[str, Any]:
    try:
        from core.platform_earnings import earnings_for_symbol

        payload = earnings_for_symbol(ticker, as_of=as_of)
        if _wave6_unavailable(payload):
            return empty_section("earnings", source="sec_edgar_8k_item_202")
        history = list(payload.get("history") or [])
        if not history and not payload.get("next_earnings_date"):
            return empty_section("earnings", source="sec_edgar_8k_item_202")
        return ok_section(
            "earnings",
            {
                "next_earnings_date": payload.get("next_earnings_date"),
                "next_earnings_status": payload.get("next_earnings_status"),
                "next_earnings_label": payload.get("next_earnings_label"),
                "history": history[-8:],
            },
            as_of=payload.get("as_of") or as_of,
            source=str(payload.get("source") or "sec_edgar_8k_item_202"),
        )
    except Exception as exc:
        LOG.debug("ticker hub earnings skipped: %s", exc)
        return empty_section("earnings", source="sec_edgar_8k_item_202")


def load_synapses(ticker: str, as_of: str) -> dict[str, Any]:
    try:
        from research.synapse_engine import HONESTY_NOTICE, scan_symbol

        payload = scan_symbol(ticker, as_of=as_of)
        if not payload.get("ok"):
            return empty_section("synapses", source="synapse_engine")
        findings = list(payload.get("findings") or [])
        if not findings:
            return empty_section(
                "synapses",
                source="synapse_engine",
                message=str(payload.get("coverage_note") or NO_DATA),
            )
        return ok_section(
            "synapses",
            {
                "findings": findings[:12],
                "honesty_notice": payload.get("honesty_notice") or HONESTY_NOTICE,
                "coverage_note": payload.get("coverage_note"),
            },
            as_of=payload.get("as_of") or as_of,
            source="synapse_engine",
        )
    except Exception as exc:
        LOG.debug("ticker hub synapses skipped: %s", exc)
        return empty_section("synapses", source="synapse_engine")


def load_peers(ticker: str, as_of: str) -> dict[str, Any]:
    from sqlalchemy import select

    from webapp.models import FiCompany

    sic = ""
    try:
        profile = load_sic_profile(ticker, as_of)
        if profile.get("status") != "no_data" and isinstance(profile.get("data"), dict):
            sic = str(profile["data"].get("sic") or "").strip()
    except Exception:
        sic = ""

    db = _db_session()
    try:
        company = db.scalar(select(FiCompany).where(FiCompany.ticker == ticker))
        if not sic:
            sic = (company.sic or "").strip() if company is not None else ""
        if not sic:
            return empty_section(
                "peers", source="fi_companies", message="No SIC industry is stored for this ticker yet."
            )
        peers = db.scalars(
            select(FiCompany)
            .where(FiCompany.sic == sic, FiCompany.ticker != ticker)
            .order_by(FiCompany.ticker)
            .limit(20)
        ).all()
        data = {
            "sic": sic,
            "industry_name": None,
            "peers": [{"ticker": row.ticker, "name": row.name, "sic": row.sic} for row in peers],
        }
        status = "ok" if peers else "partial"
        message = None if peers else "SIC is stored, but no other universe peers share it yet."
        return ok_section("peers", data, as_of=as_of, source="fi_companies", status=status, message=message)
    finally:
        db.close()


def _pillar(name: str, score: int | None, evidence: str, passed: bool | None) -> dict[str, Any]:
    return {"id": name, "score": score, "evidence": evidence, "pass": passed}


def load_four_pillar_brief(
    ticker: str,
    as_of: str,
    sections: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    try:
        from core.research_brief_pillars import build_four_pillars

        built = build_four_pillars(ticker)
        if isinstance(built, dict) and (built.get("pillars") or built.get("four_pillars")):
            pillars = built.get("pillars") or built.get("four_pillars")
            try:
                from core.dated_catalysts import apply_scheduled_catalysts_to_pillar3

                pillars = apply_scheduled_catalysts_to_pillar3(ticker, pillars)
            except Exception:
                pass
            return ok_section(
                "four_pillar_brief",
                {"pillars": pillars, "score": built.get("score"), "source_module": "research_brief_pillars"},
                as_of=built.get("as_of") or as_of,
                source="research_brief_pillars",
            )
    except Exception:
        pass

    price = sections.get("price_action") or {}
    flow = sections.get("capital_flow") or {}
    cats = sections.get("catalysts") or {}
    xbrl = sections.get("xbrl_inflection") or {}
    price_data = price.get("data") if isinstance(price.get("data"), dict) else {}
    flow_data = flow.get("data") if isinstance(flow.get("data"), dict) else {}
    cat_items = (cats.get("data") or {}).get("items") if isinstance(cats.get("data"), dict) else []
    xbrl_data = xbrl.get("data") if isinstance(xbrl.get("data"), dict) else {}

    ratio = _finite(flow_data.get("up_down_volume_ratio"))
    p1_score = None
    p1_pass = None
    p1_evidence = "Capital-flow inputs are unmeasured."
    if ratio is not None:
        p1_score = 5 if ratio >= 1.5 else 4 if ratio >= 1.2 else 2
        p1_pass = ratio >= 1.2
        p1_evidence = f"Up/down volume ratio {ratio:.2f} over the recent window."

    last = _finite(price_data.get("last_close"))
    sma50 = _finite(price_data.get("sma50"))
    sma200 = _finite(price_data.get("sma200"))
    p2_score = None
    p2_pass = None
    p2_evidence = "Price-action inputs are unmeasured."
    if last is not None and sma50 is not None:
        above50 = last >= sma50
        above200 = sma200 is None or last >= sma200
        p2_pass = above50 and above200
        p2_score = 5 if p2_pass else 2
        p2_evidence = (
            "Price is above the 50-day and 200-day lines."
            if p2_pass
            else "Price is not confirming above the moving averages."
        )

    tiers = [int(item.get("tier")) for item in (cat_items or []) if item.get("tier") in {1, 2, 3, 4}]
    best = min(tiers) if tiers else None
    p3_score = None
    p3_pass = None
    p3_evidence = "No stored catalyst is classified yet."
    if best is not None:
        p3_pass = best in {1, 2}
        p3_score = 5 if best == 1 else 4 if best == 2 else 2 if best == 3 else 1
        p3_evidence = f"Best stored catalyst tier is {best}."

    trend = xbrl_data.get("trend") if isinstance(xbrl_data.get("trend"), dict) else {}
    snapshot = xbrl_data.get("snapshot") if isinstance(xbrl_data.get("snapshot"), dict) else {}
    yoy = _finite(snapshot.get("revenue_yoy_pct"))
    p4_score = None
    p4_pass = None
    p4_evidence = "Fundamental inflection is unmeasured."
    flags = [trend.get("revenue_accelerating"), trend.get("margins_turning_up"), trend.get("losses_narrowing")]
    measured_flags = [flag for flag in flags if flag is not None]
    if measured_flags:
        p4_pass = any(flag is True for flag in measured_flags)
        p4_score = 4 if p4_pass else 2
        p4_evidence = "Quarterly XBRL trend is stored."
    elif yoy is not None:
        p4_pass = yoy > 0
        p4_score = 4 if yoy > 0 else 2
        p4_evidence = f"TTM revenue YoY is {yoy:.1f}%."

    pillars = [
        _pillar("capital_flows", p1_score, p1_evidence, p1_pass),
        _pillar("price_action_confirms", p2_score, p2_evidence, p2_pass),
        _pillar("catalyst_significance", p3_score, p3_evidence, p3_pass),
        _pillar("business_inflection", p4_score, p4_evidence, p4_pass),
    ]
    measured = [row["score"] for row in pillars if row["score"] is not None]
    if not measured:
        return empty_section("four_pillar_brief", source="derived_local")
    score = round(sum(measured) / len(measured), 2)
    stamps = [section.get("as_of") for section in (price, flow, cats, xbrl) if section.get("as_of")]
    return ok_section(
        "four_pillar_brief",
        {"pillars": pillars, "score": score, "measured_pillars": len(measured)},
        as_of=max(stamps) if stamps else as_of,
        source="derived_local",
        status="ok" if len(measured) == 4 else "partial",
    )


def search_tickers(query: str, limit: int = 20) -> dict[str, Any]:
    needle = str(query or "").strip().upper()
    limit = max(1, min(int(limit or 20), 50))
    if not needle:
        return {"query": needle, "results": [], "as_of": market_today(), "source": "local_universe"}
    from sqlalchemy import or_, select

    from webapp.models import FiCompany, FiWatchlist

    prefix = f"{_like_literal(needle)}%"
    contains = f"%{_like_literal(needle)}%"
    db = _db_session()
    try:
        companies = db.scalars(
            select(FiCompany)
            .where(or_(FiCompany.ticker.like(prefix, escape="\\"), FiCompany.name.ilike(contains, escape="\\")))
            .order_by(FiCompany.ticker)
            .limit(limit)
        ).all()
        watch = db.scalars(select(FiWatchlist).where(FiWatchlist.ticker.like(prefix, escape="\\")).limit(limit)).all()
    finally:
        db.close()
    seen: set[str] = set()
    results: list[dict[str, Any]] = []
    for row in companies:
        if row.ticker in seen:
            continue
        seen.add(row.ticker)
        results.append({"ticker": row.ticker, "name": row.name, "sic": row.sic, "source": "fi_companies"})
    for row in watch:
        if row.ticker in seen:
            continue
        seen.add(row.ticker)
        results.append({"ticker": row.ticker, "name": None, "sic": None, "source": "fi_watchlist"})
    if TICKER_RE.fullmatch(needle) and needle not in seen:
        results.insert(0, {"ticker": needle, "name": None, "sic": None, "source": "typed"})
    return {
        "query": needle,
        "results": results[:limit],
        "as_of": market_today(),
        "source": "local_universe",
    }


def _build_ticker_hub(
    symbol: str,
    *,
    as_of: str | None = None,
    fixture_dir: Path | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    ticker = normalize_ticker(symbol)
    if not ticker:
        raise ValueError("invalid ticker")
    cutoff = normalize_as_of(as_of)
    cache_key = f"{ticker}|{cutoff}|{fixture_dir or ''}"
    now = time.monotonic()
    if use_cache and fixture_dir is None:
        cached = _CACHE.get(cache_key)
        if cached and now - cached[0] <= CACHE_TTL_SEC:
            return cached[1]

    sections: dict[str, dict[str, Any]] = {}
    sections["price_action"] = _load_section(
        "price_action", lambda: load_price_action(ticker, cutoff, fixture_dir=fixture_dir)
    )
    sections["capital_flow"] = _load_section(
        "capital_flow", lambda: load_capital_flow(ticker, cutoff, fixture_dir=fixture_dir)
    )
    sections["filing_intel"] = _load_section("filing_intel", lambda: load_filing_intel(ticker, cutoff))
    sections["catalysts"] = _load_section("catalysts", lambda: load_catalysts(ticker, cutoff))
    sections["xbrl_inflection"] = _load_section("xbrl_inflection", lambda: load_xbrl_inflection(ticker, cutoff))
    sections["insiders"] = _load_section("insiders", lambda: load_insiders(ticker, cutoff))
    sections["institutions"] = _load_section("institutions", lambda: load_institutions(ticker, cutoff))
    sections["short_interest"] = _load_section("short_interest", lambda: load_short_interest(ticker, cutoff))
    sections["earnings"] = _load_section("earnings", lambda: load_earnings(ticker, cutoff))
    sections["sic_profile"] = _load_section("sic_profile", lambda: load_sic_profile(ticker, cutoff))
    sections["company_history"] = _load_section("company_history", lambda: load_company_history(ticker, cutoff))
    sections["journal"] = _load_section("journal", lambda: load_journal(ticker, cutoff))
    sections["bench"] = _load_section("bench", lambda: load_bench(ticker, cutoff))
    sections["peers"] = _load_section("peers", lambda: load_peers(ticker, cutoff))
    sections["synapses"] = _load_section("synapses", lambda: load_synapses(ticker, cutoff))
    sections["four_pillar_brief"] = _load_section(
        "four_pillar_brief", lambda: load_four_pillar_brief(ticker, cutoff, sections)
    )

    ordered = [sections[key] for key in SECTION_ORDER]
    measured = sum(1 for row in ordered if row.get("status") in {"ok", "partial"})
    payload = {
        "schema_id": SCHEMA_ID,
        "ticker": ticker,
        "as_of": cutoff,
        "read_only": True,
        "places_order": False,
        "completeness": {"measured": measured, "total": len(SECTION_ORDER)},
        "sections": {row["id"]: row for row in ordered},
        "section_order": list(SECTION_ORDER),
    }
    if use_cache and fixture_dir is None:
        _store_ticker_hub(cache_key, now, payload)
    return payload


def build_ticker_hub(
    symbol: str,
    *,
    as_of: str | None = None,
    fixture_dir: Path | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    if not use_cache or fixture_dir is not None:
        return _build_ticker_hub(symbol, as_of=as_of, fixture_dir=fixture_dir, use_cache=use_cache)
    ticker = normalize_ticker(symbol)
    if not ticker:
        raise ValueError("invalid ticker")
    key = f"{ticker}|{normalize_as_of(as_of)}|"
    # Concurrent requests for the same ticker share one build.
    with _CACHE_LOCK:
        entry = _BUILD_LOCKS.get(key)
        if entry is None:
            entry = _BUILD_LOCKS[key] = [threading.Lock(), 0]
        entry[1] += 1
    try:
        with entry[0]:
            return _build_ticker_hub(ticker, as_of=as_of, fixture_dir=None, use_cache=True)
    finally:
        with _CACHE_LOCK:
            entry[1] -= 1
            if entry[1] == 0:
                _BUILD_LOCKS.pop(key, None)


def load_hub_section(
    symbol: str,
    section_id: str,
    *,
    as_of: str | None = None,
    fixture_dir: Path | None = None,
) -> dict[str, Any]:
    ticker = normalize_ticker(symbol)
    if not ticker:
        raise ValueError("invalid ticker")
    key = str(section_id or "").strip()
    if key not in SECTION_ORDER:
        raise ValueError("invalid section")
    cutoff = as_of or market_today()
    if key == "price_action":
        return _load_section(key, lambda: load_price_action(ticker, cutoff, fixture_dir=fixture_dir))
    if key == "capital_flow":
        return _load_section(key, lambda: load_capital_flow(ticker, cutoff, fixture_dir=fixture_dir))
    if key == "four_pillar_brief":
        hub = build_ticker_hub(ticker, as_of=cutoff, fixture_dir=fixture_dir, use_cache=True)
        section = (hub.get("sections") or {}).get(key)
        return section if isinstance(section, dict) else empty_section(key)
    loaders: dict[str, Callable[[], dict[str, Any]]] = {
        "filing_intel": lambda: load_filing_intel(ticker, cutoff),
        "catalysts": lambda: load_catalysts(ticker, cutoff),
        "xbrl_inflection": lambda: load_xbrl_inflection(ticker, cutoff),
        "insiders": lambda: load_insiders(ticker, cutoff),
        "institutions": lambda: load_institutions(ticker, cutoff),
        "short_interest": lambda: load_short_interest(ticker, cutoff),
        "earnings": lambda: load_earnings(ticker, cutoff),
        "sic_profile": lambda: load_sic_profile(ticker, cutoff),
        "company_history": lambda: load_company_history(ticker, cutoff),
        "journal": lambda: load_journal(ticker, cutoff),
        "bench": lambda: load_bench(ticker, cutoff),
        "peers": lambda: load_peers(ticker, cutoff),
        "synapses": lambda: load_synapses(ticker, cutoff),
    }
    loader = loaders.get(key)
    if loader is None:
        raise ValueError("invalid section")
    return _load_section(key, loader)
