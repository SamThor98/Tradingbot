"""Database catalog: the queryable source of truth for OS runs and jobs."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from core.trading_os.metrics import downsample_equity
from webapp.models import OsLoopState, OsResearchJob, OsStrategyRun


def fingerprint_spec(spec: dict[str, Any]) -> str:
    blob = json.dumps(spec, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def upsert_run(db: Session, row: dict[str, Any]) -> OsStrategyRun:
    run_id = str(row["id"])
    existing = db.get(OsStrategyRun, run_id)
    equity = downsample_equity(list(row.get("equity_curve") or []))
    payload = {
        "strategy": str(row.get("strategy") or "unnamed"),
        "run_date": str(row.get("run_date") or ""),
        "folder": str(row.get("folder") or ""),
        "status": str(row.get("status") or "kept"),
        "passed_bar": bool(row.get("passed_bar")),
        "metrics_json": dict(row.get("metrics") or {}),
        "config_json": dict(row.get("config") or {}),
        "provenance_json": dict(row.get("provenance") or {}),
        "summary_json": dict(row.get("summary") or {}),
        "equity_json": equity,
        "source": str(row.get("source") or "os"),
        "deleted_at": row.get("deleted_at"),
        "purge_after": row.get("purge_after"),
    }
    if existing is None:
        existing = OsStrategyRun(id=run_id, **payload)
        db.add(existing)
    else:
        for key, value in payload.items():
            setattr(existing, key, value)
    db.commit()
    db.refresh(existing)
    return existing


def list_runs(
    db: Session,
    *,
    strategy: str | None = None,
    run_date: str | None = None,
    passed_only: bool = False,
    include_purged: bool = False,
    limit: int = 100,
) -> list[OsStrategyRun]:
    query = db.query(OsStrategyRun)
    if not include_purged:
        query = query.filter(OsStrategyRun.status != "purged")
    if strategy:
        query = query.filter(OsStrategyRun.strategy == strategy)
    if run_date:
        query = query.filter(OsStrategyRun.run_date == run_date)
    if passed_only:
        query = query.filter(OsStrategyRun.passed_bar.is_(True))
    return query.order_by(OsStrategyRun.run_date.desc(), OsStrategyRun.created_at.desc()).limit(limit).all()


def run_to_dict(row: OsStrategyRun, *, include_equity: bool = True) -> dict[str, Any]:
    payload = {
        "id": row.id,
        "strategy": row.strategy,
        "run_date": row.run_date,
        "folder": row.folder,
        "status": row.status,
        "passed_bar": row.passed_bar,
        "metrics": row.metrics_json or {},
        "config": row.config_json or {},
        "provenance": row.provenance_json or {},
        "summary": row.summary_json or {},
        "source": row.source,
        "deleted_at": row.deleted_at.isoformat() if row.deleted_at else None,
        "purge_after": row.purge_after.isoformat() if row.purge_after else None,
    }
    if include_equity:
        payload["equity_curve"] = row.equity_json or []
    return payload


def enqueue_job(db: Session, strategy: str, spec: dict[str, Any]) -> OsResearchJob | None:
    fp = fingerprint_spec({"strategy": strategy, **spec})
    existing = db.query(OsResearchJob).filter(OsResearchJob.fingerprint == fp).first()
    if existing is not None:
        return existing
    job = OsResearchJob(
        id=uuid.uuid4().hex[:16],
        fingerprint=fp,
        strategy=strategy,
        spec_json=spec,
        status="queued",
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def next_queued_job(db: Session) -> OsResearchJob | None:
    stale_before = datetime.now(timezone.utc) - timedelta(hours=6)
    running = (
        db.query(OsResearchJob)
        .filter(OsResearchJob.status == "running", OsResearchJob.updated_at < stale_before)
        .all()
    )
    for job in running:
        job.status = "queued"
        job.error_message = "resumed after stale running state"
    if running:
        db.commit()
    return (
        db.query(OsResearchJob)
        .filter(OsResearchJob.status == "queued")
        .order_by(OsResearchJob.created_at.asc())
        .first()
    )


def mark_job(db: Session, job: OsResearchJob, status: str, *, run_id: str | None = None, error: str | None = None) -> None:
    job.status = status
    if run_id is not None:
        job.run_id = run_id
    job.error_message = error
    db.commit()


def heartbeat(db: Session, *, status: str, current_job_id: str | None = None, stats: dict[str, Any] | None = None) -> OsLoopState:
    row = db.get(OsLoopState, "local")
    now = datetime.now(timezone.utc)
    if row is None:
        row = OsLoopState(id="local", status=status, stats_json=stats or {})
        db.add(row)
    row.status = status
    row.current_job_id = current_job_id
    row.last_heartbeat = now
    if stats is not None:
        row.stats_json = stats
    db.commit()
    db.refresh(row)
    return row


def loop_snapshot(db: Session) -> dict[str, Any]:
    row = db.get(OsLoopState, "local")
    queued = db.query(OsResearchJob).filter(OsResearchJob.status == "queued").count()
    running = db.query(OsResearchJob).filter(OsResearchJob.status == "running").count()
    done = db.query(OsResearchJob).filter(OsResearchJob.status == "done").count()
    failed = db.query(OsResearchJob).filter(OsResearchJob.status == "failed").count()
    return {
        "status": row.status if row else "stopped",
        "current_job_id": row.current_job_id if row else None,
        "last_heartbeat": row.last_heartbeat.isoformat() if row and row.last_heartbeat else None,
        "last_report_at": row.last_report_at.isoformat() if row and row.last_report_at else None,
        "stats": (row.stats_json if row else {}) or {},
        "queued": queued,
        "running": running,
        "done": done,
        "failed": failed,
    }
