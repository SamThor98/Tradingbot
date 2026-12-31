"""Batch-refresh free SEC research streams with resume support.

Examples:
  python scripts/refresh_secdata.py --tickers AAPL,MSFT --streams profile,fundamentals
  python scripts/refresh_secdata.py --universe tickers --limit 50 --resume
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from core.secdata.cache import read_json, write_json  # noqa: E402
from core.secdata.fundamentals import build_fundamentals  # noqa: E402
from core.secdata.identity import load_ticker_index  # noqa: E402
from core.secdata.insiders import build_insiders  # noqa: E402
from core.secdata.institutions import build_institutions, ensure_13f_index  # noqa: E402
from core.secdata.profile import build_profile  # noqa: E402
from core.secdata.service import normalize_symbol  # noqa: E402
from core.secdata.settings import cache_dir, safe_cache_path  # noqa: E402

LOG = logging.getLogger("refresh_secdata")
STREAMS = ("profile", "insiders", "institutions", "fundamentals")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Refresh cached SEC research streams")
    parser.add_argument("--tickers", default="", help="Comma-separated tickers")
    parser.add_argument("--universe", choices=("tickers", "file"), default="tickers")
    parser.add_argument("--universe-file", default="", help="Optional ticker file, one symbol per line")
    parser.add_argument("--streams", default="profile,insiders,institutions,fundamentals")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    streams = [item.strip() for item in str(args.streams).split(",") if item.strip() in STREAMS]
    if not streams:
        LOG.error("No valid streams requested")
        return 2
    load_ticker_index(SKILL_DIR, allow_fetch=True, force=True)
    tickers = _resolve_tickers(args)
    if args.limit and args.limit > 0:
        tickers = tickers[: args.limit]
    root = cache_dir(SKILL_DIR)
    state_path = safe_cache_path(root, "refresh_state.json")
    state = read_json(state_path) if args.resume else None
    done = set((state or {}).get("done") or [])
    if "institutions" in streams:
        ensure_13f_index(SKILL_DIR, allow_fetch=True, force=True)
    completed = 0
    for ticker in tickers:
        for stream in streams:
            key = f"{stream}:{ticker}"
            if args.resume and not args.force and key in done:
                continue
            try:
                _refresh_one(stream, ticker, force=True)
                done.add(key)
                completed += 1
            except Exception as exc:
                LOG.warning("Refresh failed %s: %s", key, exc)
            write_json(state_path, {"done": sorted(done), "last": key})
    LOG.info("Refresh complete: %s updates", completed)
    return 0


def _resolve_tickers(args: argparse.Namespace) -> list[str]:
    raw: list[str]
    if args.tickers:
        raw = [item.strip().upper() for item in str(args.tickers).split(",") if item.strip()]
    elif args.universe == "file" and args.universe_file:
        path = Path(args.universe_file)
        raw = [line.strip().upper() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    else:
        index = load_ticker_index(SKILL_DIR, allow_fetch=True, force=False)
        raw = sorted(index)
    tickers: list[str] = []
    for item in raw:
        symbol = normalize_symbol(item)
        if symbol is None:
            LOG.warning("Skipping invalid ticker: %s", item)
            continue
        tickers.append(symbol)
    return tickers


def _refresh_one(stream: str, ticker: str, *, force: bool = True) -> None:
    if stream == "profile":
        build_profile(ticker, skill_dir=SKILL_DIR, allow_fetch=True, force=force)
    elif stream == "insiders":
        build_insiders(ticker, skill_dir=SKILL_DIR, allow_fetch=True, force=force)
    elif stream == "institutions":
        build_institutions(ticker, skill_dir=SKILL_DIR, allow_fetch=True, force=force)
    elif stream == "fundamentals":
        build_fundamentals(ticker, skill_dir=SKILL_DIR, allow_fetch=True, force=force)


if __name__ == "__main__":
    raise SystemExit(main())
