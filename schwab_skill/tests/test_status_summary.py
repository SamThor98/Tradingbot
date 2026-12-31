"""Status summary keeps connection clocks and drops full scan blobs."""

from __future__ import annotations

from fastapi.testclient import TestClient

from webapp.main import _SCAN_STALE_AFTER_SEC, _status_summary, app


def test_status_summary_drops_diagnostics_and_nested_signal_blobs() -> None:
    payload = {
        "market_token_ok": True,
        "last_scan": {
            "at": "2026-12-29T14:47:00Z",
            "signals_found": 2,
            "signals": [{"ticker": "UFPT", "signal_score": 81, "nested": {"blob": "x" * 40}}],
            "shortlist_signals": [{"ticker": "JAKK", "signal_score": 70, "nested": {"blob": "y" * 40}}],
            "diagnostics": {"shadow_tickers": ["UFPT"], "entry_timing_blocked": 1},
            "diagnostics_summary": {"entry_timing_blocked": 1},
        },
    }
    summary = _status_summary(payload)
    assert summary["view"] == "summary"
    assert summary["market_token_ok"] is True
    last = summary["last_scan"]
    assert isinstance(last, dict)
    assert last["at"] == "2026-12-29T14:47:00Z"
    signals = last["signals"]
    assert isinstance(signals, list)
    first = signals[0]
    assert isinstance(first, dict)
    assert first["ticker"] == "UFPT"
    assert "nested" not in first
    assert "diagnostics" not in last
    diagnostics_summary = last["diagnostics_summary"]
    assert isinstance(diagnostics_summary, dict)
    assert diagnostics_summary["entry_timing_blocked"] == 1
    original = payload["last_scan"]
    assert isinstance(original, dict)
    diagnostics = original["diagnostics"]
    assert isinstance(diagnostics, dict)
    assert diagnostics["shadow_tickers"] == ["UFPT"]


def test_status_summary_keeps_health_freshness_and_progress_fields() -> None:
    payload = {
        "market_token_ok": True,
        "account_token_ok": False,
        "market_state": "Connected",
        "account_state": "Disconnected",
        "checked_at": "2026-12-29T18:07:48Z",
        "validation_status": {"passed": False, "progress_pct": 40, "run_status": "running"},
        "schwab_token_health": {"market": "ok"},
        "provenance": {
            "kind": "cached",
            "as_of": "2026-12-29T14:47:00Z",
            "stale": True,
            "stale_after_sec": 3600,
        },
        "last_scan": {
            "at": "2026-12-29T14:47:00Z",
            "job_id": "abc",
            "signals_found": 2,
            "signals": [{"ticker": "UFPT", "signal_score": 81}],
            "diagnostics": {"entry_timing_blocked": 1},
            "diagnostics_summary": {"entry_timing_blocked": 1},
            "strategy_summary": {"stage2": 2},
        },
    }
    summary = _status_summary(payload)
    assert summary["market_token_ok"] is True
    assert summary["account_token_ok"] is False
    assert summary["checked_at"] == "2026-12-29T18:07:48Z"
    assert summary["validation_status"]["progress_pct"] == 40
    assert summary["schwab_token_health"]["market"] == "ok"
    assert summary["provenance"]["as_of"] == "2026-12-29T14:47:00Z"
    assert summary["provenance"]["stale"] is True
    assert summary["provenance"]["stale_after_sec"] == 3600
    last = summary["last_scan"]
    assert last["at"] == "2026-12-29T14:47:00Z"
    assert last["signals_found"] == 2
    assert last["diagnostics_summary"]["entry_timing_blocked"] == 1
    assert last["strategy_summary"]["stage2"] == 2
    assert "diagnostics" not in last
    original = payload["last_scan"]
    assert isinstance(original, dict)
    diagnostics = original["diagnostics"]
    assert isinstance(diagnostics, dict)
    assert diagnostics["entry_timing_blocked"] == 1
    assert "view" not in payload


def test_status_and_scan_status_use_3600s_scan_budget() -> None:
    assert _SCAN_STALE_AFTER_SEC == 3600
    client = TestClient(app)
    status = client.get("/api/status?view=summary")
    assert status.status_code == 200
    status_body = status.json()
    assert status_body["ok"] is True
    provenance = (status_body.get("data") or {}).get("provenance") or {}
    last_scan = (status_body.get("data") or {}).get("last_scan") or {}
    if last_scan.get("at"):
        assert provenance.get("stale_after_sec") == 3600
        assert provenance.get("as_of") == last_scan.get("at")
    else:
        assert provenance.get("stale_after_sec") is None
        assert provenance.get("as_of") is None

    scan = client.get("/api/scan/status?view=summary")
    assert scan.status_code == 200
    scan_body = scan.json()
    assert scan_body["ok"] is True
    scan_data = scan_body.get("data") or {}
    scan_prov = scan_data.get("provenance") or {}
    scan_at = (scan_data.get("last_scan") or {}).get("at") or scan_data.get("finished_at")
    if scan_at:
        assert scan_prov.get("stale_after_sec") == 3600
        assert scan_prov.get("as_of") == scan_at
    else:
        assert scan_prov.get("as_of") is None
