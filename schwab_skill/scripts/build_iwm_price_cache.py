"""Build C:\\TradingBot\\price_cache\\IWM.parquet from local IWM tapes.

Sources, in order:
- C:\\TB_data\\eod\\IWM.parquet when that file exists
- C:\\TB_data\\IWM.parquet as the historical fallback (the eod dump has no IWM)
- C:\\TB_data\\datalayer\\tb.duckdb v_benchmarks WHERE ticker='IWM' through 2026-12-31

The written file keeps date, OHLCV, close, and adjusted_close. Later sources
overwrite the same session. This script does not fetch the network.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

EOD_PATH = Path(r"C:\TB_data\eod\IWM.parquet")
LEGACY_PATH = Path(r"C:\TB_data\IWM.parquet")
DUCKDB_PATH = Path(r"C:\TB_data\datalayer\tb.duckdb")
DEFAULT_OUT = Path(r"C:\TradingBot\price_cache\IWM.parquet")
END_DATE = "2026-12-31"


def _normalize(frame: pd.DataFrame) -> pd.DataFrame:
    work = frame.copy()
    work.columns = [str(col).strip().lower() for col in work.columns]
    if "date" in work.columns:
        work = work.set_index("date")
    elif "session_date" in work.columns:
        work = work.set_index("session_date")
    elif "datetime" in work.columns:
        work = work.set_index("datetime")
    idx = pd.to_datetime(work.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    work.index = pd.DatetimeIndex(idx).normalize()
    work.index.name = "date"
    rename = {}
    if "adj_close" in work.columns and "adjusted_close" not in work.columns:
        rename["adj_close"] = "adjusted_close"
    if rename:
        work = work.rename(columns=rename)
    needed = ["open", "high", "low", "close", "volume"]
    missing = [col for col in needed if col not in work.columns]
    if missing:
        raise ValueError(f"IWM frame missing columns: {missing}")
    if "adjusted_close" not in work.columns:
        work["adjusted_close"] = work["close"]
    out = work[needed + ["adjusted_close"]].apply(pd.to_numeric, errors="coerce")
    out = out.sort_index()
    out = out[~out.index.duplicated(keep="last")]
    out = out.loc[out.index <= pd.Timestamp(END_DATE)]
    return out.dropna(subset=["close"])


def _load_parquet(path: Path) -> pd.DataFrame | None:
    if not path.is_file():
        return None
    return _normalize(pd.read_parquet(path))


def _load_duckdb_iwm(path: Path) -> pd.DataFrame:
    import duckdb

    con = duckdb.connect(str(path), read_only=True)
    try:
        frame = con.execute(
            """
            SELECT session_date, open, high, low, close, adj_close, volume
            FROM v_benchmarks
            WHERE ticker = 'IWM' AND session_date <= DATE '2026-12-31'
            ORDER BY session_date
            """
        ).fetchdf()
    finally:
        con.close()
    if frame.empty:
        raise RuntimeError("v_benchmarks has no IWM rows through 2026-12-31")
    return _normalize(frame)


def build_iwm_cache(out_path: Path = DEFAULT_OUT) -> dict[str, object]:
    frames: list[pd.DataFrame] = []
    sources: list[str] = []
    eod = _load_parquet(EOD_PATH)
    if eod is not None:
        frames.append(eod)
        sources.append(str(EOD_PATH))
    else:
        legacy = _load_parquet(LEGACY_PATH)
        if legacy is not None:
            frames.append(legacy)
            sources.append(str(LEGACY_PATH) + " (fallback; eod IWM.parquet absent)")
    bench = _load_duckdb_iwm(DUCKDB_PATH)
    frames.append(bench)
    sources.append(str(DUCKDB_PATH) + " v_benchmarks ticker=IWM")
    if not frames:
        raise RuntimeError("no IWM source frames available")
    merged = pd.concat(frames, axis=0)
    merged = merged[~merged.index.duplicated(keep="last")].sort_index()
    # Engine reads `close`. Keep adjusted_close alongside it; for IWM the two
    # series match on the DuckDB tape through 2026-12-31.
    if merged["adjusted_close"].notna().any():
        merged["close"] = merged["adjusted_close"].where(merged["adjusted_close"].notna(), merged["close"])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    written = merged.reset_index()
    written.to_parquet(out_path, index=False)
    return {
        "path": str(out_path),
        "rows": int(len(written)),
        "start": str(pd.Timestamp(merged.index.min()).date()),
        "end": str(pd.Timestamp(merged.index.max()).date()),
        "sources": sources,
        "columns": list(written.columns),
        "close_equals_adjusted": bool((merged["close"] - merged["adjusted_close"]).abs().max() < 1e-9),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    summary = build_iwm_cache(args.out)
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
