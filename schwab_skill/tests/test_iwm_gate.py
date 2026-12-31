"""Read-only IWM gate: SMA200, sparkline history, fail-soft cache, and auth."""

from __future__ import annotations

import math
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.iwm_gate import RULE_LABEL, build_iwm_gate
from webapp.routes.iwm_gate import router


def _bdays(n: int, end: date = date(2026, 12, 30)) -> list[date]:
    days: list[date] = []
    cursor = end
    while len(days) < n:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor -= timedelta(days=1)
    days.reverse()
    return days


def _write_csv(path: Path, closes: list[float], end: date = date(2026, 12, 30)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    stamps = _bdays(len(closes), end=end)
    lines = ["date,close"]
    for stamp, close in zip(stamps, closes, strict=True):
        lines.append(f"{stamp.isoformat()},{close:.6f}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _write_parquet(path: Path, closes: list[float], end: date = date(2026, 12, 30)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    stamps = _bdays(len(closes), end=end)
    frame = pd.DataFrame({"close": closes}, index=pd.DatetimeIndex(stamps, name="Date"))
    frame.to_parquet(path)
    return path


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_risk_on_when_close_at_or_above_sma200(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    closes = [100.0] * 199 + [100.0]
    _write_csv(tmp_path / "IWM.csv", closes)
    monkeypatch.setenv("IWM_GATE_COMPACT_DIR", str(tmp_path))
    payload = build_iwm_gate()
    assert payload["status"] == "ok"
    assert payload["gate_open"] is True
    assert payload["state"] == "RISK_ON"
    assert payload["close"] == 100.0
    assert payload["sma200"] == 100.0
    assert payload["gap_pct"] == 0.0
    assert payload["display_only"] is True
    assert payload["places_order"] is False
    assert payload["rule_label"] == RULE_LABEL


def test_cash_when_close_below_sma200(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    closes = [110.0] * 199 + [90.0]
    _write_parquet(tmp_path / "eod_extra" / "IWM.parquet", closes)
    monkeypatch.setenv("IWM_GATE_COMPACT_DIR", str(tmp_path))
    payload = build_iwm_gate()
    sma = (110.0 * 199 + 90.0) / 200.0
    assert payload["status"] == "ok"
    assert payload["gate_open"] is False
    assert payload["state"] == "CASH"
    assert payload["close"] == 90.0
    assert payload["sma200"] == round(sma, 2)
    assert payload["gap_dollars"] == round(90.0 - sma, 2)
    assert payload["gap_pct"] == round(((90.0 / sma) - 1.0) * 100.0, 2)


def test_dec_30_like_numbers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 199 sessions at X plus last close 262.43 so SMA200 rounds to 280.65.
    target_sma = 280.65
    last_close = 262.43
    prior = ((target_sma * 200.0) - last_close) / 199.0
    closes = [prior] * 199 + [last_close]
    _write_csv(tmp_path / "IWM.csv", closes)
    monkeypatch.setenv("IWM_GATE_COMPACT_DIR", str(tmp_path))
    payload = build_iwm_gate(history_days=60)
    sma = (prior * 199 + last_close) / 200.0
    assert payload["status"] == "ok"
    assert payload["as_of"] == "2026-12-30"
    assert payload["close"] == 262.43
    assert payload["sma200"] == 280.65
    assert payload["sma200"] == round(sma, 2)
    assert payload["gap_pct"] == -6.49
    assert payload["gap_pct"] == round(((last_close / sma) - 1.0) * 100.0, 2)
    assert payload["gap_dollars"] == -18.22
    assert payload["gap_dollars"] == round(last_close - sma, 2)
    assert payload["gate_open"] is False
    assert payload["state"] == "CASH"
    assert payload["history"][-1]["date"] == "2026-12-30"
    assert payload["history"][-1]["close"] == 262.43


def test_insufficient_history_under_200_sessions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_csv(tmp_path / "IWM.csv", [100.0] * 199)
    monkeypatch.setenv("IWM_GATE_COMPACT_DIR", str(tmp_path))
    payload = build_iwm_gate()
    assert payload["status"] == "insufficient_history"
    assert payload["sma200"] is None
    assert payload["gate_open"] is None
    assert payload["history"] == []
    assert payload["close"] == 100.0
    assert payload["bars"] == 199


def test_missing_cache_fail_soft(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IWM_GATE_COMPACT_DIR", str(tmp_path / "missing"))
    payload = build_iwm_gate()
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "cache_missing"
    assert payload["close"] is None
    assert payload["display_only"] is True


def test_unreadable_cache_fail_soft(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "IWM.csv"
    path.write_text("date,close\n2026-12-30,nan\n", encoding="utf-8")
    monkeypatch.setenv("IWM_GATE_COMPACT_DIR", str(tmp_path))
    payload = build_iwm_gate()
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "cache_unreadable"
    assert payload["sma200"] is None
    assert payload["gate_open"] is None
    assert payload["display_only"] is True


def test_sma200_matches_fsum_of_last_200_closes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # A 0.01 ramp lands on x.xx5 means. A drifting running sum rounded SMA200 to the wrong cent.
    closes = [float(f"{100.0 + (i * 0.01):.6f}") for i in range(260)]
    _write_csv(tmp_path / "IWM.csv", closes)
    monkeypatch.setenv("IWM_GATE_COMPACT_DIR", str(tmp_path))
    payload = build_iwm_gate(history_days=60)
    expected = round(math.fsum(closes[-200:]) / 200.0, 2)
    assert payload["status"] == "ok"
    assert payload["sma200"] == expected
    assert payload["close"] == round(closes[-1], 2)
    last_window_start = len(closes) - 60
    for offset, point in enumerate(payload["history"]):
        idx = last_window_start + offset
        window = closes[idx - 199 : idx + 1]
        assert point["sma200"] == round(math.fsum(window) / 200.0, 2)
        assert point["close"] == round(closes[idx], 2)


def test_exactly_200_sessions_opens_or_closes_without_full_sparkline_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_csv(tmp_path / "IWM.csv", [100.0] * 200)
    monkeypatch.setenv("IWM_GATE_COMPACT_DIR", str(tmp_path))
    payload = build_iwm_gate(history_days=60)
    assert payload["status"] == "ok"
    assert payload["bars"] == 200
    assert payload["sma200"] == 100.0
    assert payload["gate_open"] is True
    assert payload["state"] == "RISK_ON"
    assert len(payload["history"]) == 1
    assert payload["days_in_current_state"] == 1


def test_gate_compares_unrounded_close_to_sma200(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_csv(tmp_path / "IWM.csv", [100.0] * 199 + [99.999])
    monkeypatch.setenv("IWM_GATE_COMPACT_DIR", str(tmp_path))
    payload = build_iwm_gate()
    assert payload["close"] == 100.0
    assert payload["sma200"] == 100.0
    assert payload["gap_pct"] == 0.0
    assert payload["gap_dollars"] == 0.0
    assert payload["gate_open"] is False
    assert payload["state"] == "CASH"
    assert math.copysign(1.0, payload["gap_pct"]) == 1.0


def test_history_days_and_sparkline_points(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    closes = [100.0 + (i * 0.01) for i in range(260)]
    _write_csv(tmp_path / "IWM.csv", closes)
    monkeypatch.setenv("IWM_GATE_COMPACT_DIR", str(tmp_path))
    payload = build_iwm_gate(history_days=60)
    assert payload["status"] == "ok"
    assert len(payload["history"]) == 60
    assert payload["history"][0]["sma200"] is not None
    client = _client()
    too_small = client.get("/api/iwm-gate", params={"history_days": 9})
    too_big = client.get("/api/iwm-gate", params={"history_days": 253})
    ok = client.get("/api/iwm-gate", params={"history_days": 10})
    assert too_small.status_code == 422
    assert too_big.status_code == 422
    assert ok.status_code == 200
    assert ok.json()["ok"] is True
    assert len(ok.json()["data"]["history"]) == 10


def test_days_in_current_state_counts_the_open_or_closed_streak(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 200 sessions at 100, then 5 sessions at 90 so the gate stays closed for 5 days
    # once SMA has rolled. After the first 90 print, SMA is still near 100.
    closes = [100.0] * 200 + [90.0] * 5
    _write_csv(tmp_path / "IWM.csv", closes)
    monkeypatch.setenv("IWM_GATE_COMPACT_DIR", str(tmp_path))
    payload = build_iwm_gate()
    assert payload["state"] == "CASH"
    assert payload["days_in_current_state"] == 5

    recovered = [100.0] * 200 + [90.0] * 5 + [120.0] * 3
    _write_csv(tmp_path / "IWM.csv", recovered)
    opened = build_iwm_gate()
    assert opened["state"] == "RISK_ON"
    assert opened["days_in_current_state"] == 3


def test_route_returns_envelope_and_is_get_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_csv(tmp_path / "IWM.csv", [100.0] * 200)
    monkeypatch.setenv("IWM_GATE_COMPACT_DIR", str(tmp_path))
    client = _client()
    got = client.get("/api/iwm-gate")
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    assert body["data"]["symbol"] == "IWM"
    assert body["data"]["status"] == "ok"
    assert client.post("/api/iwm-gate").status_code == 405
    main_src = (Path(__file__).resolve().parents[1] / "webapp" / "main.py").read_text(encoding="utf-8")
    assert "app.include_router(iwm_gate_router)" in main_src


@pytest.mark.raw_auth
def test_route_requires_api_key_when_render_auth_is_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_csv(tmp_path / "IWM.csv", [100.0] * 200)
    monkeypatch.setenv("IWM_GATE_COMPACT_DIR", str(tmp_path))
    monkeypatch.setenv("RENDER", "1")
    monkeypatch.setenv("WEB_API_KEY", "iwm-gate-operator-key")
    client = _client()
    denied = client.get("/api/iwm-gate")
    assert denied.status_code in {401, 403}
    allowed = client.get("/api/iwm-gate", headers={"X-API-Key": "iwm-gate-operator-key"})
    assert allowed.status_code == 200
    assert allowed.json()["ok"] is True
    assert allowed.json()["data"]["state"] == "RISK_ON"
