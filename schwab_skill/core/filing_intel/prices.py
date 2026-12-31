"""Read completed daily bars from local stores. Network fetch stays off by default.

Fallback order (first non-empty frame wins):

1. Fixture ``bars.csv`` when ``fixture_dir`` is set (tests / seed-demo).
2. Backtest price cache used by conviction paper (``BACKTEST_PRICE_CACHE_DIR``).
3. Dashboard / OS local bar cache (``validation_artifacts/price_cache``,
   ``research/cache``, ``.price_cache``, ``price_cache``).
4. Local EODHD compact files (``data/eodhd/compact`` and ``eod/``, ``eod_extra/``).
5. Local EODHD US-all compact files (``data/eodhd/us_all/compact``).
6. Optional network history only when ``FILING_INTEL_ALLOW_PRICE_FETCH`` is true.

``no_bars`` is reported only when every local source (and the optional fetch)
returns nothing.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pandas as pd

LOG = logging.getLogger(__name__)

PRICE_FALLBACK_ORDER = (
    "fixture",
    "backtest_price_cache",
    "dashboard_bar_cache",
    "eodhd_compact",
    "eodhd_us_all_compact",
    "optional_fetch",
)


def _normalize(frame: pd.DataFrame) -> pd.DataFrame:
    if frame is None or frame.empty:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    out = frame.copy()
    out.columns = [str(c).strip().lower() for c in out.columns]
    rename = {}
    if "adj close" in out.columns and "close" not in out.columns:
        rename["adj close"] = "close"
    if "adj_close" in out.columns and "close" not in out.columns:
        rename["adj_close"] = "close"
    if rename:
        out = out.rename(columns=rename)
    if "date" in out.columns:
        out["date"] = pd.to_datetime(out["date"])
        out = out.set_index("date")
    if not isinstance(out.index, pd.DatetimeIndex):
        out.index = pd.to_datetime(out.index)
    out = out.sort_index()
    for col in ("open", "high", "low", "close", "volume"):
        if col not in out.columns:
            out[col] = pd.NA
        out[col] = pd.to_numeric(out[col], errors="coerce")
    return out[["open", "high", "low", "close", "volume"]].dropna(subset=["close"])


def load_fixture_bars(ticker: str, fixture_dir: Path | None) -> pd.DataFrame | None:
    if fixture_dir is None:
        return None
    path = Path(fixture_dir) / ticker.upper() / "bars.csv"
    if not path.is_file():
        return None
    return _normalize(pd.read_csv(path))


def _skill_root(skill_dir: Path | None) -> Path:
    return Path(skill_dir) if skill_dir else Path(__file__).resolve().parents[2]


def _from_backtest_cache(skill_dir: Path, symbol: str) -> pd.DataFrame | None:
    try:
        from core.conviction_paper import _cached_daily_bars

        cached = _cached_daily_bars(skill_dir, symbol)
        if cached is not None and not cached.empty:
            return _normalize(cached)
    except Exception as exc:
        LOG.warning("Backtest price cache read failed for %s: %s", symbol, exc)
    return None


def _from_dashboard_cache(skill_dir: Path, symbol: str) -> pd.DataFrame | None:
    try:
        from core.trading_os.bars import load_cached

        cached = load_cached(symbol, skill_dir)
        if cached is not None and not cached.empty:
            return _normalize(cached)
    except Exception as exc:
        LOG.warning("Dashboard bar cache read failed for %s: %s", symbol, exc)
    return None


def _from_eodhd_compact(skill_dir: Path, symbol: str) -> pd.DataFrame | None:
    try:
        from core.trading_os.bars import load_compact

        cached = load_compact(symbol, skill_dir)
        if cached is not None and not cached.empty:
            return _normalize(cached)
    except Exception as exc:
        LOG.warning("EODHD compact read failed for %s: %s", symbol, exc)
    return None


def _from_eodhd_us_all(skill_dir: Path, symbol: str) -> pd.DataFrame | None:
    names = (
        f"{symbol}.parquet",
        f"{symbol}.csv",
        f"{symbol}.US.parquet",
        f"{symbol}.US.csv",
    )
    roots = [
        skill_dir / "data" / "eodhd" / "us_all" / "compact",
        skill_dir.parent / "data" / "eodhd" / "us_all" / "compact",
    ]
    for folder in roots:
        for name in names:
            path = folder / name
            if not path.is_file():
                continue
            try:
                frame = pd.read_parquet(path) if path.suffix.lower() == ".parquet" else pd.read_csv(path)
            except Exception as exc:
                LOG.warning("EODHD US-all read failed for %s: %s", path, exc)
                continue
            if frame is not None and not frame.empty:
                return _normalize(frame)
    return None


def _from_optional_fetch(skill_dir: Path, symbol: str) -> pd.DataFrame | None:
    try:
        from market_data import get_daily_history_with_meta

        hist, _meta = get_daily_history_with_meta(symbol, days=800, skill_dir=skill_dir)
        if hist is not None and not hist.empty:
            return _normalize(hist)
    except Exception as exc:
        LOG.warning("Optional price fetch failed for %s: %s", symbol, exc)
    return None


def load_daily_bars_with_source(
    ticker: str,
    *,
    skill_dir: Path | None = None,
    as_of: str | date | None = None,
    fixture_dir: Path | None = None,
    allow_fetch: bool | None = None,
) -> tuple[pd.DataFrame, str | None]:
    """Return bars and the source name, or an empty frame and None."""
    symbol = ticker.upper().strip()
    root = _skill_root(skill_dir)
    if allow_fetch is None:
        try:
            from config import get_filing_intel_allow_price_fetch

            allow_fetch = get_filing_intel_allow_price_fetch(root)
        except Exception:
            allow_fetch = False
    loaders: list[tuple[str, Callable[[], pd.DataFrame | None]]] = [
        ("fixture", lambda: load_fixture_bars(symbol, fixture_dir)),
        ("backtest_price_cache", lambda: _from_backtest_cache(root, symbol)),
        ("dashboard_bar_cache", lambda: _from_dashboard_cache(root, symbol)),
        ("eodhd_compact", lambda: _from_eodhd_compact(root, symbol)),
        ("eodhd_us_all_compact", lambda: _from_eodhd_us_all(root, symbol)),
    ]
    if allow_fetch:
        loaders.append(("optional_fetch", lambda: _from_optional_fetch(root, symbol)))
    frame: pd.DataFrame | None = None
    source: str | None = None
    for name, loader in loaders:
        try:
            candidate = loader()
        except Exception as exc:
            LOG.warning("Price source %s failed for %s: %s", name, symbol, exc)
            candidate = None
        if candidate is None or getattr(candidate, "empty", True):
            continue
        frame = candidate
        source = name
        break
    if frame is None:
        frame = pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
        source = None
    if as_of is not None and not frame.empty:
        cutoff = pd.Timestamp(as_of)
        frame = frame[frame.index <= cutoff]
        if frame.empty:
            source = None
    return frame, source


def load_daily_bars(
    ticker: str,
    *,
    skill_dir: Path | None = None,
    as_of: str | date | None = None,
    fixture_dir: Path | None = None,
    allow_fetch: bool | None = None,
) -> pd.DataFrame:
    frame, _source = load_daily_bars_with_source(
        ticker,
        skill_dir=skill_dir,
        as_of=as_of,
        fixture_dir=fixture_dir,
        allow_fetch=allow_fetch,
    )
    return frame


def last_completed_close(bars: pd.DataFrame) -> tuple[float | None, str | None]:
    if bars is None or bars.empty:
        return None, None
    last = bars.iloc[-1]
    stamp = bars.index[-1]
    day = stamp.date().isoformat() if hasattr(stamp, "date") else str(stamp)[:10]
    return float(last["close"]), day


def adv50_usd(bars: pd.DataFrame) -> float | None:
    if bars is None or len(bars) < 50:
        return None
    window = bars.iloc[-50:]
    values = window["close"] * window["volume"]
    if values.isna().all():
        return None
    return float(values.mean())


def completed_sessions(bars: pd.DataFrame, as_of: str | None = None) -> pd.DataFrame:
    if bars is None or bars.empty:
        return bars
    if as_of:
        return bars[bars.index <= pd.Timestamp(as_of)]
    return bars
