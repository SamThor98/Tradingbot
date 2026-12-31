"""``--dashboard-reload`` replaces one verified web process and nothing else.

No test here touches a real port, dashboard, or scheduler.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, text

import scripts.start_local_dashboard as launcher

SLEEP = "import time; time.sleep(120)"
JOB = "WEBAPP_STARTUP_JOB_RECOVERY"
CLOCK = "WEBAPP_STARTUP_OPERATOR_CLOCK"


@pytest.fixture
def spawn(tmp_path: Path) -> Iterator[Any]:
    children: list[subprocess.Popen[bytes]] = []

    def _spawn(*args: str) -> int:
        child = subprocess.Popen([sys.executable, "-c", SLEEP, *args], cwd=tmp_path)
        children.append(child)
        return child.pid

    yield _spawn
    for child in children:
        child.kill()
        child.wait(timeout=30)


def test_only_this_trees_uvicorn_dashboard_may_be_stopped(spawn: Any, tmp_path: Path) -> None:
    dashboard = spawn("-m", "uvicorn", "webapp.main:app", "--port", "8182")
    scheduler = spawn("main.py")
    saas = spawn("-m", "uvicorn", "webapp.main_saas:app")

    assert launcher.web_process_problem(dashboard, tmp_path) is None
    assert "different tree" in str(launcher.web_process_problem(dashboard, tmp_path.parent))
    assert "not a uvicorn" in str(launcher.web_process_problem(scheduler, tmp_path))
    assert "not a uvicorn" in str(launcher.web_process_problem(saas, tmp_path))
    auto_reload = spawn("-m", "uvicorn", "webapp.main:app", "--port", "8182", "--reload")
    assert "auto-reload" in str(launcher.web_process_problem(auto_reload, tmp_path))
    assert "could not be inspected" in str(launcher.web_process_problem(2**22 + 1, tmp_path))


def test_normal_start_opts_in_and_reload_opts_out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_path = tmp_path / ".env"
    monkeypatch.setattr(launcher, "ENV_PATH", env_path)

    normal = launcher.web_process_env({"PATH": "x"}, dashboard_reload=False)
    assert (normal[JOB], normal[CLOCK], normal["WEBAPP_SKIP_ALEMBIC"], normal["PATH"]) == ("1", "1", "1", "x")

    assert launcher.web_process_env({CLOCK: "0"}, dashboard_reload=False)[CLOCK] == "0"
    env_path.write_text(f"{CLOCK}=0\n", encoding="utf-8")
    from_file = launcher.web_process_env({}, dashboard_reload=False)
    assert CLOCK not in from_file, "the app reads the operator's .env value itself"
    assert from_file[JOB] == "1"

    reload_env = launcher.web_process_env({JOB: "1", CLOCK: "1"}, dashboard_reload=True)
    assert (reload_env[JOB], reload_env[CLOCK]) == ("0", "0")


def test_busy_reasons_cover_scan_marker_jobs_and_unreadable_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = create_engine(f"sqlite:///{(tmp_path / 'jobs.db').as_posix()}")
    monkeypatch.setattr("webapp.db.engine", engine)
    monkeypatch.delenv("WEB_LOCAL_USER_ID", raising=False)
    assert launcher.dashboard_busy_reasons(tmp_path) == ["job rows could not be read (OperationalError)"]

    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE backtest_runs (user_id TEXT, status TEXT)"))
        conn.execute(text("INSERT INTO backtest_runs VALUES ('local', 'success'), ('other', 'running')"))
    assert launcher.dashboard_busy_reasons(tmp_path) == []

    with engine.begin() as conn:
        conn.execute(text("INSERT INTO backtest_runs VALUES ('local', 'running')"))
    marker = tmp_path / "artifacts" / "ops_automation" / "active_scan.json"
    marker.parent.mkdir(parents=True)
    marker.write_text("{}", encoding="utf-8")
    reasons = launcher.dashboard_busy_reasons(tmp_path)
    assert len(reasons) == 2
    assert "active_scan.json" in reasons[0]
    assert reasons[1] == "1 running backtest(s)"
    engine.dispose()


class Reload:
    """A launcher with every external effect recorded instead of performed."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        self.killed: list[int] = []
        self.started: list[tuple[list[str], dict[str, str]]] = []
        self.problem: str | None = None
        self.busy: list[list[str]] = [[]]
        self.pending = False
        self.import_error: str | None = None
        self.pids = [4242]
        self.marker = tmp_path / "ops" / "dashboard_reload.txt"

        def forbidden(name: str) -> Any:
            def _fail(*_args: Any, **_kwargs: Any) -> None:
                raise AssertionError(f"--dashboard-reload must not call {name}")

            return _fail

        monkeypatch.chdir(tmp_path)
        for name in ("sync_origin_main", "free_listen_port", "_sync_callback_env", "_run_alembic_once"):
            monkeypatch.setattr(launcher, name, forbidden(name))
        monkeypatch.setattr(launcher, "RELOAD_MARKER", self.marker)
        monkeypatch.setattr(launcher, "listener_pids", lambda port: [p for p in self.pids if p not in self.killed])
        monkeypatch.setattr(launcher, "web_process_problem", lambda pid, skill_dir: self.problem)
        monkeypatch.setattr(
            launcher,
            "dashboard_busy_reasons",
            lambda skill_dir: self.busy.pop(0) if len(self.busy) > 1 else self.busy[0],
        )
        monkeypatch.setattr(launcher, "migrations_pending", lambda: self.pending)
        monkeypatch.setattr(launcher, "app_import_error", lambda: self.import_error)
        monkeypatch.setattr(launcher, "_kill_pid", self._kill)
        monkeypatch.setattr(launcher, "describe_clock_owner", lambda: "clock")
        monkeypatch.setattr(launcher.subprocess, "call", self._start)
        monkeypatch.setitem(sys.modules, "run_dual_auth_browser", _FakeCerts)

    def _kill(self, pid: int) -> None:
        assert self.marker.is_file(), "the watchdog marker is written before the old process stops"
        self.killed.append(pid)

    def _start(self, cmd: list[str], **kwargs: Any) -> int:
        self.started.append((cmd, kwargs["env"]))
        return 0


class _FakeCerts:
    @staticmethod
    def _localhost_cert_paths() -> tuple[Path, Path]:
        return Path("c.pem"), Path("k.pem")

    @staticmethod
    def _existing_localhost_cert_ok(_cert: Path, _key: Path) -> bool:
        return True

    @staticmethod
    def _make_cert() -> tuple[Path, Path]:
        return Path("c.pem"), Path("k.pem")


@pytest.fixture
def reload(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Reload:
    return Reload(monkeypatch, tmp_path)


def test_reload_stops_only_the_listener_and_starts_with_roles_off(reload: Reload) -> None:
    assert launcher.main(["--dashboard-reload", "--port", "18182"]) == 0
    assert reload.killed == [4242]
    ((cmd, env),) = reload.started
    assert cmd[1:4] == ["-m", "uvicorn", "webapp.main:app"]
    assert "main.py" not in cmd
    assert (env[JOB], env[CLOCK], env["WEBAPP_SKIP_ALEMBIC"]) == ("0", "0", "1")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"pids": []}, "nothing is listening"),
        ({"problem": "PID 4242 is not a uvicorn webapp.main:app process"}, "not a uvicorn"),
        ({"busy": [["1 running backtest(s)"]]}, "1 running backtest"),
        ({"busy": [[], ["a dashboard scan is marked active"]]}, "scan is marked active"),
        ({"pending": True}, "needs a migration"),
        ({"import_error": "SyntaxError: bad"}, "does not import"),
    ],
    ids=["no-listener", "unknown-process", "busy", "busy-after-preflight", "migration", "broken-code"],
)
def test_reload_refuses_without_stopping_anything(reload: Reload, change: dict[str, Any], message: str) -> None:
    for name, value in change.items():
        setattr(reload, name, value)
    with pytest.raises(SystemExit, match=message):
        launcher.main(["--dashboard-reload", "--port", "18182"])
    assert reload.killed == []
    assert reload.started == []


@pytest.mark.parametrize("flag", ["--reload", "--no-replace", "--signal-stack-enforced", "--entry-timing-live"])
def test_reload_rejects_flags_that_write_env_or_change_ownership(reload: Reload, flag: str) -> None:
    with pytest.raises(SystemExit) as caught:
        launcher.main(["--dashboard-reload", flag])
    assert caught.value.code == 2
    assert reload.killed == []


def test_watchdog_waits_for_a_reload_in_progress() -> None:
    text_ps1 = (launcher.SKILL_DIR / "scripts" / "run_dashboard_forever.ps1").read_text(encoding="utf-8")
    assert launcher.RELOAD_MARKER.name in text_ps1
    assert text_ps1.index("if (Test-ReloadInProgress)") < text_ps1.index("Start-Process -FilePath $Py")
