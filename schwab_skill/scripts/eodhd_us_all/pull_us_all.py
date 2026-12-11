"""Resumable EOD pull for all US common stocks (active + delisted), 2009-01-01 on. Research only.
State: meta/pull_state.jsonl. Stops when /api/user apiRequests >= CALL_CAP."""

import json
import os
import queue
import sys
import threading
import time

import pandas as pd

sys.path.insert(0, "/workspace/eodhd-data/scripts")
from common import get

ROOT = "/workspace/eodhd-data/us_all"
CALL_CAP = int(os.environ.get("CALL_CAP", "90000"))
WORKERS = 8
MIN_INTERVAL = 0.11
STATE = f"{ROOT}/meta/pull_state.jsonl"
done = {}
if os.path.exists(STATE):
    for line in open(STATE):
        try:
            r = json.loads(line)
            done[r["code"]] = r
        except Exception:
            pass
cands = pd.read_csv(f"{ROOT}/meta/candidates.csv", keep_default_na=False)
todo = [c for c in cands.Code if done.get(c, {}).get("status") not in ("ok", "empty")]
print("todo", len(todo), "already", len(done), flush=True)
q = queue.Queue()
[q.put(c) for c in todo]
rl = threading.Lock()
last = [0.0]
stop = threading.Event()
slock = threading.Lock()


def pace():
    with rl:
        w = last[0] + MIN_INTERVAL - time.time()
        if w > 0:
            time.sleep(w)
        last[0] = time.time()


def record(rec):
    with slock:
        with open(STATE, "a") as f:
            f.write(json.dumps(rec) + "\n")


def work():
    while not stop.is_set():
        try:
            c = q.get_nowait()
        except queue.Empty:
            return
        try:
            pace()
            e = get(f"/eod/{c}.US", {"fmt": "json", "from": "2009-01-01", "period": "d"})
            if e is None:
                record(dict(code=c, status="error"))
                continue
            if isinstance(e, int):
                record(dict(code=c, status="http_%d" % e))
                continue
            if not e:
                record(dict(code=c, status="empty"))
                continue
            df = pd.DataFrame(e)
            df["date"] = pd.to_datetime(df["date"])
            tmp = f"{ROOT}/eod/{c}.parquet.tmp"
            df.to_parquet(tmp, index=False)
            os.replace(tmp, f"{ROOT}/eod/{c}.parquet")
            record(
                dict(code=c, status="ok", rows=len(df), first=str(df.date.min().date()), last=str(df.date.max().date()))
            )
        except Exception as ex:
            record(dict(code=c, status="error", why=repr(ex)[:200]))


ths = [threading.Thread(target=work) for _ in range(WORKERS)]
[t.start() for t in ths]
while any(t.is_alive() for t in ths):
    time.sleep(60)
    u = get("/user")
    if isinstance(u, dict):
        print("calls", u.get("apiRequests"), "left", q.qsize(), flush=True)
        if u.get("apiRequests", 0) >= CALL_CAP:
            print("call cap reached", flush=True)
            stop.set()
[t.join() for t in ths]
print("finished", flush=True)
