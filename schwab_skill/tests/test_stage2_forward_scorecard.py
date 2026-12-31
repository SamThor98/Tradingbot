"""Read-only Stage 2 v4 forward paper scorecard: progress, kill checks, auth."""

from __future__ import annotations

import csv
import os
import subprocess
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.stage2_forward_scorecard import (
    DRAWDOWN_KILL_THRESHOLD_R,
    LEDGER_COLUMNS,
    LOSS_STREAK_KILL_THRESHOLD,
    TARGET_CLOSED_TRADES,
    load_scorecard,
    summarize_ledger,
)
from research.stage2_forward import LEDGER_FILES
from webapp.routes.stage2_forward_scorecard import router


def _write_csv(path: Path, name: str, rows: list[dict[str, object]]) -> None:
    columns = LEDGER_COLUMNS[name]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(columns))
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in columns})


def _ledger(tmp_path: Path) -> Path:
    ledger = tmp_path / "ledger"
    ledger.mkdir()
    return ledger


def _exit_row(index: int, r_multiple: float, *, event_date: str | None = None) -> dict[str, object]:
    day = event_date or f"2026-12-{index + 10:02d}"
    return {
        "system": "stage2_v4",
        "mode": "forward",
        "symbol": f"T{index:02d}",
        "signal_date": f"2026-12-{index + 1:02d}",
        "event": "exit",
        "event_date": day,
        "price": 10 + index,
        "shares": 10,
        "pnl": r_multiple * 100,
        "r": r_multiple,
        "kind": "trail",
        "had_partial": "False",
        "hold_days": 5,
        "detail": "synthetic",
        "recorded_on": f"{day}T18:30:00",
    }


def _run_row(as_of: str = "2026-12-30") -> dict[str, object]:
    return {
        "system": "stage2_v4",
        "mode": "forward",
        "as_of": as_of,
        "config_hash": "abc",
        "git_commit": "deadbee",
        "sessions_fetched": 1,
        "signals_total": 2,
        "new_signals": 1,
        "new_events": 0,
        "open_positions": 1,
        "conflicts": 0,
        "recorded_on": f"{as_of}T18:30:00",
    }


def _signal_row(symbol: str = "AAA") -> dict[str, object]:
    return {
        "system": "stage2_v4",
        "mode": "forward",
        "symbol": symbol,
        "signal_date": "2026-12-11",
        "signal_close": 20,
        "stop": 18,
        "base_high": 19,
        "base_low": 16,
        "recorded_on": "2026-12-11T18:30:00",
    }


def _position_row(*, status: str = "open", as_of: str = "2026-12-30", symbol: str = "AAA") -> dict[str, object]:
    return {
        "system": "stage2_v4",
        "mode": "forward",
        "as_of": as_of,
        "symbol": symbol,
        "signal_date": "2026-12-11",
        "status": status,
        "entry_date": "2026-12-12",
        "entry_fill": 20.1,
        "shares": 10,
        "last_close": 21,
        "mark_r": 0.4,
        "pnl": 9,
        "had_partial": "False",
        "addon_filled": "False",
        "stop": 18,
        "recorded_on": f"{as_of}T18:30:00",
    }


def test_ledger_columns_match_forward_tracker_schema() -> None:
    for name, columns in LEDGER_COLUMNS.items():
        assert list(columns) == LEDGER_FILES[name][0]


def test_missing_ledger_is_unavailable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("STAGE2_FORWARD_ROOT", raising=False)
    monkeypatch.delenv("TRADINGBOT_STAGE2_FORWARD_ROOT", raising=False)
    missing = load_scorecard(tmp_path / "no-such-ledger")
    assert missing["status"] == "unavailable"
    assert missing["paper_only"] is True
    assert missing["live_approval_switch"] is False
    assert missing["closed_trades_count"] == 0
    assert missing["break_even_status"] == "no_closed_trades"
    assert missing["recent_closed_trades"] == []


def test_zero_closed_trades_with_runs_and_signals(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    _write_csv(ledger / "signals.csv", "signals", [_signal_row(), _signal_row("BBB")])
    _write_csv(ledger / "events.csv", "events", [])
    _write_csv(
        ledger / "positions.csv",
        "positions",
        [
            _position_row(status="open", as_of="2026-12-29", symbol="OLD"),
            _position_row(status="open", as_of="2026-12-30", symbol="AAA"),
            _position_row(status="pending_entry", as_of="2026-12-30", symbol="BBB"),
        ],
    )
    _write_csv(ledger / "runs.csv", "runs", [_run_row("2026-12-29"), _run_row("2026-12-30")])
    _write_csv(
        ledger / "warnings.csv",
        "warnings",
        [{"system": "stage2_v4", "mode": "forward", "as_of": "2026-12-30", "level": "data", "message": "gap"}],
    )
    payload = load_scorecard(tmp_path)
    assert payload["status"] == "ok"
    assert payload["closed_trades_count"] == 0
    assert payload["progress_pct"] == 0.0
    assert payload["reached_target"] is False
    assert payload["cumulative_r"] is None
    assert payload["win_rate"] is None
    assert payload["profit_factor"] is None
    assert payload["total_signals_count"] == 2
    assert payload["last_run_date"] == "2026-12-30"
    assert payload["warnings_count"] == 1
    assert payload["open_positions_count"] == 1
    assert payload["pending_entries_count"] == 1
    assert payload["open_positions"][0]["symbol"] == "AAA"
    assert payload["overall_kill_triggered"] is False


def test_ten_closed_trades_above_and_below_breakeven(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    winners = [_exit_row(i, 0.5) for i in range(10)]
    _write_csv(ledger / "events.csv", "events", winners)
    above = load_scorecard(tmp_path)
    assert above["closed_trades_count"] == 10
    assert above["reached_target"] is True
    assert above["progress_pct"] == 100.0
    assert above["target_closed_trades"] == TARGET_CLOSED_TRADES
    assert above["cumulative_r"] == pytest.approx(5.0)
    assert above["break_even_status"] == "above_breakeven"
    assert above["win_rate"] == pytest.approx(1.0)
    assert above["avg_r"] == pytest.approx(0.5)
    assert above["profit_factor"] is None
    assert len(above["recent_closed_trades"]) == 10

    losers = [_exit_row(i, -0.4) for i in range(12)]
    _write_csv(ledger / "events.csv", "events", losers)
    below = load_scorecard(tmp_path)
    assert below["closed_trades_count"] == 12
    assert below["progress_pct"] == 100.0
    assert below["cumulative_r"] == pytest.approx(-4.8)
    assert below["break_even_status"] == "below_breakeven"
    assert below["win_rate"] == pytest.approx(0.0)
    assert below["profit_factor"] == pytest.approx(0.0)
    assert len(below["recent_closed_trades"]) == 10


def test_drawdown_kill_at_18_7_is_safe_and_18_8_is_killed() -> None:
    safe = summarize_ledger(
        signals=[],
        events=[
            {column: str(_exit_row(0, 1.0).get(column, "")) for column in LEDGER_COLUMNS["events"]},
            {column: str(_exit_row(1, -18.7).get(column, "")) for column in LEDGER_COLUMNS["events"]},
        ],
        positions=[],
        runs=[],
        warnings=[],
    )
    assert safe["drawdown_from_peak_r"] == pytest.approx(18.7)
    assert safe["drawdown_kill_threshold_r"] == DRAWDOWN_KILL_THRESHOLD_R
    assert safe["drawdown_killed"] is False
    assert safe["overall_kill_triggered"] is False

    killed = summarize_ledger(
        signals=[],
        events=[
            {column: str(_exit_row(0, 1.0).get(column, "")) for column in LEDGER_COLUMNS["events"]},
            {column: str(_exit_row(1, -18.8).get(column, "")) for column in LEDGER_COLUMNS["events"]},
        ],
        positions=[],
        runs=[],
        warnings=[],
    )
    assert killed["drawdown_from_peak_r"] == pytest.approx(18.8)
    assert killed["current_drawdown_from_peak_r"] == pytest.approx(18.8)
    assert killed["drawdown_killed"] is True
    assert killed["overall_kill_triggered"] is True


def test_loss_streak_11_is_safe_and_12_is_killed() -> None:
    safe_events = [
        {column: str(_exit_row(i, -0.2).get(column, "")) for column in LEDGER_COLUMNS["events"]} for i in range(11)
    ]
    safe = summarize_ledger(signals=[], events=safe_events, positions=[], runs=[], warnings=[])
    assert safe["max_consecutive_losses"] == 11
    assert safe["loss_streak_kill_threshold"] == LOSS_STREAK_KILL_THRESHOLD
    assert safe["loss_streak_killed"] is False
    assert safe["overall_kill_triggered"] is False

    killed_events = [
        {column: str(_exit_row(i, -0.2).get(column, "")) for column in LEDGER_COLUMNS["events"]} for i in range(12)
    ]
    killed = summarize_ledger(signals=[], events=killed_events, positions=[], runs=[], warnings=[])
    assert killed["max_consecutive_losses"] == 12
    assert killed["current_consecutive_losses"] == 12
    assert killed["loss_streak_killed"] is True
    assert killed["overall_kill_triggered"] is True


def test_unsafe_env_path_is_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret = tmp_path / "secrets" / "ledger"
    secret.mkdir(parents=True)
    monkeypatch.setenv("STAGE2_FORWARD_ROOT", str(secret))
    payload = load_scorecard()
    assert payload["status"] == "unavailable"
    assert "not allowed" in payload["reason"]


def _dir_link(target: Path, link: Path) -> None:
    if os.name == "nt":
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            check=True,
            capture_output=True,
            text=True,
        )
        return
    link.symlink_to(target, target_is_directory=True)


def test_dotenv_and_traversal_paths_are_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dotenv_root = tmp_path / ".env"
    dotenv_root.mkdir()
    (dotenv_root / "ledger").mkdir()
    _write_csv(dotenv_root / "ledger" / "runs.csv", "runs", [_run_row()])
    blocked = load_scorecard(dotenv_root)
    assert blocked["status"] == "unavailable"
    assert "not allowed" in blocked["reason"]

    sneaky = tmp_path / "safe" / ".." / ".env"
    traversed = load_scorecard(sneaky)
    assert traversed["status"] == "unavailable"
    assert "not allowed" in traversed["reason"]

    monkeypatch.setenv("STAGE2_FORWARD_ROOT", str(tmp_path / "safe" / ".." / ".env"))
    env_blocked = load_scorecard()
    assert env_blocked["status"] == "unavailable"
    assert "not allowed" in env_blocked["reason"]


def test_junction_into_secrets_is_rejected(tmp_path: Path) -> None:
    secret = tmp_path / "secrets"
    secret.mkdir()
    _write_csv(secret / "events.csv", "events", [_exit_row(0, -20.0)])
    paper = tmp_path / "paper"
    paper.mkdir()
    _dir_link(secret, paper / "ledger")
    payload = load_scorecard(paper)
    assert payload["status"] == "unavailable"
    assert "not allowed" in payload["reason"]
    assert payload["closed_trades_count"] == 0
    assert payload["recent_closed_trades"] == []


def test_config_lock_alone_is_unavailable(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    (ledger / "config_lock.json").write_text("{}", encoding="utf-8")
    payload = load_scorecard(tmp_path)
    assert payload["status"] == "unavailable"
    assert payload["closed_trades_count"] == 0
    assert payload["paper_only"] is True


def test_mismatched_csv_headers_are_unavailable(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    (ledger / "events.csv").write_text("foo,bar\n1,2\n", encoding="utf-8")
    payload = load_scorecard(tmp_path)
    assert payload["status"] == "unavailable"
    assert "could not be read" in payload["reason"]
    assert payload["closed_trades_count"] == 0


def test_exit_without_r_multiple_is_unavailable(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path)
    row = _exit_row(0, -1.0)
    row["r"] = ""
    _write_csv(ledger / "events.csv", "events", [row])
    payload = load_scorecard(tmp_path)
    assert payload["status"] == "unavailable"
    assert "R multiple" in payload["reason"]
    assert payload["overall_kill_triggered"] is False
    summarized = summarize_ledger(
        signals=[],
        events=[{column: str(row.get(column, "")) for column in LEDGER_COLUMNS["events"]}],
        positions=[],
        runs=[],
        warnings=[],
    )
    assert summarized["status"] == "unavailable"


def test_drawdown_kill_uses_peak_to_trough_after_recovery() -> None:
    recovered_kill = summarize_ledger(
        signals=[],
        events=[
            {column: str(_exit_row(0, 2.0).get(column, "")) for column in LEDGER_COLUMNS["events"]},
            {column: str(_exit_row(1, -18.8).get(column, "")) for column in LEDGER_COLUMNS["events"]},
            {column: str(_exit_row(2, 10.0).get(column, "")) for column in LEDGER_COLUMNS["events"]},
        ],
        positions=[],
        runs=[],
        warnings=[],
    )
    assert recovered_kill["drawdown_from_peak_r"] == pytest.approx(18.8)
    assert recovered_kill["current_drawdown_from_peak_r"] == pytest.approx(8.8)
    assert recovered_kill["drawdown_killed"] is True
    assert recovered_kill["overall_kill_triggered"] is True

    recovered_safe = summarize_ledger(
        signals=[],
        events=[
            {column: str(_exit_row(0, 2.0).get(column, "")) for column in LEDGER_COLUMNS["events"]},
            {column: str(_exit_row(1, -18.7).get(column, "")) for column in LEDGER_COLUMNS["events"]},
            {column: str(_exit_row(2, 10.0).get(column, "")) for column in LEDGER_COLUMNS["events"]},
        ],
        positions=[],
        runs=[],
        warnings=[],
    )
    assert recovered_safe["drawdown_from_peak_r"] == pytest.approx(18.7)
    assert recovered_safe["current_drawdown_from_peak_r"] == pytest.approx(8.7)
    assert recovered_safe["drawdown_killed"] is False
    assert recovered_safe["overall_kill_triggered"] is False


def test_loss_streak_resets_after_a_non_loss_and_kills_only_above_11() -> None:
    events = [
        {column: str(_exit_row(i, -0.2).get(column, "")) for column in LEDGER_COLUMNS["events"]} for i in range(11)
    ]
    events.append({column: str(_exit_row(11, 0.4).get(column, "")) for column in LEDGER_COLUMNS["events"]})
    events.extend(
        {column: str(_exit_row(12 + i, -0.2).get(column, "")) for column in LEDGER_COLUMNS["events"]} for i in range(11)
    )
    safe = summarize_ledger(signals=[], events=events, positions=[], runs=[], warnings=[])
    assert safe["max_consecutive_losses"] == 11
    assert safe["current_consecutive_losses"] == 11
    assert safe["loss_streak_killed"] is False

    events.append({column: str(_exit_row(23, -0.2).get(column, "")) for column in LEDGER_COLUMNS["events"]})
    killed = summarize_ledger(signals=[], events=events, positions=[], runs=[], warnings=[])
    assert killed["max_consecutive_losses"] == 12
    assert killed["loss_streak_killed"] is True
    assert killed["overall_kill_triggered"] is True


def test_route_returns_summary_and_enforces_auth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ledger = _ledger(tmp_path)
    _write_csv(ledger / "events.csv", "events", [_exit_row(0, 1.2)])
    _write_csv(ledger / "runs.csv", "runs", [_run_row()])
    monkeypatch.setenv("STAGE2_FORWARD_ROOT", str(tmp_path))
    monkeypatch.setenv("WEB_API_KEY", "pytest-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    got = client.get("/api/stage2-forward-scorecard")
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    assert body["data"]["closed_trades_count"] == 1
    assert body["data"]["paper_only"] is True
    assert body["data"]["live_approval_switch"] is False
    assert client.post("/api/stage2-forward-scorecard").status_code == 405


@pytest.mark.raw_auth
def test_route_requires_operator_auth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ledger = _ledger(tmp_path)
    _write_csv(ledger / "runs.csv", "runs", [_run_row()])
    monkeypatch.setenv("STAGE2_FORWARD_ROOT", str(tmp_path))
    monkeypatch.setenv("WEB_API_KEY", "wave5-forward-key")
    monkeypatch.delenv("RENDER", raising=False)
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    denied = client.get("/api/stage2-forward-scorecard")
    assert denied.status_code in {401, 503}
    allowed = client.get("/api/stage2-forward-scorecard", headers={"X-API-Key": "wave5-forward-key"})
    assert allowed.status_code == 200
    assert allowed.json()["ok"] is True
    assert allowed.json()["data"]["status"] == "ok"
