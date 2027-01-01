"""Nightly forward-ledger logger. Appends new or changed signals. Never trades."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from calendar_nyse import decision_session_for, parse_utc
from ledger import Ledger, canonical, sha256_text, utc_now_iso
from sources import (
    BENCH_DEF,
    JOURNAL_DEF,
    SCANNER_DEF,
    TE_DEF,
    definition_hash,
    read_bench,
    read_journal,
    read_scanner,
    read_truth_engine,
    state_hash,
)

DATA_DIR = Path(r"C:\TB_data\forward_ledger")
LEDGER_PATH = DATA_DIR / "ledger.jsonl"
CLOCK = "2026-12-29T19:12:00Z"
PREREG_ID = "forward_ledger_prereg_v1"
HORIZONS = [5, 20, 60]
BENCHMARKS = ["SPY", "IWM", "size_matched"]
REFERENCE_RULE = "next_session_open_recorded_after_the_fact"

DEFS = {
    "scanner": SCANNER_DEF,
    "bench_conviction": BENCH_DEF,
    "truth_engine_candidate": TE_DEF,
    "catalyst_journal": JOURNAL_DEF,
}

TEMPLATE_NULLS = {
    "security_id": None,
    "universe_version": None,
    "accepted": None,
    "rejection_reason": None,
    "planned_entry": None,
    "planned_risk_dollars": None,
    "order_assumption": "none_observation_only",
    "observed_fill_at": None,
    "observed_fill_price": None,
    "observed_exit_at": None,
    "observed_exit_price": None,
    "fees": None,
    "slippage": None,
    "net_pnl": None,
    "initial_risk_dollars": None,
    "net_r": None,
}


def latest_signals(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for row in rows:
        if row.get("record_type") == "signal" and row.get("source_key"):
            latest[str(row["source_key"])] = row
    return latest


def build_signal(cand: dict[str, Any], previous: dict[str, Any] | None) -> dict[str, Any]:
    source = cand["source"]
    defn = DEFS[source]
    generated = parse_utc(cand["generated_at"])
    decision = decision_session_for(generated)
    sh = state_hash(cand["state"])
    eligible = generated > parse_utc(CLOCK)
    ticker = cand.get("ticker") or ""
    signal_id = f"{cand['source_key']}:{sh[:12]}"
    payload = {
        "record_type": "signal",
        "signal_id": signal_id,
        "source": source,
        "source_key": cand["source_key"],
        "ticker": ticker,
        "ticker_asof": ticker or None,
        "signal_type": cand["signal_type"],
        "definition_version": defn["version"],
        "definition_hash": definition_hash(defn),
        "strategy_hash": definition_hash(defn),
        "config_hash": definition_hash({"horizons": HORIZONS, "benchmarks": BENCHMARKS, "reference": REFERENCE_RULE}),
        "feature_snapshot_hash": sh,
        "state_hash": sh,
        "generated_at": cand["generated_at"],
        "decision_at_utc": cand["generated_at"],
        "data_as_of": cand.get("data_as_of"),
        "decision_session": decision.isoformat(),
        "reference_price_rule": REFERENCE_RULE,
        "reference_price": None,
        "horizons": HORIZONS,
        "benchmarks": BENCHMARKS,
        "prereg_id": PREREG_ID,
        "evaluation_clock_start": CLOCK,
        "eligible": eligible,
        "eligible_prospective": eligible,
        "supersedes_signal_id": previous.get("signal_id") if previous else None,
        "correction_of": previous.get("signal_id") if previous else None,
        "state": cand["state"],
        "provenance": {
            "logger": "research/forward_ledger/nightly_logger.py",
            "places_order": False,
            "paper_portfolio": False,
        },
        "logged_at": utc_now_iso(),
        "places_order": False,
        "initial_stop": (cand.get("state") or {}).get("stop") if source == "bench_conviction" else None,
    }
    payload.update(TEMPLATE_NULLS)
    if source == "bench_conviction":
        payload["initial_stop"] = (cand.get("state") or {}).get("stop")
    return payload


def run_receipt(source_reports: dict[str, Any], appended: int) -> dict[str, Any]:
    body = {
        "record_type": "run",
        "run_kind": "logger",
        "logged_at": utc_now_iso(),
        "sources": source_reports,
        "signals_appended": appended,
        "places_order": False,
    }
    return body


def collect() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    reports: dict[str, Any] = {}
    cands: list[dict[str, Any]] = []
    for name, fn in (
        ("scanner", read_scanner),
        ("bench_conviction", read_bench),
        ("truth_engine_candidate", read_truth_engine),
        ("catalyst_journal", read_journal),
    ):
        try:
            result = fn()
        except Exception as exc:
            reports[name] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
            continue
        reports[name] = {"ok": result.get("ok", False), "meta": result.get("meta", {}), "error": result.get("error")}
        if result.get("ok"):
            cands.extend(result.get("candidates") or [])
    return cands, reports


def log_once(ledger_path: Path = LEDGER_PATH) -> dict[str, Any]:
    ledger = Ledger(ledger_path)
    rows = ledger.load_verified()
    latest = latest_signals(rows)
    cands, reports = collect()
    appended = []
    skipped = 0
    for cand in cands:
        prev = latest.get(cand["source_key"])
        sh = state_hash(cand["state"])
        if prev is not None and prev.get("state_hash") == sh:
            skipped += 1
            continue
        payload = build_signal(cand, prev)
        row = ledger.append(payload, rows)
        latest[cand["source_key"]] = row
        appended.append(row["signal_id"])

    # Record a run receipt only when something was appended, or when no receipt
    # exists yet for this scanner snapshot. Keeps reruns idempotent.
    receipt_key = sha256_text(canonical({k: reports.get(k) for k in sorted(reports)}))
    last_receipt = None
    for row in rows:
        if row.get("record_type") == "run" and row.get("run_kind") == "logger":
            last_receipt = row
    need_receipt = appended or last_receipt is None or last_receipt.get("receipt_key") != receipt_key
    if need_receipt:
        receipt = run_receipt(reports, len(appended))
        receipt["receipt_key"] = receipt_key
        ledger.append(receipt, rows)

    return {
        "appended_signals": appended,
        "skipped_unchanged": skipped,
        "sources": reports,
        "rows": len(rows),
        "head_hash": rows[-1]["row_hash"] if rows else "0" * 64,
        "ledger": str(ledger_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Append new or changed forward-ledger signals.")
    parser.add_argument("--ledger", default=str(LEDGER_PATH))
    args = parser.parse_args()
    result = log_once(Path(args.ledger))
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
