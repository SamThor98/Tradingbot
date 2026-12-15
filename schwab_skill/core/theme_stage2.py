"""Read-only Stage 2 view for theme baskets and sector ETFs.

Each theme is priced as its single reference ETF, or as an equal-weighted
blend of resolved members. Sector rows use ``sector_strength.SECTOR_ETFS``.
The Stage 2 flag is ``stage_analysis.is_stage_2`` on that series. This module
does not change that check and does not place orders.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pandas as pd

from core.horizon_strategies import STAGE_A_DEFAULT_HISTORY_DAYS
from core.themes import PLACEHOLDER, load_themes, resolved_members
from sector_strength import SECTOR_ETFS
from stage_analysis import is_stage_2

LOG = logging.getLogger(__name__)

HISTORY_DAYS = STAGE_A_DEFAULT_HISTORY_DAYS
OHLCV = ("open", "high", "low", "close", "volume")

HistoryFor = Callable[[str], pd.DataFrame | None]


def equal_weight_ohlcv(frames: list[pd.DataFrame]) -> pd.DataFrame:
    """Mean of OHLCV on the dates every frame shares.

    One frame is returned unchanged. No shared dates yields an empty frame.
    """
    cleaned: list[pd.DataFrame] = []
    for frame in frames:
        if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
            return pd.DataFrame(columns=list(OHLCV))
        if any(column not in frame.columns for column in OHLCV):
            return pd.DataFrame(columns=list(OHLCV))
        part = frame.loc[:, list(OHLCV)].apply(pd.to_numeric, errors="coerce")
        part = part[~part.index.duplicated(keep="last")].sort_index().dropna(how="any")
        if part.empty:
            return pd.DataFrame(columns=list(OHLCV))
        cleaned.append(part)
    if not cleaned:
        return pd.DataFrame(columns=list(OHLCV))
    if len(cleaned) == 1:
        return cleaned[0]
    index = cleaned[0].index
    for part in cleaned[1:]:
        index = index.intersection(part.index)
    if len(index) == 0:
        return pd.DataFrame(columns=list(OHLCV))
    aligned = [part.loc[index] for part in cleaned]
    return sum(aligned[1:], aligned[0]) / float(len(aligned))


def _fetch_frame(history_for: HistoryFor, symbol: str) -> pd.DataFrame | None:
    try:
        frame = history_for(symbol)
    except Exception as exc:
        LOG.warning("Theme Stage 2 history failed for %s: %s", symbol, exc)
        return None
    if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
        return None
    return frame


def _stage2_reading(frame: pd.DataFrame | None, skill_dir: Path | None) -> dict[str, Any]:
    if frame is None or frame.empty:
        return {"stage2": None, "status": "unavailable"}
    try:
        flag = bool(is_stage_2(frame, skill_dir))
    except Exception as exc:
        LOG.warning("Theme Stage 2 check failed: %s", exc)
        return {"stage2": None, "status": "unavailable"}
    return {"stage2": flag, "status": "stage_2" if flag else "not_stage_2"}


def _basis(theme: dict[str, Any], symbols: list[str]) -> str:
    if theme.get("kind") == PLACEHOLDER:
        return "placeholder"
    if len(symbols) == 1 and symbols[0] in set(theme.get("reference_etfs") or []):
        return "reference_etf"
    if len(symbols) > 1:
        return "equal_weight"
    if len(symbols) == 1:
        return "member"
    return "none"


def _series_for(symbols: list[str], history_for: HistoryFor) -> pd.DataFrame | None:
    frames: list[pd.DataFrame] = []
    for symbol in symbols:
        frame = _fetch_frame(history_for, symbol)
        if frame is None:
            return None
        frames.append(frame)
    blended = equal_weight_ohlcv(frames)
    if blended.empty:
        return None
    return blended


def build_theme_stage2_view(
    history_for: HistoryFor,
    *,
    skill_dir: Path | None = None,
    sector_etfs: list[str] | None = None,
    catalog: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Stage 2 status for each theme and each sector ETF.

    ``history_for`` is called once per symbol. A missing frame is
    ``unavailable`` rather than a Stage 2 failure.
    """
    loaded = catalog if catalog is not None else load_themes(skill_dir)
    themes_out: list[dict[str, Any]] = []
    for theme in loaded.get("themes") or []:
        symbols = resolved_members(theme)
        unresolved = [
            str(member.get("symbol") or "").upper()
            for member in theme.get("members") or []
            if isinstance(member, dict) and member.get("unresolved")
        ]
        row: dict[str, Any] = {
            "id": theme.get("id"),
            "name": theme.get("name"),
            "kind": theme.get("kind"),
            "basis": _basis(theme, symbols),
            "symbols": symbols,
            "reference_etfs": list(theme.get("reference_etfs") or []),
            "unresolved": unresolved,
            "note": theme.get("note") or "",
            "stage2": None,
            "status": "placeholder" if theme.get("kind") == PLACEHOLDER else "unavailable",
        }
        if theme.get("kind") != PLACEHOLDER:
            reading = _stage2_reading(_series_for(symbols, history_for), skill_dir)
            row["stage2"] = reading["stage2"]
            row["status"] = reading["status"]
        themes_out.append(row)

    sectors_out: list[dict[str, Any]] = []
    universe = sector_etfs if sector_etfs is not None else list(SECTOR_ETFS)
    for symbol in sorted({str(item).strip().upper() for item in universe if str(item).strip()}):
        reading = _stage2_reading(_fetch_frame(history_for, symbol), skill_dir)
        sectors_out.append({"symbol": symbol, "stage2": reading["stage2"], "status": reading["status"]})

    return {
        "read_only": True,
        "history_days": HISTORY_DAYS,
        "themes": themes_out,
        "sectors": sectors_out,
    }
