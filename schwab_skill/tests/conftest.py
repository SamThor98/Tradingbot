"""Shared pytest fixtures for the TradingBot suite."""

from __future__ import annotations

import functools
import os
import shutil
import socket
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

# A key exported in the developer's shell turns its provider on: with
# FINNHUB_API_KEY set, replay tests call the live API and sleep through its
# retries. Tests that need a key set a fake one themselves.
_OUTBOUND_CREDENTIALS = (
    "ALPHA_VANTAGE_API_KEY",
    "DISCORD_BOT_TOKEN",
    "DISCORD_WEBHOOK_URL",
    "EODHD_API_KEY",
    "FINNHUB_API_KEY",
    "FRED_API_KEY",
    "MIROFISH_API_KEY",
    "OPENAI_API_KEY",
    "POLYGON_API_KEY",
    "SCHWAB_ACCOUNT_APP_KEY",
    "SCHWAB_ACCOUNT_APP_SECRET",
    "SCHWAB_APP_KEY",
    "SCHWAB_APP_SECRET",
    "SCHWAB_CLIENT_ID",
    "SCHWAB_CLIENT_SECRET",
    "SCHWAB_MARKET_APP_KEY",
    "SCHWAB_MARKET_APP_SECRET",
    "SHARADAR_API_KEY",
    "STRIPE_SECRET_KEY",
    "XAI_API_KEY",
)
for _credential in _OUTBOUND_CREDENTIALS:
    os.environ.pop(_credential, None)

# Captured while this conftest is imported, which happens before pytest imports
# any test module. `webapp.main` and `webapp.main_saas` call
# `bootstrap_dotenv_into_environ()` at import time, so collecting the SaaS or
# dashboard tests copies the developer's local `.env` into `os.environ`. Process
# env wins over the `.env` file in `_env_value`, so tests that write a throwaway
# `.env` and pass `skill_dir=tmp_path` would silently read the promoted values
# instead — making them pass or fail based on collection order and on whichever
# `.env` happens to sit in the repo.
_PRISTINE_ENVIRON = dict(os.environ)

# Captured while this conftest is imported, before any test module runs. A few
# research route tests replace socket functions directly (not through
# monkeypatch) after calling monkeypatch.undo(), which drops their autouse
# network guard. Without this restore the replacement leaked into every later
# test in the same process.
_REAL_SOCKET_CREATE_CONNECTION = socket.create_connection
_REAL_SOCKET_CONNECT = socket.socket.connect
_REAL_SOCKET_CONNECT_EX = socket.socket.connect_ex


def isolate_repo_dotenv(monkeypatch: pytest.MonkeyPatch, *keys: str) -> None:
    """Drop process overrides and ignore the repo ``.env`` for these keys.

    ``_env_value`` reads ``os.environ`` first and then the skill ``.env``.
    A default-off assertion has to clear both, or a local flag leaks in.
    """
    for key in keys:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr("config._load_env", lambda skill_dir=None: {})
    from config import clear_env_cache

    clear_env_cache()


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "raw_auth: do not inject the pytest operator API key")
    _block_repo_dotenv_promotion()
    _install_operator_artifact_isolation()


@pytest.fixture(autouse=True)
def _pytest_operator_auth(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> Iterator[None]:
    """Keep existing dashboard tests authenticated after fail-closed local auth."""
    if request.node.get_closest_marker("raw_auth"):
        yield
        return
    if not (os.environ.get("WEB_API_KEY") or "").strip():
        monkeypatch.setenv("WEB_API_KEY", "pytest-operator-key")

    from fastapi.testclient import TestClient

    original_init = TestClient.__init__

    def _init_with_key(self: Any, *args: Any, **kwargs: Any) -> None:
        original_init(self, *args, **kwargs)
        key = (os.environ.get("WEB_API_KEY") or "").strip()
        if key and "X-API-Key" not in self.headers:
            self.headers["X-API-Key"] = key

    monkeypatch.setattr(TestClient, "__init__", _init_with_key)
    yield


@pytest.fixture(scope="session", autouse=True)
def _pristine_process_env() -> Iterator[None]:
    """Undo import-time `.env` promotion so config getters are deterministic."""
    for key in set(os.environ) - set(_PRISTINE_ENVIRON):
        del os.environ[key]
    os.environ.update(_PRISTINE_ENVIRON)
    yield


@pytest.fixture(scope="session", autouse=True)
def real_decision_packet_store_is_untouched() -> Iterator[None]:
    """A pytest run must leave the operator decision-packet store byte-for-byte."""
    from core.decision_packet import _STORE_FILE, SKILL_DIR

    path = SKILL_DIR / _STORE_FILE
    before = path.read_bytes() if path.exists() else None
    yield
    after = path.read_bytes() if path.exists() else None
    assert after == before, "pytest wrote schwab_skill/decision_packets.json"


_REPO_SKILL_DIR = Path(__file__).resolve().parent.parent


def _is_repo_skill_dir(skill_dir: Any) -> bool:
    try:
        return Path(skill_dir).resolve() == _REPO_SKILL_DIR
    except (OSError, TypeError):
        return False


def _redirect_repo_skill_dir(func: Callable[..., Any], sandbox: Path) -> Callable[..., Any]:
    @functools.wraps(func)
    def _wrapper(skill_dir: Path, *args: Any, **kwargs: Any) -> Any:
        target = sandbox if _is_repo_skill_dir(skill_dir) else skill_dir
        return func(target, *args, **kwargs)

    return _wrapper


def _skip_repo_skill_dir(func: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(func)
    def _wrapper(skill_dir: Path, *args: Any, **kwargs: Any) -> Any:
        if _is_repo_skill_dir(skill_dir):
            return False
        return func(skill_dir, *args, **kwargs)

    return _wrapper


def _block_repo_dotenv_promotion() -> None:
    """Stop a lazily imported dashboard from copying the repo ``.env`` into ``os.environ``.

    ``_pristine_process_env`` only cleans up imports made during collection.
    """
    import config

    original = config.bootstrap_dotenv_into_environ

    @functools.wraps(original)
    def _bootstrap(skill_dir: Path | None = None) -> list[str]:
        if skill_dir is None or _is_repo_skill_dir(skill_dir):
            return []
        return original(skill_dir)

    config.bootstrap_dotenv_into_environ = _bootstrap


_ARTIFACT_SANDBOX: Path | None = None


def _install_operator_artifact_isolation() -> None:
    """Keep dashboard and bot scan side effects out of the operator's artifacts.

    Installed before collection so modules that bind these hooks at import time
    also get the guarded versions. Calls that pass a throwaway ``skill_dir`` run
    unchanged. The patches stay installed for the life of the process because a
    scan thread can finish after its test.
    """
    global _ARTIFACT_SANDBOX
    if _ARTIFACT_SANDBOX is not None:
        return
    import operator_desk
    from core import entry_timing_live_compare, experiment_collector, ops_automation, tradeable_brief

    sandbox = Path(tempfile.mkdtemp(prefix="tradingbot-pytest-artifacts-"))
    _ARTIFACT_SANDBOX = sandbox

    original_write = entry_timing_live_compare.write_live_entry_shadow_compare_report

    @functools.wraps(original_write)
    def _write_compare(diagnostics: dict[str, Any], *, skill_dir: Path, **kwargs: Any) -> Any:
        target = sandbox if _is_repo_skill_dir(skill_dir) else skill_dir
        return original_write(diagnostics, skill_dir=target, **kwargs)

    entry_timing_live_compare.write_live_entry_shadow_compare_report = _write_compare
    experiment_collector.harvest_scan = _redirect_repo_skill_dir(experiment_collector.harvest_scan, sandbox)
    for name in ("write_active_scan", "clear_active_scan", "recover_interrupted_scan", "clear_interrupted_scan"):
        setattr(ops_automation, name, _redirect_repo_skill_dir(getattr(ops_automation, name), sandbox))
    operator_desk.tick_operator_desk = _skip_repo_skill_dir(operator_desk.tick_operator_desk)
    tradeable_brief.tick_tradeable_brief = _skip_repo_skill_dir(tradeable_brief.tick_tradeable_brief)

    from core import outcome_backfill

    original_backfill = outcome_backfill.run_local_backfill

    @functools.wraps(original_backfill)
    def _backfill(skill_dir: Path | None = None, *args: Any, **kwargs: Any) -> Any:
        # The real store cannot be written under pytest, so its daily stamp never
        # advances and every scan would refetch history for the operator's packets.
        target = sandbox if skill_dir is None or _is_repo_skill_dir(skill_dir) else skill_dir
        return original_backfill(target, *args, **kwargs)

    outcome_backfill.run_local_backfill = _backfill

    import execution_persistence
    from core import observability

    observability._metrics_path = _redirect_repo_skill_dir(observability._metrics_path, sandbox)
    execution_persistence._metrics_path = _redirect_repo_skill_dir(execution_persistence._metrics_path, sandbox)
    execution_persistence._exit_manager_state_path = _redirect_repo_skill_dir(
        execution_persistence._exit_manager_state_path, sandbox
    )
    sys.meta_path.insert(
        0,
        _ModulePathRedirector(
            {
                "webapp.main": ("AUDIT_LOG_PATH", sandbox / "audit.log"),
                "webapp.routes.retest_status": ("_SNAPSHOT_DIR", sandbox / "retest_snapshots"),
                "webapp.routes.government_news": ("_SNAPSHOT_PATH", sandbox / "government_news_snapshot.json"),
            }
        ),
    )


class _ModulePathRedirector:
    """Point module-level output paths at the sandbox as soon as each module is imported."""

    def __init__(self, targets: dict[str, tuple[str, Path]]) -> None:
        self._targets = targets

    def find_spec(self, fullname: str, path: Any, target: Any = None) -> Any:
        entry = self._targets.get(fullname)
        if entry is None:
            return None
        from importlib.machinery import PathFinder

        spec = PathFinder.find_spec(fullname, path)
        if spec is None or spec.loader is None:
            return spec
        loader = spec.loader
        original_exec = loader.exec_module
        attr, redirected = entry

        def _exec_module(module: Any) -> None:
            original_exec(module)
            setattr(module, attr, redirected)

        loader.exec_module = _exec_module  # type: ignore[method-assign]
        return spec


def pytest_unconfigure(config: pytest.Config) -> None:
    if _ARTIFACT_SANDBOX is not None:
        from core import observability

        observability._metrics_dirty.clear()
        shutil.rmtree(_ARTIFACT_SANDBOX, ignore_errors=True)


@pytest.fixture(autouse=True)
def _restore_socket_functions() -> Iterator[None]:
    """Undo any socket replacement a test leaves behind, even outside monkeypatch."""
    try:
        yield
    finally:
        socket.create_connection = _REAL_SOCKET_CREATE_CONNECTION
        setattr(socket.socket, "connect", _REAL_SOCKET_CONNECT)
        setattr(socket.socket, "connect_ex", _REAL_SOCKET_CONNECT_EX)


@pytest.fixture(autouse=True)
def _filing_intel_default_test_time(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Make filing tests independent of the wall-clock blackout.

    Jobs given an explicit clock still use the real blackout check.
    Tests can override these defaults to verify blocked-window behavior.
    """
    import inspect

    from core.filing_intel import jobs
    from webapp.routes import filing_intel as routes

    original_job = jobs.run_job
    original_blackout = jobs.in_blackout
    signature = inspect.signature(original_job)

    def outside_blackout(now_ct: Any = None) -> bool:
        return False

    @functools.wraps(original_job)
    def run_job(*args: Any, **kwargs: Any) -> dict[str, Any]:
        if signature.bind_partial(*args, **kwargs).arguments.get("clock") is not None:
            return original_job(*args, **kwargs)
        if jobs.in_blackout is not original_blackout:
            return original_job(*args, **kwargs)
        jobs.in_blackout = outside_blackout
        try:
            return original_job(*args, **kwargs)
        finally:
            jobs.in_blackout = original_blackout

    patched: list[tuple[Any, str]] = []
    try:
        for module in list(sys.modules.values()):
            if module is None:
                continue
            name = getattr(module, "__name__", "")
            if not (name.startswith(("core.filing_intel", "webapp.routes.filing_intel", "test_", "tests.")) or module is sys.modules.get("conftest")):
                continue
            values = getattr(module, "__dict__", {})
            for key in ("run_job",):
                if values.get(key) is original_job:
                    setattr(module, key, run_job)
                    patched.append((module, key))
        monkeypatch.setattr(routes, "in_blackout", outside_blackout)
        yield
    finally:
        for module, key in patched:
            setattr(module, key, original_job)
