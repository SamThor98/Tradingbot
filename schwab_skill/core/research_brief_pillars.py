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
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from core.catalyst_tiers import classify_catalyst_tier, enrich_filing_intel_event
from core.four_pillars_config import (
    PILLAR4_STABLE_ID,
    canonical_pillar_id,
    is_pillar4_id,
    pillar_4_label,
    pillar_labels,
)

LOG = logging.getLogger(__name__)

PILLAR_ORDER: tuple[str, ...] = (
    "capital_flows",
    "price_action_confirms",
    "catalyst_significance",
    "quality_growth_business",
)
HEAVY_DILUTION_YOY_PCT = 5.0
TIER1_SHRINKING_REVENUE_NOTE = (
    "Shrinking revenue is allowed only when a Tier 1 (binary) catalyst is pending."
)


class _PillarLabelMap(dict[str, str]):
    """Dict-like labels that always resolve Pillar 4 from shared config."""

    def _live(self) -> dict[str, str]:
        return pillar_labels()

    def __getitem__(self, key: str) -> str:
        live = self._live()
        if key in live:
            return live[key]
        if is_pillar4_id(key):
            return live["pillar_4"]
        raise KeyError(key)

    def get(self, key: str, default: str | None = None) -> str | None:  # type: ignore[override]
        try:
            return self[key]
        except KeyError:
            return default

    def __contains__(self, key: object) -> bool:
        return str(key) in self._live() or is_pillar4_id(key)


PILLAR_LABELS: dict[str, str] = _PillarLabelMap()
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
MOAT_TOKENS: tuple[str, ...] = (
    "moat",
    "product",
    "customer",
    "concentration",
    "patent",
    "switching",
)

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
    payload = {
        "id": pillar_id,
        "label": PILLAR_LABELS.get(pillar_id) or pillar_id,
        "score": score,
        "passed": bool(score is not None and score >= PASS_SCORE),
        "evidence": evidence,
        "status": "measured" if score is not None else "unmeasured",
    }
    payload.update(extra)
    return payload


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


def build_pillar_catalyst(filing: dict[str, Any]) -> dict[str, Any]:
    events = [row for row in (filing.get("events") or []) if isinstance(row, dict)]
    if not events:
        return _pillar(
            "catalyst_significance",
            score=None,
            evidence={"reason": "no filing intel events", "events": [], "direct_hits": []},
        )
    scored_events = []
    direct_hits = []
    bullish_direct = 0
    bearish_direct = 0
    for event in events:
        blob = _event_blob(event)
        direct = any(token in blob for token in CATALYST_DIRECT_TOKENS)
        direction = str(event.get("direction") or "neutral").lower()
        severity = int(event.get("severity") or 1)
        row = {
            "event_date": event.get("event_date"),
            "change_type": event.get("change_type"),
            "summary": event.get("summary"),
            "direction": direction,
            "severity": severity,
            "hits_revenue_or_earnings": direct,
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
    evidence = {
        "event_count": len(events),
        "direct_hits": direct_hits,
        "events": scored_events[:8],
        "bullish_direct_count": bullish_direct,
        "bearish_direct_count": bearish_direct,
        "note": "Scores how directly Filing Intel events hit revenue or earnings.",
    }
    return _pillar("catalyst_significance", score=score, evidence=evidence)


def _first_finite(payload: dict[str, Any], *keys: str) -> float | None:
    for key in keys:
        number = _finite(payload.get(key))
        if number is not None:
            return number
    return None


def _filing_dilution_flag(filing: dict[str, Any]) -> bool:
    for event in filing.get("events") or []:
        if not isinstance(event, dict):
            continue
        change = str(event.get("change_type") or "")
        tags = [str(tag).lower() for tag in (event.get("tags") or [])]
        summary = str(event.get("summary") or "").lower()
        if change == "dilution_or_offering" or "dilution" in tags or "offering" in summary:
            return True
    return False


def resolve_pending_catalyst_tier(
    filing: dict[str, Any] | None = None,
    *,
    catalyst_text: str | None = None,
    explicit_tier: int | None = None,
) -> int | None:
    """Return the strongest pending catalyst tier from text, explicit tier, or events."""
    found: list[int] = []
    if isinstance(explicit_tier, int) and explicit_tier in (1, 2, 3, 4):
        found.append(explicit_tier)
    text = str(catalyst_text or "").strip()
    if text:
        classified = classify_catalyst_tier(text=text)
        tier = classified.get("tier")
        if isinstance(tier, int):
            found.append(tier)
    payload = filing if isinstance(filing, dict) else {}
    for event in payload.get("events") or []:
        if not isinstance(event, dict):
            continue
        enriched = enrich_filing_intel_event(event)
        tier = enriched.get("catalyst_tier")
        if isinstance(tier, int):
            found.append(tier)
        elif event.get("catalyst_tier") in (1, 2, 3, 4):
            found.append(int(event["catalyst_tier"]))
    if not found:
        return None
    if 1 in found:
        return 1
    if 2 in found:
        return 2
    return min(found)


def _profit_metric(fundamentals: dict[str, Any], *, prior: bool = False) -> float | None:
    if prior:
        return _first_finite(
            fundamentals,
            "ttm_operating_income_prior",
            "prior_ttm_operating_income",
            "ttm_net_income_prior",
            "prior_ttm_net_income",
            "ttm_eps_diluted_prior",
            "prior_ttm_eps_diluted",
            "operating_margin_pct_prior",
            "prior_operating_margin_pct",
        )
    return _first_finite(
        fundamentals,
        "ttm_operating_income",
        "ttm_net_income",
        "ttm_eps_diluted",
        "operating_margin_pct",
    )


def _losses_narrowing(fundamentals: dict[str, Any]) -> bool | None:
    current = _profit_metric(fundamentals, prior=False)
    prior = _profit_metric(fundamentals, prior=True)
    if current is None:
        return None
    if current >= 0:
        return True
    if prior is None:
        return None
    if prior >= 0:
        return False
    return abs(current) < abs(prior)


def _moat_hits(filing: dict[str, Any]) -> tuple[list[Any], int]:
    events = [row for row in (filing.get("events") or []) if isinstance(row, dict)]
    filings = [row for row in (filing.get("filings") or []) if isinstance(row, dict)]
    moat_hits: list[Any] = []
    for event in events:
        blob = _event_blob(event)
        if any(token in blob for token in MOAT_TOKENS):
            moat_hits.append(event.get("summary") or event.get("change_type"))
    for filing_row in filings:
        blob = " ".join(
            [
                str(filing_row.get("form") or ""),
                str(filing_row.get("items") or ""),
                str(filing_row.get("summary") or ""),
            ]
        ).lower()
        if any(token in blob for token in MOAT_TOKENS):
            moat_hits.append(filing_row.get("form") or "filing")
    return moat_hits, len(filings)


def build_pillar_quality(
    fundamentals: dict[str, Any],
    filing: dict[str, Any],
    *,
    pending_catalyst_tier: int | None = None,
    catalyst_text: str | None = None,
) -> dict[str, Any]:
    """Score Pillar 4 as a business about to inflect. Heavy dilution still fails."""
    revenue = _finite(fundamentals.get("revenue_yoy_pct"))
    prior_revenue = _first_finite(fundamentals, "revenue_yoy_pct_prior", "prior_revenue_yoy_pct")
    gross = _finite(fundamentals.get("gross_margin_pct"))
    prior_gross = _first_finite(fundamentals, "gross_margin_pct_prior", "prior_gross_margin_pct")
    operating = _finite(fundamentals.get("operating_margin_pct"))
    prior_operating = _first_finite(fundamentals, "operating_margin_pct_prior", "prior_operating_margin_pct")
    shares = _finite(fundamentals.get("shares_yoy_pct"))
    eps = _finite(fundamentals.get("ttm_eps_diluted"))
    pending_tier = pending_catalyst_tier
    if pending_tier is None:
        pending_tier = resolve_pending_catalyst_tier(filing, catalyst_text=catalyst_text)
    dilution_flag = _filing_dilution_flag(filing)
    heavy_dilution = bool(dilution_flag or (shares is not None and shares > HEAVY_DILUTION_YOY_PCT))
    shrinking = bool(revenue is not None and revenue < 0)
    tier1_exception = bool(shrinking and pending_tier == 1)
    shrinking_fails = bool(shrinking and pending_tier != 1)
    accelerating = bool(revenue is not None and prior_revenue is not None and revenue > prior_revenue)
    margins_up = bool(
        (gross is not None and prior_gross is not None and gross > prior_gross)
        or (operating is not None and prior_operating is not None and operating > prior_operating)
    )
    losses_narrowing = _losses_narrowing(fundamentals)
    catalyst_pending = pending_tier in (1, 2)
    moat_hits, filing_count = _moat_hits(filing)
    checks = {
        "accelerating_revenue_growth": accelerating,
        "margins_inflecting_up": margins_up,
        "losses_narrowing": bool(losses_narrowing),
        "tier_1_2_catalyst_pending": catalyst_pending,
        "heavy_dilution": heavy_dilution,
        "shrinking_revenue": shrinking,
        "tier1_shrinking_revenue_exception": tier1_exception,
        "moat_evidence": bool(moat_hits),
        "dilution_contained": bool(shares is not None and shares <= HEAVY_DILUTION_YOY_PCT and not dilution_flag),
    }
    measured_any = any(
        value is not None
        for value in (revenue, gross, operating, eps, _profit_metric(fundamentals, prior=False))
    )
    if not measured_any and pending_tier is None:
        return _pillar(
            PILLAR4_STABLE_ID,
            score=None,
            evidence={
                "reason": "fundamentals_missing",
                "source": fundamentals.get("source"),
                "filing_count": filing_count,
                "moat_hits": moat_hits[:6],
                "checks": checks,
                "note": TIER1_SHRINKING_REVENUE_NOTE,
            },
        )
    inflection_hits = sum(
        1
        for flag in (
            accelerating,
            margins_up,
            bool(losses_narrowing),
            catalyst_pending,
        )
        if flag
    )
    fail_reason = None
    if heavy_dilution:
        score = 1
        fail_reason = "heavy_dilution"
    elif shrinking_fails:
        score = 1
        fail_reason = "shrinking_revenue"
    elif inflection_hits >= 4:
        score = 5
    elif inflection_hits >= 3:
        score = 4
    elif inflection_hits >= 2:
        score = 3
    elif inflection_hits >= 1:
        score = 2
    else:
        score = 1
    note_parts = [
        f"Inflection checks {inflection_hits}/4",
        f"pending catalyst tier {pending_tier if pending_tier is not None else 'unmeasured'}",
    ]
    if heavy_dilution:
        note_parts.append("heavy dilution exclusion")
    if shrinking:
        note_parts.append(
            "shrinking revenue allowed by Tier 1 exception"
            if tier1_exception
            else TIER1_SHRINKING_REVENUE_NOTE
        )
    evidence = {
        "revenue_yoy_pct": _round(revenue),
        "revenue_yoy_pct_prior": _round(prior_revenue),
        "gross_margin_pct": _round(gross),
        "gross_margin_pct_prior": _round(prior_gross),
        "operating_margin_pct": _round(operating),
        "operating_margin_pct_prior": _round(prior_operating),
        "shares_yoy_pct": _round(shares),
        "ttm_eps_diluted": _round(eps),
        "ttm_operating_income": _round(_finite(fundamentals.get("ttm_operating_income"))),
        "ttm_net_income": _round(_finite(fundamentals.get("ttm_net_income"))),
        "pending_catalyst_tier": pending_tier,
        "heavy_dilution": heavy_dilution,
        "dilution_flag": dilution_flag,
        "shrinking_revenue": shrinking,
        "tier1_shrinking_revenue_exception": tier1_exception,
        "shrinking_revenue_note": TIER1_SHRINKING_REVENUE_NOTE,
        "fail_reason": fail_reason,
        "inflection_hits": inflection_hits,
        "moat_hits": moat_hits[:6],
        "filing_count": filing_count,
        "checks": checks,
        "source": fundamentals.get("source"),
        "note": "; ".join(note_parts),
        "pillar_4_label": pillar_4_label(),
    }
    return _pillar(PILLAR4_STABLE_ID, score=score, evidence=evidence)


def build_pillar_inflection(
    fundamentals: dict[str, Any],
    filing: dict[str, Any],
    *,
    pending_catalyst_tier: int | None = None,
    catalyst_text: str | None = None,
) -> dict[str, Any]:
    return build_pillar_quality(
        fundamentals,
        filing,
        pending_catalyst_tier=pending_catalyst_tier,
        catalyst_text=catalyst_text,
    )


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
    pending_catalyst_tier: int | None = None,
    catalyst_text: str | None = None,
) -> list[dict[str, Any]]:
    pending_tier = pending_catalyst_tier
    if pending_tier is None:
        pending_tier = resolve_pending_catalyst_tier(filing, catalyst_text=catalyst_text)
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
        build_pillar_quality(
            fundamentals,
            filing,
            pending_catalyst_tier=pending_tier,
            catalyst_text=catalyst_text,
        ),
    ]
    return pillars


def all_four_pillars_pass(pillars: list[dict[str, Any]]) -> bool:
    by_id = {canonical_pillar_id(row.get("id")): row for row in pillars if isinstance(row, dict)}
    for pillar_id in PILLAR_ORDER:
        row = by_id.get(pillar_id) or {}
        score = row.get("score")
        if not isinstance(score, int) or score < PASS_SCORE:
            return False
    return True


reset_capital_flow_providers()
