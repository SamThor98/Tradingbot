
"""HC18 shadow tracker. Observation only. Never places orders."""
from __future__ import annotations

import hashlib
import html
import json
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
import sys
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from calendar_nyse import is_session, next_session_after, next_session_on_or_after, session_open_utc
from ledger import Ledger, canonical, sha256_text, utc_now_iso

LEDGER_PATH = Path(r"C:\TB_data\forward_ledger\ledger.jsonl")
STATE_PATH = Path(r"C:\TB_data\forward_ledger\hc18_shadow_state.json")
PRICE_DIRS = [
    Path(r"D:\TradingBot\data\eodhd\compact\eod"),
    Path(r"D:\TradingBot\data\eodhd\compact\eod_extra"),
]
SHARES_PATH = Path(r"C:\TB_data\catalyst_study\data\pit_shares.parquet")
MAP_PATH = Path(r"C:\TB_data\xbrl_full\ticker_cik_map_full.parquet")
CONFIG = {
    "experiment_id": "PROM-HC18-SIZE-4SLOTS-HRP",
    "hold_days": 60,
    "trail": 0.15,
    "trail_arm": 0.15,
    "parabolic_gain": 0.35,
    "parabolic_window": 10,
    "pre_earn_min_hold": 30,
    "stop": 0.25,
    "slots": 5,
    "sizing": "HRP",
    "mv_cap": 0.20,
    "earnings_open_gap_min": 0.03,
    "price_min": 5.0,
    "adv20_min": 1_000_000.0,
    "pit_mcap_floor": 50_000_000.0,
    "slippage_bps_side": 15.0,
    "places_order": False,
}
CONFIG_HASH = hashlib.sha256(json.dumps(CONFIG, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
TRACK_START = "2027-01-02T02:30:00Z"  # tracking begins this evening; earlier entries are not prospective
UA = {"User-Agent": "TradingBot research observation bot contact research@local", "Accept-Encoding": "gzip, deflate"}
ET = ZoneInfo("America/New_York")

MONTHS = r"(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan\.?|Feb\.?|Mar\.?|Apr\.?|Jun\.?|Jul\.?|Aug\.?|Sep\.?|Sept\.?|Oct\.?|Nov\.?|Dec\.?)"
DATE_RE = re.compile(rf"\b({MONTHS}\s+\d{{1,2}},?\s+20\d{{2}}|\d{{1,2}}/\d{{1,2}}/20\d{{2}})\b", re.IGNORECASE)
PDUFA_ANCHOR_RE = re.compile(r"(PDUFA|target action date|action date|Prescription Drug User Fee Act)", re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def _get(url: str, timeout: int = 30) -> requests.Response:
    last = None
    for attempt in range(3):
        try:
            resp = requests.get(url, headers=UA, timeout=timeout)
            if resp.status_code == 429:
                time.sleep(2 * (attempt + 1))
                continue
            return resp
        except Exception as exc:
            last = exc
            time.sleep(1 + attempt)
    raise RuntimeError(f"GET failed {url}: {last}")


def clean_html(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", raw)
    txt = html.unescape(TAG_RE.sub(" ", raw))
    return WS_RE.sub(" ", txt).strip()


def parse_pdufa_date(txt: str, fdate_str: str) -> str | None:
    fdt = pd.to_datetime(fdate_str, errors="coerce")
    if pd.isna(fdt):
        return None
    best = None
    best_dist = 10**9
    for m in PDUFA_ANCHOR_RE.finditer(txt):
        s = max(0, m.start() - 120)
        e = min(len(txt), m.end() + 240)
        win = txt[s:e]
        anchor_pos = m.start() - s
        for dm in DATE_RE.finditer(win):
            ds = dm.group(1).replace("Sept.", "Sep").replace("Sept ", "Sep ")
            dt = pd.to_datetime(ds, errors="coerce")
            if pd.isna(dt):
                continue
            delta = (dt - fdt).days
            if 1 <= delta <= 240:
                dist = abs(dm.start() - anchor_pos)
                if dist < best_dist:
                    best_dist = dist
                    best = dt.strftime("%Y-%m-%d")
    return best


def load_state() -> dict[str, Any]:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return {"seen_signals": [], "entries": {}, "exits": {}, "earnings_dates": {}}


def save_state(state: dict[str, Any]) -> None:
    STATE_PATH.write_text(json.dumps(state, indent=2, default=str), encoding="utf-8")


def price_path(ticker: str) -> Path | None:
    for folder in PRICE_DIRS:
        p = folder / f"{ticker}.parquet"
        if p.exists():
            return p
    return None


def load_bars(ticker: str) -> pd.DataFrame | None:
    path = price_path(ticker)
    if path is None:
        return None
    df = pd.read_parquet(path)
    if not isinstance(df.index, pd.DatetimeIndex):
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"])
            df = df.set_index("date")
        else:
            return None
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
    close = df["close"].astype(float)
    if "adjusted_close" in df.columns:
        adj = df["adjusted_close"].astype(float)
        factor = (adj / close).replace([float("inf"), float("-inf")], pd.NA)
    else:
        adj = close
        factor = 1.0
    out = pd.DataFrame({
        "open": df["open"].astype(float) * factor,
        "high": df["high"].astype(float) * factor,
        "low": df["low"].astype(float) * factor,
        "close": adj,
        "raw_close": close,
        "dollar_vol": close * df["volume"].astype(float),
    }, index=df.index)
    out["adv20"] = out["dollar_vol"].rolling(20).mean()
    return out


_BARS: dict[str, pd.DataFrame | None] = {}

def bars(ticker: str) -> pd.DataFrame | None:
    if ticker not in _BARS:
        _BARS[ticker] = load_bars(ticker)
    return _BARS[ticker]


def parse_acceptance(value: str) -> datetime | None:
    if not value:
        return None
    ts = pd.Timestamp(value)
    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")
    return ts.tz_convert("UTC").to_pydatetime()


def entry_session_for(accepted: datetime) -> date:
    et = accepted.astimezone(ET)
    d = et.date()
    if is_session(d) and (et.hour < 9 or (et.hour == 9 and et.minute < 30)):
        return d
    if is_session(d):
        return next_session_after(d)
    return next_session_on_or_after(d)


def daily_8k_rows(start: date, end: date) -> list[dict[str, str]]:
    rows = []
    d = start
    while d <= end:
        q = (d.month - 1) // 3 + 1
        url = f"https://www.sec.gov/Archives/edgar/daily-index/{d.year}/QTR{q}/form.{d.strftime('%Y%m%d')}.idx"
        resp = _get(url)
        if resp.status_code == 200:
            for ln in resp.text.splitlines():
                if not ln.startswith("8-K"):
                    continue
                parts = ln.split()
                if len(parts) < 5:
                    continue
                path = parts[-1]
                filed = parts[-2]
                cik = parts[-3]
                if not path.startswith("edgar/"):
                    continue
                acc = Path(path).stem
                rows.append({"cik": str(cik).zfill(10), "accession": acc, "filing_date": f"{filed[:4]}-{filed[4:6]}-{filed[6:8]}", "path": path})
        d += timedelta(days=1)
    # unique
    seen = set()
    out = []
    for r in rows:
        key = (r["cik"], r["accession"])
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


_SUB: dict[str, dict] = {}

def submissions(cik: str) -> dict:
    if cik not in _SUB:
        resp = _get(f"https://data.sec.gov/submissions/CIK{cik}.json")
        _SUB[cik] = resp.json() if resp.status_code == 200 else {}
        time.sleep(0.12)
    return _SUB[cik]


def filing_meta(cik: str, accession: str) -> dict[str, Any]:
    data = submissions(cik)
    rec = data.get("filings", {}).get("recent", {})
    accs = rec.get("accessionNumber") or []
    tickers = data.get("tickers") or []
    for i, acc in enumerate(accs):
        if acc == accession:
            items = rec.get("items", [""] * len(accs))
            it = items[i] if i < len(items) else ""
            if isinstance(it, list):
                it = ",".join(str(x) for x in it)
            return {
                "items": str(it),
                "acceptance": (rec.get("acceptanceDateTime") or [""])[i] if i < len(rec.get("acceptanceDateTime") or []) else "",
                "primary": (rec.get("primaryDocument") or [""])[i] if i < len(rec.get("primaryDocument") or []) else "",
                "ticker": str(tickers[0]).upper() if tickers else "",
                "form": (rec.get("form") or [""])[i] if i < len(rec.get("form") or []) else "",
            }
    return {"items": "", "acceptance": "", "primary": "", "ticker": str(tickers[0]).upper() if tickers else "", "form": ""}


def pdufa_hits(start: date, end: date) -> list[dict[str, Any]]:
    url = (
        "https://efts.sec.gov/LATEST/search-index?q=%22PDUFA%22&forms=8-K"
        f"&dateRange=custom&startdt={start.isoformat()}&enddt={end.isoformat()}"
    )
    resp = _get(url)
    if resp.status_code != 200:
        return []
    hits = resp.json().get("hits", {}).get("hits", [])
    out = []
    seen = set()
    for h in hits:
        src = h.get("_source") or {}
        cik = str((src.get("ciks") or [""])[0]).zfill(10)
        adsh = str(src.get("adsh") or "")
        doc = str(h.get("_id") or "").split(":")[-1]
        key = (cik, adsh)
        if not adsh or key in seen:
            continue
        seen.add(key)
        name = " ".join(src.get("display_names") or [])
        m = re.search(r"\(([A-Z][A-Z0-9.\-]{0,9})\)", name)
        out.append({
            "cik": cik,
            "accession": adsh,
            "filing_date": src.get("file_date"),
            "doc": doc,
            "ticker_hint": m.group(1) if m else "",
        })
    return out


def shares_asof(cik: str, asof: date) -> float | None:
    if not SHARES_PATH.exists():
        return None
    df = pd.read_parquet(SHARES_PATH)
    df["cik"] = df["cik"].astype(str).str.zfill(10)
    sub = df[df["cik"] == cik].copy()
    if sub.empty:
        return None
    sub["filed"] = pd.to_datetime(sub["filed"])
    sub = sub[sub["filed"] <= pd.Timestamp(asof)].sort_values("filed")
    if sub.empty:
        return None
    return float(sub["shares"].iloc[-1])


def append_row(ledger: Ledger, rows: list, payload: dict) -> dict:
    payload = dict(payload)
    payload["places_order"] = False
    payload.setdefault("order_assumption", "none_observation_only")
    return ledger.append(payload, rows)


def run_shadow(now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(ET).date()
    start = today - timedelta(days=8)
    ledger = Ledger(LEDGER_PATH)
    rows = ledger.load_verified()
    state = load_state()
    seen = set(state.get("seen_signals") or [])
    appended = []
    pending_gap = 0
    skipped_past_entry = 0
    errors = []

    # Earnings Item 2.02
    try:
        filings = daily_8k_rows(start, today)
    except Exception as exc:
        filings = []
        errors.append(f"daily_index:{type(exc).__name__}:{exc}")

    earnings_events = []
    for f in filings:
        try:
            meta = filing_meta(f["cik"], f["accession"])
        except Exception as exc:
            errors.append(f"submissions:{f['accession']}:{type(exc).__name__}")
            continue
        if "2.02" not in meta.get("items", ""):
            continue
        ticker = meta.get("ticker") or ""
        if not ticker:
            continue
        accepted = parse_acceptance(meta.get("acceptance") or "")
        if accepted is None:
            continue
        ent = entry_session_for(accepted)
        earnings_events.append({
            "kind": "earnings_gap",
            "ticker": ticker,
            "cik": f["cik"],
            "accession": f["accession"],
            "filing_date": f["filing_date"],
            "accepted": accepted,
            "entry_session": ent,
            "items": meta.get("items"),
        })
        state.setdefault("earnings_dates", {}).setdefault(ticker, [])
        if ent.isoformat() not in state["earnings_dates"][ticker]:
            state["earnings_dates"][ticker].append(ent.isoformat())

    # PDUFA disclosures
    try:
        phits = pdufa_hits(start, today)
    except Exception as exc:
        phits = []
        errors.append(f"efts:{type(exc).__name__}:{exc}")
    pdufa_events = []
    for h in phits:
        try:
            meta = filing_meta(h["cik"], h["accession"])
            doc = h.get("doc") or meta.get("primary") or ""
            url = f"https://www.sec.gov/Archives/edgar/data/{int(h['cik'])}/{h['accession'].replace('-', '')}/{doc}"
            resp = _get(url)
            time.sleep(0.12)
            if resp.status_code != 200:
                continue
            txt = clean_html(resp.text[:250000])
            target = parse_pdufa_date(txt[:15000], h["filing_date"])
            if not target:
                continue
            accepted = parse_acceptance(meta.get("acceptance") or "")
            if accepted is None:
                continue
            ent = entry_session_for(accepted)
            ticker = meta.get("ticker") or h.get("ticker_hint") or ""
            if not ticker:
                continue
            target_d = date.fromisoformat(target)
            # exit the session before the PDUFA date
            exit_d = target_d
            # step back one session
            probe = target_d - timedelta(days=1)
            while not is_session(probe):
                probe -= timedelta(days=1)
            exit_d = probe
            sessions_ahead = 0
            cur = ent
            while cur < target_d and sessions_ahead < 130:
                cur = next_session_after(cur)
                sessions_ahead += 1
            if not (5 <= sessions_ahead <= 120):
                continue
            pdufa_events.append({
                "kind": "pdufa_runup",
                "ticker": ticker,
                "cik": h["cik"],
                "accession": h["accession"],
                "filing_date": h["filing_date"],
                "accepted": accepted,
                "entry_session": ent,
                "pdufa_target": target,
                "planned_exit_session": exit_d.isoformat(),
            })
        except Exception as exc:
            errors.append(f"pdufa:{h.get('accession')}:{type(exc).__name__}")

    for ev in earnings_events + pdufa_events:
        key = f"hc18:{ev['kind']}:{ev['accession']}:{ev['ticker']}"
        if key in seen:
            continue
        entry_open = session_open_utc(ev["entry_session"])
        if entry_open <= now:
            skipped_past_entry += 1
            seen.add(key)
            continue
        # liquidity on last available bar before entry
        df = bars(ev["ticker"])
        last_close = None
        adv = None
        if df is not None and len(df):
            prior = df[df.index.date < ev["entry_session"]]
            if len(prior):
                last_close = float(prior["raw_close"].iloc[-1])
                adv = float(prior["adv20"].iloc[-1]) if pd.notna(prior["adv20"].iloc[-1]) else None
        if last_close is not None and last_close < 5.0:
            seen.add(key)
            continue
        if adv is not None and adv < 1_000_000:
            seen.add(key)
            continue
        sh = shares_asof(ev["cik"], ev["accepted"].date())
        mcap = (last_close * sh) if (last_close is not None and sh is not None) else None
        if mcap is not None and mcap < 50_000_000:
            seen.add(key)
            continue
        signal_id = key
        payload = {
            "record_type": "signal",
            "signal_id": signal_id,
            "source": "hc18_shadow",
            "source_key": key,
            "ticker": ev["ticker"],
            "ticker_asof": ev["ticker"],
            "signal_type": ev["kind"],
            "definition_version": "hc18_shadow_v1",
            "definition_hash": CONFIG_HASH[:16],
            "strategy_hash": CONFIG_HASH[:16],
            "config_hash": CONFIG_HASH,
            "feature_snapshot_hash": sha256_text(canonical({
                "accession": ev["accession"],
                "kind": ev["kind"],
                "entry": ev["entry_session"].isoformat(),
                "target": ev.get("pdufa_target"),
            })),
            "generated_at": utc_now_iso(),
            "decision_at_utc": ev["accepted"].strftime("%Y-%m-%dT%H:%M:%SZ"),
            "data_as_of": ev["filing_date"],
            "decision_session": ev["entry_session"].isoformat(),
            "reference_price_rule": "next_session_open_recorded_after_the_fact",
            "reference_price": None,
            "horizons": [5, 20, 60],
            "benchmarks": ["SPY", "IWM", "RSP"],
            "prereg_id": "PROM-HC18-SIZE-4SLOTS-HRP",
            "eligible": True,
            "eligible_prospective": True,
            "shadow": True,
            "places_order": False,
            "paper_portfolio": False,
            "order_assumption": "none_observation_only",
            "state": {
                "kind": ev["kind"],
                "accession": ev["accession"],
                "cik": ev["cik"],
                "items": ev.get("items"),
                "entry_session": ev["entry_session"].isoformat(),
                "pdufa_target": ev.get("pdufa_target"),
                "planned_exit_session": ev.get("planned_exit_session"),
                "last_close": last_close,
                "adv20": adv,
                "mcap": mcap,
                "gap_rule": "enter only if open gap >= 3%" if ev["kind"] == "earnings_gap" else "enter after disclosure; exit session before PDUFA date",
                "stop": 0.25,
                "hold_days": 60,
                "places_order": False,
            },
            "provenance": {
                "logger": "research/forward_ledger/hc18_shadow.py",
                "source_feed": "SEC EDGAR daily index, submissions, and full-text search",
                "places_order": False,
                "paper_portfolio": False,
            },
            "logged_at": utc_now_iso(),
        }
        row = append_row(ledger, rows, payload)
        seen.add(key)
        appended.append(row["signal_id"])

    # Hypothetical entries and exits for logged HC18 signals
    entries_added = 0
    exits_added = 0
    existing_entry = {r.get("signal_id") for r in rows if r.get("record_type") == "hc18_hypothetical_entry"}
    existing_exit = {r.get("signal_id") for r in rows if r.get("record_type") == "hc18_hypothetical_exit"}
    existing_reject = {r.get("signal_id") for r in rows if r.get("record_type") == "hc18_gap_reject"}
    signals = [r for r in rows if r.get("record_type") == "signal" and r.get("source") == "hc18_shadow"]

    for sig in signals:
        sid = sig["signal_id"]
        ticker = str(sig.get("ticker") or "").upper()
        st = sig.get("state") or {}
        kind = st.get("kind")
        entry_session = date.fromisoformat(st["entry_session"])
        df = bars(ticker)
        if df is None:
            continue
        if sid not in existing_entry and sid not in existing_reject:
            if entry_session not in set(df.index.date):
                pending_gap += 1
                continue
            loc = list(df.index.date).index(entry_session)
            if loc == 0:
                continue
            prev_close = float(df["close"].iloc[loc - 1])
            op = float(df["open"].iloc[loc])
            if prev_close <= 0 or op <= 0:
                continue
            gap = op / prev_close - 1.0
            if kind == "earnings_gap" and gap < 0.03:
                append_row(ledger, rows, {
                    "record_type": "hc18_gap_reject",
                    "signal_id": sid,
                    "source": "hc18_shadow",
                    "ticker": ticker,
                    "entry_session": entry_session.isoformat(),
                    "open_gap": round(gap, 6),
                    "reason": "open_gap_below_3pct",
                    "logged_at": utc_now_iso(),
                    "places_order": False,
                })
                existing_reject.add(sid)
                continue
            append_row(ledger, rows, {
                "record_type": "hc18_hypothetical_entry",
                "signal_id": sid,
                "source": "hc18_shadow",
                "ticker": ticker,
                "kind": kind,
                "entry_session": entry_session.isoformat(),
                "entry_price": op,
                "open_gap": round(gap, 6),
                "stop_price": op * 0.75,
                "logged_at": utc_now_iso(),
                "places_order": False,
            })
            existing_entry.add(sid)
            entries_added += 1
            state.setdefault("entries", {})[sid] = {"entry_price": op, "entry_session": entry_session.isoformat(), "kind": kind}

        if sid not in existing_entry or sid in existing_exit:
            continue
        entry_rows = [r for r in rows if r.get("record_type") == "hc18_hypothetical_entry" and r.get("signal_id") == sid]
        if not entry_rows:
            continue
        entry_px = float(entry_rows[-1]["entry_price"])
        dates = list(df.index.date)
        if entry_session not in set(dates):
            continue
        start_loc = dates.index(entry_session)
        stop_px = entry_px * 0.75
        peak = entry_px
        exit_px = None
        exit_reason = None
        exit_session = None
        earn_dates = [date.fromisoformat(x) for x in state.get("earnings_dates", {}).get(ticker, [])]
        for j in range(start_loc, len(df)):
            sess = dates[j]
            ao = float(df["open"].iloc[j])
            al = float(df["low"].iloc[j])
            ac = float(df["close"].iloc[j])
            ah = max(ao, ac)
            held = j - start_loc
            if j > start_loc and ao <= stop_px:
                exit_px, exit_reason, exit_session = ao, "gap_stop", sess
                break
            if al <= stop_px:
                exit_px, exit_reason, exit_session = stop_px, "resting_stop", sess
                break
            if kind == "pdufa_runup" and st.get("planned_exit_session") and sess >= date.fromisoformat(st["planned_exit_session"]):
                exit_px, exit_reason, exit_session = ac, "pdufa_day_before", sess
                break
            if kind != "pdufa_runup" and held >= 60:
                exit_px, exit_reason, exit_session = ac, "time_exit", sess
                break
            if kind != "pdufa_runup" and held >= 30:
                future_earn = [e for e in earn_dates if e > sess and e > entry_session]
                if future_earn and future_earn[0] == next_session_after(sess):
                    exit_px, exit_reason, exit_session = ac, "pre_earn_exit", sess
                    break
            peak = max(peak, ah)
            if peak >= entry_px * 1.15:
                stop_px = max(stop_px, peak * 0.85)
        if exit_px is None:
            continue
        cost = 0.0015
        net = (exit_px * (1 - cost)) / (entry_px * (1 + cost)) - 1.0
        append_row(ledger, rows, {
            "record_type": "hc18_hypothetical_exit",
            "signal_id": sid,
            "source": "hc18_shadow",
            "ticker": ticker,
            "kind": kind,
            "exit_session": exit_session.isoformat() if exit_session else None,
            "exit_price": exit_px,
            "exit_reason": exit_reason,
            "net_return": round(net, 6),
            "net_r": round(net / 0.25, 6),
            "logged_at": utc_now_iso(),
            "places_order": False,
        })
        existing_exit.add(sid)
        exits_added += 1

    state["seen_signals"] = sorted(seen)
    save_state(state)
    return {
        "ok": not errors,
        "places_order": False,
        "signals_appended": appended,
        "hypothetical_entries_added": entries_added,
        "hypothetical_exits_added": exits_added,
        "skipped_entry_already_passed": skipped_past_entry,
        "pending_entry_price": pending_gap,
        "earnings_8k_seen": len(earnings_events),
        "pdufa_seen": len(pdufa_events),
        "errors": errors[:12],
        "config_hash": CONFIG_HASH,
    }


if __name__ == "__main__":
    print(json.dumps(run_shadow(), indent=2, default=str))

