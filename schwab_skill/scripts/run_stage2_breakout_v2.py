#!/usr/bin/env python3
"""Replay Sam's Stage 2 breakout v2 on the point-in-time S&P 400/600 universe (research only).

Rules live in ``research/stage2_breakout_v2.py`` and are locked; the four sensitivity
variants below were declared before any holdout run and are reported, not chosen from.
Same data, membership, fundamentals, liquidity floor, sizing envelope, slippage and exit
(a third at +2R, trail under the 50-day) as stage2.

Data error handling: one-day drops over 70% that sit within 3 sessions of a dividend of at
least half the prior close (liquidating / special distributions EODHD's prices do not add
back) are listed, and any trade open across one is excluded from the results.

    python scripts/run_stage2_breakout_v2.py --data-dir <compact> --out stage2_v2.json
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
    _features,
    run_clean_replay,
)
from research.stage2_breakout_v2 import (  # noqa: E402
    Stage2V2Spec,
    group_stage2_table,
    new_stats,
    stage2_flags,
    stage2_v2_signals,
)
from scripts.run_conviction_entry_search import BENCHMARKS, SECTOR_ETFS, V2_EXIT  # noqa: E402
from scripts.run_conviction_v3_pit_universe import load_frames, load_fundamentals, summarize  # noqa: E402
from sp1500_membership import load_membership_book  # noqa: E402

LOG = logging.getLogger("stage2_breakout_v2")
MAIN = Stage2V2Spec()
SENSITIVITY = (
    replace(MAIN, name="tranche_a_only", tranches="a_only"),
    replace(MAIN, name="tranche_b_only", tranches="b_only"),
    replace(MAIN, name="no_sector_rule", tailwind="none"),
    replace(MAIN, name="sector_etf_only", tailwind="sector"),
)


def scan_distribution_drops(
    frames: dict[str, pd.DataFrame], dividends: pd.DataFrame, *, drop: float = 0.70, share: float = 0.5, window: int = 3
) -> list[dict[str, Any]]:
    """One-day close drops over ``drop`` with a dividend >= ``share`` x prior close within ``window`` days."""
    div = dividends.copy()
    div["code"] = div["code"].astype(str).str.upper().str.replace(r"\.US$", "", regex=True)
    div["date"] = pd.to_datetime(div["date"])
    div["value"] = pd.to_numeric(div["value"], errors="coerce")
    by_code = {k: g for k, g in div.groupby("code")}
    out = []
    for code, frame in frames.items():
        close = frame["close"].astype(float)
        ret = close / close.shift(1) - 1.0
        for when in ret.index[ret < -drop]:
            prev = float(close.shift(1).loc[when])
            g = by_code.get(code)
            if g is None:
                continue
            near = g[(g["date"] - pd.Timestamp(when)).abs() <= pd.Timedelta(days=window)]
            near = near[near["value"] >= share * prev]
            if len(near):
                out.append(
                    {
                        "code": code,
                        "date": pd.Timestamp(when).date().isoformat(),
                        "prev_close": round(prev, 4),
                        "close": round(float(close.loc[when]), 4),
                        "distribution": float(near["value"].max()),
                    }
                )
    return sorted(out, key=lambda r: (r["date"], r["code"]))


def drop_spanning(
    trades: list[dict[str, Any]], events: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    keep, cut = [], []
    for t in trades:
        hit = any(e["code"] == t["symbol"] and t["entry_date"] < e["date"] <= t["exit_date"] for e in events)
        (cut if hit else keep).append(t)
    return keep, cut


def build_tailwind(
    data_dir: Path, frames: dict[str, pd.DataFrame], events: list[dict[str, Any]]
) -> tuple[Any, dict[str, Any]]:
    sector = pd.read_csv(data_dir / "sector_map.csv", dtype=str)
    etf_of = {str(r.code).upper(): str(r.etf) for r in sector.itertuples() if isinstance(r.etf, str) and r.etf}
    etf_flags: dict[str, dict[date, bool]] = {}
    for etf in SECTOR_ETFS:
        if etf in frames:
            f = stage2_flags(frames[etf]["close"].astype(float))
            sma_ok = frames[etf]["close"].rolling(150, min_periods=150).mean().shift(20).notna()
            etf_flags[etf] = {pd.Timestamp(d).date(): bool(v) for d, v in f[sma_ok].items()}

    cik = pd.read_csv(data_dir / "cik_map.csv", dtype=str)
    sic_json = json.loads((data_dir / "provenance" / "sec_submissions_sic.json").read_text())
    sic: dict[str, str] = {}
    for r in cik.itertuples():
        if isinstance(r.cik, str) and r.cik:
            rec = sic_json.get(r.cik.replace(".0", "").zfill(10)) or {}
            code = str(rec.get("sic") or "").strip()
            if code and code != "0000":
                sic[str(r.code).upper()] = code
    book = load_membership_book(data_dir / "membership_sp1500.csv")
    cal = frames["SPY"].index
    closes, members = {}, {}
    for code in sorted(sic):
        path = data_dir / "eod" / f"{code}.parquet"
        if not path.exists():
            continue
        c = pd.read_parquet(path, columns=["close"])["close"].astype(float)
        c = c[~c.index.duplicated()].reindex(cal)
        mask = np.zeros(cal.size, dtype=bool)
        days = np.array([d.date() for d in cal])
        for s, e in book.intervals.get(code, []):
            mask |= (days >= s) & (days <= e)
        closes[code] = c
        members[code] = mask
    closes_df = pd.DataFrame(closes, index=cal)
    members_df = pd.DataFrame(members, index=cal)
    bad = {}
    for e in events:
        bad.setdefault(e["code"], []).append(pd.Timestamp(e["date"]))
    f3, n3, f2, n2 = group_stage2_table(closes_df, members_df, sic, bad_returns=bad)
    to_dict = lambda s: {pd.Timestamp(d).date(): v for d, v in s.items()}  # noqa: E731
    f3d = {k: to_dict(v) for k, v in f3.items()}
    n3d = {k: to_dict(v) for k, v in n3.items()}
    f2d = {k: to_dict(v) for k, v in f2.items()}
    n2d = {k: to_dict(v) for k, v in n2.items()}
    level_used = {"sic3": 0, "sic2": 0, "none": 0}

    def tailwind(symbol: str, day: date) -> tuple[bool | None, bool | None]:
        etf = etf_of.get(symbol)
        sector_ok = etf_flags.get(etf, {}).get(day) if etf else None
        code = sic.get(symbol)
        group_ok = None
        if code:
            if n3d.get(code[:3], {}).get(day, 0) >= 5:
                group_ok = bool(f3d[code[:3]].get(day, False))
                level_used["sic3"] += 1
            elif n2d.get(code[:2], {}).get(day, 0) >= 5:
                group_ok = bool(f2d[code[:2]].get(day, False))
                level_used["sic2"] += 1
            else:
                level_used["none"] += 1
        return sector_ok, group_ok

    meta = {
        "sector_mapped_names": len(etf_of),
        "sic_names": len(sic),
        "group_universe": "S&P 1500 point-in-time members with an SEC SIC code",
        "sic3_groups": len(f3),
        "sic2_groups": len(f2),
        "group_level_lookups": level_used,
    }
    return tailwind, meta


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--universe", default="sp400_sp600", choices=["sp400_sp600", "sp500", "sp1500"])
    parser.add_argument("--etf-cache", type=Path, default=SKILL_DIR / "research" / "cache" / "paper_book_clean")
    parser.add_argument("--facts", type=Path, default=Path("/tmp/sec_hf/facts.parquet"))
    parser.add_argument("--companies", type=Path, default=Path("/tmp/sec_hf/companies.parquet"))
    parser.add_argument("--dividends", type=Path, default=Path("/workspace/eodhd-data/actions/dividends.parquet"))
    parser.add_argument("--dev-start", default="2012-04-01")
    parser.add_argument("--dev-end", default="2019-12-31")
    parser.add_argument("--hold-start", default="2020-01-01")
    parser.add_argument("--windows", default="development,holdout")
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
    if args.dividends.exists():
        events = scan_distribution_drops({k: frames[k] for k in tickers}, pd.read_parquet(args.dividends))
    else:
        events = pd.read_csv(args.data_dir / "distribution_drops.csv").to_dict("records")
    LOG.info("Distribution drops excluded: %s", events)
    tailwind, tail_meta = build_tailwind(args.data_dir, frames, events)
    fundamentals, fcov = load_fundamentals(
        pd.read_csv(args.data_dir / "cik_map.csv"), tickers, args.facts, args.companies
    )
    feats = {sym: _features(frames[sym]) for sym in tickers}
    feats = {k: v for k, v in feats.items() if v is not None}
    LOG.info("Universe %s: %s tickers, fundamentals %s, tailwind %s", args.universe, len(feats), fcov, tail_meta)

    windows = {
        "development": (date.fromisoformat(args.dev_start), date.fromisoformat(args.dev_end)),
        "holdout": (date.fromisoformat(args.hold_start), None),
    }
    wanted = [w for w in args.windows.split(",") if w]
    specs = (MAIN,) + (SENSITIVITY if args.variants == "all" else ())
    out: dict[str, Any] = {
        "universe": args.universe,
        "fundamentals": fcov,
        "tickers": len(feats),
        "tailwind": tail_meta,
        "distribution_drops": events,
        "variants": {},
    }
    if args.out.exists():
        prior = json.loads(args.out.read_text())
        out["variants"] = prior.get("variants", {})
    for spec in specs:
        row: dict[str, Any] = dict(out["variants"].get(spec.name, {}))
        row["spec"] = asdict(spec)
        for wname in wanted:
            start, end = windows[wname]
            stats = new_stats()
            details: list[dict[str, Any]] = []
            signals = {}
            for sym, feat in feats.items():
                sig = stage2_v2_signals(
                    feat,
                    spec,
                    symbol=sym,
                    fundamentals=fundamentals,
                    allows=membership.allows,
                    window=(start, end),
                    stats=stats,
                    tailwind=tailwind,
                    details=details,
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

            base, stress = run(DEFAULT_SLIPPAGE_BPS), run(DEFAULT_SLIPPAGE_BPS * 2.0)
            base["conviction"]["trades"], cut = drop_spanning(base["conviction"]["trades"], events)
            stress["conviction"]["trades"], _ = drop_spanning(stress["conviction"]["trades"], events)
            res = summarize(base, stress, delisted, flagged)
            res["signal_stats"] = stats
            res["excluded_distribution_trades"] = cut
            res["tranche_b_filled"] = sum(1 for t in res["trades"] if t.get("addon_filled"))
            by_key = {(d["symbol"], d["signal_date"]): d for d in details}
            by_b = {(d["symbol"], d["b_signal_date"]): d for d in details if d["b_signal_date"]}
            for t in res["trades"]:
                d = by_key.get((t["symbol"], t["signal_date"])) or by_b.get((t["symbol"], t["signal_date"]))
                if d:
                    t["setup"] = d
            paths: dict[str, int] = {}
            for t in res["trades"]:
                p = str((t.get("setup") or {}).get("tailwind_path"))
                paths[p] = paths.get(p, 0) + 1
            res["trade_tailwind_paths"] = paths
            row[wname] = res
            LOG.info(
                "%s %s n=%s B=%s exp=%.3f pf=%.3f top5=%.3f ddR=%.2f hold=%s stress=%s pass=%s cut=%s stats=%s paths=%s",
                spec.name,
                wname,
                res["n_closed"],
                res["tranche_b_filled"],
                res["expectancy_r"] or 0,
                res["profit_factor"] or 0,
                res["top5_r_share"] or 0,
                res["max_drawdown_r"],
                res["median_hold_days"],
                res["stress_2x_expectancy_r"],
                res["numeric_pass"],
                len(cut),
                stats,
                paths,
            )
        out["variants"][spec.name] = row
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2, default=str))
    LOG.info("Wrote %s", args.out)


if __name__ == "__main__":
    main()
