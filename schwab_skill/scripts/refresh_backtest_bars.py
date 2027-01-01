#!/usr/bin/env python
"""Daily refresh of the TradingBot backtest bar database (EODHD compact set) plus the forward-tracker export.

Universe = active S&P 400/500/600 members (membership_spells.csv)
         + active Russell 3000 holdings (membership_russell3000.csv, from iShares IWV)
         + refresh/extra_universe.csv (the forward tracker's liquid all-US names that are in neither index)
         + the tracker's ETFs/benchmarks and VIX.

New daily bars are fetched read-only from Schwab market data through the repo's existing price-history client
(market_data.get_daily_history_with_meta) and appended to the per-ticker parquet. S&P names live in eod/, every other
name in eod_extra/. The same run writes the export folder the forward paper tracker reads (see export_session).

Safety properties
- Read-only Schwab market data only. No order, account, or trading endpoint is imported or called.
- Never refreshes OAuth tokens (the running TradingBot owns the single-use refresh token). It re-reads
  tokens_market.enc from disk when it needs a fresher access token.
- Stored bars are never changed by an append. A split (overlapping Schwab closes differ from stored by a clean
  split ratio on every pre-split day) is auto re-adjusted ONLY after the original file is backed up to
  refresh/readjust_backups/; anything else that differs by more than 2% is flagged in refresh/readjust_flags.json
  and not appended.
- Idempotent: running twice appends nothing the second time.

Price basis: open/high/low/close split-adjusted, not dividend-adjusted (same as Schwab daily candles). New bars get
adjusted_close = close (price only; the EODHD total-return series is not extended).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import logging.handlers
import os
import shutil
import sys
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

SKILL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_DIR))

import pandas as pd  # noqa: E402

DEFAULT_DATA_DIR = Path(r"D:\TradingBot\data\eodhd\compact")
CT = ZoneInfo("America/Chicago")
MISMATCH_TOL = 0.02
OVERLAP_DAYS = 10
NEW_FILE_START = date(2011, 1, 1)
LOG = logging.getLogger("refresh_backtest_bars")
BAR_COLS = ["open", "high", "low", "close", "volume", "adjusted_close"]
# ETFs/benchmarks the forward tracker needs every day (BENCHMARKS + SECTOR_ETFS in scripts/run_conviction_entry_search.py)
TRACKER_ETFS = ["SPY", "QQQ", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY", "IWM"]  # IWM: 200d bear-regime flag after the 2027-01-08 Schwab cutover
VIX_CODE = "VIX"
SYMBOL_DEFAULTS = {VIX_CODE: "$VIX"}
_FWD = [1.5, 2, 2.5, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50, 100]   # n-for-1 style splits seen in practice
CLEAN_SPLITS = sorted({float(x) for x in _FWD} | {1.0 / x for x in _FWD})   # forward and reverse
EXPORT_KEEP_SESSIONS = 10
DEFAULT_DEADLINE = "18:20"   # CT; the forward tracker runs after 6:30 PM CT


def configure_env() -> None:
    """Must run before market_data / schwab_auth are imported (they read these at import time). Called from main()."""
    os.environ["SCHWAB_AUTO_REFRESH"] = "0"      # no background token-refresh threads
    os.environ["SCHWAB_ONLY_DATA"] = "true"      # no yfinance/polygon fallback (keeps one price basis)
    os.environ.setdefault("SCHWAB_MARKET_MAX_RPM", "90")   # ~3,000 names in ~35 min; Schwab's cap is ~120/min, leave headroom
    os.environ.setdefault("SCHWAB_MARKET_RATE_BURST", "5")


def setup_logging(refresh_dir: Path) -> None:
    refresh_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = logging.handlers.RotatingFileHandler(refresh_dir / "refresh.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8")
    fh.setFormatter(fmt)
    LOG.setLevel(logging.INFO)
    for h in list(LOG.handlers):
        LOG.removeHandler(h)
    LOG.addHandler(fh)
    if sys.stdout is not None:
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        LOG.addHandler(sh)


def last_complete_session(now_ct: datetime) -> date:
    """Latest weekday whose regular session has closed (3:00 PM CT) plus a 30-minute settle."""
    d = now_ct.date()
    if now_ct.hour * 60 + now_ct.minute < 15 * 60 + 30:
        d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def schwab_symbol_candidates(code: str, overrides: dict[str, str]) -> list[str]:
    if code in overrides:
        return [overrides[code]]
    if code in SYMBOL_DEFAULTS:
        return [SYMBOL_DEFAULTS[code]]
    if "-" in code:
        return [code.replace("-", "/"), code.replace("-", "."), code]
    return [code]


class TokenReloader:
    """Replace SchwabSession.force_refresh with a disk re-read (never calls Schwab's token endpoint)."""

    def __init__(self, auth):
        self.session = auth.market_session
        self.session.force_refresh = self.reload  # type: ignore[assignment]

    def reload(self) -> bool:
        before = (self.session._tokens or {}).get("access_token")
        try:
            ok = self.session.load_tokens()
        except Exception as exc:  # decrypt / io error
            LOG.warning("token reload failed: %s", type(exc).__name__)
            return False
        after = (self.session._tokens or {}).get("access_token")
        return bool(ok and after and after != before)


def read_bars(path: Path) -> pd.DataFrame:
    df = pd.read_parquet(path)
    if not isinstance(df.index, pd.DatetimeIndex):
        if "Date" in df.columns:
            df = df.set_index("Date")
        elif "date" in df.columns:
            df = df.set_index("date")
    df.index = pd.DatetimeIndex(df.index)
    df.index.name = "Date"
    return df.sort_index()


def write_atomic(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".parquet.tmp")
    df.to_parquet(tmp)
    os.replace(tmp, path)


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _active_codes(path: Path, code_col: str) -> set[str]:
    if not path.exists():
        return set()
    m = pd.read_csv(path, dtype=str, keep_default_na=False)
    if "is_active_now" in m.columns:
        m = m[m["is_active_now"].str.lower() == "true"]
    m = m[m["end_date"].str.strip() == ""]
    return set(m[code_col])


def load_universe(data_dir: Path) -> dict[str, str]:
    """code -> source tag ('etf', 'sp', 'r3000', 'tracker'), ordered ETFs first, then S&P, Russell 3000, tracker extras."""
    out: dict[str, str] = {}
    for c in TRACKER_ETFS + [VIX_CODE]:
        out[c] = "etf"
    for c in sorted(_active_codes(data_dir / "membership_spells.csv", "code")):
        out.setdefault(c, "sp")
    for c in sorted(_active_codes(data_dir / "membership_russell3000.csv", "ticker")):
        out.setdefault(c, "r3000")
    ex = data_dir / "refresh" / "extra_universe.csv"
    if ex.exists():
        for c in pd.read_csv(ex, dtype=str)["code"].dropna():
            out.setdefault(c.strip(), "tracker")
    return out


def bar_path(data_dir: Path, code: str, source: str) -> Path:
    p = data_dir / "eod" / f"{code}.parquet"
    if p.exists() or source == "sp":
        return p
    return data_dir / "eod_extra" / f"{code}.parquet"


TRANSIENT_MARKERS = ("ssl", "connectionerror", "connection reset", "connection aborted", "timeout", "timed out",
                     "remotedisconnected", "unexpected_eof", "429", "502", "503", "504")
RETRY_DELAYS = (2, 5)
CIRCUIT_THRESHOLD = 3
CIRCUIT_PAUSE_SEC = 60
MAX_CIRCUIT_PAUSES = 2
INCOMPLETE_EXIT = 4


def is_transient(err) -> bool:
    text = str(err or "").lower()
    return any(marker in text for marker in TRANSIENT_MARKERS)


def fetch(auth, code, start: date, end_dt: datetime, overrides, extended=False):
    """Retry transient network errors on the same symbol before trying another symbol."""
    from market_data import get_daily_history_with_meta

    last_err = None
    for sym in schwab_symbol_candidates(code, overrides):
        for attempt in range(len(RETRY_DELAYS) + 1):
            df, meta = get_daily_history_with_meta(
                sym, auth=auth, skill_dir=SKILL_DIR,
                start_date=datetime(start.year, start.month, start.day, tzinfo=timezone.utc),
                end_date=end_dt, extended_history=extended,
            )
            err = meta.get("fallback_reason")
            if not err:
                return df, sym, None
            last_err = str(err)
            if is_transient(last_err) and attempt < len(RETRY_DELAYS):
                delay = RETRY_DELAYS[attempt]
                time.sleep(delay)
                continue
            break
        if is_transient(last_err):
            break
    return pd.DataFrame(), None, last_err or "unknown"


def classify_overlap(stored_close: pd.Series, schwab_close: pd.Series) -> dict:
    """Compare overlapping closes. Returns {'ok': True} or a description of the mismatch.

    A split shows up as stored/schwab == R (new shares per old) on every pre-split day and ~1 after it.
    """
    ratio = (stored_close / schwab_close).astype(float)
    bad = (ratio - 1).abs() > MISMATCH_TOL
    if not bad.any():
        return {"ok": True}
    pre = ratio[bad]
    r = float(pre.median())
    spread = float((pre / r - 1).abs().max())
    clean = min(CLEAN_SPLITS, key=lambda x: abs(x / r - 1)) if r > 0 else None
    is_clean = clean is not None and abs(clean / r - 1) < 0.015 and spread < 0.015 and (r >= 1.4 or r <= 0.7)  # 5-for-4 style ratios are flagged, not auto-applied
    post = ratio[~bad]
    # Schwab back-adjusts history for special cash dividends: stored - schwab is one constant dollar amount on every pre-ex day
    dd = (stored_close - schwab_close)[bad].astype(float)
    D = float(dd.median())
    div_like = bool(D > 0 and D / float(stored_close[bad].median()) < 0.4 and
                    ((dd - D).abs() <= (0.004 * stored_close[bad]).clip(lower=0.02)).all())
    # the bad days must be one contiguous block at the start (everything before the ex-date)
    contiguous = bool(bad.iloc[: len(pre)].all()) if len(post) else True
    ex_date = post.index.min() if len(post) else None
    if len(post) and (post.index.min() < pre.index.max()):
        contiguous = False
    return {"ok": False, "ratio": r, "spread": spread, "clean": float(clean) if is_clean else None, "contiguous": contiguous,
            "dividend_like": div_like and not is_clean, "dividend": D,
            "ex_date": ex_date, "worst": float((ratio - 1).abs().max()), "n_bad": int(bad.sum())}


def readjust_for_split(existing: pd.DataFrame, ratio: float, ex_date) -> pd.DataFrame:
    out = existing.copy()
    m = out.index < ex_date if ex_date is not None else out.index == out.index
    for c in ("open", "high", "low", "close", "adjusted_close"):
        out.loc[m, c] = out.loc[m, c] / ratio
    out.loc[m, "volume"] = out.loc[m, "volume"] * ratio
    return out


def process_ticker(code, source, data_dir, auth, cutoff: date, end_dt, overrides, flags, splits_found, dry_run, cut_rows=None, div_adj=None):
    path = bar_path(data_dir, code, source)
    existing = read_bars(path) if path.exists() else None
    if existing is not None and len(existing):
        last = existing.index.max().date()
        start = last - timedelta(days=OVERLAP_DAYS)
        extended = False
    else:
        existing, last, start, extended = None, None, NEW_FILE_START, True
    if last is not None and last >= cutoff:
        return {"status": "current", "last": last}
    df, sym, err = fetch(auth, code, start, end_dt, overrides, extended=extended)
    if err:
        return {"status": "failed", "reason": err}
    if sym and sym != code and code not in SYMBOL_DEFAULTS:
        overrides[code] = sym
    if df is None or df.empty:
        return {"status": "no_data", "last": last}
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df = df[(df.index.date <= cutoff)]
    df = df.dropna(subset=["open", "high", "low", "close"])
    df = df[df["close"] > 0]
    if cut_rows is not None and pd.Timestamp(cutoff) in df.index:
        r_ = df.loc[pd.Timestamp(cutoff)]
        cut_rows[code] = (float(r_["open"]), float(r_["high"]), float(r_["low"]), float(r_["close"]), float(r_["volume"]))

    readjusted = False
    if existing is not None:
        ov = df[df.index.isin(existing.index)]
        if ov.empty:
            if (df.index.date > last).any():
                flags[code] = {"reason": "no_overlap", "flagged": datetime.now(CT).isoformat(timespec="seconds"), "last_stored": str(last)}
                return {"status": "flagged", "reason": "no_overlap"}
        else:
            res = classify_overlap(existing.loc[ov.index, "close"], ov["close"])
            if not res["ok"]:
                if res["dividend_like"]:
                    # Schwab's history is back-adjusted for a special cash dividend; the stored (raw) bars stay as they are
                    # and new bars are appended on the raw basis. Recorded once per (ticker, amount).
                    if div_adj is not None and not any(x["code"] == code and abs(x["amount"] - res["dividend"]) < 0.02 for x in div_adj):
                        div_adj.append({"code": code, "amount": round(res["dividend"], 4), "detected": datetime.now(CT).isoformat(timespec="seconds"),
                                        "first_post_ex_overlap_day": str(res["ex_date"].date()) if res["ex_date"] is not None else ""})
                    flags.pop(code, None)
                    res = {"ok": True}
            if not res["ok"]:
                info = {"reason": "overlap_mismatch", "max_abs_diff_pct": round(res["worst"] * 100, 2),
                        "stored_over_schwab": round(res["ratio"], 4), "last_stored": str(last),
                        "flagged": datetime.now(CT).isoformat(timespec="seconds")}
                # auto re-adjust only for a clean split that is consistent across the overlap: a post-split day was
                # seen (ex-date known), or at least 3 overlap days all carry the split ratio (split before the window)
                if res["clean"] and res["contiguous"] and (res["ex_date"] is not None or res["n_bad"] >= 3):
                    ratio, ex = res["clean"], res["ex_date"]
                    info.update({"split_ratio": ratio, "ex_date": str(ex.date()) if ex is not None else "before_overlap_window"})
                    if dry_run:
                        flags[code] = info
                        return {"status": "flagged", "reason": "split_detected_dry_run"}
                    bdir = data_dir / "refresh" / "readjust_backups"
                    bdir.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(path, bdir / f"{code}_{datetime.now(CT):%Y%m%d_%H%M%S}.parquet")
                    existing = readjust_for_split(existing, ratio, ex)
                    write_atomic(existing[BAR_COLS], path)
                    splits_found.append({"code": code, "ex_date": str(ex.date()) if ex is not None else str(df.index.min().date()),
                                         "ratio": ratio, "detected": datetime.now(CT).isoformat(timespec="seconds")})
                    LOG.warning("%s: split %.4g detected (ex %s); history re-adjusted, backup kept", code, ratio, info["ex_date"])
                    readjusted = True
                else:
                    flags[code] = info
                    return {"status": "flagged", "reason": "overlap_mismatch", "worst": res["worst"]}
        new = df[df.index > existing.index.max()]
    else:
        new = df
    flags.pop(code, None)
    if new.empty:
        return {"status": "updated" if readjusted else "no_new", "new_bars": 0, "last": last}
    add = pd.DataFrame({
        "open": new["open"].astype(float), "high": new["high"].astype(float),
        "low": new["low"].astype(float), "close": new["close"].astype(float),
        "volume": new["volume"].astype(float), "adjusted_close": new["close"].astype(float),
    })
    add.index = pd.DatetimeIndex(add.index).astype(existing.index.dtype if existing is not None else "datetime64[us]")
    add.index.name = "Date"
    out = add if existing is None else pd.concat([existing[BAR_COLS], add])
    out = out[~out.index.duplicated(keep="first")].sort_index()
    if not dry_run:
        write_atomic(out, path)
    return {"status": "updated", "new_bars": len(add), "last": out.index.max().date(), "created": existing is None}


# --------------------------------------------------------------------------------------------- tracker export
def session_dates(data_dir: Path, universe: dict[str, str], upto: date, n: int) -> list[date]:
    spy = read_bars(bar_path(data_dir, "SPY", "etf"))
    idx = [d.date() for d in spy.index if d.date() <= upto]
    return idx[-n:]


def export_session(data_dir: Path, universe: dict[str, str], day: date, splits_found: list[dict], export_root: Path,
                   home_dir: Path | None, fresh_rows: dict | None = None) -> dict:
    """Write <export_root>/<day>/{bars.csv,splits.csv,vix.json,manifest.json} in the forward tracker's --bars-csv format.

    bars.csv: code,date,open,high,low,close,volume (raw, split-adjusted as of the day, one row per ticker with a bar on `day`).
    splits.csv: code,ratio (new shares per old share) for splits whose ex-date is `day`.
    vix.json: {"open","high","low","close"}.
    """
    rows, vix = [], None
    ts = pd.Timestamp(day)
    for code, src in universe.items():
        if fresh_rows and code in fresh_rows:   # today's Schwab bar, even when the stored file was flagged and not appended
            o, h, lo, c, v = fresh_rows[code]
            if code == VIX_CODE:
                vix = {"open": o, "high": h, "low": lo, "close": c}
            else:
                rows.append((code, day.isoformat(), o, h, lo, c, v))
            continue
        p = bar_path(data_dir, code, src)
        if not p.exists():
            continue
        try:
            f = pd.read_parquet(p, columns=None)
            if not isinstance(f.index, pd.DatetimeIndex):
                f = f.set_index("Date" if "Date" in f.columns else "date")
            f.index = pd.DatetimeIndex(f.index)
            if ts not in f.index:
                continue
            r = f.loc[ts]
            if isinstance(r, pd.DataFrame):
                r = r.iloc[-1]
        except Exception as exc:
            LOG.warning("export: could not read %s (%s)", code, type(exc).__name__)
            continue
        if code == VIX_CODE:
            vix = {k: float(r[k]) for k in ("open", "high", "low", "close")}
            continue
        rows.append((code, day.isoformat(), float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]), float(r["volume"])))
    bars = pd.DataFrame(rows, columns=["code", "date", "open", "high", "low", "close", "volume"])
    splits = pd.DataFrame([{"code": s["code"], "ratio": s["ratio"]} for s in splits_found if s["ex_date"] == day.isoformat()],
                          columns=["code", "ratio"])
    out = export_root / day.isoformat()
    out.mkdir(parents=True, exist_ok=True)
    bars.to_csv(out / "bars.csv", index=False)
    splits.to_csv(out / "splits.csv", index=False)
    (out / "vix.json").write_text(json.dumps(vix) if vix else "null", encoding="utf-8")
    sha = hashlib.sha256((out / "bars.csv").read_bytes()).hexdigest()
    manifest = {"session": day.isoformat(), "rows": len(bars), "universe": len(universe), "missing": len(universe) - len(bars) - (1 if vix else 0),
                "vix": bool(vix), "splits": len(splits), "bars_sha256": sha, "source": "schwab_pricehistory",
                "written": datetime.now(CT).isoformat(timespec="seconds")}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if home_dir is not None:
        try:
            dest = home_dir / day.isoformat()
            dest.mkdir(parents=True, exist_ok=True)
            for f in ("bars.csv", "splits.csv", "vix.json", "manifest.json"):
                shutil.copy2(out / f, dest / f)
            (home_dir / "latest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            # one file per session so a single CopyToBox moves it: <home>/<day>.zip with the same four files
            with zipfile.ZipFile(home_dir / f"{day.isoformat()}.zip", "w", zipfile.ZIP_DEFLATED) as zf:
                for f in ("bars.csv", "splits.csv", "vix.json", "manifest.json"):
                    zf.write(out / f, f"{day.isoformat()}/{f}")
            kept = sorted(p for p in home_dir.iterdir() if p.is_dir())
            for old in kept[:-EXPORT_KEEP_SESSIONS]:
                shutil.rmtree(old, ignore_errors=True)
                (home_dir / f"{old.name}.zip").unlink(missing_ok=True)
        except Exception as exc:
            LOG.warning("home export copy failed: %s", exc)
    return manifest


def _status_name(args) -> str:
    """Dry runs and ad-hoc ticker runs must not overwrite the scheduled run's status.json."""
    return "status_manual.json" if (args.dry_run or args.tickers) else "status.json"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    ap.add_argument("--tickers", nargs="*", help="restrict to these codes (testing)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-new-files", type=int, default=400, help="cap on first-time backfills per run")
    ap.add_argument("--deadline", default=DEFAULT_DEADLINE, help="HH:MM CT; stop starting calls after this (resumes next run)")
    ap.add_argument("--no-deadline", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--home-export", default=str(Path.home() / "tb_export"), help="folder reachable by CopyToBox")
    ap.add_argument("--no-home-export", action="store_true")
    args = ap.parse_args(argv)
    configure_env()

    data_dir = Path(args.data_dir)
    refresh_dir = data_dir / "refresh"
    setup_logging(refresh_dir)
    lock = refresh_dir / "refresh.lock"
    if lock.exists() and time.time() - lock.stat().st_mtime < 3 * 3600:
        LOG.error("another refresh appears to be running (lock %s); exiting", lock)
        return 3
    lock.write_text(str(os.getpid()))
    started = datetime.now(CT)
    status = {"last_run_start": started.isoformat(timespec="seconds"), "dry_run": args.dry_run}
    try:
        return _run(args, data_dir, refresh_dir, started, status)
    except Exception as exc:
        LOG.exception("refresh crashed")
        status.update({"result": "crashed", "error": f"{type(exc).__name__}: {exc}",
                       "last_run_end": datetime.now(CT).isoformat(timespec="seconds")})
        (refresh_dir / _status_name(args)).write_text(json.dumps(status, indent=2), encoding="utf-8")
        return 1
    finally:
        try:
            lock.unlink()
        except OSError:
            pass


def _run(args, data_dir, refresh_dir, started, status) -> int:
    cutoff = last_complete_session(started)
    universe = load_universe(data_dir)
    if args.tickers:
        universe = {t: universe.get(t, "tracker") for t in args.tickers}
    if args.limit:
        universe = dict(list(universe.items())[: args.limit])
    # existing files first (cheap appends), first-time backfills last so a deadline never starves the daily appends
    order = sorted(universe, key=lambda c: (0 if bar_path(data_dir, c, universe[c]).exists() else 1))
    deadline = None
    if not args.no_deadline and args.deadline:
        hh, mm = map(int, args.deadline.split(":"))
        deadline = started.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if deadline <= started:
            deadline = None   # manual daytime run past the deadline: no limit
    LOG.info("start: %d tickers (%s), cutoff session %s, data_dir=%s dry_run=%s deadline=%s", len(universe),
             {s: sum(1 for v in universe.values() if v == s) for s in sorted(set(universe.values()))}, cutoff, data_dir,
             args.dry_run, deadline.strftime("%H:%M") if deadline else None)

    from schwab_auth import DualSchwabAuth
    auth = DualSchwabAuth(skill_dir=SKILL_DIR, auto_refresh=False)
    TokenReloader(auth).reload()
    overrides = load_json(refresh_dir / "symbol_overrides.json", {})
    flags = load_json(refresh_dir / "readjust_flags.json", {})
    end_dt = datetime.now(timezone.utc) + timedelta(days=1)

    counts = {"current": 0, "no_new": 0, "updated": 0, "failed": 0, "flagged": 0, "no_data": 0}
    failures, updated, created, splits_found, new_files = [], [], [], [], 0
    cut_rows: dict = {}
    div_adj: list = []
    stale = []   # active members with no bars for >14 days although Schwab was asked (delisted/acquired?)
    new_bar_total, consecutive_fail, aborted, skipped_deadline, skipped_cap = 0, 0, None, 0, 0
    latest = None
    t0 = time.time()
    circuit_pauses = 0
    for i, code in enumerate(order, 1):
        if i % 40 == 0:
            TokenReloader(auth).reload()  # pick up the bot's refreshed access token
        src = universe[code]
        has_file = bar_path(data_dir, code, src).exists()
        if not has_file and new_files >= args.max_new_files:
            skipped_cap += 1
            continue
        if deadline and datetime.now(CT) >= deadline:
            skipped_deadline = len(order) - i + 1
            LOG.warning("deadline %s reached; %d tickers not processed (picked up next run)", deadline.strftime("%H:%M"), skipped_deadline)
            break
        try:
            r = process_ticker(code, src, data_dir, auth, cutoff, end_dt, overrides, flags, splits_found, args.dry_run, cut_rows, div_adj)
        except Exception as exc:
            r = {"status": "failed", "reason": f"{type(exc).__name__}: {exc}"}
        counts[r["status"]] += 1
        if r["status"] in ("no_data", "no_new") and r.get("last") and (cutoff - r["last"]).days > 14 and src == "sp":
            stale.append({"ticker": code, "last_bar": str(r["last"])})
        if r["status"] == "failed":
            failures.append({"ticker": code, "reason": r["reason"]})
            consecutive_fail += 1
            LOG.warning("%s failed: %s", code, r["reason"])
        else:
            consecutive_fail = 0
        if r["status"] == "updated":
            updated.append(code)
            new_bar_total += r.get("new_bars", 0)
            if r.get("created"):
                created.append(code)
                new_files += 1
        if r["status"] == "flagged":
            LOG.warning("%s flagged: %s", code, r)
        lb = r.get("last")
        if lb is not None and (latest is None or lb > latest):
            latest = lb
        if consecutive_fail >= CIRCUIT_THRESHOLD and is_transient(failures[-1]["reason"]) and consecutive_fail % CIRCUIT_THRESHOLD == 0:
            if circuit_pauses >= MAX_CIRCUIT_PAUSES:
                aborted = f"aborted after repeated transient failures (last: {failures[-1]['reason']}); scheduled task will retry"
                LOG.error(aborted)
                break
            circuit_pauses += 1
            LOG.warning("%d consecutive transient failures; pausing %ds before continuing", consecutive_fail, CIRCUIT_PAUSE_SEC)
            time.sleep(CIRCUIT_PAUSE_SEC)
            TokenReloader(auth).reload()
        if consecutive_fail >= 15:
            aborted = f"aborted after {consecutive_fail} consecutive failures (last: {failures[-1]['reason']}); likely stale Schwab access token or outage"
            LOG.error(aborted)
            break
        if i % 100 == 0:
            LOG.info("progress %d/%d %s (%.0fs)", i, len(order), counts, time.time() - t0)

    if not args.dry_run:
        (refresh_dir / "readjust_flags.json").write_text(json.dumps(flags, indent=2, sort_keys=True), encoding="utf-8")
        (refresh_dir / "symbol_overrides.json").write_text(json.dumps(overrides, indent=2, sort_keys=True), encoding="utf-8")
        if div_adj:
            dp = refresh_dir / "dividend_adjustments.csv"
            pd.DataFrame(div_adj).to_csv(dp, mode="a", header=not dp.exists(), index=False)
        if splits_found:
            sp = refresh_dir / "splits_detected.csv"
            pd.DataFrame(splits_found).to_csv(sp, mode="a", header=not sp.exists(), index=False)

    manifests = []
    if not args.dry_run and not args.no_export and not aborted:
        export_root = data_dir / "export"
        home = None if args.no_home_export else Path(args.home_export)
        sp_all = pd.read_csv(refresh_dir / "splits_detected.csv") if (refresh_dir / "splits_detected.csv").exists() else pd.DataFrame(columns=["code", "ex_date", "ratio"])
        sp_list = sp_all[["code", "ex_date", "ratio"]].astype({"ex_date": str}).to_dict("records")
        try:
            for d in session_dates(data_dir, universe, cutoff, 5):
                folder = export_root / d.isoformat()
                if d == cutoff or not (folder / "manifest.json").exists():
                    manifests.append(export_session(data_dir, universe, d, sp_list, export_root, home, cut_rows if d == cutoff else None))
        except Exception:
            LOG.exception("export failed")
    ended = datetime.now(CT)
    transient_failures = [f for f in failures if is_transient(f.get("reason"))]
    incomplete = bool(skipped_deadline or transient_failures or (failures and not (updated or counts["current"] or counts["no_new"])))
    status.update({
        "result": "aborted" if aborted else ("incomplete" if incomplete else ("ok" if not failures else "ok_with_failures")),
        "abort_reason": aborted,
        "last_run_end": ended.isoformat(timespec="seconds"),
        "runtime_minutes": round((time.time() - t0) / 60, 1),
        "cutoff_session": str(cutoff),
        "universe_size": len(universe),
        "universe_by_source": {s: sum(1 for v in universe.values() if v == s) for s in sorted(set(universe.values()))},
        "tickers_updated": len(updated),
        "new_bars_appended": new_bar_total,
        "new_files_created": len(created),
        "already_current": counts["current"] + counts["no_new"],
        "no_data": counts["no_data"],
        "skipped_deadline": skipped_deadline,
        "skipped_new_file_cap": skipped_cap,
        "failures_count": len(failures),
        "failures": failures[:100],
        "readjust_flags": sorted(flags),
        "splits_detected": splits_found,
        "special_dividend_adjustments": div_adj,
        "stale_active": stale,
        "latest_bar_date": str(latest) if latest else None,
        "export": manifests[-1] if manifests else None,
    })
    (refresh_dir / _status_name(args)).write_text(json.dumps(status, indent=2), encoding="utf-8")
    LOG.info("done: %s", {k: v for k, v in status.items() if k not in ("failures", "readjust_flags", "stale_active", "splits_detected", "special_dividend_adjustments", "export")})
    if aborted:
        return 2
    if incomplete:
        # Nonzero lets Windows Task Scheduler restart the task (currently 2 retries, 15 minutes apart).
        LOG.error("refresh incomplete (%d skipped by deadline, %d transient failures, %d failures); exit %d",
                  skipped_deadline, len(transient_failures), len(failures), INCOMPLETE_EXIT)
        return INCOMPLETE_EXIT
    return 0


if __name__ == "__main__":
    sys.exit(main())
