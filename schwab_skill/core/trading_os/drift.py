"""Live / forward edge drift monitor. Uses stored snapshots and paper ledgers only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from sqlalchemy.orm import Session

from core.paper_book_ledger import ledger_path
from core.portfolio_equity_snapshot import load_equity_curve
from core.trading_os.alerts import maybe_alert
from core.trading_os.metrics import max_drawdown_pct
from core.trading_os.paths import SKILL_DIR

YELLOW_DD = -15.0
RED_DD = -20.0
YELLOW_R = -8.0
RED_R = -12.0
YELLOW_MIN_TRADES = 15
PENDING = "Pending"


def _signed_drawdown_pct(curve: list[float]) -> float | None:
    if len(curve) < 2:
        return None
    dd = max_drawdown_pct(curve)
    return -abs(dd)


def _paper_books(skill_dir: Path) -> list[dict[str, Any]]:
    books: list[dict[str, Any]] = []
    for kind in ("conviction", "swing", "swing_shadow"):
        path = ledger_path(skill_dir, kind)
        if not path.is_file():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(payload, dict):
            continue
        positions = payload.get("positions") if isinstance(payload.get("positions"), list) else []
        closed = [
            row for row in positions if isinstance(row, dict) and row.get("closed_date") and row.get("r") is not None
        ]
        rs = []
        for row in closed:
            try:
                rs.append(float(row["r"]))
            except (TypeError, ValueError):
                continue
        books.append(
            {
                "book": kind,
                "n_trades": len(rs),
                "cumulative_r": round(sum(rs), 4) if rs else None,
                "path": str(path),
            }
        )
    return books


def classify_drift(
    *,
    drawdown_pct: float | None,
    cumulative_r: float | None,
    n_trades: int,
) -> str:
    if drawdown_pct is None and (cumulative_r is None or n_trades <= 0):
        return "insufficient"
    red = False
    yellow = False
    if drawdown_pct is not None:
        if drawdown_pct <= RED_DD:
            red = True
        elif drawdown_pct <= YELLOW_DD:
            yellow = True
    if cumulative_r is not None:
        if cumulative_r <= RED_R:
            red = True
        elif n_trades >= YELLOW_MIN_TRADES and cumulative_r <= YELLOW_R:
            yellow = True
    if red:
        return "red"
    if yellow:
        return "yellow"
    return "green"


def _recommendation(status: str) -> tuple[str, str]:
    if status == "red":
        return (
            "Live drift is through the red line.",
            "Stop adding risk. Recheck the paper books and the 30% pain limit before the next entry.",
        )
    if status == "yellow":
        return (
            "Live drift is in the warning band.",
            "Pause new size. Review open names and the last closed trades before taking another slot.",
        )
    if status == "insufficient":
        return (
            "Not enough live or forward sample yet.",
            "Keep journaling and let the paper books close more trades. Do not treat a blank sample as a pass.",
        )
    return (
        "Live drift is inside normal bounds.",
        "Stay with the current slot and risk rules.",
    )


def assess_drift(
    db: Session,
    *,
    skill_dir: Path | None = None,
    send_alerts: bool = True,
    send: Callable[[dict[str, Any]], bool] | None = None,
) -> dict[str, Any]:
    root = skill_dir or SKILL_DIR
    snapshots = load_equity_curve(db, user_id="local", limit=252)
    equity = [float(row["equity"]) for row in snapshots if row.get("equity") is not None]
    drawdown_pct = _signed_drawdown_pct(equity)

    books = _paper_books(root)
    n_trades = sum(int(book["n_trades"]) for book in books)
    r_values = [book["cumulative_r"] for book in books if book.get("cumulative_r") is not None]
    cumulative_r = round(sum(r_values), 4) if r_values else None

    status = classify_drift(drawdown_pct=drawdown_pct, cumulative_r=cumulative_r, n_trades=n_trades)
    why, next_step = _recommendation(status)
    fingerprint = f"{status}|dd:{drawdown_pct}|r:{cumulative_r}|n:{n_trades}"
    alert = {"alerted": False, "status": "clear", "deduped": False}
    if send_alerts:
        active = status in {"yellow", "red"}
        embed = {
            "title": f"Live edge drift: {status}",
            "description": why,
            "color": 0xE74C3C if status == "red" else 0xF39C12,
            "fields": [
                {
                    "name": "Drawdown",
                    "value": PENDING if drawdown_pct is None else f"{drawdown_pct:.2f}%",
                    "inline": True,
                },
                {
                    "name": "Cumulative R",
                    "value": PENDING if cumulative_r is None else f"{cumulative_r:.2f}R",
                    "inline": True,
                },
                {"name": "Trades", "value": str(n_trades), "inline": True},
                {"name": "Why it matters", "value": why, "inline": False},
                {"name": "Next", "value": next_step, "inline": False},
            ],
        }
        alert = maybe_alert(
            db,
            alert_id="drift",
            kind="drift",
            fingerprint=fingerprint,
            active=active,
            embed=embed,
            send=send,
        )

    return {
        "status": status,
        "drawdown_pct": drawdown_pct,
        "drawdown_display": PENDING if drawdown_pct is None else f"{drawdown_pct:.2f}%",
        "cumulative_r": cumulative_r,
        "cumulative_r_display": PENDING if cumulative_r is None else f"{cumulative_r:.2f}R",
        "n_trades": n_trades,
        "equity_points": len(equity),
        "snapshot_as_of": snapshots[-1]["date"] if snapshots else None,
        "books": books,
        "thresholds": {
            "yellow_drawdown_pct": YELLOW_DD,
            "red_drawdown_pct": RED_DD,
            "yellow_r": YELLOW_R,
            "red_r": RED_R,
            "yellow_min_trades": YELLOW_MIN_TRADES,
        },
        "why": why,
        "next_step": next_step,
        "alert": alert,
        "places_orders": False,
    }
