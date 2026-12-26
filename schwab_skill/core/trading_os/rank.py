"""Re-rank one strategy against the best expectancy so far."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from core.trading_os.bar import load_bar, score_run
from core.trading_os.summary import build_summary
from webapp.models import OsStrategyRun


def _metric(row: OsStrategyRun) -> float | None:
    raw = (row.metrics_json or {}).get("expectancy_pct")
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
    """Keep runs within the configured band of the best expectancy. Soft-purge the rest."""
    from core.trading_os.record import soft_purge_run

    bar = load_bar()
    rows = (
        db.query(OsStrategyRun)
        .filter(OsStrategyRun.strategy == strategy, OsStrategyRun.status != "purged")
        .all()
    )
    safe: list[OsStrategyRun] = []
    for row in rows:
        score = score_run(
            row.metrics_json or {},
            config=row.config_json or {},
            provenance=row.provenance_json or {},
            bar=bar,
        )
        if score["safety_ok"] and _metric(row) is not None:
            safe.append(row)
    best = max((_metric(row) for row in safe), default=None)
    kept: list[str] = []
    missed: list[str] = []
    for row in rows:
        score = score_run(
            row.metrics_json or {},
            config=row.config_json or {},
            provenance=row.provenance_json or {},
            bar=bar,
            best_expectancy=best,
        )
        row.passed_bar = bool(score["passed"])
        row.status = "kept" if score["passed"] else "below_bar"
        row.summary_json = build_summary(
            strategy=row.strategy,
            metrics=row.metrics_json or {},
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
            soft_purge_run(db, run_id, skill_dir=skill_dir)
            moved.append(run_id)
    return {"strategy": strategy, "best_expectancy": best, "kept": kept, "missed": missed, "moved": moved}
