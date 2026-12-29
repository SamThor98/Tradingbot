#!/usr/bin/env python
"""Weekly S&P 500/400/600 membership check for the TradingBot backtest database.

Compares today's constituents (Wikipedia list pages, free and public) with the active spells in
data/eodhd/compact/membership_spells.csv. Adds/removes are logged with dates to
membership_changes_log.csv and the spell files are updated (open a spell for an add, close it for a remove).

Dates: for S&P 400/500/600 the Wikipedia "changes" table gives the effective date when the ticker appears
there; otherwise the date is the detection date (the check runs weekly, so it can be up to a week late).

Safety: refuses to apply when a fetched list is outside its expected size, or when a single index would
change by more than MAX_CHANGES tickers (likely a parse problem). Backs up every file it edits to
refresh/backups/<timestamp>/. Use --dry-run to only print the diff.

New adds have no bars file; the daily refresh script backfills them from Schwab on its next run.
"""
from __future__ import annotations

import argparse
import io
import json
import logging
import logging.handlers
import re
import shutil
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

DEFAULT_DATA_DIR = Path(r"D:\TradingBot\data\eodhd\compact")
CT = ZoneInfo("America/Chicago")
UA = {"User-Agent": "TradingBotResearch/1.0 (personal research; sttonka9@gmail.com)"}
PAGES = {
    "sp500": "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
    "sp400": "https://en.wikipedia.org/wiki/List_of_S%26P_400_companies",
    "sp600": "https://en.wikipedia.org/wiki/List_of_S%26P_600_companies",
}
SIZE_RANGE = {"sp500": (495, 510), "sp400": (390, 410), "sp600": (585, 612)}
MAX_CHANGES = 25
RECENT_DAYS = 120   # only trust a Wikipedia effective date this recent; older ones are probably an earlier stint
ETF = {"Health Care": "XLV", "Materials": "XLB", "Financials": "XLF", "Industrials": "XLI", "Energy": "XLE",
       "Utilities": "XLU", "Real Estate": "XLRE", "Information Technology": "XLK", "Communication Services": "XLC",
       "Consumer Discretionary": "XLY", "Consumer Staples": "XLP"}
LOG = logging.getLogger("check_index_membership")


def norm_code(sym: str) -> str:
    sym = re.sub(r"\[[^\]]*\]", "", str(sym))  # drop footnote markers like "TXCP[35]"
    return sym.strip().upper().replace(".", "-")


def norm_name(n: str) -> str:
    n = "".join(ch.lower() if ch.isalnum() else " " for ch in str(n))
    for w in (" inc", " corp", " corporation", " co", " ltd", " plc", " the", " holdings", " group"):
        n = n.replace(w + " ", " ")
    return " ".join(n.split())


def fetch_index(key: str):
    r = requests.get(PAGES[key], headers=UA, timeout=45)
    r.raise_for_status()
    tables = pd.read_html(io.StringIO(r.text))
    cur = next(t for t in tables if not isinstance(t.columns, pd.MultiIndex) and "Symbol" in t.columns and len(t) > 300)
    name_col = "Security" if "Security" in cur.columns else [c for c in cur.columns if c != "Symbol"][0]
    members = {}
    for _, row in cur.iterrows():
        members[norm_code(row["Symbol"])] = (str(row[name_col]), str(row.get("GICS Sector", "")))
    # changes table -> {code: {"added": date, "removed": date}}
    eff = {"added": {}, "removed": {}}
    if "Date added" in cur.columns:  # S&P 500 page: per-member date added
        for _, row in cur.iterrows():
            d = pd.to_datetime(row["Date added"], errors="coerce")
            if not pd.isna(d):
                eff["added"][norm_code(row["Symbol"])] = d.date()
    for t in tables:
        if not isinstance(t.columns, pd.MultiIndex):
            continue
        cols = ["|".join(map(str, c)) for c in t.columns]
        if not any("Added" in c for c in cols) or not any("Removed" in c for c in cols):
            continue
        t = t.copy()
        t.columns = cols
        dcol = next(c for c in cols if c.lower().startswith("effective") or c.lower().startswith("date"))
        acol = next(c for c in cols if c.startswith("Added") and c.endswith("Ticker"))
        rcol = next(c for c in cols if c.startswith("Removed") and c.endswith("Ticker"))
        for _, row in t.iterrows():
            d = pd.to_datetime(row[dcol], errors="coerce")
            if pd.isna(d):
                continue
            if isinstance(row[acol], str) and row[acol].strip():
                eff["added"][norm_code(row[acol])] = max(d.date(), eff["added"].get(norm_code(row[acol]), date.min))
            if isinstance(row[rcol], str) and row[rcol].strip():
                eff["removed"][norm_code(row[rcol])] = max(d.date(), eff["removed"].get(norm_code(row[rcol]), date.min))
        break
    return members, eff


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--reconcile", action="store_true",
                    help="one-time baseline sync: apply all differences even above MAX_CHANGES per index")
    args = ap.parse_args(argv)
    data_dir = Path(args.data_dir)
    rdir = data_dir / "refresh"
    rdir.mkdir(parents=True, exist_ok=True)
    LOG.setLevel(logging.INFO)
    for h in list(LOG.handlers):
        LOG.removeHandler(h)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = logging.handlers.RotatingFileHandler(rdir / "membership_check.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    fh.setFormatter(fmt)
    LOG.addHandler(fh)
    if sys.stdout is not None:
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        LOG.addHandler(sh)

    now = datetime.now(CT)
    today = now.date()
    status = {"last_run": now.isoformat(timespec="seconds"), "dry_run": args.dry_run}
    spells = pd.read_csv(data_dir / "membership_spells.csv", dtype=str, keep_default_na=False)
    active = spells[(spells["is_active_now"].str.lower() == "true") & (spells["end_date"] == "")]

    # Active members whose bars stopped (the refresh script found no Schwab data for >14 days):
    # Wikipedia can lag a delisting/acquisition, so close those spells at the last bar date and never re-add them.
    closed_path = rdir / "closed_stale.json"
    closed_stale = {}
    try:
        closed_stale = json.loads(closed_path.read_text(encoding="utf-8"))
    except Exception:
        pass
    stale_changes = []
    try:
        rs = json.loads((rdir / "status.json").read_text(encoding="utf-8"))
        for item in rs.get("stale_active", []):
            code = item["ticker"]
            if code in closed_stale:
                continue
            for _, row in active[active["code"] == code].iterrows():
                stale_changes.append({"detected": str(today), "effective_date": item["last_bar"], "index": row["index"],
                                      "code": code, "name": row["name"], "action": "remove", "sector": "",
                                      "note": f"no Schwab bars since {item['last_bar']}; likely delisted/acquired (closed by data check)"})
            closed_stale[code] = item["last_bar"]
    except Exception as exc:
        LOG.info("no stale-active input (%s)", type(exc).__name__)
    stale_codes = set(closed_stale)
    active = active[~active["code"].isin(stale_codes)]

    fetched, problems = {}, []
    for key in PAGES:
        try:
            members, eff = fetch_index(key)
        except Exception as exc:
            problems.append(f"{key}: fetch/parse failed ({type(exc).__name__}: {exc})")
            continue
        lo, hi = SIZE_RANGE[key]
        if not lo <= len(members) <= hi:
            problems.append(f"{key}: unexpected size {len(members)} (expected {lo}-{hi}); skipped")
            continue
        fetched[key] = (members, eff)

    changes = list(stale_changes)   # dicts
    for key, (members, eff) in fetched.items():
        have = set(active.loc[active["index"] == key, "code"])
        now_set = set(members)
        adds, rems = sorted(now_set - have - stale_codes), sorted(have - now_set)
        if len(adds) + len(rems) > MAX_CHANGES and not args.reconcile:
            problems.append(f"{key}: {len(adds)} adds / {len(rems)} removes exceeds {MAX_CHANGES}; not applied (review manually)")
            status.setdefault("unapplied", {})[key] = {"adds": adds, "removes": rems}
            continue
        names_removed = {norm_name(active.loc[(active['index'] == key) & (active['code'] == c), 'name'].iloc[0]): c for c in rems}
        for c in adds:
            nm, sector = members[c]
            d = eff["added"].get(c)
            note = "effective date from Wikipedia changes table" if d and 0 <= (today - d).days <= RECENT_DAYS else "detection date"
            if not (d and 0 <= (today - d).days <= RECENT_DAYS):
                d = today
            maybe = names_removed.get(norm_name(nm))
            if maybe:
                note += f"; possible ticker change from {maybe}"
            changes.append({"detected": str(today), "effective_date": str(d), "index": key, "code": c, "name": nm,
                            "action": "add", "sector": sector, "note": note})
        for c in rems:
            nm = active.loc[(active["index"] == key) & (active["code"] == c), "name"].iloc[0]
            d = eff["removed"].get(c)
            note = "effective date from Wikipedia changes table" if d and 0 <= (today - d).days <= RECENT_DAYS else "detection date"
            if not (d and 0 <= (today - d).days <= RECENT_DAYS):
                d = today
            changes.append({"detected": str(today), "effective_date": str(d), "index": key, "code": c, "name": nm,
                            "action": "remove", "sector": "", "note": note})

    r3000_changes = check_russell3000(data_dir, today, args.dry_run, args.reconcile, status)
    problems += [p for p in status.pop("problems", []) if p not in problems]
    status["problems"] = problems
    status["indexes_checked"] = {k: len(v[0]) for k, v in fetched.items()}
    status["changes"] = changes
    for p in problems:
        LOG.warning(p)
    LOG.info("index sizes %s; %d changes (%d adds, %d removes)", status["indexes_checked"], len(changes),
             sum(c["action"] == "add" for c in changes), sum(c["action"] == "remove" for c in changes))
    for c in changes:
        LOG.info("  %s %s %s %s (%s)", c["action"].upper(), c["index"], c["code"], c["effective_date"], c["name"])

    if r3000_changes and not args.dry_run:
        log_path = data_dir / "membership_changes_log.csv"
        pd.DataFrame(r3000_changes).to_csv(log_path, mode="a", header=not log_path.exists(), index=False)
    status["r3000_changes"] = len(r3000_changes)
    LOG.info("r3000: %s; %d changes", status.get("r3000"), len(r3000_changes))
    if changes and not args.dry_run:
        bdir = rdir / "backups" / now.strftime("%Y%m%d_%H%M%S")
        bdir.mkdir(parents=True, exist_ok=True)
        files = ["membership_spells.csv", "membership_sp1500.csv", "membership_sp500.csv", "membership_sp400_sp600.csv", "sector_map.csv"]
        for f in files:
            if (data_dir / f).exists():
                shutil.copy2(data_dir / f, bdir / f)
        apply_changes(data_dir, changes)
        log_path = data_dir / "membership_changes_log.csv"
        cl = pd.DataFrame(changes)
        cl.to_csv(log_path, mode="a", header=not log_path.exists(), index=False)
        closed_path.write_text(json.dumps(closed_stale, indent=2, sort_keys=True), encoding="utf-8")
        status["backup"] = str(bdir)
        LOG.info("applied; backups in %s", bdir)
    status["result"] = "problems" if problems else "ok"
    (rdir / "membership_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    return 1 if problems and not fetched else 0


# ------------------------------------------------------------------------------------------------ Russell 3000 (IWV)
IWV_URL = "https://www.ishares.com/us/products/239714/ishares-russell-3000-etf/latest-holdings.csv"
R3000_SIZE_RANGE = (2000, 3300)
R3000_MAX_CHANGES = 450   # the June reconstitution can move ~300-400 names; weekly changes are normally under 30
R3000_COLS = ["ticker", "start_date", "end_date", "index", "name"]
US_EXCHANGES = {"NYSE", "NASDAQ", "Nyse Mkt Llc", "Cboe BZX", "NYSE Arca"}


def fetch_iwv() -> tuple[dict[str, str], str, str]:
    """Return ({code: name}, holdings_as_of_iso, raw_csv_text) for US-listed common stocks in the iShares Russell 3000 ETF."""
    r = requests.get(IWV_URL, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}, timeout=60)
    r.raise_for_status()
    text = r.content.decode("utf-8-sig")
    lines = text.splitlines()
    hdr = next(i for i, ln in enumerate(lines) if ln.startswith("Ticker"))
    as_of = ""
    for ln in lines[:hdr]:
        if ln.startswith("Fund Holdings as of"):
            as_of = pd.to_datetime(ln.split(",", 1)[1].strip().strip('"'), errors="coerce")
            as_of = as_of.date().isoformat() if not pd.isna(as_of) else ""
    df = pd.read_csv(io.StringIO("\n".join(lines[hdr:])), dtype=str, keep_default_na=False)
    df = df[(df["Asset Class"] == "Equity") & (df["Location"] == "United States") & (df["Exchange"].isin(US_EXCHANGES))]
    out: dict[str, str] = {}
    for tk, nm in zip(df["Ticker"], df["Name"]):
        code = re.sub(r"\s+", "-", tk.strip().upper()).replace(".", "-")
        if re.fullmatch(r"[A-Z]{1,5}(-[A-Z])?", code):
            out.setdefault(code, nm)
    return out, as_of, text


def check_russell3000(data_dir: Path, today: date, dry_run: bool, reconcile: bool, status: dict) -> list[dict]:
    """Diff today's IWV holdings against membership_russell3000.csv; open/close spells. Returns change rows."""
    rdir = data_dir / "refresh"
    path = data_dir / "membership_russell3000.csv"
    try:
        members, as_of, raw = fetch_iwv()
    except Exception as exc:
        status.setdefault("problems", []).append(f"r3000: fetch failed ({type(exc).__name__}: {exc})")
        return []
    lo, hi = R3000_SIZE_RANGE
    if not lo <= len(members) <= hi:
        status.setdefault("problems", []).append(f"r3000: unexpected size {len(members)} (expected {lo}-{hi}); skipped")
        return []
    status["r3000"] = {"size": len(members), "holdings_as_of": as_of}
    snap_dir = rdir / "iwv_snapshots"
    if not dry_run:
        snap_dir.mkdir(parents=True, exist_ok=True)
        (snap_dir / f"IWV_{as_of or today}.csv").write_text(raw, encoding="utf-8")
    eff = date.fromisoformat(as_of) if as_of else today
    if not path.exists():
        # baseline: members before tracking began (blank start_date = member as of the first snapshot or earlier)
        base = pd.DataFrame([{"ticker": c, "start_date": "", "end_date": "", "index": "r3000", "name": n} for c, n in sorted(members.items())], columns=R3000_COLS)
        status["r3000"]["baseline_created"] = True
        if not dry_run:
            base.to_csv(path, index=False)
        LOG.info("r3000 baseline: %d members (holdings as of %s)", len(base), as_of)
        return []
    cur = pd.read_csv(path, dtype=str, keep_default_na=False)
    active = cur[cur["end_date"] == ""]
    have = set(active["ticker"])
    adds, rems = sorted(set(members) - have), sorted(have - set(members))
    if len(adds) + len(rems) > R3000_MAX_CHANGES and not reconcile:
        status.setdefault("problems", []).append(f"r3000: {len(adds)} adds / {len(rems)} removes exceeds {R3000_MAX_CHANGES}; not applied (review)")
        status["r3000"]["unapplied"] = {"adds": adds, "removes": rems}
        return []
    changes = [{"detected": str(today), "effective_date": str(eff), "index": "r3000", "code": c, "name": members[c], "action": "add",
                "sector": "", "note": f"IWV holdings as of {as_of}"} for c in adds]
    names = dict(zip(active["ticker"], active["name"]))
    changes += [{"detected": str(today), "effective_date": str(eff), "index": "r3000", "code": c, "name": names.get(c, ""), "action": "remove",
                 "sector": "", "note": f"IWV holdings as of {as_of}"} for c in rems]
    if changes and not dry_run:
        bdir = rdir / "backups" / datetime.now(CT).strftime("%Y%m%d_%H%M%S_r3000")
        bdir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, bdir / path.name)
        cur.loc[(cur["ticker"].isin(rems)) & (cur["end_date"] == ""), "end_date"] = str(eff)
        new_rows = [{"ticker": c["code"], "start_date": c["effective_date"], "end_date": "", "index": "r3000", "name": c["name"]} for c in changes if c["action"] == "add"]
        if new_rows:
            cur = pd.concat([cur, pd.DataFrame(new_rows)], ignore_index=True)
        cur.to_csv(path, index=False)
    return changes


def apply_changes(data_dir: Path, changes: list[dict]) -> None:
    sp = pd.read_csv(data_dir / "membership_spells.csv", dtype=str, keep_default_na=False)
    new_rows = []
    for c in changes:
        mask = (sp["index"] == c["index"]) & (sp["code"] == c["code"]) & (sp["end_date"] == "")
        if c["action"] == "remove":
            sp.loc[mask, "end_date"] = c["effective_date"]
            sp.loc[mask, "is_active_now"] = "False"
        elif not mask.any():
            new_rows.append({"index": c["index"], "code": c["code"], "name": c["name"], "start_date": c["effective_date"],
                             "end_date": "", "pre_history_member": "False", "is_active_now": "True", "is_delisted_flag": "False"})
    if new_rows:
        sp = pd.concat([sp, pd.DataFrame(new_rows)], ignore_index=True)
    sp.to_csv(data_dir / "membership_spells.csv", index=False)

    def upd(fname, idx_set):
        f = data_dir / fname
        df = pd.read_csv(f, dtype=str, keep_default_na=False)
        add = []
        for c in changes:
            if c["index"] not in idx_set:
                continue
            m = (df["ticker"] == c["code"]) & (df["index"] == c["index"]) & (df["end_date"] == "")
            if c["action"] == "remove":
                df.loc[m, "end_date"] = c["effective_date"]
            elif not m.any():
                add.append({"ticker": c["code"], "start_date": c["effective_date"], "end_date": "", "index": c["index"]})
        if add:
            df = pd.concat([df, pd.DataFrame(add)], ignore_index=True)
        df.to_csv(f, index=False)

    upd("membership_sp1500.csv", {"sp400", "sp500", "sp600"})
    upd("membership_sp500.csv", {"sp500"})
    upd("membership_sp400_sp600.csv", {"sp400", "sp600"})

    sm_path = data_dir / "sector_map.csv"
    sm = pd.read_csv(sm_path, dtype=str, keep_default_na=False)
    add = [{"code": c["code"], "etf": ETF.get(c["sector"], ""), "source": "gics_today", "sic": ""}
           for c in changes if c["action"] == "add" and c["code"] not in set(sm["code"])]
    if add:
        sm = pd.concat([sm, pd.DataFrame(add)], ignore_index=True)
        sm.to_csv(sm_path, index=False)


if __name__ == "__main__":
    sys.exit(main())
