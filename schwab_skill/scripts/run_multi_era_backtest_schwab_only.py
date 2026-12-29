#!/usr/bin/env python3
"""Schwab-only multi-era replay.

Each era is a January-start window. Indicators are only valid on the first
session when the fetch includes warmup *before* that January. The engine
fetches ``HISTORY_WARMUP_DAYS`` (420) calendar days early, about 290 sessions,
which covers the 252 sessions a 52-week high needs and the 200 a 200-day
average needs. Schwab daily history for that span must use periodType=year,
period=20. periodType=month returns at most six months, so a series that
starts on the era's January 1 cannot trade until about the 200th session
(mid-October). Those books never saw the 2020 crash or the 2022 bear.

Entry fill defaults to the next session's open (``BACKTEST_ENTRY_FILL=next_open``).
``same_close`` is the old signal-bar close, kept for comparison.

    python scripts/run_multi_era_backtest_schwab_only.py

    BACKTEST_ENTRY_FILL=same_close python scripts/run_multi_era_backtest_schwab_only.py

Universe methodology (``--universe-methodology``):
    pit_membership   Each era loads the index members whose spell overlaps it,
                     and entries are gated per session by that membership.
    fixed_watchlist  Today's watchlist is used in every era.
The default is pit_membership when a validated membership file for the preset
exists (sp1500 or sp500), otherwise fixed_watchlist. The choice is recorded.

``--output-dir`` writes every artifact under a separate directory. A run never
overwrites or resumes artifacts written before this contract or under a
different methodology, price source, or entry fill.

    python scripts/run_multi_era_backtest_schwab_only.py --output-dir validation_artifacts/omega2/exp_a \
        --run-tag pit_next_open --universe-methodology pit_membership --price-source research_local
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
# Hosted workers may route outputs to a per-user persistent directory.
_art_root = (os.getenv("BACKTEST_ARTIFACT_DIR") or "").strip()
ARTIFACT_DIR = Path(_art_root) if _art_root else (SKILL_DIR / "validation_artifacts")
# Legacy single-writer progress file. Kept for backwards-compat reads when no
# per-run-id file exists (e.g. older artifacts).
PROGRESS_PATH = ARTIFACT_DIR / "multi_era_backtest_schwab_only_progress.json"
sys.path.insert(0, str(SKILL_DIR))

RUNNER_CONTRACT = "omega2_temporal_v1"
UNIVERSE_PIT = "pit_membership"
UNIVERSE_FIXED = "fixed_watchlist"
UNIVERSE_METHODOLOGIES = (UNIVERSE_PIT, UNIVERSE_FIXED)
PRICE_SOURCES = ("default", "research_local")
_PIT_PRESETS = {"sp1500": "sp1500", "watchlist": "sp1500", "sp500": "sp500"}
TRADE_CLOCK_KEYS = ("execution_clock", "signal_date", "entry_fill", "decision_at", "fill_at")


def _set_output_dir(path: str | Path) -> Path:
    global ARTIFACT_DIR, PROGRESS_PATH
    ARTIFACT_DIR = Path(path).expanduser().resolve()
    PROGRESS_PATH = ARTIFACT_DIR / "multi_era_backtest_schwab_only_progress.json"
    return ARTIFACT_DIR


def _runtime_skill_dir() -> Path:
    """Resolve the skill_dir used by run_backtest inside chunk workers."""
    raw = (os.getenv("TB_RUNTIME_SKILL_DIR") or "").strip()
    return Path(raw) if raw else SKILL_DIR


def _progress_path_for(run_id: str | None) -> Path:
    """Per-run-id progress file so concurrent multi-era runs don't race.

    Multiple orchestrators (e.g. one for control configs, one for treatment
    configs) launch independent multi-era subprocesses. Each writes its own
    progress checkpoint frequently (after every chunk). Sharing a single
    file caused PermissionError races on Windows (2026-04-19 incident
    crashed control_legacy mid-late_bull). Per-run-id files eliminate the
    race entirely.
    """
    if run_id:
        safe = "".join(c if c.isalnum() or c in "-._" else "_" for c in str(run_id))
        return ARTIFACT_DIR / f"multi_era_backtest_schwab_only_{safe}_progress.json"
    return PROGRESS_PATH


ERAS: list[tuple[str, str | None, str]] = [
    ("2024-01-01", None, "recent_current"),
    ("2022-01-01", "2023-12-31", "bear_rates"),
    ("2020-01-01", "2021-12-31", "crash_recovery"),
    ("2018-01-01", "2019-12-31", "volatility_chop"),
    ("2015-01-01", "2017-12-31", "late_bull"),
]


def _chunk(items: list[str], size: int) -> list[list[str]]:
    return [items[i : i + size] for i in range(0, len(items), max(1, size))]


# Distinct return codes so the orchestrator can tell a data outage apart from
# a generic crash (rc 1) or env-override failure (rc 3).
RC_DATA_OUTAGE = 4
RC_AUTH_PREFLIGHT_FAILED = 5
RC_ARTIFACT_PROTECTED = 6

# Keys copied from run_backtest's data_integrity dict into chunk payloads and
# summed into per-era artifact rows.
DATA_INTEGRITY_SUM_KEYS = (
    "history_fetch_total",
    "history_fetch_empty",
    "history_fetch_too_short",
    "history_provider_schwab",
    "history_provider_yfinance",
    "history_provider_unknown",
    "history_fallback_used",
    "history_warmup_short",
    "history_provider_cache",
    "history_cache_hit",
    "history_cache_partial",
    "history_cache_miss",
    "price_quality_excluded_count",
    "no_data_count",
    "member_sessions_total",
    "member_sessions_covered",
    "member_sessions_eligible",
    "member_session_tickers",
    "history_provider_eodhd_compact",
    "history_provider_eodhd_us_all",
    "history_provider_sharadar_sidecar",
    "history_provider_research_local",
)
DIAGNOSTIC_SUM_KEYS = (
    "membership_blocked",
    "mirofish_withheld",
    "forensic_pit_unavailable",
    "forensic_pit_unavailable_rejected",
    "prediction_market_rejected_missing_updated_ts",
)


def _max_excluded_ratio() -> float:
    """Fail-closed exclusion threshold for a single chunk (0.05..1.0).

    Normal delisting/short-history exclusion runs ~8% of the universe; a
    chunk where >=90% of tickers are excluded means the data source is down
    (e.g. expired Schwab tokens make every history fetch return empty).
    Override via BACKTEST_MAX_EXCLUDED_PCT.
    """
    raw = (os.getenv("BACKTEST_MAX_EXCLUDED_PCT") or "").strip()
    try:
        val = float(raw) if raw else 0.90
    except ValueError:
        val = 0.90
    return min(1.0, max(0.05, val))


def _chunk_data_outage(excluded_count: int, chunk_size: int, max_ratio: float) -> bool:
    """True when a chunk's exclusions look like a data outage, not delistings."""
    if chunk_size <= 0:
        return False
    return (float(excluded_count) / float(chunk_size)) >= max_ratio


def _schwab_only_effective() -> bool:
    """Chunk workers default SCHWAB_ONLY_DATA=true, so unset counts as true."""
    raw = (os.getenv("SCHWAB_ONLY_DATA") or "").strip().lower()
    if not raw:
        return True
    return raw in {"1", "true", "yes", "on"}


def _auth_preflight_ok() -> bool:
    """Probe the Schwab market refresh token before launching schwab-only runs.

    The June 2026 signal-gate sweep ran for days with expired tokens: every
    history fetch returned empty, every ticker was excluded, and five configs
    recorded PF 0.0 across all eras as if they were valid results. Refuse to
    start in that state. Skip via MULTI_ERA_SKIP_AUTH_PREFLIGHT=1 (e.g. for
    yfinance-only smoke runs).
    """
    if (os.getenv("MULTI_ERA_SKIP_AUTH_PREFLIGHT") or "").strip().lower() in {"1", "true", "yes", "on"}:
        print("[multi-era] auth preflight skipped via MULTI_ERA_SKIP_AUTH_PREFLIGHT")
        return True
    if not _schwab_only_effective():
        return True
    try:
        try:
            from resume_signal_edge_after_auth import _schwab_refresh_ok
        except ImportError:
            from scripts.resume_signal_edge_after_auth import _schwab_refresh_ok
        ok, msg = _schwab_refresh_ok()
    except Exception as exc:
        # Never block a run on the probe itself failing (offline dev, missing
        # deps); the per-chunk fail-closed gate still protects the artifacts.
        print(f"[multi-era] auth preflight inconclusive ({type(exc).__name__}: {exc}); continuing")
        return True
    if ok:
        print(f"[multi-era] Schwab auth preflight OK - {msg}")
        return True
    print(f"[multi-era] Schwab auth preflight FAILED - {msg}")
    print("[multi-era] refusing to launch schwab-only chunks: broken auth records 0-trade eras as results.")
    return False


_SP1500_PRESETS = frozenset({"sp1500", "watchlist", ""})
_UNRUNNABLE_PRESETS = frozenset({"custom", "russell2000"})


def _normalize_universe_preset(preset: str | None) -> str:
    key = str(preset or "sp1500").strip().lower() or "sp1500"
    if key in _UNRUNNABLE_PRESETS:
        raise ValueError(f"universe preset {key!r} is not runnable (custom needs tickers; russell2000 is not wired)")
    return key


def _select_eras(only_eras: str | None = None) -> list[tuple[str, str | None, str]]:
    """Return ERAS rows, optionally filtered by comma-separated era names."""
    if not only_eras or not str(only_eras).strip():
        return list(ERAS)
    wanted = [part.strip() for part in str(only_eras).split(",") if part.strip()]
    known = {name: (start, end, name) for start, end, name in ERAS}
    missing = [name for name in wanted if name not in known]
    if missing:
        raise ValueError(f"unknown era(s) {missing}; known: {sorted(known)}")
    return [known[name] for name in wanted]


def _load_sp1500_tickers() -> list[str]:
    # Avoid network/watchlist refresh stalls by using cached full-universe list first.
    from watchlist_loader import _fallback_watchlist, _load_cached, load_full_watchlist

    cached = _load_cached()
    if cached and cached[0]:
        return [str(t).strip().upper() for t in cached[0] if str(t).strip()]
    try:
        wl = load_full_watchlist(force_refresh=False)
        if wl:
            return [str(t).strip().upper() for t in wl if str(t).strip()]
    except Exception:
        pass
    return _fallback_watchlist()


def _load_universe_tickers(preset: str = "sp1500") -> list[str]:
    """Load tickers for a scan-catalog universe preset (same sources as Scan studio)."""
    from watchlist_loader import load_universe, prefilter_watchlist

    key = _normalize_universe_preset(preset)
    if key in _SP1500_PRESETS:
        return _load_sp1500_tickers()
    if key == "focused":
        try:
            from config import get_signal_universe_target_size

            target = max(20, int(get_signal_universe_target_size(_runtime_skill_dir())))
        except Exception:
            target = 250
        return prefilter_watchlist(_load_sp1500_tickers(), max_tickers=target, include_etf_hints=True)
    wl = load_universe(key)
    cleaned = [str(t).strip().upper() for t in (wl or []) if str(t).strip()]
    if not cleaned:
        raise ValueError(f"universe preset {key!r} loaded 0 tickers")
    return list(dict.fromkeys(cleaned))


def _resolve_universe_methodology(preset: str, requested: str | None) -> dict[str, Any]:
    """Choose and describe the universe methodology for a run."""
    from backtest import resolve_pit_membership

    choice = str(requested or "").strip().lower() or None
    if choice is not None and choice not in UNIVERSE_METHODOLOGIES:
        raise ValueError(f"unknown universe methodology {choice!r}; known: {list(UNIVERSE_METHODOLOGIES)}")
    index = _PIT_PRESETS.get(preset)
    if choice == UNIVERSE_FIXED:
        return {"methodology": UNIVERSE_FIXED, "selection": "explicit", "membership_index": None}
    if index is None:
        if choice == UNIVERSE_PIT:
            raise ValueError(f"pit_membership is not available for universe preset {preset!r}")
        return {
            "methodology": UNIVERSE_FIXED,
            "selection": "default_no_pit_source_for_preset",
            "membership_index": None,
        }
    try:
        source, _book = resolve_pit_membership(index)
    except (FileNotFoundError, ValueError) as exc:
        if choice == UNIVERSE_PIT:
            raise ValueError(str(exc)) from exc
        return {
            "methodology": UNIVERSE_FIXED,
            "selection": "default_pit_membership_file_missing",
            "membership_index": None,
            "note": str(exc),
        }
    return {
        "methodology": UNIVERSE_PIT,
        "selection": "explicit" if choice else "default",
        "membership_index": index,
        "membership_provenance": source.provenance,
        "universe_type": source.universe_type,
        "membership_coverage_note": source.coverage_note,
    }


def _load_pit_universe(index: str, start_date: str, end_date: str | None, price_source: str) -> list[str]:
    """Members whose spell overlaps the era, sorted for stable chunking."""
    import sp1500_membership as membership_mod
    from backtest import resolve_pit_membership

    source, book = resolve_pit_membership(index)
    lo = date.fromisoformat(start_date)
    hi = date.fromisoformat(end_date) if end_date else datetime.now().date()
    members = {sym for sym, spans in book.intervals.items() if any(a <= hi and b >= lo for a, b in spans)}
    if price_source == "research_local" and source.path == membership_mod.EODHD_SP1500_PATH:
        from research.price_source import DEFAULT_COMPACT_DIR
        from scripts.report_data_coverage import day_num, load_spells

        excluded, _ = load_spells(DEFAULT_COMPACT_DIR / "excluded_spells.csv", excluded=True)
        a, b = day_num(lo), day_num(hi)
        for spell in excluded:
            if (spell.start is None or spell.start <= b) and (spell.end is None or spell.end >= a):
                members.add(spell.key)
    return sorted(members)


def _clock_fields(trade: dict[str, Any], chunk: dict[str, Any] | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in TRADE_CLOCK_KEYS:
        value = trade.get(key)
        if value is None and chunk is not None and key in {"execution_clock", "entry_fill"}:
            value = chunk.get(key)
        if value is not None:
            out[key] = str(value)
    return out


def _return_or_none(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def _has_return(value: Any) -> bool:
    return _return_or_none(value) is not None


def _aggregate_era(
    *,
    name: str,
    start_date: str,
    end_date: str | None,
    chunk_payloads: list[dict[str, Any]],
    universe_size: int,
) -> dict[str, Any]:
    from backtest import SURVIVORSHIP_NOTE, _simulate_portfolio_equity, portfolio_admission_key
    from config import (
        get_backtest_portfolio_max_positions,
        get_backtest_portfolio_starting_equity,
        get_backtest_position_size_pct,
        get_backtest_risk_per_trade_pct,
    )

    trades: list[dict[str, Any]] = []
    excluded_total = 0
    integrity_totals: dict[str, int] = {k: 0 for k in DATA_INTEGRITY_SUM_KEYS}
    price_quality_excluded: list[dict[str, Any]] = []
    no_data_tickers: list[dict[str, Any]] = []
    price_cache_enabled = False
    price_cache_dir: str | None = None
    diag_totals: dict[str, int] = {k: 0 for k in DIAGNOSTIC_SUM_KEYS}
    clocks: set[str] = set()
    methodologies: set[str] = set()
    identity_excluded: list[dict[str, Any]] = []
    for p in chunk_payloads:
        clocks.add(str(p.get("execution_clock") or "unstamped"))
        if p.get("universe_methodology"):
            methodologies.add(str(p.get("universe_methodology")))
        chunk_diag = p.get("diagnostics") or {}
        for k in DIAGNOSTIC_SUM_KEYS:
            diag_totals[k] += int(chunk_diag.get(k, 0) or 0)
        identity_excluded.extend(list((p.get("research_price_source") or {}).get("identity_excluded") or []))
        excluded_total += int(p.get("excluded_count", 0) or 0)
        chunk_integrity = p.get("data_integrity") or {}
        for k in DATA_INTEGRITY_SUM_KEYS:
            integrity_totals[k] += int(chunk_integrity.get(k, 0) or 0)
        price_quality_excluded.extend(list(p.get("price_quality_excluded") or []))
        no_data_tickers.extend(list(p.get("no_data_tickers") or []))
        if p.get("price_cache_enabled"):
            price_cache_enabled = True
        if p.get("price_cache_dir"):
            price_cache_dir = str(p.get("price_cache_dir"))
        for t in p.get("trades", []) or []:
            if not _has_return(t.get("net_return")):
                diag_totals["trades_missing_return"] = diag_totals.get("trades_missing_return", 0) + 1
                continue
            score = t.get("signal_score")
            if score is None:
                score = t.get("_score_priority")
            trades.append(
                {
                    "return": float(t["return"]) if _has_return(t.get("return")) else None,
                    "net_return": float(t["net_return"]),
                    "entry_date": str(t.get("entry_date") or ""),
                    "exit_date": str(t.get("exit_date") or ""),
                    "stop_pct": float(t.get("stop_pct", 0.0) or 0.0),
                    "ticker": str(t.get("ticker") or ""),
                    "signal_score": score,
                    **_clock_fields(t, p),
                }
            )
    # Same-day order is entry-time score, then ticker. Not the exit date.
    trades.sort(key=portfolio_admission_key)
    sessions = integrity_totals.get("member_sessions_total", 0)
    integrity: dict[str, Any] = dict(integrity_totals)
    integrity["member_session_coverage_pct"] = (
        round(100.0 * integrity_totals["member_sessions_covered"] / sessions, 2) if sessions else None
    )
    integrity["member_session_eligible_pct"] = (
        round(100.0 * integrity_totals["member_sessions_eligible"] / sessions, 2) if sessions else None
    )
    if len(clocks) == 1:
        clock = next(iter(clocks))
    else:
        clock = "mixed" if clocks else "unstamped"
    stamp: dict[str, Any] = {
        "execution_clock": clock,
        "universe_methodology": next(iter(methodologies)) if len(methodologies) == 1 else None,
        "diagnostics": diag_totals,
    }
    if identity_excluded:
        stamp["identity_excluded"] = identity_excluded
    ret_net = [float(t["net_return"]) for t in trades]
    total = len(trades)
    if total == 0:
        return {
            **stamp,
            "era": name,
            "start": start_date,
            "end": end_date,
            "profit_factor_net": None,
            "sample_status": "empty",
            "total_return_net_pct": 0.0,
            "max_drawdown_net_pct": 0.0,
            "win_rate_net": 0.0,
            "total_trades": 0,
            "universe_size": universe_size,
            "excluded_count": excluded_total,
            "data_integrity": integrity,
            "price_quality_excluded": price_quality_excluded,
            "no_data_tickers": no_data_tickers,
            "survivorship_note": SURVIVORSHIP_NOTE if no_data_tickers else None,
            "price_cache_enabled": price_cache_enabled,
            "price_cache_dir": price_cache_dir,
            "portfolio_summary": None,
        }
    wins_net = sum(1 for r in ret_net if r > 0)
    gp = sum(r for r in ret_net if r > 0)
    gl = abs(sum(r for r in ret_net if r <= 0))
    pf_net = (gp / gl) if gl > 0 else None
    portfolio = _simulate_portfolio_equity(
        trades,
        starting_equity=get_backtest_portfolio_starting_equity(),
        max_concurrent_positions=get_backtest_portfolio_max_positions(),
        position_size_pct=get_backtest_position_size_pct(),
        risk_per_trade_pct=get_backtest_risk_per_trade_pct(),
    )
    return {
        **stamp,
        "era": name,
        "start": start_date,
        "end": end_date,
        "profit_factor_net": None if pf_net is None else round(float(pf_net), 3),
        "sample_status": "measured" if pf_net is not None else "unmeasured",
        "profit_factor_basis": "equal_weight_percent_all_signals",
        "portfolio_profit_factor": portfolio.get("profit_factor_dollar"),
        "total_return_net_pct": float(portfolio["total_return_net_pct"]),
        "max_drawdown_net_pct": float(portfolio["max_drawdown_net_pct"]),
        "win_rate_net": round(100.0 * wins_net / total, 2),
        "total_trades": total,
        "universe_size": universe_size,
        "excluded_count": excluded_total,
        "data_integrity": integrity,
        "price_quality_excluded": price_quality_excluded,
        "no_data_tickers": no_data_tickers,
        "survivorship_note": SURVIVORSHIP_NOTE if no_data_tickers else None,
        "price_cache_enabled": price_cache_enabled,
        "price_cache_dir": price_cache_dir,
        "portfolio_summary": {
            "capacity_filtered": int(portfolio["capacity_filtered"]),
            "avg_concurrent": float(portfolio["avg_concurrent"]),
            "peak_concurrent": int(portfolio["peak_concurrent"]),
            "risk_sized_count": int(portfolio["risk_sized_count"]),
            "fixed_sized_count": int(portfolio["fixed_sized_count"]),
            "starting_equity": float(portfolio["starting_equity"]),
            "ending_equity": float(portfolio["ending_equity"]),
        },
    }


def _augmented_logging_enabled() -> bool:
    """Opt-in via env. When ON, chunk JSON includes ticker, prices, MFE/MAE,
    overlay decisions and (if BACKTEST_OHLC_PATH=true) the daily OHLCV slice
    needed by the Phase 2 replay engine. Default OFF -> byte-identical legacy
    schema."""
    return os.environ.get("BACKTEST_AUGMENTED_LOGGING", "").lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def _maybe_float(v: Any) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


SCORE_EXPORT_KEYS = (
    "edge_score",
    "reliability_score",
    "execution_score",
    "composite_score",
    "rank_score",
    "rank_score_v2",
    "p_up_calibrated",
    "pts_52w",
    "pts_sma",
    "pts_volume",
    "pts_mirofish",
    "close_vs_sma200_pct",
    "entry_sma_200",
    "entry_price_ref",
)

# Shadow grade. Numeric columns stay floats. Letters, sources, and flags pass through.
GRADE_FLOAT_KEYS = (
    "qual_raw",
    "qual_raw_equal",
    "qual_raw_with_business",
    "qual_raw_with_asymmetry_distance",
    "qual_score",
    "qual_trend",
    "qual_setup",
    "qual_asymmetry",
    "qual_asymmetry_distance",
    "qual_crowding",
    "qual_business",
    "debate_score",
    "qual_coverage_trend",
    "qual_coverage_setup",
    "qual_coverage_asymmetry",
    "qual_coverage_crowding",
    "qual_disagreement",
)
GRADE_PASSTHROUGH_KEYS = (
    "qual_letter",
    "disagreement_source",
    "qual_abstain",
    "debate_grade_would_skip",
)


def _score_projection_fields(t: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in SCORE_EXPORT_KEYS:
        if t.get(key) is not None:
            out[key] = _maybe_float(t.get(key))
    for key in GRADE_FLOAT_KEYS:
        if t.get(key) is not None:
            out[key] = _maybe_float(t.get(key))
    for key in GRADE_PASSTHROUGH_KEYS:
        if key in t and t.get(key) is not None:
            out[key] = t.get(key)
    return out


def _project_trades(trades_in: list[dict[str, Any]], augmented: bool) -> list[dict[str, Any]]:
    """Pure projection from the in-memory trade dicts produced by
    ``backtest.run_backtest`` to the per-chunk JSON schema. Pulled out as a
    top-level function so the projection contract can be unit-tested without
    touching the backtest itself."""
    if augmented:
        out: list[dict[str, Any]] = []
        for t in trades_in:
            row: dict[str, Any] = {
                "return": _return_or_none(t.get("return")),
                "net_return": _return_or_none(t.get("net_return")),
                "entry_date": str(t.get("entry_date") or ""),
                "exit_date": str(t.get("exit_date") or ""),
                "stop_pct": float(t.get("stop_pct", 0.0) or 0.0),
                "signal_score": _maybe_float(t.get("signal_score")),
                "mirofish_conviction": _maybe_float(t.get("mirofish_conviction")),
                "exit_reason": str(t.get("exit_reason") or ""),
                "entry_fill": t.get("entry_fill"),
                "ticker": t.get("ticker"),
                "entry_price": _maybe_float(t.get("entry_price")),
                "exit_price": _maybe_float(t.get("exit_price")),
                "qty_estimate": int(t.get("qty_estimate") or 0),
                "day_volume": _maybe_float(t.get("day_volume")),
                "slippage_pct": _maybe_float(t.get("slippage_pct")),
                "fees_pct": _maybe_float(t.get("fees_pct")),
                "mfe": _maybe_float(t.get("mfe")),
                "mae": _maybe_float(t.get("mae")),
                "meta_policy_decision": t.get("meta_policy_decision"),
                "meta_policy_size_multiplier": _maybe_float(t.get("meta_policy_size_multiplier")),
                "event_risk_action": t.get("event_risk_action"),
                "event_risk_size_multiplier": _maybe_float(t.get("event_risk_size_multiplier")),
                "exec_quality_regime": t.get("exec_quality_regime"),
                "exec_quality_effective_slippage_bps": _maybe_float(t.get("exec_quality_effective_slippage_bps")),
                "exit_manager_partial_done": bool(t.get("exit_manager_partial_done")),
                "advisory_confidence_bucket": t.get("advisory_confidence_bucket"),
                "advisory_feature_coverage": _maybe_float(t.get("advisory_feature_coverage")),
                "data_provider": t.get("data_provider"),
                "data_provider_primary": t.get("data_provider_primary"),
                "used_fallback_data": t.get("used_fallback_data"),
                "sector_etf": t.get("sector_etf"),
                "regime_bucket": t.get("regime_bucket"),
                **_score_projection_fields(t),
                **_clock_fields(t),
            }
            path = t.get("ohlc_path") or []
            if path:
                row["ohlc_path"] = path
            out.append(row)
        return out
    # Legacy projection keeps the pre-augmentation numeric schema, plus the
    # entry-time fields the portfolio book needs (ticker, signal_score) and
    # the fill mode. Exit date is stored but is not an admission key.
    return [
        {
            "return": _return_or_none(t.get("return")),
            "net_return": _return_or_none(t.get("net_return")),
            "entry_date": str(t.get("entry_date") or ""),
            "exit_date": str(t.get("exit_date") or ""),
            "stop_pct": float(t.get("stop_pct", 0.0) or 0.0),
            "signal_score": _maybe_float(t.get("signal_score")),
            "mirofish_conviction": _maybe_float(t.get("mirofish_conviction")),
            "exit_reason": str(t.get("exit_reason") or ""),
            "ticker": t.get("ticker"),
            "entry_fill": t.get("entry_fill"),
            **_clock_fields(t),
        }
        for t in trades_in
    ]


def _run_single_chunk(
    *,
    start_date: str,
    end_date: str | None,
    era_name: str,
    tickers_file: Path,
    out_file: Path,
    universe_methodology: str = UNIVERSE_FIXED,
    membership_index: str | None = None,
    price_source: str | None = None,
) -> int:
    os.environ.setdefault("SCHWAB_ONLY_DATA", "true")
    os.environ.setdefault("BACKTEST_SKIP_MIROFISH", "true")
    os.environ.setdefault("SEC_FILING_LLM_SUMMARY_ENABLED", "false")
    from backtest import run_backtest
    from backtest_intelligence import BacktestIntelligenceConfig
    from config import get_backtest_price_source

    tickers = json.loads(tickers_file.read_text(encoding="utf-8"))
    source = price_source or get_backtest_price_source(_runtime_skill_dir())
    extra: dict[str, Any] = {}
    if universe_methodology == UNIVERSE_PIT:
        extra["pit_membership"] = membership_index or "sp1500"
    if source != "default":
        extra["price_source"] = source
    # The multi-era runner historically called run_backtest with no overlay,
    # which forced ``BacktestIntelligenceConfig.all_off()``. That made the
    # EVENT_RISK_MODE / EXIT_MANAGER_MODE / META_POLICY_MODE / EXEC_QUALITY_MODE
    # env vars no-ops in this code path. Pulling the overlay from the env here
    # so the Phase 1 sweep actually exercises the overlays it sets.
    overlay_cfg = BacktestIntelligenceConfig.from_env(SKILL_DIR)
    metrics = run_backtest(
        tickers=[str(t).strip().upper() for t in tickers if str(t).strip()],
        start_date=start_date,
        end_date=end_date,
        include_all_trades=True,
        intelligence_overlay=overlay_cfg,
        skill_dir=_runtime_skill_dir(),
        **extra,
    )
    if universe_methodology == UNIVERSE_PIT:
        mode = (metrics.get("data_integrity") or {}).get("membership_filter_mode")
        if mode != "historical_membership_per_date":
            print(f"[multi-era] pit_membership was not applied (membership_filter_mode={mode})", file=sys.stderr)
            return 3
    trades_in = list(metrics.get("trades") or [])
    compact_trades = _project_trades(trades_in, _augmented_logging_enabled())
    excluded_count = int(metrics.get("excluded_count", 0) or 0)
    raw_integrity = dict(metrics.get("data_integrity") or {})
    data_integrity = {k: int(raw_integrity.get(k, 0) or 0) for k in DATA_INTEGRITY_SUM_KEYS}
    if _chunk_data_outage(excluded_count, len(tickers), _max_excluded_ratio()):
        # Fail closed: an (almost) fully-excluded chunk is a data outage, not
        # a legitimate 0-trade result. Do NOT write the chunk file, so resume
        # cannot cache the poisoned payload.
        print(
            json.dumps(
                {
                    "era": era_name,
                    "chunk_size": len(tickers),
                    "excluded_count": excluded_count,
                    "error": "data_outage_fail_closed",
                    "max_excluded_ratio": _max_excluded_ratio(),
                    "data_integrity": data_integrity,
                },
                separators=(",", ":"),
            ),
            file=sys.stderr,
        )
        return RC_DATA_OUTAGE
    raw_diag = dict(metrics.get("diagnostics") or {})
    payload = {
        "runner_contract": RUNNER_CONTRACT,
        "era": era_name,
        "start": start_date,
        "end": end_date,
        "chunk_size": len(tickers),
        "excluded_count": excluded_count,
        "entry_fill": metrics.get("entry_fill"),
        "execution_clock": metrics.get("execution_clock") or raw_diag.get("execution_clock"),
        "universe_methodology": universe_methodology,
        "membership_filter_mode": raw_integrity.get("membership_filter_mode"),
        "membership_provenance": raw_integrity.get("membership_provenance"),
        "price_source": source,
        "diagnostics": {k: int(raw_diag.get(k, 0) or 0) for k in DIAGNOSTIC_SUM_KEYS},
        "history_warmup_calendar_days": metrics.get("history_warmup_calendar_days"),
        "history_warmup_sessions_required": metrics.get("history_warmup_sessions_required"),
        "history_fetch_note": metrics.get("history_fetch_note"),
        "history_fetch_start": (metrics.get("data_integrity") or {}).get("history_fetch_start"),
        "history_period_type": (metrics.get("data_integrity") or {}).get("history_period_type"),
        "history_period_years": (metrics.get("data_integrity") or {}).get("history_period_years"),
        "price_cache_enabled": bool(raw_integrity.get("price_cache_enabled")),
        "price_cache_dir": raw_integrity.get("price_cache_dir"),
        "price_quality_excluded": list(raw_integrity.get("price_quality_excluded") or []),
        "no_data_tickers": list(raw_integrity.get("no_data_tickers") or []),
        "survivorship_note": raw_integrity.get("survivorship_note"),
        "data_integrity": data_integrity,
        "trades": compact_trades,
    }
    if raw_integrity.get("research_price_source"):
        payload["research_price_source"] = raw_integrity["research_price_source"]
    out_file.write_text(json.dumps(payload), encoding="utf-8")
    print(
        json.dumps(
            {
                "era": era_name,
                "chunk_size": len(tickers),
                "trades": len(compact_trades),
                "excluded_count": excluded_count,
            },
            separators=(",", ":"),
        )
    )
    return 0


def _run_chunk_subprocess(
    *,
    idx: int,
    chunk_tickers: list[str],
    era_dir: Path,
    start_date: str,
    end_date: str | None,
    era_name: str,
    timeout_seconds: int,
    retry_on_fail: int,
    universe_methodology: str = UNIVERSE_FIXED,
    membership_index: str | None = None,
    price_source: str | None = None,
) -> tuple[bool, dict[str, Any] | None, dict[str, Any] | None]:
    chunk_out = era_dir / f"chunk_{idx:04d}.json"
    if chunk_out.exists():
        try:
            return True, json.loads(chunk_out.read_text(encoding="utf-8")), None
        except Exception:
            pass
    tickers_file = era_dir / f"chunk_{idx:04d}_tickers.json"
    tickers_file.write_text(json.dumps(chunk_tickers), encoding="utf-8")
    attempts = 0
    last_error: dict[str, Any] | None = None
    while attempts <= max(0, retry_on_fail):
        attempts += 1
        cmd = [
            sys.executable,
            str(Path(__file__).resolve()),
            "--single-chunk",
            "--start-date",
            start_date,
            "--era-name",
            era_name,
            "--tickers-file",
            str(tickers_file),
            "--out-file",
            str(chunk_out),
        ]
        if end_date:
            cmd += ["--end-date", end_date]
        cmd += ["--universe-methodology", universe_methodology]
        if membership_index:
            cmd += ["--universe-preset", membership_index]
        if price_source:
            cmd += ["--price-source", price_source]
        env = os.environ.copy()
        env.setdefault("SCHWAB_ONLY_DATA", "true")
        env.setdefault("BACKTEST_SKIP_MIROFISH", "true")
        env.setdefault("SEC_FILING_LLM_SUMMARY_ENABLED", "false")
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(SKILL_DIR),
                capture_output=True,
                text=True,
                timeout=max(120, int(timeout_seconds)),
                env=env,
            )
        except subprocess.TimeoutExpired:
            last_error = {"era": era_name, "chunk": idx, "reason": "timeout", "attempts": attempts}
            continue
        if proc.returncode == RC_DATA_OUTAGE:
            # Data outage (e.g. expired Schwab tokens) will not heal between
            # retries; fail the chunk immediately with a diagnosable reason.
            stderr_tail = (proc.stderr or "").strip()[-500:]
            last_error = {
                "era": era_name,
                "chunk": idx,
                "reason": "data_outage_fail_closed",
                "attempts": attempts,
                "stderr_tail": stderr_tail,
            }
            break
        if proc.returncode != 0:
            stderr_tail = (proc.stderr or "").strip()[-500:]
            last_error = {
                "era": era_name,
                "chunk": idx,
                "reason": "nonzero_exit",
                "attempts": attempts,
                "stderr_tail": stderr_tail,
            }
            continue
        if not chunk_out.exists():
            last_error = {
                "era": era_name,
                "chunk": idx,
                "reason": "missing_chunk_output",
                "attempts": attempts,
            }
            continue
        try:
            payload = json.loads(chunk_out.read_text(encoding="utf-8"))
        except Exception as e:
            last_error = {
                "era": era_name,
                "chunk": idx,
                "reason": "invalid_chunk_json",
                "attempts": attempts,
                "error": f"{type(e).__name__}: {e}",
            }
            continue
        return True, payload, None
    return False, None, last_error or {"era": era_name, "chunk": idx, "reason": "unknown_failure"}


def _write_progress(
    run_id: str,
    completed: list[dict[str, Any]],
    current_era: str | None,
    status: str,
    failed: list[dict[str, Any]] | None = None,
    era_state: dict[str, Any] | None = None,
    run_config: dict[str, Any] | None = None,
) -> None:
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "runner_contract": RUNNER_CONTRACT,
        "run_config": run_config or {},
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "current_era": current_era,
        "completed_count": len(completed),
        "total_eras": len(ERAS),
        "completed": completed,
        "failed": failed or [],
        "era_state": era_state or {},
    }
    target = _progress_path_for(run_id)
    # Atomic write with retry. On OneDrive-mounted volumes the sync agent
    # often holds the destination file briefly after a previous write,
    # causing PermissionError [WinError 5] on the os.replace below. We retry
    # with exponential backoff so a transient antivirus / OneDrive lock
    # doesn't crash an 8-hour backtest. (Discovered 2026-04-19.) If all
    # retries fail we treat progress writes as non-fatal — the run can
    # still complete; we just lose the resume hint.
    _safe_atomic_write(target, json.dumps(payload, indent=2))
    # Best-effort mirror to the legacy shared path so single-writer monitors
    # (e.g. older _check_progress.py invocations) keep working. Failure here
    # is non-fatal (this is the file that races; we no longer rely on it).
    try:
        if not PROGRESS_PATH.exists() or _read_json(PROGRESS_PATH).get("runner_contract") == RUNNER_CONTRACT:
            _safe_atomic_write(PROGRESS_PATH, json.dumps(payload, indent=2))
    except Exception:
        pass


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _artifact_conflict(run_id: str, run_config: dict[str, Any]) -> str | None:
    """Reason this run must not touch existing artifacts for ``run_id``."""
    paths = [_progress_path_for(run_id), ARTIFACT_DIR / f"multi_era_backtest_schwab_only_{run_id}.json"]
    for path in paths:
        if not path.exists():
            continue
        data = _read_json(path)
        if data.get("runner_contract") != RUNNER_CONTRACT:
            return f"historical artifact {path} predates {RUNNER_CONTRACT}"
        prior = data.get("run_config") or {}
        changed = sorted(k for k, v in run_config.items() if prior.get(k) != v)
        if changed:
            return f"{path} was written with a different {', '.join(changed)}"
    chunk_root = ARTIFACT_DIR / "multi_era_chunks" / run_id
    if chunk_root.is_dir():
        for chunk in chunk_root.glob("*/chunk_*.json"):
            if chunk.name.endswith("_tickers.json"):
                continue
            data = _read_json(chunk)
            if data.get("runner_contract") != RUNNER_CONTRACT:
                return f"historical chunk {chunk} predates {RUNNER_CONTRACT}"
            for key in ("universe_methodology", "price_source", "entry_fill"):
                if data.get(key) != run_config.get(key):
                    return f"chunk {chunk} was written with a different {key}"
    return None


def _safe_atomic_write(target: Path, contents: str, max_attempts: int = 6) -> None:
    """os.replace with retry-on-PermissionError for OneDrive/AV contention.

    Raises the last exception only after exhausting retries.
    """
    import time as _time

    tmp = target.with_suffix(target.suffix + ".tmp")
    try:
        tmp.write_text(contents, encoding="utf-8")
    except PermissionError:
        # Even the tempfile write can be blocked. Sleep + retry.
        for attempt in range(max_attempts):
            _time.sleep(0.25 * (2**attempt))
            try:
                tmp.write_text(contents, encoding="utf-8")
                break
            except PermissionError:
                continue
        else:
            raise

    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            os.replace(tmp, target)
            return
        except PermissionError as exc:
            last_exc = exc
            _time.sleep(0.25 * (2**attempt))
        except FileNotFoundError as exc:
            # tmp got consumed by something between write and replace; bail.
            last_exc = exc
            break
    # Final fall-back: try non-atomic overwrite. We've already lost the
    # atomicity guarantee, but the alternative is crashing the backtest.
    try:
        target.write_text(contents, encoding="utf-8")
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass
        return
    except Exception:
        if last_exc is not None:
            raise last_exc
        raise


def _load_progress_if_any(run_tag: str | None = None) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    # Prefer the per-run-id file; fall back to the legacy shared path for
    # backwards compatibility with older artifacts.
    candidates = []
    if run_tag:
        candidates.append(_progress_path_for(run_tag))
    candidates.append(PROGRESS_PATH)
    src = next((p for p in candidates if p.exists()), None)
    if src is None:
        return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"), [], []
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
    except Exception:
        return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"), [], []
    run_id = str(data.get("run_id") or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    completed = list(data.get("completed") or [])
    failed = list(data.get("failed") or [])
    return run_id, completed, failed


def _warm_earnings_cache_if_requested(
    ticker_limit: int | None = None,
    *,
    force: bool = False,
    universe_preset: str = "sp1500",
) -> bool:
    """Optional preflight: warm Finnhub earnings cache before multi-era PEAD use."""
    from earnings_signal import (
        _resolve_pead_provider,
        clear_earnings_cache_memo,
        earnings_cache_summary,
        warm_earnings_for_tickers,
    )

    skill_dir = _runtime_skill_dir()
    if _resolve_pead_provider(skill_dir) == "off":
        print("[multi-era] earnings warm skipped: PEAD provider off")
        return True
    watchlist = _load_universe_tickers(universe_preset)
    if ticker_limit and ticker_limit > 0:
        watchlist = watchlist[:ticker_limit]
    clear_earnings_cache_memo(skill_dir)
    summary_before = earnings_cache_summary(watchlist, skill_dir=skill_dir)
    if not force and summary_before.get("missing") == 0:
        print(f"[multi-era] earnings cache already warm ({summary_before.get('fresh')}/{summary_before.get('total')})")
        return True
    print(
        f"[multi-era] warming earnings cache for {len(watchlist)} tickers "
        f"(fresh={summary_before.get('fresh')}/{summary_before.get('total')}"
        f"{', force=True' if force else ''})"
    )
    result = warm_earnings_for_tickers(
        watchlist,
        skill_dir=skill_dir,
        force=bool(force),
        resume=not bool(force),
    )
    clear_earnings_cache_memo(skill_dir)
    summary_after = earnings_cache_summary(watchlist, skill_dir=skill_dir)
    print(
        f"[multi-era] earnings warm verify: "
        f"fresh={summary_after.get('fresh')}/{summary_after.get('total')} "
        f"missing={summary_after.get('missing')} "
        f"fetched={result.get('fetched')} stale_progress={result.get('progress_stale')}"
    )
    if result.get("errors"):
        print(
            f"[multi-era] earnings warm finished with errors={result.get('errors')} "
            f"(failed={len(result.get('failed_tickers') or [])}); continuing with partial cache"
        )
    missing = int(summary_after.get("missing") or 0)
    total = int(summary_after.get("total") or 0)
    if total > 0 and missing > max(5, int(0.05 * total)):
        print(
            f"[multi-era] ERROR: earnings cache still missing {missing}/{total} after warm; "
            "refusing to launch PEAD chunks (progress file is not sufficient proof)"
        )
        return False
    return True


def _orchestrate(
    timeout_seconds: int,
    retry_on_fail: int,
    resume: bool,
    chunk_size: int,
    max_workers: int,
    run_tag: str | None = None,
    ticker_limit: int | None = None,
    warm_earnings_cache: bool = False,
    force_warm_earnings_cache: bool = False,
    universe_preset: str = "sp1500",
    only_eras: str | None = None,
    universe_methodology: str | None = None,
    output_dir: str | None = None,
    price_source: str | None = None,
) -> int:
    from config import get_backtest_entry_fill as _entry_fill
    from config import get_backtest_price_source

    if output_dir:
        _set_output_dir(output_dir)
    preset = _normalize_universe_preset(universe_preset)
    try:
        eras = _select_eras(only_eras)
        source = price_source or get_backtest_price_source(_runtime_skill_dir())
        if source not in PRICE_SOURCES:
            raise ValueError(f"unknown price source {source!r}")
        methodology = _resolve_universe_methodology(preset, universe_methodology)
    except ValueError as exc:
        print(f"[multi-era] {exc}")
        return 3
    method = str(methodology["methodology"])
    membership_index = methodology.get("membership_index")
    run_config = {
        "universe_preset": preset,
        "universe_methodology": method,
        "price_source": source,
        "entry_fill": _entry_fill(_runtime_skill_dir()),
        "chunk_size": int(chunk_size),
        "ticker_limit": int(ticker_limit or 0),
    }
    if run_tag:
        conflict = _artifact_conflict(str(run_tag), run_config)
        if conflict:
            print(f"[multi-era] refusing to overwrite: {conflict}. Use --output-dir or a new --run-tag.")
            return RC_ARTIFACT_PROTECTED
    if source == "default" and not _auth_preflight_ok():
        return RC_AUTH_PREFLIGHT_FAILED
    print(f"[multi-era] universe_methodology={method} ({methodology['selection']}) price_source={source}")
    if warm_earnings_cache or force_warm_earnings_cache:
        if not _warm_earnings_cache_if_requested(
            ticker_limit,
            force=bool(force_warm_earnings_cache),
            universe_preset=preset,
        ):
            return 4
    if run_tag:
        run_id = str(run_tag)
        # If a per-run-id progress file from a prior interrupted run exists,
        # honour its completed-era list so we resume rather than re-do work.
        # Chunk-level resume already happens via the on-disk chunk_NNNN.json
        # files; this just lets us also skip whole completed eras quickly.
        if resume and _progress_path_for(run_tag).exists():
            _, completed, failed = _load_progress_if_any(run_tag=run_tag)
        else:
            completed = []
            failed = []
    else:
        run_id, completed, failed = (
            _load_progress_if_any()
            if resume
            else (
                datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
                [],
                [],
            )
        )
        conflict = _artifact_conflict(run_id, run_config)
        if conflict:
            print(f"[multi-era] starting a new run_id: {conflict}")
            run_id, completed, failed = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"), [], []
            if _artifact_conflict(run_id, run_config):
                return RC_ARTIFACT_PROTECTED
    if not resume and run_id:
        chunk_root = ARTIFACT_DIR / "multi_era_chunks" / run_id
        if chunk_root.exists():
            shutil.rmtree(chunk_root, ignore_errors=True)
        progress_path = _progress_path_for(run_id)
        if progress_path.exists():
            progress_path.unlink(missing_ok=True)
    completed_by_era = {str(r.get("era")) for r in completed}
    failed = []
    era_state: dict[str, Any] = {}

    def _progress(current: str | None, status: str) -> None:
        _write_progress(run_id, completed, current, status, failed, era_state, run_config=run_config)

    _progress(None, "running")

    for start_date, end_date, name in eras:
        if name in completed_by_era:
            print(f"[multi-era] skipping completed era {name}")
            continue
        if method == UNIVERSE_PIT:
            watchlist = _load_pit_universe(str(membership_index), start_date, end_date, source)
        else:
            watchlist = _load_universe_tickers(preset)
        if ticker_limit and ticker_limit > 0:
            watchlist = watchlist[:ticker_limit]
        chunks = _chunk(watchlist, chunk_size)
        era_dir = ARTIFACT_DIR / "multi_era_chunks" / run_id / name
        era_dir.mkdir(parents=True, exist_ok=True)
        chunk_payloads_by_idx: dict[int, dict[str, Any]] = {}
        era_state[name] = {"total_chunks": len(chunks), "completed_chunks": 0}
        print(
            f"[multi-era] starting {name} ({start_date} -> {end_date or 'present'}), "
            f"chunks={len(chunks)} size={chunk_size} workers={max(1, int(max_workers))}"
        )
        era_failed = False
        pending: list[tuple[int, list[str]]] = []
        for idx, chunk_tickers in enumerate(chunks, start=1):
            chunk_out = era_dir / f"chunk_{idx:04d}.json"
            if chunk_out.exists():
                try:
                    chunk_payloads_by_idx[idx] = json.loads(chunk_out.read_text(encoding="utf-8"))
                    continue
                except Exception:
                    pass
            pending.append((idx, chunk_tickers))

        if chunk_payloads_by_idx:
            era_state[name]["completed_chunks"] = len(chunk_payloads_by_idx)
            _progress(name, "running")

        with ThreadPoolExecutor(max_workers=max(1, int(max_workers))) as pool:
            fut_to_idx = {
                pool.submit(
                    _run_chunk_subprocess,
                    idx=idx,
                    chunk_tickers=chunk_tickers,
                    era_dir=era_dir,
                    start_date=start_date,
                    end_date=end_date,
                    era_name=name,
                    timeout_seconds=timeout_seconds,
                    retry_on_fail=retry_on_fail,
                    universe_methodology=method,
                    membership_index=membership_index,
                    price_source=source,
                ): idx
                for idx, chunk_tickers in pending
            }
            for fut in as_completed(fut_to_idx):
                idx = fut_to_idx[fut]
                try:
                    ok, payload, err = fut.result()
                except Exception as e:
                    ok, payload, err = (
                        False,
                        None,
                        {"era": name, "chunk": idx, "reason": f"future_exception:{type(e).__name__}"},
                    )
                if not ok or payload is None:
                    era_failed = True
                    failed.append(err or {"era": name, "chunk": idx, "reason": "unknown_failure"})
                    print(f"[multi-era] failed {name} chunk={idx}: {(err or {}).get('reason')}")
                    continue
                chunk_payloads_by_idx[idx] = payload
                era_state[name]["completed_chunks"] = len(chunk_payloads_by_idx)
                _progress(name, "running")
                print(f"[multi-era] progress {name}: chunk {era_state[name]['completed_chunks']}/{len(chunks)}")

        if era_failed:
            print(f"[multi-era] era failed after chunk retries: {name}")
            continue

        chunk_payloads = [chunk_payloads_by_idx[i] for i in sorted(chunk_payloads_by_idx.keys())]
        row = _aggregate_era(
            name=name,
            start_date=start_date,
            end_date=end_date,
            chunk_payloads=chunk_payloads,
            universe_size=len(watchlist),
        )
        row["universe_methodology"] = method
        row["price_source"] = source
        completed.append(row)
        completed_by_era.add(name)
        _progress(None, "running")
        print(f"[multi-era] completed {name}: trades={row.get('total_trades')} oos_pf={row.get('profit_factor_net')}")

    from backtest import HISTORY_FETCH_NOTE, HISTORY_WARMUP_DAYS, INDICATOR_WARMUP_SESSIONS, SURVIVORSHIP_NOTE
    from config import get_backtest_entry_fill, get_backtest_price_cache_dir
    from market_data import SCHWAB_DAILY_EXTENDED_PERIOD_YEARS

    out = ARTIFACT_DIR / f"multi_era_backtest_schwab_only_{run_id}.json"
    era_clocks = {str(r.get("execution_clock") or "unstamped") for r in completed}
    payload = {
        "runner_contract": RUNNER_CONTRACT,
        "run_config": run_config,
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "schwab_only": source == "default",
        "universe_preset": preset,
        "universe_methodology": method,
        "universe_methodology_detail": methodology,
        "price_source": source,
        "output_dir": str(ARTIFACT_DIR),
        "entry_fill": get_backtest_entry_fill(_runtime_skill_dir()),
        "execution_clock": next(iter(era_clocks)) if len(era_clocks) == 1 else ("mixed" if era_clocks else "unstamped"),
        "history_warmup_calendar_days": HISTORY_WARMUP_DAYS,
        "history_warmup_sessions_required": INDICATOR_WARMUP_SESSIONS,
        "history_period_type": "year",
        "history_period_years": int(SCHWAB_DAILY_EXTENDED_PERIOD_YEARS),
        "history_fetch_note": HISTORY_FETCH_NOTE,
        "price_cache_dir": get_backtest_price_cache_dir(_runtime_skill_dir()) or None,
        "price_cache_enabled": bool(get_backtest_price_cache_dir(_runtime_skill_dir())),
        "survivorship_note": SURVIVORSHIP_NOTE,
        "eras": [name for _, _, name in eras],
        "results": completed,
        "failed_eras": failed,
    }
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    status = "completed" if not failed else "completed_with_failures"
    _progress(None, status)
    print(f"Multi-era backtest artifact: {out}")
    return 0 if not failed else 2


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run strict Schwab-only multi-era backtests with progress checkpoints."
    )
    parser.add_argument("--single-era", action="store_true", help="Internal mode: run one era and emit compact JSON.")
    parser.add_argument(
        "--single-chunk", action="store_true", help="Internal mode: run one ticker chunk and write JSON."
    )
    parser.add_argument("--start-date", default="", help="Era start date YYYY-MM-DD (single-era mode).")
    parser.add_argument("--end-date", default="", help="Era end date YYYY-MM-DD (single-era mode).")
    parser.add_argument("--era-name", default="", help="Era label (single-era mode).")
    parser.add_argument("--timeout-seconds", type=int, default=7200, help="Per-era timeout for orchestrated runs.")
    parser.add_argument("--retry-on-fail", type=int, default=1, help="Retry count per era after timeout/failure.")
    parser.add_argument("--no-resume", action="store_true", help="Ignore existing progress and start fresh run_id.")
    parser.add_argument("--chunk-size", type=int, default=120, help="Ticker chunk size for each era.")
    parser.add_argument("--max-workers", type=int, default=4, help="Parallel chunk worker subprocesses per era.")
    parser.add_argument("--tickers-file", default="", help="JSON file with chunk tickers (single-chunk mode).")
    parser.add_argument("--out-file", default="", help="Output JSON file path (single-chunk mode).")
    parser.add_argument(
        "--run-tag",
        default="",
        help="Override run_id (lets multiple sweep configs write to distinct chunk directories).",
    )
    parser.add_argument(
        "--env-overrides",
        default="",
        help="Path to JSON file mapping env var name -> string value, applied for the duration of this run.",
    )
    parser.add_argument(
        "--ticker-limit",
        type=int,
        default=0,
        help="Truncate the universe to the first N tickers (0 = use full Schwab watchlist; for smoke tests).",
    )
    parser.add_argument(
        "--universe-preset",
        default="sp1500",
        help="Scan-catalog universe: sp1500, sp500, nasdaq100, sector_etfs, focused.",
    )
    parser.add_argument(
        "--universe-methodology",
        choices=UNIVERSE_METHODOLOGIES,
        default=None,
        help=(
            "pit_membership gates entries by per-session index membership; fixed_watchlist uses today's "
            "list in every era. Default: pit_membership when a validated sp1500/sp500 membership file exists."
        ),
    )
    parser.add_argument(
        "--output-dir",
        default="",
        help="Directory for this run's artifacts, progress and chunks (default: validation_artifacts).",
    )
    parser.add_argument(
        "--price-source",
        choices=PRICE_SOURCES,
        default=None,
        help="default (cache + Schwab) or research_local (EODHD compact + Sharadar sidecar). "
        "Defaults to BACKTEST_PRICE_SOURCE.",
    )
    parser.add_argument(
        "--only-eras",
        default="",
        help="Comma-separated era names to run (default: all five). Example: recent_current",
    )
    parser.add_argument(
        "--warm-earnings-cache",
        action="store_true",
        help="Pre-warm Finnhub earnings cache for the universe before era chunks (PEAD/confluence).",
    )
    parser.add_argument(
        "--force-warm-earnings-cache",
        action="store_true",
        help="Force re-fetch earnings history (ignores warm progress); implies --warm-earnings-cache.",
    )
    args = parser.parse_args()

    if args.env_overrides:
        try:
            # utf-8-sig tolerates PowerShell/Windows BOM-prefixed JSON files.
            overrides = json.loads(Path(args.env_overrides).read_text(encoding="utf-8-sig"))
            if isinstance(overrides, dict):
                for k, v in overrides.items():
                    os.environ[str(k)] = str(v)
        except Exception as exc:
            print(f"[multi-era] failed to apply env overrides from {args.env_overrides}: {exc}")
            return 3

    if args.single_chunk:
        if not args.start_date or not args.era_name or not args.tickers_file or not args.out_file:
            raise SystemExit("--single-chunk requires --start-date, --era-name, --tickers-file, --out-file")
        end_date = args.end_date or None
        # A bare --single-chunk call supplies its own ticker list.
        method = args.universe_methodology or UNIVERSE_FIXED
        index = None
        if method == UNIVERSE_PIT:
            index = _PIT_PRESETS.get(_normalize_universe_preset(args.universe_preset))
            if index is None:
                print(f"[multi-era] pit_membership is not available for {args.universe_preset!r}", file=sys.stderr)
                return 3
        return _run_single_chunk(
            start_date=args.start_date,
            end_date=end_date,
            era_name=args.era_name,
            tickers_file=Path(args.tickers_file),
            out_file=Path(args.out_file),
            universe_methodology=method,
            membership_index=index,
            price_source=args.price_source,
        )
    return _orchestrate(
        timeout_seconds=args.timeout_seconds,
        retry_on_fail=args.retry_on_fail,
        resume=not args.no_resume,
        chunk_size=args.chunk_size,
        max_workers=args.max_workers,
        run_tag=args.run_tag or None,
        ticker_limit=args.ticker_limit or None,
        warm_earnings_cache=bool(args.warm_earnings_cache or args.force_warm_earnings_cache),
        force_warm_earnings_cache=bool(args.force_warm_earnings_cache),
        universe_preset=args.universe_preset,
        only_eras=args.only_eras or None,
        universe_methodology=args.universe_methodology,
        output_dir=args.output_dir or None,
        price_source=args.price_source,
    )


if __name__ == "__main__":
    raise SystemExit(main())
