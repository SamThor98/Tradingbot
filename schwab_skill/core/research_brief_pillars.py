"""Four-pillar research-brief scoring from cached local evidence.

Display and research only. Pillar 1 capital-flow metrics sit behind a Protocol
and registry so the flow provider can be swapped later. Missing inputs stay
unmeasured. This module never fetches paid data, never starts the Schwab
recorder, and never places orders.
"""

from __future__ import annotations

import logging
import math
import os
from datetime import date
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from core.catalyst_tiers import (
    PILLAR4_ID,
    PILLAR4_LABEL,
    PILLAR4_LEGACY_IDS,
    classify_catalyst_tier,
    enforce_pillar3_tier_gate,
    pillar4_inflection_config,
)

LOG = logging.getLogger(__name__)

PILLAR_ORDER: tuple[str, ...] = (
    "capital_flows",
    "price_action_confirms",
    "catalyst_significance",
    PILLAR4_ID,
)
PILLAR_LABELS: dict[str, str] = {
    "capital_flows": "Capital flows in",
    "price_action_confirms": "Price action confirms",
    "catalyst_significance": "Catalyst significance",
    PILLAR4_ID: PILLAR4_LABEL,
    "quality_growth_business": PILLAR4_LABEL,
}
PILLAR4_LEGACY_ID = PILLAR4_LEGACY_IDS[0]
PILLAR4_IDS: tuple[str, ...] = (PILLAR4_ID, PILLAR4_LEGACY_ID, "pillar_4")


def is_pillar4_id(pillar_id: Any) -> bool:
    return str(pillar_id or "") in PILLAR4_IDS


def current_pillar_4_label() -> str:
    cfg = pillar4_inflection_config()
    return str(cfg.get("name") or PILLAR4_LABEL)


def current_pillar_labels() -> dict[str, str]:
    p4 = current_pillar_4_label()
    return {
        "capital_flows": PILLAR_LABELS["capital_flows"],
        "price_action_confirms": PILLAR_LABELS["price_action_confirms"],
        "catalyst_significance": PILLAR_LABELS["catalyst_significance"],
        PILLAR4_ID: p4,
        PILLAR4_LEGACY_ID: p4,
        "pillar_4": p4,
    }


def _live_pillar_label(pillar_id: str) -> str:
    if is_pillar4_id(pillar_id):
        return current_pillar_4_label()
    return PILLAR_LABELS.get(pillar_id, pillar_id)


PILLAR1_SUBITEM_ORDER: tuple[str, ...] = (
    "heavy_up_volume",
    "key_levels_eaten",
    "insider_form4",
    "stock_personality",
)
PILLAR1_WEIGHTS: dict[str, float] = {
    "heavy_up_volume": 0.50,
    "key_levels_eaten": 0.28,
    "stock_personality": 0.17,
    "insider_form4": 0.05,
}
DEFAULT_CAPITAL_FLOW_PROVIDER_ID = "ohlcv_daily_v1"
HOLD_SESSIONS = 5
PIVOT_RADIUS = 5
EASE_PULLBACK_PCT = 4.0
HOLD_PULLBACK_PCT = 6.0
ACCUM_VOL_MULT = 1.2
MIN_INTRADAY_BARS = 20
SMA_50 = 50
SMA_200 = 200
PASS_SCORE = 4
INTRADAY_TODO = "TODO: wire read-only intraday/minute bar history when available"
INTRADAY_SOURCE_DAILY = "daily_fallback"
INTRADAY_SOURCE_LOCAL = "local_minute_cache"
FORM4_CAVEAT = "usually noise"
FORM4_WEIGHT = "low"
COMPACT_DIR_ENV = "RESEARCH_BRIEFS_COMPACT_DIR"
SKILL_DIR_ENV = "RESEARCH_BRIEFS_SKILL_DIR"

CATALYST_DIRECT_TOKENS: tuple[str, ...] = (
    "earnings",
    "revenue",
    "guidance",
    "outlook",
    "eps",
    "sales",
    "margin",
    "profit",
    "income",
)
GROSS_PROFIT_TAGS: tuple[str, ...] = ("GrossProfit",)
OPERATING_INCOME_TAGS: tuple[str, ...] = ("OperatingIncomeLoss",)
NET_INCOME_TAGS: tuple[str, ...] = ("NetIncomeLoss", "ProfitLoss")
REVENUE_TAGS: tuple[str, ...] = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
)
QUARTER_SPAN_DAYS = (70, 115)
HALF_SPAN_DAYS = (160, 200)
NINE_MONTH_SPAN_DAYS = (250, 295)
ANNUAL_SPAN_DAYS = (350, 380)
MIN_REVENUE_QUARTERS = 3

_PROVIDERS: dict[str, CapitalFlowProvider] = {}


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _round(value: float | None, digits: int = 4) -> float | None:
    if value is None:
        return None
    return round(float(value), digits)


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return sum(values) / float(len(values))


def _pct_change(new: float | None, old: float | None) -> float | None:
    if new is None or old is None or old == 0:
        return None
    return (new / old - 1.0) * 100.0


def _sma(values: list[float], window: int) -> float | None:
    if window <= 0 or len(values) < window:
        return None
    sample = values[-window:]
    if any(not math.isfinite(item) for item in sample):
        return None
    return sum(sample) / float(window)


def _clamp_score(value: float | None) -> int | None:
    if value is None or not math.isfinite(value):
        return None
    return int(max(1, min(5, round(value))))


def _subitem(
    item_id: str,
    *,
    label: str,
    score: int | None,
    evidence: dict[str, Any],
    **extra: Any,
) -> dict[str, Any]:
    payload = {
        "id": item_id,
        "label": label,
        "score": score,
        "passed": bool(score is not None and score >= PASS_SCORE),
        "evidence": evidence,
        "status": "measured" if score is not None else "unmeasured",
    }
    payload.update(extra)
    return payload


def _pillar(
    pillar_id: str,
    *,
    score: int | None,
    evidence: dict[str, Any],
    **extra: Any,
) -> dict[str, Any]:
    resolved_id = PILLAR4_ID if is_pillar4_id(pillar_id) else pillar_id
    payload = {
        "id": resolved_id,
        "label": _live_pillar_label(resolved_id),
        "score": score,
        "passed": bool(score is not None and score >= PASS_SCORE),
        "evidence": evidence,
        "status": "measured" if score is not None else "unmeasured",
    }
    if is_pillar4_id(pillar_id) or resolved_id == PILLAR4_ID:
        payload["legacy_id"] = PILLAR4_LEGACY_ID
        payload["pillar_number"] = 4
    payload.update(extra)
    return payload


def pillar_row_by_id(pillars: list[dict[str, Any]] | None, pillar_id: str) -> dict[str, Any]:
    rows = [row for row in (pillars or []) if isinstance(row, dict)]
    wanted = str(pillar_id)
    for row in rows:
        if str(row.get("id") or "") == wanted:
            return row
    if is_pillar4_id(wanted) or wanted == PILLAR4_ID:
        for row in rows:
            if is_pillar4_id(row.get("id")) or str(row.get("legacy_id") or "") == PILLAR4_LEGACY_ID:
                return row
    return {}


def best_catalyst_tier(filing: dict[str, Any] | None) -> int | None:
    """Best (lowest) classified catalyst tier from local Filing Intel rows."""
    payload = filing if isinstance(filing, dict) else {}
    best: int | None = None

    def _consider(tier: Any) -> None:
        nonlocal best
        if isinstance(tier, int) and tier in (1, 2, 3, 4):
            best = tier if best is None else min(best, tier)

    for event in payload.get("events") or []:
        if not isinstance(event, dict):
            continue
        tags = " ".join(str(tag) for tag in (event.get("tags") or []) if tag)
        classified = classify_catalyst_tier(
            catalyst_type=str(event.get("catalyst_type") or event.get("change_type") or "") or None,
            text=" ".join(
                part
                for part in (
                    str(event.get("summary") or ""),
                    str(event.get("change_type") or ""),
                    str(event.get("evidence") or ""),
                    tags,
                )
                if part
            )
            or None,
            explicit_tier=event.get("catalyst_tier") if event.get("catalyst_tier") in (1, 2, 3, 4) else None,
            form_type=str(event.get("form") or event.get("form_type") or "") or None,
        )
        _consider(classified.get("tier"))
    for filing_row in payload.get("filings") or []:
        if not isinstance(filing_row, dict):
            continue
        form_type = str(filing_row.get("form") or "") or None
        items = str(filing_row.get("items") or "")
        if form_type and items and "2.02" in items and "2.02" not in form_type:
            form_type = f"{form_type} Item 2.02"
        classified = classify_catalyst_tier(
            form_type=form_type,
            text=str(filing_row.get("summary") or "") or None,
        )
        _consider(classified.get("tier"))
    return best


def _closes(bars: list[dict[str, Any]]) -> list[float]:
    return [float(row["close"]) for row in bars if _finite(row.get("close")) is not None]


def _avg_volume(bars: list[dict[str, Any]], window: int) -> float | None:
    sample = [_finite(row.get("volume")) for row in bars[-window:]]
    vals = [item for item in sample if item is not None]
    return _mean(vals)


def _avg_volume_through(bars: list[dict[str, Any]], end_idx: int, window: int) -> float | None:
    """50-day average volume as of ``end_idx``. Incomplete windows stay unmeasured."""
    if window <= 0 or end_idx < 0 or end_idx >= len(bars):
        return None
    start = end_idx - window + 1
    if start < 0:
        return None
    vals: list[float] = []
    for row in bars[start : end_idx + 1]:
        volume = _finite(row.get("volume"))
        if volume is None:
            return None
        vals.append(volume)
    return _mean(vals)


def _bar_ohlc(row: dict[str, Any]) -> tuple[float | None, float | None, float | None, float | None]:
    close = _finite(row.get("close"))
    high = _finite(row.get("high"))
    low = _finite(row.get("low"))
    open_px = _finite(row.get("open"))
    return open_px, high, low, close


def _clv(row: dict[str, Any]) -> float | None:
    _open_px, high, low, close = _bar_ohlc(row)
    if high is None or low is None or close is None:
        return None
    span = high - low
    if span <= 0:
        return None
    return (close - low) / span


@runtime_checkable
class CapitalFlowProvider(Protocol):
    """Pluggable Pillar 1 metric provider. Swap or extend via the registry."""

    provider_id: str

    def measure_heavy_up_volume(self, bars: list[dict[str, Any]]) -> dict[str, Any]:
        """Primary Pillar 1 signal: up-day vs down-day volume and accumulation."""

    def measure_key_levels_eaten(self, bars: list[dict[str, Any]]) -> dict[str, Any]:
        """Resistance absorption: pivot/base highs broken and held."""

    def measure_insider_form4(self, ticker: str, filing: dict[str, Any]) -> dict[str, Any]:
        """Low-weight Form 4 / insider buying from the local Filing Intel store."""

    def measure_stock_personality(
        self,
        ticker: str,
        bars: list[dict[str, Any]],
        *,
        compact_dir: Path | None = None,
        skill_dir: Path | None = None,
    ) -> dict[str, Any]:
        """Short-timeframe behavior at levels, pullbacks, gaps, and close location."""


class DailyOhlcvCapitalFlowProvider:
    """Default $0 provider: cached daily OHLCV plus local Filing Intel Form 4 rows."""

    provider_id = DEFAULT_CAPITAL_FLOW_PROVIDER_ID

    def measure_heavy_up_volume(self, bars: list[dict[str, Any]]) -> dict[str, Any]:
        return measure_heavy_up_volume(bars)

    def measure_key_levels_eaten(self, bars: list[dict[str, Any]]) -> dict[str, Any]:
        return measure_key_levels_eaten(bars)

    def measure_insider_form4(self, ticker: str, filing: dict[str, Any]) -> dict[str, Any]:
        return measure_insider_form4(ticker, filing)

    def measure_stock_personality(
        self,
        ticker: str,
        bars: list[dict[str, Any]],
        *,
        compact_dir: Path | None = None,
        skill_dir: Path | None = None,
    ) -> dict[str, Any]:
        return measure_stock_personality(ticker, bars, compact_dir=compact_dir, skill_dir=skill_dir)


def register_capital_flow_provider(provider: CapitalFlowProvider) -> None:
    provider_id = str(getattr(provider, "provider_id", "") or "").strip()
    if not provider_id:
        raise ValueError("provider_id_required")
    _PROVIDERS[provider_id] = provider


def reset_capital_flow_providers() -> None:
    _PROVIDERS.clear()
    register_capital_flow_provider(DailyOhlcvCapitalFlowProvider())


def get_capital_flow_provider(provider_id: str | None = None) -> CapitalFlowProvider:
    if not _PROVIDERS:
        reset_capital_flow_providers()
    key = (provider_id or DEFAULT_CAPITAL_FLOW_PROVIDER_ID).strip() or DEFAULT_CAPITAL_FLOW_PROVIDER_ID
    provider = _PROVIDERS.get(key)
    if provider is None:
        raise KeyError(f"unknown_capital_flow_provider:{key}")
    return provider


def list_capital_flow_providers() -> list[str]:
    if not _PROVIDERS:
        reset_capital_flow_providers()
    return sorted(_PROVIDERS)


def measure_heavy_up_volume(bars: list[dict[str, Any]]) -> dict[str, Any]:
    if len(bars) < 21:
        return _subitem(
            "heavy_up_volume",
            label="Heavy up-day volume",
            score=None,
            evidence={"reason": "insufficient_bars_for_20d_volume", "bars": len(bars)},
            weight="primary",
        )
    avg50 = _avg_volume(bars, SMA_50) if len(bars) >= SMA_50 else _avg_volume(bars, len(bars))

    def _window_stats(window: int) -> dict[str, Any]:
        sample = bars[-window:] if len(bars) >= window else bars
        up_vol = 0.0
        down_vol = 0.0
        up_vols: list[float] = []
        accum = 0
        dist = 0
        measured_days = 0
        start_index = len(bars) - len(sample)
        for offset, row in enumerate(sample):
            idx = start_index + offset
            if idx <= 0:
                continue
            close = _finite(row.get("close"))
            prev_close = _finite(bars[idx - 1].get("close"))
            volume = _finite(row.get("volume"))
            prev_volume = _finite(bars[idx - 1].get("volume"))
            if close is None or prev_close is None or volume is None:
                continue
            measured_days += 1
            up_day = close > prev_close
            down_day = close < prev_close
            heavy = (prev_volume is not None and volume > prev_volume) or (
                avg50 is not None and volume > ACCUM_VOL_MULT * avg50
            )
            if up_day:
                up_vol += volume
                up_vols.append(volume)
                if heavy:
                    accum += 1
            elif down_day:
                down_vol += volume
                if heavy:
                    dist += 1
        ratio = None
        if down_vol > 0:
            ratio = up_vol / down_vol
        elif up_vol > 0:
            ratio = 99.0
        up_avg = _mean(up_vols)
        up_vs_avg = None if up_avg is None or not avg50 else up_avg / avg50
        return {
            "up_volume": _round(up_vol, 2),
            "down_volume": _round(down_vol, 2),
            "up_down_vol_ratio": _round(ratio),
            "up_vol_vs_50d_avg": _round(up_vs_avg),
            "accumulation_days": accum,
            "distribution_days": dist,
            "measured_days": measured_days,
            "window": window,
        }

    stats20 = _window_stats(20)
    stats50 = _window_stats(50) if len(bars) >= 51 else _window_stats(len(bars))
    ratio20 = _finite(stats20.get("up_down_vol_ratio"))
    ratio50 = _finite(stats50.get("up_down_vol_ratio"))
    up_vs = _finite(stats20.get("up_vol_vs_50d_avg"))
    accum20 = int(stats20.get("accumulation_days") or 0)
    dist20 = int(stats20.get("distribution_days") or 0)
    if ratio20 is None:
        score = None
    else:
        score = 1
        if ratio20 >= 0.8:
            score = 2
        if ratio20 >= 1.0:
            score = 3
        if ratio20 >= 1.2 and accum20 >= dist20 and ((ratio50 or 0) >= 1.1 or (up_vs or 0) >= 1.0):
            score = 4
        if ratio20 >= 1.5 and (ratio50 or 0) >= 1.3 and (up_vs or 0) >= 1.1 and accum20 > dist20:
            score = 5
    evidence = {
        "up_down_vol_ratio_20d": stats20.get("up_down_vol_ratio"),
        "up_down_vol_ratio_50d": stats50.get("up_down_vol_ratio"),
        "up_vol_vs_50d_avg": stats20.get("up_vol_vs_50d_avg"),
        "accumulation_days_20d": stats20.get("accumulation_days"),
        "accumulation_days_50d": stats50.get("accumulation_days"),
        "distribution_days_20d": stats20.get("distribution_days"),
        "distribution_days_50d": stats50.get("distribution_days"),
        "avg_volume_50d": _round(avg50, 2),
        "window_20d": stats20,
        "window_50d": stats50,
        "accumulation_rule": "up close with volume > prior day or > 1.2x 50d avg",
    }
    return _subitem(
        "heavy_up_volume",
        label="Heavy up-day volume",
        score=score,
        evidence=evidence,
        weight="primary",
    )


def _pivot_highs(bars: list[dict[str, Any]], *, radius: int = PIVOT_RADIUS) -> list[dict[str, Any]]:
    pivots: list[dict[str, Any]] = []
    if len(bars) < radius * 2 + 3:
        return pivots
    last_confirmable = len(bars) - HOLD_SESSIONS - 1
    for idx in range(radius, min(len(bars) - radius, last_confirmable)):
        high = _finite(bars[idx].get("high")) or _finite(bars[idx].get("close"))
        if high is None:
            continue
        window_highs = []
        for j in range(idx - radius, idx + radius + 1):
            other = _finite(bars[j].get("high")) or _finite(bars[j].get("close"))
            if other is not None:
                window_highs.append(other)
        if window_highs and high >= max(window_highs) - 1e-12:
            pivots.append({"index": idx, "date": bars[idx].get("date"), "level": high})
    # Keep unique nearby levels, preferring the higher print.
    cleaned: list[dict[str, Any]] = []
    for pivot in pivots:
        if cleaned and abs(float(pivot["level"]) - float(cleaned[-1]["level"])) / float(cleaned[-1]["level"]) < 0.005:
            if float(pivot["level"]) >= float(cleaned[-1]["level"]):
                cleaned[-1] = pivot
            continue
        cleaned.append(pivot)
    return cleaned[-12:]


def measure_key_levels_eaten(bars: list[dict[str, Any]], *, hold_sessions: int = HOLD_SESSIONS) -> dict[str, Any]:
    if len(bars) < SMA_50 + hold_sessions + PIVOT_RADIUS:
        return _subitem(
            "key_levels_eaten",
            label="Key levels eaten with ease",
            score=None,
            evidence={"reason": "insufficient_bars_for_level_absorption", "bars": len(bars), "absorbed_levels": []},
        )
    pivots = _pivot_highs(bars)
    absorbed: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    attempted = 0
    for pivot in pivots:
        level = float(pivot["level"])
        start = int(pivot["index"]) + 1
        breakout_idx = None
        breakout_avg50 = None
        for idx in range(start, len(bars) - hold_sessions):
            close = _finite(bars[idx].get("close"))
            volume = _finite(bars[idx].get("volume"))
            avg50 = _avg_volume_through(bars, idx, SMA_50)
            if close is None or volume is None or avg50 is None:
                continue
            if close > level and volume > avg50:
                breakout_idx = idx
                breakout_avg50 = avg50
                break
        if breakout_idx is None:
            continue
        attempted += 1
        hold_slice = bars[breakout_idx : breakout_idx + hold_sessions + 1]
        closes = [_finite(row.get("close")) for row in hold_slice]
        lows = [_finite(row.get("low")) for row in hold_slice]
        incomplete = (
            len(hold_slice) < hold_sessions + 1
            or any(item is None for item in closes)
            or any(item is None for item in lows)
        )
        close_vals = [item for item in closes if item is not None]
        low_vals = [item for item in lows if item is not None]
        held = (
            not incomplete
            and bool(close_vals)
            and close_vals[0] > level
            and all(item >= level for item in close_vals[1:])
        )
        breakout_close = _finite(bars[breakout_idx].get("close"))
        breakout_vol = _finite(bars[breakout_idx].get("volume"))
        min_low = min(low_vals) if low_vals and not incomplete else None
        dip_below_level = 0.0
        if min_low is not None and min_low < level and level:
            dip_below_level = (level - min_low) / level * 100.0
        dip_from_breakout = 0.0
        if min_low is not None and breakout_close:
            dip_from_breakout = max(0.0, (breakout_close - min_low) / breakout_close * 100.0)
        pullback = max(dip_below_level, dip_from_breakout)
        if incomplete:
            ease = "failed"
        elif not held:
            ease = "failed"
        elif pullback <= EASE_PULLBACK_PCT:
            ease = "eaten with ease"
        elif pullback <= HOLD_PULLBACK_PCT:
            ease = "held"
        else:
            ease = "held"
        row = {
            "level": _round(level, 4),
            "pivot_date": pivot.get("date"),
            "breakout_date": bars[breakout_idx].get("date"),
            "breakout_volume_ratio": _round(
                None if not breakout_avg50 or breakout_vol is None else breakout_vol / breakout_avg50
            ),
            "pullback_depth_pct": None if incomplete else _round(pullback),
            "held_sessions": hold_sessions if held else 0,
            "ease_label": ease,
            "hold_sessions_required": hold_sessions,
        }
        if incomplete:
            row["reason"] = "hold_window_incomplete"
        if held:
            absorbed.append(row)
        else:
            failed.append(row)
    ease_count = sum(1 for row in absorbed if row.get("ease_label") == "eaten with ease")
    held_count = len(absorbed)
    if not pivots:
        score = 1
    elif ease_count >= 2 or (ease_count >= 1 and held_count >= 2):
        score = 5
    elif ease_count >= 1 or held_count >= 2:
        score = 4
    elif held_count >= 1:
        score = 3
    elif attempted:
        score = 2
    else:
        score = 1
    evidence = {
        "pivot_count": len(pivots),
        "attempted_breakouts": attempted,
        "absorbed_levels": absorbed,
        "failed_levels": failed,
        "absorbed_count": held_count,
        "ease_count": ease_count,
        "hold_sessions": hold_sessions,
        "volume_rule": "breakout volume > 50d average volume as of the breakout session",
        "pullback_rule": "shallow pullback <= 4% and no close back under the level within N sessions",
    }
    return _subitem(
        "key_levels_eaten",
        label="Key levels eaten with ease",
        score=score,
        evidence=evidence,
    )


def measure_insider_form4(ticker: str, filing: dict[str, Any]) -> dict[str, Any]:
    trades = [row for row in (filing.get("insider_trades") or []) if isinstance(row, dict)]
    buys = [row for row in trades if str(row.get("code") or "").upper() == "P"]
    sells = [row for row in trades if str(row.get("code") or "").upper() == "S"]
    extra = {"weight": FORM4_WEIGHT, "caveat": FORM4_CAVEAT, "ticker": ticker}
    if not trades:
        return _subitem(
            "insider_form4",
            label="Form 4 insider buying",
            score=None,
            evidence={
                "reason": "no_form4_in_local_store",
                "buy_count": 0,
                "sell_count": 0,
                "trades": [],
                "caveat": FORM4_CAVEAT,
            },
            **extra,
        )
    buy_value = sum(_finite(row.get("value_usd")) or 0.0 for row in buys)
    if len(buys) >= 2 or buy_value >= 250_000:
        score = 4
    elif buys:
        score = 3
    elif sells:
        score = 2
    else:
        score = 2
    # Low-weight noise: never let Form 4 alone print a 5.
    score = min(score, 4)
    evidence = {
        "buy_count": len(buys),
        "sell_count": len(sells),
        "buy_value_usd": _round(buy_value, 2),
        "recent_buys": [
            {
                "owner_name": row.get("owner_name"),
                "transaction_date": row.get("transaction_date"),
                "shares": row.get("shares"),
                "price": row.get("price"),
                "value_usd": row.get("value_usd"),
                "code": row.get("code"),
            }
            for row in buys[:6]
        ],
        "caveat": FORM4_CAVEAT,
        "note": "Form 4 insider buying is labeled usually noise and carries low weight in Pillar 1.",
    }
    return _subitem(
        "insider_form4",
        label="Form 4 insider buying",
        score=score,
        evidence=evidence,
        **extra,
    )


def _skill_root() -> Path:
    raw = (os.getenv(SKILL_DIR_ENV) or "").strip()
    if raw:
        return Path(raw)
    return Path(__file__).resolve().parents[1]


def _compact_roots(compact_dir: Path | None) -> list[Path]:
    if compact_dir is not None:
        return [compact_dir]
    override = (os.getenv(COMPACT_DIR_ENV) or "").strip()
    if override:
        return [Path(override)]
    skill = _skill_root()
    return [skill / "data" / "eodhd" / "compact", skill.parent / "data" / "eodhd" / "compact"]


def load_local_intraday_bars(
    ticker: str,
    *,
    compact_dir: Path | None = None,
    skill_dir: Path | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """Read a local minute/intraday cache only. Never calls Schwab or the recorder."""
    symbol = ticker.upper()
    names = (f"{symbol}.csv", f"{symbol}.parquet", f"{symbol}.US.csv")
    folders = ("intraday", "minute", "minutes")
    roots = _compact_roots(compact_dir)
    skill = skill_dir or _skill_root()
    roots.append(skill / "data" / "intraday")
    for root in roots:
        for folder in folders:
            for name in names:
                path = root / folder / name
                if not path.is_file():
                    continue
                rows = _read_local_intraday_file(path)
                if rows:
                    return rows, f"local:{path.name}"
    return [], None


def _read_local_intraday_file(path: Path) -> list[dict[str, Any]]:
    try:
        import pandas as pd
    except Exception:
        return []
    try:
        frame = pd.read_parquet(path) if path.suffix.lower() == ".parquet" else pd.read_csv(path)
    except Exception as exc:
        LOG.warning("Could not read local intraday bars %s: %s", path.name, exc)
        return []
    if frame is None or getattr(frame, "empty", True):
        return []
    frame = frame.copy()
    frame.columns = [str(col).strip().lower() for col in frame.columns]
    rows: list[dict[str, Any]] = []
    for _idx, row in frame.iterrows():
        close = _finite(row.get("close"))
        if close is None:
            continue
        rows.append(
            {
                "open": _finite(row.get("open")),
                "high": _finite(row.get("high")),
                "low": _finite(row.get("low")),
                "close": close,
                "volume": _finite(row.get("volume")),
            }
        )
    return rows


def _gap_stats(bars: list[dict[str, Any]], window: int) -> dict[str, Any]:
    sample = bars[-window:] if len(bars) > window else bars
    gaps: list[float] = []
    gap_ups = 0
    gap_and_go = 0
    gap_fade = 0
    start = len(bars) - len(sample)
    for offset, row in enumerate(sample):
        idx = start + offset
        if idx <= 0:
            continue
        open_px, _high, _low, close = _bar_ohlc(row)
        prev_close = _finite(bars[idx - 1].get("close"))
        if open_px is None or prev_close in (None, 0) or close is None:
            continue
        gap = (open_px / prev_close - 1.0) * 100.0
        gaps.append(gap)
        if gap >= 1.0:
            gap_ups += 1
            if close > open_px:
                gap_and_go += 1
            elif close < open_px:
                gap_fade += 1
    abs_gaps = [abs(item) for item in gaps]
    return {
        "avg_abs_gap_pct": _round(_mean(abs_gaps)),
        "max_abs_gap_pct": _round(max(abs_gaps) if abs_gaps else None),
        "gap_up_count": gap_ups,
        "gap_and_go_rate": _round(None if gap_ups == 0 else gap_and_go / gap_ups),
        "gap_fade_rate": _round(None if gap_ups == 0 else gap_fade / gap_ups),
        "window": window,
    }


def _clv_stats(bars: list[dict[str, Any]], window: int) -> dict[str, Any]:
    sample = bars[-window:] if len(bars) >= window else bars
    values = [item for item in (_clv(row) for row in sample) if item is not None]
    top = [item for item in values if item >= 0.75]
    return {
        "mean_clv": _round(_mean(values)),
        "pct_closes_top_quartile": _round(None if not values else 100.0 * len(top) / len(values)),
        "sessions": len(values),
        "window": window,
    }


def _pullback_stats(bars: list[dict[str, Any]], window: int) -> dict[str, Any]:
    sample = bars[-window:] if len(bars) >= window else bars
    ranges: list[float] = []
    pullbacks: list[float] = []
    swing_high = None
    for row in sample:
        _open_px, high, low, close = _bar_ohlc(row)
        if high is not None and low is not None and close:
            ranges.append((high - low) / close * 100.0)
        if high is not None:
            swing_high = high if swing_high is None else max(swing_high, high)
        if swing_high and close:
            pullbacks.append((swing_high - close) / swing_high * 100.0)
    typical = _mean(pullbacks)
    klass = None
    if typical is not None:
        if typical <= 3.0:
            klass = "tight"
        elif typical <= 6.0:
            klass = "normal"
        else:
            klass = "wide/whippy"
    return {
        "avg_range_pct": _round(_mean(ranges)),
        "avg_pullback_from_swing_high_pct": _round(typical),
        "pullback_class": klass,
        "window": window,
    }


def measure_stock_personality(
    ticker: str,
    bars: list[dict[str, Any]],
    *,
    compact_dir: Path | None = None,
    skill_dir: Path | None = None,
) -> dict[str, Any]:
    intra_rows, intra_source = load_local_intraday_bars(ticker, compact_dir=compact_dir, skill_dir=skill_dir)
    if intra_rows and len(intra_rows) < MIN_INTRADAY_BARS:
        intra_rows, intra_source = [], None
    source_bars = intra_rows if intra_rows else bars
    if len(bars) < 21:
        return _subitem(
            "stock_personality",
            label="Stock personality",
            score=None,
            evidence={"reason": "insufficient_bars_for_personality", "bars": len(bars)},
            intraday_source=INTRADAY_SOURCE_DAILY,
            intraday_todo=INTRADAY_TODO,
        )
    clv20 = _clv_stats(source_bars, 20)
    clv50 = _clv_stats(source_bars, 50)
    gaps20 = _gap_stats(bars, 20)
    gaps50 = _gap_stats(bars, 50)
    pull20 = _pullback_stats(source_bars, 20)
    pull50 = _pullback_stats(source_bars, 50)
    mean_clv = _finite(clv20.get("mean_clv"))
    top_q = _finite(clv20.get("pct_closes_top_quartile"))
    pull = _finite(pull20.get("avg_pullback_from_swing_high_pct"))
    go_rate = _finite(gaps20.get("gap_and_go_rate"))
    fade_rate = _finite(gaps20.get("gap_fade_rate"))
    if mean_clv is None:
        score = None
    else:
        points = 1
        if mean_clv >= 0.50:
            points = 2
        if mean_clv >= 0.55 and (top_q or 0) >= 25:
            points = 3
        if mean_clv >= 0.60 and (top_q or 0) >= 35 and (pull is None or pull <= 6.0):
            points = 4
        if (
            mean_clv >= 0.65
            and (top_q or 0) >= 45
            and (pull is None or pull <= 4.0)
            and (go_rate is None or fade_rate is None or go_rate >= fade_rate)
        ):
            points = 5
        score = points
    using_daily = not intra_rows
    evidence = {
        "clv_mean_20d": clv20.get("mean_clv"),
        "clv_mean_50d": clv50.get("mean_clv"),
        "pct_closes_top_quartile_20d": clv20.get("pct_closes_top_quartile"),
        "pct_closes_top_quartile_50d": clv50.get("pct_closes_top_quartile"),
        "gap_behavior_20d": gaps20,
        "gap_behavior_50d": gaps50,
        "pullback_20d": pull20,
        "pullback_50d": pull50,
        "intraday_source": INTRADAY_SOURCE_LOCAL if intra_rows else INTRADAY_SOURCE_DAILY,
        "intraday_cache": intra_source,
        "note": (
            "Computed from daily OHLC range and close-location stats."
            if using_daily
            else "Computed from a local read-only minute/intraday cache."
        ),
    }
    extra: dict[str, Any] = {
        "intraday_source": INTRADAY_SOURCE_LOCAL if intra_rows else INTRADAY_SOURCE_DAILY,
    }
    if using_daily:
        extra["intraday_todo"] = INTRADAY_TODO
    return _subitem(
        "stock_personality",
        label="Stock personality",
        score=score,
        evidence=evidence,
        **extra,
    )


def _weighted_pillar1_score(sub_items: dict[str, dict[str, Any]]) -> int | None:
    primary = sub_items.get("heavy_up_volume") or {}
    if primary.get("score") is None:
        return None
    weighted = 0.0
    weight_sum = 0.0
    for key, weight in PILLAR1_WEIGHTS.items():
        score = (sub_items.get(key) or {}).get("score")
        if score is None:
            continue
        weighted += float(score) * weight
        weight_sum += weight
    if weight_sum <= 0:
        return None
    return _clamp_score(weighted / weight_sum)


def build_pillar_capital_flows(
    ticker: str,
    bars: list[dict[str, Any]],
    filing: dict[str, Any],
    *,
    provider: CapitalFlowProvider | None = None,
    compact_dir: Path | None = None,
    skill_dir: Path | None = None,
) -> dict[str, Any]:
    active = provider or get_capital_flow_provider()
    heavy = active.measure_heavy_up_volume(bars)
    levels = active.measure_key_levels_eaten(bars)
    form4 = active.measure_insider_form4(ticker, filing)
    personality = active.measure_stock_personality(ticker, bars, compact_dir=compact_dir, skill_dir=skill_dir)
    # Guarantee the Form 4 caveat even if a swapped provider forgets it.
    form4["weight"] = FORM4_WEIGHT
    form4["caveat"] = FORM4_CAVEAT
    sub_items = {
        "heavy_up_volume": heavy,
        "key_levels_eaten": levels,
        "insider_form4": form4,
        "stock_personality": personality,
    }
    score = _weighted_pillar1_score(sub_items)
    evidence = {
        "provider_id": active.provider_id,
        "weights": dict(PILLAR1_WEIGHTS),
        "primary_signal": "heavy_up_volume",
        "sub_item_scores": {key: (sub_items[key] or {}).get("score") for key in PILLAR1_SUBITEM_ORDER},
        "up_down_vol_ratio_20d": (heavy.get("evidence") or {}).get("up_down_vol_ratio_20d"),
        "up_down_vol_ratio_50d": (heavy.get("evidence") or {}).get("up_down_vol_ratio_50d"),
        "absorbed_levels": (levels.get("evidence") or {}).get("absorbed_levels") or [],
        "form4_caveat": FORM4_CAVEAT,
        "intraday_source": personality.get("intraday_source"),
    }
    return _pillar(
        "capital_flows",
        score=score,
        evidence=evidence,
        provider_id=active.provider_id,
        sub_items=sub_items,
        sub_item_order=list(PILLAR1_SUBITEM_ORDER),
    )


def _aligned_excess(bars: list[dict[str, Any]], spy_bars: list[dict[str, Any]], sessions: int) -> float | None:
    left = {row["date"]: float(row["close"]) for row in bars if row.get("date") and _finite(row.get("close"))}
    right = {row["date"]: float(row["close"]) for row in spy_bars if row.get("date") and _finite(row.get("close"))}
    dates = sorted(set(left) & set(right))
    if len(dates) <= sessions:
        return None
    start = dates[-1 - sessions]
    end = dates[-1]
    name_ret = _pct_change(left[end], left[start])
    spy_ret = _pct_change(right[end], right[start])
    if name_ret is None or spy_ret is None:
        return None
    return name_ret - spy_ret


def build_pillar_price_action(
    bars: list[dict[str, Any]],
    spy_bars: list[dict[str, Any]],
    technical: dict[str, Any],
) -> dict[str, Any]:
    closes = _closes(bars)
    close = closes[-1] if closes else None
    sma50 = _sma(closes, SMA_50)
    sma200 = _sma(closes, SMA_200)
    stage2 = technical.get("stage2")
    excess20 = _aligned_excess(bars, spy_bars, 20)
    clv20 = _clv_stats(bars, 20) if bars else {"mean_clv": None}
    pull20 = _pullback_stats(bars, 20) if bars else {"avg_pullback_from_swing_high_pct": None}
    pullback_pct = _finite(pull20.get("avg_pullback_from_swing_high_pct"))
    if close is None or sma50 is None or sma200 is None:
        return _pillar(
            "price_action_confirms",
            score=None,
            evidence={
                "reason": "sma_history_incomplete",
                "close": _round(close, 4),
                "sma50": _round(sma50, 4),
                "sma200": _round(sma200, 4),
                "stage2": stage2,
            },
        )
    checks = {
        "stage2": bool(stage2) if stage2 is not None else False,
        "close_above_sma50": close > sma50,
        "close_above_sma200": close > sma200,
        "sma50_above_sma200": sma50 > sma200,
        "rs_vs_spy_20d_positive": bool(excess20 is not None and excess20 > 0),
        "clv_20d_constructive": bool((_finite(clv20.get("mean_clv")) or 0) >= 0.55),
        "pullback_contained": bool(pullback_pct is not None and pullback_pct <= 8.0),
    }
    points = sum(1 for flag in checks.values() if flag)
    if points >= 6:
        score = 5
    elif points >= 5:
        score = 4
    elif points >= 3:
        score = 3
    elif points >= 2:
        score = 2
    else:
        score = 1
    evidence = {
        "stage2": stage2,
        "close": _round(close, 4),
        "sma50": _round(sma50, 4),
        "sma200": _round(sma200, 4),
        "pct_above_sma50": _round(_pct_change(close, sma50)),
        "excess_20d_vs_spy_pct": _round(excess20),
        "clv_mean_20d": clv20.get("mean_clv"),
        "pullback_20d": pull20,
        "checks": checks,
        "checks_passed": points,
    }
    return _pillar("price_action_confirms", score=score, evidence=evidence)


def _event_blob(event: dict[str, Any]) -> str:
    tags = " ".join(str(tag) for tag in (event.get("tags") or []))
    return " ".join(
        [
            str(event.get("change_type") or ""),
            str(event.get("summary") or ""),
            str(event.get("direction") or ""),
            tags,
        ]
    ).lower()


def _classify_filing_event(event: dict[str, Any]) -> dict[str, Any]:
    form = event.get("form") or event.get("form_type") or event.get("source")
    items = str(event.get("items") or "")
    resolved_form = str(form or "").strip() or None
    if resolved_form and "2.02" in items and "2.02" not in resolved_form:
        resolved_form = f"{resolved_form} Item 2.02"
    return classify_catalyst_tier(
        catalyst_type=str(event.get("catalyst_type") or event.get("change_type") or "") or None,
        text=_event_blob(event),
        explicit_tier=event.get("catalyst_tier"),
        form_type=resolved_form,
    )


def _representative_tier(classified_events: list[dict[str, Any]]) -> dict[str, Any]:
    ranked = [row for row in classified_events if row.get("tier") in (1, 2, 3, 4)]
    if not ranked:
        return classify_catalyst_tier()
    winning = min(ranked, key=lambda row: int(row["tier"]))
    dip_buy_banned = any(bool(row.get("dip_buy_banned")) for row in classified_events)
    counts_as_catalyst = any(bool(row.get("counts_as_catalyst")) for row in classified_events)
    out = dict(winning)
    out["dip_buy_banned"] = dip_buy_banned or bool(winning.get("dip_buy_banned"))
    out["counts_as_catalyst"] = counts_as_catalyst
    if int(winning["tier"]) == 4:
        out["counts_as_catalyst"] = False
        out["dip_buy_banned"] = True
        out["pillar3_eligible"] = False
    return out


def _pillar3_tier_fields(classified: dict[str, Any], *, gate_note: str) -> dict[str, Any]:
    return {
        "catalyst_tier": classified.get("tier"),
        "catalyst_tier_label": classified.get("short_label") or classified.get("tier_label") or "Unclassified",
        "pillar3_eligible": bool(classified.get("pillar3_eligible")),
        "counts_as_catalyst": bool(classified.get("counts_as_catalyst")),
        "dip_buy_banned": bool(classified.get("dip_buy_banned")),
        "rule_note": classified.get("rule_note") or gate_note,
        "pillar3_gate_note": gate_note,
    }


def build_pillar_catalyst(filing: dict[str, Any]) -> dict[str, Any]:
    events = [row for row in (filing.get("events") or []) if isinstance(row, dict)]
    if not events:
        classified = classify_catalyst_tier()
        _gated, _passed, gate_note = enforce_pillar3_tier_gate(None, classified.get("tier"))
        return _pillar(
            "catalyst_significance",
            score=None,
            evidence={"reason": "no filing intel events", "events": [], "direct_hits": []},
            **_pillar3_tier_fields(classified, gate_note=gate_note),
        )
    scored_events = []
    classified_events = []
    direct_hits = []
    bullish_direct = 0
    bearish_direct = 0
    for event in events:
        blob = _event_blob(event)
        direct = any(token in blob for token in CATALYST_DIRECT_TOKENS)
        direction = str(event.get("direction") or "neutral").lower()
        severity = int(event.get("severity") or 1)
        classified = _classify_filing_event(event)
        classified_events.append(classified)
        row = {
            "event_date": event.get("event_date"),
            "change_type": event.get("change_type"),
            "summary": event.get("summary"),
            "direction": direction,
            "severity": severity,
            "hits_revenue_or_earnings": direct,
            "catalyst_tier": classified.get("tier"),
            "catalyst_tier_label": classified.get("short_label"),
            "pillar3_eligible": classified.get("pillar3_eligible"),
            "counts_as_catalyst": classified.get("counts_as_catalyst"),
            "dip_buy_banned": classified.get("dip_buy_banned"),
        }
        scored_events.append(row)
        if direct:
            direct_hits.append(row)
            if direction == "bullish":
                bullish_direct += 1
            elif direction == "bearish":
                bearish_direct += 1
    max_severity = max(int(row.get("severity") or 1) for row in scored_events)
    if bearish_direct and not bullish_direct:
        score = 1
    elif bullish_direct and max_severity >= 4:
        score = 5
    elif bullish_direct:
        score = 4
    elif direct_hits:
        score = 3
    elif any(str(row.get("direction")) == "bullish" for row in scored_events):
        score = 3
    else:
        score = 2
    representative = _representative_tier(classified_events)
    gated_score, gate_passed, gate_note = enforce_pillar3_tier_gate(score, representative.get("tier"))
    evidence = {
        "event_count": len(events),
        "direct_hits": direct_hits,
        "events": scored_events[:8],
        "bullish_direct_count": bullish_direct,
        "bearish_direct_count": bearish_direct,
        "raw_score": score,
        "note": "Scores how directly Filing Intel events hit revenue or earnings. Pillar 3 can only pass on Tier 1-2.",
        "rule_note": representative.get("rule_note") or gate_note,
    }
    pillar = _pillar(
        "catalyst_significance",
        score=gated_score,
        evidence=evidence,
        **_pillar3_tier_fields(representative, gate_note=gate_note),
    )
    pillar["passed"] = bool(gate_passed and gated_score is not None and gated_score >= PASS_SCORE)
    return pillar


def _span_days(start: str, end: str) -> int | None:
    try:
        return (date.fromisoformat(str(end)[:10]) - date.fromisoformat(str(start)[:10])).days
    except ValueError:
        return None


def _fact_units(concept: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for unit, items in (concept.get("units") or {}).items():
        if str(unit).upper() not in {"USD", "USD/SHARES"}:
            continue
        for item in items or []:
            if isinstance(item, dict):
                rows.append(item)
    return rows


def _duration_facts(ns: dict[str, Any], tags: tuple[str, ...]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for tag in tags:
        concept = ns.get(tag) or {}
        if not isinstance(concept, dict):
            continue
        for item in _fact_units(concept):
            if item.get("val") is None or not item.get("start") or not item.get("end"):
                continue
            form = str(item.get("form") or "")
            if form and not (form in {"10-Q", "10-K", "10-Q/A", "10-K/A"} or form.startswith("10-")):
                continue
            span = _span_days(str(item["start"]), str(item["end"]))
            if span is None:
                continue
            rows.append({**item, "tag": tag, "span": span, "end": str(item["end"])[:10]})
    return rows


def _latest_by_end(rows: list[dict[str, Any]], span_range: tuple[int, int]) -> dict[str, dict[str, Any]]:
    best: dict[str, dict[str, Any]] = {}
    lo, hi = span_range
    for row in rows:
        span = int(row.get("span") or 0)
        if not (lo <= span <= hi):
            continue
        end = str(row.get("end") or "")[:10]
        prev = best.get(end)
        if prev is None or str(row.get("filed") or "") >= str(prev.get("filed") or ""):
            best[end] = row
    return best


def _prior_end(ends: list[str], current: str, *, days: int, slack: int = 25) -> str | None:
    try:
        current_date = date.fromisoformat(str(current)[:10])
    except ValueError:
        return None
    best = None
    best_gap = None
    for end in ends:
        if end >= current:
            continue
        try:
            gap = abs((current_date - date.fromisoformat(str(end)[:10])).days - days)
        except ValueError:
            continue
        if gap <= slack and (best_gap is None or gap < best_gap):
            best = end
            best_gap = gap
    return best


def _series_from_facts(ns: dict[str, Any], tags: tuple[str, ...]) -> dict[str, float]:
    rows = _duration_facts(ns, tags)
    quarterly = _latest_by_end(rows, QUARTER_SPAN_DAYS)
    half = _latest_by_end(rows, HALF_SPAN_DAYS)
    nine = _latest_by_end(rows, NINE_MONTH_SPAN_DAYS)
    annual = _latest_by_end(rows, ANNUAL_SPAN_DAYS)
    values: dict[str, float] = {}
    for end, row in quarterly.items():
        number = _finite(row.get("val"))
        if number is not None:
            values[end] = number
    for end, row in half.items():
        if end in values:
            continue
        prior = _prior_end(list(quarterly), end, days=91)
        half_val = _finite(row.get("val"))
        q1 = _finite((quarterly.get(prior) or {}).get("val")) if prior else None
        if half_val is not None and q1 is not None:
            values[end] = half_val - q1
    for end, row in nine.items():
        if end in values:
            continue
        prior = _prior_end(list(half) + list(values), end, days=91)
        nine_val = _finite(row.get("val"))
        h1 = None
        if prior:
            h1 = _finite((half.get(prior) or {}).get("val"))
            if h1 is None and prior in values:
                q_prior = _prior_end(list(values), prior, days=91)
                if q_prior and q_prior in values:
                    h1 = values[q_prior] + values[prior]
        if nine_val is not None and h1 is not None:
            values[end] = nine_val - h1
    for end, row in annual.items():
        if end in values:
            continue
        prior = _prior_end(list(nine) + list(values), end, days=91)
        annual_val = _finite(row.get("val"))
        ytd = _finite((nine.get(prior) or {}).get("val")) if prior else None
        if ytd is None and prior and prior in values:
            earlier = [item for item in sorted(values) if item < end][-3:]
            if len(earlier) == 3:
                ytd = sum(values[item] for item in earlier)
        if annual_val is not None and ytd is not None:
            values[end] = annual_val - ytd
    return values


def extract_quarterly_operating_history(facts: dict[str, Any] | None) -> dict[str, Any]:
    """Point-in-time quarterly operating series from cached companyfacts. Fail soft."""
    empty = {
        "available": False,
        "reason": "quarterly_history_unavailable",
        "quarters": [],
        "source": None,
    }
    if not isinstance(facts, dict):
        return empty
    ns = ((facts.get("facts") or {}).get("us-gaap") or {}) if isinstance(facts.get("facts"), dict) else {}
    if not ns:
        return empty
    revenue = _series_from_facts(ns, REVENUE_TAGS)
    gross = _series_from_facts(ns, GROSS_PROFIT_TAGS)
    operating = _series_from_facts(ns, OPERATING_INCOME_TAGS)
    net = _series_from_facts(ns, NET_INCOME_TAGS)
    ends = sorted(revenue)
    if len(ends) < MIN_REVENUE_QUARTERS:
        return {
            **empty,
            "reason": "insufficient_quarterly_revenue_history",
            "revenue_quarters": len(ends),
        }
    quarters: list[dict[str, Any]] = []
    for end in ends:
        rev = revenue.get(end)
        gp = gross.get(end)
        op = operating.get(end)
        ni = net.get(end)
        quarters.append(
            {
                "period_end": end,
                "revenue": _round(rev, 2),
                "gross_profit": _round(gp, 2),
                "operating_income": _round(op, 2),
                "net_income": _round(ni, 2),
                "gross_margin_pct": _round(None if rev in (None, 0) or gp is None else (gp / rev) * 100.0),
                "operating_margin_pct": _round(None if rev in (None, 0) or op is None else (op / rev) * 100.0),
            }
        )
    return {
        "available": True,
        "reason": None,
        "quarters": quarters,
        "source": "cached_companyfacts",
        "revenue_quarters": len(quarters),
    }


def _qoq_pct(new: float | None, old: float | None) -> float | None:
    return _pct_change(new, old)


def _history_quarters(fundamentals: dict[str, Any]) -> list[dict[str, Any]]:
    history = fundamentals.get("quarterly_history")
    rows: list[dict[str, Any]] = []
    if isinstance(history, dict):
        rows = [row for row in (history.get("quarters") or []) if isinstance(row, dict)]
    if not rows:
        rows = [row for row in (fundamentals.get("quarters") or []) if isinstance(row, dict)]
    return sorted(rows, key=lambda row: str(row.get("period_end") or ""))


def _revenue_quarter_count(quarters: list[dict[str, Any]]) -> int:
    return sum(1 for row in quarters if _finite(row.get("revenue")) is not None)


def _score_revenue_acceleration(quarters: list[dict[str, Any]]) -> tuple[int | None, dict[str, Any]]:
    usable = [row for row in quarters if _finite(row.get("revenue")) is not None]
    if len(usable) < MIN_REVENUE_QUARTERS:
        return None, {"reason": "insufficient_quarterly_revenue_history"}
    latest = _finite(usable[-1].get("revenue"))
    prior = _finite(usable[-2].get("revenue"))
    older = _finite(usable[-3].get("revenue"))
    latest_qoq = _qoq_pct(latest, prior)
    prior_qoq = _qoq_pct(prior, older)
    evidence = {
        "latest_revenue": _round(latest, 2),
        "prior_revenue": _round(prior, 2),
        "older_revenue": _round(older, 2),
        "latest_qoq_pct": _round(latest_qoq),
        "prior_qoq_pct": _round(prior_qoq),
        "period_end": usable[-1].get("period_end"),
    }
    if latest_qoq is None or prior_qoq is None:
        return None, {**evidence, "reason": "qoq_growth_unmeasured"}
    accelerating = latest_qoq > prior_qoq
    evidence["accelerating"] = accelerating
    if accelerating and latest_qoq > 0:
        return 5, evidence
    if accelerating:
        return 4, evidence
    if latest_qoq > 0:
        return 3, evidence
    return 1, evidence


def _score_margin_inflection(quarters: list[dict[str, Any]]) -> tuple[int | None, dict[str, Any]]:
    if len(quarters) < 2:
        return None, {"reason": "insufficient_quarterly_margin_history"}
    latest = quarters[-1]
    prior = quarters[-2]
    latest_gross = _finite(latest.get("gross_margin_pct"))
    prior_gross = _finite(prior.get("gross_margin_pct"))
    latest_op = _finite(latest.get("operating_margin_pct"))
    prior_op = _finite(prior.get("operating_margin_pct"))
    gross_delta = None if latest_gross is None or prior_gross is None else latest_gross - prior_gross
    op_delta = None if latest_op is None or prior_op is None else latest_op - prior_op
    evidence = {
        "latest_gross_margin_pct": _round(latest_gross),
        "prior_gross_margin_pct": _round(prior_gross),
        "gross_margin_delta_pct": _round(gross_delta),
        "latest_operating_margin_pct": _round(latest_op),
        "prior_operating_margin_pct": _round(prior_op),
        "operating_margin_delta_pct": _round(op_delta),
    }
    deltas = [item for item in (gross_delta, op_delta) if item is not None]
    if not deltas:
        return None, {**evidence, "reason": "quarterly_margins_unmeasured"}
    up = [item for item in deltas if item > 0.25]
    down = [item for item in deltas if item < -0.25]
    if len(up) >= 2 or (len(up) == 1 and max(up) >= 2.0 and not down):
        return 5, evidence
    if up and not down:
        return 4, evidence
    if up:
        return 3, evidence
    if not down:
        return 3, evidence
    if any(item <= -2.0 for item in down):
        return 1, evidence
    return 2, evidence


def _score_losses_narrowing(
    quarters: list[dict[str, Any]], fundamentals: dict[str, Any]
) -> tuple[int | None, dict[str, Any]]:
    incomes = [_finite(row.get("net_income")) for row in quarters]
    latest = incomes[-1] if incomes else None
    prior = incomes[-2] if len(incomes) >= 2 else None
    eps = _finite(fundamentals.get("ttm_eps_diluted"))
    evidence = {
        "latest_net_income": _round(latest, 2),
        "prior_net_income": _round(prior, 2),
        "ttm_eps_diluted": _round(eps),
    }
    if latest is None and eps is None:
        return None, {**evidence, "reason": "profitability_unmeasured"}
    if latest is not None and prior is not None:
        if latest > 0 and prior <= 0:
            return 5, {**evidence, "turned_profitable": True}
        if latest <= 0 and latest > prior:
            return 4, {**evidence, "losses_narrowing": True}
        if latest > 0 and latest >= prior:
            return 3, {**evidence, "already_profitable": True}
        if latest > 0:
            return 3, evidence
        if latest < prior:
            return 1, {**evidence, "losses_widening": True}
        return 2, evidence
    if latest is not None:
        if latest > 0:
            return 3, evidence
        return 2, evidence
    if eps is not None and eps > 0:
        return 3, evidence
    if eps is not None and eps <= 0:
        return 2, evidence
    return None, evidence


def _score_hard_catalyst(filing: dict[str, Any]) -> tuple[int | None, dict[str, Any]]:
    events = [row for row in (filing.get("events") or []) if isinstance(row, dict)]
    if not events:
        return 1, {"reason": "no filing intel events", "catalyst_tier": None, "hard_catalyst": False}
    classified = [_classify_filing_event(event) for event in events]
    representative = _representative_tier(classified)
    tier = representative.get("tier")
    evidence = {
        "catalyst_tier": tier,
        "catalyst_tier_label": representative.get("short_label") or representative.get("tier_label"),
        "pillar3_eligible": bool(representative.get("pillar3_eligible")),
        "hard_catalyst": tier in (1, 2),
    }
    if tier == 1:
        return 5, evidence
    if tier == 2:
        return 4, evidence
    if tier == 3:
        return 2, evidence
    return 1, evidence


def _weighted_inflection_score(signals: dict[str, dict[str, Any]], weights: dict[str, float]) -> int | None:
    weighted = 0.0
    weight_sum = 0.0
    for key, weight in weights.items():
        score = (signals.get(key) or {}).get("score")
        if score is None:
            continue
        weighted += float(score) * float(weight)
        weight_sum += float(weight)
    if weight_sum <= 0:
        return None
    return _clamp_score(weighted / weight_sum)


def build_pillar_inflection(
    fundamentals: dict[str, Any],
    filing: dict[str, Any],
) -> dict[str, Any]:
    """Score Pillar 4 as 'Business about to inflect' from quarterly history."""
    cfg = pillar4_inflection_config()
    pillar_id = str(cfg.get("key") or PILLAR4_ID)
    label = str(cfg.get("name") or PILLAR4_LABEL)
    PILLAR_LABELS[pillar_id] = label
    criteria = [row for row in (cfg.get("criteria") or []) if isinstance(row, dict)]
    weights = {str(row.get("id")): float(row.get("weight") or 0.0) for row in criteria if row.get("id")} or {
        "revenue_growth_accelerating_qoq": 0.30,
        "margin_inflecting_up": 0.25,
        "losses_narrowing_to_profitability": 0.25,
        "hard_catalyst_trajectory_change": 0.20,
    }
    history = fundamentals.get("quarterly_history") if isinstance(fundamentals.get("quarterly_history"), dict) else {}
    quarters = _history_quarters(fundamentals)
    revenue_count = _revenue_quarter_count(quarters)
    history_available = bool(history.get("available")) if history else revenue_count >= MIN_REVENUE_QUARTERS
    catalyst_score, catalyst_evidence = _score_hard_catalyst(filing)
    if not history_available or revenue_count < MIN_REVENUE_QUARTERS:
        reason = (history or {}).get("reason")
        if not reason:
            reason = "insufficient_quarterly_revenue_history" if quarters else "quarterly_history_unavailable"
        evidence = {
            "reason": reason,
            "source": fundamentals.get("source"),
            "quarter_count": len(quarters),
            "revenue_quarters": revenue_count,
            "hard_catalyst": catalyst_evidence,
            "note": "Pillar 4 stays unmeasured when point-in-time quarterly history is unavailable.",
        }
        pillar = _pillar(pillar_id, score=None, evidence=evidence)
        pillar["label"] = label
        pillar["legacy_id"] = "quality_growth_business"
        return pillar
    rev_score, rev_evidence = _score_revenue_acceleration(quarters)
    if rev_score is None:
        evidence = {
            "reason": (rev_evidence or {}).get("reason") or "qoq_growth_unmeasured",
            "source": (history or {}).get("source") or fundamentals.get("source"),
            "quarter_count": len(quarters),
            "revenue_quarters": revenue_count,
            "hard_catalyst": catalyst_evidence,
            "revenue_growth_accelerating_qoq": rev_evidence,
            "note": "Pillar 4 stays unmeasured when quarter-over-quarter revenue growth cannot be measured.",
        }
        pillar = _pillar(pillar_id, score=None, evidence=evidence)
        pillar["label"] = label
        pillar["legacy_id"] = "quality_growth_business"
        return pillar
    margin_score, margin_evidence = _score_margin_inflection(quarters)
    loss_score, loss_evidence = _score_losses_narrowing(quarters, fundamentals)
    signals = {
        "revenue_growth_accelerating_qoq": _subitem(
            "revenue_growth_accelerating_qoq",
            label="Revenue growth accelerating QoQ",
            score=rev_score,
            evidence=rev_evidence,
        ),
        "margin_inflecting_up": _subitem(
            "margin_inflecting_up",
            label="Gross or operating margin inflecting up",
            score=margin_score,
            evidence=margin_evidence,
        ),
        "losses_narrowing_to_profitability": _subitem(
            "losses_narrowing_to_profitability",
            label="Losses narrowing toward profitability",
            score=loss_score,
            evidence=loss_evidence,
        ),
        "hard_catalyst_trajectory_change": _subitem(
            "hard_catalyst_trajectory_change",
            label="Hard catalyst that could change revenue trajectory",
            score=catalyst_score,
            evidence=catalyst_evidence,
        ),
    }
    score = _weighted_inflection_score(signals, weights)
    evidence = {
        "source": (history or {}).get("source") or fundamentals.get("source"),
        "quarter_count": len(quarters),
        "latest_period_end": quarters[-1].get("period_end") if quarters else None,
        "weights": weights,
        "signal_scores": {key: (signals[key] or {}).get("score") for key in signals},
        "latest_qoq_pct": (rev_evidence or {}).get("latest_qoq_pct"),
        "prior_qoq_pct": (rev_evidence or {}).get("prior_qoq_pct"),
        "gross_margin_delta_pct": (margin_evidence or {}).get("gross_margin_delta_pct"),
        "operating_margin_delta_pct": (margin_evidence or {}).get("operating_margin_delta_pct"),
        "latest_net_income": (loss_evidence or {}).get("latest_net_income"),
        "catalyst_tier": (catalyst_evidence or {}).get("catalyst_tier"),
        "note": "Point-in-time inflection from quarterly operating history, Filing Intel, and cached fundamentals.",
    }
    pillar = _pillar(
        pillar_id,
        score=score,
        evidence=evidence,
        sub_items=signals,
        sub_item_order=list(signals),
        short_label=str(cfg.get("short_label") or "P4 Inflection"),
    )
    pillar["label"] = label
    pillar["legacy_id"] = "quality_growth_business"
    return pillar


def build_pillar_quality(
    fundamentals: dict[str, Any],
    filing: dict[str, Any],
) -> dict[str, Any]:
    """Legacy alias. Pillar 4 is now Business about to inflect."""
    return build_pillar_inflection(fundamentals, filing)


def build_four_pillars(
    ticker: str,
    *,
    bars: list[dict[str, Any]],
    spy_bars: list[dict[str, Any]],
    filing: dict[str, Any],
    fundamentals: dict[str, Any],
    technical: dict[str, Any],
    provider: CapitalFlowProvider | None = None,
    compact_dir: Path | None = None,
    skill_dir: Path | None = None,
) -> list[dict[str, Any]]:
    pillars = [
        build_pillar_capital_flows(
            ticker,
            bars,
            filing,
            provider=provider,
            compact_dir=compact_dir,
            skill_dir=skill_dir,
        ),
        build_pillar_price_action(bars, spy_bars, technical),
        build_pillar_catalyst(filing),
        build_pillar_inflection(fundamentals, filing),
    ]
    return pillars


def all_four_pillars_pass(pillars: list[dict[str, Any]]) -> bool:
    for pillar_id in PILLAR_ORDER:
        row = pillar_row_by_id(pillars, pillar_id)
        score = row.get("score")
        if not isinstance(score, int) or score < PASS_SCORE:
            return False
    return True


reset_capital_flow_providers()
