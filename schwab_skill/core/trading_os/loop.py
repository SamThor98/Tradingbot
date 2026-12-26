"""Autonomous research loop: queue, replay, score, propose, repeat. No orders."""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from core.trading_os.bar import load_bar, rank_score
from core.trading_os.bars import load_theme_bars
from core.trading_os.catalog import enqueue_job, heartbeat, loop_snapshot, mark_job, next_queued_job
from core.trading_os.discord_os import send_os_alert
from core.trading_os.ideas import seed_jobs
from core.trading_os.paths import SKILL_DIR, loop_dir
from core.trading_os.record import record_finished_run
from core.trading_os.sam_replay import replay_universe
from core.trading_os.variants import next_variants, spec_from_dict
from webapp.models import OsLoopState, OsResearchJob, OsStrategyRun

LOG = logging.getLogger(__name__)


def stop_path(skill_dir: Path | None = None) -> Path:
    return loop_dir(skill_dir) / "STOP"


def lock_path(skill_dir: Path | None = None) -> Path:
    return loop_dir(skill_dir) / "loop.lock"


def request_stop(skill_dir: Path | None = None) -> Path:
    path = stop_path(skill_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("stop\n", encoding="utf-8")
    return path


def clear_stop(skill_dir: Path | None = None) -> None:
    path = stop_path(skill_dir)
    if path.exists():
        path.unlink()


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import subprocess

        proc = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True, timeout=15)
        return str(pid) in (proc.stdout or "")
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def acquire_lock(skill_dir: Path | None = None) -> bool:
    path = lock_path(skill_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            old = int(path.read_text(encoding="utf-8").strip() or "0")
        except ValueError:
            old = 0
        if _pid_alive(old) and old != os.getpid():
            return False
    path.write_text(str(os.getpid()), encoding="utf-8")
    return True


def release_lock(skill_dir: Path | None = None) -> None:
    path = lock_path(skill_dir)
    if path.exists():
        try:
            if path.read_text(encoding="utf-8").strip() == str(os.getpid()):
                path.unlink()
        except OSError:
            pass


def seed_if_empty(db: Session) -> int:
    count = db.query(OsResearchJob).count()
    if count:
        return 0
    added = 0
    for job in seed_jobs():
        enqueue_job(db, job["strategy"], job["spec"])
        added += 1
    return added


def run_one_job(db: Session, job: OsResearchJob, *, skill_dir: Path, smoke: bool) -> dict[str, Any]:
    spec_dict = dict(job.spec_json or {})
    spec = spec_from_dict(spec_dict)
    start = str(spec_dict.get("start") or "2018-01-01")
    end = str(spec_dict.get("end") or datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    bars = load_theme_bars(spec.theme, start=start, end=end, skill_dir=skill_dir, smoke=smoke)
    if not bars:
        raise RuntimeError(f"no price bars for theme {spec.theme}")
    result = replay_universe(bars, spec)
    recorded = record_finished_run(
        db,
        strategy=job.strategy,
        config=spec.to_config(),
        trades=result["trades"],
        equity_curve=result["equity_curve"],
        data_start=result.get("data_start") or start,
        data_end=result.get("data_end") or end,
        source="os_loop_smoke" if smoke else "os_loop",
        skill_dir=skill_dir,
        alert=True,
    )
    if _beats_legacy(db, job.strategy, recorded):
        for child in next_variants(spec.to_config(), recorded["score"]):
            child["theme"] = spec.theme
            child["idea_kind"] = "tune"
            child["entry_mode"] = spec.entry_mode
            child["exit_mode"] = spec.exit_mode
            child["entry_filter"] = spec.entry_filter
            enqueue_job(db, job.strategy, child)
    return recorded


def _best_rank(db: Session, strategy: str) -> float | None:
    rows = (
        db.query(OsStrategyRun)
        .filter(OsStrategyRun.strategy == strategy, OsStrategyRun.status != "purged")
        .all()
    )
    scores = []
    for row in rows:
        value = rank_score(row.metrics_json or {})
        if value is not None and (row.metrics_json or {}).get("ready_for_small_live"):
            scores.append(value)
    return max(scores) if scores else None


def _beats_legacy(db: Session, strategy: str, recorded: dict[str, Any]) -> bool:
    """Fine-tune only after a new idea beats the legacy winner. Never places orders."""
    bar = load_bar()
    legacy = str(bar.get("legacy_strategy") or "sam_breakout_retest")
    if strategy == legacy:
        return False
    if not (recorded.get("metrics") or {}).get("ready_for_small_live"):
        return False
    challenger = rank_score(recorded.get("metrics") or {})
    winner = _best_rank(db, legacy)
    if challenger is None or winner is None:
        return False
    return challenger > winner


def maybe_progress_report(db: Session, bar: dict[str, Any]) -> None:
    row = db.get(OsLoopState, "local")
    hours = float(bar.get("progress_report_hours") or 6)
    now = datetime.now(timezone.utc)
    if row and row.last_report_at:
        last = row.last_report_at
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        if now - last < timedelta(hours=hours):
            return
    snap = loop_snapshot(db)
    send_os_alert(
        "progress",
        {
            "completed": snap.get("done"),
            "passed": (snap.get("stats") or {}).get("passed"),
            "queued": snap.get("queued"),
            "best": (snap.get("stats") or {}).get("best"),
            "next_step": "Loop is still running. Open https://127.0.0.1:8182/os for the library.",
            "detail": "Periodic research update",
        },
    )
    if row is None:
        heartbeat(db, status="running", stats=snap)
        row = db.get(OsLoopState, "local")
    if row:
        row.last_report_at = now
        db.commit()


def run_loop(
    db_factory,
    *,
    skill_dir: Path | None = None,
    smoke: bool = False,
    once: bool = False,
    idle_seconds: float = 15.0,
    max_jobs: int | None = None,
) -> dict[str, Any]:
    root = skill_dir or SKILL_DIR
    bar = load_bar()
    if not acquire_lock(root):
        return {"ok": False, "error": "loop already running"}
    clear_stop(root)
    ran = 0
    passed = 0
    best = None
    try:
        db = db_factory()
        try:
            seed_if_empty(db)
            heartbeat(db, status="running", stats={"passed": 0})
        finally:
            db.close()

        while True:
            if stop_path(root).exists():
                break
            db = db_factory()
            try:
                heartbeat(db, status="running")
                job = next_queued_job(db)
                if job is None:
                    heartbeat(db, status="idle", stats={"passed": passed, "best": best, "ran": ran})
                    if once:
                        break
                    db.close()
                    time.sleep(idle_seconds)
                    continue
                mark_job(db, job, "running")
                heartbeat(db, status="running", current_job_id=job.id)
                try:
                    recorded = run_one_job(db, job, skill_dir=root, smoke=smoke)
                    mark_job(db, job, "done", run_id=recorded["run_id"])
                    ran += 1
                    if recorded["score"]["passed"]:
                        passed += 1
                        best = recorded["run_id"]
                    heartbeat(db, status="running", stats={"passed": passed, "best": best, "ran": ran})
                    maybe_progress_report(db, bar)
                except Exception as exc:
                    LOG.exception("OS job failed")
                    mark_job(db, job, "failed", error=str(exc)[:2000])
                    send_os_alert("crash", {"where": job.strategy, "error": str(exc)[:180]})
                    ran += 1
                if max_jobs is not None and ran >= max_jobs:
                    break
                if once and job is not None and max_jobs is None:
                    # --once still drains? User-facing once = one job.
                    break
            finally:
                db.close()
        db = db_factory()
        try:
            heartbeat(db, status="stopped", stats={"passed": passed, "best": best, "ran": ran})
        finally:
            db.close()
        return {"ok": True, "ran": ran, "passed": passed, "best": best}
    finally:
        release_lock(root)
