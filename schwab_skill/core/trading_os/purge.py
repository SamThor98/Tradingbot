"""Soft-delete runs that miss the bar, then hard-delete after the retention window."""

from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from core.trading_os.bar import load_bar
from core.trading_os.rank import rescore_strategy
from core.trading_os.record import restore_run, soft_purge_run
from webapp.models import OsStrategyRun


def purge_below_bar(db: Session, *, dry_run: bool = True, skill_dir: Path | None = None) -> dict[str, Any]:
    strategies = {row.strategy for row in db.query(OsStrategyRun).filter(OsStrategyRun.status != "purged").all()}
    for strategy in strategies:
        rescore_strategy(db, strategy, skill_dir=skill_dir, purge=False)
    rows = db.query(OsStrategyRun).filter(OsStrategyRun.status != "purged").all()
    planned = [row.id for row in rows if not row.passed_bar]
    moved: list[str] = []
    if not dry_run:
        for run_id in planned:
            soft_purge_run(db, run_id, skill_dir=skill_dir)
            moved.append(run_id)
    return {"dry_run": dry_run, "planned": planned, "moved": moved, "kept": [row.id for row in rows if row.passed_bar]}


def expire_purged(db: Session, *, dry_run: bool = True, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    rows = db.query(OsStrategyRun).filter(OsStrategyRun.status == "purged").all()
    due = []
    for row in rows:
        stamp = row.purge_after
        if stamp is None:
            continue
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        if stamp <= now:
            due.append(row)
    deleted: list[str] = []
    if not dry_run:
        for row in due:
            folder = Path(row.folder) if row.folder else None
            if folder and folder.exists():
                shutil.rmtree(folder, ignore_errors=True)
            db.delete(row)
            deleted.append(row.id)
        db.commit()
    return {"dry_run": dry_run, "due": [row.id for row in due], "deleted": deleted}


def restore(db: Session, run_id: str, skill_dir: Path | None = None) -> dict[str, Any]:
    return restore_run(db, run_id, skill_dir=skill_dir)


def retention_days() -> int:
    return int(load_bar()["purge_retention_days"])
