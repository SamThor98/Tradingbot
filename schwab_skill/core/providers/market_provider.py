"""MarketContextProvider — regime + sector breadth -> MarketSnapshot.

Also holds the shared clock vocabulary and the NYSE-session staleness rules
used by the cockpit lanes. ``webapp/static/modules/freshness.js`` mirrors the
calendar and the rules.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from typing import Any
from zoneinfo import ZoneInfo

from core.contracts.market import (
    MarketSnapshot,
    Movers,
    RegimeState,
    SectorStrength,
    VolatilityState,
)
from core.contracts.provenance import Provenance, utc_now

TIMELINE_SCHEMA = 1
CLOCK_NAMES = (
    "market_observed_at",
    "last_completed_bar",
    "provider_retrieved_at",
    "scan_completed_at",
    "calculated_at",
    "snapshot_generated_at",
    "requested_at",
)
QUOTE_BUDGET_SEC = 600
QUOTE_CLOSE_SLACK_SEC = 1800
_FUTURE_SLACK_SEC = 300

_ET = ZoneInfo("America/New_York")
_OPEN = time(9, 30)
_CLOSE = time(16, 0)
_EARLY_CLOSE = time(13, 0)
_EXT_OPEN = time(4, 0)
_EXT_CLOSE = time(20, 0)
_ADHOC_CLOSURES = frozenset({date(2012, 10, 29), date(2012, 10, 30), date(2018, 12, 5), date(2025, 1, 9)})

REGIME_CUTOFF_KEYS = ("regime_market_cutoff", "spy_bar_date", "spy_last_bar_date")


def _as_of_stamp(raw: Any) -> datetime | None:
    if isinstance(raw, datetime):
        if raw != raw:
            return None
        return raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        value = float(raw)
        if value > 1e12:
            value /= 1000.0
        if value > 1e9:
            try:
                return datetime.fromtimestamp(value, tz=timezone.utc)
            except (OverflowError, OSError, ValueError):
                return None
        return None
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    if len(text) <= 10:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _iso(stamp: datetime | None) -> str | None:
    return stamp.astimezone(timezone.utc).isoformat() if stamp is not None else None


def session_date(raw: Any) -> date | None:
    """Session date of a daily bar. The bar's own calendar date is kept."""
    if isinstance(raw, datetime):
        day = raw.date()
        return day if type(day) is date else None
    if isinstance(raw, date):
        return raw
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if len(text) < 10 or text[4] != "-" or text[7] != "-":
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _observed(day: date) -> date:
    if day.weekday() == 5:
        return day - timedelta(days=1)
    if day.weekday() == 6:
        return day + timedelta(days=1)
    return day


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    nxt = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _easter(year: int) -> date:
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    ell = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ell) // 451
    month = (h + ell - 7 * m + 114) // 31
    day = ((h + ell - 7 * m + 114) % 31) + 1
    return date(year, month, day)


@lru_cache(maxsize=64)
def nyse_holidays(year: int) -> frozenset[date]:
    """Full-day NYSE closures for ``year``."""
    days = {
        _nth_weekday(year, 1, 0, 3),
        _nth_weekday(year, 2, 0, 3),
        _easter(year) - timedelta(days=2),
        _last_weekday(year, 5, 0),
        _observed(date(year, 7, 4)),
        _nth_weekday(year, 9, 0, 1),
        _nth_weekday(year, 11, 3, 4),
        _observed(date(year, 12, 25)),
    }
    new_year = date(year, 1, 1)
    if new_year.weekday() != 5:
        days.add(_observed(new_year))
    if year >= 2022:
        days.add(_observed(date(year, 6, 19)))
    days.update(d for d in _ADHOC_CLOSURES if d.year == year)
    return frozenset(days)


def is_session(day: date) -> bool:
    return day.weekday() < 5 and day not in nyse_holidays(day.year)


def session_close(day: date) -> datetime:
    early = day == _nth_weekday(day.year, 11, 3, 4) + timedelta(days=1)
    if day.month == 12 and day.day == 24:
        early = True
    if day.month == 7 and day.day == 3 and date(day.year, 7, 4).weekday() in (1, 2, 3, 4):
        early = True
    return datetime.combine(day, _EARLY_CLOSE if early else _CLOSE, tzinfo=_ET)


def previous_session(day: date) -> date:
    cursor = day - timedelta(days=1)
    while not is_session(cursor):
        cursor -= timedelta(days=1)
    return cursor


def last_completed_session(now: datetime) -> date:
    stamp = now.astimezone(_ET)
    day = stamp.date()
    if is_session(day) and stamp >= session_close(day):
        return day
    return previous_session(day)


def market_phase(now: datetime) -> str:
    stamp = now.astimezone(_ET)
    day = stamp.date()
    if not is_session(day):
        return "closed"
    clock = stamp.time()
    close = session_close(day).time()
    if _OPEN <= clock < close:
        return "regular"
    if _EXT_OPEN <= clock < _EXT_CLOSE:
        return "extended"
    return "closed"


def _sessions_between(start: date, end: date) -> int:
    count = 0
    cursor = start
    while cursor < end:
        cursor += timedelta(days=1)
        if is_session(cursor):
            count += 1
    return count


def daily_bar_freshness(bar: Any, now: datetime, *, partial_session: str | None = None) -> dict[str, Any]:
    """Judge a daily bar against the latest completed NYSE session.

    ``bar`` is the last completed bar. ``partial_session`` names the in-progress
    session bar the calculation also read.
    """
    day = session_date(bar)
    partial = session_date(partial_session)
    expected = last_completed_session(now)
    out: dict[str, Any] = {
        "state": "unknown",
        "reason": "Daily bar date is unknown.",
        "expected_session": expected.isoformat(),
        "sessions_behind": None,
        "market_phase": market_phase(now),
    }
    if day is None:
        return out
    if not is_session(day):
        out["reason"] = f"{day.isoformat()} is not an NYSE session."
        return out
    if day > now.astimezone(_ET).date():
        out["reason"] = f"Daily bar {day.isoformat()} is in the future."
        return out
    behind = _sessions_between(day, expected)
    out["sessions_behind"] = behind
    if behind:
        out["state"] = "stale"
        noun = "session" if behind == 1 else "sessions"
        out["reason"] = (
            f"Daily bar {day.isoformat()} is {behind} {noun} behind the last completed session {expected.isoformat()}."
        )
    else:
        out["state"] = "fresh"
        out["reason"] = f"Daily bar {day.isoformat()} covers the latest completed session."
    if partial is not None:
        out["reason"] = f"Partial session bar {partial.isoformat()}. {out['reason']}"
    return out


def quote_freshness(observed: Any, now: datetime, budget_sec: float = QUOTE_BUDGET_SEC) -> dict[str, Any]:
    """Judge a quote by its own trade clock. ``live`` needs a recent in-session print."""
    stamp = _as_of_stamp(observed)
    phase = market_phase(now)
    out: dict[str, Any] = {
        "state": "unknown",
        "reason": "Quote time is unknown.",
        "age_sec": None,
        "live": False,
        "market_phase": phase,
    }
    if stamp is None:
        return out
    age = (now - stamp).total_seconds()
    if age < -_FUTURE_SLACK_SEC:
        out["reason"] = "Quote time is in the future."
        return out
    age = max(0.0, age)
    out["age_sec"] = round(age, 1)
    if phase != "closed":
        if age <= budget_sec:
            out.update(state="fresh", live=True, reason="Quote print is current for this session.")
        else:
            out.update(state="stale", reason=f"Quote print is older than {int(budget_sec)}s during the session.")
        return out
    session = last_completed_session(now)
    floor = session_close(session) - timedelta(seconds=QUOTE_CLOSE_SLACK_SEC)
    if stamp >= floor:
        out.update(state="fresh", reason=f"Market closed. Quote is from the {session.isoformat()} session.")
    else:
        out.update(state="stale", reason=f"Quote print predates the {session.isoformat()} close.")
    return out


def clock_freshness(stamp: Any, now: datetime, budget_sec: float) -> dict[str, Any]:
    parsed = _as_of_stamp(stamp)
    if parsed is None:
        return {"state": "unknown", "reason": "Timestamp is unknown.", "age_sec": None}
    age = (now - parsed).total_seconds()
    if age < -_FUTURE_SLACK_SEC:
        return {"state": "unknown", "reason": "Timestamp is in the future.", "age_sec": None}
    age = max(0.0, age)
    if age > budget_sec:
        return {"state": "stale", "reason": f"Older than {int(budget_sec)}s.", "age_sec": round(age, 1)}
    return {"state": "fresh", "reason": "Within budget.", "age_sec": round(age, 1)}


def build_clocks(**values: Any) -> dict[str, str | None]:
    """Every named clock, null when it was not recorded."""
    clocks: dict[str, str | None] = {}
    for name in CLOCK_NAMES:
        raw = values.get(name)
        if name == "last_completed_bar":
            day = session_date(raw)
            clocks[name] = day.isoformat() if day else None
        else:
            clocks[name] = _iso(_as_of_stamp(raw))
    return clocks


def daily_bar_cutoff(
    bar: Any,
    now: datetime,
    *,
    captured_at: Any = None,
    previous_bar: Any = None,
) -> dict[str, Any]:
    """Describe the daily bar a calculation ended on."""
    day = session_date(bar)
    if day is None:
        return {
            "session": None,
            "bar_complete": None,
            "completeness_basis": "unknown",
            "market_observed_at": None,
            "last_completed_bar": None,
        }
    captured = _as_of_stamp(captured_at)
    reference = captured or now
    close = session_close(day)
    complete = reference >= close
    prev = session_date(previous_bar) or previous_session(day)
    return {
        "session": day.isoformat(),
        "bar_complete": complete,
        "completeness_basis": "capture_time" if captured else "calendar",
        "market_observed_at": _iso(close) if complete else None,
        "last_completed_bar": (day if complete else prev).isoformat(),
    }


def bar_cutoff_from_frame(frame: Any) -> tuple[str | None, str | None]:
    """Last and previous session dates of the daily frame a calculation used."""
    index: Any = getattr(frame, "index", None)
    if index is None:
        return None, None
    try:
        size = len(index)
    except TypeError:
        return None, None
    if not size:
        return None, None

    def _day(value: Any) -> str | None:
        if hasattr(value, "to_pydatetime"):
            value = value.to_pydatetime()
        day = session_date(value)
        return day.isoformat() if day else None

    last = _day(index[-1])
    prev = _day(index[-2]) if size > 1 else None
    return last, prev


def observation(
    name: str,
    *,
    basis: str,
    clock: str,
    source_at: str | None,
    source: str | None,
    verdict: dict[str, Any],
    **extra: Any,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "name": name,
        "basis": basis,
        "clock": clock,
        "source_at": source_at,
        "source": source or "unknown",
        "state": verdict.get("state", "unknown") if source_at else "unknown",
        "reason": verdict.get("reason"),
        "live": bool(verdict.get("live", False)) and bool(source_at),
    }
    for key in ("expected_session", "sessions_behind", "age_sec", "market_phase"):
        if key in verdict:
            out[key] = verdict[key]
    out.update(extra)
    return out


def bar_observation(
    name: str,
    bar: Any,
    now: datetime,
    *,
    source: str | None,
    captured_at: Any = None,
    previous_bar: Any = None,
    **extra: Any,
) -> dict[str, Any]:
    cutoff = daily_bar_cutoff(bar, now, captured_at=captured_at, previous_bar=previous_bar)
    if cutoff["bar_complete"] is False:
        verdict = daily_bar_freshness(cutoff["last_completed_bar"], now, partial_session=cutoff["session"])
    else:
        verdict = daily_bar_freshness(cutoff["session"], now)
    return observation(
        name,
        basis="daily_bar",
        clock="market_cutoff",
        source_at=cutoff["session"],
        source=source,
        verdict=verdict,
        cutoff=cutoff,
        **extra,
    )


def quote_observation(
    name: str,
    observed: Any,
    now: datetime,
    *,
    source: str | None,
    budget_sec: float = QUOTE_BUDGET_SEC,
    **extra: Any,
) -> dict[str, Any]:
    return observation(
        name,
        basis="quote",
        clock="market_observed_at",
        source_at=_iso(_as_of_stamp(observed)),
        source=source,
        verdict=quote_freshness(observed, now, budget_sec),
        **extra,
    )


def clock_observation(
    name: str,
    clock: str,
    stamp: Any,
    now: datetime,
    *,
    source: str | None,
    budget_sec: float | None = None,
    basis: str = "calculation",
    **extra: Any,
) -> dict[str, Any]:
    parsed = _iso(_as_of_stamp(stamp))
    if budget_sec is None:
        verdict: dict[str, Any] = {
            "state": "fresh" if parsed else "unknown",
            "reason": "Recorded timestamp." if parsed else "Timestamp is unknown.",
        }
    else:
        verdict = clock_freshness(parsed, now, budget_sec)
    return observation(name, basis=basis, clock=clock, source_at=parsed, source=source, verdict=verdict, **extra)


def build_timeline(
    primary: dict[str, Any],
    clocks: dict[str, str | None],
    observations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    rows = [primary, *(observations or [])]
    return {
        "schema": TIMELINE_SCHEMA,
        "state": primary["state"],
        "reason": primary["reason"],
        "live": primary["live"],
        "primary": primary["name"],
        "clocks": clocks,
        "observations": {row["name"]: row for row in rows},
    }


def provenance_for(
    timeline: dict[str, Any],
    *,
    source: str,
    kind: str,
    as_of: Any,
    confidence: str = "medium",
    notes: dict[str, Any] | None = None,
) -> Provenance:
    """Envelope whose ``as_of`` is the observation's own clock."""
    clocks = timeline["clocks"]
    stale = timeline["state"] != "fresh"
    stamp = _as_of_stamp(as_of)
    retrieved = _as_of_stamp(clocks.get("provider_retrieved_at"))
    generated = _as_of_stamp(clocks.get("snapshot_generated_at")) or utc_now()
    merged = dict(notes or {})
    merged["freshness_state"] = timeline["state"]
    merged["fetched_at_basis"] = "provider_retrieved_at" if retrieved else "snapshot_generated_at"
    if kind == "live" and not timeline["live"]:
        kind = "delayed" if stamp else "missing"
    return Provenance(
        source=source,
        as_of=stamp,
        fetched_at=retrieved or generated,
        confidence=confidence,
        is_stale=stale,
        stale_reason=timeline["reason"] if stale else None,
        notes=merged,
        kind=kind,
    )


def _first(mapping: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = mapping.get(key)
        if value not in (None, ""):
            return value
    return None


def _f(value: Any) -> float | None:
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _volatility_bucket(vix: float | None) -> VolatilityState:
    if vix is None:
        return "normal"
    if vix < 15:
        return "low"
    if vix < 22:
        return "normal"
    if vix < 32:
        return "elevated"
    return "extreme"


def regime_timeline(
    diag: dict[str, Any],
    *,
    scan_at: Any = None,
    spy_bars: Any = None,
    requested_at: Any = None,
    now: datetime | None = None,
    lineage: str = "scan_diagnostics",
) -> dict[str, Any]:
    """Clocks and per-observation timestamps for the market regime lane."""
    clock_now = now or utc_now()
    cutoff_raw = _first(diag, *REGIME_CUTOFF_KEYS)
    previous_raw = diag.get("spy_prev_bar_date")
    cutoff_origin = "diagnostics" if session_date(cutoff_raw) else "unrecorded"
    if cutoff_origin == "unrecorded" and spy_bars is not None:
        cutoff_raw, previous_raw = bar_cutoff_from_frame(spy_bars)
        if cutoff_raw:
            cutoff_origin = "provider_frame"
    retrieved = _first(diag, "spy_retrieved_at", "regime_retrieved_at")
    calculated = diag.get("regime_calculated_at")
    scan = _iso(_as_of_stamp(scan_at)) or _iso(_as_of_stamp(_first(diag, "scan_at", "finished_at", "as_of")))
    captured = retrieved or calculated or scan
    provider = str(diag.get("regime_history_provider") or "unknown")

    regime = bar_observation(
        "regime",
        cutoff_raw,
        clock_now,
        source=provider,
        captured_at=captured,
        previous_bar=previous_raw,
        cutoff_origin=cutoff_origin,
        bars_used=diag.get("regime_history_bars"),
    )
    if regime["source_at"] is None:
        regime["reason"] = "SPY bar cutoff used by the regime calculation was not recorded."
    cutoff = regime["cutoff"]
    clocks = build_clocks(
        market_observed_at=cutoff["market_observed_at"],
        last_completed_bar=cutoff["last_completed_bar"],
        provider_retrieved_at=retrieved,
        scan_completed_at=scan,
        calculated_at=calculated,
        snapshot_generated_at=clock_now,
        requested_at=requested_at,
    )
    rows = [
        {**regime, "name": "spy_price"},
        {**regime, "name": "spy_sma_200"},
        bar_observation(
            "regime_v2",
            diag.get("regime_v2_market_cutoff"),
            clock_now,
            source=str(diag.get("regime_v2_provider") or "unknown"),
            captured_at=diag.get("regime_v2_calculated_at") or scan,
        ),
        bar_observation(
            "sector_breadth",
            diag.get("sector_market_cutoff"),
            clock_now,
            source="sector_strength",
            captured_at=scan,
        ),
        bar_observation("vix", diag.get("vix_market_cutoff"), clock_now, source="vix", captured_at=scan),
        clock_observation("scan", "scan_completed_at", scan, clock_now, source=lineage, budget_sec=3600, basis="scan"),
    ]
    health = diag.get("session_data_health")
    if isinstance(health, dict):
        raw_details = health.get("details")
        details: dict[str, Any] = raw_details if isinstance(raw_details, dict) else {}
        rows.append(
            bar_observation(
                "session_health_spy",
                details.get("bar_last_date"),
                clock_now,
                source="session_data_health",
                captured_at=health.get("assessed_at"),
                assessed_at=_iso(_as_of_stamp(health.get("assessed_at"))),
                data_quality=health.get("data_quality"),
            )
        )
    timeline = build_timeline(regime, clocks, rows)
    timeline["regime_cutoff"] = {**cutoff, "origin": cutoff_origin, "symbol": "SPY"}
    return timeline


def _regime_provenance(timeline: dict[str, Any], *, lineage: str, has_data: bool) -> Provenance:
    cutoff = timeline["regime_cutoff"]
    return provenance_for(
        timeline,
        source="computed",
        kind="computed" if has_data else "missing",
        as_of=cutoff["market_observed_at"],
        notes={
            "lineage": lineage,
            "regime_cutoff": cutoff["session"],
            "regime_cutoff_origin": cutoff["origin"],
            "scan_completed_at": timeline["clocks"]["scan_completed_at"],
            "freshness_reason": timeline["reason"],
        },
    )


class MarketContextProvider:
    domain = "market"

    @staticmethod
    def normalize(
        *,
        regime_ctx: dict[str, Any] | None = None,
        regime_v2: dict[str, Any] | None = None,
        winning_sectors: list[dict[str, Any]] | None = None,
        vix_level: float | None = None,
        movers: dict[str, list[str]] | None = None,
        scan_blocked_by_regime: bool = False,
        spy_bars: Any = None,
        now: datetime | None = None,
    ) -> MarketSnapshot:
        """Pure transform of the pieces the scanner already computes."""
        ctx = regime_ctx or {}
        v2 = regime_v2 or {}

        is_bullish = bool(ctx.get("bullish"))
        score = _f(v2.get("score"))
        bucket = v2.get("bucket")

        # Derive a tri-state regime label.
        state: RegimeState
        if not is_bullish:
            state = "bearish"
        elif bucket == "high" or (score is not None and score >= 66):
            state = "bullish"
        elif bucket == "low" or (score is not None and score < 40):
            state = "neutral"
        else:
            state = "bullish" if is_bullish else "neutral"

        breadth: list[SectorStrength] = []
        for i, row in enumerate(winning_sectors or []):
            if isinstance(row, dict):
                breadth.append(
                    SectorStrength(
                        etf=str(row.get("etf") or row.get("symbol") or ""),
                        name=row.get("name"),
                        rel_strength_pct=_f(row.get("rel_strength_pct") or row.get("rel_strength")),
                        is_winning=bool(row.get("is_winning", True)),
                        rank=i + 1,
                    )
                )
            elif isinstance(row, str):
                breadth.append(SectorStrength(etf=row, is_winning=True, rank=i + 1))

        mv = movers or {}
        timeline = regime_timeline(ctx, spy_bars=spy_bars, now=now, lineage="regime_context")
        return MarketSnapshot(
            regime_state=state,
            regime_score=score,
            regime_bucket=bucket,
            spy_price=_f(ctx.get("price") or ctx.get("spy_price")),
            spy_sma_200=_f(ctx.get("sma_200") or ctx.get("spy_sma_200")),
            is_regime_bullish=is_bullish,
            scan_blocked_by_regime=bool(scan_blocked_by_regime),
            sector_breadth=breadth,
            volatility_state=_volatility_bucket(vix_level),
            vix_level=vix_level,
            movers=Movers(
                gainers=list(mv.get("gainers") or []),
                losers=list(mv.get("losers") or []),
                most_active=list(mv.get("most_active") or []),
            ),
            provenance=_regime_provenance(timeline, lineage="regime_context", has_data=bool(ctx)),
        )

    @staticmethod
    def normalize_movers(movers_json: dict[str, Any] | None) -> dict[str, list[str]]:
        """Parse Schwab /movers screener JSON into gainers/losers/most_active.

        Tolerant of both ``{"screeners": [...]}`` and a bare list payload.
        """
        data = movers_json or {}
        rows = data.get("screeners") if isinstance(data, dict) else data
        if not isinstance(rows, list):
            rows = []

        scored: list[tuple[float, float, str]] = []  # (pct_change, volume, symbol)
        for r in rows:
            if not isinstance(r, dict):
                continue
            sym = str(r.get("symbol") or r.get("ticker") or "").upper()
            if not sym:
                continue
            pct = _f(r.get("netPercentChange") or r.get("netPercentChangeInDouble") or r.get("changePct")) or 0.0
            vol = _f(r.get("volume") or r.get("totalVolume")) or 0.0
            scored.append((pct, vol, sym))

        by_change_desc = sorted(scored, key=lambda x: x[0], reverse=True)
        by_change_asc = sorted(scored, key=lambda x: x[0])
        by_volume_desc = sorted(scored, key=lambda x: x[1], reverse=True)
        gainers = [sym for pct, _vol, sym in by_change_desc if pct > 0][:10]
        losers = [sym for pct, _vol, sym in by_change_asc if pct < 0][:10]
        most_active = [sym for _pct, vol, sym in by_volume_desc if vol > 0][:10]
        return {"gainers": gainers, "losers": losers, "most_active": most_active}

    @staticmethod
    def from_diagnostics(
        diagnostics: dict[str, Any] | None,
        *,
        as_of: Any = None,
        spy_bars: Any = None,
        requested_at: Any = None,
        now: datetime | None = None,
    ) -> MarketSnapshot:
        """Build a snapshot from a scan ``diagnostics`` dict (no extra fetch).

        ``as_of`` is the scan completion time. Market freshness comes only from
        the SPY bar cutoff recorded with the regime calculation.
        """
        diag = diagnostics or {}
        regime_ctx = {
            "bullish": diag.get("regime_bullish"),
            "price": diag.get("spy_price"),
            "sma_200": diag.get("spy_sma_200"),
        }
        snap = MarketContextProvider.normalize(
            regime_ctx=regime_ctx,
            regime_v2=diag.get("regime_v2") if isinstance(diag.get("regime_v2"), dict) else None,
            winning_sectors=diag.get("winning_sectors"),
            scan_blocked_by_regime=bool(diag.get("scan_blocked")),
            now=now,
        )
        timeline = regime_timeline(diag, scan_at=as_of, spy_bars=spy_bars, requested_at=requested_at, now=now)
        snap.provenance = _regime_provenance(timeline, lineage="scan_diagnostics", has_data=bool(diag))
        return snap
