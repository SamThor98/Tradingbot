"""Read-only catalyst scorecard: excess over SPY, first read at 24 resolved calls."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.catalyst_scorecard import (
    FIRST_READ_RESOLVED,
    cumulative_return,
    excess_over_spy,
    load_scorecard,
    summarize_calls,
)
from webapp.routes.catalyst_scorecard import router


def _returns(stock_step: float, spy_step: float = 0.0) -> dict:
    return {
        "ticker": "NVDA",
        "event_date": "2026-01-06",
        "event": "earnings",
        "stock_returns": [stock_step] * 20,
        "spy_returns": [spy_step] * 20,
    }


def test_excess_needs_twenty_sessions_and_is_stock_minus_spy() -> None:
    assert excess_over_spy([0.01] * 19, [0.0] * 19) is None
    stock = cumulative_return([0.01] * 20)
    spy = cumulative_return([0.002] * 20)
    assert excess_over_spy([0.01] * 20, [0.002] * 20) == pytest.approx(stock - spy)
    assert excess_over_spy([0.01] * 25, [0.0] * 25) == pytest.approx(cumulative_return([0.01] * 20))


def test_precomputed_zero_is_a_resolved_call_and_short_windows_are_not() -> None:
    rows = summarize_calls(
        [
            {"ticker": "A", "event_date": "2026-01-02", "excess_return_20d": 0.0},
            {"ticker": "B", "event_date": "2026-01-03", "excess_return_20d": 0.1, "sessions_observed": 7},
            {"ticker": "C", "event_date": "2026-01-04", "excess_return_20d": 0.2, "resolved": False},
        ]
    )
    assert rows["resolved_count"] == 1
    assert rows["calls"][0]["excess_return_20d"] == 0.0
    assert rows["ready"] is False
    assert rows["mean_excess_return_20d"] is None


def test_first_read_waits_for_24_resolved_calls() -> None:
    early = summarize_calls(
        [_returns(0.01) | {"ticker": f"N{i}", "event_date": f"2026-01-{i + 1:02d}"} for i in range(23)]
    )
    assert early["resolved_count"] == 23
    assert early["ready"] is False
    assert early["mean_excess_return_20d"] is None
    assert early["first_read_at"] == FIRST_READ_RESOLVED

    full = summarize_calls(
        [_returns(0.01, 0.0) | {"ticker": f"N{i}", "event_date": f"2026-02-{i + 1:02d}"} for i in range(24)]
    )
    assert full["ready"] is True
    assert full["resolved_count"] == 24
    assert full["mean_excess_return_20d"] == pytest.approx(excess_over_spy([0.01] * 20, [0.0] * 20))


def test_missing_file_is_empty_and_a_bad_file_is_an_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CATALYST_SCORECARD_PATH", raising=False)
    empty = load_scorecard(tmp_path)
    assert empty["empty"] is True
    assert empty["call_count"] == 0
    assert empty["mean_excess_return_20d"] is None

    journal = tmp_path / "data"
    journal.mkdir()
    (journal / "catalyst_journal.json").write_text(json.dumps([_returns(0.01)]), encoding="utf-8")
    loaded = load_scorecard(tmp_path)
    assert loaded["empty"] is False
    assert loaded["source"] == "catalyst_journal.json"
    assert loaded["resolved_count"] == 1

    monkeypatch.setenv("CATALYST_SCORECARD_PATH", str(tmp_path / "not-json.txt"))
    refused = load_scorecard(tmp_path)
    assert "JSON" in refused["error"]

    bad = tmp_path / "score.json"
    bad.write_text("{", encoding="utf-8")
    monkeypatch.setenv("CATALYST_SCORECARD_PATH", str(bad))
    unreadable = load_scorecard(tmp_path)
    assert unreadable["error"]
    assert unreadable["mean_excess_return_20d"] is None


def test_route_is_get_only_and_returns_the_summary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "pytest-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    path = tmp_path / "catalyst_scorecard.json"
    path.write_text(json.dumps({"calls": [_returns(0.01)]}), encoding="utf-8")
    monkeypatch.setenv("CATALYST_SCORECARD_PATH", str(path))
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    got = client.get("/api/catalyst-scorecard")
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    assert body["data"]["resolved_count"] == 1
    assert body["data"]["ready"] is False
    assert client.post("/api/catalyst-scorecard").status_code == 405
