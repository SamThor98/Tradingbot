#!/usr/bin/env python3
"""Development-window search around the locked three-minds book (research only).

Declared before any search score, committed with this file:

  stage 1  exits on the locked entry: partial at +2R or +3R, trail under the 50-day,
           the 20-day or a 3xATR chandelier, with or without a 42-day "no +1R" time stop
  stage 2  entries with the stage 1 exit: RS floor 70/80/90, max stop 6% or 8%,
           breakout volume 1.5x or 2.0x the 50-day average
  stage 3  heat cap 6% or 10% on the stage 2 winner

Selection: highest development expectancy among configs with at least 100 trades
and a non-negative 2x-slippage expectancy (profit factor breaks ties). Only the
development window is scored here. The holdout is scored once, afterwards, by
``--final`` on the selected config, and that number is reported whatever it is.

    python scripts/run_three_minds_search.py --data-dir ../data/eodhd/compact \
        --sec-zip ../data/sec/companyfacts.zip --out research/out/three_minds_search.json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.paper_book_clean_replay import ConvictionExitSpec  # noqa: E402
from research.three_minds import ThreeMindsSpec  # noqa: E402
from scripts.run_conviction_entry_search import V2_EXIT  # noqa: E402
from scripts.run_three_minds import MAIN, add_data_args, build_signals, prepare, score  # noqa: E402

LOG = logging.getLogger("three_minds_search")
MIN_TRADES = 100

EXITS = tuple(
    ConvictionExitSpec(
        f"p{partial:g}_{trail}{'_t42' if stop else ''}",
        partial_r=partial,
        trail=trail,
        time_stop_days=stop,
    )
    for partial in (2.0, 3.0)
    for trail in ("sma50", "sma20", "chandelier")
    for stop in (None, 42)
)
ENTRY_GRID = tuple(
    {"rs_min": rs, "max_stop_pct": stop, "volume_multiple": vol}
    for rs in (70.0, 80.0, 90.0)
    for stop in (0.06, 0.08)
    for vol in (1.5, 2.0)
)
HEAT_CAPS = (0.06, 0.10)


def row(res: dict[str, Any]) -> dict[str, Any]:
    keep = (
        "n_closed",
        "expectancy_r",
        "profit_factor",
        "net_r",
        "top5_r_share",
        "max_drawdown_r",
        "median_hold_days",
        "stress_2x_expectancy_r",
        "stress_2x_profit_factor",
        "walk_forward",
        "exit_kinds",
        "numeric_pass",
        "stated_fail_reasons",
        "signals",
    )
    return {k: res.get(k) for k in keep}


def eligible(r: dict[str, Any]) -> bool:
    return (r["n_closed"] or 0) >= MIN_TRADES and (r["stress_2x_expectancy_r"] or -1.0) >= 0.0


def best(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    ok = [r for r in rows if eligible(r["dev"])]
    if not ok:
        return None
    return max(ok, key=lambda r: (r["dev"]["expectancy_r"] or -9.0, r["dev"]["profit_factor"] or 0.0))


def entry_spec(params: dict[str, float]) -> ThreeMindsSpec:
    tag = f"rs{params['rs_min']:g}_stop{params['max_stop_pct']:g}_vol{params['volume_multiple']:g}"
    return replace(MAIN, name=f"three_minds_{tag}", **params)


def main() -> None:
    parser = argparse.ArgumentParser()
    add_data_args(parser)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--final", action="store_true", help="Score the selected config once on the holdout")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if args.final:
        found = json.loads(args.out.read_text())
        chosen = found["selected"]
        if chosen is None:
            raise SystemExit("no eligible development config; nothing to score on the holdout")
        spec = ThreeMindsSpec(**chosen["entry"])
        exit_spec = ConvictionExitSpec(**chosen["exit"])
        ctx = prepare(args)
        found["final"] = {
            "development": row(score(ctx, spec, "development", exit_spec)),
            "holdout": score(ctx, spec, "holdout", exit_spec),
        }
        args.out.write_text(json.dumps(found, indent=2, default=str))
        LOG.info("Wrote holdout score to %s", args.out)
        return

    ctx = prepare(args)
    out: dict[str, Any] = {"locked_exit": asdict(V2_EXIT), "stages": {}, "selected": None}

    def save() -> None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2, default=str))

    built = build_signals(ctx, MAIN, "development")
    stage1 = []
    for ex in EXITS:
        stage1.append(
            {"entry": asdict(MAIN), "exit": asdict(ex), "dev": row(score(ctx, MAIN, "development", ex, built))}
        )
        out["stages"]["exits"] = stage1
        save()
    pick1 = best(stage1)
    exit_spec = ConvictionExitSpec(**pick1["exit"]) if pick1 else V2_EXIT
    LOG.info("Stage 1 exit: %s", exit_spec)

    stage2 = []
    for params in ENTRY_GRID:
        spec = entry_spec(params)
        stage2.append(
            {"entry": asdict(spec), "exit": asdict(exit_spec), "dev": row(score(ctx, spec, "development", exit_spec))}
        )
        out["stages"]["entries"] = stage2
        save()
    pick2 = best(stage2) or pick1
    spec = ThreeMindsSpec(**pick2["entry"]) if pick2 else MAIN
    LOG.info("Stage 2 entry: %s", spec)

    stage3 = []
    built = build_signals(ctx, spec, "development")
    for cap in HEAT_CAPS:
        ex = replace(exit_spec, name=f"{exit_spec.name}_heat{cap:g}", heat_cap=cap)
        stage3.append(
            {"entry": asdict(spec), "exit": asdict(ex), "dev": row(score(ctx, spec, "development", ex, built))}
        )
        out["stages"]["heat"] = stage3
        save()
    out["selected"] = best(stage3)
    save()
    LOG.info("Selected %s", out["selected"])


if __name__ == "__main__":
    main()
