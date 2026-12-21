"""Build split-adjusted daily bars for every pulled US common stock, the same way the v2 compact set was
built (provenance/build_compact.py), plus a stale-bar screen. Research only.

* Split adjustment: where EODHD's raw close ratio and adjusted_close ratio disagree by >25% on a bar, treat it
  as a split on that bar and rescale earlier OHLC (volume is already split-adjusted by EODHD).
* Bad single-bar prints: a >3x move that fully reverts the next bar -> bar dropped (same as v2).
* Stale bars (the SKS kind): runs of >= 5 consecutive zero-volume bars are dropped (new screen, counted).
* Only bars from 2009-01-01 on are kept.
Writes compact/<CODE>.parquet (Date index; open high low close volume adjusted_close) and build_summary.json
with counts and a list of one-day close drops > 70% (for the distribution scan)."""

import json
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

ROOT = os.environ.get("US_ALL_ROOT", "/workspace/eodhd-data/us_all")
OUT = f"{ROOT}/compact"


def build(code):
    p = f"{ROOT}/eod/{code}.parquet"
    e = pd.read_parquet(p).sort_values("date").drop_duplicates("date").reset_index(drop=True)
    e = e[(e.close > 0) & (e.adjusted_close > 0)].reset_index(drop=True)
    if len(e) < 2:
        return code, None
    raw = e.close.values.astype(float)
    adj = e.adjusted_close.values.astype(float)
    factor = np.ones(len(e))
    splits = 0
    q = (raw[1:] / raw[:-1]) / (adj[1:] / adj[:-1])
    for j in np.flatnonzero((q > 1.25) | (q < 0.8)):
        factor[: j + 1] *= q[j]
        splits += 1
    o = e.open.values * factor
    h = e.high.values * factor
    low = e.low.values * factor
    c = raw * factor
    bad = np.zeros(len(c), dtype=bool)
    r1 = c[1:-1] / c[:-2]
    r2 = c[2:] / c[1:-1]
    bad[1:-1] = ((r1 > 3) | (r1 < 1 / 3)) & (r1 * r2 > 0.67) & (r1 * r2 < 1.5)
    vol = e.volume.values.astype("float64")
    zero = vol <= 0
    stale = np.zeros(len(c), dtype=bool)
    i = 0
    while i < len(c):
        if zero[i]:
            j = i
            while j < len(c) and zero[j]:
                j += 1
            if j - i >= 5:
                stale[i:j] = True
            i = j
        else:
            i += 1
    keep = ~bad & ~stale
    out = pd.DataFrame(
        {"open": o, "high": h, "low": low, "close": c, "volume": vol, "adjusted_close": adj},
        index=pd.DatetimeIndex(e.date, name="Date"),
    )[keep]
    out = out[out.index >= "2009-01-01"]
    # trading gaps > 60 calendar days (halts, ticker reuse, post-buyout junk): split into segments and keep the
    # latest segment with >= 252 bars, else the longest one
    gaps_dropped = 0
    gap_events = 0
    if len(out) > 1:
        gap = np.flatnonzero(np.diff(out.index.values).astype("timedelta64[D]").astype(int) > 60)
        gap_events = int(gap.size)
        if gap.size:
            cuts = [0] + [int(g) + 1 for g in gap] + [len(out)]
            segs = [(cuts[k], cuts[k + 1]) for k in range(len(cuts) - 1)]
            long = [sg for sg in segs if sg[1] - sg[0] >= 252]
            a, b = long[-1] if long else max(segs, key=lambda sg: sg[1] - sg[0])
            gaps_dropped = len(out) - (b - a)
            out = out.iloc[a:b]
    info = dict(
        splits=splits,
        bad_prints=int(bad.sum()),
        stale_bars=int(stale.sum()),
        gap_dropped_bars=gaps_dropped,
        gap_events=gap_events,
        rows=len(out),
    )
    if out.empty:
        return code, info
    cc = out.close.values
    rr = cc[1:] / cc[:-1]
    drops = np.flatnonzero(rr < 0.30)
    info["drops70"] = [
        [str(out.index[k + 1].date()), round(float(cc[k]), 4), round(float(cc[k + 1]), 4)] for k in drops
    ]
    jumps = np.flatnonzero((rr > 3) | (rr < 1 / 3))
    info["big_jumps"] = int(jumps.size)
    info["first"] = str(out.index[0].date())
    info["last"] = str(out.index[-1].date())
    out.to_parquet(f"{OUT}/{code}.parquet")
    return code, info


if __name__ == "__main__":
    import shutil

    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)
    state = {}
    for line in open(f"{ROOT}/meta/pull_state.jsonl"):
        r = json.loads(line)
        state[r["code"]] = r
    codes = sorted(c for c, r in state.items() if r.get("status") == "ok")
    res = {}
    with ProcessPoolExecutor(6) as ex:
        for code, info in ex.map(build, codes, chunksize=50):
            res[code] = info
    built = {k: v for k, v in res.items() if v and v.get("rows")}
    # duplicate listings of one company (e.g. MNMD and DFTX): same first date and identical first 60 closes;
    # keep the code whose bars run latest
    sig = {}
    for k in built:
        f = pd.read_parquet(f"{OUT}/{k}.parquet")
        key = (str(f.index[0].date()), tuple(np.round(f.close.values[1:60] / f.close.values[0], 3)))
        sig.setdefault(key, []).append((str(f.index[-1].date()), k))
    dupes = []
    for key, ks in sig.items():
        if len(ks) > 1:
            ks.sort()
            for _, k in ks[:-1]:
                os.remove(f"{OUT}/{k}.parquet")
                dupes.append([k, ks[-1][1]])
                built.pop(k)
    summ = dict(
        pulled_ok=len(codes),
        built=len(built),
        status_counts=pd.Series([r.get("status") for r in state.values()]).value_counts().to_dict(),
        splits_applied=sum(v["splits"] for v in built.values()),
        bad_print_bars=sum(v["bad_prints"] for v in built.values()),
        names_with_bad_prints=sum(1 for v in built.values() if v["bad_prints"]),
        stale_bars=sum(v["stale_bars"] for v in built.values()),
        names_with_stale_bars=sum(1 for v in built.values() if v["stale_bars"]),
        names_with_big_jumps=sum(1 for v in built.values() if v.get("big_jumps")),
        gap_dropped_bars=sum(v.get("gap_dropped_bars", 0) for v in built.values()),
        names_with_gap_cuts=sum(1 for v in built.values() if v.get("gap_dropped_bars")),
        duplicate_listings_dropped=len(dupes),
    )
    res = {k: v for k, v in res.items() if k in built}
    summ["duplicates"] = dupes
    json.dump(dict(summary=summ, per_code=res), open(f"{ROOT}/build_summary.json", "w"), default=str)
    print(json.dumps(summ, indent=1))
