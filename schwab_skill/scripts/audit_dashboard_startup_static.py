#!/usr/bin/env python3
"""Static audit of local dashboard startup. Does not import the production app.

Reads source text and AST only. Refuses to open `.env` or secret files.
Does not start processes, bind ports, or call Schwab.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent

FORBIDDEN_READ_NAMES = frozenset(
    {
        ".env",
        ".env.local",
        "tokens_market.enc",
        "tokens_account.enc",
        "local_operator_key",
    }
)

JOB_RECOVERY_CALLS = frozenset(
    {
        "_run_startup_job_recovery",
        "recover_interrupted_scan",
        "_kick_next_local_backtest_locked",
        "_fail_orphaned_local_backtest_runs",
    }
)
DESK_CLOCK_CALLS = frozenset({"OperatorClock", "tick_operator_desk", "tick_tradeable_brief"})

AUDIT_FILES = (
    "scripts/start_local_dashboard.py",
    "webapp/main.py",
    "webapp/db.py",
    "webapp/local_auth.py",
    "main.py",
    "operator_desk.py",
    "core/tradeable_brief.py",
    "core/operator_clock.py",
    "core/ops_automation.py",
    "config.py",
    "webapp/routes/operator_desk.py",
)


class SecretReadBlocked(RuntimeError):
    """Raised when the auditor is asked to open a secret path."""


def _is_forbidden_path(path: Path) -> bool:
    name = path.name.lower()
    if name in FORBIDDEN_READ_NAMES or name.startswith(".env"):
        return True
    return False


def read_source(path: Path) -> str:
    resolved = path.resolve()
    if _is_forbidden_path(resolved):
        raise SecretReadBlocked(f"refusing to read secret path: {resolved.name}")
    return resolved.read_text(encoding="utf-8")


def parse_module(path: Path) -> ast.AST:
    return ast.parse(read_source(path), filename=str(path))


def _call_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _call_name(node.value)
        if parent:
            return f"{parent}.{node.attr}"
        return node.attr
    return None


def collect_calls(tree: ast.AST) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = _call_name(node.func)
            if name:
                found.append({"name": name, "lineno": getattr(node, "lineno", None)})
    return found


def module_level_calls(tree: ast.Module) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for node in tree.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            name = _call_name(node.value.func)
            if name:
                found.append({"name": name, "lineno": node.lineno})
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            name = _call_name(node.value.func)
            if name:
                found.append({"name": name, "lineno": node.lineno})
    return found


def function_def(tree: ast.AST, name: str) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node
    return None


def flag_guarded_calls(func: ast.AST | None, getter: str) -> set[str]:
    """Names called only inside an ``if getter(...):`` body in ``func``."""
    if func is None:
        return set()
    inside: set[int] = set()
    for node in ast.walk(func):
        if isinstance(node, ast.If) and isinstance(node.test, ast.Call) and _call_name(node.test.func) == getter:
            inside.update(id(child) for stmt in node.body for child in ast.walk(stmt))
    guarded: set[str] = set()
    unguarded: set[str] = set()
    for node in ast.walk(func):
        if isinstance(node, ast.Call) and (name := _call_name(node.func)):
            (guarded if id(node) in inside else unguarded).add(name)
    return guarded - unguarded


def audit_skill(skill_dir: Path | None = None) -> dict[str, Any]:
    root = Path(skill_dir or SKILL_DIR)
    files: dict[str, str] = {}
    trees: dict[str, ast.AST] = {}
    missing: list[str] = []
    for rel in AUDIT_FILES:
        path = root / rel
        if not path.is_file():
            missing.append(rel)
            continue
        files[rel] = read_source(path)
        trees[rel] = parse_module(path)

    launcher = files.get("scripts/start_local_dashboard.py", "")
    web_main = files.get("webapp/main.py", "")
    bot_main = files.get("main.py", "")
    desk = files.get("operator_desk.py", "")
    brief = files.get("core/tradeable_brief.py", "")
    ops = files.get("core/ops_automation.py", "")
    config = files.get("config.py", "")
    local_auth = files.get("webapp/local_auth.py", "")

    web_tree = trees.get("webapp/main.py")
    launcher_tree = trees.get("scripts/start_local_dashboard.py")

    web_module_calls = module_level_calls(web_tree) if isinstance(web_tree, ast.Module) else []
    lifespan = function_def(web_tree, "_lifespan") if web_tree is not None else None
    lifespan_calls = collect_calls(lifespan) if lifespan is not None else []
    launcher_main = function_def(launcher_tree, "main") if launcher_tree is not None else None
    launcher_calls = collect_calls(launcher_main) if launcher_main is not None else []

    module_names = {row["name"] for row in web_module_calls}
    lifespan_names = {row["name"] for row in lifespan_calls}
    recovery_calls = lifespan_names & JOB_RECOVERY_CALLS
    clock_calls = lifespan_names & DESK_CLOCK_CALLS
    recovery_guarded = "_run_startup_job_recovery" in recovery_calls and recovery_calls <= flag_guarded_calls(
        lifespan, "get_webapp_startup_job_recovery_enabled"
    )
    clock_guarded = "OperatorClock" in clock_calls and clock_calls <= flag_guarded_calls(
        lifespan, "get_webapp_startup_operator_clock_enabled"
    )
    shared_clock_lock = "OperatorClock(" in web_main and "OperatorClock(" in bot_main

    findings: list[dict[str, Any]] = []

    def add(code: str, severity: str, detail: str, evidence: str) -> None:
        findings.append(
            {
                "code": code,
                "severity": severity,
                "detail": detail,
                "evidence": evidence,
            }
        )

    if missing:
        add("missing_audit_files", "error", "Required source files were absent.", ",".join(missing))

    if "bootstrap_dotenv_into_environ()" in web_main:
        add(
            "import_reads_dotenv",
            "blocker",
            "Importing webapp.main promotes .env into os.environ before route modules load.",
            "webapp/main.py bootstrap_dotenv_into_environ()",
        )
    if "_fail_orphaned_local_backtest_runs" in module_names:
        add(
            "import_fails_orphaned_backtests",
            "blocker",
            "Import marks queued/running local backtests failed. An in-flight dashboard backtest cannot survive restart.",
            "webapp/main.py _fail_orphaned_local_backtest_runs()",
        )
    if recovery_guarded:
        add(
            "job_recovery_is_opt_in",
            "note",
            "Orphan-backtest fail, queue kick, and scan-marker recovery run only when WEBAPP_STARTUP_JOB_RECOVERY is on.",
            "webapp/main.py _lifespan _run_startup_job_recovery",
        )
    elif recovery_calls:
        add(
            "lifespan_runs_job_recovery",
            "blocker",
            "Lifespan changes job rows or scan markers without checking WEBAPP_STARTUP_JOB_RECOVERY.",
            "webapp/main.py _lifespan",
        )
    if clock_guarded:
        add(
            "desk_clock_is_opt_in",
            "note",
            "The dashboard competes for the operator clock only when WEBAPP_STARTUP_OPERATOR_CLOCK is on.",
            "webapp/main.py _lifespan OperatorClock",
        )
    elif clock_calls:
        add(
            "lifespan_starts_desk_clock",
            "blocker",
            "Lifespan starts the operator clock without checking WEBAPP_STARTUP_OPERATOR_CLOCK.",
            "webapp/main.py _lifespan",
        )
    if "from execution import" in web_main and "place_order" in web_main:
        add(
            "order_path_imported",
            "note",
            "webapp.main imports place_order. Startup/lifespan source does not call it; approve/onboarding routes do.",
            "webapp/main.py from execution import ... place_order",
        )
    if "WEBAPP_SKIP_ALEMBIC" in web_main and 'env["WEBAPP_SKIP_ALEMBIC"] = "1"' in launcher:
        add(
            "launcher_skips_import_alembic",
            "note",
            "Launcher sets WEBAPP_SKIP_ALEMBIC=1 for uvicorn, then runs Alembic itself before launch.",
            "scripts/start_local_dashboard.py env WEBAPP_SKIP_ALEMBIC; _run_alembic_once",
        )
    if "free_listen_port(args.port)" in launcher:
        add(
            "launcher_kills_listener_by_default",
            "blocker",
            "Default launcher stops whatever PID is listening on the dashboard port unless --no-replace is set.",
            "scripts/start_local_dashboard.py free_listen_port",
        )
    if "_sync_callback_env(args.port)" in launcher:
        add(
            "launcher_rewrites_dotenv_callbacks_by_default",
            "blocker",
            "Default launcher rewrites SCHWAB_CALLBACK_URL and SCHWAB_MARKET_CALLBACK_URL in .env unless --no-sync-env is set.",
            "scripts/start_local_dashboard.py _sync_callback_env",
        )
    if "sync_origin_main()" in launcher:
        add(
            "launcher_git_fetch_by_default",
            "blocker",
            "Default launcher fetches origin/main unless --no-pull is set. Fast-forward runs only on main/master.",
            "scripts/start_local_dashboard.py sync_origin_main",
        )
    if "--no-sync-env" in launcher and "--no-replace" in launcher and "--no-pull" in launcher:
        add(
            "launcher_has_partial_opt_out_flags",
            "note",
            "Existing flags can skip pull, port replace, and .env callback rewrite. They do not skip webapp.main import/lifespan side effects.",
            "scripts/start_local_dashboard.py argparse",
        )
    if "--dashboard-reload" in launcher and "prepare_dashboard_reload(args.port)" in launcher:
        add(
            "launcher_has_dashboard_reload",
            "note",
            "--dashboard-reload skips git, .env, and migrations, turns both startup roles off, and refuses a busy or unidentified listener.",
            "scripts/start_local_dashboard.py prepare_dashboard_reload / web_process_env",
        )
    if shared_clock_lock:
        add(
            "clock_has_single_owner_lock",
            "note",
            "The bot loop and the dashboard run the same OperatorClock. One OS file lock per skill directory decides which one ticks.",
            "core/operator_clock.py SingleOwnerLock",
        )
    elif "tick_operator_desk" in bot_main and "tick_tradeable_brief" in bot_main:
        add(
            "bot_loop_also_ticks_same_clocks",
            "blocker",
            "schwab_skill/main.py schedules the same operator-desk and tradeable-brief ticks. Dashboard restart does not stop that loop, and dashboard lifespan starts a second clock.",
            "main.py _run_operator_desk_if_scheduled / _run_tradeable_brief_if_scheduled",
        )
    if "claim_desk_slot" in desk and "path.write_text" in desk:
        add(
            "desk_slot_claim_not_exclusive_create",
            "risk",
            "claim_desk_slot reads then writes operator_desk_slot.txt. Two clocks can both observe a missing/old key.",
            "operator_desk.py claim_desk_slot",
        )
    if "claim_tradeable_slot" in brief:
        add(
            "brief_slot_claim_not_exclusive_create",
            "risk",
            "claim_tradeable_slot reads then writes tradeable_brief_slot.txt. Two clocks can both observe a missing/old key.",
            "core/tradeable_brief.py claim_tradeable_slot",
        )
    if 'return _get_mode("OPERATOR_DESK_MODE", PLUGIN_MODE_VALUES, "off", skill_dir)' in config:
        add(
            "desk_mode_code_default_off",
            "note",
            "Code default for OPERATOR_DESK_MODE is off. Live value is unknown without reading .env or process env; this audit does not read those.",
            "config.py get_operator_desk_mode default off",
        )
    if 'return _get_bool("TRADEABLE_BRIEF_ENABLED", True, skill_dir)' in config:
        add(
            "brief_code_default_on",
            "blocker",
            "Code default for TRADEABLE_BRIEF_ENABLED is True. Live override is unknown without reading .env; this audit does not read those.",
            "config.py get_tradeable_brief_enabled default True",
        )
    if "Does not start a new scan" in ops:
        add(
            "scan_recovery_does_not_restart_scan",
            "note",
            "recover_interrupted_scan documents that it does not start a new scan. It still mutates scan marker files.",
            "core/ops_automation.py recover_interrupted_scan",
        )
    if "configured_operator_secret()" in local_auth:
        add(
            "auth_middleware_may_create_local_key",
            "risk",
            "LocalOperatorAuthMiddleware calls configured_operator_secret() on private API requests. If WEB_API_KEY is unset, a local key file can be created. This is request-time, not import-time.",
            "webapp/local_auth.py LocalOperatorAuthMiddleware",
        )
    if "/api/health/deep" in web_main and "get_current_quote_with_status" in web_main:
        add(
            "health_deep_can_call_schwab_on_request",
            "risk",
            "GET /api/health/deep can construct DualSchwabAuth and request an AAPL quote. The operator UI fetches this after load. Startup itself does not call it.",
            "webapp/main.py health_deep / _store_health_deep_payload",
        )

    startup_split_present = (
        recovery_guarded
        and clock_guarded
        and shared_clock_lock
        and "_fail_orphaned_local_backtest_runs" not in module_names
    )

    blockers = [row for row in findings if row["severity"] == "blocker"]
    fully_safe_restart_demonstrable = False
    return {
        "schema": "dashboard_startup_static_audit_v1",
        "skill_dir": str(root),
        "imported_production_app": False,
        "read_dotenv": False,
        "started_process": False,
        "missing_files": missing,
        "webapp_main_module_level_calls": web_module_calls,
        "lifespan_calls": lifespan_calls,
        "launcher_main_calls": launcher_calls,
        "findings": findings,
        "blocker_count": len(blockers),
        "startup_split_present": startup_split_present,
        "fully_safe_8182_restart_demonstrable_now": fully_safe_restart_demonstrable,
        "reason_not_demonstrable": (
            "Source text cannot show live state. Whether a scan, backtest, or order request is active, "
            "and whether the running main.py already uses the clock lock, were not measured. "
            "Live .env overrides were not read."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Static dashboard startup audit. No app import.")
    parser.add_argument("--skill-dir", type=Path, default=SKILL_DIR)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)
    report = audit_skill(args.skill_dir)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.json_out is not None:
        out = args.json_out
        if _is_forbidden_path(out):
            raise SecretReadBlocked(f"refusing to write secret path: {out.name}")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return 1 if report["missing_files"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
