"""Why v3 does or does not fire on DFTX / ATEX / PL (read-only diagnostic, not a backtest run)."""

import sys

sys.path.insert(0, ".")
from datetime import date

import numpy as np
import pandas as pd

from research.conviction_entry import ConvictionEntrySpec, entry_fundamental_status
from research.paper_book_clean_replay import _features
from research.stage2_breakout import _rolling_mean
from scripts.run_conviction_v3_pit_universe import load_fundamentals

D = "/workspace/eodhd-data/us_all"
cmap = pd.read_csv(f"{D}/cik_map.csv", dtype={"cik": str})
fund, _ = load_fundamentals(
    cmap[cmap.code.isin(["DFTX", "ATEX", "PL"])],
    ["DFTX", "ATEX", "PL"],
    "/tmp/sec_hf/facts.parquet",
    "/tmp/sec_hf/companies.parquet",
)
fs = ConvictionEntrySpec("f", revenue_min=0.0, dilution_max=0.10)
W = {"DFTX": ("2025-08-15", "2025-12-31"), "ATEX": ("2026-02-15", "2026-06-30"), "PL": ("2025-09-15", "2026-03-31")}
for sym, (a, b) in W.items():
    f = pd.read_parquet(f"{D}/compact/{sym}.parquet")[["open", "high", "low", "close", "volume"]]
    ft = _features(f)
    o, c, h, low, v = ft["open"], ft["close"], ft["high"], ft["low"], ft["volume"]
    n = c.size
    s150 = _rolling_mean(c, 150)
    va = np.full(n, np.nan)
    r = _rolling_mean(v, 50)
    va[50:] = r[49 : n - 1]
    dates = [pd.Timestamp(x).date() for x in ft["dates"]]
    rows = []
    for t in range(n):
        if not (date.fromisoformat(a) <= dates[t] <= date.fromisoformat(b)):
            continue
        bh = float(np.nanmax(h[t - 63 : t]))
        bl = float(np.nanmin(low[t - 63 : t]))
        if not c[t] > bh:
            continue
        why = []
        if not (c[t] > s150[t] and s150[t] > s150[t - 20]):
            why.append("not_stage2")
        if (bh - bl) / bh >= 0.60:
            why.append(f"depth_{(bh - bl) / bh:.0%}")
        if (t - 1) - (t - 63 + int(np.nanargmax(h[t - 63 : t]))) < 10:
            why.append("base_high_<10d_old")
        mv = np.abs(c[t - 63 : t] / c[t - 64 : t - 1] - 1)
        if mv.max() > 0.12:
            why.append(f"clean_rule_max_move_{mv.max():.0%}")
        if not bl > s150[t - 63]:
            why.append("base_low<sma150_at_start")
        if not v[t] >= 1.5 * va[t]:
            why.append(f"vol_{v[t] / va[t]:.1f}x")
        if ft["adv_excl"][t] < 10e6:
            why.append(f"adv_${ft['adv_excl'][t] / 1e6:.1f}M")
        if h[t] > low[t] and (c[t] - low[t]) / (h[t] - low[t]) < 0.75:
            why.append("close_not_top25")
        if not v[t] > v[t - 1]:
            why.append("vol_not_rising")
        lo = t - 19
        hit = (
            ((o[lo : t + 1] / c[lo - 1 : t] - 1 >= 0.05) | (c[lo : t + 1] / c[lo - 1 : t] - 1 >= 0.08))
            & (v[lo : t + 1] >= 3 * va[lo : t + 1])
        ).any()
        if not hit:
            why.append("no_catalyst")
        stt = entry_fundamental_status(fund.as_of(sym, dates[t]) if fund else None, fs)
        if stt != "pass":
            why.append("fund_" + stt)
        rows.append((str(dates[t]), round(float(c[t]), 2), why or ["ALL_PASS"]))
    print(sym, len(rows), "breakout days")
    for r_ in rows:
        print("  ", r_)
