"""Finish a run: score it, write the folder, upsert the catalog, maybe alert."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from core.trading_os.bar import load_bar, score_run
from core.trading_os.catalog import upsert_run
from core.trading_os.discord_os import send_os_alert
from core.trading_os.metrics import metrics_from_trades
from core.trading_os.paths import run_folder
from core.trading_os.provenance import build_provenance
from core.trading_os.store import write_run_folder
from core.trading_os.summary import build_summary


def new_run_id() -> str:
    return uuid.uuid4().hex[:12]


def record_finished_run(
    db: Session,
    *,
    strategy: str,
    config: dict[str, Any],
    trades: list[dict[str, Any]],
    equity_curve: list[dict[str, Any]],
    data_start: str | None,
    data_end: str | None,
    source: str,
    skill_dir: Path | None = None,
    run_id: str | None = None,
    run_date: str | None = None,
    alert: bool = True,
    metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    bar = load_bar()
    run_id = run_id or new_run_id()
    run_date = run_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    computed = metrics or metrics_from_trades(
        trades,
        equity_curve,
        book_slots=int(config.get("book_slots") or bar["book_slots"]),
    )
    from core.trading_os.bar import data_years
    from core.trading_os.metrics import regime_split

    computed = dict(computed)
    if computed.get("avg_r") is None or computed.get("bootstrap_p95_drawdown_pct") is None:
        filled = metrics_from_trades(
            trades,
            equity_curve,
            book_slots=int(config.get("book_slots") or bar["book_slots"]),
        )
        for key in ("avg_r", "bootstrap_p95_drawdown_pct", "profit_factor", "max_drawdown_pct"):
            if computed.get(key) is None and filled.get(key) is not None:
                computed[key] = filled[key]
    computed.update(regime_split(trades))
    years = data_years({"data_start": data_start, "data_end": data_end}, config)
    if years is not None:
        computed["data_years"] = years
    provenance = build_provenance(
        data_start=data_start,
        data_end=data_end,
        source=source,
        skill_dir=skill_dir,
    )
    score = score_run(computed, config=config, provenance=provenance, bar=bar)
    summary = build_summary(strategy=strategy, metrics=computed, score=score, config=config)
    folder = write_run_folder(
        strategy=strategy,
        run_date=run_date,
        run_id=run_id,
        config=config,
        metrics=computed,
        trades=trades,
        equity_curve=equity_curve,
        provenance=provenance,
        summary=summary,
        skill_dir=skill_dir,
    )
    status = "kept" if score["passed"] else "below_bar"
    upsert_run(
        db,
        {
            "id": run_id,
            "strategy": strategy,
            "run_date": run_date,
            "folder": str(folder),
            "status": status,
            "passed_bar": score["passed"],
            "metrics": computed,
            "config": config,
            "provenance": provenance,
            "summary": summary,
            "equity_curve": equity_curve,
            "source": source,
        },
    )
    from core.trading_os.rank import rescore_strategy
    from webapp.models import OsStrategyRun

    ranked = rescore_strategy(db, strategy, skill_dir=skill_dir, purge=True)
    row = db.get(OsStrategyRun, run_id)
    if row is not None:
        score["passed"] = bool(row.passed_bar)
        score["best_expectancy"] = ranked.get("best_expectancy")
        score["reasons"] = list((row.summary_json or {}).get("reasons") or score.get("reasons") or [])
        summary = dict(row.summary_json or summary)
        folder = Path(row.folder) if row.folder else folder
    if alert and summary.get("ready_for_small_live"):
        send_os_alert(
            "pass",
            {
                "strategy": strategy,
                "run_id": run_id,
                "win_rate_pct": computed.get("win_rate_pct"),
                "expectancy_pct": computed.get("expectancy_pct"),
                "max_drawdown_pct": computed.get("max_drawdown_pct"),
                "drawdown_limit_pct": bar["max_drawdown_pct"],
                "next_step": summary.get("next_step"),
                "why": summary.get("why"),
                "n_trades": computed.get("n_trades"),
                "data_years": computed.get("data_years"),
                "ready_for_small_live": summary.get("ready_for_small_live"),
                "small_live_size_pct": summary.get("small_live_size_pct"),
            },
        )
    return {
        "run_id": run_id,
        "folder": str(folder),
        "metrics": computed,
        "score": score,
        "summary": summary,
        "provenance": provenance,
        "status": "kept" if score["passed"] else "purged",
    }


def register_dashboard_backtest(
    db: Session,
    *,
    dashboard_run_id: str,
    spec: dict[str, Any],
    result: dict[str, Any],
    skill_dir: Path | None = None,
) -> dict[str, Any] | None:
    """Mirror a finished dashboard backtest into the OS catalog. Never raises to the worker."""
    try:
        trades = list(result.get("trades") or result.get("trades_sample") or [])
        equity = list(result.get("equity_curve") or [])
        strategy = str(spec.get("strategy") or spec.get("theory_name") or spec.get("name") or "dashboard_backtest")
        config = dict(spec)
        config.setdefault("book_slots", spec.get("max_positions") or spec.get("book_slots"))
        start = spec.get("start") or spec.get("start_date") or result.get("start")
        end = spec.get("end") or spec.get("end_date") or result.get("end")
        metrics = {
            "n_trades": result.get("total_trades") or result.get("n_trades") or len(trades),
            "win_rate_pct": result.get("win_rate_net") or result.get("win_rate"),
            "expectancy_pct": result.get("avg_return_net_pct") or result.get("expectancy_pct"),
            "profit_factor": (
                result.get("profit_factor_net")
                if result.get("profit_factor_net") is not None
                else result.get("profit_factor")
            ),
            "max_drawdown_pct": result.get("max_drawdown_net_pct") or result.get("max_drawdown_pct"),
            "book_slots": config.get("book_slots"),
        }
        if metrics["expectancy_pct"] is None and trades:
            metrics = None  # type: ignore[assignment]
        from core.trading_os.local_db import SessionLocal as OsSession
        from core.trading_os.local_db import ensure_os_schema

        ensure_os_schema()
        os_db = OsSession()
        try:
            return record_finished_run(
                os_db,
                strategy=strategy,
                config=config,
                trades=trades,
                equity_curve=equity,
                data_start=str(start) if start else None,
                data_end=str(end) if end else None,
                source="dashboard_backtest",
                skill_dir=skill_dir,
                run_id=str(dashboard_run_id)[:12],
                alert=True,
                metrics=metrics,
            )
        finally:
            os_db.close()
    except Exception:
        return None


def soft_purge_run(db: Session, run_id: str, skill_dir: Path | None = None) -> dict[str, Any]:
    from core.trading_os.catalog import run_to_dict
    from core.trading_os.store import move_folder
    from webapp.models import OsStrategyRun

    row = db.get(OsStrategyRun, run_id)
    if row is None:
        raise KeyError(run_id)
    bar = load_bar()
    src = Path(row.folder) if row.folder else run_folder(row.strategy, row.run_date, row.id, skill_dir=skill_dir)
    dest = run_folder(row.strategy, row.run_date, row.id, skill_dir=skill_dir, purged=True)
    if src.exists():
        move_folder(src, dest)
    now = datetime.now(timezone.utc)
    row.status = "purged"
    row.folder = str(dest)
    row.deleted_at = now
    row.purge_after = now + timedelta(days=int(bar["purge_retention_days"]))
    db.commit()
    return run_to_dict(row)


def restore_run(db: Session, run_id: str, skill_dir: Path | None = None) -> dict[str, Any]:
    from core.trading_os.catalog import run_to_dict
    from core.trading_os.store import move_folder
    from webapp.models import OsStrategyRun

    row = db.get(OsStrategyRun, run_id)
    if row is None:
        raise KeyError(run_id)
    src = Path(row.folder) if row.folder else run_folder(row.strategy, row.run_date, row.id, skill_dir=skill_dir, purged=True)
    dest = run_folder(row.strategy, row.run_date, row.id, skill_dir=skill_dir, purged=False)
    if src.exists():
        move_folder(src, dest)
    row.status = "kept" if row.passed_bar else "below_bar"
    row.folder = str(dest)
    row.deleted_at = None
    row.purge_after = None
    db.commit()
    from core.trading_os.rank import rescore_strategy

    # Restore puts the run back. The next purge pass decides whether it still misses the bar.
    rescore_strategy(db, row.strategy, skill_dir=skill_dir, purge=False)
    db.refresh(row)
    return run_to_dict(row)
