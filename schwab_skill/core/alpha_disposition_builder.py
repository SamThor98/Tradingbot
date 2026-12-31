"""Build a research-only alpha-disposition envelope from repo-owned study files.

Quotes stored results. Does not score, rank, promote, fetch, or recompute a
study. Missing or malformed sources fail closed. Paths come from
``core.cio_evidence_paths`` or caller overrides; sibling checkout folders are
never consulted.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.alpha_disposition_evidence import (
    DISPOSITIONS,
    ENVELOPE_FILENAME,
    ENVELOPE_SCHEMA_ID,
    PIN_FILENAME,
    PIN_SCHEMA_ID,
    _contract_ok,
)
from core.cio_evidence_paths import SKILL_DIR, evidence_dir, validation_artifacts_dir

ENGINE_ID = "alpha_disposition_v1"
PLUGIN_LIVE = "regime_v2_only"
GATE_PF_MEAN = 1.20
GATE_WORST_ERA_PF = 1.00

DISPOSITION_REJECTED = "rejected"
DISPOSITION_DATA_BLOCKED = "data_blocked"
DISPOSITION_FUTURE_UNMEASURED = "future_unmeasured"
DISPOSITION_UNKNOWN = "unknown"
DISPOSITION_DIAGNOSTIC = "diagnostic_not_actionable"

MAX_SOURCE_BYTES = 5_000_000

# root + disk path. Envelope relpath is what the loader rechecks.
SOURCE_SPECS: dict[str, dict[str, str]] = {
    "analysis_2x2": {
        "root": "validation",
        "disk_relpath": "omega2/experiments_v2/analysis.json",
        "relpath": "validation_artifacts/omega2/experiments_v2/analysis.json",
        "kind": "json",
    },
    "edge_preregistration": {
        "root": "skill",
        "disk_relpath": "research/edge_preregistration.json",
        "relpath": "research/edge_preregistration.json",
        "kind": "json",
    },
    "cycle2_ledger": {
        "root": "skill",
        "disk_relpath": "research/out/edge_discovery_experiment_ledger.json",
        "relpath": "research/out/edge_discovery_experiment_ledger.json",
        "kind": "json",
    },
    "cycle2_cio_verdict": {
        "root": "skill",
        "disk_relpath": "research/out/edge_discovery_cio_verdict.md",
        "relpath": "research/out/edge_discovery_cio_verdict.md",
        "kind": "text",
    },
    "cycle4_preregistration": {
        "root": "skill",
        "disk_relpath": "research/edge_preregistration_cycle4.json",
        "relpath": "research/edge_preregistration_cycle4.json",
        "kind": "json",
    },
    "cycle4_ledger": {
        "root": "skill",
        "disk_relpath": "research/out/cycle4/cycle4_experiment_ledger.json",
        "relpath": "research/out/cycle4/cycle4_experiment_ledger.json",
        "kind": "json",
    },
    "cycle4_cio_verdict": {
        "root": "skill",
        "disk_relpath": "research/out/cycle4/cycle4_cio_verdict.md",
        "relpath": "research/out/cycle4/cycle4_cio_verdict.md",
        "kind": "text",
    },
    "e1_m1_amendment": {
        "root": "skill",
        "disk_relpath": "research/edge_amendment_e1_m1_prospective.json",
        "relpath": "research/edge_amendment_e1_m1_prospective.json",
        "kind": "json",
    },
    "evidence_ledger": {
        "root": "skill",
        "disk_relpath": "research/out/prospective/evidence_ledger.json",
        "relpath": "research/out/prospective/evidence_ledger.json",
        "kind": "json",
    },
    "signal_edge_ledger": {
        "root": "skill",
        "disk_relpath": "signal_edge_ledger.json",
        "relpath": "signal_edge_ledger.json",
        "kind": "json",
    },
    "phase1_gate": {
        "root": "skill",
        "disk_relpath": "phase1_progress_signal_gate.json",
        "relpath": "phase1_progress_signal_gate.json",
        "kind": "json",
    },
    "fip20_prereg": {
        "root": "alpha",
        "disk_relpath": "price_momentum_continuity/preregister.json",
        "relpath": "price_momentum_continuity/preregister.json",
        "kind": "json",
    },
    "fip20_results": {
        "root": "alpha",
        "disk_relpath": "price_momentum_continuity/results.json",
        "relpath": "price_momentum_continuity/results.json",
        "kind": "json",
    },
    "fip20_report": {
        "root": "alpha",
        "disk_relpath": "price_momentum_continuity/REPORT.md",
        "relpath": "price_momentum_continuity/REPORT.md",
        "kind": "text",
    },
    "fip20_review": {
        "root": "alpha",
        "disk_relpath": "price_momentum_continuity/REVIEW.md",
        "relpath": "price_momentum_continuity/REVIEW.md",
        "kind": "text",
    },
    "accrual_prereg": {
        "root": "alpha",
        "disk_relpath": "sec_cash_accrual_quality/prereg.json",
        "relpath": "sec_cash_accrual_quality/prereg.json",
        "kind": "json",
    },
    "accrual_result": {
        "root": "alpha",
        "disk_relpath": "sec_cash_accrual_quality/result.json",
        "relpath": "sec_cash_accrual_quality/result.json",
        "kind": "json",
    },
    "accrual_report": {
        "root": "alpha",
        "disk_relpath": "sec_cash_accrual_quality/REPORT.md",
        "relpath": "sec_cash_accrual_quality/REPORT.md",
        "kind": "text",
    },
    "accrual_audit": {
        "root": "alpha",
        "disk_relpath": "sec_cash_accrual_quality/audit_diagnostics.json",
        "relpath": "sec_cash_accrual_quality/audit_diagnostics.json",
        "kind": "json",
    },
    "lazy_prices_feasibility": {
        "root": "alpha",
        "disk_relpath": "filing_language_feasibility/filing_language_feasibility.md",
        "relpath": "filing_language_feasibility/filing_language_feasibility.md",
        "kind": "text",
    },
}

CYCLE2_LEDGER_IDS = (
    "A1_rs_market",
    "A2_rs_industry",
    "A3_rs_accel",
    "A4_mom_medium",
    "A5_near_high",
    "B1_eps_accel",
    "B2_rev_accel",
    "B3_margin",
    "C_base",
    "C_dur_8_12",
    "C_dur_13p",
    "C_breakout",
    "C_pullback",
    "D1_B_and_A",
    "D2_plus_C",
    "B1_ttm_proxy",
    "B1_q_growth",
    "B1_q_accel",
)

LEAK_PATTERNS = (
    re.compile(r"api[_-]?key", re.IGNORECASE),
    re.compile(r"secret", re.IGNORECASE),
    re.compile(r"password", re.IGNORECASE),
    re.compile(r"Bearer\s+[A-Za-z0-9\-_\.]+"),
    re.compile(r"SCHWAB_", re.IGNORECASE),
    re.compile(r"BEGIN (RSA |OPENSSH )?PRIVATE KEY"),
    re.compile(r"\.env\b"),
    re.compile(r"consensus_snapshots"),
)

CREDENTIAL_ENV_NAMES = (
    "SCHWAB_APP_KEY",
    "SCHWAB_APP_SECRET",
    "SCHWAB_REFRESH_TOKEN",
    "API_KEY",
    "FINNHUB_API_KEY",
)


class FailClosed(Exception):
    """Source integrity or parse failure. Envelope must not be served."""


def default_skill_dir() -> Path:
    return SKILL_DIR


def default_alpha_dir() -> Path:
    return evidence_dir("alpha_evidence")


def default_validation_dir() -> Path:
    return validation_artifacts_dir()


def default_output_dir() -> Path:
    return evidence_dir("alpha_disposition")


def serialize_json(payload: Mapping[str, Any]) -> bytes:
    """Deterministic UTF-8 JSON with sorted keys and a trailing newline."""
    return (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _utc_mtime(path: Path) -> str:
    stamp = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).replace(microsecond=0)
    return stamp.strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _finite_or_none(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        if math.isfinite(number):
            return number
    return None


def _root_for(spec: Mapping[str, str], skill_dir: Path, alpha_dir: Path, validation_dir: Path) -> Path:
    root = spec.get("root")
    if root == "skill":
        return skill_dir
    if root == "alpha":
        return alpha_dir
    if root == "validation":
        return validation_dir
    raise FailClosed(f"unknown source root for {spec.get('relpath')}")


def load_sources(
    *,
    skill_dir: Path | None = None,
    alpha_dir: Path | None = None,
    validation_dir: Path | None = None,
) -> dict[str, dict[str, Any]]:
    skill = Path(skill_dir) if skill_dir is not None else default_skill_dir()
    alpha = Path(alpha_dir) if alpha_dir is not None else default_alpha_dir()
    validation = Path(validation_dir) if validation_dir is not None else default_validation_dir()
    loaded: dict[str, dict[str, Any]] = {}
    for source_id, spec in SOURCE_SPECS.items():
        path = _root_for(spec, skill, alpha, validation) / spec["disk_relpath"]
        if not path.is_file():
            raise FailClosed(f"missing source: {source_id}")
        try:
            size = path.stat().st_size
        except OSError as exc:
            raise FailClosed(f"unreadable source: {source_id}") from exc
        if size > MAX_SOURCE_BYTES:
            raise FailClosed(f"unreadable source: {source_id}")
        try:
            raw = path.read_bytes()
        except OSError as exc:
            raise FailClosed(f"unreadable source: {source_id}") from exc
        digest = _sha256_bytes(raw)
        kind = spec.get("kind")
        parsed: Any
        if kind == "json":
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise FailClosed(f"malformed source: {source_id}") from exc
            if not isinstance(parsed, (dict, list)):
                raise FailClosed(f"malformed source: {source_id}")
        elif kind == "text":
            try:
                parsed = raw.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise FailClosed(f"malformed source: {source_id}") from exc
        else:
            raise FailClosed(f"unknown source kind: {source_id}")
        loaded[source_id] = {
            "id": source_id,
            "relpath": spec["relpath"],
            "sha256": digest,
            "bytes": len(raw),
            "filesystem_mtime_utc": _utc_mtime(path),
            "parsed": parsed,
        }
    return loaded


def _source_public(row: Mapping[str, Any], clock: str | None, clock_kind: str) -> dict[str, Any]:
    source_clock = clock if isinstance(clock, str) and clock else row["filesystem_mtime_utc"]
    kind = clock_kind if isinstance(clock, str) and clock else "filesystem_mtime"
    return {
        "id": row["id"],
        "relpath": row["relpath"],
        "sha256": row["sha256"],
        "bytes": row["bytes"],
        "source_clock": source_clock,
        "source_clock_kind": kind,
        "filesystem_mtime_utc": row["filesystem_mtime_utc"],
    }


def _require_mapping(value: Any, source_id: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise FailClosed(f"malformed source: {source_id}")
    return value


def _mapping_or_empty(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _list_or_empty(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _cycle2_disposition(result: str) -> str:
    if result == "rejected":
        return DISPOSITION_REJECTED
    if result == "development_survivor_examined_fail":
        return DISPOSITION_REJECTED
    if result == "measured":
        return DISPOSITION_DIAGNOSTIC
    return DISPOSITION_UNKNOWN


def _actionable_cycle2(hyp_id: str, result: str) -> str:
    if result == "measured":
        return (
            "Keep labeled separately from quarterly B1. Amendment rows cannot "
            "rescue B1 and cannot promote. A new preregistration would be required."
        )
    if hyp_id == "C_dur_8_12":
        return (
            "Examined-window mean excess reversed. Do not retune the 8-12 week "
            "window on this sample. Actionable only after a repaired PIT master "
            "and a new locked prospective book, not a threshold change."
        )
    return (
        "Do not promote. Next test is a data repair or a different preregistered "
        "hypothesis, not a threshold change. 2020-2026 is examined, not a holdout."
    )


def _build_cycle2_items(loaded: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    ledger = _require_mapping(loaded["cycle2_ledger"]["parsed"], "cycle2_ledger")
    prereg = _require_mapping(loaded["edge_preregistration"]["parsed"], "edge_preregistration")
    hypotheses = ledger.get("hypotheses")
    if not isinstance(hypotheses, list) or len(hypotheses) != 18:
        raise FailClosed("malformed source: cycle2_ledger")
    by_id: dict[str, dict[str, Any]] = {}
    for row in hypotheses:
        if not isinstance(row, dict) or not row.get("id"):
            raise FailClosed("malformed source: cycle2_ledger")
        by_id[str(row["id"])] = row
    items: list[dict[str, Any]] = []
    cycle2_sources = ["cycle2_ledger", "edge_preregistration", "cycle2_cio_verdict"]
    for hyp_id in CYCLE2_LEDGER_IDS:
        row = by_id.get(hyp_id)
        if row is None:
            items.append(
                {
                    "id": f"cycle2:{hyp_id}",
                    "family": "cycle2",
                    "disposition": DISPOSITION_UNKNOWN,
                    "source_result": None,
                    "why": "Hypothesis id missing from pinned cycle-2 ledger.",
                    "actionable_when": None,
                    "unknown_reason": "missing_hypothesis_row",
                    "measured": None,
                    "holdout_status": "examined_not_holdout",
                    "promotion": False,
                    "source_ids": ["cycle2_ledger"],
                }
            )
            continue
        result = str(row.get("result") or "")
        disposition = _cycle2_disposition(result)
        effect = _mapping_or_empty(row.get("effect_size"))
        coverage = _mapping_or_empty(row.get("sample_coverage"))
        why = row.get("rejection_reason")
        if hyp_id == "C_dur_8_12":
            why = (
                "Development survivor on trade-weighted mean excess, then examined "
                "window mean excess reversed. Quarantined from promotion."
            )
        elif not why:
            why = f"Stored result is {result or 'missing'}."
        items.append(
            {
                "id": f"cycle2:{hyp_id}",
                "family": "cycle2",
                "hypothesis_id": hyp_id,
                "disposition": disposition,
                "source_result": result or None,
                "why": why,
                "actionable_when": row.get("next_discriminating_test") or _actionable_cycle2(hyp_id, result),
                "unknown_reason": None if disposition != DISPOSITION_UNKNOWN else "unrecognized_cycle2_result",
                "measured": {
                    "development_mean_excess_spy": _finite_or_none(effect.get("development_mean_excess_spy")),
                    "examined_mean_excess_spy": _finite_or_none(effect.get("examined_mean_excess_spy")),
                    "development_n": _finite_or_none(coverage.get("development_n")),
                    "examined_n": _finite_or_none(coverage.get("examined_n")),
                },
                "scope": {
                    "primary_horizon_sessions": 65,
                    "fill": "next_session_open",
                    "cost_bps_per_side": 15.0,
                    "universe": "partial_pit_spell_filtered",
                    "benchmark": "SPY open-to-close excess after costs",
                    "comparability": "cycle2 event-study excess; not comparable to portfolio PF books",
                },
                "holdout_status": "examined_not_holdout",
                "source_ids": cycle2_sources,
                "promotion": False,
            }
        )
    prereg_hyps = prereg.get("hypotheses")
    if not isinstance(prereg_hyps, dict):
        raise FailClosed("malformed source: edge_preregistration")
    for blocked_id, reason_key in (
        ("B4_consensus_revisions", "B4 consensus revision vintages"),
        ("B5_post_report_surprise", "B5 estimate vintages"),
    ):
        text = prereg_hyps.get(blocked_id)
        if not isinstance(text, str) or not text.startswith("BLOCKED"):
            items.append(
                {
                    "id": f"cycle2:{blocked_id}",
                    "family": "cycle2",
                    "hypothesis_id": blocked_id,
                    "disposition": DISPOSITION_UNKNOWN,
                    "why": "Preregistration did not store a BLOCKED marker.",
                    "unknown_reason": "blocked_marker_absent",
                    "promotion": False,
                    "source_ids": ["edge_preregistration"],
                    "actionable_when": None,
                    "holdout_status": "not_scored",
                    "measured": None,
                    "source_result": None,
                }
            )
            continue
        items.append(
            {
                "id": f"cycle2:{blocked_id}",
                "family": "cycle2",
                "hypothesis_id": blocked_id,
                "disposition": DISPOSITION_DATA_BLOCKED,
                "source_result": "BLOCKED",
                "why": text,
                "actionable_when": (
                    f"Requires {reason_key} with a vintage proving the estimate was "
                    "known before the report. Current calendar estimates are not a substitute."
                ),
                "unknown_reason": None,
                "measured": None,
                "scope": {
                    "historical_status": "UNMEASURED",
                    "comparability": "no historical return was scored",
                },
                "holdout_status": "not_scored",
                "source_ids": ["edge_preregistration"],
                "promotion": False,
            }
        )
    d_regime = prereg_hyps.get("D_regime")
    items.append(
        {
            "id": "cycle2:D_regime",
            "family": "cycle2",
            "hypothesis_id": "D_regime",
            "disposition": DISPOSITION_UNKNOWN,
            "source_result": None,
            "why": (
                "Preregistration lists D_regime as a conditioning split, not a rescue "
                "parameter. It is absent from the 18-row experiment ledger."
            ),
            "actionable_when": None,
            "unknown_reason": "not_in_18_row_ledger",
            "measured": None,
            "prereg_text": d_regime if isinstance(d_regime, str) else None,
            "holdout_status": "not_scored",
            "source_ids": ["edge_preregistration", "cycle2_ledger"],
            "promotion": False,
        }
    )
    return items


def _build_2x2_item(loaded: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    analysis = _require_mapping(loaded["analysis_2x2"]["parsed"], "analysis_2x2")
    cells = analysis.get("cells")
    if not isinstance(cells, dict):
        raise FailClosed("malformed source: analysis_2x2")
    quoted = []
    any_clear = False
    for cell_id in (
        "op_fixed_same_close",
        "op_pit_same_close",
        "op_fixed_next_open",
        "op_pit_next_open",
    ):
        cell = cells.get(cell_id)
        if not isinstance(cell, dict):
            raise FailClosed("malformed source: analysis_2x2")
        agg = cell.get("aggregate")
        if not isinstance(agg, dict):
            raise FailClosed("malformed source: analysis_2x2")
        pooled = _mapping_or_empty(agg.get("pooled"))
        pf_mean = _finite_or_none(agg.get("pf_mean"))
        worst = _finite_or_none(agg.get("worst_era_pf"))
        clears = bool(agg.get("clears_numeric_floors"))
        any_clear = any_clear or clears
        cell_meta = _mapping_or_empty(cell.get("cell"))
        quoted.append(
            {
                "cell_id": cell_id,
                "methodology": cell_meta.get("methodology"),
                "clock": cell_meta.get("clock"),
                "pf_mean": pf_mean,
                "worst_era_pf": worst,
                "trades": _finite_or_none(pooled.get("trades")),
                "clears_numeric_floors": clears,
                "avg_cost_pct": _finite_or_none(agg.get("avg_cost_pct")),
            }
        )
    disposition = DISPOSITION_REJECTED if not any_clear else DISPOSITION_DIAGNOSTIC
    source_result = "no_cell_clears_both_floors" if not any_clear else "numeric_floors_cleared_not_promotion"
    why = (
        "None of the four operator 2x2 cells clears PF mean >= 1.20 and "
        "worst-era PF >= 1.00. Primary PIT + next-open cell is the stored "
        "qualification clock. Floors are necessary, not a promotion signature."
        if not any_clear
        else (
            "At least one stored 2x2 cell clears the numeric floors. Floors are "
            "necessary, not a promotion signature. Plugin LIVE stays blocked for new books."
        )
    )
    return {
        "id": "omega2_2x2",
        "family": "omega2_operator_stack",
        "disposition": disposition,
        "source_result": source_result,
        "why": why,
        "actionable_when": (
            "A newly locked book on the primary PIT / next-open clock would need "
            "to clear both floors on measured trades, then receive a signed "
            "promotion-ledger entry. Do not retune the failed 2x2 on this sample. "
            "Plugin LIVE stays blocked for new books."
        ),
        "unknown_reason": None,
        "measured": {"cells": quoted, "any_cell_clears_floors": any_clear},
        "scope": {
            "profile": "operator_stack",
            "primary_cell": "op_pit_next_open",
            "fees": "stored avg_cost_pct on each cell; not recomputed",
            "benchmark": "operator multi-era portfolio PF, not SPY excess",
            "comparability": "not comparable to cycle2 event excess, FIP20 CAGR, or accrual CAGR",
        },
        "holdout_status": "historical_replay_not_holdout",
        "source_ids": ["analysis_2x2", "signal_edge_ledger", "phase1_gate"],
        "promotion": False,
    }


def _build_cycle4_item(loaded: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    ledger = _require_mapping(loaded["cycle4_ledger"]["parsed"], "cycle4_ledger")
    phase1 = _mapping_or_empty(ledger.get("phase1"))
    return {
        "id": "cycle4_diagnostic",
        "family": "cycle4",
        "disposition": DISPOSITION_DIAGNOSTIC,
        "source_result": ledger.get("verdict"),
        "why": (
            "Cycle 4 is labeled diagnostic_not_qualification. It preserved the "
            "cycle-2 no_credible_alpha verdict and did not retune thresholds. "
            "Date-weighted decomposition is not a qualification print."
        ),
        "actionable_when": (
            "Do not treat isolated selection prints as survivors. A qualification "
            "path requires a new locked hypothesis with repaired PIT data or "
            "prospective E1/M1 receipts, then both promotion floors."
        ),
        "unknown_reason": None,
        "measured": {
            "development_universe_vs_spy": _finite_or_none(phase1.get("development_universe_vs_spy")),
            "examined_universe_vs_spy": _finite_or_none(phase1.get("examined_universe_vs_spy")),
            "development_selection_ci_includes_zero": _finite_or_none(
                phase1.get("development_selection_ci_includes_zero")
            ),
            "durable_selection_edge": phase1.get("durable_selection_edge"),
            "label": phase1.get("label"),
        },
        "scope": {
            "primary_horizon_sessions": 65,
            "weighting": "date_weights diagnostic",
            "comparability": "diagnostic identity split; not a new scored book",
        },
        "holdout_status": ledger.get("holdout"),
        "source_clock": ledger.get("generated_at"),
        "source_ids": ["cycle4_ledger", "cycle4_cio_verdict", "cycle4_preregistration"],
        "promotion": False,
    }


def _build_fip20_item(loaded: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    results = _require_mapping(loaded["fip20_results"]["parsed"], "fip20_results")
    prereg = _require_mapping(loaded["fip20_prereg"]["parsed"], "fip20_prereg")
    strict = (results.get("results") or {}).get("strict") or {}
    books = strict.get("book_stats") if isinstance(strict, dict) else None
    contrasts = strict.get("contrasts") if isinstance(strict, dict) else None
    if not isinstance(books, dict) or not isinstance(contrasts, dict):
        raise FailClosed("malformed source: fip20_results")
    low = (books.get("low_id") or {}).get("0.0015") or {}
    spy = (books.get("spy") or {}).get("0.0") or {}
    mom = (books.get("mom_all") or {}).get("0.0015") or {}
    spy_contrast = (contrasts.get("0.0015") or {}).get("spy") or {}
    high_contrast = (contrasts.get("0.0015") or {}).get("high_id") or {}
    gates = results.get("gates") if isinstance(results.get("gates"), dict) else {}
    verdict = str(results.get("verdict") or "")
    rejected = "reject" in verdict.lower() or "fail" in verdict.lower()
    return {
        "id": "fip20",
        "family": "price_momentum_continuity",
        "disposition": DISPOSITION_REJECTED if rejected else DISPOSITION_UNKNOWN,
        "source_result": results.get("verdict"),
        "why": (
            "Frozen exploratory gates failed: unknown terminals remain, net excess "
            "versus matched high-ID and SPY is not positive in every era, and the "
            "block CI versus matched high-ID is not strictly positive. Monthly PF "
            "floors passing is not qualification."
            if rejected
            else f"Stored FIP20 verdict is {verdict or 'missing'}."
        ),
        "actionable_when": (
            "Do not retune ID bins or membership filters on this examined sample. "
            "A separate candidate needs a new economic mechanism, verified "
            "terminals and permanent IDs, then prospective evidence. Profitable "
            "history is not proof of future alpha."
        ),
        "unknown_reason": None if rejected else "unrecognized_fip20_verdict",
        "measured": {
            "signal_months": _finite_or_none(results.get("signal_months")),
            "low_id_fills_15bps": _finite_or_none(low.get("entries_filled")),
            "low_id_cagr_15bps": _finite_or_none(low.get("annualized_cagr")),
            "low_id_cagr_gross": _finite_or_none(((books.get("low_id") or {}).get("0.0") or {}).get("annualized_cagr")),
            "low_id_cagr_30bps": _finite_or_none(
                ((books.get("low_id") or {}).get("0.003") or {}).get("annualized_cagr")
            ),
            "low_id_monthly_pf_15bps": _finite_or_none(low.get("monthly_pf")),
            "low_id_marked_daily_drawdown_15bps": _finite_or_none(low.get("marked_daily_drawdown")),
            "low_id_unresolved_terminals": _finite_or_none(low.get("unresolved")),
            "spy_cagr_price": _finite_or_none(spy.get("annualized_cagr")),
            "mom_all_cagr_15bps": _finite_or_none(mom.get("annualized_cagr")),
            "low_minus_spy_monthly_excess_15bps": _finite_or_none(spy_contrast.get("monthly_mean_excess")),
            "low_minus_high_block95_ci": high_contrast.get("block95_ci")
            if isinstance(high_contrast.get("block95_ci"), list)
            else None,
            "gates": gates,
        },
        "scope": {
            "study": results.get("study"),
            "classification": results.get("classification"),
            "fill": "next_session_open",
            "cost_bps_per_side": [15, 30],
            "price_basis": "split-adjusted, not dividend-adjusted",
            "spy_fee": "SPY price return stored with no fee",
            "benchmark": "matched high-ID, top-momentum, eligible EW, SPY",
            "comparability": "FIP20 CAGR/PF is not comparable to 2x2 PF or accrual CAGR",
            "preregistered_before_outcomes": prereg.get("preregistered_before_outcomes"),
        },
        "holdout_status": "historical_examined_not_holdout",
        "source_ids": ["fip20_prereg", "fip20_results", "fip20_report", "fip20_review"],
        "promotion": False,
    }


def _build_accrual_item(loaded: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    result = _require_mapping(loaded["accrual_result"]["parsed"], "accrual_result")
    audit = _require_mapping(loaded["accrual_audit"]["parsed"], "accrual_audit")
    yearly = _list_or_empty(result.get("yearly"))
    y2015 = next((row for row in yearly if isinstance(row, dict) and row.get("year") == 2015), None)
    y2025 = next((row for row in yearly if isinstance(row, dict) and row.get("year") == 2025), None)
    ci = result.get("sector_excess_ci95_annual_bootstrap")
    development_pass = result.get("development_pass")
    rejected = development_pass is False
    return {
        "id": "cash_accrual_quality",
        "family": "sec_cash_accrual_quality",
        "disposition": DISPOSITION_REJECTED if rejected else DISPOSITION_UNKNOWN,
        "source_result": "development_pass_false" if rejected else development_pass,
        "why": (
            "Pooled net PF cleared the numeric 1.20 / 1.00 floors, but the "
            "preregistered sector-excess bootstrap lower bound was not above zero. "
            "Positive PF is not benchmark alpha. Coverage is nonrepresentative, "
            "and the 2025 cohort concentrates the historical print."
            if rejected
            else "Stored cash-accrual development_pass is not false."
        ),
        "actionable_when": (
            "Do not retune percentile, horizon, cutoff, cost, or sector definition. "
            "Standalone alpha remains rejected. A later use would need a new "
            "preregistration, representative PIT coverage, and a confidence bound "
            "above zero versus the same-sector control. Descriptive filing-quality "
            "use was not tested as a combination signal."
        ),
        "unknown_reason": None if rejected else "unrecognized_accrual_result",
        "measured": {
            "development_pass": development_pass,
            "cohort_count": _finite_or_none(result.get("cohort_count")),
            "support_rows": _finite_or_none(result.get("support_rows")),
            "selected_n": _finite_or_none(result.get("selected_n")),
            "unique_selected_tickers": _finite_or_none(result.get("unique_selected_tickers")),
            "gross_pf": _finite_or_none(result.get("gross_pf")),
            "net_pf_15bps": _finite_or_none(result.get("base_pf")),
            "era_pf_2015_2019": _finite_or_none(((result.get("era_pf") or {}).get("2015-2019") or {}).get("pf")),
            "era_pf_2020_2025": _finite_or_none(((result.get("era_pf") or {}).get("2020-2025") or {}).get("pf")),
            "cagr_strategy": _finite_or_none((result.get("cagr") or {}).get("base_strategy")),
            "cagr_spy": _finite_or_none((result.get("cagr") or {}).get("base_spy")),
            "cagr_equal": _finite_or_none((result.get("cagr") or {}).get("base_equal")),
            "cagr_sector": _finite_or_none((result.get("cagr") or {}).get("base_sector")),
            "annual_mean_excess_vs_sector": _finite_or_none(result.get("annual_mean_excess_vs_sector")),
            "sector_excess_ci95_annual_bootstrap": ci if isinstance(ci, list) else None,
            "annual_end_max_drawdown_strategy": _finite_or_none(
                (result.get("annual_end_max_drawdown") or {}).get("base_strategy")
            ),
            "coverage_2015_measured": _finite_or_none((y2015 or {}).get("support")),
            "coverage_2025_measured": _finite_or_none((y2025 or {}).get("support")),
            "cohort_2025_strategy_net": _finite_or_none((y2025 or {}).get("base_strategy")),
            "cohort_2025_sector_net": _finite_or_none((y2025 or {}).get("base_sector")),
            "top5_2025_gross_contribution_pp": _finite_or_none(audit.get("top5_2025_gross_contribution_pp")),
            "ex_2025_mean_sector_excess_pp": _finite_or_none(audit.get("ex_2025_mean_sector_excess_pp")),
            "ex_2025_mean_spy_excess_pp": _finite_or_none(audit.get("ex_2025_mean_spy_excess_pp")),
            "numeric_pf_floors_cleared": (
                (_finite_or_none(result.get("base_pf")) or 0) >= GATE_PF_MEAN
                and (_finite_or_none(((result.get("era_pf") or {}).get("2015-2019") or {}).get("pf")) or 0)
                >= GATE_WORST_ERA_PF
            ),
        },
        "scope": {
            "calendar": "June last SPY session 2015-2025; next-session open to next June close",
            "cost_bps_per_side": [15, 30],
            "returns": "vendor total-return adjustment factor approximation",
            "benchmark": "SPY, common-support equal weight, same-sector equal weight; same fees",
            "sector_map": "static SIC, not PIT GICS",
            "drawdown": "annual-end only; daily portfolio drawdown not measured",
            "comparability": "annual cohort CAGR/PF is not comparable to 2x2 or FIP20",
        },
        "holdout_status": "examined_retrospective_not_holdout",
        "source_ids": [
            "accrual_prereg",
            "accrual_result",
            "accrual_report",
            "accrual_audit",
        ],
        "promotion": False,
    }


def _parse_lazy_prices(text: str) -> dict[str, Any]:
    if "BLOCKED BY DATA COVERAGE" not in text:
        raise FailClosed("malformed source: lazy_prices_feasibility")
    raw_files = re.search(r"(\d+)\s+\.txt files,\s+(\d+)\s+CIK folders", text)
    comparable = re.search(
        r"(\d+)\s+with original 10-K or 10-Q form and report date",
        text,
    )
    pairs = re.search(r"Year-ago comparable pairs\s+\|\s+(\d+)\s+across", text)
    risk_pairs = re.search(r"no pair with both risk_factors or both risk section files", text)
    if not raw_files or not comparable or not pairs or not risk_pairs:
        raise FailClosed("malformed source: lazy_prices_feasibility")
    return {
        "raw_txt_files": int(raw_files.group(1)),
        "cik_folders": int(raw_files.group(2)),
        "comparable_original_form_records": int(comparable.group(1)),
        "year_ago_pairs": int(pairs.group(1)),
        "complete_risk_section_pairs": 0,
        "min_issuers": 200,
        "min_risk_section_pairs": 800,
        "min_quarterly_cohorts": 8,
        "min_eligible_pair_coverage": 0.80,
    }


def _build_lazy_item(loaded: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    text = loaded["lazy_prices_feasibility"]["parsed"]
    if not isinstance(text, str):
        raise FailClosed("malformed source: lazy_prices_feasibility")
    measured = _parse_lazy_prices(text)
    return {
        "id": "lazy_prices",
        "family": "filing_language_feasibility",
        "disposition": DISPOSITION_DATA_BLOCKED,
        "source_result": "BLOCKED_BY_DATA_COVERAGE",
        "why": (
            "No outcome analysis was attempted. Cached original filings cover "
            f"{measured['cik_folders']} issuers, {measured['year_ago_pairs']} same-form "
            "year-ago pair, and zero complete risk-section pairs. That is below the "
            "stored feasibility floors. This is not a loss and not a win."
        ),
        "actionable_when": (
            "Acquire first-filed complete 10-K/Q text and official acceptance "
            "timestamps across a predetermined PIT universe, including exited "
            "names. Stored minimums: 200 issuers, 800 matched risk-section pairs, "
            "8 nonoverlapping quarterly cohorts, 80% eligible pair coverage. "
            "Then freeze one rule before any price outcomes. Do not run a tiny "
            "watchlist as if it were the market."
        ),
        "unknown_reason": None,
        "measured": measured,
        "scope": {
            "returns_read": False,
            "alpha_estimate": None,
            "benchmark": "not measurable",
            "comparability": "no return was scored",
        },
        "holdout_status": "not_scored",
        "source_ids": ["lazy_prices_feasibility"],
        "promotion": False,
    }


def _build_e1_m1_items(loaded: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    amendment = _require_mapping(loaded["e1_m1_amendment"]["parsed"], "e1_m1_amendment")
    cycle4 = _require_mapping(loaded["cycle4_ledger"]["parsed"], "cycle4_ledger")
    evidence = _require_mapping(loaded["evidence_ledger"]["parsed"], "evidence_ledger")
    snapshots = evidence.get("consensus_snapshots")
    events = evidence.get("events")
    snapshot_count = len(snapshots) if isinstance(snapshots, list) else None
    event_count = len(events) if isinstance(events, list) else None
    earnings_dates = []
    if isinstance(snapshots, list):
        for row in snapshots:
            if isinstance(row, dict) and isinstance(row.get("earnings_date"), str):
                earnings_dates.append(row["earnings_date"])
    phase3 = _mapping_or_empty(cycle4.get("phase3"))
    items = []
    for hyp_id in ("E1_eps_consensus_surprise", "M1_surprise_plus_confirmation"):
        items.append(
            {
                "id": f"prospective:{hyp_id}",
                "family": "cycle4_prospective",
                "hypothesis_id": hyp_id,
                "disposition": DISPOSITION_FUTURE_UNMEASURED,
                "source_result": "UNMEASURED",
                "why": (
                    "Historical surprise returns were not computed. Stored evidence "
                    "has consensus snapshots and zero announced events. UNMEASURED "
                    "is not a pass."
                    if event_count == 0
                    else (
                        "Historical surprise returns were not computed. Stored evidence "
                        f"has {snapshot_count} consensus snapshots and {event_count} events. "
                        "UNMEASURED is not a pass."
                    )
                ),
                "actionable_when": (
                    "Need a verified pre-release consensus receipt, issuer-comparable "
                    "actual EPS, an independent exchange session clock, a same-clock "
                    "control, and the locked horizon and costs. Then score only "
                    "events after the parent lock. Do not substitute revised "
                    "consensus or historical growth for surprise."
                ),
                "unknown_reason": None,
                "measured": {
                    "historical_surprise_returns_computed": amendment.get("historical_surprise_returns_computed"),
                    "prospective_returns_collected": amendment.get("prospective_returns_collected"),
                    "snapshot_count": snapshot_count,
                    "event_count": event_count,
                    "real_events_stored": _finite_or_none(evidence.get("real_events_stored")),
                    "receipt_verified_snapshots": None,
                    "receipt_verified_unknown_reason": (
                        "Pinned evidence ledger stores snapshots and events only; "
                        "receipt verification is not a field on that file."
                    ),
                    "earliest_earnings_date": min(earnings_dates) if earnings_dates else None,
                    "latest_earnings_date": max(earnings_dates) if earnings_dates else None,
                    "prospective_capture": phase3.get("prospective_capture"),
                    "catalyst_journal_rows": _finite_or_none(phase3.get("catalyst_journal_rows")),
                },
                "scope": {
                    "parent_locked_at": amendment.get("parent_locked_at"),
                    "amendment_locked_at": amendment.get("locked_at"),
                    "primary_horizon_sessions": 20,
                    "cost_bps_per_side": 15.0,
                    "fill": "open of the first executable session; M1 confirmation uses session-6 clock",
                    "comparability": "no prospective return exists to compare",
                    "eps_basis_note": (
                        "stored snapshots use eps_basis undocumented_finnhub; "
                        "receipt verification is unknown on the pinned ledger"
                    ),
                },
                "holdout_status": "prospective_after_parent_lock_unmeasured",
                "source_ids": [
                    "e1_m1_amendment",
                    "cycle4_ledger",
                    "cycle4_preregistration",
                    "evidence_ledger",
                ],
                "promotion": False,
            }
        )
    rejected_other = (
        (amendment.get("rejected_for_promotion") or {}).get("cycle4_other_mechanisms")
        if isinstance(amendment.get("rejected_for_promotion"), dict)
        else None
    )
    if isinstance(rejected_other, list):
        for hyp_id in rejected_other:
            items.append(
                {
                    "id": f"cycle4:{hyp_id}",
                    "family": "cycle4_other",
                    "hypothesis_id": hyp_id,
                    "disposition": DISPOSITION_FUTURE_UNMEASURED,
                    "source_result": "UNMEASURED",
                    "why": (
                        "Amendment keeps this mechanism locked and UNMEASURED. It "
                        "is out of scope for the E1/M1 prospective book and was "
                        "not historically scored."
                    ),
                    "actionable_when": (
                        "Would need its own required vintages or announcement clocks "
                        "and a separate locked measurement. It is not retuned and "
                        "not enrolled by the E1/M1 amendment."
                    ),
                    "unknown_reason": None,
                    "measured": None,
                    "holdout_status": "not_scored",
                    "source_ids": ["e1_m1_amendment", "cycle4_preregistration"],
                    "promotion": False,
                }
            )
    return items


def _counts(items: list[dict[str, Any]]) -> dict[str, int]:
    out = {key: 0 for key in DISPOSITIONS}
    for item in items:
        disp = item.get("disposition")
        if disp in out:
            out[disp] += 1
        else:
            out[DISPOSITION_UNKNOWN] += 1
    return out


def _assert_no_leakage(
    payload: Mapping[str, Any],
    evidence: Mapping[str, Any] | None = None,
) -> None:
    blob = json.dumps(payload, sort_keys=True)
    for pattern in LEAK_PATTERNS:
        if pattern.search(blob):
            raise FailClosed("leakage_detected")
    for name in CREDENTIAL_ENV_NAMES:
        if name in blob:
            raise FailClosed("leakage_detected")
    snapshot_keys = (
        '"estimate_eps"',
        '"estimate_revenue"',
        '"snapshot_ts"',
        '"consensus_sha256"',
        '"fiscal_period"',
        '"eps_basis"',
    )
    for key in snapshot_keys:
        if key in blob:
            raise FailClosed("leakage_detected")
    if isinstance(evidence, Mapping):
        snapshots = evidence.get("consensus_snapshots")
        if isinstance(snapshots, list):
            tickers = {
                row.get("ticker") for row in snapshots if isinstance(row, dict) and isinstance(row.get("ticker"), str)
            }
            for ticker in tickers:
                if ticker and f'"{ticker}"' in blob:
                    raise FailClosed("leakage_detected")


def _quote_gate(loaded: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    ledger = _require_mapping(loaded["signal_edge_ledger"]["parsed"], "signal_edge_ledger")
    gate = _require_mapping(loaded["phase1_gate"]["parsed"], "phase1_gate")
    floors = _mapping_or_empty(ledger.get("promotion_floors"))
    control = None
    ranking = gate.get("ranking")
    if isinstance(ranking, list):
        for row in ranking:
            if isinstance(row, dict) and row.get("config_id") == "control_legacy":
                control = {
                    "pf_mean": _finite_or_none(row.get("pf_mean_treatment")),
                    "worst_era_pf": _finite_or_none(row.get("worst_era_pf_treatment")),
                    "sample_status": row.get("sample_status"),
                }
                break
    return {
        "plugin_live": ledger.get("plugin_live"),
        "promotion_floors": {
            "pf_mean": _finite_or_none(floors.get("pf_mean")),
            "worst_era_pf": _finite_or_none(floors.get("worst_era_pf")),
        },
        "phase1_control_legacy": control,
        "plugin_live_blocked_for_new_books": True,
        "note": (
            "Quoted from disk. Empty books are not a profit factor. Floors "
            "1.20 / 1.00 are necessary and not a promotion signature."
        ),
    }


def _clocks(loaded: Mapping[str, Mapping[str, Any]]) -> dict[str, tuple[Any, str]]:
    def parsed(source_id: str) -> dict[str, Any]:
        return _require_mapping(loaded[source_id]["parsed"], source_id)

    return {
        "analysis_2x2": (loaded["analysis_2x2"]["filesystem_mtime_utc"], "filesystem_mtime"),
        "edge_preregistration": (parsed("edge_preregistration").get("locked_at"), "locked_at"),
        "cycle2_ledger": (parsed("cycle2_ledger").get("generated_at"), "generated_at"),
        "cycle2_cio_verdict": (loaded["cycle2_cio_verdict"]["filesystem_mtime_utc"], "filesystem_mtime"),
        "cycle4_preregistration": (parsed("cycle4_preregistration").get("locked_at"), "locked_at"),
        "cycle4_ledger": (parsed("cycle4_ledger").get("generated_at"), "generated_at"),
        "cycle4_cio_verdict": (loaded["cycle4_cio_verdict"]["filesystem_mtime_utc"], "filesystem_mtime"),
        "e1_m1_amendment": (parsed("e1_m1_amendment").get("locked_at"), "locked_at"),
        "evidence_ledger": (parsed("evidence_ledger").get("updated_at"), "updated_at"),
        "signal_edge_ledger": (parsed("signal_edge_ledger").get("updated"), "updated"),
        "phase1_gate": (parsed("phase1_gate").get("finished_at"), "finished_at"),
        "fip20_prereg": (loaded["fip20_prereg"]["filesystem_mtime_utc"], "filesystem_mtime"),
        "fip20_results": (loaded["fip20_results"]["filesystem_mtime_utc"], "filesystem_mtime"),
        "fip20_report": (loaded["fip20_report"]["filesystem_mtime_utc"], "filesystem_mtime"),
        "fip20_review": (loaded["fip20_review"]["filesystem_mtime_utc"], "filesystem_mtime"),
        "accrual_prereg": (loaded["accrual_prereg"]["filesystem_mtime_utc"], "filesystem_mtime"),
        "accrual_result": (loaded["accrual_result"]["filesystem_mtime_utc"], "filesystem_mtime"),
        "accrual_report": (loaded["accrual_report"]["filesystem_mtime_utc"], "filesystem_mtime"),
        "accrual_audit": (loaded["accrual_audit"]["filesystem_mtime_utc"], "filesystem_mtime"),
        "lazy_prices_feasibility": (loaded["lazy_prices_feasibility"]["filesystem_mtime_utc"], "filesystem_mtime"),
    }


def _user_facing(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for item in items:
        rows.append(
            {
                "id": item.get("id"),
                "disposition": item.get("disposition"),
                "why": item.get("why"),
                "actionable_when": item.get("actionable_when"),
                "holdout_status": item.get("holdout_status"),
                "promotion": False,
            }
        )
    return rows


def build_alpha_disposition_envelope(
    *,
    skill_dir: Path | None = None,
    alpha_dir: Path | None = None,
    validation_dir: Path | None = None,
) -> dict[str, Any]:
    """Return a contract-valid envelope, or raise FailClosed."""
    loaded = load_sources(skill_dir=skill_dir, alpha_dir=alpha_dir, validation_dir=validation_dir)
    items: list[dict[str, Any]] = []
    items.append(_build_2x2_item(loaded))
    items.extend(_build_cycle2_items(loaded))
    items.append(_build_cycle4_item(loaded))
    items.append(_build_fip20_item(loaded))
    items.append(_build_accrual_item(loaded))
    items.append(_build_lazy_item(loaded))
    items.extend(_build_e1_m1_items(loaded))

    clocks = _clocks(loaded)
    sources = []
    for source_id, row in loaded.items():
        clock, kind = clocks[source_id]
        sources.append(_source_public(row, clock if isinstance(clock, str) else None, kind))

    ledger_quote = _quote_gate(loaded)
    payload = {
        "schema_id": ENVELOPE_SCHEMA_ID,
        "engine_id": ENGINE_ID,
        "ok": True,
        "status": "ok",
        "research_only": True,
        "read_only": True,
        "promotion": False,
        "alpha_claim": False,
        "profitability_claim": False,
        "cross_strategy_ranking": None,
        "mounted_route": True,
        "plugin_live": ledger_quote.get("plugin_live") or PLUGIN_LIVE,
        "gate": {
            "pf_mean": ledger_quote["promotion_floors"]["pf_mean"] or GATE_PF_MEAN,
            "worst_era_pf": ledger_quote["promotion_floors"]["worst_era_pf"] or GATE_WORST_ERA_PF,
        },
        "ledger_quote": ledger_quote,
        "distinct_from_existing_cards": (
            "Foundations already lists annotated sources, cycle-2/cycle-4/"
            "2x2 library rows, and E1/M1 UNMEASURED counts. Edge serves the "
            "cycle-2 dossier. Prospective readiness reports snapshot and "
            "receipt counts. This envelope adds practical disposition only: "
            "rejected vs data-blocked vs future unmeasured, why, and what "
            "would make each executed study actionable. It also covers FIP20, "
            "cash-accrual concentration/benchmark limitation, and Lazy Prices "
            "data blockage, which those cards do not disposition."
        ),
        "no_new_performance_computation": True,
        "no_cross_strategy_ranking": True,
        "sources": sources,
        "items": items,
        "counts": _counts(items),
        "user_facing": _user_facing(items),
    }
    evidence = loaded["evidence_ledger"]["parsed"]
    _assert_no_leakage(payload, evidence if isinstance(evidence, dict) else None)
    if not _contract_ok(payload):
        raise FailClosed("envelope_contract_mismatch")
    return payload


def build_pin(envelope_bytes: bytes, envelope: Mapping[str, Any]) -> dict[str, Any]:
    sources = envelope.get("sources")
    if not isinstance(sources, list):
        raise FailClosed("envelope_contract_mismatch")
    return {
        "schema_id": PIN_SCHEMA_ID,
        "envelope_filename": ENVELOPE_FILENAME,
        "envelope_sha256": _sha256_bytes(envelope_bytes),
        "envelope_bytes": len(envelope_bytes),
        "sources": [
            {"id": row["id"], "relpath": row["relpath"], "sha256": row["sha256"]}
            for row in sources
            if isinstance(row, dict)
        ],
    }


def _windows_replace_blocked(exc: OSError) -> bool:
    if isinstance(exc, PermissionError):
        return True
    return getattr(exc, "winerror", None) in {5, 32}


def _atomic_write(path: Path, payload: bytes) -> None:
    temporary = path.with_name(f"{path.name}.{os.getpid()}.{time.time_ns()}.tmp")
    temporary.write_bytes(payload)
    last_error: Exception | None = None
    for attempt in range(8):
        try:
            os.replace(temporary, path)
            return
        except OSError as exc:
            if not _windows_replace_blocked(exc):
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass
                raise
            last_error = exc
            time.sleep(0.05 * (attempt + 1))
    try:
        temporary.unlink(missing_ok=True)
    except OSError:
        pass
    if last_error is not None:
        raise last_error
    raise OSError(f"Could not replace {path}")


def write_envelope_bundle(output_dir: Path, envelope: Mapping[str, Any]) -> tuple[Path, Path, str]:
    """Write envelope + companion pin. Returns envelope path, pin path, sha256."""
    output_dir.mkdir(parents=True, exist_ok=True)
    envelope_bytes = serialize_json(envelope)
    pin = build_pin(envelope_bytes, envelope)
    envelope_path = output_dir / ENVELOPE_FILENAME
    pin_path = output_dir / PIN_FILENAME
    _atomic_write(envelope_path, envelope_bytes)
    _atomic_write(pin_path, serialize_json(pin))
    return envelope_path, pin_path, _sha256_bytes(envelope_bytes)
