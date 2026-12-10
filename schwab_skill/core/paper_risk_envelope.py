"""Paper-only risk envelope for the conviction and swing books.

The envelope sizes a suggested share count and can skip a new paper entry.
It does not rewrite a locked entry or exit signal, and it does not place,
size, or route an order. The honest ledger still marks the locked 1-share
conviction unit and the locked 3-share swing unit.

Kill switch (any one trips it; exits still run):

- SPY's last completed close is below its 50-day simple average, or
- QQQ's last completed close is below its 50-day simple average, or
- VIX's last completed close is above 30, or above 1.3 times its 20-day
  simple average.

Averages include that completed close. A missing series, a short window, or a
non-positive close trips the switch (fail closed). Share size is

    floor(equity * risk_fraction / per_share_risk)
    per_share_risk = max(entry - locked_stop, atr_multiple * ATR(14))

ATR is Wilder's average true range on the bars the paper job already holds.
Heat is the sum of still-open envelope risk dollars divided by equity, capped
at 6% (configurable only inside 5–6%). A name that does not fit, or that
sizes below one share, is skipped. The overlay does not pull a replacement
from outside the handful the locked ranker already chose.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Mapping

import numpy as np
import pandas as pd

REGIME_SYMBOLS = ("SPY", "QQQ", "VIX")
DEFAULT_ACCOUNT_EQUITY = 100_000.0
DEFAULT_RISK_FRACTION = 0.0075
DEFAULT_HEAT_CAP = 0.06
DEFAULT_ATR_WINDOW = 14
DEFAULT_ATR_MULTIPLE = 1.0
DEFAULT_SMA_WINDOW = 50
DEFAULT_VIX_AVG_WINDOW = 20
DEFAULT_VIX_SPIKE_MULTIPLE = 1.3
DEFAULT_VIX_SPIKE_LEVEL = 30.0
RISK_FRACTION_MIN = 0.005
RISK_FRACTION_MAX = 0.01
HEAT_CAP_MIN = 0.05
HEAT_CAP_MAX = 0.06


@dataclass(frozen=True)
class RiskEnvelopeSettings:
    """Tunables for the paper overlay. ``enabled`` false leaves the books alone."""

    enabled: bool = False
    account_equity: float = DEFAULT_ACCOUNT_EQUITY
    risk_fraction: float = DEFAULT_RISK_FRACTION
    heat_cap: float = DEFAULT_HEAT_CAP
    atr_window: int = DEFAULT_ATR_WINDOW
    atr_multiple: float = DEFAULT_ATR_MULTIPLE
    sma_window: int = DEFAULT_SMA_WINDOW
    vix_avg_window: int = DEFAULT_VIX_AVG_WINDOW
    vix_spike_multiple: float = DEFAULT_VIX_SPIKE_MULTIPLE
    vix_spike_level: float = DEFAULT_VIX_SPIKE_LEVEL

    def risk_dollars(self) -> float:
        return float(self.account_equity) * float(self.risk_fraction)


@dataclass(frozen=True)
class KillSwitchState:
    blocked: bool
    reason: str
    spy_below_sma: bool | None
    qqq_below_sma: bool | None
    vix_spike: bool | None
    vix_close: float | None
    vix_average: float | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "blocked": self.blocked,
            "reason": self.reason,
            "spy_below_sma": self.spy_below_sma,
            "qqq_below_sma": self.qqq_below_sma,
            "vix_spike": self.vix_spike,
            "vix_close": self.vix_close,
            "vix_average": self.vix_average,
        }


@dataclass(frozen=True)
class SizeDecision:
    accepted: bool
    reason: str
    shares: int
    risk_dollars: float
    per_share_risk: float
    atr: float | None
    heat_before: float
    heat_after: float
    line: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "accepted": self.accepted,
            "reason": self.reason,
            "shares": self.shares,
            "risk_dollars": self.risk_dollars,
            "per_share_risk": self.per_share_risk,
            "atr": self.atr,
            "heat_before": self.heat_before,
            "heat_after": self.heat_after,
            "line": self.line,
        }


def clamp_risk_fraction(value: float) -> float:
    if not math.isfinite(value):
        return DEFAULT_RISK_FRACTION
    return min(RISK_FRACTION_MAX, max(RISK_FRACTION_MIN, float(value)))


def clamp_heat_cap(value: float) -> float:
    if not math.isfinite(value):
        return DEFAULT_HEAT_CAP
    return min(HEAT_CAP_MAX, max(HEAT_CAP_MIN, float(value)))


def settings_from_config(skill_dir: Any = None) -> RiskEnvelopeSettings:
    """Read the paper envelope from config. Default is off."""
    from config import (
        get_paper_risk_account_equity,
        get_paper_risk_atr_multiple,
        get_paper_risk_atr_window,
        get_paper_risk_envelope_enabled,
        get_paper_risk_heat_cap,
        get_paper_risk_per_trade,
        get_paper_risk_sma_window,
        get_paper_risk_vix_avg_window,
        get_paper_risk_vix_spike_level,
        get_paper_risk_vix_spike_multiple,
    )

    return RiskEnvelopeSettings(
        enabled=get_paper_risk_envelope_enabled(skill_dir),
        account_equity=get_paper_risk_account_equity(skill_dir),
        risk_fraction=get_paper_risk_per_trade(skill_dir),
        heat_cap=get_paper_risk_heat_cap(skill_dir),
        atr_window=get_paper_risk_atr_window(skill_dir),
        atr_multiple=get_paper_risk_atr_multiple(skill_dir),
        sma_window=get_paper_risk_sma_window(skill_dir),
        vix_avg_window=get_paper_risk_vix_avg_window(skill_dir),
        vix_spike_level=get_paper_risk_vix_spike_level(skill_dir),
        vix_spike_multiple=get_paper_risk_vix_spike_multiple(skill_dir),
    )


def wilder_atr(high: np.ndarray, low: np.ndarray, close: np.ndarray, window: int) -> np.ndarray:
    """Wilder ATR. Index ``window`` is the simple average of the first ``window`` true ranges."""
    n = int(close.size)
    out = np.full(n, np.nan, dtype=np.float64)
    if window < 1 or n <= window:
        return out
    prev = np.empty(n, dtype=np.float64)
    prev[0] = close[0]
    prev[1:] = close[:-1]
    tr = np.maximum(high - low, np.maximum(np.abs(high - prev), np.abs(low - prev)))
    out[window] = float(np.mean(tr[1 : window + 1]))
    for i in range(window + 1, n):
        out[i] = (out[i - 1] * (window - 1) + tr[i]) / float(window)
    return out


def _asof_stamp(asof: date | datetime | pd.Timestamp | str) -> pd.Timestamp:
    if isinstance(asof, datetime):
        stamp = pd.Timestamp(asof.date())
    else:
        stamp = pd.Timestamp(asof)
    if stamp.tzinfo is not None:
        stamp = stamp.tz_convert("UTC").tz_localize(None)
    return stamp.normalize()


def _closes_through(frame: pd.DataFrame | None, asof: pd.Timestamp) -> np.ndarray | None:
    if frame is None or frame.empty or "close" not in frame.columns:
        return None
    idx = pd.DatetimeIndex(pd.to_datetime(frame.index, errors="coerce"))
    if idx.tz is not None:
        idx = idx.tz_convert("UTC").tz_localize(None)
    close = pd.to_numeric(frame["close"], errors="coerce").to_numpy(dtype=np.float64)
    mask = np.asarray(idx.normalize() <= asof) & np.isfinite(close) & (close > 0.0)
    if not np.any(mask):
        return None
    return close[mask]


def _below_sma(close: np.ndarray | None, window: int) -> bool | None:
    if close is None or close.size < window or window < 1:
        return None
    average = float(np.mean(close[-window:]))
    if not math.isfinite(average):
        return None
    return bool(float(close[-1]) < average)


def evaluate_kill_switch(
    frames: Mapping[str, pd.DataFrame] | None,
    asof: date | datetime | pd.Timestamp | str,
    settings: RiskEnvelopeSettings,
) -> KillSwitchState:
    """Block new entries when SPY, QQQ, or VIX trips the rule above."""
    stamp = _asof_stamp(asof)
    bars = frames or {}
    spy = _closes_through(bars.get("SPY"), stamp)
    qqq = _closes_through(bars.get("QQQ"), stamp)
    vix = _closes_through(bars.get("VIX"), stamp)
    spy_below = _below_sma(spy, settings.sma_window)
    qqq_below = _below_sma(qqq, settings.sma_window)
    vix_close = None if vix is None or vix.size < 1 else float(vix[-1])
    vix_average = None
    vix_spike: bool | None
    if vix is None or vix.size < settings.vix_avg_window or vix_close is None:
        vix_spike = None
    else:
        vix_average = float(np.mean(vix[-settings.vix_avg_window :]))
        vix_spike = bool(
            vix_close > float(settings.vix_spike_level)
            or (math.isfinite(vix_average) and vix_close > float(settings.vix_spike_multiple) * vix_average)
        )
    missing = spy_below is None or qqq_below is None or vix_spike is None
    if missing:
        return KillSwitchState(
            blocked=True,
            reason="regime_data_missing",
            spy_below_sma=spy_below,
            qqq_below_sma=qqq_below,
            vix_spike=vix_spike,
            vix_close=vix_close,
            vix_average=vix_average,
        )
    reasons: list[str] = []
    if spy_below:
        reasons.append("spy_below_sma50")
    if qqq_below:
        reasons.append("qqq_below_sma50")
    if vix_spike:
        reasons.append("vix_spike")
    if reasons:
        return KillSwitchState(
            blocked=True,
            reason="+".join(reasons),
            spy_below_sma=spy_below,
            qqq_below_sma=qqq_below,
            vix_spike=vix_spike,
            vix_close=vix_close,
            vix_average=vix_average,
        )
    return KillSwitchState(
        blocked=False,
        reason="clear",
        spy_below_sma=False,
        qqq_below_sma=False,
        vix_spike=False,
        vix_close=vix_close,
        vix_average=vix_average,
    )


def atr_asof(frame: pd.DataFrame | None, asof: date | datetime | pd.Timestamp | str, window: int) -> float | None:
    """Last Wilder ATR on or before ``asof``. None when the window is short."""
    if frame is None or frame.empty:
        return None
    needed = ("high", "low", "close")
    if any(col not in frame.columns for col in needed):
        return None
    stamp = _asof_stamp(asof)
    idx = pd.DatetimeIndex(pd.to_datetime(frame.index, errors="coerce"))
    if idx.tz is not None:
        idx = idx.tz_convert("UTC").tz_localize(None)
    view = frame.loc[idx.normalize() <= stamp]
    if view.shape[0] <= window:
        return None
    high = pd.to_numeric(view["high"], errors="coerce").to_numpy(dtype=np.float64)
    low = pd.to_numeric(view["low"], errors="coerce").to_numpy(dtype=np.float64)
    close = pd.to_numeric(view["close"], errors="coerce").to_numpy(dtype=np.float64)
    ok = np.isfinite(high) & np.isfinite(low) & np.isfinite(close)
    if int(np.sum(ok)) <= window:
        return None
    atr = wilder_atr(high[ok], low[ok], close[ok], window)
    last = float(atr[-1])
    if not math.isfinite(last) or last <= 0.0:
        return None
    return last


def _money(value: float) -> str:
    return f"${value:,.2f}"


def size_entry(
    *,
    entry: float,
    stop: float,
    atr: float | None,
    heat_dollars: float,
    settings: RiskEnvelopeSettings,
    kill: KillSwitchState,
) -> SizeDecision:
    """Suggest shares. Reject when the kill switch, heat cap, or ATR bars say so."""
    equity = float(settings.account_equity)
    heat_before = heat_dollars / equity if equity > 0.0 else 1.0
    budget = settings.risk_dollars()

    def reject(reason: str, *, shares: int = 0, per_share: float = 0.0, atr_value: float | None = atr) -> SizeDecision:
        line = (
            f"Paper risk envelope: skipped ({reason}). "
            f"Heat {heat_before:.2%} of {float(settings.heat_cap):.2%} cap. "
            f"Kill switch {'ON' if kill.blocked else 'off'}"
            + (f" ({kill.reason})" if kill.blocked else "")
            + ". Not an order. Not a size sent anywhere."
        )
        return SizeDecision(
            accepted=False,
            reason=reason,
            shares=shares,
            risk_dollars=0.0,
            per_share_risk=per_share,
            atr=atr_value,
            heat_before=heat_before,
            heat_after=heat_before,
            line=line,
        )

    if kill.blocked:
        return reject(kill.reason or "kill_switch")
    if not (equity > 0.0) or not math.isfinite(equity):
        return reject("account_equity_invalid")
    gap = float(entry) - float(stop)
    if not math.isfinite(gap) or gap <= 0.0:
        return reject("stop_not_below_entry")
    if atr is None or not math.isfinite(atr) or atr <= 0.0:
        return reject("atr_unavailable")
    per_share = max(gap, float(settings.atr_multiple) * float(atr))
    if not math.isfinite(per_share) or per_share <= 0.0:
        return reject("per_share_risk_invalid")
    shares = int(math.floor(budget / per_share))
    if shares < 1:
        return reject("size_below_one_share", per_share=per_share)
    added = shares * per_share
    heat_after_dollars = heat_dollars + added
    heat_after = heat_after_dollars / equity
    if heat_after > float(settings.heat_cap) + 1e-12:
        return reject("heat_cap", shares=shares, per_share=per_share)
    line = (
        f"Paper risk envelope: {shares} shares, risk {_money(added)} "
        f"({float(settings.risk_fraction):.2%} of {_money(equity)}), "
        f"ATR({int(settings.atr_window)}) {float(atr):.2f}, "
        f"heat {heat_after:.2%} of {float(settings.heat_cap):.2%} cap, "
        f"kill switch off. Not an order. Not a size sent anywhere."
    )
    return SizeDecision(
        accepted=True,
        reason="sized",
        shares=shares,
        risk_dollars=added,
        per_share_risk=per_share,
        atr=float(atr),
        heat_before=heat_before,
        heat_after=heat_after,
        line=line,
    )


def _legacy_heat_dollars(position: Mapping[str, Any], *, swing: bool) -> float:
    if position.get("closed_date"):
        return 0.0
    try:
        entry = float(position.get("entry_price"))
    except (TypeError, ValueError):
        return 0.0
    stop_key = "stop_price" if swing else "cut_price"
    try:
        stop = float(position.get(stop_key))
    except (TypeError, ValueError):
        return 0.0
    gap = entry - stop
    if not math.isfinite(gap) or gap <= 0.0:
        return 0.0
    if swing:
        try:
            remaining = int(position.get("shares_remaining") or 0)
        except (TypeError, ValueError):
            remaining = 0
        return max(0, remaining) * gap
    return gap


def position_heat_dollars(position: Mapping[str, Any], *, swing: bool) -> float:
    """Open risk dollars. Envelope metadata scales down after a swing partial."""
    if position.get("closed_date"):
        return 0.0
    env = position.get("risk_envelope")
    if isinstance(env, dict) and env.get("accepted"):
        try:
            full = float(env.get("risk_dollars") or 0.0)
        except (TypeError, ValueError):
            full = 0.0
        if not math.isfinite(full) or full <= 0.0:
            return _legacy_heat_dollars(position, swing=swing)
        if not swing:
            return full
        try:
            remaining = int(position.get("shares_remaining") or 0)
        except (TypeError, ValueError):
            remaining = 0
        return full * (max(0, remaining) / 3.0)
    return _legacy_heat_dollars(position, swing=swing)


def open_heat_dollars(positions: list[Mapping[str, Any]] | None, *, swing: bool) -> float:
    total = 0.0
    for pos in positions or []:
        if pos.get("closed_date"):
            continue
        if swing:
            try:
                remaining = int(pos.get("shares_remaining") or 0)
            except (TypeError, ValueError):
                remaining = 0
            if remaining <= 0:
                continue
        total += position_heat_dollars(pos, swing=swing)
    return total


def kill_switch_notice(kill: KillSwitchState, heat: float, settings: RiskEnvelopeSettings) -> str:
    state = "ON" if kill.blocked else "off"
    return (
        f"Paper risk envelope: kill switch {state} ({kill.reason}). "
        f"Heat {heat:.2%} of {float(settings.heat_cap):.2%} cap. "
        "New paper entries are blocked while it is on. Not an order."
    )
