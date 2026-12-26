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


def cache_dirs(skill_dir: Path | None = None) -> list[Path]:
    root = skill_dir or SKILL_DIR
    dirs = []
    env = (os.getenv("BACKTEST_PRICE_CACHE_DIR") or "").strip()
    if env:
        dirs.append(Path(env))
    dirs.extend(
        [
            root / "validation_artifacts" / "price_cache",
            root / "research" / "cache",
            root / ".price_cache",
        ]
    )
    return dirs


def load_cached(ticker: str, skill_dir: Path | None = None) -> pd.DataFrame | None:
    symbol = ticker.upper()
    for folder in cache_dirs(skill_dir):
        for name in (f"{symbol}.parquet", f"{symbol}.csv", f"{symbol.lower()}.csv"):
            path = folder / name
            if not path.is_file():
                continue
            try:
                if path.suffix == ".parquet":
                    frame = pd.read_parquet(path)
                else:
                    frame = pd.read_csv(path)
                if not frame.empty:
                    return frame
            except Exception as exc:
                LOG.warning("Could not read %s: %s", path, exc)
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
