"""Fixture coverage for read-only data-stream health."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from core.data_stream_health import build_data_stream_health

CHICAGO = ZoneInfo("America/Chicago")
NOW = datetime(2026, 12, 31, 19, 0, tzinfo=CHICAGO)


def _write_status(cache: Path, stream: str, payload: dict) -> None:
    folder = cache / "dataops"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{stream}.json").write_text(json.dumps(payload), encoding="utf-8")


def test_missing_cache_is_no_data_yet(monkeypatch, tmp_path) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(
        monkeypatch,
        "DATAOPS_FORM4_ENABLED",
        "DATAOPS_CACHE_DIR",
        "TRADINGBOT_PLATFORM_CACHE_DIR",
        "FILING_INTEL_NIGHTLY_TIME_CT",
        "TRADINGBOT_CIO_MACRO_CANONICAL_DIR",
    )
    monkeypatch.setenv("TRADINGBOT_CIO_MACRO_CANONICAL_DIR", str(tmp_path / "macro_missing"))
    cache = tmp_path / "empty_cache"
    payload = build_data_stream_health(tmp_path, cache_dir=cache, now=NOW)
    form4 = next(row for row in payload["streams"] if row["id"] == "form4")
    assert form4["freshness"] == "no_data"
    assert form4["last_error"] == "no data yet"
    assert form4["row_count"] is None
    assert form4["next_run"]
    assert payload["read_only"] is True


def test_fresh_aging_and_stale_from_fixtures(monkeypatch, tmp_path) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(
        monkeypatch,
        "DATAOPS_CACHE_DIR",
        "TRADINGBOT_PLATFORM_CACHE_DIR",
        "TRADINGBOT_CIO_MACRO_CANONICAL_DIR",
    )
    monkeypatch.setenv("TRADINGBOT_CIO_MACRO_CANONICAL_DIR", str(tmp_path / "macro_missing"))
    cache = tmp_path / "cache"
    _write_status(
        cache,
        "form4",
        {
            "last_refresh": "2026-12-31T18:20:00-06:00",
            "row_count": 12,
            "source": "fixture.form4",
            "as_of": "2026-12-31",
        },
    )
    _write_status(
        cache,
        "earnings",
        {
            "last_refresh": "2026-12-29T18:10:00-06:00",
            "row_count": 3,
            "source": "fixture.earnings",
        },
    )
    _write_status(
        cache,
        "fred",
        {
            "last_refresh": "2026-12-20T18:05:00-06:00",
            "row_count": 5,
            "last_error": None,
            "source": "fixture.fred",
        },
    )
    payload = build_data_stream_health(tmp_path, cache_dir=cache, now=NOW)
    by_id = {row["id"]: row for row in payload["streams"]}
    assert by_id["form4"]["freshness"] == "fresh"
    assert by_id["form4"]["tone"] == "ok"
    assert by_id["form4"]["row_count"] == 12
    assert by_id["earnings"]["freshness"] == "aging"
    assert by_id["earnings"]["tone"] == "warn"
    assert by_id["fred"]["freshness"] == "stale"
    assert by_id["fred"]["tone"] == "bad"


def test_error_status_is_red(monkeypatch, tmp_path) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "DATAOPS_CACHE_DIR", "TRADINGBOT_CIO_MACRO_CANONICAL_DIR")
    monkeypatch.setenv("TRADINGBOT_CIO_MACRO_CANONICAL_DIR", str(tmp_path / "macro_missing"))
    cache = tmp_path / "cache"
    _write_status(
        cache,
        "xbrl",
        {
            "last_refresh": "2026-12-27T18:30:00-06:00",
            "row_count": 8,
            "last_error": "EDGAR timeout",
        },
    )
    payload = build_data_stream_health(tmp_path, cache_dir=cache, now=NOW)
    xbrl = next(row for row in payload["streams"] if row["id"] == "xbrl")
    assert xbrl["freshness"] == "error"
    assert xbrl["tone"] == "bad"
    assert xbrl["last_error"] == "EDGAR timeout"


def test_manifest_fixture_counts_rows(monkeypatch, tmp_path) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "DATAOPS_CACHE_DIR", "TRADINGBOT_CIO_MACRO_CANONICAL_DIR")
    monkeypatch.setenv("TRADINGBOT_CIO_MACRO_CANONICAL_DIR", str(tmp_path / "macro_missing"))
    cache = tmp_path / "cache"
    folder = cache / "finra_si"
    folder.mkdir(parents=True)
    (folder / "manifest.json").write_text(
        json.dumps(
            {
                "last_refresh": "2026-12-31T18:25:00-06:00",
                "row_count": 21,
                "as_of": "2026-12-31",
                "source": "finra.fixture",
            }
        ),
        encoding="utf-8",
    )
    payload = build_data_stream_health(tmp_path, cache_dir=cache, now=NOW)
    finra = next(row for row in payload["streams"] if row["id"] == "finra_si")
    assert finra["row_count"] == 21
    assert finra["freshness"] == "fresh"
    assert finra["source"] == "finra.fixture"


def test_health_route_is_read_only(monkeypatch) -> None:
    sample = {
        "read_only": True,
        "streams": [{"id": "form4", "freshness": "no_data", "last_error": "no data yet"}],
        "counts": {"no_data": 1},
    }
    monkeypatch.setattr(
        "core.data_stream_health.build_data_stream_health",
        lambda skill_dir, cache_dir=None, now=None: sample,
    )

    def _forbid_refresh(*_args, **_kwargs):
        raise AssertionError("GET /api/data/health must not start a refresh")

    monkeypatch.setattr("core.dataops_jobs.tick_dataops", _forbid_refresh)
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from webapp.routes.data_health import router

    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        response = client.get("/api/data/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["data"]["read_only"] is True
    assert body["data"]["streams"][0]["last_error"] == "no data yet"


def test_local_dashboard_includes_data_health_router() -> None:
    source = Path(__file__).resolve().parents[1] / "webapp" / "main.py"
    text = source.read_text(encoding="utf-8")
    assert "from .routes.data_health import router as data_health_router" in text
    assert "app.include_router(data_health_router)" in text
