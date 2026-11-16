"""
Sector strength filter: only trade in sectors outperforming SPY (current market climate).

Uses SPDR sector ETFs vs SPY over a configurable lookback. Winning sectors = those
outperforming the market. Ticker sector resolved via yfinance (fallback: block unknown).
"""

from __future__ import annotations

import json
import logging
import statistics
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from config import get_schwab_only_data

# Sector name (from yfinance) -> sector ETF
SECTOR_TO_ETF: dict[str, str] = {
    "technology": "XLK",
    "financial services": "XLF",
    "energy": "XLE",
    "healthcare": "XLV",
    "consumer cyclical": "XLY",  # Consumer Discretionary
    # yfinance's "Consumer Defensive" label is not a base-map hit. Off mode
    # leaves it unresolved; shadow records it and live maps it to XLP.
    "consumer defensives": "XLP",  # Consumer Staples
    "consumer staples": "XLP",
    "basic materials": "XLB",
    "materials": "XLB",
    "industrials": "XLI",
    "utilities": "XLU",
    "communication services": "XLC",
    "real estate": "XLRE",
}

SECTOR_ETFS = list(set(SECTOR_TO_ETF.values()))
LOOKBACK_DAYS = 21  # ~1 month
LOG = logging.getLogger(__name__)
SECTOR_CACHE_FILE = ".sector_map_cache.json"


def _sector_cache_path(skill_dir: Path | None = None) -> Path:
    return (skill_dir or Path(__file__).resolve().parent) / SECTOR_CACHE_FILE


def _load_sector_cache(skill_dir: Path | None = None) -> dict[str, Any]:
    path = _sector_cache_path(skill_dir)
    if not path.exists():
        return {"sector_etf_by_ticker": {}, "unresolved": []}
    try:
        data = json.loads(path.read_text())
        if isinstance(data, dict):
            data.setdefault("sector_etf_by_ticker", {})
            data.setdefault("unresolved", [])
            return data
    except Exception:
        pass
    return {"sector_etf_by_ticker": {}, "unresolved": []}


def _save_sector_cache(data: dict[str, Any], skill_dir: Path | None = None) -> None:
    from _io_utils import atomic_write_json

    atomic_write_json(_sector_cache_path(skill_dir), data, indent=2)


# Unresolved sector lookups (yfinance returned no `info.sector`) used to be
# cached permanently with `mapping[t] = None`. That meant a single yfinance
# brownout would silently disable sector-aware Stage A filtering for that
# ticker forever. We now stamp a timestamp on unresolved entries and re-fetch
# after `_UNRESOLVED_RETRY_HOURS` so transient outages self-heal.
_UNRESOLVED_RETRY_HOURS = 24.0


def _cache_sector_mapping(
    ticker: str,
    sector_etf: str | None,
    skill_dir: Path | None = None,
    *,
    yahoo_sector: str | None = None,
) -> None:
    import time

    data = _load_sector_cache(skill_dir)
    mapping = data.setdefault("sector_etf_by_ticker", {})
    unresolved_meta = data.setdefault("unresolved_meta", {})
    unresolved = set(data.setdefault("unresolved", []))
    t = ticker.upper().strip()
    if sector_etf:
        mapping[t] = sector_etf
        unresolved.discard(t)
        unresolved_meta.pop(t, None)
    else:
        mapping[t] = None
        unresolved.add(t)
        meta: dict[str, Any] = {"timestamp": time.time()}
        # Remember the raw yfinance label so a later shadow/live read can apply
        # the gated Consumer Defensive alias without treating it as the base ETF.
        if yahoo_sector:
            meta["yahoo_sector"] = yahoo_sector.strip().lower()
        unresolved_meta[t] = meta
    data["unresolved"] = sorted(unresolved)
    _save_sector_cache(data, skill_dir)


def _is_unresolved_entry_fresh(ticker: str, skill_dir: Path | None = None) -> bool:
    """Return True when a previously-unresolved ticker shouldn't be retried yet."""
    import time

    data = _load_sector_cache(skill_dir)
    meta = (data.get("unresolved_meta") or {}).get(ticker.upper().strip())
    if not isinstance(meta, dict):
        return False
    ts = float(meta.get("timestamp", 0) or 0)
    if ts <= 0:
        return False
    age_h = (time.time() - ts) / 3600.0
    return age_h <= _UNRESOLVED_RETRY_HOURS


def get_unresolved_sector_symbols(skill_dir: Path | None = None) -> list[str]:
    data = _load_sector_cache(skill_dir)
    unresolved = data.get("unresolved", [])
    return sorted([s for s in unresolved if isinstance(s, str)])


def _bar_date(frame: Any, offset: int = -1) -> str | None:
    """Session date of a daily bar, or None when the index has no date."""
    try:
        raw = frame.index[offset]
        if not isinstance(raw, (date, str)):
            return None
        stamp = pd.Timestamp(raw)
        if pd.isna(stamp):
            return None
        return stamp.date().isoformat()
    except Exception:
        return None


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


_SECTOR_CUTOFFS: ContextVar[dict[str, str | None] | None] = ContextVar("sector_cutoffs", default=None)


@contextmanager
def capture_sector_cutoffs() -> Iterator[dict[str, str | None]]:
    """Collect the last bar date of every symbol used for sector performance."""
    captured: dict[str, str | None] = {}
    token = _SECTOR_CUTOFFS.set(captured)
    try:
        yield captured
    finally:
        _SECTOR_CUTOFFS.reset(token)


def _note_sector_cutoff(symbol: str, frame: Any) -> None:
    captured = _SECTOR_CUTOFFS.get()
    if captured is not None:
        captured[symbol] = _bar_date(frame)


def sector_market_cutoff(captured: dict[str, str | None]) -> str | None:
    """Oldest bar date among the sector inputs. None when any input is undated."""
    days = [day for day in captured.values() if day]
    if not days or len(days) != len(captured):
        return None
    return min(days)


def _fetch_perf_yfinance(symbol: str, days: int) -> float | None:
    """Fallback: get return via yfinance when Schwab fails."""
    if get_schwab_only_data():
        return None
    try:
        import yfinance as yf

        from _io_utils import yfinance_call

        with yfinance_call():
            t = yf.Ticker(symbol)
            df = t.history(period=f"{max(days, 30)}d", auto_adjust=True)
        if df.empty or len(df) < 2:
            return None
        df = df.tail(days + 1)
        if len(df) < 2:
            return None
        start_px = float(df["Close"].iloc[0])
        end_px = float(df["Close"].iloc[-1])
        if start_px <= 0:
            return None
        _note_sector_cutoff(symbol, df)
        return (end_px - start_px) / start_px
    except Exception as e:
        LOG.debug("yfinance fallback for %s: %s", symbol, e)
        return None


def _get_sector_performance(
    auth: Any,
    skill_dir: Path,
) -> dict[str, float]:
    """Fetch return (0-1) for each sector ETF and SPY over lookback. Falls back to yfinance if Schwab fails."""
    import time

    from market_data import get_daily_history

    performance: dict[str, float] = {}
    symbols = SECTOR_ETFS + ["SPY"]
    days = LOOKBACK_DAYS + 5

    for sym in symbols:
        time.sleep(0.15)  # Avoid rate limits
        try:
            df = get_daily_history(sym, days=days, auth=auth, skill_dir=skill_dir)
            if df.empty or len(df) < 2:
                ret = _fetch_perf_yfinance(sym, LOOKBACK_DAYS)
                if ret is not None:
                    performance[sym] = ret
                continue
            df = df.tail(LOOKBACK_DAYS + 1)
            if len(df) < 2:
                continue
            start_px = float(df["close"].iloc[0])
            end_px = float(df["close"].iloc[-1])
            if start_px <= 0:
                continue
            performance[sym] = (end_px - start_px) / start_px
            _note_sector_cutoff(sym, df)
        except Exception as e:
            LOG.warning("Failed to get performance for %s: %s", sym, e)
            ret = _fetch_perf_yfinance(sym, LOOKBACK_DAYS)
            if ret is not None:
                performance[sym] = ret

    return performance


def get_winning_sector_etfs(
    auth: Any,
    skill_dir: Path,
) -> set[str]:
    """Return set of sector ETF symbols that outperformed SPY.

    On data outage we fail **closed** (return an empty set, blocking new
    entries via the sector filter) when ``RISK_FAIL_CLOSED_ON_DATA_OUTAGE=true``
    (the default). Operators can opt back into the legacy "allow all sectors"
    behaviour with ``RISK_FAIL_CLOSED_ON_DATA_OUTAGE=false`` — but that
    means a transient SPY/sector data hiccup silently disables the sector
    rotation filter entirely.
    """
    from notifier import send_alert

    try:
        from config import get_risk_fail_closed_on_data_outage

        fail_closed = bool(get_risk_fail_closed_on_data_outage(skill_dir))
    except Exception:
        fail_closed = True

    perf = _get_sector_performance(auth, skill_dir)
    spy_ret = perf.get("SPY")
    if spy_ret is None:
        # Full yfinance fallback when Schwab returns nothing
        LOG.info("Schwab sector data missing, trying yfinance fallback")
        for sym in SECTOR_ETFS + ["SPY"]:
            if sym not in perf:
                ret = _fetch_perf_yfinance(sym, LOOKBACK_DAYS)
                if ret is not None:
                    perf[sym] = ret
        spy_ret = perf.get("SPY")
    if spy_ret is None:
        if fail_closed:
            send_alert(
                "Sector filter DATA FAILURE: Could not fetch SPY/sector performance (Schwab or yfinance). "
                "Failing closed: blocking ALL sectors (RISK_FAIL_CLOSED_ON_DATA_OUTAGE=true).",
                kind="data_failure",
                env_path=skill_dir / ".env",
            )
            return set()
        send_alert(
            "Sector filter DATA FAILURE: Could not fetch SPY/sector performance (Schwab or yfinance). "
            "Allowing all sectors (RISK_FAIL_CLOSED_ON_DATA_OUTAGE=false; legacy permissive mode).",
            kind="data_failure",
            env_path=skill_dir / ".env",
        )
        return set(SECTOR_ETFS)
    failed = [s for s in (SECTOR_ETFS + ["SPY"]) if s not in perf]
    if failed:
        send_alert(
            f"Sector filter: Failed to fetch data for: {', '.join(failed[:5])}. Using available data.",
            kind="sector_filter_fallback",
            env_path=skill_dir / ".env",
        )
    winning = {etf for etf in SECTOR_ETFS if perf.get(etf, -1) > spy_ret}
    return winning


def cached_ticker_sector_etf(ticker: str, skill_dir: Path | None = None) -> str | None:
    """Sector ETF from the on-disk yfinance cache only.

    Does not call yfinance and does not write the cache. A replay can use a
    mapping recorded by an earlier scan without labeling the name as of today.
    """
    tkr = ticker.upper().strip()
    if tkr in SECTOR_ETFS:
        return tkr
    mapping = _load_sector_cache(skill_dir).get("sector_etf_by_ticker", {})
    if not isinstance(mapping, dict):
        return None
    val = mapping.get(tkr)
    if isinstance(val, str) and val.strip():
        return val.strip().upper()
    return None


def get_ticker_sector_etf(ticker: str, skill_dir: Path | None = None) -> str | None:
    """Resolve ticker to sector ETF (e.g. AAPL -> XLK). Returns None if unknown.

    A successful yfinance resolution is cached forever; a failed resolution is
    cached for at most ``_UNRESOLVED_RETRY_HOURS`` (24h) so transient yfinance
    outages don't permanently disable sector-aware filtering for the ticker.

    With ``SECTOR_MAP_OVERRIDE_MODE=off`` this is the yfinance sector-name map
    only, including leaving yfinance's ``Consumer Defensive`` label unresolved.
    ``shadow`` keeps that ETF and records disagreements. ``live`` may return a
    sponsor-file ETF. The override is not written into the yfinance cache.

    Sponsor membership is a point-in-time classification (the file's as-of
    date), not the sector the stock had on earlier dates.
    """
    base, yahoo_sector = _resolve_ticker_sector_etf_base(ticker, skill_dir)
    from sector_map_overrides import apply_sector_map_override, note_yahoo_sector

    note_yahoo_sector(ticker, yahoo_sector)
    return apply_sector_map_override(ticker, base, skill_dir, yahoo_sector=yahoo_sector)


def _resolve_ticker_sector_etf_base(
    ticker: str, skill_dir: Path | None = None
) -> tuple[str | None, str | None]:
    """Yfinance sector-name lookup. Does not apply sponsor overrides.

    Returns ``(etf, yahoo_sector)``. ``yahoo_sector`` is the lowercased
    yfinance label when this call observed one, including on a fresh
    unresolved cache hit that stored it.
    """
    tkr = ticker.upper().strip()
    # A sector ETF is its own sector proxy; never send it to yfinance `info`
    # (ETFs have no `sector`, so they used to be cached as unresolved forever).
    if tkr in SECTOR_ETFS:
        return tkr, None
    cache = _load_sector_cache(skill_dir)
    mapping = cache.get("sector_etf_by_ticker", {})
    if tkr in mapping:
        val = mapping.get(tkr)
        if isinstance(val, str) and val:
            return val, None
        # Cached unresolved: only honor if the failure is recent.
        if _is_unresolved_entry_fresh(tkr, skill_dir):
            meta = (cache.get("unresolved_meta") or {}).get(tkr) or {}
            sector = meta.get("yahoo_sector") if isinstance(meta, dict) else None
            remembered = sector.strip().lower() if isinstance(sector, str) and sector.strip() else None
            return None, remembered
        # Otherwise fall through and re-attempt the lookup.
    if get_schwab_only_data():
        _cache_sector_mapping(tkr, None, skill_dir)
        return None, None
    try:
        import yfinance as yf

        from _io_utils import yfinance_call

        with yfinance_call():
            t = yf.Ticker(tkr)
            info = t.info
        sector = (info.get("sector") or "").strip().lower()
        if not sector:
            _cache_sector_mapping(tkr, None, skill_dir)
            return None, None
        sector_etf = SECTOR_TO_ETF.get(sector)
        _cache_sector_mapping(
            tkr,
            sector_etf,
            skill_dir,
            yahoo_sector=sector if sector_etf is None else None,
        )
        return sector_etf, sector
    except Exception:
        _cache_sector_mapping(tkr, None, skill_dir)
        return None, None


def get_sector_heatmap(
    auth: Any,
    skill_dir: Path,
) -> dict[str, Any]:
    """
    Build a sector heatmap: each sector ETF's return vs SPY over lookback period.
    Returns dict with 'rows' (list of dicts), 'spy_return', 'winning_count', 'total'.
    """
    perf = _get_sector_performance(auth, skill_dir)
    spy_ret = perf.get("SPY")

    if spy_ret is None:
        for sym in SECTOR_ETFS + ["SPY"]:
            if sym not in perf:
                ret = _fetch_perf_yfinance(sym, LOOKBACK_DAYS)
                if ret is not None:
                    perf[sym] = ret
        spy_ret = perf.get("SPY")

    etf_names = {
        "XLK": "Technology",
        "XLF": "Financials",
        "XLE": "Energy",
        "XLV": "Healthcare",
        "XLY": "Consumer Disc",
        "XLP": "Consumer Staples",
        "XLB": "Materials",
        "XLI": "Industrials",
        "XLU": "Utilities",
        "XLC": "Communication",
        "XLRE": "Real Estate",
    }

    rows: list[dict[str, Any]] = []
    for etf in sorted(set(SECTOR_ETFS)):
        ret = perf.get(etf)
        if ret is None:
            continue
        winning = ret > (spy_ret or 0)
        rows.append(
            {
                "etf": etf,
                "name": etf_names.get(etf, etf),
                "return_pct": round(ret * 100, 2),
                "vs_spy": round((ret - (spy_ret or 0)) * 100, 2),
                "winning": winning,
            }
        )

    rows.sort(key=lambda r: r["return_pct"], reverse=True)
    spy_missing = spy_ret is None
    if spy_missing:
        for row in rows:
            row["winning"] = None
            row["vs_spy"] = None
        winning_count = None
        spy_return = None
    else:
        winning_count = sum(1 for r in rows if r["winning"])
        spy_return = round(float(spy_ret) * 100, 2)

    from data_provenance import operator_provenance

    return {
        "rows": rows,
        "spy_return": spy_return,
        "spy_available": not spy_missing,
        "winning_count": winning_count,
        "total": len(rows),
        "provenance": operator_provenance(
            kind="missing" if spy_missing else "delayed",
            source="sector heatmap (Schwab daily bars, yfinance fallback)",
            as_of=None,
            stale=True if spy_missing else None,
            note=(
                "SPY return was missing. Sector rows keep their own returns, and "
                "winning flags are omitted instead of treating SPY as 0%."
                if spy_missing
                else "21-day return versus SPY from daily closes. Not a live tick. "
                "The route stamps as_of when this payload is served."
            ),
            fallback="yfinance" if spy_missing else None,
        ),
    }


# Calendar-day lookback for SPY regime gate. 200 trading sessions need ~280+
# calendar days; 420 provides headroom for holidays and partial Schwab windows.
_REGIME_SPY_HISTORY_CALENDAR_DAYS = 420
_MIN_REGIME_TRADING_BARS = 200


def _load_regime_spy_history(auth: Any, skill_dir: Path) -> tuple[Any, dict[str, Any]]:
    """Fetch SPY daily bars with enough history for a 200 SMA."""
    from market_data import get_daily_history_with_meta

    df, meta = get_daily_history_with_meta(
        "SPY",
        days=_REGIME_SPY_HISTORY_CALENDAR_DAYS,
        auth=auth,
        skill_dir=skill_dir,
    )
    lineage = {
        "provider": meta.get("provider"),
        "used_fallback": bool(meta.get("used_fallback")),
        "fallback_reason": meta.get("fallback_reason"),
        "bars": int(len(df)),
    }
    if len(df) >= _MIN_REGIME_TRADING_BARS:
        return df, lineage

    # Primary path can still be short when Schwab returns a partial window.
    try:
        import yfinance as yf

        from _io_utils import yfinance_call

        with yfinance_call():
            yf_df = yf.Ticker("SPY").history(period="2y", auto_adjust=True)
        if yf_df is not None and not yf_df.empty:
            df = yf_df.rename(
                columns={
                    "Open": "open",
                    "High": "high",
                    "Low": "low",
                    "Close": "close",
                    "Volume": "volume",
                }
            )
            idx = pd.to_datetime(df.index)
            if getattr(idx, "tz", None) is not None:
                idx = idx.tz_localize(None)
            df.index = idx.normalize()
            df.index.name = "date"
            lineage = {
                "provider": "yfinance",
                "used_fallback": True,
                "fallback_reason": "regime_spy_short_primary_history",
                "bars": int(len(df)),
            }
    except Exception as exc:
        LOG.debug("Regime SPY yfinance fallback skipped: %s", exc)

    return df, lineage


def is_market_regime_bullish(auth: Any, skill_dir: Path) -> tuple[bool, dict[str, Any]]:
    """
    Hard binary regime gate: SPY must be above its 200 SMA.
    Not tunable by design — avoids overfitting.

    On data outage we **fail closed** (treat the regime as bearish and block
    new entries) when ``RISK_FAIL_CLOSED_ON_DATA_OUTAGE=true`` (the default).
    Operators that prefer the legacy permissive behaviour can set the env
    var to ``false`` — but that means any SPY data hiccup silently flips
    the bot into bear-market exposure.

    Returns (is_bullish, context_dict).
    """
    import math

    from stage_analysis import add_indicators

    try:
        from config import get_risk_fail_closed_on_data_outage

        fail_closed = bool(get_risk_fail_closed_on_data_outage(skill_dir))
    except Exception:
        fail_closed = True

    ctx: dict[str, Any] = {
        "spy_price": None,
        "spy_sma_200": None,
        "bullish": False,
        "fail_closed_mode": fail_closed,
        "data_unavailable": False,
        "regime_history_bars": 0,
        "regime_history_provider": None,
    }
    try:
        df, lineage = _load_regime_spy_history(auth, skill_dir)
        retrieved_at = _utc_iso()
        ctx["regime_history_bars"] = lineage.get("bars")
        ctx["regime_history_provider"] = lineage.get("provider")
        if df.empty or len(df) < _MIN_REGIME_TRADING_BARS:
            ctx["data_unavailable"] = True
            if fail_closed:
                LOG.error(
                    "Regime check: insufficient SPY data (%d bars). RISK_FAIL_CLOSED_ON_DATA_OUTAGE=true; blocking scan (data unavailable, not confirmed bear regime).",
                    len(df),
                )
                ctx["bullish"] = False
                return False, ctx
            LOG.warning(
                "Regime check: insufficient SPY data (%d bars). RISK_FAIL_CLOSED_ON_DATA_OUTAGE=false; defaulting to bullish (legacy permissive mode).",
                len(df),
            )
            ctx["bullish"] = True
            return True, ctx
        df = add_indicators(df)
        price = float(df["close"].iloc[-1])
        sma_200 = float(df["sma_200"].iloc[-1])
        if math.isnan(price) or math.isnan(sma_200):
            ctx["data_unavailable"] = True
            if fail_closed:
                LOG.error(
                    "Regime check: SPY price/SMA unavailable (NaN). RISK_FAIL_CLOSED_ON_DATA_OUTAGE=true; blocking scan."
                )
                ctx["bullish"] = False
                return False, ctx
            ctx["bullish"] = True
            return True, ctx
        ctx["spy_price"] = round(price, 2)
        ctx["spy_sma_200"] = round(sma_200, 2)
        ctx["bullish"] = price > sma_200
        ctx["regime_market_cutoff"] = _bar_date(df)
        ctx["spy_prev_bar_date"] = _bar_date(df, -2)
        ctx["spy_retrieved_at"] = retrieved_at
        ctx["regime_calculated_at"] = _utc_iso()
        return ctx["bullish"], ctx
    except Exception as e:
        ctx["data_unavailable"] = True
        if fail_closed:
            LOG.error(
                "Regime check failed (%s). RISK_FAIL_CLOSED_ON_DATA_OUTAGE=true; blocking scan (data unavailable).",
                e,
            )
            ctx["bullish"] = False
            return False, ctx
        LOG.warning(
            "Regime check failed (%s). RISK_FAIL_CLOSED_ON_DATA_OUTAGE=false; defaulting to bullish (legacy permissive mode).",
            e,
        )
        ctx["bullish"] = True
        return True, ctx


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def compute_regime_v2_score_from_inputs(
    *,
    spy_above_200: bool,
    spy_50_above_200: bool,
    spy_50_slope_up: bool,
    vix_value: float | None,
    breadth_ratio: float | None,
    sector_dispersion_pct: float | None,
) -> dict[str, Any]:
    """
    Deterministic composite regime score (0..100) and bucket.
    Components:
    - SPY trend
    - VIX state
    - Breadth proxy
    - Sector leadership dispersion
    """
    trend_score = 0.0
    trend_score += 60.0 if spy_above_200 else 20.0
    trend_score += 20.0 if spy_50_above_200 else 0.0
    trend_score += 20.0 if spy_50_slope_up else 0.0

    if vix_value is None:
        vix_score = 60.0
    elif vix_value <= 15:
        vix_score = 100.0
    elif vix_value <= 20:
        vix_score = 80.0
    elif vix_value <= 25:
        vix_score = 55.0
    elif vix_value <= 30:
        vix_score = 30.0
    else:
        vix_score = 10.0

    if breadth_ratio is None:
        breadth_score = 55.0
    else:
        breadth_score = 100.0 * _clamp01(float(breadth_ratio))

    if sector_dispersion_pct is None:
        dispersion_score = 55.0
    elif sector_dispersion_pct <= 2.0:
        dispersion_score = 90.0
    elif sector_dispersion_pct <= 4.0:
        dispersion_score = 75.0
    elif sector_dispersion_pct <= 6.0:
        dispersion_score = 55.0
    elif sector_dispersion_pct <= 8.0:
        dispersion_score = 35.0
    else:
        dispersion_score = 20.0

    score = (0.35 * trend_score) + (0.20 * vix_score) + (0.25 * breadth_score) + (0.20 * dispersion_score)
    score = max(0.0, min(100.0, score))
    if score >= 70:
        bucket = "high"
    elif score >= 55:
        bucket = "medium"
    else:
        bucket = "low"

    return {
        "score": round(score, 2),
        "bucket": bucket,
        "components": {
            "trend": round(trend_score, 2),
            "vix": round(vix_score, 2),
            "breadth": round(breadth_score, 2),
            "dispersion": round(dispersion_score, 2),
        },
    }


def get_regime_v2_snapshot(auth: Any, skill_dir: Path) -> dict[str, Any]:
    """
    Composite regime context for diagnostics/gating/sizing.
    An input failure returns bucket ``unavailable`` and score None. It does not invent a high score.
    """
    from market_data import get_daily_history
    from stage_analysis import add_indicators

    ctx: dict[str, Any] = {
        "spy_price": None,
        "spy_sma_200": None,
        "spy_sma_50": None,
        "spy_50_slope_up": None,
        "vix": None,
        "breadth_ratio": None,
        "sector_dispersion_pct": None,
        "available": True,
    }
    try:
        df = get_daily_history("SPY", days=260, auth=auth, skill_dir=skill_dir)
        if df.empty or len(df) < 210:
            import yfinance as yf

            from _io_utils import yfinance_call

            with yfinance_call():
                yf_df = yf.Ticker("SPY").history(period="1y", auto_adjust=True)
            if yf_df is not None and not yf_df.empty:
                df = yf_df.rename(
                    columns={
                        "Open": "open",
                        "High": "high",
                        "Low": "low",
                        "Close": "close",
                        "Volume": "volume",
                    }
                )
        if df.empty or len(df) < 210:
            raise ValueError("insufficient SPY bars for regime_v2")

        df = add_indicators(df)
        spy_price = float(df["close"].iloc[-1])
        sma_200 = float(df["sma_200"].iloc[-1])
        sma_50 = float(df["sma_50"].iloc[-1])
        prev_sma_50 = float(df["sma_50"].iloc[-6]) if len(df) >= 56 else float(df["sma_50"].iloc[-2])
        spy_50_slope_up = sma_50 >= prev_sma_50
        ctx["spy_price"] = round(spy_price, 2)
        ctx["spy_sma_200"] = round(sma_200, 2)
        ctx["spy_sma_50"] = round(sma_50, 2)
        ctx["spy_50_slope_up"] = bool(spy_50_slope_up)
        ctx["regime_v2_market_cutoff"] = _bar_date(df)

        with capture_sector_cutoffs() as sector_cutoffs:
            perf = _get_sector_performance(auth, skill_dir)
        ctx["sector_market_cutoff"] = sector_market_cutoff(sector_cutoffs)
        sector_rets = [float(perf[e]) for e in SECTOR_ETFS if e in perf]
        spy_ret = perf.get("SPY")
        if sector_rets:
            dispersion = statistics.pstdev([r * 100.0 for r in sector_rets])
            ctx["sector_dispersion_pct"] = round(float(dispersion), 2)
        if spy_ret is not None and sector_rets:
            winners = sum(1 for r in sector_rets if r > float(spy_ret))
            ctx["breadth_ratio"] = round(winners / max(1, len(sector_rets)), 4)

        try:
            vix_df = get_daily_history("VIX", days=20, auth=auth, skill_dir=skill_dir)
            if vix_df.empty:
                import yfinance as yf

                from _io_utils import yfinance_call

                with yfinance_call():
                    vix_df = yf.Ticker("^VIX").history(period="1mo", auto_adjust=True)
                if vix_df is not None and not vix_df.empty:
                    vix_df = vix_df.rename(
                        columns={
                            "Open": "open",
                            "High": "high",
                            "Low": "low",
                            "Close": "close",
                            "Volume": "volume",
                        }
                    )
            if vix_df is not None and not vix_df.empty:
                ctx["vix"] = round(float(vix_df["close"].iloc[-1]), 2)
                ctx["vix_market_cutoff"] = _bar_date(vix_df)
        except Exception:
            pass

        computed = compute_regime_v2_score_from_inputs(
            spy_above_200=spy_price > sma_200,
            spy_50_above_200=sma_50 > sma_200,
            spy_50_slope_up=bool(spy_50_slope_up),
            vix_value=ctx.get("vix"),
            breadth_ratio=ctx.get("breadth_ratio"),
            sector_dispersion_pct=ctx.get("sector_dispersion_pct"),
        )
        ctx["regime_v2_calculated_at"] = _utc_iso()
        computed["context"] = ctx
        return computed
    except Exception as e:
        LOG.warning("Regime v2 snapshot failed (%s); score unavailable", e)
        ctx["available"] = False
        ctx["error"] = str(e)
        return {
            "score": None,
            "bucket": "unavailable",
            "components": None,
            "context": ctx,
            "unavailable_reason": str(e),
        }


def regime_v2_is_unavailable(snapshot: dict[str, Any] | None) -> bool:
    """True when the snapshot is an outage, not a measured score.

    A measured 0 is available. The old outage path scored 71.75 / high with
    SPY flags forced true. That path now returns bucket ``unavailable``.
    """
    if not isinstance(snapshot, dict):
        return True
    if snapshot.get("bucket") == "unavailable" or snapshot.get("score") is None:
        return True
    ctx = snapshot.get("context")
    return isinstance(ctx, dict) and ctx.get("available") is False


def is_ticker_in_winning_sector(
    ticker: str,
    winning_etfs: set[str],
    skill_dir: Path | None = None,
) -> tuple[bool, str]:
    """
    Check if ticker is in a winning sector.
    Returns (ok, message). ok=True means allow trade.
    """
    etf = get_ticker_sector_etf(ticker, skill_dir=skill_dir)
    if etf is None:
        return (
            False,
            f"Sector filter: Could not resolve sector for {ticker}. Blocking (use sector ETFs or known tickers).",
        )
    if etf not in winning_etfs:
        return (
            False,
            f"Sector filter: {ticker} is in sector {etf} which is underperforming SPY. Only trading winning sectors.",
        )
    return True, f"{ticker} in winning sector {etf}"
