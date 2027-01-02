"""Idempotent registry append for forward shadow children. Default is dry-run."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from shadow_common import REAL_REGISTRY, lead_sha256, load_frozen_config
from shadow_holdqual import BLOCK_REASON
from shadow_holdqual_pit import CONFIG_PATH as PIT_CONFIG_PATH
from shadow_holdqual_pit import load_pit_config

CHILD_ML4T = "PROM-ML4T-06-FWD-SHADOW"
CHILD_HOLD = "PROM-HOLD-QUAL-60D-FWD-SHADOW"
CHILD_PIT = "PROM-HOLD-QUAL-60D-PIT-FWD-SHADOW"
PARENT_ML4T = "PROM-ML4T-06-HORIZON-60D-ML"
PARENT_HOLD = "PROM-EXP001-FUND-COMBINED"
PARENT_PIT = "PROM-EXP001-HOLD-QUAL-60D-PIT"


def _last_hash(path: Path) -> str:
    if not path.exists():
        return "GENESIS"
    last = ""
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                last = line
    if not last:
        return "GENESIS"
    return json.loads(last).get("row_hash", "GENESIS")


def _read_all(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def verify_registry(path: Path) -> tuple[bool, list[str]]:
    rows = _read_all(path)
    errors: list[str] = []
    expected_prev = "GENESIS"
    for i, row in enumerate(rows):
        if row.get("prev_hash") != expected_prev:
            errors.append(f"Row {i}: prev_hash mismatch")
        stored = row.get("row_hash")
        check = {k: v for k, v in row.items() if k != "row_hash"}
        recomp = hashlib.sha256(
            json.dumps(check, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
        ).hexdigest()[:24]
        if stored != recomp:
            errors.append(f"Row {i}: row_hash tampered")
        expected_prev = stored or ""
    return (len(errors) == 0, errors)


def _append(path: Path, record: dict[str, Any]) -> dict[str, Any]:
    prev_hash = _last_hash(path)
    rec = dict(record)
    rec["recorded_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    rec["prev_hash"] = prev_hash
    body = json.dumps(rec, sort_keys=True, separators=(",", ":"), default=str)
    rec["row_hash"] = hashlib.sha256(body.encode("utf-8")).hexdigest()[:24]
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
    return rec


def current_ids(path: Path) -> set[str]:
    return {str(r.get("experiment_id")) for r in _read_all(path) if r.get("experiment_id")}


def parent_states(path: Path) -> dict[str, str]:
    states: dict[str, str] = {}
    for row in _read_all(path):
        eid = row.get("experiment_id")
        if eid in {PARENT_ML4T, PARENT_HOLD, PARENT_PIT} and row.get("state"):
            states[str(eid)] = str(row["state"])
    return states


def lead_hashes(cfg: dict[str, Any], pit_cfg: dict[str, Any] | None = None) -> dict[str, str]:
    ml4t = dict(cfg["ml4t60"])
    hold = dict(cfg["holdqual60"])
    pit_cfg = pit_cfg or load_pit_config()
    return {
        CHILD_ML4T: str(ml4t.get("lead_sha256") or lead_sha256(ml4t)),
        CHILD_HOLD: str(hold.get("lead_sha256") or lead_sha256(hold)),
        CHILD_PIT: str(pit_cfg.get("lead_sha256") or lead_sha256(pit_cfg)),
    }


def _stored_lead_hash(row: dict[str, Any]) -> str | None:
    prereg = row.get("preregistration") if isinstance(row.get("preregistration"), dict) else {}
    for key in ("lead_sha256", "config_sha256"):
        if prereg.get(key):
            return str(prereg[key])
        if row.get(key):
            return str(row[key])
    return None


def existing_child_hashes(path: Path) -> dict[str, str]:
    found: dict[str, str] = {}
    for row in _read_all(path):
        eid = str(row.get("experiment_id") or "")
        if eid not in {CHILD_ML4T, CHILD_HOLD, CHILD_PIT}:
            continue
        if row.get("event_type") != "PREREGISTER":
            continue
        stored = _stored_lead_hash(row)
        if stored:
            found[eid] = stored
    return found


def planned_records(cfg: dict[str, Any], pit_cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    ml4t = cfg["ml4t60"]
    hold = cfg["holdqual60"]
    pit_cfg = pit_cfg or load_pit_config()
    hashes = lead_hashes(cfg, pit_cfg)
    return [
        {
            "event_type": "PREREGISTER",
            "experiment_id": CHILD_ML4T,
            "state": "PREREGISTERED",
            "config_hash": hashes[CHILD_ML4T][:16],
            "lead_sha256": hashes[CHILD_ML4T],
            "preregistration": {
                "experiment_id": CHILD_ML4T,
                "parent_id": PARENT_ML4T,
                "economic_hypothesis": ml4t["economic_hypothesis"],
                "proposed_mechanism": "Forward observation of frozen 60d ML rankers. No orders.",
                "candidate_features": ml4t["features"],
                "universe": ml4t["universe"],
                "data_availability": "Live PIT prices and SEC fundamentals for current signals only; training panel 2012-2019.",
                "target_variable": "60-session next-open to next-open net total return after 15 bps/side, cash dividends included",
                "train_period": "2012-2019 development panel only",
                "validation_period": "forward shadow after first actual nightly run",
                "holdout_period": "2020+ sealed; not used for training or retuning",
                "hyperparameter_space": ml4t["models"],
                "benchmark": "SPY/IWM/RSP total return",
                "cost_assumptions": {"slippage_bps_side": 15.0},
                "primary_metric": "forward_net_return_and_excess_vs_spy",
                "secondary_metrics": ["excess_vs_iwm", "excess_vs_rsp"],
                "rejection_criteria": "Observation only; original gate remains BLOCKED",
                "multiple_testing_treatment": "No new live promotion; parent remains REJECTED/BLOCKED",
                "expected_compute": "nightly_shadow",
                "code_commit": "research/forward_ledger shadow leads",
                "dataset_version": ml4t["panel_sha256"],
                "prior_trial_count": 0,
                "schedule": "Rebalance every 60 trading days from the first successful actual rebalance; blocked or missed due dates retry on later sessions without shifting the anchor",
                "status": "PROSPECTIVE_OBSERVATION",
                "places_order": False,
                "config_sha256": cfg["config_sha256"],
                "lead_sha256": hashes[CHILD_ML4T],
                "frozen_parameters": ml4t,
            },
        },
        {
            "event_type": "PREREGISTER",
            "experiment_id": CHILD_HOLD,
            "state": "PREREGISTERED",
            "config_hash": hashes[CHILD_HOLD][:16],
            "lead_sha256": hashes[CHILD_HOLD],
            "preregistration": {
                "experiment_id": CHILD_HOLD,
                "parent_id": PARENT_HOLD,
                "economic_hypothesis": hold["economic_hypothesis"],
                "proposed_mechanism": "Forward observation of HOLD_QUAL_60D. No orders.",
                "candidate_features": hold["features"],
                "universe": hold["universe"],
                "data_availability": "DATA_BLOCKED: frozen monthly quality rank uses later same-month events",
                "target_variable": "60-session hold with -12% intraday-low stop",
                "train_period": "2012-2019 development only",
                "validation_period": "forward shadow blocked until a PIT definition is preregistered",
                "holdout_period": "2020+ sealed",
                "hyperparameter_space": {"slots": 5, "stop": 0.12, "hold_sessions": 60, "rank": "rs_126d"},
                "benchmark": "SPY/IWM/RSP total return",
                "cost_assumptions": {"slippage_bps_side": 15.0},
                "primary_metric": "forward_net_return",
                "secondary_metrics": ["excess_vs_spy", "excess_vs_iwm", "excess_vs_rsp"],
                "rejection_criteria": "DATA_BLOCKED for live use",
                "multiple_testing_treatment": "Parent remains BLOCKED",
                "expected_compute": "nightly_shadow",
                "code_commit": "research/forward_ledger shadow leads",
                "dataset_version": "frozen_combined_lab_dev",
                "prior_trial_count": 0,
                "schedule": "Event-driven daily scan in the original simulation; live path DATA_BLOCKED",
                "status": "DATA_BLOCKED",
                "block_reason": BLOCK_REASON,
                "places_order": False,
                "config_sha256": cfg["config_sha256"],
                "lead_sha256": hashes[CHILD_HOLD],
                "frozen_parameters": hold,
            },
        },
        {
            "event_type": "PREREGISTER",
            "experiment_id": CHILD_PIT,
            "state": "PREREGISTERED",
            "config_hash": hashes[CHILD_PIT][:16],
            "lead_sha256": hashes[CHILD_PIT],
            "preregistration": {
                "experiment_id": CHILD_PIT,
                "parent_id": PARENT_PIT,
                "economic_hypothesis": pit_cfg["economic_hypothesis"],
                "proposed_mechanism": "Forward observation of HOLD_QUAL_60D_PIT with trailing 252-session PIT quality ranks. No orders.",
                "candidate_features": pit_cfg["features"],
                "universe": pit_cfg["universe"],
                "data_availability": "Live PIT prices and SEC facts strictly before the signal date; trailing 252-session Stage 2 reference history.",
                "target_variable": "60-session hold with -12% intraday-low stop, total return vs SPY/IWM/RSP",
                "train_period": "2012-2019 development only",
                "validation_period": "forward shadow after first actual nightly run",
                "holdout_period": "2020+ sealed; not used for training or retuning",
                "hyperparameter_space": {
                    "slots": pit_cfg["slots"],
                    "stop": pit_cfg["stop"],
                    "hold_sessions": pit_cfg["hold_sessions"],
                    "rank": pit_cfg["rank"],
                    "quality_min": pit_cfg["quality_min"],
                },
                "benchmark": "SPY/IWM/RSP total return",
                "cost_assumptions": {"slippage_bps_side": 15.0, "stress_bps_side": 30.0},
                "primary_metric": "forward_net_return",
                "secondary_metrics": ["excess_vs_spy", "excess_vs_iwm", "excess_vs_rsp"],
                "rejection_criteria": "Observation only; parent development gate remains BLOCKED",
                "multiple_testing_treatment": "No new live promotion; parent remains BLOCKED",
                "expected_compute": "nightly_shadow",
                "code_commit": "research/forward_ledger shadow leads",
                "dataset_version": pit_cfg["config_sha256"],
                "prior_trial_count": 0,
                "schedule": "Event-driven daily scan; next-open entry recorded later; outcomes appended after stop or 60-session close",
                "status": "PROSPECTIVE_OBSERVATION",
                "places_order": False,
                "config_sha256": pit_cfg["config_sha256"],
                "lead_sha256": hashes[CHILD_PIT],
                "frozen_parameters": pit_cfg,
            },
        },
    ]


def _hash_conflicts(path: Path, cfg: dict[str, Any], pit_cfg: dict[str, Any] | None = None) -> list[str]:
    expected = lead_hashes(cfg, pit_cfg)
    stored = existing_child_hashes(path)
    conflicts = []
    for eid, want in expected.items():
        have = stored.get(eid)
        if have and have not in {want, want[:16]}:
            conflicts.append(f"{eid}: stored={have} current={want}")
    return conflicts


def register(registry_path: Path, dry_run: bool = True, write_real: bool = False) -> dict[str, Any]:
    cfg = load_frozen_config()
    pit_cfg = load_pit_config(PIT_CONFIG_PATH)
    real = registry_path.resolve() == REAL_REGISTRY.resolve()
    if real and not dry_run and not write_real:
        return {
            "ok": False,
            "error": "refusing_real_registry_write",
            "hint": "Pass --registry TEMP --apply to write a copy, or coordinator --write-real later.",
            "places_order": False,
        }
    hashes = lead_hashes(cfg, pit_cfg)
    conflicts = _hash_conflicts(registry_path, cfg, pit_cfg) if registry_path.exists() else []
    if conflicts:
        return {
            "ok": False,
            "error": "existing_entry_hash_mismatch",
            "conflicts": conflicts,
            "lead_sha256": hashes,
            "dry_run": dry_run,
            "places_order": False,
        }
    target = registry_path
    if dry_run:
        existing = current_ids(registry_path)
        planned = planned_records(cfg, pit_cfg)
        would = [r["experiment_id"] for r in planned if r["experiment_id"] not in existing]
        skip = [r["experiment_id"] for r in planned if r["experiment_id"] in existing]
        ok, errors = verify_registry(registry_path) if registry_path.exists() else (True, [])
        return {
            "ok": ok,
            "dry_run": True,
            "would_append": would,
            "already_present": skip,
            "parent_states": parent_states(registry_path),
            "lead_sha256": hashes,
            "chain_ok": ok,
            "chain_errors": errors,
            "places_order": False,
        }
    existing = current_ids(target)
    appended = []
    skipped = []
    before_parents = parent_states(target)
    for rec in planned_records(cfg, pit_cfg):
        if rec["experiment_id"] in existing:
            skipped.append(rec["experiment_id"])
            continue
        appended.append(_append(target, rec)["experiment_id"])
        existing.add(rec["experiment_id"])
    for child, state, reason in (
        (CHILD_ML4T, "PROSPECTIVE_OBSERVATION", "Forward shadow observation started; parent state unchanged."),
        (CHILD_HOLD, "INSUFFICIENT_EVIDENCE", BLOCK_REASON),
        (CHILD_PIT, "PROSPECTIVE_OBSERVATION", "Forward shadow observation of HOLD_QUAL_60D_PIT; parent development gate remains BLOCKED."),
    ):
        marker = f"{child}:{state}"
        already = any(
            r.get("experiment_id") == child and r.get("event_type") == "TRANSITION" and r.get("state") == state
            for r in _read_all(target)
        )
        if already:
            skipped.append(marker)
            continue
        child_config_sha256 = pit_cfg["config_sha256"] if child == CHILD_PIT else cfg["config_sha256"]
        _append(
            target,
            {
                "event_type": "TRANSITION",
                "experiment_id": child,
                "state": state,
                "gate_decision": "BLOCKED",
                "reason": reason,
                "metrics": {
                    "places_order": False,
                    "config_sha256": child_config_sha256,
                    "lead_sha256": hashes[child],
                },
                "artifact_path": None,
            },
        )
        appended.append(marker)
    after_parents = parent_states(target)
    ok, errors = verify_registry(target)
    return {
        "ok": ok and before_parents == after_parents,
        "dry_run": False,
        "appended": appended,
        "skipped": skipped,
        "parent_states_before": before_parents,
        "parent_states_after": after_parents,
        "lead_sha256": hashes,
        "chain_ok": ok,
        "chain_errors": errors,
        "places_order": False,
        "registry": str(target),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Append forward-shadow child experiments. Default dry-run.")
    parser.add_argument("--registry", default=str(REAL_REGISTRY))
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--write-real", action="store_true")
    parser.add_argument("--copy-to", default="", help="Copy real registry here, then append on the copy.")
    args = parser.parse_args()
    path = Path(args.registry)
    if args.copy_to:
        dest = Path(args.copy_to)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REAL_REGISTRY, dest)
        path = dest
    result = register(path, dry_run=not args.apply, write_real=args.write_real)
    print(json.dumps(result, indent=2, default=str))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
