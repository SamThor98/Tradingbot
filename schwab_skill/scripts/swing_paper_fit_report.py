#!/usr/bin/env python3
"""One honest fit check for the paper swing book.

Runs the coded rules once on the recorded fixture, and once on
BACKTEST_PRICE_CACHE_DIR when that directory is already on disk. It does not
fetch prices, place orders, or try other thresholds.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from core.swing_paper import apply_weekly_pass, load_sector_map, render_fit_report  # noqa: E402

FIXTURE = SKILL_DIR / "tests" / "fixtures" / "swing_paper_cases.json.gz"


def _frames_from_rows(raw: dict[str, list[dict[str, object]]]) -> dict[str, pd.DataFrame]:
    frames: dict[str, pd.DataFrame] = {}
    for symbol, rows in raw.items():
        frame = pd.DataFrame(rows)
        frame["date"] = pd.to_datetime(frame["date"])
        frames[str(symbol)] = frame.set_index("date")
    return frames


def _load_fixture() -> dict[str, object]:
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise ValueError("swing paper fixture is not an object")
    return payload


def _fixture_report() -> str:
    payload = _load_fixture()
    symbols = payload.get("symbols")
    sector = payload.get("sector_by_symbol")
    if not isinstance(symbols, dict) or not isinstance(sector, dict):
        raise ValueError("swing paper fixture is missing symbols")
    result = apply_weekly_pass(
        None,
        _frames_from_rows(symbols),
        asof=str(payload.get("asof") or ""),
        sector_by_symbol={str(key): str(value) for key, value in sector.items()},
        sector_etfs=["XLK", "XLE"],
    )
    return render_fit_report(
        result,
        title="Swing paper fit check",
        note=(
            "One pass of the coded defaults on the recorded fixture. "
            "The prices were constructed to show the gates. They are not market bars. "
            "The fixture only has XLK and XLE, so the top-3 sector cut keeps both. "
            "Thresholds were not changed after seeing these counts. "
            "System Sam confirmed the rules; they are not proven. This is not a SPY comparison."
        ),
    )


def _cache_note(skill_dir: Path) -> str:
    """Describe an on-disk price cache without printing the path or any secret."""
    try:
        from config import get_backtest_price_cache_dir

        raw = get_backtest_price_cache_dir(skill_dir).strip()
    except Exception:
        return "Price cache: not available. No market bars were read and no prices were fetched."
    if not raw:
        return "Price cache: not configured. No market bars were read and no prices were fetched."
    try:
        from backtest import resolve_price_cache_dir

        cache_dir = resolve_price_cache_dir(raw, skill_dir)
    except Exception:
        return "Price cache: configured but not readable. No prices were fetched."
    if cache_dir is None or not cache_dir.is_dir():
        return "Price cache: configured path is not a directory. No prices were fetched."
    files = [path for path in cache_dir.iterdir() if path.suffix.lower() in {".parquet", ".csv"} and path.is_file()]
    if not files:
        return "Price cache: directory has no per-ticker files. No prices were fetched."
    from backtest import read_price_cache_frame

    frames: dict[str, pd.DataFrame] = {}
    unreadable = 0
    for path in sorted(files, key=lambda item: item.name)[:1500]:
        symbol = path.name.split(".", 1)[0].upper()
        try:
            frame = read_price_cache_frame(cache_dir, symbol)
        except Exception:
            unreadable += 1
            continue
        if frame is None or frame.empty:
            unreadable += 1
            continue
        frames[symbol] = frame
    sector = load_sector_map(skill_dir)
    if not frames:
        return f"Price cache: {len(files)} files, none readable ({unreadable} misses). No prices were fetched."
    lasts = [pd.Timestamp(frame.index[-1]) for frame in frames.values() if len(frame.index)]
    asof = max(lasts).date().isoformat() if lasts else None
    result = apply_weekly_pass(None, frames, asof=asof, sector_by_symbol=sector)
    extra = f" Pass date {asof} is the newest cached bar. A file that ends earlier is not a signal that day."
    if not sector:
        extra += " No sector map was on disk, so mapped names cannot pass the sector gate."
    if len(files) > 1500:
        extra += f" The report read the first 1500 of {len(files)} files in name order."
    report = render_fit_report(
        result,
        title="Cached history, one pass",
        note=(
            f"One pass on {len(frames)} cached symbols. {unreadable} files were unreadable. "
            "No prices were fetched. Thresholds were not changed." + extra
        ),
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Write the swing paper fit check.")
    parser.add_argument("--out", default="", help="Optional markdown path.")
    parser.add_argument("--skill-dir", type=Path, default=SKILL_DIR, help="Directory whose .env names the price cache.")
    args = parser.parse_args()
    text = _fixture_report() + "\n" + _cache_note(args.skill_dir) + "\n"
    if args.out:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
