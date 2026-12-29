"""Load daily bars from the local price cache, then yfinance. Never invents prices."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pandas as pd

from core.trading_os.paths import SKILL_DIR

LOG = logging.getLogger(__name__)

THEME_TICKERS = {
    "tokenization": ["ICE", "COIN", "CRCL", "FIGR", "SECZ", "TW"],
    "cybersecurity": ["NET", "DDOG", "AKAM", "FFIV", "DT", "CRWD", "PANW", "ZS"],
    "defense": ["ITA", "LMT", "RTX", "NOC", "GD", "LHX", "HII"],
    "government_news": ["ITA", "XLI", "XLE", "XLF"],
}


def _unique_dirs(paths: list[Path]) -> list[Path]:
    seen: set[str] = set()
    out: list[Path] = []
    for path in paths:
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        out.append(path)
    return out


def _using_default_skill_dir(skill_dir: Path | None) -> bool:
    if skill_dir is None:
        return True
    try:
        return Path(skill_dir).resolve() == SKILL_DIR.resolve()
    except OSError:
        return Path(skill_dir) == SKILL_DIR


def cache_dirs(skill_dir: Path | None = None) -> list[Path]:
    root = skill_dir or SKILL_DIR
    dirs: list[Path] = []
    env = (os.getenv("BACKTEST_PRICE_CACHE_DIR") or "").strip()
    if env:
        dirs.append(Path(env))
    dirs.extend(
        [
            root / "validation_artifacts" / "price_cache",
            root / "research" / "cache",
            root / ".price_cache",
            root / "price_cache",
        ]
    )
    if _using_default_skill_dir(skill_dir):
        dirs.append(SKILL_DIR.parent / "price_cache")
    return _unique_dirs(dirs)


def _compact_layout_dirs(base: Path) -> list[Path]:
    """Root plus the nightly refresh layout (`eod/`, `eod_extra/`)."""
    return [base, base / "eod", base / "eod_extra"]


def compact_dirs(skill_dir: Path | None = None) -> list[Path]:
    """EODHD/Schwab compact daily-bar folders written by the nightly refresh."""
    root = skill_dir or SKILL_DIR
    dirs: list[Path] = []
    env = (os.getenv("EODHD_COMPACT_DIR") or "").strip()
    if env:
        dirs.extend(_compact_layout_dirs(Path(env)))
    dirs.extend(_compact_layout_dirs(root / "data" / "eodhd" / "compact"))
    if _using_default_skill_dir(skill_dir):
        dirs.extend(_compact_layout_dirs(SKILL_DIR.parent / "data" / "eodhd" / "compact"))
    return _unique_dirs(dirs)


def _read_bar_file(path: Path) -> pd.DataFrame | None:
    try:
        if path.suffix.lower() == ".parquet":
            frame = pd.read_parquet(path)
        else:
            frame = pd.read_csv(path)
        if frame is not None and not frame.empty:
            return frame
    except Exception as exc:
        LOG.warning("Could not read %s: %s", path, exc)
    return None


def load_cached(ticker: str, skill_dir: Path | None = None) -> pd.DataFrame | None:
    symbol = ticker.upper()
    for folder in cache_dirs(skill_dir):
        for name in (f"{symbol}.parquet", f"{symbol}.csv", f"{symbol.lower()}.csv"):
            path = folder / name
            if not path.is_file():
                continue
            frame = _read_bar_file(path)
            if frame is not None:
                return frame
    return None


def load_compact(ticker: str, skill_dir: Path | None = None) -> pd.DataFrame | None:
    """Read compact daily bars. Missing files return None. Never fetches."""
    symbol = ticker.upper()
    names = (
        f"{symbol}.parquet",
        f"{symbol}.csv",
        f"{symbol}.US.parquet",
        f"{symbol}.US.csv",
    )
    for folder in compact_dirs(skill_dir):
        for name in names:
            path = folder / name
            if not path.is_file():
                continue
            frame = _read_bar_file(path)
            if frame is not None:
                return frame
    return None


def load_yfinance(ticker: str, start: str, end: str) -> pd.DataFrame | None:
    try:
        import yfinance as yf
    except Exception:
        return None
    try:
        frame = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=False)
    except Exception as exc:
        LOG.warning("yfinance failed for %s: %s", ticker, exc)
        return None
    if frame is None or frame.empty:
        return None
    if isinstance(frame.columns, pd.MultiIndex):
        frame.columns = [str(col[0]).lower() for col in frame.columns]
    else:
        frame.columns = [str(col).lower() for col in frame.columns]
    return frame


def load_theme_bars(
    theme: str,
    *,
    start: str,
    end: str,
    skill_dir: Path | None = None,
    smoke: bool = False,
) -> dict[str, pd.DataFrame]:
    from core.trading_os.sam_replay import synthetic_bars

    tickers = THEME_TICKERS.get(theme, THEME_TICKERS["tokenization"])
    out: dict[str, pd.DataFrame] = {}
    if smoke:
        for i, ticker in enumerate(tickers):
            out[ticker] = synthetic_bars(ticker, days=420, seed=7 + i)
        return out
    for ticker in tickers:
        frame = load_cached(ticker, skill_dir)
        if frame is None:
            frame = load_yfinance(ticker, start, end)
        if frame is not None and not frame.empty:
            out[ticker] = frame
    return out
