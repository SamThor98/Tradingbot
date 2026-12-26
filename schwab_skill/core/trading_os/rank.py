"""Re-rank one strategy against the best average R of its other runs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from core.trading_os.bar import load_bar, score_run
from core.trading_os.live_gate import evaluate_live
from core.trading_os.summary import build_summary
from webapp.models import OsStrategyRun


def _metric(row: OsStrategyRun) -> float | None:
    raw = (row.metrics_json or {}).get("avg_r")
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if value != value:
        return None
    return value


def rescore_strategy(
    db: Session,
    strategy: str,
    *,
    skill_dir: Path | None = None,
    purge: bool = True,
) -> dict[str, Any]:
    """Keep runs within the configured band of the best other run. Soft-purge the rest."""
    from core.trading_os.record import soft_purge_run
    from core.trading_os.store import read_run_folder

    bar = load_bar()
    rows = db.query(OsStrategyRun).filter(OsStrategyRun.strategy == strategy).all()
    safe: list[OsStrategyRun] = []
    for row in rows:
        score = score_run(
            row.metrics_json or {},
            config=row.config_json or {},
            provenance=row.provenance_json or {},
            bar=bar,
            best_score=0.0,
        )
        # best_score=0 only bypasses the first-run check while measuring safety.
        if score["safety_ok"] and _metric(row) is not None:
            safe.append(row)
    kept: list[str] = []
    missed: list[str] = []
    best_seen: float | None = None
    for row in rows:
        others = [_metric(item) for item in safe if item.id != row.id]
        prior = max((value for value in others if value is not None), default=None)
        if prior is not None:
            best_seen = prior if best_seen is None else max(best_seen, prior)
        score = score_run(
            row.metrics_json or {},
            config=row.config_json or {},
            provenance=row.provenance_json or {},
            bar=bar,
            best_score=prior,
        )
        trades: list[dict[str, Any]] = []
        if row.folder:
            try:
                trades = list(read_run_folder(Path(row.folder)).get("trades") or [])
            except Exception:
                trades = []
        live = evaluate_live(trades, bar)
        if row.status == "purged":
            continue
        row.passed_bar = bool(score["passed"])
        row.status = "kept" if score["passed"] else "below_bar"
        metrics = dict(row.metrics_json or {})
        metrics["ready_for_small_live"] = bool(live["ready_for_small_live"])
        metrics["live_reasons"] = list(live["reasons"])
        row.metrics_json = metrics
        row.summary_json = build_summary(
            strategy=row.strategy,
            metrics=metrics,
            score=score,
            config=row.config_json or {},
        )
        if row.passed_bar:
            kept.append(row.id)
        else:
            missed.append(row.id)
    db.commit()
    moved: list[str] = []
    if purge:
        for run_id in missed:
            row = db.get(OsStrategyRun, run_id)
            reasons = list((row.summary_json or {}).get("reasons") or []) if row else []
            only_first = reasons == ["first run cannot pass; best so far cannot be itself"]
            if only_first:
                continue
            soft_purge_run(db, run_id, skill_dir=skill_dir)
            moved.append(run_id)
    return {"strategy": strategy, "best_expectancy": best_seen, "best_score": best_seen, "kept": kept, "missed": missed, "moved": moved}
