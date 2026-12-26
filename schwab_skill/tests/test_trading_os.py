"""TradingBot OS: bar, folders, migration dry-run, replay, loop smoke, Discord cards."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.trading_os.bar import load_bar, score_run
from core.trading_os.discord_os import build_os_embed, should_alert
from core.trading_os.metrics import metrics_from_trades
from core.trading_os.migrate import migrate
from core.trading_os.paths import run_folder
from core.trading_os.purge import expire_purged, purge_below_bar
from core.trading_os.record import record_finished_run, restore_run
from core.trading_os.sam_replay import SamReplaySpec, replay_universe, synthetic_bars
from core.trading_os.summary import build_summary
from webapp.db import Base
from webapp.models import OsStrategyRun, User


@pytest.fixture
def db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OS_STRATEGIES_DIR", str(tmp_path / "strategies"))
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    session.add(User(id="local", email=None, auth_provider="local_dashboard"))
    session.commit()
    yield session
    session.close()


def test_bar_defaults_match_sam_rules() -> None:
    bar = load_bar()
    assert bar["max_drawdown_pct"] == 30.0
    assert bar["book_slots"] == 5
    assert bar["entry_breakout_weight"] == 0.5
    assert bar["max_risk_wide_gap_pct"] == 2.0
    assert bar["purge_retention_days"] == 14
    assert bar["keep_within_best_pct"] == 10.0
    assert bar["keep_metric"] == "avg_r"
    assert bar["live_min_trades"] == 100
    assert bar["live_min_avg_r"] == 0.30
    assert bar["book_slots"] == 5
    assert bar["max_risk_wide_gap_pct"] == 2.0


def test_score_run_fails_closed_on_missing_metrics() -> None:
    score = score_run({}, config={}, provenance={})
    assert score["passed"] is False
    assert score["reasons"]


def test_score_run_passes_when_bar_clears() -> None:
    metrics = {
        "n_trades": 40,
        "win_rate_pct": 50.0,
        "expectancy_pct": 1.2,
        "avg_r": 0.40,
        "profit_factor": 1.4,
        "max_drawdown_pct": 12.0,
        "bootstrap_p95_drawdown_pct": 14.0,
        "book_slots": 5,
    }
    config = {
        "book_slots": 5,
        "equal_weight": True,
        "entry_breakout_weight": 0.5,
        "entry_retest_weight": 0.5,
        "max_risk_wide_gap_pct": 2.0,
        "start": "2020-01-01",
        "end": "2024-01-01",
    }
    provenance = {"code_version": "abc123", "data_start": "2020-01-01", "data_end": "2024-01-01"}
    first = score_run(metrics, config=config, provenance=provenance)
    assert first["passed"] is False
    assert first["safety_ok"] is True
    score = score_run(metrics, config=config, provenance=provenance, best_score=0.40)
    assert score["passed"] is True
    assert score["drawdown_ok"] is True
    assert score["safety_ok"] is True


def test_drawdown_floor_never_kept_even_if_expectancy_is_best() -> None:
    metrics = {
        "n_trades": 40,
        "win_rate_pct": 60.0,
        "expectancy_pct": 9.0,
        "avg_r": 1.2,
        "profit_factor": 2.0,
        "max_drawdown_pct": 31.0,
        "bootstrap_p95_drawdown_pct": 20.0,
        "book_slots": 5,
    }
    config = {
        "book_slots": 5,
        "equal_weight": True,
        "entry_breakout_weight": 0.5,
        "entry_retest_weight": 0.5,
        "max_risk_wide_gap_pct": 2.0,
        "start": "2020-01-01",
        "end": "2024-01-01",
    }
    provenance = {"code_version": "abc123", "data_start": "2020-01-01", "data_end": "2024-01-01"}
    score = score_run(metrics, config=config, provenance=provenance, best_expectancy=9.0)
    assert score["passed"] is False
    assert score["drawdown_ok"] is False


def test_relative_keep_uses_expectancy_within_ten_percent() -> None:
    metrics = {
        "n_trades": 40,
        "win_rate_pct": 50.0,
        "expectancy_pct": 0.89,
        "avg_r": 0.89,
        "profit_factor": 1.4,
        "max_drawdown_pct": 12.0,
        "bootstrap_p95_drawdown_pct": 13.0,
        "book_slots": 5,
    }
    config = {
        "book_slots": 5,
        "equal_weight": True,
        "entry_breakout_weight": 0.5,
        "entry_retest_weight": 0.5,
        "max_risk_wide_gap_pct": 2.0,
        "start": "2020-01-01",
        "end": "2024-01-01",
    }
    provenance = {"code_version": "abc123", "data_start": "2020-01-01", "data_end": "2024-01-01"}
    behind = score_run(metrics, config=config, provenance=provenance, best_score=1.0)
    assert behind["passed"] is False
    metrics["avg_r"] = 0.90
    close = score_run(metrics, config=config, provenance=provenance, best_score=1.0)
    assert close["passed"] is True


def test_folder_layout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OS_STRATEGIES_DIR", str(tmp_path / "strategies"))
    folder = run_folder("sam_breakout_retest", "2026-12-26", "abc123")
    assert folder.as_posix().endswith("strategies/sam_breakout_retest/2026-12-26_abc123")


def test_record_writes_folder_and_catalog(db, tmp_path: Path) -> None:
    trades = [{"ticker": "ICE", "return_pct": 2.0}, {"ticker": "COIN", "return_pct": -1.0}]
    equity = [{"date": "2024-01-02", "equity": 100000}, {"date": "2024-01-03", "equity": 101000}]
    config = {
        "book_slots": 5,
        "equal_weight": True,
        "entry_breakout_weight": 0.5,
        "entry_retest_weight": 0.5,
        "max_risk_wide_gap_pct": 2.0,
        "start": "2020-01-01",
        "end": "2024-06-01",
    }
    recorded = record_finished_run(
        db,
        strategy="sam_breakout_retest",
        config=config,
        trades=trades,
        equity_curve=equity,
        data_start="2020-01-01",
        data_end="2024-06-01",
        source="test",
        skill_dir=tmp_path,
        run_id="testrun0001",
        run_date="2026-12-26",
        alert=False,
        metrics={
            "n_trades": 40,
            "win_rate_pct": 55.0,
            "expectancy_pct": 0.8,
            "avg_r": 0.30,
            "profit_factor": 1.5,
            "max_drawdown_pct": 10.0,
            "bootstrap_p95_drawdown_pct": 12.0,
            "book_slots": 5,
        },
    )
    folder = Path(recorded["folder"])
    assert (folder / "config.json").is_file()
    assert (folder / "metrics.json").is_file()
    assert (folder / "trades.csv").is_file()
    assert (folder / "equity.csv").is_file()
    row = db.get(OsStrategyRun, "testrun0001")
    assert row is not None
    assert row.provenance_json.get("code_version")


def test_migration_dry_run_does_not_write(db, tmp_path: Path) -> None:
    skill = tmp_path / "skill"
    skill.mkdir()
    artifact = skill / "validation_artifacts"
    artifact.mkdir()
    payload = {
        "strategy": "legacy_csv_book",
        "win_rate": 40,
        "profit_factor": 1.1,
        "trades": [{"ticker": "NET", "return_pct": 1.0}],
        "equity_curve": [{"date": "2024-01-01", "equity": 100}, {"date": "2024-02-01", "equity": 101}],
        "start": "2024-01-01",
        "end": "2024-02-01",
    }
    (artifact / "old_backtest.json").write_text(json.dumps(payload), encoding="utf-8")
    (skill / "os_bar.json").write_text('{"max_drawdown_pct": 30}', encoding="utf-8")
    result = migrate(db, skill_dir=skill, dry_run=True, include_dashboard_db=False)
    assert result["dry_run"] is True
    assert result["found"] >= 1
    assert all("os_bar.json" not in str(item.get("path")) for item in result["planned"])
    assert result["written"] == []
    assert db.query(OsStrategyRun).count() == 0


def test_migration_apply_and_purge_restore(db, tmp_path: Path) -> None:
    skill = tmp_path / "skill"
    skill.mkdir()
    artifact = skill / "validation_artifacts"
    artifact.mkdir()
    payload = {
        "strategy": "legacy_csv_book",
        "trades": [{"ticker": "NET", "return_pct": -5.0}],
        "equity_curve": [{"date": "2024-01-01", "equity": 100}, {"date": "2024-02-01", "equity": 90}],
        "start": "2024-01-01",
        "end": "2024-02-01",
        "win_rate": 0,
        "profit_factor": 0.2,
        "max_drawdown_pct": 40,
        "n_trades": 1,
    }
    (artifact / "weak_backtest.json").write_text(json.dumps(payload), encoding="utf-8")
    applied = migrate(db, skill_dir=skill, dry_run=False, include_dashboard_db=False)
    assert applied["written"]
    run_id = applied["written"][0]
    row = db.get(OsStrategyRun, run_id)
    assert row is not None
    if row.status != "purged":
        dry = purge_below_bar(db, dry_run=True, skill_dir=skill)
        assert run_id in dry["planned"]
        moved = purge_below_bar(db, dry_run=False, skill_dir=skill)
        assert run_id in moved["moved"]
        row = db.get(OsStrategyRun, run_id)
    assert row is not None and row.status == "purged"
    restored = restore_run(db, run_id, skill_dir=skill)
    assert restored["id"] == run_id
    assert restored["status"] != "purged"


def test_relative_keep_purges_runs_behind_the_best(db, tmp_path: Path) -> None:
    config = {
        "book_slots": 5,
        "equal_weight": True,
        "entry_breakout_weight": 0.5,
        "entry_retest_weight": 0.5,
        "max_risk_wide_gap_pct": 2.0,
        "start": "2020-01-01",
        "end": "2024-06-01",
    }
    equity = [{"date": "2020-01-02", "equity": 100000}, {"date": "2024-06-01", "equity": 110000}]

    def _record(run_id: str, expectancy: float) -> None:
        record_finished_run(
            db,
            strategy="sam_breakout_retest",
            config=config,
            trades=[{"ticker": "ICE", "return_pct": expectancy}],
            equity_curve=equity,
            data_start="2020-01-01",
            data_end="2024-06-01",
            source="test",
            skill_dir=tmp_path,
            run_id=run_id,
            run_date="2026-12-26",
            alert=False,
            metrics={
                "n_trades": 40,
                "win_rate_pct": 55.0,
                "expectancy_pct": expectancy,
                "avg_r": expectancy,
                "profit_factor": 1.5,
                "max_drawdown_pct": 10.0,
                "bootstrap_p95_drawdown_pct": 12.0,
                "book_slots": 5,
            },
        )

    _record("best00000001", 2.0)
    _record("close0000002", 1.85)
    _record("behind000003", 1.50)
    best = db.get(OsStrategyRun, "best00000001")
    close = db.get(OsStrategyRun, "close0000002")
    behind = db.get(OsStrategyRun, "behind000003")
    assert best is not None and best.status == "kept"
    assert close is not None and close.status == "kept"
    assert behind is not None and behind.status == "purged"
    assert best.metrics_json.get("ready_for_small_live") is False


def test_replay_produces_trades_and_equity() -> None:
    bars = {"AAA": synthetic_bars("AAA"), "BBB": synthetic_bars("BBB", seed=9)}
    result = replay_universe(bars, SamReplaySpec())
    assert result["equity_curve"]
    metrics = metrics_from_trades(result["trades"], result["equity_curve"], book_slots=5)
    assert metrics["n_trades"] >= 1
    assert metrics["max_drawdown_pct"] is not None
    summary = build_summary(
        strategy="sam_breakout_retest",
        metrics=metrics,
        score={"passed": False, "reasons": ["demo"], "drawdown_limit_pct": 30, "drawdown_ok": True},
        config=SamReplaySpec().to_config(),
    )
    assert summary["promote"] is False
    assert summary["next_step"]


def test_discord_cards_are_short_and_selective() -> None:
    assert should_alert("pass") is True
    assert should_alert("fail") is False
    assert should_alert("crash") is True
    embed = build_os_embed(
        "pass",
        {
            "strategy": "sam_breakout_retest",
            "run_id": "abc",
            "win_rate_pct": 51.2,
            "expectancy_pct": 0.8,
            "max_drawdown_pct": 11.0,
            "drawdown_limit_pct": 30,
            "next_step": "Re-check on a later window.",
        },
    )
    assert "webhook" not in json.dumps(embed).lower()
    assert len(embed["fields"]) <= 10
    assert any(field["name"] == "Why it matters" for field in embed["fields"])
    assert any(field["name"] == "Next" for field in embed["fields"])
    blob = json.dumps(embed)
    assert "DISCORD_WEBHOOK" not in blob


def test_loop_smoke_once(db, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OS_STRATEGIES_DIR", str(tmp_path / "strategies"))
    from core.trading_os.loop import run_loop

    Session = sessionmaker(bind=db.get_bind())
    result = run_loop(Session, skill_dir=tmp_path, smoke=True, once=True, idle_seconds=0)
    assert result["ok"] is True
    assert result["ran"] >= 1
    assert db.query(OsStrategyRun).count() >= 1


def test_seed_jobs_are_new_ideas_not_tweaks() -> None:
    from core.trading_os.ideas import seed_jobs

    jobs = seed_jobs()
    kinds = {job["spec"].get("idea_kind") for job in jobs}
    assert "legacy" in kinds
    assert "new" in kinds
    assert all(job["spec"].get("idea_kind") != "tune" for job in jobs)
    modes = {job["spec"].get("entry_mode") for job in jobs}
    assert "breakout_only" in modes
    assert "retest_only" in modes
    assert "sma10_pullback" in modes


def test_live_flag_needs_in_sample_and_out_of_sample() -> None:
    from core.trading_os.live_gate import evaluate_live

    trades = []
    for year in range(2012, 2020):
        for i in range(15):
            trades.append(
                {
                    "entry_date": f"{year}-03-01",
                    "exit_date": f"{year}-06-01",
                    "r_multiple": 0.70 if i < 10 else -0.15,
                }
            )
    for i in range(20):
        trades.append(
            {
                "entry_date": "2021-03-01",
                "exit_date": "2021-06-01",
                "r_multiple": 0.40 if i < 14 else -0.20,
            }
        )
    live = evaluate_live(trades)
    assert live["ready_for_small_live"] is True
    weak = evaluate_live(trades[:10])
    assert weak["ready_for_small_live"] is False


def test_event_strategy_is_not_forced_into_fifty_fifty() -> None:
    metrics = {
        "n_trades": 40,
        "avg_r": 0.4,
        "expectancy_pct": 1.0,
        "max_drawdown_pct": 10.0,
        "bootstrap_p95_drawdown_pct": 11.0,
    }
    config = {
        "strategy_kind": "event",
        "book_slots": 5,
        "entry_breakout_weight": 1.0,
        "entry_retest_weight": 0.0,
        "max_risk_wide_gap_pct": 2.0,
        "start": "2012-01-01",
        "end": "2024-01-01",
    }
    provenance = {"code_version": "abc", "data_start": "2012-01-01", "data_end": "2024-01-01"}
    bar = load_bar()
    bar["force_entry_split"] = True
    score = score_run(metrics, config=config, provenance=provenance, bar=bar, best_score=0.4)
    assert score["safety_ok"] is True


def test_expire_purged_dry_run(db) -> None:
    result = expire_purged(db, dry_run=True)
    assert result["dry_run"] is True
    assert result["deleted"] == []
