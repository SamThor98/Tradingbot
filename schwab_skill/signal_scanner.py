"""
Signal scanner: find Stage 2 + VCP + winning sector setups.
Sends Discord notification with prompt to execute.
"""

from __future__ import annotations

import concurrent.futures as cf
import json
import logging
import time
from collections import defaultdict
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)
SKILL_DIR = Path(__file__).resolve().parent
QUALITY_METRICS_FILE = ".signal_quality_metrics.json"
MACRO_BLACKOUT_FILE = ".macro_event_blackouts.json"

# Default watchlist: every sector, liquid names. Override via SIGNAL_WATCHLIST in .env
DEFAULT_WATCHLIST = [
    # Technology (XLK)
    "AAPL",
    "MSFT",
    "GOOGL",
    "GOOG",
    "AMZN",
    "META",
    "NVDA",
    "AVGO",
    "ADBE",
    "CRM",
    "CSCO",
    "ORCL",
    "IBM",
    "AMD",
    "INTC",
    "QCOM",
    "TXN",
    "AMAT",
    "NOW",
    "INTU",
    "ADI",
    "LRCX",
    "KLAC",
    "SNPS",
    "CDNS",
    "MRVL",
    "NXPI",
    "MU",
    # Financial Services (XLF)
    "JPM",
    "BAC",
    "WFC",
    "GS",
    "MS",
    "C",
    "AXP",
    "V",
    "MA",
    "SPGI",
    "BLK",
    "SCHW",
    "CB",
    "PGR",
    "MMC",
    "ICE",
    "CME",
    "AON",
    "AJG",
    "COF",
    # Energy (XLE)
    "XOM",
    "CVX",
    "COP",
    "SLB",
    "EOG",
    "PXD",
    "MPC",
    "VLO",
    "OXY",
    "PSX",
    "DVN",
    "HES",
    "FANG",
    "HAL",
    "KMI",
    "WMB",
    "OKE",
    # Healthcare (XLV)
    "UNH",
    "JNJ",
    "PFE",
    "ABBV",
    "MRK",
    "LLY",
    "TMO",
    "ABT",
    "DHR",
    "BMY",
    "AMGN",
    "GILD",
    "MDT",
    "SYK",
    "ISRG",
    "ZTS",
    "VRTX",
    "REGN",
    "IQV",
    "ELV",
    "CI",
    "HUM",
    "MCK",
    "CAH",
    "BSX",
    # Consumer Discretionary (XLY)
    "TSLA",
    "HD",
    "MCD",
    "NKE",
    "SBUX",
    "LOW",
    "TJX",
    "BKNG",
    "ORLY",
    "AZO",
    "DHI",
    "LEN",
    "NVR",
    "F",
    "GM",
    "YUM",
    "CMG",
    "DPZ",
    "MAR",
    "HLT",
    "WYNN",
    "LVS",
    "EBAY",
    "ETSY",
    "ROST",
    "DRI",
    # Consumer Staples (XLP)
    "PG",
    "KO",
    "PEP",
    "COST",
    "WMT",
    "PM",
    "MO",
    "CL",
    "MDLZ",
    "KMB",
    "GIS",
    "K",
    "SJM",
    "HSY",
    "STZ",
    "BF.B",
    "TAP",
    "KHC",
    "CPB",
    "MKC",
    # Materials (XLB)
    "LIN",
    "APD",
    "SHW",
    "ECL",
    "NEM",
    "FCX",
    "NUE",
    "VMC",
    "DOW",
    "PPG",
    "DD",
    "CE",
    "FMC",
    "CF",
    "MOS",
    "ALB",
    "LYB",
    "EMN",
    # Industrials (XLI)
    "UNP",
    "HON",
    "UPS",
    "RTX",
    "CAT",
    "GE",
    "LMT",
    "BA",
    "DE",
    "MMM",
    "WM",
    "RSG",
    "FDX",
    "LUV",
    "DAL",
    "NOC",
    "GD",
    "PH",
    "ROK",
    "ITW",
    "EMR",
    "ETN",
    "CARR",
    "OTIS",
    "JCI",
    "PCAR",
    "CTAS",
    "FAST",
    # Utilities (XLU)
    "NEE",
    "DUK",
    "SO",
    "D",
    "AEP",
    "SRE",
    "EXC",
    "XEL",
    "ED",
    "WEC",
    "AWK",
    "ES",
    "EVRG",
    "DTE",
    "AEE",
    "CMS",
    "EIX",
    "PEG",
    "CEG",
    # Communication Services (XLC)
    "NFLX",
    "DIS",
    "CMCSA",
    "VZ",
    "T",
    "TMUS",
    "CHTR",
    "EA",
    "TTWO",
    "WBD",
    "PARA",
    "LYV",
    "MTCH",
    "FOXA",
    "FOX",
    # Real Estate (XLRE)
    "PLD",
    "AMT",
    "EQIX",
    "PSA",
    "O",
    "WELL",
    "SPG",
    "DLR",
    "CCI",
    "SBAC",
    "AVB",
    "EQR",
    "VTR",
    "ARE",
    "VICI",
    "MAA",
]


def _maybe_prefilter_watchlist(skill_dir: Path, watchlist: list[str]) -> list[str]:
    try:
        from config import (
            get_quality_watchlist_prefilter_enabled,
            get_quality_watchlist_prefilter_max,
        )

        if get_quality_watchlist_prefilter_enabled(skill_dir):
            from watchlist_loader import prefilter_watchlist

            pre_max = get_quality_watchlist_prefilter_max(skill_dir)
            before = len(watchlist)
            watchlist = prefilter_watchlist(watchlist, max_tickers=pre_max, include_etf_hints=True)
            LOG.info("Watchlist quality prefilter applied: %s -> %s tickers", before, len(watchlist))
    except Exception as e:
        LOG.debug("Watchlist prefilter skipped: %s", e)
    return watchlist


def _apply_universe_focus(skill_dir: Path, watchlist: list[str]) -> list[str]:
    try:
        from config import get_signal_universe_mode, get_signal_universe_target_size
        from watchlist_loader import prefilter_watchlist

        mode = get_signal_universe_mode(skill_dir)
        if mode != "focused":
            return watchlist
        target = max(20, int(get_signal_universe_target_size(skill_dir)))
        before = len(watchlist)
        focused = prefilter_watchlist(watchlist, max_tickers=target, include_etf_hints=True)
        LOG.info("Universe focus applied: %s -> %s tickers (mode=%s)", before, len(focused), mode)
        return focused
    except Exception as e:
        LOG.debug("Universe focus skipped: %s", e)
        return watchlist


def _load_watchlist(skill_dir: Path, universe_preset: str | None = None) -> list[str]:
    """
    Load the scan universe.

    Default behavior is strict SP1500 (S&P 500 + 400 + 600) sourced via
    watchlist_loader and refreshed daily. Named presets (sp500, nasdaq100,
    sector_etfs, focused) dispatch through watchlist_loader.load_universe.

    When SIGNAL_UNIVERSE_MODE=focused (set in .env, via API strategy_overrides,
    or universe_preset="focused"), an SP1500 list is narrowed to
    SIGNAL_UNIVERSE_TARGET_SIZE tickers via prefilter_watchlist.

    To scan an arbitrary ticker list, callers must provide an explicit
    watchlist_override (for example, API universe_mode="tickers").
    """
    from watchlist_loader import load_full_watchlist, load_universe

    preset = str(universe_preset or "sp1500").strip().lower() or "sp1500"
    if preset in {"sp1500", "watchlist"}:
        wl = load_full_watchlist()
        focused = _apply_universe_focus(skill_dir, wl)
        if len(focused) == len(wl):
            LOG.info(
                "Watchlist mode=sp1500_default (watchlist_loader: SP1500=S&P500+400+600) tickers=%s",
                len(wl),
            )
        else:
            LOG.info(
                "Watchlist mode=sp1500_focused (SIGNAL_UNIVERSE_MODE=focused) tickers=%s (from %s)",
                len(focused),
                len(wl),
            )
        return focused

    if preset == "focused":
        wl = load_full_watchlist()
        from watchlist_loader import prefilter_watchlist

        try:
            from config import get_signal_universe_target_size

            target = max(20, int(get_signal_universe_target_size(skill_dir)))
        except Exception:
            target = 250
        focused = prefilter_watchlist(wl, max_tickers=target, include_etf_hints=True)
        LOG.info(
            "Watchlist mode=sp1500_focused (universe_preset=focused) tickers=%s (from %s)",
            len(focused),
            len(wl),
        )
        return focused

    wl = load_universe(preset)
    LOG.info("Watchlist mode=universe_%s tickers=%s", preset, len(wl))
    return wl


def _quality_metrics_path(skill_dir: Path) -> Path:
    return skill_dir / QUALITY_METRICS_FILE


def _load_quality_metrics(skill_dir: Path) -> dict[str, Any]:
    path = _quality_metrics_path(skill_dir)
    if not path.exists():
        return {"days": {}}
    try:
        data = json.loads(path.read_text())
        if isinstance(data, dict) and isinstance(data.get("days"), dict):
            return data
    except Exception:
        pass
    return {"days": {}}


def _save_quality_metrics(skill_dir: Path, data: dict[str, Any]) -> None:
    from _io_utils import atomic_write_json

    atomic_write_json(_quality_metrics_path(skill_dir), data, indent=2)


def _record_quality_snapshot(skill_dir: Path, diagnostics: dict[str, Any], signals: list[dict[str, Any]]) -> None:
    today = date.today().isoformat()
    data = _load_quality_metrics(skill_dir)
    days = data.setdefault("days", {})
    day_bucket = days.setdefault(today, {"scans": []})

    avg_score = round(sum(float(s.get("signal_score", 0) or 0) for s in signals) / len(signals), 2) if signals else 0.0
    avg_conv = (
        round(sum(float(s.get("mirofish_conviction", 0) or 0) for s in signals) / len(signals), 2) if signals else 0.0
    )
    try:
        from core.shadow_tags import merge_signal_shadow_tickers

        merge_signal_shadow_tickers(diagnostics, signals)
    except Exception:
        LOG.debug("Shadow ticker merge skipped", exc_info=True)
    signal_tickers = sorted({str(s.get("ticker") or "").upper() for s in signals if str(s.get("ticker") or "").strip()})
    shadow_tickers = diagnostics.get("shadow_tickers") if isinstance(diagnostics.get("shadow_tickers"), dict) else {}
    day_bucket.setdefault("scans", []).append(
        {
            "signals_found": len(signals),
            "signal_tickers": signal_tickers,
            "shadow_tickers": shadow_tickers,
            "avg_score": avg_score,
            "avg_conviction": avg_conv,
            "diagnostics": diagnostics,
        }
    )

    cutoff = date.today() - timedelta(days=45)
    stale = [k for k in days.keys() if k < cutoff.isoformat()]
    for k in stale:
        days.pop(k, None)
    _save_quality_metrics(skill_dir, data)


def _stamp_mirofish_llm_diagnostics(
    diagnostics: dict[str, Any],
    signals: list[dict[str, Any]],
    skill_dir: Path | None = None,
) -> None:
    """Attach scan-level Grok/OpenAI routing metadata without changing rank."""
    try:
        from config import get_daytime_llm_endpoint, get_mirofish_weighting_mode

        endpoint = get_daytime_llm_endpoint(skill_dir)
        scored = 0
        missing = 0
        models: set[str] = set()
        providers: set[str] = set()
        for sig in signals:
            model = str(sig.get("mirofish_llm_model") or "")
            provider = str(sig.get("mirofish_llm_provider") or "")
            if model:
                models.add(model)
            if provider:
                providers.add(provider)
            if sig.get("mirofish_conviction") is None:
                missing += 1
            else:
                scored += 1
        diagnostics["mirofish_llm"] = {
            "provider": endpoint.provider,
            "model": endpoint.model,
            "base_url": endpoint.base_url,
            "weighting_mode": get_mirofish_weighting_mode(skill_dir),
            "scored": scored,
            "unavailable": missing,
            "signal_models": sorted(models),
            "signal_providers": sorted(providers),
        }
    except Exception as exc:
        LOG.debug("mirofish_llm diagnostics skipped: %s", exc)


def get_signal_quality_summary(skill_dir: Path | str | None = None, days: int = 7) -> dict[str, Any]:
    skill_dir = Path(skill_dir or SKILL_DIR)
    data = _load_quality_metrics(skill_dir)
    day_map = data.get("days", {})
    keys = sorted(day_map.keys())[-max(1, int(days)) :]

    total_scans = 0
    total_signals = 0
    score_sum = 0.0
    conv_sum = 0.0
    diag_sum: dict[str, int] = {}
    signal_tickers: set[str] = set()
    scans_with_signal_tickers = 0
    shadow_union: dict[str, set[str]] = {}
    for k in keys:
        scans = (day_map.get(k, {}) or {}).get("scans", [])
        for scan in scans:
            total_scans += 1
            total_signals += int(scan.get("signals_found", 0) or 0)
            score_sum += float(scan.get("avg_score", 0) or 0)
            conv_sum += float(scan.get("avg_conviction", 0) or 0)
            for dk, dv in (scan.get("diagnostics", {}) or {}).items():
                if isinstance(dv, (int, float)):
                    diag_sum[dk] = diag_sum.get(dk, 0) + int(dv)
            listed = scan.get("signal_tickers")
            if isinstance(listed, list):
                scans_with_signal_tickers += 1
                signal_tickers.update(str(item).upper() for item in listed if str(item).strip())
            buckets = scan.get("shadow_tickers")
            if not isinstance(buckets, dict):
                nested = scan.get("diagnostics") if isinstance(scan.get("diagnostics"), dict) else {}
                buckets = nested.get("shadow_tickers") if isinstance(nested, dict) else None
            if isinstance(buckets, dict):
                for tag, names in buckets.items():
                    if not isinstance(names, list):
                        continue
                    shadow_union.setdefault(str(tag), set()).update(
                        str(item).upper() for item in names if str(item).strip()
                    )

    return {
        "window_days": max(1, int(days)),
        "scan_count": total_scans,
        "signals_total": total_signals,
        "signals_unique": len(signal_tickers) if scans_with_signal_tickers else None,
        "avg_signal_score": round(score_sum / total_scans, 2) if total_scans else 0.0,
        "avg_conviction": round(conv_sum / total_scans, 2) if total_scans else 0.0,
        "diagnostics": diag_sum,
        "shadow_tickers_unique": {tag: len(names) for tag, names in sorted(shadow_union.items())},
    }


def _clamp_float(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(value)))


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _resolve_calibrated_p_up(signal_row: dict[str, Any], confidence_bucket: str) -> float:
    advisory = signal_row.get("advisory") if isinstance(signal_row.get("advisory"), dict) else {}
    p_raw = advisory.get("p_up_10d")
    p = None
    if p_raw is not None:
        try:
            p = float(p_raw)
        except (TypeError, ValueError):
            p = None
    if p is None:
        score = _safe_float(signal_row.get("signal_score"), 50.0)
        p = 0.5 + ((score - 50.0) / 150.0)

    shrink_by_bucket = {
        "high": 0.98,
        "medium": 0.9,
        "low": 0.75,
        "unknown": 0.65,
    }
    shrink = shrink_by_bucket.get(str(confidence_bucket or "unknown").lower(), 0.7)
    p = 0.5 + ((p - 0.5) * shrink)
    # Conviction is already folded into ``signal_score`` via ``pts_mirofish`` in
    # ``compute_signal_components`` — do not nudge p_up again here.
    return _clamp_float(p, 0.01, 0.99)


def _compute_high_level_rank_score(
    *,
    composite_score: float,
    reliability_score: float,
    execution_score: float,
    p_up_calibrated: float,
    sec_risk_tag: str,
    forensic_flags: list[str],
) -> float:
    """
    Compute a single explainable rank score (0-100) for final ordering.

    The rank prioritizes composite quality and still carries execution,
    reliability, and calibrated probability. It does not add an expected-return
    term. Live book order uses ``signal_score``, not this rank.
    """
    # Reduce score-double-counting: composite already carries edge/reliability/execution.
    rank_score = (
        (composite_score * 0.75)
        + ((p_up_calibrated * 100.0) * 0.15)
        + (execution_score * 0.05)
        + (reliability_score * 0.05)
    )

    # Reliability/execution hardening so fragile setups do not float too high.
    if reliability_score < 40.0:
        rank_score = min(rank_score, 55.0)
    if execution_score < 45.0:
        rank_score = min(rank_score, 58.0)

    # Hard risk cap mirrors composite risk cap semantics.
    if sec_risk_tag == "high" or "beneish_manipulator" in forensic_flags or "altman_distress" in forensic_flags:
        rank_score = min(rank_score, 45.0)
    return _clamp_float(rank_score, 0.0, 100.0)


def _trend_pct_from_signal_row(signal_row: dict[str, Any]) -> float:
    raw = signal_row.get("close_vs_sma200_pct")
    if raw is not None:
        try:
            return max(0.0, float(raw))
        except (TypeError, ValueError):
            pass
    price = _safe_float(signal_row.get("price"), 0.0)
    sma_200 = _safe_float(signal_row.get("sma_200"), 0.0)
    if price > 0 and sma_200 > 0:
        return max(0.0, (price / sma_200) - 1.0)
    return 0.0


def _apply_score_stack(
    signal_row: dict[str, Any],
    skill_dir: Path | None = None,
    *,
    score_stack_context: str | None = None,
) -> dict[str, Any]:
    """
    Compute a reliability-aware score stack for UI + ranking:
      - edge_score
      - reliability_score
      - execution_score
      - composite_score
      - p_up_calibrated
      - reliability_reasons

    Crowd conviction (MiroFish) contributes exactly once — via ``pts_mirofish``
    inside ``signal_score``. ``p_up_calibrated`` must not apply a second
    conviction nudge; reliability diagnostics still reference conviction directly.

    The edge/composite blend weights are config-driven (defaults preserve the
    original hardcoded blend) so the weight-feedback loop can tune them.
    """
    from config import get_score_edge_exclude_52w
    from core.scoring_composite import (
        composite_quality_weights_from_config,
        composite_quality_with_raw,
        compute_edge_score,
        normalized_component_scores,
        resolve_rank_volume_points,
    )
    from core.scoring_reliability import compute_reliability_score

    quality_weights = composite_quality_weights_from_config(skill_dir)

    score = _safe_float(signal_row.get("signal_score"), 0.0)
    comps = signal_row.get("score_components") if isinstance(signal_row.get("score_components"), dict) else {}
    pts_52w = _safe_float(comps.get("pts_52w") if comps else signal_row.get("pts_52w"), 0.0)
    pts_volume = _safe_float(comps.get("pts_volume") if comps else signal_row.get("pts_volume"), 0.0)
    pts_mirofish = _safe_float(comps.get("pts_mirofish") if comps else signal_row.get("pts_mirofish"), 0.0)
    latest_volume = _safe_float(signal_row.get("latest_volume"), 0.0)
    avg_vol_50 = _safe_float(signal_row.get("avg_vol_50"), 0.0)
    rank_pts_volume = resolve_rank_volume_points(
        pts_volume,
        latest_volume=latest_volume,
        avg_vol_50=avg_vol_50,
    )
    exclude_52w = get_score_edge_exclude_52w(skill_dir)
    edge_signal, _, _, _ = normalized_component_scores(
        signal_score=score,
        pts_52w=pts_52w,
        pts_volume=rank_pts_volume,
        pts_mirofish=pts_mirofish,
        close_vs_sma200_pct=_trend_pct_from_signal_row(signal_row),
        exclude_52w=exclude_52w,
    )
    advisory = signal_row.get("advisory") if isinstance(signal_row.get("advisory"), dict) else {}
    confidence_bucket = str(advisory.get("confidence_bucket") or "unknown").lower()
    p_up_calibrated = _resolve_calibrated_p_up(signal_row, confidence_bucket)

    edge_score = compute_edge_score(
        edge_signal=edge_signal,
        p_up_calibrated=p_up_calibrated,
        weights=quality_weights,
    )

    reliability, reliability_reasons = compute_reliability_score(
        signal_row,
        context=score_stack_context,
        skill_dir=skill_dir,
    )
    sec_risk_tag = str(signal_row.get("sec_risk_tag") or "unknown").lower()
    forensic_flags = list(signal_row.get("forensic_flags") or [])
    used_fallback = bool(signal_row.get("used_fallback_data"))

    execution = 100.0
    if avg_vol_50 > 0 and latest_volume > 0:
        ratio = latest_volume / avg_vol_50
        signal_row["volume_ratio"] = round(ratio, 4)
        if ratio < 0.7:
            execution -= 20.0
        elif ratio < 0.9:
            execution -= 10.0
    if bool(signal_row.get("recent_8k")):
        execution -= 12.0
    if sec_risk_tag == "high":
        execution -= 15.0
    elif sec_risk_tag == "medium":
        execution -= 7.0
    if not bool(signal_row.get("breakout_confirmed")):
        execution -= 8.0
    if used_fallback:
        execution -= 8.0
    execution = _clamp_float(execution, 0.0, 100.0)

    composite, composite_raw = composite_quality_with_raw(
        signal_score=score,
        pts_52w=pts_52w,
        pts_volume=rank_pts_volume,
        pts_mirofish=pts_mirofish,
        p_up_calibrated=p_up_calibrated,
        reliability_score=reliability,
        execution_score=execution,
        sec_risk_tag=sec_risk_tag,
        forensic_flags=forensic_flags,
        close_vs_sma200_pct=_trend_pct_from_signal_row(signal_row),
        weights=quality_weights,
    )
    if reliability < 40.0:
        reliability_reasons.append("composite_capped_low_reliability")
    if sec_risk_tag == "high" or "beneish_manipulator" in forensic_flags or "altman_distress" in forensic_flags:
        reliability_reasons.append("composite_capped_risk")

    rank_score = _compute_high_level_rank_score(
        composite_score=composite,
        reliability_score=reliability,
        execution_score=execution,
        p_up_calibrated=p_up_calibrated,
        sec_risk_tag=sec_risk_tag,
        forensic_flags=forensic_flags,
    )

    signal_row["edge_score"] = round(edge_score, 2)
    signal_row["reliability_score"] = round(reliability, 2)
    signal_row["execution_score"] = round(execution, 2)
    signal_row["composite_score"] = round(composite, 2)
    signal_row["composite_score_raw"] = composite_raw
    signal_row["pts_volume_rank"] = round(rank_pts_volume, 2)
    signal_row["rank_score"] = round(rank_score, 2)
    signal_row["rank_score_v1"] = round(rank_score, 2)
    signal_row["rank_basis"] = "composite_quality_v3"
    signal_row["score_stack_version"] = "v3_direct_no_ev"

    from config import get_rank_score_v2_mode

    if get_rank_score_v2_mode(skill_dir) != "off":
        from core.scoring_rank_v2 import rank_v2_from_signal_row

        signal_row["rank_score_v2"] = rank_v2_from_signal_row(signal_row, skill_dir=skill_dir)
        if get_rank_score_v2_mode(skill_dir) == "shadow":
            signal_row["rank_score_v2_shadow"] = True

    signal_row["p_up_calibrated"] = round(p_up_calibrated, 4)
    signal_row.pop("ev_10d", None)
    signal_row["reliability_reasons"] = sorted(set(reliability_reasons))
    return signal_row


def _load_macro_blackout_dates(skill_dir: Path) -> set[str]:
    import os

    dates: set[str] = set()
    raw = os.environ.get("EVENT_MACRO_BLACKOUT_DATES", "").strip()
    if raw:
        for token in raw.split(","):
            t = token.strip()
            if t:
                dates.add(t)
    path = skill_dir / MACRO_BLACKOUT_FILE
    if path.exists():
        try:
            data = json.loads(path.read_text())
            if isinstance(data, dict):
                vals = data.get("dates", [])
            elif isinstance(data, list):
                vals = data
            else:
                vals = []
            for item in vals:
                if isinstance(item, str) and item.strip():
                    dates.add(item.strip())
        except Exception:
            pass
    return dates


def _nearest_earnings_distance_days(ticker: str) -> int | None:
    try:
        from config import get_schwab_only_data

        if get_schwab_only_data():
            return None
        import pandas as pd
        import yfinance as yf

        from _io_utils import yfinance_call

        with yfinance_call():
            df = yf.Ticker(str(ticker or "").upper()).earnings_dates
        if not isinstance(df, pd.DataFrame) or df.empty:
            return None
        idx = pd.to_datetime(df.index, errors="coerce")
        idx = idx[~idx.isna()]
        if len(idx) == 0:
            return None
        idx = idx.tz_localize(None) if getattr(idx, "tz", None) is not None else idx
        today = pd.Timestamp.now(tz=None).normalize()
        diffs = [abs((d.normalize() - today).days) for d in idx]
        return min(diffs) if diffs else None
    except Exception:
        return None


def evaluate_event_risk_policy(
    ticker: str,
    skill_dir: Path | str | None = None,
) -> dict[str, Any]:
    skill_dir = Path(skill_dir or SKILL_DIR)
    try:
        from config import (
            get_event_action,
            get_event_block_earnings_days,
            get_event_downsize_factor,
            get_event_macro_blackout_enabled,
            get_event_risk_mode,
        )

        mode = str(get_event_risk_mode(skill_dir) or "off").strip().lower()
        earnings_days = int(get_event_block_earnings_days(skill_dir))
        macro_enabled = bool(get_event_macro_blackout_enabled(skill_dir))
        action = str(get_event_action(skill_dir) or "block").strip().lower()
        downsize_factor = float(get_event_downsize_factor(skill_dir))
    except Exception:
        mode = "off"
        earnings_days = 2
        macro_enabled = False
        action = "block"
        downsize_factor = 0.5

    earnings_lookup = "none_found"
    try:
        from config import get_schwab_only_data

        schwab_only = bool(get_schwab_only_data(skill_dir))
    except Exception:
        schwab_only = False
    earnings_distance = _nearest_earnings_distance_days(ticker)
    if schwab_only and earnings_distance is None:
        earnings_lookup = "unavailable"
    elif earnings_distance is not None:
        earnings_lookup = "measured"
    earnings_near = (
        earnings_lookup == "measured"
        and earnings_distance is not None
        and earnings_distance <= max(0, earnings_days)
    )

    macro_blackout = False
    if macro_enabled:
        today_key = date.today().isoformat()
        macro_blackout = today_key in _load_macro_blackout_dates(skill_dir)

    reasons: list[str] = []
    if earnings_near:
        reasons.append(f"earnings_within_{earnings_days}d")
    if macro_blackout:
        reasons.append("macro_blackout")

    return {
        "mode": mode,
        "action": action if action in {"block", "downsize"} else "block",
        "downsize_factor": max(0.10, min(1.0, downsize_factor)),
        "earnings_distance_days": earnings_distance,
        "earnings_lookup": earnings_lookup,
        "earnings_near": earnings_near,
        "macro_blackout": macro_blackout,
        "flagged": bool(reasons),
        "reasons": reasons,
    }


def _apply_event_risk_policy_to_signals(
    signals: list[dict[str, Any]],
    diagnostics: dict[str, Any],
    skill_dir: Path,
) -> list[dict[str, Any]]:
    if not signals:
        return signals
    out: list[dict[str, Any]] = []
    for sig in signals:
        ticker = str(sig.get("ticker") or "")
        policy = evaluate_event_risk_policy(ticker, skill_dir=skill_dir)
        if policy.get("earnings_lookup") == "unavailable":
            diagnostics["event_risk_earnings_unavailable"] = int(
                diagnostics.get("event_risk_earnings_unavailable", 0)
            ) + 1
        mode = policy.get("mode", "off")
        action = policy.get("action", "block")
        flagged = bool(policy.get("flagged"))
        if not flagged:
            out.append(sig)
            continue

        diagnostics["event_risk_flagged"] += 1
        enriched = dict(sig)
        enriched["event_risk"] = policy

        if mode == "live" and action == "block":
            diagnostics["event_risk_blocked"] += 1
            try:
                from agent_intelligence import log_counterfactual_event

                if log_counterfactual_event(signal=enriched, reason="event_risk_blocked", skill_dir=skill_dir):
                    diagnostics["counterfactual_logged"] += 1
            except Exception:
                pass
            continue
        if (mode == "live" and action == "downsize") or (mode == "shadow" and action == "downsize"):
            diagnostics["event_risk_downsized"] += 1
            enriched["event_risk"]["shadow_action"] = "would_downsize" if mode == "shadow" else "downsize"
        elif mode == "shadow" and action == "block":
            diagnostics["event_risk_blocked"] += 1
            enriched["event_risk"]["shadow_action"] = "would_block"
        out.append(enriched)
    return out


def _evaluate_quality_gates(signal: dict[str, Any], skill_dir: Path) -> list[str]:
    from config import (
        get_forensic_altman_min,
        get_forensic_beneish_max,
        get_forensic_filter_mode,
        get_forensic_sloan_max,
        get_quality_breakout_volume_min_ratio,
        get_quality_min_signal_score_effective,
        get_quality_require_breakout_volume,
    )

    reasons: list[str] = []
    research = _is_research_entry_family(signal.get("entry_family"))
    score = float(signal.get("signal_score", 0) or 0)
    if not research and score < float(get_quality_min_signal_score_effective(skill_dir)):
        reasons.append("low_signal_score")

    # continuation_prob / bull_trap_prob removed: already baked into signal_score
    # via MiroFish conviction. Separate thresholds were double-counting the same signal.

    if (not research) and get_quality_require_breakout_volume(skill_dir):
        latest_vol = signal.get("latest_volume")
        avg_vol = signal.get("avg_vol_50")
        min_ratio = signal.get("breakout_volume_min_ratio")
        if min_ratio is None:
            min_ratio = get_quality_breakout_volume_min_ratio(skill_dir)
        try:
            if (
                latest_vol is None
                or avg_vol is None
                or float(avg_vol) <= 0
                or (float(latest_vol) / float(avg_vol)) < float(min_ratio)
            ):
                reasons.append("weak_breakout_volume")
        except (TypeError, ValueError):
            reasons.append("weak_breakout_volume")

    forensic_mode = get_forensic_filter_mode(skill_dir)
    if forensic_mode != "off":
        sloan_val = signal.get("forensic_sloan")
        beneish_val = signal.get("forensic_beneish")
        altman_val = signal.get("forensic_altman")
        if sloan_val is not None:
            try:
                if float(sloan_val) > float(get_forensic_sloan_max(skill_dir)):
                    reasons.append("forensic_sloan_high")
            except (TypeError, ValueError):
                pass
        if beneish_val is not None:
            try:
                if float(beneish_val) > float(get_forensic_beneish_max(skill_dir)):
                    reasons.append("forensic_beneish_manipulator")
            except (TypeError, ValueError):
                pass
        if altman_val is not None:
            try:
                if float(altman_val) < float(get_forensic_altman_min(skill_dir)):
                    reasons.append("forensic_altman_distress")
            except (TypeError, ValueError):
                pass

    pead_surprise = signal.get("pead_surprise_pct")
    pead_beat = signal.get("pead_beat")
    if pead_surprise is not None:
        try:
            s = float(pead_surprise)
            # Symmetric counterpart to the +15% strong-beat boost in stage B.
            if pead_beat is False and s < -0.15:
                reasons.append("pead_large_negative_surprise")
            elif pead_beat is False and s < -0.05:
                reasons.append("pead_negative_surprise")
        except (TypeError, ValueError):
            pass
    return reasons


def _evaluate_confluence(signal: dict[str, Any], skill_dir: Path) -> list[str]:
    """Independent confirmations supporting the base Stage 2 + VCP setup.

    Returns the confirmation tags present on the signal:
    - ``pead_positive`` — PEAD enrichment produced a positive score delta
    - ``advisory_high`` — advisory bucket is high or p_up_10d clears
      CONFLUENCE_ADVISORY_MIN_PUP

    Shared by the confluence gate (CONFLUENCE_GATE_MODE) in the live scanner
    and in ``backtest.py`` so sweep configs exercise identical logic.
    """
    from config import get_confluence_advisory_min_pup

    confirmations: list[str] = []
    try:
        if float(signal.get("pead_score_delta") or 0.0) > 0:
            confirmations.append("pead_positive")
    except (TypeError, ValueError):
        pass
    advisory = signal.get("advisory")
    if isinstance(advisory, dict):
        bucket = str(advisory.get("confidence_bucket", "")).lower()
        advisory_high = bucket == "high"
        if not advisory_high:
            try:
                p_up = advisory.get("p_up_10d")
                if p_up is not None:
                    advisory_high = float(p_up) >= float(get_confluence_advisory_min_pup(skill_dir))
            except (TypeError, ValueError):
                pass
        if advisory_high:
            confirmations.append("advisory_high")
    return confirmations


def _quality_mode_should_filter(reasons: list[str], skill_dir: Path) -> bool:
    from config import (
        get_forensic_filter_mode,
        get_quality_gates_mode,
        get_quality_soft_min_reasons,
    )

    if not reasons:
        return False
    mode = get_quality_gates_mode(skill_dir)
    # Shadow/off must never hard-drop — match backtest._quality_mode_should_filter.
    # Stage 2c/2d evidence collection depends on this (rank-v2 shadow samples).
    if mode in {"off", "shadow"}:
        return False
    # weak_breakout_volume is logged either way. In soft mode it does not drop
    # a name by itself, including when QUALITY_SOFT_MIN_REASONS is 1. It does
    # count once another reason is present. Hard mode still drops it alone.
    forensic_reasons = {
        "forensic_sloan_high",
        "forensic_beneish_manipulator",
        "forensic_altman_distress",
    }
    if any(r in forensic_reasons for r in reasons):
        forensic_mode = get_forensic_filter_mode(skill_dir)
        if forensic_mode == "hard":
            return True
        if forensic_mode in {"off", "shadow"}:
            reasons = [r for r in reasons if r not in forensic_reasons]
            if not reasons:
                return False
    if mode == "hard":
        return True
    soft_min = max(1, int(get_quality_soft_min_reasons(skill_dir)))
    others = [reason for reason in reasons if reason != "weak_breakout_volume"]
    if "weak_breakout_volume" in reasons and others:
        return len(reasons) >= soft_min
    return len(others) >= soft_min


def _sec_score_hint_delta(risk_tag: str, filing_recency_days: int | None) -> float:
    """
    Small bounded adjustment from SEC context.
    Positive for low-risk/fresh filings, negative for high-risk recent events.
    """
    tag = (risk_tag or "unknown").strip().lower()
    recency = filing_recency_days if isinstance(filing_recency_days, int) else None
    if tag == "high":
        return -3.0 if recency is not None and recency <= 14 else -2.0
    if tag == "medium":
        return -1.0 if recency is not None and recency <= 10 else 0.0
    if tag == "low":
        return 1.0 if recency is not None and recency <= 30 else 0.0
    return 0.0


def _compute_stage_a_shortlist_limit(
    total_candidates: int,
    top_n: int,
    multiplier: float,
    cap: int,
    nocap_limit: int = 0,
) -> int:
    if total_candidates <= 0:
        return 0
    # When top_n <= 0 we are in "return all ranked signals" mode; bypass the
    # explicit-top-N cap because it would silently drop valid candidates.
    # `nocap_limit` (>0) acts as an operator-tunable ceiling so a runaway scan
    # cannot dispatch unbounded Stage B work; 0/negative disables the ceiling
    # entirely.
    if top_n <= 0:
        if nocap_limit > 0:
            return min(int(total_candidates), int(nocap_limit))
        return int(total_candidates)
    base = top_n if top_n > 0 else total_candidates
    widened = max(base, int(round(float(base) * max(1.0, float(multiplier)))))
    if cap > 0:
        widened = min(widened, int(cap))
    return max(1, min(total_candidates, widened))


def _pead_primary_is_executable(entry_family: str | None) -> bool:
    """PEAD-only and horizon-only never enter the executable Stage B / order path."""
    return str(entry_family or "") in {"stage2", "both"}


def _executable_stage_a_sort_key(cand: dict[str, Any]) -> tuple[float, str]:
    """Executable Stage A shortlist: stage_a_score desc, ticker asc (Stage2 control)."""
    score = float(cand.get("stage_a_score") or 0.0)
    ticker = str(cand.get("ticker") or "").upper()
    return (-score, ticker)


def _pead_shadow_sort_key(cand: dict[str, Any]) -> tuple[float, str]:
    """PEAD shadow list sort: edge_score desc (fallback stage_a_score), ticker asc."""
    raw = cand.get("edge_score")
    if raw is None:
        raw = cand.get("stage_a_score")
    score = float(raw or 0.0)
    ticker = str(cand.get("ticker") or "").upper()
    return (-score, ticker)


def _is_research_entry_family(entry_family: str | None) -> bool:
    return str(entry_family or "").strip().lower() in {"horizon", "pead_primary"}


def _enforceable_entry_timing_counts(
    candidates: list[dict[str, Any]],
    breakout_enabled: Any,
    scan_arms: dict[str, Any],
) -> dict[str, int]:
    """Stage A counts limited to names subject to entry-timing enforcement."""
    enforced = [c for c in candidates if not _is_research_entry_family(c.get("entry_family"))]
    return {
        "stage_a_enforceable_candidates": len(enforced),
        "entry_shadow_enforceable_would_filter": sum(
            1
            for c in enforced
            if isinstance(c.get("entry_timing_shadow"), dict) and c["entry_timing_shadow"].get("would_filter")
        ),
        "breakout_confirm_applied": int(bool(breakout_enabled) and bool(scan_arms.get("want_breakout_quotes"))),
    }


def _horizon_stage_a_sort_key(cand: dict[str, Any]) -> tuple[float, str]:
    """Horizon Stage A shortlist: best triggered plugin raw_score, not Stage 2 score."""
    hits = cand.get("horizon_plugin_hits") if isinstance(cand.get("horizon_plugin_hits"), list) else []
    best = 0.0
    for hit in hits:
        if not isinstance(hit, dict):
            continue
        try:
            best = max(best, float(hit.get("raw_score") or 0.0))
        except (TypeError, ValueError):
            continue
    ticker = str(cand.get("ticker") or "").upper()
    return (-best, ticker)


# Compact post-admit drop log stored on scan diagnostics. One small row per
# name; the cap keeps last_scan from growing with full signal payloads.
_PRUNED_ADMITS_LIMIT = 500

_FILTER_STATUS_FIELDS: dict[str, tuple[str, str, str]] = {
    "filtered_self_study": ("self_study", "mirofish_conviction", "mirofish_conviction"),
    "filtered_quality_gates": ("quality_gates", "signal_score", "signal_score"),
    "filtered_confluence": ("confluence", "signal_score", "signal_score"),
    "filtered_event_risk": ("event_risk", "signal_score", "signal_score"),
    "filtered_ensemble": ("ensemble", "ensemble_score", "ensemble_score"),
    "filtered_meta_policy": ("meta_policy", "signal_score", "signal_score"),
    "filtered_rank_v2": ("rank_v2", "rank_score_v2", "rank_score_v2"),
    "filtered_prob_rank": ("prob_rank", "expected_return_40d", "expected_return_40d"),
}


def _finite_score(value: Any) -> float | None:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if out != out or out in {float("inf"), float("-inf")}:
        return None
    return round(out, 4)


def _admitting_strategy(row: dict[str, Any]) -> str:
    """Strategy that admitted the name, preferring the highest plugin raw score."""
    best_name = ""
    best_score: float | None = None
    for key in ("horizon_plugin_hits", "strategy_plugins"):
        hits = row.get(key)
        if not isinstance(hits, list):
            continue
        for hit in hits:
            if not isinstance(hit, dict) or hit.get("triggered") is False:
                continue
            name = str(hit.get("name") or "").strip().lower()
            if not name or name == "trend_breakout":
                continue
            try:
                score = float(hit.get("raw_score") or 0.0)
            except (TypeError, ValueError):
                score = 0.0
            if best_score is None or score > best_score:
                best_score = score
                best_name = name
    if best_name:
        return best_name
    family = str(row.get("entry_family") or "").strip().lower()
    if family in {"stage2", "both"}:
        return "trend_breakout"
    if family == "pead_primary":
        return "pead_primary"
    if family == "horizon":
        hits = row.get("horizon_hits")
        if isinstance(hits, list) and hits:
            name = str(hits[0] or "").strip().lower()
            if name:
                return name
        return "horizon"
    return family or "unknown"


def _plugin_sort_score(cand: dict[str, Any]) -> float | None:
    return _finite_score(-_horizon_stage_a_sort_key(cand)[0])


def _edge_sort_score(cand: dict[str, Any]) -> float | None:
    raw = cand.get("edge_score")
    if raw is None:
        raw = cand.get("stage_a_score")
    return _finite_score(raw)


def _stage_a_sort_score(cand: dict[str, Any]) -> float | None:
    return _finite_score(cand.get("stage_a_score"))


def _pruned_admit_row(
    source: dict[str, Any],
    *,
    stage: str,
    reason: str,
    sort_key: str,
    score: float | None,
    strategy: str | None = None,
) -> dict[str, Any] | None:
    ticker = str(source.get("ticker") or source.get("symbol") or "").strip().upper()
    if not ticker:
        return None
    chosen = strategy if strategy else _admitting_strategy(source)
    return {
        "ticker": ticker,
        "strategy": str(chosen or "unknown")[:64],
        "stage": str(stage or "unknown")[:64],
        "reason": str(reason or stage or "dropped")[:160],
        "score": score,
        "sort_key": str(sort_key or "")[:80],
    }


def _append_pruned_admits(
    diagnostics: dict[str, Any],
    rows: list[dict[str, Any]],
    *,
    limit: int = _PRUNED_ADMITS_LIMIT,
) -> None:
    """Append compact drop rows. Does not alter signals or shortlist membership.

    Failures are logged and swallowed so a diagnostics write cannot change
    which names the scan keeps.
    """
    if not rows:
        return
    try:
        current = diagnostics.get("pruned_admits")
        if not isinstance(current, list):
            current = []
            diagnostics["pruned_admits"] = current
        try:
            omitted_n = int(diagnostics.get("pruned_admits_omitted") or 0)
        except (TypeError, ValueError):
            omitted_n = 0
        cap = max(0, int(limit))
        for row in rows:
            if not isinstance(row, dict) or not row.get("ticker"):
                continue
            if len(current) >= cap:
                omitted_n += 1
                continue
            current.append(row)
        diagnostics["pruned_admits_omitted"] = omitted_n
        diagnostics["pruned_admits_count"] = len(current) + omitted_n
    except Exception:
        LOG.debug("Pruned-admit log skipped")


def _shortlist_prune_reason(*, total: int, limit: int, top_n: int, cap: int, nocap_limit: int) -> str:
    """Label which existing limit dropped the tail. Does not recompute the limit."""
    if int(total) <= int(limit):
        return "stage_a_shortlist_limit"
    if int(top_n) <= 0 and int(nocap_limit) > 0 and int(limit) == min(int(total), int(nocap_limit)):
        return "stage_a_nocap_limit"
    if int(cap) > 0 and int(limit) == int(cap):
        return "stage_a_shortlist_cap"
    return "stage_a_shortlist_limit"


def _split_primary_provider(
    candidates: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    kept: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    for cand in candidates:
        if bool(cand.get("data_provider_primary")):
            kept.append(cand)
        else:
            dropped.append(cand)
    return kept, dropped


def _primary_provider_rows(dropped: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for cand in dropped:
        row = _pruned_admit_row(
            cand,
            stage="primary_provider",
            reason="non_primary_provider",
            sort_key="stage_a_score_desc,ticker_asc",
            score=_stage_a_sort_score(cand),
        )
        if row is not None:
            rows.append(row)
    return rows


def _horizon_cross_section_rows(
    before: list[dict[str, Any]],
    capped: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Name the admits ``cap_cross_section_horizon`` already removed."""
    from core.horizon_strategies import CROSS_SECTION_RANK

    if len(capped) >= len(before):
        return []
    keep = {str(c.get("ticker") or "") for c in capped}
    rows: list[dict[str, Any]] = []
    for cand in before:
        if str(cand.get("ticker") or "") in keep:
            continue
        strategy = "horizon"
        sort_key = "cross_section_rank"
        score: float | None = None
        hits = cand.get("horizon_plugin_hits") if isinstance(cand.get("horizon_plugin_hits"), list) else []
        for hit in hits:
            if not isinstance(hit, dict):
                continue
            name = str(hit.get("name") or "")
            meta_key = CROSS_SECTION_RANK.get(name)
            if not meta_key:
                continue
            meta = hit.get("meta") if isinstance(hit.get("meta"), dict) else {}
            strategy = name
            sort_key = meta_key
            score = _finite_score(meta.get(meta_key))
            break
        row = _pruned_admit_row(
            cand,
            stage="horizon_cross_section",
            reason="cross_section_keep",
            sort_key=sort_key,
            score=score,
            strategy=strategy,
        )
        if row is not None:
            rows.append(row)
    return rows


def _cap_horizon_cross_section(
    horizon_only: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Apply the existing cross-section keep and list the names it removed."""
    from core.horizon_strategies import cap_cross_section_horizon

    capped = cap_cross_section_horizon(horizon_only)
    return list(capped), _horizon_cross_section_rows(horizon_only, capped)


def _candidate_stage_b_row(cand: dict[str, Any], reason: str) -> dict[str, Any] | None:
    family = str(cand.get("entry_family") or "").strip().lower()
    if family == "horizon":
        return _pruned_admit_row(
            cand,
            stage="stage_b",
            reason=reason,
            sort_key="plugin_raw_score_desc,ticker_asc",
            score=_plugin_sort_score(cand),
            strategy=_admitting_strategy(cand),
        )
    if family == "pead_primary":
        return _pruned_admit_row(
            cand,
            stage="stage_b",
            reason=reason,
            sort_key="edge_score_desc,ticker_asc",
            score=_edge_sort_score(cand),
            strategy="pead_primary",
        )
    return _pruned_admit_row(
        cand,
        stage="stage_b",
        reason=reason,
        sort_key="stage_a_score_desc,ticker_asc",
        score=_stage_a_sort_score(cand),
        strategy="trend_breakout",
    )


def _row_for_filter_status(signal: dict[str, Any], status: str) -> dict[str, Any] | None:
    if status == "trimmed_top_n":
        family = str(signal.get("entry_family") or "").strip().lower()
        if family in {"horizon", "pead_primary"}:
            score = signal.get("research_score")
            if score is None:
                score = signal.get("sort_score")
            return _pruned_admit_row(
                signal,
                stage="top_n",
                reason="trimmed_top_n",
                sort_key="research_score_desc,signal_score_desc,ticker_asc",
                score=_finite_score(score),
            )
        score = signal.get("sort_score")
        if score is None:
            score = signal.get("signal_score")
        return _pruned_admit_row(
            signal,
            stage="top_n",
            reason="trimmed_top_n",
            sort_key="sort_score_desc,signal_score_desc,ticker_asc",
            score=_finite_score(score),
        )
    stage, field, sort_key = _FILTER_STATUS_FIELDS.get(status, ("filter", "signal_score", "signal_score"))
    score = signal.get(field)
    if score is None:
        score = signal.get("signal_score")
    return _pruned_admit_row(
        signal,
        stage=stage,
        reason=status,
        sort_key=sort_key,
        score=_finite_score(score),
    )


def _quality_gate_row(signal: dict[str, Any], reasons: list[str]) -> dict[str, Any] | None:
    reason = ",".join(str(item) for item in reasons if str(item)) or "quality_gates"
    return _pruned_admit_row(
        signal,
        stage="quality_gates",
        reason=reason,
        sort_key="signal_score",
        score=_finite_score(signal.get("signal_score")),
    )


def record_strategy_selection_drops(
    before: list[dict[str, Any]],
    after: list[dict[str, Any]],
    diagnostics: dict[str, Any],
) -> None:
    """Record signals removed by the scan-studio strategy filter. Membership of ``after`` is unchanged."""
    kept = {id(row) for row in after}
    rows: list[dict[str, Any]] = []
    for sig in before:
        if not isinstance(sig, dict) or id(sig) in kept:
            continue
        score = sig.get("sort_score")
        if score is None:
            score = sig.get("signal_score")
        row = _pruned_admit_row(
            sig,
            stage="strategy_id_filter",
            reason="strategy_not_selected",
            sort_key="signal_score",
            score=_finite_score(score),
        )
        if row is not None:
            rows.append(row)
    _append_pruned_admits(diagnostics, rows)


def _assemble_stage_a_shortlist(
    *,
    executable: list[dict[str, Any]],
    horizon_only: list[dict[str, Any]],
    pead_only: list[dict[str, Any]],
    want_stage2: bool,
    want_pead: bool,
    want_horizon: bool,
    top_n: int,
    multiplier: float,
    cap: int,
    nocap_limit: int,
    horizon_sidecar_cap: int,
) -> dict[str, Any]:
    """Build Stage B shortlist so each selected sleeve ranks on its own score.

    Dedicated research scans (no Stage 2) get the same Stage B budget as the
    live book, per selected family. Mixed Stage 2 + horizon keeps a sidecar cap
    so research does not steal Stage 2 slots. Dedicated PEAD joins Stage B;
    mixed PEAD stays shadow-only beside the live book.

    ``pruned_admits`` names the admitted rows this function did not keep.
    Shortlist membership and order are the same as before that log existed.
    """
    horizon_pool = list(horizon_only) if want_horizon else []
    horizon_pool.sort(key=_horizon_stage_a_sort_key)
    pead_pool = list(pead_only) if want_pead else []
    pead_pool.sort(key=_pead_shadow_sort_key)
    pruned_admits: list[dict[str, Any]] = []

    def _limit_for(pool: list[dict[str, Any]]) -> int:
        return _compute_stage_a_shortlist_limit(
            total_candidates=len(pool),
            top_n=top_n,
            multiplier=multiplier,
            cap=cap,
            nocap_limit=nocap_limit,
        )

    def _remember(
        cand: dict[str, Any],
        *,
        stage: str,
        reason: str,
        sort_key: str,
        score: float | None,
        strategy: str,
    ) -> None:
        row = _pruned_admit_row(
            cand,
            stage=stage,
            reason=reason,
            sort_key=sort_key,
            score=score,
            strategy=strategy,
        )
        if row is not None:
            pruned_admits.append(row)

    def _remember_family_tail(
        pool: list[dict[str, Any]],
        *,
        limit: int,
        stage: str,
        reason: str,
        sort_key: str,
        score_of: Any,
        strategy_of: Any,
    ) -> None:
        for cand in pool[max(0, int(limit)) :]:
            _remember(
                cand,
                stage=stage,
                reason=reason,
                sort_key=sort_key,
                score=score_of(cand),
                strategy=strategy_of(cand),
            )

    if not want_horizon:
        _remember_family_tail(
            list(horizon_only),
            limit=0,
            stage="horizon_shortlist",
            reason="horizon_not_selected",
            sort_key="plugin_raw_score_desc,ticker_asc",
            score_of=_plugin_sort_score,
            strategy_of=_admitting_strategy,
        )

    if not want_stage2:
        shortlist: list[dict[str, Any]] = []
        seen: set[str] = set()
        horizon_extra: list[dict[str, Any]] = []
        pead_stage_b: list[dict[str, Any]] = []
        pruned = 0

        def _take(pool: list[dict[str, Any]], bucket: list[dict[str, Any]]) -> None:
            nonlocal pruned
            limit = _limit_for(pool)
            pruned += max(0, len(pool) - limit)
            horizon_family = pool is horizon_pool
            stage = "horizon_shortlist" if horizon_family else "pead_shortlist"
            sort_key = "plugin_raw_score_desc,ticker_asc" if horizon_family else "edge_score_desc,ticker_asc"
            reason = _shortlist_prune_reason(
                total=len(pool),
                limit=limit,
                top_n=top_n,
                cap=cap,
                nocap_limit=nocap_limit,
            )
            score_of = _plugin_sort_score if horizon_family else _edge_sort_score

            def _strategy_of(cand: dict[str, Any]) -> str:
                return _admitting_strategy(cand) if horizon_family else "pead_primary"

            _remember_family_tail(
                pool,
                limit=limit,
                stage=stage,
                reason=reason,
                sort_key=sort_key,
                score_of=score_of,
                strategy_of=_strategy_of,
            )
            for cand in pool[:limit]:
                ticker = str(cand.get("ticker") or "").upper()
                if ticker and ticker in seen:
                    _remember(
                        cand,
                        stage="shortlist_dedupe",
                        reason="duplicate_ticker",
                        sort_key=sort_key,
                        score=score_of(cand),
                        strategy=_strategy_of(cand),
                    )
                    continue
                if ticker:
                    seen.add(ticker)
                shortlist.append(cand)
                bucket.append(cand)

        if want_horizon:
            _take(horizon_pool, horizon_extra)
        if want_pead:
            _take(pead_pool, pead_stage_b)
        elif pead_only:
            _remember_family_tail(
                list(pead_only),
                limit=0,
                stage="pead_shortlist",
                reason="pead_not_selected",
                sort_key="edge_score_desc,ticker_asc",
                score_of=_edge_sort_score,
                strategy_of=lambda _cand: "pead_primary",
            )
        return {
            "shortlist": shortlist,
            "shortlist_limit": len(shortlist),
            "horizon_extra": horizon_extra,
            "pead_stage_b": pead_stage_b,
            "dedicated_research": True,
            "stage_a_pruned": pruned,
            "pruned_admits": pruned_admits,
        }

    exec_limit = _limit_for(executable)
    exec_reason = _shortlist_prune_reason(
        total=len(executable),
        limit=exec_limit,
        top_n=top_n,
        cap=cap,
        nocap_limit=nocap_limit,
    )
    _remember_family_tail(
        executable,
        limit=exec_limit,
        stage="executable_shortlist",
        reason=exec_reason,
        sort_key="stage_a_score_desc,ticker_asc",
        score_of=_stage_a_sort_score,
        strategy_of=lambda _cand: "trend_breakout",
    )
    shortlist = list(executable[:exec_limit])
    horizon_extra: list[dict[str, Any]] = []
    if want_horizon and int(horizon_sidecar_cap) > 0:
        sidecar = int(horizon_sidecar_cap)
        horizon_extra = horizon_pool[:sidecar]
        _remember_family_tail(
            horizon_pool,
            limit=sidecar,
            stage="horizon_shortlist",
            reason="horizon_stage_b_cap",
            sort_key="plugin_raw_score_desc,ticker_asc",
            score_of=_plugin_sort_score,
            strategy_of=_admitting_strategy,
        )
        shortlist = shortlist + horizon_extra
    elif want_horizon:
        _remember_family_tail(
            horizon_pool,
            limit=0,
            stage="horizon_shortlist",
            reason="horizon_stage_b_cap",
            sort_key="plugin_raw_score_desc,ticker_asc",
            score_of=_plugin_sort_score,
            strategy_of=_admitting_strategy,
        )
    pead_reason = "mixed_scan_shadow_only" if want_pead else "pead_not_selected"
    if pead_only:
        _remember_family_tail(
            list(pead_only),
            limit=0,
            stage="pead_shortlist",
            reason=pead_reason,
            sort_key="edge_score_desc,ticker_asc",
            score_of=_edge_sort_score,
            strategy_of=lambda _cand: "pead_primary",
        )
    return {
        "shortlist": shortlist,
        "shortlist_limit": exec_limit,
        "horizon_extra": horizon_extra,
        "pead_stage_b": [],
        "dedicated_research": False,
        "stage_a_pruned": max(0, len(executable) - len(executable[:exec_limit])),
        "pruned_admits": pruned_admits,
    }


def _stage_a_edge_score_proxy(
    *,
    stage_a_score: float,
    components: dict[str, Any] | None,
    price: float | None,
    sma_200: float | None,
    latest_volume: float | None,
    avg_vol_50: float | None,
    skill_dir: Path | None = None,
) -> float:
    """Cheap Stage-A edge_score for PEAD shadow ranking (no Stage B enrichment).

    Uses the same edge blend as the live score stack with calibrated p_up=0.5;
    default ``edge_pup_weight`` is 0 so this is effectively the edge_signal term.
    Diagnostics only — never used to admit PEAD-only into the executable path.
    """
    from config import get_score_edge_exclude_52w
    from core.scoring_composite import (
        composite_quality_weights_from_config,
        compute_edge_score,
        normalized_component_scores,
        resolve_rank_volume_points,
    )

    comps = components if isinstance(components, dict) else {}
    pts_52w = float(comps.get("pts_52w") or 0.0)
    pts_volume = float(comps.get("pts_volume") or 0.0)
    pts_mirofish = float(comps.get("pts_mirofish") or 0.0)
    rank_pts_volume = resolve_rank_volume_points(
        pts_volume,
        latest_volume=float(latest_volume or 0.0),
        avg_vol_50=float(avg_vol_50 or 0.0),
    )
    close_vs = 0.0
    try:
        px = float(price or 0.0)
        sma = float(sma_200 or 0.0)
        if px > 0 and sma > 0:
            close_vs = max(0.0, (px / sma) - 1.0)
    except (TypeError, ValueError):
        close_vs = 0.0
    weights = composite_quality_weights_from_config(skill_dir)
    edge_signal, _, _, _ = normalized_component_scores(
        signal_score=float(stage_a_score or 0.0),
        pts_52w=pts_52w,
        pts_volume=rank_pts_volume,
        pts_mirofish=pts_mirofish,
        close_vs_sma200_pct=close_vs,
        exclude_52w=bool(get_score_edge_exclude_52w(skill_dir)),
    )
    return round(
        float(
            compute_edge_score(
                edge_signal=edge_signal,
                p_up_calibrated=0.5,
                weights=weights,
            )
        ),
        2,
    )


def _annotate_pead_shadow_name(row: dict[str, Any]) -> dict[str, Any]:
    """Attach extension and large-surprise flags. Does not drop the name."""
    from core.pead_canary_splits import annotate_pead_shadow_name

    return annotate_pead_shadow_name(row)


def _partition_stage_a_by_entry_family(
    candidates: list[dict[str, Any]],
    *,
    top_n: int,
    pead_shadow_max: int,
    pead_capacity_top_n: int = 5,
) -> dict[str, Any]:
    """Split Stage A admits into executable shortlist vs PEAD-only shadow.

    PEAD-only names are diagnostics/provenance only; they never join Stage B.
    Executable shortlist sort: ``stage_a_score`` (Stage2 trading control).
    PEAD shadow sort: Stage-A ``edge_score`` proxy (capacity CF ``top5_by_edge_score``).
    """
    executable: list[dict[str, Any]] = []
    pead_only: list[dict[str, Any]] = []
    overlap = 0
    pead_admitted = 0
    for cand in candidates:
        family = str(cand.get("entry_family") or "stage2")
        if family in {"pead_primary", "both"}:
            pead_admitted += 1
        if family == "both":
            overlap += 1
        if _pead_primary_is_executable(family):
            executable.append(cand)
        elif family == "pead_primary":
            pead_only.append(cand)

    # Never reorder executable Stage2 shortlist by PEAD edge_score.
    executable.sort(key=_executable_stage_a_sort_key)
    pead_only.sort(key=_pead_shadow_sort_key)

    # Counterfactual vs Stage2 top_n (stage_a_score mixed book) — unchanged semantics.
    combined = sorted(list(candidates), key=_executable_stage_a_sort_key)
    rank_n = int(top_n) if int(top_n) > 0 else len(combined)
    top_slice = combined[:rank_n] if rank_n > 0 else []
    would_rank = sum(1 for c in top_slice if str(c.get("entry_family") or "") in {"pead_primary", "both"})

    # PEAD-native capacity arm: top-N by edge_score among PEAD-only admits.
    capacity_n = max(0, int(pead_capacity_top_n))
    capacity_slice = pead_only[:capacity_n] if capacity_n > 0 else []
    capacity_tickers = {str(c.get("ticker") or "").upper() for c in capacity_slice}

    shadow_cap = max(0, int(pead_shadow_max))
    if shadow_cap > 0:
        shadow_names = pead_only[:shadow_cap]
        truncated = max(0, len(pead_only) - len(shadow_names))
    else:
        shadow_names = []
        truncated = len(pead_only)
    return {
        "executable": executable,
        "pead_only": pead_only,
        "pead_primary_admitted": pead_admitted,
        "overlap_with_stage2": overlap,
        "pead_primary_would_rank_top_n": would_rank,
        "pead_primary_would_rank_capacity_top_n": len(capacity_slice),
        "pead_primary_capacity_rank_arm": (
            "top5_by_edge_score" if capacity_n == 5 else f"top{capacity_n}_by_edge_score"
        ),
        "pead_primary_capacity_rank_top_n": capacity_n,
        "pead_primary_shadow_truncated": truncated,
        "pead_primary_shadow_sort_key": "edge_score_desc,ticker_asc",
        "pead_primary_shadow_names": [
            _annotate_pead_shadow_name(
                {
                    "ticker": str(c.get("ticker") or ""),
                    "entry_family": "pead_primary",
                    "price": c.get("price"),
                    "sma_200": c.get("sma_200"),
                    "close_vs_sma200_pct": c.get("close_vs_sma200_pct"),
                    "stage_a_score": c.get("stage_a_score"),
                    "edge_score": c.get("edge_score"),
                    "pead_beat": c.get("pead_beat"),
                    "pead_surprise_pct": c.get("pead_surprise_pct"),
                    "capacity_top_n": str(c.get("ticker") or "").upper() in capacity_tickers,
                    "executable": False,
                }
            )
            for c in shadow_names
        ],
    }


def _shutdown_executor_safe(executor: Any, *, wait: bool, cancel_futures: bool) -> None:
    """Best-effort executor shutdown for real and monkeypatched executors."""
    shutdown = getattr(executor, "shutdown", None)
    if not callable(shutdown):
        return
    try:
        shutdown(wait=wait, cancel_futures=cancel_futures)
    except TypeError:
        shutdown(wait=wait)


def _cancel_future_safe(fut: Any) -> None:
    cancel = getattr(fut, "cancel", None)
    if callable(cancel):
        try:
            cancel()
        except Exception:
            return


def _scan_primary_provider_mode() -> str:
    """
    Controls whether fallback-provider candidates are filtered during scan.

    Values:
    - allow (default): keep fallback rows, annotate diagnostics.
    - hard: require primary provider for Stage A shortlist.
    """
    import os

    raw = (os.getenv("SCAN_PRIMARY_PROVIDER_MODE") or "allow").strip().lower()
    return raw if raw in {"allow", "hard"} else "allow"


def _scan_stage_a_one(
    ticker: str,
    auth: Any,
    winning_etfs: set[str],
    skill_dir: Path,
    breakout_enabled: bool,
    breakout_min_time: int,
    vcp_gate_mode: str,
    sector_gate_mode: str,
    vcp_penalty_points: float,
    sector_penalty_points: float,
    sector_unresolved_penalty_points: float,
    horizon_strategy_ids: list[str] | None = None,
    history_days: int | None = None,
    want_stage2: bool = True,
    want_pead: bool = False,
    want_breakout_quotes: bool = False,
    selected_strategy_ids: list[str] | None = None,
) -> dict[str, Any]:
    from core.horizon_strategies import STAGE_A_DEFAULT_HISTORY_DAYS
    from market_data import extract_schwab_live_price, get_current_quote, get_daily_history_with_meta
    from sector_strength import get_ticker_sector_etf
    from stage_analysis import (
        add_indicators,
        check_vcp_volume,
        compute_signal_components,
        evaluate_pead_primary_entry,
        is_stage_2,
        tag_entry_family,
    )

    try:
        lookback_days = int(history_days or STAGE_A_DEFAULT_HISTORY_DAYS)
        df, history_meta = get_daily_history_with_meta(ticker, days=lookback_days, auth=auth, skill_dir=skill_dir)
        provider = str(history_meta.get("provider") or "unknown")
        used_fallback = bool(history_meta.get("used_fallback"))
        if df.empty:
            return {
                "ok": False,
                "reason": "df_empty",
                "provider": provider,
                "used_fallback": used_fallback,
                "fallback_reason": history_meta.get("fallback_reason"),
            }
        if len(df) < 50:
            return {
                "ok": False,
                "reason": "too_few_candles",
                "provider": provider,
                "used_fallback": used_fallback,
                "fallback_reason": history_meta.get("fallback_reason"),
            }
        # Stale-bar gate: reject signals when the last daily bar is too old.
        # Stage 2 / VCP / breakout decisions anchor against the most recent
        # bar, so a stale feed silently compares today's live price against a
        # multi-day-old prior high.
        try:
            from datetime import date as _date

            last_idx = df.index[-1]
            if hasattr(last_idx, "date"):
                last_bar_date = last_idx.date()
            else:
                last_bar_date = _date.fromisoformat(str(last_idx)[:10])
            bar_age_days = (_date.today() - last_bar_date).days
            from config import get_scan_stage_a_max_bar_age_days

            max_age = int(get_scan_stage_a_max_bar_age_days(skill_dir))
            if bar_age_days > max_age:
                return {
                    "ok": False,
                    "reason": "bars_stale",
                    "provider": provider,
                    "used_fallback": used_fallback,
                    "fallback_reason": (
                        f"bars_stale_age_days_{bar_age_days}_gt_{max_age}_last_{last_bar_date.isoformat()}"
                    ),
                }
        except Exception as _e:
            LOG.debug("Stale-bar gate check failed for %s: %s", ticker, _e)
        df = add_indicators(df)
        breadth_probe: dict[str, Any] | None = None
        try:
            from config import get_shadow_setup_filter_enabled

            if get_shadow_setup_filter_enabled(skill_dir):
                from core.shadow_setup_filter import sma50_probe

                breadth_probe = sma50_probe(ticker, df)
        except Exception as _e:
            LOG.debug("Shadow setup breadth probe skipped for %s: %s", ticker, _e)
            breadth_probe = None

        def _stamp_breadth(payload: dict[str, Any]) -> dict[str, Any]:
            if breadth_probe is not None:
                payload["_shadow_breadth_probe"] = breadth_probe
            return payload

        stage2_ok = bool(is_stage_2(df, skill_dir)) if want_stage2 else False

        pead_mode_eff = "off"
        pead_configured = "off"
        pead_eval: dict[str, Any] | None = None
        pead_ok = False
        try:
            from config import (
                get_strategy_pead_primary_effective_mode,
                get_strategy_pead_primary_mode,
            )

            pead_configured = get_strategy_pead_primary_mode(skill_dir)
            pead_mode_eff = get_strategy_pead_primary_effective_mode(skill_dir)
            if want_pead and pead_mode_eff != "off":
                pead_eval = evaluate_pead_primary_entry(ticker, df, skill_dir=skill_dir)
                pead_ok = bool(pead_eval.get("admitted"))
        except Exception as _e:
            LOG.debug("PEAD-primary Stage A eval skipped for %s: %s", ticker, _e)
            pead_eval = None
            pead_ok = False

        horizon_hits: list[str] = []
        horizon_plugin_hits: list[dict[str, Any]] = []
        try:
            from core.horizon_strategies import selected_dual_admit_ids, selected_horizon_plugin_hits

            wanted_horizon = selected_dual_admit_ids(horizon_strategy_ids)
            if wanted_horizon:
                pullback_hit = False
                if "pullback" in wanted_horizon:
                    from strategy_plugins import evaluate_pullback_strategy

                    pb = evaluate_pullback_strategy(
                        signal={
                            "price": float(df["close"].iloc[-1]),
                            "sma_50": float(df["sma_50"].iloc[-1]) if "sma_50" in df.columns else 0.0,
                            "sma_200": float(df["sma_200"].iloc[-1]) if "sma_200" in df.columns else 0.0,
                        },
                        candidate={"df": df},
                        mode="shadow",
                    )
                    pullback_hit = bool(pb and pb.get("triggered"))
                horizon_plugin_hits = selected_horizon_plugin_hits(
                    df,
                    wanted_horizon,
                    pullback_triggered=pullback_hit,
                )
                horizon_hits = [str(h.get("name") or "") for h in horizon_plugin_hits if str(h.get("name") or "")]
        except Exception as _e:
            LOG.debug("Horizon Stage A eval skipped for %s: %s", ticker, _e)
            horizon_hits = []
            horizon_plugin_hits = []
        horizon_ok = bool(horizon_hits)

        if not stage2_ok and not pead_ok and not horizon_ok:
            # Preserve legacy stage2_fail counter; PEAD miss is tracked separately.
            pead_ran = bool(want_pead) and pead_mode_eff != "off"
            return _stamp_breadth(
                {
                    "ok": False,
                    "reason": "stage2_fail",
                    "provider": provider,
                    "used_fallback": used_fallback,
                    "fallback_reason": history_meta.get("fallback_reason"),
                    "pead_primary_evaluated": pead_ran,
                    "pead_primary_fail": pead_ran,
                    "pead_primary_eval": pead_eval,
                    "strategy_pead_primary_mode": pead_configured,
                    "strategy_pead_primary_effective_mode": pead_mode_eff,
                    "horizon_hits": horizon_hits,
                }
            )

        entry_family = tag_entry_family(stage2_ok=stage2_ok, pead_ok=pead_ok, horizon_ok=horizon_ok) or (
            "stage2" if stage2_ok else "pead_primary" if pead_ok else "horizon"
        )
        pead_only_admit = entry_family == "pead_primary"
        shadow_only_admit = pead_only_admit or entry_family == "horizon"

        entry_timing_at_stage2 = None
        try:
            from config import get_entry_timing_shadow_mode
            from stage_analysis import evaluate_entry_timing_shadow

            if get_entry_timing_shadow_mode(skill_dir) != "off":
                entry_timing_at_stage2 = evaluate_entry_timing_shadow(df, skill_dir)
        except Exception as _e:
            LOG.debug("Entry timing stage2 shadow skipped for %s: %s", ticker, _e)

        def _with_stage2_shadow(payload: dict[str, Any]) -> dict[str, Any]:
            if isinstance(entry_timing_at_stage2, dict):
                payload["entry_timing_at_stage2"] = entry_timing_at_stage2
            payload["pead_primary_evaluated"] = bool(want_pead) and pead_mode_eff != "off"
            if pead_eval is not None:
                payload["pead_primary_eval"] = pead_eval
            payload["strategy_pead_primary_mode"] = pead_configured
            payload["strategy_pead_primary_effective_mode"] = pead_mode_eff
            return _stamp_breadth(payload)

        vcp_ok = bool(check_vcp_volume(df, skill_dir))
        # Match backtest: VCP hard gate applies only to Stage-2 family admits.
        if not vcp_ok and vcp_gate_mode == "hard" and not shadow_only_admit:
            return _with_stage2_shadow(
                {
                    "ok": False,
                    "reason": "vcp_fail",
                    "provider": provider,
                    "used_fallback": used_fallback,
                    "fallback_reason": history_meta.get("fallback_reason"),
                }
            )

        sector_etf = get_ticker_sector_etf(ticker, skill_dir=skill_dir)
        if breadth_probe is not None:
            breadth_probe["sector_etf"] = sector_etf
        sector_unresolved = sector_etf is None
        sector_winning = sector_etf in winning_etfs if sector_etf is not None else False
        apply_sector_hard = sector_gate_mode == "hard" and not shadow_only_admit
        if sector_unresolved and apply_sector_hard:
            return _with_stage2_shadow(
                {
                    "ok": False,
                    "reason": "no_sector_etf",
                    "provider": provider,
                    "used_fallback": used_fallback,
                    "fallback_reason": history_meta.get("fallback_reason"),
                }
            )
        if (not sector_unresolved and not sector_winning) and apply_sector_hard:
            return _with_stage2_shadow(
                {
                    "ok": False,
                    "reason": "sector_not_winning",
                    "provider": provider,
                    "used_fallback": used_fallback,
                    "fallback_reason": history_meta.get("fallback_reason"),
                }
            )

        price = float(df["close"].iloc[-1])
        # The live quote is only needed to anchor an intraday breakout decision.
        # When breakout confirmation is disabled we skip the per-ticker quote
        # round-trip entirely (≈1 call/ticker across the broad universe), which
        # materially reduces Schwab 429 pressure. Use the strict live-only
        # extractor so a stale `closePrice` substitution cannot anchor a fresh
        # breakout decision (would compare today's high against yesterday's close).
        # PEAD-only admits skip breakout (backtest disables breakout for pead_primary).
        apply_breakout = bool(breakout_enabled) and not shadow_only_admit and bool(want_breakout_quotes)
        if apply_breakout:
            quote = get_current_quote(ticker, auth=auth, skill_dir=skill_dir)
            live = extract_schwab_live_price(quote) if isinstance(quote, dict) else None
            if live is not None:
                price = live

        prior_high = (
            float(df["high"].iloc[-2]) if len(df) >= 2 else float(df["high"].iloc[-1]) if len(df) >= 1 else price
        )
        if apply_breakout:
            from datetime import datetime
            from zoneinfo import ZoneInfo

            now_et = datetime.now(ZoneInfo("America/New_York"))
            current_minutes = now_et.hour * 60 + now_et.minute
            if current_minutes >= breakout_min_time:
                from config import get_breakout_confirm_bars

                breakout_confirm_bars = int(get_breakout_confirm_bars(skill_dir))
                breakout_ok = price >= prior_high
                # Multi-bar follow-through (BREAKOUT_CONFIRM_BARS >= 2): each
                # prior daily close must have held above its own previous
                # bar's high, mirroring the backtest's consecutive-bar check.
                if breakout_ok and breakout_confirm_bars >= 2 and len(df) >= breakout_confirm_bars + 1:
                    for j in range(1, breakout_confirm_bars):
                        if float(df["close"].iloc[-1 - j]) < float(df["high"].iloc[-2 - j]):
                            breakout_ok = False
                            break
                if not breakout_ok:
                    return _with_stage2_shadow(
                        {
                            "ok": False,
                            "reason": "breakout_not_confirmed",
                            "provider": provider,
                            "used_fallback": used_fallback,
                            "fallback_reason": history_meta.get("fallback_reason"),
                        }
                    )

        self_study_shadow_hit = False
        try:
            from config import get_daytime_llm_endpoint
            from engine_analysis import MIROFISH_PROMPT_VERSION, compute_seed_fingerprint, get_cached_conviction
            from self_study import resolve_self_study_floor

            floor = resolve_self_study_floor(skill_dir)
            if (
                not _is_research_entry_family(entry_family)
                and floor.min_conviction is not None
                and int(floor.min_conviction) > 0
                and floor.mode in {"shadow", "live"}
            ):
                fp = compute_seed_fingerprint(df, ticker, skill_dir)
                cached = get_cached_conviction(
                    ticker,
                    skill_dir=skill_dir,
                    max_age_hours=12,
                    seed_fingerprint=fp,
                    llm_model=get_daytime_llm_endpoint(skill_dir).model,
                    prompt_version=MIROFISH_PROMPT_VERSION,
                )
                if isinstance(cached, dict) and cached.get("conviction_score") is not None:
                    try:
                        cv = float(cached["conviction_score"])
                    except (TypeError, ValueError):
                        cv = None
                    if cv is not None and cv < float(floor.min_conviction):
                        if floor.mode == "live":
                            return _with_stage2_shadow(
                                {
                                    "ok": False,
                                    "reason": "self_study_low_cached_conviction",
                                    "provider": provider,
                                    "used_fallback": used_fallback,
                                    "fallback_reason": history_meta.get("fallback_reason"),
                                }
                            )
                        self_study_shadow_hit = True
        except Exception as _e:
            LOG.debug("Stage A self-study conviction gate skipped for %s: %s", ticker, _e)

        components = compute_signal_components(df, skill_dir=skill_dir)
        stage_a_score = float(components.get("score", 0) or 0)
        stage_a_penalties: list[str] = []
        if self_study_shadow_hit:
            stage_a_penalties.append("self_study_shadow_would_filter")
        if not vcp_ok:
            stage_a_score -= float(vcp_penalty_points)
            stage_a_penalties.append("vcp_fail")
        if sector_unresolved:
            stage_a_score -= float(sector_unresolved_penalty_points)
            stage_a_penalties.append("no_sector_etf")
        elif not sector_winning:
            stage_a_score -= float(sector_penalty_points)
            stage_a_penalties.append("sector_not_winning")
        try:
            from config import (
                get_signal_edge_shadow_mode,
                get_stage2_shadow_52w_pct,
                get_stage2_shadow_sma_upward_days,
            )

            if get_signal_edge_shadow_mode(skill_dir) != "off":
                shadow_pass = is_stage_2(
                    df,
                    skill_dir,
                    pct_min_override=get_stage2_shadow_52w_pct(skill_dir),
                    sma_upward_days_override=get_stage2_shadow_sma_upward_days(skill_dir),
                )
                if not shadow_pass:
                    stage_a_penalties.append("stage2_shadow_would_filter")
        except Exception as _e:
            LOG.debug("Stage 2 shadow tighten skipped for %s: %s", ticker, _e)
        try:
            from config import get_entry_timing_shadow_mode
            from stage_analysis import evaluate_entry_timing_shadow

            candidate_entry_shadow = None
            if get_entry_timing_shadow_mode(skill_dir) != "off":
                entry_shadow = entry_timing_at_stage2 or evaluate_entry_timing_shadow(df, skill_dir)
                candidate_entry_shadow = entry_shadow
                for reason in list(entry_shadow.get("would_filter_reasons") or []):
                    stage_a_penalties.append(f"entry_shadow_{reason}")
                from stage_analysis import entry_timing_blocks_stage_a

                if (not shadow_only_admit) and entry_timing_blocks_stage_a(entry_shadow, skill_dir):
                    return _with_stage2_shadow(
                        {
                            "ok": False,
                            "reason": "entry_timing_blocked",
                            "provider": provider,
                            "used_fallback": used_fallback,
                            "fallback_reason": history_meta.get("fallback_reason"),
                        }
                    )
        except Exception as _e:
            LOG.debug("Entry timing shadow skipped for %s: %s", ticker, _e)
            candidate_entry_shadow = None
        candidate_weekly_swing_buffer = None
        try:
            from stage_analysis import evaluate_weekly_swing_entry_buffer, weekly_swing_entry_buffer_blocks

            candidate_weekly_swing_buffer = evaluate_weekly_swing_entry_buffer(
                horizon_hits=horizon_hits,
                entry_shadow=candidate_entry_shadow if isinstance(candidate_entry_shadow, dict) else None,
                df=df,
                skill_dir=skill_dir,
            )
            if candidate_weekly_swing_buffer.get("applies") and candidate_weekly_swing_buffer.get("would_cut"):
                stage_a_penalties.append("weekly_swing_entry_buffer_would_cut")
            if weekly_swing_entry_buffer_blocks(candidate_weekly_swing_buffer):
                return _with_stage2_shadow(
                    {
                        "ok": False,
                        "reason": "weekly_swing_entry_buffer_blocked",
                        "provider": provider,
                        "used_fallback": used_fallback,
                        "fallback_reason": history_meta.get("fallback_reason"),
                        "weekly_swing_entry_buffer": candidate_weekly_swing_buffer,
                    }
                )
        except Exception as _e:
            LOG.debug("Weekly swing entry buffer skipped for %s: %s", ticker, _e)
            candidate_weekly_swing_buffer = None
        candidate_pts_52w_cap = None
        try:
            from config import get_pts_52w_cap_mode
            from stage_analysis import evaluate_pts_52w_cap, pts_52w_cap_blocks_stage_a

            if get_pts_52w_cap_mode(skill_dir) != "off":
                pts_raw = components.get("pts_52w") if isinstance(components, dict) else None
                candidate_pts_52w_cap = evaluate_pts_52w_cap(
                    float(pts_raw) if pts_raw is not None else None,
                    skill_dir,
                )
                for reason in list(candidate_pts_52w_cap.get("would_filter_reasons") or []):
                    stage_a_penalties.append(reason)
                if (not shadow_only_admit) and pts_52w_cap_blocks_stage_a(candidate_pts_52w_cap, skill_dir):
                    return _with_stage2_shadow(
                        {
                            "ok": False,
                            "reason": "pts_52w_cap_blocked",
                            "provider": provider,
                            "used_fallback": used_fallback,
                            "fallback_reason": history_meta.get("fallback_reason"),
                            "pts_52w_cap": candidate_pts_52w_cap,
                        }
                    )
        except Exception as _e:
            LOG.debug("pts_52w cap skipped for %s: %s", ticker, _e)
            candidate_pts_52w_cap = None
        candidate_early_stop_gate = None
        try:
            from config import get_early_stop_gate_mode
            from stage_analysis import early_stop_gate_blocks_stage_a, evaluate_early_stop_gate

            if get_early_stop_gate_mode(skill_dir) != "off":
                pts_raw = components.get("pts_52w") if isinstance(components, dict) else None
                buf_raw = None
                if isinstance(candidate_entry_shadow, dict):
                    buf_raw = candidate_entry_shadow.get("breakout_buffer_pct")
                candidate_early_stop_gate = evaluate_early_stop_gate(
                    pts_52w=float(pts_raw) if pts_raw is not None else None,
                    breakout_buffer_pct=float(buf_raw) if buf_raw is not None else None,
                    skill_dir=skill_dir,
                )
                for reason in list(candidate_early_stop_gate.get("would_filter_reasons") or []):
                    stage_a_penalties.append(reason)
                if (not shadow_only_admit) and early_stop_gate_blocks_stage_a(candidate_early_stop_gate, skill_dir):
                    return _with_stage2_shadow(
                        {
                            "ok": False,
                            "reason": "early_stop_gate_blocked",
                            "provider": provider,
                            "used_fallback": used_fallback,
                            "fallback_reason": history_meta.get("fallback_reason"),
                            "early_stop_gate": candidate_early_stop_gate,
                        }
                    )
        except Exception as _e:
            LOG.debug("early_stop gate skipped for %s: %s", ticker, _e)
            candidate_early_stop_gate = None
        stage_a_score = max(0.0, stage_a_score)
        latest_volume = float(df["volume"].iloc[-1]) if "volume" in df.columns else None
        avg_vol_50 = float(df["avg_vol_50"].iloc[-1]) if "avg_vol_50" in df.columns else None
        from stage_analysis import expansion_volume_ratio

        entry_expansion_volume_ratio = expansion_volume_ratio(df)
        sma_200 = round(float(df["sma_200"].iloc[-1]), 2)
        # Stage-A edge proxy for PEAD shadow capacity ranking only; Stage B overwrites
        # edge_score on executable shortlist names during enrichment.
        try:
            stage_a_edge = _stage_a_edge_score_proxy(
                stage_a_score=stage_a_score,
                components=components if isinstance(components, dict) else None,
                price=price,
                sma_200=sma_200,
                latest_volume=latest_volume,
                avg_vol_50=avg_vol_50,
                skill_dir=skill_dir,
            )
        except Exception as _e:
            LOG.debug("Stage A edge_score proxy skipped for %s: %s", ticker, _e)
            stage_a_edge = None
        candidate = {
            "ticker": ticker,
            "df": df,
            "price": price,
            "sector_etf": sector_etf,
            "sector_winning": bool(sector_winning),
            "breakout_confirmed": bool(price >= prior_high),
            "latest_volume": latest_volume,
            "avg_vol_50": avg_vol_50,
            "expansion_volume_ratio": entry_expansion_volume_ratio,
            "sma_50": round(float(df["sma_50"].iloc[-1]), 2),
            "sma_200": sma_200,
            "stage_a_score": stage_a_score,
            "edge_score": stage_a_edge,
            "score_components_stage_a": components,
            "stage_a_penalties": stage_a_penalties,
            "entry_timing_shadow": candidate_entry_shadow,
            "weekly_swing_entry_buffer": candidate_weekly_swing_buffer,
            "pts_52w_cap": candidate_pts_52w_cap,
            "early_stop_gate": candidate_early_stop_gate,
            "entry_family": entry_family,
            "executable": _pead_primary_is_executable(entry_family),
            "horizon_hits": list(horizon_hits),
            "horizon_plugin_hits": [
                {
                    "name": str(h.get("name") or ""),
                    "raw_score": h.get("raw_score"),
                    "meta": h.get("meta") if isinstance(h.get("meta"), dict) else {},
                }
                for h in horizon_plugin_hits
                if isinstance(h, dict)
            ],
            "selected_strategy_ids": [str(s) for s in (selected_strategy_ids or []) if str(s).strip()],
            "horizon_strategy_ids": [str(s) for s in (horizon_strategy_ids or []) if str(s).strip()],
            "pead_beat": (pead_eval or {}).get("pead_beat") if pead_eval else None,
            "pead_surprise_pct": (pead_eval or {}).get("pead_surprise_pct") if pead_eval else None,
            "data_provider": provider,
            "data_provider_primary": provider == "schwab",
            "used_fallback_data": used_fallback,
            "fallback_reason": history_meta.get("fallback_reason"),
        }
        try:
            from core.debate_grade import stamp_checklist_fields

            stamped = stamp_checklist_fields(
                df, skill_dir, include_points=False, include_vcp=False
            )
            candidate["vcp_present"] = bool(vcp_ok)
            for key in ("trend_stack_ok", "sma200_rising"):
                if key in stamped:
                    candidate[key] = stamped[key]
            try:
                from backtest import _resolve_stop_pct_for_entry

                candidate["stop_pct"] = float(_resolve_stop_pct_for_entry(df, len(df) - 1, skill_dir=skill_dir))
            except Exception as stop_exc:
                LOG.debug("Debate-grade stop skipped for %s: %s", ticker, stop_exc)
        except Exception as stamp_exc:
            LOG.debug("Debate-grade checklist skipped for %s: %s", ticker, stamp_exc)
        return _with_stage2_shadow({"ok": True, "candidate": candidate})
    except Exception as e:
        LOG.warning("Scan stage A error for %s: %s", ticker, e)
        return {
            "ok": False,
            "reason": "exceptions",
            "error": f"{ticker}: {e}",
            "provider": "unknown",
            "used_fallback": False,
            "fallback_reason": f"stage_a_exception:{type(e).__name__}",
        }


def _note_shadow_ticker(diagnostics: dict[str, Any], tag: str, ticker: str) -> None:
    from core.shadow_tags import note_shadow_ticker

    note_shadow_ticker(diagnostics, tag, ticker)


def _collect_shadow_breadth(diagnostics: dict[str, Any], ticker: str, out: dict[str, Any]) -> None:
    """Pull the breadth probe off a Stage A result before it is checkpointed."""
    if not isinstance(out, dict) or "_shadow_breadth_probe" not in out:
        return
    try:
        from core.shadow_setup_filter import take_breadth_probe

        samples = diagnostics.get("_shadow_breadth_samples")
        if not isinstance(samples, dict):
            samples = {}
            diagnostics["_shadow_breadth_samples"] = samples
        take_breadth_probe(out, samples, ticker)
    except Exception:
        LOG.debug("Shadow setup breadth collect skipped for %s", ticker)


def _collect_shadow_bar_features(diagnostics: dict[str, Any], ticker: str, out: dict[str, Any]) -> None:
    if not isinstance(out, dict) or "shadow_setup_probe" not in out:
        return
    try:
        from core.shadow_setup_filter import take_bar_probe

        features = diagnostics.get("_shadow_bar_features")
        if not isinstance(features, dict):
            features = {}
            diagnostics["_shadow_bar_features"] = features
        take_bar_probe(out, features, ticker)
    except Exception:
        LOG.debug("Shadow setup bar probe collect skipped for %s", ticker)


def _stamp_plugin_modes_for_shadow(diagnostics: dict[str, Any], skill_dir: Path) -> None:
    """Write wired plugin modes before the SPY 200-SMA early return.

    ``build_plugin_shadow_record`` treats a missing mode as off. This gate
    returns before the later mode writes, which labeled the harvest
    ``plugins_off``. The regime decision itself is unchanged.
    """
    try:
        from config import (
            get_correlation_guard_mode,
            get_entry_timing_shadow_mode,
            get_prob_rank_mode,
            get_rank_filter_v2_mode,
            get_regime_v2_mode,
            get_strategy_pead_primary_effective_mode,
            get_strategy_pead_primary_mode,
        )
    except Exception as exc:
        LOG.warning("Plugin mode stamp import failed: %s", exc)
        diagnostics["shadow_record_reason"] = "regime_blocked"
        return
    getters = (
        ("regime_v2_mode", get_regime_v2_mode),
        ("correlation_guard_mode", get_correlation_guard_mode),
        ("strategy_pead_primary_mode", get_strategy_pead_primary_mode),
        ("strategy_pead_primary_effective_mode", get_strategy_pead_primary_effective_mode),
        ("entry_timing_shadow_mode", get_entry_timing_shadow_mode),
        ("rank_filter_v2_mode", get_rank_filter_v2_mode),
        ("prob_rank_mode", get_prob_rank_mode),
    )
    for key, getter in getters:
        try:
            diagnostics[key] = getter(skill_dir)
        except Exception as exc:
            LOG.warning("Plugin mode stamp failed for %s: %s", key, exc)
    diagnostics["shadow_record_reason"] = "regime_blocked"


def _mark_shadow_regime_block(diagnostics: dict[str, Any], skill_dir: Path, reason: str) -> None:
    try:
        from core.shadow_setup_filter import log_regime_block

        log_regime_block(skill_dir, diagnostics, reason=reason)
    except Exception:
        LOG.debug("Shadow setup regime marker skipped")


def _drop_shadow_setup_scratch(diagnostics: dict[str, Any]) -> None:
    diagnostics.pop("_shadow_breadth_samples", None)
    diagnostics.pop("_shadow_bar_features", None)


def _persist_stage_a_shadow_row(skill_dir: Path, scan_id: str, ticker: str, out: dict[str, Any]) -> None:
    """Write a JSONL row when a Stage A admit trips a shadow filter."""
    from core.shadow_tags import append_shadow_tag_rows

    candidate = out.get("candidate") if isinstance(out.get("candidate"), dict) else {}
    penalties = [str(item) for item in (candidate.get("stage_a_penalties") or [])]
    weekly = candidate.get("weekly_swing_entry_buffer")
    if not isinstance(weekly, dict):
        weekly = out.get("weekly_swing_entry_buffer") if isinstance(out.get("weekly_swing_entry_buffer"), dict) else {}
    tags: list[str] = []
    if "stage2_shadow_would_filter" in penalties:
        tags.append("stage2")
    if any(item.startswith("entry_shadow_") for item in penalties) or bool(weekly.get("would_cut")):
        tags.append("entry_timing")
    if not tags and not weekly.get("would_cut"):
        return
    append_shadow_tag_rows(
        skill_dir,
        [
            {
                "record_type": "stage_a",
                "scan_id": scan_id,
                "ticker": str(ticker or "").upper(),
                "entry_family": candidate.get("entry_family"),
                "horizon_hits": list(candidate.get("horizon_hits") or []),
                "shadow_tags": tags,
                "stage_a_penalties": penalties,
                "weekly_swing_entry_buffer_would_cut": bool(weekly.get("would_cut")),
                "admitted": bool(out.get("ok")),
                "reason": None if out.get("ok") else out.get("reason"),
            }
        ],
    )


def _note_stage_a_outcome(
    ticker: str,
    out: dict[str, Any],
    *,
    diagnostics: dict[str, Any],
    data_failures: list[str],
    reason_keys: set[str],
    scan_id: str,
    skill_dir: Path,
    record_nonfatal: Callable[..., None] | None,
    count_decision: bool = True,
) -> None:
    """Count one Stage A decision. Does not admit the candidate into the shortlist."""
    _collect_shadow_breadth(diagnostics, ticker, out)
    if not count_decision:
        out = dict(out)
    if count_decision and out.get("pead_primary_evaluated"):
        diagnostics["pead_primary_evaluated"] = int(diagnostics.get("pead_primary_evaluated", 0) or 0) + 1
    if count_decision and out.get("pead_primary_fail"):
        diagnostics["pead_primary_fail"] = int(diagnostics.get("pead_primary_fail", 0) or 0) + 1
    if count_decision:
        _accumulate_provider_fallback_diagnostics(diagnostics, out)
        _accumulate_entry_shadow_stage2_diagnostics(diagnostics, out)
    reason = str(out.get("reason") or "exceptions")
    if out.get("ok"):
        candidate = out.get("candidate") if isinstance(out.get("candidate"), dict) else {}
        for penalty in list(candidate.get("stage_a_penalties") or []):
            if penalty == "vcp_fail":
                diagnostics["stage_a_vcp_would_filter"] = int(diagnostics.get("stage_a_vcp_would_filter", 0) or 0) + 1
            elif penalty == "sector_not_winning":
                diagnostics["stage_a_sector_would_filter"] = (
                    int(diagnostics.get("stage_a_sector_would_filter", 0) or 0) + 1
                )
            elif penalty == "no_sector_etf":
                diagnostics["stage_a_no_sector_would_filter"] = (
                    int(diagnostics.get("stage_a_no_sector_would_filter", 0) or 0) + 1
                )
            elif penalty == "self_study_shadow_would_filter":
                diagnostics["self_study_would_filter_cached"] = (
                    int(diagnostics.get("self_study_would_filter_cached", 0) or 0) + 1
                )
            elif penalty == "stage2_shadow_would_filter":
                diagnostics["stage2_shadow_would_filter"] = (
                    int(diagnostics.get("stage2_shadow_would_filter", 0) or 0) + 1
                )
                _note_shadow_ticker(diagnostics, "stage2", ticker)
            elif penalty == "entry_shadow_sma50_cushion_low":
                diagnostics["entry_shadow_would_filter_sma50_low"] = (
                    int(diagnostics.get("entry_shadow_would_filter_sma50_low", 0) or 0) + 1
                )
            elif penalty == "entry_shadow_sma50_extension_high":
                diagnostics["entry_shadow_would_filter_sma50_high"] = (
                    int(diagnostics.get("entry_shadow_would_filter_sma50_high", 0) or 0) + 1
                )
            elif penalty == "entry_shadow_breakout_buffer_low":
                diagnostics["entry_shadow_would_filter_breakout_buffer"] = (
                    int(diagnostics.get("entry_shadow_would_filter_breakout_buffer", 0) or 0) + 1
                )
                _note_shadow_ticker(diagnostics, "entry_timing", ticker)
            elif penalty == "pts_52w_cap_high":
                diagnostics["pts_52w_cap_would_filter"] = int(diagnostics.get("pts_52w_cap_would_filter", 0) or 0) + 1
            elif str(penalty).startswith("early_stop_"):
                diagnostics["early_stop_gate_would_filter"] = (
                    int(diagnostics.get("early_stop_gate_would_filter", 0) or 0) + 1
                )
        entry_shadow_hits = [
            p for p in list(candidate.get("stage_a_penalties") or []) if str(p).startswith("entry_shadow_")
        ]
        if entry_shadow_hits:
            diagnostics["entry_shadow_would_filter_any"] = (
                int(diagnostics.get("entry_shadow_would_filter_any", 0) or 0) + 1
            )
            if not any(str(item) == "entry_shadow_breakout_buffer_low" for item in entry_shadow_hits):
                _note_shadow_ticker(diagnostics, "entry_timing", ticker)
        weekly_buffer = candidate.get("weekly_swing_entry_buffer")
        if isinstance(weekly_buffer, dict) and weekly_buffer.get("applies"):
            diagnostics["weekly_swing_entry_buffer_mode"] = weekly_buffer.get("mode")
            diagnostics["weekly_swing_entry_buffer_evaluated"] = (
                int(diagnostics.get("weekly_swing_entry_buffer_evaluated", 0) or 0) + 1
            )
            if weekly_buffer.get("would_cut"):
                diagnostics["weekly_swing_entry_buffer_would_cut"] = (
                    int(diagnostics.get("weekly_swing_entry_buffer_would_cut", 0) or 0) + 1
                )
                _note_shadow_ticker(diagnostics, "weekly_swing_entry_buffer", ticker)
                _note_shadow_ticker(diagnostics, "entry_timing", ticker)
    elif count_decision and reason == "weekly_swing_entry_buffer_blocked":
        diagnostics["weekly_swing_entry_buffer_blocked"] = (
            int(diagnostics.get("weekly_swing_entry_buffer_blocked", 0) or 0) + 1
        )
        diagnostics["weekly_swing_entry_buffer_evaluated"] = (
            int(diagnostics.get("weekly_swing_entry_buffer_evaluated", 0) or 0) + 1
        )
        diagnostics["weekly_swing_entry_buffer_would_cut"] = (
            int(diagnostics.get("weekly_swing_entry_buffer_would_cut", 0) or 0) + 1
        )
        _note_shadow_ticker(diagnostics, "weekly_swing_entry_buffer", ticker)
        _note_shadow_ticker(diagnostics, "entry_timing", ticker)
    elif count_decision and reason == "stage_a_timeout":
        diagnostics["stage_a_timeouts"] += 1
        diagnostics["exceptions"] += 1
        if out.get("error"):
            data_failures.append(str(out["error"]))
    elif count_decision and reason == "exceptions":
        diagnostics["exceptions"] += 1
        diagnostics["stage_a_task_exceptions"] += 1
        if out.get("error"):
            data_failures.append(str(out["error"]))
    elif count_decision:
        if reason in reason_keys:
            diagnostics[reason] += 1
        if out.get("error"):
            data_failures.append(str(out["error"]))
    try:
        _persist_stage_a_shadow_row(skill_dir, scan_id, ticker, out)
    except Exception:
        LOG.debug("Stage A shadow tag log skipped for %s", ticker, exc_info=True)
    try:
        from feature_store import log_stage_a_result

        log_stage_a_result(
            scan_id=scan_id,
            ticker=ticker,
            result=out,
            regime_bucket=diagnostics.get("regime_v2_bucket"),
            skill_dir=skill_dir,
        )
    except Exception as exc:
        if record_nonfatal is not None:
            record_nonfatal(
                "stage_a_logging_failures",
                "Stage A feature-store logging failed for %s: %s",
                ticker,
                exc,
            )
        else:
            diagnostics["stage_a_logging_failures"] = int(diagnostics.get("stage_a_logging_failures", 0) or 0) + 1
            LOG.warning("Stage A feature-store logging failed for %s: %s", ticker, exc)


def _run_coverage_stage_a(
    *,
    watchlist: list[str],
    diagnostics: dict[str, Any],
    data_failures: list[str],
    reason_keys: set[str],
    scan_id: str,
    skill_dir: Path,
    record_nonfatal: Callable[..., None] | None,
    auth: Any,
    winning_etfs: set[str] | None,
    breakout_enabled: bool,
    breakout_min_time: int,
    vcp_gate_mode: str,
    sector_gate_mode: str,
    vcp_penalty_points: float,
    sector_penalty_points: float,
    sector_unresolved_penalty_points: float,
    strategy_ids: list[str] | None,
    scan_arms: dict[str, Any],
    stage_a_workers: int,
    stage_wall_budget_sec: float,
    task_timeout_sec: float,
) -> list[dict[str, Any]]:
    """Executable coverage first. Horizon history cannot cancel those decisions."""
    from config import get_scan_stage_a_max_stalls
    from core.horizon_strategies import executable_stage_a_history_days, stage_a_history_days
    from core.stage_a_coverage import (
        checkpoint_path,
        checkpoint_writes_enabled,
        clear_checkpoint,
        coverage_note,
        load_checkpoint,
        merge_horizon_candidates,
        reusable_from_checkpoint,
        run_stage_a_waves,
        save_checkpoint,
        session_date_et,
        universe_key,
    )

    horizon_ids = [str(s) for s in (scan_arms.get("want_horizon") or []) if str(s).strip()]
    want_stage2 = bool(scan_arms.get("want_stage2", True))
    want_pead = bool(scan_arms.get("want_pead"))
    want_horizon = bool(horizon_ids)
    run_executable = want_stage2 or want_pead
    executable_days = int(executable_stage_a_history_days())
    horizon_days = int(stage_a_history_days(strategy_ids)) if want_horizon else 0
    diagnostics["stage_a_history_days"] = executable_days
    diagnostics["executable_history_days"] = executable_days
    diagnostics["horizon_history_days"] = horizon_days
    diagnostics["horizon_arm"] = int(want_horizon)
    diagnostics["executable_arm"] = int(run_executable)
    selected_ids = [str(s) for s in (strategy_ids or []) if str(s).strip()]
    symbols = [str(t).upper().strip() for t in watchlist if str(t).strip()]
    key = universe_key(
        tickers=symbols,
        strategy_ids=selected_ids,
        executable_days=executable_days,
        horizon_days=horizon_days,
        want_stage2=want_stage2,
        want_pead=want_pead,
        want_horizon=want_horizon,
    )
    session_date = session_date_et()
    path = checkpoint_path(skill_dir)
    persist = checkpoint_writes_enabled(skill_dir)
    resumed_exec, resumed_horizon, _horizon_started = ({}, {}, False)
    if persist:
        resumed_exec, resumed_horizon, _horizon_started = reusable_from_checkpoint(
            load_checkpoint(path),
            universe_key_value=key,
            session_date=session_date,
        )
    diagnostics["stage_a_checkpoint_resumed"] = len(resumed_exec)

    winners = set(winning_etfs or [])
    max_stalls = int(get_scan_stage_a_max_stalls(skill_dir))

    def _note(ticker: str, out: dict[str, Any], *, count_decision: bool = True) -> None:
        _note_stage_a_outcome(
            ticker,
            out,
            diagnostics=diagnostics,
            data_failures=data_failures,
            reason_keys=reason_keys,
            scan_id=scan_id,
            skill_dir=skill_dir,
            record_nonfatal=record_nonfatal,
            count_decision=count_decision,
        )

    def _save(executable: dict[str, dict[str, Any]], horizon: dict[str, dict[str, Any]], started: bool) -> None:
        if not persist:
            return
        try:
            save_checkpoint(
                path,
                universe_key_value=key,
                session_date=session_date,
                executable=executable,
                horizon=horizon,
                horizon_started=started,
            )
        except Exception as exc:
            LOG.warning("Stage A checkpoint save failed: %s", exc)

    for ticker, result in resumed_exec.items():
        _note(ticker, result)

    executable_args = (
        auth,
        winners,
        skill_dir,
        breakout_enabled,
        breakout_min_time,
        vcp_gate_mode,
        sector_gate_mode,
        vcp_penalty_points,
        sector_penalty_points,
        sector_unresolved_penalty_points,
        [],
        executable_days,
        want_stage2,
        want_pead,
        bool(scan_arms.get("want_breakout_quotes")),
        selected_ids,
    )
    executable_results: dict[str, dict[str, Any]] = dict(resumed_exec)
    if run_executable:
        exec_report = run_stage_a_waves(
            symbols,
            _scan_stage_a_one,
            eval_args=executable_args,
            max_workers=stage_a_workers,
            wall_budget_sec=stage_wall_budget_sec,
            task_timeout_sec=task_timeout_sec,
            max_stalls=max_stalls,
            executor_cls=cf.ThreadPoolExecutor,
            as_completed=cf.as_completed,
            timeout_error=cf.TimeoutError,
            on_result=_note,
            on_wave=lambda results, _pending: _save(results, resumed_horizon, False),
            prior_results=resumed_exec,
        )
        executable_results = dict(exec_report["results"])
        diagnostics["stage_a_executable_waves"] = int(exec_report["waves"])
        diagnostics["stage_a_waves"] = int(diagnostics.get("stage_a_waves", 0) or 0) + int(exec_report["waves"])
        diagnostics["stage_a_stalls"] = int(diagnostics.get("stage_a_stalls", 0) or 0) + int(exec_report["stalls"])
        executable_unresolved = list(exec_report["unresolved"])
    else:
        executable_unresolved = []
        diagnostics["executable_coverage_complete"] = 1

    executable_complete = len(executable_unresolved) == 0
    diagnostics["executable_coverage_complete"] = int(executable_complete or not run_executable)
    diagnostics["stage_a_evaluated"] = len(symbols) - len(executable_unresolved) if run_executable else len(symbols)

    horizon_results: dict[str, dict[str, Any]] = {}
    horizon_unresolved: list[str] = []
    if want_horizon and executable_complete:
        horizon_results = dict(resumed_horizon)
        horizon_args = (
            auth,
            winners,
            skill_dir,
            breakout_enabled,
            breakout_min_time,
            vcp_gate_mode,
            sector_gate_mode,
            vcp_penalty_points,
            sector_penalty_points,
            sector_unresolved_penalty_points,
            horizon_ids,
            max(horizon_days, executable_days),
            False,
            False,
            False,
            selected_ids,
        )
        horizon_report = run_stage_a_waves(
            symbols,
            _scan_stage_a_one,
            eval_args=horizon_args,
            max_workers=stage_a_workers,
            wall_budget_sec=stage_wall_budget_sec,
            task_timeout_sec=task_timeout_sec,
            max_stalls=max_stalls,
            executor_cls=cf.ThreadPoolExecutor,
            as_completed=cf.as_completed,
            timeout_error=cf.TimeoutError,
            on_result=lambda ticker, out: _collect_shadow_breadth(diagnostics, ticker, out),
            on_wave=lambda results, _pending: _save(executable_results, results, True),
            prior_results=resumed_horizon,
        )
        horizon_results = dict(horizon_report["results"])
        horizon_unresolved = list(horizon_report["unresolved"])
        diagnostics["stage_a_horizon_waves"] = int(horizon_report["waves"])
        diagnostics["stage_a_waves"] = int(diagnostics.get("stage_a_waves", 0) or 0) + int(horizon_report["waves"])
        diagnostics["stage_a_stalls"] = int(diagnostics.get("stage_a_stalls", 0) or 0) + int(horizon_report["stalls"])
        for ticker in horizon_unresolved:
            data_failures.append(f"{ticker}: horizon stage_a timeout")
    elif want_horizon:
        horizon_unresolved = list(symbols)
        LOG.info(
            "Horizon sidecar deferred: executable coverage incomplete (%s names)",
            len(executable_unresolved),
        )

    horizon_complete = (not want_horizon) or len(horizon_unresolved) == 0
    diagnostics["horizon_coverage_complete"] = int(horizon_complete)
    diagnostics["horizon_unresolved"] = len(horizon_unresolved)
    note = coverage_note(
        watchlist=len(symbols),
        executable_requested=run_executable,
        executable_unresolved=len(executable_unresolved),
        horizon_requested=want_horizon,
        horizon_unresolved=len(horizon_unresolved),
    )
    diagnostics["coverage_note"] = note
    diagnostics["scan_partial"] = int(bool(note))
    if persist:
        if executable_complete and horizon_complete:
            clear_checkpoint(path)
        else:
            _save(executable_results, horizon_results, want_horizon and executable_complete)

    candidates = merge_horizon_candidates(executable_results, horizon_results)
    for candidate in candidates:
        if str(candidate.get("entry_family") or "").lower() != "horizon":
            continue
        ticker = str(candidate.get("ticker") or "")
        _note(ticker, {"ok": True, "candidate": candidate}, count_decision=False)
    for ticker, result in horizon_results.items():
        if str(result.get("reason") or "") != "weekly_swing_entry_buffer_blocked":
            continue
        _note(ticker, result)
    LOG.info(
        "Stage A coverage: executable_complete=%s horizon_complete=%s unresolved=%s waves=%s",
        int(executable_complete or not run_executable),
        int(horizon_complete),
        len(executable_unresolved),
        int(diagnostics.get("stage_a_waves", 0) or 0),
    )
    return candidates


def _scan_stage_b_enrich(
    candidate: dict[str, Any],
    auth: Any,
    skill_dir: Path,
    pullback_mode: str,
    sec_enrichment_enabled: bool,
    sec_tagging_enabled: bool,
    sec_shadow_mode: bool,
    sec_score_hint_enabled: bool,
    sec_cache_hours: float,
    edgar_user_agent: str,
    forensic_enabled: bool,
    forensic_filter_mode: str,
    forensic_cache_hours: float,
    forensic_sloan_max: float,
    forensic_beneish_max: float,
    forensic_altman_min: float,
    pead_enabled: bool,
    pead_lookback_days: int,
    pead_score_boost: float,
    pead_score_boost_large: float,
    pead_score_penalty: float,
    pead_score_penalty_large: float,
    guidance_score_enabled: bool,
    guidance_score_boost: float,
    guidance_score_penalty: float,
    sec_filing_cache_hours: float,
    sec_filing_max_chars: int,
    prediction_market_engine: Any,
    prediction_market_mode: str,
    scan_started_at: datetime,
    regime_is_bullish: bool | None,
    mgmt_integrity_mode: str = "off",
    mgmt_integrity_filter_min_score: int = 50,
    session_data_quality: str | None = None,
) -> dict[str, Any]:
    from stage_analysis import compute_signal_components

    ticker = str(candidate.get("ticker") or "").upper()
    df = candidate.get("df")
    if df is None:
        return {"ok": False, "error": f"{ticker}: missing candidate dataframe", "diag": {"stage_b_exceptions": 1}}

    diag_delta: dict[str, int] = {
        "stage_b_processed": 1,
        "sec_tagged_signals": 0,
        "sec_recent_8k_count": 0,
        "sec_high_risk_tag_count": 0,
        "sec_data_failures": 0,
        "sec_score_hint_shadow_adjustments": 0,
        "sec_score_hint_applied_count": 0,
        "advisory_scored": 0,
        "advisory_high_confidence": 0,
        "advisory_medium_confidence": 0,
        "advisory_low_confidence": 0,
        "mgmt_integrity_scored": 0,
        "mgmt_integrity_high": 0,
        "mgmt_integrity_medium": 0,
        "mgmt_integrity_low": 0,
        "mgmt_integrity_would_filter": 0,
        "mgmt_integrity_unavailable": 0,
        "mgmt_integrity_errors": 0,
        "low_breakout_volume": 0,
        "weak_mirofish_alignment": 0,
        "forensic_sloan_flags": 0,
        "forensic_beneish_flags": 0,
        "forensic_altman_flags": 0,
        "pead_boosted": 0,
        "pead_penalized": 0,
        "guidance_boosted": 0,
        "prediction_market_processed": 0,
        "prediction_market_applied": 0,
        "prediction_market_skipped": 0,
        "prediction_market_errors": 0,
        "stage_b_exceptions": 0,
    }
    try:
        # MiroFish simulation: use cache if fresh, else run and cache
        mirofish_result = None
        try:
            from config import get_daytime_llm_endpoint
            from engine_analysis import (
                MIROFISH_PROMPT_VERSION,
                MarketSimulation,
                cache_conviction,
                compute_seed_fingerprint,
                get_cached_conviction,
                public_mirofish_view,
            )

            seed_fingerprint = compute_seed_fingerprint(df, ticker, skill_dir)
            expected_model = get_daytime_llm_endpoint(skill_dir).model
            cached = get_cached_conviction(
                ticker,
                skill_dir=skill_dir,
                max_age_hours=12,
                seed_fingerprint=seed_fingerprint,
                llm_model=expected_model,
                prompt_version=MIROFISH_PROMPT_VERSION,
            )
            if cached:
                mirofish_result = public_mirofish_view(cached)
            else:
                sim = MarketSimulation(
                    ticker,
                    seed_df=df,
                    auth=auth,
                    skill_dir=skill_dir,
                    regime_is_bullish=regime_is_bullish,
                )
                result = sim.run()
                # Only cache when we actually got an opinion. An "unavailable"
                # result (no LLM key, transient network failure, etc.) returns
                # conviction_score=None — caching that would mask a real
                # MiroFish run for the next 12h cache window even after the
                # operator fixes their API key. Re-running each scan in that
                # case is cheap because the MarketSimulation will short-circuit
                # again until the LLM is reachable.
                if result.get("conviction_score") is not None:
                    cache_conviction(ticker, result, skill_dir=skill_dir)
                mirofish_result = public_mirofish_view(result)
        except Exception as e:
            LOG.warning("MiroFish for %s: %s", ticker, e)

        components = compute_signal_components(
            df,
            mirofish_conviction=mirofish_result.get("conviction_score") if mirofish_result else None,
            mirofish_result=mirofish_result,
            skill_dir=skill_dir,
        )
        score = float(components["score"] or 0.0)
        latest_volume = candidate.get("latest_volume")
        avg_vol_50 = candidate.get("avg_vol_50")
        sec_risk_tag = "unknown"
        sec_recent_8k = False
        sec_filing_recency_days = None
        sec_risk_reasons: list[str] = []
        sec_score_hint_delta = 0.0

        if sec_enrichment_enabled and sec_tagging_enabled:
            try:
                from sec_enrichment import fetch_sec_snapshot

                sec_snapshot = fetch_sec_snapshot(
                    ticker,
                    skill_dir=skill_dir,
                    user_agent=edgar_user_agent,
                    cache_hours=sec_cache_hours,
                    enabled=True,
                )
                if sec_snapshot.get("ok"):
                    diag_delta["sec_tagged_signals"] += 1
                    sec_risk_tag = sec_snapshot.get("risk_tag", "unknown") or "unknown"
                    sec_recent_8k = bool(sec_snapshot.get("recent_8k", False))
                    sec_filing_recency_days = sec_snapshot.get("filing_recency_days")
                    sec_risk_reasons = sec_snapshot.get("risk_reasons", []) or []
                    if sec_recent_8k:
                        diag_delta["sec_recent_8k_count"] += 1
                    if sec_risk_tag == "high":
                        diag_delta["sec_high_risk_tag_count"] += 1
                    if sec_score_hint_enabled:
                        sec_score_hint_delta = _sec_score_hint_delta(sec_risk_tag, sec_filing_recency_days)
                        if sec_score_hint_delta != 0:
                            if sec_shadow_mode:
                                diag_delta["sec_score_hint_shadow_adjustments"] += 1
                            else:
                                score = max(0.0, min(100.0, score + sec_score_hint_delta))
                                diag_delta["sec_score_hint_applied_count"] += 1
                else:
                    diag_delta["sec_data_failures"] += 1
            except Exception as e:
                LOG.debug("SEC tag failed for %s: %s", ticker, e)
                diag_delta["sec_data_failures"] += 1

        forensic_snapshot = None
        forensic_flags: list[str] = []
        forensic_sloan = None
        forensic_beneish = None
        forensic_altman = None
        if forensic_enabled:
            try:
                from forensic_accounting import compute_forensic_snapshot

                forensic_snapshot = compute_forensic_snapshot(
                    ticker,
                    skill_dir=skill_dir,
                    cache_hours=forensic_cache_hours,
                    sloan_max=forensic_sloan_max,
                    beneish_max=forensic_beneish_max,
                    altman_min=forensic_altman_min,
                )
                forensic_flags = list(forensic_snapshot.get("forensic_flags", []) or [])
                sloan_payload = forensic_snapshot.get("sloan") or {}
                beneish_payload = forensic_snapshot.get("beneish") or {}
                altman_payload = forensic_snapshot.get("altman") or {}
                forensic_sloan = sloan_payload.get("sloan_ratio")
                forensic_beneish = beneish_payload.get("m_score")
                forensic_altman = altman_payload.get("z_score")
                if "sloan_high" in forensic_flags:
                    diag_delta["forensic_sloan_flags"] += 1
                if "beneish_manipulator" in forensic_flags:
                    diag_delta["forensic_beneish_flags"] += 1
                if "altman_distress" in forensic_flags:
                    diag_delta["forensic_altman_flags"] += 1
            except Exception as e:
                LOG.debug("Forensic enrichment failed for %s: %s", ticker, e)

        pead_info = None
        pead_surprise_pct = None
        pead_beat = None
        pead_score_delta = 0.0
        if pead_enabled:
            try:
                from earnings_signal import check_recent_earnings

                pead_info = check_recent_earnings(ticker, lookback_days=pead_lookback_days)
                if pead_info and pead_info.get("had_recent_earnings"):
                    pead_surprise_pct = pead_info.get("surprise_pct")
                    pead_beat = pead_info.get("beat")
                    if pead_surprise_pct is not None:
                        s = float(pead_surprise_pct)
                        if s > 0.15:
                            pead_score_delta = float(pead_score_boost_large)
                        elif s > 0.05:
                            pead_score_delta = float(pead_score_boost)
                        elif s < -0.15:
                            pead_score_delta = -abs(float(pead_score_penalty_large))
                        elif s < 0:
                            pead_score_delta = -abs(float(pead_score_penalty))
            except Exception as e:
                LOG.debug("PEAD enrichment failed for %s: %s", ticker, e)

        guidance_signal = "neutral"
        guidance_score_delta = 0.0
        if guidance_score_enabled and sec_enrichment_enabled:
            try:
                from sec_filing_compare import analyze_latest_filing_for_ticker

                filing_analysis = analyze_latest_filing_for_ticker(
                    ticker=ticker,
                    form_type="10-Q",
                    user_agent=edgar_user_agent,
                    skill_dir=skill_dir,
                    cache_hours=sec_filing_cache_hours,
                    max_chars=sec_filing_max_chars,
                    enable_llm=False,
                )
                if filing_analysis.get("ok"):
                    guidance_signal = str(filing_analysis.get("guidance_signal", "neutral") or "neutral").lower()
                    if guidance_signal == "positive":
                        guidance_score_delta = float(guidance_score_boost)
                    elif guidance_signal == "negative":
                        guidance_score_delta = -abs(float(guidance_score_penalty))
            except Exception as e:
                LOG.debug("Guidance score enrichment failed for %s: %s", ticker, e)

        total_new_delta = pead_score_delta + guidance_score_delta
        if total_new_delta != 0:
            if sec_shadow_mode or forensic_filter_mode == "shadow":
                diag_delta["sec_score_hint_shadow_adjustments"] += 1
            else:
                score = max(0.0, min(100.0, score + total_new_delta))
                if pead_score_delta > 0:
                    diag_delta["pead_boosted"] += 1
                elif pead_score_delta < 0:
                    diag_delta["pead_penalized"] += 1
                if guidance_score_delta != 0:
                    diag_delta["guidance_boosted"] += 1

        weak_breakout_volume_shadow = False
        if avg_vol_50 and latest_volume and latest_volume < avg_vol_50:
            diag_delta["low_breakout_volume"] += 1
            weak_breakout_volume_shadow = True
        weak_mirofish_shadow = False
        if mirofish_result:
            bt = mirofish_result.get("bull_trap_probability")
            cont = mirofish_result.get("continuation_probability")
            try:
                if bt is not None and cont is not None and float(bt) >= float(cont):
                    diag_delta["weak_mirofish_alignment"] += 1
                    weak_mirofish_shadow = True
            except (TypeError, ValueError):
                pass

        signal_row = {
            "ticker": ticker,
            "price": round(float(candidate.get("price") or 0.0), 2),
            "sector_etf": candidate.get("sector_etf"),
            "sector_winning": bool(candidate.get("sector_winning")),
            "sma_50": candidate.get("sma_50"),
            "sma_200": candidate.get("sma_200"),
            "mirofish_summary": mirofish_result.get("summary") if mirofish_result else None,
            "mirofish_conviction": mirofish_result.get("conviction_score") if mirofish_result else None,
            "mirofish_disagreement": mirofish_result.get("mirofish_disagreement") if mirofish_result else None,
            "mirofish_llm_provider": mirofish_result.get("llm_provider") if mirofish_result else None,
            "mirofish_llm_model": mirofish_result.get("llm_model") if mirofish_result else None,
            "agent_weighting": mirofish_result.get("agent_weighting") if mirofish_result else None,
            "mirofish_result": mirofish_result,
            "signal_score": score,
            "score_components": components,
            "latest_volume": latest_volume,
            "avg_vol_50": avg_vol_50,
            "expansion_volume_ratio": candidate.get("expansion_volume_ratio"),
            "recent_8k": sec_recent_8k,
            "filing_recency_days": sec_filing_recency_days,
            "sec_risk_tag": sec_risk_tag,
            "sec_risk_reasons": sec_risk_reasons,
            "sec_score_hint_delta": sec_score_hint_delta,
            "forensic_sloan": forensic_sloan,
            "forensic_beneish": forensic_beneish,
            "forensic_altman": forensic_altman,
            "forensic_flags": forensic_flags,
            "pead_surprise_pct": pead_surprise_pct,
            "pead_beat": pead_beat,
            "pead_score_delta": pead_score_delta,
            "guidance_signal": guidance_signal,
            "guidance_score_delta": guidance_score_delta,
            "breakout_confirmed": bool(candidate.get("breakout_confirmed")),
            "entry_family": candidate.get("entry_family") or "stage2",
            "executable": bool(
                candidate["executable"]
                if "executable" in candidate
                else _pead_primary_is_executable(candidate.get("entry_family") or "stage2")
            ),
            "data_provider": candidate.get("data_provider"),
            "data_provider_primary": bool(candidate.get("data_provider_primary")),
            "used_fallback_data": bool(candidate.get("used_fallback_data")),
            "fallback_reason": candidate.get("fallback_reason"),
            "_data_quality": session_data_quality or candidate.get("data_quality"),
            "entry_timing_shadow": candidate.get("entry_timing_shadow"),
            "weekly_swing_entry_buffer": candidate.get("weekly_swing_entry_buffer"),
            "horizon_hits": list(candidate.get("horizon_hits") or []),
            "stage_a_penalties": list(candidate.get("stage_a_penalties") or []),
            "weak_breakout_volume_shadow": weak_breakout_volume_shadow,
            "weak_mirofish_shadow": weak_mirofish_shadow,
            "pts_52w_cap": candidate.get("pts_52w_cap"),
            "early_stop_gate": candidate.get("early_stop_gate"),
            "sec_score_hint_applied": bool(sec_score_hint_delta) and not sec_shadow_mode,
            "trend_stack_ok": candidate.get("trend_stack_ok"),
            "sma200_rising": candidate.get("sma200_rising"),
            "vcp_present": candidate.get("vcp_present"),
            "stop_pct": candidate.get("stop_pct"),
        }
        # Dated business observation for this scan only. Backtests do not stamp this.
        if isinstance(forensic_snapshot, dict) and forensic_snapshot.get("ok"):
            signal_row["forensic_observed"] = True
        if str(sec_risk_tag).lower() in {"low", "medium", "high"} or signal_row.get("forensic_observed") is True:
            signal_row["business_as_of"] = datetime.now(timezone.utc).date().isoformat()
        advisory_payload: dict[str, Any] | None = None
        try:
            from advisory_model import score_signal_advisory

            advisory = score_signal_advisory(signal_row, skill_dir=skill_dir, window=df)
            if advisory is not None:
                adv_dict = advisory.to_dict()
                signal_row["advisory"] = adv_dict
                advisory_payload = adv_dict
                diag_delta["advisory_scored"] += 1
                bucket = str(adv_dict.get("confidence_bucket", "low")).lower()
                if bucket == "high":
                    diag_delta["advisory_high_confidence"] += 1
                elif bucket == "medium":
                    diag_delta["advisory_medium_confidence"] += 1
                else:
                    diag_delta["advisory_low_confidence"] += 1
        except Exception as e:
            LOG.debug("Advisory scoring skipped for %s: %s", ticker, e)

        # Management integrity (OFF|SHADOW|LIVE). SHADOW attaches scorecard
        # evidence; LIVE score nudges stay deferred until packet lift is proven.
        if mgmt_integrity_mode != "off" and sec_enrichment_enabled:
            try:
                from management_integrity import fetch_management_integrity_snapshot

                mi_snap = fetch_management_integrity_snapshot(
                    ticker,
                    skill_dir=skill_dir,
                    user_agent=edgar_user_agent,
                    cache_hours=sec_filing_cache_hours,
                    max_chars=sec_filing_max_chars,
                )
                if mi_snap:
                    signal_row["management_integrity"] = mi_snap
                    diag_delta["mgmt_integrity_scored"] += 1
                    bucket = str(mi_snap.get("score_bucket") or "unknown").lower()
                    if bucket == "high":
                        diag_delta["mgmt_integrity_high"] += 1
                    elif bucket == "medium":
                        diag_delta["mgmt_integrity_medium"] += 1
                    else:
                        diag_delta["mgmt_integrity_low"] += 1
                    score_val = mi_snap.get("score")
                    try:
                        if score_val is not None and int(score_val) < int(mgmt_integrity_filter_min_score):
                            if mgmt_integrity_mode == "shadow":
                                diag_delta["mgmt_integrity_would_filter"] += 1
                                mi_snap["shadow_action"] = "would_filter"
                            elif mgmt_integrity_mode == "live":
                                mi_snap["shadow_action"] = "would_filter"
                    except (TypeError, ValueError):
                        pass
                else:
                    diag_delta["mgmt_integrity_unavailable"] += 1
            except Exception as e:
                diag_delta["mgmt_integrity_errors"] += 1
                LOG.debug("Management integrity skipped for %s: %s", ticker, e)

        prediction_eval = None
        if prediction_market_mode != "off" and prediction_market_engine is not None:
            diag_delta["prediction_market_processed"] += 1
            try:
                from config import get_pred_market_min_baseline_score
                from prediction_market import apply_overlay_to_signal

                prediction_eval = prediction_market_engine.evaluate(
                    ticker=ticker,
                    as_of=scan_started_at,
                    regime_is_bullish=regime_is_bullish,
                )
                min_baseline_score = float(get_pred_market_min_baseline_score(skill_dir))
                if float(score) < min_baseline_score:
                    signal_row["prediction_market"] = {
                        "status": "skipped",
                        "provider": prediction_eval.provider,
                        "mode": prediction_market_mode,
                        "reason": "baseline_quality_low",
                        "matched_event_id": prediction_eval.matched_event_id,
                        "matched_event_name": prediction_eval.matched_event_name,
                        "features": prediction_eval.features,
                        "overlay": {
                            "mode": prediction_market_mode,
                            "confidence": 0.0,
                            "score_delta": 0.0,
                            "size_multiplier": 1.0,
                            "advisory_delta": 0.0,
                            "applied": False,
                        },
                        "exclusion_reasons": ["baseline_quality_low"],
                    }
                    signal_row["prediction_market_size_multiplier"] = 1.0
                    diag_delta["prediction_market_skipped"] += 1
                else:
                    signal_row = apply_overlay_to_signal(
                        signal=signal_row,
                        evaluation=prediction_eval,
                        advisory=advisory_payload,
                    )
                    if prediction_eval.status == "ok" and bool(prediction_eval.overlay.get("applied")):
                        diag_delta["prediction_market_applied"] += 1
                    elif prediction_eval.status == "ok":
                        diag_delta["prediction_market_skipped"] += 1
                    elif prediction_eval.status == "error":
                        diag_delta["prediction_market_errors"] += 1
                        reason = prediction_eval.reason or "unknown"
                        LOG.warning("Prediction-market enrichment error for %s: %s", ticker, reason)
                    else:
                        diag_delta["prediction_market_skipped"] += 1
            except Exception as e:
                diag_delta["prediction_market_errors"] += 1
                LOG.warning("Prediction-market overlay failed for %s: %s", ticker, e)
                signal_row["prediction_market"] = {
                    "status": "error",
                    "provider": "unknown",
                    "mode": prediction_market_mode,
                    "reason": "overlay_exception",
                    "matched_event_id": None,
                    "matched_event_name": None,
                    "features": {},
                    "overlay": {
                        "mode": prediction_market_mode,
                        "confidence": 0.0,
                        "score_delta": 0.0,
                        "size_multiplier": 1.0,
                        "advisory_delta": 0.0,
                        "applied": False,
                    },
                    "exclusion_reasons": ["overlay_exception"],
                }
        else:
            signal_row["prediction_market"] = {
                "status": "disabled",
                "provider": "off",
                "mode": "off",
                "reason": "feature_off",
                "matched_event_id": None,
                "matched_event_name": None,
                "features": {},
                "overlay": {
                    "mode": "off",
                    "confidence": 0.0,
                    "score_delta": 0.0,
                    "size_multiplier": 1.0,
                    "advisory_delta": 0.0,
                    "applied": False,
                },
                "exclusion_reasons": ["feature_off"],
            }
            signal_row["prediction_market_size_multiplier"] = 1.0

        try:
            from strategy_plugins import build_default_strategy_plugins

            signal_row["strategy_plugins"] = build_default_strategy_plugins(
                signal=signal_row,
                candidate=candidate,
                pullback_mode=pullback_mode,
            )
        except Exception as e:
            LOG.debug("Strategy plugin evaluation skipped for %s: %s", ticker, e)

        signal_row = _apply_score_stack(signal_row)
        try:
            from core.research_wave import annotate_research_wave

            notes = annotate_research_wave(signal_row, skill_dir=skill_dir, df=df)
            for key, count in notes.items():
                if count:
                    diag_delta[key] = int(diag_delta.get(key, 0) or 0) + int(count)
            abstain = signal_row.get("mirofish_abstain") if isinstance(signal_row.get("mirofish_abstain"), dict) else {}
            if abstain.get("mode") == "live" and abstain.get("would"):
                signal_row = _apply_score_stack(signal_row)
        except Exception as e:
            LOG.debug("Research-wave annotation skipped for %s: %s", ticker, e)
        # Prob-rank shadow/live: score from Stage-B bars (selection applied later in cohort).
        try:
            from config import get_prob_rank_mode
            from research.runtime import score_signal_with_bars

            if get_prob_rank_mode(skill_dir) != "off":
                block = score_signal_with_bars(signal_row, df, skill_dir=skill_dir)
                if block is not None:
                    diag_delta["prob_rank_scored"] = int(diag_delta.get("prob_rank_scored", 0) or 0) + 1
                else:
                    diag_delta["prob_rank_score_failed"] = int(diag_delta.get("prob_rank_score_failed", 0) or 0) + 1
        except Exception as e:
            LOG.debug("prob-rank Stage B scoring skipped for %s: %s", ticker, e)
            diag_delta["prob_rank_score_failed"] = int(diag_delta.get("prob_rank_score_failed", 0) or 0) + 1
        # Setup confidence shadow: needs the same PIT registry features as prob-rank.
        try:
            _attach_setup_confidence(signal_row, df, skill_dir, diag_delta)
        except Exception as e:
            LOG.debug("setup-confidence Stage B scoring skipped for %s: %s", ticker, e)
            diag_delta["confidence_rank_score_failed"] = (
                int(diag_delta.get("confidence_rank_score_failed", 0) or 0) + 1
            )
        try:
            from stage_analysis import completed_session_volume

            volume_note = completed_session_volume(df)
            signal_row["volume_bar"] = volume_note.get("volume_bar")
            signal_row["expansion_volume_ratio_completed"] = volume_note.get(
                "expansion_volume_ratio_completed"
            )
        except Exception as volume_exc:
            LOG.debug("Completed-session volume note skipped for %s: %s", ticker, volume_exc)
        result = {"ok": True, "signal": signal_row, "diag": diag_delta}
        try:
            from config import get_shadow_setup_filter_enabled

            if get_shadow_setup_filter_enabled(skill_dir):
                from core.shadow_setup_filter import bar_features

                probe = bar_features(df)
                if probe is not None:
                    result["shadow_setup_probe"] = probe
        except Exception as _e:
            LOG.debug("Shadow setup bar features skipped for %s: %s", ticker, _e)
        return result
    except Exception as e:
        diag_delta["stage_b_exceptions"] += 1
        return {"ok": False, "error": f"{ticker}: {e}", "diag": diag_delta}


def _attach_setup_confidence(
    signal_row: dict[str, Any],
    df: Any,
    skill_dir: Path,
    diag_delta: dict[str, Any],
) -> None:
    """Attach the shadow survival readout from Stage-B bars. Never sorts or drops.

    ``live`` is refused: walk-forward showed the blend clears the PF floors but
    does not beat `pts_52w` alone by a meaningful margin.
    """
    from config import get_confidence_rank_artifact, get_confidence_rank_mode

    mode = get_confidence_rank_mode(skill_dir)
    if mode == "off":
        return
    if mode == "live":
        diag_delta["confidence_rank_skipped"] = "live_not_approved"
        return

    from core.scoring_confidence import load_confidence_artifact, score_setup_confidence

    artifact = load_confidence_artifact(skill_dir, get_confidence_rank_artifact(skill_dir))
    if artifact is None:
        diag_delta["confidence_rank_skipped"] = "artifact_missing"
        return

    from research.feature_engine import compute_feature_row, window_asof

    pit = window_asof(df, df.index[-1])
    feature_row = compute_feature_row(
        ticker=str(signal_row.get("ticker") or "").upper(),
        df=pit,
        asof_date=str(pit.index[-1].date()),
        require_stage2=False,
        skill_dir=skill_dir,
        bar_provider=str(signal_row.get("data_provider") or "") or None,
    )
    sort_before = signal_row.get("sort_score")
    block = score_setup_confidence(signal_row, artifact, feature_row=feature_row)
    if block is None:
        diag_delta["confidence_rank_unscored"] = int(diag_delta.get("confidence_rank_unscored", 0) or 0) + 1
        return
    signal_row.update(block)
    # Shadow must never retarget the live sort.
    signal_row["sort_score"] = sort_before
    diag_delta["confidence_rank_scored"] = int(diag_delta.get("confidence_rank_scored", 0) or 0) + 1


def _accumulate_provider_fallback_diagnostics(
    diagnostics: dict[str, Any],
    out: dict[str, Any],
) -> None:
    """Track provider/fallback accounting in one place for consistency."""
    candidate = out.get("candidate") or {}
    provider = str(out.get("provider") or candidate.get("data_provider") or "unknown").strip().lower()
    used_fallback = bool(out.get("used_fallback", candidate.get("used_fallback_data", False)))
    fb_reason = str(out.get("fallback_reason") or candidate.get("fallback_reason") or "").strip()

    if provider == "schwab":
        diagnostics["data_provider_primary_count"] += 1
        if used_fallback or fb_reason:
            diagnostics["fallback_inconsistent_count"] = int(diagnostics.get("fallback_inconsistent_count", 0) or 0) + 1
    elif provider == "yfinance":
        diagnostics["data_provider_fallback_count"] = int(diagnostics.get("data_provider_fallback_count", 0) or 0) + 1
        if not fb_reason:
            diagnostics["fallback_reason_missing_count"] = (
                int(diagnostics.get("fallback_reason_missing_count", 0) or 0) + 1
            )
        if not used_fallback:
            diagnostics["fallback_inconsistent_count"] = int(diagnostics.get("fallback_inconsistent_count", 0) or 0) + 1
    else:
        diagnostics["data_provider_unknown_count"] += 1
        if used_fallback and not fb_reason:
            diagnostics["fallback_reason_missing_count"] = (
                int(diagnostics.get("fallback_reason_missing_count", 0) or 0) + 1
            )


def _accumulate_entry_shadow_stage2_diagnostics(
    diagnostics: dict[str, Any],
    out: dict[str, Any],
) -> None:
    """Count entry-timing shadow on the Stage 2 pass universe (broader than Stage A keeps)."""
    shadow = out.get("entry_timing_at_stage2")
    if not isinstance(shadow, dict):
        return
    diagnostics["entry_shadow_stage2_evaluated"] = int(diagnostics.get("entry_shadow_stage2_evaluated", 0) or 0) + 1
    if not bool(shadow.get("would_filter")):
        return
    diagnostics["entry_shadow_stage2_would_filter_any"] = (
        int(diagnostics.get("entry_shadow_stage2_would_filter_any", 0) or 0) + 1
    )
    for reason in list(shadow.get("would_filter_reasons") or []):
        if reason == "breakout_buffer_low":
            diagnostics["entry_shadow_stage2_would_filter_breakout_buffer"] = (
                int(diagnostics.get("entry_shadow_stage2_would_filter_breakout_buffer", 0) or 0) + 1
            )


def _score_quantile_threshold(values: list[float], min_percentile: int) -> float:
    """Return the score at ``min_percentile`` (0-100) using linear interpolation."""
    from core.scoring_rank_v2 import score_percentile_threshold

    return score_percentile_threshold(values, min_percentile)


def _apply_signal_edge_shadow_diagnostics(
    signals: list[dict[str, Any]],
    diagnostics: dict[str, Any],
    skill_dir: Path,
) -> None:
    """Shadow-only P0 counters: rank-filter thresholds and Stage 2 tighten metadata.

    Never drops signals — only annotates ``rank_filter_shadow`` on each row and
    increments ``rank_filter_would_drop_*`` / ``stage2_shadow_would_filter`` counters.
    """
    from config import (
        get_rank_filter_shadow_min_percentile_composite,
        get_rank_filter_shadow_min_percentile_rank_v2,
        get_rank_filter_shadow_min_percentile_signal,
        get_signal_edge_shadow_mode,
        get_stage2_shadow_52w_pct,
        get_stage2_shadow_sma_upward_days,
    )

    mode = get_signal_edge_shadow_mode(skill_dir)
    diagnostics["signal_edge_shadow_mode"] = mode
    shadow_meta: dict[str, Any] = {
        "mode": mode,
        "evaluated_signals": len(signals),
        "stage2_shadow_52w_pct": get_stage2_shadow_52w_pct(skill_dir),
        "stage2_shadow_sma_upward_days": get_stage2_shadow_sma_upward_days(skill_dir),
        "thresholds": {},
        "would_drop": {},
    }
    if mode == "off" or not signals:
        diagnostics["rank_filter_shadow"] = shadow_meta
        return

    specs: list[tuple[str, int, str]] = [
        (
            "composite_score",
            get_rank_filter_shadow_min_percentile_composite(skill_dir),
            "rank_filter_would_drop_composite",
        ),
        (
            "rank_score_v2",
            get_rank_filter_shadow_min_percentile_rank_v2(skill_dir),
            "rank_filter_would_drop_rank_v2",
        ),
        (
            "signal_score",
            get_rank_filter_shadow_min_percentile_signal(skill_dir),
            "rank_filter_would_drop_signal",
        ),
    ]

    for col, min_pct, counter_key in specs:
        values: list[tuple[int, float]] = []
        for idx, signal in enumerate(signals):
            raw = signal.get(col)
            if raw is None and col == "rank_score_v2":
                try:
                    from core.scoring_rank_v2 import rank_v2_from_signal_row

                    raw = rank_v2_from_signal_row(signal, skill_dir=skill_dir)
                    signal[col] = raw
                except Exception:
                    raw = None
            try:
                val = float(raw)
            except (TypeError, ValueError):
                continue
            values.append((idx, val))
        if len(values) < 3:
            shadow_meta["would_drop"][col] = {"skipped": True, "reason": "insufficient_scores", "n": len(values)}
            continue
        threshold = _score_quantile_threshold([v for _, v in values], min_pct)
        drop_count = 0
        for idx, val in values:
            would_drop = val < threshold
            row = signals[idx]
            per_signal = row.get("rank_filter_shadow")
            if not isinstance(per_signal, dict):
                per_signal = {}
            per_signal[f"{col}_would_drop"] = would_drop
            per_signal[f"{col}_threshold"] = round(threshold, 2)
            row["rank_filter_shadow"] = per_signal
            if would_drop:
                drop_count += 1
        diagnostics[counter_key] = int(diagnostics.get(counter_key, 0) or 0) + drop_count
        shadow_meta["thresholds"][col] = {
            "min_percentile": min_pct,
            "value": round(threshold, 4),
        }
        shadow_meta["would_drop"][col] = drop_count

    would_drop_any = 0
    for signal in signals:
        per_signal = signal.get("rank_filter_shadow")
        if not isinstance(per_signal, dict):
            continue
        if any(bool(per_signal.get(f"{col}_would_drop")) for col, _, _ in specs):
            per_signal["would_drop_any"] = True
            would_drop_any += 1
            _note_shadow_ticker(diagnostics, "rank", str(signal.get("ticker") or ""))
    diagnostics["rank_filter_would_drop_any"] = (
        int(diagnostics.get("rank_filter_would_drop_any", 0) or 0) + would_drop_any
    )
    diagnostics["rank_filter_shadow"] = shadow_meta


def _apply_rank_v2_percentile_filter(
    signals: list[dict[str, Any]],
    diagnostics: dict[str, Any],
    skill_dir: Path,
) -> list[dict[str, Any]]:
    """Observe or enforce the rank-v2 p70 trim on the post-Stage-B cohort."""
    from config import get_rank_filter_shadow_min_percentile_rank_v2, get_rank_filter_v2_mode
    from core.scoring_rank_v2 import rank_v2_from_signal_row, score_percentile_threshold

    mode = get_rank_filter_v2_mode(skill_dir)
    min_percentile = get_rank_filter_shadow_min_percentile_rank_v2(skill_dir)
    diagnostics["rank_filter_v2_mode"] = mode
    diagnostics["rank_filter_v2_min_percentile"] = min_percentile
    if mode == "off" or not signals:
        return signals

    research_ids = {id(signal) for signal in signals if _is_research_entry_family(signal.get("entry_family"))}
    scored: list[tuple[dict[str, Any], float]] = []
    for signal in signals:
        if id(signal) in research_ids:
            continue
        raw = signal.get("rank_score_v2")
        if raw is None:
            try:
                raw = rank_v2_from_signal_row(signal, skill_dir=skill_dir)
                signal["rank_score_v2"] = raw
            except Exception:
                continue
        try:
            scored.append((signal, float(raw)))
        except (TypeError, ValueError):
            continue

    diagnostics["rank_filter_v2_evaluated"] = len(scored)
    if len(scored) < 3:
        diagnostics["rank_filter_v2_skipped"] = "insufficient_scores"
        return signals

    threshold = score_percentile_threshold([score for _, score in scored], min_percentile)
    diagnostics["rank_filter_v2_threshold"] = round(threshold, 4)
    would_drop_ids = {id(signal) for signal, score in scored if score < threshold}
    diagnostics["rank_filter_v2_would_drop"] = len(would_drop_ids)
    for signal, score in scored:
        signal["rank_filter_v2"] = {
            "mode": mode,
            "score": round(score, 4),
            "threshold": round(threshold, 4),
            "would_drop": id(signal) in would_drop_ids,
        }

    if mode != "live":
        return signals
    kept = [signal for signal in signals if id(signal) in research_ids or id(signal) not in would_drop_ids]
    diagnostics["rank_filter_v2_dropped"] = len(signals) - len(kept)
    return kept


def _apply_historical_rank_cohort(
    signals: list[dict[str, Any]],
    diagnostics: dict[str, Any],
    skill_dir: Path,
) -> list[dict[str, Any]]:
    """Score the fitted historical blend and attach cohort percentiles.

    ``shadow`` annotates only. ``live`` additionally re-points ``sort_score``
    at the blend, which stays blocked until the five-era counterfactual beats
    the current rank-v2 p76 + ``signal_score`` stack.
    """
    from config import get_historical_rank_artifact, get_historical_rank_mode
    from core.scoring_historical import (
        cohort_percentile,
        compute_historical_rank,
        load_blend_artifact,
    )

    mode = get_historical_rank_mode(skill_dir)
    diagnostics["historical_rank_mode"] = mode
    if mode == "off" or not signals:
        return signals

    artifact = load_blend_artifact(skill_dir, get_historical_rank_artifact(skill_dir))
    if artifact is None:
        diagnostics["historical_rank_skipped"] = "artifact_missing"
        return signals
    diagnostics["historical_rank_model_id"] = artifact.get("model_id")

    scored: list[tuple[dict[str, Any], float]] = []
    for signal in signals:
        block = compute_historical_rank(signal, artifact, skill_dir=skill_dir)
        if block is None:
            diagnostics["historical_rank_unscored"] = int(diagnostics.get("historical_rank_unscored", 0) or 0) + 1
            continue
        signal["historical_rank"] = block["score"]
        signal["historical_rank_raw"] = block["blend_raw"]
        signal["historical_rank_reasons"] = block["reasons"]
        signal["historical_rank_features"] = block["features"]
        scored.append((signal, float(block["score"])))

    diagnostics["historical_rank_scored"] = len(scored)
    if not scored:
        return signals

    ordered = sorted(score for _, score in scored)
    for signal, score in scored:
        signal["rank_percentile"] = round(cohort_percentile(ordered, score), 2)

    if mode == "live":
        for signal, score in scored:
            signal["sort_score"] = score
            signal["rank_basis"] = "historical_rank_blend"
        diagnostics["historical_rank_sorted"] = 1
    return signals


def _apply_analog_overlay(
    signals: list[dict[str, Any]],
    diagnostics: dict[str, Any],
    skill_dir: Path,
) -> list[dict[str, Any]]:
    """Attach winner-neighborhood analog fields. Shadow only — never sorts.

    ``live`` is a refused stub this wave: it does not retarget ``sort_score``
    and does not drop rows.
    """
    from config import (
        get_analog_overlay_artifact,
        get_analog_overlay_k,
        get_analog_overlay_min_n,
        get_analog_overlay_mode,
    )
    from core.scoring_analog import library_from_artifact, load_analog_artifact, score_analog

    mode = get_analog_overlay_mode(skill_dir)
    diagnostics["analog_overlay_mode"] = mode
    if mode == "off" or not signals:
        return signals
    if mode == "live":
        diagnostics["analog_overlay_skipped"] = "live_not_approved"
        return signals

    artifact = load_analog_artifact(skill_dir, get_analog_overlay_artifact(skill_dir))
    if artifact is None:
        diagnostics["analog_overlay_skipped"] = "artifact_missing"
        return signals
    lib = library_from_artifact(artifact)
    if lib is None:
        diagnostics["analog_overlay_skipped"] = "artifact_invalid"
        return signals
    diagnostics["analog_overlay_model_id"] = lib.model_id
    k = get_analog_overlay_k(skill_dir)
    min_n = get_analog_overlay_min_n(skill_dir)

    scored = 0
    unscored = 0
    thin = 0
    for signal in signals:
        sort_before = signal.get("sort_score")
        block = score_analog(signal, lib, k=k, min_n=min_n)
        if block is None:
            unscored += 1
            continue
        signal["analog_p_win"] = block.get("analog_p_win")
        signal["analog_neighborhood_pf"] = block.get("analog_neighborhood_pf")
        signal["analog_n"] = block.get("analog_n")
        signal["analog_thin"] = block.get("analog_thin")
        signal["analog_regime"] = block.get("analog_regime")
        signal["analog_reasons"] = block.get("analog_reasons")
        signal["analog_neighbors"] = block.get("analog_neighbors")
        signal["analog_score"] = block.get("analog_score")
        signal["analog_calibration_note"] = block.get("analog_calibration_note")
        if block.get("analog_thin"):
            thin += 1
        scored += 1
        # Shadow must never retarget live sort, even if a caller mutates later.
        if signal.get("sort_score") != sort_before:
            signal["sort_score"] = sort_before
    diagnostics["analog_overlay_scored"] = scored
    diagnostics["analog_overlay_unscored"] = unscored
    diagnostics["analog_overlay_thin"] = thin
    return signals


def _stamp_confidence_rank_diagnostics(
    signals: list[dict[str, Any]],
    diagnostics: dict[str, Any],
    skill_dir: Path,
) -> None:
    """Roll the per-ticker confidence attach up to scan-level diagnostics."""
    from config import get_confidence_rank_mode

    mode = get_confidence_rank_mode(skill_dir)
    diagnostics["confidence_rank_mode"] = mode
    if mode == "off" or not signals:
        return
    scored = [s for s in signals if s.get("setup_confidence") is not None]
    diagnostics["confidence_rank_scored"] = len(scored)
    diagnostics["confidence_rank_unscored"] = len(signals) - len(scored)
    if scored:
        model_ids = {str(s.get("setup_confidence_model_id") or "") for s in scored}
        diagnostics["confidence_rank_model_id"] = sorted(m for m in model_ids if m)[:1] or None
        if diagnostics["confidence_rank_model_id"]:
            diagnostics["confidence_rank_model_id"] = diagnostics["confidence_rank_model_id"][0]


def _apply_post_stage_b_chain(
    signals: list[dict[str, Any]],
    diagnostics: dict[str, Any],
    *,
    skill_dir: Path,
    scan_id: str,
    top_n: int,
    regime_v2_snapshot: dict[str, Any] | None,
    regime_v2_mode: str,
    capture_shortlist: list[dict[str, Any]] | None,
    record_nonfatal: Callable[..., None],
) -> list[dict[str, Any]]:
    """Apply the sequential post-Stage-B filter/ranking chain.

    Runs self-study, quality gates, event-risk, strategy ensemble, and
    meta-policy filters, then ranks by ``rank_score`` and trims to ``top_n``.
    Mutates ``diagnostics`` in place and, when ``capture_shortlist`` is given,
    populates it with the disposition-tagged shortlist snapshot. Returns the
    ranked, top-N-capped surviving signals.

    Extracted from ``scan_for_signals_detailed`` to keep the orchestration
    readable and the chain independently unit-testable. ``record_nonfatal`` is
    the bounded-warning recorder owned by the caller.
    """
    # ────────────────────────────────────────────────────────────────────────
    # Shortlist snapshot for the dashboard.
    #
    # When the caller passes `capture_shortlist=[...]`, we build a parallel
    # list of post-Stage-B-enriched signals and tag each with `_filter_status`
    # describing what happened to it through the remaining filter chain
    # (self-study, quality gates, event risk, meta-policy, top-N). The
    # dashboard renders this list so operators can see *all* candidates that
    # made it to Stage B — including those eliminated by quality gates — with
    # disposition badges, instead of just the post-filter survivors.
    #
    # Trading behavior is unchanged: only the survivors in `signals` are
    # ranked, top-N capped, persisted as ScanResult, and surfaced for trade
    # staging. The shortlist is purely a UI/analytics view.
    # ────────────────────────────────────────────────────────────────────────
    _shortlist_snapshot: list[dict[str, Any]] = []
    _shortlist_index_by_ticker: dict[str, int] = {}
    if capture_shortlist is not None:
        _shortlist_snapshot = [dict(s) for s in signals]
        for i, snap in enumerate(_shortlist_snapshot):
            snap["_shortlist_index"] = i
            snap["_filter_status"] = "kept"
        _shortlist_index_by_ticker = {
            str(s.get("ticker", "")): i for i, s in enumerate(_shortlist_snapshot) if s.get("ticker")
        }

    def _tag_shortlist_drop(
        prev: list[dict[str, Any]],
        current: list[dict[str, Any]],
        status: str,
        reasons_by_ticker: dict[str, list[str]] | None = None,
    ) -> None:
        current_tickers = {str(s.get("ticker", "")) for s in current if s.get("ticker")}
        seen: set[str] = set()
        dropped_rows: list[dict[str, Any]] = []
        for sig in prev:
            ticker = str(sig.get("ticker") or "")
            if not ticker or ticker in current_tickers or ticker in seen:
                continue
            seen.add(ticker)
            if capture_shortlist is not None and _shortlist_snapshot:
                idx = _shortlist_index_by_ticker.get(ticker)
                if idx is not None:
                    snap = _shortlist_snapshot[idx]
                    if snap.get("_filter_status") == "kept":
                        snap["_filter_status"] = status
                        if reasons_by_ticker and ticker in reasons_by_ticker:
                            snap["_filter_reasons"] = list(reasons_by_ticker[ticker])
            try:
                row = _row_for_filter_status(sig, status)
            except Exception:
                LOG.debug("Pruned-admit row skipped for %s", ticker)
                continue
            if row is not None:
                dropped_rows.append(row)
        _append_pruned_admits(diagnostics, dropped_rows)

    # Self-study: optionally filter by learned min conviction (live) or count
    # would-filter only (shadow). Demo / under-sampled floors are refused.
    try:
        from self_study import resolve_self_study_floor, signal_below_self_study_floor

        floor = resolve_self_study_floor(skill_dir)
        diagnostics["self_study_mode"] = floor.mode
        diagnostics["self_study_min_conviction"] = floor.min_conviction
        diagnostics["self_study_floor_reason"] = floor.reason
        if floor.min_conviction is not None:
            before = list(signals)
            below = [s for s in before if signal_below_self_study_floor(s, floor.min_conviction)]
            if floor.mode == "live" and below:
                signals = [s for s in before if not signal_below_self_study_floor(s, floor.min_conviction)]
                diagnostics["self_study_filtered"] = len(before) - len(signals)
                LOG.info(
                    "Self-study: filtered %d signals (min_conviction=%d)",
                    diagnostics["self_study_filtered"],
                    floor.min_conviction,
                )
                _tag_shortlist_drop(before, signals, "filtered_self_study")
            elif floor.mode == "shadow" and below:
                diagnostics["self_study_would_filter"] = len(below)
                LOG.info(
                    "Self-study shadow: %d signals below min_conviction=%d (not filtered)",
                    diagnostics["self_study_would_filter"],
                    floor.min_conviction,
                )
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Self-study filter skipped: %s", e)

    # Optional quality gates (default off). When disabled, count would-filter diagnostics only.
    try:
        from config import (
            get_quality_gates_mode,
            get_quality_min_signal_score,
            get_quality_min_signal_score_effective,
            quality_signal_score_ceiling,
        )

        quality_mode = get_quality_gates_mode(skill_dir)
        diagnostics["quality_gates_mode"] = quality_mode
        diagnostics["quality_min_signal_score"] = float(get_quality_min_signal_score(skill_dir))
        diagnostics["quality_min_signal_score_effective"] = float(get_quality_min_signal_score_effective(skill_dir))
        diagnostics["quality_score_ceiling"] = float(quality_signal_score_ceiling(skill_dir))
        gated: list[dict[str, Any]] = []
        for s in signals:
            reasons = _evaluate_quality_gates(s, skill_dir)
            if not reasons:
                gated.append(s)
                continue
            for r in reasons:
                key = f"quality_reason_{r}"
                diagnostics[key] += 1
                # Preserve legacy counter names consumed by older digests and scripts.
                if r == "weak_breakout_volume":
                    diagnostics["low_breakout_volume"] += 1
                    s["weak_breakout_volume_shadow"] = True
                    _note_shadow_ticker(diagnostics, "weak_breakout_volume", str(s.get("ticker") or ""))
                elif r == "forensic_sloan_high":
                    diagnostics["forensic_sloan_flags"] += 1
                elif r == "forensic_beneish_manipulator":
                    diagnostics["forensic_beneish_flags"] += 1
                elif r == "forensic_altman_distress":
                    diagnostics["forensic_altman_flags"] += 1
            has_forensic_reason = any(
                r in {"forensic_sloan_high", "forensic_beneish_manipulator", "forensic_altman_distress"}
                for r in reasons
            )
            if _quality_mode_should_filter(reasons, skill_dir):
                diagnostics["quality_gates_filtered"] += 1
                if has_forensic_reason:
                    diagnostics["forensic_filtered"] += 1
                # Tag the matching shortlist entry with disposition + per-signal reasons.
                if capture_shortlist is not None:
                    ticker = str(s.get("ticker", ""))
                    idx = _shortlist_index_by_ticker.get(ticker)
                    if idx is not None:
                        snap = _shortlist_snapshot[idx]
                        if snap.get("_filter_status") == "kept":
                            snap["_filter_status"] = "filtered_quality_gates"
                            snap["_filter_reasons"] = list(reasons)
                try:
                    from agent_intelligence import log_counterfactual_event

                    if log_counterfactual_event(signal=s, reason="quality_filtered", skill_dir=skill_dir):
                        diagnostics["counterfactual_logged"] += 1
                except Exception as e:
                    record_nonfatal(
                        "stage_b_logging_failures",
                        "Counterfactual logging failed for %s: %s",
                        str(s.get("ticker", "")),
                        e,
                    )
                try:
                    from feature_store import log_stage_b_signal

                    log_stage_b_signal(
                        scan_id=scan_id,
                        signal=s,
                        quality_reasons=reasons,
                        quality_filtered=True,
                        regime_bucket=diagnostics.get("regime_v2_bucket"),
                        skill_dir=skill_dir,
                    )
                except Exception as e:
                    record_nonfatal(
                        "stage_b_logging_failures",
                        "Stage B feature-store filtered logging failed for %s: %s",
                        str(s.get("ticker", "")),
                        e,
                    )
                try:
                    quality_row = _quality_gate_row(s, list(reasons))
                    if quality_row is not None:
                        _append_pruned_admits(diagnostics, [quality_row])
                except Exception:
                    LOG.debug("Pruned-admit quality row skipped for %s", s.get("ticker"))
                continue
            diagnostics["quality_gates_would_filter"] += 1
            gated.append(s)
        signals = gated
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Quality gate evaluation skipped: %s", e)

    # Confluence gate: require at least CONFLUENCE_REQUIRE_COUNT independent
    # confirmations (PEAD-positive or advisory-high) on top of the Stage 2 +
    # VCP base setup. shadow only annotates/counts would-blocks; live drops
    # unconfirmed signals. Gated by CONFLUENCE_GATE_MODE (default off).
    try:
        from config import get_confluence_gate_mode, get_confluence_require_count

        confluence_mode = get_confluence_gate_mode(skill_dir)
        diagnostics["confluence_gate_mode"] = confluence_mode
        if confluence_mode in ("shadow", "live"):
            require_count = int(get_confluence_require_count(skill_dir))
            before_confluence = list(signals)
            kept_confluence: list[dict[str, Any]] = []
            for s in signals:
                confirmations = _evaluate_confluence(s, skill_dir)
                s["confluence_confirmations"] = confirmations
                if len(confirmations) >= require_count:
                    diagnostics["confluence_confirmed"] += 1
                    kept_confluence.append(s)
                    continue
                if _is_research_entry_family(s.get("entry_family")):
                    kept_confluence.append(s)
                    continue
                if confluence_mode == "live":
                    diagnostics["confluence_blocked"] += 1
                else:
                    s["confluence_would_block"] = True
                    diagnostics["confluence_would_block"] += 1
                    kept_confluence.append(s)
            signals = kept_confluence
            _tag_shortlist_drop(before_confluence, signals, "filtered_confluence")
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Confluence gate skipped: %s", e)

    # Event-risk policy: can tag, suppress, or mark downsize intent.
    try:
        before_event_risk = list(signals)
        signals = _apply_event_risk_policy_to_signals(signals, diagnostics, skill_dir)
        _tag_shortlist_drop(before_event_risk, signals, "filtered_event_risk")
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Event-risk policy evaluation skipped: %s", e)

    # Strategy plugin ensemble (shadow by default): rank-ready score + attribution diagnostics.
    try:
        from strategy_plugins import apply_strategy_ensemble

        before_ensemble = list(signals)
        signals = apply_strategy_ensemble(
            signals=signals,
            diagnostics=diagnostics,
            regime_v2_snapshot=regime_v2_snapshot,
            skill_dir=skill_dir,
        )
        # Ensemble is documented as enrich-only, but defensively tag any drops.
        _tag_shortlist_drop(before_ensemble, signals, "filtered_ensemble")
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Strategy ensemble evaluation skipped: %s", e)

    # Meta-policy/uncertainty combiner: optional final decision layer.
    try:
        from agent_intelligence import (
            apply_meta_policy_to_signal,
            log_counterfactual_event,
            meta_policy_counterfactual_reason,
        )

        before_meta = list(signals)
        next_signals: list[dict[str, Any]] = []
        for s in signals:
            enriched, keep = apply_meta_policy_to_signal(signal=s, diagnostics=diagnostics, skill_dir=skill_dir)
            try:
                from core.debate_grade import attach_debate_grade

                enriched = attach_debate_grade(enriched, diagnostics=diagnostics, skill_dir=skill_dir)
                try:
                    from core.debate_committee import maybe_attach_committee

                    enriched = maybe_attach_committee(enriched, diagnostics=diagnostics, skill_dir=skill_dir)
                except Exception as committee_exc:
                    LOG.debug("Debate committee skipped for %s: %s", enriched.get("ticker"), committee_exc)
                grade = enriched.get("debate_grade") if isinstance(enriched.get("debate_grade"), dict) else {}
                if grade.get("would_skip") and log_counterfactual_event(
                    signal=enriched,
                    reason="debate_grade_would_skip",
                    skill_dir=skill_dir,
                ):
                    diagnostics["counterfactual_logged"] = int(diagnostics.get("counterfactual_logged", 0) or 0) + 1
            except Exception as grade_exc:
                LOG.debug("Debate grade skipped for %s: %s", enriched.get("ticker"), grade_exc)
            cf_reason = meta_policy_counterfactual_reason(keep=keep, meta=enriched.get("meta_policy"))
            if cf_reason:
                if log_counterfactual_event(signal=enriched, reason=cf_reason, skill_dir=skill_dir):
                    diagnostics["counterfactual_logged"] += 1
                    if cf_reason.startswith("meta_policy_would_"):
                        diagnostics["counterfactual_shadow_logged"] = (
                            int(diagnostics.get("counterfactual_shadow_logged", 0) or 0) + 1
                        )
            if not keep:
                continue
            next_signals.append(enriched)
        signals = next_signals
        _tag_shortlist_drop(before_meta, signals, "filtered_meta_policy")
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Meta-policy evaluation skipped: %s", e)

    # Rank by high-level score stack and take top N.
    #
    # Always materialize `rank_score` first so every signal is ranked on the
    # same scale. Previously the sort key fell back across rank_score ->
    # ensemble_score -> composite_score -> signal_score, which meant two
    # signals in the same scan could be ordered on different bases when Stage B
    # enrichment was partial. Here we derive a degraded rank_score for any
    # signal missing one and count it (`ranked_on_fallback_basis`) so operators
    # can see when ranking quality was compromised.
    diagnostics["rank_basis"] = "composite_score"
    from config import get_rank_score_v2_mode, get_scan_live_sort_key

    live_sort_key = get_scan_live_sort_key(skill_dir)
    diagnostics["live_sort_key"] = live_sort_key

    rank_v2_mode = get_rank_score_v2_mode(skill_dir)
    if rank_v2_mode == "shadow":
        diagnostics["rank_score_v2_shadow"] = True
    elif rank_v2_mode == "live":
        diagnostics["rank_score_v2_live"] = True
    for s in signals:
        if s.get("composite_score") is None:
            fallback = s.get("rank_score")
            if fallback is None:
                fallback = s.get("ensemble_score")
            if fallback is None:
                fallback = s.get("signal_score", 0)
            s["composite_score"] = float(fallback) if fallback is not None else 0.0
            s["composite_score_fallback"] = True
            diagnostics["ranked_on_fallback_basis"] += 1
        if s.get("rank_score") is None:
            s["rank_score"] = float(s.get("composite_score") or s.get("signal_score") or 0.0)
            s["rank_score_fallback"] = True
        sort_val = s.get(live_sort_key)
        if sort_val is None:
            sort_val = s.get("composite_score") or s.get("signal_score") or s.get("rank_score") or 0.0
        s["sort_score"] = float(sort_val) if sort_val is not None else 0.0
    try:
        _apply_signal_edge_shadow_diagnostics(signals, diagnostics, skill_dir)
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Signal-edge shadow diagnostics skipped: %s", e)
    pre_rank_v2 = list(signals)
    try:
        before_rank_v2 = list(signals)
        signals = _apply_rank_v2_percentile_filter(signals, diagnostics, skill_dir)
        _tag_shortlist_drop(before_rank_v2, signals, "filtered_rank_v2")
        pre_rank_v2 = before_rank_v2
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Rank-v2 percentile filter skipped: %s", e)
    try:
        from core.neutral_rank import stamp_neutral_rank

        stamp_neutral_rank(
            pre_rank_v2,
            diagnostics,
            skill_dir,
            scan_id=scan_id,
            persist=True,
            exempt_research=True,
        )
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Neutral rank shadow skipped: %s", e)
    try:
        from research.runtime import apply_prob_rank_cohort

        before_prob = list(signals)
        signals = apply_prob_rank_cohort(signals, diagnostics, skill_dir)
        _tag_shortlist_drop(before_prob, signals, "filtered_prob_rank")
        if str(diagnostics.get("prob_rank_mode") or "off").lower() in {"shadow", "live"}:
            from research.shadow_evidence import record_shadow_evidence

            record_shadow_evidence(signals, diagnostics, skill_dir)
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Prob-rank cohort skipped: %s", e)
    try:
        signals = _apply_historical_rank_cohort(signals, diagnostics, skill_dir)
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Historical rank cohort skipped: %s", e)
    try:
        signals = _apply_analog_overlay(signals, diagnostics, skill_dir)
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Analog overlay skipped: %s", e)
    try:
        _stamp_confidence_rank_diagnostics(signals, diagnostics, skill_dir)
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Confidence rank diagnostics skipped: %s", e)
    try:
        from core.extension_sort import apply_extension_sort_shadow

        apply_extension_sort_shadow(signals, diagnostics, skill_dir)
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Extension sort shadow skipped: %s", e)
    try:
        from core.pead_extension_drop import apply_pead_extension_drop_shadow

        apply_pead_extension_drop_shadow(signals, diagnostics, skill_dir)
    except Exception as e:
        record_nonfatal("chain_layer_failures", "PEAD extension drop shadow skipped: %s", e)
    neutral_sort_live = False
    try:
        from core.neutral_rank import apply_neutral_sort

        neutral_sort_live = apply_neutral_sort(signals, diagnostics, skill_dir)
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Neutral rank sort skipped: %s", e)
    try:
        from core.horizon_strategies import partition_live_and_research, research_score_from_plugins
        from core.neutral_rank import neutral_secondary_score

        live_book, research_book = partition_live_and_research(signals)
        for row in research_book:
            plugins = row.get("strategy_plugins") if isinstance(row.get("strategy_plugins"), list) else []
            row["research_score"] = research_score_from_plugins(plugins)
            row["sort_score"] = float(row.get("research_score") or 0.0)
            row["rank_basis"] = "research_score"

        # Deterministic order within each book: primary book score, then the
        # live signal_score, then ticker. Research scores saturate at 100 for
        # whole sleeves (e.g. weekly_swing), so without the secondary keys the
        # desk order was just Stage B arrival order on a tied sort_score.
        # NEUTRAL_RANK_MODE=live swaps that secondary key for the neutral score.
        def _book_sort_key(s: dict[str, Any], primary: float) -> tuple[float, float, str]:
            secondary = neutral_secondary_score(s, enabled=neutral_sort_live)
            return (-float(primary or 0.0), -secondary, str(s.get("ticker") or ""))

        live_book.sort(
            key=lambda s: _book_sort_key(
                s,
                s.get("sort_score") or s.get(live_sort_key) or s.get("composite_score") or s.get("rank_score") or 0.0,
            )
        )
        research_book.sort(key=lambda s: _book_sort_key(s, float(s.get("research_score") or 0.0)))
        diagnostics["live_signal_count"] = len(live_book)
        diagnostics["research_signal_count"] = len(research_book)
        diagnostics["ranked_on_research_score"] = int(not live_book and bool(research_book))
        signals = live_book + research_book if live_book else research_book
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Live/research rank split skipped: %s", e)
        signals.sort(
            key=lambda s: (
                s.get("sort_score") or s.get(live_sort_key) or s.get("composite_score") or s.get("rank_score") or 0.0
            ),
            reverse=True,
        )

    # De-correlation guard: keep the final top-N from loading up on one sector
    # and, when history is available, on names that have moved together.
    try:
        from config import (
            get_correlation_guard_max_pair_corr,
            get_correlation_guard_max_per_sector,
            get_correlation_guard_mode,
            get_portfolio_analytics_lookback_days,
        )

        corr_mode = get_correlation_guard_mode(skill_dir)
        diagnostics["correlation_guard_mode"] = corr_mode
        if corr_mode in ("shadow", "live") and len(signals) > 1:
            max_per_sector = max(1, int(get_correlation_guard_max_per_sector(skill_dir)))
            kept: list[dict[str, Any]] = []
            demoted: list[dict[str, Any]] = []
            sector_counts: dict[str, int] = {}
            for s in signals:
                sector = str(s.get("sector_etf") or "UNKNOWN")
                if sector_counts.get(sector, 0) >= max_per_sector:
                    demoted.append(s)
                else:
                    sector_counts[sector] = sector_counts.get(sector, 0) + 1
                    kept.append(s)
            if demoted:
                if corr_mode == "live":
                    for s in demoted:
                        s["correlation_guard_demoted"] = True
                    signals = kept + demoted
                    diagnostics["correlation_guard_demoted"] += len(demoted)
                else:
                    for s in demoted:
                        s["correlation_guard_would_demote"] = True
                    diagnostics["correlation_guard_would_demote"] += len(demoted)
            pair_threshold = float(get_correlation_guard_max_pair_corr(skill_dir))
            pair_lookback = max(20, int(get_portfolio_analytics_lookback_days(skill_dir)))
            pair_candidates = signals[: min(len(signals), 25)]
            tail = signals[len(pair_candidates) :]
            returns_by_ticker: dict[str, Any] = {}
            if pair_candidates:
                from core.portfolio_analytics import daily_returns_from_prices
                from market_data import get_daily_history

                for s in pair_candidates:
                    ticker = str(s.get("ticker") or "").upper().strip()
                    if not ticker or ticker in returns_by_ticker:
                        continue
                    hist = get_daily_history(ticker, days=pair_lookback, skill_dir=skill_dir)
                    returns = daily_returns_from_prices(hist)
                    if len(returns) >= 20:
                        returns_by_ticker[ticker] = returns
            if len(returns_by_ticker) >= 2:
                pair_kept: list[dict[str, Any]] = []
                pair_demoted: list[dict[str, Any]] = []
                for s in pair_candidates:
                    ticker = str(s.get("ticker") or "").upper().strip()
                    returns = returns_by_ticker.get(ticker)
                    breach: tuple[str, float] | None = None
                    if returns is not None:
                        for kept_signal in pair_kept:
                            kept_ticker = str(kept_signal.get("ticker") or "").upper().strip()
                            kept_returns = returns_by_ticker.get(kept_ticker)
                            if kept_returns is None:
                                continue
                            corr = float(returns.corr(kept_returns))
                            if corr == corr and abs(corr) >= pair_threshold:
                                breach = (kept_ticker, corr)
                                break
                    if breach is None:
                        pair_kept.append(s)
                    else:
                        s["correlation_guard_pair_ticker"] = breach[0]
                        s["correlation_guard_pair_corr"] = round(breach[1], 4)
                        pair_demoted.append(s)
                if pair_demoted:
                    if corr_mode == "live":
                        for s in pair_demoted:
                            s["correlation_guard_demoted"] = True
                        signals = pair_kept + pair_demoted + tail
                        diagnostics["correlation_guard_demoted"] += len(pair_demoted)
                    else:
                        for s in pair_demoted:
                            s["correlation_guard_would_demote"] = True
                        diagnostics["correlation_guard_would_demote"] += len(pair_demoted)
                    diagnostics["correlation_guard_pair_demotions"] += len(pair_demoted)
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Correlation guard skipped: %s", e)

    if top_n > 0:
        try:
            from core.horizon_strategies import partition_live_and_research

            live_book, research_book = partition_live_and_research(signals)
            if len(live_book) > top_n:
                diagnostics["top_n_applied"] = len(live_book) - top_n
                before_top_n = list(signals)
                live_book = live_book[:top_n]
                signals = live_book + research_book if live_book else research_book
                _tag_shortlist_drop(before_top_n, signals, "trimmed_top_n")
            elif not live_book and len(research_book) > top_n:
                diagnostics["top_n_applied"] = len(research_book) - top_n
                before_top_n = list(signals)
                signals = research_book[:top_n]
                _tag_shortlist_drop(before_top_n, signals, "trimmed_top_n")
        except Exception:
            if len(signals) > top_n:
                diagnostics["top_n_applied"] = len(signals) - top_n
                before_top_n = list(signals)
                signals = signals[:top_n]
                _tag_shortlist_drop(before_top_n, signals, "trimmed_top_n")

    if regime_v2_snapshot is not None:
        for s in signals:
            s["regime_v2"] = {
                "score": regime_v2_snapshot.get("score"),
                "bucket": regime_v2_snapshot.get("bucket"),
                "mode": regime_v2_mode,
            }

    try:
        from feature_store import log_stage_b_signal

        for s in signals:
            log_stage_b_signal(
                scan_id=scan_id,
                signal=s,
                quality_reasons=None,
                quality_filtered=False,
                regime_bucket=diagnostics.get("regime_v2_bucket"),
                skill_dir=skill_dir,
            )
    except Exception as e:
        record_nonfatal(
            "stage_b_logging_failures",
            "Stage B feature-store final logging failed: %s",
            e,
        )

    try:
        from agent_intelligence import log_counterfactual_event

        for s in signals:
            if s.get("_demo"):
                continue
            if log_counterfactual_event(signal=s, reason="fired", skill_dir=skill_dir):
                diagnostics["counterfactual_logged"] += 1
                diagnostics["counterfactual_fired_logged"] = (
                    int(diagnostics.get("counterfactual_fired_logged", 0) or 0) + 1
                )
    except Exception as e:
        record_nonfatal(
            "stage_b_logging_failures",
            "Counterfactual fired logging failed: %s",
            e,
        )

    try:
        _record_quality_snapshot(skill_dir, diagnostics, signals)
    except Exception as e:
        record_nonfatal("chain_layer_failures", "Quality metrics snapshot skipped: %s", e)

    # Finalise the shortlist snapshot for the caller. Survivors keep their
    # default `_filter_status="kept"`; everything else has already been
    # tagged at the filter step that dropped it.
    if capture_shortlist is not None and _shortlist_snapshot:
        # Refresh the surviving shortlist entries with the post-enrichment
        # versions of `signals` so any score updates from the strategy
        # ensemble / meta-policy steps reach the dashboard payload.
        survivors_by_ticker: dict[str, dict[str, Any]] = {}
        for s in signals:
            t = str(s.get("ticker", ""))
            if t:
                survivors_by_ticker[t] = s
        for snap in _shortlist_snapshot:
            t = str(snap.get("ticker", ""))
            survivor = survivors_by_ticker.get(t)
            if survivor is not None and snap.get("_filter_status") == "kept":
                preserved_status = snap.get("_filter_status")
                preserved_index = snap.get("_shortlist_index")
                preserved_reasons = snap.get("_filter_reasons")
                snap.clear()
                snap.update(survivor)
                snap["_filter_status"] = preserved_status
                if preserved_index is not None:
                    snap["_shortlist_index"] = preserved_index
                if preserved_reasons is not None:
                    snap["_filter_reasons"] = preserved_reasons
        capture_shortlist[:] = _shortlist_snapshot

    return signals


_REGIME_PROVENANCE_KEYS = ("regime_market_cutoff", "spy_prev_bar_date", "spy_retrieved_at", "regime_calculated_at")
_REGIME_V2_PROVENANCE_KEYS = ("regime_v2_market_cutoff", "regime_v2_calculated_at", "vix_market_cutoff")


def _frame_bar_date(frame: Any) -> str | None:
    """Session date of the last bar in a daily frame."""
    try:
        raw = frame.index[-1]
        if isinstance(raw, date):
            text = raw.isoformat()[:10]
        elif isinstance(raw, str):
            text = raw.strip()[:10]
        else:
            return None
        return date.fromisoformat(text).isoformat()
    except Exception:
        return None


def _record_provenance(diagnostics: dict[str, Any], source: Any, keys: tuple[str, ...]) -> None:
    if not isinstance(source, dict):
        return
    for key in keys:
        value = source.get(key)
        if isinstance(value, str) and value:
            diagnostics[key] = value


def _winning_sectors_with_cutoff(fetch: Any, auth: Any, skill_dir: Path) -> tuple[Any, str | None]:
    """Run the sector filter and report the oldest bar date it read."""
    import sys

    module = sys.modules.get("sector_strength")
    capture = getattr(module, "capture_sector_cutoffs", None)
    summarize = getattr(module, "sector_market_cutoff", None)
    if not callable(capture) or not callable(summarize):
        return fetch(auth, skill_dir), None
    with capture() as captured:
        winning = fetch(auth, skill_dir)
    try:
        cutoff = summarize(captured)
    except Exception:
        cutoff = None
    return winning, cutoff if isinstance(cutoff, str) else None


def scan_for_signals_detailed(
    skill_dir: Path | None = None,
    env_overrides: dict[str, str] | None = None,
    watchlist_override: list[str] | None = None,
    *,
    capture_shortlist: list[dict[str, Any]] | None = None,
    universe_preset: str | None = None,
    strategy_ids: list[str] | None = None,
    scan_timeframe: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Like scan_for_signals, but also returns lightweight diagnostics counters.

    Diagnostics are intended to explain why you might get 0 results without
    dumping full per-ticker logs to Discord.

    env_overrides: applied for this scan only (same keys as backtest StrategyOverrides).
    watchlist_override: if set, scan these tickers instead of _load_watchlist.
    capture_shortlist: optional opt-in mutable list. When provided, the
        post-Stage-B-enriched shortlist is appended to it, with each signal
        tagged with `_filter_status` describing how it was disposed:
        ``kept`` (made the final cut), ``filtered_self_study``,
        ``filtered_quality_gates`` (with ``_filter_reasons``),
        ``filtered_confluence``, ``filtered_event_risk``,
        ``filtered_meta_policy``, ``filtered_rank_v2``, ``filtered_prob_rank``,
        ``trimmed_top_n``.
        The dashboard uses this to render the full shortlist with disposition
        badges instead of just the post-filter survivors. Existing callers
        that only use the 2-tuple return are unaffected.
    diagnostics["pruned_admits"] lists names a strategy already admitted that a
        later cap, shortlist, or filter removed (ticker, strategy, stage,
        reason, score, sort_key). It does not change ranking or membership.
    """
    if env_overrides:
        from env_overrides import temporary_env

        with temporary_env(env_overrides):
            return scan_for_signals_detailed(
                skill_dir=skill_dir,
                env_overrides=None,
                watchlist_override=watchlist_override,
                capture_shortlist=capture_shortlist,
                universe_preset=universe_preset,
                strategy_ids=strategy_ids,
                scan_timeframe=scan_timeframe,
            )

    from notifier import send_alert
    from sector_strength import get_winning_sector_etfs

    skill_dir = skill_dir or SKILL_DIR
    auth = None
    winning_etfs = None
    signals: list[dict[str, Any]] = []
    data_failures: list[str] = []

    # defaultdict(int) base: missing counter keys read as 0, so accumulation
    # sites can use `diagnostics[k] += n` without `or 0` guards. The explicit
    # seed below is preserved so every documented counter is present (key
    # presence is part of the diagnostics contract consumed by the dashboard
    # and digests). A defaultdict is-a dict, so the return contract is unchanged.
    diagnostics: dict[str, Any] = defaultdict(
        int,
        {
            "scan_blocked": 0,
            "scan_blocked_reason": None,
            "watchlist_size": 0,
            "df_empty": 0,
            "too_few_candles": 0,
            "bars_stale": 0,
            "self_study_low_cached_conviction": 0,
            "self_study_filtered": 0,
            "self_study_would_filter": 0,
            "self_study_would_filter_cached": 0,
            "self_study_mode": None,
            "self_study_min_conviction": None,
            "self_study_floor_reason": None,
            "stage2_fail": 0,
            "vcp_fail": 0,
            "no_sector_etf": 0,
            "sector_not_winning": 0,
            "breakout_not_confirmed": 0,
            "exceptions": 0,
            "quality_gates_filtered": 0,
            "forensic_filtered": 0,
            "quality_gates_would_filter": 0,
            "confluence_confirmed": 0,
            "confluence_blocked": 0,
            "confluence_would_block": 0,
            "weak_mirofish_alignment": 0,
            "low_breakout_volume": 0,
            "forensic_sloan_flags": 0,
            "forensic_beneish_flags": 0,
            "forensic_altman_flags": 0,
            "pead_boosted": 0,
            "pead_penalized": 0,
            "guidance_boosted": 0,
            "sec_tagged_signals": 0,
            "sec_recent_8k_count": 0,
            "sec_high_risk_tag_count": 0,
            "sec_data_failures": 0,
            "sec_score_hint_shadow_adjustments": 0,
            "sec_score_hint_applied_count": 0,
            "advisory_scored": 0,
            "advisory_high_confidence": 0,
            "advisory_medium_confidence": 0,
            "advisory_low_confidence": 0,
            "mgmt_integrity_scored": 0,
            "mgmt_integrity_high": 0,
            "mgmt_integrity_medium": 0,
            "mgmt_integrity_low": 0,
            "mgmt_integrity_would_filter": 0,
            "mgmt_integrity_unavailable": 0,
            "mgmt_integrity_errors": 0,
            "top_n_applied": 0,
            "ranked_on_fallback_basis": 0,
            "correlation_guard_demoted": 0,
            "correlation_guard_would_demote": 0,
            "correlation_guard_pair_demotions": 0,
            "event_risk_flagged": 0,
            "event_risk_blocked": 0,
            "event_risk_downsized": 0,
            "event_risk_earnings_unavailable": 0,
            "data_failure_count": 0,
            "unresolved_sector_symbols": 0,
            "stage_a_candidates": 0,
            "stage_a_shortlisted": 0,
            "stage_a_pruned": 0,
            "stage_a_vcp_would_filter": 0,
            "stage_a_sector_would_filter": 0,
            "stage_a_no_sector_would_filter": 0,
            "stage2_shadow_would_filter": 0,
            "entry_timing_shadow_mode": None,
            "entry_shadow_would_filter_sma50_low": 0,
            "entry_shadow_would_filter_sma50_high": 0,
            "entry_shadow_would_filter_breakout_buffer": 0,
            "entry_shadow_would_filter_any": 0,
            "weekly_swing_entry_buffer_mode": None,
            "weekly_swing_entry_buffer_evaluated": 0,
            "weekly_swing_entry_buffer_would_cut": 0,
            "weekly_swing_entry_buffer_blocked": 0,
            "neutral_rank_mode": None,
            "neutral_rank_scored": 0,
            "neutral_rank_would_drop": 0,
            "neutral_rank_applied": 0,
            "neutral_rank_cut_enforced": 0,
            "entry_shadow_stage2_evaluated": 0,
            "entry_shadow_stage2_would_filter_any": 0,
            "entry_shadow_stage2_would_filter_breakout_buffer": 0,
            "entry_timing_blocked": 0,
            "entry_timing_live_enforced": 0,
            "pts_52w_cap_mode": None,
            "pts_52w_cap_max": None,
            "pts_52w_cap_would_filter": 0,
            "pts_52w_cap_blocked": 0,
            "early_stop_gate_mode": None,
            "early_stop_gate_would_filter": 0,
            "early_stop_gate_blocked": 0,
            "horizon_admitted": 0,
            "horizon_shortlisted": 0,
            "pruned_admits": [],
            "pruned_admits_count": 0,
            "pruned_admits_omitted": 0,
            "stage_a_history_days": 300,
            "strategy_pead_primary_mode": "off",
            "strategy_pead_primary_effective_mode": "off",
            "pead_primary_live_coerced_to_shadow": 0,
            "pead_primary_evaluated": 0,
            "pead_primary_admitted": 0,
            "overlap_with_stage2": 0,
            "pead_primary_would_rank_top_n": 0,
            "pead_primary_would_rank_capacity_top_n": 0,
            "pead_primary_capacity_rank_arm": "top5_by_edge_score",
            "pead_primary_capacity_rank_top_n": 5,
            "pead_primary_shadow_truncated": 0,
            "pead_primary_shadow_sort_key": "edge_score_desc,ticker_asc",
            "pead_primary_shadow_names": [],
            "pead_primary_fail": 0,
            "pead_primary_lookback_days": None,
            "rank_filter_would_drop_composite": 0,
            "rank_filter_would_drop_rank_v2": 0,
            "rank_filter_would_drop_signal": 0,
            "rank_filter_would_drop_any": 0,
            "historical_rank_mode": "off",
            "historical_rank_scored": 0,
            "historical_rank_unscored": 0,
            "analog_overlay_mode": "off",
            "analog_overlay_scored": 0,
            "analog_overlay_unscored": 0,
            "analog_overlay_thin": 0,
            "prob_rank_mode": "off",
            "prob_rank_scored": 0,
            "prob_rank_unscored": 0,
            "prob_rank_score_failed": 0,
            "prob_rank_would_keep": 0,
            "prob_rank_would_drop": 0,
            "prob_rank_dropped": 0,
            "stage_a_timeouts": 0,
            "stage_a_task_exceptions": 0,
            "stage_a_evaluated": 0,
            "stage_a_waves": 0,
            "stage_a_executable_waves": 0,
            "stage_a_horizon_waves": 0,
            "stage_a_stalls": 0,
            "stage_a_checkpoint_resumed": 0,
            "executable_coverage_complete": 0,
            "horizon_coverage_complete": 0,
            "horizon_unresolved": 0,
            "executable_arm": 0,
            "horizon_arm": 0,
            "scan_partial": 0,
            "executable_history_days": 0,
            "horizon_history_days": 0,
            "stage_b_processed": 0,
            "stage_b_exceptions": 0,
            "stage_b_timeouts": 0,
            "prediction_market_processed": 0,
            "prediction_market_applied": 0,
            "prediction_market_skipped": 0,
            "prediction_market_errors": 0,
            "meta_policy_processed": 0,
            "debate_grade_evaluated": 0,
            "debate_grade_abstain": 0,
            "debate_grade_would_skip": 0,
            "debate_grade_live_coerced": 0,
            "debate_committee_ran": 0,
            "debate_committee_skipped_no_key": 0,
            "debate_committee_parse_failed": 0,
            "debate_committee_live_coerced": 0,
            "meta_policy_suppressed": 0,
            "meta_policy_downsized": 0,
            "meta_policy_applied": 0,
            "meta_policy_shadow_actions": 0,
            "uncertainty_high_count": 0,
            "uncertainty_medium_count": 0,
            "counterfactual_logged": 0,
            "counterfactual_shadow_logged": 0,
            "counterfactual_fired_logged": 0,
            "scan_stage_a_ms": 0,
            "scan_stage_b_ms": 0,
            "regime_v2_score": None,
            "regime_v2_bucket": "unknown",
            "regime_v2_blocked": 0,
            "strategy_plugins_evaluated": 0,
            "strategy_pullback_evaluated": 0,
            "strategy_pullback_triggered": 0,
            "data_quality": None,
            "data_quality_reasons": [],
            "session_data_health": None,
            "data_provider_primary_count": 0,
            "data_provider_fallback_count": 0,
            "data_provider_unknown_count": 0,
            "fallback_reason_missing_count": 0,
            "fallback_inconsistent_count": 0,
            "silent_fallback_count": 0,
            "primary_provider_filtered": 0,
            "regime_check_failed": 0,
            "regime_check_error": None,
            "regime_fail_closed_mode": None,
            "stage_a_logging_failures": 0,
            "stage_b_logging_failures": 0,
            "chain_layer_failures": 0,
            "post_scan_observability_failures": 0,
        },
    )
    diagnostics["prediction_market"] = {
        "enabled": False,
        "mode": "off",
        "provider": "stub",
        "processed": 0,
        "applied": 0,
        "skipped": 0,
        "errors": 0,
    }
    diagnostics["meta_policy"] = {
        "enabled": False,
        "mode": "off",
        "processed": 0,
        "suppressed": 0,
        "downsized": 0,
        "applied": 0,
    }
    diagnostics["uncertainty"] = {
        "mode": "off",
        "high_count": 0,
        "medium_count": 0,
    }
    diagnostics["mirofish_llm"] = {
        "provider": "",
        "model": "",
        "base_url": "",
        "weighting_mode": "off",
        "scored": 0,
        "unavailable": 0,
        "signal_models": [],
        "signal_providers": [],
    }

    import uuid as _uuid_mod

    _scan_id = _uuid_mod.uuid4().hex[:12]
    diagnostics["scan_id"] = _scan_id

    _bounded_warning_counts: dict[str, int] = {}

    def _record_nonfatal(counter_key: str, message: str, *fmt_args: Any) -> None:
        diagnostics[counter_key] += 1
        seen = int(_bounded_warning_counts.get(counter_key, 0) or 0) + 1
        _bounded_warning_counts[counter_key] = seen
        if seen <= 3:
            LOG.warning(message, *fmt_args)
        elif seen == 4:
            LOG.warning(
                "%s (further '%s' warnings suppressed this scan)",
                message % fmt_args if fmt_args else message,
                counter_key,
            )

    try:
        from schwab_auth import DualSchwabAuth

        auth = DualSchwabAuth(skill_dir=skill_dir)
    except Exception as e:
        data_failures.append(f"Auth failed: {e}")
        diagnostics["data_failure_count"] = len(data_failures)
        send_alert(f"Signal scan DATA FAILURE: Auth error: {e}", kind="data_failure", env_path=skill_dir / ".env")
        return [], diagnostics

    try:
        from data_health import assess_scan_session_data_health

        session_dq = assess_scan_session_data_health(auth, skill_dir)
        diagnostics["data_quality"] = session_dq.get("data_quality")
        diagnostics["data_quality_reasons"] = list(session_dq.get("reasons") or [])
        diagnostics["session_data_health"] = session_dq
        LOG.info(
            "Scan session data_quality=%s reasons=%s",
            diagnostics.get("data_quality"),
            diagnostics.get("data_quality_reasons"),
        )
    except Exception as e:
        LOG.debug("Scan session data health skipped: %s", e)

    # DEMO_SIGNAL=1: inject a test signal (with MiroFish) to verify full flow; no real order.
    # Keep this before regime/sector checks so smoke tests do not depend on live market state.
    import os

    if os.environ.get("DEMO_SIGNAL", "").strip().lower() in ("1", "true", "yes"):
        from market_data import extract_schwab_last_price, get_current_quote, get_daily_history

        demo_ticker = "AAPL"
        try:
            df = get_daily_history(demo_ticker, days=300, auth=auth, skill_dir=skill_dir)
            price = float(df["close"].iloc[-1]) if not df.empty else 220.0
            quote = get_current_quote(demo_ticker, auth=auth, skill_dir=skill_dir)
            live = extract_schwab_last_price(quote) if isinstance(quote, dict) else None
            if live is not None:
                price = live
        except Exception:
            price = 220.0
        mirofish_result = None
        try:
            from engine_analysis import MarketSimulation, cache_conviction, public_mirofish_view

            sim = MarketSimulation(demo_ticker, auth=auth, skill_dir=skill_dir)
            result = sim.run()
            # Skip cache write when MiroFish came back unavailable (None
            # conviction). Same rationale as the Stage-B path: don't poison
            # the 12h cache with a placeholder.
            if result.get("conviction_score") is not None:
                cache_conviction(demo_ticker, result, skill_dir=skill_dir)
            mirofish_result = public_mirofish_view(result)
        except Exception as e:
            LOG.warning("Demo MiroFish: %s", e)
        signals.append(
            {
                "ticker": demo_ticker,
                "price": round(price, 2),
                "sector_etf": "XLK",
                "sma_50": round(price * 0.98, 2),
                "sma_200": round(price * 0.95, 2),
                "mirofish_summary": mirofish_result.get("summary") if mirofish_result else None,
                "mirofish_conviction": mirofish_result.get("conviction_score") if mirofish_result else None,
                "mirofish_disagreement": mirofish_result.get("mirofish_disagreement") if mirofish_result else None,
                "mirofish_llm_provider": mirofish_result.get("llm_provider") if mirofish_result else None,
                "mirofish_llm_model": mirofish_result.get("llm_model") if mirofish_result else None,
                "agent_weighting": mirofish_result.get("agent_weighting") if mirofish_result else None,
                "mirofish_result": mirofish_result,
                "signal_score": 75.0,
                "_demo": True,
            }
        )
        if signals:
            signals[0] = _apply_score_stack(signals[0])
        LOG.info("DEMO_SIGNAL: injected test signal for %s", demo_ticker)
        _stamp_mirofish_llm_diagnostics(diagnostics, signals, skill_dir)
        return signals, diagnostics

    # Regime gate: SPY must be above 200 SMA unless explicitly overridden.
    try:
        from config import get_risk_fail_closed_on_data_outage, get_scan_allow_bear_regime
        from sector_strength import is_market_regime_bullish

        allow_bear_regime = bool(get_scan_allow_bear_regime(skill_dir))
        fail_closed_on_outage = bool(get_risk_fail_closed_on_data_outage(skill_dir))
        try:
            from core.scan_catalog import selected_strategies_bypass_bull_regime

            counter_trend_bypass = selected_strategies_bypass_bull_regime(strategy_ids)
        except Exception:
            counter_trend_bypass = False
        regime_bullish, regime_ctx = is_market_regime_bullish(auth, skill_dir)
        diagnostics["regime_bullish"] = regime_bullish
        diagnostics["scan_allow_bear_regime"] = allow_bear_regime
        diagnostics["regime_counter_trend_bypass"] = int(bool(counter_trend_bypass))
        diagnostics["regime_fail_closed_mode"] = fail_closed_on_outage
        diagnostics["spy_price"] = regime_ctx.get("spy_price")
        diagnostics["spy_sma_200"] = regime_ctx.get("spy_sma_200")
        diagnostics["regime_data_unavailable"] = int(bool(regime_ctx.get("data_unavailable")))
        diagnostics["regime_history_bars"] = regime_ctx.get("regime_history_bars")
        diagnostics["regime_history_provider"] = regime_ctx.get("regime_history_provider")
        _record_provenance(diagnostics, regime_ctx, _REGIME_PROVENANCE_KEYS)
        if not regime_bullish and not allow_bear_regime and not counter_trend_bypass:
            data_unavailable = bool(regime_ctx.get("data_unavailable"))
            diagnostics["scan_blocked"] = 1
            if data_unavailable:
                diagnostics["scan_blocked_reason"] = "regime_check_failed_data_unavailable"
                diagnostics["regime_check_failed"] = 1
                msg = (
                    "Scan blocked: SPY regime data unavailable "
                    f"(bars={regime_ctx.get('regime_history_bars', '?')}, "
                    f"provider={regime_ctx.get('regime_history_provider', '?')}). "
                    "Check Schwab market auth or yfinance fallback."
                )
                send_alert(msg, kind="regime_bearish", env_path=skill_dir / ".env")
                LOG.warning(msg)
            else:
                diagnostics["scan_blocked_reason"] = "bear_regime_spy_below_200sma"
                msg = (
                    f"Scan skipped: **bear regime** (SPY ${regime_ctx.get('spy_price', '?')} "
                    f"< 200 SMA ${regime_ctx.get('spy_sma_200', '?')}). No new entries."
                )
                send_alert(msg, kind="regime_bearish", env_path=skill_dir / ".env")
                LOG.info("Regime gate blocked scan: SPY below 200 SMA")
                _stamp_plugin_modes_for_shadow(diagnostics, skill_dir)
            _mark_shadow_regime_block(
                diagnostics,
                skill_dir,
                str(diagnostics.get("scan_blocked_reason") or ""),
            )
            return [], diagnostics
        if not regime_bullish and (allow_bear_regime or counter_trend_bypass):
            if counter_trend_bypass and not allow_bear_regime:
                LOG.info("Regime gate bypass: counter-trend research sleeves only")
    except Exception as e:
        from config import get_risk_fail_closed_on_data_outage

        fail_closed_on_outage = bool(get_risk_fail_closed_on_data_outage(skill_dir))
        diagnostics["regime_check_failed"] = 1
        diagnostics["regime_check_error"] = f"{type(e).__name__}: {e}"
        diagnostics["regime_fail_closed_mode"] = fail_closed_on_outage
        diagnostics["regime_bullish"] = None
        diagnostics["scan_allow_bear_regime"] = None
        if fail_closed_on_outage:
            diagnostics["scan_blocked"] = 1
            diagnostics["scan_blocked_reason"] = "regime_check_failed_data_unavailable"
            msg = f"Scan blocked: regime gate failed and fail-closed mode is enabled (error={type(e).__name__}: {e})."
            send_alert(msg, kind="regime_bearish", env_path=skill_dir / ".env")
            LOG.warning(msg)
            _mark_shadow_regime_block(diagnostics, skill_dir, "regime_check_failed_data_unavailable")
            return [], diagnostics
        LOG.warning(
            "Regime check failed but continuing because RISK_FAIL_CLOSED_ON_DATA_OUTAGE=false: %s",
            e,
        )

    # Sector performance - notify on failure
    try:
        winning_etfs, sector_cutoff = _winning_sectors_with_cutoff(get_winning_sector_etfs, auth, skill_dir)
        if sector_cutoff:
            diagnostics["sector_market_cutoff"] = sector_cutoff
    except Exception as e:
        data_failures.append(f"Sector data: {e}")
        diagnostics["data_failure_count"] = len(data_failures)
        send_alert(
            f"Signal scan DATA FAILURE: Could not fetch sector performance: {e}",
            kind="data_failure",
            env_path=skill_dir / ".env",
        )
        return [], diagnostics

    from config import (
        get_breakout_confirm_enabled,
        get_breakout_confirm_min_time,
        get_edgar_user_agent,
        get_forensic_altman_min,
        get_forensic_beneish_max,
        get_forensic_cache_hours,
        get_forensic_enabled,
        get_forensic_filter_mode,
        get_forensic_sloan_max,
        get_guidance_score_boost,
        get_guidance_score_enabled,
        get_guidance_score_penalty,
        get_management_integrity_filter_min_score,
        get_management_integrity_mode,
        get_meta_policy_mode,
        get_pead_enabled,
        get_pead_lookback_days,
        get_pead_primary_shadow_max_names,
        get_pead_primary_shadow_rank_top_n,
        get_pead_score_boost,
        get_pead_score_boost_large,
        get_pead_score_penalty,
        get_pead_score_penalty_large,
        get_pred_market_mode,
        get_regime_v2_entry_min_score,
        get_regime_v2_mode,
        get_scan_sector_gate_mode,
        get_scan_sector_penalty_points,
        get_scan_sector_unresolved_penalty_points,
        get_scan_stage_a_max_workers,
        get_scan_stage_a_nocap_limit,
        get_scan_stage_a_shortlist_cap,
        get_scan_stage_a_shortlist_multiplier,
        get_scan_stage_b_max_workers,
        get_scan_stage_task_timeout_sec,
        get_scan_stage_wall_budget_sec,
        get_scan_vcp_gate_mode,
        get_scan_vcp_penalty_points,
        get_sec_cache_hours,
        get_sec_enrichment_enabled,
        get_sec_filing_cache_hours,
        get_sec_filing_max_chars,
        get_sec_score_hint_enabled,
        get_sec_shadow_mode,
        get_sec_tagging_enabled,
        get_signal_top_n,
        get_strategy_pead_primary_effective_mode,
        get_strategy_pead_primary_mode,
        get_strategy_pullback_mode,
        get_uncertainty_mode,
    )

    sec_enrichment_enabled = get_sec_enrichment_enabled(skill_dir)
    sec_tagging_enabled = get_sec_tagging_enabled(skill_dir)
    sec_shadow_mode = get_sec_shadow_mode(skill_dir)
    sec_score_hint_enabled = get_sec_score_hint_enabled(skill_dir)
    sec_cache_hours = get_sec_cache_hours(skill_dir)
    edgar_user_agent = get_edgar_user_agent(skill_dir)
    forensic_enabled = get_forensic_enabled(skill_dir)
    forensic_filter_mode = get_forensic_filter_mode(skill_dir)
    forensic_cache_hours = get_forensic_cache_hours(skill_dir)
    forensic_sloan_max = get_forensic_sloan_max(skill_dir)
    forensic_beneish_max = get_forensic_beneish_max(skill_dir)
    forensic_altman_min = get_forensic_altman_min(skill_dir)
    pead_enabled = get_pead_enabled(skill_dir)
    pead_lookback_days = get_pead_lookback_days(skill_dir)
    pead_score_boost = get_pead_score_boost(skill_dir)
    pead_score_boost_large = get_pead_score_boost_large(skill_dir)
    pead_score_penalty = get_pead_score_penalty(skill_dir)
    pead_score_penalty_large = get_pead_score_penalty_large(skill_dir)
    guidance_score_enabled = get_guidance_score_enabled(skill_dir)
    guidance_score_boost = get_guidance_score_boost(skill_dir)
    guidance_score_penalty = get_guidance_score_penalty(skill_dir)
    sec_filing_cache_hours = get_sec_filing_cache_hours(skill_dir)
    sec_filing_max_chars = get_sec_filing_max_chars(skill_dir)
    pullback_mode = get_strategy_pullback_mode(skill_dir)
    meta_policy_mode = get_meta_policy_mode(skill_dir)
    uncertainty_mode = get_uncertainty_mode(skill_dir)
    prediction_market_mode = get_pred_market_mode(skill_dir)
    prediction_market_engine = None
    scan_started_at = datetime.now(timezone.utc)

    mgmt_integrity_mode = get_management_integrity_mode(skill_dir)
    mgmt_integrity_filter_min_score = int(get_management_integrity_filter_min_score(skill_dir))
    diagnostics["management_integrity"] = {
        "enabled": mgmt_integrity_mode != "off",
        "mode": mgmt_integrity_mode,
        "scored": 0,
        "would_filter": 0,
        "unavailable": 0,
        "errors": 0,
    }
    try:
        from prediction_market import (
            PredictionMarketOverlayEngine,
            build_prediction_market_config,
            build_provider,
        )

        pm_cfg = build_prediction_market_config(skill_dir=skill_dir)
        prediction_market_mode = str(pm_cfg.mode)
        diagnostics["prediction_market"] = {
            "enabled": bool(pm_cfg.enabled),
            "mode": pm_cfg.mode,
            "provider": pm_cfg.provider,
            "processed": 0,
            "applied": 0,
            "skipped": 0,
            "errors": 0,
        }
        if pm_cfg.enabled and pm_cfg.mode != "off":
            prediction_market_engine = PredictionMarketOverlayEngine(
                config=pm_cfg,
                provider=build_provider(pm_cfg),
            )
    except Exception as e:
        LOG.warning("Prediction-market setup skipped: %s", e)
        diagnostics["prediction_market"] = {
            "enabled": False,
            "mode": "off",
            "provider": "setup_error",
            "processed": 0,
            "applied": 0,
            "skipped": 0,
            "errors": 1,
        }
        diagnostics["prediction_market_errors"] += 1
    diagnostics["meta_policy"] = {
        "enabled": meta_policy_mode != "off",
        "mode": meta_policy_mode,
        "processed": 0,
        "suppressed": 0,
        "downsized": 0,
        "applied": 0,
    }
    diagnostics["uncertainty"] = {
        "mode": uncertainty_mode,
        "high_count": 0,
        "medium_count": 0,
    }

    if watchlist_override is not None:
        watchlist = [str(t).strip().upper() for t in watchlist_override if str(t).strip()]
        diagnostics["watchlist_source"] = "explicit_tickers_override"
        diagnostics["universe_preset"] = "custom"
    else:
        preset = str(universe_preset or "sp1500").strip().lower() or "sp1500"
        watchlist = _load_watchlist(skill_dir, universe_preset=preset)
        try:
            from config import get_signal_universe_mode

            universe_mode = get_signal_universe_mode(skill_dir)
        except Exception:
            universe_mode = "broad"
        if preset == "focused" or (preset in {"sp1500", "watchlist"} and universe_mode == "focused"):
            diagnostics["watchlist_source"] = "sp1500_focused"
        elif preset in {"sp1500", "watchlist"}:
            diagnostics["watchlist_source"] = "sp1500_default"
        else:
            diagnostics["watchlist_source"] = f"universe_{preset}"
        diagnostics["universe_preset"] = preset if preset != "watchlist" else "sp1500"
    diagnostics["watchlist_size"] = len(watchlist)
    from core.scan_catalog import scan_arm_flags

    scan_arms = scan_arm_flags(strategy_ids)
    diagnostics["scan_arm_flags"] = {
        "want_stage2": bool(scan_arms.get("want_stage2")),
        "want_pead": bool(scan_arms.get("want_pead")),
        "want_breakout_quotes": bool(scan_arms.get("want_breakout_quotes")),
        "want_horizon": list(scan_arms.get("want_horizon") or []),
    }
    try:
        from earnings_signal import maybe_warm_earnings_for_scan

        if scan_arms.get("want_pead"):
            diagnostics["pead_cache"] = maybe_warm_earnings_for_scan(watchlist, skill_dir)
        else:
            diagnostics["pead_cache"] = {"skipped": True, "reason": "strategy_not_selected"}
    except Exception as exc:
        LOG.debug("PEAD pre-scan warm skipped: %s", exc)
        diagnostics["pead_cache"] = {"skipped": True, "reason": "error", "detail": str(exc)}
    top_n = get_signal_top_n(skill_dir)
    stage_a_workers = get_scan_stage_a_max_workers(skill_dir)
    stage_b_workers = get_scan_stage_b_max_workers(skill_dir)
    diagnostics["scan_parallelism"] = {
        "stage_a_max_workers": int(stage_a_workers),
        "stage_b_max_workers": int(stage_b_workers),
    }
    shortlist_multiplier = get_scan_stage_a_shortlist_multiplier(skill_dir)
    shortlist_cap = get_scan_stage_a_shortlist_cap(skill_dir)
    shortlist_nocap_limit = get_scan_stage_a_nocap_limit(skill_dir)
    task_timeout_sec = max(5.0, float(get_scan_stage_task_timeout_sec(skill_dir)))
    stage_wall_budget_sec = max(task_timeout_sec, float(get_scan_stage_wall_budget_sec(skill_dir)))
    vcp_gate_mode = get_scan_vcp_gate_mode(skill_dir)
    sector_gate_mode = get_scan_sector_gate_mode(skill_dir)
    vcp_penalty_points = float(get_scan_vcp_penalty_points(skill_dir))
    sector_penalty_points = float(get_scan_sector_penalty_points(skill_dir))
    sector_unresolved_penalty_points = float(get_scan_sector_unresolved_penalty_points(skill_dir))
    breakout_enabled = get_breakout_confirm_enabled(skill_dir)
    breakout_min_time = get_breakout_confirm_min_time(skill_dir)
    regime_v2_mode = get_regime_v2_mode(skill_dir)
    regime_v2_entry_min_score = get_regime_v2_entry_min_score(skill_dir)
    diagnostics["scan_vcp_gate_mode"] = vcp_gate_mode
    diagnostics["scan_sector_gate_mode"] = sector_gate_mode
    try:
        from config import get_entry_timing_shadow_mode, get_entry_timing_shadow_profile

        diagnostics["entry_timing_shadow_mode"] = get_entry_timing_shadow_mode(skill_dir)
        diagnostics["entry_timing_shadow_profile"] = get_entry_timing_shadow_profile(skill_dir)
        diagnostics["entry_timing_live_enforced"] = int(diagnostics.get("entry_timing_shadow_mode") == "live")
        from config import get_neutral_rank_mode, get_weekly_swing_entry_buffer_mode

        diagnostics["neutral_rank_mode"] = get_neutral_rank_mode(skill_dir)
        diagnostics["weekly_swing_entry_buffer_mode"] = get_weekly_swing_entry_buffer_mode(skill_dir)
    except Exception:
        diagnostics["entry_timing_shadow_mode"] = "off"
        diagnostics["entry_timing_shadow_profile"] = "off"
    try:
        from config import get_pts_52w_cap_max, get_pts_52w_cap_mode

        diagnostics["pts_52w_cap_mode"] = get_pts_52w_cap_mode(skill_dir)
        diagnostics["pts_52w_cap_max"] = get_pts_52w_cap_max(skill_dir)
    except Exception:
        diagnostics["pts_52w_cap_mode"] = "off"
        diagnostics["pts_52w_cap_max"] = None
    try:
        from config import get_early_stop_gate_mode

        diagnostics["early_stop_gate_mode"] = get_early_stop_gate_mode(skill_dir)
    except Exception:
        diagnostics["early_stop_gate_mode"] = "off"
    try:
        pead_cfg_mode = get_strategy_pead_primary_mode(skill_dir)
        pead_eff_mode = get_strategy_pead_primary_effective_mode(skill_dir)
        diagnostics["strategy_pead_primary_mode"] = pead_cfg_mode
        diagnostics["strategy_pead_primary_effective_mode"] = pead_eff_mode
        if pead_cfg_mode == "live" and pead_eff_mode == "shadow":
            diagnostics["pead_primary_live_coerced_to_shadow"] = 1
            LOG.warning(
                "STRATEGY_PEAD_PRIMARY_MODE=live coerced to shadow "
                "(set STRATEGY_PEAD_PRIMARY_ALLOW_LIVE=1 to acknowledge; "
                "PEAD-only remains non-executable)"
            )
    except Exception:
        diagnostics["strategy_pead_primary_mode"] = "off"
        diagnostics["strategy_pead_primary_effective_mode"] = "off"

    # Optional composite regime diagnostics/gate.
    regime_v2_snapshot: dict[str, Any] | None = None
    try:
        from sector_strength import get_regime_v2_snapshot, regime_v2_is_unavailable

        regime_v2_snapshot = get_regime_v2_snapshot(auth, skill_dir)
        diagnostics["regime_v2_mode"] = regime_v2_mode
        diagnostics["regime_v2_score"] = regime_v2_snapshot.get("score")
        diagnostics["regime_v2_bucket"] = regime_v2_snapshot.get("bucket")
        diagnostics["regime_v2_entry_min_score"] = regime_v2_entry_min_score
        regime_unavailable = regime_v2_is_unavailable(regime_v2_snapshot)
        if regime_unavailable:
            diagnostics["regime_v2_unavailable"] = 1
        else:
            _record_provenance(diagnostics, regime_v2_snapshot.get("context"), _REGIME_V2_PROVENANCE_KEYS)
        if regime_v2_mode == "live" and regime_unavailable:
            diagnostics["regime_v2_blocked"] = 1
            send_alert(
                "Scan skipped: regime v2 snapshot unavailable. Entry is fail-closed.",
                kind="regime_bearish",
                env_path=skill_dir / ".env",
            )
            _mark_shadow_regime_block(diagnostics, skill_dir, "regime_v2_unavailable")
            return [], diagnostics
        if regime_v2_mode == "live" and float(regime_v2_snapshot.get("score", 0) or 0) < float(
            regime_v2_entry_min_score
        ):
            diagnostics["regime_v2_blocked"] = 1
            send_alert(
                (
                    "Scan skipped: regime v2 score "
                    f"{regime_v2_snapshot.get('score')} below entry threshold {regime_v2_entry_min_score}."
                ),
                kind="regime_bearish",
                env_path=skill_dir / ".env",
            )
            _mark_shadow_regime_block(diagnostics, skill_dir, "regime_v2_below_entry_min")
            return [], diagnostics
    except Exception as e:
        LOG.warning("Regime v2 scan diagnostics failed: %s", e)
        diagnostics["regime_v2_unavailable"] = 1
        if regime_v2_mode == "live":
            diagnostics["regime_v2_blocked"] = 1
            _mark_shadow_regime_block(diagnostics, skill_dir, "regime_v2_live_exception")
            return [], diagnostics

    # Stage A: executable coverage first, then a horizon sidecar that cannot cancel it.
    from core.horizon_strategies import HORIZON_STAGE_B_CAP

    horizon_ids = list(scan_arms.get("want_horizon") or [])
    diagnostics["scan_timeframe"] = str(scan_timeframe or "daily")
    diagnostics["strategy_ids_requested"] = [str(s) for s in (strategy_ids or []) if str(s).strip()]
    diagnostics["horizon_dual_admit_ids"] = list(horizon_ids)
    stage_a_start = time.perf_counter()
    stage_a_reason_keys = {
        "df_empty",
        "too_few_candles",
        "bars_stale",
        "self_study_low_cached_conviction",
        "stage2_fail",
        "vcp_fail",
        "no_sector_etf",
        "sector_not_winning",
        "breakout_not_confirmed",
        "entry_timing_blocked",
        "pts_52w_cap_blocked",
        "early_stop_gate_blocked",
        "exceptions",
    }
    stage_a_candidates = _run_coverage_stage_a(
        watchlist=list(watchlist),
        diagnostics=diagnostics,
        data_failures=data_failures,
        reason_keys=stage_a_reason_keys,
        scan_id=_scan_id,
        skill_dir=skill_dir,
        record_nonfatal=_record_nonfatal,
        auth=auth,
        winning_etfs=set(winning_etfs or []),
        breakout_enabled=breakout_enabled,
        breakout_min_time=breakout_min_time,
        vcp_gate_mode=vcp_gate_mode,
        sector_gate_mode=sector_gate_mode,
        vcp_penalty_points=vcp_penalty_points,
        sector_penalty_points=sector_penalty_points,
        sector_unresolved_penalty_points=sector_unresolved_penalty_points,
        strategy_ids=list(strategy_ids or []),
        scan_arms=scan_arms,
        stage_a_workers=stage_a_workers,
        stage_wall_budget_sec=stage_wall_budget_sec,
        task_timeout_sec=task_timeout_sec,
    )
    diagnostics["scan_stage_a_ms"] = int((time.perf_counter() - stage_a_start) * 1000)
    diagnostics["stage_a_candidates"] = len(stage_a_candidates)
    diagnostics.update(_enforceable_entry_timing_counts(stage_a_candidates, breakout_enabled, scan_arms))
    stage_a_candidates.sort(key=lambda c: c.get("stage_a_score", 0), reverse=True)
    provider_mode = _scan_primary_provider_mode()
    diagnostics["scan_primary_provider_mode"] = provider_mode
    if provider_mode == "hard":
        before_primary_filter = len(stage_a_candidates)
        stage_a_candidates, dropped_primary = _split_primary_provider(stage_a_candidates)
        diagnostics["primary_provider_filtered"] = max(0, before_primary_filter - len(stage_a_candidates))
        try:
            _append_pruned_admits(diagnostics, _primary_provider_rows(dropped_primary))
        except Exception:
            LOG.debug("Pruned-admit primary-provider log skipped")

    pead_shadow_max = 50
    pead_capacity_top_n = 5
    try:
        pead_shadow_max = int(get_pead_primary_shadow_max_names(skill_dir))
    except Exception:
        pead_shadow_max = 50
    try:
        pead_capacity_top_n = int(get_pead_primary_shadow_rank_top_n(skill_dir))
    except Exception:
        pead_capacity_top_n = 5
    pead_partition = _partition_stage_a_by_entry_family(
        stage_a_candidates,
        top_n=top_n,
        pead_shadow_max=pead_shadow_max,
        pead_capacity_top_n=pead_capacity_top_n,
    )
    diagnostics["pead_primary_admitted"] = int(pead_partition["pead_primary_admitted"])
    diagnostics["overlap_with_stage2"] = int(pead_partition["overlap_with_stage2"])
    diagnostics["pead_primary_would_rank_top_n"] = int(pead_partition["pead_primary_would_rank_top_n"])
    diagnostics["pead_primary_would_rank_capacity_top_n"] = int(
        pead_partition.get("pead_primary_would_rank_capacity_top_n") or 0
    )
    diagnostics["pead_primary_capacity_rank_arm"] = str(
        pead_partition.get("pead_primary_capacity_rank_arm") or "top5_by_edge_score"
    )
    diagnostics["pead_primary_capacity_rank_top_n"] = int(
        pead_partition.get("pead_primary_capacity_rank_top_n") or pead_capacity_top_n
    )
    diagnostics["pead_primary_shadow_truncated"] = int(pead_partition["pead_primary_shadow_truncated"])
    diagnostics["pead_primary_shadow_sort_key"] = str(
        pead_partition.get("pead_primary_shadow_sort_key") or "edge_score_desc,ticker_asc"
    )
    diagnostics["pead_primary_shadow_names"] = list(pead_partition["pead_primary_shadow_names"])
    try:
        from config import get_pead_primary_lookback_days

        diagnostics["pead_primary_lookback_days"] = int(get_pead_primary_lookback_days(skill_dir))
    except Exception:
        diagnostics["pead_primary_lookback_days"] = None
    # Executable Stage B shortlist excludes PEAD-only unless this scan is a
    # dedicated PEAD / research sleeve (no Stage 2 arm).
    executable_candidates = list(pead_partition["executable"])
    horizon_only = [c for c in stage_a_candidates if str(c.get("entry_family") or "") == "horizon"]
    horizon_before_cross = horizon_only
    try:
        from core.horizon_strategies import cap_cross_section_horizon

        capped = cap_cross_section_horizon(horizon_only)
        if len(capped) < len(horizon_only):
            diagnostics["horizon_cross_section_trimmed"] = len(horizon_only) - len(capped)
            keep = {str(c.get("ticker") or "") for c in capped}
            horizon_only = capped
            stage_a_candidates = [
                c
                for c in stage_a_candidates
                if str(c.get("entry_family") or "") != "horizon" or str(c.get("ticker") or "") in keep
            ]
    except Exception as e:
        LOG.debug("Horizon cross-section cap skipped: %s", e)
    else:
        try:
            _append_pruned_admits(
                diagnostics,
                _horizon_cross_section_rows(horizon_before_cross, capped),
            )
        except Exception:
            LOG.debug("Pruned-admit cross-section log skipped")
    assembled = _assemble_stage_a_shortlist(
        executable=executable_candidates,
        horizon_only=horizon_only,
        pead_only=list(pead_partition.get("pead_only") or []),
        want_stage2=bool(scan_arms.get("want_stage2", True)),
        want_pead=bool(scan_arms.get("want_pead")),
        want_horizon=bool(horizon_ids),
        top_n=top_n,
        multiplier=shortlist_multiplier,
        cap=shortlist_cap,
        nocap_limit=shortlist_nocap_limit,
        horizon_sidecar_cap=int(HORIZON_STAGE_B_CAP),
    )
    shortlist = list(assembled["shortlist"])
    horizon_extra = list(assembled["horizon_extra"])
    diagnostics["horizon_admitted"] = len(horizon_only)
    diagnostics["horizon_shortlisted"] = len(horizon_extra)
    diagnostics["horizon_shortlist_sort"] = "plugin_raw_score"
    diagnostics["pead_stage_b_shortlisted"] = len(assembled.get("pead_stage_b") or [])
    diagnostics["dedicated_research_scan"] = int(bool(assembled.get("dedicated_research")))
    diagnostics["stage_a_shortlisted"] = len(shortlist)
    diagnostics["stage_a_pruned"] = int(assembled.get("stage_a_pruned") or 0)
    try:
        _append_pruned_admits(diagnostics, list(assembled.get("pruned_admits") or []))
    except Exception:
        LOG.debug("Pruned-admit shortlist log skipped")

    # Free the per-ticker DataFrames carried on pruned (non-shortlisted)
    # candidates before Stage B. On a broad universe this releases ~1500 frames
    # that Stage B never touches, cutting peak memory; shortlisted candidates
    # keep their `df` for enrichment. Mixed-book PEAD-only names stay shadow.
    _shortlist_ids = {id(c) for c in shortlist}
    for _cand in stage_a_candidates:
        if id(_cand) not in _shortlist_ids:
            _cand.pop("df", None)

    # Stage B: expensive enrichment/ranking on shortlist only.
    stage_b_start = time.perf_counter()
    future_map_b: dict[cf.Future[Any], str] = {}
    bar_dates_b = {str(c.get("ticker") or ""): _frame_bar_date(c.get("df")) for c in shortlist}
    shortlist_by_ticker: dict[str, dict[str, Any]] = {}
    stage_b_timed_out = False
    ex = cf.ThreadPoolExecutor(max_workers=max(1, stage_b_workers))

    def _note_stage_b_drop(ticker: str, reason: str) -> None:
        try:
            cand = shortlist_by_ticker.get(str(ticker).upper()) or {"ticker": ticker}
            row = _candidate_stage_b_row(cand, reason)
            if row is not None:
                _append_pruned_admits(diagnostics, [row])
        except Exception:
            LOG.debug("Pruned-admit stage B row skipped for %s", ticker)

    try:
        for candidate in shortlist:
            ticker = str(candidate.get("ticker") or "")
            if ticker:
                shortlist_by_ticker.setdefault(ticker.upper(), candidate)
            fut = ex.submit(
                _scan_stage_b_enrich,
                candidate,
                auth,
                skill_dir,
                pullback_mode,
                sec_enrichment_enabled,
                sec_tagging_enabled,
                sec_shadow_mode,
                sec_score_hint_enabled,
                sec_cache_hours,
                edgar_user_agent,
                forensic_enabled,
                forensic_filter_mode,
                forensic_cache_hours,
                forensic_sloan_max,
                forensic_beneish_max,
                forensic_altman_min,
                pead_enabled,
                pead_lookback_days,
                pead_score_boost,
                pead_score_boost_large,
                pead_score_penalty,
                pead_score_penalty_large,
                guidance_score_enabled,
                guidance_score_boost,
                guidance_score_penalty,
                sec_filing_cache_hours,
                sec_filing_max_chars,
                prediction_market_engine,
                prediction_market_mode,
                scan_started_at,
                diagnostics.get("regime_bullish"),
                mgmt_integrity_mode,
                mgmt_integrity_filter_min_score,
                diagnostics.get("data_quality"),
            )
            future_map_b[fut] = ticker
        try:
            for fut in cf.as_completed(
                future_map_b.keys(),
                timeout=min(
                    stage_wall_budget_sec,
                    max(task_timeout_sec, task_timeout_sec * max(1, len(future_map_b))),
                ),
            ):
                ticker = future_map_b[fut]
                try:
                    out = fut.result()
                    if isinstance(out, dict):
                        _collect_shadow_bar_features(diagnostics, ticker, out)
                    diag_delta = out.get("diag") or {}
                    for k, v in diag_delta.items():
                        diagnostics[k] += int(v or 0)
                    if out.get("ok"):
                        sig = dict(out["signal"])
                        sig["_data_quality"] = diagnostics.get("data_quality")
                        bar_date = bar_dates_b.get(ticker)
                        if bar_date:
                            sig["bar_date"] = bar_date
                        signals.append(sig)
                        if sig.get("weak_breakout_volume_shadow"):
                            _note_shadow_ticker(diagnostics, "weak_breakout_volume", ticker)
                        if sig.get("weak_mirofish_shadow"):
                            _note_shadow_ticker(diagnostics, "weak_mirofish", ticker)
                    else:
                        diagnostics["exceptions"] += 1
                        diagnostics["stage_b_exceptions"] += 1
                        if out.get("error"):
                            data_failures.append(str(out["error"]))
                        _note_stage_b_drop(ticker, "stage_b_exception")
                except Exception as e:
                    diagnostics["exceptions"] += 1
                    diagnostics["stage_b_exceptions"] += 1
                    data_failures.append(f"{ticker}: {e}")
                    _note_stage_b_drop(ticker, "stage_b_exception")
        except cf.TimeoutError:
            stage_b_timed_out = True
            pending = [future_map_b[f] for f in future_map_b if not f.done()]
            diagnostics["stage_b_timeouts"] += len(pending)
            diagnostics["exceptions"] += len(pending)
            diagnostics["stage_b_exceptions"] += len(pending)
            for ticker in pending[:10]:
                data_failures.append(f"{ticker}: stage_b timeout")
            for ticker in pending:
                _note_stage_b_drop(str(ticker), "stage_b_timeout")
            for fut in future_map_b:
                if not fut.done():
                    _cancel_future_safe(fut)
    finally:
        _shutdown_executor_safe(
            ex,
            wait=not stage_b_timed_out,
            cancel_futures=stage_b_timed_out,
        )
    diagnostics["scan_stage_b_ms"] = int((time.perf_counter() - stage_b_start) * 1000)
    diagnostics["prediction_market"] = {
        "enabled": bool((diagnostics.get("prediction_market") or {}).get("enabled", False)),
        "mode": str((diagnostics.get("prediction_market") or {}).get("mode") or "off"),
        "provider": str((diagnostics.get("prediction_market") or {}).get("provider") or "stub"),
        "processed": int(diagnostics.get("prediction_market_processed", 0) or 0),
        "applied": int(diagnostics.get("prediction_market_applied", 0) or 0),
        "skipped": int(diagnostics.get("prediction_market_skipped", 0) or 0),
        "errors": int(diagnostics.get("prediction_market_errors", 0) or 0),
    }
    mgmt = diagnostics.get("management_integrity") if isinstance(diagnostics.get("management_integrity"), dict) else {}
    diagnostics["management_integrity"] = {
        "enabled": bool(mgmt.get("enabled", False)),
        "mode": str(mgmt.get("mode") or "off"),
        "scored": int(diagnostics.get("mgmt_integrity_scored", 0) or 0),
        "high": int(diagnostics.get("mgmt_integrity_high", 0) or 0),
        "medium": int(diagnostics.get("mgmt_integrity_medium", 0) or 0),
        "low": int(diagnostics.get("mgmt_integrity_low", 0) or 0),
        "would_filter": int(diagnostics.get("mgmt_integrity_would_filter", 0) or 0),
        "unavailable": int(diagnostics.get("mgmt_integrity_unavailable", 0) or 0),
        "errors": int(diagnostics.get("mgmt_integrity_errors", 0) or 0),
    }
    diagnostics["meta_policy"] = {
        "enabled": bool((diagnostics.get("meta_policy") or {}).get("enabled", False)),
        "mode": str((diagnostics.get("meta_policy") or {}).get("mode") or "off"),
        "processed": int(diagnostics.get("meta_policy_processed", 0) or 0),
        "suppressed": int(diagnostics.get("meta_policy_suppressed", 0) or 0),
        "downsized": int(diagnostics.get("meta_policy_downsized", 0) or 0),
        "applied": int(diagnostics.get("meta_policy_applied", 0) or 0),
    }
    diagnostics["uncertainty"] = {
        "mode": str((diagnostics.get("uncertainty") or {}).get("mode") or "off"),
        "high_count": int(diagnostics.get("uncertainty_high_count", 0) or 0),
        "medium_count": int(diagnostics.get("uncertainty_medium_count", 0) or 0),
    }
    _stamp_mirofish_llm_diagnostics(diagnostics, signals, skill_dir)

    diagnostics["data_failure_count"] = len(data_failures)
    diagnostics["silent_fallback_count"] = (
        int(diagnostics.get("data_provider_unknown_count", 0) or 0)
        + int(diagnostics.get("fallback_reason_missing_count", 0) or 0)
        + int(diagnostics.get("fallback_inconsistent_count", 0) or 0)
    )
    if data_failures:
        send_alert(
            "Signal scan had data issues (some tickers skipped):\n" + "\n".join(data_failures[:5]),
            kind="scan_data_issues",
            env_path=skill_dir / ".env",
        )
    try:
        from sector_strength import get_unresolved_sector_symbols

        unresolved_global = get_unresolved_sector_symbols(skill_dir=skill_dir)
        # Scan-scoped count: the global cache also holds ETFs / option symbols
        # resolved outside this scan, so reporting its raw length (e.g. 88)
        # misstates how many *scanned* names lack a sector.
        scanned = {str(t).strip().upper() for t in (watchlist or []) if str(t).strip()}
        diagnostics["unresolved_sector_symbols"] = len([t for t in unresolved_global if t in scanned])
        diagnostics["unresolved_sector_symbols_cache"] = len(unresolved_global)
    except Exception as e:
        _record_nonfatal(
            "post_scan_observability_failures",
            "Could not fetch unresolved sector symbols for diagnostics: %s",
            e,
        )

    signals = _apply_post_stage_b_chain(
        signals,
        diagnostics,
        skill_dir=skill_dir,
        scan_id=_scan_id,
        top_n=top_n,
        regime_v2_snapshot=regime_v2_snapshot,
        regime_v2_mode=regime_v2_mode,
        capture_shortlist=capture_shortlist,
        record_nonfatal=_record_nonfatal,
    )

    # Options-chain scoring overlay (OPTIONS_SCORING_MODE; shadow by default).
    # Attaches a bounded options score delta to top survivors for measurement;
    # only re-ranks in live mode. Bounded to the top N to limit chain calls.
    try:
        from core.options_scoring import apply_options_scoring

        signals = apply_options_scoring(signals, diagnostics, skill_dir=skill_dir)
    except Exception as e:
        _record_nonfatal(
            "options_scoring_failures",
            "Options scoring overlay failed: %s",
            e,
        )

    # Company display names for triage (Finnhub profile2, cached). Fail-soft:
    # omit company_name when unresolved — never invent.
    try:
        from core.company_name_lookup import attach_company_names

        name_rows: list[dict[str, Any]] = list(signals or [])
        if capture_shortlist:
            name_rows.extend(list(capture_shortlist))
        attach_company_names(name_rows, skill_dir=skill_dir)
        diagnostics["company_name_attached"] = sum(
            1 for r in name_rows if isinstance(r, dict) and r.get("company_name")
        )
    except Exception as e:
        _record_nonfatal(
            "company_name_enrich_failures",
            "Company name enrichment failed: %s",
            e,
        )

    try:
        from core.shadow_setup_filter import record_final_candidates

        record_final_candidates(signals, diagnostics, skill_dir=skill_dir)
    except Exception as e:
        _record_nonfatal(
            "shadow_setup_filter_failures",
            "Shadow setup filter log skipped: %s",
            e,
        )
    finally:
        _drop_shadow_setup_scratch(diagnostics)

    return signals, diagnostics


def scan_for_signals(skill_dir: Path | None = None) -> list[dict[str, Any]]:
    """Compatibility wrapper around scan_for_signals_detailed (signals only)."""
    signals, _diagnostics = scan_for_signals_detailed(skill_dir)
    return signals


def _classify_alert_tier(signal: dict[str, Any], skill_dir: Path) -> str:
    """Classify a signal as HIGH, MEDIUM, or LOW based on conviction + score."""
    from config import get_alert_min_conviction, get_alert_ping_conviction, get_alert_ping_score

    conviction = signal.get("mirofish_conviction") or 0
    score = signal.get("signal_score") or 0
    ping_conv = get_alert_ping_conviction(skill_dir)
    ping_score = get_alert_ping_score(skill_dir)
    min_conv = get_alert_min_conviction(skill_dir)

    if conviction >= ping_conv and score >= ping_score:
        return "HIGH"
    if conviction >= min_conv or score >= 40:
        return "MEDIUM"
    return "LOW"


def send_signal_alert(signal: dict[str, Any], skill_dir: Path) -> None:
    """Send Discord alert for a signal with conviction-based tiers. HIGH pings user, LOW is suppressed."""
    from alert_history import get_alert_label, record_alert_sent
    from config import get_alert_min_conviction
    from discord_confirm import request_trade_confirmation
    from execution import get_position_size_usd
    from notifier import send_alert

    t = signal["ticker"]
    tier = _classify_alert_tier(signal, skill_dir)

    min_conv = get_alert_min_conviction(skill_dir)
    conviction = signal.get("mirofish_conviction") or 0
    score = signal.get("signal_score") or 0
    if tier == "LOW" and conviction < min_conv and score < 40:
        LOG.info("Signal %s suppressed (tier=LOW, conviction=%s, score=%s)", t, conviction, score)
        return

    label = get_alert_label(t, skill_dir)
    signal_with_label = dict(signal, _alert_label=label, _alert_tier=tier)
    if signal.get("_demo"):
        signal_with_label["_mock"] = True

    if request_trade_confirmation(signal_with_label, skill_dir):
        return
    p = signal["price"]
    sector = signal["sector_etf"]
    pos_usd = get_position_size_usd(ticker=t, price=p, skill_dir=skill_dir)
    try:
        pm_mult = float(signal.get("prediction_market_size_multiplier") or 1.0)
    except (TypeError, ValueError):
        pm_mult = 1.0
    pm_mult = max(0.85, min(1.15, pm_mult))
    try:
        meta_mult = float(signal.get("meta_policy_size_multiplier") or 1.0)
    except (TypeError, ValueError):
        meta_mult = 1.0
    meta_mult = max(0.70, min(1.10, meta_mult))
    pos_usd = int(round(float(pos_usd) * pm_mult * meta_mult))
    qty = max(1, int(pos_usd / p)) if p > 0 else 10

    msg = (
        f"**Signal: Buy {t}** {label} [{tier}]\n"
        f"Price: **${p}** | Sector: **{sector}** (winning)\n"
        f"Setup: Stage 2 + VCP confirmed.\n\n"
        f"*If confirm bot is offline, execute manually:*\n"
        f"`python scripts/execute_signal.py {t} {qty}`"
    )
    op_ctx: dict[str, Any] = {}
    try:
        from data_health import assess_symbol_data_health, merge_operator_payload
        from schwab_auth import DualSchwabAuth

        auth_dq = DualSchwabAuth(skill_dir=skill_dir)
        dq = assess_symbol_data_health(t, auth_dq, skill_dir=skill_dir)
        op_ctx["data_quality_payload"] = merge_operator_payload(dq)
    except Exception:
        pass

    if send_alert(msg, kind="signal", env_path=skill_dir / ".env", operator_context=op_ctx or None):
        record_alert_sent(t, skill_dir)


def _build_comparison_embed(signals: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Build a fielded embed comparing 2+ signals, sorted by score descending."""
    from datetime import datetime, timezone

    if len(signals) < 2:
        return None

    embed: dict[str, Any] = {
        "title": f"Scan Results - {len(signals)} signal(s)",
        "color": 0x3498DB,
        "fields": [],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "footer": {"text": "Approve/Reject buttons below each signal"},
    }

    for s in signals:
        score = s.get("signal_score", 0)
        conv = s.get("mirofish_conviction")
        conv_str = f"{conv:+d}" if conv is not None else "N/A"
        sector = s.get("sector_etf", "?")
        embed["fields"].append(
            {
                "name": f"{s['ticker']}  Score: {score:.0f}",
                "value": f"Conv: {conv_str} | Sector: {sector}",
                "inline": True,
            }
        )
    if len(embed["fields"]) > 12:
        embed["fields"] = embed["fields"][:12]
        embed["fields"].append(
            {
                "name": "More Signals",
                "value": f"+{len(signals) - 12} additional signal(s) not shown in comparison card.",
                "inline": False,
            }
        )

    return embed


def _send_comparison_embed(signals: list[dict[str, Any]], skill_dir: Path) -> None:
    """Send comparison embed via webhook before individual alerts."""
    embed = _build_comparison_embed(signals)
    if not embed:
        return
    from notifier import send_embed_alert

    send_embed_alert(embed, env_path=skill_dir / ".env")


def run_scan_and_notify(skill_dir: Path | None = None, send_summary: bool = True) -> int:
    """Scan, send Discord for each signal. Returns count of signals found."""
    from notifier import send_alert

    skill_dir = skill_dir or SKILL_DIR
    signals, diagnostics = scan_for_signals_detailed(skill_dir)
    if signals:
        from discord_confirm import ensure_bot_ready

        ensure_bot_ready(timeout=15)

    if len(signals) >= 2:
        _send_comparison_embed(signals, skill_dir)

    for sig in signals:
        send_signal_alert(sig, skill_dir)
    if send_summary:
        if signals:
            tickers = ", ".join(s["ticker"] for s in signals)
            send_alert(
                f"Scan complete: **{len(signals)}** signal(s) found.\nTickers: {tickers}",
                kind="scan_complete",
                env_path=skill_dir / ".env",
                operator_context={
                    "data_quality": diagnostics.get("data_quality"),
                    "data_quality_reasons": diagnostics.get("data_quality_reasons") or [],
                },
            )
        else:
            msg = (
                "Scan complete: No signals found.\n"
                "Diagnostics: "
                f"watchlist={diagnostics.get('watchlist_size', 0)} "
                f"df_empty={diagnostics.get('df_empty', 0)} "
                f"too_few={diagnostics.get('too_few_candles', 0)} "
                f"stage2_fail={diagnostics.get('stage2_fail', 0)} "
                f"vcp_fail={diagnostics.get('vcp_fail', 0)} "
                f"sector_not_winning={diagnostics.get('sector_not_winning', 0)} "
                f"breakout_not_confirmed={diagnostics.get('breakout_not_confirmed', 0)} "
                f"exceptions={diagnostics.get('exceptions', 0)}"
            )
            send_alert(
                msg,
                kind="scan_complete",
                env_path=skill_dir / ".env",
                operator_context={
                    "data_quality": diagnostics.get("data_quality"),
                    "data_quality_reasons": diagnostics.get("data_quality_reasons") or [],
                },
            )
    try:
        from core.experiment_collector import harvest_scan

        harvest_scan(
            skill_dir,
            diagnostics,
            signals=signals,
            signals_found=len(signals),
            persist_last_scan=True,
            scan_label="bot",
        )
    except Exception:
        LOG.warning("Experiment harvest after scan failed", exc_info=True)
    try:
        from core.outcome_backfill import run_scan_outcome_pass

        run_scan_outcome_pass(
            skill_dir,
            signals,
            diagnostics=diagnostics if isinstance(diagnostics, dict) else None,
        )
    except Exception as exc:
        LOG.warning("Decision-packet outcome pass failed: %s", exc)
    return len(signals)


if __name__ == "__main__":
    import sys
    import time

    from logger_setup import setup_logging

    setup_logging()
    n = run_scan_and_notify()
    print(f"Found {n} signals, notifications sent.")
    if n > 0:
        # Bot must stay connected to receive Approve/Reject clicks (buttons expire in 10 min)
        print("Bot staying connected for 10 min to receive Approve/Reject. Press Ctrl+C to exit early.")
        try:
            time.sleep(600)
        except KeyboardInterrupt:
            print("\nExiting.")
    sys.exit(0 if n >= 0 else 1)
