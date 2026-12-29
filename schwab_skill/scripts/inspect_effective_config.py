#!/usr/bin/env python3
"""Print the read-only effective plugin and execution configuration."""

from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib import error as urlerror
from urllib import request as urlrequest

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from core.effective_config import ALLOWLIST, SPEC_BY_KEY, inspect_effective_config, read_env_file  # noqa: E402

DASHBOARD_URL = "https://127.0.0.1:8182"
SCOREBOARD_PATH = "/api/cockpit/shadow-scoreboard"


def _operator_key(skill_dir: Path) -> str:
    """Resolve the local operator key without creating one."""
    from webapp.local_auth import configured_operator_secret

    file_env = read_env_file(skill_dir / ".env")
    for name in ("WEB_API_KEY", "WEB_LOCAL_OPERATOR_KEY"):
        value = (os.environ.get(name) or file_env.get(name) or "").strip()
        if value:
            return value
    return configured_operator_secret(create_local_file=False)


def fetch_dashboard_modes(skill_dir: Path, timeout: float = 30.0) -> dict[str, Any]:
    """GET the dashboard plugin scoreboard and keep only mode fields."""
    key = _operator_key(skill_dir)
    if not key:
        return {"status": "no_operator_key", "modes": {}}
    cert = skill_dir / "localhost.pem"
    ctx = ssl.create_default_context(cafile=str(cert)) if cert.is_file() else ssl.create_default_context()
    req = urlrequest.Request(DASHBOARD_URL + SCOREBOARD_PATH, headers={"X-API-Key": key}, method="GET")
    try:
        with urlrequest.urlopen(req, timeout=timeout, context=ctx) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urlerror.HTTPError as exc:
        return {"status": f"http_{int(exc.code)}", "modes": {}}
    except (OSError, ValueError):
        return {"status": "unreachable", "modes": {}}
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        return {"status": "bad_payload", "modes": {}}
    modes = {}
    for row in data.get("plugins") or []:
        if isinstance(row, dict) and row.get("env_key") in SPEC_BY_KEY:
            modes[str(row["env_key"])] = str(row.get("mode") or "")
    return {
        "status": "ok",
        "modes": modes,
        "scan_at": data.get("scan_at"),
        "restart_required": bool(data.get("restart_required")),
    }


def observe_runtime_processes(skill_dir: Path) -> list[dict[str, Any]]:
    """Collect allowlisted env keys from the running dashboard and bot loop."""
    try:
        import psutil
    except ImportError:
        return []
    found: list[dict[str, Any]] = []
    target = skill_dir.resolve()
    for proc in psutil.process_iter(["pid", "name", "cmdline", "create_time"]):
        try:
            cmd = [str(c) for c in (proc.info.get("cmdline") or [])]
            if "python" not in str(proc.info.get("name") or "").lower() or not cmd:
                continue
            if "webapp.main:app" in cmd:
                role = "dashboard"
            elif len(cmd) >= 2 and Path(cmd[-1]).name == "main.py":
                role = "bot_loop"
            else:
                continue
            if Path(proc.cwd()).resolve() != target:
                continue
            env = proc.environ()
            kept = {k: env[k] for k in ALLOWLIST if k in env}
            del env
            started = datetime.fromtimestamp(float(proc.info["create_time"]), timezone.utc).isoformat()
            found.append({"role": role, "pid": int(proc.info["pid"]), "started_at": started, "env": kept})
        except (psutil.Error, OSError, ValueError, TypeError):
            continue
    return found


def _render(snapshot: dict[str, Any], show_all: bool) -> str:
    verdict = snapshot["verdict"]
    ledger = snapshot["ledger"]
    lines = [
        f"Ledger plugin_live={ledger['plugin_live']} (updated {ledger['updated']}; not enforced at runtime)",
        f"Verdict: {verdict['primary_class']}  release_blocked={verdict['release_blocked']}",
        f"Live orders possible: {snapshot['capital_authority']['live_orders_possible']}",
        f"Entry-timing profile: {snapshot['entry_timing_profile']}",
        "",
        f"{'MODE KEY':34} {'LEDGER':18} {'RUNTIME':8} {'REGISTERED':11} {'RESEARCH':9} {'AUTHORITY':16} SOURCE",
    ]
    for p in snapshot["plugins"]:
        mode = p["runtime_effective_mode"]
        if not show_all and mode == "off" and p["ledger_declared_mode"] == "not_declared_live":
            continue
        reg = p["registered_plugin_mode"]["mode"] or "-"
        research = "only" if p["research_only_eligibility"]["research_only"] else "no"
        lines.append(
            f"{p['env_key']:34} {p['ledger_declared_mode']:18} {mode:8} {reg:11} {research:9} "
            f"{p['execution_authority']['level']:16} {p['source']}"
        )
    lines += ["", "Conflicts:"]
    for c in snapshot["conflicts"]:
        flag = "BLOCKER" if c["release_blocker"] else c["severity"]
        lines.append(f"  [{flag}] {c['id']}: {c['detail']}")
    if snapshot.get("dashboard"):
        lines.append(f"Dashboard probe: {snapshot['dashboard']['status']}")
    for proc in snapshot.get("runtime_processes") or []:
        lines.append(f"Observed {proc['role']} pid={proc['pid']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-dir", type=Path, default=SKILL_DIR)
    parser.add_argument("--json", action="store_true", help="Print the full snapshot as JSON.")
    parser.add_argument("--out", type=Path, help="Write the JSON snapshot to this path.")
    parser.add_argument("--all", action="store_true", help="Include modes that are off.")
    parser.add_argument("--dashboard", action="store_true", help="Read the running dashboard scoreboard.")
    parser.add_argument("--processes", action="store_true", help="Compare running dashboard and bot-loop env.")
    parser.add_argument("--overlay", type=Path, help="Preview a JSON env-override profile without applying it.")
    parser.add_argument("--no-db", action="store_true", help="Skip the read-only SQLite inspection.")
    parser.add_argument("--strict", action="store_true", help="Exit 1 when a release blocker exists.")
    args = parser.parse_args(argv)

    overlay = None
    if args.overlay:
        try:
            overlay = json.loads(args.overlay.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print("Could not read overlay JSON.", file=sys.stderr)
            return 2
        if not isinstance(overlay, dict):
            print("Overlay JSON must be an object.", file=sys.stderr)
            return 2

    skill_dir = args.skill_dir.resolve()
    dashboard = fetch_dashboard_modes(skill_dir) if args.dashboard else None
    processes = observe_runtime_processes(skill_dir) if args.processes else None
    snapshot = inspect_effective_config(
        skill_dir,
        overlay=overlay,
        dashboard=dashboard,
        runtime_processes=processes,
        include_database=not args.no_db,
    )
    blob = json.dumps(snapshot, indent=2)
    if args.out:
        out = args.out.resolve()
        protected = {skill_dir / n for n in (".env", "signal_edge_ledger.json", "phase1_progress_signal_gate.json")}
        if out in protected or out.name.startswith(".env") or out.suffix != ".json":
            print("Refusing to write the snapshot to that path.", file=sys.stderr)
            return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(blob + "\n", encoding="utf-8")
    print(blob if args.json else _render(snapshot, args.all))
    return 1 if args.strict and snapshot["verdict"]["release_blocked"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
