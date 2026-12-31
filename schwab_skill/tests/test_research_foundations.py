"""Research Foundations assembler: allowlist, tenant fail-closed, unknown vs zero."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.research_foundations import (
    ALLOWED_RELPATHS,
    ALLOWLISTED_SOURCES,
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    READ_ABSTRACT,
    READ_CITATION,
    SCHEMA_ID,
    SOURCE_CARDS,
    assemble_research_foundations,
    filter_research_foundations,
    research_foundations_contract,
)

SKILL_DIR = Path(__file__).resolve().parents[1]


def _on_disk(source_id: str) -> bool:
    return (SKILL_DIR / ALLOWLISTED_SOURCES[source_id]["relpath"]).is_file()


def _minimal_fixtures(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "preregistration": {
            "missing_data_blockers": ["B4 consensus revision vintages"],
            "hypotheses": {"B4_consensus_revisions": "BLOCKED: no historical consensus vintages"},
        },
        "cycle4_preregistration": {
            "hypotheses": {
                "E1_eps_consensus_surprise": {
                    "family": "E",
                    "mechanism": "surprise versus pre-event vintage",
                    "historical_status_at_lock": "UNMEASURED",
                    "required_fields": ["actual_eps"],
                }
            },
            "falsification": {
                "E1": "Falsified if prospective excess is not positive.",
                "unmeasured_is_not_a_pass": True,
            },
            "missing_data_blockers": ["historical consensus vintages"],
        },
        "experiment_ledger": {
            "verdict": "no_credible_alpha",
            "generated_at": "2026-12-29T19:02:02Z",
            "hypotheses": [
                {
                    "id": "C_dur_8_12",
                    "family": "C",
                    "result": "development_survivor_examined_fail",
                    "effect_size": {
                        "development_mean_excess_spy": 0.01,
                        "examined_mean_excess_spy": -0.03,
                    },
                    "sample_coverage": {"development_n": 2117, "examined_n": 2841},
                    "uncertainty": {"holm": True, "development_ci95": [0.001, 0.02]},
                }
            ],
            "coverage": {"fundamentals": {"B3_margin": {"measured": 10, "missing": 4}}},
        },
        "dossier": {
            "verdict": "no_survivor",
            "strongest_candidate": None,
            "invalidation": ["Prospective paper after 2026-12-29 fails to show positive 13-week excess"],
        },
        "cycle3_audit": {
            "candidate": {
                "development": {
                    "matched_peers": {"mean_minus_matched": -0.0143},
                    "top_sector_share_of_excess_sum": 0.876,
                },
                "examined_not_holdout": {"mean_excess_spy_15bps": -0.0301},
                "effect_disappears_when": ["examined_not_holdout mean excess vs SPY is negative"],
            }
        },
        "cycle4_ledger": {
            "verdict": "no_credible_alpha",
            "generated_at": "2026-12-29T19:20:39Z",
            "holdout": "Prospective paper after lock.",
            "phase2": {
                "classification": "partial_pit_spell_filtered",
                "blank_start_rows": 1087,
                "missing_bars_ended_only": 17,
            },
        },
        "evidence_ledger": {
            "schema_id": "edge_discovery_v2_expectations_evidence_v1",
            "status": "capturing",
            "fixture": False,
            "updated_at": "2026-12-29T21:10:27Z",
            "real_events_stored": 0,
            "consensus_snapshots": [{"ticker": "SHOULD_NOT_LEAK", "estimate_eps": 1.23}],
            "events": [],
            "paid_upgrade": False,
        },
        "data_readiness": {
            "genuine_surprise_observable": False,
            "genuine_surprise_status": "UNMEASURED",
            "required_fields": {
                "pre_announcement_consensus_eps_vintage": {
                    "status": "CANNOT_CAPTURE",
                    "reason": "No stored vintage.",
                }
            },
        },
        "invented_edge": {
            "books": {
                "conservative_compounder": {
                    "development": {
                        "n_closed": 294,
                        "profit_factor": 1.2547,
                        "expectancy_r": 0.153,
                        "numeric_pass": False,
                        "fail_reasons": ["profit_factor_below_1.4"],
                    }
                }
            }
        },
        "three_minds": {
            "variants": {
                "minervini_only": {
                    "development": {
                        "n_closed": 180,
                        "profit_factor": 1.05,
                        "expectancy_r": 0.022,
                        "numeric_pass": False,
                        "numeric_fail_reasons": ["expectancy_below_0.3R"],
                    },
                    "holdout": {
                        "n_closed": 187,
                        "profit_factor": 0.52,
                        "expectancy_r": -0.374,
                        "numeric_pass": False,
                        "numeric_fail_reasons": ["profit_factor_below_1.4"],
                    },
                }
            }
        },
        "signal_edge_ledger": {
            "plugin_live": "regime_v2_only",
            "promotion_floors": {"pf_mean": 1.2, "worst_era_pf": 1.0},
            "books": [
                {
                    "role": "bare_pre_cap",
                    "n_trades": 10,
                    "pf_mean": 1.16,
                    "worst_era_pf": 1.03,
                    "clears_floors": False,
                    "verdict": "iterate_with_caution",
                }
            ],
        },
        "phase1_gate": {
            "completed": ["control_legacy", "breakout_vol_120"],
            "failed": [{"config_id": "breakout_vol_150", "rc": 2}],
            "ranking": [
                {
                    "config_id": "control_legacy",
                    "pf_mean_treatment": 1.089,
                    "worst_era_pf_treatment": 0.903,
                    "sample_status": "measured",
                }
            ],
            "unranked_insufficient_sample": [
                {
                    "config_id": "breakout_vol_120",
                    "pf_mean_treatment": None,
                    "placeholder_pf_mean_treatment": 0.0,
                    "sample_status": "insufficient_sample",
                    "note": "empty-book placeholder",
                }
            ],
        },
        "experiments_v2_analysis": {
            "cells": {
                "op_pit_next_open": {
                    "aggregate": {
                        "pf_mean": 0.9551,
                        "worst_era_pf": 0.7838,
                        "avg_cost_pct": 0.1901,
                        "clears_numeric_floors": False,
                        "pooled": {"trades": 5643, "profit_factor": 0.9894},
                    }
                }
            }
        },
        "cio_verdict": "Verdict: no_credible_alpha.",
        "cycle4_verdict": "Verdict: no_credible_alpha.",
        "e1_amendment": {"locked_at": "2026-12-29T19:40:00Z"},
    }
    base.update(overrides)
    return base


def test_tenant_fail_closed_without_reading_disk() -> None:
    payload = assemble_research_foundations(audience=AUDIENCE_TENANT, skill_dir=SKILL_DIR)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_scope_required"
    assert payload["authorized"] is False
    assert payload["sources"] == []
    assert payload["counts"]["annotated_sources"] is None
    assert payload["counts"]["evidence_events"] is None
    assert payload["promotion"] is False


def test_operator_requires_skill_dir() -> None:
    payload = assemble_research_foundations(audience=AUDIENCE_OPERATOR)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "operator_skill_dir_required"


def test_fixture_unknown_versus_zero_and_no_snapshot_leak() -> None:
    payload = assemble_research_foundations(fixtures=_minimal_fixtures(), audience=AUDIENCE_TENANT)
    assert payload["schema_id"] == SCHEMA_ID
    assert payload["status"] in {"ok", "partial"}
    assert payload["counts"]["annotated_sources"] == len(SOURCE_CARDS)
    assert payload["counts"]["evidence_events"] == 0
    assert payload["counts"]["evidence_snapshots"] == 1
    dumped = json.dumps(payload)
    assert "SHOULD_NOT_LEAK" not in dumped
    assert "estimate_eps" not in dumped
    assert payload["promotion"] is False
    assert payload["plugin_live"] == "regime_v2_only"
    phase1_missing = [row for row in payload["baseline_runs"] if row["id"] == "phase1:breakout_vol_120"]
    assert phase1_missing
    assert phase1_missing[0]["pf"] is None
    failed_proc = [row for row in payload["failed_tests"] if row["id"] == "phase1:breakout_vol_150"]
    assert failed_proc
    assert failed_proc[0]["pf"] is None


def test_missing_fixture_counts_stay_unknown() -> None:
    fixtures = _minimal_fixtures()
    del fixtures["phase1_gate"]
    del fixtures["three_minds"]
    del fixtures["invented_edge"]
    del fixtures["experiments_v2_analysis"]
    del fixtures["signal_edge_ledger"]
    del fixtures["evidence_ledger"]
    payload = assemble_research_foundations(fixtures=fixtures)
    assert payload["counts"]["baseline_runs"] is None
    assert payload["counts"]["baseline_failures"] is None
    assert payload["counts"]["evidence_events"] is None
    assert payload["plugin_live"] is None


def test_rejects_non_allowlisted_fixture_keys_and_paths() -> None:
    fixtures = _minimal_fixtures()
    fixtures["../.env"] = {"secret": "nope"}
    fixtures["not_a_source"] = {"x": 1}
    payload = assemble_research_foundations(fixtures=fixtures)
    dumped = json.dumps(payload)
    assert "nope" not in dumped
    assert "../.env" not in ALLOWED_RELPATHS
    contract = research_foundations_contract()
    assert contract["arbitrary_path_forbidden"] is True
    assert "research/edge_preregistration.json" in contract["allowlisted_relpaths"]


def test_search_filter_and_read_depth_labels() -> None:
    payload = assemble_research_foundations(fixtures=_minimal_fixtures())
    depths = {card["read_depth"] for card in payload["sources"]}
    assert READ_ABSTRACT in depths
    assert READ_CITATION in depths
    assert "full_read" not in depths
    filtered = filter_research_foundations(payload, query="jegadeesh", category="short_term_reversal")
    assert filtered["sources"]
    assert all(card["category"] == "short_term_reversal" for card in filtered["sources"])
    citation = filter_research_foundations(payload, read_depth=READ_CITATION)
    assert citation["sources"]
    assert all(card["read_depth"] == READ_CITATION for card in citation["sources"])
    for card in payload["sources"]:
        url = card.get("primary_url")
        if url:
            assert str(url).startswith("https://")
        if card["read_depth"] == READ_CITATION:
            assert card["primary_url"] in {None, ""}


def test_c_dur_quarantine_and_unmeasured_e1() -> None:
    payload = assemble_research_foundations(fixtures=_minimal_fixtures())
    audit = payload["quarantined_alpha_audit"]
    assert audit["promotion"] is False
    assert audit["strongest_candidate"] is None
    assert audit["examined_mean_excess_spy_15bps"] == pytest.approx(-0.0301)
    planned = {row["id"]: row for row in payload["planned_experiments"]}
    assert planned["E1_eps_consensus_surprise"]["historical_status"] == "UNMEASURED"
    assert planned["E1_eps_consensus_surprise"]["measured_pf"] is None
    unmeasured_ids = {row["id"] for row in payload["unmeasured"]}
    assert "E1_eps_consensus_surprise" in unmeasured_ids
    assert "prospective_e1_m1_events" in unmeasured_ids


def test_operator_reads_allowlisted_disk_artifacts() -> None:
    payload = assemble_research_foundations(audience=AUDIENCE_OPERATOR, skill_dir=SKILL_DIR)
    assert payload["authorized"] is True
    assert payload["promotion"] is False
    assert payload["plugin_live"] == "regime_v2_only"
    assert payload["counts"]["annotated_sources"] == len(SOURCE_CARDS)
    # Without the operator's evidence ledger the count is unknown, never zero.
    assert payload["counts"]["evidence_events"] == (0 if _on_disk("evidence_ledger") else None)
    dumped = json.dumps(payload)
    assert "FINNHUB" not in dumped
    assert str(SKILL_DIR) not in dumped
    two = [row for row in payload["baseline_runs"] if row["id"] == "operator_2x2:op_pit_next_open"]
    if two:
        assert two[0]["pf"] == pytest.approx(0.9551)
        assert two[0]["failed"] is True


@pytest.mark.skipif(
    not all(_on_disk(source) for source in ("phase1_gate", "experiment_ledger", "dossier", "cycle3_audit")),
    reason="operator phase 1 gate and edge-discovery artifacts are absent",
)
def test_operator_artifacts_keep_recorded_values() -> None:
    payload = assemble_research_foundations(audience=AUDIENCE_OPERATOR, skill_dir=SKILL_DIR)
    assert payload["phase1_control_legacy"]["pf_mean"] == pytest.approx(1.089)
    assert payload["phase1_control_legacy"]["worst_era_pf"] == pytest.approx(0.903)
    cdur = [row for row in payload["hypotheses"] if row["id"] == "C_dur_8_12"]
    assert cdur
    assert cdur[0]["examined_mean_excess_spy"] < 0
    assert payload["quarantined_alpha_audit"]["strongest_candidate"] is None
