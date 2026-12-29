"""Sort scattered CSV/JSON/dashboard backtests into OS folders and the catalog."""

from __future__ import annotations

import csv
import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from core.trading_os.metrics import metrics_from_trades
from core.trading_os.paths import SKILL_DIR
from core.trading_os.record import record_finished_run

LOG = logging.getLogger(__name__)


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _date_from_mtime(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%d")


def discover_candidates(skill_dir: Path, extra_roots: list[Path] | None = None) -> list[dict[str, Any]]:
    roots = [skill_dir, skill_dir / "validation_artifacts", skill_dir / "artifacts"]
    for extra in extra_roots or []:
        roots.append(extra)
    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            if "strategies" in path.parts:
                continue
            key = str(path.resolve())
            if key in seen:
                continue
            seen.add(key)
            if path.suffix.lower() == ".json" and _looks_like_backtest_json(path):
                found.append({"kind": "json", "path": path})
            elif path.suffix.lower() == ".csv" and _looks_like_trades_csv(path):
                found.append({"kind": "csv", "path": path})
    return found


_SKIP_JSON = {
    "os_bar.json",
    "backtest_guardrail_policy.json",
    "signal_edge_ledger.json",
}


def _looks_like_backtest_json(path: Path) -> bool:
    if path.name in _SKIP_JSON:
        return False
    payload = _read_json(path)
    if not isinstance(payload, dict):
        return False
    keys = set(payload)
    if keys & {"equity_curve", "trades", "trades_sample"}:
        return True
    if {"win_rate", "profit_factor"} <= keys or {"win_rate_net", "profit_factor_net"} <= keys:
        return True
    name = path.name.lower()
    return any(h in name for h in ("multi_era_backtest", "phase2_edge_audit")) and bool(
        keys & {"results", "pf_mean", "verdict"}
    )


def _looks_like_trades_csv(path: Path) -> bool:
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            header = next(reader, [])
    except Exception:
        return False
    lowered = {h.strip().lower() for h in header}
    return bool(lowered & {"ticker", "symbol"}) and bool(lowered & {"return", "return_pct", "pnl", "net_return"})


def _trades_from_csv(path: Path) -> list[dict[str, Any]]:
    trades = []
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ticker = row.get("ticker") or row.get("symbol") or ""
            ret = row.get("return_pct") or row.get("return") or row.get("net_return") or row.get("pnl")
            trades.append(
                {
                    "ticker": ticker,
                    "entry_date": row.get("entry_date") or row.get("entry") or "",
                    "exit_date": row.get("exit_date") or row.get("exit") or "",
                    "return_pct": ret,
                    "entry_price": row.get("entry_price") or "",
                    "exit_price": row.get("exit_price") or "",
                }
            )
    return trades


def _from_json(path: Path) -> dict[str, Any]:
    payload = _read_json(path) or {}
    if not isinstance(payload, dict):
        payload = {}
    trades = list(payload.get("trades") or payload.get("trades_sample") or [])
    equity = list(payload.get("equity_curve") or [])
    strategy = str(payload.get("strategy") or payload.get("run_id") or path.stem)
    config = dict(payload.get("config") or payload.get("spec") or {})
    config.setdefault("source_file", str(path))
    start = payload.get("start") or payload.get("data_start") or config.get("start")
    end = payload.get("end") or payload.get("data_end") or config.get("end")
    metrics = None
    if payload.get("win_rate") is not None or payload.get("profit_factor_net") is not None:
        metrics = {
            "n_trades": payload.get("total_trades") or payload.get("n_trades") or len(trades),
            "win_rate_pct": payload.get("win_rate_net") or payload.get("win_rate"),
            "expectancy_pct": payload.get("avg_return_net_pct") or payload.get("expectancy_pct"),
            "profit_factor": (
                payload.get("profit_factor_net")
                if payload.get("profit_factor_net") is not None
                else payload.get("profit_factor")
            ),
            "max_drawdown_pct": payload.get("max_drawdown_net_pct") or payload.get("max_drawdown_pct"),
            "book_slots": config.get("book_slots"),
        }
    return {
        "strategy": strategy,
        "config": config,
        "trades": trades,
        "equity_curve": equity,
        "data_start": str(start) if start else None,
        "data_end": str(end) if end else None,
        "metrics": metrics,
        "run_date": _date_from_mtime(path),
        "run_id": hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:12],
    }


def migrate(
    db: Session,
    *,
    skill_dir: Path | None = None,
    extra_roots: list[Path] | None = None,
    dry_run: bool = True,
    include_dashboard_db: bool = True,
) -> dict[str, Any]:
    root = skill_dir or SKILL_DIR
    candidates = discover_candidates(root, extra_roots)
    planned: list[dict[str, Any]] = []
    written: list[str] = []

    if include_dashboard_db:
        try:
            from webapp.models import BacktestRun

            rows = db.query(BacktestRun).filter(BacktestRun.status == "success").all()
            for row in rows:
                spec = row.spec_json if isinstance(row.spec_json, dict) else {}
                result = row.result_json if isinstance(row.result_json, dict) else {}
                planned.append(
                    {
                        "kind": "dashboard",
                        "path": f"backtest_runs:{row.id}",
                        "strategy": str(spec.get("strategy") or spec.get("theory_name") or "dashboard_backtest"),
                        "run_id": str(row.id)[:12],
                    }
                )
                if not dry_run:
                    from core.trading_os.record import register_dashboard_backtest

                    recorded = register_dashboard_backtest(
                        db,
                        dashboard_run_id=row.id,
                        spec=spec if isinstance(spec, dict) else {},
                        result=result if isinstance(result, dict) else {},
                        skill_dir=root,
                    )
                    if recorded:
                        written.append(recorded["run_id"])
        except Exception as exc:
            LOG.warning("Dashboard backtest_runs scan skipped: %s", exc)

    for item in candidates:
        path: Path = item["path"]
        if item["kind"] == "json":
            parsed = _from_json(path)
        else:
            trades = _trades_from_csv(path)
            parsed = {
                "strategy": path.stem,
                "config": {"source_file": str(path), "book_slots": 5, "equal_weight": True,
                           "entry_breakout_weight": 0.5, "entry_retest_weight": 0.5,
                           "max_risk_wide_gap_pct": 2.0},
                "trades": trades,
                "equity_curve": [],
                "data_start": None,
                "data_end": None,
                "metrics": metrics_from_trades(trades, [], book_slots=5),
                "run_date": _date_from_mtime(path),
                "run_id": hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:12],
            }
        planned.append(
            {
                "kind": item["kind"],
                "path": str(path),
                "strategy": parsed["strategy"],
                "run_id": parsed["run_id"],
                "run_date": parsed["run_date"],
            }
        )
        if dry_run:
            continue
        recorded = record_finished_run(
            db,
            strategy=str(parsed["strategy"]),
            config=parsed["config"] or {"source_file": str(path)},
            trades=parsed["trades"],
            equity_curve=parsed["equity_curve"],
            data_start=parsed.get("data_start"),
            data_end=parsed.get("data_end"),
            source="migration",
            skill_dir=root,
            run_id=str(parsed["run_id"]),
            run_date=str(parsed["run_date"]),
            alert=False,
            metrics=parsed.get("metrics"),
        )
        written.append(recorded["run_id"])

    return {
        "dry_run": dry_run,
        "found": len(planned),
        "planned": planned,
        "written": written,
    }
