"""Fetch SEC submissions (SIC only) for CIKs listed in a file. Resumable. ~8 req/s, SEC-compliant UA."""

import json
import os
import sys
import time

import requests

ROOT = "/workspace/eodhd-data/us_all"
OUT = f"{ROOT}/sec/sic.jsonl"
UA = {"User-Agent": "Sam Thoresen research sam.thoresen.research@gmail.com", "Accept-Encoding": "gzip, deflate"}
have = set()
if os.path.exists(OUT):
    for line in open(OUT):
        try:
            have.add(json.loads(line)["cik"])
        except Exception:
            pass
ciks = [c.strip() for c in open(sys.argv[1]) if c.strip() and c.strip() not in have]
print("todo", len(ciks), flush=True)
import queue
import threading

q = queue.Queue()
[q.put(c) for c in ciks]
lock = threading.Lock()
pl = threading.Lock()
last = [0.0]
f = open(OUT, "a")


def pace():
    with pl:
        w = last[0] + 0.125 - time.time()
        if w > 0:
            time.sleep(w)
        last[0] = time.time()


def one(s, cik):
    for k in range(5):
        pace()
        try:
            r = s.get(f"https://data.sec.gov/submissions/CIK{cik}.json", headers=UA, timeout=30)
        except Exception:
            time.sleep(2**k)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(5 * (k + 1))
            continue
        break
    rec = {"cik": cik, "status": r.status_code}
    if r.status_code == 200:
        d = r.json()
        rec.update(
            sic=d.get("sic"),
            sicDescription=d.get("sicDescription"),
            name=d.get("name"),
            tickers=d.get("tickers"),
            exchanges=d.get("exchanges"),
            former=[x.get("name") for x in d.get("formerNames") or []],
        )
    with lock:
        f.write(json.dumps(rec) + "\n")
        f.flush()


def work():
    s = requests.Session()
    while True:
        try:
            cik = q.get_nowait()
        except queue.Empty:
            return
        one(s, cik)


ths = [threading.Thread(target=work) for _ in range(4)]
[t.start() for t in ths]
[t.join() for t in ths]
print("finished", flush=True)
