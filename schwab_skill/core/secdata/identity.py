"""Ticker to CIK identity from the SEC company tickers file."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .cache import read_json, write_json
from .client import TICKERS_URL, JsonFetcher, get_json
from .settings import cache_dir, offline, safe_cache_path


def tickers_path(skill_dir: Path | None = None) -> Path:
    return safe_cache_path(cache_dir(skill_dir), "tickers.json")


def load_ticker_index(
    skill_dir: Path | None = None,
    *,
    fetcher: JsonFetcher | None = None,
    allow_fetch: bool = True,
    force: bool = False,
) -> dict[str, dict[str, str]]:
    path = tickers_path(skill_dir)
    cached = read_json(path)
    rows = (cached or {}).get("tickers")
    fetched_at = float((cached or {}).get("fetched_at") or 0)
    if not force and isinstance(rows, dict) and rows and (time.time() - fetched_at) <= 24 * 3600:
        return _normalize_index(rows)
    if isinstance(rows, dict) and rows and (not allow_fetch or offline(skill_dir)):
        return _normalize_index(rows)
    if not allow_fetch or offline(skill_dir):
        return _normalize_index(rows) if isinstance(rows, dict) else {}
    raw = get_json(TICKERS_URL, fetcher=fetcher)
    index: dict[str, dict[str, str]] = {}
    for row in raw.values():
        if not isinstance(row, dict):
            continue
        ticker = str(row.get("ticker") or "").strip().upper()
        cik = str(row.get("cik_str") or "").strip()
        title = str(row.get("title") or "").strip()
        if ticker and cik:
            index[ticker] = {"cik": cik.zfill(10), "title": title, "ticker": ticker}
    write_json(path, {"fetched_at": time.time(), "tickers": index, "source": TICKERS_URL})
    return index


def _normalize_index(rows: dict[str, Any]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for key, value in rows.items():
        ticker = str(key).strip().upper()
        if isinstance(value, dict):
            cik = str(value.get("cik") or "").zfill(10)
            title = str(value.get("title") or "")
        else:
            cik = str(value).zfill(10)
            title = ""
        if ticker and cik.strip("0"):
            out[ticker] = {"cik": cik, "title": title, "ticker": ticker}
    return out


def lookup_identity(
    symbol: str,
    skill_dir: Path | None = None,
    *,
    fetcher: JsonFetcher | None = None,
    allow_fetch: bool = True,
    force: bool = False,
) -> dict[str, str] | None:
    ticker = str(symbol or "").strip().upper()
    index = load_ticker_index(skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force)
    return index.get(ticker)


def ticker_index_ready(
    skill_dir: Path | None = None,
    *,
    fetcher: JsonFetcher | None = None,
    allow_fetch: bool = True,
    force: bool = False,
) -> bool:
    return bool(load_ticker_index(skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force))
