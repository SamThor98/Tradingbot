"""Live data-layer PIT integrity checks for Prometheus A2/A3/A4.

These assertions read the operator lake. They skip when the lake is absent so
CI without C:/TB_data still collects the module.
"""
from __future__ import annotations

import pathlib

import pytest

DB_PATH = pathlib.Path(r"C:\TB_data\datalayer\tb.duckdb")
CACHE_DIR = pathlib.Path(r"C:\TradingBot\price_cache")
MAP_PATH = pathlib.Path(r"C:\TB_data\xbrl_full\ticker_cik_map_full.parquet")

pytestmark = pytest.mark.skipif(
    not DB_PATH.exists() or not CACHE_DIR.exists(),
    reason="live TradingBot data layer is not mounted",
)


def _connect():
    duckdb = pytest.importorskip("duckdb")
    return duckdb.connect(str(DB_PATH), read_only=True)


def test_v_prices_has_zero_bad_prints() -> None:
    con = _connect()
    try:
        bad = con.execute(
            """
            SELECT COUNT(*) FROM v_prices
            WHERE close IS NULL OR close <= 0 OR close >= 500000
               OR ABS(close - 999999.9999) <= 0.0001
               OR (raw_close IS NOT NULL AND (
                    raw_close <= 0 OR raw_close >= 500000
                    OR ABS(raw_close - 999999.9999) <= 0.0001
               ))
            """
        ).fetchone()[0]
    finally:
        con.close()
    assert bad == 0


def test_fundamentals_and_surprise_unique_keys_and_delisted_share() -> None:
    pd = pytest.importorskip("pandas")
    con = _connect()
    try:
        for view in ("v_fundamentals_pit", "v_surprise"):
            dups = con.execute(
                f"""
                SELECT COUNT(*) FROM (
                    SELECT ticker, session_date, COUNT(*) AS c
                    FROM {view}
                    GROUP BY 1, 2
                    HAVING COUNT(*) > 1
                )
                """
            ).fetchone()[0]
            assert dups == 0, f"{view} duplicate (ticker, session_date) keys: {dups}"

        if not MAP_PATH.exists():
            pytest.skip("ticker_cik_map_full.parquet is not mounted")
        alive = pd.read_parquet(MAP_PATH, columns=["ticker", "alive"])
        alive["ticker"] = alive["ticker"].astype(str).str.upper().str.strip()
        dead = set(alive.loc[alive["alive"].astype(int) == 0, "ticker"])
        for view in ("v_fundamentals_pit", "v_surprise"):
            yearly = con.execute(
                f"""
                SELECT YEAR(session_date) AS yr, LIST(DISTINCT ticker) AS tickers
                FROM {view}
                WHERE YEAR(session_date) BETWEEN 2012 AND 2019
                GROUP BY 1
                ORDER BY 1
                """
            ).fetchall()
            years = {int(yr) for yr, _ in yearly}
            assert years == set(range(2012, 2020)), f"{view} missing years: {sorted(set(range(2012, 2020)) - years)}"
            for yr, tickers in yearly:
                names = [str(t).upper() for t in tickers]
                share = sum(1 for t in names if t in dead) / max(len(names), 1)
                assert share > 0.0, f"{view} {yr} delisted share is {share}"
    finally:
        con.close()


def test_price_cache_has_adjusted_close_and_iwm() -> None:
    pq = pytest.importorskip("pyarrow.parquet")
    files = sorted(CACHE_DIR.glob("*.parquet"))
    assert files, "price_cache has no parquet files"
    missing = [p.name for p in files if "adjusted_close" not in pq.ParquetFile(p).schema_arrow.names]
    assert missing == [], f"price_cache files missing adjusted_close: {missing[:10]}"
    assert (CACHE_DIR / "IWM.parquet").exists()
