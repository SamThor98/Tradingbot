"""Synthetic study files for the alpha-disposition generator tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.alpha_disposition_builder import CYCLE2_LEDGER_IDS, SOURCE_SPECS

LAZY_PRICES_MD = """# Filing language feasibility

Verdict: BLOCKED BY DATA COVERAGE, no outcome analysis attempted.

| Source | Observation |
|---|---|
| .filing_intel/filings | 978 .txt files, 12 CIK folders |
| Cached periodic texts | 49 with original 10-K or 10-Q form and report date |
| Year-ago comparable pairs | 1 across 1 issuer, no pair with both risk_factors or both risk section files |
"""


def _write(path: Path, content: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, str):
        path.write_text(content, encoding="utf-8")
        return
    path.write_text(json.dumps(content, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _cycle2_row(hyp_id: str) -> dict[str, Any]:
    result = "rejected"
    if hyp_id == "C_dur_8_12":
        result = "development_survivor_examined_fail"
    elif hyp_id.startswith("B1_") and hyp_id != "B1_eps_accel":
        result = "measured"
    return {
        "id": hyp_id,
        "result": result,
        "rejection_reason": "Failed one or more frozen discovery bars: n, mean excess, CI, momentum control, sector excess, positive years, Holm, or sensitivity.",
        "next_discriminating_test": "Do not promote. Next test is a data repair or a different preregistered hypothesis, not a threshold change.",
        "effect_size": {
            "development_mean_excess_spy": -0.01,
            "examined_mean_excess_spy": -0.02,
        },
        "sample_coverage": {"development_n": 10, "examined_n": 12},
    }


def _cell(cell_id: str, methodology: str, clock: str) -> dict[str, Any]:
    return {
        "cell": {"methodology": methodology, "clock": clock},
        "aggregate": {
            "pf_mean": 0.95,
            "worst_era_pf": 0.78,
            "clears_numeric_floors": False,
            "avg_cost_pct": 0.19,
            "pooled": {"trades": 100},
        },
    }


def write_synthetic_sources(skill_dir: Path, alpha_dir: Path, validation_dir: Path) -> None:
    skill_files: dict[str, Any] = {
        "research/edge_preregistration.json": {
            "locked_at": "2026-12-29T18:20:00Z",
            "hypotheses": {
                "B4_consensus_revisions": "BLOCKED: no historical consensus vintages",
                "B5_post_report_surprise": "BLOCKED: estimate_eps exists on a current calendar without a vintage proving it was known before the report",
                "D_regime": "SPY weekly close > 30-week SMA and that SMA rising; tested as a separate conditioning split, not a rescue parameter",
            },
        },
        "research/out/edge_discovery_experiment_ledger.json": {
            "generated_at": "2026-12-29T19:02:02Z",
            "hypotheses": [_cycle2_row(hyp_id) for hyp_id in CYCLE2_LEDGER_IDS],
        },
        "research/out/edge_discovery_cio_verdict.md": "no_credible_alpha\n",
        "research/edge_preregistration_cycle4.json": {"locked_at": "2026-12-29T19:12:00Z"},
        "research/out/cycle4/cycle4_experiment_ledger.json": {
            "generated_at": "2026-12-29T19:20:39Z",
            "verdict": "no_credible_alpha",
            "holdout": "Prospective paper after 2026-12-29T19:12:00Z.",
            "phase1": {
                "development_universe_vs_spy": -0.009,
                "examined_universe_vs_spy": -0.011,
                "development_selection_ci_includes_zero": 17,
                "durable_selection_edge": False,
                "label": "diagnostic_not_qualification",
            },
            "phase3": {
                "prospective_capture": "awaiting_operator_data_authorization",
                "catalyst_journal_rows": 0,
            },
        },
        "research/out/cycle4/cycle4_cio_verdict.md": "diagnostic_not_qualification\n",
        "research/edge_amendment_e1_m1_prospective.json": {
            "locked_at": "2026-12-29T19:40:00Z",
            "parent_locked_at": "2026-12-29T19:12:00Z",
            "historical_surprise_returns_computed": False,
            "prospective_returns_collected": False,
            "rejected_for_promotion": {
                "cycle4_other_mechanisms": [
                    "E2_guidance_surprise",
                    "R1_revision_persistence",
                    "O1_margin_inflection",
                    "O2_cashflow_inflection",
                    "O3_backlog_demand_inflection",
                    "M2_reaction_persistence",
                ]
            },
        },
        "research/out/prospective/evidence_ledger.json": {
            "updated_at": "2026-12-30T13:16:56Z",
            "real_events_stored": 0,
            "consensus_snapshots": [
                {"earnings_date": "2027-01-05", "ticker": "SYN1"},
                {"earnings_date": "2027-01-18", "ticker": "SYN2"},
            ],
            "events": [],
        },
        "signal_edge_ledger.json": {
            "updated": "2026-10-08",
            "plugin_live": "regime_v2_only",
            "promotion_floors": {"pf_mean": 1.2, "worst_era_pf": 1.0},
        },
        "phase1_progress_signal_gate.json": {
            "finished_at": "2026-06-17T00:17:12.792214+00:00",
            "ranking": [
                {
                    "config_id": "control_legacy",
                    "pf_mean_treatment": 1.089,
                    "worst_era_pf_treatment": 0.903,
                    "sample_status": "measured",
                }
            ],
        },
    }
    for relpath, content in skill_files.items():
        _write(skill_dir / relpath, content)

    _write(
        validation_dir / "omega2/experiments_v2/analysis.json",
        {
            "cells": {
                "op_fixed_same_close": _cell("op_fixed_same_close", "fixed_watchlist", "same_close"),
                "op_pit_same_close": _cell("op_pit_same_close", "pit_membership", "same_close"),
                "op_fixed_next_open": _cell("op_fixed_next_open", "fixed_watchlist", "next_open_pending"),
                "op_pit_next_open": _cell("op_pit_next_open", "pit_membership", "next_open_pending"),
            }
        },
    )

    alpha_files: dict[str, Any] = {
        "price_momentum_continuity/preregister.json": {"preregistered_before_outcomes": True},
        "price_momentum_continuity/results.json": {
            "study": "FIP20_v1",
            "verdict": "FAIL exploratory; reject frozen implementation",
            "classification": "partial_pit_spell_filtered; historical examined only; no promotion",
            "signal_months": 143,
            "gates": {"zero_unknown_terminal": False},
            "results": {
                "strict": {
                    "book_stats": {
                        "low_id": {
                            "0.0": {"annualized_cagr": 0.08},
                            "0.0015": {
                                "annualized_cagr": 0.04,
                                "entries_filled": 10,
                                "monthly_pf": 1.28,
                                "marked_daily_drawdown": -0.4,
                                "unresolved": 4,
                            },
                            "0.003": {"annualized_cagr": 0.006},
                        },
                        "spy": {"0.0": {"annualized_cagr": 0.11}},
                        "mom_all": {"0.0015": {"annualized_cagr": 0.05}},
                    },
                    "contrasts": {
                        "0.0015": {
                            "spy": {"monthly_mean_excess": -0.005},
                            "high_id": {"block95_ci": [-0.003, 0.009]},
                        }
                    },
                }
            },
        },
        "price_momentum_continuity/REPORT.md": "FIP20 report\n",
        "price_momentum_continuity/REVIEW.md": "FIP20 review\n",
        "sec_cash_accrual_quality/prereg.json": {"study": "cash_accrual"},
        "sec_cash_accrual_quality/result.json": {
            "development_pass": False,
            "cohort_count": 11,
            "support_rows": 100,
            "selected_n": 20,
            "unique_selected_tickers": 8,
            "gross_pf": 2.8,
            "base_pf": 2.75,
            "era_pf": {"2015-2019": {"pf": 1.71}, "2020-2025": {"pf": 3.14}},
            "cagr": {
                "base_strategy": 0.14,
                "base_spy": 0.12,
                "base_equal": 0.12,
                "base_sector": 0.13,
            },
            "annual_mean_excess_vs_sector": 0.01,
            "sector_excess_ci95_annual_bootstrap": [-0.02, 0.05],
            "annual_end_max_drawdown": {"base_strategy": -0.1},
            "yearly": [
                {"year": 2015, "support": 10, "base_strategy": 0.1, "base_sector": 0.1},
                {"year": 2025, "support": 20, "base_strategy": 0.6, "base_sector": 0.4},
            ],
        },
        "sec_cash_accrual_quality/REPORT.md": "accrual report\n",
        "sec_cash_accrual_quality/audit_diagnostics.json": {
            "top5_2025_gross_contribution_pp": 24.9,
            "ex_2025_mean_sector_excess_pp": -0.23,
            "ex_2025_mean_spy_excess_pp": 0.14,
        },
        "filing_language_feasibility/filing_language_feasibility.md": LAZY_PRICES_MD,
    }
    for relpath, content in alpha_files.items():
        _write(alpha_dir / relpath, content)

    missing = [
        spec["disk_relpath"]
        for spec in SOURCE_SPECS.values()
        if spec["root"] == "skill" and not (skill_dir / spec["disk_relpath"]).is_file()
    ]
    if missing:
        raise AssertionError(f"synthetic skill sources missing: {missing}")
