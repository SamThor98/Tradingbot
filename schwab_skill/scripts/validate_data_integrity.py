#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
ARTIFACT_DIR = SKILL_DIR / "validation_artifacts"
DEFAULT_INPUT_MANIFEST = ARTIFACT_DIR / "omega2" / "data_integrity_inputs" / "manifest.json"
SYNTHETIC_EVENT_PREFIXES = ("synth_", "synthetic_", "fake_", "mock_")
sys.path.insert(0, str(SKILL_DIR))

from config import (  # noqa: E402
    get_data_integrity_fail_on_silent_fallback,
    get_data_integrity_max_fallback_unknown_count,
    get_data_integrity_min_history_bars,
    get_data_integrity_min_history_coverage_pct,
    get_data_integrity_min_pm_coverage_pct,
)
from market_data import get_daily_history_with_meta  # noqa: E402
from prediction_market import load_historical_provider  # noqa: E402
from prediction_market_experiment import load_frozen_universe  # noqa: E402
from schwab_auth import DualSchwabAuth  # noqa: E402


def _pct(n: int, d: int) -> float:
    if d <= 0:
        return 0.0
    return round((float(n) / float(d)) * 100.0, 4)


def _iso_dt(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def _render_md(report: dict[str, Any]) -> str:
    cfg = report["gate_config"]
    h = report["history_coverage"]
    pm = report["pm_coverage"]
    fb = report["fallback_accounting"]
    fails = report["gate_failures"]
    lines = [
        "# Data Integrity Gate Report",
        "",
        f"- run_at: `{report['run_at']}`",
        f"- passed: `{report['passed']}`",
        f"- status: `{report.get('status', 'passed' if report['passed'] else 'failed')}`",
        f"- start_date: `{report['start_date']}`",
        f"- end_date: `{report['end_date']}`",
        "",
        "## Gate Config",
        "",
        f"- min_history_coverage_pct: `{cfg['min_history_coverage_pct']}`",
        f"- min_history_bars: `{cfg['min_history_bars']}`",
        f"- min_pm_coverage_pct: `{cfg['min_pm_coverage_pct']}`",
        f"- fail_on_silent_fallback: `{cfg['fail_on_silent_fallback']}`",
        f"- max_fallback_unknown_count: `{cfg['max_fallback_unknown_count']}`",
        "",
        "## History Coverage",
        "",
        f"- covered_symbols: `{h['covered_symbols']}/{h['symbols_total']}`",
        f"- coverage_pct: `{h['coverage_pct']}`",
        "",
        "## PM Coverage",
        "",
        f"- matched_points: `{pm['matched_points']}/{pm['points_total']}`",
        f"- coverage_pct: `{pm['coverage_pct']}`",
        f"- exclusion_reasons: `{json.dumps(pm['exclusion_reasons'])}`",
        "",
    ]
    source = report.get("input_source") if isinstance(report.get("input_source"), dict) else {}
    if source.get("anchored") or source.get("window_source") == "bundle_manifest":
        lines.extend(
            [
                "## Anchored Gate",
                "",
                "- gate_anchored: `true`",
                f"- window_source: `{source.get('window_source')}`",
                f"- requested_window: `{json.dumps(source.get('requested_window'))}`",
                f"- bundle_end_date: `{source.get('bundle_end_date')}`",
                f"- latest_completed_session: `{source.get('latest_completed_session')}`",
                "",
            ]
        )
    lines.extend(
        [
            "## Fallback Accounting",
            "",
            f"- provider_counts: `{json.dumps(fb['provider_counts'])}`",
            f"- unknown_provider_count: `{fb['unknown_provider_count']}`",
            f"- missing_fallback_reason_count: `{fb['missing_fallback_reason_count']}`",
            f"- silent_fallback_count: `{fb['silent_fallback_count']}`",
            "",
        ]
    )
    if report.get("skipped"):
        lines.extend(["## Skipped", "", f"- skip_reason: `{report.get('skip_reason')}`", ""])
    if report.get("status") == "stale":
        lines.extend(["## Stale", "", f"- stale_reason: `{report.get('stale_reason')}`", ""])
    if fails:
        lines.extend(["## Failures", ""])
        for r in fails:
            lines.append(f"- {r}")
    return "\n".join(lines) + "\n"


def count_synthetic_pm_rows(path: Path) -> int:
    """Rows whose event id or provider marks them as generated rather than observed."""
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    if not isinstance(payload, list):
        return 0
    count = 0
    for row in payload:
        if not isinstance(row, dict):
            continue
        event_id = str(row.get("event_id") or "").strip().lower()
        provider = str(row.get("provider") or "").strip().lower()
        if event_id.startswith(SYNTHETIC_EVENT_PREFIXES) or provider in {"synthetic", "stub", "mock"}:
            count += 1
    return count


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_default_inputs(manifest_path: Path) -> dict[str, Any] | None:
    """Resolve the recovered input bundle. Returns None unless both files exist and pm_sha256 matches."""
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(manifest, dict):
        return None
    root = manifest_path.parent
    universe = root / str(manifest.get("universe_file") or "")
    pm_hist = root / str(manifest.get("pm_historical_file") or "")
    if not universe.is_file() or not pm_hist.is_file():
        return None
    expected = str(manifest.get("pm_sha256") or "").strip().lower()
    if not expected or _file_sha256(pm_hist) != expected:
        return None
    return {
        "universe_file": universe,
        "pm_historical_file": pm_hist,
        "start_date": str(manifest.get("start_date") or ""),
        "end_date": str(manifest.get("end_date") or ""),
        "manifest": str(manifest_path),
        "pm_source": manifest.get("pm_source"),
        "universe_source": manifest.get("universe_source"),
        "pm_sha256": expected,
    }


def is_rolling_default_window(start_date: str, end_date: str, today: datetime | None = None) -> bool:
    """True only when the caller marked the window as the implicit validate_all default.

    Explicit ``--start-date`` / ``--end-date`` pairs are never treated as implicit,
    even when they span 365 days and end today.
    """
    del start_date, end_date, today
    return False


def integrity_window_days(min_bars: int) -> int:
    """Calendar days that hold ``min_bars`` sessions, with slack for holidays and stale bars."""
    return max(420, math.ceil(int(min_bars) * 365 / 250) + 30)


def requested_integrity_dates(
    cli_start: str,
    cli_end: str,
    *,
    env_start: str = "",
    env_end: str = "",
    today: date | None = None,
    min_bars: int = 260,
) -> tuple[str, str, bool]:
    """Return start, end, and whether the caller left both dates unset.

    Unset CLI and env dates use a window long enough for ``min_bars``. Explicit
    dates, including a 365-day pair that ends today, stay as requested.
    """
    start_raw = (cli_start or "").strip() or (env_start or "").strip()
    end_raw = (cli_end or "").strip() or (env_end or "").strip()
    implicit = not start_raw and not end_raw
    end = date.fromisoformat(end_raw) if end_raw else (today or datetime.now(timezone.utc).date())
    if start_raw:
        start = date.fromisoformat(start_raw)
    else:
        start = end - timedelta(days=integrity_window_days(min_bars) if implicit else 365)
    return start.isoformat(), end.isoformat(), implicit


def latest_completed_session_date(now: datetime | None = None):
    from core.providers.market_provider import last_completed_session

    stamp = now or datetime.now(timezone.utc)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return last_completed_session(stamp)


def run_validation(
    *,
    start_date: str,
    end_date: str,
    universe_file: Path,
    pm_historical_file: Path,
    skill_dir: Path,
) -> dict[str, Any]:
    tickers = load_frozen_universe(universe_file, start_date=start_date)
    auth = DualSchwabAuth(skill_dir=skill_dir)
    min_history_bars = int(get_data_integrity_min_history_bars(skill_dir))
    min_history_cov_pct = float(get_data_integrity_min_history_coverage_pct(skill_dir))
    min_pm_cov_pct = float(get_data_integrity_min_pm_coverage_pct(skill_dir))
    fail_on_silent = bool(get_data_integrity_fail_on_silent_fallback(skill_dir))
    max_unknown = int(get_data_integrity_max_fallback_unknown_count(skill_dir))

    provider_counts: Counter[str] = Counter()
    fallback_reason_counts: Counter[str] = Counter()
    history_missing: list[str] = []
    history_points: dict[str, list[datetime]] = {}
    unknown_provider_count = 0
    missing_fallback_reason_count = 0

    for ticker in tickers:
        df, meta = get_daily_history_with_meta(ticker=ticker, days=5000, auth=auth, skill_dir=skill_dir)
        provider = str(meta.get("provider") or "unknown")
        provider_counts[provider] += 1
        if provider not in {"schwab", "yfinance"}:
            unknown_provider_count += 1
        if provider == "yfinance":
            reason = str(meta.get("fallback_reason") or "").strip()
            if not reason:
                missing_fallback_reason_count += 1
                fallback_reason_counts["missing"] += 1
            else:
                fallback_reason_counts[reason] += 1
        if df is None or df.empty or len(df) < min_history_bars:
            history_missing.append(ticker)
            continue
        # Constrain to requested backtest window.
        in_window = df.loc[(df.index >= start_date) & (df.index <= end_date)]
        if in_window is None or in_window.empty:
            history_missing.append(ticker)
            continue
        if len(in_window) < min_history_bars:
            history_missing.append(ticker)
            continue
        # Sample at most 40 points per symbol for PM coverage checks.
        step = max(1, int(len(in_window) / 40))
        samples = in_window.index[::step].tolist()
        points: list[datetime] = []
        for idx in samples:
            dt = idx.to_pydatetime()
            if dt.tzinfo is None:
                points.append(dt.replace(tzinfo=timezone.utc))
            else:
                points.append(dt.astimezone(timezone.utc))
        history_points[ticker] = points

    covered_symbols = len(history_points)
    symbols_total = len(tickers)
    history_cov_pct = _pct(covered_symbols, symbols_total)

    provider = load_historical_provider(pm_historical_file)
    matched_points = 0
    points_total = 0
    pm_exclusion: Counter[str] = Counter()
    per_ticker: dict[str, int] = {}
    fresh_points = 0
    for ticker, points in history_points.items():
        per_ticker[ticker] = 0
        for as_of in points:
            points_total += 1
            snap = provider.lookup_event(ticker=ticker, as_of=as_of)
            if snap is None:
                pm_exclusion["no_match"] += 1
                continue
            if snap.updated_ts is None:
                pm_exclusion["missing_updated_ts"] += 1
                continue
            matched_points += 1
            per_ticker[ticker] += 1
            if (as_of - snap.updated_ts).total_seconds() <= 24 * 3600:
                fresh_points += 1
    pm_cov_pct = _pct(matched_points, points_total)
    silent_fallback_count = int(unknown_provider_count + missing_fallback_reason_count)
    synthetic_rows = count_synthetic_pm_rows(pm_historical_file)

    gate_failures: list[str] = []
    if synthetic_rows:
        gate_failures.append(f"synthetic_pm_inputs:{synthetic_rows}")
    if history_cov_pct < min_history_cov_pct:
        gate_failures.append(f"history_coverage_below_threshold:{history_cov_pct:.4f}<{min_history_cov_pct:.4f}")
    if pm_cov_pct < min_pm_cov_pct:
        gate_failures.append(f"pm_coverage_below_threshold:{pm_cov_pct:.4f}<{min_pm_cov_pct:.4f}")
    if unknown_provider_count > max_unknown:
        gate_failures.append(f"unknown_provider_count_exceeded:{unknown_provider_count}>{max_unknown}")
    if fail_on_silent and silent_fallback_count > 0:
        gate_failures.append(f"silent_fallback_detected:{silent_fallback_count}")

    return {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "start_date": start_date,
        "end_date": end_date,
        "passed": len(gate_failures) == 0,
        "status": "passed" if not gate_failures else "failed",
        "skipped": False,
        "gate_failures": gate_failures,
        "gate_config": {
            "min_history_coverage_pct": min_history_cov_pct,
            "min_history_bars": min_history_bars,
            "min_pm_coverage_pct": min_pm_cov_pct,
            "fail_on_silent_fallback": fail_on_silent,
            "max_fallback_unknown_count": max_unknown,
        },
        "history_coverage": {
            "symbols_total": symbols_total,
            "covered_symbols": covered_symbols,
            "coverage_pct": history_cov_pct,
            "missing_symbols": history_missing[:200],
        },
        "pm_coverage": {
            "points_total": points_total,
            "matched_points": matched_points,
            "coverage_pct": pm_cov_pct,
            "exclusion_reasons": dict(pm_exclusion),
            "synthetic_rows": synthetic_rows,
            "matched_within_24h": fresh_points,
            "matched_by_ticker": per_ticker,
        },
        "fallback_accounting": {
            "provider_counts": dict(provider_counts),
            "fallback_reason_counts": dict(fallback_reason_counts),
            "unknown_provider_count": unknown_provider_count,
            "missing_fallback_reason_count": missing_fallback_reason_count,
            "silent_fallback_count": silent_fallback_count,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Pre-run data integrity validator for PM A/B pipeline")
    parser.add_argument("--start-date", default="", help="Backtest start date YYYY-MM-DD")
    parser.add_argument("--end-date", default="", help="Backtest end date YYYY-MM-DD")
    parser.add_argument("--universe-file", default="", help="Frozen universe JSON path")
    parser.add_argument("--pm-historical-file", default="", help="Historical PM snapshots JSON path")
    parser.add_argument("--output-prefix", default="data_integrity", help="Artifact filename prefix")
    parser.add_argument(
        "--allow-skip",
        action="store_true",
        help=(
            "Emit a skipped artifact and exit 0 when required PM fixture inputs "
            "are unavailable (used by validate_all in environments without PM data)."
        ),
    )
    parser.add_argument(
        "--no-default-inputs",
        action="store_true",
        help="Do not fall back to the recovered input bundle under validation_artifacts/omega2.",
    )
    parser.add_argument(
        "--implicit-window",
        action="store_true",
        help=(
            "Treat the request as the implicit rolling window; the recovered bundle window may be substituted. "
            "A standalone run with no dates does this automatically."
        ),
    )
    args = parser.parse_args()

    start_date, end_date, implicit_dates = requested_integrity_dates(
        args.start_date,
        args.end_date,
        env_start=str(os.environ.get("DATA_INTEGRITY_START_DATE") or ""),
        env_end=str(os.environ.get("DATA_INTEGRITY_END_DATE") or ""),
        min_bars=int(get_data_integrity_min_history_bars(SKILL_DIR)),
    )
    universe_raw = (args.universe_file or "").strip() or str(os.environ.get("DATA_INTEGRITY_UNIVERSE_FILE", "")).strip()
    pm_hist_raw = (args.pm_historical_file or "").strip() or str(
        os.environ.get("DATA_INTEGRITY_PM_HISTORICAL_FILE", "")
    ).strip()

    _ = _iso_dt(start_date)
    _ = _iso_dt(end_date)

    universe_path = Path(universe_raw) if universe_raw else None
    pm_hist_path = Path(pm_hist_raw) if pm_hist_raw else None
    input_source: dict[str, Any] = {"kind": "explicit"}
    if universe_path is None and pm_hist_path is None and not args.no_default_inputs:
        bundle = load_default_inputs(DEFAULT_INPUT_MANIFEST)
        if bundle is not None:
            universe_path = bundle["universe_file"]
            pm_hist_path = bundle["pm_historical_file"]
            input_source = {
                "kind": "recovered_bundle",
                "manifest": bundle["manifest"],
                "pm_source": bundle["pm_source"],
                "universe_source": bundle["universe_source"],
                "pm_sha256": bundle["pm_sha256"],
                "requested_window": [start_date, end_date],
            }
            if (args.implicit_window or implicit_dates) and bundle["start_date"] and bundle["end_date"]:
                start_date, end_date = bundle["start_date"], bundle["end_date"]
                latest = latest_completed_session_date()
                input_source.update(
                    {
                        "window_source": "bundle_manifest",
                        "anchored": True,
                        "bundle_end_date": bundle["end_date"],
                        "latest_completed_session": latest.isoformat(),
                    }
                )
    has_inputs = (
        universe_path is not None and pm_hist_path is not None and universe_path.exists() and pm_hist_path.exists()
    )

    if has_inputs:
        report = run_validation(
            start_date=start_date,
            end_date=end_date,
            universe_file=universe_path,
            pm_historical_file=pm_hist_path,
            skill_dir=SKILL_DIR,
        )
        report["input_source"] = input_source
        if input_source.get("anchored"):
            latest = str(input_source.get("latest_completed_session") or "")
            bundle_end = str(input_source.get("bundle_end_date") or end_date)
            if latest and bundle_end < latest:
                report["passed"] = False
                report["status"] = "stale"
                report["stale_reason"] = f"anchored bundle end {bundle_end} is behind latest completed session {latest}"
                report.setdefault("gate_failures", []).append(
                    f"anchored_bundle_behind_latest_session:{bundle_end}<{latest}"
                )
    else:
        if not args.allow_skip:
            missing = []
            if universe_path is None or not universe_path.exists():
                missing.append("universe_file")
            if pm_hist_path is None or not pm_hist_path.exists():
                missing.append("pm_historical_file")
            raise SystemExit(
                "Missing data-integrity inputs: "
                + ", ".join(missing)
                + ". Provide --universe-file/--pm-historical-file "
                + "(or DATA_INTEGRITY_UNIVERSE_FILE / DATA_INTEGRITY_PM_HISTORICAL_FILE)."
            )
        report = {
            "run_at": datetime.now(timezone.utc).isoformat(),
            "start_date": start_date,
            "end_date": end_date,
            "passed": False,
            "status": "skipped",
            "skipped": True,
            "gate_failures": [],
            "skip_reason": "missing_data_integrity_inputs",
            "gate_config": {
                "min_history_coverage_pct": None,
                "min_history_bars": None,
                "min_pm_coverage_pct": None,
                "fail_on_silent_fallback": None,
                "max_fallback_unknown_count": None,
            },
            "history_coverage": {
                "symbols_total": 0,
                "covered_symbols": 0,
                "coverage_pct": 0.0,
                "missing_symbols": [],
            },
            "pm_coverage": {
                "points_total": 0,
                "matched_points": 0,
                "coverage_pct": 0.0,
                "exclusion_reasons": {"skipped": 1},
            },
            "fallback_accounting": {
                "provider_counts": {},
                "fallback_reason_counts": {},
                "unknown_provider_count": 0,
                "missing_fallback_reason_count": 0,
                "silent_fallback_count": 0,
            },
        }

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    out_json = ARTIFACT_DIR / f"{args.output_prefix}_{run_id}.json"
    out_md = ARTIFACT_DIR / f"{args.output_prefix}_{run_id}.md"
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    out_md.write_text(_render_md(report), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"JSON artifact: {out_json}")
    print(f"Markdown artifact: {out_md}")
    if report.get("skipped"):
        # --allow-skip keeps the caller non-fatal; the artifact still records that nothing passed.
        return 0
    return 0 if bool(report.get("passed")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
