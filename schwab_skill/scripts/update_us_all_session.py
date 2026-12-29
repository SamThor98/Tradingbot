#!/usr/bin/env python3
"""Append completed EODHD sessions to the local all-US bars and ETF cache (research only).

Reads EODHD_API_KEY from the environment. Does not print the key. A session is
appended only when the US bulk file has at least MIN_ROWS bars. Splits rescale
earlier bars. Research data only; no orders.

    python scripts/update_us_all_session.py --root ../data/eodhd/us_all --etf-cache ../data/eodhd/compact/eod_extra
"""

from __future__ import annotations

import argparse
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

MIN_ROWS = 20_000
ETFS = ["SPY", "QQQ", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY"]


def token() -> str:
    key = os.environ.get("EODHD_API_KEY", "").strip()
    if not key:
        raise SystemExit("EODHD_API_KEY is not set")
    return key


def get(path: str, params: dict) -> list | dict | None:
    query = dict(params)
    query["api_token"] = token()
    query["fmt"] = "json"
    resp = requests.get(f"https://eodhd.com/api{path}", params=query, timeout=90)
    if resp.status_code != 200:
        return None
    return resp.json()


def split_ratio(text: str) -> float | None:
    try:
        new, old = text.split("/")
        ratio = float(new) / float(old)
    except (ValueError, ZeroDivisionError):
        return None
    return ratio if ratio > 0 else None


def last_bar(path: Path) -> date | None:
    if not path.exists():
        return None
    frame = pd.read_parquet(path)
    if frame.empty:
        return None
    return pd.Timestamp(frame.index.max()).date()


def _footer_last_bar(path: Path) -> date | None:
    """Last bar date from parquet statistics, falling back to a full read."""
    import pyarrow.parquet as pq

    try:
        meta = pq.read_metadata(path)
        names = meta.schema.names
        col = next((i for i, n in enumerate(names) if n in ("Date", "date", "__index_level_0__")), None)
        if col is not None and meta.num_row_groups:
            highs = []
            for g in range(meta.num_row_groups):
                stats = meta.row_group(g).column(col).statistics
                if stats is None or not stats.has_min_max:
                    break
                highs.append(pd.Timestamp(stats.max))
            else:
                return max(highs).date()
    except Exception:
        pass
    return last_bar(path)


def us_all_end_date(compact: Path) -> date | None:
    """Latest session stored in the us_all compact bars."""
    from concurrent.futures import ThreadPoolExecutor

    paths = sorted(compact.glob("*.parquet"))
    if not paths:
        return None
    with ThreadPoolExecutor(max_workers=16) as pool:
        days = [d for d in pool.map(_footer_last_bar, paths) if d is not None]
    return max(days) if days else None


def append_bar(path: Path, row: dict, ratio: float | None) -> bool:
    frame = pd.read_parquet(path)
    frame.index = pd.to_datetime(frame.index)
    day = pd.Timestamp(row["date"])
    if day in frame.index:
        return False
    if ratio and ratio != 1.0:
        for col in ("open", "high", "low", "close"):
            if col in frame.columns:
                frame[col] = frame[col] / ratio
        if "volume" in frame.columns:
            frame["volume"] = frame["volume"] * ratio
    new = pd.DataFrame(
        [
            {
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": float(row["volume"]),
            }
        ],
        index=pd.DatetimeIndex([day], name=frame.index.name or "Date"),
    )
    out = pd.concat([frame, new]).sort_index()
    tmp = path.with_suffix(".parquet.tmp")
    out.to_parquet(tmp)
    tmp.replace(path)
    return True


def sessions_to_fetch(last: date, today: date) -> list[date]:
    days = []
    cursor = last + timedelta(days=1)
    while cursor <= today:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor += timedelta(days=1)
    return days


def _behind(path: Path, day: date) -> bool:
    """True when an existing cache file ends before ``day``."""
    end = last_bar(path)
    return end is not None and end < day


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--etf-cache", type=Path, required=True)
    parser.add_argument("--as-of", default=None, help="Last session to fetch. Defaults to today in Chicago.")
    args = parser.parse_args()
    chicago = datetime.now(ZoneInfo("America/Chicago"))
    today = date.fromisoformat(args.as_of) if args.as_of else chicago.date()
    # Before 18:30 Chicago the day's bulk file is often incomplete.
    if not args.as_of and (chicago.hour, chicago.minute) < (18, 30):
        today = today - timedelta(days=1)

    spy_last = last_bar(args.etf_cache / "SPY.parquet")
    if spy_last is None:
        raise SystemExit("SPY cache missing")
    compact = args.root / "compact"
    # The ETF cache is refreshed separately, so resume from the us_all bars.
    resume_from = us_all_end_date(compact)
    if resume_from is None:
        raise SystemExit(f"us_all bars missing in {compact}")
    wanted = sessions_to_fetch(resume_from, today)
    if not wanted:
        print("bars already current through", resume_from.isoformat())
        return

    appended_days = []
    for day in wanted:
        bulk = get("/eod-bulk-last-day/US", {"date": day.isoformat()})
        if not isinstance(bulk, list) or len(bulk) < MIN_ROWS:
            print("bulk not ready", day.isoformat(), 0 if not isinstance(bulk, list) else len(bulk))
            break
        splits_raw = get("/eod-bulk-last-day/US", {"date": day.isoformat(), "type": "splits"})
        splits = {}
        if isinstance(splits_raw, list):
            for item in splits_raw:
                ratio = split_ratio(str(item.get("split") or ""))
                if ratio:
                    splits[str(item.get("code") or "").upper()] = ratio
        by_code = {str(row.get("code") or "").upper(): row for row in bulk}
        n = 0
        for path in compact.glob("*.parquet"):
            row = by_code.get(path.stem.upper())
            if row and append_bar(path, row, splits.get(path.stem.upper())):
                n += 1
        for sym in ETFS:
            row = by_code.get(sym)
            path = args.etf_cache / f"{sym}.parquet"
            if row and _behind(path, day):
                append_bar(path, row, splits.get(sym))
        vix_path = args.etf_cache / "VIX.parquet"
        if _behind(vix_path, day):
            vix = get("/eod/VIX.INDX", {"from": day.isoformat(), "to": day.isoformat()})
            if isinstance(vix, list) and vix:
                append_bar(vix_path, vix[-1], None)
        appended_days.append(day.isoformat())
        print("appended", day.isoformat(), "names", n)
    print("updated", ",".join(appended_days) if appended_days else "nothing")


if __name__ == "__main__":
    main()
