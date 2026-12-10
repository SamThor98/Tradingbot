#!/usr/bin/env python3
"""Replay Sam's Stage 2 breakout on the point-in-time S&P 400/600 universe (research only).

Rules live in ``research/stage2_breakout.py`` and are locked; the four sensitivity
variants below were declared before any holdout run and are reported, not chosen from.
Exit is conviction v2 (a third at +2R, trail under the 50-day). Same data, membership,
fundamentals mapping, liquidity floor, sizing envelope and slippage as the v3 PIT replay.

    python scripts/run_stage2_breakout.py --data-dir <compact> --out stage2.json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import asdict, replace
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.paper_book_clean_replay import (  # noqa: E402
    CLEAN_MIN_DOLLAR_VOLUME,
    DEFAULT_SLIPPAGE_BPS,
    _features,
    run_clean_replay,
)
from research.stage2_breakout import Stage2Spec, new_stats, stage2_signals  # noqa: E402
from scripts.run_conviction_entry_search import BENCHMARKS, SECTOR_ETFS, V2_EXIT  # noqa: E402
from scripts.run_conviction_v3_pit_universe import load_frames, load_fundamentals, summarize  # noqa: E402
from sp1500_membership import load_membership_book  # noqa: E402

LOG = logging.getLogger("stage2_breakout")
MAIN = Stage2Spec()
SENSITIVITY = (
    replace(MAIN, name="base_6m", base_days=126),
    replace(MAIN, name="volume_2x", volume_multiple=2.0),
    replace(MAIN, name="no_volume_profile", use_volume_profile=False),
    replace(MAIN, name="no_fundamentals", use_fundamentals=False),
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--universe", default="sp400_sp600", choices=["sp400_sp600", "sp500", "sp1500"])
    parser.add_argument("--etf-cache", type=Path, default=SKILL_DIR / "research" / "cache" / "paper_book_clean")
    parser.add_argument("--facts", type=Path, default=Path("/tmp/sec_hf/facts.parquet"))
    parser.add_argument("--companies", type=Path, default=Path("/tmp/sec_hf/companies.parquet"))
    parser.add_argument("--dev-start", default="2012-04-01")
    parser.add_argument("--dev-end", default="2019-12-31")
    parser.add_argument("--hold-start", default="2020-01-01")
    parser.add_argument("--variants", default="all", help="'main' or 'all'")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    membership_path = args.data_dir / f"membership_{args.universe}.csv"
    membership = load_membership_book(membership_path)
    spells = pd.read_csv(args.data_dir / "membership_spells.csv")
    delisted = {str(c).upper() for c in spells.loc[spells["is_delisted_flag"].astype(bool), "code"]}
    flagged: set[str] = set()
    summary_path = args.data_dir / "build_summary.json"
    if summary_path.exists():
        flagged = {str(r[0]).upper() for r in json.loads(summary_path.read_text()).get("big_jumps", [])}
    codes = sorted(pd.read_csv(membership_path)["ticker"].astype(str).unique())
    frames = load_frames(args.data_dir, codes, args.etf_cache)
    tickers = [c for c in frames if c not in set(BENCHMARKS + SECTOR_ETFS)]
    fundamentals, fcov = load_fundamentals(pd.read_csv(args.data_dir / "cik_map.csv"), tickers, args.facts, args.companies)
    feats = {sym: _features(frames[sym]) for sym in tickers}
    feats = {k: v for k, v in feats.items() if v is not None}
    LOG.info("Universe %s: %s tickers, fundamentals %s", args.universe, len(feats), fcov)

    dev = (date.fromisoformat(args.dev_start), date.fromisoformat(args.dev_end))
    hold = (date.fromisoformat(args.hold_start), None)
    specs = (MAIN,) + (SENSITIVITY if args.variants == "all" else ())
    out: dict[str, Any] = {"universe": args.universe, "fundamentals": fcov, "tickers": len(feats), "variants": {}}
    for spec in specs:
        row: dict[str, Any] = {"spec": asdict(spec)}
        for wname, (start, end) in (("development", dev), ("holdout", hold)):
            stats = new_stats()
            signals = {}
            for sym, feat in feats.items():
                sig = stage2_signals(
                    feat, spec, symbol=sym, fundamentals=fundamentals, allows=membership.allows,
                    window=(start, end), stats=stats,
                )
                if sig:
                    signals[sym] = sig

            def run(slip: float) -> dict[str, Any]:
                return run_clean_replay(
                    frames,
                    slippage_bps=slip,
                    membership=membership,
                    price_basis="split_only",
                    min_dollar_volume=CLEAN_MIN_DOLLAR_VOLUME,
                    etfs=SECTOR_ETFS,
                    universe_scope="sp1500_with_delisted_prices",
                    conviction_exit=V2_EXIT,
                    entry_signals=signals,
                    simulate_end=end,
                    entry_start=start,
                    run_books=("conviction",),
                    close_on_last_bar=True,
                )

            res = summarize(run(DEFAULT_SLIPPAGE_BPS), run(DEFAULT_SLIPPAGE_BPS * 2.0), delisted, flagged)
            res["signal_stats"] = stats
            row[wname] = res
            LOG.info(
                "%s %s n=%s exp=%.3f pf=%.3f top5=%.3f ddR=%.2f hold=%s delisted=%s pass=%s stats=%s",
                spec.name, wname, res["n_closed"], res["expectancy_r"] or 0, res["profit_factor"] or 0,
                res["top5_r_share"] or 0, res["max_drawdown_r"], res["median_hold_days"],
                res["trades_in_later_delisted_names"], res["numeric_pass"], stats,
            )
        out["variants"][spec.name] = row
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2, default=str))
    LOG.info("Wrote %s", args.out)


if __name__ == "__main__":
    main()
