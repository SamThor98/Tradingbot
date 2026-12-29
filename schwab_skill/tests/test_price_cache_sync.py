"""Compact-to-price_cache sync and nightly bar refresh helpers."""

from __future__ import annotations

import importlib.util
import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from core.price_cache_sync import (
    load_mismatch_tickers,
    read_ohlcv,
    sync_compact_into_price_cache,
)


def _bars(start: date, days: int, *, start_px: float = 100.0, step: float = 0.5) -> pd.DataFrame:
    rows = []
    price = start_px
    day = start
    written = 0
    while written < days:
        if day.weekday() < 5:
            rows.append(
                {
                    "date": day.isoformat(),
                    "open": price,
                    "high": price + 1,
                    "low": price - 1,
                    "close": price,
                    "volume": 1_000_000,
                }
            )
            price += step
            written += 1
        day += timedelta(days=1)
    return pd.DataFrame(rows)


def _write_csv(folder: Path, ticker: str, frame: pd.DataFrame) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{ticker}.csv"
    frame.to_csv(path, index=False)
    return path


def _load_refresh_module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "refresh_backtest_bars.py"
    spec = importlib.util.spec_from_file_location("refresh_backtest_bars", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_sync_appends_new_compact_bars_when_overlap_matches(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    cache = tmp_path / "cache"
    history = _bars(date(2026, 12, 1), 10)
    cached = history.iloc[:8].copy()
    _write_csv(compact, "SPY", history)
    cache_path = _write_csv(cache, "SPY", cached)

    summary = sync_compact_into_price_cache(compact, cache)
    assert summary["updated"] == ["SPY"]
    updated = read_ohlcv(cache_path)
    assert updated is not None
    assert updated.index[-1].date() == date(2026, 12, 14)
    assert not list(cache.glob("*.tmp"))


def test_sync_skips_overlap_mismatch_and_flags_ticker(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    cache = tmp_path / "cache"
    cached = _bars(date(2026, 12, 1), 8)
    compact_bars = cached.copy()
    compact_bars.loc[compact_bars.index[-1], "close"] = float(cached.iloc[-1]["close"]) * 1.05
    _write_csv(compact, "SPY", compact_bars)
    cache_path = _write_csv(cache, "SPY", cached)
    before = cache_path.read_text(encoding="utf-8")

    summary = sync_compact_into_price_cache(compact, cache)
    assert summary["skipped_mismatch"] == ["SPY"]
    assert cache_path.read_text(encoding="utf-8") == before
    assert "SPY" in load_mismatch_tickers(cache)

    again = sync_compact_into_price_cache(compact, cache)
    assert again["skipped_flagged"] == ["SPY"]


def test_sync_skips_preflagged_mismatch_tickers(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    cache = tmp_path / "cache"
    history = _bars(date(2026, 12, 1), 10)
    _write_csv(compact, "QQQ", history)
    cache_path = _write_csv(cache, "QQQ", history.iloc[:8].copy())
    (cache / ".mismatch_tickers.json").write_text(json.dumps({"tickers": ["QQQ"]}), encoding="utf-8")
    before = cache_path.read_text(encoding="utf-8")

    summary = sync_compact_into_price_cache(compact, cache)
    assert summary["skipped_flagged"] == ["QQQ"]
    assert cache_path.read_text(encoding="utf-8") == before


def test_sync_dry_run_does_not_write(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    cache = tmp_path / "cache"
    history = _bars(date(2026, 12, 1), 10)
    _write_csv(compact, "IWM", history)
    cache_path = _write_csv(cache, "IWM", history.iloc[:8].copy())
    before = cache_path.read_text(encoding="utf-8")

    summary = sync_compact_into_price_cache(compact, cache, dry_run=True)
    assert summary["updated"] == ["IWM"]
    assert summary["dry_run"] is True
    assert cache_path.read_text(encoding="utf-8") == before
    assert not (cache / ".mismatch_tickers.json").exists()


def test_sync_ignores_tickers_absent_from_price_cache(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    cache = tmp_path / "cache"
    cache.mkdir()
    _write_csv(compact, "SPY", _bars(date(2026, 12, 1), 5))

    summary = sync_compact_into_price_cache(compact, cache)
    assert summary["updated"] == []
    assert not (cache / "SPY.csv").exists()


def _schwab_frame(history: pd.DataFrame) -> pd.DataFrame:
    frame = history.copy()
    frame["date"] = pd.to_datetime(frame["date"])
    return frame.set_index("date")[["open", "high", "low", "close", "volume"]]


def test_refresh_appends_new_compact_bars(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module = _load_refresh_module()
    data_dir = tmp_path / "compact"
    (data_dir / "eod").mkdir(parents=True)
    history = _bars(date(2026, 12, 1), 10)
    stored = history.iloc[:8].copy()
    stored["date"] = pd.to_datetime(stored["date"])
    stored = stored.set_index("date")
    stored.index.name = "Date"
    stored["adjusted_close"] = stored["close"]
    module.write_atomic(stored, data_dir / "eod" / "SPY.parquet")
    schwab = _schwab_frame(history)
    monkeypatch.setattr(module, "fetch", lambda *args, **kwargs: (schwab, "SPY", None))

    result = module.process_ticker(
        "SPY",
        "etf",
        data_dir,
        None,
        date(2026, 12, 14),
        None,
        {},
        {},
        [],
        False,
    )
    assert result["status"] == "updated"
    assert result["new_bars"] == 2
    compact_frame = module.read_bars(data_dir / "eod" / "SPY.parquet")
    assert compact_frame.index[-1].date() == date(2026, 12, 14)


def test_refresh_dry_run_leaves_compact_untouched(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module = _load_refresh_module()
    data_dir = tmp_path / "compact"
    (data_dir / "eod").mkdir(parents=True)
    history = _bars(date(2026, 12, 1), 10)
    stored = history.iloc[:8].copy()
    stored["date"] = pd.to_datetime(stored["date"])
    stored = stored.set_index("date")
    stored.index.name = "Date"
    stored["adjusted_close"] = stored["close"]
    path = data_dir / "eod" / "SPY.parquet"
    module.write_atomic(stored, path)
    before = path.read_bytes()
    schwab = _schwab_frame(history)
    monkeypatch.setattr(module, "fetch", lambda *args, **kwargs: (schwab, "SPY", None))

    result = module.process_ticker(
        "SPY",
        "etf",
        data_dir,
        None,
        date(2026, 12, 14),
        None,
        {},
        {},
        [],
        True,
    )
    assert result["status"] == "updated"
    assert path.read_bytes() == before
