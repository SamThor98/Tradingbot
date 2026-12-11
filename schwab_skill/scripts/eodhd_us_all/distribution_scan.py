"""One-day close drops > 70% that sit within 3 days of a dividend >= 50% of the prior close (liquidating /
special distributions EODHD prices don't add back; the ELME kind). Fetches /div only for codes with such a
drop (cached in actions/). Writes distribution_events.json. Research only."""

import json
import os
import sys
import time

import pandas as pd

sys.path.insert(0, "/workspace/eodhd-data/scripts")
from common import get

ROOT = "/workspace/eodhd-data/us_all"
os.makedirs(f"{ROOT}/actions", exist_ok=True)
per = json.load(open(f"{ROOT}/build_summary.json"))["per_code"]
events, n_drops, n_codes = [], 0, 0
for code, info in sorted(per.items()):
    drops = (info or {}).get("drops70") or []
    if not drops:
        continue
    n_codes += 1
    n_drops += len(drops)
    p = f"{ROOT}/actions/div_{code}.json"
    if not os.path.exists(p):
        r = get(f"/div/{code}.US", {"fmt": "json", "from": "2009-01-01"})
        json.dump(r if isinstance(r, list) else [], open(p, "w"))
        time.sleep(0.1)
    dv = json.load(open(p))
    if not dv:
        continue
    dd = pd.DataFrame(dv)
    dd["date"] = pd.to_datetime(dd["date"])
    dd["value"] = pd.to_numeric(dd["value"], errors="coerce")
    for day, prev, close in drops:
        near = dd[((dd.date - pd.Timestamp(day)).abs() <= pd.Timedelta(days=3)) & (dd.value >= 0.5 * prev)]
        if len(near):
            events.append(dict(code=code, date=day, prev_close=prev, close=close, distribution=float(near.value.max())))
json.dump(events, open(f"{ROOT}/distribution_events.json", "w"), indent=1)
print("codes with >70% drops", n_codes, "drops", n_drops, "distribution events", len(events))
