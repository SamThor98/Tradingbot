"""Weekly bars resampled from daily OHLCV, plus a 10-week SMA.

One daily frame in, one weekly frame out. Callers that already fetched
daily history should pass that frame here instead of requesting weekly
bars from the broker.
"""

from __future__ import annotations

import pandas as pd

from core.horizon_strategies import resample_weekly

WEEKLY_SMA_WEEKS = 10
# Three years of weekly bars, plus the ten weeks the first SMA needs.
WEEKLY_HISTORY_CALENDAR_DAYS = 3 * 365 + WEEKLY_SMA_WEEKS * 7


def with_sma(df: pd.DataFrame, *, window: int = WEEKLY_SMA_WEEKS) -> pd.DataFrame:
    """Resample completed weeks and attach ``sma_10w`` on close.

    The first ``window - 1`` rows have a missing SMA. An empty or unusable
    daily frame returns an empty weekly frame with the SMA column present.
    """
    weekly = resample_weekly(df)
    if weekly.empty:
        empty = pd.DataFrame(columns=["open", "high", "low", "close", "volume", "sma_10w"])
        return empty
    out = weekly.copy()
    out["sma_10w"] = out["close"].astype(float).rolling(int(window), min_periods=int(window)).mean()
    return out
