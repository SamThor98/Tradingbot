"""Resolve matured forward-ledger outcomes as new rows. Never edits signal rows."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from calendar_nyse import ET, horizon_exit_session, is_session, session_open_utc, parse_utc
from ledger import Ledger, utc_now_iso

DATA_DIR = Path(r"C:\TB_data\forward_ledger")
LEDGER_PATH = DATA_DIR / "ledger.jsonl"
PRICE_DIRS = [
    Path(r"D:\TradingBot\data\eodhd\compact\eod_extra"),
    Path(r"D:\TradingBot\data\eodhd\compact\eod"),
]
HORIZONS = (5, 20, 60)
MIN_DOLLAR_VOL = 1_000_000.0
MIN_PEERS = 20


def price_path(ticker: str) -> Path | None:
    if not ticker:
        return None
    for folder in PRICE_DIRS:
        path = folder / f"{ticker}.parquet"
        if path.exists():
            return path
    return None


def load_bars(ticker: str) -> pd.DataFrame | None:
    path = price_path(ticker)
    if path is None:
        return None
    df = pd.read_parquet(path)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
        df = df.set_index("date")
    elif not isinstance(df.index, pd.DatetimeIndex):
        return None
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df.index = pd.to_datetime(df.index).normalize()
    close = df["close"].astype(float)
    open_ = df["open"].astype(float)
    if "adjusted_close" in df.columns:
        adj = df["adjusted_close"].astype(float)
        factor = (adj / close).replace([np.inf, -np.inf], np.nan)
    else:
        adj = close
        factor = pd.Series(1.0, index=df.index)
    out = pd.DataFrame(
        {
            "adj_open": open_ * factor,
            "adj_close": adj,
            "dollar_vol": close * df["volume"].astype(float),
        },
        index=df.index,
    )
    return out


_BAR_CACHE: dict[str, pd.DataFrame | None] = {}


def bars(ticker: str) -> pd.DataFrame | None:
    if ticker not in _BAR_CACHE:
        _BAR_CACHE[ticker] = load_bars(ticker)
    return _BAR_CACHE[ticker]


def session_complete(session: date, now: datetime) -> bool:
    """A session close is usable only at or after 16:00 America/New_York."""
    close_et = datetime(session.year, session.month, session.day, 16, 0, tzinfo=ET)
    return now.astimezone(timezone.utc) >= close_et.astimezone(timezone.utc)


def open_has_occurred(session: date, now: datetime) -> bool:
    return now.astimezone(timezone.utc) >= session_open_utc(session)


def px_on(df: pd.DataFrame, session: date, col: str) -> float | None:
    ts = pd.Timestamp(session)
    if ts not in df.index:
        return None
    val = df.at[ts, col]
    if val is None or not np.isfinite(val) or float(val) <= 0:
        return None
    return float(val)


def horizon_return(df: pd.DataFrame, decision: date, horizon: int) -> float | None:
    entry = px_on(df, decision, "adj_open")
    exit_session = horizon_exit_session(decision, horizon)
    exit_px = px_on(df, exit_session, "adj_close")
    if entry is None or exit_px is None:
        return None
    return exit_px / entry - 1.0


def size_quintile(ticker: str, decision: date) -> tuple[int | None, float | None]:
    """Quintile of trailing 60-session median dollar volume, using sessions before decision."""
    target = bars(ticker)
    if target is None:
        return None, None
    prior = target[target.index < pd.Timestamp(decision)]
    if len(prior) < 40:
        return None, None
    target_dv = float(prior["dollar_vol"].tail(60).median())
    if not np.isfinite(target_dv) or target_dv <= 0:
        return None, None
    values = []
    for folder in PRICE_DIRS:
        if not folder.exists():
            continue
        for path in folder.glob("*.parquet"):
            name = path.stem
            if "_old" in name or name in {"SPY", "IWM", "RSP", "QQQ"}:
                continue
            df = bars(name)
            if df is None:
                continue
            hist = df[df.index < pd.Timestamp(decision)]
            if len(hist) < 40:
                continue
            dv = float(hist["dollar_vol"].tail(60).median())
            if np.isfinite(dv) and dv >= MIN_DOLLAR_VOL:
                values.append(dv)
    if len(values) < 50:
        return None, target_dv
    cuts = np.quantile(values, [0.2, 0.4, 0.6, 0.8])
    q = int(np.searchsorted(cuts, target_dv, side="right")) + 1
    return q, target_dv


_QUINTILE_CACHE: dict[str, tuple[int | None, list[str]]] = {}


def peers_for(ticker: str, decision: date, quintile: int | None) -> list[str]:
    if quintile is None:
        return []
    key = f"{decision.isoformat()}:{quintile}"
    if key in _QUINTILE_CACHE:
        members = _QUINTILE_CACHE[key][1]
        return [m for m in members if m != ticker]
    members: list[str] = []
    # Build quintile membership once per decision date.
    dvs: list[tuple[str, float]] = []
    for folder in PRICE_DIRS:
        if not folder.exists():
            continue
        for path in folder.glob("*.parquet"):
            name = path.stem
            if "_old" in name or name in {"SPY", "IWM", "RSP", "QQQ"}:
                continue
            df = bars(name)
            if df is None:
                continue
            hist = df[df.index < pd.Timestamp(decision)]
            if len(hist) < 40:
                continue
            dv = float(hist["dollar_vol"].tail(60).median())
            if np.isfinite(dv) and dv >= MIN_DOLLAR_VOL:
                dvs.append((name, dv))
    if len(dvs) < 50:
        _QUINTILE_CACHE[key] = (quintile, [])
        return []
    cuts = np.quantile([v for _, v in dvs], [0.2, 0.4, 0.6, 0.8])
    for name, dv in dvs:
        q = int(np.searchsorted(cuts, dv, side="right")) + 1
        if q == quintile:
            members.append(name)
    _QUINTILE_CACHE[key] = (quintile, members)
    return [m for m in members if m != ticker]


def size_matched_return(ticker: str, decision: date, horizon: int, quintile: int | None) -> tuple[float | None, int]:
    peers = peers_for(ticker, decision, quintile)
    rets = []
    for peer in peers:
        df = bars(peer)
        if df is None:
            continue
        r = horizon_return(df, decision, horizon)
        if r is not None and np.isfinite(r):
            rets.append(r)
    if len(rets) < MIN_PEERS:
        return None, len(rets)
    return float(np.mean(rets)), len(rets)


def existing_keys(rows: list[dict[str, Any]]) -> set[tuple[str, str, int | None]]:
    keys = set()
    for row in rows:
        kind = row.get("record_type")
        if kind == "reference_price":
            keys.add((str(row.get("signal_id")), "reference_price", None))
        elif kind == "outcome":
            keys.add((str(row.get("signal_id")), "outcome", int(row.get("horizon"))))
    return keys


def resolve_once(ledger_path: Path = LEDGER_PATH, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    ledger = Ledger(ledger_path)
    rows = ledger.load_verified()
    keys = existing_keys(rows)
    signals = [r for r in rows if r.get("record_type") == "signal"]
    added_ref = 0
    added_out = 0
    pending = 0
    skipped_no_ticker = 0

    spy = bars("SPY")
    iwm = bars("IWM")

    for sig in signals:
        signal_id = str(sig["signal_id"])
        ticker = str(sig.get("ticker") or "").strip().upper()
        decision = date.fromisoformat(str(sig["decision_session"]))
        generated = parse_utc(str(sig["generated_at"]))
        if session_open_utc(decision) <= generated:
            # Fail closed: never attach a reference open that was not after the signal.
            continue
        if not ticker:
            skipped_no_ticker += 1
            continue
        df = bars(ticker)
        if df is None:
            pending += 1
            continue

        ref_key = (signal_id, "reference_price", None)
        if ref_key not in keys and open_has_occurred(decision, now):
            ref = px_on(df, decision, "adj_open")
            if ref is not None:
                ledger.append(
                    {
                        "record_type": "reference_price",
                        "signal_id": signal_id,
                        "ticker": ticker,
                        "decision_session": decision.isoformat(),
                        "reference_price_rule": "next_session_open_recorded_after_the_fact",
                        "reference_price": ref,
                        "reference_price_field": "adjusted_open",
                        "resolved_at": utc_now_iso(),
                        "places_order": False,
                    },
                    rows,
                )
                keys.add(ref_key)
                added_ref += 1

        quintile = None
        quintile_ready = False
        for horizon in HORIZONS:
            out_key = (signal_id, "outcome", horizon)
            if out_key in keys:
                continue
            exit_session = horizon_exit_session(decision, horizon)
            if not is_session(exit_session) or not session_complete(exit_session, now):
                pending += 1
                continue
            if not open_has_occurred(decision, now):
                pending += 1
                continue
            ret = horizon_return(df, decision, horizon)
            if ret is None:
                pending += 1
                continue
            spy_ret = horizon_return(spy, decision, horizon) if spy is not None else None
            iwm_ret = horizon_return(iwm, decision, horizon) if iwm is not None else None
            if not quintile_ready:
                quintile, _dv = size_quintile(ticker, decision)
                quintile_ready = True
            size_ret, peer_n = size_matched_return(ticker, decision, horizon, quintile)
            entry = px_on(df, decision, "adj_open")
            ledger.append(
                {
                    "record_type": "outcome",
                    "signal_id": signal_id,
                    "source": sig.get("source"),
                    "ticker": ticker,
                    "decision_session": decision.isoformat(),
                    "horizon": horizon,
                    "exit_session": exit_session.isoformat(),
                    "reference_price": entry,
                    "reference_price_rule": "next_session_open_recorded_after_the_fact",
                    "ret": ret,
                    "spy_ret": spy_ret,
                    "iwm_ret": iwm_ret,
                    "size_matched_ret": size_ret,
                    "excess_vs_spy": None if spy_ret is None else ret - spy_ret,
                    "excess_vs_iwm": None if iwm_ret is None else ret - iwm_ret,
                    "excess_vs_size_matched": None if size_ret is None else ret - size_ret,
                    "size_quintile": quintile,
                    "size_peer_count": peer_n,
                    "eligible_prospective": sig.get("eligible_prospective"),
                    "resolved_at": utc_now_iso(),
                    "places_order": False,
                },
                rows,
            )
            keys.add(out_key)
            added_out += 1

    return {
        "reference_rows_added": added_ref,
        "outcome_rows_added": added_out,
        "pending_unmatured_or_missing": pending,
        "skipped_no_ticker": skipped_no_ticker,
        "rows": len(rows),
        "head_hash": rows[-1]["row_hash"] if rows else "0" * 64,
        "ledger": str(ledger_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Append matured outcome rows to the forward ledger.")
    parser.add_argument("--ledger", default=str(LEDGER_PATH))
    args = parser.parse_args()
    result = resolve_once(Path(args.ledger))
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
