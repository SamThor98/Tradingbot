"""Static dashboard-startup audit tests. Does not import webapp.main."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from scripts.audit_dashboard_startup_static import (
    AUDIT_FILES,
    SecretReadBlocked,
    audit_skill,
    flag_guarded_calls,
    read_source,
)

SKILL = Path(__file__).resolve().parent.parent


def test_auditor_refuses_dotenv_and_token_paths(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text("SHOULD_NOT_BE_READ=1\n", encoding="utf-8")
    with pytest.raises(SecretReadBlocked):
        read_source(env_path)
    token_path = tmp_path / "tokens_account.enc"
    token_path.write_text("nope", encoding="utf-8")
    with pytest.raises(SecretReadBlocked):
        read_source(token_path)


def test_flag_guarded_calls_ignores_unguarded_and_other_flags() -> None:
    func = ast.parse("def f():\n    if flag_a(x):\n        one()\n    if flag_b():\n        two()\n    three()\n").body[
        0
    ]
    assert flag_guarded_calls(func, "flag_a") == {"one"}
    assert flag_guarded_calls(None, "flag_a") == set()


def test_a_call_that_also_runs_outside_the_flag_is_not_guarded() -> None:
    before = "def f():\n    one()\n    if flag_a(x):\n        one()\n        two()\n"
    in_else = "def f():\n    if flag_a(x):\n        one()\n        two()\n    else:\n        one()\n"
    for source in (before, in_else):
        assert flag_guarded_calls(ast.parse(source).body[0], "flag_a") == {"two"}


@pytest.mark.parametrize(
    ("call", "finding"),
    [
        ("recover_interrupted_scan()", "lifespan_runs_job_recovery"),
        ("tick_operator_desk()", "lifespan_starts_desk_clock"),
    ],
)
def test_audit_reports_an_unguarded_call_beside_the_guarded_one(tmp_path: Path, call: str, finding: str) -> None:
    for rel in AUDIT_FILES:
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((SKILL / rel).read_text(encoding="utf-8"), encoding="utf-8")
    web_main = tmp_path / "webapp" / "main.py"
    text = web_main.read_text(encoding="utf-8")
    lifespan = next(
        node
        for node in ast.walk(ast.parse(text))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "_lifespan"
    )
    lines = text.splitlines()
    lines.insert(lifespan.body[-1].lineno - 1, f"    {call}")
    web_main.write_text("\n".join(lines), encoding="utf-8")
    report = audit_skill(tmp_path)
    assert finding in {row["code"] for row in report["findings"]}
    assert report["startup_split_present"] is False


def test_static_audit_reports_startup_split_without_importing_app() -> None:
    report = audit_skill(SKILL)
    assert report["imported_production_app"] is False
    assert report["read_dotenv"] is False
    assert report["started_process"] is False
    assert report["missing_files"] == []
    codes = {row["code"] for row in report["findings"]}
    required = {
        "import_reads_dotenv",
        "job_recovery_is_opt_in",
        "desk_clock_is_opt_in",
        "clock_has_single_owner_lock",
        "launcher_has_dashboard_reload",
        "launcher_kills_listener_by_default",
        "launcher_rewrites_dotenv_callbacks_by_default",
        "launcher_git_fetch_by_default",
        "brief_code_default_on",
    }
    assert sorted(required - codes) == []
    regressions = {
        "import_fails_orphaned_backtests",
        "lifespan_runs_job_recovery",
        "lifespan_starts_desk_clock",
        "bot_loop_also_ticks_same_clocks",
    }
    assert sorted(regressions & codes) == []
    assert report["startup_split_present"] is True
    # Source text cannot prove live job state, so the audit never certifies a restart.
    assert report["fully_safe_8182_restart_demonstrable_now"] is False
    module_names = {row["name"] for row in report["webapp_main_module_level_calls"]}
    assert "bootstrap_dotenv_into_environ" in module_names
    assert "_fail_orphaned_local_backtest_runs" not in module_names


def test_audit_source_files_do_not_include_dotenv() -> None:
    text = (SKILL / "scripts" / "audit_dashboard_startup_static.py").read_text(encoding="utf-8")
    assert "webapp.main" not in text or "Does not import the production app" in text
    assert "load_dotenv" not in text
