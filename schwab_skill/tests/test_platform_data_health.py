"""Offline platform data-health inspector and ASGI route. No network, no .env."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from webapp.platform_data_health_service import (
    SCHEMA_ID,
    inspect_platform_data_health,
)

SKILL_DIR = Path(__file__).resolve().parents[1]
SERVICE_SRC = SKILL_DIR / "webapp" / "platform_data_health_service.py"
ROUTE_SRC = SKILL_DIR / "webapp" / "routes" / "platform_data_health.py"
PANEL_SRC = SKILL_DIR / "webapp" / "static" / "panels" / "dataStreamsHealth.js"
CSS_SRC = SKILL_DIR / "webapp" / "static" / "dataStreamsHealth.css"
NOW = datetime(2026, 12, 31, 18, 0, tzinfo=timezone.utc)
REQUIRED_STREAM_KEYS = {
    "id",
    "name",
    "category",
    "status",
    "as_of",
    "coverage_count",
    "cost_usd",
    "pit_safe",
    "feeds",
    "why_it_matters",
    "next_action",
}
EXPECTED_IDS = [
    "price_cache",
    "filing_intel",
    "xbrl_fundamentals",
    "form4_insiders",
    "form13f_holdings",
    "sic_directory",
    "finra_short_interest",
    "earnings_calendar",
    "macro_canonical",
    "macro_fred_extended",
    "ready_bench_catalyst",
]


@pytest.fixture
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    skill = tmp_path / "skill"
    skill.mkdir()
    monkeypatch.setenv("BACKTEST_PRICE_CACHE_DIR", str(skill / "price_cache"))
    monkeypatch.setenv("EODHD_COMPACT_DIR", str(skill / "compact"))
    monkeypatch.setenv("SECDATA_CACHE_DIR", str(skill / "secdata"))
    monkeypatch.setenv("TRADINGBOT_PLATFORM_DATA_DIR", str(skill / "platform_data"))
    monkeypatch.setenv("TRADINGBOT_CIO_MACRO_CANONICAL_DIR", str(skill / "macro_canonical"))
    monkeypatch.setenv("TRADINGBOT_CIO_MACRO_EVIDENCE_DIR", str(skill / "macro_evidence"))
    monkeypatch.setenv("TRADINGBOT_CIO_COMPANYFACTS_ZIP", str(skill / "companyfacts.zip"))
    monkeypatch.delenv("CATALYST_SCORECARD_PATH", raising=False)
    return skill


def _by_id(payload: dict) -> dict[str, dict]:
    return {row["id"]: row for row in payload["streams"]}


def _write_bars(folder: Path, ticker: str, day: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{ticker}.csv").write_text(
        "date,open,high,low,close,volume\n"
        f"{day},1,1,1,10,100\n",
        encoding="utf-8",
    )


def _write_sqlite(skill: Path) -> Path:
    db_dir = skill / "webapp"
    db_dir.mkdir(parents=True, exist_ok=True)
    path = db_dir / "webapp.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE fi_filings (
            accession TEXT PRIMARY KEY,
            filing_date TEXT,
            accepted_at TEXT
        );
        CREATE TABLE fi_companies (
            cik TEXT PRIMARY KEY,
            ticker TEXT,
            sic TEXT,
            last_seen_accepted_at TEXT,
            updated_at TEXT
        );
        CREATE TABLE fi_insider_trades (
            id INTEGER PRIMARY KEY,
            ticker TEXT,
            transaction_date TEXT
        );
        CREATE TABLE fi_fundamentals (
            ticker TEXT,
            as_of TEXT
        );
        CREATE TABLE fi_watchlist (
            ticker TEXT PRIMARY KEY,
            role TEXT,
            added_at TEXT
        );
        CREATE TABLE os_catalyst_journal (
            id TEXT PRIMARY KEY,
            ticker TEXT,
            decision_date TEXT
        );
        """
    )
    conn.execute(
        "INSERT INTO fi_filings VALUES ('0001', '2026-12-30', '2026-12-30T21:00:00+00:00')"
    )
    conn.execute(
        "INSERT INTO fi_companies VALUES ('0001', 'AAPL', '3571', '2026-12-30T21:00:00+00:00', '2026-12-30')"
    )
    conn.execute("INSERT INTO fi_insider_trades VALUES (1, 'AAPL', '2026-12-29')")
    conn.execute("INSERT INTO fi_fundamentals VALUES ('AAPL', '2026-12-30')")
    conn.execute("INSERT INTO fi_watchlist VALUES ('PLAB', 'bench', '2026-12-30')")
    conn.execute("INSERT INTO os_catalyst_journal VALUES ('j1', 'PLAB', '2026-12-30')")
    conn.commit()
    conn.close()
    return path


def test_service_and_route_stay_offline_and_secret_free() -> None:
    service = SERVICE_SRC.read_text(encoding="utf-8")
    route = ROUTE_SRC.read_text(encoding="utf-8")
    for blob in (service, route):
        assert "urllib" not in blob
        assert "requests" not in blob
        assert "load_dotenv" not in blob
        assert "config.py" not in blob
        assert "schwab_skill/.env" not in blob
    assert "Depends(_require_api_key_if_set)" in route
    assert 'prefix="/api/platform/data-health"' in route
    assert "ApiResponse(ok=True, data=data)" in route


def test_empty_caches_are_uncached(isolated_env: Path) -> None:
    payload = inspect_platform_data_health(skill_dir=isolated_env, now=NOW)
    assert payload["schema_id"] == SCHEMA_ID
    assert payload["cost_usd"] == 0.0
    assert payload["research_only"] is True
    assert [row["id"] for row in payload["streams"]] == EXPECTED_IDS
    for row in payload["streams"]:
        assert REQUIRED_STREAM_KEYS <= set(row)
        assert row["status"] == "uncached"
        assert row["cost_usd"] == 0.0
        assert row["coverage_count"] == 0
        assert isinstance(row["feeds"], list) and row["feeds"]
        assert row["why_it_matters"]
        assert row["next_action"]
    assert payload["summary"]["uncached"] == len(EXPECTED_IDS)
    assert payload["summary"]["completeness"] == 0.0
    blob = json.dumps(payload)
    assert str(isolated_env) not in blob
    assert "D:\\TradingBot" not in blob
    assert "D:/TradingBot" not in blob


def test_live_stale_and_fail_closed_price_and_earnings(isolated_env: Path) -> None:
    cache = isolated_env / "price_cache"
    _write_bars(cache, "SPY", "2026-12-30")
    live = _by_id(inspect_platform_data_health(skill_dir=isolated_env, now=NOW))
    assert live["price_cache"]["status"] == "live"
    assert live["price_cache"]["as_of"] == "2026-12-30"
    assert live["price_cache"]["coverage_count"] == 1
    assert live["price_cache"]["pit_safe"] is True

    _write_bars(cache, "SPY", "2026-12-01")
    stale = _by_id(inspect_platform_data_health(skill_dir=isolated_env, now=NOW))
    assert stale["price_cache"]["status"] == "stale"
    assert stale["price_cache"]["as_of"] == "2026-12-01"

    (cache / "SPY.csv").write_text("not,a,bar,file\n", encoding="utf-8")
    closed = _by_id(inspect_platform_data_health(skill_dir=isolated_env, now=NOW))
    assert closed["price_cache"]["status"] == "fail_closed"

    earnings = isolated_env / ".earnings_cache.json"
    earnings.write_text("{not-json", encoding="utf-8")
    broken = _by_id(inspect_platform_data_health(skill_dir=isolated_env, now=NOW))
    assert broken["earnings_calendar"]["status"] == "fail_closed"


def test_live_sqlite_and_macro_canonical(isolated_env: Path) -> None:
    _write_sqlite(isolated_env)
    macro = isolated_env / "macro_canonical"
    macro.mkdir()
    sources = {}
    for source_id in ("bea_pce", "bls_eci", "bls_jolts", "fed_g17", "bea_gdp"):
        (macro / f"{source_id}.json").write_text(
            json.dumps({"source_id": source_id, "publication_date": "2026-12-15", "as_of": "2026-12-15"}),
            encoding="utf-8",
        )
        sources[source_id] = {"payload_sha256": "abc"}
    (macro / "manifest.json").write_text(
        json.dumps({"retrieved_at": "2026-12-30T12:00:00Z", "sources": sources}),
        encoding="utf-8",
    )
    payload = inspect_platform_data_health(skill_dir=isolated_env, now=NOW)
    rows = _by_id(payload)
    assert rows["filing_intel"]["status"] == "live"
    assert rows["filing_intel"]["coverage_count"] >= 1
    assert rows["form4_insiders"]["status"] == "live"
    assert rows["xbrl_fundamentals"]["status"] == "live"
    assert rows["sic_directory"]["status"] == "live"
    assert rows["sic_directory"]["pit_safe"] is False
    assert rows["ready_bench_catalyst"]["status"] == "live"
    assert rows["macro_canonical"]["status"] == "live"
    assert rows["macro_canonical"]["coverage_count"] == 5
    assert rows["macro_canonical"]["pit_safe"] is False
    assert payload["summary"]["live"] >= 6


def test_secdata_platform_and_fred_caches(isolated_env: Path) -> None:
    secdata = isolated_env / "secdata"
    for stream, name in (
        ("fundamentals", "AAPL.json"),
        ("insiders", "AAPL.json"),
        ("institutions", "AAPL.json"),
        ("profile", "AAPL.json"),
    ):
        folder = secdata / stream
        folder.mkdir(parents=True)
        (folder / name).write_text(
            json.dumps({"as_of": "2026-12-30", "status": "ok", "ticker": "AAPL"}),
            encoding="utf-8",
        )
    platform = isolated_env / "platform_data"
    short_dir = platform / "short_interest"
    short_dir.mkdir(parents=True)
    (short_dir / "shrt20261215.csv").write_text(
        "symbol,settlement_date,short_interest\nAAPL,2026-12-15,1000\n",
        encoding="utf-8",
    )
    earn = platform / "earnings" / "submissions"
    earn.mkdir(parents=True)
    (earn / "CIK0000000001.json").write_text(
        json.dumps({"as_of": "2026-12-29", "filings": []}),
        encoding="utf-8",
    )
    macro = platform / "macro"
    macro.mkdir(parents=True)
    for series_id in ("T10Y2Y", "BAMLH0A0HYM2", "INDPRO", "ICSA", "DTWEXBGS"):
        (macro / f"{series_id}.json").write_text(
            json.dumps(
                {
                    "series_id": series_id,
                    "as_of": "2026-12-30",
                    "rows": [{"observation_date": "2026-12-29", "value": 1.0}],
                }
            ),
            encoding="utf-8",
        )
    rows = _by_id(inspect_platform_data_health(skill_dir=isolated_env, now=NOW))
    assert rows["xbrl_fundamentals"]["status"] == "live"
    assert rows["form4_insiders"]["status"] == "live"
    assert rows["form13f_holdings"]["status"] == "live"
    assert rows["sic_directory"]["status"] == "live"
    assert rows["finra_short_interest"]["status"] == "live"
    assert rows["finra_short_interest"]["as_of"] == "2026-12-15"
    assert rows["earnings_calendar"]["status"] == "live"
    assert rows["earnings_calendar"]["pit_safe"] is True
    assert rows["macro_fred_extended"]["status"] == "live"
    assert rows["macro_fred_extended"]["coverage_count"] == 5


def test_inspector_does_not_read_dotenv(isolated_env: Path) -> None:
    (isolated_env / ".env").write_text("EODHD_API_KEY=leak-me-now\n", encoding="utf-8")
    payload = inspect_platform_data_health(skill_dir=isolated_env, now=NOW)
    blob = json.dumps(payload)
    assert "leak-me-now" not in blob
    assert ".env" not in blob


def test_panel_assets_include_filters_progress_and_badges() -> None:
    js = PANEL_SRC.read_text(encoding="utf-8")
    css = CSS_SRC.read_text(encoding="utf-8")
    assert "/api/platform/data-health" in js
    assert 'data-dsh-filter="all"' in js or "data-dsh-filter" in js
    assert "Live" in js and "Stale" in js and "Uncached" in js
    assert "Completeness" not in js
    assert "dataStreamsHealthProgress" not in js
    assert "PIT safe" in js
    assert "$0" in js
    assert "aria-pressed" in js
    assert "prefers-reduced-motion" in css
    assert "focus-visible" in css


def _client(*, deny: bool = False) -> TestClient:
    from webapp.routes import platform_data_health as routes

    app = FastAPI()
    app.include_router(routes.router)
    if deny:

        def _deny() -> None:
            raise HTTPException(status_code=401, detail="Missing API key")

        app.dependency_overrides[routes._require_api_key_if_set] = _deny
    else:
        app.dependency_overrides[routes._require_api_key_if_set] = lambda: {"actor": "test"}
    return TestClient(app)


def test_asgi_get_returns_api_response(isolated_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import platform_data_health as routes

    monkeypatch.setattr(
        routes,
        "inspect_platform_data_health",
        lambda: inspect_platform_data_health(skill_dir=isolated_env, now=NOW),
    )
    response = _client().get("/api/platform/data-health")
    body = response.json()
    assert response.status_code == 200
    assert body["ok"] is True
    assert body["error"] is None
    data = body["data"]
    assert data["schema_id"] == SCHEMA_ID
    assert len(data["streams"]) == len(EXPECTED_IDS)
    assert str(isolated_env) not in response.text


def test_asgi_requires_api_key() -> None:
    response = _client(deny=True).get("/api/platform/data-health")
    assert response.status_code == 401


def test_mktdata_cache_shapes_are_visible(isolated_env: Path) -> None:
    fixture = SKILL_DIR / "tests" / "fixtures" / "platform_mktdata"
    platform = isolated_env / "platform_data"
    short_dir = platform / "short_interest"
    short_dir.mkdir(parents=True)
    (short_dir / "shrt20261215.csv").write_text(
        (fixture / "shrt20261215.csv").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (short_dir / "index.json").write_text(
        json.dumps(
            {
                "files": {
                    "2026-12-15": {"stamp": "20261215", "retrieved_at": "2026-12-31T12:00:00Z", "row_count": 7}
                },
                "retrieved_at": "2026-12-31T12:00:00Z",
            }
        ),
        encoding="utf-8",
    )
    earn = platform / "earnings" / "submissions"
    earn.mkdir(parents=True)
    (earn / "CIK0000320193.json").write_text(
        (fixture / "AAPL_submissions.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (earn / "CIK0000320193.meta.json").write_text(
        json.dumps({"retrieved_at": "2026-12-31T12:00:00Z", "source": "SEC EDGAR 8-K Item 2.02"}),
        encoding="utf-8",
    )
    macro = platform / "macro"
    macro.mkdir(parents=True)
    for series_id in ("T10Y2Y", "BAMLH0A0HYM2", "INDPRO", "ICSA", "DTWEXBGS"):
        (macro / f"{series_id}.json").write_text(
            json.dumps(
                {
                    "series_id": series_id,
                    "retrieved_at": "2026-12-31T12:00:00Z",
                    "rows": [{"observation_date": "2026-10-01", "value": 1.0}],
                }
            ),
            encoding="utf-8",
        )
    sector = platform / "sector"
    sector.mkdir(parents=True)
    (sector / "sic_fallback.json").write_text(
        (fixture / "sic_fallback.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    rows = _by_id(inspect_platform_data_health(skill_dir=isolated_env, now=NOW))
    assert rows["finra_short_interest"]["status"] == "live"
    assert rows["finra_short_interest"]["as_of"] == "2026-12-15"
    assert rows["finra_short_interest"]["coverage_count"] == 7
    assert rows["earnings_calendar"]["status"] in {"live", "stale"}
    assert rows["earnings_calendar"]["as_of"] == "2026-10-30"
    assert rows["earnings_calendar"]["coverage_count"] == 1
    assert rows["earnings_calendar"]["pit_safe"] is True
    assert rows["macro_fred_extended"]["as_of"] == "2026-10-01"
    assert rows["macro_fred_extended"]["status"] == "stale"
    assert rows["macro_fred_extended"]["coverage_count"] == 5
    assert rows["sic_directory"]["status"] != "fail_closed"
    assert rows["sic_directory"]["coverage_count"] == 4
    assert rows["sic_directory"]["pit_safe"] is False


def test_earnings_submissions_without_meta_are_not_fail_closed(isolated_env: Path) -> None:
    fixture = SKILL_DIR / "tests" / "fixtures" / "platform_mktdata"
    earn = isolated_env / "platform_data" / "earnings" / "submissions"
    earn.mkdir(parents=True)
    (earn / "CIK0000320193.json").write_text(
        (fixture / "AAPL_submissions.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    row = _by_id(inspect_platform_data_health(skill_dir=isolated_env, now=NOW))["earnings_calendar"]
    assert row["status"] != "fail_closed"
    assert row["as_of"] == "2026-10-30"
    assert row["coverage_count"] == 1
