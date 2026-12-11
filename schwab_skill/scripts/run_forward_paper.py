#!/usr/bin/env python3
"""Forward paper tracker: daily run for a registered system (default stage2_v4). Research only.

No orders, no broker calls, no notifications. Reads/writes only under --root (default /workspace/tb_forward_paper).

Daily, after the close (see docs/STAGE2_V4_FORWARD_PAPER.md):

    cd /workspace/tb_v3smid/schwab_skill && /workspace/tbvenv/bin/python scripts/run_forward_paper.py

Dry run (separate dir, a one-session window, never part of the forward record):

    ... scripts/run_forward_paper.py --dry-run --as-of 2026-12-10
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

import pandas as pd  # noqa: E402

from research.stage2_forward import (  # noqa: E402
    REGISTRY,
    ROOT_DEFAULT,
    US_ALL_DEFAULT,
    BarStore,
    DataNotReady,
    EodhdFetcher,
    Ledger,
    build_context,
    build_static,
    load_static,
    run_day,
)
from scripts.run_conviction_entry_search import BENCHMARKS, SECTOR_ETFS  # noqa: E402

LOG = logging.getLogger("forward_paper")
CT = ZoneInfo("America/Chicago")
READY_HOUR_CT = 18  # EODHD's bulk file for the day was final at ~6:30 PM CT on 2026-12-10; run at 6:30 PM CT or later


def default_as_of(now: datetime | None = None) -> date:
    now = (now or datetime.now(CT)).astimezone(CT)
    d = now.date() if (now.hour, now.minute) >= (READY_HOUR_CT, 15) else now.date() - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", default="stage2_v4", choices=sorted(REGISTRY))
    ap.add_argument(
        "--as-of", type=date.fromisoformat, default=None, help="session date (default: latest session after 6:15 PM CT)"
    )
    ap.add_argument("--root", type=Path, default=ROOT_DEFAULT)
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="write to <root>/dry_run with a one-session window; not the forward record",
    )
    ap.add_argument("--no-fetch", action="store_true", help="never call EODHD; use bars already stored")
    ap.add_argument(
        "--closed", type=date.fromisoformat, action="append", default=[], help="mark a weekday as a market holiday"
    )
    ap.add_argument(
        "--bars-csv",
        type=Path,
        help="fallback for --as-of: csv code,date,open,high,low,close,volume (e.g. Schwab daily bars)",
    )
    ap.add_argument(
        "--splits-csv", type=Path, help="with --bars-csv: csv code,ratio (new shares per old share, 2 = 2-for-1)"
    )
    ap.add_argument(
        "--vix", type=float, nargs=4, metavar=("O", "H", "L", "C"), help="with --bars-csv: VIX open high low close"
    )
    ap.add_argument("--us-all", type=Path, default=US_ALL_DEFAULT)
    ap.add_argument("--facts", type=Path, default=Path("/tmp/sec_hf/facts.parquet"))
    ap.add_argument("--companies", type=Path, default=Path("/tmp/sec_hf/companies.parquet"))
    ap.add_argument("--gics", type=Path, default=Path("/workspace/tb_newsys/gics_sectors.csv"))
    ap.add_argument("--etf-cache", type=Path, default=SKILL_DIR / "research" / "cache" / "paper_book_clean")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    system = REGISTRY[args.system]
    as_of = args.as_of or default_as_of()
    root: Path = args.root
    etfs = BENCHMARKS + SECTOR_ETFS
    if not args.dry_run and as_of < system.start:
        LOG.error("forward record starts %s; use --dry-run for earlier dates", system.start)
        return 1
    if not (root / "data" / "static" / "universe.json").exists():
        LOG.info("building static snapshot (one time)")
        build_static(root, args.us_all, args.facts, args.companies, args.gics, args.etf_cache, etfs)
    static = load_static(root)
    store = BarStore(root, set(static["codes"]), etfs, args.us_all / "compact")
    try:
        for d in args.closed:
            store.fetch_day(d, None, force_closed=True)  # type: ignore[arg-type]
        if args.bars_csv:
            df = pd.read_csv(args.bars_csv)
            spl = []
            if args.splits_csv:
                s = pd.read_csv(args.splits_csv)
                spl = [(r.code, float(r.ratio), f"{r.ratio}") for r in s.itertuples()]
            vix = dict(zip(("open", "high", "low", "close"), args.vix)) if args.vix else None
            if as_of not in store.sessions():
                store.write_day(as_of, df, vix, spl)
    except DataNotReady as exc:
        LOG.error("%s", exc)
        return 2
    ledger_dir = root / ("dry_run" if args.dry_run else "ledger")
    fetcher = None if args.no_fetch else EodhdFetcher(root / "data" / "eodhd_calls.csv")
    try:
        out = run_day(
            system,
            store,
            fetcher,
            Ledger(ledger_dir),
            as_of,
            mode="dry_run" if args.dry_run else "forward",
            context_factory=lambda d: build_context(store, static, d, etfs, SECTOR_ETFS),
            sector_etfs=SECTOR_ETFS,
            dry_run=args.dry_run,
        )
    except DataNotReady as exc:
        LOG.error("%s", exc)
        return 2
    summary = {
        "system": system.name,
        "as_of": as_of.isoformat(),
        "mode": "dry_run" if args.dry_run else "forward",
        "ledger": str(ledger_dir),
        "signals_in_window": out["signals"],
        "new_signals": out["new_signals"],
        "new_events": out["new_events"],
        "open_positions": sum(1 for p in out["positions"] if p["status"] == "open"),
        "pending_entry": sum(1 for p in out["positions"] if p["status"] == "pending_entry"),
        "conflicts": out["conflicts"],
        "signal_stats": out["stats"],
    }
    print(json.dumps(summary, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
