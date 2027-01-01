"""Re-run the 32-ticker 2018-2024 book on the A1 corrected backtest engine.

Uses the worktree ``backtest.py`` (resting stops, IWM > 200d). Writes only
under C:\\TB_research\\prometheus. Cache-only history; no live orders.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import pandas as pd

PROM_ROOT = Path(r"C:\TB_research\prometheus")
WT_SKILL = Path(r"C:\TB_research\prometheus\wt_fix_backtest\schwab_skill")
CACHE_DIR = Path(r"C:\TradingBot\price_cache")
SRC = PROM_ROOT / "src"
DOCS = PROM_ROOT / "docs"
REGISTRY = PROM_ROOT / "registry" / "experiments.jsonl"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
if str(WT_SKILL) not in sys.path:
    sys.path.insert(0, str(WT_SKILL))

from prometheus_lab.registry import (  # noqa: E402
    ExperimentRegistry,
    GateDecision,
    LifecycleState,
    Preregistration,
)

START = "2018-01-01"
END = "2024-12-31"
TICKERS = [
    "A",
    "AAPL",
    "ADI",
    "ADM",
    "ADP",
    "ADSK",
    "AKAM",
    "ALGN",
    "AMAT",
    "AMGN",
    "AMP",
    "AMT",
    "AVGO",
    "BMY",
    "CAT",
    "CBOE",
    "CDNS",
    "COST",
    "CRM",
    "DIS",
    "EL",
    "GOOGL",
    "HUM",
    "INTC",
    "KLAC",
    "LRCX",
    "MMM",
    "MRK",
    "MSFT",
    "NUE",
    "NXPI",
    "SCHW",
]
RUNS = (
    {
        "experiment_id": "PROM-A1-BACKTEST-TIERS2-4-12",
        "stop_model": "tiers2_4_12",
        "label": "resting stop + IWM>200d + fixed -12%",
    },
    {
        "experiment_id": "PROM-A1-BACKTEST-ADAPTIVE-5-12",
        "stop_model": "adaptive_5_12",
        "label": "resting stop + IWM>200d + adaptive 5%-12%",
    },
)


def _json_default(value: Any) -> Any:
    if isinstance(value, (pd.Timestamp,)):
        return pd.Timestamp(value).isoformat()
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            pass
    if isinstance(value, Path):
        return str(value)
    return str(value)


def install_offline_guards(backtest_mod: Any) -> dict[str, int]:
    counts = {
        "cache_hit": 0,
        "cache_miss": 0,
        "remote_blocked": 0,
        "sector_writes_blocked": 0,
        "earnings_writes_blocked": 0,
        "auth_constructions_blocked": 0,
    }

    def cache_only(symbol, start_date, end_date, schwab_auth=None, cache_dir=None):
        cached = backtest_mod.read_price_cache_frame(cache_dir or CACHE_DIR, symbol)
        if cached is None:
            counts["cache_miss"] += 1
            return pd.DataFrame(), {
                "provider": "cache",
                "used_fallback": False,
                "reason": "offline_miss",
                "rows": 0,
                "cache_status": "miss",
            }
        sliced = backtest_mod._slice_history(cached, start_date, end_date)
        gaps = backtest_mod._history_gaps(cached.index, start_date, end_date)
        counts["cache_hit"] += 1
        return sliced, {
            "provider": "cache",
            "used_fallback": False,
            "reason": "cache_hit" if not gaps else "cache_partial_offline",
            "rows": int(len(sliced)),
            "cache_status": "hit" if not gaps else "partial",
            "gaps": [{"start": a, "end": b} for a, b in gaps],
        }

    def remote_blocked(*_a, **_k):
        counts["remote_blocked"] += 1
        raise RuntimeError("A1 network disabled: remote history fetch blocked")

    backtest_mod._fetch_history_with_meta = cache_only
    backtest_mod._fetch_remote_history = remote_blocked

    import sector_strength as ss

    def cached_sector(ticker: str, skill_dir: Path | None = None) -> str | None:
        return ss.cached_ticker_sector_etf(ticker, skill_dir=skill_dir)

    def no_sector_save(*_a, **_k) -> None:
        counts["sector_writes_blocked"] += 1

    ss.get_ticker_sector_etf = cached_sector  # type: ignore[assignment]
    ss._save_sector_cache = no_sector_save  # type: ignore[assignment]
    ss._cache_sector_mapping = lambda *_a, **_k: counts.__setitem__(  # type: ignore[assignment]
        "sector_writes_blocked", counts["sector_writes_blocked"] + 1
    )

    try:
        import earnings_signal as es

        def no_earn_save(*_a, **_k) -> None:
            counts["earnings_writes_blocked"] += 1

        es._save_earnings_cache = no_earn_save  # type: ignore[assignment]
    except Exception:
        pass

    class _OfflineAuth:
        def __init__(self, *a, **k) -> None:
            counts["auth_constructions_blocked"] += 1

    backtest_mod.DualSchwabAuth = _OfflineAuth  # type: ignore[assignment]
    return counts


def _equal_weight_pf(trades: list[dict[str, Any]]) -> float | None:
    gains = 0.0
    losses = 0.0
    for trade in trades:
        net = float(trade.get("net_return") or 0.0)
        if net > 0:
            gains += net
        elif net < 0:
            losses += -net
    if losses <= 0:
        return None if gains <= 0 else float("inf")
    return gains / losses


def _exit_counts(trades: list[dict[str, Any]]) -> dict[str, int]:
    out: dict[str, int] = {}
    for trade in trades:
        reason = str(trade.get("exit_reason") or "unknown")
        out[reason] = int(out.get(reason, 0)) + 1
    return out


def _summarize_run(result: dict[str, Any], *, stop_model: str, runtime_sec: float) -> dict[str, Any]:
    trades = list(result.get("trades") or [])
    diag = dict(result.get("diagnostics") or {})
    pf = _equal_weight_pf(trades)
    return {
        "stop_eval_mode": result.get("stop_eval_mode") or diag.get("stop_eval_mode"),
        "stop_model": result.get("stop_model") or stop_model,
        "regime_ticker": result.get("regime_ticker") or diag.get("regime_ticker"),
        "n_trades": int(result.get("total_trades") or len(trades)),
        "profit_factor_net": result.get("profit_factor_net"),
        "equal_weight_pf_net": pf,
        "total_return_net_pct": result.get("total_return_net_pct"),
        "max_drawdown_net_pct": result.get("max_drawdown_net_pct"),
        "win_rate_net": result.get("win_rate_net"),
        "exit_reason_counts": _exit_counts(trades),
        "regime_blocked": int(diag.get("regime_blocked") or 0),
        "exits_gap_through_stop": int(diag.get("exits_gap_through_stop") or 0),
        "exits_resting_stop": int(diag.get("exits_resting_stop") or 0),
        "exits_trailing_stop": int(diag.get("exits_trailing_stop") or 0),
        "runtime_sec": round(float(runtime_sec), 3),
        "entry_fill": result.get("entry_fill"),
        "intelligence_overlay": result.get("intelligence_overlay"),
    }


def _prereg(experiment_id: str, stop_model: str) -> Preregistration:
    return Preregistration(
        experiment_id=experiment_id,
        economic_hypothesis=(
            "Correcting backtest.py to resting stops and an IWM>200d entry gate "
            "changes the 2018-2024 32-ticker Stage 2 book versus the Phase 3 close-stop / SPY baseline."
        ),
        proposed_mechanism="Root-Cause Fix A1: resting stop evaluation, explicit stop_model, IWM regime gate.",
        candidate_features=["stage2_vcp_backtest_entries"],
        universe="32 cache-covered tickers from Phase 3 reconciliation",
        data_availability="C:\\TradingBot\\price_cache including IWM.parquet through 2026-12-31",
        target_variable="trade net_return, equal-weight PF, exit_reason",
        train_period="2018-2024 (engineering verification; previously inspected)",
        validation_period="2018-2024",
        holdout_period="N/A (engine correction replay)",
        hyperparameter_space={
            "stop_eval_mode": "resting",
            "stop_model": stop_model,
            "regime_ticker": "IWM",
            "entry_fill": "next_open",
        },
        benchmark="Phase 3 production book PF 1.1645 on close/open stops and SPY>200d",
        cost_assumptions={"bps_side": 15},
        primary_metric="equal_weight_pf_net",
        secondary_metrics=["n_trades", "exit_reason_counts", "regime_blocked"],
        rejection_criteria={"engine_did_not_use_resting_or_iwm": True},
        multiple_testing_treatment="N/A (engine correction; not a promotion trial)",
        expected_compute="Desktop ~3-6 min per stop_model, cache only",
        parent_id="PROM-P3-BACKTEST-RECON",
        code_commit="fix/prometheus-backtest-stops-iwm",
        dataset_version="price_cache_20261231_plus_iwm",
        prior_trial_count=651,
    )


def _write_markdown(payload: dict[str, Any], path: Path) -> None:
    lines = [
        "# A1 corrected backtest verdicts",
        "",
        f"**Generated:** {payload['generated_at']}",
        "**Engine:** worktree `schwab_skill/backtest.py` on `fix/prometheus-backtest-stops-iwm`",
        "**Window:** 2018-01-01 to 2024-12-31",
        "**Universe:** 32 Phase 3 cache-covered tickers",
        "**Fixes:** resting stops (intraday low), default IWM > 200d SMA, explicit stop models",
        "",
        "These figures are replay outputs from this run. They are not a promotion verdict.",
        "Plugin LIVE stays blocked until the operator signs the promotion ledger.",
        "",
        "## Runs",
        "",
    ]
    for run in payload["runs"]:
        summary = run["summary"]
        lines.extend(
            [
                f"### {run['experiment_id']}",
                "",
                f"- Label: {run['label']}",
                f"- stop_eval_mode: `{summary.get('stop_eval_mode')}`",
                f"- stop_model: `{summary.get('stop_model')}`",
                f"- regime_ticker: `{summary.get('regime_ticker')}`",
                f"- trades: {summary.get('n_trades')}",
                f"- reported profit_factor_net: {summary.get('profit_factor_net')}",
                f"- equal-weight PF: {summary.get('equal_weight_pf_net')}",
                f"- total_return_net_pct: {summary.get('total_return_net_pct')}",
                f"- max_drawdown_net_pct: {summary.get('max_drawdown_net_pct')}",
                f"- regime_blocked: {summary.get('regime_blocked')}",
                f"- exits_resting_stop: {summary.get('exits_resting_stop')}",
                f"- exits_gap_through_stop: {summary.get('exits_gap_through_stop')}",
                f"- exit_reason_counts: `{json.dumps(summary.get('exit_reason_counts') or {}, sort_keys=True)}`",
                f"- runtime_sec: {summary.get('runtime_sec')}",
                "",
            ]
        )
    lines.extend(
        [
            "## Phase 3 baseline (quoted, not recomputed here)",
            "",
            "- Production close/open stops, SPY>200d, adaptive 5%-12%: 488 trades, equal-weight PF 1.1645",
            "- Independent resting-stop match vs that book: 230/488 (47.13%)",
            "",
            "## Registry",
            "",
            "- Append-only rows in `registry/experiments.jsonl`",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    iwm_cache = CACHE_DIR / "IWM.parquet"
    if not iwm_cache.is_file():
        raise RuntimeError(f"IWM cache missing: {iwm_cache}")

    import backtest  # noqa: WPS433

    offline = install_offline_guards(backtest)
    registry = ExperimentRegistry(REGISTRY)
    runs_out: list[dict[str, Any]] = []

    for spec in RUNS:
        env_overrides = {
            "BACKTEST_PRICE_CACHE_DIR": str(CACHE_DIR),
            "SCHWAB_ONLY_DATA": "1",
            "BACKTEST_ENTRY_FILL": "next_open",
            "BACKTEST_STOP_EVAL_MODE": "resting",
            "BACKTEST_STOP_MODEL": spec["stop_model"],
            "BACKTEST_REGIME_TICKER": "IWM",
        }
        t0 = time.time()
        result = backtest.run_backtest(
            tickers=TICKERS,
            start_date=START,
            end_date=END,
            include_all_trades=True,
            env_overrides=env_overrides,
            skill_dir=WT_SKILL,
            stop_eval_mode="resting",
            stop_model=spec["stop_model"],
            regime_ticker="IWM",
        )
        runtime = time.time() - t0
        summary = _summarize_run(result, stop_model=spec["stop_model"], runtime_sec=runtime)
        summary["offline"] = dict(offline)
        runs_out.append(
            {
                "experiment_id": spec["experiment_id"],
                "label": spec["label"],
                "summary": summary,
            }
        )

        states = registry.current_states()
        if spec["experiment_id"] not in states:
            registry.preregister(_prereg(spec["experiment_id"], spec["stop_model"]))
        registry.record_transition(
            spec["experiment_id"],
            LifecycleState.VALIDATION,
            reason=(
                f"A1 corrected engine replay ({spec['label']}): "
                f"n={summary['n_trades']} equal-weight PF={summary['equal_weight_pf_net']} "
                f"regime_blocked={summary['regime_blocked']}."
            ),
            metrics={
                "n_trades": summary["n_trades"],
                "equal_weight_pf_net": summary["equal_weight_pf_net"],
                "profit_factor_net": summary["profit_factor_net"],
                "regime_blocked": summary["regime_blocked"],
                "exits_resting_stop": summary["exits_resting_stop"],
                "stop_model": spec["stop_model"],
                "stop_eval_mode": "resting",
                "regime_ticker": "IWM",
            },
            gate_decision=GateDecision.BLOCKED,
            artifact_path=str(DOCS / "03b_corrected_backtest_verdicts.json"),
        )

    payload = {
        "generated_at": pd.Timestamp.now(tz="America/Chicago").isoformat(),
        "engine": str(WT_SKILL / "backtest.py"),
        "window": {"start": START, "end": END},
        "tickers": TICKERS,
        "cache_dir": str(CACHE_DIR),
        "iwm_cache": str(iwm_cache),
        "runs": runs_out,
        "phase3_baseline_quoted": {
            "n_trades": 488,
            "equal_weight_pf_net": 1.1645393929342789,
            "regime": "SPY>200d",
            "stop_eval": "close_only",
            "source": "docs/03_reconciliation_summary.json",
        },
        "gate_decision": "BLOCKED",
        "note": "Engine correction replay. Not a promotion. plugin_live unchanged.",
    }
    DOCS.mkdir(parents=True, exist_ok=True)
    json_path = DOCS / "03b_corrected_backtest_verdicts.json"
    md_path = DOCS / "03b_corrected_backtest_verdicts.md"
    json_path.write_text(json.dumps(payload, indent=2, default=_json_default), encoding="utf-8")
    _write_markdown(payload, md_path)
    ok, errors = registry.verify_chain()
    print(json.dumps({"wrote": [str(json_path), str(md_path)], "registry_ok": ok, "registry_errors": errors}, indent=2))
    if not ok:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
