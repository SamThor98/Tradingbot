"""Offline tests for the $0 platform data-stream refresh runner and status API."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from platform_refresh import (
    EDGAR_MAX_RPS,
    EDGAR_USER_AGENT,
    EXIT_BLOCKED,
    EXIT_OK,
    EXIT_USAGE,
    STATUS_OK,
    STATUS_PLANNED,
    STATUS_SKIPPED,
    STATUS_UNAVAILABLE,
    RateLimiter,
    RefreshRequest,
    build_status,
    default_cache_dir,
    in_quiet_window,
    main,
    run_refresh,
)
from webapp.routes.platform_refresh import router

CHICAGO = ZoneInfo("America/Chicago")
SKILL_DIR = Path(__file__).resolve().parents[1]


def _ct(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=CHICAGO)


def _request(tmp_path: Path, **kwargs: object) -> RefreshRequest:
    payload: dict[str, object] = {
        "streams": "all",
        "universe": "tickers",
        "tickers": ("AAPL", "MSFT"),
        "cache_dir": tmp_path,
        "skill_dir": tmp_path,
        "respect_market_window": True,
    }
    payload.update(kwargs)
    return RefreshRequest(**payload)


def _status_app() -> FastAPI:
    app = FastAPI()
    app.include_router(router)
    return app


def test_quiet_window_blocks_weekday_afternoon() -> None:
    assert in_quiet_window(_ct(2026, 12, 31, 15, 30)) is True
    assert in_quiet_window(_ct(2026, 12, 31, 15, 0)) is True
    assert in_quiet_window(_ct(2026, 12, 31, 16, 45)) is True


def test_quiet_window_allows_evening_weekend_and_holiday() -> None:
    assert in_quiet_window(_ct(2026, 12, 31, 19, 0)) is False
    assert in_quiet_window(_ct(2026, 12, 31, 14, 59)) is False
    assert in_quiet_window(_ct(2026, 12, 31, 16, 46)) is False
    assert in_quiet_window(_ct(2026, 12, 26, 15, 30)) is False  # Saturday
    assert in_quiet_window(_ct(2026, 12, 25, 15, 30)) is False  # Christmas Friday


def test_refresh_refuses_heavy_work_during_quiet_window(tmp_path: Path) -> None:
    outcome = run_refresh(_request(tmp_path, now=_ct(2026, 12, 31, 15, 30), dry_run=False))
    assert outcome.blocked is True
    assert outcome.exit_code == EXIT_BLOCKED
    assert outcome.reason == "quiet_window"
    assert not (tmp_path / "refresh_manifest.json").exists()


def test_force_window_allows_refresh_during_quiet_window(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("platform_refresh.load_adapter", lambda stream: None)
    outcome = run_refresh(_request(tmp_path, now=_ct(2026, 12, 31, 15, 30), force_window=True, streams="fred"))
    assert outcome.blocked is False
    assert outcome.exit_code == EXIT_OK
    assert outcome.streams["fred"]["status"] == STATUS_UNAVAILABLE


def test_evening_refresh_is_allowed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("platform_refresh.load_adapter", lambda stream: None)
    outcome = run_refresh(_request(tmp_path, now=_ct(2026, 12, 31, 19, 0), streams="form4"))
    assert outcome.blocked is False
    assert outcome.streams["form4"]["status"] == STATUS_UNAVAILABLE
    assert outcome.streams["form4"]["cost_usd"] == 0.0


def test_dry_run_plans_without_calling_adapters(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def boom(stream: str):
        def _inner(**kwargs: object) -> dict[str, object]:
            calls.append(stream)
            raise AssertionError("dry-run must not invoke adapters")

        return _inner, "fake.refresh"

    monkeypatch.setattr("platform_refresh.load_adapter", boom)
    outcome = run_refresh(_request(tmp_path, now=_ct(2026, 12, 31, 19, 0), dry_run=True, streams="sec"))
    assert outcome.dry_run is True
    assert outcome.exit_code == EXIT_OK
    assert calls == []
    assert set(outcome.streams) == {"form4", "13f", "xbrl", "sic"}
    assert all(row["status"] == STATUS_PLANNED for row in outcome.streams.values())
    assert not (tmp_path / "refresh_manifest.json").exists()


def test_adapter_dispatch_records_ok_and_writes_manifest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake_form4(**kwargs: object) -> dict[str, object]:
        seen.update(kwargs)
        cache_dir = Path(str(kwargs["cache_dir"]))
        (cache_dir / "form4").mkdir(parents=True, exist_ok=True)
        return {"status": "ok", "as_of": "2026-12-31T19:00:00-06:00", "items_updated": 2, "cost_usd": 0.0}

    monkeypatch.setattr(
        "platform_refresh.load_adapter",
        lambda stream: (fake_form4, "secdata.refresh_form4") if stream == "form4" else None,
    )
    outcome = run_refresh(_request(tmp_path, now=_ct(2026, 12, 31, 19, 0), streams="form4"))
    assert outcome.ok is True
    assert outcome.streams["form4"]["status"] == STATUS_OK
    assert outcome.streams["form4"]["items_updated"] == 2
    assert outcome.streams["form4"]["adapter"] == "secdata.refresh_form4"
    assert seen["user_agent"] == EDGAR_USER_AGENT
    assert seen["max_rps"] == EDGAR_MAX_RPS
    assert seen["tickers"] == ["AAPL", "MSFT"]
    manifest = json.loads((tmp_path / "refresh_manifest.json").read_text(encoding="utf-8"))
    assert manifest["cost_usd"] == 0.0
    assert manifest["streams"]["form4"]["status"] == STATUS_OK


def test_fresh_stream_is_skipped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    manifest = {
        "generated_at": "2026-12-31T18:00:00-06:00",
        "streams": {
            "fred": {
                "stream": "fred",
                "status": "ok",
                "as_of": "2026-12-31T18:00:00-06:00",
                "items_updated": 5,
                "cost_usd": 0.0,
            }
        },
    }
    (tmp_path / "refresh_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def boom(**kwargs: object) -> dict[str, object]:
        raise AssertionError("fresh stream must not refresh")

    monkeypatch.setattr("platform_refresh.load_adapter", lambda stream: (boom, "mktdata.refresh_fred"))
    outcome = run_refresh(_request(tmp_path, now=_ct(2026, 12, 31, 19, 0), streams="fred"))
    assert outcome.streams["fred"]["status"] == STATUS_SKIPPED
    assert outcome.streams["fred"]["reason"] == "fresh_cache"


def test_paid_adapter_cost_is_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "platform_refresh.load_adapter",
        lambda stream: (lambda **kwargs: {"status": "ok", "cost_usd": 1.25}, "paid.refresh"),
    )
    outcome = run_refresh(_request(tmp_path, now=_ct(2026, 12, 31, 19, 0), streams="fred"))
    assert outcome.ok is False
    assert outcome.streams["fred"]["status"] == "error"
    assert outcome.streams["fred"]["reason"] == "paid_source_rejected"
    assert outcome.streams["fred"]["cost_usd"] == 0.0


def test_status_fails_closed_when_manifest_missing(tmp_path: Path) -> None:
    payload = build_status(tmp_path, now=_ct(2026, 12, 31, 19, 0))
    assert payload["available"] is False
    assert payload["reason"] == "no_data_yet"
    assert payload["streams"] == {}
    assert payload["cost_usd"] == 0.0
    assert "next_scheduled_window" in payload
    assert payload["market_window"]["timezone"] == "America/Chicago"


def test_status_reports_staleness_from_manifest(tmp_path: Path) -> None:
    manifest = {
        "generated_at": "2026-12-20T18:00:00-06:00",
        "universe": "tickers",
        "tickers": ["AAPL"],
        "streams": {
            "form4": {
                "stream": "form4",
                "status": "ok",
                "as_of": "2026-12-20T18:00:00-06:00",
                "items_updated": 1,
                "cost_usd": 0.0,
            }
        },
    }
    (tmp_path / "refresh_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    payload = build_status(tmp_path, now=_ct(2026, 12, 31, 19, 0))
    assert payload["available"] is True
    assert payload["streams"]["form4"]["stale"] is True
    assert payload["streams"]["fred"]["status"] == STATUS_UNAVAILABLE
    assert payload["streams"]["fred"]["reason"] == "no_data_yet"


def test_asgi_status_fails_closed_without_manifest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRADINGBOT_PLATFORM_CACHE_DIR", str(tmp_path))
    client = TestClient(_status_app())
    response = client.get("/api/platform/refresh/status")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["data"]["available"] is False
    assert body["data"]["reason"] == "no_data_yet"


def test_asgi_status_reads_manifest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRADINGBOT_PLATFORM_CACHE_DIR", str(tmp_path))
    (tmp_path / "refresh_manifest.json").write_text(
        json.dumps(
            {
                "generated_at": "2026-12-31T18:15:00-06:00",
                "streams": {
                    "earnings": {
                        "stream": "earnings",
                        "status": "ok",
                        "as_of": "2026-12-31T18:15:00-06:00",
                        "items_updated": 3,
                        "cost_usd": 0.0,
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    client = TestClient(_status_app())
    response = client.get("/api/platform/refresh/status")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["available"] is True
    assert data["streams"]["earnings"]["status"] == STATUS_OK
    assert data["cost_usd"] == 0.0


def test_cli_dry_run_exit_code(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "--streams",
            "fred",
            "--universe",
            "tickers",
            "--tickers",
            "AAPL",
            "--cache-dir",
            str(tmp_path),
            "--dry-run",
            "--skill-dir",
            str(tmp_path),
        ]
    )
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert code == EXIT_OK
    assert payload["dry_run"] is True
    assert payload["streams"]["fred"]["status"] in {STATUS_PLANNED, STATUS_UNAVAILABLE, STATUS_SKIPPED}


def test_cli_blocked_window_exit_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("platform_refresh.utcnow", lambda: _ct(2026, 12, 31, 15, 30))
    code = main(["--streams", "all", "--universe", "tickers", "--tickers", "AAPL", "--cache-dir", str(tmp_path)])
    assert code == EXIT_BLOCKED


def test_cli_requires_tickers_for_ticker_universe(tmp_path: Path) -> None:
    code = main(["--universe", "tickers", "--cache-dir", str(tmp_path), "--dry-run"])
    assert code == EXIT_USAGE


def test_default_cache_dir_is_outside_repo(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("TRADINGBOT_PLATFORM_CACHE_DIR", raising=False)
    monkeypatch.delenv("TRADINGBOT_PLATFORM_DATA_DIR", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "AppData"))
    path = default_cache_dir()
    assert SKILL_DIR not in path.parents and path != SKILL_DIR
    # One shared platform cache root for refresh, dataops, SEC, and market streams.
    assert path == Path.home() / ".tradingbot" / "platform_data"


def test_rate_limiter_caps_edgar_at_ten_per_second() -> None:
    limiter = RateLimiter(rps=50.0)
    assert limiter.rps == EDGAR_MAX_RPS
    assert EDGAR_USER_AGENT == "Sam Thoresen samthoresen1@gmail.com"


def test_empty_bench_marks_ticker_streams_unavailable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("platform_refresh.load_adapter", lambda stream: (lambda **kwargs: {"status": "ok"}, "x"))
    outcome = run_refresh(
        RefreshRequest(
            streams="form4",
            universe="bench",
            cache_dir=tmp_path,
            skill_dir=tmp_path,
            now=_ct(2026, 12, 31, 19, 0),
        )
    )
    assert outcome.tickers == []
    assert outcome.streams["form4"]["status"] == STATUS_UNAVAILABLE
    assert outcome.streams["form4"]["reason"] == "empty_universe"
