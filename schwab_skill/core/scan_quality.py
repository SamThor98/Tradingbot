"""Completed-bar scan-quality readout. Labels only. Does not change rank or place orders."""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

LOG = logging.getLogger(__name__)
CHICAGO = ZoneInfo("America/Chicago")
HistoryFn = Callable[[str], Any]


def chicago_day(now: datetime | None = None) -> date:
    current = now or datetime.now(CHICAGO)
    if current.tzinfo is None:
        current = current.replace(tzinfo=CHICAGO)
    return current.astimezone(CHICAGO).date()


def artifact_dir(skill_dir: Path) -> Path:
    path = Path(skill_dir) / "artifacts" / "scan_quality"
    path.mkdir(parents=True, exist_ok=True)
    return path


def artifact_path(skill_dir: Path, day: date) -> Path:
    return artifact_dir(skill_dir) / f"{day.isoformat()}.json"


def _ticker(row: dict[str, Any]) -> str:
    return str(row.get("ticker") or row.get("symbol") or "").strip().upper()


def _strategy_ids(row: dict[str, Any]) -> list[str]:
    raw = row.get("strategy_ids") or row.get("triggered_strategies") or []
    if isinstance(raw, str):
        raw = [raw]
    ids = [str(item).strip().lower() for item in raw if str(item).strip()]
    top = str(row.get("top_live") or row.get("strategy_id") or "").strip().lower()
    if top and top not in ids:
        ids.append(top)
    return ids


def _float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _close_breaks_prior_high(df: Any) -> bool:
    if df is None or len(df) < 2:
        return False
    try:
        close = float(df["close"].iloc[-1])
        prior_high = float(df["high"].iloc[-2])
    except (TypeError, ValueError, KeyError):
        return False
    return close >= prior_high


def label_signal_on_completed_bars(
    row: dict[str, Any],
    history: Any,
    *,
    skill_dir: Path | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Recheck TB/WS on completed bars. Does not drop the live scan row."""
    from core.horizon_strategies import completed_daily_bars, evaluate_weekly_swing
    from stage_analysis import is_stage_2

    ticker = _ticker(row)
    ids = _strategy_ids(row)
    out: dict[str, Any] = {
        "ticker": ticker,
        "strategy_ids": ids,
        "signal_score": _float(row.get("signal_score")),
        "tb_confirmed": False,
        "ws_confirmed": False,
        "label": "unlabeled",
        "reasons": [],
    }
    if history is None or getattr(history, "empty", True):
        out["label"] = "no_history"
        out["reasons"].append("completed-bar history missing")
        return out
    daily = completed_daily_bars(history, now=now)
    if daily is None or daily.empty:
        out["label"] = "no_completed_bars"
        out["reasons"].append("no completed daily bars")
        return out
    wants_tb = (not ids) or ("trend_breakout" in ids) or ("stage2" in ids)
    wants_ws = "weekly_swing" in ids
    if wants_tb:
        stage2 = bool(is_stage_2(daily, skill_dir=skill_dir))
        prior_high = _close_breaks_prior_high(daily)
        out["tb_confirmed"] = bool(stage2 and prior_high)
        if not stage2:
            out["reasons"].append("completed-bar Stage 2 failed")
        elif not prior_high:
            out["reasons"].append("completed close below prior high")
    if wants_ws:
        weekly = evaluate_weekly_swing(history, now=now)
        out["ws_confirmed"] = bool(weekly.get("triggered"))
        if not out["ws_confirmed"]:
            reason = ""
            meta = weekly.get("meta") if isinstance(weekly.get("meta"), dict) else {}
            reason = str(meta.get("reason") or "completed-week weekly_swing failed")
            out["reasons"].append(reason)
    if out["tb_confirmed"] and out["ws_confirmed"]:
        out["label"] = "both"
    elif out["tb_confirmed"]:
        out["label"] = "trend_breakout"
    elif out["ws_confirmed"]:
        out["label"] = "weekly_swing"
    elif wants_tb or wants_ws:
        out["label"] = "provisional"
    else:
        out["label"] = "other"
    stretch = _float(row.get("pts_52w") or (row.get("score_components") or {}).get("pts_52w"))
    if stretch is not None:
        out["pts_52w"] = stretch
    altman = _float(row.get("altman_z") or row.get("altman"))
    forensic = row.get("forensic") if isinstance(row.get("forensic"), dict) else {}
    if altman is None:
        altman = _float(forensic.get("altman_z") or forensic.get("altman"))
    if altman is not None:
        out["altman_z"] = altman
    return out


def build_scan_quality_artifact(
    *,
    skill_dir: Path,
    scan_payload: dict[str, Any],
    data_quality: dict[str, Any] | None = None,
    history_fn: HistoryFn | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build the daily scan-quality document from a finished weekly scan."""
    current = now or datetime.now(timezone.utc)
    diagnostics = scan_payload.get("diagnostics") if isinstance(scan_payload.get("diagnostics"), dict) else {}
    signals = scan_payload.get("signals") if isinstance(scan_payload.get("signals"), list) else []
    dq = data_quality or {}
    quality = str(diagnostics.get("data_quality") or dq.get("data_quality") or "unknown")
    reasons = list(diagnostics.get("data_quality_reasons") or dq.get("reasons") or dq.get("data_quality_reasons") or [])
    blocked = bool(
        diagnostics.get("scan_blocked") or (scan_payload.get("diagnostics_summary") or {}).get("scan_blocked")
    )
    blocked_reason = diagnostics.get("scan_blocked_reason") or (scan_payload.get("diagnostics_summary") or {}).get(
        "scan_blocked_reason"
    )
    labeled: list[dict[str, Any]] = []
    if history_fn is not None and not blocked and quality == "ok":
        for row in signals:
            if not isinstance(row, dict):
                continue
            ticker = _ticker(row)
            if not ticker:
                continue
            try:
                history = history_fn(ticker)
            except Exception as exc:
                LOG.warning("Scan-quality history failed for %s: %s", ticker, exc)
                history = None
            labeled.append(label_signal_on_completed_bars(row, history, skill_dir=skill_dir, now=current))
    confirmed = [row for row in labeled if row.get("label") in {"trend_breakout", "weekly_swing", "both"}]
    provisional = [row for row in labeled if row.get("label") == "provisional"]
    executable = bool(quality == "ok" and not blocked)
    return {
        "day": chicago_day(current).isoformat(),
        "generated_at": current.isoformat(),
        "job_id": scan_payload.get("job_id"),
        "scan_id": diagnostics.get("scan_id"),
        "scan_timeframe": diagnostics.get("scan_timeframe") or scan_payload.get("scan_timeframe"),
        "universe_preset": diagnostics.get("universe_preset"),
        "strategy_ids": diagnostics.get("strategy_ids_requested") or diagnostics.get("strategy_ids"),
        "signals_found": scan_payload.get("signals_found", len(signals)),
        "scan_blocked": blocked,
        "scan_blocked_reason": blocked_reason,
        "data_quality": quality,
        "data_quality_reasons": reasons,
        "executable": executable,
        "confirmed": confirmed if executable else [],
        "provisional": provisional if executable else [],
        "labeled": labeled,
        "note": "Completed-bar labels only. Rank, plugin modes, and orders are unchanged.",
    }


def write_scan_quality_artifact(skill_dir: Path, artifact: dict[str, Any]) -> Path:
    day = date.fromisoformat(str(artifact.get("day")))
    path = artifact_path(skill_dir, day)
    path.write_text(json.dumps(artifact, indent=2, default=str) + "\n", encoding="utf-8")
    return path


def load_scan_quality_artifact(skill_dir: Path, day: date) -> dict[str, Any] | None:
    path = artifact_path(skill_dir, day)
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return raw if isinstance(raw, dict) else None


def recent_confirmed_cohorts(skill_dir: Path, *, lookback_days: int = 10) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    folder = artifact_dir(skill_dir)
    files = sorted(folder.glob("????-??-??.json"))
    for path in files[-max(1, lookback_days) :]:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(raw, dict):
            continue
        confirmed = raw.get("confirmed") if isinstance(raw.get("confirmed"), list) else []
        tickers = [str(item.get("ticker") or "").upper() for item in confirmed if isinstance(item, dict)]
        tickers = [t for t in tickers if t]
        if not tickers:
            continue
        rows.append({"day": raw.get("day") or path.stem, "tickers": tickers, "job_id": raw.get("job_id")})
    return rows


def mark_cohorts_to_close(
    cohorts: list[dict[str, Any]],
    *,
    history_fn: HistoryFn,
    spy_history: Any,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Mark confirmed names to the latest completed close versus SPY. Descriptive only."""
    from core.horizon_strategies import completed_daily_bars

    spy = completed_daily_bars(spy_history, now=now) if spy_history is not None else None
    spy_last = None
    spy_map: dict[str, float] = {}
    if spy is not None and not spy.empty:
        spy_last = float(spy["close"].iloc[-1])
        for idx, close in spy["close"].items():
            spy_map[str(idx)[:10]] = float(close)
    marked: list[dict[str, Any]] = []
    for cohort in cohorts:
        day = str(cohort.get("day") or "")
        names: list[dict[str, Any]] = []
        excesses: list[float] = []
        spy_entry = spy_map.get(day)
        spy_ret = None
        if spy_entry and spy_last and spy_entry > 0:
            spy_ret = (spy_last / spy_entry - 1.0) * 100.0
        for ticker in cohort.get("tickers") or []:
            try:
                hist = history_fn(str(ticker))
            except Exception:
                hist = None
            daily = completed_daily_bars(hist, now=now) if hist is not None else None
            if daily is None or daily.empty:
                names.append({"ticker": ticker, "error": "no_history"})
                continue
            entry = None
            for idx, close in daily["close"].items():
                if str(idx)[:10] == day:
                    entry = float(close)
                    break
            last = float(daily["close"].iloc[-1])
            ret = None if not entry else (last / entry - 1.0) * 100.0
            excess = None if ret is None or spy_ret is None else ret - spy_ret
            if excess is not None:
                excesses.append(excess)
            names.append(
                {
                    "ticker": ticker,
                    "entry_close": entry,
                    "last_close": last,
                    "return_pct": None if ret is None else round(ret, 4),
                    "excess_vs_spy_pct": None if excess is None else round(excess, 4),
                }
            )
        marked.append(
            {
                "day": day,
                "n": len(names),
                "spy_return_pct": None if spy_ret is None else round(spy_ret, 4),
                "mean_excess_pct": None if not excesses else round(sum(excesses) / len(excesses), 4),
                "names": names,
            }
        )
    return {
        "generated_at": (now or datetime.now(timezone.utc)).isoformat(),
        "cohorts": marked,
        "note": "Descriptive mark-to-close. Not a ranking change and not a promotion input.",
    }


def write_cohort_artifact(skill_dir: Path, payload: dict[str, Any], day: date) -> Path:
    path = artifact_dir(skill_dir) / f"cohorts_{day.isoformat()}.json"
    path.write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")
    return path
