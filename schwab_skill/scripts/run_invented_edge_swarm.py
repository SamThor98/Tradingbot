#!/usr/bin/env python3
"""Score the locked invented-edge swarm on the point-in-time S&P 1500 (research only).

Rules: docs/INVENTED_EDGE_SWARM.md. Default window is development only.
Holdout stays unread unless --windows includes holdout.

    python scripts/run_invented_edge_swarm.py --data-dir ../data/eodhd/compact --sec-zip ../data/sec/companyfacts.zip --out research/out/invented_edge_swarm.json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.horizon_replay import DEFAULT_SLIPPAGE_BPS, replay_horizon  # noqa: E402
from research.invented_edge import (  # noqa: E402
    BOOKS,
    DEV_END,
    DEV_START,
    HOLD_START,
    signals_addition_drift,
    signals_buyback_shrink,
    signals_conservative_compounder,
    signals_deletion_bounce,
    signals_eps_beat_pullback,
    signals_monthly_random,
)
from research.sec_balance_book import build_balance_book, extract_balance_facts  # noqa: E402
from research.sec_eps_book import build_eps_book, extract_eps_facts  # noqa: E402
from sp1500_membership import load_membership_book  # noqa: E402

LOG = logging.getLogger("invented_edge_swarm")
BENCHMARKS = ["SPY", "QQQ", "VIX"]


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
    for sym in BENCHMARKS:
        path = etf_cache / f"{sym}.parquet"
        if path.exists():
            frame = pd.read_parquet(path)
            frames[sym] = frame[frame.index <= last_bar] if last_bar is not None else frame
    if "SPY" not in frames:
        raise SystemExit(f"SPY missing from {etf_cache}")
    return frames


def load_cik_map(data_dir: Path, tickers: list[str]) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    cik_map = pd.read_csv(data_dir / "cik_map.csv", dtype=str).dropna(subset=["cik"])
    cik_map["cik"] = cik_map["cik"].str.replace(r"\.0$", "", regex=True).str.zfill(10)
    cik_map["code"] = cik_map["code"].str.upper()
    cik_map = cik_map[cik_map["code"].isin(set(tickers))]
    code_by_cik: dict[str, list[str]] = {}
    for row in cik_map.itertuples():
        code_by_cik.setdefault(row.cik, []).append(row.code)
    return cik_map, code_by_cik


def pass_window(base: dict[str, Any], stress: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    exp = base.get("expectancy_r")
    pf = base.get("profit_factor")
    n = int(base.get("n_closed") or 0)
    stress_exp = stress.get("expectancy_r")
    if exp is None or exp < 0.3:
        reasons.append("expectancy_below_0.3R")
    if pf is None or pf < 1.4:
        reasons.append("profit_factor_below_1.4")
    if n < 100:
        reasons.append("fewer_than_100_closed_trades")
    if stress_exp is None or stress_exp < 0.0:
        reasons.append("slippage_2x_expectancy_negative")
    return (not reasons), reasons


def year_table(trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_year: dict[str, list[float]] = {}
    for trade in trades:
        year = str(trade["entry_date"])[:4]
        by_year.setdefault(year, []).append(float(trade["r"]))
    rows = []
    for year in sorted(by_year):
        rs = by_year[year]
        rows.append({"year": year, "n": len(rs), "avg_r": round(sum(rs) / len(rs), 4)})
    return rows


def top5_share(trades: list[dict[str, Any]]) -> float | None:
    if not trades:
        return None
    net = sum(float(t["r"]) for t in trades)
    if net == 0:
        return None
    top = sorted((float(t["r"]) for t in trades), reverse=True)[:5]
    return round(sum(top) / net, 4)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--etf-cache", type=Path, default=None)
    parser.add_argument("--sec-zip", type=Path, required=True)
    parser.add_argument("--eps-cache", type=Path, default=None)
    parser.add_argument("--balance-cache", type=Path, default=None)
    parser.add_argument("--windows", default="development")
    parser.add_argument("--books", default="all", help="Comma-separated book names, or 'all'")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    membership_path = args.data_dir / "membership_sp1500.csv"
    membership = load_membership_book(membership_path)
    if membership is None:
        raise SystemExit(f"membership file missing: {membership_path}")
    codes = sorted(pd.read_csv(membership_path)["ticker"].astype(str).str.upper().unique())
    etf_cache = args.etf_cache or args.data_dir / "eod_extra"
    frames = load_frames(args.data_dir, codes, etf_cache)
    tickers = [c for c in frames if c not in set(BENCHMARKS)]
    stock_frames = {c: frames[c] for c in tickers}
    calendar_idx = frames["SPY"].index
    calendar = [pd.Timestamp(d).date() for d in calendar_idx]
    LOG.info("Loaded %s tickers", len(tickers))

    cik_map, code_by_cik = load_cik_map(args.data_dir, tickers)
    eps_cache = args.eps_cache or args.sec_zip.parent / "eps_facts.parquet"
    if eps_cache.exists():
        eps_facts = pd.read_parquet(eps_cache)
    else:
        eps_facts = extract_eps_facts(args.sec_zip, cik_map["cik"].unique())
        eps_facts.to_parquet(eps_cache, index=False)
    eps = build_eps_book(eps_facts, code_by_cik)

    balance_cache = args.balance_cache or args.sec_zip.parent / "balance_facts.parquet"
    if balance_cache.exists():
        bal_facts = pd.read_parquet(balance_cache)
    else:
        LOG.info("Extracting balance-sheet facts for %s CIKs", cik_map["cik"].nunique())
        bal_facts = extract_balance_facts(args.sec_zip, cik_map["cik"].unique())
        bal_facts.to_parquet(balance_cache, index=False)
    balance = build_balance_book(bal_facts, code_by_cik)
    LOG.info("EPS symbols %s; balance symbols %s", len(eps.symbols), len(balance.symbols))

    windows = {
        "development": (DEV_START, DEV_END, DEV_END),
        "holdout": (HOLD_START, None, None),
    }
    wanted = [w for w in args.windows.split(",") if w]
    out: dict[str, Any] = {
        "universe": "sp1500",
        "rules": "docs/INVENTED_EDGE_SWARM.md",
        "tickers": len(tickers),
        "eps_symbols": len(eps.symbols),
        "balance_symbols": len(balance.symbols),
        "books": {},
    }

    builders = {
        "deletion_bounce": lambda spec, window: signals_deletion_bounce(
            stock_frames, membership, calendar, spec, window
        ),
        "addition_drift": lambda spec, window: signals_addition_drift(stock_frames, membership, calendar, spec, window),
        "buyback_shrink": lambda spec, window: signals_buyback_shrink(
            stock_frames, membership, calendar, spec, window, balance
        ),
        "conservative_compounder": lambda spec, window: signals_conservative_compounder(
            stock_frames, membership, calendar, spec, window, balance
        ),
        "eps_beat_pullback": lambda spec, window: signals_eps_beat_pullback(
            stock_frames, membership, calendar, spec, window, eps
        ),
        "monthly_random": lambda spec, window: signals_monthly_random(stock_frames, membership, calendar, spec, window),
    }

    wanted_books = None if args.books.strip() == "all" else {b.strip() for b in args.books.split(",") if b.strip()}
    existing: dict[str, Any] = {}
    if args.out.exists() and wanted_books is not None:
        existing = json.loads(args.out.read_text()).get("books") or {}
        out["books"] = dict(existing)

    for spec in BOOKS:
        if wanted_books is not None and spec.name not in wanted_books:
            continue
        row: dict[str, Any] = {"spec": {"hold_sessions": spec.hold_sessions, "max_stop_pct": spec.max_stop_pct}}
        for wname in wanted:
            start, end, sim_end = windows[wname]
            signals = builders[spec.name](spec, (start, end))
            n_sig = sum(len(v) for v in signals.values())
            base = replay_horizon(
                stock_frames,
                signals,
                calendar=calendar_idx,
                entry_start=start,
                entry_end=end,
                simulate_end=sim_end,
                slippage_bps=DEFAULT_SLIPPAGE_BPS,
            )
            stress = replay_horizon(
                stock_frames,
                signals,
                calendar=calendar_idx,
                entry_start=start,
                entry_end=end,
                simulate_end=sim_end,
                slippage_bps=DEFAULT_SLIPPAGE_BPS * 2.0,
            )
            ok, reasons = pass_window(base, stress)
            trades = base.pop("trades")
            stress_trades = stress.pop("trades")
            row[wname] = {
                "signals": n_sig,
                **{k: base[k] for k in base},
                "stress_2x_expectancy_r": stress.get("expectancy_r"),
                "stress_2x_profit_factor": stress.get("profit_factor"),
                "stress_n_closed": stress.get("n_closed"),
                "top5_r_share": top5_share(trades),
                "years": year_table(trades),
                "numeric_pass": ok,
                "fail_reasons": reasons,
            }
            LOG.info(
                "%s %s signals=%s n=%s exp=%s pf=%s 2x=%s pass=%s %s",
                spec.name,
                wname,
                n_sig,
                base["n_closed"],
                base["expectancy_r"],
                base["profit_factor"],
                stress.get("expectancy_r"),
                ok,
                reasons,
            )
            # Keep trades out of the summary JSON; they are large.
            _ = stress_trades
        out["books"][spec.name] = row
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2, default=str))
    LOG.info("Wrote %s", args.out)


if __name__ == "__main__":
    main()
