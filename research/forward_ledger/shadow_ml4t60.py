"""PROM-ML4T-06 60-day cross-sectional shadow books. Observation only. Never trades."""

from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from calendar_nyse import add_sessions, decision_session_for, session_open_utc
from ledger import Ledger, utc_now_iso
from shadow_common import (
    PRICE_DIRS,
    SLIPPAGE,
    append_unique,
    clear_bar_cache,
    last_completed_session,
    list_price_tickers,
    net_total_return,
    px_on,
    session_close_utc,
    sha256_file,
    split_bars,
)
from shadow_dividends import (
    CONVENTION,
    DividendDataError,
    check_split_compatibility,
    dividend_sum,
    entitled_dividends,
    load_events,
    total_return,
)
from shadow_features import last_feature_row, load_spy_frame
from shadow_runtime import confirmed_delisting, universe_coverage, wait_for_refresh
from sklearn.linear_model import BayesianRidge, Ridge

BASE_FEATURES = [
    "pct_52w", "mom_12_1", "mom_6_1", "resid_mom_12_1", "resid_mom_6_1",
    "mom_accel", "stage2_ma_slope", "vcp_contraction", "breakout_vol_expansion",
    "breakout_20d", "breakout_55d", "volume_dryup", "above_sma200", "tsmom_beats_spy",
    "log_adv20", "sue_eps", "rev_surprise_seasonal", "sloan_bs", "cf_accr_avg", "hc_si_accr",
    "has_fund_pit", "fresh_earnings_20d",
]
MODELS = ("bayes_60d", "ridge_60d", "lgbm_huber_60d")
SOURCE = "ml4t60_shadow"
FROZEN_PANEL_PATH = Path(r"C:\TB_research\prometheus\out\ml4t_lab\pit_panel_2012_2019.parquet")
PANEL_PATH = FROZEN_PANEL_PATH
FUND_PATH = Path(r"C:\TB_data\xbrl_full\fundamentals_pit_full.parquet")
ACCR_PATH = Path(r"C:\TB_data\xbrl_full\pit_annual_accruals_full.parquet")
SPY_PATH = Path(r"D:\TradingBot\data\eodhd\compact\eod_extra\SPY.parquet")
FROZEN_PANEL_SHA256 = "788ad91cb4af687d1d8686f0759c6b5714a1ab312c2afcf94918974dc1ee86d8"
SLOTS = 5
EXPECTED_PICKS = len(MODELS) * SLOTS

_TRAINED: dict[str, Any] | None = None


def _spy_path(price_dirs: list[Path] | None = None) -> Path:
    for folder in price_dirs or PRICE_DIRS:
        path = folder / "SPY.parquet"
        if path.exists():
            return path
    return SPY_PATH


def _feature_job(args: tuple[str, str, str, list[str]]) -> dict[str, Any] | None:
    ticker, asof, spy_path, dirs = args
    try:
        raw = None
        for folder in dirs:
            path = Path(folder) / f"{ticker}.parquet"
            if path.exists():
                raw = pd.read_parquet(path)
                break
        if raw is None:
            return None
        spy = load_spy_frame(spy_path)
        row = last_feature_row(raw, spy, pd.Timestamp(asof))
        if row is None:
            return None
        row["ticker"] = ticker
        return row
    except Exception:  # noqa: BLE001
        return None


def build_live_universe(
    asof: date,
    price_dirs: list[Path] | None = None,
    workers: int | None = None,
) -> pd.DataFrame:
    dirs = [str(p) for p in (price_dirs or PRICE_DIRS)]
    spy_path = str(_spy_path(price_dirs))
    tickers = list_price_tickers(price_dirs)
    jobs = [(t, asof.isoformat(), spy_path, dirs) for t in tickers]
    n_workers = workers if workers is not None else min(8, os.cpu_count() or 4)
    rows: list[dict[str, Any]] = []
    if n_workers <= 1 or len(jobs) < 8:
        for job in jobs:
            item = _feature_job(job)
            if item is not None:
                rows.append(item)
    else:
        with ProcessPoolExecutor(max_workers=n_workers) as pool:
            for item in pool.map(_feature_job, jobs, chunksize=16):
                if item is not None:
                    rows.append(item)
    if not rows:
        return pd.DataFrame()
    live = pd.DataFrame(rows)
    live = live[
        live["history_ok"]
        & live["raw_close"].notna()
        & (live["raw_close"] >= 5.0)
        & live["adv20"].notna()
        & (live["adv20"] >= 1_000_000.0)
    ].copy()
    live["log_adv20"] = np.log1p(live["adv20"].clip(lower=0))
    live["mom_accel"] = live["mom_6_1"] - 0.5 * live["mom_12_1"]
    return live.reset_index(drop=True)


def _as_ns(values: pd.Series | pd.Index | list[Any]) -> pd.Series:
    """Match 00_build_pit_panel_fast.py datetime64[ns] keys for merge_asof."""
    ts = pd.to_datetime(values)
    if isinstance(ts, pd.DatetimeIndex):
        if ts.tz is not None:
            ts = ts.tz_localize(None)
        return pd.Series(ts.astype("datetime64[ns]"))
    if getattr(ts.dt, "tz", None) is not None:
        ts = ts.dt.tz_localize(None)
    return ts.astype("datetime64[ns]")


def attach_pit_fundamentals(live: pd.DataFrame, asof: date) -> pd.DataFrame:
    """Reproduce 00_build_pit_panel_fast.py: cik10 comes from the as-of fund row."""
    if live.empty:
        return live
    out = live.copy()
    asof_ts = pd.Timestamp(asof).to_datetime64().astype("datetime64[ns]")
    decision_time = pd.Timestamp(session_close_utc(asof)).tz_convert("UTC").tz_localize(None)

    fund_cols = ["ticker", "cik", "decision_date", "eps_actual_sec", "sue_eps", "rev_surprise_seasonal"]
    fund_probe = pd.read_parquet(FUND_PATH)
    # The SEC fundamental files are snapshots. Refuse to score if the snapshot has not
    # captured any new filing for 30 days, rather than silently reusing old filings.
    latest = pd.to_datetime(fund_probe["decision_date"], errors="coerce")
    if getattr(latest.dt, "tz", None) is not None:
        latest = latest.dt.tz_localize(None)
    latest = latest[latest <= pd.Timestamp(asof)].max()
    if pd.isna(latest) or (pd.Timestamp(asof) - latest).days > 30:
        raise RuntimeError(f"fundamental snapshot is stale: latest decision_date={latest}; refresh SEC PIT fundamentals")
    if "available_at" in fund_probe.columns:
        fund_cols.append("available_at")
    fund = fund_probe[fund_cols].copy()
    fund = fund.dropna(subset=["ticker", "decision_date"]).copy()
    fund["f_dt"] = _as_ns(fund["decision_date"])
    fund["cik10"] = fund["cik"].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(10)
    if "available_at" in fund.columns:
        fund["available_ts"] = pd.to_datetime(fund["available_at"], utc=True, errors="coerce").dt.tz_localize(None)
        fund = fund[fund["available_ts"].notna() & (fund["available_ts"] <= decision_time)]
    fund = fund[fund["f_dt"] <= asof_ts]
    fund = fund.sort_values(["f_dt", "ticker"]).drop_duplicates(["ticker", "f_dt"], keep="last")
    out = out.sort_values(["signal_date", "ticker"])
    out["signal_date"] = _as_ns(out["signal_date"])
    merged = pd.merge_asof(
        out.sort_values("signal_date"),
        fund[["ticker", "cik10", "f_dt", "sue_eps", "rev_surprise_seasonal"]].sort_values("f_dt"),
        left_on="signal_date",
        right_on="f_dt",
        by="ticker",
        direction="backward",
    )
    merged["days_since_earnings"] = (merged["signal_date"] - merged["f_dt"]).dt.days
    stale = merged["days_since_earnings"] > 400
    merged.loc[stale, ["sue_eps", "rev_surprise_seasonal"]] = np.nan

    accr = pd.read_parquet(ACCR_PATH, columns=["cik", "sloan_bs", "cf_accr_avg", "hc_si_accr", "avail_date"])
    accr = accr.dropna(subset=["cik", "avail_date"]).copy()
    accr["a_dt"] = _as_ns(accr["avail_date"])
    accr["cik10"] = accr["cik"].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(10)
    accr = accr[accr["a_dt"] <= asof_ts]
    accr = accr.sort_values(["a_dt", "cik10"]).drop_duplicates(["cik10", "a_dt"], keep="last")
    has_cik = merged["cik10"].notna()
    with_cik = pd.merge_asof(
        merged[has_cik].sort_values(["signal_date", "cik10"]),
        accr[["cik10", "a_dt", "sloan_bs", "cf_accr_avg", "hc_si_accr"]].sort_values("a_dt"),
        left_on="signal_date",
        right_on="a_dt",
        by="cik10",
        direction="backward",
    )
    without = merged[~has_cik].copy()
    for col in ["a_dt", "sloan_bs", "cf_accr_avg", "hc_si_accr"]:
        without[col] = np.nan
    merged = pd.concat([with_cik, without], ignore_index=True)
    merged["has_fund_pit"] = merged["sue_eps"].notna().astype(float)
    merged["fresh_earnings_20d"] = (
        (merged["days_since_earnings"] >= 0) & (merged["days_since_earnings"] <= 20)
    ).astype(float)
    return merged


def cs_standardize(df: pd.DataFrame, cols: list[str], date_col: str = "signal_date") -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    work = df.copy()
    for col in cols:
        if work[col].dtype == bool:
            work[col] = work[col].astype(float)
        ranked = work.groupby(date_col)[col].rank(pct=True)
        out[col] = (ranked - 0.5).fillna(0.0) * 2.0
    return out


def verify_panel_hash(panel_path: Path, expected: str | None = None) -> str:
    actual = sha256_file(panel_path)
    frozen = expected or FROZEN_PANEL_SHA256
    using_frozen = panel_path.resolve() == FROZEN_PANEL_PATH.resolve()
    if using_frozen and actual != frozen:
        raise RuntimeError(f"training panel hash mismatch: stored={frozen} computed={actual}")
    return actual


def train_models(panel_path: Path = PANEL_PATH, expected_panel_sha256: str | None = None) -> dict[str, Any]:
    global _TRAINED
    panel_hash = verify_panel_hash(panel_path, expected_panel_sha256)
    if _TRAINED is not None and _TRAINED.get("panel_sha256") == panel_hash:
        return _TRAINED
    panel = pd.read_parquet(panel_path)
    panel["signal_date"] = pd.to_datetime(panel["signal_date"])
    if panel["signal_date"].max() > pd.Timestamp("2019-12-31"):
        raise RuntimeError("training panel extends past 2019-12-31; refusing to train")
    all_dts = sorted(panel["signal_date"].unique())
    dts_60 = all_dts[::3]
    panel = panel[panel["signal_date"].isin(dts_60) & panel["net_60"].notna()].copy().reset_index(drop=True)
    x_df = cs_standardize(panel, BASE_FEATURES)
    y = panel.groupby("signal_date")["net_60"].transform(
        lambda s: (s.clip(s.quantile(0.01), s.quantile(0.99)) - s.mean()) / max(s.std(), 1e-6)
    )
    x_np = x_df.to_numpy(dtype=np.float32)
    y_np = y.to_numpy(dtype=np.float32)
    mask = np.isfinite(y_np)
    x_np = x_np[mask]
    y_np = y_np[mask]
    ridge = Ridge(alpha=500.0).fit(x_np, y_np)
    bayes = BayesianRidge(max_iter=300).fit(x_np, y_np)
    import lightgbm as lgb

    lgbm = lgb.LGBMRegressor(
        objective="huber",
        n_estimators=150,
        learning_rate=0.03,
        max_depth=4,
        num_leaves=15,
        min_child_samples=200,
        subsample=0.8,
        colsample_bytree=0.7,
        reg_lambda=10.0,
        random_state=42,
        n_jobs=12,
        verbose=-1,
    ).fit(x_np, y_np)
    _TRAINED = {
        "panel_sha256": panel_hash,
        "n_train": int(mask.sum()),
        "n_dates": len(dts_60),
        "ridge": ridge,
        "bayes": bayes,
        "lgbm": lgbm,
        "train_end": "2019-12-31",
    }
    return _TRAINED


def score_live(live: pd.DataFrame, models: dict[str, Any]) -> pd.DataFrame:
    scored = live.copy()
    x_df = cs_standardize(scored, BASE_FEATURES)
    x_np = x_df.to_numpy(dtype=np.float32)
    scored["ridge_60d"] = models["ridge"].predict(x_np)
    mu, sd = models["bayes"].predict(x_np, return_std=True)
    scored["bayes_60d"] = mu / np.maximum(sd, 1e-6)
    scored["lgbm_huber_60d"] = models["lgbm"].predict(x_np)
    return scored


def top_slots(scored: pd.DataFrame, model: str, slots: int = 5) -> list[dict[str, Any]]:
    ranked = scored.dropna(subset=[model]).sort_values([model, "ticker"], ascending=[False, True])
    picks = []
    for rank, row in enumerate(ranked.head(slots).itertuples(index=False), 1):
        picks.append(
            {
                "ticker": row.ticker,
                "rank": rank,
                "score": float(getattr(row, model)),
                "raw_close": None if pd.isna(row.raw_close) else float(row.raw_close),
                "adv20": None if pd.isna(row.adv20) else float(row.adv20),
            }
        )
    return picks


def picks_complete(picks: dict[str, Any] | None) -> bool:
    if not isinstance(picks, dict):
        return False
    for model in MODELS:
        items = picks.get(model) or []
        if len(items) != SLOTS:
            return False
        tickers = [str(x.get("ticker")) for x in items]
        if len(set(tickers)) != SLOTS:
            return False
    return True


def schedule_from_rows(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    for row in rows:
        if row.get("record_type") == "ml4t60_schedule":
            return row
    return None


def next_rebalance_session(first_session: date, asof: date, step: int = 60) -> date:
    cursor = first_session
    while cursor < asof:
        cursor = add_sessions(cursor, step)
    return cursor


def planned_rebalance_session(schedule: dict[str, Any] | None, asof: date) -> date | None:
    if schedule is None:
        return asof
    first = date.fromisoformat(str(schedule["first_signal_session"]))
    step = int(schedule.get("rebalance_every_sessions") or 60)
    cursor = first
    last = first
    while cursor <= asof:
        last = cursor
        cursor = add_sessions(cursor, step)
    return last


def generate_picks(
    asof: date,
    price_dirs: list[Path] | None = None,
    panel_path: Path = PANEL_PATH,
    workers: int | None = None,
    live_override: pd.DataFrame | None = None,
    expected_panel_sha256: str | None = None,
) -> dict[str, Any]:
    try:
        if live_override is None:
            coverage = universe_coverage(asof, price_dirs=price_dirs)
            if coverage.get("blocked"):
                return {
                    "ok": False,
                    "status": "DATA_BLOCKED",
                    "reason": coverage.get("reason"),
                    "coverage": coverage,
                    "picks": {},
                }
            live = build_live_universe(asof, price_dirs=price_dirs, workers=workers)
            if live.empty:
                return {"ok": False, "status": "DATA_BLOCKED", "reason": "no_live_universe_rows", "picks": {}}
            live = attach_pit_fundamentals(live, asof)
        else:
            live = live_override.copy()
            if "signal_date" not in live.columns:
                live["signal_date"] = pd.Timestamp(asof)
        models = train_models(panel_path, expected_panel_sha256=expected_panel_sha256)
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "status": "DATA_BLOCKED",
            "reason": f"{type(exc).__name__}: {exc}",
            "picks": {},
        }
    scored = score_live(live, models)
    picks = {model: top_slots(scored, model, SLOTS) for model in MODELS}
    if not picks_complete(picks):
        return {
            "ok": False,
            "status": "DATA_BLOCKED",
            "reason": "incomplete_model_picks",
            "picks": picks,
            "universe_n": len(scored),
        }
    return {
        "ok": True,
        "status": "OK",
        "asof": asof.isoformat(),
        "universe_n": len(scored),
        "train_n": models["n_train"],
        "panel_sha256": models["panel_sha256"],
        "picks": picks,
        "places_order": False,
    }


def _existing(rows: list[dict[str, Any]], record_type: str, **want: Any) -> bool:
    for row in rows:
        if row.get("record_type") != record_type:
            continue
        if all(row.get(k) == v for k, v in want.items()):
            return True
    return False


def _stamp(now: datetime) -> str:
    return now.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _pick_id(model: str, signal_session: date, ticker: str) -> str:
    return f"ml4t60:{model}:{signal_session.isoformat()}:{ticker}"


def _rebalance_complete(rows: list[dict[str, Any]], scheduled_session: str) -> bool:
    reb = None
    for row in rows:
        if row.get("record_type") == "ml4t60_rebalance" and (
            row.get("scheduled_session") == scheduled_session or row.get("signal_session") == scheduled_session
        ):
            reb = row
            break
    if reb is None:
        return False
    signal_session = str(reb.get("signal_session") or scheduled_session)
    wanted = []
    stored = reb.get("picks") or {}
    if picks_complete(stored):
        for model, items in stored.items():
            for item in items:
                wanted.append(_pick_id(model, date.fromisoformat(signal_session), str(item["ticker"])))
    else:
        wanted = [
            str(r.get("pick_id"))
            for r in rows
            if r.get("record_type") == "ml4t60_pick" and r.get("signal_session") == signal_session
        ]
        if len(wanted) < EXPECTED_PICKS:
            return False
    have = {str(r.get("pick_id")) for r in rows if r.get("record_type") == "ml4t60_pick"}
    return all(pid in have for pid in wanted) and len(wanted) >= EXPECTED_PICKS


def _write_picks_from_payload(
    ledger: Ledger,
    rows: list[dict[str, Any]],
    picks: dict[str, Any],
    signal_session: date,
    scheduled_session: date,
    entry_session: date,
    generated_at: str,
    config_hash: str | None,
) -> list[str]:
    appended = []
    for model, items in picks.items():
        for item in items:
            pick_id = _pick_id(model, signal_session, str(item["ticker"]))
            saved = append_unique(
                ledger,
                rows,
                {
                    "record_type": "ml4t60_pick",
                    "pick_id": pick_id,
                    "source": SOURCE,
                    "model": model,
                    "ticker": item["ticker"],
                    "rank": item["rank"],
                    "score": item["score"],
                    "signal_session": signal_session.isoformat(),
                    "scheduled_session": scheduled_session.isoformat(),
                    "entry_session": entry_session.isoformat(),
                    "generated_at": generated_at,
                    "data_as_of": signal_session.isoformat(),
                    "reference_price": None,
                    "config_hash": config_hash,
                    "shadow": True,
                    "logged_at": utc_now_iso(),
                },
                ("pick_id",),
            )
            if saved is not None:
                appended.append(pick_id)
    return appended


def _recover_incomplete_rebalance(
    ledger: Ledger,
    rows: list[dict[str, Any]],
    scheduled_session: str,
) -> list[str]:
    reb = None
    for row in rows:
        if row.get("record_type") == "ml4t60_rebalance" and (
            row.get("scheduled_session") == scheduled_session or row.get("signal_session") == scheduled_session
        ):
            reb = row
            break
    if reb is None or not picks_complete(reb.get("picks") or {}):
        return []
    signal_session = date.fromisoformat(str(reb["signal_session"]))
    scheduled = date.fromisoformat(str(reb.get("scheduled_session") or reb["signal_session"]))
    entry_session = date.fromisoformat(str(reb["entry_session"]))
    return _write_picks_from_payload(
        ledger,
        rows,
        reb["picks"],
        signal_session,
        scheduled,
        entry_session,
        str(reb.get("generated_at")),
        reb.get("config_hash"),
    )


def _events_for(
    ticker: str,
    start: date,
    end: date,
    cache_dir: Path | None,
    fetcher,
) -> dict[str, Any]:
    return load_events(ticker, start, end, cache_dir=cache_dir, fetcher=fetcher)


def resolve_ml4t_rows(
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
    picks = [r for r in rows if r.get("record_type") == "ml4t60_pick"]
    spy = split_bars("SPY", price_dirs)
    iwm = split_bars("IWM", price_dirs)
    rsp = split_bars("RSP", price_dirs)
    asof_now = last_completed_session(now)
    for pick in picks:
        pick_id = pick["pick_id"]
        ticker = str(pick["ticker"])
        generated = datetime.fromisoformat(str(pick["generated_at"]).replace("Z", "+00:00"))
        entry_session = date.fromisoformat(str(pick["entry_session"]))
        df = split_bars(ticker, price_dirs)
        if not _existing(rows, "ml4t60_entry", pick_id=pick_id):
            if now < session_open_utc(entry_session) or generated >= session_open_utc(entry_session):
                pending += 1
                continue
            if df is None:
                pending += 1
                continue
            entry_px = px_on(df, entry_session, "open")
            adj_open = px_on(df, entry_session, "adj_open")
            if entry_px is None:
                last = df.index.max().date() if len(df) else None
                if last is not None and last < entry_session:
                    append_unique(
                        ledger,
                        rows,
                        {
                            "record_type": "ml4t60_entry_pending",
                            "pick_id": pick_id,
                            "source": SOURCE,
                            "ticker": ticker,
                            "entry_session": entry_session.isoformat(),
                            "reason": "missing_entry_open",
                            "last_bar": last.isoformat(),
                            "logged_at": utc_now_iso(),
                        },
                        ("pick_id", "reason"),
                    )
                pending += 1
                continue
            saved = append_unique(
                ledger,
                rows,
                {
                    "record_type": "ml4t60_entry",
                    "pick_id": pick_id,
                    "source": SOURCE,
                    "model": pick.get("model"),
                    "ticker": ticker,
                    "entry_session": entry_session.isoformat(),
                    "entry_price": entry_px,
                    "entry_price_field": "split_adjusted_open",
                    "entry_adjusted_open": adj_open,
                    "logged_at": utc_now_iso(),
                },
                ("pick_id",),
            )
            if saved is not None:
                added_entry += 1
        entry_rows = [r for r in rows if r.get("record_type") == "ml4t60_entry" and r.get("pick_id") == pick_id]
        if not entry_rows:
            continue
        if _existing(rows, "ml4t60_outcome", pick_id=pick_id):
            continue
        planned_exit = add_sessions(entry_session, 60)
        if now < session_open_utc(planned_exit):
            pending += 1
            continue
        if df is None:
            pending += 1
            continue
        # Re-read entry and exit from the same current series so split rewrites cannot mix bases.
        entry_px = px_on(df, entry_session, "open")
        if entry_px is None:
            pending += 1
            continue
        exit_px = px_on(df, planned_exit, "open")
        terminal = False
        exit_session_used = planned_exit
        exit_field = "open"
        if exit_px is None:
            last_ts = df.index.max()
            last_bar = last_ts.date()
            spy_last = None if spy is None or spy.empty else spy.index.max().date()
            evidence = confirmed_delisting(
                ticker,
                last_bar,
                asof_now,
                spy_last,
                evidence_override=None if delist_lookup is None else delist_lookup(ticker, last_bar, asof_now, spy_last),
            )
            if last_bar < planned_exit and evidence.get("confirmed"):
                exit_px = px_on(df, last_bar, "close")
                terminal = True
                exit_session_used = last_bar
                exit_field = "close"
            else:
                pending += 1
                continue
        if exit_px is None:
            pending += 1
            continue
        window_start = entry_session
        window_end = exit_session_used
        try:
            stock_events = _events_for(ticker, window_start, window_end, cache_dir, dividend_fetcher)
            check_split_compatibility(df, stock_events, window_start, window_end)
            stock_divs = entitled_dividends(stock_events, entry_session, exit_session_used, asof=df.index.max().date())
            bench_payload = {}
            for name, bdf in (("SPY", spy), ("IWM", iwm), ("RSP", rsp)):
                if bdf is None:
                    raise DividendDataError(f"missing_benchmark_bars:{name}")
                b_entry = px_on(bdf, entry_session, "open")
                b_exit = px_on(
                    bdf,
                    planned_exit if not terminal else exit_session_used,
                    "open" if not terminal else "close",
                )
                if b_entry is None or b_exit is None:
                    raise DividendDataError(f"missing_benchmark_price:{name}")
                b_events = _events_for(name, window_start, window_end, cache_dir, dividend_fetcher)
                check_split_compatibility(bdf, b_events, window_start, window_end)
                b_divs = entitled_dividends(b_events, entry_session, exit_session_used, asof=bdf.index.max().date())
                bench_payload[name] = {
                    "entry": b_entry,
                    "exit": b_exit,
                    "dividends": dividend_sum(b_divs),
                    "div_events": b_divs,
                    "ret": total_return(b_entry, b_exit, dividend_sum(b_divs)),
                }
        except DividendDataError:
            pending += 1
            continue
        div_cash = dividend_sum(stock_divs)
        ret = net_total_return(entry_px, exit_px, div_cash, SLIPPAGE)
        spy_ret = bench_payload["SPY"]["ret"]
        iwm_ret = bench_payload["IWM"]["ret"]
        rsp_ret = bench_payload["RSP"]["ret"]
        saved = append_unique(
            ledger,
            rows,
            {
                "record_type": "ml4t60_outcome",
                "pick_id": pick_id,
                "source": SOURCE,
                "model": pick.get("model"),
                "ticker": ticker,
                "entry_session": entry_session.isoformat(),
                "exit_session": exit_session_used.isoformat(),
                "planned_exit_session": planned_exit.isoformat(),
                "entry_price": entry_px,
                "exit_price": exit_px,
                "exit_price_field": exit_field,
                "dividends_cash": div_cash,
                "dividend_events": stock_divs,
                "return_basis": "total_return_split_adjusted_open_plus_cash_dividends",
                "total_return_convention": CONVENTION,
                "terminal_mark": terminal,
                "delist_or_halt": terminal,
                "ret_net_15bps": ret,
                "ret_gross_total": total_return(entry_px, exit_px, div_cash),
                "spy_ret": spy_ret,
                "iwm_ret": iwm_ret,
                "rsp_ret": rsp_ret,
                "excess_vs_spy": ret - spy_ret,
                "excess_vs_iwm": ret - iwm_ret,
                "excess_vs_rsp": ret - rsp_ret,
                "cost_bps_side": 15.0,
                "logged_at": utc_now_iso(),
            },
            ("pick_id",),
        )
        if saved is not None:
            added_outcome += 1
    return {"entries_added": added_entry, "outcomes_added": added_outcome, "pending": pending}


def run_ml4t60(
    ledger_path: Path,
    now: datetime | None = None,
    dry_run: bool = False,
    price_dirs: list[Path] | None = None,
    panel_path: Path = PANEL_PATH,
    workers: int | None = None,
    live_override: pd.DataFrame | None = None,
    config_hash: str | None = None,
    expected_panel_sha256: str | None = None,
    now_explicit: bool = True,
    cache_dir: Path | None = None,
    dividend_fetcher=None,
    delist_lookup=None,
    refresh_query=None,
    skip_refresh_wait: bool | None = None,
) -> dict[str, Any]:
    now_was_explicit = now_explicit if now is not None else False
    now = now or datetime.now(timezone.utc)
    asof = last_completed_session(now)
    generated_at = _stamp(now)
    entry_session = decision_session_for(now if now.tzinfo else now.replace(tzinfo=timezone.utc))
    result: dict[str, Any] = {
        "ok": True,
        "lead": "PROM-ML4T-06",
        "status": "OK",
        "reason": None,
        "asof": asof.isoformat(),
        "entry_session": entry_session.isoformat(),
        "picks": {},
        "universe_n": None,
        "places_order": False,
        "dry_run": dry_run,
        "wrote_ledger": False,
        "total_return_convention": CONVENTION,
    }
    panel_hash_expected = expected_panel_sha256 or FROZEN_PANEL_SHA256
    if dry_run:
        picks_payload = generate_picks(
            asof,
            price_dirs=price_dirs,
            panel_path=panel_path,
            workers=workers,
            live_override=live_override,
            expected_panel_sha256=panel_hash_expected,
        )
        result.update(
            {
                "ok": bool(picks_payload.get("ok")),
                "status": picks_payload.get("status"),
                "reason": picks_payload.get("reason"),
                "picks": picks_payload.get("picks") or {},
                "universe_n": picks_payload.get("universe_n"),
                "train_n": picks_payload.get("train_n"),
                "panel_sha256": picks_payload.get("panel_sha256"),
                "coverage": picks_payload.get("coverage"),
            }
        )
        return result

    ledger = Ledger(ledger_path)
    rows = ledger.load_verified()
    resolved_first = resolve_ml4t_rows(
        ledger,
        rows,
        now,
        price_dirs=price_dirs,
        cache_dir=cache_dir,
        dividend_fetcher=dividend_fetcher,
        delist_lookup=delist_lookup,
    )
    schedule = schedule_from_rows(rows)
    appended: list[str] = []
    picks_payload: dict[str, Any] = {"ok": True, "picks": {}, "universe_n": None}

    if schedule is not None and schedule.get("config_hash") and config_hash and schedule.get("config_hash") != config_hash:
        result.update(resolved_first)
        result.update(
            {
                "ok": False,
                "status": "HASH_MISMATCH",
                "reason": "stored_schedule_config_hash_differs",
                "appended": appended,
                "wrote_ledger": True,
                "schedule": schedule,
            }
        )
        return result

    due = planned_rebalance_session(schedule, asof)
    scheduled_key = None if due is None else due.isoformat()
    if scheduled_key:
        recovered = _recover_incomplete_rebalance(ledger, rows, scheduled_key)
        appended.extend(recovered)
    already = bool(scheduled_key) and _rebalance_complete(rows, scheduled_key)
    missed_due = (
        due is not None
        and due < asof
        and not already
        and schedule is not None
    )
    if missed_due:
        append_unique(
            ledger,
            rows,
            {
                "record_type": "ml4t60_rebalance_missed",
                "source": SOURCE,
                "scheduled_session": due.isoformat(),
                "observed_session": asof.isoformat(),
                "reason": "scheduled_rebalance_not_logged_on_session",
                "schedule_unshifted": True,
                "retry": True,
                "logged_at": utc_now_iso(),
            },
            ("scheduled_session",),
        )

    should_rebalance = due is not None and not already
    wait_needed = skip_refresh_wait is False or (
        skip_refresh_wait is None and not dry_run and price_dirs is None and live_override is None
    )
    if should_rebalance and wait_needed:
        wait_info = wait_for_refresh(query=refresh_query)
        result["refresh_wait"] = wait_info
        if wait_info.get("waited_s"):
            clear_bar_cache()
        if wait_info.get("timed_out"):
            picks_payload = {
                "ok": False,
                "status": "DATA_BLOCKED",
                "reason": "refresh_still_running_after_wait",
                "picks": {},
            }
            should_score = False
        else:
            should_score = True
    else:
        should_score = should_rebalance

    if should_rebalance and should_score:
        picks_payload = generate_picks(
            asof,
            price_dirs=price_dirs,
            panel_path=panel_path,
            workers=workers,
            live_override=live_override,
            expected_panel_sha256=panel_hash_expected,
        )
        result["ok"] = bool(picks_payload.get("ok"))
        result["status"] = picks_payload.get("status")
        result["reason"] = picks_payload.get("reason")
        result["picks"] = picks_payload.get("picks") or {}
        result["universe_n"] = picks_payload.get("universe_n")
        result["coverage"] = picks_payload.get("coverage")

    if should_rebalance and picks_payload.get("ok") and picks_complete(picks_payload.get("picks") or {}):
        if not now_was_explicit:
            now = datetime.now(timezone.utc)
            generated_at = _stamp(now)
            entry_session = decision_session_for(now)
            asof = last_completed_session(now)
        if schedule is None:
            saved = append_unique(
                ledger,
                rows,
                {
                    "record_type": "ml4t60_schedule",
                    "source": SOURCE,
                    "first_run_at": generated_at,
                    "first_signal_session": asof.isoformat(),
                    "first_scheduled_session": (due or asof).isoformat(),
                    "next_rebalance_session": add_sessions(asof, 60).isoformat(),
                    "rebalance_every_sessions": 60,
                    "models": list(MODELS),
                    "slots_per_model": SLOTS,
                    "config_hash": config_hash,
                    "schedule_starts_on_first_success": True,
                    "logged_at": utc_now_iso(),
                },
                ("record_type",),
            )
            if saved is not None:
                appended.append("schedule")
            schedule = schedule_from_rows(rows)
        scheduled_session = due or asof
        append_unique(
            ledger,
            rows,
            {
                "record_type": "ml4t60_rebalance",
                "source": SOURCE,
                "signal_session": asof.isoformat(),
                "scheduled_session": scheduled_session.isoformat(),
                "entry_session": entry_session.isoformat(),
                "generated_at": generated_at,
                "universe_n": picks_payload.get("universe_n"),
                "config_hash": config_hash,
                "picks": picks_payload.get("picks"),
                "models": list(MODELS),
                "logged_at": utc_now_iso(),
            },
            ("scheduled_session",),
        )
        appended.extend(
            _write_picks_from_payload(
                ledger,
                rows,
                picks_payload.get("picks") or {},
                asof,
                scheduled_session,
                entry_session,
                generated_at,
                config_hash,
            )
        )
        result["entry_session"] = entry_session.isoformat()
        result["generated_at"] = generated_at
        result["asof"] = asof.isoformat()
    elif should_rebalance and not picks_payload.get("ok"):
        append_unique(
            ledger,
            rows,
            {
                "record_type": "ml4t60_rebalance_blocked",
                "source": SOURCE,
                "signal_session": asof.isoformat(),
                "scheduled_session": (due or asof).isoformat(),
                "reason": picks_payload.get("reason") or "blocked",
                "schedule_unshifted": True,
                "retry_next_session": True,
                "logged_at": utc_now_iso(),
            },
            ("scheduled_session", "signal_session"),
        )
        result["ok"] = False
        result["status"] = picks_payload.get("status") or "DATA_BLOCKED"
        result["reason"] = picks_payload.get("reason")

    resolved_last = resolve_ml4t_rows(
        ledger,
        rows,
        now,
        price_dirs=price_dirs,
        cache_dir=cache_dir,
        dividend_fetcher=dividend_fetcher,
        delist_lookup=delist_lookup,
    )
    result.update(
        {
            "entries_added": int(resolved_first.get("entries_added") or 0) + int(resolved_last.get("entries_added") or 0),
            "outcomes_added": int(resolved_first.get("outcomes_added") or 0) + int(resolved_last.get("outcomes_added") or 0),
            "pending": int(resolved_last.get("pending") or 0),
        }
    )
    result["appended"] = appended
    result["wrote_ledger"] = True
    result["schedule"] = schedule_from_rows(rows)
    return result
