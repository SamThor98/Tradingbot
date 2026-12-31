"""Starting the dashboard app only serves it. Job recovery and the clock are opt-in.

Each probe is a new interpreter with a temporary database and skill directory, so
"import and start the app twice" is a real second import. The tradeable brief is
forced to be due, so any clock that runs shows up as a notifier call.
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import textwrap
import time
from pathlib import Path
from typing import Any

import pytest

from core.operator_clock import (
    CLOCK_THREAD_NAME,
    OperatorClock,
    SingleOwnerLock,
    clock_lock_path,
    current_clock_owner,
)

SKILL = Path(__file__).resolve().parent.parent

_SEED = textwrap.dedent(
    """
    from webapp.db import Base, SessionLocal, engine
    from webapp.models import BacktestRun, User

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    db.add(User(id="local", email=None, auth_provider="local_dashboard"))
    db.commit()
    for status in ("queued", "running", "success"):
        db.add(BacktestRun(id=status, user_id="local", celery_task_id=status, status=status, spec_json="{}"))
    db.commit()
    db.close()
    """
)

_PROBE = textwrap.dedent(
    """
    import json, sys, threading, time
    from pathlib import Path

    import config
    config._load_env = lambda skill_dir=None: {}

    import notifier
    sent = []
    notifier.send_alert = lambda *a, **k: sent.append("alert") or True
    notifier.send_embed_alert = lambda *a, **k: sent.append("embed") or True

    import core.tradeable_brief as brief
    brief.tradeable_slot_key = lambda *a, **k: "always-due"

    from fastapi.testclient import TestClient
    from webapp import main

    main.SKILL_DIR = Path(sys.argv[1])
    clocks = []
    health = []
    for _ in range(2):
        with TestClient(main.app) as client:
            health.append(client.get("/api/health").status_code)
            time.sleep(0.5)
            clocks.append(sum(t.name == "operator-desk-clock" for t in threading.enumerate()))
    backtests = [t.name for t in threading.enumerate() if t.name.startswith("backtest-")]
    print("PROBE " + json.dumps({"sent": sent, "clocks": clocks, "health": health, "backtests": backtests}))
    """
)


def _env(db_path: Path, **extra: str) -> dict[str, str]:
    env = {
        k: v for k, v in os.environ.items() if not k.startswith(("WEBAPP_", "DISCORD", "OPERATOR_DESK", "TRADEABLE"))
    }
    env.update(
        DATABASE_URL=f"sqlite:///{db_path.as_posix()}",
        WEBAPP_SKIP_ALEMBIC="1",
        WEB_API_KEY="pytest-operator-key",
        PYTHONPATH=str(SKILL),
    )
    env.update(extra)
    return env


def _python(code: str, env: dict[str, str], *args: str) -> str:
    done = subprocess.run(
        [sys.executable, "-c", code, *args], cwd=SKILL, env=env, capture_output=True, text=True, timeout=900
    )
    assert done.returncode == 0, done.stderr[-3000:]
    return done.stdout


def _probe(db_path: Path, skill_dir: Path, **extra: str) -> dict[str, Any]:
    out = _python(_PROBE, _env(db_path, **extra), str(skill_dir))
    line = next(row for row in out.splitlines() if row.startswith("PROBE "))
    return json.loads(line.removeprefix("PROBE "))


def _all_rows(db_path: Path) -> dict[str, list[Any]]:
    conn = sqlite3.connect(db_path)
    try:
        tables = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        dump = {name: conn.execute(f'SELECT * FROM "{name}" ORDER BY 1').fetchall() for name in tables}
    finally:
        conn.close()
    return {name: rows for name, rows in dump.items() if rows}


def _statuses(db_path: Path) -> dict[str, str]:
    conn = sqlite3.connect(db_path)
    try:
        return dict(conn.execute("SELECT id, status FROM backtest_runs").fetchall())
    finally:
        conn.close()


@pytest.fixture
def seeded(tmp_path: Path) -> tuple[Path, Path, Path]:
    db_path = tmp_path / "webapp.db"
    skill_dir = tmp_path / "skill"
    marker = skill_dir / "artifacts" / "ops_automation" / "active_scan.json"
    marker.parent.mkdir(parents=True)
    marker.write_text('{"job_id": "live"}\n', encoding="utf-8")
    _python(_SEED, _env(db_path))
    return db_path, skill_dir, marker


def test_plain_startup_twice_changes_no_rows_and_runs_no_clock(seeded: tuple[Path, Path, Path]) -> None:
    db_path, skill_dir, marker = seeded
    before = _all_rows(db_path)
    assert {row[0] for row in before["backtest_runs"]} == {"queued", "running", "success"}

    for _ in range(2):
        result = _probe(db_path, skill_dir)
        assert result == {"sent": [], "clocks": [0, 0], "health": [200, 200], "backtests": []}

    assert _all_rows(db_path) == before
    assert marker.read_text(encoding="utf-8") == '{"job_id": "live"}\n'
    assert not (marker.parent / "interrupted_scan.json").exists()
    assert not clock_lock_path(skill_dir).exists()


def test_opted_in_startup_recovers_jobs_and_runs_one_clock(seeded: tuple[Path, Path, Path]) -> None:
    db_path, skill_dir, marker = seeded
    result = _probe(db_path, skill_dir, WEBAPP_STARTUP_JOB_RECOVERY="1", WEBAPP_STARTUP_OPERATOR_CLOCK="1")

    assert result["clocks"] == [1, 1]
    assert result["sent"] == ["embed"], "the slot file lets the brief post once"
    assert _statuses(db_path) == {"queued": "failed", "running": "failed", "success": "success"}
    assert not marker.exists()
    assert (marker.parent / "interrupted_scan.json").is_file()


def test_opted_in_dashboard_stays_on_standby_while_the_scheduler_owns_the_clock(
    seeded: tuple[Path, Path, Path],
) -> None:
    db_path, skill_dir, _marker = seeded
    scheduler = SingleOwnerLock(clock_lock_path(skill_dir), "scheduler")
    assert scheduler.acquire()
    try:
        result = _probe(db_path, skill_dir, WEBAPP_STARTUP_OPERATOR_CLOCK="1")
        owner = current_clock_owner(skill_dir)
    finally:
        scheduler.release()
    assert result["sent"] == []
    assert owner is not None
    assert (owner["owner"], owner["pid"]) == ("scheduler", os.getpid())


def test_clock_lock_is_dropped_when_the_owner_process_is_killed(tmp_path: Path) -> None:
    code = textwrap.dedent(
        """
        import sys, time
        from pathlib import Path
        from core.operator_clock import SingleOwnerLock, clock_lock_path
        lock = SingleOwnerLock(clock_lock_path(Path(sys.argv[1])), "scheduler")
        print(lock.acquire(), flush=True)
        time.sleep(120)
        """
    )
    env = {**os.environ, "PYTHONPATH": str(SKILL)}
    child = subprocess.Popen(
        [sys.executable, "-c", code, str(tmp_path)], cwd=SKILL, env=env, stdout=subprocess.PIPE, text=True
    )
    mine = SingleOwnerLock(clock_lock_path(tmp_path), "dashboard")
    try:
        assert child.stdout is not None
        assert child.stdout.readline().strip() == "True"
        assert mine.acquire() is False
        owner = current_clock_owner(tmp_path)
        assert owner is not None and owner["owner"] == "scheduler"
    finally:
        child.kill()
        child.wait(timeout=30)
    deadline = time.monotonic() + 10
    while not mine.acquire():
        assert time.monotonic() < deadline, "lock was not released after the owner died"
        time.sleep(0.1)
    mine.release()
    assert current_clock_owner(tmp_path) is None


def test_second_clock_takes_over_after_the_first_stops(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ticks: list[str] = []
    monkeypatch.setattr(OperatorClock, "tick", lambda self: ticks.append(self.lock.owner))
    first = OperatorClock(tmp_path, "scheduler", interval_sec=0.02)
    second = OperatorClock(tmp_path, "dashboard", interval_sec=0.02)

    def wait_for(owner: str) -> None:
        deadline = time.monotonic() + 10
        while owner not in ticks:
            assert time.monotonic() < deadline, f"{owner} never ticked"
            time.sleep(0.01)

    first.start()
    try:
        wait_for("scheduler")
        second.start()
        time.sleep(0.2)
        assert set(ticks) == {"scheduler"}
        first.stop()
        ticks.clear()
        wait_for("dashboard")
        assert set(ticks) == {"dashboard"}
    finally:
        first.stop()
        second.stop()


def test_unusable_lock_file_fails_closed(tmp_path: Path) -> None:
    path = clock_lock_path(tmp_path)
    path.mkdir(parents=True)
    assert SingleOwnerLock(path, "dashboard").acquire() is False


def test_scheduler_owns_its_ticks_only_through_the_shared_clock() -> None:
    source = (SKILL / "main.py").read_text(encoding="utf-8")
    assert 'OperatorClock(SKILL_DIR, owner="scheduler")' in source
    assert "operator_clock.start()" in source
    assert "tick_operator_desk(" not in source
    assert "tick_tradeable_brief(" not in source
    assert CLOCK_THREAD_NAME == "operator-desk-clock"
