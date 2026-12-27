"""Sync refreshed compact daily bars into an existing price_cache.

Never invents prices. Only updates tickers that already have a cache file.
Overlap closes must agree before a write. Flagged mismatch tickers are skipped.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from _io_utils import _atomic_replace

LOG = logging.getLogger(__name__)

OHLCV = ("open", "high", "low", "close", "volume")
MISMATCH_FILENAME = ".mismatch_tickers.json"
OVERLAP_REL_TOL = 0.001
OVERLAP_ABS_TOL = 0.02


def mismatch_path(cache_dir: Path) -> Path:
    return Path(cache_dir) / MISMATCH_FILENAME


def load_mismatch_tickers(cache_dir: Path) -> set[str]:
    path = mismatch_path(cache_dir)
    if not path.is_file():
        return set()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        LOG.warning("Could not read mismatch tickers %s: %s", path, exc)
        return set()
    raw = payload.get("tickers") if isinstance(payload, dict) else payload
    if not isinstance(raw, list):
        return set()
    return {str(item).strip().upper() for item in raw if str(item).strip()}


def save_mismatch_tickers(cache_dir: Path, tickers: set[str]) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = mismatch_path(cache_dir)
    tmp = path.with_name(path.name + ".tmp")
    body = json.dumps({"tickers": sorted(tickers)}, indent=2) + "\n"
    tmp.write_text(body, encoding="utf-8")
    _atomic_replace(tmp, path)


def cache_file_for(cache_dir: Path, ticker: str) -> Path | None:
    symbol = ticker.upper()
    for name in (f"{symbol}.parquet", f"{symbol}.csv", f"{symbol.lower()}.csv"):
        path = cache_dir / name
        if path.is_file():
            return path
    return None


def compact_file_for(compact_dir: Path, ticker: str) -> Path | None:
    symbol = ticker.upper()
    for name in (
        f"{symbol}.parquet",
        f"{symbol}.csv",
        f"{symbol}.US.parquet",
        f"{symbol}.US.csv",
    ):
        path = compact_dir / name
        if path.is_file():
            return path
    return None


def read_ohlcv(path: Path) -> pd.DataFrame | None:
    try:
        if path.suffix.lower() == ".parquet":
            raw = pd.read_parquet(path)
        else:
            raw = pd.read_csv(path)
    except Exception as exc:
        LOG.warning("Unreadable bars %s: %s", path, exc)
        return None
    return normalize_ohlcv(raw)


def normalize_ohlcv(frame: pd.DataFrame | None) -> pd.DataFrame | None:
    if frame is None or frame.empty:
        return None
    work = frame.copy()
    work.columns = [str(col).strip().lower() for col in work.columns]
    if "date" in work.columns:
        work = work.set_index("date")
    elif "datetime" in work.columns:
        work = work.set_index("datetime")
    if any(col not in work.columns for col in OHLCV):
        return None
    out = work[list(OHLCV)].apply(pd.to_numeric, errors="coerce")
    try:
        idx = pd.to_datetime(out.index)
    except Exception:
        return None
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    out.index = pd.DatetimeIndex(idx).normalize()
    out.index.name = "date"
    out = out.dropna(subset=["close"])
    out = out.sort_index()
    out = out[~out.index.duplicated(keep="last")]
    if out.empty:
        return None
    return out


def overlap_closes_agree(left: pd.DataFrame, right: pd.DataFrame) -> bool:
    shared = left.index.intersection(right.index)
    if shared.empty:
        return False
    left_close = pd.to_numeric(left.loc[shared, "close"], errors="coerce")
    right_close = pd.to_numeric(right.loc[shared, "close"], errors="coerce")
    if left_close.isna().any() or right_close.isna().any():
        return False
    delta = (left_close - right_close).abs()
    scale = pd.concat([left_close.abs(), right_close.abs()], axis=1).max(axis=1).clip(lower=1.0)
    return bool(((delta <= OVERLAP_ABS_TOL) | (delta / scale <= OVERLAP_REL_TOL)).all())


def merge_cached_with_compact(cached: pd.DataFrame, compact: pd.DataFrame) -> pd.DataFrame:
    merged = pd.concat([cached, compact])
    merged = merged[~merged.index.duplicated(keep="last")].sort_index()
    merged.index.name = "date"
    return merged[list(OHLCV)]


def atomic_write_bars(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    out = frame.copy()
    out.index.name = "date"
    table = out.reset_index()
    try:
        if path.suffix.lower() == ".parquet":
            table.to_parquet(tmp, index=False)
        else:
            table.to_csv(tmp, index=False)
        _atomic_replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                LOG.warning("Could not remove temp bars file %s", tmp)


def list_cache_tickers(cache_dir: Path) -> list[str]:
    if not cache_dir.is_dir():
        return []
    tickers: set[str] = set()
    for path in cache_dir.iterdir():
        if path.suffix.lower() not in {".csv", ".parquet"}:
            continue
        stem = path.stem.upper()
        if stem.endswith(".US"):
            stem = stem[:-3]
        if stem:
            tickers.add(stem)
    return sorted(tickers)


def sync_compact_into_price_cache(
    compact_dir: Path,
    cache_dir: Path,
    *,
    dry_run: bool = False,
    tickers: list[str] | None = None,
) -> dict[str, Any]:
    """Copy newer compact bars into tickers already present in ``cache_dir``."""
    compact_dir = Path(compact_dir)
    cache_dir = Path(cache_dir)
    flagged = load_mismatch_tickers(cache_dir)
    wanted = [t.upper() for t in tickers] if tickers else list_cache_tickers(cache_dir)
    summary: dict[str, Any] = {
        "updated": [],
        "unchanged": [],
        "skipped_missing_compact": [],
        "skipped_mismatch": [],
        "skipped_no_overlap": [],
        "skipped_flagged": [],
        "dry_run": dry_run,
    }
    newly_flagged = set(flagged)
    for ticker in wanted:
        cache_path = cache_file_for(cache_dir, ticker)
        if cache_path is None:
            continue
        if ticker in flagged:
            summary["skipped_flagged"].append(ticker)
            continue
        compact_path = compact_file_for(compact_dir, ticker)
        if compact_path is None:
            summary["skipped_missing_compact"].append(ticker)
            continue
        cached = read_ohlcv(cache_path)
        compact = read_ohlcv(compact_path)
        if cached is None or compact is None:
            summary["skipped_missing_compact"].append(ticker)
            continue
        shared = cached.index.intersection(compact.index)
        if shared.empty:
            summary["skipped_no_overlap"].append(ticker)
            continue
        if not overlap_closes_agree(cached, compact):
            summary["skipped_mismatch"].append(ticker)
            newly_flagged.add(ticker)
            LOG.warning("Skipping price_cache sync for %s: overlap close mismatch", ticker)
            continue
        merged = merge_cached_with_compact(cached, compact)
        if merged.equals(cached[list(OHLCV)]):
            summary["unchanged"].append(ticker)
            continue
        if not dry_run:
            atomic_write_bars(cache_path, merged)
        summary["updated"].append(ticker)
    if not dry_run and newly_flagged != flagged:
        save_mismatch_tickers(cache_dir, newly_flagged)
    return summary
