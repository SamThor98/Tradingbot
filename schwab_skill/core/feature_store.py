"""Read the partitioned universe feature store.

This is the research parquet reader used by Ticker Hub and Signal Lab. It is
separate from the operational SQL logger in ``feature_store.py``. Missing
stores fail closed with a ``no data yet`` payload. Forward-return labels stay
behind an explicit research-only flag.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from core.universe_features import (
    FEATURE_COLUMNS,
    LABEL_COLUMNS,
    SCHEMA_VERSION,
    feature_partition_path,
    label_partition_path,
    latest_row_payload,
)

LOG = logging.getLogger(__name__)

DEFAULT_STORE_DIR = Path(r"D:\TradingBot_w6_precompute_out")
NO_DATA_MESSAGE = "no data yet"
SKILL_DIR = Path(__file__).resolve().parents[1]


def feature_store_dir(override: str | Path | None = None) -> Path:
    if override is not None and str(override).strip():
        return Path(override)
    try:
        from config import get_feature_store_dir

        configured = get_feature_store_dir(SKILL_DIR).strip()
        if configured:
            return Path(configured)
    except Exception as exc:
        LOG.warning("Feature store dir getter failed: %s", exc)
    env = (os.getenv("FEATURE_STORE_DIR") or "").strip()
    if env:
        return Path(env)
    return DEFAULT_STORE_DIR


def _manifest_path(store_dir: Path) -> Path:
    return Path(store_dir) / "manifest.json"


def _load_manifest(store_dir: Path) -> dict[str, Any]:
    path = _manifest_path(store_dir)
    if not path.is_file():
        return {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        LOG.warning("Feature store manifest unreadable: %s", exc)
        return {}
    return loaded if isinstance(loaded, dict) else {}


def store_status(store_dir: str | Path | None = None) -> dict[str, Any]:
    root = feature_store_dir(store_dir)
    features_root = root / "features"
    if not root.is_dir() or not features_root.is_dir():
        return {
            "status": "no_data",
            "as_of": None,
            "source": None,
            "schema_version": SCHEMA_VERSION,
            "store_dir": str(root),
            "ticker_count": 0,
            "message": NO_DATA_MESSAGE,
        }
    manifest = _load_manifest(root)
    ticker_count = manifest.get("ticker_count")
    if not isinstance(ticker_count, int) or ticker_count <= 0:
        ticker_count = _count_partitions(features_root)
    if ticker_count <= 0:
        return {
            "status": "no_data",
            "as_of": manifest.get("as_of"),
            "source": manifest.get("source") or SCHEMA_VERSION,
            "schema_version": manifest.get("schema_version") or SCHEMA_VERSION,
            "store_dir": str(root),
            "ticker_count": 0,
            "message": NO_DATA_MESSAGE,
        }
    return {
        "status": "ready",
        "as_of": manifest.get("as_of"),
        "source": manifest.get("source") or SCHEMA_VERSION,
        "schema_version": manifest.get("schema_version") or SCHEMA_VERSION,
        "store_dir": str(root),
        "ticker_count": ticker_count,
        "bar_dir": manifest.get("bar_dir"),
        "message": None,
        "research_labels": "labels/ partitions are research-only forward returns",
    }


def _count_partitions(features_root: Path) -> int:
    count = 0
    try:
        for child in features_root.iterdir():
            if child.is_dir() and child.name.startswith("ticker="):
                count += 1
    except OSError as exc:
        LOG.warning("Could not count feature partitions: %s", exc)
    return count


def list_tickers(store_dir: str | Path | None = None) -> list[str]:
    root = feature_store_dir(store_dir)
    index_path = root / "tickers.json"
    if index_path.is_file():
        try:
            loaded = json.loads(index_path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                return [str(item).strip().upper() for item in loaded if str(item).strip()]
        except Exception as exc:
            LOG.warning("Feature store ticker index unreadable: %s", exc)
    features_root = root / "features"
    if not features_root.is_dir():
        return []
    names: list[str] = []
    for child in features_root.iterdir():
        if not child.is_dir() or not child.name.startswith("ticker="):
            continue
        ticker = child.name.split("=", 1)[1].strip().upper()
        if ticker and (child / "part.parquet").is_file():
            names.append(ticker)
    return sorted(names)


def _read_partition(path: Path, columns: Iterable[str] | None = None) -> pd.DataFrame:
    if not path.is_file():
        return pd.DataFrame()
    try:
        frame = pd.read_parquet(path)
    except Exception as exc:
        LOG.warning("Could not read feature partition %s: %s", path, exc)
        return pd.DataFrame()
    if columns:
        keep = [col for col in columns if col in frame.columns]
        frame = frame[keep]
    return frame


def _filter_as_of(frame: pd.DataFrame, as_of: str | None) -> pd.DataFrame:
    if frame is None or frame.empty or not as_of or "date" not in frame.columns:
        return frame
    cutoff = str(as_of)[:10]
    dates = frame["date"].astype(str).str.slice(0, 10)
    return frame.loc[dates <= cutoff].copy()


def read_features(
    ticker: str,
    *,
    as_of: str | None = None,
    columns: Iterable[str] | None = None,
    store_dir: str | Path | None = None,
) -> pd.DataFrame:
    root = feature_store_dir(store_dir)
    frame = _read_partition(feature_partition_path(root, ticker), columns=columns)
    return _filter_as_of(frame, as_of)


def read_labels(
    ticker: str,
    *,
    as_of: str | None = None,
    store_dir: str | Path | None = None,
    research_only: bool = False,
) -> pd.DataFrame:
    """Return forward-return labels. Callers must pass ``research_only=True``."""
    if not research_only:
        raise ValueError("Forward-return labels are research-only; pass research_only=True")
    root = feature_store_dir(store_dir)
    frame = _read_partition(label_partition_path(root, ticker), columns=LABEL_COLUMNS)
    return _filter_as_of(frame, as_of)


def latest_features(
    ticker: str,
    *,
    as_of: str | None = None,
    store_dir: str | Path | None = None,
) -> dict[str, Any] | None:
    frame = read_features(ticker, as_of=as_of, store_dir=store_dir)
    return latest_row_payload(frame)


def _no_data(ticker: str, store_dir: Path, message: str = NO_DATA_MESSAGE) -> dict[str, Any]:
    return {
        "status": "no_data",
        "ticker": ticker,
        "as_of": None,
        "source": None,
        "schema_version": SCHEMA_VERSION,
        "store_dir": str(store_dir),
        "features": None,
        "message": message,
    }


def ticker_hub_snapshot(
    ticker: str,
    *,
    as_of: str | None = None,
    store_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Latest PIT feature row for Ticker Hub. Never includes forward returns."""
    symbol = str(ticker or "").strip().upper()
    root = feature_store_dir(store_dir)
    if not symbol:
        return _no_data(symbol, root, "ticker is required")
    if not feature_partition_path(root, symbol).is_file():
        return _no_data(symbol, root)
    row = latest_features(symbol, as_of=as_of, store_dir=root)
    if row is None:
        return _no_data(symbol, root)
    return {
        "status": "ready",
        "ticker": symbol,
        "as_of": row.get("date") or row.get("as_of"),
        "source": row.get("source") or SCHEMA_VERSION,
        "schema_version": SCHEMA_VERSION,
        "store_dir": str(root),
        "bar_source": row.get("bar_source"),
        "features": row,
        "message": None,
        "forward_returns": None,
        "forward_returns_note": "Forward returns are research-only and are not served on the ticker hub snapshot.",
    }


def signal_lab_panel(
    tickers: Iterable[str] | None = None,
    *,
    start: str | None = None,
    end: str | None = None,
    columns: Iterable[str] | None = None,
    include_research_labels: bool = False,
    store_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Feature panel for Signal Lab. Labels require ``include_research_labels=True``."""
    root = feature_store_dir(store_dir)
    status = store_status(root)
    if status["status"] != "ready":
        return {
            "status": "no_data",
            "as_of": None,
            "source": None,
            "schema_version": SCHEMA_VERSION,
            "store_dir": str(root),
            "rows": 0,
            "frame": pd.DataFrame(columns=list(FEATURE_COLUMNS)),
            "message": NO_DATA_MESSAGE,
            "research_only_labels": False,
        }
    wanted = [str(t).strip().upper() for t in (tickers or list_tickers(root)) if str(t).strip()]
    frames: list[pd.DataFrame] = []
    for symbol in wanted:
        feat = read_features(symbol, as_of=end, columns=columns, store_dir=root)
        if feat.empty:
            continue
        if start:
            feat = feat.loc[feat["date"].astype(str).str.slice(0, 10) >= str(start)[:10]]
        if include_research_labels:
            labels = read_labels(symbol, as_of=end, store_dir=root, research_only=True)
            if start and not labels.empty:
                labels = labels.loc[labels["date"].astype(str).str.slice(0, 10) >= str(start)[:10]]
            if not labels.empty:
                feat = feat.merge(
                    labels[["ticker", "date", "fwd_ret_5", "fwd_ret_20", "fwd_ret_60", "research_only", "label_note"]],
                    on=["ticker", "date"],
                    how="left",
                )
        frames.append(feat)
    panel = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    as_of = None
    if not panel.empty and "date" in panel.columns:
        as_of = str(panel["date"].astype(str).max())[:10]
    return {
        "status": "ready" if not panel.empty else "no_data",
        "as_of": as_of,
        "source": SCHEMA_VERSION,
        "schema_version": SCHEMA_VERSION,
        "store_dir": str(root),
        "rows": int(len(panel)),
        "frame": panel,
        "message": None if not panel.empty else NO_DATA_MESSAGE,
        "research_only_labels": bool(include_research_labels),
        "label_note": (
            "Forward returns are research-only labels joined for Signal Lab studies."
            if include_research_labels
            else "Forward returns omitted. Pass include_research_labels=True for research studies."
        ),
    }
