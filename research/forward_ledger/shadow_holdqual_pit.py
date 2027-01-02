"""HOLD_QUAL_60D_PIT forward shadow lead. Observation only. Never trades."""

from __future__ import annotations

import json
import os
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
from calendar_nyse import add_sessions, decision_session_for, session_open_utc
from extract_holdqual_pit_facts import ACC_PATH, ZIP_PATH, extract_recent_facts
from holdqual_pit_rank import (
    QUALITY_COLS,
    QUALITY_MIN,
    WINDOW_SESSIONS,
    pit_quality_ranks,
)
from ledger import Ledger, utc_now_iso
from shadow_common import (
    PRICE_DIRS,
    SHADOW_DATA,
    SLIPPAGE,
    append_unique,
    canonical,
    last_completed_session,
    lead_sha256,
    list_price_tickers,
    sha256_text,
)
from shadow_dividends import (
    CONVENTION,
    DividendDataError,
    check_split_compatibility,
    dividend_sum,
    entitled_dividends,
    load_events,
    net_total_return,
    total_return,
)
from shadow_holdqual import fill_slots, simulate_hold_stop
from shadow_runtime import confirmed_delisting, universe_coverage, wait_for_refresh

SOURCE = "holdqual_pit_shadow"
ARM = "HOLD_QUAL_60D_PIT"
PARENT = "PROM-EXP001-HOLD-QUAL-60D-PIT"
CHILD = "PROM-HOLD-QUAL-60D-PIT-FWD-SHADOW"
CONFIG_PATH = Path(__file__).resolve().parent / "shadow_holdqual_pit_config.json"
CACHE_DIR = SHADOW_DATA / "holdqual_pit"
FACTS_PATH = CACHE_DIR / "sec_facts_recent.parquet"
FACTS_META = CACHE_DIR / "sec_facts_recent_meta.json"
REF_PATH = CACHE_DIR / "ref_events.parquet"
MAP_PATH = Path(r"C:\TB_data\xbrl_full\ticker_cik_map_full.parquet")
ACCR_PATH = Path(r"C:\TB_data\xbrl_full\pit_annual_accruals_full.parquet")
ML4T_FUND_PATH = Path(r"C:\TB_data\xbrl_full\fundamentals_pit_full.parquet")
LOG_DIR = SHADOW_DATA / "logs"
SNAPSHOT_MAX_AGE_DAYS = 45
MTIME_SLACK_S = 1.0
STRESS_SLIPPAGE = 0.0030
_BAR_CACHE: dict[str, pd.DataFrame | None] = {}
_PATH_CACHE: dict[str, Path | None] = {}


class PitConfigError(RuntimeError):
    pass


def pit_lead_payload(cfg: dict[str, Any]) -> dict[str, Any]:
    body = dict(cfg)
    body.pop("lead_sha256", None)
    body.pop("config_sha256", None)
    return body


def load_pit_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    cfg = json.loads(path.read_text(encoding="utf-8"))
    expected = str(cfg.get("config_sha256") or "")
    body = dict(cfg)
    body.pop("config_sha256", None)
    actual = sha256_text(canonical(body))
    if not expected or expected != actual:
        raise PitConfigError(f"holdqual pit config hash mismatch: stored={expected} computed={actual}")
    expected_lead = str(cfg.get("lead_sha256") or "")
    actual_lead = sha256_text(canonical(pit_lead_payload(cfg)))
    if not expected_lead or expected_lead != actual_lead:
        raise PitConfigError(f"holdqual pit lead hash mismatch: stored={expected_lead} computed={actual_lead}")
    if cfg.get("places_order") is not False:
        raise PitConfigError("holdqual pit config must set places_order false")
    return cfg


def _last_bar_date(path: Path) -> date | None:
    try:
        df = pd.read_parquet(path)
    except Exception:  # noqa: BLE001
        return None
    cols = {c.lower(): c for c in df.columns}
    dcol = cols.get("date") or cols.get("session_date")
    if dcol:
        series = pd.to_datetime(df[dcol], errors="coerce")
    elif isinstance(df.index, pd.DatetimeIndex):
        series = pd.to_datetime(df.index)
    else:
        return None
    series = series.dropna()
    if series.empty:
        return None
    return pd.Timestamp(series.max()).date()


def freshest_price_path(ticker: str, price_dirs: list[Path] | None = None) -> Path | None:
    """Pick the compact file whose last bar is newest. Ties keep directory order."""
    key = ticker + "|" + "|".join(str(p) for p in (price_dirs or PRICE_DIRS))
    if key in _PATH_CACHE:
        return _PATH_CACHE[key]
    best: Path | None = None
    best_last: date | None = None
    for folder in price_dirs or PRICE_DIRS:
        path = folder / f"{ticker}.parquet"
        if not path.exists():
            continue
        last = _last_bar_date(path)
        if last is None:
            continue
        if best is None or (best_last is not None and last > best_last):
            best = path
            best_last = last
    _PATH_CACHE[key] = best
    return best


def load_pit_bars(ticker: str, price_dirs: list[Path] | None = None) -> pd.DataFrame | None:
    key = ticker + "|" + "|".join(str(p) for p in (price_dirs or PRICE_DIRS))
    if key in _BAR_CACHE:
        return _BAR_CACHE[key]
    path = freshest_price_path(ticker, price_dirs)
    if path is None:
        _BAR_CACHE[key] = None
        return None
    df = pd.read_parquet(path)
    cols = {c.lower(): c for c in df.columns}
    dcol = cols.get("date") or cols.get("session_date")
    if dcol:
        df[dcol] = pd.to_datetime(df[dcol]).dt.tz_localize(None)
        df = df.set_index(dcol)
    elif not isinstance(df.index, pd.DatetimeIndex):
        _BAR_CACHE[key] = None
        return None
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
    close_col = cols.get("close", "close")
    open_col = cols.get("open", "open")
    high_col = cols.get("high", "high")
    low_col = cols.get("low", "low")
    vol_col = cols.get("volume", "volume")
    adj_col = cols.get("adjusted_close") or cols.get("adj_close")
    close = df[close_col].astype(float)
    adj = df[adj_col].astype(float) if adj_col else close
    factor = (adj / close).replace([np.inf, -np.inf], np.nan)
    out = pd.DataFrame(
        {
            "open": df[open_col].astype(float),
            "high": df[high_col].astype(float),
            "low": df[low_col].astype(float),
            "close": close,
            "adj_close": adj,
            "adj_open": df[open_col].astype(float) * factor,
            "adj_high": df[high_col].astype(float) * factor,
            "adj_low": df[low_col].astype(float) * factor,
            "raw_close": close,
            "volume": df[vol_col].astype(float) if vol_col in df.columns else np.nan,
        },
        index=df.index,
    )
    _BAR_CACHE[key] = out
    return out


def clear_pit_bar_cache() -> None:
    _BAR_CACHE.clear()
    _PATH_CACHE.clear()


def stage2_feature_frame(bars: pd.DataFrame, asof: date) -> pd.DataFrame:
    """Match build_fund_panel_dev.py Stage 2 / fresh 20d BO / ADV / RS, truncated to asof."""
    work = bars.loc[bars.index <= pd.Timestamp(asof)].copy()
    if work.empty:
        return work
    adj = work["adj_close"].astype(float)
    high = work["adj_high"].astype(float)
    raw = work["raw_close"].astype(float)
    vol = work["volume"].astype(float)
    work["sma150"] = adj.rolling(150, min_periods=150).mean()
    work["sma200"] = adj.rolling(200, min_periods=200).mean()
    work["n200"] = adj.rolling(200, min_periods=1).count()
    work["sma200_lag20"] = work["sma200"].shift(20)
    work["prior_high_20"] = high.shift(1).rolling(20, min_periods=20).max()
    work["breakout_20d"] = adj > work["prior_high_20"]
    work["prev_bo"] = work["breakout_20d"].shift(1)
    prev_bo = work["prev_bo"].astype("boolean").fillna(False).astype(bool)
    work["fresh_bo20"] = work["breakout_20d"].astype(bool) & ~prev_bo
    work["adv20"] = (raw * vol).rolling(20, min_periods=20).mean()
    work["rs_126d"] = adj / adj.shift(126) - 1.0
    work["stage2"] = (
        (work["n200"] >= 180)
        & (adj > work["sma150"])
        & (adj > work["sma200"])
        & (work["sma200"] > work["sma200_lag20"])
    )
    return work


def iwm_above_200(asof: date, price_dirs: list[Path] | None = None) -> bool | None:
    bars = load_pit_bars("IWM", price_dirs)
    if bars is None or bars.empty:
        return None
    work = bars.loc[bars.index <= pd.Timestamp(asof)]
    if pd.Timestamp(asof) not in work.index or len(work) < 200:
        return None
    sma = float(work["adj_close"].astype(float).rolling(200, min_periods=200).mean().iloc[-1])
    px = float(work["adj_close"].iloc[-1])
    if not np.isfinite(sma) or not np.isfinite(px):
        return None
    return bool(px >= sma)


def load_cik_map() -> dict[str, str]:
    frame = pd.read_parquet(MAP_PATH, columns=["ticker", "cik"])
    out: dict[str, str] = {}
    for row in frame.itertuples(index=False):
        if pd.isna(row.cik) or not str(row.ticker):
            continue
        out[str(row.ticker)] = str(row.cik).replace(".0", "").zfill(10)
    return out


def _scan_ticker(args: tuple[str, str, str, list[str], str | None]) -> list[dict[str, Any]]:
    ticker, start, end, dirs, cik = args
    if not cik:
        return []
    try:
        bars = None
        best_last = None
        best_path = None
        for folder in dirs:
            path = Path(folder) / f"{ticker}.parquet"
            if not path.exists():
                continue
            raw = pd.read_parquet(path)
            cols = {c.lower(): c for c in raw.columns}
            dcol = cols.get("date") or cols.get("session_date")
            if dcol:
                last = pd.to_datetime(raw[dcol]).max()
            elif isinstance(raw.index, pd.DatetimeIndex):
                last = pd.to_datetime(raw.index).max()
            else:
                continue
            if best_last is None or last > best_last:
                best_last = last
                best_path = path
                bars = raw
        if bars is None or best_path is None:
            return []
        cols = {c.lower(): c for c in bars.columns}
        dcol = cols.get("date") or cols.get("session_date")
        if dcol:
            bars[dcol] = pd.to_datetime(bars[dcol]).dt.tz_localize(None)
            bars = bars.set_index(dcol)
        bars = bars[~bars.index.duplicated(keep="last")].sort_index()
        bars.index = pd.to_datetime(bars.index).tz_localize(None).normalize()
        close = bars[cols.get("close", "close")].astype(float)
        adj_col = cols.get("adjusted_close") or cols.get("adj_close")
        adj = bars[adj_col].astype(float) if adj_col else close
        factor = (adj / close).replace([np.inf, -np.inf], np.nan)
        framed = pd.DataFrame(
            {
                "adj_close": adj,
                "adj_high": bars[cols.get("high", "high")].astype(float) * factor,
                "raw_close": close,
                "volume": bars[cols.get("volume", "volume")].astype(float),
            },
            index=bars.index,
        )
        feat = stage2_feature_frame(framed, date.fromisoformat(end))
        feat = feat[(feat.index >= pd.Timestamp(start)) & (feat.index <= pd.Timestamp(end))]
        rows = []
        for ts, row in feat.iterrows():
            if not bool(row["stage2"]) or not bool(row["fresh_bo20"]):
                continue
            raw_close = float(row["raw_close"])
            adv20 = float(row["adv20"]) if pd.notna(row["adv20"]) else float("nan")
            rs = float(row["rs_126d"]) if pd.notna(row["rs_126d"]) else float("nan")
            if not np.isfinite(raw_close) or raw_close < 5.0:
                continue
            if not np.isfinite(adv20) or adv20 < 1_000_000.0:
                continue
            rows.append(
                {
                    "ticker": ticker,
                    "cik": cik,
                    "signal_date": pd.Timestamp(ts).normalize(),
                    "raw_close": raw_close,
                    "adv20": adv20,
                    "rs_126d": rs,
                    "stage2": 1,
                    "fresh_bo20": 1,
                }
            )
        return rows
    except Exception:  # noqa: BLE001
        return []


def scan_stage2_breakouts(
    start: date,
    end: date,
    price_dirs: list[Path] | None = None,
    workers: int | None = None,
    cik_map: dict[str, str] | None = None,
) -> pd.DataFrame:
    dirs = [str(p) for p in (price_dirs or PRICE_DIRS)]
    mapping = cik_map if cik_map is not None else load_cik_map()
    tickers = list_price_tickers(price_dirs)
    jobs = [(t, start.isoformat(), end.isoformat(), dirs, mapping.get(t) or mapping.get(t.upper())) for t in tickers]
    n_workers = workers if workers is not None else min(8, os.cpu_count() or 4)
    rows: list[dict[str, Any]] = []
    if n_workers <= 1 or len(jobs) < 8:
        for job in jobs:
            rows.extend(_scan_ticker(job))
    else:
        with ProcessPoolExecutor(max_workers=n_workers) as pool:
            for item in pool.map(_scan_ticker, jobs, chunksize=16):
                rows.extend(item)
    if not rows:
        return pd.DataFrame(columns=["ticker", "cik", "signal_date", "raw_close", "adv20", "rs_126d", "stage2", "fresh_bo20"])
    return pd.DataFrame(rows)


def build_quality_tables(facts_path: Path = FACTS_PATH) -> tuple[pd.DataFrame, pd.DataFrame]:
    con = duckdb.connect()
    facts = str(facts_path).replace("\\", "/")
    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE unified_facts AS
        SELECT
            LPAD(CAST(cik AS VARCHAR), 10, '0') AS cik,
            concept,
            CAST(prio AS INTEGER) AS prio,
            CAST("end" AS DATE) AS period_end,
            CASE
                WHEN start IS NOT NULL AND LENGTH(TRIM(CAST(start AS VARCHAR))) = 10
                THEN DATE_DIFF('day', CAST(start AS DATE), CAST("end" AS DATE))
                ELSE 0
            END AS dur,
            CAST(val AS DOUBLE) AS val,
            CAST(available_at AS DATE) AS avail_date
        FROM read_parquet('{facts}')
        WHERE val IS NOT NULL AND ISFINITE(val)
        """
    )
    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE annual_flows AS
        SELECT cik, concept, period_end, avail_date, val
        FROM (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY cik, concept, period_end ORDER BY prio ASC, avail_date ASC) AS rn
            FROM unified_facts
            WHERE concept IN ('ni', 'cfo', 'gp', 'op_inc', 'capex')
              AND dur BETWEEN 320 AND 410
        ) WHERE rn = 1;

        CREATE OR REPLACE TEMP TABLE qtr_flows AS
        SELECT cik, concept, period_end, avail_date, val
        FROM (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY cik, concept, period_end ORDER BY prio ASC, avail_date ASC) AS rn
            FROM unified_facts
            WHERE concept IN ('ni', 'cfo', 'gp', 'op_inc', 'capex')
              AND dur BETWEEN 65 AND 120
        ) WHERE rn = 1;

        CREATE OR REPLACE TEMP TABLE qtr_ttm AS
        SELECT
            cik, concept, period_end,
            MAX(avail_date) OVER w4 AS avail_date,
            SUM(val) OVER w4 AS val,
            COUNT(*) OVER w4 AS n_q,
            DATE_DIFF('day', MIN(period_end) OVER w4, period_end) AS span_days
        FROM qtr_flows
        WINDOW w4 AS (PARTITION BY cik, concept ORDER BY period_end ROWS BETWEEN 3 PRECEDING AND CURRENT ROW);

        CREATE OR REPLACE TEMP TABLE pit_ttm_all AS
        SELECT cik, concept, period_end, avail_date, val, 1 AS src_prio
        FROM qtr_ttm
        WHERE n_q = 4 AND span_days BETWEEN 240 AND 320
        UNION ALL
        SELECT cik, concept, period_end, avail_date, val, 2 AS src_prio
        FROM annual_flows;

        CREATE OR REPLACE TEMP TABLE pit_stocks_all AS
        SELECT cik, concept, period_end, avail_date, val
        FROM (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY cik, concept, period_end ORDER BY prio ASC, avail_date ASC) AS rn
            FROM unified_facts
            WHERE concept IN ('assets', 'shares')
              AND (dur <= 15 OR dur IS NULL)
              AND val > 0
        ) WHERE rn = 1;

        CREATE OR REPLACE TEMP TABLE pit_ttm_latest AS
        SELECT cik, concept, avail_date, period_end, val
        FROM (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY cik, concept, avail_date ORDER BY period_end DESC, src_prio ASC) AS rn
            FROM pit_ttm_all
        ) WHERE rn = 1;

        CREATE OR REPLACE TEMP TABLE pit_stocks_yoy AS
        SELECT
            c.cik, c.concept, c.period_end, c.avail_date, c.val,
            p.val AS val_lag1y
        FROM (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY cik, concept, avail_date ORDER BY period_end DESC) AS rn
            FROM pit_stocks_all
        ) c
        LEFT JOIN LATERAL (
            SELECT val FROM pit_stocks_all p
            WHERE p.cik = c.cik AND p.concept = c.concept
              AND p.avail_date <= c.avail_date
              AND p.period_end BETWEEN c.period_end - INTERVAL 420 DAY AND c.period_end - INTERVAL 300 DAY
            ORDER BY p.period_end DESC
            LIMIT 1
        ) p ON TRUE
        WHERE c.rn = 1;
        """
    )
    ttm = con.execute("SELECT cik, concept, avail_date, period_end, val FROM pit_ttm_latest").df()
    stk = con.execute("SELECT cik, concept, avail_date, period_end, val, val_lag1y FROM pit_stocks_yoy").df()
    return ttm, stk


def _as_ns(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series).astype("datetime64[ns]")


def _asof_concept(base: pd.DataFrame, src: pd.DataFrame, concept: str, cols: list[str]) -> pd.DataFrame:
    sub = src[src["concept"] == concept][["cik", "avail_date"] + cols].copy()
    sub["avail_date"] = _as_ns(sub["avail_date"])
    sub = sub.dropna(subset=["avail_date"]).sort_values("avail_date")
    sub = sub.drop_duplicates(subset=["cik", "avail_date"], keep="last")
    sub = sub.rename(columns={c: f"{concept}_{c}" for c in cols})
    return pd.merge_asof(
        base,
        sub,
        left_on="signal_date",
        right_on="avail_date",
        by="cik",
        direction="backward",
        allow_exact_matches=False,
        tolerance=pd.Timedelta(days=450),
    ).drop(columns=["avail_date"])


def attach_quality_components(
    events: pd.DataFrame,
    ttm: pd.DataFrame,
    stk: pd.DataFrame,
    accr: pd.DataFrame | None = None,
) -> pd.DataFrame:
    if events.empty:
        out = events.copy()
        for col in QUALITY_COLS:
            out[col] = np.nan
        return out
    g = events.copy()
    g["signal_date"] = _as_ns(g["signal_date"])
    g["cik"] = g["cik"].astype(str).str.zfill(10)
    g = g.sort_values("signal_date").reset_index(drop=True)
    for concept in ["ni", "cfo", "gp", "op_inc", "capex"]:
        g = _asof_concept(g, ttm, concept, ["val"])
    for concept in ["assets", "shares"]:
        g = _asof_concept(g, stk, concept, ["val", "val_lag1y"])
    if accr is None and ACCR_PATH.exists():
        accr = pd.read_parquet(ACCR_PATH, columns=["cik", "sloan_bs", "avail_date"])
    if accr is not None and not accr.empty:
        ac = accr.copy()
        ac["cik"] = ac["cik"].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(10)
        ac["avail_date"] = _as_ns(ac["avail_date"])
        ac = ac.dropna(subset=["avail_date"]).sort_values("avail_date").drop_duplicates(["cik", "avail_date"], keep="last")
        g = pd.merge_asof(
            g,
            ac[["cik", "avail_date", "sloan_bs"]],
            left_on="signal_date",
            right_on="avail_date",
            by="cik",
            direction="backward",
            allow_exact_matches=False,
            tolerance=pd.Timedelta(days=450),
        ).drop(columns=["avail_date"])
    else:
        g["sloan_bs"] = np.nan
    assets = g["assets_val"].where(g["assets_val"] > 0)
    shares = g["shares_val"].where(g["shares_val"] > 0)
    capex_abs = g["capex_val"].abs()
    cf_accr = (g["ni_val"] - g["cfo_val"]) / assets
    g["f_gross_profitability"] = g["gp_val"] / assets
    g["f_operating_profitability"] = g["op_inc_val"] / assets
    g["f_cash_flow_quality"] = (g["cfo_val"] - capex_abs.fillna(0.0)) / assets
    g["f_accruals"] = -1.0 * g["sloan_bs"].fillna(cf_accr)
    sh_gr = (shares / g["shares_val_lag1y"].where(g["shares_val_lag1y"] > 0)) - 1.0
    g["f_share_dilution"] = -1.0 * sh_gr.clip(-0.5, 2.0)
    return g


def session_window(asof: date, n: int, price_dirs: list[Path] | None = None) -> list[date]:
    spy = load_pit_bars("SPY", price_dirs)
    if spy is None or spy.empty:
        raise RuntimeError("SPY bars unavailable")
    sessions = [pd.Timestamp(x).date() for x in spy.index if pd.Timestamp(x).date() <= asof]
    if not sessions or sessions[-1] != asof:
        raise RuntimeError("SPY missing as-of bar")
    return sessions[-n:]


def _stamp(now: datetime) -> str:
    return now.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _clip_bars(df: pd.DataFrame | None, asof: date) -> pd.DataFrame | None:
    if df is None:
        return None
    clipped = df.loc[df.index <= pd.Timestamp(asof)]
    return clipped


def _clip_events(events: pd.DataFrame, asof: date, start: date | None = None) -> pd.DataFrame:
    if events.empty:
        return events
    out = events.copy()
    out["signal_date"] = pd.to_datetime(out["signal_date"])
    mask = out["signal_date"] <= pd.Timestamp(asof)
    if start is not None:
        mask = mask & (out["signal_date"] >= pd.Timestamp(start))
    return out.loc[mask].copy()


def facts_snapshot_date(facts_path: Path = FACTS_PATH, meta_path: Path = FACTS_META) -> date | None:
    """Latest PIT facts date from the live cache only. Missing cache is not masked by zip mtime."""
    if not facts_path.exists():
        return None
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            raw = meta.get("available_at_max") or meta.get("filed_max")
            if raw:
                return pd.Timestamp(raw).date()
        except (OSError, json.JSONDecodeError, ValueError):
            pass
    if facts_path.exists():
        frame = pd.read_parquet(facts_path, columns=["available_at"])
        latest = pd.to_datetime(frame["available_at"], errors="coerce").max()
        if pd.notna(latest):
            return pd.Timestamp(latest).date()
    return None


def ml4t_fundamentals_snapshot_date(fund_path: Path = ML4T_FUND_PATH) -> date | None:
    if not fund_path.exists():
        return None
    try:
        frame = pd.read_parquet(fund_path, columns=["decision_date"])
    except Exception:  # noqa: BLE001
        return None
    latest = pd.to_datetime(frame["decision_date"], errors="coerce").max()
    if pd.isna(latest):
        return None
    return pd.Timestamp(latest).date()


def _age_payload(asof: date, snap: date | None) -> dict[str, Any]:
    age = None if snap is None else (asof - snap).days
    stale = snap is None or (age is not None and age > SNAPSHOT_MAX_AGE_DAYS)
    return {
        "snapshot_date": None if snap is None else snap.isoformat(),
        "age_days": age,
        "missing": snap is None,
        "stale": stale,
    }


def check_sec_snapshot_age(
    asof: date | None = None,
    dry_run: bool = False,
    log_dir: Path = LOG_DIR,
    now: datetime | None = None,
    facts_path: Path = FACTS_PATH,
    meta_path: Path = FACTS_META,
    ml4t_fund_path: Path = ML4T_FUND_PATH,
) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    asof = asof or last_completed_session(now)
    pit = _age_payload(asof, facts_snapshot_date(facts_path, meta_path))
    ml4t = _age_payload(asof, ml4t_fundamentals_snapshot_date(ml4t_fund_path))
    stale = bool(pit["stale"] or ml4t["stale"])
    payload = {
        "ok": not stale,
        "check": "sec_fundamentals_snapshot_age",
        "asof": asof.isoformat(),
        "asof_clock": "last_completed_session",
        "snapshot_date": pit["snapshot_date"],
        "age_days": pit["age_days"],
        "max_age_days": SNAPSHOT_MAX_AGE_DAYS,
        "stale": stale,
        "pit_cache": pit,
        "ml4t_fundamentals": ml4t,
        "places_order": False,
        "dry_run": dry_run,
        "wrote_log": False,
    }
    line = (
        f"{utc_now_iso()} SEC_SNAPSHOT_AGE asof={payload['asof']} clock=last_completed_session "
        f"pit_snapshot={pit['snapshot_date']} pit_age_days={pit['age_days']} pit_missing={pit['missing']} "
        f"ml4t_snapshot={ml4t['snapshot_date']} ml4t_age_days={ml4t['age_days']} ml4t_missing={ml4t['missing']} "
        f"max={SNAPSHOT_MAX_AGE_DAYS} stale={stale}"
    )
    print(line, flush=True)
    if dry_run:
        return payload
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / "sec_fundamentals_snapshot.log"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
    payload["wrote_log"] = True
    payload["log_path"] = str(path)
    return payload


def _recorded_mtime(meta: dict[str, Any], unix_key: str, iso_key: str) -> float | None:
    raw_unix = meta.get(unix_key)
    if raw_unix is not None:
        try:
            return float(raw_unix)
        except (TypeError, ValueError):
            pass
    raw_iso = meta.get(iso_key)
    if raw_iso:
        try:
            return datetime.fromisoformat(str(raw_iso).replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None
    return None


def facts_cache_needs_rebuild(
    facts_path: Path = FACTS_PATH,
    meta_path: Path = FACTS_META,
    zip_path: Path = ZIP_PATH,
    acc_path: Path = ACC_PATH,
) -> bool:
    if not facts_path.exists() or not meta_path.exists():
        return True
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return True
    recorded_zip = _recorded_mtime(meta, "source_zip_mtime", "source_zip_mtime_utc")
    recorded_acc = _recorded_mtime(meta, "source_acceptance_mtime", "source_acceptance_mtime_utc")
    zip_newer = zip_path.exists() and (
        recorded_zip is None or zip_path.stat().st_mtime > recorded_zip + MTIME_SLACK_S
    )
    acc_newer = acc_path.exists() and (
        recorded_acc is None or acc_path.stat().st_mtime > recorded_acc + MTIME_SLACK_S
    )
    return bool(zip_newer or acc_newer)


def maybe_refresh_pit_facts(
    dry_run: bool = False,
    facts_path: Path = FACTS_PATH,
    meta_path: Path = FACTS_META,
    zip_path: Path = ZIP_PATH,
    acc_path: Path = ACC_PATH,
    map_path: Path = MAP_PATH,
    extractor=None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "ok": True,
        "rebuilt": False,
        "needed": False,
        "dry_run": dry_run,
        "wrote": False,
        "places_order": False,
    }
    if dry_run:
        payload["skipped"] = "dry_run"
        return payload
    needed = facts_cache_needs_rebuild(facts_path, meta_path, zip_path, acc_path)
    payload["needed"] = needed
    if not needed:
        return payload
    extract = extractor or extract_recent_facts
    try:
        meta = extract(
            zip_path=zip_path,
            acc_path=acc_path,
            map_path=map_path,
            out_path=facts_path,
            meta_path=meta_path,
        )
        payload["rebuilt"] = True
        payload["wrote"] = True
        payload["meta"] = meta
        return payload
    except Exception as exc:  # noqa: BLE001
        payload["ok"] = False
        payload["error"] = f"{type(exc).__name__}: {exc}"
        payload["cache_present"] = facts_path.exists()
        return payload


def prepare_pit_price_universe(
    asof: date,
    dry_run: bool = False,
    price_dirs: list[Path] | None = None,
    live_override: pd.DataFrame | None = None,
    skip_refresh_wait: bool | None = None,
    refresh_query=None,
    ml4t_refresh_wait: dict[str, Any] | None = None,
) -> dict[str, Any]:
    wait_needed = skip_refresh_wait is False or (
        skip_refresh_wait is None and not dry_run and price_dirs is None and live_override is None
    )
    payload: dict[str, Any] = {
        "ok": True,
        "status": "OK",
        "reason": None,
        "wait_needed": wait_needed,
        "refresh_wait": None,
        "coverage": None,
        "skipped_second_wait": False,
    }
    if not wait_needed:
        return payload
    prior = ml4t_refresh_wait or {}
    if prior.get("timed_out"):
        payload.update(
            {
                "ok": False,
                "status": "DATA_BLOCKED",
                "reason": "refresh_still_running_after_wait",
                "skipped_second_wait": True,
                "refresh_wait": prior,
            }
        )
        return payload
    if prior:
        payload["refresh_wait"] = prior
        payload["skipped_second_wait"] = True
    else:
        wait_info = wait_for_refresh(query=refresh_query)
        payload["refresh_wait"] = wait_info
        if wait_info.get("timed_out"):
            payload.update(
                {
                    "ok": False,
                    "status": "DATA_BLOCKED",
                    "reason": "refresh_still_running_after_wait",
                }
            )
            return payload
    clear_pit_bar_cache()
    if live_override is None:
        coverage = universe_coverage(asof, price_dirs=price_dirs)
        payload["coverage"] = coverage
        if coverage.get("blocked"):
            payload.update(
                {
                    "ok": False,
                    "status": "DATA_BLOCKED",
                    "reason": coverage.get("reason") or "partial_universe_missing_asof_bar",
                }
            )
    return payload


def _require_inputs(asof: date, price_dirs: list[Path] | None, facts_path: Path) -> str | None:
    for ticker in ("SPY", "IWM", "RSP"):
        bars = load_pit_bars(ticker, price_dirs)
        if bars is None or pd.Timestamp(asof) not in bars.index:
            return f"{ticker.lower()}_missing_asof_bar"
    if not facts_path.exists():
        return "sec_facts_cache_missing"
    if not MAP_PATH.exists():
        return "ticker_cik_map_missing"
    snap = facts_snapshot_date(facts_path)
    if snap is None:
        return "sec_facts_snapshot_unknown"
    return None


def build_reference_events(
    asof: date,
    price_dirs: list[Path] | None = None,
    workers: int | None = None,
    facts_path: Path = FACTS_PATH,
    ref_path: Path = REF_PATH,
    write_cache: bool = True,
    live_override: pd.DataFrame | None = None,
) -> pd.DataFrame:
    sessions = session_window(asof, WINDOW_SESSIONS, price_dirs)
    start = sessions[0]
    if live_override is not None:
        events = live_override.copy()
        events["signal_date"] = pd.to_datetime(events["signal_date"])
        return _clip_events(events, asof)
    cached = None
    if ref_path.exists():
        cached = pd.read_parquet(ref_path)
        cached["signal_date"] = pd.to_datetime(cached["signal_date"])
        cached = _clip_events(cached, asof)
    cover_path = ref_path.with_name(ref_path.stem + "_coverage.json")
    covered: set[date] = set()
    if cover_path.exists():
        try:
            covered = {date.fromisoformat(x) for x in json.loads(cover_path.read_text(encoding="utf-8")).get("sessions", [])}
        except (OSError, json.JSONDecodeError, ValueError, TypeError):
            covered = set()
    elif cached is not None and not cached.empty:
        covered = {pd.Timestamp(x).date() for x in cached["signal_date"]}
    need_scan_start = start
    if cached is not None and not cached.empty:
        missing = [d for d in sessions if d not in covered]
        if not missing:
            return _clip_events(cached, asof, start=start)
        need_scan_start = min(missing)
    scanned = scan_stage2_breakouts(need_scan_start, asof, price_dirs=price_dirs, workers=workers)
    ttm, stk = build_quality_tables(facts_path)
    fresh = attach_quality_components(scanned, ttm, stk)
    if cached is not None and not cached.empty:
        keep = cached[cached["signal_date"] < pd.Timestamp(need_scan_start)]
        merged = pd.concat([keep, fresh], ignore_index=True)
    else:
        merged = fresh
    merged["signal_date"] = pd.to_datetime(merged["signal_date"])
    merged = _clip_events(merged, asof, start=start).drop_duplicates(["ticker", "signal_date"], keep="last")
    if write_cache:
        ref_path.parent.mkdir(parents=True, exist_ok=True)
        merged.to_parquet(ref_path, index=False)
        scanned_sessions = sorted({d.isoformat() for d in covered if d >= start} | {d.isoformat() for d in sessions if d >= need_scan_start})
        cover_path.write_text(json.dumps({"sessions": scanned_sessions, "asof": asof.isoformat()}, indent=2) + "\n", encoding="utf-8")
    return merged


def rank_live_candidates(events: pd.DataFrame, asof: date, price_dirs: list[Path] | None = None) -> pd.DataFrame:
    sessions = session_window(asof, WINDOW_SESSIONS, price_dirs)
    events = _clip_events(events, asof)
    ranked = pit_quality_ranks(events, sessions, quality_cols=QUALITY_COLS, window_sessions=WINDOW_SESSIONS, stage2_only=True)
    day = ranked[pd.to_datetime(ranked["signal_date"]).dt.date == asof].copy()
    return day


def select_picks(
    day: pd.DataFrame,
    held: list[dict[str, Any]],
    asof: date,
    iwm_ok: bool,
) -> list[dict[str, Any]]:
    if not iwm_ok or day.empty:
        return []
    cands = day[day["fund_quality_pct_pit"] >= QUALITY_MIN].copy()
    filled = fill_slots(cands, held, asof, max_slots=5)
    held_tickers = {h["ticker"] for h in held if date.fromisoformat(str(h["exit_session"])) > asof}
    picks = []
    rank = 1
    for item in filled:
        if item["ticker"] in held_tickers:
            continue
        row = cands[cands["ticker"] == item["ticker"]]
        if row.empty:
            continue
        rec = row.iloc[0]
        picks.append(
            {
                "ticker": item["ticker"],
                "rank": rank,
                "rs_126d": float(rec["rs_126d"]) if pd.notna(rec["rs_126d"]) else None,
                "fund_quality_pct_pit": float(rec["fund_quality_pct_pit"]),
            }
        )
        rank += 1
    return picks


def _held_from_rows(rows: list[dict[str, Any]], asof: date) -> list[dict[str, Any]]:
    outcomes = {r["pick_id"]: r for r in rows if r.get("record_type") == "holdqual_pit_outcome"}
    held = []
    for pick in rows:
        if pick.get("record_type") != "holdqual_pit_pick":
            continue
        pick_id = pick["pick_id"]
        outcome = outcomes.get(pick_id)
        if outcome is None:
            held.append({"ticker": pick["ticker"], "exit_session": "9999-12-31", "pick_id": pick_id})
            continue
        exit_session = str(outcome.get("exit_session"))
        if date.fromisoformat(exit_session) > asof:
            held.append({"ticker": pick["ticker"], "exit_session": exit_session, "pick_id": pick_id})
    return held


def _px(df: pd.DataFrame, session: date, col: str) -> float | None:
    ts = pd.Timestamp(session)
    if ts not in df.index:
        return None
    val = df.at[ts, col]
    if val is None or not np.isfinite(val) or float(val) <= 0:
        return None
    return float(val)


def resolve_holdqual_pit_rows(
    ledger: Ledger,
    rows: list[dict[str, Any]],
    now: datetime,
    price_dirs: list[Path] | None = None,
    cache_dir: Path | None = None,
    dividend_fetcher=None,
    delist_lookup=None,
) -> dict[str, int]:
    added_entry = 0
    added_outcome = 0
    pending = 0
    picks = [r for r in rows if r.get("record_type") == "holdqual_pit_pick"]
    asof_now = last_completed_session(now)
    spy = _clip_bars(load_pit_bars("SPY", price_dirs), asof_now)
    iwm = _clip_bars(load_pit_bars("IWM", price_dirs), asof_now)
    rsp = _clip_bars(load_pit_bars("RSP", price_dirs), asof_now)
    for pick in picks:
        pick_id = pick["pick_id"]
        ticker = str(pick["ticker"])
        generated = datetime.fromisoformat(str(pick["generated_at"]).replace("Z", "+00:00"))
        entry_session = date.fromisoformat(str(pick["entry_session"]))
        df = _clip_bars(load_pit_bars(ticker, price_dirs), asof_now)
        if df is not None and df.empty:
            df = None
        existing_entry = any(r.get("record_type") == "holdqual_pit_entry" and r.get("pick_id") == pick_id for r in rows)
        if not existing_entry:
            if now < session_open_utc(entry_session) or generated >= session_open_utc(entry_session):
                pending += 1
                continue
            if df is None:
                pending += 1
                continue
            entry_px = _px(df, entry_session, "open")
            if entry_px is None:
                pending += 1
                continue
            saved = append_unique(
                ledger,
                rows,
                {
                    "record_type": "holdqual_pit_entry",
                    "pick_id": pick_id,
                    "source": SOURCE,
                    "ticker": ticker,
                    "entry_session": entry_session.isoformat(),
                    "entry_price": entry_px,
                    "entry_price_field": "split_adjusted_open",
                    "logged_at": utc_now_iso(),
                },
                ("pick_id",),
            )
            if saved is not None:
                added_entry += 1
        if any(r.get("record_type") == "holdqual_pit_outcome" and r.get("pick_id") == pick_id for r in rows):
            continue
        if df is None:
            pending += 1
            continue
        sim_bars = pd.DataFrame(
            {"open": df["open"], "high": df["high"], "low": df["low"], "close": df["close"]},
            index=df.index,
        )
        sim = simulate_hold_stop(sim_bars, entry_session, hold_sessions=60, stop_pct=0.12)
        if sim.get("status") != "exited":
            last_bar = df.index.max().date()
            spy_last = None if spy is None or spy.empty else spy.index.max().date()
            evidence = confirmed_delisting(
                ticker,
                last_bar,
                asof_now,
                spy_last,
                evidence_override=None if delist_lookup is None else delist_lookup(ticker, last_bar, asof_now, spy_last),
            )
            planned = add_sessions(entry_session, 60)
            if last_bar < planned and evidence.get("confirmed"):
                exit_px = _px(df, last_bar, "close")
                sim = {
                    "status": "exited",
                    "exit_price": exit_px,
                    "exit_session": last_bar.isoformat(),
                    "reason": "delist",
                }
            else:
                pending += 1
                continue
        exit_session = date.fromisoformat(str(sim["exit_session"]))
        if exit_session > asof_now:
            pending += 1
            continue
        entry_px = _px(df, entry_session, "open")
        exit_px = float(sim["exit_price"]) if sim.get("exit_price") is not None else None
        # Re-read from the current series so split rewrites cannot mix bases.
        if sim.get("reason") == "time":
            exit_px = _px(df, exit_session, "close")
        elif sim.get("reason") == "gap_stop":
            exit_px = _px(df, exit_session, "open")
        elif sim.get("reason") == "stop":
            stop_px = None if entry_px is None else entry_px * 0.88
            if exit_session == entry_session:
                exit_px = None if entry_px is None or stop_px is None else min(entry_px, stop_px)
            else:
                exit_px = stop_px
        if entry_px is None or exit_px is None:
            pending += 1
            continue
        try:
            stock_events = load_events(
                ticker,
                entry_session,
                exit_session,
                cache_dir=cache_dir,
                fetcher=dividend_fetcher,
                use_cache=cache_dir is not None or dividend_fetcher is None,
            )
            check_split_compatibility(df, stock_events, entry_session, exit_session)
            stock_divs = entitled_dividends(stock_events, entry_session, exit_session, asof=asof_now)
            bench_payload = {}
            for name, bdf in (("SPY", spy), ("IWM", iwm), ("RSP", rsp)):
                if bdf is None:
                    raise DividendDataError(f"missing_benchmark_bars:{name}")
                b_entry = _px(bdf, entry_session, "open")
                b_exit = _px(bdf, exit_session, "open" if sim.get("reason") == "gap_stop" else "close")
                if b_entry is None or b_exit is None:
                    raise DividendDataError(f"missing_benchmark_price:{name}")
                b_events = load_events(
                    name,
                    entry_session,
                    exit_session,
                    cache_dir=cache_dir,
                    fetcher=dividend_fetcher,
                    use_cache=cache_dir is not None or dividend_fetcher is None,
                )
                check_split_compatibility(bdf, b_events, entry_session, exit_session)
                b_divs = entitled_dividends(b_events, entry_session, exit_session, asof=asof_now)
                bench_payload[name] = total_return(b_entry, b_exit, dividend_sum(b_divs))
        except DividendDataError:
            pending += 1
            continue
        div_cash = dividend_sum(stock_divs)
        ret15 = net_total_return(entry_px, exit_px, div_cash, SLIPPAGE)
        ret30 = net_total_return(entry_px, exit_px, div_cash, STRESS_SLIPPAGE)
        saved = append_unique(
            ledger,
            rows,
            {
                "record_type": "holdqual_pit_outcome",
                "pick_id": pick_id,
                "source": SOURCE,
                "ticker": ticker,
                "entry_session": entry_session.isoformat(),
                "exit_session": exit_session.isoformat(),
                "exit_reason": sim.get("reason"),
                "entry_price": entry_px,
                "exit_price": exit_px,
                "dividends_cash": div_cash,
                "ret_gross_total": total_return(entry_px, exit_px, div_cash),
                "ret_net_15bps": ret15,
                "ret_net_30bps": ret30,
                "r_15bps": ret15 / 0.12,
                "spy_ret": bench_payload["SPY"],
                "iwm_ret": bench_payload["IWM"],
                "rsp_ret": bench_payload["RSP"],
                "total_return_convention": CONVENTION,
                "places_order": False,
                "logged_at": utc_now_iso(),
            },
            ("pick_id",),
        )
        if saved is not None:
            added_outcome += 1
    return {"entries_added": added_entry, "outcomes_added": added_outcome, "pending": pending}


def generate_picks(
    asof: date,
    rows: list[dict[str, Any]] | None = None,
    price_dirs: list[Path] | None = None,
    workers: int | None = None,
    live_override: pd.DataFrame | None = None,
    facts_path: Path = FACTS_PATH,
    ref_path: Path = REF_PATH,
    write_cache: bool = True,
) -> dict[str, Any]:
    blocked = _require_inputs(asof, price_dirs, facts_path) if live_override is None else None
    if live_override is None:
        spy = load_pit_bars("SPY", price_dirs)
        if spy is None or pd.Timestamp(asof) not in spy.index:
            blocked = blocked or "spy_missing_asof_bar"
    if blocked:
        return {"ok": False, "status": "DATA_BLOCKED", "reason": blocked, "picks": []}
    if live_override is not None and "iwm_ok" in live_override.columns:
        iwm_ok = bool(live_override["iwm_ok"].iloc[0])
    elif live_override is not None:
        iwm_ok = True
    else:
        iwm_ok = iwm_above_200(asof, price_dirs)
    if iwm_ok is None:
        return {"ok": False, "status": "DATA_BLOCKED", "reason": "iwm_regime_unavailable", "picks": []}
    try:
        events = build_reference_events(
            asof,
            price_dirs=price_dirs,
            workers=workers,
            facts_path=facts_path,
            ref_path=ref_path,
            write_cache=write_cache,
            live_override=live_override,
        )
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "status": "DATA_BLOCKED", "reason": f"{type(exc).__name__}: {exc}", "picks": []}
    if events.empty:
        day = events
    elif live_override is not None:
        sessions = sorted({pd.Timestamp(x).normalize() for x in events["signal_date"]})
        ranked = pit_quality_ranks(events, sessions, window_sessions=WINDOW_SESSIONS, stage2_only=True)
        day = ranked[pd.to_datetime(ranked["signal_date"]).dt.date == asof].copy()
    else:
        day = rank_live_candidates(events, asof, price_dirs=price_dirs)
    held = _held_from_rows(rows or [], asof)
    picks = select_picks(day if day is not None else pd.DataFrame(), held, asof, bool(iwm_ok))
    return {
        "ok": True,
        "status": "OK",
        "reason": None,
        "picks": picks,
        "iwm_above_200": bool(iwm_ok),
        "reference_n": len(events),
        "day_n": len(day) if day is not None else 0,
    }


def _record_pit_blocked(
    ledger: Ledger,
    rows: list[dict[str, Any]],
    asof: date,
    reason: str | None,
    config_hash: str | None,
) -> None:
    append_unique(
        ledger,
        rows,
        {
            "record_type": "holdqual_pit_blocked",
            "source": SOURCE,
            "arm": ARM,
            "status": "DATA_BLOCKED",
            "reason": reason,
            "signal_session": asof.isoformat(),
            "config_hash": config_hash,
            "logged_at": utc_now_iso(),
        },
        ("signal_session", "status"),
    )


def run_holdqual_pit(
    ledger_path: Path,
    now: datetime | None = None,
    dry_run: bool = False,
    price_dirs: list[Path] | None = None,
    workers: int | None = None,
    live_override: pd.DataFrame | None = None,
    facts_path: Path | None = None,
    ref_path: Path | None = None,
    cache_dir: Path | None = None,
    dividend_fetcher=None,
    delist_lookup=None,
    config_hash: str | None = None,
    now_explicit: bool = True,
    skip_refresh_wait: bool | None = None,
    refresh_query=None,
    ml4t_refresh_wait: dict[str, Any] | None = None,
    facts_extractor=None,
) -> dict[str, Any]:
    now_was_explicit = False if now is None else bool(now_explicit)
    now = now or datetime.now(timezone.utc)
    asof = last_completed_session(now)
    generated_at = _stamp(now)
    entry_session = decision_session_for(now if now.tzinfo else now.replace(tzinfo=timezone.utc))
    facts_path = facts_path or FACTS_PATH
    ref_path = ref_path or REF_PATH
    result: dict[str, Any] = {
        "ok": True,
        "lead": ARM,
        "parent": PARENT,
        "status": "OK",
        "reason": None,
        "asof": asof.isoformat(),
        "picks": [],
        "places_order": False,
        "dry_run": dry_run,
        "wrote_ledger": False,
        "entry_session": entry_session.isoformat(),
        "generated_at": generated_at,
        "config_hash": config_hash,
    }
    try:
        cfg = load_pit_config()
        result["lead_sha256"] = cfg.get("lead_sha256") or lead_sha256(cfg)
    except Exception as exc:  # noqa: BLE001
        result.update({"ok": False, "status": "CONFIG_ERROR", "reason": f"{type(exc).__name__}: {exc}"})
        return result

    if dry_run:
        payload = generate_picks(
            asof,
            rows=[],
            price_dirs=price_dirs,
            workers=workers,
            live_override=live_override,
            facts_path=facts_path,
            ref_path=ref_path,
            write_cache=False,
        )
        result.update(payload)
        result["wrote_ledger"] = False
        result["facts_refresh"] = maybe_refresh_pit_facts(dry_run=True, facts_path=facts_path)
        return result

    ledger = Ledger(ledger_path)
    rows = ledger.load_verified()
    resolved = resolve_holdqual_pit_rows(
        ledger,
        rows,
        now,
        price_dirs=price_dirs,
        cache_dir=cache_dir,
        dividend_fetcher=dividend_fetcher,
        delist_lookup=delist_lookup,
    )
    result.update(resolved)
    already = any(
        r.get("record_type") == "holdqual_pit_scan" and r.get("signal_session") == asof.isoformat() for r in rows
    )
    if already:
        scan = next(r for r in rows if r.get("record_type") == "holdqual_pit_scan" and r.get("signal_session") == asof.isoformat())
        stored = scan.get("picks") or []
        for item in stored:
            pick_id = f"holdqual_pit:{asof.isoformat()}:{item['ticker']}"
            append_unique(
                ledger,
                rows,
                {
                    "record_type": "holdqual_pit_pick",
                    "pick_id": pick_id,
                    "source": SOURCE,
                    "arm": ARM,
                    "ticker": item["ticker"],
                    "rank": item.get("rank"),
                    "rs_126d": item.get("rs_126d"),
                    "fund_quality_pct_pit": item.get("fund_quality_pct_pit"),
                    "signal_session": asof.isoformat(),
                    "generated_at": scan.get("generated_at") or generated_at,
                    "entry_session": scan.get("entry_session") or entry_session.isoformat(),
                    "reference_price": None,
                    "places_order": False,
                    "config_hash": config_hash,
                    "logged_at": utc_now_iso(),
                },
                ("pick_id",),
            )
        result["picks"] = stored
        result["status"] = scan.get("status") or "OK"
        result["wrote_ledger"] = True
        return result

    universe = prepare_pit_price_universe(
        asof,
        dry_run=False,
        price_dirs=price_dirs,
        live_override=live_override,
        skip_refresh_wait=skip_refresh_wait,
        refresh_query=refresh_query,
        ml4t_refresh_wait=ml4t_refresh_wait,
    )
    result["refresh_wait"] = universe.get("refresh_wait")
    result["coverage"] = universe.get("coverage")
    result["skipped_second_wait"] = universe.get("skipped_second_wait")
    if not universe.get("ok"):
        result.update({"ok": False, "status": "DATA_BLOCKED", "reason": universe.get("reason"), "picks": []})
        _record_pit_blocked(ledger, rows, asof, universe.get("reason"), config_hash)
        result["wrote_ledger"] = True
        return result

    refresh_facts = facts_extractor is not None or (
        live_override is None and facts_path.resolve() == FACTS_PATH.resolve()
    )
    if refresh_facts:
        facts_refresh = maybe_refresh_pit_facts(
            dry_run=False,
            facts_path=facts_path,
            extractor=facts_extractor,
        )
        result["facts_refresh"] = facts_refresh
        if not facts_refresh.get("ok") and not facts_path.exists():
            reason = facts_refresh.get("error") or "sec_facts_refresh_failed"
            result.update({"ok": False, "status": "DATA_BLOCKED", "reason": reason, "picks": []})
            _record_pit_blocked(ledger, rows, asof, reason, config_hash)
            result["wrote_ledger"] = True
            return result

    payload = generate_picks(
        asof,
        rows=rows,
        price_dirs=price_dirs,
        workers=workers,
        live_override=live_override,
        facts_path=facts_path,
        ref_path=ref_path,
        write_cache=True,
    )
    result.update({k: payload.get(k) for k in ("ok", "status", "reason", "picks", "iwm_above_200", "reference_n", "day_n")})
    if not payload.get("ok"):
        _record_pit_blocked(ledger, rows, asof, payload.get("reason"), config_hash)
        result["wrote_ledger"] = True
        return result

    if not now_was_explicit:
        recorded = datetime.now(timezone.utc)
        generated_at = _stamp(recorded)
        entry_session = decision_session_for(recorded)
        result["generated_at"] = generated_at
        result["entry_session"] = entry_session.isoformat()

    scan_saved = append_unique(
        ledger,
        rows,
        {
            "record_type": "holdqual_pit_scan",
            "source": SOURCE,
            "arm": ARM,
            "signal_session": asof.isoformat(),
            "generated_at": generated_at,
            "entry_session": entry_session.isoformat(),
            "picks": payload.get("picks") or [],
            "iwm_above_200": payload.get("iwm_above_200"),
            "reference_n": payload.get("reference_n"),
            "status": "OK",
            "config_hash": config_hash,
            "places_order": False,
            "logged_at": utc_now_iso(),
        },
        ("signal_session",),
    )
    for item in payload.get("picks") or []:
        pick_id = f"holdqual_pit:{asof.isoformat()}:{item['ticker']}"
        append_unique(
            ledger,
            rows,
            {
                "record_type": "holdqual_pit_pick",
                "pick_id": pick_id,
                "source": SOURCE,
                "arm": ARM,
                "ticker": item["ticker"],
                "rank": item.get("rank"),
                "rs_126d": item.get("rs_126d"),
                "fund_quality_pct_pit": item.get("fund_quality_pct_pit"),
                "signal_session": asof.isoformat(),
                "generated_at": generated_at,
                "entry_session": entry_session.isoformat(),
                "reference_price": None,
                "places_order": False,
                "config_hash": config_hash,
                "logged_at": utc_now_iso(),
            },
            ("pick_id",),
        )
    result["wrote_ledger"] = scan_saved is not None or True
    result["picks"] = payload.get("picks") or []
    return result
