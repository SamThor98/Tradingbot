"""Missing values stay missing, and gates over eras fail closed on empty eras."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

# A blocked DLL raises ImportError, which importorskip re-raises by default since pytest 9.1.
pytest.importorskip("hypothesis", exc_type=ImportError)

from hypothesis import given
from hypothesis import strategies as st

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

import backtest  # noqa: E402
from core import artifact_registry  # noqa: E402
from core.alex_strategy import AlexParams, _summarize  # noqa: E402
from core.portfolio_position_groups import normalize_schwab_position  # noqa: E402
from scripts import compare_exit_grace_smoke as grace  # noqa: E402
from scripts import phase1_overlay_sweep as phase1  # noqa: E402
from scripts import phase2_edge_audit as audit  # noqa: E402
from scripts import run_alex_multi_era_backtest as alex_runner  # noqa: E402
from scripts import run_legacy_universe_sweep as legacy  # noqa: E402
from scripts import run_multi_era_backtest_schwab_only as runner  # noqa: E402
from scripts import validate_pf_robustness as robustness  # noqa: E402
from scripts._strategy_gates import PromotionGates, evaluate_promotion_gates  # noqa: E402
from scripts.phase2_common import Trade, load_trades  # noqa: E402
from tests.test_next_open_clock import _ohlc  # noqa: E402
from tests.test_omega2_properties import _limits, _replay, _simulate, money, prop, trade_lists  # noqa: E402
from tests.test_omega2_temporal import _art, _enable_forensic, replay  # noqa: E402,F401
from webapp._shared import build_portfolio_risk_analytics, build_portfolio_summary  # noqa: E402


def _era(name: str, trades: int, pf: float | None) -> dict[str, Any]:
    return {"era": name, "total_trades": trades, "profit_factor_net": pf}


def _eras(pfs: list[float], empty_pf: float | None) -> list[dict[str, Any]]:
    return [*(_era(f"e{i}", 100, pf) for i, pf in enumerate(pfs)), _era("empty", 0, empty_pf)]


_PFS = st.lists(money(1.3, 3.0), min_size=1, max_size=4)
_EMPTY_PF = st.sampled_from((None, 0.0))


# ---------------------------------------------------------------------------
# Empty eras and gates
# ---------------------------------------------------------------------------


def test_empty_multi_era_row_has_no_profit_factor() -> None:
    row = runner._aggregate_era(
        name="era", start_date="2020-01-01", end_date="2020-12-31", universe_size=1, chunk_payloads=[{"trades": []}]
    )
    assert row["total_trades"] == 0
    assert row["profit_factor_net"] is None
    assert row["sample_status"] == "empty"


def test_empty_alex_book_has_no_profit_factor() -> None:
    params = AlexParams()
    out = _summarize([], {}, params, params.starting_equity, params.starting_equity, [])
    assert out["profit_factor"] is None and out["profit_factor_net"] is None
    assert out["sample_status"] == "empty"


@prop(20)
@given(losses=st.lists(money(-0.3, -0.01), min_size=1, max_size=5))
def test_all_losing_alex_book_keeps_zero(losses) -> None:
    params = AlexParams()
    trades = [{"pnl": r * 1000.0, "net_return": r} for r in losses]
    out = _summarize(trades, {}, params, params.starting_equity, params.starting_equity, [])
    assert out["profit_factor"] == 0.0 and out["profit_factor_net"] == 0.0


@prop(30)
@given(pfs=_PFS, empty_pf=_EMPTY_PF)
def test_era_gates_fail_closed_on_an_empty_era(pfs, empty_pf) -> None:
    rows = _eras(pfs, empty_pf)
    gates = alex_runner._gate_summary(rows)
    assert gates["sample_status"] == "insufficient_sample"
    assert gates["pf_mean"] is None and gates["worst_era_pf"] is None
    assert not gates["clears_pf_120"] and not gates["clears_worst_era_100"]
    assert alex_runner._gate_summary(rows[:-1])["clears_pf_120"] is True

    by_era = {r["era"]: r for r in rows}
    summary = phase1._summarise_per_era(by_era, None)
    assert summary["passes_guardrails"] is False and summary["unmeasured_eras"] == ["empty"]
    smoke = grace._summarise(by_era, None)
    assert smoke["sample_status"] == "insufficient_sample" and smoke["pf_mean"] is None
    assert smoke["passes_guardrails"] is False
    assert artifact_registry._metrics({"results": rows})["empty_eras"] == 1


def test_legacy_sweep_marks_an_empty_era_insufficient(tmp_path: Path) -> None:
    path = tmp_path / "a.json"
    path.write_text(json.dumps({"results": _eras([1.5], None)}), encoding="utf-8")
    out = legacy._summarize_artifact(path)
    assert out["sample_status"] == "insufficient_sample" and out["pf_mean"] is None
    path.write_text(json.dumps({"results": [_era("a", 100, 1.5)]}), encoding="utf-8")
    assert legacy._summarize_artifact(path)["pf_mean"] == 1.5


def test_phase2_audit_halts_on_an_empty_era(tmp_path: Path) -> None:
    names = list(audit.ERA_BOUNDS)
    day = pd.Timestamp("2020-01-02")
    trades = [
        Trade(era=era, entry_date=day, exit_date=day, ret=r, net_ret=r, stop_pct=0.05)
        for era in names[:-1]
        for r in (0.2, -0.1)
    ]
    assert audit._verdict(audit._summarise("x", trades, names[:-1])) == "proceed"
    for era in names:
        (tmp_path / "x" / era).mkdir(parents=True)
        (tmp_path / "x" / era / "chunk_000.json").write_text('{"trades": []}', encoding="utf-8")
    ran = audit._ran_eras("x", tmp_path)
    summary = audit._summarise("x", trades, ran)
    assert summary.empty_eras == [names[-1]]
    assert audit._verdict(summary) == "halt_insufficient_data"


def test_pf_robustness_keeps_missing_pf_and_fails_closed(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(backtest, "run_backtest", lambda **_k: {"total_trades": 0, "profit_factor_net": None})
    window = robustness._run_window("w", ["AAA"], "2020-01-01")
    assert window["profit_factor_net"] is None
    champion = robustness._run_profile("champion", fast_smoke=True)
    rows = [*robustness._run_profile("challenger", fast_smoke=True)["windows"][:2], window]
    challenger = {"name": "challenger", "windows": rows, "aggregates": robustness._aggregate(rows)}
    assert challenger["aggregates"]["pf_net_mean"] is None
    assert challenger["aggregates"]["oos_pf_net"] is None
    gates = PromotionGates()
    for left, right in ((champion, challenger), (challenger, champion)):
        result = evaluate_promotion_gates(left, right, gates=gates)
        assert result.passed is False
        assert any(r.startswith("pf_unavailable:") for r in result.reasons)
        robustness._write_markdown(
            tmp_path / "r.md", left, right, result.comparison, gates.as_dict(), result.reasons, False, result.per_era
        )


# ---------------------------------------------------------------------------
# Missing values
# ---------------------------------------------------------------------------


@prop(30)
@given(trades=trade_lists(max_size=4))
def test_missing_trade_returns_are_not_zero(trades) -> None:
    missing = {**trades[0], "ticker": "GAP", "net_return": None}
    assert _simulate([*trades, missing]) == _simulate(trades)
    for augmented in (False, True):
        assert runner._project_trades([missing], augmented)[0]["net_return"] is None
    row = runner._aggregate_era(
        name="era",
        start_date="2024-01-01",
        end_date="2024-12-31",
        universe_size=1,
        chunk_payloads=[{"trades": [*trades, missing]}],
    )
    assert row["total_trades"] == len(trades)
    assert row["diagnostics"]["trades_missing_return"] == 1


def test_chunk_loader_skips_missing_returns(tmp_path: Path) -> None:
    era = next(iter(audit.ERA_BOUNDS))
    folder = tmp_path / "run" / era
    folder.mkdir(parents=True)
    rows = [{"entry_date": "2020-01-02", "exit_date": "2020-01-03", "net_return": v} for v in (None, 0.1)]
    (folder / "chunk_000.json").write_text(json.dumps({"trades": rows}), encoding="utf-8")
    assert [t.net_ret for t in load_trades("run", chunks_root=tmp_path)] == [0.1]


@prop(30)
@given(missing=st.sampled_from((None, float("nan"), float("inf"), "n/a")))
def test_missing_telemetry_stays_null(missing) -> None:
    payload = backtest._build_telemetry_payload(
        {"mirofish_conviction": missing, "sector_rs_rank": missing, "advisory": {"p_up_10d": missing}},
        {"avg_vcp_volume_ratio": missing},
    )
    for key, value in payload.items():
        if key != "prob_rank_model_id":
            assert value is None
    kept = backtest._build_telemetry_payload({"mirofish_conviction": 0.0, "sector_rs_rank": 3}, {})
    assert kept["mirofish_conviction"] == 0.0 and kept["sector_rs_rank"] == 3


@prop(30)
@given(missing=st.sampled_from((None, float("nan"), float("inf"), "n/a")), kept=money(0, 100))
def test_missing_live_order_telemetry_stays_null(missing, kept) -> None:
    import execution
    from webapp import main as webapp_main

    keys = ("mirofish_conviction", "advisory_prob", "agent_uncertainty", "vcp_volume_ratio", "sector_rs_rank")
    order = execution._build_standard_telemetry(**dict.fromkeys(keys, missing))
    approval = webapp_main._build_standard_telemetry(
        {
            "mirofish_conviction": missing,
            "advisory": {"p_up_10d": missing},
            "meta_policy": {"uncertainty_score": missing},
            "score_components": {"avg_vcp_volume_ratio": missing},
            "sector_rs_rank": missing,
        }
    )
    assert order == approval == dict.fromkeys(keys)
    assert json.loads(json.dumps(order)) == order

    order = execution._build_standard_telemetry(**{**dict.fromkeys(keys, kept), "sector_rs_rank": 0})
    approval = webapp_main._build_standard_telemetry(
        {
            "mirofish_conviction": kept,
            "advisory": {"p_up_10d": kept},
            "meta_policy": {"uncertainty_score": kept},
            "score_components": {"avg_vcp_volume_ratio": kept},
            "sector_relative_strength_rank": 0,
        }
    )
    assert order == approval == {**dict.fromkeys(keys, kept), "sector_rs_rank": 0}


@prop(30)
@given(missing=st.sampled_from((None, float("nan"))), col=st.sampled_from(("open", "high", "low", "close", "volume")))
def test_missing_ohlc_path_values_stay_missing(missing, col) -> None:
    from scripts.analyze_entry_timing_shadow_counterfactual import _first_n_drawdown
    from scripts.replay_exit_overlay import _path_to_df

    frame = _ohlc(3).astype(object)
    frame.iloc[1, frame.columns.get_loc(col)] = missing
    path = json.loads(json.dumps(backtest._build_ohlc_path(frame, 0, 2)))
    assert path[1][col] is None
    bars = _path_to_df(path)
    if col == "close":
        assert len(bars) == 2
    else:
        assert pd.isna(bars[col].iloc[1])
    drawdown = _first_n_drawdown(path, 3)
    assert (drawdown is None) is (col == "low")


def test_webapp_keeps_missing_day_pl_null(monkeypatch) -> None:
    import sector_strength

    monkeypatch.setattr(sector_strength, "get_ticker_sector_etf", lambda *_a, **_k: None)
    summary = {"total_market_value": 1_000.0, "positions": [{"symbol": "AAA", "market_value": 1_000.0, "day_pl": None}]}
    risk = build_portfolio_risk_analytics(summary, skill_dir=SKILL_DIR)
    assert risk["positions_weighted"][0]["day_pl"] is None
    assert risk["day_pl_total"] is None and risk["day_pl_breakdown"] == []


@prop(20)
@given(value=money(100, 10_000), day_pl=money(-100, 100))
def test_missing_broker_fields_stay_null(monkeypatch, value, day_pl) -> None:
    import sector_strength

    monkeypatch.setattr(sector_strength, "get_ticker_sector_etf", lambda *_a, **_k: None)
    bare = {"instrument": {"symbol": "GAP"}, "longQuantity": 5}
    row = normalize_schwab_position(bare)
    for key in ("market_value", "day_pl", "avg_cost", "last", "pl_pct"):
        assert row[key] is None
    full = {"instrument": {"symbol": "OK"}, "longQuantity": 5, "marketValue": value, "currentDayProfitLoss": day_pl}
    summary = build_portfolio_summary({"accounts": [{"securitiesAccount": {"positions": [bare, full]}}]})
    assert [p["symbol"] for p in summary["positions"]] == ["OK", "GAP"]
    risk = build_portfolio_risk_analytics(summary, skill_dir=SKILL_DIR)
    gap = next(p for p in risk["positions_weighted"] if p["symbol"] == "GAP")
    assert gap["weight_pct"] is None and gap["market_value"] is None and gap["day_pl"] is None
    assert risk["day_pl_total"] == pytest.approx(round(day_pl, 2))


# ---------------------------------------------------------------------------
# Forensic hard mode
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ("hard", "shadow", "soft"))
def test_forensic_hard_mode_rejects_missing_snapshots(replay, monkeypatch, mode) -> None:  # noqa: F811
    _limits(monkeypatch)
    frame = _ohlc(203, open_px=100.0, close_px=100.0)
    _enable_forensic(monkeypatch, {"KNOWN": [_art("2020-09-01", 12.0)]}, mode=mode)
    out, decisions = _replay(replay, {"KNOWN": frame, "GAP": frame.copy()})
    diag = out["diagnostics"]
    names = {t for t, *_ in decisions}
    assert diag["forensic_pit_unavailable"] >= 1
    if mode == "hard":
        assert names == {"KNOWN"}
        assert diag["forensic_pit_unavailable_rejected"] == diag["forensic_pit_unavailable"]
        assert diag["forensic_pit_policy"] == "filed_before_signal_else_rejected"
    else:
        assert names == {"KNOWN", "GAP"}
        assert diag["forensic_pit_unavailable_rejected"] == 0
        assert diag["forensic_pit_policy"] == "filed_before_signal_else_withheld"
