"""Historical ablation of the locked conviction and swing paper books.

The live rule files are not modified. Entry and exit decisions below follow
``core/conviction_paper.py`` and ``core/swing_paper.py`` and the fingerprint in
``core/paper_book_rules_v1.json``. A variant turns exactly one named gate off
unless it is an explicit pair or a leave-one-in check.

These books do not define a fundamentals check, an earnings-distance gate, or a
SPY regime gate. Relative strength in the swing book is the stock's own 126-day
return, not a residual versus SPY. This module does not search SPY-relative
price rules and it does not place orders.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Any, Mapping

import numpy as np
import pandas as pd

from core.conviction_paper import (
    _ARCHETYPE_DEFAULT_PAIN,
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
    TURN_OFF_CLOSE,
    TURN_R21,
    normalize_bars,
    paper_cut_price,
)
from core.conviction_paper import (
    ADV_DAYS as C_ADV,
)
from core.conviction_paper import (
    DEFAULT_MAX_NAMES as C_MAX_NAMES,
)
from core.conviction_paper import (
    DEFAULT_MIN_AVG_DOLLAR_VOLUME as C_MIN_ADV,
)
from core.conviction_paper import (
    DEFAULT_MIN_PRICE as C_MIN_PRICE,
)
from core.conviction_paper import (
    MIN_BARS as C_MIN_BARS,
)
from core.conviction_paper import (
    SMA_FAST as C_SMA_FAST,
)
from core.conviction_paper import (
    SMA_SLOW as C_SMA_SLOW,
)
from core.swing_paper import (
    ADV_DAYS as S_ADV,
)
from core.swing_paper import (
    DEFAULT_BASE_MAX_DAYS,
    DEFAULT_BASE_MIN_DAYS,
    DEFAULT_MAX_BASE_RANGE,
    DEFAULT_NEAR_HIGH_PCT,
    DEFAULT_STOP_MAX_PCT,
    DEFAULT_STOP_MIN_PCT,
    DEFAULT_TOP_SECTORS,
    DEFAULT_VOLUME_MULTIPLE,
    KIND_STOPPED,
    KIND_TIME,
    KIND_TRAILED,
    SHARES,
    SMA_SLOPE_BARS,
    TIME_STOP_DAYS,
    TRAIL_SMA,
    VOLUME_AVG_DAYS,
    stop_for_base,
)
from core.swing_paper import (
    DEFAULT_MAX_NAMES as S_MAX_NAMES,
)
from core.swing_paper import (
    DEFAULT_MIN_AVG_DOLLAR_VOLUME as S_MIN_ADV,
)
from core.swing_paper import (
    DEFAULT_MIN_PRICE as S_MIN_PRICE,
)
from core.swing_paper import (
    MIN_BARS as S_MIN_BARS,
)

LOG = logging.getLogger(__name__)

THIN_TRADES = 30
BOOT_SEED = 20261130
BOOT_DRAWS = 2000
# Length bands used only when the 15-day floor or the 40-day ceiling is removed.
BASE_MIN_LOOSE = 5
BASE_MAX_LOOSE = 80
BASE_SPECS: tuple[tuple[int, int], ...] = (
    (DEFAULT_BASE_MIN_DAYS, DEFAULT_BASE_MAX_DAYS),
    (BASE_MIN_LOOSE, DEFAULT_BASE_MAX_DAYS),
    (DEFAULT_BASE_MIN_DAYS, BASE_MAX_LOOSE),
    (BASE_MIN_LOOSE, BASE_MAX_LOOSE),
)

# Gates the locked books simply do not have. Listed so a reader can see they
# were looked for in the rule file and not invented here.
ABSENT_GATES: tuple[str, ...] = (
    "fundamentals",
    "earnings_distance",
    "regime_gate",
    "spy_relative_price",
)

_BREAKOUT = 1
_RUNNING = 2
_PULLBACK = 3
_TURN = 4
_ARCH_NAME = {
    _BREAKOUT: ARCHETYPE_BREAKOUT,
    _RUNNING: ARCHETYPE_RUNNING,
    _PULLBACK: ARCHETYPE_PULLBACK,
    _TURN: ARCHETYPE_TURN,
}
_ARCH_PAIN = {name: float(pain) for name, pain in _ARCHETYPE_DEFAULT_PAIN.items()}


@dataclass(frozen=True)
class Gate:
    id: str
    kind: str
    description: str


CONVICTION_GATES: tuple[Gate, ...] = (
    Gate("min_bars", "entry", "At least 252 daily sessions before a label is computed."),
    Gate("price_floor", "entry", "Signal close at least $3."),
    Gate("liquidity", "entry", "50-session average dollar volume, including the signal day, at least $5M."),
    Gate(
        "parabolic_breakdown",
        "entry",
        "Hard reject after a 100% run into the 52-week closing high, about 38% under that high, a -25% month, and a close under the 50-day.",
    ),
    Gate("setup_breakout", "entry", "Breakout-at-the-highs branch. First match in the locked order."),
    Gate(
        "setup_running",
        "entry",
        "Already-running branch. With the story gate on, these charts still occupy a round-robin slot and do not enter.",
    ),
    Gate("setup_pullback", "entry", "Leader-pullback branch."),
    Gate("setup_turn", "entry", "Turn-off-the-lows branch."),
    Gate(
        "running_story",
        "entry",
        "Running charts are not paper entries unless the story file has an explicit line. The historical study has no story file, so the full book never enters this branch.",
    ),
    Gate(
        "trend_sma",
        "entry",
        "The 50-day and 200-day side-of-average checks inside each setup. The parabolic reject still uses the 50-day.",
    ),
    Gate("name_cap", "selection", "At most 5 new names a session, round robin by archetype, then dollar volume."),
    Gate("cut_cooldown", "selection", "No re-entry for 30 calendar days after a paper cut."),
    Gate("max_pain_exit", "exit", "Exit when the close is through the archetype max-pain cut from the first buy."),
    Gate(
        "never_worked_exit",
        "exit",
        "Exit after 60 calendar days if the best close never reached +8% and the position is red.",
    ),
)

SWING_GATES: tuple[Gate, ...] = (
    Gate("min_bars", "entry", "At least 252 daily sessions, and a bar on the Friday pass date."),
    Gate("price_floor", "entry", "Signal close at least $3."),
    Gate("liquidity", "entry", "Average dollar volume of the 50 sessions before the signal day at least $5M."),
    Gate("sector_map", "entry", "The name must map to a sector ETF. Unmapped names are skipped."),
    Gate(
        "sector_strength",
        "entry",
        "That ETF must be scored and sit in the top 3 by the average of its 63-day and 126-day returns.",
    ),
    Gate("near_high", "entry", "Close within 5% of the 252-session high."),
    Gate("above_sma", "entry", "Close strictly above the 50-day and the 200-day average."),
    Gate("sma_rising", "entry", "Both averages strictly higher than they were 20 sessions earlier."),
    Gate("tight_base", "entry", "Some 15- to 40-session window before the signal has a range of 15% or less."),
    Gate("above_base", "entry", "Signal close strictly above that base high."),
    Gate("volume_multiple", "entry", "Signal volume at least 1.5 times the prior 50-session average."),
    Gate("base_min_days", "entry", "Base window at least 15 sessions. Removing it allows a 5-session window."),
    Gate("base_max_days", "entry", "Base window at most 40 sessions. Removing it allows an 80-session window."),
    Gate("stop_max", "entry", "Skip the name when the base-low stop is more than 10% under the close."),
    Gate("stop_min", "entry", "If the base-low stop is tighter than 7%, lift it to a 7% floor."),
    Gate("name_cap", "selection", "At most 3 new names each Friday."),
    Gate("partial_2r", "exit", "Sell 1 of 3 shares at +2R. The 21-day trail arms only after that partial."),
    Gate("sma21_trail", "exit", "After the partial, exit the rest on a close under the 21-day average."),
    Gate("time_stop", "exit", "Before a partial, exit after 56 calendar days if no close reached +1R."),
)

GATES = {"conviction": CONVICTION_GATES, "swing": SWING_GATES}

# Discretionary gates turned off in the bare book used for leave-one-in.
# The setup branches stay on, and so do the exits and the 252-bar history floor.
CONVICTION_BARE_OFF = frozenset(
    {
        "price_floor",
        "liquidity",
        "parabolic_breakdown",
        "trend_sma",
        "running_story",
        "name_cap",
        "cut_cooldown",
    }
)
SWING_BARE_OFF = frozenset(
    {
        "price_floor",
        "liquidity",
        "sector_map",
        "sector_strength",
        "near_high",
        "above_sma",
        "sma_rising",
        "tight_base",
        "above_base",
        "volume_multiple",
        "base_min_days",
        "base_max_days",
        "stop_max",
        "stop_min",
        "name_cap",
    }
)
BARE_OFF = {"conviction": CONVICTION_BARE_OFF, "swing": SWING_BARE_OFF}
SETUP_GATES = {
    "conviction": frozenset({"setup_breakout", "setup_running", "setup_pullback", "setup_turn"}),
    "swing": frozenset(),
}


@dataclass
class PathStats:
    variant: str
    disabled: tuple[str, ...]
    r: np.ndarray
    ret: np.ndarray
    hold: np.ndarray
    entry_ord: np.ndarray
    n_entries: int
    n_open: int
    open_r: np.ndarray
    open_entry_ord: np.ndarray
    max_dd_dollars: float
    max_dd_r: float
    exit_kinds: dict[str, int] = field(default_factory=dict)
    compare_to: str = "full"

    def marked_r(self) -> np.ndarray:
        """Closed R, then the last mark of each name still open. One number per entry."""
        if self.open_r.size == 0:
            return self.r
        if self.r.size == 0:
            return self.open_r
        return np.concatenate((self.r, self.open_r))

    def row(self, baseline: PathStats | None, *, n_boot: int, seed: int) -> dict[str, Any]:
        n = int(self.r.size)
        marked = self.marked_r()
        n_marked = int(marked.size)
        base_marked = baseline.marked_r() if baseline is not None else np.array([])
        base_n = int(base_marked.size)
        thin = n_marked < THIN_TRADES or (baseline is not None and base_n < THIN_TRADES)
        mean_r = float(self.r.mean()) if n else None
        mean_marked = float(marked.mean()) if n_marked else None
        base_mean = float(base_marked.mean()) if base_n else None
        delta = None if mean_marked is None or base_mean is None else mean_marked - base_mean
        ci: dict[str, float | None] = {"low": None, "high": None, "delta": delta}
        if baseline is not None and n_marked >= 2 and base_n >= 2:
            ci = block_bootstrap_mean_diff(marked, base_marked, n_boot=n_boot, seed=seed)
        low = ci["low"]
        high = ci["high"]
        excludes = low is not None and high is not None and (high < 0.0 or low > 0.0)
        if thin or not excludes or delta is None:
            reading = "thin" if thin else "unclear"
        elif high is not None and high < 0.0:
            # Variant mean is below the baseline. For a removal, the gate was helping.
            # For a leave-one-in, the gate was added back and the book got worse.
            reading = "harmful" if self.compare_to == "bare" else "helps"
        else:
            reading = "helps" if self.compare_to == "bare" else "harmful"
        if self.variant in {"full", "bare"}:
            reading = "baseline"
        return {
            "variant": self.variant,
            "disabled": list(self.disabled),
            "compare_to": self.compare_to,
            "n_closed": n,
            "n_open": int(self.n_open),
            "n_entries": int(self.n_entries),
            "n_marked": n_marked,
            "win_rate": float(np.mean(self.r > 0.0)) if n else None,
            "marked_win_rate": float(np.mean(marked > 0.0)) if n_marked else None,
            "mean_r": mean_r,
            "expectancy_r": mean_r,
            "marked_mean_r": mean_marked,
            "median_marked_r": float(np.median(marked)) if n_marked else None,
            "median_closed_r": float(np.median(self.r)) if n else None,
            "mean_return": float(self.ret.mean()) if n else None,
            "median_hold_days": float(np.median(self.hold)) if n else None,
            "max_dd_dollars": float(self.max_dd_dollars),
            "max_dd_r": float(self.max_dd_r),
            "open_mean_r": float(self.open_r.mean()) if self.open_r.size else None,
            "exit_kinds": dict(self.exit_kinds),
            "delta_mean_r": None if delta is None else float(delta),
            "delta_ci_low": None if low is None else float(low),
            "delta_ci_high": None if high is None else float(high),
            "ci_excludes_zero": bool(excludes) and not thin,
            "thin": bool(thin),
            "reading": reading,
        }


def block_length(n: int) -> int:
    """Moving-block length for a closed-trade series. At least 5 when the sample allows."""
    if n <= 1:
        return max(n, 1)
    return int(max(1, min(n, max(5, round(math.sqrt(n))))))


def _boot_means(values: np.ndarray, n_boot: int, rng: np.random.Generator) -> np.ndarray:
    n = int(values.size)
    block = block_length(n)
    n_blocks = int(math.ceil(n / block))
    starts = rng.integers(0, n, size=(n_boot, n_blocks))
    offs = np.arange(block)
    idx = (starts[..., None] + offs) % n
    idx = idx.reshape(n_boot, -1)[:, :n]
    return values[idx].mean(axis=1)


def block_bootstrap_mean_diff(
    variant_r: np.ndarray,
    baseline_r: np.ndarray,
    *,
    n_boot: int = BOOT_DRAWS,
    seed: int = BOOT_SEED,
) -> dict[str, float | None]:
    """95% interval for mean(variant) - mean(baseline).

    Each sample is resampled on its own with a circular block bootstrap, in
    exit order. The two books do not share a trade list, so the samples are
    not paired. Overlapping positions still share a market, and this interval
    does not remove that dependence.
    """
    a = np.asarray(variant_r, dtype=np.float64)
    b = np.asarray(baseline_r, dtype=np.float64)
    a = a[np.isfinite(a)]
    b = b[np.isfinite(b)]
    if a.size < 2 or b.size < 2:
        return {"low": None, "high": None, "delta": None}
    delta = float(a.mean() - b.mean())
    rng = np.random.default_rng(seed)
    boots = np.empty(n_boot, dtype=np.float64)
    step = 200
    for start in range(0, n_boot, step):
        width = min(step, n_boot - start)
        boots[start : start + width] = _boot_means(a, width, rng) - _boot_means(b, width, rng)
    low, high = np.quantile(boots, [0.025, 0.975])
    return {"low": float(low), "high": float(high), "delta": delta}


def max_drawdown_from_zero(equity: np.ndarray) -> float:
    """Largest peak-to-trough drop. The running peak starts at 0."""
    if equity.size == 0:
        return 0.0
    peak = np.maximum.accumulate(np.concatenate((np.array([0.0]), equity)))[1:]
    drop = peak - equity
    return float(drop.max()) if drop.size else 0.0


def _rolling_mean(values: np.ndarray, window: int) -> np.ndarray:
    out = np.full(values.shape, np.nan, dtype=np.float64)
    if values.size < window or window <= 0:
        return out
    acc = np.cumsum(values, dtype=np.float64)
    out[window - 1 :] = acc[window - 1 :]
    out[window:] -= acc[:-window]
    out[window - 1 :] /= float(window)
    return out


def _rolling_max(values: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    return pd.Series(values).rolling(window, min_periods=min_periods).max().to_numpy(dtype=np.float64)


def _run_into_high(close: np.ndarray) -> np.ndarray:
    """Run from 126 sessions before the 252-session closing high, matching chart_metrics."""
    n = int(close.size)
    out = np.full(n, np.nan, dtype=np.float64)
    look = int(RS_LOOKBACK)
    need = int(C_MIN_BARS)
    for i in range(need - 1, n):
        window = close[i - need + 1 : i + 1]
        loc = int(np.argmax(window))
        abs_loc = i - need + 1 + loc
        if abs_loc < look:
            continue
        prior = float(close[abs_loc - look])
        if prior <= 0.0:
            continue
        out[i] = float(window[loc]) / prior - 1.0
    return out


def _base_panel(
    high: np.ndarray, low: np.ndarray, min_days: int, max_days: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Tightest prior window at each bar, with no range cap. Index i excludes bar i."""
    n = int(high.size)
    best_span = np.full(n, np.inf)
    best_len = np.zeros(n, dtype=np.int16)
    best_hi = np.full(n, np.nan)
    best_lo = np.full(n, np.nan)
    series_h = pd.Series(high)
    series_l = pd.Series(low)
    upper = max(min_days, max_days)
    for length in range(min_days, upper + 1):
        hi = series_h.rolling(length).max().shift(1).to_numpy(dtype=np.float64)
        lo = series_l.rolling(length).min().shift(1).to_numpy(dtype=np.float64)
        with np.errstate(divide="ignore", invalid="ignore"):
            span = (hi - lo) / lo
        valid = np.isfinite(span) & (lo > 0.0) & (hi >= lo)
        better = valid & (span < best_span - 1e-12)
        best_span = np.where(better, span, best_span)
        best_len = np.where(better, length, best_len)
        best_hi = np.where(better, hi, best_hi)
        best_lo = np.where(better, lo, best_lo)
    best_span = np.where(np.isfinite(best_span) & (best_span < np.inf), best_span, np.nan)
    return best_lo, best_hi, best_span, best_len


def _tightest_base(
    high: np.ndarray, low: np.ndarray, end: int, min_days: int, max_days: int
) -> tuple[float, int, float, float] | None:
    """Tightest window ending at ``end`` (exclusive). Same tie break as find_base, no range cap."""
    if end < min_days:
        return None
    best: tuple[float, int, float, float] | None = None
    upper = max(min_days, max_days)
    for length in range(min_days, upper + 1):
        if end < length:
            break
        hi = float(high[end - length : end].max())
        lo = float(low[end - length : end].min())
        if lo <= 0.0 or hi < lo:
            continue
        span = (hi - lo) / lo
        if best is None or span < best[0] - 1e-12 or (abs(span - best[0]) <= 1e-12 and length < best[1]):
            best = (span, length, hi, lo)
    return best


def symbol_feature_frame(bars: pd.DataFrame) -> pd.DataFrame | None:
    """Per-session features on the symbol's own sessions. No calendar fill."""
    frame = normalize_bars(bars)
    if frame is None:
        return None
    close = frame["close"].to_numpy(dtype=np.float64)
    high = frame["high"].to_numpy(dtype=np.float64)
    low = frame["low"].to_numpy(dtype=np.float64)
    volume = frame["volume"].to_numpy(dtype=np.float64)
    n = int(close.size)
    dollar = close * volume
    sma50 = _rolling_mean(close, C_SMA_FAST)
    sma200 = _rolling_mean(close, C_SMA_SLOW)
    sma21 = _rolling_mean(close, TRAIL_SMA)
    adv_incl = _rolling_mean(dollar, C_ADV)
    vol_avg = np.full(n, np.nan)
    adv_excl = np.full(n, np.nan)
    if n > S_ADV:
        rolled_d = _rolling_mean(dollar, S_ADV)
        rolled_v = _rolling_mean(volume, VOLUME_AVG_DAYS)
        adv_excl[S_ADV:] = rolled_d[S_ADV - 1 : n - 1]
        vol_avg[VOLUME_AVG_DAYS:] = rolled_v[VOLUME_AVG_DAYS - 1 : n - 1]
    # min_periods lets the min-bars ablation see a shorter trailing high.
    # At 252 sessions the window is the same 252-session high the live book uses.
    high_252 = _rolling_max(high, C_MIN_BARS, 126)
    close_252 = _rolling_max(close, C_MIN_BARS, 126)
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
    out = pd.DataFrame(
        {
            "close": close,
            "high": high,
            "low": low,
            "volume": volume,
            "sma21": sma21,
            "sma50": sma50,
            "sma200": sma200,
            "adv_incl": adv_incl,
            "adv_excl": adv_excl,
            "vol_avg": vol_avg,
            "off_high": off_high,
            "off_close": off_close,
            "r21": r21,
            "r63": r63,
            "r126": r126,
            "run_into_high": _run_into_high(close),
            "rise50": rise50,
            "rise200": rise200,
            "bars": np.arange(1, n + 1, dtype=np.int32),
        },
        index=frame.index,
    )
    return out


def _ffill(values: np.ndarray, *, legacy: bool = False) -> np.ndarray:
    """Carry a feature across empty sessions. Default limit is 3 trading sessions."""
    from research.feature_carry import carry_feature

    filled, _age = carry_feature(values, legacy=legacy)
    return filled


def _ffill_tracked(values: np.ndarray, *, legacy: bool = False) -> tuple[np.ndarray, np.ndarray]:
    from research.feature_carry import carry_feature

    return carry_feature(values, legacy=legacy)


@dataclass
class StudyData:
    symbols: list[str]
    calendar: np.ndarray
    friday_idx: np.ndarray
    close: np.ndarray
    sma21: np.ndarray
    traded: np.ndarray
    bars: np.ndarray
    adv_incl: np.ndarray
    above50: np.ndarray
    above200: np.ndarray
    rise50: np.ndarray
    rise200: np.ndarray
    off_high: np.ndarray
    off_close: np.ndarray
    r21: np.ndarray
    r63: np.ndarray
    r126: np.ndarray
    run_into_high: np.ndarray
    fri_adv_excl: np.ndarray
    fri_volume: np.ndarray
    fri_vol_avg: np.ndarray
    base_low: np.ndarray
    base_high: np.ndarray
    base_range: np.ndarray
    base_days: np.ndarray
    sector_id: np.ndarray
    etf_symbols: list[str]
    etf_r63: np.ndarray
    etf_r126: np.ndarray
    etf_r63_age: np.ndarray
    etf_r126_age: np.ndarray
    calendar_ord: np.ndarray
    meta: dict[str, Any]


def _empty_study(symbols: list[str], calendar: np.ndarray, etfs: list[str], fridays: np.ndarray) -> StudyData:
    s = len(symbols)
    d = int(calendar.size)
    f = int(fridays.size)
    specs = len(BASE_SPECS)
    nan = np.full((s, d), np.nan, dtype=np.float64)
    return StudyData(
        symbols=list(symbols),
        calendar=calendar,
        friday_idx=fridays,
        close=nan.copy(),
        sma21=np.full((s, d), np.nan),
        traded=np.zeros((s, d), dtype=bool),
        bars=np.zeros((s, d), dtype=np.int16),
        adv_incl=np.full((s, d), np.nan),
        above50=np.zeros((s, d), dtype=bool),
        above200=np.zeros((s, d), dtype=bool),
        rise50=np.zeros((s, d), dtype=bool),
        rise200=np.zeros((s, d), dtype=bool),
        off_high=np.full((s, d), np.nan),
        off_close=np.full((s, d), np.nan),
        r21=np.full((s, d), np.nan),
        r63=np.full((s, d), np.nan),
        r126=np.full((s, d), np.nan),
        run_into_high=np.full((s, d), np.nan),
        fri_adv_excl=np.full((s, f), np.nan),
        fri_volume=np.full((s, f), np.nan),
        fri_vol_avg=np.full((s, f), np.nan),
        base_low=np.full((s, f, specs), np.nan),
        base_high=np.full((s, f, specs), np.nan),
        base_range=np.full((s, f, specs), np.nan),
        base_days=np.zeros((s, f, specs), dtype=np.int16),
        sector_id=np.full(s, -1, dtype=np.int8),
        etf_symbols=list(etfs),
        etf_r63=np.full((len(etfs), d), np.nan),
        etf_r126=np.full((len(etfs), d), np.nan),
        etf_r63_age=np.full((len(etfs), d), np.nan),
        etf_r126_age=np.full((len(etfs), d), np.nan),
        calendar_ord=pd.to_datetime(calendar).to_numpy(dtype="datetime64[D]").astype("int64"),
        meta={},
    )


def _scatter(dest: np.ndarray, row: int, values: np.ndarray, pos: np.ndarray, valid: np.ndarray) -> None:
    dest[row, pos[valid]] = values[valid]


def _align_positions(dates: np.ndarray, calendar: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    pos = np.searchsorted(calendar, dates)
    clipped = np.clip(pos, 0, max(calendar.size - 1, 0))
    valid = (pos < calendar.size) & (calendar[clipped] == dates)
    return pos, valid


def assemble_study(
    frames: Mapping[str, pd.DataFrame],
    *,
    calendar: pd.DatetimeIndex | np.ndarray,
    sector_of: Mapping[str, str],
    etfs: list[str],
    stock_symbols: list[str] | None = None,
    legacy_ffill: bool = False,
) -> StudyData:
    """Align symbol sessions onto ``calendar``. Missing sessions stay missing."""
    cal = pd.DatetimeIndex(pd.to_datetime(calendar)).tz_localize(None).normalize()
    cal = pd.DatetimeIndex(cal.unique()).sort_values()
    cal_np = cal.to_numpy(dtype="datetime64[D]")
    friday_idx = np.flatnonzero(np.asarray(cal.weekday) == 4)
    symbols = [
        s for s in (stock_symbols if stock_symbols is not None else list(frames)) if s not in set(etfs) and s != "SPY"
    ]
    study = _empty_study(symbols, cal_np, etfs, friday_idx)
    fri_dates = cal_np[friday_idx] if friday_idx.size else np.array([], dtype="datetime64[D]")
    etf_index = {sym: i for i, sym in enumerate(etfs)}
    placed = 0
    for row, symbol in enumerate(symbols):
        feat = symbol_feature_frame(frames.get(symbol)) if symbol in frames else None
        if feat is None:
            continue
        placed += 1
        dates = feat.index.to_numpy(dtype="datetime64[D]")
        pos, valid = _align_positions(dates, cal_np)
        close = feat["close"].to_numpy()
        _scatter(study.close, row, close, pos, valid)
        _scatter(study.sma21, row, feat["sma21"].to_numpy(), pos, valid)
        _scatter(study.adv_incl, row, feat["adv_incl"].to_numpy(), pos, valid)
        _scatter(study.off_high, row, feat["off_high"].to_numpy(), pos, valid)
        _scatter(study.off_close, row, feat["off_close"].to_numpy(), pos, valid)
        _scatter(study.r21, row, feat["r21"].to_numpy(), pos, valid)
        _scatter(study.r63, row, feat["r63"].to_numpy(), pos, valid)
        _scatter(study.r126, row, feat["r126"].to_numpy(), pos, valid)
        _scatter(study.run_into_high, row, feat["run_into_high"].to_numpy(), pos, valid)
        study.bars[row, pos[valid]] = feat["bars"].to_numpy()[valid].astype(np.int16)
        study.traded[row, pos[valid]] = True
        above50 = (close > feat["sma50"].to_numpy()) & np.isfinite(feat["sma50"].to_numpy())
        above200 = (close > feat["sma200"].to_numpy()) & np.isfinite(feat["sma200"].to_numpy())
        study.above50[row, pos[valid]] = above50[valid]
        study.above200[row, pos[valid]] = above200[valid]
        rise50 = feat["rise50"].to_numpy()
        rise200 = feat["rise200"].to_numpy()
        study.rise50[row, pos[valid]] = (rise50[valid] > 0.0) & np.isfinite(rise50[valid])
        study.rise200[row, pos[valid]] = (rise200[valid] > 0.0) & np.isfinite(rise200[valid])
        etf = sector_of.get(symbol)
        if etf in etf_index:
            study.sector_id[row] = etf_index[etf]
        if row and row % 200 == 0:
            LOG.info("Assembled %s of %s symbols", row, len(symbols))
        if fri_dates.size:
            fpos, fvalid = _align_positions(dates, fri_dates)
            study.fri_adv_excl[row, fpos[fvalid]] = feat["adv_excl"].to_numpy()[fvalid]
            study.fri_volume[row, fpos[fvalid]] = feat["volume"].to_numpy()[fvalid]
            study.fri_vol_avg[row, fpos[fvalid]] = feat["vol_avg"].to_numpy()[fvalid]
            high = feat["high"].to_numpy()
            low = feat["low"].to_numpy()
            panels = [_base_panel(high, low, lo_n, hi_n) for lo_n, hi_n in BASE_SPECS]
            slots = fpos[fvalid]
            bars_at = np.flatnonzero(fvalid)
            for spec, (lo, hi, span, length) in enumerate(panels):
                study.base_low[row, slots, spec] = lo[bars_at]
                study.base_high[row, slots, spec] = hi[bars_at]
                study.base_range[row, slots, spec] = span[bars_at]
                study.base_days[row, slots, spec] = length[bars_at]
    for etf, idx in etf_index.items():
        feat = symbol_feature_frame(frames.get(etf)) if etf in frames else None
        if feat is None:
            continue
        dates = feat.index.to_numpy(dtype="datetime64[D]")
        pos, valid = _align_positions(dates, cal_np)
        study.etf_r63[idx, pos[valid]] = feat["r63"].to_numpy()[valid]
        study.etf_r126[idx, pos[valid]] = feat["r126"].to_numpy()[valid]
        raw63 = study.etf_r63[idx].copy()
        raw126 = study.etf_r126[idx].copy()
        filled63, age63 = _ffill_tracked(raw63, legacy=legacy_ffill)
        filled126, age126 = _ffill_tracked(raw126, legacy=legacy_ffill)
        study.etf_r63[idx] = filled63
        study.etf_r126[idx] = filled126
        study.etf_r63_age[idx] = age63
        study.etf_r126_age[idx] = age126
    from research.feature_carry import carry_feature, carry_summary

    raw63 = np.where(study.etf_r63_age == 0.0, study.etf_r63, np.nan)
    raw126 = np.where(study.etf_r126_age == 0.0, study.etf_r126, np.nan)
    old63 = np.vstack([carry_feature(row, legacy=True)[0] for row in raw63]) if len(etfs) else raw63
    old126 = np.vstack([carry_feature(row, legacy=True)[0] for row in raw126]) if len(etfs) else raw126
    expired = int(np.sum(np.isfinite(old63) & ~np.isfinite(study.etf_r63))) + int(
        np.sum(np.isfinite(old126) & ~np.isfinite(study.etf_r126))
    )
    study.meta = {
        "symbols": len(symbols),
        "with_bars": placed,
        "with_sector": int(np.sum(study.sector_id >= 0)),
        "sessions": int(cal_np.size),
        "fridays": int(friday_idx.size),
        "calendar_start": str(cal_np[0]) if cal_np.size else None,
        "calendar_end": str(cal_np[-1]) if cal_np.size else None,
        "etf_feature_fill": {
            "legacy_ffill": bool(legacy_ffill),
            "max_carry_sessions": None if legacy_ffill else 3,
            "expired_feature_cells": expired,
            "r63": carry_summary(study.etf_r63, study.etf_r63_age, legacy=legacy_ffill),
            "r126": carry_summary(study.etf_r126, study.etf_r126_age, legacy=legacy_ffill),
            "note": (
                "Missing ETF sessions carry at most 3 trading days. "
                "Beyond that the return stays missing and the existing finite checks skip the sector."
                if not legacy_ffill
                else "legacy_ffill=True keeps the old unlimited carry."
            ),
        },
    }
    return study


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number


def conviction_label(
    metrics: Mapping[str, Any],
    disabled: frozenset[str] | set[str] = frozenset(),
    *,
    story_explicit: bool = False,
) -> tuple[str | None, bool, str | None]:
    """One conviction label. Returns archetype, paper_entry, reject_reason.

    An empty ``disabled`` set matches ``classify_metrics`` when the metric
    fields are the ones ``chart_metrics`` produces and no story is passed.
    """
    off = set(disabled)
    bars = int(metrics.get("bars") or 0)
    floor = 126 if "min_bars" in off else int(C_MIN_BARS)
    if metrics.get("insufficient_history") or bars < floor:
        return None, False, "insufficient_history"
    close = _finite(metrics.get("close"))
    if "price_floor" not in off and close is not None and close < float(C_MIN_PRICE):
        return None, False, "below_price_floor"
    adv = _finite(metrics.get("avg_dollar_volume"))
    if adv is None:
        adv = _finite(metrics.get("adv_incl")) or 0.0
    if "liquidity" not in off and adv < float(C_MIN_ADV):
        return None, False, "illiquid"
    off_high = _finite(metrics.get("off_high"))
    off_close = _finite(metrics.get("off_close_high"))
    if off_close is None:
        off_close = _finite(metrics.get("off_close"))
    r21 = _finite(metrics.get("r21"))
    r63 = _finite(metrics.get("r63"))
    r126 = _finite(metrics.get("r126"))
    run = _finite(metrics.get("run_into_high"))
    above50 = bool(metrics.get("above_sma50", metrics.get("above50")))
    above200 = bool(metrics.get("above_sma200", metrics.get("above200")))
    if (
        "parabolic_breakdown" not in off
        and off_close is not None
        and r21 is not None
        and run is not None
        and off_close <= -BREAKDOWN_OFF_CLOSE
        and r21 <= BREAKDOWN_MONTH
        and not above50
        and run >= PARABOLIC_RUN
    ):
        return None, False, "parabolic_breakdown"
    need50 = "trend_sma" not in off
    need200 = "trend_sma" not in off
    ok50 = (not need50) or above50
    ok200 = (not need200) or above200
    below50 = (not need50) or (not above50)
    archetype = None
    if "setup_breakout" not in off and off_high is not None and r21 is not None and r126 is not None:
        if (
            off_high >= -BREAKOUT_OFF_HIGH
            and ok50
            and ok200
            and r126 >= BREAKOUT_R126
            and 0.0 <= r21 < BREAKOUT_R21_MAX
        ):
            archetype = ARCHETYPE_BREAKOUT
    if (
        archetype is None
        and "setup_running" not in off
        and off_high is not None
        and r21 is not None
        and r126 is not None
    ):
        if off_high >= -RUNNING_OFF_HIGH and ok50 and ok200 and r21 >= RUNNING_R21 and r126 >= RUNNING_R126:
            archetype = ARCHETYPE_RUNNING
    if (
        archetype is None
        and "setup_pullback" not in off
        and off_close is not None
        and r21 is not None
        and r126 is not None
    ):
        if (
            -PULLBACK_OFF_MAX <= off_close <= -PULLBACK_OFF_MIN
            and below50
            and ok200
            and PULLBACK_R21_MIN <= r21 < 0.0
            and r126 >= PULLBACK_R126
        ):
            archetype = ARCHETYPE_PULLBACK
    if archetype is None and "setup_turn" not in off and off_close is not None and r21 is not None and r63 is not None:
        if off_close <= -TURN_OFF_CLOSE and r21 >= TURN_R21 and r63 < 0.0 and ok50 and ok200:
            archetype = ARCHETYPE_TURN
    if archetype is None:
        return None, False, "no_archetype"
    if archetype == ARCHETYPE_RUNNING and "running_story" not in off:
        return archetype, bool(story_explicit), None
    return archetype, True, None


def _base_spec(disabled: set[str]) -> int:
    loose_min = "base_min_days" in disabled
    loose_max = "base_max_days" in disabled
    return int(loose_min) + 2 * int(loose_max)


def swing_stop_kwargs(disabled: frozenset[str] | set[str]) -> dict[str, float]:
    off = set(disabled)
    return {
        "stop_min_pct": 0.0 if "stop_min" in off else float(DEFAULT_STOP_MIN_PCT),
        "stop_max_pct": 1.0 if "stop_max" in off else float(DEFAULT_STOP_MAX_PCT),
    }


def top_sector_ids(r63: np.ndarray, r126: np.ndarray, symbols: list[str], k: int = DEFAULT_TOP_SECTORS) -> set[int]:
    """Rank sector ETFs the way ``rank_sectors`` does. ``r63`` and ``r126`` are one session."""
    ranked: list[tuple[float, str, int]] = []
    for idx, symbol in enumerate(symbols):
        legs = []
        a = float(r63[idx]) if idx < r63.size else float("nan")
        b = float(r126[idx]) if idx < r126.size else float("nan")
        if math.isfinite(a):
            legs.append(a)
        if math.isfinite(b):
            legs.append(b)
        if not legs:
            continue
        ranked.append((sum(legs) / len(legs), symbol, idx))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return {idx for _, _, idx in ranked[: max(1, k)]}


def _new_stats(variant: str, disabled: frozenset[str], *, compare_to: str) -> dict[str, Any]:
    return {
        "variant": variant,
        "disabled": tuple(sorted(disabled)),
        "compare_to": compare_to,
        "r": [],
        "ret": [],
        "hold": [],
        "entry_ord": [],
        "kinds": {},
        "n_entries": 0,
    }


def _finish(
    bucket: dict[str, Any],
    equity: np.ndarray,
    r_equity: np.ndarray,
    open_r: list[float],
    open_entry: list[int],
) -> PathStats:
    kinds = bucket["kinds"]
    return PathStats(
        variant=bucket["variant"],
        disabled=tuple(bucket["disabled"]),
        r=np.asarray(bucket["r"], dtype=np.float64),
        ret=np.asarray(bucket["ret"], dtype=np.float64),
        hold=np.asarray(bucket["hold"], dtype=np.float64),
        entry_ord=np.asarray(bucket["entry_ord"], dtype=np.int64),
        n_entries=int(bucket["n_entries"]),
        n_open=len(open_r),
        open_r=np.asarray(open_r, dtype=np.float64),
        open_entry_ord=np.asarray(open_entry, dtype=np.int64),
        max_dd_dollars=max_drawdown_from_zero(equity),
        max_dd_r=max_drawdown_from_zero(r_equity),
        exit_kinds=dict(kinds),
        compare_to=str(bucket["compare_to"]),
    )


def _conviction_codes(
    study: StudyData,
    day: int,
    off: set[str],
    min_bars: int,
) -> np.ndarray:
    """Archetype code per symbol for one session. 0 means no label. First match wins."""
    n_sym = study.close.shape[0]
    traded = study.traded[:, day]
    close = study.close[:, day]
    adv = np.where(np.isfinite(study.adv_incl[:, day]), study.adv_incl[:, day], 0.0)
    off_high = study.off_high[:, day]
    off_close = study.off_close[:, day]
    r21 = study.r21[:, day]
    r63 = study.r63[:, day]
    r126 = study.r126[:, day]
    run = study.run_into_high[:, day]
    above50 = study.above50[:, day]
    above200 = study.above200[:, day]
    ok = traded & (study.bars[:, day] >= min_bars) & np.isfinite(close) & (close > 0.0)
    if "price_floor" not in off:
        ok = ok & (close >= float(C_MIN_PRICE))
    if "liquidity" not in off:
        ok = ok & (adv >= float(C_MIN_ADV))
    if "parabolic_breakdown" not in off:
        parabolic = (
            np.isfinite(off_close)
            & np.isfinite(r21)
            & np.isfinite(run)
            & (off_close <= -BREAKDOWN_OFF_CLOSE)
            & (r21 <= BREAKDOWN_MONTH)
            & (~above50)
            & (run >= PARABOLIC_RUN)
        )
        ok = ok & ~parabolic
    if "trend_sma" in off:
        ok50 = np.ones(n_sym, dtype=bool)
        ok200 = ok50
        below50 = ok50
    else:
        ok50 = above50
        ok200 = above200
        below50 = ~above50
    finite_hr = np.isfinite(off_high) & np.isfinite(r21) & np.isfinite(r126)
    breakout = (
        finite_hr
        & (off_high >= -BREAKOUT_OFF_HIGH)
        & ok50
        & ok200
        & (r126 >= BREAKOUT_R126)
        & (r21 >= 0.0)
        & (r21 < BREAKOUT_R21_MAX)
    )
    running = finite_hr & (off_high >= -RUNNING_OFF_HIGH) & ok50 & ok200 & (r21 >= RUNNING_R21) & (r126 >= RUNNING_R126)
    pullback = (
        np.isfinite(off_close)
        & np.isfinite(r21)
        & np.isfinite(r126)
        & (off_close >= -PULLBACK_OFF_MAX)
        & (off_close <= -PULLBACK_OFF_MIN)
        & below50
        & ok200
        & (r21 >= PULLBACK_R21_MIN)
        & (r21 < 0.0)
        & (r126 >= PULLBACK_R126)
    )
    turn = (
        np.isfinite(off_close)
        & np.isfinite(r21)
        & np.isfinite(r63)
        & (off_close <= -TURN_OFF_CLOSE)
        & (r21 >= TURN_R21)
        & (r63 < 0.0)
        & ok50
        & ok200
    )
    if "setup_breakout" in off:
        breakout = np.zeros(n_sym, dtype=bool)
    if "setup_running" in off:
        running = np.zeros(n_sym, dtype=bool)
    if "setup_pullback" in off:
        pullback = np.zeros(n_sym, dtype=bool)
    if "setup_turn" in off:
        turn = np.zeros(n_sym, dtype=bool)
    code = np.zeros(n_sym, dtype=np.int8)
    live = ok & breakout
    code[live] = _BREAKOUT
    live = ok & (code == 0) & running
    code[live] = _RUNNING
    live = ok & (code == 0) & pullback
    code[live] = _PULLBACK
    live = ok & (code == 0) & turn
    code[live] = _TURN
    return code


def simulate_conviction(
    study: StudyData,
    disabled: frozenset[str] | set[str] = frozenset(),
    *,
    variant: str = "full",
    compare_to: str = "full",
) -> PathStats:
    """Replay the conviction book on every calendar session."""
    off = set(disabled)
    cap = 10**9 if "name_cap" in off else int(C_MAX_NAMES)
    min_bars = 126 if "min_bars" in off else int(C_MIN_BARS)
    n_sym, n_days = study.close.shape
    positions: dict[int, dict[str, Any]] = {}
    cooldown = np.full(n_sym, -(10**9), dtype=np.int64)
    bucket = _new_stats(variant, frozenset(off), compare_to=compare_to)
    realized = 0.0
    equity = np.zeros(n_days, dtype=np.float64)
    r_equity = np.zeros(n_days, dtype=np.float64)
    ord_days = study.calendar_ord
    for day in range(n_days):
        today = int(ord_days[day])
        closed: list[int] = []
        for sym, pos in positions.items():
            if not study.traded[sym, day]:
                continue
            px = float(study.close[sym, day])
            if not math.isfinite(px) or px <= 0.0:
                continue
            pos["peak"] = max(float(pos["peak"]), px)
            pos["mark"] = px
            cut = pos["cut"]
            held = today - int(pos["entry_ord"])
            kind = None
            if "max_pain_exit" not in off and cut is not None and px < float(cut):
                kind = "max_pain"
            else:
                mfe = float(pos["peak"]) / float(pos["entry"]) - 1.0
                ret = px / float(pos["entry"]) - 1.0
                if (
                    "never_worked_exit" not in off
                    and held >= NEVER_WORKED_DAYS
                    and mfe < NEVER_WORKED_MFE
                    and ret < 0.0
                ):
                    kind = "never_worked"
            if kind is None:
                continue
            pnl = px - float(pos["entry"])
            risk = float(pos["planned"])
            if risk > 0.0:
                bucket["r"].append(pnl / risk)
                bucket["ret"].append(pnl / float(pos["entry"]))
                bucket["hold"].append(float(held))
                bucket["entry_ord"].append(int(pos["entry_ord"]))
                bucket["kinds"][kind] = int(bucket["kinds"].get(kind, 0)) + 1
            realized += pnl
            if "cut_cooldown" not in off:
                cooldown[sym] = today + CUT_COOLDOWN_DAYS
            closed.append(sym)
        for sym in closed:
            positions.pop(sym, None)
        groups: dict[str, list[tuple[float, str, int]]] = {key: [] for key in ARCHETYPE_ORDER}
        codes = _conviction_codes(study, day, off, min_bars)
        adv_col = study.adv_incl[:, day]
        for raw_sym in np.flatnonzero(codes):
            sym_i = int(raw_sym)
            archetype = _ARCH_NAME[int(codes[sym_i])]
            adv = float(adv_col[sym_i])
            if not math.isfinite(adv):
                adv = 0.0
            groups[archetype].append((adv, study.symbols[sym_i], sym_i))
        for rows in groups.values():
            rows.sort(key=lambda item: (-item[0], item[1]))
        selected: list[tuple[float, str, int]] = []
        while len(selected) < cap:
            added = False
            for archetype in ARCHETYPE_ORDER:
                rows = groups[archetype]
                if rows and len(selected) < cap:
                    selected.append(rows.pop(0))
                    added = True
            if not added:
                break
        running_enters = "running_story" in off
        for _adv, _symbol, sym in selected:
            if sym in positions:
                continue
            if "cut_cooldown" not in off and today <= int(cooldown[sym]):
                continue
            code = int(codes[sym])
            if code == _RUNNING and not running_enters:
                continue
            archetype = _ARCH_NAME[code]
            entry = float(study.close[sym, day])
            pain = _ARCH_PAIN[archetype]
            cut = paper_cut_price(entry, pain)
            if cut is None:
                continue
            planned = entry - float(cut)
            if planned <= 0.0:
                continue
            positions[sym] = {
                "entry": entry,
                "entry_ord": today,
                "cut": float(cut),
                "planned": planned,
                "peak": entry,
                "mark": entry,
                "shares": 1,
                "realized": 0.0,
            }
            bucket["n_entries"] += 1
        unreal_d = 0.0
        unreal_r = 0.0
        for pos in positions.values():
            pnl_open = float(pos["mark"]) - float(pos["entry"])
            unreal_d += pnl_open
            unreal_r += pnl_open / float(pos["planned"])
        equity[day] = realized + unreal_d
        r_equity[day] = unreal_r + _realized_r(bucket)
    open_r: list[float] = []
    open_entry: list[int] = []
    for pos in positions.values():
        risk = float(pos["planned"])
        if risk > 0.0:
            open_r.append((float(pos["mark"]) - float(pos["entry"])) / risk)
            open_entry.append(int(pos["entry_ord"]))
    return _finish(bucket, equity, r_equity, open_r, open_entry)


def _realized_r(bucket: dict[str, Any]) -> float:
    return float(sum(bucket["r"])) if bucket["r"] else 0.0


def simulate_swing(
    study: StudyData,
    disabled: frozenset[str] | set[str] = frozenset(),
    *,
    variant: str = "full",
    compare_to: str = "full",
) -> PathStats:
    """Replay the swing book. Entries only on calendar Fridays. Exits walk every session."""
    off = set(disabled)
    cap = 10**9 if "name_cap" in off else int(S_MAX_NAMES)
    min_bars = 81 if "min_bars" in off else int(S_MIN_BARS)
    spec = _base_spec(off)
    stop_kw = swing_stop_kwargs(off)
    n_sym, n_days = study.close.shape
    friday_set = set(int(i) for i in study.friday_idx)
    friday_slot = {int(day): slot for slot, day in enumerate(study.friday_idx)}
    positions: dict[int, dict[str, Any]] = {}
    bucket = _new_stats(variant, frozenset(off), compare_to=compare_to)
    realized = 0.0
    equity = np.zeros(n_days, dtype=np.float64)
    r_equity = np.zeros(n_days, dtype=np.float64)
    ord_days = study.calendar_ord
    for day in range(n_days):
        today = int(ord_days[day])
        exited: set[int] = set()
        closed: list[int] = []
        for sym, pos in positions.items():
            if day <= int(pos["entry_day"]) or not study.traded[sym, day]:
                continue
            px = round(float(study.close[sym, day]), 2)
            if px <= 0.0:
                continue
            pos["best"] = max(float(pos["best"]), px)
            pos["mark"] = px
            sma = float(study.sma21[sym, day])
            held = today - int(pos["entry_ord"])
            shares = int(pos["shares"])
            kind = None
            if px <= float(pos["stop"]):
                kind = KIND_STOPPED
            elif shares == SHARES and "partial_2r" not in off and px >= float(pos["t2"]):
                part_pnl = px - float(pos["entry"])
                pos["realized"] = float(pos["realized"]) + part_pnl
                realized += part_pnl
                pos["shares"] = SHARES - 1
                continue
            elif shares < SHARES and "sma21_trail" not in off and math.isfinite(sma) and px < sma:
                kind = KIND_TRAILED
            elif (
                shares == SHARES
                and "time_stop" not in off
                and held >= TIME_STOP_DAYS
                and float(pos["best"]) < float(pos["t1"])
            ):
                kind = KIND_TIME
            if kind is None:
                continue
            rest = int(pos["shares"]) * (px - float(pos["entry"]))
            realized += rest
            pnl = float(pos["realized"]) + rest
            risk = float(pos["planned"])
            if risk > 0.0:
                bucket["r"].append(pnl / risk)
                bucket["ret"].append(pnl / (float(pos["entry"]) * SHARES))
                bucket["hold"].append(float(held))
                bucket["entry_ord"].append(int(pos["entry_ord"]))
                bucket["kinds"][kind] = int(bucket["kinds"].get(kind, 0)) + 1
            exited.add(sym)
            closed.append(sym)
        for sym in closed:
            positions.pop(sym, None)
        if day in friday_set:
            slot = friday_slot[day]
            top: set[int] = set()
            scored: set[int] = set()
            if "sector_strength" not in off or "sector_map" not in off:
                scored_ids = top_sector_ids(study.etf_r63[:, day], study.etf_r126[:, day], study.etf_symbols)
                # top_sector_ids already drops unscored ETFs. Rebuild scored set.
                for idx in range(len(study.etf_symbols)):
                    a = float(study.etf_r63[idx, day])
                    b = float(study.etf_r126[idx, day])
                    if math.isfinite(a) or math.isfinite(b):
                        scored.add(idx)
                top = scored_ids
            ranked: list[tuple[float, float, str, int, dict[str, Any]]] = []
            for sym in range(n_sym):
                if sym in positions or sym in exited or not study.traded[sym, day]:
                    continue
                if int(study.bars[sym, day]) < min_bars:
                    continue
                raw_close = float(study.close[sym, day])
                if not math.isfinite(raw_close) or raw_close <= 0.0:
                    continue
                if "price_floor" not in off and raw_close < float(S_MIN_PRICE):
                    continue
                adv = float(study.fri_adv_excl[sym, slot])
                if "liquidity" not in off and (not math.isfinite(adv) or adv < float(S_MIN_ADV)):
                    continue
                sector = int(study.sector_id[sym])
                if "sector_map" not in off:
                    if sector < 0 or sector not in scored:
                        continue
                    if "sector_strength" not in off and sector not in top:
                        continue
                off_high = float(study.off_high[sym, day])
                if "near_high" not in off and (
                    not math.isfinite(off_high) or off_high < -float(DEFAULT_NEAR_HIGH_PCT) - 1e-12
                ):
                    continue
                if "above_sma" not in off and not (study.above50[sym, day] and study.above200[sym, day]):
                    continue
                if "sma_rising" not in off and not (study.rise50[sym, day] and study.rise200[sym, day]):
                    continue
                span = float(study.base_range[sym, slot, spec])
                if not math.isfinite(span):
                    continue
                if "tight_base" not in off and span > float(DEFAULT_MAX_BASE_RANGE) + 1e-12:
                    continue
                base_high = float(study.base_high[sym, slot, spec])
                base_low = float(study.base_low[sym, slot, spec])
                if "above_base" not in off and not raw_close > base_high:
                    continue
                vol = float(study.fri_volume[sym, slot])
                vol_avg = float(study.fri_vol_avg[sym, slot])
                if "volume_multiple" not in off:
                    if (
                        not math.isfinite(vol_avg)
                        or vol_avg <= 0.0
                        or vol + 1e-9 < float(DEFAULT_VOLUME_MULTIPLE) * vol_avg
                    ):
                        continue
                relative = float(study.r126[sym, day])
                if not math.isfinite(relative):
                    continue
                decision = stop_for_base(raw_close, base_low, **stop_kw)
                if not decision.get("ok"):
                    continue
                ranked.append(
                    (
                        span,
                        -relative,
                        study.symbols[sym],
                        sym,
                        decision,
                    )
                )
            ranked.sort(key=lambda item: (item[0], item[1], item[2]))
            opened = 0
            for _span, _neg_rs, _symbol, sym, decision in ranked:
                if opened >= cap:
                    break
                entry = float(decision["entry"])
                stop = float(decision["stop_price"])
                planned = (entry - stop) * SHARES
                if planned <= 0.0:
                    continue
                positions[sym] = {
                    "entry": entry,
                    "entry_ord": today,
                    "entry_day": day,
                    "stop": stop,
                    "t1": float(decision["target_1r"]),
                    "t2": float(decision["target_2r"]),
                    "planned": planned,
                    "shares": SHARES,
                    "realized": 0.0,
                    "best": entry,
                    "mark": entry,
                }
                opened += 1
                bucket["n_entries"] += 1
        unreal_d, unreal_r = _mark_swing(positions)
        equity[day] = realized + unreal_d
        r_equity[day] = unreal_r + _realized_r(bucket)
    open_r = []
    open_entry = []
    for pos in positions.values():
        pnl = float(pos["realized"]) + int(pos["shares"]) * (float(pos["mark"]) - float(pos["entry"]))
        risk = float(pos["planned"])
        if risk > 0.0:
            open_r.append(pnl / risk)
            open_entry.append(int(pos["entry_ord"]))
    return _finish(bucket, equity, r_equity, open_r, open_entry)


def _mark_swing(positions: dict[int, dict[str, Any]]) -> tuple[float, float]:
    dollars = 0.0
    r_sum = 0.0
    for pos in positions.values():
        pnl = float(pos["realized"]) + int(pos["shares"]) * (float(pos["mark"]) - float(pos["entry"]))
        dollars += pnl
        risk = float(pos["planned"])
        if risk > 0.0:
            r_sum += pnl / risk
    return dollars, r_sum


def loo_variants(book: str) -> list[tuple[str, frozenset[str]]]:
    gates = GATES[book]
    out: list[tuple[str, frozenset[str]]] = [("full", frozenset())]
    for gate in gates:
        out.append((f"no_{gate.id}", frozenset({gate.id})))
    return out


def top_moving_gates(rows: list[dict[str, Any]], *, k: int = 3) -> list[str]:
    """Gates whose removal moves marked mean R the most, among samples of at least 30 entries."""

    def _count(row: dict[str, Any]) -> int:
        if row.get("n_marked") is not None:
            return int(row["n_marked"])
        return int(row.get("n_closed") or 0)

    full = next((row for row in rows if row["variant"] == "full"), None)
    if full is None or _count(full) < THIN_TRADES:
        return []
    scored: list[tuple[float, str]] = []
    for row in rows:
        disabled = list(row.get("disabled") or [])
        if len(disabled) != 1 or row.get("compare_to") not in {None, "full", "bare"}:
            continue
        if str(row["variant"]).startswith("no_") and _count(row) >= THIN_TRADES and row.get("delta_mean_r") is not None:
            scored.append((abs(float(row["delta_mean_r"])), disabled[0]))
    scored.sort(key=lambda item: (-item[0], item[1]))
    picked: list[str] = []
    for _delta, gate in scored:
        if gate not in picked:
            picked.append(gate)
        if len(picked) >= k:
            break
    return picked


def followup_variants(book: str, gates: list[str]) -> list[tuple[str, frozenset[str], str]]:
    """Pairwise removals versus the full book, and leave-one-in versus the bare book.

    Leave-one-in keeps the exits and the 252-bar floor. It turns the other
    discretionary entry gates off. A setup gate, when one is in the list,
    is the only setup branch left on.
    """
    out: list[tuple[str, frozenset[str], str]] = []
    bare = set(BARE_OFF[book])
    setups = set(SETUP_GATES[book])
    if bare:
        out.append(("bare", frozenset(bare), "bare"))
    for i, left in enumerate(gates):
        for right in gates[i + 1 :]:
            out.append((f"no_{left}_and_{right}", frozenset({left, right}), "full"))
        if left in BARE_OFF[book] or left in setups:
            disabled = set(bare)
            disabled.discard(left)
            if left in setups:
                disabled |= setups - {left}
            out.append((f"only_{left}", frozenset(disabled), "bare"))
    return out


def run_variants(
    study: StudyData,
    book: str,
    variants: list[tuple[str, frozenset[str]] | tuple[str, frozenset[str], str]],
    *,
    n_boot: int = BOOT_DRAWS,
    seed: int = BOOT_SEED,
    baselines: dict[str, PathStats] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, PathStats]]:
    """Simulate each variant and attach a bootstrap interval versus its baseline.

    ``baselines`` may already hold a full or bare path so a follow-up pass does
    not replay it. Names in that map are not simulated again.
    """
    if book == "conviction":
        runner = simulate_conviction
    elif book == "swing":
        runner = simulate_swing
    else:
        raise ValueError(book)
    stats: dict[str, PathStats] = dict(baselines or {})
    order: list[str] = []
    for item in variants:
        if len(item) == 2:
            name, disabled = item[0], item[1]
            compare_to = "full"
        else:
            name, disabled, compare_to = item[0], item[1], item[2]
        order.append(name)
        if name in stats:
            continue
        stats[name] = runner(study, disabled, variant=name, compare_to=compare_to)
    rows = []
    for name in order:
        path = stats[name]
        baseline = None if path.compare_to == name else stats.get(path.compare_to)
        rows.append(path.row(baseline, n_boot=n_boot, seed=seed))
    return rows, stats


def era_mean_r(stats: PathStats, *, edges: tuple[int, ...] = (2000, 2010, 2020, 2030)) -> list[dict[str, Any]]:
    """Marked mean R of the full book split by entry year. Descriptive only."""
    marked = stats.marked_r()
    if stats.entry_ord.size == 0 and stats.open_entry_ord.size == 0:
        return []
    ords = (
        stats.entry_ord if stats.open_entry_ord.size == 0 else np.concatenate((stats.entry_ord, stats.open_entry_ord))
    )
    if ords.size != marked.size:
        ords = stats.entry_ord
        marked = stats.r
    years = pd.to_datetime(ords.astype("int64"), unit="D", origin="unix").year.to_numpy()
    out = []
    for left, right in zip(edges, edges[1:]):
        mask = (years >= left) & (years < right)
        sample = marked[mask]
        out.append(
            {
                "era": f"{left}-{right - 1}",
                "n_closed": int(sample.size),
                "mean_r": None if sample.size == 0 else float(sample.mean()),
                "win_rate": None if sample.size == 0 else float(np.mean(sample > 0.0)),
                "thin": bool(sample.size < THIN_TRADES),
            }
        )
    return out


def _fmt(value: Any, digits: int = 3) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        if not math.isfinite(value):
            return "—"
        return f"{value:.{digits}f}"
    return str(value)


def _pct(value: Any) -> str:
    if value is None or not isinstance(value, float) or not math.isfinite(value):
        return "—"
    return f"{value * 100:.1f}%"


def _row_map(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(row.get("variant")): row for row in rows}


def _same_book(full: dict[str, Any], row: dict[str, Any]) -> bool:
    delta = row.get("delta_mean_r")
    if delta is None or abs(float(delta)) > 1e-4:
        return False
    return int(row.get("n_closed") or -1) == int(full.get("n_closed") or -2) and int(row.get("n_open") or -1) == int(
        full.get("n_open") or -2
    )


def _findings(payload: Mapping[str, Any]) -> list[str]:
    """Short reading of the tables. Numbers come from the payload."""
    lines = ["## Findings", ""]
    for book in ("conviction", "swing"):
        rows = _row_map(list(payload.get(book) or []))
        full = rows.get("full")
        if full is None:
            continue
        helpful = [name for name, row in rows.items() if row.get("reading") == "helps"]
        harmful = [name for name, row in rows.items() if row.get("reading") == "harmful"]
        inert = [name for name, row in rows.items() if name.startswith("no_") and _same_book(full, row)]
        lines.append(
            f"{book.title()}: {full.get('n_closed')} closed, {full.get('n_open')} still open, "
            f"closed win rate {_pct(full.get('win_rate'))}, closed mean R {_fmt(full.get('mean_r'))}, "
            f"marked mean R {_fmt(full.get('marked_mean_r'))}, median marked R {_fmt(full.get('median_marked_r'))}."
        )
        lines.append(
            "Removal rows whose marked-mean interval excludes zero: "
            + (
                ", ".join(f"{name} ({rows[name].get('reading')})" for name in helpful + harmful)
                if helpful or harmful
                else "none."
            )
        )
        lines.append("Gates that do not change the trade list: " + (", ".join(inert) if inert else "none."))
        lines.append("")
    lines.append(
        "A marked mean far above the median is a few large open marks, not the typical entry. "
        "Conviction's closed win rate stays at zero because a winner is not closed until it falls back through the original max-pain cut."
    )
    return lines


def render_report(payload: Mapping[str, Any]) -> str:
    """Markdown report. Numbers come only from ``payload``."""
    meta = dict(payload.get("meta") or {})
    lines = [
        "# Paper book filter ablation",
        "",
        "Historical replay of the locked conviction book and the locked swing book.",
        "One gate is removed at a time. The live rule files, order path, and sizing code are unchanged.",
        "",
        f"- Calendar: {meta.get('calendar_start')} through {meta.get('calendar_end')} ({meta.get('sessions')} sessions, {meta.get('fridays')} Fridays).",
        f"- Universe: {meta.get('symbols')} current S&P 1500 names, {meta.get('with_bars')} with usable bars, {meta.get('with_sector')} with a Wikipedia GICS sector ETF.",
        f"- Prices: {meta.get('price_source')}.",
        f"- Membership file: {meta.get('membership')}.",
        "",
        "## Gates that are not in these books",
        "",
        "The locked spec has no fundamentals check, no earnings-distance rule, and no SPY regime gate.",
        "Swing rank uses the stock's own 126-day return. This study does not search a SPY-relative price rule.",
        "Earnings text on a conviction alert is a display line, not a filter.",
        "",
        "## How a cell was judged",
        "",
        "R is P/L divided by planned risk (entry-to-stop times opening shares: 1 for conviction, 3 for swing).",
        "A swing partial is one trade. Closed mean R uses only names the book's own exit has flattened.",
        "The conviction exit closes a loser at max pain or at the 60-day 'never worked' cut.",
        "A name that stays above that original cut is still open, so the closed-trade win rate cannot show those gains.",
        "Marked mean R gives every entry one number: the closed R, or the last mark if it is still open.",
        "The delta, the 95% block-bootstrap interval, and the helpful / harmful reading use marked mean R.",
        "Win rate in the table is the closed-trade win rate. Marked win rate counts an open gain as a win.",
        "Median hold is calendar days for closed trades only. Max drawdown marks every open name every session,",
        "and the running peak starts at 0.",
        "The interval is a circular block bootstrap of mean(variant) minus mean(baseline), block length about sqrt(n),",
        f"{payload.get('n_boot', BOOT_DRAWS)} draws, seed {payload.get('seed', BOOT_SEED)}.",
        f"A difference with fewer than {THIN_TRADES} entries on either side is thin and is not called helpful or harmful.",
        "On a removal, helpful means the book without that gate has a lower marked mean and the interval sits entirely below zero.",
        "Harmful means the book without that gate has a higher marked mean and the interval sits entirely above zero.",
        "On a leave-one-in row the same words are about the gate versus the bare book: helpful means adding it back raised marked mean R.",
        "Anything else, including an interval that crosses zero, is unclear.",
        "",
        *_findings(payload),
        "",
    ]
    for book in ("conviction", "swing"):
        lines.append(f"## {book.title()} book")
        lines.append("")
        lines.append(_gate_blurb(book))
        lines.append("")
        lines.extend(_table(list(payload.get(book) or []), baseline_label="full"))
        lines.append("")
        full_row = next((row for row in list(payload.get(book) or []) if row.get("variant") == "full"), None)
        if full_row is not None:
            lines.append(
                f"Full-book median marked R is {_fmt(full_row.get('median_marked_r'))}. "
                f"Median closed R is {_fmt(full_row.get('median_closed_r'))}. "
                "A mean far from the median is a few large marks, not a typical trade."
            )
            lines.append("")
        eras = list((payload.get("eras") or {}).get(book) or [])
        if eras:
            lines.append("Full book by entry year, marked R, not a tuned split:")
            lines.append("")
            for era in eras:
                lines.append(
                    f"- {era['era']}: n={era['n_closed']}, mean R={_fmt(era['mean_r'])}, win rate={_pct(era['win_rate'])}"
                    + (" (thin)" if era.get("thin") else "")
                )
            lines.append("")
    lines.append("## Pairs and leave-one-in")
    lines.append("")
    lines.append(
        "The two or three gates whose removal moved marked mean R the most, among samples of at least 30 entries, are checked in pairs (versus the full book) and one at a time on a bare book (versus that bare book)."
    )
    lines.append(
        "The bare book turns the discretionary entry gates off and leaves the setup branches, the exits, and the 252-bar floor on."
    )
    lines.append("A leave-one-in setup keeps only that branch.")
    lines.append("")
    for book in ("conviction", "swing"):
        focus = list((payload.get("focus") or {}).get(book) or [])
        lines.append(f"### {book.title()}")
        lines.append("")
        lines.append("Gates: " + (", ".join(focus) if focus else "none cleared the 30-close bar."))
        lines.append("")
        lines.extend(_table(list((payload.get("followups") or {}).get(book) or []), baseline_label="baseline"))
        lines.append("")
    lines.append("## Bias that remains")
    lines.append("")
    bias = list(payload.get("bias") or [])
    if not bias:
        bias = ["Not stated."]
    for item in bias:
        lines.append(f"- {item}")
    lines.append("")
    lines.append("## What this does not change")
    lines.append("")
    lines.append(str(payload.get("ledger_note") or "No promotion ledger entry was written."))
    lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _gate_blurb(book: str) -> str:
    lines = ["Gates removed, one at a time:", ""]
    for gate in GATES[book]:
        lines.append(f"- `{gate.id}` ({gate.kind}): {gate.description}")
    return "\n".join(lines)


def _table(rows: list[dict[str, Any]], *, baseline_label: str) -> list[str]:
    header = (
        "| Variant | Closed | Open | Thin | Closed win | Closed mean R | Marked mean R | Avg closed return | "
        "Median hold | Max DD $ | Max DD R | Delta marked R | 95% CI | Reading |"
    )
    sep = "|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|"
    body = [header, sep]
    for row in rows:
        low = row.get("delta_ci_low")
        high = row.get("delta_ci_high")
        ci = "—" if low is None or high is None else f"[{_fmt(low)}, {_fmt(high)}]"
        delta = "—" if row.get("variant") in {"full", "bare"} else _fmt(row.get("delta_mean_r"))
        if row.get("variant") in {"full", "bare"}:
            ci = "—"
        body.append(
            "| {variant} | {n} | {opens} | {thin} | {win} | {exp} | {marked} | {ret} | {hold} | {dd} | {ddr} | {delta} | {ci} | {reading} |".format(
                variant=row.get("variant"),
                n=row.get("n_closed"),
                opens=row.get("n_open"),
                thin="yes" if row.get("thin") else "no",
                win=_pct(row.get("win_rate")),
                exp=_fmt(row.get("expectancy_r")),
                marked=_fmt(row.get("marked_mean_r")),
                ret=_pct(row.get("mean_return")),
                hold=_fmt(row.get("median_hold_days"), 1),
                dd=_fmt(row.get("max_dd_dollars"), 0),
                ddr=_fmt(row.get("max_dd_r"), 2),
                delta=delta,
                ci=ci,
                reading=row.get("reading"),
            )
        )
    if len(body) == 2:
        body.append(f"| — | 0 | 0 | yes | — | — | — | — | — | — | — | — | — | no {baseline_label} rows |")
    return body
