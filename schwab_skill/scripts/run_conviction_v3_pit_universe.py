#!/usr/bin/env python3
"""Replay locked conviction v3 on a point-in-time universe that keeps delisted names.

Research only. No orders, no rule-file edits, no tuning: the entry is the v3
spec from ``run_conviction_entry_search.SEARCH_ORDER[0]`` and the exit is v2.

Inputs (a compact EODHD export, see ``docs/CONVICTION_V3_PIT_SMID.md``):

    <data-dir>/eod/<CODE>.parquet           split-adjusted OHLCV, Date index
    <data-dir>/membership_<universe>.csv    ticker,start_date,end_date,index
    <data-dir>/cik_map.csv                  code -> SEC CIK (blank = unmatched)
    <data-dir>/sector_map.csv               code -> sector SPDR (blank = unknown)

Benchmarks (SPY, QQQ, VIX) and sector SPDRs come from ``--etf-cache``.
On each date only names that were index members that day can enter.
A held name whose bars stop (delisted) is closed at its last close.

    python scripts/run_conviction_v3_pit_universe.py --data-dir D:/TradingBot/data/eodhd/compact --universe sp400_sp600
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.conviction_entry import build_book_from_frames  # noqa: E402
from research.paper_book_clean_replay import (  # noqa: E402
    CLEAN_MIN_DOLLAR_VOLUME,
    DEFAULT_SLIPPAGE_BPS,
    run_clean_replay,
)
from research.paper_book_validation_gate import (  # noqa: E402
    judge_book,
    median_hold_days,
    numeric_pass_reasons,
    top5_r_share,
)
from scripts.run_conviction_entry_search import (  # noqa: E402
    BENCHMARKS,
    SEARCH_ORDER,
    SECTOR_ETFS,
    V2_EXIT,
    stated_fail_reasons,
)
from sp1500_membership import load_membership_book  # noqa: E402

LOG = logging.getLogger("conviction_v3_pit")
V3 = SEARCH_ORDER[0]
assert V3.name == "v3"
METRICS = {"revenue", "shares_outstanding", "operating_income"}


def max_drawdown_r(trades: list[dict[str, Any]]) -> float:
    """Peak-to-trough of cumulative closed-trade R, trades ordered by exit date."""
    rs = [float(t["r"]) for t in sorted(trades, key=lambda t: (t["exit_date"], t["entry_date"]))]
    if not rs:
        return 0.0
    curve = np.concatenate([[0.0], np.cumsum(rs)])
    return float(np.max(np.maximum.accumulate(curve) - curve))


def load_frames(data_dir: Path, codes: list[str], etf_cache: Path) -> dict[str, pd.DataFrame]:
    frames: dict[str, pd.DataFrame] = {}
    for code in codes:
        path = data_dir / "eod" / f"{code}.parquet"
        if not path.exists():
            continue
        frame = pd.read_parquet(path)
        frame = frame.loc[:, ["open", "high", "low", "close", "volume"]].dropna(subset=["close"])
        if not frame.empty:
            frames[code.upper()] = frame
    last_bar = max(frame.index.max() for frame in frames.values()) if frames else None
    for sym in BENCHMARKS + SECTOR_ETFS:
        path = etf_cache / f"{sym}.parquet"
        if path.exists():
            frame = pd.read_parquet(path)
            # The session calendar is SPY's. Stop it at the stock data's last bar so a
            # same-day benchmark bar does not look like every name delisted.
            frames[sym] = frame[frame.index <= last_bar] if last_bar is not None else frame
    if "SPY" not in frames:
        raise SystemExit(f"SPY missing from {etf_cache}")
    return frames


def load_fundamentals(cik_map: pd.DataFrame, tickers: list[str], facts_path: Path, companies_path: Path):
    mapped = cik_map.dropna(subset=["cik"]).copy()
    mapped["cik"] = mapped["cik"].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(10)
    mapped["ticker"] = mapped["code"].astype(str).str.upper()
    mapped = mapped[mapped["ticker"].isin(set(tickers))]
    cols = ["cik", "entity_name", "metric", "concept", "value", "period_end", "duration_days", "filed", "form"]
    facts = pd.read_parquet(facts_path, columns=cols)
    facts = facts[facts["metric"].isin(METRICS)]
    facts = facts[facts["form"].fillna("").astype(str).str.startswith(("10-K", "10-Q"))]
    facts["cik"] = facts["cik"].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(10)
    facts = facts.merge(mapped[["cik", "ticker"]], on="cik", how="inner").rename(columns={"ticker": "symbol"})
    companies = pd.read_parquet(companies_path)
    companies["cik"] = companies["cik"].astype(str).str.zfill(10)
    comp = mapped[["cik", "ticker"]].merge(companies[["cik", "entity_name"]], on="cik", how="left")
    comp = comp.rename(columns={"ticker": "symbol"})
    book = build_book_from_frames(facts, comp, tickers)
    with_state = set(book._states)
    return book, {
        "tickers": len(tickers),
        "tickers_with_cik": int(mapped["ticker"].nunique()),
        "tickers_with_state": len(with_state),
        "tickers_missing_fundamentals": len(set(tickers) - with_state),
    }


def summarize(base: dict[str, Any], stress: dict[str, Any], delisted: set[str], flagged: set[str]) -> dict[str, Any]:
    trades = base["conviction"]["trades"]
    judged = judge_book(
        book="conviction",
        trades=trades,
        equity=base["conviction"]["equity"],
        stress_trades=stress["conviction"]["trades"],
        survivorship_biased=bool(base["meta"].get("survivorship_biased")),
        price_basis=str(base["meta"].get("price_basis")),
        sector_historical=False,
    )
    reasons = numeric_pass_reasons(judged)
    stated = stated_fail_reasons(
        {"numeric_fail_reasons": reasons, "walk_forward_median_oos_expectancy_r": judged["walk_forward_median_oos_expectancy_r"]}
    )
    kinds: dict[str, int] = {}
    for t in trades:
        kinds[t["kind"]] = kinds.get(t["kind"], 0) + 1
    return {
        "n_closed": judged["n_closed"],
        "expectancy_r": judged["expectancy_r"],
        "profit_factor": judged["profit_factor"],
        "net_r": float(sum(float(t["r"]) for t in trades)),
        "top5_r_share": top5_r_share(trades),
        "max_drawdown_r": max_drawdown_r(trades),
        "max_drawdown_pct": judged["max_drawdown_pct"],
        "median_hold_days": median_hold_days(trades),
        "stress_2x_expectancy_r": judged["stress_2x_expectancy_r"],
        "stress_2x_profit_factor": judged["stress_2x_profit_factor"],
        "walk_forward": [
            {"year": r["year"], "n": r["n_closed"], "expectancy_r": r["expectancy_r"]} for r in judged["walk_forward"]
        ],
        "trades_in_later_delisted_names": sum(1 for t in trades if t["symbol"] in delisted),
        "trades_in_price_jump_flagged_names": sum(1 for t in trades if t["symbol"] in flagged),
        "exit_kinds": kinds,
        "numeric_fail_reasons": reasons,
        "stated_fail_reasons": stated,
        "numeric_pass": not stated,
        "DEPLOY_READY": judged["DEPLOY_READY"],
        "deploy_ready_reasons": judged["deploy_ready_reasons"],
        "monte_carlo": judged["monte_carlo"],
        "entry_filter_stats": base["meta"].get("entry_filter_stats"),
        "symbols": base["meta"].get("symbols"),
        "trades": trades,
    }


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
    parser.add_argument("--sector-map", type=Path, default=None, help="Defaults to <data-dir>/sector_map.csv")
    parser.add_argument("--exclude", type=Path, default=None, help="Optional file of codes to drop (sensitivity run).")
    parser.add_argument("--out", type=Path, required=True, help="JSON output path")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    membership_path = args.data_dir / f"membership_{args.universe}.csv"
    membership = load_membership_book(membership_path)
    if membership is None:
        raise SystemExit(f"Missing {membership_path}")
    spells = pd.read_csv(args.data_dir / "membership_spells.csv")
    delisted = {str(c).upper() for c in spells.loc[spells["is_delisted_flag"].astype(bool), "code"]}
    summary_path = args.data_dir / "build_summary.json"
    flagged = set()
    if summary_path.exists():
        flagged = {str(row[0]).upper() for row in json.loads(summary_path.read_text()).get("big_jumps", [])}
    codes = sorted(pd.read_csv(membership_path)["ticker"].astype(str).unique())
    if args.exclude is not None:
        drop = {line.strip().upper() for line in args.exclude.read_text().splitlines() if line.strip()}
        codes = [c for c in codes if c.upper() not in drop]
    frames = load_frames(args.data_dir, codes, args.etf_cache)
    tickers = [c for c in frames if c not in set(BENCHMARKS + SECTOR_ETFS)]
    sectors = pd.read_csv(args.sector_map or (args.data_dir / "sector_map.csv")).dropna(subset=["etf"])
    sector_of = {str(c).upper(): str(e) for c, e in zip(sectors["code"], sectors["etf"]) if str(c).upper() in set(tickers)}
    cik_map = pd.read_csv(args.data_dir / "cik_map.csv")
    fundamentals, fcov = load_fundamentals(cik_map, tickers, args.facts, args.companies)
    LOG.info("Universe %s: %s priced tickers, %s with sector, fundamentals %s", args.universe, len(tickers), len(sector_of), fcov)

    def run(slip: float, end: date | None, start: date) -> dict[str, Any]:
        return run_clean_replay(
            frames,
            slippage_bps=slip,
            membership=membership,
            sector_of=sector_of,
            price_basis="split_only",
            min_dollar_volume=CLEAN_MIN_DOLLAR_VOLUME,
            etfs=SECTOR_ETFS,
            universe_scope="sp1500_with_delisted_prices",
            conviction_exit=V2_EXIT,
            conviction_entry=V3,
            fundamentals=fundamentals,
            simulate_end=end,
            entry_start=start,
            run_books=("conviction",),
            close_on_last_bar=True,
        )

    dev_start, dev_end, hold_start = (date.fromisoformat(x) for x in (args.dev_start, args.dev_end, args.hold_start))
    out: dict[str, Any] = {
        "universe": args.universe,
        "rule": V3.describe(),
        "exit": "v2: sell one third at +2R, trail the rest under the 50-day average",
        "windows": {"development": [str(dev_start), str(dev_end)], "holdout": [str(hold_start), "last bar"]},
        "priced_tickers": len(tickers),
        "tickers_with_sector": len(sector_of),
        "fundamentals": fcov,
        "sector_map": str(args.sector_map or (args.data_dir / "sector_map.csv")),
        "excluded_codes_file": None if args.exclude is None else str(args.exclude),
    }
    for name, end, start in (("development", dev_end, dev_start), ("holdout", None, hold_start)):
        LOG.info("Window %s", name)
        base = run(DEFAULT_SLIPPAGE_BPS, end, start)
        stress = run(DEFAULT_SLIPPAGE_BPS * 2.0, end, start)
        out[name] = summarize(base, stress, delisted, flagged)
        row = out[name]
        LOG.info(
            "%s n=%s exp=%.3f pf=%.3f top5=%.3f ddR=%.2f delisted=%s pass=%s",
            name, row["n_closed"], row["expectancy_r"] or 0, row["profit_factor"] or 0,
            row["top5_r_share"] or 0, row["max_drawdown_r"], row["trades_in_later_delisted_names"], row["numeric_pass"],
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2, default=str))
    LOG.info("Wrote %s", args.out)


if __name__ == "__main__":
    main()
