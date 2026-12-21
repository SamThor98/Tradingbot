#!/usr/bin/env python3
"""Replay the Weinstein + Minervini + O'Neil system on the point-in-time S&P 1500 (research only).

Rules are locked in ``research/three_minds.py`` (see docs/THREE_MINDS.md). The four
comparison books were declared with the main book, before any score, and are reported,
not chosen from. Same engine as the stage2 and conviction PIT studies: next-open fills,
gap-through stops at the open, 15 bps per side (30 bps stress), 0.75% risk, 6% heat,
5 new names a day (ranked by RS here), a third at +2R then a trail under the 50-day,
delisted names closed at their last close.

    python scripts/run_three_minds.py --data-dir ../data/eodhd/compact --sec-zip ../data/sec/companyfacts.zip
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

import numpy as np
import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.paper_book_clean_replay import (  # noqa: E402
    CLEAN_MIN_DOLLAR_VOLUME,
    DEFAULT_SLIPPAGE_BPS,
    ConvictionExitSpec,
    run_clean_replay,
)
from research.sec_eps_book import build_eps_book, extract_eps_facts  # noqa: E402
from research.three_minds import (  # noqa: E402
    ThreeMindsSpec,
    market_ok_series,
    new_stats,
    rs_rank_table,
    symbol_arrays,
    three_minds_signals,
)
from scripts.run_conviction_entry_search import BENCHMARKS, SECTOR_ETFS, V2_EXIT  # noqa: E402
from scripts.run_conviction_v3_pit_universe import load_frames, summarize  # noqa: E402
from scripts.run_stage2_breakout_v2 import build_tailwind, drop_spanning  # noqa: E402
from sp1500_membership import load_membership_book  # noqa: E402

LOG = logging.getLogger("three_minds")
MAIN = ThreeMindsSpec()
COMPARISONS = (
    replace(MAIN, name="three_minds_no_fundamentals", fundamentals=False),
    replace(
        MAIN,
        name="weinstein_only",
        trend_template=False,
        rs_min=0.0,
        vcp=False,
        fundamentals=False,
    ),
    replace(
        MAIN,
        name="minervini_only",
        market_filter=False,
        weinstein_stage2=False,
        tailwind=False,
        fundamentals=False,
        rs_min=70.0,
    ),
    replace(
        MAIN,
        name="oneil_only",
        weinstein_stage2=False,
        trend_template=False,
        tailwind=False,
        vcp=False,
    ),
)
# Found by the stage2 v2 dividend scan (liquidating distributions EODHD prices do not add back).
KNOWN_DISTRIBUTION_DROPS = [
    {"code": "ELME", "date": "2026-01-08"},
    {"code": "PNK", "date": "2016-04-29"},
    {"code": "RBCN", "date": "2022-08-30"},
]


def load_eps(data_dir: Path, sec_zip: Path, cache: Path, tickers: list[str]):
    cik_map = pd.read_csv(data_dir / "cik_map.csv", dtype=str).dropna(subset=["cik"])
    cik_map["cik"] = cik_map["cik"].str.replace(r"\.0$", "", regex=True).str.zfill(10)
    cik_map["code"] = cik_map["code"].str.upper()
    cik_map = cik_map[cik_map["code"].isin(set(tickers))]
    if cache.exists():
        facts = pd.read_parquet(cache)
    else:
        LOG.info("Extracting EPS facts for %s CIKs from %s", cik_map["cik"].nunique(), sec_zip)
        facts = extract_eps_facts(sec_zip, cik_map["cik"].unique())
        cache.parent.mkdir(parents=True, exist_ok=True)
        facts.to_parquet(cache, index=False)
    code_by_cik: dict[str, list[str]] = {}
    for row in cik_map.itertuples():
        code_by_cik.setdefault(row.cik, []).append(row.code)
    book = build_eps_book(facts, code_by_cik)
    return book, {
        "tickers": len(tickers),
        "tickers_with_cik": int(cik_map["code"].nunique()),
        "tickers_with_eps_history": len(book.symbols),
        "eps_fact_rows": int(len(facts)),
    }


def add_data_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--universe", default="sp1500", choices=["sp400_sp600", "sp500", "sp1500"])
    parser.add_argument("--etf-cache", type=Path, default=None, help="Defaults to <data-dir>/eod_extra")
    parser.add_argument("--sec-zip", type=Path, required=True)
    parser.add_argument("--eps-cache", type=Path, default=None, help="Defaults to <sec-zip dir>/eps_facts.parquet")
    parser.add_argument("--dev-start", default="2012-04-01")
    parser.add_argument("--dev-end", default="2019-12-31")
    parser.add_argument("--hold-start", default="2020-01-01")


def prepare(args: argparse.Namespace) -> dict[str, Any]:
    """Load prices, membership, RS ranks, tailwind and the EPS book once."""
    membership_path = args.data_dir / f"membership_{args.universe}.csv"
    membership = load_membership_book(membership_path)
    if membership is None:
        raise SystemExit(f"membership file missing: {membership_path}")
    spells = pd.read_csv(args.data_dir / "membership_spells.csv")
    delisted = {str(c).upper() for c in spells.loc[spells["is_delisted_flag"].astype(bool), "code"]}
    flagged = {str(r[0]).upper() for r in json.loads((args.data_dir / "build_summary.json").read_text())["big_jumps"]}
    codes = sorted(pd.read_csv(membership_path)["ticker"].astype(str).str.upper().unique())
    frames = load_frames(args.data_dir, codes, args.etf_cache or args.data_dir / "eod_extra")
    for sym in BENCHMARKS + SECTOR_ETFS:
        if sym not in frames:
            raise SystemExit(f"benchmark {sym} missing; the kill switch would block every day")
    tickers = [c for c in frames if c not in set(BENCHMARKS + SECTOR_ETFS)]
    events = KNOWN_DISTRIBUTION_DROPS
    tailwind, tail_meta = build_tailwind(args.data_dir, frames, events)
    eps_cache = args.eps_cache or args.sec_zip.parent / "eps_facts.parquet"
    eps, eps_cov = load_eps(args.data_dir, args.sec_zip, eps_cache, tickers)
    LOG.info("EPS coverage %s", eps_cov)

    cal = frames["SPY"].index
    days = np.array([d.date() for d in cal])
    closes, members = {}, {}
    for code in tickers:
        c = frames[code]["close"].astype(float)
        closes[code] = c[~c.index.duplicated()].reindex(cal)
        mask = np.zeros(cal.size, dtype=bool)
        for s, e in membership.intervals.get(code, []):
            mask |= (days >= s) & (days <= e)
        members[code] = mask
    ranks = rs_rank_table(pd.DataFrame(closes, index=cal), pd.DataFrame(members, index=cal))
    market = market_ok_series(frames["SPY"]["close"].astype(float))
    market_ok = {pd.Timestamp(d).date(): bool(v) for d, v in market.items()}
    arrays = {sym: symbol_arrays(frames[sym]) for sym in tickers}
    rank_of = {
        sym: {pd.Timestamp(d).date(): float(v) for d, v in ranks[sym].items() if np.isfinite(v)} for sym in tickers
    }
    LOG.info("Universe %s: %s tickers (%s later delisted)", args.universe, len(tickers), len(set(tickers) & delisted))

    return {
        "args": args,
        "frames": frames,
        "membership": membership,
        "delisted": delisted,
        "flagged": flagged,
        "tickers": tickers,
        "events": events,
        "tailwind": tailwind,
        "tail_meta": tail_meta,
        "eps": eps,
        "eps_cov": eps_cov,
        "market_ok": market_ok,
        "arrays": arrays,
        "rank_of": rank_of,
        "windows": {
            "development": (date.fromisoformat(args.dev_start), date.fromisoformat(args.dev_end)),
            "holdout": (date.fromisoformat(args.hold_start), None),
        },
    }


def build_signals(ctx: dict[str, Any], spec: ThreeMindsSpec, wname: str):
    start, end = ctx["windows"][wname]
    stats = new_stats()
    details: list[dict[str, Any]] = []
    signals = {}
    for sym in ctx["tickers"]:
        sig = three_minds_signals(
            ctx["arrays"][sym],
            spec,
            symbol=sym,
            window=(start, end),
            allows=ctx["membership"].allows,
            rs_rank=ctx["rank_of"][sym],
            market_ok=ctx["market_ok"],
            tailwind=ctx["tailwind"],
            eps=ctx["eps"],
            stats=stats,
            details=details,
        )
        if sig:
            signals[sym] = sig
    return signals, stats, details


def score(
    ctx: dict[str, Any],
    spec: ThreeMindsSpec,
    wname: str,
    exit_spec: ConvictionExitSpec = V2_EXIT,
    built: tuple[dict, dict, list] | None = None,
) -> dict[str, Any]:
    start, end = ctx["windows"][wname]
    signals, stats, details = built or build_signals(ctx, spec, wname)
    events = ctx["events"]
    frames = ctx["frames"]
    if ctx.get("replay_signal_names_only"):
        frames = {c: frames[c] for c in [*signals, *BENCHMARKS, *SECTOR_ETFS]}

    def run(slip: float) -> dict[str, Any]:
        return run_clean_replay(
            frames,
            slippage_bps=slip,
            membership=ctx["membership"],
            price_basis="split_only",
            min_dollar_volume=CLEAN_MIN_DOLLAR_VOLUME,
            etfs=SECTOR_ETFS,
            universe_scope=ctx.get("universe_scope", "sp1500_with_delisted_prices"),
            conviction_exit=exit_spec,
            entry_signals=signals,
            simulate_end=end,
            entry_start=start,
            run_books=("conviction",),
            close_on_last_bar=True,
        )

    base, stress = run(DEFAULT_SLIPPAGE_BPS), run(DEFAULT_SLIPPAGE_BPS * 2.0)
    base["conviction"]["trades"], cut = drop_spanning(base["conviction"]["trades"], events)
    stress["conviction"]["trades"], _ = drop_spanning(stress["conviction"]["trades"], events)
    res = summarize(base, stress, ctx["delisted"], ctx["flagged"])
    res["signal_stats"] = stats
    res["signals"] = len(details)
    res["excluded_distribution_trades"] = cut
    by_key = {(d["symbol"], d["signal_date"]): d for d in details}
    for t in res["trades"]:
        d = by_key.get((t["symbol"], t["signal_date"]))
        if d:
            t["setup"] = d
    LOG.info(
        "%s %s [%s] signals=%s n=%s exp=%.3f pf=%.3f top5=%.3f ddR=%.2f hold=%s stress=%s pass=%s",
        spec.name,
        wname,
        exit_spec.name,
        len(details),
        res["n_closed"],
        res["expectancy_r"] or 0,
        res["profit_factor"] or 0,
        res["top5_r_share"] or 0,
        res["max_drawdown_r"],
        res["median_hold_days"],
        res["stress_2x_expectancy_r"],
        res["numeric_pass"],
    )
    return res


def main() -> None:
    parser = argparse.ArgumentParser()
    add_data_args(parser)
    parser.add_argument("--windows", default="development,holdout")
    parser.add_argument("--variants", default="all", help="'main' or 'all'")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ctx = prepare(args)
    wanted = [w for w in args.windows.split(",") if w]
    specs = (MAIN,) + (COMPARISONS if args.variants == "all" else ())
    out: dict[str, Any] = {
        "universe": args.universe,
        "universe_scope": "point-in-time S&P index members, delisted names included",
        "tickers": len(ctx["tickers"]),
        "eps": ctx["eps_cov"],
        "tailwind": ctx["tail_meta"],
        "distribution_drops": ctx["events"],
        "exit": V2_EXIT.describe(),
        "variants": {},
    }
    for spec in specs:
        row: dict[str, Any] = {"spec": asdict(spec)}
        for wname in wanted:
            row[wname] = score(ctx, spec, wname)
            LOG.info("%s %s funnel %s", spec.name, wname, row[wname]["signal_stats"])
        out["variants"][spec.name] = row
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2, default=str))
    LOG.info("Wrote %s", args.out)


if __name__ == "__main__":
    main()
