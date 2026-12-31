"""Clean replay of the locked conviction and swing paper books.

Signals use the locked thresholds. Fills do not. A signal is the completed
bar. The buy is the next traded open. A stop that the next open gaps through
fills at that open. Dollar volume is the prior 50 sessions, excluding the
signal day, and must be at least $10M. Each side pays slippage. Open names
are liquidated at the last close and counted in the closed-trade mean.

The locked rule file is not read for tuning and is not written. This module
does not place orders and does not call Schwab.

Point-in-time membership is applied when a ``MembershipBook`` is passed.
Without delisted price bars the result stays survivorship-biased. A static
sector map is today's GICS, not the sector on the signal date.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

from core.conviction_paper import (
    ADV_DAYS,
    ARCHETYPE_BREAKOUT,
    ARCHETYPE_ORDER,
    ARCHETYPE_PULLBACK,
    ARCHETYPE_RUNNING,
    ARCHETYPE_TURN,
    BREAKDOWN_MONTH,
    BREAKDOWN_OFF_CLOSE,
    BREAKOUT_OFF_HIGH,
    BREAKOUT_R21_MAX,
    BREAKOUT_R126,
    CUT_COOLDOWN_DAYS,
    MIN_BARS,
    NEVER_WORKED_DAYS,
    NEVER_WORKED_MFE,
    PARABOLIC_RUN,
    PULLBACK_OFF_MAX,
    PULLBACK_OFF_MIN,
    PULLBACK_R21_MIN,
    PULLBACK_R126,
    R21,
    R63,
    RS_LOOKBACK,
    RUNNING_OFF_HIGH,
    RUNNING_R21,
    RUNNING_R126,
    SMA_FAST,
    SMA_SLOW,
    TURN_OFF_CLOSE,
    TURN_R21,
    max_pain_pct_for,
    normalize_bars,
    paper_cut_price,
)
from core.paper_risk_envelope import RiskEnvelopeSettings, size_entry, wilder_atr
from core.swing_paper import (
    DEFAULT_BASE_MAX_DAYS,
    DEFAULT_BASE_MIN_DAYS,
    DEFAULT_MAX_BASE_RANGE,
    DEFAULT_MIN_PRICE,
    DEFAULT_NEAR_HIGH_PCT,
    DEFAULT_STOP_MAX_PCT,
    DEFAULT_STOP_MIN_PCT,
    DEFAULT_TOP_SECTORS,
    DEFAULT_VOLUME_MULTIPLE,
    PARTIAL_R,
    SMA_SLOPE_BARS,
    TIME_STOP_DAYS,
    TRAIL_SMA,
    VOLUME_AVG_DAYS,
    stop_for_base,
)
from core.swing_paper import (
    DEFAULT_MAX_NAMES as SWING_MAX_NAMES,
)
from research.conviction_entry import (
    ConvictionEntrySpec,
    EntryContext,
    FundamentalBook,
    v3_allows,
)
from research.paper_book_ablation import _base_panel, _rolling_max, _rolling_mean, _run_into_high, top_sector_ids
from sp1500_membership import MembershipBook

CLEAN_MIN_DOLLAR_VOLUME = 10_000_000.0
DEFAULT_SLIPPAGE_BPS = 15.0
CONVICTION_MAX_NAMES = 5


@dataclass(frozen=True)
class ConvictionExitSpec:
    """Exit and heat variant for the clean replay. Entries stay on the locked rules.

    ``partial_r`` is the open-profit multiple of the fill-to-initial-stop risk that
    sells one third at the next open. The trail then replaces the initial stop.
    ``time_stop_days`` cuts a trade that has not reached +1R, before the partial.
    """

    name: str
    partial_r: float = 2.0
    trail: str = "sma50"
    chandelier_atr: float = 3.0
    time_stop_days: int | None = None
    breakeven_after_partial: bool = False
    heat_cap: float = 0.06

    def describe(self) -> str:
        trail = self.trail if self.trail != "chandelier" else f"chandelier {self.chandelier_atr:.0f}xATR"
        bits = [
            f"sell one third at +{self.partial_r:g}R",
            f"trail the rest under {trail}",
            "initial stop until the partial fills",
        ]
        if self.breakeven_after_partial:
            bits.append("breakeven stop after the partial")
        if self.time_stop_days:
            bits.append(f"exit if no +1R after {self.time_stop_days} calendar days")
        bits.append(f"heat cap {self.heat_cap:.0%}")
        return "; ".join(bits) + "."


_CODE = {
    ARCHETYPE_BREAKOUT: 1,
    ARCHETYPE_PULLBACK: 2,
    ARCHETYPE_TURN: 3,
    ARCHETYPE_RUNNING: 4,
}
_NAME = {code: name for name, code in _CODE.items()}


@dataclass
class _Symbol:
    symbol: str
    cal_pos: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    dates: np.ndarray
    atr: np.ndarray
    adv_excl: np.ndarray
    vol_avg: np.ndarray
    sma21: np.ndarray
    sma20: np.ndarray
    sma50: np.ndarray
    above50: np.ndarray
    above200: np.ndarray
    rise50: np.ndarray
    rise200: np.ndarray
    off_high: np.ndarray
    off_close: np.ndarray
    r21: np.ndarray
    r63: np.ndarray
    r126: np.ndarray
    run: np.ndarray
    bars: np.ndarray
    code: np.ndarray
    base_low: np.ndarray
    base_high: np.ndarray
    base_range: np.ndarray
    sector_id: int


@dataclass
class _Position:
    symbol: str
    index: int
    book: str
    signal_day: int
    fill_own: int
    entry_fill: float
    signal_close: float
    stop: float
    shares: int
    remaining: int
    planned: float
    heat_per_share: float
    peak: float
    entry_date: date
    signal_date: date
    realized: float
    partial_shares: int
    target_1r: float
    target_2r: float
    pending_kind: str | None = None
    initial_stop: float = 0.0
    trail_armed: bool = False
    risk_per_share: float = 0.0
    addon_date: date | None = None
    addon_shares: int = 0
    addon_pending: bool = False
    addon_filled: bool = False


def _buy(price: float, bps: float) -> float:
    return float(price) * (1.0 + float(bps) / 10_000.0)


def _sell(price: float, bps: float) -> float:
    return float(price) * (1.0 - float(bps) / 10_000.0)


def _dates(index: pd.DatetimeIndex) -> np.ndarray:
    return index.to_numpy(dtype="datetime64[D]")


def _features(frame: pd.DataFrame) -> dict[str, np.ndarray] | None:
    bars = normalize_bars(frame)
    if bars is None:
        return None
    close = bars["close"].to_numpy(dtype=np.float64)
    high = bars["high"].to_numpy(dtype=np.float64)
    low = bars["low"].to_numpy(dtype=np.float64)
    volume = bars["volume"].to_numpy(dtype=np.float64)
    opened = bars["open"].to_numpy(dtype=np.float64)
    n = int(close.size)
    dollar = close * volume
    sma50 = _rolling_mean(close, SMA_FAST)
    sma20 = _rolling_mean(close, 20)
    sma200 = _rolling_mean(close, SMA_SLOW)
    sma21 = _rolling_mean(close, TRAIL_SMA)
    adv_excl = np.full(n, np.nan)
    vol_avg = np.full(n, np.nan)
    if n > ADV_DAYS:
        rolled_d = _rolling_mean(dollar, ADV_DAYS)
        rolled_v = _rolling_mean(volume, VOLUME_AVG_DAYS)
        adv_excl[ADV_DAYS:] = rolled_d[ADV_DAYS - 1 : n - 1]
        vol_avg[VOLUME_AVG_DAYS:] = rolled_v[VOLUME_AVG_DAYS - 1 : n - 1]
    high_252 = _rolling_max(high, MIN_BARS, MIN_BARS)
    close_252 = _rolling_max(close, MIN_BARS, MIN_BARS)
    with np.errstate(divide="ignore", invalid="ignore"):
        off_high = close / high_252 - 1.0
        off_close = close / close_252 - 1.0
    r21 = np.full(n, np.nan)
    r63 = np.full(n, np.nan)
    r126 = np.full(n, np.nan)
    if n > R21:
        r21[R21:] = close[R21:] / close[:-R21] - 1.0
    if n > R63:
        r63[R63:] = close[R63:] / close[:-R63] - 1.0
    if n > RS_LOOKBACK:
        r126[RS_LOOKBACK:] = close[RS_LOOKBACK:] / close[:-RS_LOOKBACK] - 1.0
    rise50 = np.full(n, np.nan)
    rise200 = np.full(n, np.nan)
    lag = int(SMA_SLOPE_BARS)
    if n > lag:
        rise50[lag:] = sma50[lag:] - sma50[:-lag]
        rise200[lag:] = sma200[lag:] - sma200[:-lag]
    atr = wilder_atr(high, low, close, 14)
    base_low, base_high, base_range, _base_days = _base_panel(high, low, DEFAULT_BASE_MIN_DAYS, DEFAULT_BASE_MAX_DAYS)
    above50 = (close > sma50) & np.isfinite(sma50)
    above200 = (close > sma200) & np.isfinite(sma200)
    return {
        "dates": _dates(pd.DatetimeIndex(bars.index)),
        "open": opened,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
        "atr": atr,
        "adv_excl": adv_excl,
        "vol_avg": vol_avg,
        "sma21": sma21,
        "sma20": sma20,
        "sma50": sma50,
        "above50": above50,
        "above200": above200,
        "rise50": (rise50 > 0.0) & np.isfinite(rise50),
        "rise200": (rise200 > 0.0) & np.isfinite(rise200),
        "off_high": off_high,
        "off_close": off_close,
        "r21": r21,
        "r63": r63,
        "r126": r126,
        "run": _run_into_high(close),
        "bars": np.arange(1, n + 1, dtype=np.int32),
        "base_low": base_low,
        "base_high": base_high,
        "base_range": base_range,
    }


def _conviction_codes(feat: Mapping[str, np.ndarray], min_dollar: float) -> np.ndarray:
    close = feat["close"]
    n = int(close.size)
    adv = np.where(np.isfinite(feat["adv_excl"]), feat["adv_excl"], 0.0)
    ok = (feat["bars"] >= MIN_BARS) & np.isfinite(close) & (close >= DEFAULT_MIN_PRICE) & (adv >= float(min_dollar))
    parabolic = (
        np.isfinite(feat["off_close"])
        & np.isfinite(feat["r21"])
        & np.isfinite(feat["run"])
        & (feat["off_close"] <= -BREAKDOWN_OFF_CLOSE)
        & (feat["r21"] <= BREAKDOWN_MONTH)
        & (~feat["above50"])
        & (feat["run"] >= PARABOLIC_RUN)
    )
    ok = ok & ~parabolic
    finite_hr = np.isfinite(feat["off_high"]) & np.isfinite(feat["r21"]) & np.isfinite(feat["r126"])
    breakout = (
        finite_hr
        & (feat["off_high"] >= -BREAKOUT_OFF_HIGH)
        & feat["above50"]
        & feat["above200"]
        & (feat["r126"] >= BREAKOUT_R126)
        & (feat["r21"] >= 0.0)
        & (feat["r21"] < BREAKOUT_R21_MAX)
    )
    running = (
        finite_hr
        & (feat["off_high"] >= -RUNNING_OFF_HIGH)
        & feat["above50"]
        & feat["above200"]
        & (feat["r21"] >= RUNNING_R21)
        & (feat["r126"] >= RUNNING_R126)
    )
    pullback = (
        np.isfinite(feat["off_close"])
        & np.isfinite(feat["r21"])
        & np.isfinite(feat["r126"])
        & (feat["off_close"] >= -PULLBACK_OFF_MAX)
        & (feat["off_close"] <= -PULLBACK_OFF_MIN)
        & (~feat["above50"])
        & feat["above200"]
        & (feat["r21"] >= PULLBACK_R21_MIN)
        & (feat["r21"] < 0.0)
        & (feat["r126"] >= PULLBACK_R126)
    )
    turn = (
        np.isfinite(feat["off_close"])
        & np.isfinite(feat["r21"])
        & np.isfinite(feat["r63"])
        & (feat["off_close"] <= -TURN_OFF_CLOSE)
        & (feat["r21"] >= TURN_R21)
        & (feat["r63"] < 0.0)
        & feat["above50"]
        & feat["above200"]
    )
    code = np.zeros(n, dtype=np.int8)
    code[ok & breakout] = _CODE[ARCHETYPE_BREAKOUT]
    code[ok & (code == 0) & running] = _CODE[ARCHETYPE_RUNNING]
    code[ok & (code == 0) & pullback] = _CODE[ARCHETYPE_PULLBACK]
    code[ok & (code == 0) & turn] = _CODE[ARCHETYPE_TURN]
    return code


def _prepare(
    frames: Mapping[str, pd.DataFrame],
    calendar: np.ndarray,
    symbols: Sequence[str],
    etf_index: Mapping[str, int],
    sector_of: Mapping[str, str],
    min_dollar: float,
) -> list[_Symbol]:
    loc = {np.datetime64(day, "D"): i for i, day in enumerate(calendar)}
    prepared: list[_Symbol] = []
    for symbol in symbols:
        feat = _features(frames[symbol]) if symbol in frames else None
        if feat is None:
            continue
        pos = np.array([loc.get(np.datetime64(day, "D"), -1) for day in feat["dates"]], dtype=np.int32)
        keep = pos >= 0
        if not np.any(keep):
            continue
        etf = str(sector_of.get(symbol) or "")
        prepared.append(
            _Symbol(
                symbol=symbol,
                cal_pos=pos[keep],
                open=feat["open"][keep],
                high=feat["high"][keep],
                low=feat["low"][keep],
                close=feat["close"][keep],
                volume=feat["volume"][keep],
                dates=feat["dates"][keep],
                atr=feat["atr"][keep],
                adv_excl=feat["adv_excl"][keep],
                vol_avg=feat["vol_avg"][keep],
                sma21=feat["sma21"][keep],
                sma20=feat["sma20"][keep],
                sma50=feat["sma50"][keep],
                above50=feat["above50"][keep],
                above200=feat["above200"][keep],
                rise50=feat["rise50"][keep],
                rise200=feat["rise200"][keep],
                off_high=feat["off_high"][keep],
                off_close=feat["off_close"][keep],
                r21=feat["r21"][keep],
                r63=feat["r63"][keep],
                r126=feat["r126"][keep],
                run=feat["run"][keep],
                bars=feat["bars"][keep],
                code=_conviction_codes(feat, min_dollar)[keep],
                base_low=feat["base_low"][keep],
                base_high=feat["base_high"][keep],
                base_range=feat["base_range"][keep],
                sector_id=int(etf_index.get(etf, -1)),
            )
        )
    return prepared


def _etf_returns(
    frame: pd.DataFrame | None,
    calendar: np.ndarray,
    *,
    legacy_ffill: bool = False,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    n = int(calendar.size)
    r63 = np.full(n, np.nan)
    r126 = np.full(n, np.nan)
    feat = _features(frame) if frame is not None else None
    if feat is None:
        empty = np.full(n, np.nan)
        return r63, r126, empty, empty.copy()
    loc = {np.datetime64(day, "D"): i for i, day in enumerate(calendar)}
    for own, day in enumerate(feat["dates"]):
        slot = loc.get(np.datetime64(day, "D"))
        if slot is None:
            continue
        r63[slot] = feat["r63"][own]
        r126[slot] = feat["r126"][own]
    filled63, age63 = _carry(r63, legacy=legacy_ffill)
    filled126, age126 = _carry(r126, legacy=legacy_ffill)
    return filled63, filled126, age63, age126


def _align_columns(
    frame: pd.DataFrame | None,
    calendar: np.ndarray,
    keys: Sequence[str],
    *,
    legacy_ffill: bool = False,
) -> dict[str, np.ndarray]:
    """Map feature columns onto the SPY calendar.

    Empty sessions carry the last finite value for at most three trading
    sessions unless ``legacy_ffill`` restores the old unlimited fill.
    """
    n = int(calendar.size)
    out = {key: np.full(n, np.nan) for key in keys}
    feat = _features(frame) if frame is not None else None
    if feat is None:
        return out
    loc = {np.datetime64(day, "D"): i for i, day in enumerate(calendar)}
    for own, day in enumerate(feat["dates"]):
        slot = loc.get(np.datetime64(day, "D"))
        if slot is None:
            continue
        for key in keys:
            out[key][slot] = feat[key][own]
    return {key: _carry(values, legacy=legacy_ffill)[0] for key, values in out.items()}


def _carry(values: np.ndarray, *, legacy: bool) -> tuple[np.ndarray, np.ndarray]:
    from research.feature_carry import carry_feature

    return carry_feature(values, legacy=legacy)


def _ffill(values: np.ndarray, *, legacy: bool = False) -> np.ndarray:
    """Value-only carry. Default stops after three empty sessions."""
    return _carry(values, legacy=legacy)[0]


def _regime_flags(
    frames: Mapping[str, pd.DataFrame],
    calendar: np.ndarray,
    settings: RiskEnvelopeSettings,
) -> np.ndarray:
    """True when the kill switch blocks that completed session."""
    blocked = np.ones(calendar.size, dtype=bool)
    spy = _panel_close(frames.get("SPY"), calendar)
    qqq = _panel_close(frames.get("QQQ"), calendar)
    vix = _panel_close(frames.get("VIX"), calendar)
    window = int(settings.sma_window)
    vix_window = int(settings.vix_avg_window)
    for day in range(calendar.size):
        if day + 1 < window or day + 1 < vix_window:
            continue
        spy_win = spy[day - window + 1 : day + 1]
        qqq_win = qqq[day - window + 1 : day + 1]
        vix_win = vix[day - vix_window + 1 : day + 1]
        if not (
            np.all(np.isfinite(spy_win) & (spy_win > 0.0))
            and np.all(np.isfinite(qqq_win) & (qqq_win > 0.0))
            and np.all(np.isfinite(vix_win) & (vix_win > 0.0))
        ):
            continue
        spy_below = float(spy_win[-1]) < float(np.mean(spy_win))
        qqq_below = float(qqq_win[-1]) < float(np.mean(qqq_win))
        vix_close = float(vix_win[-1])
        vix_avg = float(np.mean(vix_win))
        vix_spike = (
            vix_close > float(settings.vix_spike_level) or vix_close > float(settings.vix_spike_multiple) * vix_avg
        )
        blocked[day] = bool(spy_below or qqq_below or vix_spike)
    return blocked


def _panel_close(frame: pd.DataFrame | None, calendar: np.ndarray) -> np.ndarray:
    out = np.full(calendar.size, np.nan)
    feat = _features(frame) if frame is not None else None
    if feat is None:
        return out
    loc = {np.datetime64(day, "D"): i for i, day in enumerate(calendar)}
    for own, day in enumerate(feat["dates"]):
        slot = loc.get(np.datetime64(day, "D"))
        if slot is not None:
            out[slot] = feat["close"][own]
    return out


def _day_date(day: np.datetime64) -> date:
    return pd.Timestamp(day).date()


def _trade(
    pos: _Position,
    *,
    exit_date: date,
    exit_fill: float,
    kind: str,
) -> dict[str, Any]:
    rest = int(pos.remaining) * (float(exit_fill) - float(pos.entry_fill))
    pnl = float(pos.realized) + rest
    r_value = pnl / float(pos.planned) if float(pos.planned) > 0.0 else float("nan")
    return {
        "book": pos.book,
        "symbol": pos.symbol,
        "signal_date": pos.signal_date.isoformat(),
        "entry_date": pos.entry_date.isoformat(),
        "exit_date": exit_date.isoformat(),
        "signal_close": pos.signal_close,
        "entry_fill": pos.entry_fill,
        "exit_fill": exit_fill,
        "shares": pos.shares,
        "pnl": pnl,
        "r": r_value,
        "kind": kind,
        "hold_days": (exit_date - pos.entry_date).days,
        "had_partial": abs(float(pos.realized)) > 1e-9,
        "addon_filled": bool(pos.addon_filled),
    }


def _close_position(
    pos: _Position,
    *,
    exit_date: date,
    raw_price: float,
    kind: str,
    bps: float,
    trades: list[dict[str, Any]],
    equity: float,
) -> float:
    fill = _sell(raw_price, bps)
    trades.append(_trade(pos, exit_date=exit_date, exit_fill=fill, kind=kind))
    rest = int(pos.remaining) * (fill - float(pos.entry_fill))
    return equity + rest


def run_clean_replay(
    frames: Mapping[str, pd.DataFrame],
    *,
    slippage_bps: float = DEFAULT_SLIPPAGE_BPS,
    settings: RiskEnvelopeSettings | None = None,
    membership: MembershipBook | None = None,
    sector_of: Mapping[str, str] | None = None,
    historical_sectors: Mapping[str, Sequence[tuple[date, date, str]]] | None = None,
    price_basis: str = "unspecified",
    min_dollar_volume: float = CLEAN_MIN_DOLLAR_VOLUME,
    etfs: Sequence[str] | None = None,
    universe_scope: str = "sp500_only",
    conviction_exit: ConvictionExitSpec | None = None,
    conviction_entry: ConvictionEntrySpec | None = None,
    fundamentals: FundamentalBook | None = None,
    entry_start: date | None = None,
    simulate_end: date | None = None,
    run_books: tuple[str, ...] = ("conviction", "swing"),
    close_on_last_bar: bool = False,
    entry_signals: Mapping[str, Mapping[date, Any]] | None = None,
    legacy_ffill: bool = False,
) -> dict[str, Any]:
    """Replay the paper books. ``settings`` defaults to the envelope on.

    ``close_on_last_bar`` closes a held name at its final close once its bars
    stop before the calendar does (a delisting in a survivorship-free price set).
    Off by default, so a survivor-only cache replays exactly as before.

    ``entry_signals`` replaces the locked conviction trigger with precomputed
    research signals: symbol -> {signal date: initial stop}, or a dict
    ``{"stop", "fraction", "addon_date"}``: buy ``fraction`` of the sized
    shares, and add the rest at the open after ``addon_date`` if the position is
    still open and has not scaled out (one stop, R on the combined position). An
    optional ``"priority"`` replaces dollar volume when same-day signals compete
    for the daily name cap (higher first). Membership, cooldown, the daily name
    cap, sizing, heat, and the exit stay the same.

    ``conviction_exit`` None keeps the locked max-pain and never-worked exits.
    A spec is a research exit only. ``conviction_entry`` adds the research
    sector, fundamental, and extension filters and does not change the chart
    trigger. ``simulate_end`` liquidates at that date so a development run
    does not use later prices. ``entry_start`` blocks new entries before that date.
    """
    if entry_signals is not None and conviction_entry is not None:
        raise ValueError("entry_signals and conviction_entry are separate research entries")
    if entry_signals is not None and conviction_exit is None:
        conviction_exit = ConvictionExitSpec("v2")
    if conviction_entry is not None and fundamentals is None:
        raise ValueError("Conviction v3 entry requires a fundamental book")
    if conviction_entry is not None and conviction_exit is None:
        conviction_exit = ConvictionExitSpec("v2")
    cfg = settings or RiskEnvelopeSettings(enabled=True)
    if not cfg.enabled:
        cfg = replace(cfg, enabled=True)
    if conviction_exit is not None:
        cfg = replace(cfg, heat_cap=float(conviction_exit.heat_cap))
    sector_map = {str(k).upper(): str(v).upper() for k, v in (sector_of or {}).items()}
    etf_names = [str(sym).upper() for sym in (etfs or [])]
    calendar_frame = frames.get("SPY")
    spy_feat = _features(calendar_frame) if calendar_frame is not None else None
    if spy_feat is None or int(spy_feat["close"].size) < 2:
        raise ValueError("SPY bars are required to build the session calendar")
    calendar = spy_feat["dates"]
    etf_index = {sym: i for i, sym in enumerate(etf_names)}
    skip = set(etf_names) | {"SPY", "QQQ", "VIX"}
    symbols = [sym for sym in frames if sym not in skip]
    prepared = _prepare(frames, calendar, symbols, etf_index, sector_map, min_dollar_volume)
    etf_r63 = []
    etf_r126 = []
    etf_age63 = []
    etf_age126 = []
    expired_cells = 0
    for etf in etf_names:
        raw63 = np.full(calendar.size, np.nan)
        raw126 = np.full(calendar.size, np.nan)
        feat = _features(frames.get(etf))
        if feat is not None:
            loc = {np.datetime64(day, "D"): i for i, day in enumerate(calendar)}
            for own, day in enumerate(feat["dates"]):
                slot = loc.get(np.datetime64(day, "D"))
                if slot is None:
                    continue
                raw63[slot] = feat["r63"][own]
                raw126[slot] = feat["r126"][own]
        a, b, age_a, age_b = _etf_returns(frames.get(etf), calendar, legacy_ffill=legacy_ffill)
        unlimited63 = _ffill(raw63, legacy=True)
        unlimited126 = _ffill(raw126, legacy=True)
        expired_cells += int(np.sum(np.isfinite(unlimited63) & ~np.isfinite(a)))
        expired_cells += int(np.sum(np.isfinite(unlimited126) & ~np.isfinite(b)))
        etf_r63.append(a)
        etf_r126.append(b)
        etf_age63.append(age_a)
        etf_age126.append(age_b)
    r63 = np.vstack(etf_r63) if etf_r63 else np.zeros((0, calendar.size))
    r126 = np.vstack(etf_r126) if etf_r126 else np.zeros((0, calendar.size))
    age63 = np.vstack(etf_age63) if etf_age63 else np.zeros((0, calendar.size))
    age126 = np.vstack(etf_age126) if etf_age126 else np.zeros((0, calendar.size))
    entry_context: EntryContext | None = None
    if conviction_entry is not None and fundamentals is not None:
        above_rows: list[np.ndarray] = []
        for etf in etf_names:
            aligned = _align_columns(frames.get(etf), calendar, ("close", "sma50"), legacy_ffill=legacy_ffill)
            close = aligned["close"]
            slow = aligned["sma50"]
            above_rows.append(np.isfinite(close) & np.isfinite(slow) & (close > slow))
        sector_above = np.vstack(above_rows) if above_rows else np.zeros((0, calendar.size), dtype=bool)
        spy63_raw = np.asarray(spy_feat["r63"], dtype=np.float64)
        spy126_raw = np.asarray(spy_feat["r126"], dtype=np.float64)
        spy63, _spy63_age = _carry(spy63_raw, legacy=legacy_ffill)
        spy126, _spy126_age = _carry(spy126_raw, legacy=legacy_ffill)
        entry_context = EntryContext(
            spec=conviction_entry,
            fundamentals=fundamentals,
            sector_r63=r63,
            sector_r126=r126,
            sector_above=sector_above,
            spy_r63=spy63,
            spy_r126=spy126,
        )
    blocked = _regime_flags(frames, calendar, cfg)
    weekday = pd.DatetimeIndex(calendar).weekday.to_numpy()
    books = tuple(run_books)
    positions: dict[str, dict[int, _Position]] = {book: {} for book in books}
    pending: dict[str, dict[int, dict[str, Any]]] = {book: {} for book in books}
    cooldown: dict[int, date] = {}
    trades: dict[str, list[dict[str, Any]]] = {book: [] for book in books}
    equity = {book: float(cfg.account_equity) for book in books}
    equity_curve: dict[str, list[float]] = {book: [] for book in books}
    pointers = np.zeros(len(prepared), dtype=np.int32)
    bps = float(slippage_bps)
    last_day = int(calendar.size) - 1

    def _heat(book: str) -> float:
        total = 0.0
        for pos in positions[book].values():
            total += float(pos.heat_per_share) * int(pos.remaining)
        for item in pending[book].values():
            total += float(item["heat"])
        return total

    def _allows(symbol: str, when: date) -> bool:
        if membership is None:
            return True
        return membership.allows(symbol, when)

    def _sector_id(symbol: str, static_id: int, when: date) -> int:
        if historical_sectors is None:
            return static_id
        spans = historical_sectors.get(symbol) or ()
        for start, end, etf in spans:
            if start <= when <= end and etf in etf_index:
                return int(etf_index[etf])
        return -1

    for day in range(int(calendar.size)):
        today = _day_date(calendar[day])
        if simulate_end is not None and today > simulate_end:
            break
        last_day = day
        active: list[tuple[int, int]] = []
        for index in range(len(prepared)):
            own = int(pointers[index])
            series = prepared[index]
            if own >= int(series.cal_pos.size):
                continue
            if int(series.cal_pos[own]) == day:
                active.append((index, own))
                pointers[index] = own + 1
        active_own = {index: own for index, own in active}

        for book in books:
            if close_on_last_bar:
                for index, pos in list(positions[book].items()):
                    series = prepared[index]
                    if int(series.cal_pos[-1]) >= day:
                        continue
                    raw = float(series.close[-1])
                    if not math.isfinite(raw) or raw <= 0.0:
                        continue
                    equity[book] = _close_position(
                        pos,
                        exit_date=_day_date(series.dates[-1]),
                        raw_price=raw,
                        kind="delisted_last_close",
                        bps=bps,
                        trades=trades[book],
                        equity=equity[book],
                    )
                    positions[book].pop(index, None)
            done: list[int] = []
            for index, pos in list(positions[book].items()):
                bar_i = active_own.get(index)
                if bar_i is None or bar_i < pos.fill_own:
                    continue
                series = prepared[index]
                open_px = float(series.open[bar_i])
                close_px = float(series.close[bar_i])
                if not math.isfinite(open_px) or open_px <= 0.0 or not math.isfinite(close_px) or close_px <= 0.0:
                    continue
                skip_gap = (
                    conviction_exit is not None
                    and pos.book == "conviction"
                    and pos.trail_armed
                    and conviction_exit.trail in {"sma50", "sma20"}
                    and not conviction_exit.breakeven_after_partial
                )
                if not skip_gap and open_px <= float(pos.stop):
                    equity[book] = _close_position(
                        pos,
                        exit_date=today,
                        raw_price=open_px,
                        kind="gap_stop",
                        bps=bps,
                        trades=trades[book],
                        equity=equity[book],
                    )
                    if book == "conviction":
                        cooldown[index] = today + timedelta(days=int(CUT_COOLDOWN_DAYS))
                    done.append(index)
                    continue
                if pos.addon_pending:
                    pos.addon_pending = False
                    if pos.pending_kind is None and open_px > float(pos.stop):
                        _fill_addon(pos, open_px, bps)
                if pos.pending_kind == "partial":
                    part = min(int(pos.partial_shares), int(pos.remaining))
                    fill = _sell(open_px, bps)
                    if part > 0:
                        cash = part * (fill - float(pos.entry_fill))
                        pos.realized += cash
                        equity[book] += cash
                        pos.remaining -= part
                    pos.pending_kind = None
                    if pos.remaining <= 0:
                        trades[book].append(_trade(pos, exit_date=today, exit_fill=fill, kind="scaled_out"))
                        if book == "conviction":
                            cooldown[index] = today + timedelta(days=int(CUT_COOLDOWN_DAYS))
                        done.append(index)
                        continue
                    pos.trail_armed = True
                    if conviction_exit is not None and conviction_exit.breakeven_after_partial:
                        pos.stop = float(pos.entry_fill)
                    pos.peak = max(float(pos.peak), close_px)
                    continue
                if pos.pending_kind:
                    equity[book] = _close_position(
                        pos,
                        exit_date=today,
                        raw_price=open_px,
                        kind=str(pos.pending_kind),
                        bps=bps,
                        trades=trades[book],
                        equity=equity[book],
                    )
                    if book == "conviction":
                        cooldown[index] = today + timedelta(days=int(CUT_COOLDOWN_DAYS))
                    done.append(index)
                    continue
                if bar_i == pos.fill_own:
                    pos.peak = max(float(pos.peak), close_px)
                    if pos.addon_date == today and pos.addon_shares > 0 and bar_i + 1 < int(series.cal_pos.size):
                        pos.addon_pending = True
                    continue
                pos.peak = max(float(pos.peak), close_px)
                if pos.book == "conviction" and conviction_exit is not None:
                    exit_kind = _conviction_v2_kind(pos, series, bar_i, today, conviction_exit)
                else:
                    exit_kind = _exit_kind(pos, series, bar_i, today)
                if (
                    exit_kind is None
                    and pos.addon_date == today
                    and not pos.addon_filled
                    and not pos.trail_armed
                    and abs(float(pos.realized)) <= 1e-9
                    and pos.addon_shares > 0
                    and bar_i + 1 < int(series.cal_pos.size)
                ):
                    pos.addon_pending = True
                if exit_kind is None or bar_i + 1 >= int(series.cal_pos.size):
                    continue
                if simulate_end is not None and _day_date(series.dates[bar_i + 1]) > simulate_end:
                    continue
                pos.pending_kind = exit_kind
            for index in done:
                positions[book].pop(index, None)

            filled: list[int] = []
            for index, item in list(pending[book].items()):
                bar_i = active_own.get(index)
                if bar_i is None or bar_i != int(item["fill_own"]):
                    continue
                series = prepared[index]
                open_px = float(series.open[bar_i])
                stop = float(item["stop"])
                filled.append(index)
                if not math.isfinite(open_px) or open_px <= stop or open_px <= 0.0:
                    continue
                entry_fill = _buy(open_px, bps)
                if entry_fill <= stop:
                    continue
                shares = int(item["shares"])
                planned = (entry_fill - stop) * shares
                if planned <= 0.0:
                    continue
                part = shares // 3
                risk_ps = entry_fill - stop
                t1 = entry_fill + risk_ps
                t2 = float(item["target_2r"])
                if book == "conviction" and conviction_exit is not None:
                    part = _scale_out_shares(shares)
                    t1 = entry_fill + risk_ps
                    t2 = entry_fill + float(conviction_exit.partial_r) * risk_ps
                positions[book][index] = _Position(
                    symbol=series.symbol,
                    index=index,
                    book=book,
                    signal_day=int(item["signal_day"]),
                    fill_own=bar_i,
                    entry_fill=entry_fill,
                    signal_close=float(item["signal_close"]),
                    stop=stop,
                    shares=shares,
                    remaining=shares,
                    planned=planned,
                    heat_per_share=float(item["heat"]) / shares,
                    peak=float(series.close[bar_i]),
                    entry_date=today,
                    signal_date=item["signal_date"],
                    realized=0.0,
                    partial_shares=part,
                    target_1r=t1 if book == "conviction" and conviction_exit is not None else float(item["target_1r"]),
                    target_2r=t2,
                    initial_stop=stop,
                    risk_per_share=risk_ps,
                    addon_date=item.get("addon_date"),
                    addon_shares=int(item.get("addon_shares") or 0),
                )
                if (
                    item.get("addon_date") == today
                    and int(item.get("addon_shares") or 0) > 0
                    and bar_i + 1 < int(series.cal_pos.size)
                    and float(series.close[bar_i]) > stop
                ):
                    positions[book][index].addon_pending = True
            for index in filled:
                pending[book].pop(index, None)

        if "conviction" in books:
            _schedule(
                "conviction",
                day,
                today,
                active,
                prepared,
                blocked[day],
                positions,
                pending,
                cooldown,
                equity,
                cfg,
                _heat,
                _allows,
                weekday,
                entry_start=entry_start,
                simulate_end=simulate_end,
                entry_context=entry_context,
                entry_signals=entry_signals,
            )
        if "swing" not in books:
            for book_name in books:
                equity_curve[book_name].append(equity[book_name])
            continue
        _schedule_swing(
            day,
            today,
            active,
            prepared,
            blocked[day],
            positions,
            pending,
            equity,
            cfg,
            _heat,
            _allows,
            _sector_id,
            weekday,
            r63[:, day] if r63.size else np.array([]),
            r126[:, day] if r126.size else np.array([]),
            etf_names,
            min_dollar_volume,
        )
        for book in books:
            equity_curve[book].append(equity[book])

    for book in books:
        _liquidate(
            book,
            prepared,
            positions[book],
            pending[book],
            trades[book],
            equity,
            bps,
            as_of_day=last_day,
        )
        equity_curve[book].append(equity[book])

    exit_name = None if conviction_exit is None else conviction_exit.name
    meta = _meta(
        prepared,
        calendar,
        membership,
        historical_sectors,
        price_basis,
        min_dollar_volume,
        bps,
        cfg,
        bool(sector_map) or historical_sectors is not None,
        universe_scope,
        exit_name,
        entry_context,
    )
    from research.feature_carry import carry_summary

    meta["etf_feature_fill"] = {
        "legacy_ffill": bool(legacy_ffill),
        "max_carry_sessions": None if legacy_ffill else 3,
        "expired_feature_cells": int(expired_cells),
        "r63": carry_summary(r63, age63, legacy=legacy_ffill) if etf_names else {},
        "r126": carry_summary(r126, age126, legacy=legacy_ffill) if etf_names else {},
        "note": (
            "ETF and SPY feature gaps carry at most 3 trading sessions. "
            "Older gaps stay missing and the existing finite-value checks skip them."
            if not legacy_ffill
            else "legacy_ffill=True. Feature gaps carry without a limit, matching the previous studies."
        ),
    }
    return {
        "conviction": {"trades": trades.get("conviction", []), "equity": equity_curve.get("conviction", [])},
        "swing": {"trades": trades.get("swing", []), "equity": equity_curve.get("swing", [])},
        "meta": meta,
    }


def _fill_addon(pos: _Position, opened: float, bps: float) -> None:
    """Second tranche at this open. Same stop; R is on the combined position."""
    fill = _buy(opened, bps)
    add = int(pos.addon_shares)
    if add <= 0 or fill <= float(pos.stop):
        return
    heat_total = float(pos.heat_per_share) * int(pos.remaining)
    old_risk = float(pos.entry_fill) - float(pos.initial_stop)
    k2 = (float(pos.target_2r) - float(pos.entry_fill)) / old_risk if old_risk > 0 else 2.0
    k1 = (float(pos.target_1r) - float(pos.entry_fill)) / old_risk if old_risk > 0 else 1.0
    total = int(pos.shares) + add
    pos.entry_fill = (float(pos.entry_fill) * int(pos.shares) + fill * add) / total
    pos.planned = float(pos.planned) + (fill - float(pos.stop)) * add
    pos.shares = total
    pos.remaining = int(pos.remaining) + add
    pos.heat_per_share = heat_total / total
    pos.risk_per_share = float(pos.entry_fill) - float(pos.initial_stop)
    pos.partial_shares = _scale_out_shares(total)
    pos.target_1r = float(pos.entry_fill) + k1 * float(pos.risk_per_share)
    pos.target_2r = float(pos.entry_fill) + k2 * float(pos.risk_per_share)
    pos.addon_filled = True


def _scale_out_shares(shares: int) -> int:
    """One third of the position. A 1-share lot sells the share. Two shares sell one."""
    if shares <= 1:
        return max(shares, 0)
    third = shares // 3
    return third if third >= 1 else 1


def _conviction_v2_kind(
    pos: _Position,
    series: _Symbol,
    own: int,
    today: date,
    spec: ConvictionExitSpec,
) -> str | None:
    """Research exit. The initial stop applies until the one-third sale fills.

    Open profit uses the fill price and the initial stop, not a moved stop.
    The partial and the trail fill at the next open. The same close does not
    both scale out and trail.
    """
    close = float(series.close[own])
    if pos.trail_armed:
        if spec.trail == "chandelier":
            atr = float(series.atr[own])
            if math.isfinite(atr) and atr > 0.0:
                level = float(pos.peak) - float(spec.chandelier_atr) * atr
                if spec.breakeven_after_partial:
                    level = max(level, float(pos.entry_fill))
                pos.stop = level
                if close < level:
                    return "chandelier"
            return None
        if spec.breakeven_after_partial and close <= float(pos.entry_fill):
            return "breakeven"
        sma = series.sma20 if spec.trail == "sma20" else series.sma50
        average = float(sma[own])
        if math.isfinite(average) and close < average:
            return "trailed_out"
        return None
    if close < float(pos.initial_stop):
        return "max_pain"
    risk = float(pos.risk_per_share)
    if risk > 0.0 and close >= float(pos.entry_fill) + float(spec.partial_r) * risk and pos.partial_shares > 0:
        return "partial"
    if spec.time_stop_days and (today - pos.entry_date).days >= int(spec.time_stop_days):
        if risk > 0.0 and float(pos.peak) < float(pos.entry_fill) + risk:
            return "time_stop"
    return None


def _exit_kind(pos: _Position, series: _Symbol, own: int, today: date) -> str | None:
    close = float(series.close[own])
    if pos.book == "conviction":
        if close < float(pos.stop):
            return "max_pain"
        held = (today - pos.entry_date).days
        mfe = float(pos.peak) / float(pos.entry_fill) - 1.0
        ret = close / float(pos.entry_fill) - 1.0
        if held >= NEVER_WORKED_DAYS and mfe < NEVER_WORKED_MFE and ret < 0.0:
            return "never_worked"
        return None
    if close <= float(pos.stop):
        return "stopped"
    if pos.remaining == pos.shares and pos.partial_shares > 0 and close >= float(pos.target_2r):
        return "partial"
    sma = float(series.sma21[own])
    if pos.remaining < pos.shares and math.isfinite(sma) and close < sma:
        return "trailed_out"
    held = (today - pos.entry_date).days
    if pos.remaining == pos.shares and held >= TIME_STOP_DAYS and float(pos.peak) < float(pos.target_1r):
        return "time_stop"
    return None


def _schedule(
    book: str,
    day: int,
    today: date,
    active: list[tuple[int, int]],
    prepared: list[_Symbol],
    kill: bool,
    positions: dict[str, dict[int, _Position]],
    pending: dict[str, dict[int, dict[str, Any]]],
    cooldown: dict[int, date],
    equity: dict[str, float],
    cfg: RiskEnvelopeSettings,
    heat_fn: Any,
    allows: Any,
    weekday: np.ndarray,
    entry_start: date | None = None,
    simulate_end: date | None = None,
    entry_context: EntryContext | None = None,
    entry_signals: Mapping[str, Mapping[date, Any]] | None = None,
) -> None:
    if book != "conviction" or int(weekday[day]) > 4:
        return
    if entry_start is not None and today < entry_start:
        return
    if simulate_end is not None and today > simulate_end:
        return
    groups: dict[str, list[tuple[float, int, int]]] = {name: [] for name in ARCHETYPE_ORDER}
    custom_stops: dict[int, Any] = {}
    for index, own in active:
        series = prepared[index]
        if own + 1 >= int(series.cal_pos.size):
            continue
        if simulate_end is not None and _day_date(series.dates[own + 1]) > simulate_end:
            continue
        if index in positions[book] or index in pending[book]:
            continue
        if not allows(series.symbol, today):
            continue
        until = cooldown.get(index)
        if until is not None and today <= until:
            continue
        if entry_signals is not None:
            stop = (entry_signals.get(series.symbol) or {}).get(today)
            if stop is None:
                continue
            custom_stops[index] = stop
            priority = stop.get("priority") if isinstance(stop, Mapping) else None
            score = float(priority) if priority is not None else float(series.adv_excl[own])
            groups[ARCHETYPE_ORDER[0]].append((score if math.isfinite(score) else 0.0, index, own))
            continue
        code = int(series.code[own])
        name = _NAME.get(code)
        if name is None or name == ARCHETYPE_RUNNING:
            continue
        if entry_context is not None and not v3_allows(
            symbol=series.symbol,
            sector_id=int(series.sector_id),
            close=float(series.close[own]),
            sma50=float(series.sma50[own]),
            day_index=day,
            as_of=today,
            ctx=entry_context,
        ):
            continue
        adv = float(series.adv_excl[own])
        groups[name].append((adv if math.isfinite(adv) else 0.0, index, own))
    for rows in groups.values():
        rows.sort(key=lambda item: (-item[0], prepared[item[1]].symbol))
    selected: list[tuple[int, int, str]] = []
    while len(selected) < CONVICTION_MAX_NAMES:
        added = False
        for name in ARCHETYPE_ORDER:
            rows = groups[name]
            if rows and len(selected) < CONVICTION_MAX_NAMES:
                _adv, index, own = rows.pop(0)
                selected.append((index, own, name))
                added = True
        if not added:
            break
    _size_selected(
        book,
        selected,
        prepared,
        day,
        today,
        kill,
        positions,
        pending,
        equity,
        cfg,
        heat_fn,
        swing=False,
        custom_stops=custom_stops if entry_signals is not None else None,
    )


def _schedule_swing(
    day: int,
    today: date,
    active: list[tuple[int, int]],
    prepared: list[_Symbol],
    kill: bool,
    positions: dict[str, dict[int, _Position]],
    pending: dict[str, dict[int, dict[str, Any]]],
    equity: dict[str, float],
    cfg: RiskEnvelopeSettings,
    heat_fn: Any,
    allows: Any,
    sector_id_fn: Any,
    weekday: np.ndarray,
    r63: np.ndarray,
    r126: np.ndarray,
    etf_names: list[str],
    min_dollar: float,
) -> None:
    if int(weekday[day]) != 4:
        return
    top: set[int] = set()
    scored: set[int] = set()
    if etf_names:
        top = top_sector_ids(r63, r126, etf_names, DEFAULT_TOP_SECTORS)
        for idx in range(len(etf_names)):
            a = float(r63[idx]) if idx < r63.size else float("nan")
            b = float(r126[idx]) if idx < r126.size else float("nan")
            if math.isfinite(a) or math.isfinite(b):
                scored.add(idx)
    ranked: list[tuple[float, float, str, int, int, dict[str, Any]]] = []
    for index, own in active:
        series = prepared[index]
        if own + 1 >= int(series.cal_pos.size):
            continue
        if index in positions["swing"] or index in pending["swing"]:
            continue
        if not allows(series.symbol, today):
            continue
        if int(series.bars[own]) < MIN_BARS:
            continue
        close = float(series.close[own])
        if not math.isfinite(close) or close < DEFAULT_MIN_PRICE:
            continue
        adv = float(series.adv_excl[own])
        if not math.isfinite(adv) or adv < float(min_dollar):
            continue
        sector = sector_id_fn(series.symbol, series.sector_id, today)
        if sector < 0 or sector not in scored or sector not in top:
            continue
        off_high = float(series.off_high[own])
        if not math.isfinite(off_high) or off_high < -float(DEFAULT_NEAR_HIGH_PCT) - 1e-12:
            continue
        if not (bool(series.above50[own]) and bool(series.above200[own])):
            continue
        if not (bool(series.rise50[own]) and bool(series.rise200[own])):
            continue
        span = float(series.base_range[own])
        if not math.isfinite(span) or span > float(DEFAULT_MAX_BASE_RANGE) + 1e-12:
            continue
        base_high = float(series.base_high[own])
        base_low = float(series.base_low[own])
        if not (math.isfinite(base_high) and close > base_high):
            continue
        if not _volume_multiple_ok(series, own):
            continue
        relative = float(series.r126[own])
        if not math.isfinite(relative):
            continue
        decision = stop_for_base(
            close,
            base_low,
            stop_min_pct=DEFAULT_STOP_MIN_PCT,
            stop_max_pct=DEFAULT_STOP_MAX_PCT,
        )
        if not decision.get("ok"):
            continue
        ranked.append((span, -relative, series.symbol, index, own, decision))
    ranked.sort(key=lambda item: (item[0], item[1], item[2]))
    selected = [(item[3], item[4], "swing") for item in ranked[:SWING_MAX_NAMES]]
    decisions = {item[3]: item[5] for item in ranked[:SWING_MAX_NAMES]}
    _size_selected(
        "swing",
        selected,
        prepared,
        day,
        today,
        kill,
        positions,
        pending,
        equity,
        cfg,
        heat_fn,
        swing=True,
        swing_decisions=decisions,
    )


def _volume_multiple_ok(series: _Symbol, own: int) -> bool:
    """Signal-day volume at least 1.5 times the prior 50-session average."""
    vol = float(series.volume[own])
    avg = float(series.vol_avg[own])
    if not math.isfinite(vol) or not math.isfinite(avg) or avg <= 0.0:
        return False
    return vol + 1e-9 >= float(DEFAULT_VOLUME_MULTIPLE) * avg


def _size_selected(
    book: str,
    selected: list[tuple[int, int, str]],
    prepared: list[_Symbol],
    day: int,
    today: date,
    kill: bool,
    positions: dict[str, dict[int, _Position]],
    pending: dict[str, dict[int, dict[str, Any]]],
    equity: dict[str, float],
    cfg: RiskEnvelopeSettings,
    heat_fn: Any,
    *,
    swing: bool,
    swing_decisions: Mapping[int, Mapping[str, Any]] | None = None,
    custom_stops: Mapping[int, Any] | None = None,
) -> None:
    from core.paper_risk_envelope import KillSwitchState

    state = KillSwitchState(
        blocked=bool(kill),
        reason="replay_kill_switch" if kill else "clear",
        spy_below_sma=None,
        qqq_below_sma=None,
        vix_spike=None,
        vix_close=None,
        vix_average=None,
    )
    heat = float(heat_fn(book))
    for index, own, archetype in selected:
        if index in positions[book] or index in pending[book]:
            continue
        series = prepared[index]
        close = float(series.close[own])
        atr = float(series.atr[own]) if math.isfinite(series.atr[own]) else None
        if swing:
            decision_stop = (swing_decisions or {})[index]
            stop = float(decision_stop["stop_price"])
            target_1r = float(decision_stop["target_1r"])
            target_2r = float(decision_stop["target_2r"])
            reference = float(decision_stop["entry"])
        elif custom_stops is not None:
            meta = custom_stops[index]
            stop = float(meta["stop"]) if isinstance(meta, Mapping) else float(meta)
            reference = close
            risk = reference - stop
            if not risk > 0.0:
                continue
            target_1r = reference + risk
            target_2r = reference + PARTIAL_R * risk
        else:
            pain = max_pain_pct_for(series.symbol, archetype)
            cut = paper_cut_price(close, pain)
            if cut is None:
                continue
            stop = float(cut)
            reference = close
            risk = reference - stop
            target_1r = reference + risk
            target_2r = reference + PARTIAL_R * risk
        sized = size_entry(
            entry=reference,
            stop=stop,
            atr=atr,
            heat_dollars=heat,
            settings=replace(cfg, account_equity=float(equity[book])),
            kill=state,
        )
        if not sized.accepted:
            continue
        shares_now, addon_date, addon_shares = int(sized.shares), None, 0
        if custom_stops is not None and isinstance(custom_stops.get(index), Mapping):
            meta = custom_stops[index]
            fraction = float(meta.get("fraction", 1.0))
            if fraction < 1.0:
                shares_now = max(1, int(sized.shares * fraction))
                addon_shares = int(sized.shares) - shares_now
                addon_date = meta.get("addon_date")
                if addon_date is None:
                    addon_shares = 0
        pending[book][index] = {
            "fill_own": own + 1,
            "signal_day": day,
            "signal_date": today,
            "signal_close": close,
            "stop": stop,
            "shares": shares_now,
            "heat": sized.risk_dollars,
            "addon_date": addon_date,
            "addon_shares": addon_shares,
            "target_1r": target_1r,
            "target_2r": target_2r,
        }
        heat += sized.risk_dollars


def _liquidate(
    book: str,
    prepared: list[_Symbol],
    positions: dict[int, _Position],
    pending: dict[int, dict[str, Any]],
    trades: list[dict[str, Any]],
    equity: dict[str, float],
    bps: float,
    as_of_day: int | None = None,
) -> None:
    pending.clear()
    for pos in list(positions.values()):
        series = prepared[pos.index]
        if as_of_day is None:
            last = int(series.close.size) - 1
        else:
            eligible = np.flatnonzero(series.cal_pos <= as_of_day)
            last = int(eligible[-1]) if eligible.size else -1
        if last < 0:
            continue
        raw = float(series.close[last])
        if not math.isfinite(raw) or raw <= 0.0:
            continue
        when = _day_date(series.dates[last])
        equity[book] = _close_position(
            pos,
            exit_date=when,
            raw_price=raw,
            kind="liquidate_at_end",
            bps=bps,
            trades=trades,
            equity=equity[book],
        )
    positions.clear()


def _meta(
    prepared: list[_Symbol],
    calendar: np.ndarray,
    membership: MembershipBook | None,
    historical_sectors: Mapping[str, Sequence[tuple[date, date, str]]] | None,
    price_basis: str,
    min_dollar: float,
    bps: float,
    cfg: RiskEnvelopeSettings,
    sector_map_present: bool,
    universe_scope: str,
    conviction_exit: str | None = None,
    entry_context: EntryContext | None = None,
) -> dict[str, Any]:
    closed = 0 if membership is None else len(membership.closed_symbols)
    priced = {row.symbol for row in prepared}
    missing_prices = 0 if membership is None else len(membership.closed_symbols - priced)
    complete = universe_scope == "sp1500_with_delisted_prices"
    survivorship = not (
        complete
        and membership is not None
        and closed > 0
        and missing_prices == 0
        and price_basis
        in {
            "yahoo_split_adjusted",
            "unadjusted",
            "split_only",
        }
    )
    return {
        "symbols": len(prepared),
        "sessions": int(calendar.size),
        "calendar_start": str(calendar[0]) if calendar.size else None,
        "calendar_end": str(calendar[-1]) if calendar.size else None,
        "price_basis": price_basis,
        "min_avg_dollar_volume": float(min_dollar),
        "dollar_volume_excludes_signal_day": True,
        "fill": "next_open",
        "gap_stop": "open",
        "slippage_bps_per_side": bps,
        "marking": "closed_trades_plus_liquidate_at_end",
        "universe_scope": universe_scope,
        "pit_applied": membership is not None,
        "membership_closed_symbols": closed,
        "membership_closed_symbols_missing_prices": missing_prices,
        "survivorship_biased": survivorship,
        "sector_historical": historical_sectors is not None,
        "sector_map_present": sector_map_present,
        "sector_limitation": (
            "historical"
            if historical_sectors is not None
            else "today_gics_static"
            if sector_map_present
            else "sector_map_missing"
        ),
        "risk_fraction": cfg.risk_fraction,
        "heat_cap": cfg.heat_cap,
        "account_equity": cfg.account_equity,
        "running_names_entered": False,
        "conviction_exit": conviction_exit or "v1_locked",
        "conviction_entry": None if entry_context is None else entry_context.spec.name,
        "entry_filter_stats": None if entry_context is None else dict(entry_context.stats),
        "fundamentals_symbols_with_facts": None
        if entry_context is None
        else entry_context.fundamentals.symbols_with_facts,
        "fundamentals_symbols_with_cik": None if entry_context is None else entry_context.fundamentals.symbols_with_cik,
        "fundamentals_symbols_requested": None
        if entry_context is None
        else entry_context.fundamentals.symbols_requested,
        "fundamentals_symbols_missing": None
        if entry_context is None
        else entry_context.fundamentals.symbols_missing_facts,
    }
