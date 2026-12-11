#!/usr/bin/env python3
"""Stage 2 breakout v2 on every liquid US common stock, delisted names included (research only).

Rules are ``research/stage2_breakout_v2.py`` unchanged (locked in b54b3e5 / 5a5f4d5). Only the universe changes:
any US-listed common stock (EODHD US list, active + delisted, OTC/pink/ETF/fund/warrant/unit/preferred/right
dropped) whose prior-50-session dollar volume is >= $10M on the signal day (the v2 liquidity rule, now the only
universe gate). No market-cap filter. Data is built by /workspace/eodhd-data/us_all/build_us_all.py.

Tailwind group index: the v2 rule (SIC-3, SIC-2 fallback under 5 members, equal-weight PIT members, above a
rising 150-day SMA) with "members" = names in this universe that day (prior-50 dollar volume >= $10M, close >= $3).
Sector ETF: today's GICS sector for currently listed names when known, else the SIC -> sector ETF table v2 used.

Declared sensitivity (before any run): floor_20m ($20M dollar-volume floor) and no_tailwind.

    python scripts/run_stage2_breakout_v2_us_all.py --data-dir /workspace/eodhd-data/us_all --out us_all.json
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

from research.paper_book_clean_replay import DEFAULT_SLIPPAGE_BPS, _features, run_clean_replay  # noqa: E402
from research.stage2_breakout_v2 import (  # noqa: E402
    Stage2V2Spec,
    group_stage2_table,
    new_stats,
    stage2_flags,
    stage2_v2_signals,
)
from scripts.run_conviction_entry_search import BENCHMARKS, SECTOR_ETFS, V2_EXIT  # noqa: E402
from scripts.run_conviction_v3_pit_universe import load_fundamentals, summarize  # noqa: E402
from scripts.run_stage2_breakout_v2 import drop_spanning  # noqa: E402

LOG = logging.getLogger("stage2_v2_us_all")
MAIN = Stage2V2Spec(name="stage2_v2_us_all")
SENSITIVITY = (
    replace(MAIN, name="floor_20m", min_dollar_volume=20_000_000.0),
    replace(MAIN, name="no_tailwind", tailwind="none"),
)
GICS_TO_ETF = {
    "communication services": "XLC",
    "consumer discretionary": "XLY",
    "consumer staples": "XLP",
    "energy": "XLE",
    "financials": "XLF",
    "health care": "XLV",
    "industrials": "XLI",
    "information technology": "XLK",
    "materials": "XLB",
    "real estate": "XLRE",
    "utilities": "XLU",
}
SIC_ETF = [
    ((100, 999), "XLP"),
    ((1000, 1099), "XLB"),
    ((1200, 1399), "XLE"),
    ((1400, 1499), "XLB"),
    ((1500, 1529), "XLI"),
    ((1530, 1531), "XLY"),
    ((1540, 1799), "XLI"),
    ((2000, 2199), "XLP"),
    ((2200, 2399), "XLY"),
    ((2400, 2499), "XLB"),
    ((2500, 2599), "XLY"),
    ((2600, 2699), "XLB"),
    ((2700, 2799), "XLC"),
    ((2800, 2829), "XLB"),
    ((2830, 2836), "XLV"),
    ((2840, 2844), "XLP"),
    ((2845, 2899), "XLB"),
    ((2900, 2999), "XLE"),
    ((3000, 3010), "XLB"),
    ((3011, 3011), "XLY"),
    ((3012, 3099), "XLB"),
    ((3100, 3199), "XLY"),
    ((3200, 3399), "XLB"),
    ((3400, 3569), "XLI"),
    ((3570, 3579), "XLK"),
    ((3580, 3629), "XLI"),
    ((3630, 3659), "XLY"),
    ((3660, 3679), "XLK"),
    ((3680, 3699), "XLI"),
    ((3710, 3716), "XLY"),
    ((3717, 3749), "XLI"),
    ((3750, 3759), "XLY"),
    ((3760, 3769), "XLI"),
    ((3770, 3799), "XLY"),
    ((3800, 3819), "XLI"),
    ((3820, 3829), "XLK"),
    ((3840, 3851), "XLV"),
    ((3852, 3869), "XLK"),
    ((3870, 3999), "XLY"),
    ((4000, 4799), "XLI"),
    ((4800, 4899), "XLC"),
    ((4900, 4952), "XLU"),
    ((4953, 4959), "XLI"),
    ((4960, 4999), "XLU"),
    ((5000, 5044), "XLI"),
    ((5045, 5045), "XLK"),
    ((5046, 5121), "XLI"),
    ((5122, 5122), "XLV"),
    ((5123, 5139), "XLI"),
    ((5140, 5159), "XLP"),
    ((5160, 5170), "XLI"),
    ((5171, 5172), "XLE"),
    ((5173, 5199), "XLI"),
    ((5200, 5410), "XLY"),
    ((5411, 5411), "XLP"),
    ((5412, 5911), "XLY"),
    ((5912, 5912), "XLP"),
    ((5913, 5999), "XLY"),
    ((6000, 6499), "XLF"),
    ((6500, 6553), "XLRE"),
    ((6700, 6797), "XLF"),
    ((6798, 6798), "XLRE"),
    ((6799, 6799), "XLF"),
    ((7000, 7299), "XLY"),
    ((7300, 7310), "XLI"),
    ((7311, 7319), "XLC"),
    ((7320, 7369), "XLI"),
    ((7370, 7379), "XLK"),
    ((7380, 7499), "XLI"),
    ((7500, 7799), "XLY"),
    ((7800, 7899), "XLC"),
    ((7900, 7999), "XLY"),
    ((8000, 8099), "XLV"),
    ((8100, 8699), "XLY"),
    ((8700, 8730), "XLI"),
    ((8731, 8731), "XLV"),
    ((8732, 8999), "XLI"),
]


def sic_etf(sic: str | None) -> str | None:
    try:
        x = int(str(sic))
    except (TypeError, ValueError):
        return None
    for (a, b), etf in SIC_ETF:
        if a <= x <= b:
            return etf
    return None


class AllowAll:
    """Universe gate is the signal-day liquidity rule inside the signal code; membership allows every name."""

    closed_symbols: frozenset[str] = frozenset()
    intervals: dict[str, list[tuple[date, date]]] = {}

    def allows(self, symbol: str, when: date) -> bool:  # noqa: ARG002
        return True


def load_frame(path: Path) -> pd.DataFrame:
    f = pd.read_parquet(path)
    return f.loc[:, ["open", "high", "low", "close", "volume"]].dropna(subset=["close"])


def main(
    main_spec: Stage2V2Spec = MAIN,
    sensitivity: tuple[Stage2V2Spec, ...] = SENSITIVITY,
    universe: str = "us_all_common_liquid",
) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--etf-cache", type=Path, default=SKILL_DIR / "research" / "cache" / "paper_book_clean")
    parser.add_argument("--facts", type=Path, default=Path("/tmp/sec_hf/facts.parquet"))
    parser.add_argument("--companies", type=Path, default=Path("/tmp/sec_hf/companies.parquet"))
    parser.add_argument(
        "--sp-spells", type=Path, default=Path("/workspace/eodhd-data/constituents/membership_spells.parquet")
    )
    parser.add_argument("--gics", type=Path, default=Path("/workspace/tb_newsys/gics_sectors.csv"))
    parser.add_argument("--dev-start", default="2012-04-01")
    parser.add_argument("--dev-end", default="2019-12-31")
    parser.add_argument("--hold-start", default="2020-01-01")
    parser.add_argument("--variants", default="all")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    d = args.data_dir
    cmap = pd.read_csv(d / "cik_map.csv", dtype={"cik": str})
    per = json.loads((d / "build_summary.json").read_text())["per_code"]
    # one company listed under two codes (e.g. MNMD -> DFTX with different split histories): same CIK and >60
    # overlapping days -> keep the code whose bars run latest
    span = {c: (pd.Timestamp(per[c]["first"]), pd.Timestamp(per[c]["last"])) for c in cmap.code if per.get(c)}
    same_cik_dupes: list[list[str]] = []
    for cik, grp in cmap.dropna(subset=["cik"]).groupby("cik"):
        cs = sorted((c for c in grp.code if c in span), key=lambda c: span[c][1], reverse=True)
        kept: list[str] = []
        for c in cs:
            hit = next((k for k in kept if (min(span[k][1], span[c][1]) - max(span[k][0], span[c][0])).days > 60), None)
            if hit:
                same_cik_dupes.append([c, hit])
            else:
                kept.append(c)
    drop = {a for a, _ in same_cik_dupes}
    cmap = cmap[~cmap.code.isin(drop) & cmap.code.isin(span)]
    listing = dict(zip(cmap.code, cmap.listing))
    codes = sorted(cmap.code)
    LOG.info("Codes %s after dropping %s same-CIK duplicate listings", len(codes), len(drop))
    sic: dict[str, str] = {}
    sic_by_cik: dict[str, str] = {}
    for line in open(d / "sec" / "sic.jsonl"):
        r = json.loads(line)
        if r.get("status") == 200 and r.get("sic") and str(r.get("sic")) not in ("", "0000", "None"):
            sic_by_cik[str(r["cik"]).zfill(10)] = str(r["sic"])
    for code, cik in zip(cmap.code, cmap.cik):
        if isinstance(cik, str) and cik.zfill(10) in sic_by_cik:
            sic[code] = sic_by_cik[cik.zfill(10)]
    gics = {}
    if args.gics.exists():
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

    # Pass 1: calendar, closes and universe membership (liquidity) for the group index; last bar.
    spy = pd.read_parquet(args.etf_cache / "SPY.parquet")
    last_bar = None
    closes: dict[str, np.ndarray] = {}
    members: dict[str, np.ndarray] = {}
    cal = None
    for code in codes:
        f = load_frame(d / "compact" / f"{code}.parquet")
        last_bar = f.index.max() if last_bar is None else max(last_bar, f.index.max())
    cal = spy.index[spy.index <= last_bar]
    for code in codes:
        if code not in sic:
            continue
        f = load_frame(d / "compact" / f"{code}.parquet")
        f = f[~f.index.duplicated()]
        dv = (f["close"] * f["volume"]).rolling(50, min_periods=50).mean().shift(1)
        liq = (dv >= 10_000_000.0) & (f["close"] >= 3.0)
        if not bool(liq.any()):
            continue
        closes[code] = f["close"].reindex(cal).to_numpy(dtype="float32")
        members[code] = liq.reindex(cal).fillna(False).to_numpy(dtype=bool)
    LOG.info("Group-index names: %s of %s codes (SIC known %s)", len(closes), len(codes), len(sic))
    events = (
        json.loads((d / "distribution_events.json").read_text()) if (d / "distribution_events.json").exists() else []
    )
    bad = {}
    for e in events:
        bad.setdefault(e["code"], []).append(pd.Timestamp(e["date"]))
    f3, n3, f2, n2 = group_stage2_table(
        pd.DataFrame(closes, index=cal), pd.DataFrame(members, index=cal), sic, bad_returns=bad
    )
    del closes, members
    to_dict = lambda s: {pd.Timestamp(k).date(): v for k, v in s.items()}  # noqa: E731
    f3d = {k: to_dict(v) for k, v in f3.items()}
    n3d = {k: to_dict(v) for k, v in n3.items()}
    f2d = {k: to_dict(v) for k, v in f2.items()}
    n2d = {k: to_dict(v) for k, v in n2.items()}
    etfs: dict[str, pd.DataFrame] = {}
    for sym in BENCHMARKS + SECTOR_ETFS:
        p = args.etf_cache / f"{sym}.parquet"
        if p.exists():
            fr = pd.read_parquet(p)
            etfs[sym] = fr[fr.index <= last_bar]
    etf_flags: dict[str, dict[date, bool]] = {}
    for etf in SECTOR_ETFS:
        if etf in etfs:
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

    fundamentals, fcov = load_fundamentals(cmap, codes, args.facts, args.companies)
    LOG.info("Fundamentals %s", fcov)
    windows = {
        "development": (date.fromisoformat(args.dev_start), date.fromisoformat(args.dev_end)),
        "holdout": (date.fromisoformat(args.hold_start), None),
    }
    specs = (main_spec,) + (sensitivity if args.variants == "all" else ())
    allow = AllowAll()
    # Pass 2: signals for every spec x window, streaming symbols.
    sigs = {(s.name, w): {} for s in specs for w in windows}
    stats = {(s.name, w): new_stats() for s in specs for w in windows}
    details = {(s.name, w): [] for s in specs for w in windows}
    for i, code in enumerate(codes):
        feat = _features(load_frame(d / "compact" / f"{code}.parquet"))
        if feat is None:
            continue
        for s in specs:
            for w, win in windows.items():
                out = stage2_v2_signals(
                    feat,
                    s,
                    symbol=code,
                    fundamentals=fundamentals,
                    allows=allow.allows,
                    window=win,
                    stats=stats[(s.name, w)],
                    tailwind=tailwind,
                    details=details[(s.name, w)],
                )
                if out:
                    sigs[(s.name, w)][code] = out
        if i % 2000 == 0:
            LOG.info("signals %s/%s", i, len(codes))
    need = sorted({c for v in sigs.values() for c in v})
    frames = {c: load_frame(d / "compact" / f"{c}.parquet") for c in need}
    frames.update(etfs)
    LOG.info("Names with any signal: %s", len(need))

    sp = pd.read_parquet(args.sp_spells)
    spells: dict[str, list[tuple[pd.Timestamp, pd.Timestamp]]] = {}
    for r in sp.itertuples():
        a = pd.Timestamp(r.start_date) if isinstance(r.start_date, str) and r.start_date else pd.Timestamp("1900-01-01")
        b = pd.Timestamp(r.end_date) if isinstance(r.end_date, str) and r.end_date else pd.Timestamp("2100-01-01")
        spells.setdefault(r.code, []).append((a, b))

    def in_sp1500(sym: str, when: str) -> bool:
        t = pd.Timestamp(when)
        return any(a <= t <= b for a, b in spells.get(sym, []))

    delisted = {c for c, status in listing.items() if status == "delisted"}
    out: dict[str, Any] = {
        "universe": universe,
        "codes": len(codes),
        "sic_known": len(sic),
        "sector_mapped": len(etf_of),
        "fundamentals": fcov,
        "same_cik_dupes": same_cik_dupes,
        "distribution_drops": events,
        "slippage_bps": DEFAULT_SLIPPAGE_BPS,
        "variants": {},
    }
    for s in specs:
        row: dict[str, Any] = {"spec": asdict(s)}
        for w, (start, end) in windows.items():
            signals = sigs[(s.name, w)]

            def run(slip: float) -> dict[str, Any]:
                return run_clean_replay(
                    {c: frames[c] for c in list(signals) + list(etfs)},
                    slippage_bps=slip,
                    membership=allow,
                    price_basis="split_only",
                    min_dollar_volume=s.min_dollar_volume,
                    etfs=SECTOR_ETFS,
                    universe_scope="us_all_with_delisted_prices",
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
            res = summarize(base, stress, delisted, set())
            res["signal_stats"] = stats[(s.name, w)]
            res["signal_names"] = len(signals)
            res["excluded_distribution_trades"] = cut
            res["tranche_b_filled"] = sum(1 for t in res["trades"] if t.get("addon_filled"))
            by_key = {(x["symbol"], x["signal_date"]): x for x in details[(s.name, w)]}
            for t in res["trades"]:
                t["in_sp1500_at_entry"] = in_sp1500(t["symbol"], t["entry_date"])
                if (t["symbol"], t["signal_date"]) in by_key:
                    t["setup"] = by_key[(t["symbol"], t["signal_date"])]
            res["trades_outside_sp1500"] = sum(1 for t in res["trades"] if not t["in_sp1500_at_entry"])
            res["net_r_outside_sp1500"] = float(sum(t["r"] for t in res["trades"] if not t["in_sp1500_at_entry"]))
            res["signals_detail"] = details[(s.name, w)] if s is main_spec else None
            row[w] = res
            LOG.info(
                "%s %s n=%s B=%s exp=%.3f pf=%.3f top5=%.3f ddR=%.2f hold=%s stress=%s pass=%s outside=%s cut=%s",
                s.name,
                w,
                res["n_closed"],
                res["tranche_b_filled"],
                res["expectancy_r"] or 0,
                res["profit_factor"] or 0,
                res["top5_r_share"] or 0,
                res["max_drawdown_r"],
                res["median_hold_days"],
                res["stress_2x_expectancy_r"],
                res["numeric_pass"],
                res["trades_outside_sp1500"],
                len(cut),
            )
        out["variants"][s.name] = row
        args.out.write_text(json.dumps(out, indent=1, default=str))
    LOG.info("Wrote %s", args.out)


if __name__ == "__main__":
    main()
