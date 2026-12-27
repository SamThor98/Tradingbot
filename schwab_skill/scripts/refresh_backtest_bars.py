#!/usr/bin/env python3
"""Refresh Schwab daily bars into compact storage and sync existing price_cache files.

Nightly job. Read-only market data. Never places orders.

Writes ``data/eodhd/compact/{TICKER}.parquet``. When not ``--dry-run``, tickers
already present in ``price_cache`` are updated after an overlap-close check.
Mismatch tickers are flagged and skipped on later runs.

Usage (from schwab_skill/):
  python scripts/refresh_backtest_bars.py
  python scripts/refresh_backtest_bars.py --dry-run
  python scripts/refresh_backtest_bars.py --sync-only
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any, Callable

import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SKILL_DIR.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from core.price_cache_sync import (  # noqa: E402
    atomic_write_bars,
    compact_file_for,
    merge_cached_with_compact,
    normalize_ohlcv,
    read_ohlcv,
    sync_compact_into_price_cache,
)
from logger_setup import get_logger, setup_logging  # noqa: E402

LOG = get_logger(__name__)
WATCH_TICKERS = ("SPY", "QQQ", "IWM")
FetchFn = Callable[[str], pd.DataFrame]


def default_compact_dir() -> Path:
    return REPO_ROOT / "data" / "eodhd" / "compact"


def default_price_cache_dir() -> Path:
    from backtest import resolve_price_cache_dir
    from config import get_backtest_price_cache_dir

    resolved = resolve_price_cache_dir(get_backtest_price_cache_dir(SKILL_DIR), SKILL_DIR)
    if resolved is not None:
        return resolved
    repo_cache = REPO_ROOT / "price_cache"
    if repo_cache.is_dir():
        return repo_cache
    return SKILL_DIR / "validation_artifacts" / "price_cache"


def discover_tickers(compact_dir: Path, extra: list[str] | None = None) -> list[str]:
    found: set[str] = {t.upper() for t in WATCH_TICKERS}
    if extra:
        found.update(t.strip().upper() for t in extra if t.strip())
    if compact_dir.is_dir():
        for path in compact_dir.iterdir():
            if path.suffix.lower() not in {".csv", ".parquet"}:
                continue
            stem = path.stem.upper()
            if stem.endswith(".US"):
                stem = stem[:-3]
            if stem:
                found.add(stem)
    return sorted(found)


def fetch_schwab_daily(ticker: str, *, days: int, skill_dir: Path) -> pd.DataFrame:
    """Fetch Schwab daily bars. Refuse Yahoo fallback so compact stays Schwab-sourced."""
    from market_data import get_daily_history_with_meta
    from schwab_auth import DualSchwabAuth

    auth = DualSchwabAuth(skill_dir=skill_dir)
    frame, meta = get_daily_history_with_meta(
        ticker,
        days=days,
        auth=auth,
        skill_dir=skill_dir,
        extended_history=True,
    )
    provider = str((meta or {}).get("provider") or "")
    if (meta or {}).get("used_fallback") or provider != "schwab":
        reason = (meta or {}).get("fallback_reason") or provider or "unknown"
        raise RuntimeError(f"Schwab daily bars unavailable for {ticker}: {reason}")
    normalized = normalize_ohlcv(frame)
    if normalized is None:
        raise RuntimeError(f"Schwab returned no daily bars for {ticker}")
    return normalized


def merge_compact_frame(existing: pd.DataFrame | None, fresh: pd.DataFrame) -> pd.DataFrame:
    if existing is None or existing.empty:
        out = fresh.copy()
        out.index.name = "date"
        return out
    return merge_cached_with_compact(existing, fresh)


def refresh_compact_ticker(
    ticker: str,
    compact_dir: Path,
    fetch: FetchFn,
    *,
    dry_run: bool,
) -> dict[str, Any]:
    symbol = ticker.upper()
    fresh = fetch(symbol)
    existing_path = compact_file_for(compact_dir, symbol)
    existing = read_ohlcv(existing_path) if existing_path is not None else None
    merged = merge_compact_frame(existing, fresh)
    dest = existing_path or (compact_dir / f"{symbol}.parquet")
    last = merged.index[-1].date().isoformat() if not merged.empty else None
    changed = existing is None or not merged.equals(existing)
    if changed and not dry_run:
        atomic_write_bars(dest, merged)
    return {
        "ticker": symbol,
        "path": str(dest),
        "rows": int(len(merged)),
        "last_bar_date": last,
        "changed": changed,
        "dry_run": dry_run,
    }


def run_refresh(
    *,
    compact_dir: Path,
    cache_dir: Path | None,
    tickers: list[str],
    fetch: FetchFn,
    dry_run: bool,
    sync_price_cache: bool,
    sync_only: bool,
) -> dict[str, Any]:
    compact_dir = Path(compact_dir)
    refreshed: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    if not sync_only:
        if not dry_run:
            compact_dir.mkdir(parents=True, exist_ok=True)
        for ticker in tickers:
            try:
                refreshed.append(refresh_compact_ticker(ticker, compact_dir, fetch, dry_run=dry_run))
            except Exception as exc:
                LOG.warning("Compact refresh failed for %s: %s", ticker, exc)
                errors.append({"ticker": ticker, "error": str(exc)[:180]})
    sync_summary = None
    if sync_price_cache and cache_dir is not None:
        sync_summary = sync_compact_into_price_cache(
            compact_dir,
            Path(cache_dir),
            dry_run=dry_run,
        )
    return {
        "compact_dir": str(compact_dir),
        "price_cache_dir": str(cache_dir) if cache_dir is not None else None,
        "refreshed": refreshed,
        "errors": errors,
        "sync": sync_summary,
        "dry_run": dry_run,
        "places_orders": False,
    }


def _parse_tickers(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    return [part.strip().upper() for part in raw.split(",") if part.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compact-dir", type=Path, default=None)
    parser.add_argument("--price-cache-dir", type=Path, default=None)
    parser.add_argument(
        "--tickers", default=None, help="Comma-separated tickers. Default: compact files plus SPY/QQQ/IWM"
    )
    parser.add_argument("--days", type=int, default=40, help="Schwab lookback window in calendar days")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--sync-only", action="store_true", help="Skip Schwab fetch; only sync compact into price_cache"
    )
    parser.add_argument("--no-sync-price-cache", action="store_true")
    args = parser.parse_args(argv)

    setup_logging()
    logging.getLogger("urllib3").setLevel(logging.WARNING)

    compact_dir = Path(args.compact_dir) if args.compact_dir else default_compact_dir()
    cache_dir = Path(args.price_cache_dir) if args.price_cache_dir else default_price_cache_dir()
    requested = _parse_tickers(args.tickers)
    tickers = requested or discover_tickers(compact_dir)

    def _fetch(ticker: str) -> pd.DataFrame:
        return fetch_schwab_daily(ticker, days=max(5, int(args.days)), skill_dir=SKILL_DIR)

    result = run_refresh(
        compact_dir=compact_dir,
        cache_dir=None if args.no_sync_price_cache else cache_dir,
        tickers=tickers,
        fetch=_fetch,
        dry_run=bool(args.dry_run),
        sync_price_cache=not args.no_sync_price_cache,
        sync_only=bool(args.sync_only),
    )
    LOG.info(
        "Bar refresh compact=%s updated_cache=%s errors=%s dry_run=%s",
        len(result["refreshed"]),
        len((result.get("sync") or {}).get("updated") or []),
        len(result["errors"]),
        result["dry_run"],
    )
    if result["errors"] and not result["refreshed"] and not args.sync_only:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
