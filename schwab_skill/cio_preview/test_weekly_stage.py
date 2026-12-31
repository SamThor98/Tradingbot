import json
import hashlib
import math
from pathlib import Path
import pandas as pd
from weekly_stage_static import read_weekly_stage,SHA
from build_weekly_stage import completed_endpoints, PINS, COMPACT
root=Path(__file__).resolve().parent
b=read_weekly_stage(audience="operator",as_of="2026-12-29")
assert b and hashlib.sha256(b).hexdigest()==SHA
assert read_weekly_stage(audience="tenant",as_of="2026-12-29") is None
assert read_weekly_stage(audience="operator",as_of="2026-12-30") is None
p=json.loads(b); assert p["counts"]["accepted"]==1469 and p["counts"]["rejected"]==28
rows={r["ticker"]:r for r in p["rows"]}
assert len(rows)==1469
assert p["week_endpoints"]==completed_endpoints(json.loads(PINS["calendar"][0].read_bytes()),p["as_of"])
assert p["week_endpoints"][0]=="2026-05-08" and p["week_endpoints"][-1]=="2026-12-24"
assert "2026-12-29" not in p["week_endpoints"]
counts={k:0 for k in p["counts"]["context"]}
for row in rows.values():
    vals=row["week_closes"]; n=sum(v is not None for v in vals)
    assert row["present_weeks"]==n and len(vals)==34
    counts[row["context"]]+=1
    if n!=34:
        assert row["context"]=="unknown" and row["ma30"] is None and row["slope4_pct"] is None
    else:
        current=math.fsum(vals[4:])/30; previous=math.fsum(vals[:30])/30
        assert math.isclose(current,row["ma30"],rel_tol=1e-12)
        assert math.isclose(previous,row["ma30_four_weeks_prior"],rel_tol=1e-12)
        assert math.isclose(100*(current/previous-1),row["slope4_pct"],abs_tol=1e-10)
        assert math.isclose(100*(vals[-1]/current-1),row["distance_ma30_pct"],abs_tol=1e-10)
assert counts==p["counts"]["context"]
for t in ["A","AA","AAPL","NVDA","CVX",*[t for t,r in rows.items() if r["context"]=="unknown"]]:
    row=rows[t]; path=COMPACT/row["source_relpath"]
    assert hashlib.sha256(path.read_bytes()).hexdigest()==row["source_sha256"]
    f=pd.read_parquet(path,columns=["close"])
    f.index=pd.to_datetime(f.index).strftime("%Y-%m-%d")
    vals=f["close"].reindex(p["week_endpoints"])
    assert [None if pd.isna(v) else float(v) for v in vals]==row["week_closes"]
print("PASS sealed artifact, tenant/date rejection, 1469 unique rows, all row metric arithmetic, all seven unknown and five named sample source checks")
