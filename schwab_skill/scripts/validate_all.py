#!/usr/bin/env python3
"""
Unified validation pipeline for local, CI, server, and container profiles.
Writes a machine-readable summary artifact.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# Steps that read/write shared on-disk state and must therefore run after every
# other step has completed. Keeping observability last guarantees its baseline
# counters reflect the full run rather than a partial one.
_SEQUENTIAL_TAIL = {"validate_observability_gates"}
# These call place_order on the shared skill directory and write
# .order_ambiguity.json. The file lock is per process, so a parallel peer can
# observe "entry_bracket sent; result not recorded yet" and fail closed.
_SEQUENTIAL_ORDER_LEDGER = {
    "validate_execution_quality",
    "validate_exit_manager",
    "validate_event_risk",
    "validate_regime_v2",
    "validate_shadow_mode",
}
# Steps that must run before parallel work because downstream scripts depend
# on artifacts they emit (e.g. healthcheck token refresh).
_SEQUENTIAL_HEAD = {"healthcheck"}
# Offline Schwab replay / live-scan evidence — requires validation_artifacts on disk
# and/or a populated dashboard DB. Run under local/server profiles, not CI checkout.
_CI_OFFLINE_EVIDENCE_STEPS = frozenset(
    {
        "validate_entry_timing_shadow_evidence",
        "compare_live_entry_shadow_to_offline",
        "entry_timing_experiment_status",
        "validate_entry_timing_stage2b_evidence",
        "validate_signal_stack_promotion",
        "validate_entry_timing_live_promotion_readiness",
        "validate_entry_timing_live_active",
        "validate_signal_gate_stack",
        "validate_signal_gate_phase2_readiness",
        "validate_hold_duration_guardrail",
        "validate_replay_exit_guardrail",
    }
)

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
ARTIFACT_DIR = SKILL_DIR / "validation_artifacts"
DATA_INTEGRITY_MANIFEST = ARTIFACT_DIR / "omega2" / "data_integrity_inputs" / "manifest.json"
EFFECTIVE_CONFIG_STEP = "inspect_effective_config"

_SKIP_LINE = re.compile(r"^(?:SKIP|SKIPPED|STALE_SCAN):\s*(.*)$")
_PASS_SKIPPED_LINE = re.compile(r"^PASS:\s*(.*?\bskipped\b.*)$")
_STEP_SKIP_LINES: dict[str, re.Pattern[str]] = {
    "validate_advisory_model": re.compile(r"^PASS:\s*(advisory model not present.*)$"),
    "entry_timing_experiment_status": re.compile(
        r"^(Last scan: unavailable.*|Compare rate: .*verdict=(?:skip|stale_scan))$"
    ),
}


def _leading_json(text: str) -> dict[str, Any] | None:
    body = text.lstrip()
    if not body.startswith("{"):
        return None
    try:
        payload, _end = json.JSONDecoder().raw_decode(body)
    except ValueError:
        return None
    return payload if isinstance(payload, dict) else None


def _skip_reason(step: dict[str, Any]) -> str | None:
    """Return why a step that exited 0 did not actually evaluate its gate."""
    stdout = str(step.get("stdout") or "")
    report = _leading_json(stdout)
    if report is not None:
        if report.get("skipped") is True or report.get("status") == "skipped":
            return str(report.get("skip_reason") or "skipped")
        if report.get("status") == "stale":
            return str(report.get("stale_reason") or "stale")
        return None
    extra = _STEP_SKIP_LINES.get(str(step.get("name") or ""))
    for raw in stdout.splitlines():
        line = raw.strip()
        for pattern in (_SKIP_LINE, _PASS_SKIPPED_LINE, extra):
            match = pattern.match(line) if pattern is not None else None
            if match:
                reason = match.group(1).strip()
                return line if not reason or reason == "see warnings above" else reason
    return None


def _summarize_effective_config(step: dict[str, Any]) -> None:
    """Keep the authority findings and fail closed on an unreadable snapshot."""
    stdout = str(step.get("stdout") or "")
    if not stdout:
        return
    snapshot = _leading_json(stdout)
    verdict = snapshot.get("verdict") if snapshot is not None else None
    if snapshot is None or not isinstance(verdict, dict) or "release_blocked" not in verdict:
        step["returncode"] = step.get("returncode") or 1
        step["stderr"] = "\n".join(filter(None, [step.get("stderr"), "Unreadable effective-config snapshot"]))
        return
    conflicts = [c for c in snapshot.get("conflicts") or [] if isinstance(c, dict)]
    blockers = [c for c in conflicts if c.get("release_blocker")]
    blocked = bool(verdict.get("release_blocked")) or bool(blockers)
    step["authority"] = {
        "primary_class": verdict.get("primary_class"),
        "release_blocked": blocked,
        "release_blockers": list(verdict.get("release_blockers") or [c.get("id") for c in blockers]),
        "discrepancies": blockers,
        "other_conflicts": [c.get("id") for c in conflicts if not c.get("release_blocker")],
    }
    lines = [f"Verdict: {verdict.get('primary_class')} release_blocked={blocked}"]
    lines += [f"BLOCKER {c.get('id')}: {c.get('detail')}" for c in blockers]
    lines += [
        f"{c.get('severity')} {c.get('id')}: {c.get('detail')}" for c in conflicts if not c.get("release_blocker")
    ]
    step["stdout"] = "\n".join(lines)
    if blocked and step.get("returncode") == 0:
        step["returncode"] = 1


def _classify_step(step: dict[str, Any]) -> dict[str, Any]:
    if step.get("name") == EFFECTIVE_CONFIG_STEP and "authority" not in step:
        _summarize_effective_config(step)
    if step.get("returncode") != 0:
        step["status"] = "fail"
        return step
    reason = _skip_reason(step)
    if reason is None:
        step["status"] = "pass"
    else:
        step["status"] = "skipped"
        step["skip_reason"] = reason
    return step


def _data_integrity_min_bars() -> int:
    if str(SKILL_DIR) not in sys.path:
        sys.path.insert(0, str(SKILL_DIR))
    from config import get_data_integrity_min_history_bars

    return int(get_data_integrity_min_history_bars(SKILL_DIR))


def _data_integrity_window_days(min_bars: int) -> int:
    """Calendar days that hold ``min_bars`` sessions, with slack for holidays and stale bars."""
    return max(420, math.ceil(min_bars * 365 / 250) + 30)


def _bundle_window() -> tuple[date, date] | None:
    manifest_path = DATA_INTEGRITY_MANIFEST
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        root = manifest_path.parent
        universe = root / str(manifest.get("universe_file") or "")
        pm_hist = root / str(manifest.get("pm_historical_file") or "")
        if not universe.is_file() or not pm_hist.is_file():
            return None
        expected = str(manifest.get("pm_sha256") or "").strip().lower()
        digest = hashlib.sha256(pm_hist.read_bytes()).hexdigest()
        if not expected or digest != expected:
            return None
        return date.fromisoformat(str(manifest["start_date"])), date.fromisoformat(str(manifest["end_date"]))
    except (OSError, ValueError, KeyError, AttributeError):
        return None


def _data_integrity_window(today: date, *, use_bundle: bool) -> tuple[str, str]:
    configured_start = os.environ.get("DATA_INTEGRITY_START_DATE")
    configured_end = os.environ.get("DATA_INTEGRITY_END_DATE")
    span = timedelta(days=_data_integrity_window_days(_data_integrity_min_bars()))
    end = today
    if configured_end:
        try:
            end = date.fromisoformat(configured_end)
        except ValueError:
            end = today
    start = end - span
    # Bundle substitution happens in validate_data_integrity only when this
    # pipeline requested the implicit window. Configured dates stay unchanged.
    del use_bundle
    return (
        str(configured_start) if configured_start is not None else start.isoformat(),
        str(configured_end) if configured_end is not None else end.isoformat(),
    )


def _run_step(name: str, cmd: list[str], env_overrides: dict[str, str] | None = None) -> dict[str, Any]:
    env = os.environ.copy()
    if env_overrides:
        env.update(env_overrides)
    started = datetime.now(timezone.utc)
    proc = subprocess.run(
        cmd,
        cwd=str(SKILL_DIR),
        capture_output=True,
        text=True,
        env=env,
    )
    ended = datetime.now(timezone.utc)
    return {
        "name": name,
        "command": " ".join(cmd),
        "returncode": proc.returncode,
        "started_at": started.isoformat(),
        "ended_at": ended.isoformat(),
        "stdout": (proc.stdout or "").strip(),
        "stderr": (proc.stderr or "").strip(),
    }


def _steps_for_profile(
    profile: str,
    web_base_url: str,
    skip_backtest: bool,
    promotion: bool,
    pf_robust: bool,
    pm_cadence: bool,
    baseline_execution_events: dict[str, int] | None = None,
) -> list[tuple[str, list[str], dict[str, str] | None]]:
    py = sys.executable
    data_integrity_universe = str(os.environ.get("DATA_INTEGRITY_UNIVERSE_FILE", "")).strip()
    data_integrity_pm = str(os.environ.get("DATA_INTEGRITY_PM_HISTORICAL_FILE", "")).strip()
    implicit_integrity_window = not (
        data_integrity_universe
        or data_integrity_pm
        or os.environ.get("DATA_INTEGRITY_START_DATE")
        or os.environ.get("DATA_INTEGRITY_END_DATE")
    )
    data_integrity_start, data_integrity_end = _data_integrity_window(
        date.today(), use_bundle=implicit_integrity_window
    )
    advisory_cmd = [py, str(SCRIPTS_DIR / "validate_advisory_model.py")]
    if promotion:
        advisory_cmd += ["--strict", "--promotion"]
    data_integrity_cmd = [
        py,
        str(SCRIPTS_DIR / "validate_data_integrity.py"),
        "--start-date",
        data_integrity_start,
        "--end-date",
        data_integrity_end,
        "--output-prefix",
        f"data_integrity_{profile}",
        "--allow-skip",
    ]
    if implicit_integrity_window:
        data_integrity_cmd.append("--implicit-window")
    if data_integrity_universe:
        data_integrity_cmd += ["--universe-file", data_integrity_universe]
    if data_integrity_pm:
        data_integrity_cmd += ["--pm-historical-file", data_integrity_pm]
    steps: list[tuple[str, list[str], dict[str, str] | None]] = [
        ("validate_docs_governance", [py, str(SCRIPTS_DIR / "validate_docs_governance.py")], None),
        ("validate_ops_excellence", [py, str(SCRIPTS_DIR / "validate_ops_excellence.py")], None),
        (
            "validate_decision_dashboard_contract",
            [py, str(SCRIPTS_DIR / "validate_decision_dashboard_contract.py")],
            None,
        ),
        ("validate_contracts", [py, str(SCRIPTS_DIR / "validate_contracts.py")], None),
        ("validate_slo_mapping", [py, str(SCRIPTS_DIR / "validate_slo_mapping.py")], None),
        ("validate_typecheck_ratchet", [py, str(SCRIPTS_DIR / "validate_typecheck_ratchet.py")], None),
        ("validate_experiment_registry", [py, str(SCRIPTS_DIR / "validate_experiment_registry.py")], None),
        ("validate_data_integrity", data_integrity_cmd, None),
        ("validate_hypothesis_chain", [py, str(SCRIPTS_DIR / "validate_hypothesis_chain.py")], None),
        ("validate_hypothesis_cards", [py, str(SCRIPTS_DIR / "validate_hypothesis_cards.py")], None),
        ("validate_plugin_modes", [py, str(SCRIPTS_DIR / "validate_plugin_modes.py")], None),
        # Authority discrepancies are release blockers, so they fail the gate like
        # any other step. --strict only controls whether the run aborts early.
        (EFFECTIVE_CONFIG_STEP, [py, str(SCRIPTS_DIR / "inspect_effective_config.py"), "--json", "--strict"], None),
        ("validate_execution_quality", [py, str(SCRIPTS_DIR / "validate_execution_quality.py")], None),
        ("validate_exit_manager", [py, str(SCRIPTS_DIR / "validate_exit_manager.py")], None),
        ("validate_event_risk", [py, str(SCRIPTS_DIR / "validate_event_risk.py")], None),
        ("validate_regime_v2", [py, str(SCRIPTS_DIR / "validate_regime_v2.py")], None),
        ("validate_signal_quality", [py, str(SCRIPTS_DIR / "validate_signal_quality.py")], None),
        (
            "validate_entry_timing_shadow_evidence",
            [py, str(SCRIPTS_DIR / "validate_entry_timing_shadow_evidence.py")],
            None,
        ),
        (
            "validate_entry_timing_experiment_env",
            [py, str(SCRIPTS_DIR / "validate_entry_timing_experiment_env.py")],
            None,
        ),
        (
            "compare_live_entry_shadow_to_offline",
            [py, str(SCRIPTS_DIR / "compare_live_entry_shadow_to_offline.py"), "--write-artifact"],
            None,
        ),
        (
            "entry_timing_experiment_status",
            [py, str(SCRIPTS_DIR / "entry_timing_experiment_status.py")],
            None,
        ),
        (
            "validate_entry_timing_stage2b_evidence",
            [py, str(SCRIPTS_DIR / "validate_entry_timing_stage2b_evidence.py")],
            None,
        ),
        (
            "validate_signal_stack_promotion",
            [py, str(SCRIPTS_DIR / "validate_signal_stack_promotion.py")],
            None,
        ),
        (
            "validate_entry_timing_live_promotion_readiness",
            [py, str(SCRIPTS_DIR / "validate_entry_timing_live_promotion_readiness.py")],
            None,
        ),
        (
            "validate_entry_timing_live_active",
            [py, str(SCRIPTS_DIR / "validate_entry_timing_live_active.py")],
            None,
        ),
        (
            "validate_signal_gate_stack",
            [py, str(SCRIPTS_DIR / "validate_signal_gate_stack.py")],
            None,
        ),
        (
            "validate_signal_gate_phase2_readiness",
            [py, str(SCRIPTS_DIR / "validate_signal_gate_phase2_readiness.py")],
            None,
        ),
        (
            "validate_hold_duration_guardrail",
            [py, str(SCRIPTS_DIR / "validate_hold_duration_guardrail.py")],
            None,
        ),
        (
            "validate_replay_exit_guardrail",
            [py, str(SCRIPTS_DIR / "validate_replay_exit_guardrail.py")],
            None,
        ),
        (
            "validate_scoring_metrics",
            [
                py,
                str(SCRIPTS_DIR / "validate_scoring_metrics.py"),
                "--skip-if-missing",
            ],
            None,
        ),
        (
            "validate_regime_counterfactual_guardrail",
            [py, str(SCRIPTS_DIR / "validate_regime_counterfactual_guardrail.py")],
            None,
        ),
        (
            "validate_hybrid_alpha_policy",
            [py, str(SCRIPTS_DIR / "validate_hybrid_alpha_policy.py")],
            None,
        ),
        ("validate_agent_intelligence", [py, str(SCRIPTS_DIR / "validate_agent_intelligence.py")], None),
        ("validate_scanner_parallelization", [py, str(SCRIPTS_DIR / "validate_scanner_parallelization.py")], None),
        ("validate_ui_payloads", [py, str(SCRIPTS_DIR / "validate_ui_payloads.py")], None),
        ("validate_shadow_mode", [py, str(SCRIPTS_DIR / "validate_shadow_mode.py")], None),
        ("validate_advisory_model", advisory_cmd, None),
        ("validate_promotion_flow", [py, str(SCRIPTS_DIR / "validate_promotion_flow.py")], None),
        ("validation_smoke", [py, str(SCRIPTS_DIR / "validation_smoke.py")], None),
    ]
    if web_base_url:
        web_load_cmd = [
            py,
            str(SCRIPTS_DIR / "web_load_smoke.py"),
            "--base-url",
            web_base_url,
            "--burst-requests-per-endpoint",
            "5",
            "--steady-requests-per-endpoint",
            "8",
            "--burst-concurrency",
            "8",
            "--steady-concurrency",
            "4",
            "--max-error-rate-pct",
            "5.0",
            "--max-p95-ms",
            "1500",
        ]
        # Hosted SaaS readiness/live endpoints are only present in SaaS mode.
        if profile in {"server", "container", "ci"}:
            web_load_cmd.append("--include-saas")
        steps.append(("web_load_smoke", web_load_cmd, None))

    if profile in {"local", "server"}:
        steps.append(("healthcheck", [py, str(SKILL_DIR / "healthcheck.py")], None))
        sec_env = {"SEC_ENRICHMENT_ENABLED": "true", "SEC_TAGGING_ENABLED": "true"}
        steps.append(("validate_sec_enrichment", [py, str(SCRIPTS_DIR / "validate_sec_enrichment.py")], sec_env))

    if profile in {"ci", "container"} and not skip_backtest:
        backtest_cmd = [py, str(SCRIPTS_DIR / "validate_backtest.py"), "--tickers", "20"]
        if promotion:
            backtest_cmd.append("--promotion")
        steps.append(("validate_backtest", backtest_cmd, None))
    if pf_robust:
        steps.append(("validate_pf_robustness", [py, str(SCRIPTS_DIR / "validate_pf_robustness.py")], None))
    if pm_cadence:
        steps.append(
            (
                "run_pm_monthly_recalibration",
                [py, str(SCRIPTS_DIR / "run_pm_monthly_recalibration.py"), "--require-weekly-pass-count", "1"],
                None,
            )
        )

    obs_cmd = [
        py,
        str(SCRIPTS_DIR / "validate_observability_gates.py"),
        "--days",
        "1",
        "--max-stop-failures",
        "3",
    ]
    if baseline_execution_events:
        obs_cmd += ["--baseline-events-json", json.dumps(baseline_execution_events, separators=(",", ":"))]
    if web_base_url:
        obs_cmd += ["--web-base-url", web_base_url]
    steps.append(("validate_observability_gates", obs_cmd, None))
    if profile == "ci":
        steps = [(name, cmd, env) for name, cmd, env in steps if name not in _CI_OFFLINE_EVIDENCE_STEPS]
    if profile in {"ci", "container"}:
        # Checkouts and images lack the operator .env that the ledgers describe.
        steps = [step for step in steps if step[0] != EFFECTIVE_CONFIG_STEP]
    return steps


def _read_baseline_execution_events() -> dict[str, int]:
    path = SKILL_DIR / "execution_safety_metrics.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        day_key = date.today().isoformat()
        day_events = (((data or {}).get("days") or {}).get(day_key) or {}).get("events") or {}
        out: dict[str, int] = {}
        if isinstance(day_events, dict):
            for k, v in day_events.items():
                out[str(k)] = int(v or 0)
        return out
    except Exception:
        return {}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run full validation pipeline and emit summary artifact")
    parser.add_argument(
        "--profile",
        choices=["local", "server", "container", "ci"],
        default="local",
        help="Validation profile with environment-appropriate gates",
    )
    parser.add_argument(
        "--web-base-url",
        default="",
        help="Optional web API base URL for observability gate checks",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail immediately on first failed step",
    )
    parser.add_argument(
        "--skip-backtest",
        action="store_true",
        help="Skip backtest step (faster smoke pass for constrained environments)",
    )
    parser.add_argument(
        "--promotion",
        action="store_true",
        help="Enable promotion-grade advisory and backtest validation gates.",
    )
    parser.add_argument(
        "--pf-robust",
        action="store_true",
        help="Run PF robustness checks across multiple windows/universe sizes.",
    )
    parser.add_argument(
        "--pm-cadence",
        action="store_true",
        help="Include PM cadence guard checks in the validation run.",
    )
    parser.add_argument(
        "--max-parallel",
        type=int,
        default=1,
        help=(
            "Run independent steps in parallel using a thread pool. Defaults to 1 (sequential). "
            "Pre-seed (healthcheck) and observability steps still run sequentially to preserve "
            "side-effect ordering."
        ),
    )
    parser.add_argument(
        "--baseline",
        default="",
        help=(
            "Optional path to a prior summary JSON. When set, the run emits a "
            "`baseline_delta` block listing steps whose status flipped vs. the baseline. "
            "Use the literal value 'latest' to compare against "
            "validation_artifacts/latest_validation_report.json from the previous run."
        ),
    )
    parser.add_argument(
        "--fail-on-regression",
        action="store_true",
        help=(
            "When --baseline is set, exit non-zero if any step that was passing "
            "in the baseline is now failing. Useful in scheduled CI to surface "
            "drift even when --strict isn't on."
        ),
    )
    args = parser.parse_args()

    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    results: list[dict[str, Any]] = []

    steps = _steps_for_profile(
        args.profile,
        args.web_base_url,
        args.skip_backtest,
        args.promotion,
        args.pf_robust,
        args.pm_cadence,
        _read_baseline_execution_events(),
    )

    reserved = _SEQUENTIAL_HEAD | _SEQUENTIAL_TAIL | _SEQUENTIAL_ORDER_LEDGER
    head_steps = [s for s in steps if s[0] in _SEQUENTIAL_HEAD]
    middle_steps = [s for s in steps if s[0] not in reserved]
    order_steps = [s for s in steps if s[0] in _SEQUENTIAL_ORDER_LEDGER]
    tail_steps = [s for s in steps if s[0] in _SEQUENTIAL_TAIL]

    aborted = False

    def _emit(step: dict[str, Any]) -> None:
        status = _classify_step(step)["status"].upper()
        suffix = f" ({step['skip_reason']})" if status == "SKIPPED" else ""
        print(f"{status}: {step['name']}{suffix}")
        if step.get("stdout"):
            print(step["stdout"])
        if step.get("stderr"):
            print(step["stderr"])

    def _run_sequential(group: list[tuple[str, list[str], dict[str, str] | None]]) -> bool:
        nonlocal aborted
        for name, cmd, env_overrides in group:
            if aborted:
                return False
            step = _run_step(name, cmd, env_overrides)
            results.append(step)
            _emit(step)
            if args.strict and step["returncode"] != 0:
                aborted = True
                return False
        return True

    _run_sequential(head_steps)

    if not aborted and middle_steps:
        max_workers = max(1, int(args.max_parallel or 1))
        if max_workers <= 1:
            _run_sequential(middle_steps)
        else:
            with ThreadPoolExecutor(max_workers=max_workers) as pool:
                futures = {
                    pool.submit(_run_step, name, cmd, env_overrides): name for name, cmd, env_overrides in middle_steps
                }
                for fut in as_completed(futures):
                    step = fut.result()
                    results.append(step)
                    _emit(step)
                    if args.strict and step["returncode"] != 0:
                        aborted = True
                        # Cancel remaining queued tasks; running tasks finish naturally.
                        for pending in futures:
                            if not pending.done():
                                pending.cancel()
                        break

    if not aborted:
        _run_sequential(order_steps)

    if not aborted:
        _run_sequential(tail_steps)

    # Sort results into the original step order so artifacts read consistently.
    order = {name: idx for idx, (name, *_rest) in enumerate(steps)}
    results.sort(key=lambda r: order.get(r.get("name", ""), 1_000_000))

    failed = [r for r in results if r["returncode"] != 0]
    skipped = [r for r in results if r.get("status") == "skipped"]
    summary: dict[str, Any] = {
        "profile": args.profile,
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "passed": len(failed) == 0,
        "failed_steps": [r["name"] for r in failed],
        "skipped_steps": [r["name"] for r in skipped],
        "max_parallel": int(args.max_parallel or 1),
        "results": results,
    }
    authority = next((r["authority"] for r in results if "authority" in r), None)
    if authority is not None:
        summary["authority"] = authority
    if skipped:
        print("Skipped steps (not passed): " + ", ".join(summary["skipped_steps"]))

    delta: dict[str, Any] = {}
    if args.baseline:
        # Resolve "latest" alias to the previous run's stable artifact path
        # so CI can simply pass --baseline latest after restoring the prior
        # `validation_artifacts/` from cache.
        baseline_arg = (
            str(ARTIFACT_DIR / "latest_validation_report.json")
            if args.baseline.strip().lower() == "latest"
            else args.baseline
        )
        delta = _baseline_delta(baseline_arg, summary)
        if delta:
            summary["baseline_delta"] = delta
            print("Baseline delta:")
            for line in _format_delta(delta):
                print(f"  {line}")
            # Stable path for downstream tooling (Slack alerts, dashboards)
            # so they don't have to re-parse the full summary JSON.
            delta_path = ARTIFACT_DIR / "latest_baseline_delta.json"
            delta_path.write_text(json.dumps(delta, indent=2), encoding="utf-8")
            print(f"Baseline delta artifact: {delta_path}")

    blob = json.dumps(summary, indent=2)
    out_path = ARTIFACT_DIR / f"validate_all_{run_id}_{args.profile}.json"
    out_path.write_text(blob, encoding="utf-8")
    print(f"Summary artifact: {out_path}")
    latest = ARTIFACT_DIR / "latest_validation_report.json"
    latest.write_text(blob, encoding="utf-8")
    print(f"Latest summary (stable path): {latest}")

    if args.fail_on_regression and delta and delta.get("regressed") and summary["passed"]:
        # Don't double-fail: when summary is already failing we let the
        # regular non-zero exit take precedence. Only override the exit
        # code when the run looked clean but a regression vs. baseline
        # snuck in.
        print("Exiting non-zero due to --fail-on-regression with regressed steps: " + ", ".join(delta["regressed"]))
        return 1

    return 0 if summary["passed"] else 1


def _baseline_delta(baseline_path: str, summary: dict[str, Any]) -> dict[str, Any]:
    """Compare the new summary against a prior one. Returns an empty dict if
    the baseline is missing or unreadable."""
    p = Path(baseline_path)
    if not p.is_absolute():
        p = SKILL_DIR / baseline_path
    try:
        prev = json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}

    def _status_map(rows: list[dict[str, Any]]) -> dict[str, str]:
        # NB: ``r.get("returncode", 1) or 1`` was the previous form here
        # and silently treated successful steps (returncode == 0) as
        # failures because ``0 or 1`` collapses to ``1``. That made
        # regressed/recovered always empty. Use a fall-back default
        # instead so genuine zeros survive.
        out: dict[str, str] = {}
        for r in rows or []:
            name = r.get("name", "")
            if not name:
                continue
            rc_raw = r.get("returncode", 1)
            try:
                rc = int(rc_raw if rc_raw is not None else 1)
            except (TypeError, ValueError):
                rc = 1
            if rc != 0:
                out[name] = "fail"
            elif r.get("status") == "skipped" or _skip_reason(r) is not None:
                out[name] = "skipped"
            else:
                out[name] = "pass"
        return out

    prev_status = _status_map(prev.get("results") or [])
    new_status = _status_map(summary.get("results") or [])
    regressed = sorted(n for n in new_status if prev_status.get(n) == "pass" and new_status[n] == "fail")
    recovered = sorted(n for n in new_status if prev_status.get(n) == "fail" and new_status[n] == "pass")
    new_steps = sorted(n for n in new_status if n not in prev_status)
    removed_steps = sorted(n for n in prev_status if n not in new_status)
    newly_skipped = sorted(n for n in new_status if prev_status.get(n) == "pass" and new_status[n] == "skipped")
    return {
        "baseline_path": str(p),
        "baseline_passed": bool(prev.get("passed")),
        "regressed": regressed,
        "recovered": recovered,
        "newly_skipped": newly_skipped,
        "new_steps": new_steps,
        "removed_steps": removed_steps,
    }


def _format_delta(delta: dict[str, Any]) -> list[str]:
    out = []
    if delta.get("regressed"):
        out.append(f"REGRESSED: {', '.join(delta['regressed'])}")
    if delta.get("recovered"):
        out.append(f"RECOVERED: {', '.join(delta['recovered'])}")
    if delta.get("newly_skipped"):
        out.append(f"NEWLY SKIPPED: {', '.join(delta['newly_skipped'])}")
    if delta.get("new_steps"):
        out.append(f"NEW: {', '.join(delta['new_steps'])}")
    if delta.get("removed_steps"):
        out.append(f"REMOVED: {', '.join(delta['removed_steps'])}")
    if not out:
        out.append("no status changes vs baseline")
    return out


if __name__ == "__main__":
    raise SystemExit(main())
