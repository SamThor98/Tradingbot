"""Limited carry-forward for research feature panels.

The old helper copied the last finite value across every later empty session.
New runs carry at most ``CARRY_LIMIT_SESSIONS`` trading sessions and leave the
rest missing. ``legacy=True`` is the old unlimited fill.
"""

from __future__ import annotations

from typing import Any

import numpy as np

CARRY_LIMIT_SESSIONS = 3


def carry_feature(
    values: np.ndarray,
    *,
    legacy: bool = False,
    max_sessions: int = CARRY_LIMIT_SESSIONS,
) -> tuple[np.ndarray, np.ndarray]:
    """Return ``(filled, age_sessions)``.

    ``age_sessions`` is 0 on a real print and 1..N on a carried print.
    A session left missing stays NaN in both arrays.
    ``legacy=True`` fills every later empty session, which is the previous behavior.
    """
    out = np.array(values, dtype=np.float64, copy=True)
    age = np.full(out.shape, np.nan, dtype=np.float64)
    last = np.nan
    gap = 0
    seen = False
    limit = max(0, int(max_sessions))
    for i, value in enumerate(out):
        if np.isfinite(value):
            last = float(value)
            seen = True
            gap = 0
            age[i] = 0.0
            continue
        if not seen:
            continue
        gap += 1
        if legacy or gap <= limit:
            out[i] = last
            age[i] = float(gap)
    return out, age


def carry_summary(
    filled: np.ndarray,
    age: np.ndarray,
    *,
    legacy: bool,
    unlimited: np.ndarray | None = None,
) -> dict[str, Any]:
    """Counts for one feature panel. ``expired`` is cells the old fill would have kept."""
    age_arr = np.asarray(age, dtype=np.float64)
    filled_arr = np.asarray(filled, dtype=np.float64)
    fresh = int(np.sum(age_arr == 0.0))
    carried = int(np.sum(np.isfinite(age_arr) & (age_arr > 0.0)))
    expired = 0
    if unlimited is not None:
        old = np.asarray(unlimited, dtype=np.float64)
        expired = int(np.sum(np.isfinite(old) & ~np.isfinite(filled_arr)))
    return {
        "legacy_ffill": bool(legacy),
        "max_carry_sessions": None if legacy else CARRY_LIMIT_SESSIONS,
        "fresh": fresh,
        "carried": carried,
        "left_missing": int(np.sum(~np.isfinite(filled_arr))),
        "expired_vs_unlimited": expired,
    }
