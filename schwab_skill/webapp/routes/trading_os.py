"""TradingBot OS dashboard APIs. Read-mostly. No orders."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from core.trading_os.bar import load_bar
from core.trading_os.catalog import list_runs, loop_snapshot, run_to_dict
from core.trading_os.local_db import get_os_db
from core.trading_os.record import restore_run
from webapp.models import OsStrategyRun
from webapp.route_helpers import require_api_key_if_set
from webapp.schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["trading-os"])


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    LOG.warning("%s failed: %s", endpoint, exc)
    return ApiResponse(ok=False, error=f"{endpoint} failed.")


@router.get("/api/os/home", response_model=ApiResponse)
def os_home(db: Session = Depends(get_os_db)) -> ApiResponse:
    try:
        runs = list_runs(db, limit=20)
        latest = run_to_dict(runs[0], include_equity=True) if runs else None
        passed = [run_to_dict(row, include_equity=False) for row in runs if row.passed_bar][:5]
        loop = loop_snapshot(db)
        bar = load_bar()
        trading_next = "Run the research loop, or open the library and pick a passing run to re-check."
        if latest:
            trading_next = (latest.get("summary") or {}).get("next_step") or trading_next
        return _ok(
            {
                "bar": {
                    "max_drawdown_pct": bar["max_drawdown_pct"],
                    "book_slots": bar["book_slots"],
                    "keep_metric": bar.get("keep_metric"),
                    "keep_within_best_pct": bar.get("keep_within_best_pct"),
                },
                "loop": loop,
                "streams": {
                    "trading": {
                        "title": "Trading",
                        "primary": True,
                        "latest": latest,
                        "passed": passed,
                        "progress": loop,
                        "next_step": trading_next,
                        "relevance": (latest or {}).get("summary", {}).get("relevance")
                        or "No OS runs yet. Migrate old files or start the loop.",
                    },
                    "job_hunt": {
                        "title": "Job hunt",
                        "primary": False,
                        "placeholder": True,
                        "latest": None,
                        "progress": "Not started",
                        "next_step": "Placeholder. Trading stays the primary stream.",
                    },
                    "errands": {
                        "title": "Errands",
                        "primary": False,
                        "placeholder": True,
                        "latest": None,
                        "progress": "Not started",
                        "next_step": "Placeholder. Trading stays the primary stream.",
                    },
                },
            }
        )
    except Exception as exc:
        return _err("os_home", exc)


@router.get("/api/os/runs", response_model=ApiResponse)
def os_runs(
    strategy: str | None = Query(default=None),
    run_date: str | None = Query(default=None),
    passed_only: bool = Query(default=False),
    include_purged: bool = Query(default=False),
    db: Session = Depends(get_os_db),
) -> ApiResponse:
    try:
        rows = list_runs(
            db,
            strategy=strategy,
            run_date=run_date,
            passed_only=passed_only,
            include_purged=include_purged,
            limit=200,
        )
        strategies = sorted({row.strategy for row in db.query(OsStrategyRun).all()})
        return _ok({"runs": [run_to_dict(row, include_equity=True) for row in rows], "strategies": strategies})
    except Exception as exc:
        return _err("os_runs", exc)


@router.get("/api/os/runs/{run_id}", response_model=ApiResponse)
def os_run_detail(run_id: str, db: Session = Depends(get_os_db)) -> ApiResponse:
    try:
        row = db.get(OsStrategyRun, run_id)
        if row is None:
            return ApiResponse(ok=False, error="run not found")
        return _ok(run_to_dict(row, include_equity=True))
    except Exception as exc:
        return _err("os_run_detail", exc)


@router.post("/api/os/runs/{run_id}/restore", response_model=ApiResponse)
def os_restore(
    run_id: str,
    db: Session = Depends(get_os_db),
    _auth: dict[str, str] = Depends(require_api_key_if_set),
) -> ApiResponse:
    try:
        return _ok(restore_run(db, run_id))
    except KeyError:
        return ApiResponse(ok=False, error="run not found")
    except Exception as exc:
        return _err("os_restore", exc)
