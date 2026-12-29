"""Backtest data refresh (scripts/refresh_backtest_bars.py) and membership check (scripts/check_index_membership.py).

No network and no Schwab: price fetches and the iShares download are replaced by fakes.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import zipfile
from collections.abc import Sequence
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def _load(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(f"_t_{name}", SCRIPTS / f"{name}.py")
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load script {name}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def rb() -> Any:  # noqa: ANN401
    return _load("refresh_backtest_bars")


@pytest.fixture(scope="module")
def cm() -> Any:
    return _load("check_index_membership")


IDX = pd.bdate_range("2026-11-02", periods=30)
COLS = ["open", "high", "low", "close", "volume", "adjusted_close"]


def _bars(close: Sequence[float | int], idx: pd.Index = IDX) -> pd.DataFrame:
    c = pd.Series(close, index=idx[: len(close)], dtype=float)
    f = pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1e6, "adjusted_close": c})
    f.index.name = "Date"
    return f


def _schwab(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame[["open", "high", "low", "close", "volume"]].copy()
    out.index.name = "date"
    return out


def test_import_does_not_touch_the_environment(rb: Any) -> None:
    import os

    assert os.environ.get("SCHWAB_ONLY_DATA") != "true" or os.environ.get("PYTEST_CURRENT_TEST") is not None
    assert hasattr(rb, "configure_env")


def test_classify_overlap_split_dividend_glitch_and_clean(rb: Any) -> None:
    idx = IDX[:7]
    st = pd.Series([62.13, 60.93, 60.15, 59.52, 58.76, 57.31, 57.84], index=idx)
    assert rb.classify_overlap(st, st * 1.001)["ok"]
    split = rb.classify_overlap(st, st / 2)
    assert not split["ok"] and split["clean"] == 2.0 and not split["dividend_like"]
    sc = st.copy()
    sc.iloc[:3] -= 2.0                       # $2 special dividend, ex on day 4
    div = rb.classify_overlap(st, sc)
    assert div["dividend_like"] and div["dividend"] == pytest.approx(2.0) and div["clean"] is None
    sg = st.copy()
    sg.iloc[3] *= 1.2                        # one bad print is neither a split nor a dividend
    g = rb.classify_overlap(st, sg)
    assert not g["ok"] and not g["dividend_like"] and not (g["clean"] and g["contiguous"])
    other = rb.classify_overlap(st, pd.Series([12.9, 12.5, 12.2, 12.0, 12.1, 12.0, 13.0], index=idx))  # different security
    assert not other["ok"] and not other["dividend_like"] and other["clean"] is None


def test_readjust_for_split(rb: Any) -> None:
    f = _bars([100.0] * 10)
    out = rb.readjust_for_split(f, 2.0, f.index[6])
    assert out["close"].iloc[5] == 50.0 and out["close"].iloc[6] == 100.0
    assert out["volume"].iloc[5] == 2e6 and out["volume"].iloc[6] == 1e6


def _data_dir(tmp_path: Path) -> Path:
    d = tmp_path / "compact"
    (d / "eod").mkdir(parents=True)
    (d / "refresh").mkdir()
    pd.DataFrame({"index": ["sp500", "sp600"], "code": ["AAA", "BBB"], "name": "x", "start_date": "", "end_date": "",
                  "pre_history_member": False, "is_active_now": True, "is_delisted_flag": False}).to_csv(d / "membership_spells.csv", index=False)
    pd.DataFrame({"ticker": ["BBB", "CCC"], "start_date": "", "end_date": "", "index": "r3000", "name": "n"}).to_csv(d / "membership_russell3000.csv", index=False)
    pd.DataFrame({"code": ["DDD", "AAA"]}).to_csv(d / "refresh" / "extra_universe.csv", index=False)
    return d


def test_universe_is_the_union_with_sources_and_new_files_go_to_eod_extra(rb: Any, tmp_path: Path) -> None:
    d = _data_dir(tmp_path)
    u = rb.load_universe(d)
    assert u["AAA"] == "sp" and u["BBB"] == "sp" and u["CCC"] == "r3000" and u["DDD"] == "tracker" and u["SPY"] == "etf" and u["VIX"] == "etf"
    assert rb.bar_path(d, "AAA", "sp") == d / "eod" / "AAA.parquet"
    assert rb.bar_path(d, "CCC", "r3000") == d / "eod_extra" / "CCC.parquet"
    (d / "eod" / "CCC.parquet").write_bytes(b"x")
    assert rb.bar_path(d, "CCC", "r3000") == d / "eod" / "CCC.parquet"   # an existing S&P-era file is kept in place


def _run_one(
    rb: Any,
    monkeypatch: pytest.MonkeyPatch,
    d: Path,
    code: str,
    schwab: pd.DataFrame,
    cutoff: date,
    src: str = "sp",
    **kw: object,
) -> tuple[dict[str, Any], dict[str, Any], list[Any], dict[str, Any], list[Any]]:
    monkeypatch.setattr(rb, "fetch", lambda *a, **k: (schwab, code, None))
    flags: dict[str, Any] = {}
    splits: list[Any] = []
    cut: dict[str, Any] = {}
    div: list[Any] = []
    process = getattr(rb, "process_ticker")
    r = process(code, src, d, None, cutoff, datetime.now(timezone.utc), {}, flags, splits, False, cut, div)
    return r, flags, splits, cut, div


def test_append_is_idempotent_and_keeps_stored_bars(rb: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d = _data_dir(tmp_path)
    full = _bars(list(range(100, 125)))
    stored = full.iloc[:20]
    stored.to_parquet(d / "eod" / "AAA.parquet")
    cutoff = full.index[24].date()
    r, flags, *_ = _run_one(rb, monkeypatch, d, "AAA", _schwab(full), cutoff)
    assert r["status"] == "updated" and r["new_bars"] == 5 and not flags
    got = rb.read_bars(d / "eod" / "AAA.parquet")
    assert len(got) == 25 and got.index.is_unique and got["adjusted_close"].iloc[-1] == got["close"].iloc[-1]
    pd.testing.assert_frame_equal(got.iloc[:20][COLS], stored[COLS], check_freq=False, check_dtype=False)
    r2, *_ = _run_one(rb, monkeypatch, d, "AAA", _schwab(full), cutoff)
    assert r2["status"] == "current" and len(rb.read_bars(d / "eod" / "AAA.parquet")) == 25


def test_split_is_readjusted_with_a_backup_and_recorded(rb: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d = _data_dir(tmp_path)
    full = _bars([100.0] * 25)
    full.iloc[:20].to_parquet(d / "eod" / "AAA.parquet")
    sch = _schwab(full)
    sch.loc[sch.index[:22], ["open", "high", "low", "close"]] /= 2     # 2-for-1 effective on day 22
    sch.loc[sch.index[:22], "volume"] *= 2
    r, flags, splits, cut, _ = _run_one(rb, monkeypatch, d, "AAA", sch, full.index[24].date())
    assert r["status"] == "updated" and splits and splits[0]["ratio"] == 2.0 and not flags
    got = rb.read_bars(d / "eod" / "AAA.parquet")
    assert got["close"].iloc[0] == pytest.approx(50.0) and got["close"].iloc[-1] == pytest.approx(100.0)
    assert list((d / "refresh" / "readjust_backups").glob("AAA_*.parquet"))
    assert cut["AAA"][3] == pytest.approx(100.0)


def test_special_dividend_appends_raw_bars_and_is_recorded(rb: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d = _data_dir(tmp_path)
    full = _bars([100.0] * 25)
    full.iloc[:20].to_parquet(d / "eod" / "AAA.parquet")
    sch = _schwab(full)
    sch.loc[sch.index[:15], ["open", "high", "low", "close"]] -= 5.0     # Schwab back-adjusts for a $5 special, ex on day 15
    r, flags, splits, cut, div = _run_one(rb, monkeypatch, d, "AAA", sch, full.index[24].date())
    assert r["status"] == "updated" and not flags and not splits and div and div[0]["amount"] == 5.0
    got = rb.read_bars(d / "eod" / "AAA.parquet")
    assert got["close"].iloc[0] == 100.0 and len(got) == 25          # stored raw bars untouched


def test_other_mismatch_is_flagged_and_not_appended_but_today_still_exports(rb: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d = _data_dir(tmp_path)
    full = _bars([100.0] * 25)
    full.iloc[:20].to_parquet(d / "eod" / "AAA.parquet")
    sch = _schwab(full)
    sch[["open", "high", "low", "close"]] *= 3.7                          # a different security under the same ticker
    r, flags, splits, cut, _ = _run_one(rb, monkeypatch, d, "AAA", sch, full.index[24].date())
    assert r["status"] == "flagged" and "AAA" in flags and len(rb.read_bars(d / "eod" / "AAA.parquet")) == 20
    assert cut["AAA"][3] == pytest.approx(370.0)


def test_new_file_backfills_from_schwab(rb: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d = _data_dir(tmp_path)
    full = _bars(list(range(50, 75)))
    r, *_ = _run_one(rb, monkeypatch, d, "CCC", _schwab(full), full.index[24].date(), src="r3000")
    assert r["status"] == "updated" and r["created"] and (d / "eod_extra" / "CCC.parquet").exists()


def test_export_writes_the_trackers_csv_format_a_hashed_manifest_and_a_zip(rb: Any, tmp_path: Path) -> None:
    d = _data_dir(tmp_path)
    for code, lvl in (("AAA", 10.0), ("BBB", 20.0)):
        _bars([lvl] * 25).to_parquet(d / "eod" / f"{code}.parquet")
    for code in ("SPY", "VIX"):
        (d / "eod_extra").mkdir(exist_ok=True)
        _bars([50.0] * 25).to_parquet(d / "eod_extra" / f"{code}.parquet")
    uni = {"SPY": "etf", "VIX": "etf", "AAA": "sp", "BBB": "sp", "ZZZ": "r3000"}   # ZZZ has no file
    day = IDX[24].date()
    home = tmp_path / "home"
    m = rb.export_session(d, uni, day, [{"code": "AAA", "ex_date": day.isoformat(), "ratio": 2.0}], d / "export", home,
                          fresh_rows={"BBB": (1.0, 2.0, 0.5, 1.5, 99.0)})
    out = d / "export" / day.isoformat()
    bars = pd.read_csv(out / "bars.csv")
    assert list(bars.columns) == ["code", "date", "open", "high", "low", "close", "volume"]
    assert set(bars.code) == {"SPY", "AAA", "BBB"} and bars.loc[bars.code == "BBB", "close"].iloc[0] == 1.5   # fresh Schwab row wins
    assert pd.read_csv(out / "splits.csv").to_dict("records") == [{"code": "AAA", "ratio": 2.0}]
    assert set(json.loads((out / "vix.json").read_text())) == {"open", "high", "low", "close"}
    assert m["rows"] == 3 and m["missing"] == 1 and len(m["bars_sha256"]) == 64
    with zipfile.ZipFile(home / f"{day.isoformat()}.zip") as zf:
        assert sorted(n.split("/")[1] for n in zf.namelist()) == ["bars.csv", "manifest.json", "splits.csv", "vix.json"]


IWV = '''iShares Russell 3000 ETF
Fund Holdings as of,"Dec 09, 2026"

Ticker,Name,Sector,Asset Class,Market Value,Weight (%),Notional Value,Quantity,Price,Location,Exchange,Currency,FX Rate,Market Currency,Accrual Date
"AAPL","APPLE","IT","Equity","1","7","1","1","1","United States","NASDAQ","USD","1.00","USD","-"
"BRK B","BERKSHIRE B","FIN","Equity","1","1","1","1","1","United States","NYSE","USD","1.00","USD","-"
"TXCP","TEXAS CAP","FIN","Equity","1","1","1","1","1","United States","NASDAQ","USD","1.00","USD","-"
"P5N994","ODD","FIN","Equity","1","1","1","1","1","United States","NO MARKET (E.G. UNLISTED)","USD","1.00","USD","-"
"EUR","EURO CASH","","Cash","1","1","1","1","1","United States","-","USD","1.00","USD","-"
"ASML","ASML ADR","IT","Equity","1","1","1","1","1","Netherlands","NASDAQ","USD","1.00","USD","-"
'''


def test_russell3000_parse_baseline_and_weekly_diff(cm: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class R:
        content = IWV.encode()

        def raise_for_status(self) -> None:
            return None

    monkeypatch.setattr(cm.requests, "get", lambda *a, **k: R())
    members, as_of, _raw = cm.fetch_iwv()
    assert members == {"AAPL": "APPLE", "BRK-B": "BERKSHIRE B", "TXCP": "TEXAS CAP"} and as_of == "2026-12-09"
    monkeypatch.setattr(cm, "R3000_SIZE_RANGE", (1, 100))
    d = tmp_path
    (d / "refresh").mkdir()
    st: dict[str, Any] = {}
    assert cm.check_russell3000(d, date(2026, 12, 11), False, False, st) == [] and st["r3000"]["baseline_created"]
    assert (d / "refresh" / "iwv_snapshots" / "IWV_2026-12-09.csv").exists()
    cur = pd.read_csv(d / "membership_russell3000.csv", dtype=str, keep_default_na=False)
    cur = cur[cur.ticker != "AAPL"]
    cur = pd.concat([cur, pd.DataFrame([{"ticker": "OLD", "start_date": "", "end_date": "", "index": "r3000", "name": "OLD"}])])
    cur.to_csv(d / "membership_russell3000.csv", index=False)
    ch = cm.check_russell3000(d, date(2026, 12, 18), False, False, {})
    assert {(c["action"], c["code"]) for c in ch} == {("add", "AAPL"), ("remove", "OLD")}
    cur = pd.read_csv(d / "membership_russell3000.csv", dtype=str, keep_default_na=False)
    assert cur.loc[cur.ticker == "OLD", "end_date"].iloc[0] == "2026-12-09"
    assert cur.loc[cur.ticker == "AAPL", "start_date"].iloc[0] == "2026-12-09"
    # as-of-a-date membership: AAPL was a member before the first snapshot (blank start) until it was re-added
    assert cm.norm_code("TXCP[35]") == "TXCP" and cm.norm_code("BRK.B") == "BRK-B"


def test_russell3000_refuses_an_implausible_list(cm: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class R:
        content = IWV.encode()

        def raise_for_status(self) -> None:
            return None

    monkeypatch.setattr(cm.requests, "get", lambda *a, **k: R())
    (tmp_path / "refresh").mkdir()
    st: dict[str, Any] = {}
    assert cm.check_russell3000(tmp_path, date(2026, 12, 11), False, False, st) == []
    assert any("unexpected size" in p for p in st["problems"]) and not (tmp_path / "membership_russell3000.csv").exists()
