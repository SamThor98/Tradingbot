"""Read-only Stage 2 v4 forward paper scorecard.

Loads the append-only CSV ledger written by ``research.stage2_forward.Ledger``.
This module does not fetch prices, place orders, or approve live trading.
Paper and display only — not a live-approval switch.
"""

from __future__ import annotations

import csv
import math
import os
from pathlib import Path
from typing import Any

SYSTEM = "stage2_v4"
TARGET_CLOSED_TRADES = 10
DRAWDOWN_KILL_THRESHOLD_R = 18.8
LOSS_STREAK_KILL_THRESHOLD = 11
RECENT_CLOSED_LIMIT = 10
FORWARD_MODE = "forward"

# Exact Ledger column schema from research.stage2_forward.LEDGER_FILES.
LEDGER_COLUMNS: dict[str, tuple[str, ...]] = {
    "signals": (
        "system",
        "mode",
        "symbol",
        "signal_date",
        "signal_close",
        "stop",
        "base_high",
        "base_low",
        "hvn_support",
        "next_hvn",
        "tailwind_path",
        "recorded_on",
    ),
    "events": (
        "system",
        "mode",
        "symbol",
        "signal_date",
        "event",
        "event_date",
        "price",
        "shares",
        "pnl",
        "r",
        "kind",
        "had_partial",
        "hold_days",
        "detail",
        "recorded_on",
    ),
    "positions": (
        "system",
        "mode",
        "as_of",
        "symbol",
        "signal_date",
        "status",
        "entry_date",
        "entry_fill",
        "shares",
        "last_close",
        "mark_r",
        "pnl",
        "had_partial",
        "addon_filled",
        "stop",
        "recorded_on",
    ),
    "runs": (
        "system",
        "mode",
        "as_of",
        "config_hash",
        "git_commit",
        "sessions_fetched",
        "signals_total",
        "new_signals",
        "new_events",
        "open_positions",
        "conflicts",
        "recorded_on",
    ),
    "warnings": ("system", "mode", "as_of", "level", "message", "recorded_on"),
}

LEDGER_CSV_FILENAMES = tuple(f"{name}.csv" for name in LEDGER_COLUMNS)
LEDGER_FILENAMES = LEDGER_CSV_FILENAMES + ("config_lock.json",)
_UNSAFE_PARTS = frozenset(
    {
        ".env",
        ".git",
        "secrets",
        "secret",
        "credentials",
        "tokens",
        "token",
    }
)
_ENV_ROOT_KEYS = ("STAGE2_FORWARD_ROOT", "TRADINGBOT_STAGE2_FORWARD_ROOT")
_DEFAULT_ROOT = Path("/workspace/tb_forward_paper")


def _skill_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def _repo_dir() -> Path:
    return _skill_dir().parent


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        if not math.isfinite(number):
            return None
        return number
    text = str(value).strip()
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    if not math.isfinite(number):
        return None
    return number


def _text(row: dict[str, Any], key: str) -> str:
    value = row.get(key)
    if value is None:
        return ""
    return str(value).strip()


def _unsafe_path(path: Path) -> bool:
    try:
        resolved = path.expanduser().resolve()
    except (OSError, RuntimeError):
        return True
    parts = [part.lower() for part in resolved.parts]
    name = resolved.name.lower()
    if name.startswith(".env") or name.endswith(".pem") or "secret" in name:
        return True
    for part in parts:
        if part in _UNSAFE_PARTS or part.startswith(".env"):
            return True
        if "secret" in part or part.endswith(".pem"):
            return True
    return False


def _contained_in(path: Path, directory: Path) -> bool:
    try:
        path.resolve().relative_to(directory.resolve())
        return True
    except (OSError, RuntimeError, ValueError):
        return False


def candidate_roots() -> list[Path]:
    roots: list[Path] = []
    for key in _ENV_ROOT_KEYS:
        configured = os.environ.get(key, "").strip()
        if configured:
            roots.append(Path(configured))
            return roots
    roots.append(_DEFAULT_ROOT)
    roots.append(_repo_dir() / "data" / "stage2_forward_paper")
    return roots


def _ledger_dir(root: Path) -> Path | None:
    nested = root / "ledger"
    if nested.is_dir() and _has_ledger_files(nested):
        return nested
    if root.is_dir() and _has_ledger_files(root):
        return root
    return None


def _has_ledger_files(directory: Path) -> bool:
    return any((directory / name).is_file() for name in LEDGER_CSV_FILENAMES)


def _read_csv(path: Path, columns: tuple[str, ...], *, ledger_dir: Path) -> list[dict[str, str]]:
    if path.exists():
        try:
            resolved = path.resolve()
        except (OSError, RuntimeError) as exc:
            raise csv.Error("unreadable ledger path") from exc
        if _unsafe_path(resolved) or not _contained_in(resolved, ledger_dir):
            raise csv.Error("unsafe ledger file")
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        if not fieldnames:
            return []
        missing = [column for column in columns if column not in fieldnames]
        if missing:
            raise csv.Error("ledger csv is missing required columns")
        rows: list[dict[str, str]] = []
        for raw in reader:
            row = {column: str(raw.get(column, "") or "") for column in columns}
            rows.append(row)
        return rows


def _keep_row(row: dict[str, str]) -> bool:
    system = _text(row, "system")
    mode = _text(row, "mode")
    if system and system != SYSTEM:
        return False
    if mode and mode != FORWARD_MODE:
        return False
    return True


def _closed_trades(events: list[dict[str, str]]) -> list[dict[str, Any]]:
    closed: list[dict[str, Any]] = []
    for row in events:
        if not _keep_row(row):
            continue
        if _text(row, "event") != "exit":
            continue
        r_multiple = _number(row.get("r"))
        closed.append(
            {
                "symbol": _text(row, "symbol").upper(),
                "signal_date": _text(row, "signal_date"),
                "event_date": _text(row, "event_date"),
                "price": _number(row.get("price")),
                "shares": _number(row.get("shares")),
                "pnl": _number(row.get("pnl")),
                "r": r_multiple,
                "kind": _text(row, "kind"),
                "had_partial": _text(row, "had_partial"),
                "hold_days": _number(row.get("hold_days")),
                "recorded_on": _text(row, "recorded_on"),
            }
        )
    closed.sort(key=lambda item: (item["event_date"], item["recorded_on"], item["symbol"], item["signal_date"]))
    return closed


def _latest_as_of(rows: list[dict[str, str]]) -> str:
    dates = [_text(row, "as_of") for row in rows if _keep_row(row) and _text(row, "as_of")]
    return max(dates) if dates else ""


def _position_snapshot(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    kept = [row for row in rows if _keep_row(row)]
    as_of = _latest_as_of(kept)
    snapshot: list[dict[str, Any]] = []
    for row in kept:
        if as_of and _text(row, "as_of") != as_of:
            continue
        snapshot.append(
            {
                "symbol": _text(row, "symbol").upper(),
                "signal_date": _text(row, "signal_date"),
                "status": _text(row, "status"),
                "as_of": _text(row, "as_of"),
                "entry_date": _text(row, "entry_date"),
                "entry_fill": _number(row.get("entry_fill")),
                "shares": _number(row.get("shares")),
                "last_close": _number(row.get("last_close")),
                "mark_r": _number(row.get("mark_r")),
                "pnl": _number(row.get("pnl")),
                "had_partial": _text(row, "had_partial"),
                "addon_filled": _text(row, "addon_filled"),
                "stop": _number(row.get("stop")),
            }
        )
    snapshot.sort(key=lambda item: (item["status"], item["symbol"], item["signal_date"]))
    return snapshot


def _r_values(closed: list[dict[str, Any]]) -> list[float]:
    return [float(row["r"]) for row in closed if row.get("r") is not None]


def _drawdown(r_values: list[float]) -> tuple[float, float]:
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for value in r_values:
        equity += value
        if equity > peak:
            peak = equity
        drawdown = peak - equity
        if drawdown > max_dd:
            max_dd = drawdown
    return max_dd, peak - equity


def _loss_streaks(r_values: list[float]) -> tuple[int, int]:
    max_streak = 0
    current = 0
    for value in r_values:
        if value < 0:
            current += 1
            if current > max_streak:
                max_streak = current
        else:
            current = 0
    return max_streak, current


def _break_even_status(closed_count: int, cumulative_r: float | None) -> str:
    if closed_count <= 0 or cumulative_r is None:
        return "no_closed_trades"
    if cumulative_r > 0:
        return "above_breakeven"
    if cumulative_r < 0:
        return "below_breakeven"
    return "at_breakeven"


def _progress_pct(closed_count: int) -> float:
    return min(100.0, round(closed_count / TARGET_CLOSED_TRADES * 100, 1))


def _base_payload(*, status: str, reason: str = "", source: str | None = None) -> dict[str, Any]:
    return {
        "status": status,
        "reason": reason,
        "source": source,
        "system": SYSTEM,
        "paper_only": True,
        "live_approval_switch": False,
        "display_note": "Paper and display only. Not a live-approval switch.",
        "closed_trades_count": 0,
        "target_closed_trades": TARGET_CLOSED_TRADES,
        "progress_pct": 0.0,
        "reached_target": False,
        "cumulative_r": None,
        "break_even_status": "no_closed_trades",
        "win_rate": None,
        "avg_r": None,
        "profit_factor": None,
        "drawdown_from_peak_r": 0.0,
        "current_drawdown_from_peak_r": 0.0,
        "drawdown_kill_threshold_r": DRAWDOWN_KILL_THRESHOLD_R,
        "drawdown_killed": False,
        "max_consecutive_losses": 0,
        "current_consecutive_losses": 0,
        "loss_streak_kill_threshold": LOSS_STREAK_KILL_THRESHOLD,
        "loss_streak_killed": False,
        "overall_kill_triggered": False,
        "open_positions_count": 0,
        "pending_entries_count": 0,
        "total_signals_count": 0,
        "last_run_date": None,
        "warnings_count": 0,
        "recent_closed_trades": [],
        "open_positions": [],
    }


def summarize_ledger(
    *,
    signals: list[dict[str, str]],
    events: list[dict[str, str]],
    positions: list[dict[str, str]],
    runs: list[dict[str, str]],
    warnings: list[dict[str, str]],
    source: str | None = None,
) -> dict[str, Any]:
    closed = _closed_trades(events)
    if any(row.get("r") is None for row in closed):
        return _base_payload(
            status="unavailable",
            reason="Forward paper ledger has a closed trade without an R multiple.",
            source=source,
        )
    r_values = _r_values(closed)
    closed_count = len(closed)
    cumulative = sum(r_values) if r_values else None
    wins = [value for value in r_values if value > 0]
    losses = [value for value in r_values if value < 0]
    win_rate = (len(wins) / len(r_values)) if r_values else None
    avg_r = (sum(r_values) / len(r_values)) if r_values else None
    gross_loss = abs(sum(losses))
    profit_factor = (sum(wins) / gross_loss) if r_values and gross_loss > 0 else None
    max_dd, current_dd = _drawdown(r_values)
    max_streak, current_streak = _loss_streaks(r_values)
    drawdown_killed = max_dd >= DRAWDOWN_KILL_THRESHOLD_R
    loss_streak_killed = max_streak > LOSS_STREAK_KILL_THRESHOLD
    snapshot = _position_snapshot(positions)
    open_positions = [row for row in snapshot if row["status"] in {"open", "data_gap"}]
    pending = [row for row in snapshot if row["status"] == "pending_entry"]
    run_dates = [_text(row, "as_of") for row in runs if _keep_row(row) and _text(row, "as_of")]
    payload = _base_payload(status="ok", source=source)
    payload.update(
        {
            "closed_trades_count": closed_count,
            "progress_pct": _progress_pct(closed_count),
            "reached_target": closed_count >= TARGET_CLOSED_TRADES,
            "cumulative_r": cumulative,
            "break_even_status": _break_even_status(closed_count, cumulative if r_values else None),
            "win_rate": win_rate,
            "avg_r": avg_r,
            "profit_factor": profit_factor,
            "drawdown_from_peak_r": max_dd,
            "current_drawdown_from_peak_r": current_dd,
            "drawdown_killed": drawdown_killed,
            "max_consecutive_losses": max_streak,
            "current_consecutive_losses": current_streak,
            "loss_streak_killed": loss_streak_killed,
            "overall_kill_triggered": drawdown_killed or loss_streak_killed,
            "open_positions_count": len(open_positions),
            "pending_entries_count": len(pending),
            "total_signals_count": sum(1 for row in signals if _keep_row(row)),
            "last_run_date": max(run_dates) if run_dates else None,
            "warnings_count": sum(1 for row in warnings if _keep_row(row)),
            "recent_closed_trades": closed[-RECENT_CLOSED_LIMIT:],
            "open_positions": open_positions,
        }
    )
    return payload


def load_scorecard(root: Path | None = None) -> dict[str, Any]:
    """Load the first usable forward-paper ledger. Missing files stay unavailable."""
    roots = [Path(root)] if root is not None else candidate_roots()
    configured = root is not None or any(os.environ.get(key, "").strip() for key in _ENV_ROOT_KEYS)
    last_reason = "Forward paper ledger is not on this machine yet."
    for candidate in roots:
        if _unsafe_path(candidate):
            last_reason = "Forward paper ledger path is not allowed."
            if configured:
                return _base_payload(status="unavailable", reason=last_reason)
            continue
        if not candidate.exists():
            if configured:
                return _base_payload(status="unavailable", reason=last_reason, source=str(candidate))
            continue
        if not candidate.is_dir():
            last_reason = "Forward paper ledger path is not a directory."
            if configured:
                return _base_payload(status="unavailable", reason=last_reason)
            continue
        ledger = _ledger_dir(candidate)
        if ledger is None:
            last_reason = "Forward paper ledger files are not present yet."
            if configured:
                return _base_payload(status="unavailable", reason=last_reason, source=str(candidate))
            continue
        if _unsafe_path(ledger):
            return _base_payload(status="unavailable", reason="Forward paper ledger path is not allowed.")
        try:
            return summarize_ledger(
                signals=_read_csv(ledger / "signals.csv", LEDGER_COLUMNS["signals"], ledger_dir=ledger),
                events=_read_csv(ledger / "events.csv", LEDGER_COLUMNS["events"], ledger_dir=ledger),
                positions=_read_csv(ledger / "positions.csv", LEDGER_COLUMNS["positions"], ledger_dir=ledger),
                runs=_read_csv(ledger / "runs.csv", LEDGER_COLUMNS["runs"], ledger_dir=ledger),
                warnings=_read_csv(ledger / "warnings.csv", LEDGER_COLUMNS["warnings"], ledger_dir=ledger),
                source=str(ledger),
            )
        except (OSError, UnicodeError, csv.Error):
            return _base_payload(
                status="unavailable",
                reason="Forward paper ledger could not be read.",
                source=str(ledger),
            )
    return _base_payload(status="unavailable", reason=last_reason)
