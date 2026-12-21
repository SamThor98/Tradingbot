#!/usr/bin/env python3
"""Rebuild the all-US EODHD dataset on this machine (research only).

Same cleaning as build_us_all.py. The API token is read from EODHD_API_KEY and is never written.
Stages: candidates, pull, build, cik, sic, distributions. Each stage is resumable.

    set EODHD_API_KEY=...
    python scripts/eodhd_us_all/rebuild_local.py --root ../data/eodhd/us_all --stage all
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import re
import sys
import threading
import time
import zipfile
from pathlib import Path

import pandas as pd
import requests

SKILL_DIR = Path(__file__).resolve().parents[2]
KEEP_EXCHANGES = {"NASDAQ", "NYSE", "NYSE MKT", "AMEX", "BATS", "NYSE ARCA"}
CALL_CAP = 90000
WORKERS = 8
MIN_INTERVAL = 0.08


def token() -> str:
    key = os.environ.get("EODHD_API_KEY", "").strip()
    if not key:
        raise SystemExit("EODHD_API_KEY is not set")
    return key


def get(path: str, params: dict | None = None):
    query = dict(params or {})
    query["api_token"] = token()
    query.setdefault("fmt", "json")
    for attempt in range(5):
        try:
            resp = requests.get(f"https://eodhd.com/api{path}", params=query, timeout=60)
        except requests.RequestException:
            time.sleep(2**attempt)
            continue
        if resp.status_code == 429 or resp.status_code >= 500:
            time.sleep(2**attempt)
            continue
        if resp.status_code != 200:
            return resp.status_code
        return resp.json()
    return None


def sec_headers() -> dict[str, str]:
    ua = ""
    env_path = SKILL_DIR / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("EDGAR_USER_AGENT=") or line.startswith("SEC_USER_AGENT="):
                ua = line.split("=", 1)[1].strip().strip('"')
                if ua:
                    break
    if not ua or "@" not in ua:
        raise SystemExit("EDGAR_USER_AGENT with a contact email is required")
    return {"User-Agent": ua, "Accept-Encoding": "gzip, deflate"}


def stage_candidates(root: Path) -> None:
    meta = root / "meta"
    meta.mkdir(parents=True, exist_ok=True)
    rows = []
    for extra, listing in (({}, "active"), ({"delisted": 1}, "delisted")):
        data = get("/exchange-symbol-list/US", extra)
        if not isinstance(data, list):
            raise SystemExit(f"symbol list failed: {data}")
        for item in data:
            if item.get("Type") != "Common Stock":
                continue
            if item.get("Exchange") not in KEEP_EXCHANGES:
                continue
            rows.append(
                {
                    "Code": item["Code"],
                    "Name": item.get("Name") or "",
                    "Exchange": item.get("Exchange"),
                    "listing": listing,
                }
            )
    frame = pd.DataFrame(rows).drop_duplicates("Code", keep="first")
    # A code listed as active wins over the same code in the delisted list.
    frame = frame.sort_values("listing").drop_duplicates("Code", keep="first")
    frame.to_csv(meta / "candidates.csv", index=False)
    print("candidates", len(frame), "delisted", int((frame.listing == "delisted").sum()), flush=True)


def stage_pull(root: Path) -> None:
    eod = root / "eod"
    eod.mkdir(parents=True, exist_ok=True)
    state_path = root / "meta" / "pull_state.jsonl"
    done: dict[str, str] = {}
    if state_path.exists():
        for line in state_path.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            done[rec["code"]] = rec.get("status", "")
    cands = pd.read_csv(root / "meta" / "candidates.csv", keep_default_na=False)
    todo = [c for c in cands.Code if done.get(c) not in ("ok", "empty")]
    print("pull todo", len(todo), "already", len(done), flush=True)
    q: queue.Queue[str] = queue.Queue()
    for code in todo:
        q.put(code)
    lock = threading.Lock()
    pace_lock = threading.Lock()
    last = [0.0]
    calls = [0]
    stop = threading.Event()

    def pace() -> None:
        with pace_lock:
            wait = last[0] + MIN_INTERVAL - time.time()
            if wait > 0:
                time.sleep(wait)
            last[0] = time.time()
            calls[0] += 1

    def record(rec: dict) -> None:
        with lock:
            with state_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(rec) + "\n")

    def work() -> None:
        while not stop.is_set():
            try:
                code = q.get_nowait()
            except queue.Empty:
                return
            if calls[0] >= CALL_CAP:
                stop.set()
                return
            pace()
            payload = get(f"/eod/{code}.US", {"from": "2009-01-01", "period": "d"})
            if payload is None:
                record({"code": code, "status": "error"})
                continue
            if isinstance(payload, int):
                record({"code": code, "status": f"http_{payload}"})
                continue
            if not payload:
                record({"code": code, "status": "empty"})
                continue
            frame = pd.DataFrame(payload)
            frame["date"] = pd.to_datetime(frame["date"])
            tmp = eod / f"{code}.parquet.tmp"
            frame.to_parquet(tmp, index=False)
            tmp.replace(eod / f"{code}.parquet")
            record(
                {
                    "code": code,
                    "status": "ok",
                    "rows": len(frame),
                    "first": str(frame.date.min().date()),
                    "last": str(frame.date.max().date()),
                }
            )

    threads = [threading.Thread(target=work) for _ in range(WORKERS)]
    for thread in threads:
        thread.start()
    while any(thread.is_alive() for thread in threads):
        time.sleep(30)
        print("pull calls", calls[0], "left", q.qsize(), flush=True)
    print("pull finished", "stopped_at_cap" if stop.is_set() else "ok", flush=True)


def stage_build(root: Path) -> None:
    os.environ["US_ALL_ROOT"] = str(root)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_us_all

    build_us_all.ROOT = str(root)
    build_us_all.OUT = str(root / "compact")
    # build_us_all.main is under __main__; call the same steps by running the module file's logic.
    import shutil
    from concurrent.futures import ProcessPoolExecutor

    shutil.rmtree(build_us_all.OUT, ignore_errors=True)
    os.makedirs(build_us_all.OUT, exist_ok=True)
    state = {}
    for line in (root / "meta" / "pull_state.jsonl").read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        state[rec["code"]] = rec
    codes = sorted(code for code, rec in state.items() if rec.get("status") == "ok")
    result = {}
    with ProcessPoolExecutor(6) as pool:
        for code, info in pool.map(build_us_all.build, codes, chunksize=40):
            result[code] = info
    built = {code: info for code, info in result.items() if info and info.get("rows")}
    summary = {
        "pulled_ok": len(codes),
        "built": len(built),
        "names_with_big_jumps": sum(1 for info in built.values() if info.get("big_jumps")),
    }
    (root / "build_summary.json").write_text(json.dumps({"summary": summary, "per_code": result}, default=str))
    print(json.dumps(summary), flush=True)


STOP = {
    "INC",
    "CORP",
    "CORPORATION",
    "CO",
    "COMPANY",
    "LTD",
    "LIMITED",
    "PLC",
    "HOLDINGS",
    "HOLDING",
    "GROUP",
    "THE",
    "CL",
    "CLASS",
    "A",
    "B",
    "C",
    "NEW",
    "DEL",
    "DE",
    "LLC",
    "LP",
    "INCORPORATED",
    "NV",
    "SA",
    "AG",
    "ORD",
    "SHS",
    "COM",
    "COMMON",
    "STOCK",
}


def norm(text: str) -> str:
    text = str(text or "").upper().replace("&", " AND ")
    text = re.sub(r"[^A-Z0-9 ]", " ", text)
    return " ".join(tok for tok in text.split() if tok not in STOP)


def stage_cik(root: Path) -> None:
    headers = sec_headers()
    tickers = requests.get("https://www.sec.gov/files/company_tickers.json", headers=headers, timeout=60)
    tickers.raise_for_status()
    by_ticker = {
        str(row["ticker"]).upper().replace(".", "-"): str(row["cik_str"]).zfill(10) for row in tickers.json().values()
    }
    lookup = requests.get("https://www.sec.gov/Archives/edgar/cik-lookup-data.txt", headers=headers, timeout=120)
    lookup.raise_for_status()
    names: dict[str, set[str]] = {}
    for line in lookup.content.decode("latin-1").splitlines():
        match = re.match(r"^(.*):(\d{10}):$", line)
        if match:
            names.setdefault(norm(match.group(1)), set()).add(match.group(2))
    # Period span per CIK from the companyfacts archive already on disk, so a reused ticker
    # is not mapped to a company whose filings do not overlap the price history.
    spans: dict[str, tuple[str, str]] = {}
    facts_zip = root.parent.parent / "sec" / "companyfacts.zip"
    if not facts_zip.exists():
        facts_zip = Path(r"d:\TradingBot\data\sec\companyfacts.zip")
    with zipfile.ZipFile(facts_zip) as archive:
        for name in archive.namelist():
            if not name.endswith(".json"):
                continue
            cik = Path(name).stem.replace("CIK", "").zfill(10)
            try:
                payload = json.loads(archive.read(name))
            except Exception:
                continue
            ends = []
            for concept in (payload.get("facts") or {}).get("dei", {}).values():
                for items in (concept.get("units") or {}).values():
                    ends.extend(item.get("end") for item in items if item.get("end"))
            if ends:
                spans[cik] = (min(ends), max(ends))
    summary = json.loads((root / "build_summary.json").read_text())["per_code"]
    cands = pd.read_csv(root / "meta" / "candidates.csv", keep_default_na=False).set_index("Code")
    rows = []
    for code, info in summary.items():
        if not info or not info.get("rows"):
            continue
        listing = cands.loc[code, "listing"] if code in cands.index else ""
        name = cands.loc[code, "Name"] if code in cands.index else ""
        base = code.split("_")[0].upper()
        pick, how = None, "unmatched"
        cik = by_ticker.get(base)
        if listing == "active" and cik:
            pick, how = cik, "sec_ticker"
        if pick is None:
            hits = names.get(norm(name), set())
            if len(hits) == 1:
                cik = next(iter(hits))
                span = spans.get(cik)
                if span and span[0] <= info["last"] and span[1] >= info["first"]:
                    pick, how = cik, "name_exact"
                else:
                    how = "name_no_overlap"
            elif len(hits) > 1:
                how = "ambiguous"
        rows.append({"code": code, "cik": pick or "", "how": how, "name": name, "listing": listing})
    out = pd.DataFrame(rows)
    out.to_csv(root / "cik_map.csv", index=False)
    print(out.how.value_counts().to_dict(), flush=True)


def stage_sic(root: Path) -> None:
    headers = sec_headers()
    out = root / "sec" / "sic.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    have = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            try:
                have.add(json.loads(line)["cik"])
            except json.JSONDecodeError:
                continue
    cmap = pd.read_csv(root / "cik_map.csv", dtype=str)
    ciks = sorted({c.zfill(10) for c in cmap.cik.dropna() if c and c != "nan" and c.zfill(10) not in have})
    print("sic todo", len(ciks), flush=True)
    session = requests.Session()
    with out.open("a", encoding="utf-8") as handle:
        for i, cik in enumerate(ciks):
            time.sleep(0.12)
            try:
                resp = session.get(f"https://data.sec.gov/submissions/CIK{cik}.json", headers=headers, timeout=30)
            except requests.RequestException:
                continue
            rec = {"cik": cik, "status": resp.status_code}
            if resp.status_code == 200:
                body = resp.json()
                rec["sic"] = body.get("sic")
                rec["name"] = body.get("name")
            handle.write(json.dumps(rec) + "\n")
            if i % 500 == 0:
                handle.flush()
                print("sic", i, len(ciks), flush=True)
    print("sic finished", flush=True)


def stage_distributions(root: Path) -> None:
    summary = json.loads((root / "build_summary.json").read_text())["per_code"]
    actions = root / "actions"
    actions.mkdir(parents=True, exist_ok=True)
    events = []
    for code, info in sorted(summary.items()):
        drops = (info or {}).get("drops70") or []
        if not drops:
            continue
        cache = actions / f"div_{code}.json"
        if not cache.exists():
            payload = get(f"/div/{code}.US", {"from": "2009-01-01"})
            cache.write_text(json.dumps(payload if isinstance(payload, list) else []))
            time.sleep(0.08)
        dividends = json.loads(cache.read_text())
        if not dividends:
            continue
        frame = pd.DataFrame(dividends)
        frame["date"] = pd.to_datetime(frame["date"])
        frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
        for day, prev, close in drops:
            near = frame[((frame.date - pd.Timestamp(day)).abs() <= pd.Timedelta(days=3)) & (frame.value >= 0.5 * prev)]
            if len(near):
                events.append({"code": code, "date": day, "prev_close": prev, "close": close})
    (root / "distribution_events.json").write_text(json.dumps(events, indent=1))
    print("distribution events", len(events), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument(
        "--stage", default="all", choices=["all", "candidates", "pull", "build", "cik", "sic", "distributions"]
    )
    args = parser.parse_args()
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    stages = ["candidates", "pull", "build", "cik", "sic", "distributions"] if args.stage == "all" else [args.stage]
    for stage in stages:
        print("STAGE", stage, flush=True)
        globals()[f"stage_{stage}"](root)


if __name__ == "__main__":
    main()
