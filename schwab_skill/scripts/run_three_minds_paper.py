#!/usr/bin/env python3
"""Rebuild the forward paper snapshot for the locked three-minds book (research only).

python scripts/run_three_minds_paper.py --data-dir ../data/eodhd/us_all --sec-zip ../data/sec/companyfacts.zip
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.three_minds_paper import (  # noqa: E402
    FILL_MODEL,
    FORWARD_START,
    METHODOLOGY_VERSION,
    empty_snapshot,
    snapshot_path,
    write_snapshot,
)
from scripts.run_conviction_entry_search import V2_EXIT  # noqa: E402
from scripts.run_three_minds import MAIN, score  # noqa: E402
from scripts.run_three_minds_us_all import prepare_us_all  # noqa: E402

LOG = logging.getLogger("three_minds_paper")


def last_spy(etf_cache: Path) -> date | None:
    path = etf_cache / "SPY.parquet"
    if not path.exists():
        return None
    frame = pd.read_parquet(path)
    if frame.empty:
        return None
    return pd.Timestamp(frame.index.max()).date()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--sec-zip", type=Path, required=True)
    parser.add_argument("--etf-cache", type=Path, default=None)
    parser.add_argument("--eps-cache", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    etf_cache = args.etf_cache or (SKILL_DIR.parent / "data" / "eodhd" / "compact" / "eod_extra")
    out = args.out or snapshot_path(SKILL_DIR)
    last = last_spy(etf_cache)
    if last is None or last < FORWARD_START:
        write_snapshot(
            out,
            empty_snapshot(
                last_bar=last,
                reason="Forward record starts on the first completed session on or after 2026-12-21.",
            ),
        )
        LOG.info("Wrote waiting snapshot to %s", out)
        return

    ns = SimpleNamespace(
        data_dir=args.data_dir,
        etf_cache=etf_cache,
        sec_zip=args.sec_zip,
        eps_cache=args.eps_cache or args.sec_zip.parent / "eps_facts_us_all.parquet",
        gics=None,
        dev_start=FORWARD_START.isoformat(),
        dev_end=last.isoformat(),
        hold_start=FORWARD_START.isoformat(),
    )
    # The locked forward book keeps the universe it started with.
    ctx = prepare_us_all(ns, legacy_case=True)
    ctx["windows"] = {"forward": (FORWARD_START, None)}
    res = score(ctx, MAIN, "forward", V2_EXIT)
    trades = res["trades"]
    payload = {
        "status": "recording",
        "reason": "",
        "forward_start": FORWARD_START.isoformat(),
        "last_bar": last.isoformat(),
        "rules": "locked three_minds, v2 exit, 15 bps per side",
        "methodology_version": METHODOLOGY_VERSION,
        "fill_model": FILL_MODEL,
        "score_path": "scripts.run_three_minds.score -> paper_book_clean_replay.run_clean_replay",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "exit": V2_EXIT.describe(),
        "n_closed": res["n_closed"],
        "expectancy_r": res["expectancy_r"],
        "profit_factor": res["profit_factor"],
        "net_r": res["net_r"],
        "stress_2x_expectancy_r": res["stress_2x_expectancy_r"],
        "signals": res["signals"],
        "open_positions": [t for t in trades if t.get("kind") == "liquidate_at_end"],
        "trades": [
            {
                "symbol": t["symbol"],
                "signal_date": t["signal_date"],
                "entry_date": t["entry_date"],
                "exit_date": t["exit_date"],
                "r": t["r"],
                "kind": t["kind"],
            }
            for t in trades
            if t.get("kind") != "liquidate_at_end"
        ],
    }
    write_snapshot(out, payload)
    LOG.info("Wrote %s closed=%s", out, res["n_closed"])


if __name__ == "__main__":
    main()
