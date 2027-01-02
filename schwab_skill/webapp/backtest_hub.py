"""Backtest landing hub: queue summary, outcomes, allowlisted artifacts."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.artifact_registry import aggregate_by_family, classify_artifact, load_index, lookup_file
from core.json_shapes import dict_or_empty

from .backtest_labels import attach_run_labels
from .backtest_leaderboard import rank_backtests
from .backtest_outcomes import evaluate_run, fallback_share, methodology_of
from .decision_dashboard_service import (
    build_decision_dashboard_snapshot,
    latest_ablation_status,
    latest_registry_decision,
    latest_slo_gate_status,
    latest_validation_status,
    load_validation_artifact,
    signal_edge_validation_status,
)

# Basename-only. Paths, ``..``, and absolute names are rejected.
ARTIFACT_ALLOWLIST: dict[str, dict[str, str]] = {
    "phase2_edge_audit.json": {
        "kind": "phase2",
        "title": "Promotion verdict (multi-era)",
        "dir": "validation_artifacts",
    },
    "continuous_validation_status.json": {
        "kind": "validation",
        "title": "Latest validation run",
        "dir": "validation_artifacts",
    },
    "latest_ablation_report.json": {
        "kind": "ablation",
        "title": "Ablation / parameter tests",
        "dir": "validation_artifacts",
    },
    "latest_slo_gate_status.json": {
        "kind": "slo",
        "title": "Reliability gate (SLO)",
        "dir": "validation_artifacts",
    },
    "signal_edge_shadow_counterfactual_control_legacy_aug.json": {
        "kind": "signal_edge",
        "title": "Signal-edge rank filter evidence",
        "dir": "validation_artifacts",
    },
    "entry_timing_shadow_counterfactual_control_legacy_aug.json": {
        "kind": "signal_edge",
        "title": "Entry-timing evidence",
        "dir": "validation_artifacts",
    },
    "early_stopout_cohorts_control_legacy_aug.json": {
        "kind": "signal_edge",
        "title": "Early-stopout cohorts",
        "dir": "validation_artifacts",
    },
    "rank_filter_counterfactual_control_legacy_aug.json": {
        "kind": "signal_edge",
        "title": "Rank-filter counterfactual",
        "dir": "validation_artifacts",
    },
    "open_research_sort_exit.json": {
        "kind": "open_research",
        "title": "Sort, exit replay, PEAD coverage",
        "dir": "validation_artifacts",
    },
    ".backtest_results.json": {
        "kind": "performance",
        "title": "Performance snapshot (last CI backtest)",
        "dir": "skill",
    },
}

FORBIDDEN_NAMES = frozenset({".env", "tokens_account.enc", "tokens_market.enc"})


def resolve_artifact_path(skill_dir: Path, name: str) -> Path | None:
    """Return an allowlisted path or None. Never follows ``..`` or abs paths."""
    raw = str(name or "").strip()
    if not raw or raw in FORBIDDEN_NAMES:
        return None
    if "/" in raw or "\\" in raw or ".." in raw:
        return None
    meta = ARTIFACT_ALLOWLIST.get(raw)
    if meta is None:
        return None
    root = Path(skill_dir).resolve()
    if meta["dir"] == "skill":
        candidate = (root / raw).resolve()
    else:
        candidate = (root / "validation_artifacts" / raw).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.exists() or not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def _mtime_iso(path: Path) -> str | None:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()
    except Exception:
        return None


def created_at_sort_key(row: Any) -> datetime:
    ts = getattr(row, "created_at", None)
    if ts is None:
        return datetime.min
    tzinfo = getattr(ts, "tzinfo", None)
    if tzinfo is None:
        return ts
    try:
        return ts.astimezone(timezone.utc).replace(tzinfo=None)
    except Exception:
        return ts.replace(tzinfo=None)


def sample_split_disclosure(result: dict[str, Any] | None = None) -> dict[str, Any]:
    """The portfolio replay reports one window. It does not split in-sample and out-of-sample.

    ``core.setup_rule_search.baseline_report`` is the path that keeps discovery
    and oos slices in separate keys. That report is not this summary.
    """
    result = result or {}
    diag = dict_or_empty(result.get("diagnostics"))
    entry_fill = result.get("entry_fill") or diag.get("entry_fill")
    if not entry_fill:
        entry_fill = "unknown" if "total_trades" in result else "next_open"
    return {
        "separated": False,
        "in_sample": None,
        "out_of_sample": None,
        "window": {
            "start": result.get("start_date"),
            "end": result.get("end_date"),
        },
        "entry_fill": entry_fill,
        "stop_fill": "gap_open_else_close",
        "reason": (
            "This summary is one backtest window. It is not split into in-sample and "
            "out-of-sample. Entry uses the named fill (default next open). "
            "If the session open has already gapped through the stop, the fill is "
            "that open. Otherwise stops and time exits use the daily close. A low "
            "that touches the stop without a gap-through open or a close through "
            "the stop does not fill in this replay. Maximum favorable and adverse "
            "excursion still read the high and low. The tab-agent book fills when "
            "the low touches the stop; that book is not this summary."
        ),
    }



_SPY_CLOSE_CACHE: dict[str, list[tuple[str, float]]] = {}


def _load_spy_closes() -> list[tuple[str, float]]:
    if "spy" in _SPY_CLOSE_CACHE:
        return _SPY_CLOSE_CACHE["spy"]
    rows: list[tuple[str, float]] = []
    duckdb_path = Path("C:/TB_data/datalayer/tb.duckdb")
    if duckdb_path.is_file():
        try:
            import duckdb

            con = duckdb.connect(str(duckdb_path), read_only=True)
            try:
                for dt, c in con.execute(
                    "SELECT CAST(session_date AS VARCHAR), close FROM v_benchmarks "
                    "WHERE ticker = 'SPY' AND close IS NOT NULL AND close > 0 ORDER BY session_date"
                ).fetchall():
                    rows.append((str(dt)[:10], float(c)))
            finally:
                con.close()
        except Exception:
            rows = []
    _SPY_CLOSE_CACHE["spy"] = rows
    return rows


def _compute_sharpe_from_equity_curve(result: dict[str, Any]) -> float | None:
    for key in ("sharpe_ratio", "sharpe", "periodic_sharpe"):
        val = result.get(key)
        if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val):
            return round(float(val), 2)
    curve = result.get("equity_curve")
    if not isinstance(curve, list) or len(curve) < 5:
        return None
    pts: list[tuple[str, float]] = []
    for pt in curve:
        if not isinstance(pt, dict):
            continue
        eq = pt.get("equity")
        dt = str(pt.get("date") or "")[:10]
        if isinstance(eq, (int, float)) and not isinstance(eq, bool) and math.isfinite(eq) and eq > 0:
            pts.append((dt, float(eq)))
    if len(pts) < 5:
        return None
    rets = [(pts[i][1] / pts[i - 1][1]) - 1.0 for i in range(1, len(pts)) if pts[i - 1][1] > 0]
    if len(rets) < 4:
        return None
    mean_r = sum(rets) / len(rets)
    var = sum((r - mean_r) ** 2 for r in rets) / (len(rets) - 1)
    if var <= 0:
        return None
    periods_per_year = 252.0
    try:
        d0 = datetime.fromisoformat(pts[0][0])
        d1 = datetime.fromisoformat(pts[-1][0])
        years = max((d1 - d0).days / 365.25, 1.0 / 252.0)
        periods_per_year = max(1.0, min(252.0, len(rets) / years))
    except Exception:
        pass
    sharpe = round((mean_r / math.sqrt(var)) * math.sqrt(periods_per_year), 2)
    return 0.0 if sharpe == 0 else sharpe


def _compute_alpha_vs_spy(result: dict[str, Any]) -> float | None:
    for key in ("alpha_vs_spy_pct", "excess_return_pct"):
        val = result.get(key)
        if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val):
            return round(float(val), 2)
    ret = result.get("total_return_net_pct")
    start_s = str(result.get("start_date") or "")[:10]
    end_s = str(result.get("end_date") or "")[:10]
    if not isinstance(ret, (int, float)) or isinstance(ret, bool) or not math.isfinite(ret) or len(start_s) != 10 or len(end_s) != 10:
        return None
    spy = _load_spy_closes()
    if not spy:
        return None
    c_start = None
    c_end = None
    for dt, c in spy:
        if c_start is None and dt >= start_s:
            c_start = c
        if dt <= end_s:
            c_end = c
        elif c_start is not None:
            break
    if c_start is None or c_end is None or c_start <= 0:
        return None
    spy_ret_pct = ((c_end / c_start) - 1.0) * 100.0
    return round(float(ret) - spy_ret_pct, 2)


def result_metrics_summary(result: Any) -> dict[str, Any] | None:
    if not isinstance(result, dict) or "total_trades" not in result:
        return None
    trades = result.get("total_trades")
    profit_factor = result.get("profit_factor_net")
    try:
        raw_trades: Any = trades
        trade_count = int(raw_trades)
    except (TypeError, ValueError):
        trade_count = None
    # Empty books are not a profit factor. A counted all-losing book keeps 0.
    if trade_count == 0:
        profit_factor = None
    diag = dict_or_empty(result.get("diagnostics"))
    out: dict[str, Any] = {
        "total_trades": trades,
        "win_rate_net": result.get("win_rate_net"),
        "total_return_net_pct": result.get("total_return_net_pct"),
        "cagr_net_pct": result.get("cagr_net_pct"),
        "max_drawdown_net_pct": result.get("max_drawdown_net_pct"),
        "sharpe_ratio": _compute_sharpe_from_equity_curve(result),
        "alpha_vs_spy_pct": _compute_alpha_vs_spy(result),
        "profit_factor_net": profit_factor,
        "entry_fill": result.get("entry_fill") or diag.get("entry_fill"),
        "execution_clock": result.get("execution_clock") or diag.get("execution_clock") or "unstamped",
        "artifact_methodology": methodology_of(result),
    }
    findings = result.get("findings")
    if isinstance(findings, str) and findings.strip():
        snippet = findings.strip()
        out["findings_preview"] = snippet[:280] + ("…" if len(snippet) > 280 else "")
    hold = result.get("avg_holding_days")
    if hold is not None:
        out["avg_holding_days"] = hold
    integrity = result.get("data_integrity") if isinstance(result.get("data_integrity"), dict) else {}
    if integrity:
        share = fallback_share(integrity)
        out["fallback_share"] = round(float(share), 4)
        mode = integrity.get("membership_filter_mode")
        if mode:
            out["membership_filter_mode"] = mode
        loaded = integrity.get("membership_input_universe")
        if loaded is not None:
            try:
                out["membership_input_universe"] = int(loaded)
            except (TypeError, ValueError):
                pass
        out["history_fetch_total"] = int(integrity.get("history_fetch_total") or 0)
        out["history_fetch_too_short"] = int(integrity.get("history_fetch_too_short") or 0)
    ranks = trade_ranks_for_summary(result)
    if ranks is not None:
        out["trade_ranks"] = ranks
    out["sample_split"] = sample_split_disclosure(result)
    return out


def stored_result_parts(result: Any) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Split a stored payload into a finished result and an in-run tape.

    A running replay stores ``{"progress": {...}}`` in ``result_json`` until
    the final metrics replace it. That blob is not a finished result.
    """
    if not isinstance(result, dict) or not result:
        return None, None
    if "total_trades" in result:
        return result, None
    progress = result.get("progress")
    if isinstance(progress, dict):
        return None, progress
    return None, None


def trade_ranks_for_summary(result: Any) -> dict[str, Any] | None:
    if not isinstance(result, dict):
        return None
    ranks = result.get("trade_ranks")
    if not isinstance(ranks, dict):
        return None
    raw_best: Any = ranks.get("best") or []
    raw_worst: Any = ranks.get("worst") or []
    best = [row for row in raw_best if isinstance(row, dict)][:5]
    worst = [row for row in raw_worst if isinstance(row, dict)][:5]
    if not best and not worst:
        return None
    try:
        raw_closed: Any = ranks.get("closed")
        closed = int(raw_closed)
    except (TypeError, ValueError):
        closed = len(best) + len(worst)
    return {"closed": closed, "best": best, "worst": worst}


def public_trade_progress(progress: Any) -> dict[str, Any] | None:
    """Tape shown while a replay is still running."""
    if not isinstance(progress, dict):
        return None
    raw_ranks = progress.get("trade_ranks")
    ranks: dict[str, Any] = raw_ranks if isinstance(raw_ranks, dict) else progress
    try:
        raw_closed: Any = ranks.get("closed") if ranks.get("closed") is not None else progress.get("closed") or 0
        closed = int(raw_closed)
    except (TypeError, ValueError):
        closed = 0
    raw_best: Any = ranks.get("best") or []
    raw_worst: Any = ranks.get("worst") or []
    best = [row for row in raw_best if isinstance(row, dict)][:5]
    worst = [row for row in raw_worst if isinstance(row, dict)][:5]
    if closed <= 0 and not best and not worst:
        return None
    return {"closed": closed, "best": best, "worst": worst}


def annotate_run_list_item(item: dict[str, Any], parsed: Any) -> None:
    """Set list fields from a stored result without treating live progress as done."""
    final, progress = stored_result_parts(parsed)
    item["has_result"] = final is not None
    if final is not None:
        summary = result_metrics_summary(final)
        if summary is not None:
            item["result_summary"] = summary
        return
    tape = public_trade_progress(progress)
    if tape is not None:
        item["progress"] = tape


def previous_summary_map(
    rows: list[Any],
    *,
    parse_result: Any,
) -> dict[str, dict[str, Any]]:
    completed: list[tuple[Any, dict[str, Any]]] = []
    for row in sorted(rows, key=created_at_sort_key):
        raw = getattr(row, "result_json", None)
        parsed = parse_result(raw) if raw else {}
        if not isinstance(parsed, dict):
            parsed = {}
        summary = result_metrics_summary(parsed)
        if getattr(row, "status", None) == "success" and summary:
            completed.append((row, summary))
    prev: dict[str, dict[str, Any]] = {}
    last_by_family: dict[str, dict[str, Any]] = {}
    for row, summary in completed:
        family = str(methodology_of(summary)["family"])
        last_summary = last_by_family.get(family)
        if last_summary is not None:
            prev[str(row.id)] = last_summary
        last_by_family[family] = summary
    return prev


def queue_position_map(rows: list[Any]) -> dict[str, int]:
    active = [row for row in rows if getattr(row, "status", None) in {"queued", "running"}]
    active.sort(key=created_at_sort_key)
    return {str(row.id): idx + 1 for idx, row in enumerate(active)}


def serialize_run(
    row: Any,
    *,
    result: dict[str, Any] | None,
    spec: dict[str, Any] | None,
    include_result: bool = False,
    queue_busy: bool = False,
    queue_position: int | None = None,
    previous_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    status = getattr(row, "status", None)
    err = getattr(row, "error_message", None)
    spec = spec or {}
    evaluated = evaluate_run(
        status=status,
        result=result,
        error_message=err,
        queue_busy=queue_busy,
        spec=spec,
        queue_position=queue_position,
        previous_summary=previous_summary,
    )
    created = getattr(row, "created_at", None)
    item: dict[str, Any] = {
        "id": getattr(row, "id", None),
        "celery_task_id": getattr(row, "celery_task_id", None),
        "status": status,
        "spec": spec,
        "error_message": err,
        "created_at": created.isoformat() if created is not None else None,
        "has_result": bool(result),
        "queue_position": queue_position,
        "outcome": evaluated["outcome"],
        "next_steps": evaluated["next_steps"],
        "briefing": evaluated.get("briefing") or {},
        "requeue_cta": evaluated.get("requeue_cta"),
        "horizon_actions": evaluated.get("horizon_actions") or [],
    }
    if result:
        summary = result_metrics_summary(result)
        if summary:
            item["result_summary"] = summary
    if include_result and result:
        item["result"] = result
    return attach_run_labels(item)


def _card(
    *,
    kind: str,
    title: str,
    exists: bool,
    generated_at: str | None,
    verdict: str,
    next_step: str,
    artifact_name: str | None = None,
    detail: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "kind": kind,
        "title": title,
        "exists": exists,
        "generated_at": generated_at,
        "verdict": verdict if exists else "Not generated yet",
        "next_step": next_step if exists else "Run this check from System when you need the evidence.",
        "artifact_name": artifact_name,
        "detail": detail or {},
    }


def _phase2_card(skill_dir: Path) -> dict[str, Any]:
    name = "phase2_edge_audit.json"
    payload = load_validation_artifact(skill_dir, name)
    path = resolve_artifact_path(skill_dir, name)
    if not payload:
        return _card(
            kind="phase2",
            title="Promotion verdict (multi-era)",
            exists=False,
            generated_at=None,
            verdict="Not generated yet",
            next_step="",
            artifact_name=name,
        )
    verdict = str(payload.get("verdict") or payload.get("recommendation") or "unknown")
    if isinstance(payload.get("recommendation"), dict):
        rec = payload["recommendation"]
        verdict = str(rec.get("verdict") or rec.get("action") or verdict)
    next_step = {
        "proceed": "Bare-signal gate is clear. Keep plugins in shadow until you decide otherwise.",
        "iterate_with_caution": "Keep iterating. Do not go LIVE on this evidence alone.",
        "halt_fix_signal_first": "Do not promote plugins. Fix the base signal first.",
        "halt_insufficient_data": "Not enough eras. Finish the multi-era replay before promoting.",
    }.get(verdict, "Read the audit detail and stay on the conservative side.")
    return _card(
        kind="phase2",
        title="Promotion verdict (multi-era)",
        exists=True,
        generated_at=payload.get("generated_at") or (_mtime_iso(path) if path else None),
        verdict=verdict,
        next_step=next_step,
        artifact_name=name,
        detail={
            "pf_mean": payload.get("pf_mean") or (payload.get("stage2_only") or {}).get("pf_mean"),
            "worst_era_pf": payload.get("worst_era_pf") or (payload.get("stage2_only") or {}).get("worst_era_pf"),
        },
    )


def _validation_card(skill_dir: Path) -> dict[str, Any]:
    status = latest_validation_status(skill_dir)
    exists = bool(status.get("exists"))
    passed = status.get("passed")
    if passed is True:
        verdict = "Passed"
        next_step = "Validation is green. Use it as supporting evidence, not a live go."
    elif passed is False:
        verdict = "Stopped"
        next_step = "Open System and fix the failed validation steps before promoting."
    elif status.get("run_status") == "running":
        verdict = "Running"
        next_step = "Wait for the validation run to finish."
    else:
        verdict = "Not generated yet"
        next_step = ""
    artifacts = dict_or_empty(status.get("latest_artifacts"))
    name = "continuous_validation_status.json"
    if artifacts.get("validate_all"):
        name = str(Path(str(artifacts["validate_all"])).name)
        if name not in ARTIFACT_ALLOWLIST:
            name = "continuous_validation_status.json"
    return _card(
        kind="validation",
        title="Latest validation run",
        exists=exists,
        generated_at=status.get("generated_at") or status.get("finished_at"),
        verdict=verdict,
        next_step=next_step,
        artifact_name=name if exists else "continuous_validation_status.json",
        detail={"run_status": status.get("run_status"), "failed_steps": status.get("failed_steps") or []},
    )


def _ablation_card(skill_dir: Path) -> dict[str, Any]:
    ablation = latest_ablation_status(skill_dir)
    exists = bool(ablation.get("exists"))
    best = ablation.get("best") if isinstance(ablation.get("best"), dict) else None
    if not exists:
        return _card(
            kind="ablation",
            title="Ablation / parameter tests",
            exists=False,
            generated_at=None,
            verdict="Not generated yet",
            next_step="",
            artifact_name="latest_ablation_report.json",
        )
    passed = bool(best and best.get("pass") is True)
    return _card(
        kind="ablation",
        title="Ablation / parameter tests",
        exists=True,
        generated_at=ablation.get("generated_at"),
        verdict="Best variant passed" if passed else "No passing champion yet",
        next_step=(
            "The best variant cleared its gates. Compare it only with runs of the same methodology."
            if passed
            else "Stay on the current settings until a variant passes."
        ),
        artifact_name="latest_ablation_report.json",
        detail=ablation.get("summary") or {},
    )


def _slo_card(skill_dir: Path) -> dict[str, Any]:
    slo = latest_slo_gate_status(skill_dir)
    exists = bool(slo.get("exists"))
    passed = slo.get("passed")
    if not exists:
        verdict = "Not generated yet"
        next_step = ""
    elif passed is True:
        verdict = "Passed"
        next_step = "Reliability gate is green."
    else:
        verdict = "Stopped"
        next_step = "Fix SLO failures on System before treating the stack as ready."
    return _card(
        kind="slo",
        title="Reliability gate (SLO)",
        exists=exists,
        generated_at=slo.get("checked_at"),
        verdict=verdict,
        next_step=next_step,
        artifact_name="latest_slo_gate_status.json",
        detail={"failures": slo.get("failures") or []},
    )


def _signal_edge_card(skill_dir: Path) -> dict[str, Any]:
    edge = signal_edge_validation_status(skill_dir)
    rec = edge.get("entry_timing_recommendation") if isinstance(edge, dict) else None
    action = None
    if isinstance(rec, dict):
        action = rec.get("action")
    exists = bool(edge) and (
        edge.get("state") not in (None, "")
        or any(
            resolve_artifact_path(skill_dir, n) and resolve_artifact_path(skill_dir, n).exists()  # type: ignore[union-attr]
            for n in (
                "signal_edge_shadow_counterfactual_control_legacy_aug.json",
                "entry_timing_shadow_counterfactual_control_legacy_aug.json",
            )
        )
    )
    if not exists:
        return _card(
            kind="signal_edge",
            title="Signal-edge recommendations",
            exists=False,
            generated_at=None,
            verdict="Not generated yet",
            next_step="",
            artifact_name="entry_timing_shadow_counterfactual_control_legacy_aug.json",
        )
    verdict = str(action or edge.get("state") or "shadow_only")
    return _card(
        kind="signal_edge",
        title="Signal-edge recommendations",
        exists=True,
        generated_at=None,
        verdict=verdict,
        next_step="Follow the binding constraint — do not promote rank filters while entry timing is the limiter.",
        artifact_name="entry_timing_shadow_counterfactual_control_legacy_aug.json",
        detail={"state": edge.get("state"), "binding_constraint": edge.get("binding_constraint")},
    )


def _performance_card(skill_dir: Path) -> dict[str, Any]:
    name = ".backtest_results.json"
    path = resolve_artifact_path(skill_dir, name)
    payload = _read_json(path) if path else None
    if not payload:
        return _card(
            kind="performance",
            title="Performance snapshot (last CI backtest)",
            exists=False,
            generated_at=None,
            verdict="Not generated yet",
            next_step="",
            artifact_name=name,
        )
    pf = payload.get("profit_factor")
    if pf is None:
        pf = payload.get("profit_factor_net")
    return _card(
        kind="performance",
        title="Performance snapshot (last CI backtest)",
        exists=True,
        generated_at=payload.get("run_at") or (_mtime_iso(path) if path else None),
        verdict=f"PF {pf}" if pf is not None else "Snapshot on file",
        next_step="This is the last CI/file snapshot. Compare it only with runs of the same methodology.",
        artifact_name=name,
        detail={
            "trades": payload.get("trades") or payload.get("total_trades"),
            "win_rate": payload.get("win_rate"),
            "profit_factor": pf,
        },
    )


def _registry_card(skill_dir: Path) -> dict[str, Any]:
    latest = latest_registry_decision(skill_dir)
    if not latest:
        return _card(
            kind="registry",
            title="Latest promotion-ledger decision",
            exists=False,
            generated_at=None,
            verdict="Not generated yet",
            next_step="",
        )
    return _card(
        kind="registry",
        title="Latest promotion-ledger decision",
        exists=True,
        generated_at=latest.get("recorded_at"),
        verdict=str(latest.get("decision") or latest.get("event_type") or "recorded"),
        next_step="Ledger decisions stay on System. Use this as context for your queued runs.",
        detail={"target": latest.get("target"), "rationale": latest.get("rationale") or []},
    )


def _open_research_card(skill_dir: Path) -> dict[str, Any]:
    name = "open_research_sort_exit.json"
    path = resolve_artifact_path(skill_dir, name)
    payload = _read_json(path) if path else None
    if not payload:
        return _card(
            kind="open_research",
            title="Sort, exit replay, PEAD coverage",
            exists=False,
            generated_at=None,
            verdict="Not generated yet",
            next_step="",
            artifact_name=name,
        )
    verdict = str(payload.get("verdict") or "unknown")
    next_step = {
        "shadow_ready_sort_key_not_promoted": (
            "The walk-forward less-extended percentile clears the floors. "
            "Leave SCAN_LIVE_SORT_KEY on signal_score. Daily top-5 by that score "
            "does not clear the mean floor on the control book."
        ),
        "do_not_promote_sort_key": "Leave the live sort on signal_score.",
        "clears_floors_but_not_enough_lift": (
            "The percentile clears the floors without enough lift to change the live sort."
        ),
    }.get(verdict, "Read the artifact. The live sort key stays signal_score.")
    return _card(
        kind="open_research",
        title="Sort, exit replay, PEAD coverage",
        exists=True,
        generated_at=payload.get("generated_at") or (_mtime_iso(path) if path else None),
        verdict=verdict,
        next_step=next_step,
        artifact_name=name,
        detail={
            "control_wf_inv_pts_pf": payload.get("control_wf_inv_pts_pf"),
            "control_take_every_pf": payload.get("control_take_every_pf"),
            "control_top5_signal_pf": payload.get("control_top5_signal_pf"),
            "exit_grace_pf": payload.get("exit_grace_pf"),
            "pead_coverage_20d": payload.get("pead_coverage_20d"),
        },
    )


def related_evidence_cards(skill_dir: Path) -> list[dict[str, Any]]:
    if skill_dir is None or not Path(skill_dir).exists():
        empty = [
            _phase2_card(Path(".")),
            _validation_card(Path(".")),
            _ablation_card(Path(".")),
            _slo_card(Path(".")),
            _signal_edge_card(Path(".")),
            _performance_card(Path(".")),
            _registry_card(Path(".")),
            _open_research_card(Path(".")),
        ]
        for card in empty:
            card["exists"] = False
            card["verdict"] = "Not generated yet"
            card["next_step"] = "Not available in this environment."
        return empty
    root = Path(skill_dir)
    cards = [
        _phase2_card(root),
        _validation_card(root),
        _ablation_card(root),
        _slo_card(root),
        _signal_edge_card(root),
        _performance_card(root),
        _registry_card(root),
        _open_research_card(root),
    ]
    for card in cards:
        if card["exists"] and card["kind"] in _PERFORMANCE_CARD_KINDS and card.get("artifact_name"):
            method = _artifact_methodology(root, str(card["artifact_name"]))
            if method:
                card["artifact_class"] = method["class"]
                card["detail"] = {**card["detail"], "methodology": method}
    return cards


_PERFORMANCE_CARD_KINDS = frozenset({"phase2", "ablation", "signal_edge", "performance", "open_research"})


def _artifact_methodology(skill_dir: Path, name: str) -> dict[str, Any] | None:
    path = resolve_artifact_path(skill_dir, name)
    if path is None or not path.is_file():
        return None
    entry = lookup_file(skill_dir, path)
    if entry is None:
        payload = _read_json(path)
        if payload is None:
            return None
        engine = "dashboard_replay" if name == ".backtest_results.json" else "validation_artifact"
        entry = classify_artifact(payload, kind="validation_artifact", engine=engine)
    return {
        "class": entry["class"],
        "execution_clock": entry["execution_clock"]["clock"],
        "family": entry["comparable_family"],
        "aggregable": entry["aggregable"],
    }


def _registry_overview(skill_dir: Path) -> dict[str, Any] | None:
    registry = load_index(skill_dir) if skill_dir else {}
    if not registry:
        return None
    return {
        "generated_at": registry.get("generated_at"),
        "total": registry.get("total"),
        "counts_by_class": {k: v for k, v in (registry.get("counts_by_class") or {}).items() if v},
    }


def campaign_by_family(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Weekend-campaign PF grouped by methodology family."""
    rows: list[dict[str, Any]] = []
    for run in runs:
        spec = dict_or_empty(run.get("spec"))
        summary = run.get("result_summary")
        if not str(spec.get("theory_name") or "").strip().startswith("wknd "):
            continue
        if run.get("status") != "success" or not isinstance(summary, dict):
            continue
        method = methodology_of(summary)
        rows.append({**method, "profit_factor_net": summary.get("profit_factor_net")})
    return aggregate_by_family(rows)


def list_artifact_catalog(skill_dir: Path) -> list[dict[str, Any]]:
    root = Path(skill_dir) if skill_dir else Path(".")
    items: list[dict[str, Any]] = []
    for name, meta in ARTIFACT_ALLOWLIST.items():
        path = resolve_artifact_path(root, name)
        exists = bool(path and path.exists())
        items.append(
            {
                "name": name,
                "kind": meta["kind"],
                "title": meta["title"],
                "exists": exists,
                "generated_at": _mtime_iso(path) if exists and path else None,
            }
        )
    return items


def artifact_detail(skill_dir: Path, name: str) -> dict[str, Any] | None:
    path = resolve_artifact_path(skill_dir, name)
    if path is None:
        return None
    meta = ARTIFACT_ALLOWLIST[name]
    payload = _read_json(path)
    detail = {
        "name": name,
        "kind": meta["kind"],
        "title": meta["title"],
        "exists": payload is not None,
        "generated_at": _mtime_iso(path) if path.exists() else None,
        "summary": payload if isinstance(payload, dict) else {},
    }
    if payload is not None and meta["kind"] in _PERFORMANCE_CARD_KINDS:
        detail["methodology"] = _artifact_methodology(skill_dir, name)
    return detail


def _hub_provenance(latest_success: dict[str, Any] | None) -> dict[str, Any]:
    from data_provenance import operator_provenance

    as_of = None
    if isinstance(latest_success, dict):
        finished = latest_success.get("finished_at") or latest_success.get("created_at")
        as_of = finished if isinstance(finished, str) else None
    return operator_provenance(
        kind="backtest",
        source="local backtest runs and validation artifact cards",
        as_of=as_of,
        stale=False,
        note=sample_split_disclosure(None)["reason"],
    )


def build_hub(
    *,
    skill_dir: Path,
    runs: list[dict[str, Any]],
    queue_busy: bool,
    concurrency_note: str,
    last_scan: dict[str, Any] | None = None,
    leaderboard_runs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    queued = [r for r in runs if r.get("status") == "queued"]
    running = [r for r in runs if r.get("status") == "running"]
    failed = [r for r in runs if r.get("status") == "failed"]
    latest = runs[0] if runs else None
    latest_success = next(
        (r for r in runs if r.get("status") == "success" and (r.get("has_result") or r.get("result_summary"))),
        None,
    )
    decision = None
    try:
        decision = build_decision_dashboard_snapshot(
            skill_dir=skill_dir,
            last_scan=last_scan or {},
        )
    except Exception:
        decision = None
    board_source = leaderboard_runs
    if board_source is None:
        board_source = [r for r in runs if r.get("status") == "success" and r.get("has_result")]
    return {
        "queue": {
            "busy": queue_busy,
            "queued": len(queued),
            "running": len(running),
            "failed": len(failed),
            "total": len(runs),
            "concurrency_note": concurrency_note,
        },
        "latest_run": latest,
        "latest_success": latest_success,
        "runs": runs,
        "related": related_evidence_cards(skill_dir),
        "promotion_readiness": (decision or {}).get("promotion_readiness") if decision else None,
        "leaderboard": rank_backtests(board_source),
        "campaign_families": campaign_by_family(board_source),
        "artifact_registry": _registry_overview(skill_dir),
        "sample_split": sample_split_disclosure(
            (latest_success or {}).get("result_summary") if isinstance(latest_success, dict) else None
        ),
        "provenance": _hub_provenance(latest_success if isinstance(latest_success, dict) else None),
    }


_HUB_SPEC_KEYS = (
    "schema_version",
    "theory_name",
    "universe_mode",
    "universe_preset",
    "strategy_ids",
    "scan_timeframe",
    "start_date",
    "end_date",
    "slippage_bps_per_side",
    "fee_per_share",
    "min_fee_per_order",
    "max_adv_participation",
)
_HUB_SUMMARY_KEEP = (
    "total_trades",
    "profit_factor_net",
    "win_rate_net",
    "total_return_net_pct",
    "max_drawdown_net_pct",
    "membership_filter_mode",
    "cagr_net_pct",
    "sharpe_ratio",
    "alpha_vs_spy_pct",
    "execution_clock",
    "entry_fill",
)


def _hub_keep_value(value: Any) -> bool:
    if value is None:
        return False
    if value == "":
        return False
    if value == [] or value == {}:
        return False
    return True


def _hub_compact_map(raw: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in raw.items() if _hub_keep_value(value)}


def compact_horizon_actions(actions: Any, *, board: bool = False) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for action in actions or []:
        if not isinstance(action, dict):
            continue
        cta = action.get("cta") if isinstance(action.get("cta"), dict) else None
        item: dict[str, Any] = {
            "years": action.get("years"),
            "available": action.get("available"),
        }
        if not board:
            item["label"] = action.get("label")
            if action.get("reason") is not None:
                item["reason"] = action.get("reason")
            if cta:
                item["cta"] = {"kind": cta.get("kind"), "label": cta.get("label")}
        if action.get("existing_run_id"):
            item["existing_run_id"] = action.get("existing_run_id")
        out.append(item)
    return out


def compact_spec_for_hub(spec: Any) -> dict[str, Any]:
    raw = spec if isinstance(spec, dict) else {}
    out = {key: raw[key] for key in _HUB_SPEC_KEYS if key in raw and _hub_keep_value(raw[key])}
    tickers = raw.get("tickers")
    if isinstance(tickers, list) and tickers:
        out["ticker_count"] = len(tickers)
        if len(tickers) <= 8:
            out["tickers"] = [str(item) for item in tickers]
    return out


def compact_result_summary_for_hub(summary: Any) -> dict[str, Any] | None:
    if not isinstance(summary, dict):
        return None
    kept = {
        key: summary[key]
        for key in _HUB_SUMMARY_KEEP
        if key in summary and _hub_keep_value(summary[key])
    }
    if "profit_factor_net" in summary and summary.get("profit_factor_net") is None:
        kept["profit_factor_net"] = None
    method = summary.get("artifact_methodology")
    if isinstance(method, dict) and method.get("family"):
        kept["family"] = method["family"]
    return kept


def compact_run_for_hub(run: Any) -> dict[str, Any] | None:
    if not isinstance(run, dict):
        return None
    outcome = dict_or_empty(run.get("outcome"))
    item: dict[str, Any] = {
        "id": run.get("id"),
        "status": run.get("status"),
        "status_label": run.get("status_label"),
        "created_at": run.get("created_at"),
        "has_result": bool(run.get("has_result")),
        "queue_position": run.get("queue_position"),
        "error_message": run.get("error_message"),
        "display_label": run.get("display_label"),
        "window_years": run.get("window_years"),
        "spec": compact_spec_for_hub(run.get("spec")),
        "outcome": {
            "headline": outcome.get("headline"),
            "tone": outcome.get("tone"),
            "summary": outcome.get("summary"),
        },
        "horizon_actions": compact_horizon_actions(run.get("horizon_actions")),
    }
    summary = compact_result_summary_for_hub(run.get("result_summary"))
    if summary:
        item["result_summary"] = summary
    progress = run.get("progress")
    if isinstance(progress, dict):
        item["progress"] = {
            "closed": progress.get("closed"),
            "best": (progress.get("best") or [])[:3],
            "worst": (progress.get("worst") or [])[:3],
        }
    return _hub_compact_map(item)


def compact_leaderboard_for_hub(board: Any) -> dict[str, Any]:
    payload = dict(board) if isinstance(board, dict) else {}
    family_ids: dict[str, int] = {}
    for key in ("qualified", "thin", "legacy", "legacy_thin"):
        rows = payload.get(key)
        if not isinstance(rows, list):
            continue
        compact_rows: list[dict[str, Any]] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            compact_row = _hub_compact_map(
                {
                    "id": row.get("id"),
                    "display_label": row.get("display_label") or row.get("cluster_label"),
                    "profit_factor_net": row.get("profit_factor_net"),
                    "execution_clock": row.get("execution_clock") or "unstamped",
                    "entry_fill": row.get("entry_fill"),
                    "total_trades": row.get("total_trades"),
                    "total_return_net_pct": row.get("total_return_net_pct"),
                    "max_drawdown_net_pct": row.get("max_drawdown_net_pct"),
                    "sharpe_ratio": row.get("sharpe_ratio"),
                    "alpha_vs_spy_pct": row.get("alpha_vs_spy_pct"),
                    "cagr_net_pct": row.get("cagr_net_pct"),
                    "window_years": row.get("window_years"),
                    "universe_id": row.get("universe_id"),
                    "trust_tier": row.get("trust_tier"),
                    "trust_label": row.get("trust_label"),
                    "variant_count": row.get("variant_count"),
                    "cluster_pf_min": row.get("cluster_pf_min"),
                    "cluster_pf_max": row.get("cluster_pf_max"),
                    "not_schwab_clean": row.get("not_schwab_clean"),
                    "live_membership": row.get("live_membership"),
                    "horizon_actions": compact_horizon_actions(row.get("horizon_actions"), board=True),
                    "rank": row.get("rank"),
                }
            )
            if row.get("profit_factor_net") is None:
                compact_row["profit_factor_net"] = None
            if row.get("family"):
                compact_row["fam"] = family_ids.setdefault(str(row["family"]), len(family_ids))
            compact_rows.append(compact_row)
        payload[key] = compact_rows
    if family_ids:
        payload["family_index"] = list(family_ids)
    return payload


_HIDDEN_METRIC_KEYS = (
    "sharpe_ratio",
    "sharpe",
    "alpha_vs_spy_pct",
    "excess_return_pct",
    "total_return_net_pct",
    "cagr_net_pct",
    "profit_factor_net",
    "win_rate_net",
    "max_drawdown_net_pct",
)


def _trade_count(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def hide_unusable_run_metrics(hub: dict[str, Any]) -> dict[str, Any]:
    """Drop performance metrics for zero-trade and failed runs so the UI omits them."""
    if not isinstance(hub, dict):
        return hub

    def _strip(target: dict[str, Any]) -> None:
        for key in _HIDDEN_METRIC_KEYS:
            target.pop(key, None)

    for run in hub.get("runs") or []:
        if not isinstance(run, dict):
            continue
        status = str(run.get("status") or "").lower()
        summary = run.get("result_summary")
        trades = _trade_count(summary.get("total_trades")) if isinstance(summary, dict) else None
        if status in {"failed", "error", "cancelled"} or trades == 0:
            if isinstance(summary, dict):
                _strip(summary)
    board = hub.get("leaderboard")
    if isinstance(board, dict):
        for key in ("qualified", "thin", "legacy", "legacy_thin"):
            rows = board.get(key)
            if not isinstance(rows, list):
                continue
            for row in rows:
                if not isinstance(row, dict):
                    continue
                status = str(row.get("status") or "").lower()
                if status in {"failed", "error", "cancelled"} or _trade_count(row.get("total_trades")) == 0:
                    _strip(row)
    latest = hub.get("latest_success")
    if isinstance(latest, dict):
        summary = latest.get("result_summary")
        if isinstance(summary, dict) and _trade_count(summary.get("total_trades")) == 0:
            _strip(summary)
    return hub


def compact_hub_payload(hub: dict[str, Any]) -> dict[str, Any]:
    """Landing summary. Full run briefing stays on GET /api/backtest-runs/{id}."""
    out = dict(hub)
    runs = [compact_run_for_hub(row) for row in (hub.get("runs") or [])]
    compact_runs = [row for row in runs if row is not None]
    for row in compact_runs:
        outcome = row.get("outcome") if isinstance(row.get("outcome"), dict) else None
        if isinstance(outcome, dict):
            outcome.pop("summary", None)
        actions = row.get("horizon_actions")
        if isinstance(actions, list):
            row["horizon_actions"] = [
                _hub_compact_map(
                    {
                        "years": action.get("years"),
                        "available": action.get("available"),
                        "existing_run_id": action.get("existing_run_id"),
                    }
                )
                for action in actions
                if isinstance(action, dict)
            ]
    out["runs"] = compact_runs
    out.pop("latest_run", None)
    latest_success = compact_run_for_hub(hub.get("latest_success"))
    out["latest_success"] = latest_success
    run_families: dict[str, int] = {}
    hub_rows: list[dict[str, Any] | None] = [*compact_runs, latest_success]
    for raw_row in hub_rows:
        if not isinstance(raw_row, dict):
            continue
        summary = raw_row.get("result_summary")
        if isinstance(summary, dict) and summary.get("family"):
            summary["fam"] = run_families.setdefault(summary.pop("family"), len(run_families))
    if run_families:
        out["family_index"] = list(run_families)
    split = out.get("sample_split")
    if isinstance(split, dict):
        out["sample_split"] = _hub_compact_map(
            {
                "entry_fill": split.get("entry_fill"),
                "stop_fill": split.get("stop_fill"),
            }
        )
    out["leaderboard"] = compact_leaderboard_for_hub(hub.get("leaderboard"))
    related = []
    for card in hub.get("related") or []:
        if not isinstance(card, dict):
            continue
        related.append(
            _hub_compact_map(
                {
                    "kind": card.get("kind"),
                    "title": card.get("title"),
                    "exists": card.get("exists"),
                    "generated_at": card.get("generated_at"),
                    "verdict": card.get("verdict"),
                    "next_step": card.get("next_step"),
                    "artifact_name": card.get("artifact_name"),
                    "artifact_class": card.get("artifact_class"),
                }
            )
        )
    out["related"] = related
    out["view"] = "summary"
    out["detail_path"] = "/api/backtest-runs/{id}"
    return out
