#!/usr/bin/env python3
"""Locked three-minds books on every liquid US common stock, delisted names included (research only).

Rules are ``research/three_minds.py`` unchanged (locked in 6d5f8c2); the five books are the same
MAIN + COMPARISONS as ``run_three_minds.py``. Nothing is tuned here. Only the universe changes,
declared before any run:

* Names: the EODHD US common-stock build (``build_us_all.py`` layout: ``compact/<CODE>.parquet``,
  ``cik_map.csv`` with code/cik/listing, ``build_summary.json``, ``sec/sic.jsonl``), same-CIK
  duplicate listings dropped as in ``run_stage2_breakout_v2_us_all.py``.
* Entry universe: the spec's own liquidity rule (close >= $10, prior-50 dollar volume >= $10M).
* RS rank and the SIC group index: percentile / equal-weight among names with prior-50 dollar
  volume >= $10M and close >= $3 that day (the v2 us_all group-index universe).
* Sector ETF: today's GICS for listed names when ``--gics`` is given, else SIC -> sector SPDR.
* Each trade is tagged in or outside the point-in-time S&P 1500 at entry; the outside slice is
  reported separately because the S&P 1500 names were already seen in development.

    python scripts/run_three_minds_us_all.py --data-dir ../data/eodhd/us_all \
        --sec-zip ../data/sec/companyfacts.zip --out research/out/three_minds_us_all.json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.stage2_breakout_v2 import group_stage2_table, stage2_flags  # noqa: E402
from research.three_minds import market_ok_series, rs_rank_table, symbol_arrays  # noqa: E402
from scripts.run_conviction_entry_search import BENCHMARKS, SECTOR_ETFS, V2_EXIT  # noqa: E402
from scripts.run_stage2_breakout_v2_us_all import GICS_TO_ETF, AllowAll, load_frame, sic_etf  # noqa: E402
from scripts.run_three_minds import COMPARISONS, MAIN, load_eps, score  # noqa: E402
from sp1500_membership import load_membership_book  # noqa: E402

LOG = logging.getLogger("three_minds_us_all")
RANK_MIN_DOLLAR_VOLUME = 10_000_000.0
RANK_MIN_PRICE = 3.0
DEFAULT_COMPACT = SKILL_DIR.parent / "data" / "eodhd" / "compact"


def normalize_code(code: Any) -> str:
    return str(code).strip().upper()


def normalize_per_code(per: dict[str, Any]) -> dict[str, Any]:
    """Key ``per_code`` the same way as ``cik_map`` codes (``ABC_old`` -> ``ABC_OLD``)."""
    return {normalize_code(code): info for code, info in per.items()}


def dedupe_codes(cmap: pd.DataFrame, per: dict[str, Any]) -> tuple[pd.DataFrame, list[list[str]]]:
    """One company under two codes with >60 overlapping days: keep the code whose bars run latest."""
    per = normalize_per_code(per)
    cmap = cmap.assign(code=cmap["code"].map(normalize_code))
    span = {c: (pd.Timestamp(per[c]["first"]), pd.Timestamp(per[c]["last"])) for c in cmap.code if per.get(c)}
    dupes: list[list[str]] = []
    for _, grp in cmap.dropna(subset=["cik"]).groupby("cik"):
        cs = sorted((c for c in grp.code if c in span), key=lambda c: span[c][1], reverse=True)
        kept: list[str] = []
        for c in cs:
            hit = next((k for k in kept if (min(span[k][1], span[c][1]) - max(span[k][0], span[c][0])).days > 60), None)
            if hit:
                dupes.append([c, hit])
            else:
                kept.append(c)
    drop = {a for a, _ in dupes}
    return cmap[~cmap.code.isin(drop) & cmap.code.isin(span)], dupes


def select_us_all_codes(
    cmap: pd.DataFrame, per: dict[str, Any], *, legacy_case: bool = False
) -> tuple[pd.DataFrame, list[list[str]], dict[str, Any]]:
    """Resolve the code list. ``legacy_case`` keeps the case-sensitive ``per_code`` lookup."""
    if legacy_case:
        cmap = cmap.assign(code=cmap["code"].astype(str).str.upper())
        per = {code: info for code, info in per.items() if code == normalize_code(code)}
    else:
        cmap = cmap.assign(code=cmap["code"].astype(str).map(normalize_code))
        per = normalize_per_code(per)
    kept, dupes = dedupe_codes(cmap, per)
    return kept, dupes, per


def prepare_us_all(args: Any, *, legacy_case: bool = False) -> dict[str, Any]:
    d = args.data_dir
    legacy = legacy_case
    cmap, dupes, per = select_us_all_codes(
        pd.read_csv(d / "cik_map.csv", dtype={"cik": str}),
        json.loads((d / "build_summary.json").read_text())["per_code"],
        legacy_case=legacy,
    )
    listing = dict(zip(cmap.code, cmap.listing))
    codes = sorted(cmap.code)
    LOG.info("Codes %s after dropping %s same-CIK duplicate listings", len(codes), len(dupes))

    sic_by_cik: dict[str, str] = {}
    for line in open(d / "sec" / "sic.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r.get("status") == 200 and r.get("sic") and str(r.get("sic")) not in ("", "0000", "None"):
            sic_by_cik[str(r["cik"]).zfill(10)] = str(r["sic"])
    sic = {
        code: sic_by_cik[cik.zfill(10)]
        for code, cik in zip(cmap.code, cmap.cik)
        if isinstance(cik, str) and cik.zfill(10) in sic_by_cik
    }
    gics: dict[str, str | None] = {}
    if args.gics and args.gics.exists():
        g = pd.read_csv(args.gics)
        gics = {
            str(t).upper().replace(".", "-"): GICS_TO_ETF.get(str(s).strip().lower())
            for t, s in zip(g.ticker, g.sector)
        }
    etf_of: dict[str, str] = {}
    for code in codes:
        e = gics.get(code) if listing.get(code) == "active" and "_" not in code else None
        e = e or sic_etf(sic.get(code))
        if e:
            etf_of[code] = e

    etf_cache = args.etf_cache or DEFAULT_COMPACT / "eod_extra"
    etfs: dict[str, pd.DataFrame] = {}
    for sym in BENCHMARKS + SECTOR_ETFS:
        p = etf_cache / f"{sym}.parquet"
        if not p.exists():
            raise SystemExit(f"benchmark {sym} missing from {etf_cache}; the kill switch would block every day")
        etfs[sym] = load_frame(p)

    frames: dict[str, pd.DataFrame] = {}
    files = {} if legacy else {normalize_code(p.stem): p for p in (d / "compact").glob("*.parquet")}
    for code in codes:
        p = d / "compact" / f"{code}.parquet" if legacy else files.get(code)
        if p is not None and p.exists():
            f = load_frame(p)
            frames[code] = f[~f.index.duplicated()]
    last_bar = max(f.index.max() for f in frames.values())
    cal = etfs["SPY"].index[etfs["SPY"].index <= last_bar]
    for sym in etfs:
        etfs[sym] = etfs[sym][etfs[sym].index <= last_bar]

    closes: dict[str, np.ndarray] = {}
    members: dict[str, np.ndarray] = {}
    tradable: list[str] = []
    for code, f in frames.items():
        dv = (f["close"] * f["volume"]).rolling(50, min_periods=50).mean().shift(1)
        liq = (dv >= RANK_MIN_DOLLAR_VOLUME) & (f["close"] >= RANK_MIN_PRICE)
        if not bool(liq.any()):
            continue
        closes[code] = f["close"].reindex(cal).to_numpy(dtype="float64")
        members[code] = liq.reindex(cal).fillna(False).to_numpy(dtype=bool)
        if bool(((dv >= MAIN.min_dollar_volume) & (f["close"] >= MAIN.min_price)).any()):
            tradable.append(code)
    frames = {c: frames[c] for c in tradable}
    LOG.info("Rank universe %s names; %s ever pass the entry liquidity rule", len(closes), len(tradable))

    closes_df = pd.DataFrame(closes, index=cal)
    members_df = pd.DataFrame(members, index=cal)
    events = (
        json.loads((d / "distribution_events.json").read_text()) if (d / "distribution_events.json").exists() else []
    )
    bad: dict[str, list[pd.Timestamp]] = {}
    for e in events:
        bad.setdefault(e["code"] if legacy else normalize_code(e["code"]), []).append(pd.Timestamp(e["date"]))
    group_sic = {c: s for c, s in sic.items() if c in closes}
    f3, n3, f2, n2 = group_stage2_table(
        closes_df[list(group_sic)], members_df[list(group_sic)], group_sic, bad_returns=bad
    )
    ranks = rs_rank_table(closes_df, members_df)
    del closes, members, closes_df, members_df

    to_dict = lambda s: {pd.Timestamp(k).date(): v for k, v in s.items()}  # noqa: E731
    f3d = {k: to_dict(v) for k, v in f3.items()}
    n3d = {k: to_dict(v) for k, v in n3.items()}
    f2d = {k: to_dict(v) for k, v in f2.items()}
    n2d = {k: to_dict(v) for k, v in n2.items()}
    etf_flags: dict[str, dict[date, bool]] = {}
    for etf in SECTOR_ETFS:
        c = etfs[etf]["close"].astype(float)
        ok = c.rolling(150, min_periods=150).mean().shift(20).notna()
        etf_flags[etf] = {pd.Timestamp(k).date(): bool(v) for k, v in stage2_flags(c)[ok].items()}

    def tailwind(symbol: str, day: date) -> tuple[bool | None, bool | None]:
        etf = etf_of.get(symbol)
        sector_ok = etf_flags.get(etf, {}).get(day) if etf else None
        code = sic.get(symbol)
        group_ok = None
        if code:
            if n3d.get(code[:3], {}).get(day, 0) >= 5:
                group_ok = bool(f3d[code[:3]].get(day, False))
            elif n2d.get(code[:2], {}).get(day, 0) >= 5:
                group_ok = bool(f2d[code[:2]].get(day, False))
        return sector_ok, group_ok

    eps_cache = args.eps_cache or args.sec_zip.parent / "eps_facts_us_all.parquet"
    eps, eps_cov = load_eps(d, args.sec_zip, eps_cache, tradable)
    LOG.info("EPS coverage %s", eps_cov)
    market = market_ok_series(etfs["SPY"]["close"].astype(float))
    rank_of = {
        sym: {pd.Timestamp(k).date(): float(v) for k, v in ranks[sym].items() if np.isfinite(v)} for sym in tradable
    }
    del ranks
    arrays = {sym: symbol_arrays(frames[sym]) for sym in tradable}
    frames.update(etfs)
    flagged = {c for c, info in per.items() if info and info.get("big_jumps")}
    return {
        "args": args,
        "frames": frames,
        "membership": AllowAll(),
        "delisted": {c for c, s in listing.items() if s == "delisted"},
        "flagged": flagged,
        "tickers": tradable,
        "events": events,
        "tailwind": tailwind,
        "eps": eps,
        "eps_cov": eps_cov,
        "market_ok": {pd.Timestamp(k).date(): bool(v) for k, v in market.items()},
        "arrays": arrays,
        "rank_of": rank_of,
        "universe_scope": "us_all_with_delisted_prices",
        "replay_signal_names_only": True,
        "windows": {
            "development": (date.fromisoformat(args.dev_start), date.fromisoformat(args.dev_end)),
            "holdout": (date.fromisoformat(args.hold_start), None),
        },
        "meta": {
            "codes": len(codes),
            "same_cik_dupes": len(dupes),
            "sic_known": len(sic),
            "sector_mapped": len(etf_of),
            "rank_universe": len(group_sic),
            "tradable": len(tradable),
            "sic3_groups": len(f3),
            "sic2_groups": len(f2),
        },
    }


def outside_slice(trades: list[dict[str, Any]]) -> dict[str, Any]:
    out = [t for t in trades if not t["in_sp1500_at_entry"]]
    wins = sum(t["r"] for t in out if t["r"] > 0)
    losses = -sum(t["r"] for t in out if t["r"] < 0)
    return {
        "n": len(out),
        "expectancy_r": (sum(t["r"] for t in out) / len(out)) if out else None,
        "profit_factor": (wins / losses) if losses > 0 else None,
        "net_r": float(sum(t["r"] for t in out)),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--etf-cache", type=Path, default=None, help="Defaults to data/eodhd/compact/eod_extra")
    parser.add_argument("--sec-zip", type=Path, required=True)
    parser.add_argument(
        "--eps-cache", type=Path, default=None, help="Defaults to <sec-zip dir>/eps_facts_us_all.parquet"
    )
    parser.add_argument("--sp-membership", type=Path, default=DEFAULT_COMPACT / "membership_sp1500.csv")
    parser.add_argument("--gics", type=Path, default=None)
    parser.add_argument("--dev-start", default="2012-04-01")
    parser.add_argument("--dev-end", default="2019-12-31")
    parser.add_argument("--hold-start", default="2020-01-01")
    parser.add_argument("--variants", default="all", help="'main' or 'all'")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    sp = load_membership_book(args.sp_membership)
    if sp is None:
        raise SystemExit(f"S&P 1500 membership missing: {args.sp_membership}")
    ctx = prepare_us_all(args)
    specs = (MAIN,) + (COMPARISONS if args.variants == "all" else ())
    out: dict[str, Any] = {
        "universe": "us_all_common_liquid",
        "universe_scope": "every US common stock with daily bars, delisted names included",
        "rules_commit": "6d5f8c2",
        "eps": ctx["eps_cov"],
        "meta": ctx["meta"],
        "distribution_drops": ctx["events"],
        "exit": V2_EXIT.describe(),
        "variants": {},
    }
    for spec in specs:
        row: dict[str, Any] = {"spec": asdict(spec)}
        for wname in ("development", "holdout"):
            res = score(ctx, spec, wname)
            for t in res["trades"]:
                t["in_sp1500_at_entry"] = sp.allows(t["symbol"], date.fromisoformat(str(t["entry_date"])[:10]))
            res["outside_sp1500"] = outside_slice(res["trades"])
            LOG.info("%s %s outside S&P 1500 %s", spec.name, wname, res["outside_sp1500"])
            row[wname] = res
        out["variants"][spec.name] = row
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2, default=str))
    LOG.info("Wrote %s", args.out)


if __name__ == "__main__":
    main()
