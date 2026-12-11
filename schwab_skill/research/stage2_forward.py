"""Forward paper tracker core (research only: no orders, no broker calls, no notifications).

A *system* (``ForwardSystem``) is a locked rule config plus a ``signal_fn``. Stage 2 v4 is the first one; a second
system plugs into the same bar store, replay engine, and ledger by registering another ``ForwardSystem``.

Data model
* ``data/etf_base`` and the us_all ``compact`` dir are immutable bases; every new session is one file
  ``data/bars/YYYY-MM-DD.parquet`` (the EODHD bulk end-of-day rows for the universe, ETFs and VIX). A row is applied only
  when its date is after the base's last bar. Splits are in ``data/splits.csv`` and rescale earlier rows.
* Each run replays the whole forward window deterministically with the clean replay engine (next-open fills, 15 bps/side,
  0.75% risk, heat cap, conviction-v2 exit), so the engine's sizing/exit/gap-stop logic is reused rather than rewritten.
* The ledger is append-only CSV. Every row has a natural key; a row whose key is already present is skipped, so running
  twice for the same day adds nothing. A key that exists with a different price is reported as a conflict, never overwritten.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import math
import pickle
import time
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, field, is_dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import pandas as pd

from research.paper_book_clean_replay import DEFAULT_SLIPPAGE_BPS, _buy, _features, run_clean_replay
from research.stage2_breakout_v2 import group_stage2_table, new_stats, stage2_flags, stage2_v2_signals
from research.stage2_v4_config import FORWARD_START, STAGE2_V4

LOG = logging.getLogger("stage2_forward")
ROOT_DEFAULT = Path("/workspace/tb_forward_paper")
US_ALL_DEFAULT = Path("/workspace/eodhd-data/us_all")
OHLCV = ["open", "high", "low", "close", "volume"]
MIN_BULK_ROWS = 20_000  # a normal US session returns ~43k rows; a holiday returns a few thousand stale rows
NYSE_HOLIDAYS = {
    date.fromisoformat(x)
    for x in (
        "2026-12-25",
        "2027-01-01",
        "2027-01-18",
        "2027-02-15",
        "2027-03-26",
        "2027-05-31",
        "2027-06-18",
        "2027-07-05",
        "2027-09-06",
        "2027-11-25",
        "2027-12-24",
    )
}


class DataNotReady(RuntimeError):
    """A weekday's bulk file is not published yet (or the day is an unlisted holiday). Nothing is recorded."""


# --------------------------------------------------------------------------------------------- systems / registry
@dataclass
class SignalResult:
    signals: dict[str, dict[date, Any]] = field(default_factory=dict)
    details: list[dict[str, Any]] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)


@dataclass
class Context:
    """Everything a signal function may read. ``frame(code)`` returns OHLCV with all bars up to ``as_of``."""

    as_of: date
    codes: list[str]
    frame: Callable[[str], pd.DataFrame | None]
    etf_frames: dict[str, pd.DataFrame]
    tailwind: Callable[[str, date], tuple[bool | None, bool | None]] | None = None
    fundamentals: Any = None
    flagged: set[str] = field(default_factory=set)
    calendar: pd.DatetimeIndex | None = None


@dataclass(frozen=True)
class ForwardSystem:
    name: str
    spec: Any
    start: date
    signal_fn: Callable[[Context, Any, tuple[date, date | None]], SignalResult]
    min_dollar_volume: float = 10_000_000.0
    description: str = ""

    def spec_dict(self) -> dict[str, Any]:
        return asdict(self.spec) if is_dataclass(self.spec) else dict(self.spec)

    def config_hash(self) -> str:
        blob = json.dumps(
            {
                "name": self.name,
                "spec": self.spec_dict(),
                "start": self.start.isoformat(),
                "min_dollar_volume": self.min_dollar_volume,
            },
            sort_keys=True,
            default=str,
        )
        return hashlib.sha256(blob.encode()).hexdigest()[:16]


def stage2_signal_fn(ctx: Context, spec: Any, window: tuple[date, date | None]) -> SignalResult:
    res = SignalResult(stats=new_stats())
    allow = lambda *_: True  # noqa: E731  universe gate is the signal-day liquidity rule inside the signal code
    start = pd.Timestamp(window[0])
    for code in ctx.codes:
        if code in ctx.flagged:
            continue
        f = ctx.frame(code)
        if f is None or f.empty or f.index.max() < start:
            continue
        feat = _features(f)
        if feat is None:
            continue
        out = stage2_v2_signals(
            feat,
            spec,
            symbol=code,
            fundamentals=ctx.fundamentals,
            allows=allow,
            window=window,
            stats=res.stats,
            tailwind=ctx.tailwind,
            details=res.details,
        )
        if out:
            res.signals[code] = out
    return res


REGISTRY: dict[str, ForwardSystem] = {}


def register_system(system: ForwardSystem) -> ForwardSystem:
    if system.name in REGISTRY and REGISTRY[system.name].config_hash() != system.config_hash():
        raise ValueError(f"system {system.name} already registered with a different config")
    REGISTRY[system.name] = system
    return system


register_system(
    ForwardSystem(
        name="stage2_v4",
        spec=STAGE2_V4,
        start=FORWARD_START,
        signal_fn=stage2_signal_fn,
        description="Stage 2 v3 minus the 12% clean-base rule. Forward paper only, never scored on history.",
    )
)
# A second system ("buy strength after news") plugs in the same way:
#   register_system(ForwardSystem(name="news_strength_v1", spec=<its locked spec dataclass>, start=<date>,
#                                 signal_fn=<fn(ctx, spec, window) -> SignalResult>))
# It shares the bar store, replay engine and ledger (every ledger row carries the system name).


# ---------------------------------------------------------------------------------------------------- EODHD fetcher
class EodhdFetcher:
    """Three tiny calls per session: bulk bars, bulk splits, VIX. The token is read from a file and never logged."""

    BASE = "https://eodhd.com/api"

    def __init__(self, call_log: Path, token_file: Path = Path("/home/box/secrets/eodhd/api_token.txt")) -> None:
        self.token_file, self.call_log = token_file, call_log

    def _get(self, path: str, params: dict[str, Any]) -> Any:
        import requests

        p = dict(params)
        p["api_token"] = self.token_file.read_text().strip()
        last = "no response"
        for i in range(4):
            try:
                r = requests.get(self.BASE + path, params=p, timeout=180)
            except Exception as exc:  # message may embed the URL (and token): keep only the type
                last = type(exc).__name__
                time.sleep(2**i)
                continue
            self.call_log.parent.mkdir(parents=True, exist_ok=True)
            with open(self.call_log, "a") as fh:
                fh.write(f"{datetime.now().isoformat(timespec='seconds')},{r.status_code},{path}\n")
            if r.status_code == 200:
                return r.json()
            last = f"HTTP {r.status_code}"
            if r.status_code in (401, 403, 404):
                break
            time.sleep(2**i)
        raise RuntimeError(f"EODHD {path} failed: {last}")

    def bulk(self, day: date) -> list[dict[str, Any]]:
        return self._get("/eod-bulk-last-day/US", {"fmt": "json", "date": day.isoformat()})

    def splits(self, day: date) -> list[dict[str, Any]]:
        return self._get("/eod-bulk-last-day/US", {"fmt": "json", "date": day.isoformat(), "type": "splits"})

    def vix(self, day: date) -> list[dict[str, Any]]:
        return self._get("/eod/VIX.INDX", {"fmt": "json", "from": day.isoformat(), "to": day.isoformat()})


class Fetcher(Protocol):
    def bulk(self, day: date) -> list[dict[str, Any]]: ...
    def splits(self, day: date) -> list[dict[str, Any]]: ...
    def vix(self, day: date) -> list[dict[str, Any]]: ...


# -------------------------------------------------------------------------------------------------------- bar store
def _norm_frame(f: pd.DataFrame) -> pd.DataFrame:
    f = f.loc[:, OHLCV].dropna(subset=["close"])
    f.index = pd.DatetimeIndex(f.index).tz_localize(None).normalize()
    return f[~f.index.duplicated(keep="last")].sort_index()


def parse_split(text: str) -> float:
    a, b = str(text).split("/")
    return float(a) / float(b)


class BarStore:
    def __init__(
        self, root: Path, codes: set[str], etfs: list[str], base_dir: Path, *, etf_base: Path | None = None
    ) -> None:
        self.root, self.codes, self.etfs = Path(root), set(codes), list(etfs)
        self.base_dir = Path(base_dir)
        self.etf_base = Path(etf_base) if etf_base else self.root / "data" / "etf_base"
        self.bars_dir = self.root / "data" / "bars"
        self.splits_path = self.root / "data" / "splits.csv"
        self.sessions_path = self.root / "data" / "sessions.csv"
        self.bars_dir.mkdir(parents=True, exist_ok=True)
        self.min_rows = MIN_BULK_ROWS
        self._ov: dict[str, pd.DataFrame] | None = None
        self._splits: dict[str, list[tuple[date, float]]] | None = None
        self._base_last: dict[str, pd.Timestamp] = {}

    # ---- sessions
    def sessions(self) -> dict[date, str]:
        if not self.sessions_path.exists():
            return {}
        df = pd.read_csv(self.sessions_path)
        return {date.fromisoformat(d): s for d, s in zip(df["date"], df["status"])}

    def _mark(self, day: date, status: str, rows: int) -> None:
        new = not self.sessions_path.exists()
        with open(self.sessions_path, "a", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(["date", "status", "rows", "recorded_on"])
            w.writerow([day.isoformat(), status, rows, datetime.now().isoformat(timespec="seconds")])
        self._ov = self._splits = None

    def etf_base_last(self) -> date:
        ends = [
            pd.read_parquet(self.etf_base / f"{s}.parquet").index.max()
            for s in self.etfs
            if (self.etf_base / f"{s}.parquet").exists()
        ]
        return min(ends).date()

    def missing_sessions(self, as_of: date) -> list[date]:
        have = self.sessions()
        d, out = self.etf_base_last() + timedelta(days=1), []
        while d <= as_of:
            if d.weekday() < 5 and d not in have:
                out.append(d)
            d += timedelta(days=1)
        return out

    def fetch_day(self, day: date, fetcher: Fetcher, *, force_closed: bool = False) -> str:
        """Idempotent: a day already recorded is not fetched again. Returns 'open', 'closed', or 'cached'."""
        if day in self.sessions():
            return "cached"
        if day in NYSE_HOLIDAYS or force_closed:
            self._mark(day, "closed", 0)
            return "closed"
        rows = fetcher.bulk(day)
        df = pd.DataFrame(rows)
        n = len(df)
        spy_ok = (
            n > 0 and "code" in df and bool(((df["code"] == "SPY") & (df["date"].astype(str) == day.isoformat())).any())
        )
        if n < self.min_rows or not spy_ok:
            raise DataNotReady(
                f"{day}: bulk file has {n} rows, SPY present={spy_ok}; not recorded. If {day} is a market "
                f"holiday run again with --closed {day}"
            )
        vix = fetcher.vix(day)
        vrow = [r for r in vix if str(r.get("date"))[:10] == day.isoformat()]
        spl = [s for s in fetcher.splits(day)]
        self.write_day(
            day, df, vrow[0] if vrow else None, [(x["code"], parse_split(x["split"]), x["split"]) for x in spl]
        )
        return "open"

    def write_day(
        self, day: date, df: pd.DataFrame, vix: Mapping[str, Any] | None, splits: list[tuple[str, float, str]]
    ) -> None:
        """Record one session from rows with columns code,date,open,high,low,close,volume (EODHD, or the --bars-csv fallback)."""
        want = self.codes | set(self.etfs)
        keep = df[df["code"].isin(want) & (df["date"].astype(str).str[:10] == day.isoformat())]
        keep = keep[["code", "date", "open", "high", "low", "close", "volume"]].copy()
        keep = keep[keep["code"] != "VIX"]
        if vix:
            keep = pd.concat(
                [
                    keep,
                    pd.DataFrame(
                        [
                            {
                                "code": "VIX",
                                "date": day.isoformat(),
                                "open": vix["open"],
                                "high": vix["high"],
                                "low": vix["low"],
                                "close": vix["close"],
                                "volume": 0.0,
                            }
                        ]
                    ),
                ],
                ignore_index=True,
            )
        else:
            LOG.warning("no VIX row for %s", day)
        keep.to_parquet(self.bars_dir / f"{day.isoformat()}.parquet", index=False)
        spl = [x for x in splits if x[0] in want]
        if spl:
            new = not self.splits_path.exists()
            with open(self.splits_path, "a", newline="") as fh:
                w = csv.writer(fh)
                if new:
                    w.writerow(["code", "date", "ratio", "raw"])
                for code, ratio, raw in spl:
                    w.writerow([code, day.isoformat(), ratio, raw])
        self._mark(day, "open", len(keep))

    # ---- frames
    def _load_overlay(self, as_of: date) -> None:
        parts = []
        for d, st in sorted(self.sessions().items()):
            if st == "open" and d <= as_of and (self.bars_dir / f"{d.isoformat()}.parquet").exists():
                parts.append(pd.read_parquet(self.bars_dir / f"{d.isoformat()}.parquet"))
        self._ov = {}
        if parts:
            allb = pd.concat(parts, ignore_index=True)
            allb["Date"] = pd.to_datetime(allb["date"])
            for code, g in allb.groupby("code"):
                self._ov[str(code)] = g.set_index("Date")[OHLCV].astype(float).sort_index()
        self._splits = {}
        if self.splits_path.exists():
            for r in pd.read_csv(self.splits_path).itertuples():
                self._splits.setdefault(str(r.code), []).append((date.fromisoformat(str(r.date)), float(r.ratio)))
        self._ov_as_of = as_of

    def frame(self, code: str, as_of: date) -> pd.DataFrame | None:
        if self._ov is None or getattr(self, "_ov_as_of", None) != as_of:
            self._load_overlay(as_of)
        base_path = (
            self.etf_base if code in self.etfs or code in ("SPY", "QQQ", "VIX") else self.base_dir
        ) / f"{code}.parquet"
        parts = []
        if base_path.exists():
            b = _norm_frame(pd.read_parquet(base_path))
            b = b[b.index <= pd.Timestamp(as_of)]
            parts.append(b)
            last = b.index.max() if len(b) else pd.Timestamp("1900-01-01")
        else:
            last = pd.Timestamp("1900-01-01")
        ov = self._ov.get(code)
        if ov is not None:
            ov = ov[ov.index > last]
            if len(ov):
                parts.append(ov)
        if not parts:
            return None
        f = pd.concat(parts).sort_index()
        f = f[~f.index.duplicated(keep="last")]
        for d, ratio in self._splits.get(code, []):
            if pd.Timestamp(d) > last and ratio > 0:  # splits on or before the base's last bar are already in the base
                m = f.index < pd.Timestamp(d)
                f.loc[m, ["open", "high", "low", "close"]] = f.loc[m, ["open", "high", "low", "close"]] / ratio
                f.loc[m, "volume"] = f.loc[m, "volume"] * ratio
        return f

    def etf_frames(self, as_of: date, symbols: list[str]) -> dict[str, pd.DataFrame]:
        out = {}
        for s in symbols:
            f = self.frame(s, as_of)
            if f is not None:
                out[s] = f
        return out


# ------------------------------------------------------------------------------------------------ static / context
def build_static(
    root: Path, us_all: Path, facts: Path, companies: Path, gics: Path, etf_cache: Path, etfs: list[str]
) -> None:
    """One-time snapshot of everything the tracker needs besides bars, so a cleared /tmp or a canceled EODHD plan does
    not break it: universe codes, SIC, sector-ETF map, distribution events, fundamentals, and the ETF/benchmark base."""
    from scripts.run_conviction_v3_pit_universe import load_fundamentals
    from scripts.run_stage2_breakout_v2_us_all import GICS_TO_ETF, sic_etf

    d = us_all
    cmap = pd.read_csv(d / "cik_map.csv", dtype={"cik": str})
    per = json.loads((d / "build_summary.json").read_text())["per_code"]
    span = {c: (pd.Timestamp(per[c]["first"]), pd.Timestamp(per[c]["last"])) for c in cmap.code if per.get(c)}
    dupes: list[list[str]] = []
    for _cik, grp in cmap.dropna(subset=["cik"]).groupby("cik"):
        cs = sorted((c for c in grp.code if c in span), key=lambda c: span[c][1], reverse=True)
        kept: list[str] = []
        for c in cs:
            hit = next((k for k in kept if (min(span[k][1], span[c][1]) - max(span[k][0], span[c][0])).days > 60), None)
            if hit:
                dupes.append([c, hit])
            else:
                kept.append(c)
    drop = {a for a, _ in dupes}
    cmap = cmap[~cmap.code.isin(drop) & cmap.code.isin(span)]
    codes = sorted(cmap.code)
    listing = dict(zip(cmap.code, cmap.listing))
    sic_by_cik: dict[str, str] = {}
    for line in open(d / "sec" / "sic.jsonl"):
        r = json.loads(line)
        if r.get("status") == 200 and r.get("sic") and str(r.get("sic")) not in ("", "0000", "None"):
            sic_by_cik[str(r["cik"]).zfill(10)] = str(r["sic"])
    sic = {
        c: sic_by_cik[k.zfill(10)]
        for c, k in zip(cmap.code, cmap.cik)
        if isinstance(k, str) and k.zfill(10) in sic_by_cik
    }
    g = pd.read_csv(gics)
    gmap = {
        str(t).upper().replace(".", "-"): GICS_TO_ETF.get(str(s).strip().lower()) for t, s in zip(g.ticker, g.sector)
    }
    etf_of = {}
    for c in codes:
        e = gmap.get(c) if listing.get(c) == "active" and "_" not in c else None
        e = e or sic_etf(sic.get(c))
        if e:
            etf_of[c] = e
    events = (
        json.loads((d / "distribution_events.json").read_text()) if (d / "distribution_events.json").exists() else []
    )
    sd = root / "data" / "static"
    sd.mkdir(parents=True, exist_ok=True)
    (sd / "universe.json").write_text(
        json.dumps(
            {
                "codes": codes,
                "listing": listing,
                "sic": sic,
                "etf_of": etf_of,
                "distribution_events": events,
                "same_cik_dupes": dupes,
                "built": datetime.now().isoformat(timespec="seconds"),
                "us_all_dir": str(us_all),
            }
        )
    )
    book, cov = load_fundamentals(cmap, codes, facts, companies)
    with open(sd / "fundamentals.pkl", "wb") as fh:
        pickle.dump(book, fh)
    (sd / "fundamentals_coverage.json").write_text(json.dumps(cov))
    eb = root / "data" / "etf_base"
    eb.mkdir(parents=True, exist_ok=True)
    for s in etfs:
        p = etf_cache / f"{s}.parquet"
        if p.exists():
            f = _norm_frame(pd.read_parquet(p))
            f = f[
                f.index <= pd.Timestamp("2026-12-09")
            ]  # the cache's 12-10 bar was taken intraday; re-pulled as a final bar
            f.to_parquet(eb / f"{s}.parquet")
    LOG.info("static built: %s codes, fundamentals %s", len(codes), cov)


def load_static(root: Path) -> dict[str, Any]:
    sd = Path(root) / "data" / "static"
    u = json.loads((sd / "universe.json").read_text())
    with open(sd / "fundamentals.pkl", "rb") as fh:
        u["fundamentals"] = pickle.load(fh)  # noqa: S301  our own snapshot
    return u


def build_context(
    store: BarStore, static: dict[str, Any], as_of: date, etf_syms: list[str], sector_etfs: list[str]
) -> Context:
    """Same construction as run_stage2_breakout_v2_us_all.py: point-in-time group Stage 2 index + sector ETF flags."""
    codes, sic, etf_of = static["codes"], static["sic"], static["etf_of"]
    etfs = store.etf_frames(as_of, etf_syms)
    spy = etfs["SPY"]
    cal = spy.index[spy.index <= pd.Timestamp(as_of)]
    closes: dict[str, np.ndarray] = {}
    members: dict[str, np.ndarray] = {}
    for code in codes:
        if code not in sic:
            continue
        f = store.frame(code, as_of)
        if f is None or f.empty:
            continue
        dv = (f["close"] * f["volume"]).rolling(50, min_periods=50).mean().shift(1)
        liq = (dv >= 10_000_000.0) & (f["close"] >= 3.0)
        if not bool(liq.any()):
            continue
        closes[code] = f["close"].reindex(cal).to_numpy(dtype="float32")
        members[code] = liq.reindex(cal).fillna(False).to_numpy(dtype=bool)
    bad: dict[str, list[pd.Timestamp]] = {}
    for e in static.get("distribution_events", []):
        bad.setdefault(e["code"], []).append(pd.Timestamp(e["date"]))
    f3, n3, f2, n2 = group_stage2_table(
        pd.DataFrame(closes, index=cal), pd.DataFrame(members, index=cal), sic, bad_returns=bad
    )
    del closes, members
    to_d = lambda s: {pd.Timestamp(k).date(): v for k, v in s.items()}  # noqa: E731
    f3d, n3d, f2d, n2d = ({k: to_d(v) for k, v in x.items()} for x in (f3, n3, f2, n2))
    etf_flags: dict[str, dict[date, bool]] = {}
    for e in sector_etfs:
        if e in etfs:
            c = etfs[e]["close"].astype(float)
            ok = c.rolling(150, min_periods=150).mean().shift(20).notna()
            etf_flags[e] = {pd.Timestamp(k).date(): bool(v) for k, v in stage2_flags(c)[ok].items()}

    def tailwind(symbol: str, day: date) -> tuple[bool | None, bool | None]:
        etf = etf_of.get(symbol)
        sector_ok = etf_flags.get(etf, {}).get(day) if etf else None
        code = sic.get(symbol)
        group_ok = None
        if code:
            if n3d.get(code[:3], {}).get(day, 0) >= 5:
                group_ok = bool(f3d[code[:3]].get(day, False))
            elif n2d.get(code[:2], {}).get(day, 0) >= 5:
                group_ok = bool(f2d[code[:2]].get(day, False))
        return sector_ok, group_ok

    return Context(
        as_of=as_of,
        codes=codes,
        frame=lambda c: store.frame(c, as_of),
        etf_frames=etfs,
        tailwind=tailwind,
        fundamentals=static["fundamentals"],
        flagged=set(),
        calendar=cal,
    )


SPLIT_LIKE = (2, 3, 4, 5, 6, 8, 10, 15, 20, 25, 30, 40, 50, 100)


def unexplained_split_flags(ctx: Context, store_splits: Mapping[str, Any] | None = None) -> dict[str, str]:
    """Names whose last bar moved by a split-like ratio (x2, /2, /20 ...) with no recorded split: likely a data error."""
    out: dict[str, str] = {}
    for code in ctx.codes:
        f = ctx.frame(code)
        if f is None or len(f) < 2 or f.index[-1].date() != ctx.as_of:
            continue
        a, b = float(f["close"].iloc[-1]), float(f["close"].iloc[-2])
        if not (a > 0 and b > 0):
            continue
        ratio = a / b
        if 0.55 < ratio < 1.8:
            continue
        for k in SPLIT_LIKE:
            if abs(ratio * k - 1) < 0.03 or abs(ratio / k - 1) < 0.03:
                out[code] = f"close {b:.4f} -> {a:.4f} (x{ratio:.4f}) looks like an unrecorded split"
                break
    return out


# ------------------------------------------------------------------------------------------------------ ledger
LEDGER_FILES: dict[str, tuple[list[str], list[str], str | None]] = {
    # name: (columns, key columns, price column checked for conflicts)
    "signals": (
        [
            "system",
            "mode",
            "symbol",
            "signal_date",
            "signal_close",
            "stop",
            "base_high",
            "base_low",
            "hvn_support",
            "next_hvn",
            "tailwind_path",
            "recorded_on",
        ],
        ["system", "symbol", "signal_date"],
        "stop",
    ),
    "events": (
        [
            "system",
            "mode",
            "symbol",
            "signal_date",
            "event",
            "event_date",
            "price",
            "shares",
            "pnl",
            "r",
            "kind",
            "had_partial",
            "hold_days",
            "detail",
            "recorded_on",
        ],
        ["system", "symbol", "signal_date", "event"],
        "price",
    ),
    "positions": (
        [
            "system",
            "mode",
            "as_of",
            "symbol",
            "signal_date",
            "status",
            "entry_date",
            "entry_fill",
            "shares",
            "last_close",
            "mark_r",
            "pnl",
            "had_partial",
            "addon_filled",
            "stop",
            "recorded_on",
        ],
        ["system", "as_of", "symbol", "signal_date"],
        None,
    ),
    "runs": (
        [
            "system",
            "mode",
            "as_of",
            "config_hash",
            "git_commit",
            "sessions_fetched",
            "signals_total",
            "new_signals",
            "new_events",
            "open_positions",
            "conflicts",
            "recorded_on",
        ],
        ["system", "as_of"],
        None,
    ),
    "warnings": (["system", "mode", "as_of", "level", "message", "recorded_on"], ["system", "as_of", "message"], None),
}


class Ledger:
    def __init__(self, directory: Path) -> None:
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)

    def path(self, name: str) -> Path:
        return self.dir / f"{name}.csv"

    def read(self, name: str) -> pd.DataFrame:
        p = self.path(name)
        cols = LEDGER_FILES[name][0]
        return pd.read_csv(p, dtype=str, keep_default_na=False) if p.exists() else pd.DataFrame(columns=cols)

    def append_new(self, name: str, rows: list[dict[str, Any]]) -> tuple[int, list[str]]:
        cols, keys, price_col = LEDGER_FILES[name]
        existing = self.read(name)
        seen = (
            {tuple(str(v) for v in r) for r in existing[keys].itertuples(index=False, name=None)}
            if len(existing)
            else set()
        )
        price = (
            dict(
                zip(
                    (tuple(str(v) for v in r) for r in existing[keys].itertuples(index=False, name=None)),
                    existing[price_col],
                )
            )
            if price_col and len(existing)
            else {}
        )
        stamp = datetime.now().isoformat(timespec="seconds")
        fresh, conflicts = [], []
        for r in rows:
            k = tuple(str(r.get(c, "")) for c in keys)
            if k in seen:
                old, new = price.get(k), r.get(price_col) if price_col else None
                if price_col and old not in (None, "") and new not in (None, ""):
                    try:
                        if not math.isclose(float(old), float(new), rel_tol=1e-6, abs_tol=1e-9):
                            conflicts.append(f"{name} {k}: recorded {old}, now {new}")
                    except ValueError:
                        pass
                continue
            seen.add(k)
            fresh.append({c: r.get(c, "") for c in cols} | {"recorded_on": stamp})
        if fresh:
            new_file = not self.path(name).exists() or self.path(name).stat().st_size == 0
            with open(self.path(name), "a", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=cols)
                if new_file:
                    w.writeheader()
                w.writerows(fresh)
        return len(fresh), conflicts


# -------------------------------------------------------------------------------------------------- tracker run
def _git_commit() -> str:
    import subprocess

    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent,
            timeout=10,
        ).stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def _check_lock(ledger_dir: Path, system: ForwardSystem, commit: str) -> None:
    p = Path(ledger_dir) / "config_lock.json"
    lock = json.loads(p.read_text()) if p.exists() else {}
    cur = lock.get(system.name)
    if cur is None:
        lock[system.name] = {
            "hash": system.config_hash(),
            "spec": system.spec_dict(),
            "start": system.start.isoformat(),
            "locked_at": datetime.now().isoformat(timespec="seconds"),
            "git_commit": commit,
        }
        p.write_text(json.dumps(lock, indent=1, default=str))
    elif cur["hash"] != system.config_hash():
        raise RuntimeError(
            f"{system.name}: rule config changed since the forward record started "
            f"(locked {cur['hash']}, now {system.config_hash()}); refusing to write to the ledger"
        )


def _fnum(x: Any) -> Any:
    return "" if x is None or (isinstance(x, float) and not math.isfinite(x)) else x


def run_system(
    system: ForwardSystem,
    ctx: Context,
    ledger: Ledger,
    *,
    mode: str,
    window: tuple[date, date | None],
    sessions_fetched: int = 0,
    replay_end: date | None = None,
    sector_etfs: list[str] | None = None,
    bench: list[str] | None = None,
) -> dict[str, Any]:
    """Signals -> engine replay -> append-only ledger rows. Pure function of (ctx, system, window)."""
    as_of = ctx.as_of
    warn: list[dict[str, Any]] = []
    flags = unexplained_split_flags(ctx)
    ctx.flagged |= set(flags)
    for code, msg in flags.items():
        warn.append(
            {
                "system": system.name,
                "mode": mode,
                "as_of": as_of.isoformat(),
                "level": "data",
                "message": f"{code}: {msg}; excluded from today's signals",
            }
        )
    res = system.signal_fn(ctx, system.spec, window)
    cal = ctx.calendar if ctx.calendar is not None else ctx.etf_frames["SPY"].index

    def next_session(d: date) -> date | None:
        i = cal.searchsorted(pd.Timestamp(d), side="right")
        return cal[i].date() if i < len(cal) else None

    rows_sig, rows_ev = [], []
    for x in res.details:
        rows_sig.append(
            {
                "system": system.name,
                "mode": mode,
                "symbol": x["symbol"],
                "signal_date": x["signal_date"],
                "signal_close": x["close"],
                "stop": x["stop"],
                "base_high": x["base_high"],
                "base_low": x["base_low"],
                "hvn_support": _fnum(x.get("hvn_support")),
                "next_hvn": _fnum(x.get("next_hvn")),
                "tailwind_path": x.get("tailwind_path", ""),
            }
        )
        if x.get("b_signal_date") and date.fromisoformat(x["b_signal_date"]) <= as_of:
            rows_ev.append(
                {
                    "system": system.name,
                    "mode": mode,
                    "symbol": x["symbol"],
                    "signal_date": x["signal_date"],
                    "event": "retest_signal",
                    "event_date": x["b_signal_date"],
                    "price": "",
                    "detail": f"level={x.get('retest_level')}",
                }
            )
        elif x.get("retest") == "cancelled":
            rows_ev.append(
                {
                    "system": system.name,
                    "mode": mode,
                    "symbol": x["symbol"],
                    "signal_date": x["signal_date"],
                    "event": "retest_cancelled",
                    "event_date": "",
                    "price": "",
                    "detail": "close back under base high",
                }
            )

    trades: list[dict[str, Any]] = []
    if res.signals:
        frames = {c: ctx.frame(c) for c in res.signals}
        frames.update(ctx.etf_frames)
        out = run_clean_replay(
            frames,
            slippage_bps=DEFAULT_SLIPPAGE_BPS,
            membership=_AllowAll(),
            price_basis="split_only",
            min_dollar_volume=system.min_dollar_volume,
            etfs=sector_etfs or [],
            universe_scope="us_all_with_delisted_prices",
            conviction_exit=_v2_exit(),
            entry_signals=res.signals,
            simulate_end=None,
            entry_start=window[0],
            run_books=("conviction",),
            close_on_last_bar=True,
        )
        trades = out["conviction"]["trades"]
    by_trade = {(t["symbol"], t["signal_date"]): t for t in trades}
    pos_rows = []
    for x in res.details:
        sym, sd = x["symbol"], x["signal_date"]
        t = by_trade.get((sym, sd))
        a_day = next_session(date.fromisoformat(sd))
        if t is None:
            if a_day is not None and a_day <= as_of:
                rows_ev.append(
                    {
                        "system": system.name,
                        "mode": mode,
                        "symbol": sym,
                        "signal_date": sd,
                        "event": "no_entry",
                        "event_date": a_day.isoformat(),
                        "price": "",
                        "detail": "engine skipped it: name cap (5/day by dollar volume), heat cap, sizing, cooldown, or gap through the stop",
                    }
                )
            else:
                pos_rows.append(
                    {
                        "system": system.name,
                        "mode": mode,
                        "as_of": as_of.isoformat(),
                        "symbol": sym,
                        "signal_date": sd,
                        "status": "pending_entry",
                        "stop": x["stop"],
                    }
                )
            continue
        f = ctx.frame(sym)
        o = float(f.loc[pd.Timestamp(t["entry_date"]), "open"])
        rows_ev.append(
            {
                "system": system.name,
                "mode": mode,
                "symbol": sym,
                "signal_date": sd,
                "event": "fill_a",
                "event_date": t["entry_date"],
                "price": _buy(o, DEFAULT_SLIPPAGE_BPS),
                "detail": f"next open after signal day; signal-day close {x['close']:.4f} for reference",
            }
        )
        if t.get("addon_filled") and x.get("b_signal_date"):
            b_day = next_session(date.fromisoformat(x["b_signal_date"]))
            if b_day is not None and b_day <= as_of:
                ob = float(f.loc[pd.Timestamp(b_day), "open"])
                rows_ev.append(
                    {
                        "system": system.name,
                        "mode": mode,
                        "symbol": sym,
                        "signal_date": sd,
                        "event": "fill_b",
                        "event_date": b_day.isoformat(),
                        "price": _buy(ob, DEFAULT_SLIPPAGE_BPS),
                        "detail": "tranche B at the open after the retest signal",
                    }
                )
        gap = t["kind"] == "delisted_last_close" and (as_of - date.fromisoformat(t["exit_date"])).days <= 7
        if t["kind"] == "liquidate_at_end" or gap:
            if gap:
                warn.append(
                    {
                        "system": system.name,
                        "mode": mode,
                        "as_of": as_of.isoformat(),
                        "level": "data",
                        "message": f"{sym}: bars stop {t['exit_date']}; held as data_gap, not recorded as an exit",
                    }
                )
            pos_rows.append(
                {
                    "system": system.name,
                    "mode": mode,
                    "as_of": as_of.isoformat(),
                    "symbol": sym,
                    "signal_date": sd,
                    "status": "data_gap" if gap else "open",
                    "entry_date": t["entry_date"],
                    "entry_fill": t["entry_fill"],
                    "shares": t["shares"],
                    "last_close": float(f["close"].iloc[-1]),
                    "mark_r": t["r"],
                    "pnl": t["pnl"],
                    "had_partial": t["had_partial"],
                    "addon_filled": t["addon_filled"],
                    "stop": x["stop"],
                }
            )
        else:
            rows_ev.append(
                {
                    "system": system.name,
                    "mode": mode,
                    "symbol": sym,
                    "signal_date": sd,
                    "event": "exit",
                    "event_date": t["exit_date"],
                    "price": t["exit_fill"],
                    "shares": t["shares"],
                    "pnl": t["pnl"],
                    "r": t["r"],
                    "kind": t["kind"],
                    "had_partial": t["had_partial"],
                    "hold_days": t["hold_days"],
                    "detail": "r is on the combined position, net of 15 bps/side",
                }
            )
    commit = _git_commit()
    n_sig, c1 = ledger.append_new("signals", rows_sig)
    n_ev, c2 = ledger.append_new("events", rows_ev)
    ledger.append_new("positions", pos_rows)
    ledger.append_new("warnings", warn)
    conflicts = c1 + c2
    for c in conflicts:
        ledger.append_new(
            "warnings",
            [{"system": system.name, "mode": mode, "as_of": as_of.isoformat(), "level": "conflict", "message": c}],
        )
    ledger.append_new(
        "runs",
        [
            {
                "system": system.name,
                "mode": mode,
                "as_of": as_of.isoformat(),
                "config_hash": system.config_hash(),
                "git_commit": commit,
                "sessions_fetched": sessions_fetched,
                "signals_total": len(res.details),
                "new_signals": n_sig,
                "new_events": n_ev,
                "open_positions": sum(1 for p in pos_rows if p["status"] == "open"),
                "conflicts": len(conflicts),
            }
        ],
    )
    return {
        "signals": len(res.details),
        "new_signals": n_sig,
        "new_events": n_ev,
        "conflicts": conflicts,
        "stats": res.stats,
        "positions": pos_rows,
        "trades": trades,
        "warnings": warn,
        "details": res.details,
    }


class _AllowAll:
    closed_symbols: frozenset[str] = frozenset()
    intervals: dict[str, list[tuple[date, date]]] = {}

    def allows(self, symbol: str, when: date) -> bool:  # noqa: ARG002
        return True


def _v2_exit():
    from scripts.run_conviction_entry_search import V2_EXIT

    return V2_EXIT


def plain_context(
    store: BarStore, codes: list[str], as_of: date, etf_syms: list[str], *, fundamentals: Any = None
) -> Context:
    """Context without group/sector tailwind or fundamentals (tests and systems that do not use them)."""
    etfs = store.etf_frames(as_of, etf_syms)
    cal = etfs["SPY"].index[etfs["SPY"].index <= pd.Timestamp(as_of)]
    return Context(
        as_of=as_of,
        codes=codes,
        frame=lambda c: store.frame(c, as_of),
        etf_frames=etfs,
        fundamentals=fundamentals,
        calendar=cal,
    )


def run_day(
    system: ForwardSystem,
    store: BarStore,
    fetcher: Fetcher | None,
    ledger: Ledger,
    as_of: date,
    *,
    mode: str,
    context_factory: Callable[[date], Context],
    sector_etfs: list[str],
    dry_run: bool = False,
) -> dict[str, Any]:
    """Fetch any missing sessions up to ``as_of`` (idempotent), then signals, replay and ledger rows."""
    fetched = 0
    if fetcher is not None:
        for d in store.missing_sessions(as_of):
            if store.fetch_day(d, fetcher) == "open":
                fetched += 1
    if not dry_run:
        _check_lock(ledger.dir, system, _git_commit())
    window = (as_of, as_of) if dry_run else (system.start, as_of)
    ctx = context_factory(as_of)
    if ctx.calendar is None or len(ctx.calendar) == 0 or ctx.calendar[-1].date() != as_of:
        raise DataNotReady(f"SPY has no bar for {as_of}; session not recorded (holiday? use --closed)")
    return run_system(system, ctx, ledger, mode=mode, window=window, sessions_fetched=fetched, sector_etfs=sector_etfs)
