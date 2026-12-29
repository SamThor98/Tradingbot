"""Compact daily bars live under eod/ and eod_extra/, not only the compact root."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from core.trading_os.bars import compact_dirs, load_compact


def _write_bar(path: Path, close: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"date": ["2026-12-24"], "close": [close]}).to_csv(path, index=False)


def test_compact_dirs_include_nightly_refresh_layout(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("EODHD_COMPACT_DIR", raising=False)
    dirs = [path.name for path in compact_dirs(tmp_path)]
    assert "compact" in dirs
    assert "eod" in dirs
    assert "eod_extra" in dirs


def test_load_compact_reads_eod_and_eod_extra(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("EODHD_COMPACT_DIR", raising=False)
    root = tmp_path / "data" / "eodhd" / "compact"
    _write_bar(root / "eod" / "AAPL.csv", 190.0)
    _write_bar(root / "eod_extra" / "SPY.csv", 500.0)
    aapl = load_compact("AAPL", skill_dir=tmp_path)
    spy = load_compact("SPY", skill_dir=tmp_path)
    assert aapl is not None and float(aapl["close"].iloc[0]) == 190.0
    assert spy is not None and float(spy["close"].iloc[0]) == 500.0
    assert load_compact("MISSING", skill_dir=tmp_path) is None


def test_load_compact_prefers_root_file_over_nested_layout(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("EODHD_COMPACT_DIR", raising=False)
    root = tmp_path / "data" / "eodhd" / "compact"
    _write_bar(root / "AAPL.csv", 1.0)
    _write_bar(root / "eod" / "AAPL.csv", 2.0)
    frame = load_compact("AAPL", skill_dir=tmp_path)
    assert frame is not None
    assert float(frame["close"].iloc[0]) == 1.0
