"""Omega II research artifact governance."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import artifact_registry as reg
from webapp.backtest_hub import (
    campaign_by_family,
    compact_hub_payload,
    compact_leaderboard_for_hub,
    previous_summary_map,
    related_evidence_cards,
    result_metrics_summary,
    sample_split_disclosure,
)
from webapp.backtest_leaderboard import leaderboard_item_from_parts, rank_backtests
from webapp.backtest_outcomes import build_run_briefing

SKILL_DIR = Path(__file__).resolve().parents[1]


def _write(path: Path, payload: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _same_close_trades(n: int = 5) -> list[dict]:
    return [
        {"ticker": f"T{i}", "entry_date": "2022-01-03T00:00:00", "entry_price": 100.0 + i, "entry_price_ref": 100.0 + i}
        for i in range(n)
    ]


def _spec(**extra: object) -> dict:
    return {
        "schema_version": 1,
        "theory_name": "wknd w1 nasdaq100 weekly_vcp 2y",
        "universe_mode": "watchlist",
        "universe_preset": "nasdaq100",
        "strategy_ids": ["weekly_vcp"],
        "start_date": "2024-01-01",
        "end_date": "2026-01-01",
        **extra,
    }


def _result(**extra: object) -> dict:
    return {
        "start_date": "2024-01-01",
        "end_date": "2026-01-01",
        "total_trades": 120,
        "profit_factor_net": 1.4,
        "max_drawdown_net_pct": -8.0,
        "total_return_net_pct": 10.0,
        **extra,
    }


def _board_item(run_id: str, result: dict, **spec: object) -> dict:
    return leaderboard_item_from_parts(
        run_id=run_id, status="success", spec=_spec(**spec), summary=result_metrics_summary(result)
    )


def _era(name: str, trades: int = 5, pf: float = 1.3) -> dict:
    return {
        "era": name,
        "start": "2022-01-01",
        "end": "2023-12-31",
        "total_trades": trades,
        "profit_factor_net": pf,
        "universe_size": 2,
    }


@pytest.fixture
def root(tmp_path: Path) -> Path:
    art = tmp_path / "validation_artifacts"
    eras = [_era("bear_rates"), _era("late_bull"), _era("crash_recovery")]
    _write(
        art / f"{reg.MULTI_ERA_PREFIX}book_a.json",
        {"run_id": "book_a", "schwab_only": True, "results": eras, "failed_eras": []},
    )
    for era in eras:
        chunk_dir = art / "multi_era_chunks" / "book_a" / era["era"]
        _write(chunk_dir / "chunk_0001.json", {"era": era["era"], "chunk_size": 2, "trades": _same_close_trades()})
        _write(chunk_dir / "chunk_0001_tickers.json", ["AAA", "BBB"])
    _write(art / f"{reg.MULTI_ERA_PREFIX}book_b.json", {"run_id": "book_b", "results": eras, "failed_eras": []})
    _write(
        art / "phase2_edge_audit.json",
        {
            "generated_at": "2026-07-01",
            "aligned_eras": [e["era"] for e in eras],
            "bare": {"run_id": "book_a", "n_total": 15, "pf_mean": 1.3, "worst_era_pf": 1.3},
            "control": {"run_id": "book_a", "n_total": 15},
        },
    )
    _write(art / "cf_stale.json", {"run_id": "book_a", "n_trades": 7, "pf_mean": 1.1})
    _write(
        tmp_path / "phase1_progress_signal_gate.json",
        {
            "finished_at": "2026-06-17",
            "ranking": [
                {"config_id": "control_legacy", "pf_mean_treatment": 1.089, "worst_era_pf_treatment": 0.903},
                {"config_id": "other", "pf_mean_treatment": 1.5, "worst_era_pf_treatment": 1.1},
            ],
            "unranked_insufficient_sample": [{"config_id": "empty", "pf_mean_treatment": None}],
        },
    )
    _write(
        tmp_path / "signal_edge_ledger.json",
        {
            "books": [
                {
                    "role": "bare",
                    "source": "validation_artifacts/phase2_edge_audit.json",
                    "generated_at": "2026-07-01",
                    "run_id": "book_a",
                    "n_trades": 15,
                    "pf_mean": 1.3,
                    "worst_era_pf": 1.3,
                }
            ]
        },
    )
    _write(
        tmp_path / "research" / "out" / "three_minds.json",
        {
            "universe": "sp1500",
            "universe_scope": "point-in-time S&P index members",
            "variants": {
                "three_minds": {"spec": {"rs_min": 80}, "development": {"n_closed": 50, "profit_factor": 1.2}}
            },
        },
    )
    db = tmp_path / "webapp" / "webapp.db"
    db.parent.mkdir(parents=True)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE backtest_runs (id TEXT, status TEXT, spec_json TEXT, result_json TEXT, created_at TEXT)")
    rows = [
        ("r1", _result(total_trades=5, trades_sample=_same_close_trades())),
        ("r2", _result(profit_factor_net=3.0)),
    ]
    for rid, result in rows:
        con.execute(
            "INSERT INTO backtest_runs VALUES (?, 'success', ?, ?, '2026-09-01')",
            (rid, json.dumps(json.dumps(_spec())), json.dumps(json.dumps(result))),
        )
    con.commit()
    con.close()
    return tmp_path


def _by_loc(registry: dict, needle: str) -> dict:
    return next(a for a in registry["artifacts"].values() if any(needle in loc for loc in a["locations"]))


def test_clock_classes_follow_recorded_metadata() -> None:
    covering = [{"ticker": f"T{i}"} for i in range(120)]

    def cls(**kw: object) -> str:
        return reg.clock_class(reg.resolve_clock(_result(trades=covering, **kw)))

    assert cls(execution_clock="next_open_pending", entry_fill="next_open") == "verified_next_open_pending"
    assert cls(execution_clock="same_close") == "verified_same_close"
    assert cls(entry_fill="next_open") == "legacy_next_open"
    assert cls(entry_fill="same_close") == "verified_same_close"
    assert cls() == "clock_unstamped"
    assert cls(execution_clock="next_open_pending", entry_fill="same_close") == "methodology_unknown"
    assert cls(diagnostics={"execution_clock": "next_open_pending"}) == "verified_next_open_pending"


def test_clock_is_never_inferred_from_results_or_age() -> None:
    for pf, when in ((0.2, "2020-01-01"), (9.0, "2026-12-28")):
        entry = reg.classify_artifact(
            _result(profit_factor_net=pf, generated_at=when), kind="backtest_file", engine="dashboard_replay"
        )
        assert entry["class"] == "clock_unstamped"
        assert entry["execution_clock"]["clock"] == "unknown"


def test_trade_fill_evidence_reconstructs_clock() -> None:
    clock = reg.resolve_clock(_result(total_trades=5, trades_sample=_same_close_trades()))
    assert clock["clock"] == "same_close" and clock["basis"] == "trade_fill_evidence"
    assert reg.resolve_clock(_result(total_trades=2, trades_sample=_same_close_trades(2)))["clock"] == "unknown"
    mixed = _same_close_trades() + [{"entry_price": 90.0, "entry_price_ref": 100.0}]
    assert reg.resolve_clock(_result(total_trades=6, trades_sample=mixed))["clock"] == "unknown"
    opens = [
        {
            "entry_date": "2022-01-04",
            "entry_price": 101.0,
            "entry_price_ref": 100.0,
            "ohlc_path": [{"date": "2022-01-04", "open": 101.0, "close": 103.0}],
        }
        for _ in range(4)
    ]
    assert reg.resolve_clock(_result(total_trades=4, trades_sample=opens))["clock"] == "legacy_next_open"
    assert reg.resolve_clock(_result(trades_sample=_same_close_trades()))["basis"] == "truncated_sample"


def test_registry_covers_every_source_and_leaves_originals(root: Path) -> None:
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    registry = reg.build_registry(root)
    reg.write_registry(registry, root)
    assert all(p.read_bytes() == raw for p, raw in before.items())
    assert set(registry["counts_by_class"]) == set(reg.CLASSES)
    assert {"dashboard", "validation_artifacts", "phase1_gate", "ledger", "research_out"} <= set(
        registry["counts_by_source"]
    )
    for digest, entry in registry["artifacts"].items():
        assert digest == entry["content_hash"]
        for key in (
            "execution_clock",
            "universe_methodology",
            "effective_configuration",
            "strategy_version",
            "data_version",
            "known_limitations",
            "comparable_family",
            "ranking",
            "promotion_consideration",
        ):
            assert key in entry
        assert entry["promotion_consideration"]["promote"] is False
        assert reg.verify_original(root, entry)

    book = _by_loc(registry, "book_a.json")
    assert book["class"] == "verified_same_close"
    assert book["universe_methodology"]["methodology"] == "fixed_watchlist"
    assert _by_loc(registry, "book_b.json")["class"] == "clock_unstamped"
    assert _by_loc(registry, "signal_edge_ledger.json#bare")["execution_clock"]["basis"] == "inherited"
    stale = _by_loc(registry, "cf_stale.json")
    assert stale["class"] == "research_only" and stale["execution_clock"]["clock"] == "unknown"
    assert _by_loc(registry, "ranking/control_legacy")["execution_clock"]["basis"] == "documented"
    assert _by_loc(registry, "ranking/other")["class"] == "clock_unstamped"
    assert _by_loc(registry, "unranked_insufficient_sample/empty")["class"] == "research_only"
    assert _by_loc(registry, "three_minds.json#variants")["class"] == "research_only"
    assert _by_loc(registry, "backtest_runs/r1")["class"] == "verified_same_close"
    assert _by_loc(registry, "backtest_runs/r2")["class"] == "clock_unstamped"
    assert reg.load_index(root)["total"] == registry["total"]


def test_promotion_consideration_requires_stamped_pit_multi_era() -> None:
    payload = {
        "runner_contract": reg.MULTI_ERA_CONTRACT,
        "execution_clock": "next_open_pending",
        "entry_fill": "next_open",
        "universe_methodology": "pit_membership",
        "results": [_era(n, 50) for n in ("a", "b", "c")],
        "trades": [{"ticker": f"T{i}"} for i in range(150)],
    }
    entry = reg.classify_artifact(payload, kind="multi_era", engine="multi_era_replay")
    assert entry["ranking"]["eligible"] and entry["promotion_consideration"]["eligible"]
    assert entry["promotion_consideration"]["promote"] is False
    fixed = reg.classify_artifact(
        {**payload, "universe_methodology": "fixed_watchlist"}, kind="multi_era", engine="multi_era_replay"
    )
    assert not fixed["promotion_consideration"]["eligible"]


def test_stale_methodology_stamp_is_superseded() -> None:
    payload = _result(execution_clock="next_open_pending", methodology={"methodology_id": "old"})
    entry = reg.classify_artifact(
        payload, kind="dashboard_run", engine="dashboard_replay", current_methodology_id="new"
    )
    assert entry["class"] == "superseded" and not entry["ranking"]["eligible"]


@pytest.mark.parametrize(
    ("label", "second_pf"),
    (
        ("null", None),
        ("inf", float("inf")),
        ("str_inf", "inf"),
        ("invalid", "bad"),
    ),
)
def test_unmeasured_era_profit_factor_kinds_are_not_averaged(label: str, second_pf: object) -> None:
    metrics = reg._metrics(
        {
            "results": [
                {"era": "a", "profit_factor_net": 1.3, "total_trades": 100},
                {"era": "b", "profit_factor_net": second_pf, "total_trades": 100},
            ]
        }
    )
    assert metrics["pf_mean"] is None, label
    assert metrics["worst_era_pf"] is None, label
    assert metrics["unmeasured_eras"] == 1, label


def test_no_loss_era_stored_as_null_is_unmeasured() -> None:
    metrics = reg._metrics(
        {
            "results": [
                {"era": "a", "profit_factor_net": None, "total_trades": 40, "wins": 40, "losses": 0},
            ]
        }
    )
    assert metrics["pf_mean"] is None
    assert metrics["worst_era_pf"] is None
    assert metrics["unmeasured_eras"] == 1


def test_zero_trade_era_is_empty_not_a_profit_factor() -> None:
    metrics = reg._metrics(
        {
            "results": [
                {"era": "a", "profit_factor_net": 1.3, "total_trades": 0},
                {"era": "b", "profit_factor_net": 1.1, "total_trades": 80},
            ]
        }
    )
    assert metrics["empty_eras"] == 1
    assert metrics["pf_mean"] == 1.1
    payload = {
        "runner_contract": reg.MULTI_ERA_CONTRACT,
        "execution_clock": "next_open_pending",
        "entry_fill": "next_open",
        "universe_methodology": "pit_membership",
        "results": [
            {"era": "a", "profit_factor_net": 1.3, "total_trades": 0},
            {"era": "b", "profit_factor_net": 1.1, "total_trades": 80},
            {"era": "c", "profit_factor_net": 1.2, "total_trades": 80},
        ],
        "trades": [{"ticker": f"T{i}"} for i in range(160)],
    }
    entry = reg.classify_artifact(payload, kind="multi_era", engine="multi_era_replay")
    assert entry["promotion_consideration"]["eligible"] is False
    assert "empty eras" in entry["promotion_consideration"]["blockers"]


def test_valid_mixed_eras_keep_measured_mean_and_worst() -> None:
    metrics = reg._metrics(
        {
            "results": [
                {"era": "a", "profit_factor_net": 1.3, "total_trades": 100},
                {"era": "b", "profit_factor_net": 1.1, "total_trades": 80},
            ]
        }
    )
    assert metrics["pf_mean"] == 1.2
    assert metrics["worst_era_pf"] == 1.1
    assert "unmeasured_eras" not in metrics
    assert "empty_eras" not in metrics


def test_unmeasured_era_profit_factor_is_not_averaged() -> None:
    metrics = reg._metrics(
        {
            "results": [
                {"era": "a", "profit_factor_net": 1.3, "total_trades": 100},
                {"era": "b", "profit_factor_net": None, "total_trades": 100},
            ]
        }
    )
    assert metrics["pf_mean"] is None
    assert metrics["worst_era_pf"] is None
    assert metrics["unmeasured_eras"] == 1
    payload = {
        "runner_contract": reg.MULTI_ERA_CONTRACT,
        "execution_clock": "next_open_pending",
        "entry_fill": "next_open",
        "universe_methodology": "pit_membership",
        "results": [
            {"era": "a", "profit_factor_net": 1.3, "total_trades": 50},
            {"era": "b", "profit_factor_net": None, "total_trades": 50},
            {"era": "c", "profit_factor_net": 1.1, "total_trades": 50},
        ],
        "trades": [{"ticker": f"T{i}"} for i in range(150)],
    }
    entry = reg.classify_artifact(payload, kind="multi_era", engine="multi_era_replay")
    assert entry["promotion_consideration"]["eligible"] is False
    assert "unmeasured eras" in entry["promotion_consideration"]["blockers"]


def test_config_never_stores_secrets() -> None:
    cfg = reg.effective_configuration({"env": {"API_KEY": "x", "HOLD_DAYS": "40"}})
    assert cfg["values"]["env"] == {"HOLD_DAYS": "40"}


def test_revalidation_plans_and_writes_to_a_new_location(root: Path) -> None:
    registry = reg.build_registry(root)
    entry = _by_loc(registry, "backtest_runs/r1")
    plan = reg.plan_revalidation(root, entry, stamp="t0")
    assert plan["status"] == "planned" and not Path(plan["output_dir"]).exists()
    assert plan["target_execution_clock"] == "next_open_pending"
    manifest = reg.execute_revalidation(
        root,
        entry,
        plan,
        runner=lambda _p: _result(
            execution_clock="next_open_pending",
            entry_fill="next_open",
            trades=[{"ticker": f"T{i}"} for i in range(120)],
        ),
    )
    assert manifest["status"] == "completed" and manifest["original_unchanged"]
    with pytest.raises(FileExistsError):
        reg.execute_revalidation(root, entry, plan, runner=lambda _p: {})
    rebuilt = reg.build_registry(root)
    assert rebuilt["artifacts"][entry["content_hash"]]["class"] == "superseded"
    assert rebuilt["artifacts"][manifest["result_hash"]]["class"] == "verified_next_open_pending"


def test_revalidation_rejects_unstamped_output_and_unsafe_targets(root: Path) -> None:
    registry = reg.build_registry(root)
    entry = _by_loc(registry, "book_a.json")
    plan = reg.plan_revalidation(root, entry, stamp="t1")
    assert "--output-dir" in plan["command"] and plan["env_overrides"]["BACKTEST_ENTRY_FILL"] == "next_open"
    manifest = reg.execute_revalidation(root, entry, plan, runner=lambda _p: {"results": []})
    assert manifest["status"] == "failed"
    with pytest.raises(ValueError):
        reg.plan_revalidation(root, entry, output_root=root / "validation_artifacts")
    with pytest.raises(ValueError):
        reg.plan_revalidation(root, _by_loc(registry, "cf_stale.json"))
    with pytest.raises(ValueError):
        reg.write_registry(registry, root, root / "signal_edge_ledger.json")


def test_aggregation_never_pools_families() -> None:
    a = {"family": "f1", "aggregable": True, "profit_factor_net": 1.0}
    b = {"family": "f2", "aggregable": True, "profit_factor_net": 2.0}
    mixed = reg.aggregate_by_family([a, b])
    assert mixed["pooled_mean_pf"] is None and mixed["status"] == "mixed_methodology"
    assert [f["mean_pf"] for f in mixed["families"]] == [1.0, 2.0]
    assert reg.aggregate_by_family([a, a])["pooled_mean_pf"] == 1.0
    unverified = reg.aggregate_by_family([{**a, "aggregable": False}])
    assert unverified["families"][0]["mean_pf"] is None


def test_leaderboard_scopes_clusters_and_robustness_to_family() -> None:
    pit = {"membership_filter_mode": "historical_membership_per_date"}
    live = {"membership_filter_mode": "named_universe_live_constituents"}
    pending = {"execution_clock": "next_open_pending", "entry_fill": "next_open"}
    board = rank_backtests(
        [
            _board_item("pit", _result(**pending, data_integrity=pit)),
            _board_item("live", _result(**pending, data_integrity=live, profit_factor_net=0.8)),
            _board_item(
                "live-sp", _result(**pending, data_integrity=live), universe_preset="sp500", theory_name="manual"
            ),
        ]
    )
    rows = {r["id"]: r for r in board["qualified"]}
    assert set(rows) == {"pit", "live", "live-sp"}
    assert rows["pit"]["variant_count"] == 1
    assert rows["pit"]["robustness_universes"] == ["nasdaq100"]
    assert rows["pit"]["robustness_pf_min"] == 1.4
    assert rows["live"]["robustness_universes"] == ["nasdaq100", "sp500"]
    assert rows["pit"]["rank"] == 1
    assert board["families"]["mixed"] and board["families"]["pooled_mean_pf"] is None


def test_legacy_rows_are_unranked_and_unverified_rows_are_not_pooled() -> None:
    board = rank_backtests([_board_item("u1", _result()), _board_item("u2", _result(profit_factor_net=2.0))])
    row = board["legacy"][0]
    assert "rank" not in row and "cluster_pf_min" not in row
    assert row["robustness_pf_min"] is None
    assert row["artifact_class"] == "clock_unstamped"


def test_horizon_siblings_stay_in_family() -> None:
    pending = _board_item("p2", _result(execution_clock="next_open_pending"))
    other = _board_item("s5", _result(execution_clock="same_close"), start_date="2021-01-01")
    board = rank_backtests([pending, other])
    actions = {a["years"]: a for a in board["qualified"][0]["horizon_actions"]}
    assert actions[5]["existing_run_id"] is None


def test_previous_comparison_requires_same_verified_family() -> None:
    pending = _result(execution_clock="next_open_pending")
    same = _result(execution_clock="same_close")
    blocked = build_run_briefing(pending, result_metrics_summary(same))["vs_previous"]
    assert blocked["comparable"] is False and blocked["pf_delta"] is None
    unknown = build_run_briefing(_result(), result_metrics_summary(_result()))["vs_previous"]
    assert unknown["comparable"] is False
    ok = build_run_briefing(pending, result_metrics_summary({**pending, "profit_factor_net": 1.0}))["vs_previous"]
    assert ok["comparable"] is True and ok["pf_delta"] == pytest.approx(0.4)

    from datetime import datetime

    rows = [
        SimpleNamespace(id=i, status="success", created_at=datetime(2026, 1, i), result_json=json.dumps(r))
        for i, r in ((1, pending), (2, same), (3, pending))
    ]
    prev = previous_summary_map(rows, parse_result=json.loads)
    assert "2" not in prev and prev["3"]["execution_clock"] == "next_open_pending"


def test_hub_campaign_and_compact_payload_carry_families(root: Path) -> None:
    runs = [
        _board_item("a", _result(execution_clock="next_open_pending")),
        _board_item("b", _result(execution_clock="same_close")),
    ]
    campaign = campaign_by_family(runs)
    assert campaign["mixed"] and campaign["pooled_mean_pf"] is None
    board = compact_leaderboard_for_hub(rank_backtests(runs))
    assert len(board["family_index"]) == 2
    assert board["qualified"][0]["fam"] != board["legacy"][0]["fam"]
    hub = compact_hub_payload({"runs": runs, "leaderboard": rank_backtests(runs), "related": []})
    assert len(hub["family_index"]) == 2 and "fam" in hub["runs"][0]["result_summary"]
    assert sample_split_disclosure(_result())["entry_fill"] == "unknown"

    reg.write_registry(reg.build_registry(root), root)
    phase2 = next(c for c in related_evidence_cards(root) if c["kind"] == "phase2")
    assert phase2["artifact_class"] == "verified_same_close"


def test_hub_js_summarizes_campaign_per_family() -> None:
    js = (SKILL_DIR / "webapp" / "static" / "panels" / "backtestHub.js").read_text(encoding="utf-8")
    assert "camp.families" in js
    assert "camp.meanPf" not in js and "camp.pfs" not in js and "stats.buckets" not in js
    assert "renderBacktestRunCompare(sameFamilyRuns(_monitorRuns" in js


def _study_trial(run_id: str, role: str, result: dict, **extra: object) -> dict:
    spec = {k: v for k, v in _spec().items() if k != "theory_name"}
    return {"run_id": run_id, "role": role, "status": "success", "spec": spec, "result": result, **extra}


def test_study_only_combines_one_verified_methodology() -> None:
    from core.backtest_study import propose_next

    pending = {"execution_clock": "next_open_pending"}
    anchor = _study_trial("a", "anchor", _result(**pending, profit_factor_net=1.1))
    study = {"anchor_spec": anchor["spec"], "budget": 12}
    screen = _study_trial("b", "screen", _result(**pending, profit_factor_net=1.0), family="stage2")
    ok = propose_next(study, [anchor, screen])
    assert ok["action"] == "queue"
    assert ok["methodology"]["class"] == "verified_next_open_pending"
    effect = next(e for e in ok["factor_effects"] if e["family"] == "stage2")
    assert effect["methodology_class"] == "verified_next_open_pending"
    assert "verified_next_open_pending" in effect["note"]

    other = _study_trial("c", "screen", _result(execution_clock="same_close", profit_factor_net=2.0), family="vcp")
    mixed = propose_next(study, [anchor, screen, other])
    assert mixed["action"] == "stop" and mixed["spec"] is None
    assert mixed["dead_directions"] == []
    assert all(e["best_utility_delta"] is None for e in mixed["factor_effects"])

    legacy = propose_next(study, [_study_trial("a", "anchor", _result())])
    assert legacy["action"] == "stop"
    assert legacy["methodology"]["class"] == "clock_unstamped"


def test_study_widen_to_another_universe_methodology_scopes_effects() -> None:
    from core.backtest_study import propose_next

    live = {"membership_filter_mode": "named_universe_live_constituents"}
    pit = {"membership_filter_mode": "historical_membership_per_date"}
    anchor = _study_trial(
        "a", "anchor", _result(execution_clock="next_open_pending", total_trades=10, data_integrity=live)
    )
    wide_spec = {**anchor["spec"], "universe_preset": "sp1500"}
    wide = {
        **_study_trial("w", "widen", _result(execution_clock="next_open_pending", data_integrity=pit)),
        "spec": wide_spec,
    }
    proposal = propose_next({"anchor_spec": anchor["spec"], "budget": 12}, [anchor, wide])
    assert proposal["action"] == "queue"
    assert "pit_membership" in proposal["methodology"]["family"]


def test_decision_dashboard_labels_and_scopes_stored_figures(root: Path) -> None:
    from webapp import decision_dashboard_service as dds

    art = root / "validation_artifacts"
    _write(
        art / "signal_stack_counterfactual_book_a.json",
        {
            "run_id": "book_a",
            "exit_replayed_trades": 15,
            "scenarios": {
                "exit_grace_breakout_buffer_0.010": {"pf_mean": 1.3, "worst_era_pf": 1.1},
                "other": {"pf_mean": 2.0, "worst_era_pf": 1.5, "execution_clock": "next_open_pending"},
            },
        },
    )
    _write(art / "early_stopout_cohorts_book_a.json", {"run_id": "book_a", "baseline": {"n": 3, "pf": 1.0}})
    _write(
        art / "latest_ablation_report.json",
        {
            "execution_clock": "same_close",
            "leaderboard": [
                {"variant_id": "x", "pass": True, "execution_clock": "next_open_pending"},
                {"variant_id": "y", "pass": False},
            ],
        },
    )
    reg.write_registry(reg.build_registry(root), root)
    edge = dds.signal_edge_validation_status(root, run_id="book_a")
    stack = edge["signal_stack_counterfactual"]
    assert stack["methodology"]["class"] == "research_only"
    assert stack["methodology"]["clock_class"] == "verified_same_close"
    assert [s["key"] for s in stack["scenarios"]] == ["exit_grace_breakout_buffer_0.010"]
    assert stack["withheld_scenarios"] == 1
    assert "early_stopout_cohorts" in edge["methodology"]["mismatched_sources"]

    ablation = dds.latest_ablation_status(root)
    assert ablation["methodology"]["clock_class"] == "verified_same_close"
    assert ablation["best"]["variant_id"] == "y" and ablation["withheld_variants"] == 1
    assert ablation["summary"]["variant_count"] == 1
