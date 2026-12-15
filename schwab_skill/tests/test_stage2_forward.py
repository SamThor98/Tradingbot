"""Forward paper tracker: signal detection on a synthetic series, ledger idempotency, position mechanics, data store."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from research.stage2_forward import (
    REGISTRY,
    BarStore,
    Context,
    DataNotReady,
    ForwardSystem,
    Ledger,
    plain_context,
    register_system,
    run_day,
    stage2_signal_fn,
)
from research.stage2_v4_config import FORWARD_START, STAGE2_V4

N_BASE = 400  # bars in the stored base; the breakout is the first overlay session
IDX = pd.bdate_range("2024-01-01", periods=N_BASE + 12)
TEST_SPEC = replace(
    STAGE2_V4,
    name="stage2_v4_synthetic",
    use_fundamentals=False,
    tailwind="none",
    min_dollar_volume=0.0,
    min_bars=0,
    min_high_age=0,
)


def _stock(n: int = N_BASE, spike: bool = True) -> pd.DataFrame:
    close = np.linspace(20.0, 40.0, n + 12)
    close[300:n] = 40.0 + 0.6 * np.sin(np.arange(n - 300) / 6.0)
    if spike:
        close[360] = 46.0  # +15% up-day inside the base, then back down: breaks the old 12% clean-base rule
    close[n:] = 41.0
    f = pd.DataFrame(
        {"open": close, "high": close * 1.004, "low": close * 0.996, "close": close, "volume": 3_000_000.0},
        index=IDX[: n + 12],
    )
    return f


def _breakout(f: pd.DataFrame, t: int, close: float = 56.0) -> pd.DataFrame:
    f = f.copy()
    f.iloc[t, f.columns.get_loc("open")] = close - 3
    f.iloc[t, f.columns.get_loc("low")] = close - 4
    f.iloc[t, f.columns.get_loc("high")] = close + 0.1
    f.iloc[t, f.columns.get_loc("close")] = close
    f.iloc[t, f.columns.get_loc("volume")] = 12_000_000.0
    return f


def test_v4_signal_accepts_a_big_up_day_inside_the_base_and_v3_rejects_it(tmp_path: Path) -> None:
    t = N_BASE  # first overlay session
    full = _breakout(_stock(), t)
    base_dir = tmp_path
    full.iloc[: t + 1].to_parquet(base_dir / "XYZ.parquet")
    store = BarStore(base_dir, {"XYZ"}, [], base_dir)
    # the store reads base files from base_dir directly; ETFs are not needed for pure signal detection
    ctx = Context(as_of=IDX[t].date(), codes=["XYZ"], frame=lambda c: store.frame(c, IDX[t].date()), etf_frames={})
    window = (IDX[t].date(), IDX[t].date())
    v4 = stage2_signal_fn(ctx, TEST_SPEC, window)
    assert list(v4.signals) == ["XYZ"] and IDX[t].date() in v4.signals["XYZ"]
    sig = v4.signals["XYZ"][IDX[t].date()]
    assert sig["fraction"] == 0.5 and 0 < sig["stop"] < 56.0
    v3 = stage2_signal_fn(ctx, replace(TEST_SPEC, max_daily_move=0.12), window)
    assert not v3.signals  # the old 12% clean-base rule drops the same setup
    # a quiet base with the same breakout is accepted by both
    quiet = _breakout(_stock(spike=False), t)
    quiet.iloc[: t + 1].to_parquet(base_dir / "XYZ.parquet")
    store2 = BarStore(base_dir, {"XYZ"}, [], base_dir)
    ctx2 = Context(as_of=IDX[t].date(), codes=["XYZ"], frame=lambda c: store2.frame(c, IDX[t].date()), etf_frames={})
    assert stage2_signal_fn(ctx2, replace(TEST_SPEC, max_daily_move=0.12), window).signals


class FakeFetcher:
    def __init__(self, frames: dict[str, pd.DataFrame], splits: dict[date, list[dict]] | None = None) -> None:
        self.frames = frames
        self.calls: list[tuple[str, date]] = []
        self._splits = splits or {}

    def bulk(self, day: date) -> list[dict]:
        self.calls.append(("bulk", day))
        ts = pd.Timestamp(day)
        return [
            {
                "code": c,
                "date": day.isoformat(),
                **{k: float(f.loc[ts, k]) for k in ("open", "high", "low", "close", "volume")},
            }
            for c, f in self.frames.items()
            if c != "VIX" and ts in f.index
        ]

    def splits(self, day: date) -> list[dict]:
        self.calls.append(("splits", day))
        return self._splits.get(day, [])

    def vix(self, day: date) -> list[dict]:
        self.calls.append(("vix", day))
        ts = pd.Timestamp(day)
        v = self.frames["VIX"]
        return (
            [{"date": day.isoformat(), **{k: float(v.loc[ts, k]) for k in ("open", "high", "low", "close")}}]
            if ts in v.index
            else []
        )


def _market(n: int) -> dict[str, pd.DataFrame]:
    out = {}
    for sym, lvl in (("SPY", 400.0), ("QQQ", 350.0), ("VIX", 14.0)):
        c = np.linspace(lvl, lvl * (1.3 if sym != "VIX" else 1.0), n)
        out[sym] = pd.DataFrame(
            {"open": c, "high": c * 1.003, "low": c * 0.997, "close": c, "volume": 1e8}, index=IDX[:n]
        )
    return out


def _step_ohlc(step: tuple[float, ...]) -> tuple[float, float, float, float | None]:
    """Open, close, volume, optional low. Missing volume defaults; missing low stays None."""
    opened = float(step[0])
    closed = float(step[1]) if len(step) > 1 else opened
    volume = float(step[2]) if len(step) > 2 else 4_000_000.0
    low = float(step[3]) if len(step) > 3 else None
    return opened, closed, volume, low


def _world(tmp_path: Path, path_after: Sequence[tuple[float, ...]]):
    """Stored base through bar N_BASE-1; overlay sessions come from the fake fetcher."""
    n = N_BASE + len(path_after)
    stock = _stock(spike=True).iloc[:n].copy()
    stock = _breakout(stock, N_BASE)
    for k, step in enumerate(path_after[1:], start=1):
        opened, closed, volume, low = _step_ohlc(step)
        i = N_BASE + k
        stock.iloc[i, stock.columns.get_loc("open")] = opened
        stock.iloc[i, stock.columns.get_loc("close")] = closed
        stock.iloc[i, stock.columns.get_loc("high")] = max(opened, closed) * 1.002
        stock.iloc[i, stock.columns.get_loc("low")] = low if low is not None else min(opened, closed) * 0.998
        stock.iloc[i, stock.columns.get_loc("volume")] = volume
    mkt = _market(n)
    base = tmp_path / "base"
    base.mkdir()
    stock.iloc[:N_BASE].to_parquet(base / "XYZ.parquet")
    root = tmp_path / "root"
    (root / "data" / "etf_base").mkdir(parents=True)
    for s, f in mkt.items():
        f.iloc[:N_BASE].to_parquet(root / "data" / "etf_base" / f"{s}.parquet")
    store = BarStore(root, {"XYZ"}, ["SPY", "QQQ", "VIX"], base)
    store.min_rows = 1
    fetcher = FakeFetcher({"XYZ": stock, **mkt})
    system = ForwardSystem(
        name="synthetic_v4", spec=TEST_SPEC, start=IDX[N_BASE].date(), signal_fn=stage2_signal_fn, min_dollar_volume=0.0
    )
    return store, fetcher, system, stock, Ledger(root / "ledger")


def _run(system, store, fetcher, ledger, i):
    d = IDX[i].date()
    return run_day(
        system,
        store,
        fetcher,
        ledger,
        d,
        mode="forward",
        sector_etfs=[],
        context_factory=lambda dd: plain_context(store, ["XYZ"], dd, ["SPY", "QQQ", "VIX"]),
    )


def _digest(ledger: Ledger) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(ledger.dir.glob("*.csv"))}


def test_ledger_is_idempotent_and_positions_follow_the_rules(tmp_path: Path) -> None:
    # day 0 breakout; day 1 opens at 57 (tranche A fills at this open); drifts up; then gaps below the stop and exits
    path = [(0, 56), (57.0, 58.0), (58.5, 60.0), (60.0, 61.0), (50.0, 49.0), (48.5, 48.0)]
    store, fetcher, system, stock, ledger = _world(tmp_path, path)
    out0 = _run(system, store, fetcher, ledger, N_BASE)
    assert out0["new_signals"] == 1 and out0["positions"][0]["status"] == "pending_entry"
    sig = ledger.read("signals").iloc[0]
    assert (
        sig["symbol"] == "XYZ"
        and sig["signal_date"] == IDX[N_BASE].date().isoformat()
        and float(sig["signal_close"]) == 56.0
    )
    after_day0 = _digest(ledger)
    calls0 = len(fetcher.calls)
    out0b = _run(system, store, fetcher, ledger, N_BASE)  # same day again
    assert out0b["new_signals"] == 0 and out0b["new_events"] == 0
    assert _digest(ledger) == after_day0 and len(fetcher.calls) == calls0  # no new rows, no new EODHD calls

    _run(system, store, fetcher, ledger, N_BASE + 1)
    ev = ledger.read("events")
    fill = ev[ev.event == "fill_a"].iloc[0]
    assert fill["event_date"] == IDX[N_BASE + 1].date().isoformat()
    assert float(fill["price"]) == pytest.approx(57.0 * 1.0015)  # next open + 15 bps, not the signal-day close of 56
    pos = ledger.read("positions")
    assert (pos[pos.as_of == IDX[N_BASE + 1].date().isoformat()].status == "open").all()

    for i in range(N_BASE + 2, N_BASE + 6):
        _run(system, store, fetcher, ledger, i)
    ev = ledger.read("events")
    ex = ev[ev.event == "exit"]
    assert len(ex) == 1 and float(ex.iloc[0]["r"]) < 0
    assert (
        ex.iloc[0]["event_date"] == IDX[N_BASE + 5].date().isoformat()
        or ex.iloc[0]["event_date"] == IDX[N_BASE + 4].date().isoformat()
    )
    assert (ev.event == "fill_a").sum() == 1

    final = _digest(ledger)
    for i in range(N_BASE, N_BASE + 6):  # rerun every day: nothing new is appended
        _run(system, store, fetcher, ledger, i)
    assert _digest(ledger) == final
    runs = ledger.read("runs")
    assert list(runs["as_of"]) == [IDX[i].date().isoformat() for i in range(N_BASE, N_BASE + 6)]


def test_retest_fills_tranche_b_at_the_next_open(tmp_path: Path) -> None:
    # day 2 dips to the base high on light volume and closes back above it -> retest signal; tranche B fills day 3's open
    path = [(0, 56), (57.0, 58.0), (54.0, 55.0, 1_000_000.0, 47.0), (54.5, 56.0), (56.0, 57.0)]
    store, fetcher, system, _s, ledger = _world(tmp_path, path)
    for i in range(N_BASE, N_BASE + 5):
        _run(system, store, fetcher, ledger, i)
    ev = ledger.read("events")
    assert list(ev[ev.event == "retest_signal"].event_date) == [IDX[N_BASE + 2].date().isoformat()]
    fb = ev[ev.event == "fill_b"]
    assert list(fb.event_date) == [IDX[N_BASE + 3].date().isoformat()] and float(fb.iloc[0]["price"]) == pytest.approx(
        54.5 * 1.0015
    )
    pos = ledger.read("positions")
    last = pos[pos.as_of == IDX[N_BASE + 4].date().isoformat()].iloc[0]
    assert last["status"] == "open" and last["addon_filled"] == "True"


def test_config_change_is_refused_after_the_record_starts(tmp_path: Path) -> None:
    store, fetcher, system, _stock_frame, ledger = _world(tmp_path, [(0, 56)])
    _run(system, store, fetcher, ledger, N_BASE)
    changed = replace(system, spec=replace(TEST_SPEC, max_depth=0.5))
    with pytest.raises(RuntimeError, match="rule config changed"):
        run_day(
            changed,
            store,
            fetcher,
            ledger,
            IDX[N_BASE].date(),
            mode="forward",
            sector_etfs=[],
            context_factory=lambda dd: plain_context(store, ["XYZ"], dd, ["SPY", "QQQ", "VIX"]),
        )


def test_dry_run_leaves_the_forward_ledger_untouched(tmp_path: Path) -> None:
    store, fetcher, system, _s, ledger = _world(tmp_path, [(0, 56)])
    dry = Ledger(tmp_path / "root" / "dry_run")
    out = run_day(
        system,
        store,
        fetcher,
        dry,
        IDX[N_BASE].date(),
        mode="dry_run",
        sector_etfs=[],
        dry_run=True,
        context_factory=lambda dd: plain_context(store, ["XYZ"], dd, ["SPY", "QQQ", "VIX"]),
    )
    assert out["signals"] == 1
    assert not (ledger.dir / "signals.csv").exists() and set(dry.read("signals")["mode"]) == {"dry_run"}


def test_split_overlay_and_unready_day(tmp_path: Path) -> None:
    store, fetcher, system, stock, _l = _world(tmp_path, [(0, 56), (57.0, 58.0)])
    d1 = IDX[N_BASE + 1].date()
    fetcher._splits[d1] = [{"code": "XYZ", "date": d1.isoformat(), "split": "2.000000/1.000000"}]
    store.fetch_day(IDX[N_BASE].date(), fetcher)
    store.fetch_day(d1, fetcher)
    f = store.frame("XYZ", d1)
    assert f["close"].iloc[-2] == pytest.approx(56.0 / 2) and f["volume"].iloc[-2] == pytest.approx(12_000_000.0 * 2)
    assert f["close"].iloc[-1] == pytest.approx(58.0)
    store.min_rows = 10_000
    with pytest.raises(DataNotReady):
        store.fetch_day(IDX[N_BASE + 2].date(), fetcher)
    assert IDX[N_BASE + 2].date() not in store.sessions()


def test_second_system_registers_without_touching_the_first() -> None:
    other = ForwardSystem(
        name="news_strength_stub", spec={"k": 1}, start=date(2027, 1, 4), signal_fn=lambda c, s, w: None
    )
    register_system(other)
    assert {"stage2_v4", "news_strength_stub"} <= set(REGISTRY) and REGISTRY["stage2_v4"].start == FORWARD_START
    with pytest.raises(ValueError):
        register_system(replace(other, spec={"k": 2}))
    REGISTRY.pop("news_strength_stub")
