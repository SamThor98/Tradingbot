"""Frozen, descriptive weekly price context for the accepted current screener set."""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import pandas as pd

ROOT = Path(__file__).resolve().parent
PARENT = Path("D:/TradingBot_cio_research_complete_20261230")
PRIOR = Path("D:/TradingBot_cio_screener_20261229")
COMPACT = Path("D:/TradingBot/data/eodhd/compact")
CUTOFF = "2026-12-29"
WEEK_COUNT = 34
PINS = {
    "parent_snapshot": (PRIOR/"snapshot.json", "bd070c052af052b51b5543fd99bf8e6d8fbab8f6bede18329c3a6c3f0f765e4f",1261532),
    "parent_metadata": (PRIOR/"metadata.json", "22a57c8285ff70d2ca8253e8c9493106f474ed3bfaa44be4723a787bbe2a6e20",2146),
    "membership": (COMPACT/"membership_sp1500.csv","a1f0ea81d274f5deca30ba7ccc439ee85172b9935db987a6501a1426bf9bd80f",98831),
    "flagged": (COMPACT/"price_jump_flagged.txt","f743bdee9a8f4ac13b4775e98e2ca621779a9f9ebfc43e47776337655eb200b9",277),
    "cik": (COMPACT/"cik_map.csv","737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953",246697),
    "spy": (COMPACT/"eod_extra/SPY.parquet","f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94",184996),
    "calendar": (PARENT/"official_nyse_calendar_2026_2027.json","7c274411714d4e448908d3200e4d0ccf429eb27946003166accf4f96bbebe9de",1977),
}
ZERO_FLAGS = {"promotion":False,"historical_qualification":False,"signal":False,"places_order":False,"forward_fill":False,"pit":False,"price_basis":"split_adjusted_close"}
def plain_path(p):
    if p.resolve() != p.absolute():
        raise ValueError("noncanonical_path")
    for item in [p,*p.parents]:
        info=item.lstat()
        if info.st_mode & stat.S_IFMT(info.st_mode)==stat.S_IFLNK or getattr(info,"st_file_attributes",0)&1024:
            raise ValueError("reparse")
    if not p.is_file():
        raise ValueError("not_regular")
    return p
def digest(buf): return hashlib.sha256(buf).hexdigest()
def bounded(p,limit,expected=None):
    plain_path(p)
    n=p.stat().st_size
    if n>limit or (expected is not None and n!=expected): raise ValueError("size")
    with p.open("rb") as f: b=f.read(limit+1)
    if len(b)!=n or len(b)>limit: raise ValueError("bounded_read")
    return b
def verified(p,h,n):
    b=bounded(p,n,n)
    if digest(b)!=h: raise ValueError(f"pin_mismatch:{p.name}")
    return b
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def completed_endpoints(calendar, cutoff):
    day=dt.date.fromisoformat(cutoff)
    holiday={dt.date.fromisoformat(d) for d in calendar["holidays"][str(day.year)]}
    # A calendar week is finished only after its actual final session date.
    # Cutoff is a known complete daily close, not intraday clock.
    monday=day-dt.timedelta(days=day.weekday())
    result=[]
    while len(result)<WEEK_COUNT:
        sessions=[monday+dt.timedelta(days=i) for i in range(5) if monday+dt.timedelta(days=i) not in holiday]
        if sessions and sessions[-1]<=day:
            if sessions[0].year!=day.year: raise ValueError("calendar_coverage")
            result.append(sessions[-1].isoformat())
        monday-=dt.timedelta(days=7)
    return result[::-1]
def series(p,h):
    # Read bounded exact bytes once; parquet parse from the same checked bytes.
    import io
    b=bounded(p,2_000_000)
    if digest(b)!=h: raise ValueError("source_hash_mismatch")
    f=pd.read_parquet(io.BytesIO(b),columns=["close"])
    d=pd.to_datetime(f.index,errors="raise")
    dates=d.strftime("%Y-%m-%d")
    if len(set(dates))!=len(dates): raise ValueError("duplicate_dates")
    return {stamp:float(v) for stamp,v in zip(dates,f["close"]) if stamp<=CUTOFF and math.isfinite(float(v)) and float(v)>0}
def metrics(closes,endpoints):
    values=[closes.get(k) for k in endpoints]
    available=sum(x is not None for x in values)
    out={"week_closes":values,"present_weeks":available,"required_weeks":WEEK_COUNT,"status":"unknown","reason":"missing_week_endpoint" if available!=WEEK_COUNT else None,"weekly_close":values[-1],"ma30":None,"ma30_four_weeks_prior":None,"slope4_pct":None,"distance_ma30_pct":None,"context":"unknown"}
    if available!=WEEK_COUNT: return out
    ma=sum(values[-30:])/30
    prior=sum(values[:30])/30
    slope=(ma/prior-1)*100
    distance=(values[-1]/ma-1)*100
    # No tuned threshold. A four-stage classification would also need base/distribution and relative strength context.
    context=("stage2_compatible" if distance>0 and slope>0 else "stage4_compatible" if distance<0 and slope<0 else "mixed_or_flat_indeterminate")
    return out|{"status":"measured","reason":None,"ma30":ma,"ma30_four_weeks_prior":prior,"slope4_pct":slope,"distance_ma30_pct":distance,"context":context}
def build():
    raw={k:verified(*v) for k,v in PINS.items()}
    calendar=json.loads(raw["calendar"])
    for receipt in calendar["sources"]:
        verified(PARENT/receipt["receipt"],receipt["sha256"],receipt["bytes"])
    endpoints=completed_endpoints(calendar,CUTOFF)
    if len(endpoints)!=WEEK_COUNT or endpoints[-1]!="2026-12-24" or len(set(endpoints))!=WEEK_COUNT:raise ValueError("endpoint_contract")
    spy=series(*PINS["spy"][:2])
    if any(k not in spy for k in endpoints):raise ValueError("benchmark_calendar_missing")
    parent=json.loads(raw["parent_snapshot"])
    accepted=parent["rows"]; rejected=parent["rejected"]
    if len(accepted)!=1469 or len(rejected)!=28:raise ValueError("scope")
    flagged=set(raw["flagged"].decode().split())
    rows=[]
    for item in accepted:
        t=item["ticker"]; prov=item["provenance"]; rel=Path(prov["relpath"])
        if rel.parent.as_posix() not in {"eod","eod_extra"} or rel.name!=f"{t}.parquet":raise ValueError("ticker_path")
        if t in flagged:raise ValueError("flagged_accepted")
        if prov["price_basis"]!="split_adjusted_close":raise ValueError("basis")
        row={"ticker":t,"source_relpath":rel.as_posix(),"source_sha256":prov["sha256"]}
        try:
            vals=series(COMPACT/rel,prov["sha256"])
            if vals.get(CUTOFF)!=item["close"]:raise ValueError("cutoff_close_mismatch")
            result=metrics(vals,endpoints)
        except (ValueError,OSError) as e:
            result=metrics({},endpoints)|{"reason":str(e).split(":")[0]}
        rows.append(row|result)
    rows.sort(key=lambda r:r["ticker"])
    if set(x["ticker"] for x in rejected)&{x["ticker"] for x in rows}:raise ValueError("overlap")
    counts={k:sum(x["context"]==k for x in rows) for k in ("stage2_compatible","stage4_compatible","mixed_or_flat_indeterminate","unknown")}
    return {"schema":"cio_weekly_stage_context_v1","as_of":CUTOFF,"latest_completed_week_close":endpoints[-1],"incomplete_current_week_excluded":True,"week_endpoints":endpoints,"scope":"Current accepted screener universe, not historical membership or PIT qualification","method":"30 completed weekly split-adjusted closing observations; slope = current SMA30 / SMA30 four completed weeks earlier minus 1; close distance = last weekly close / SMA30 minus 1. Quadrants are descriptive Weinstein-inspired context, not complete Stage 1-4 classification, entry/exit, recommendation or alpha.","counts":{"accepted":1469,"rejected":28,"measured":1469-counts["unknown"],"unknown":counts["unknown"],"context":counts},"source_pins":{k:{"sha256":v[1],"bytes":v[2]} for k,v in PINS.items()},"rows":rows,**ZERO_FLAGS}
if __name__=="__main__":
    snapshot=build()
    b=canonical(snapshot)
    (ROOT/"snapshot.json").write_bytes(b)
    print(json.dumps({"sha256":digest(b),"bytes":len(b),"counts":snapshot["counts"],"first":snapshot["week_endpoints"][0],"last":snapshot["week_endpoints"][-1],"samples":[{k:v for k,v in x.items() if k!="week_closes"} for x in snapshot["rows"] if x["ticker"] in {"AAPL","NVDA","CVX","A","AA","ADIG","MSGR","VYLR"}]},indent=2))
