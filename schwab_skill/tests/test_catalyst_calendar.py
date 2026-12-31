"""Hermetic forward catalyst calendar: SEC UA, parsers, tiers, cache, API."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.catalyst_calendar import (
    PILLAR4_LABEL_FALLBACK,
    SEC_USER_AGENT,
    discover_universe,
    filter_calendar_events,
    load_calendar_snapshot,
    load_pillar4_label,
    load_pillar_labels,
    parse_edgar_candidates,
    parse_fda_candidates,
    parse_ir_candidates,
    refresh_calendar_snapshot,
    score_pillar4_inflection,
    sec_request_headers,
)
from core.catalyst_tiers import classify_catalyst_tier, clear_catalyst_tiers_cache, load_catalyst_tiers_config
from webapp.routes.catalyst_calendar import router

AS_OF = date(2026, 12, 31)


def _submissions(*, ticker: str, cik: str, rows: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "cik": cik,
        "tickers": [ticker],
        "filings": {
            "recent": {
                "form": [row["form"] for row in rows],
                "filingDate": [row["filingDate"] for row in rows],
                "accessionNumber": [row["accession"] for row in rows],
                "items": [row.get("items", "") for row in rows],
                "primaryDocDescription": [row.get("description", "") for row in rows],
                "primaryDocument": [row.get("primary", "doc.htm") for row in rows],
            }
        },
    }


def _fetchers(
    *,
    captured_headers: list[dict[str, str]] | None = None,
    sec_docs: dict[str, str] | None = None,
    fda_payload: Any = None,
    ir_payloads: dict[str, Any] | None = None,
    fail_fda: bool = False,
    fail_ir: bool = False,
) -> dict[str, Any]:
    docs = sec_docs or {}
    headers_out = captured_headers if captured_headers is not None else []

    def sec(url: str, headers: dict[str, str]) -> Any:
        headers_out.append(dict(headers))
        if headers.get("User-Agent") != SEC_USER_AGENT:
            raise AssertionError("SEC User-Agent missing")
        if url.endswith("company_tickers.json"):
            return {
                "0": {"cik_str": 810136, "ticker": "PLAB", "title": "PHOTRONICS"},
                "1": {"cik_str": 56978, "ticker": "KLIC", "title": "KULICKE"},
            }
        if "CIK0000810136" in url:
            return _submissions(
                ticker="PLAB",
                cik="0000810136",
                rows=[
                    {
                        "form": "8-K",
                        "filingDate": "2026-12-20",
                        "accession": "0000810136-26-000099",
                        "items": "8.01",
                        "description": "Investor day notice",
                        "primary": "plab-iday.htm",
                    },
                    {
                        "form": "8-K",
                        "filingDate": "2026-12-22",
                        "accession": "0000810136-26-000100",
                        "items": "2.02",
                        "description": "Earnings release date",
                        "primary": "plab-earn.htm",
                    },
                ],
            )
        if "CIK0000056978" in url:
            return _submissions(
                ticker="KLIC",
                cik="0000056978",
                rows=[
                    {
                        "form": "8-K",
                        "filingDate": "2026-12-18",
                        "accession": "0000056978-26-000010",
                        "items": "8.01",
                        "description": "Phase 3 readout timing",
                        "primary": "klic-p3.htm",
                    }
                ],
            )
        if url.endswith("plab-iday.htm"):
            return docs.get("iday", "Investor day scheduled for January 20, 2027. Conference presentation.")
        if url.endswith("plab-earn.htm"):
            return docs.get("earn", "Photronics will report earnings on January 15, 2027.")
        if url.endswith("klic-p3.htm"):
            return docs.get("p3", "Phase 3 readout expected on February 10, 2027.")
        if "Archives/edgar" in url:
            return docs.get(url, "")
        raise AssertionError(f"unexpected SEC url {url}")

    def fda() -> Any:
        if fail_fda:
            raise RuntimeError("fda offline")
        if fda_payload is not None:
            return fda_payload
        return [
            {
                "ticker": "PLAB",
                "event_date": "2027-01-08",
                "title": "Analyst upgrade and price target change",
                "event_type": "upgrade",
            },
            {
                "ticker": "KLIC",
                "event_date": "2027-02-02",
                "title": "PDUFA target action date",
                "event_type": "pdufa",
            },
        ]

    def ir(ticker: str) -> Any:
        if fail_ir:
            raise RuntimeError("ir offline")
        if ir_payloads and ticker in ir_payloads:
            return ir_payloads[ticker]
        return []

    return {"sec": sec, "fda": fda, "ir": ir}


def _blocked_network(*_args: Any, **_kwargs: Any) -> Any:
    raise AssertionError("live network is forbidden in unit tests")


@pytest.fixture(autouse=True)
def _isolate_calendar_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CATALYST_CALENDAR_CACHE_PATH", str(tmp_path / "catalyst_calendar_cache.json"))
    monkeypatch.setenv("READY_BENCH_CONFIG_PATH", str(tmp_path / "missing_ready_bench.json"))
    monkeypatch.setenv("CAPITAL_FLOW_SCANNER_OUTPUT", str(tmp_path / "missing_flow.json"))
    monkeypatch.delenv("CATALYST_CALENDAR_TICKERS", raising=False)
    monkeypatch.delenv("FOUR_PILLARS_CONFIG_PATH", raising=False)
    monkeypatch.delenv("CATALYST_TIERS_CONFIG_PATH", raising=False)
    monkeypatch.setattr("core.catalyst_calendar.default_sec_fetcher", _blocked_network)
    monkeypatch.setattr("core.catalyst_calendar.default_fda_fetcher", _blocked_network)
    monkeypatch.setattr("core.catalyst_calendar.default_ir_fetcher", _blocked_network)
    from config import clear_env_cache

    clear_env_cache()
    clear_catalyst_tiers_cache()


def test_sec_headers_enforce_sam_user_agent() -> None:
    headers = sec_request_headers()
    assert headers["User-Agent"] == SEC_USER_AGENT
    assert SEC_USER_AGENT == "Sam Thoresen samthoresen1@gmail.com"


def test_universe_falls_back_to_default_bench(tmp_path: Path) -> None:
    universe = discover_universe(tmp_path)
    for ticker in ("NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM"):
        assert "bench" in universe[ticker]


def test_universe_reads_main_ready_bench_config(monkeypatch: pytest.MonkeyPatch) -> None:
    bench = Path(__file__).resolve().parents[1] / "config" / "ready_bench.json"
    monkeypatch.setenv("READY_BENCH_CONFIG_PATH", str(bench))
    from config import clear_env_cache

    clear_env_cache()
    universe = discover_universe()
    payload = json.loads(bench.read_text(encoding="utf-8"))
    expected = [str(row.get("ticker") or "").upper() for row in payload.get("bench") or [] if isinstance(row, dict)]
    assert expected
    for ticker in expected:
        assert "bench" in universe[ticker]


def test_universe_reads_ready_bench_and_flowscan(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bench = tmp_path / "ready_bench.json"
    bench.write_text(json.dumps({"tickers": ["AAA", "BBB"]}), encoding="utf-8")
    flow = tmp_path / "capital_flow_snapshot.json"
    flow.write_text(json.dumps({"rows": [{"ticker": "CCC"}, {"ticker": "AAA"}]}), encoding="utf-8")
    monkeypatch.setenv("READY_BENCH_CONFIG_PATH", str(bench))
    monkeypatch.setenv("CAPITAL_FLOW_SCANNER_OUTPUT", str(flow))
    monkeypatch.setenv("CATALYST_CALENDAR_TICKERS", "DDD,AAA")
    from config import clear_env_cache

    clear_env_cache()
    universe = discover_universe(tmp_path)
    assert universe["AAA"] == ["bench", "flowscan", "scanner"]
    assert universe["BBB"] == ["bench"]
    assert universe["CCC"] == ["flowscan"]
    assert universe["DDD"] == ["scanner"]


def test_edgar_parser_extracts_announced_earnings_and_phase3() -> None:
    submissions = _submissions(
        ticker="PLAB",
        cik="0000810136",
        rows=[
            {
                "form": "8-K",
                "filingDate": "2026-12-22",
                "accession": "0000810136-26-000100",
                "items": "2.02",
                "description": "Earnings release date",
                "primary": "plab-earn.htm",
            }
        ],
    )
    rows = parse_edgar_candidates(
        ticker="PLAB",
        submissions=submissions,
        cik="0000810136",
        universe_sources=["bench"],
        as_of=AS_OF,
        document_text_by_accession={"0000810136-26-000100": "Earnings conference call on January 15, 2027."},
    )
    assert rows
    assert rows[0]["event_date"] == "2027-01-15"
    assert rows[0]["event_type"] == "earnings"
    assert rows[0]["source"] == "sec_edgar"


def test_fda_and_ir_parsers_with_mocked_payloads() -> None:
    universe = {"KLIC": ["bench"], "PLAB": ["bench"]}
    fda_rows = parse_fda_candidates(
        [{"ticker": "KLIC", "event_date": "2027-02-02", "title": "PDUFA date", "event_type": "pdufa"}],
        universe,
        AS_OF,
    )
    assert fda_rows[0]["source"] == "fda"
    ir_rows = parse_ir_candidates(
        "PLAB",
        """<?xml version="1.0"?><rss><channel>
        <item><title>Phase 3 readout on March 4, 2027</title><link>https://example.com/plab</link>
        <description>Pivotal trial</description></item></channel></rss>""",
        ["bench"],
        AS_OF,
        source_url="https://example.com/ir",
    )
    assert ir_rows
    assert ir_rows[0]["event_date"] == "2027-03-04"


def test_refresh_keeps_tier_1_2_and_drops_tier_3_4(tmp_path: Path) -> None:
    captured: list[dict[str, str]] = []
    cache = tmp_path / "cal.json"
    snapshot = refresh_calendar_snapshot(
        tickers=["PLAB", "KLIC"],
        fetchers=_fetchers(captured_headers=captured),
        skill_dir=tmp_path,
        cache_path=cache,
        as_of=AS_OF,
    )
    assert captured
    assert all(item.get("User-Agent") == SEC_USER_AGENT for item in captured)
    tiers = {event["tier"] for event in snapshot["events"]}
    assert tiers <= {1, 2}
    titles = " ".join(event["title"] for event in snapshot["events"]).lower()
    assert "investor day" not in titles
    assert "price target" not in titles
    assert snapshot["dropped_low_tier_count"] >= 2
    assert cache.is_file()
    loaded = load_calendar_snapshot(cache)
    assert loaded["cache_hit"] is True
    assert loaded["events"]
    for event in loaded["events"]:
        for key in (
            "source",
            "source_url",
            "as_of",
            "event_date",
            "days_until",
            "tier",
            "tier_label",
            "event_type",
            "title",
            "ticker",
            "universe_sources",
        ):
            assert key in event
        assert event["tier"] in (1, 2)
        assert event["pillar4_inflection_eligible"] is True
        assert event["allows_shrinking_revenue_exception"] is (event["tier"] == 1)
        classified = classify_catalyst_tier(catalyst_type=event["event_type"], text=event["title"])
        assert classified["tier"] in (1, 2, 3, 4, None)
    assert snapshot["pillar_4_label"]
    assert snapshot["pillar_labels"]["pillar_4"] == snapshot["pillar_4_label"]


def test_source_failures_degrade_without_raising(tmp_path: Path) -> None:
    snapshot = refresh_calendar_snapshot(
        tickers=["PLAB"],
        fetchers=_fetchers(fail_fda=True, fail_ir=True),
        skill_dir=tmp_path,
        cache_path=tmp_path / "cal.json",
        as_of=AS_OF,
    )
    statuses = {row["source"]: row["status"] for row in snapshot["sources"]}
    assert statuses["fda"] == "error"
    assert statuses["ir"] in {"error", "degraded"}
    assert isinstance(snapshot["events"], list)


def test_filter_calendar_events_by_ticker_tier_universe_and_horizon() -> None:
    snapshot = {
        "events": [
            {
                "ticker": "PLAB",
                "event_date": "2027-01-15",
                "days_until": 15,
                "tier": 2,
                "universe_sources": ["bench"],
            },
            {
                "ticker": "KLIC",
                "event_date": "2027-02-10",
                "days_until": 41,
                "tier": 1,
                "universe_sources": ["scanner"],
            },
        ]
    }
    only_plab = filter_calendar_events(snapshot, ticker="plab", days_ahead=90)
    assert [row["ticker"] for row in only_plab["events"]] == ["PLAB"]
    only_t1 = filter_calendar_events(snapshot, tier=1, days_ahead=90)
    assert [row["ticker"] for row in only_t1["events"]] == ["KLIC"]
    bench = filter_calendar_events(snapshot, universe="bench", days_ahead=90)
    assert [row["ticker"] for row in bench["events"]] == ["PLAB"]
    short = filter_calendar_events(snapshot, days_ahead=20)
    assert [row["ticker"] for row in short["events"]] == ["PLAB"]


def test_empty_cache_is_safe(tmp_path: Path) -> None:
    missing = load_calendar_snapshot(tmp_path / "nope.json")
    assert missing["events"] == []
    assert missing["cache_hit"] is False


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_api_filters_and_cache_hit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "api_cache.json"
    monkeypatch.setenv("CATALYST_CALENDAR_CACHE_PATH", str(cache))
    from config import clear_env_cache

    clear_env_cache()
    refresh_calendar_snapshot(
        tickers=["PLAB", "KLIC"],
        fetchers=_fetchers(),
        skill_dir=tmp_path,
        cache_path=cache,
        as_of=AS_OF,
    )
    client = _client()
    got = client.get("/api/catalyst-calendar", params={"ticker": "KLIC", "tier": 1, "days_ahead": 90})
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    data = body["data"]
    assert data["cache_hit"] is True
    assert data["dropped_low_tier_count"] >= 1
    assert all(event["ticker"] == "KLIC" and event["tier"] == 1 for event in data["events"])
    assert data["events"] == sorted(data["events"], key=lambda row: (row["event_date"], row["tier"], row["ticker"]))
    assert "sources" in data and "as_of" in data and "counts" in data
    assert data["pillar_4_label"]
    assert data["pillar_labels"]["pillar_4"] == data["pillar_4_label"]
    assert all(event.get("pillar4_inflection_eligible") is True for event in data["events"])
    assert all(event.get("allows_shrinking_revenue_exception") is True for event in data["events"])


def test_api_refresh_blackout_returns_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "api_cache.json"
    monkeypatch.setenv("CATALYST_CALENDAR_CACHE_PATH", str(cache))
    from config import clear_env_cache

    clear_env_cache()
    refresh_calendar_snapshot(
        tickers=["PLAB"],
        fetchers=_fetchers(),
        skill_dir=tmp_path,
        cache_path=cache,
        as_of=AS_OF,
    )

    def boom(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise AssertionError("refresh must not run during close blackout")

    monkeypatch.setattr("webapp.routes.catalyst_calendar.refresh_calendar_snapshot", boom)
    monkeypatch.setattr("webapp.routes.catalyst_calendar.close_blackout_active", lambda now_ct=None: True)
    client = _client()
    got = client.get("/api/catalyst-calendar", params={"refresh": True})
    assert got.status_code == 200
    data = got.json()["data"]
    assert data["cache_hit"] is True
    assert "blackout" in (data.get("blackout_note") or data.get("note") or "").lower()


@pytest.mark.raw_auth
def test_api_requires_auth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "auth_cache.json"
    cache.write_text(
        json.dumps({"events": [], "sources": [], "dropped_low_tier_count": 0, "as_of": "2026-12-31T00:00:00Z"}),
        encoding="utf-8",
    )
    monkeypatch.setenv("CATALYST_CALENDAR_CACHE_PATH", str(cache))
    monkeypatch.setenv("WEB_API_KEY", "pytest-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    from config import clear_env_cache

    clear_env_cache()
    client = _client()
    denied = client.get("/api/catalyst-calendar")
    assert denied.status_code in {401, 503}
    allowed = client.get("/api/catalyst-calendar", headers={"X-API-Key": "pytest-operator-key"})
    assert allowed.status_code == 200
    assert allowed.json()["ok"] is True


def test_calendar_route_is_registered_on_local_app() -> None:
    main_src = (Path(__file__).resolve().parents[1] / "webapp" / "main.py").read_text(encoding="utf-8")
    assert "from .routes.catalyst_calendar import router as catalyst_calendar_router" in main_src
    assert "app.include_router(catalyst_calendar_router)" in main_src
    assert "app.include_router(catalyst_impact_router)" in main_src
    assert "app.include_router(capital_flow_scanner_router)" in main_src
    assert "<<<<<<<" not in main_src


def test_refresh_does_not_need_live_network(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def blocked(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("live network is forbidden in unit tests")

    monkeypatch.setattr("core.catalyst_calendar.default_sec_fetcher", blocked)
    monkeypatch.setattr("core.catalyst_calendar.default_fda_fetcher", blocked)
    monkeypatch.setattr("core.catalyst_calendar.default_ir_fetcher", blocked)
    snapshot = refresh_calendar_snapshot(
        tickers=["PLAB"],
        fetchers=_fetchers(),
        skill_dir=tmp_path,
        cache_path=tmp_path / "offline.json",
        as_of=AS_OF,
        persist=True,
    )
    assert snapshot["spend_usd"] == 0
    assert snapshot["read_only"] is True


def test_pillar4_label_falls_back_when_config_missing(tmp_path: Path) -> None:
    (tmp_path / "config").mkdir()
    assert load_pillar4_label(tmp_path) == PILLAR4_LABEL_FALLBACK
    labels = load_pillar_labels(tmp_path)
    assert labels["pillar_4"] == PILLAR4_LABEL_FALLBACK


def test_pillar4_label_reads_canonical_catalyst_tiers(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    payload = json.loads(json.dumps(load_catalyst_tiers_config()))
    payload["pillar4_inflection"]["name"] = "Canonical desk inflection"
    (config_dir / "catalyst_tiers.json").write_text(json.dumps(payload), encoding="utf-8")
    (config_dir / "four_pillars.json").write_text(
        json.dumps({"pillars": {"pillar_4": {"label": "Duplicate four pillars label"}}}),
        encoding="utf-8",
    )
    assert load_pillar4_label(tmp_path) == "Canonical desk inflection"
    assert load_pillar_labels(tmp_path)["pillar_4"] == "Canonical desk inflection"


def test_canonical_config_label_change_is_used_by_api_and_ui(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = tmp_path / "api_cache.json"
    edited = json.loads(json.dumps(load_catalyst_tiers_config()))
    edited["pillar4_inflection"]["name"] = "Desk override label"
    cfg = tmp_path / "edited_catalyst_tiers.json"
    cfg.write_text(json.dumps(edited), encoding="utf-8")
    monkeypatch.setenv("CATALYST_CALENDAR_CACHE_PATH", str(cache))
    monkeypatch.setenv("CATALYST_TIERS_CONFIG_PATH", str(cfg))
    from config import clear_env_cache

    clear_env_cache()
    clear_catalyst_tiers_cache()
    refresh_calendar_snapshot(
        tickers=["PLAB"],
        fetchers=_fetchers(),
        skill_dir=tmp_path,
        cache_path=cache,
        as_of=AS_OF,
    )
    client = _client()
    got = client.get("/api/catalyst-calendar")
    assert got.status_code == 200
    data = got.json()["data"]
    assert data["pillar_4_label"] == "Desk override label"
    assert data["pillar_labels"]["pillar_4"] == "Desk override label"
    skill = Path(__file__).resolve().parents[1]
    module = (skill / "webapp" / "static" / "modules" / "catalystCalendar.js").read_text(encoding="utf-8")
    panel = (skill / "webapp" / "static" / "panels" / "catalystCalendar.js").read_text(encoding="utf-8")
    assert "pillar_4_label" in module
    assert "Desk override label" not in module
    assert "/api/catalyst-calendar" in panel
    main_src = (skill / "webapp" / "main.py").read_text(encoding="utf-8")
    assert "app.include_router(catalyst_calendar_router)" in main_src
    assert "app.include_router(capital_flow_scanner_router)" in main_src
    assert "app.include_router(ready_bench_router)" in main_src


def _inflection_quarters(*, shrinking: bool = False) -> dict[str, Any]:
    if shrinking:
        quarters = [
            {
                "period_end": "2026-03-31",
                "revenue": 120.0,
                "gross_margin_pct": 36.0,
                "operating_margin_pct": 6.0,
                "net_income": -8.0,
            },
            {
                "period_end": "2026-06-30",
                "revenue": 110.0,
                "gross_margin_pct": 39.0,
                "operating_margin_pct": 8.5,
                "net_income": -5.0,
            },
            {
                "period_end": "2026-09-30",
                "revenue": 104.0,
                "gross_margin_pct": 42.0,
                "operating_margin_pct": 11.0,
                "net_income": -1.5,
            },
        ]
    else:
        quarters = [
            {
                "period_end": "2026-03-31",
                "revenue": 100.0,
                "gross_margin_pct": 36.0,
                "operating_margin_pct": 6.0,
                "net_income": -8.0,
            },
            {
                "period_end": "2026-06-30",
                "revenue": 106.0,
                "gross_margin_pct": 39.0,
                "operating_margin_pct": 8.5,
                "net_income": -5.0,
            },
            {
                "period_end": "2026-09-30",
                "revenue": 118.72,
                "gross_margin_pct": 42.0,
                "operating_margin_pct": 11.0,
                "net_income": -1.5,
            },
        ]
    return {"available": True, "quarters": quarters, "source": "test"}


def _inflection_fundamentals(**overrides: Any) -> dict[str, Any]:
    row = {
        "revenue_growth_latest": 12.0,
        "revenue_growth_prior": 6.0,
        "gross_margin_latest": 42.0,
        "gross_margin_prior": 38.0,
        "operating_margin_latest": 11.0,
        "operating_margin_prior": 8.0,
        "operating_income_latest": -2.0,
        "operating_income_prior": -6.0,
        "net_income_latest": -1.0,
        "net_income_prior": -4.0,
        "shares_yoy_pct": 1.5,
        "heavy_dilution": False,
        "quarterly_history": _inflection_quarters(),
    }
    row.update(overrides)
    return row


def test_pillar4_inflection_scoring_passes_with_tier2_catalyst() -> None:
    scored = score_pillar4_inflection(
        _inflection_fundamentals(),
        pending_events=[{"ticker": "PLAB", "tier": 2, "event_type": "earnings", "title": "Earnings"}],
    )
    assert scored["passed"] is True
    assert scored["checks"]["accelerating_revenue_growth"] is True
    assert scored["checks"]["margins_inflecting_up"] is True
    assert scored["checks"]["losses_narrowing"] is True
    assert scored["checks"]["tier_1_2_catalyst_pending"] is True
    assert scored["pillar_4_label"]
    assert scored["pillar"]["id"] == "business_about_to_inflect"


def test_pillar4_heavy_dilution_still_fails() -> None:
    scored = score_pillar4_inflection(
        _inflection_fundamentals(shares_yoy_pct=12.0, heavy_dilution=True),
        pending_events=[{"ticker": "KLIC", "tier": 1, "event_type": "pdufa", "title": "PDUFA"}],
    )
    assert scored["passed"] is False
    assert scored["instant_pass"] is True
    assert "heavy_dilution" in scored["fail_reasons"]
    assert scored["checks"]["heavy_dilution"] is True


def test_pillar4_shrinking_revenue_allowed_only_with_tier1() -> None:
    shrinking = _inflection_fundamentals(
        revenue_growth_latest=-3.0,
        revenue_growth_prior=-1.0,
        quarterly_history=_inflection_quarters(shrinking=True),
    )
    blocked = score_pillar4_inflection(
        shrinking,
        pending_events=[{"ticker": "PLAB", "tier": 2, "event_type": "earnings", "title": "Earnings"}],
    )
    assert blocked["passed"] is False
    assert "shrinking_revenue" in blocked["fail_reasons"]
    assert blocked["checks"]["shrinking_revenue"] is True
    assert blocked["checks"]["shrinking_revenue_allowed"] is False

    allowed = score_pillar4_inflection(
        shrinking,
        pending_events=[{"ticker": "KLIC", "tier": 1, "event_type": "phase_3", "title": "Phase 3 readout"}],
    )
    assert "shrinking_revenue" not in allowed["fail_reasons"]
    assert allowed["checks"]["shrinking_revenue_allowed"] is True
    assert allowed["checks"]["tier_1_catalyst_pending"] is True
    assert allowed["passed"] is True


def test_calendar_js_does_not_hardcode_pillar4_label() -> None:
    source = (Path(__file__).resolve().parents[1] / "webapp" / "static" / "modules" / "catalystCalendar.js").read_text(
        encoding="utf-8"
    )
    assert "Quality growth" not in source
    assert PILLAR4_LABEL_FALLBACK not in source
    assert "pillar_4_label" in source


def test_duplicate_four_pillars_config_is_absent() -> None:
    skill = Path(__file__).resolve().parents[1]
    assert not (skill / "config" / "four_pillars.json").exists()
    config_src = (skill / "config.py").read_text(encoding="utf-8")
    assert "get_four_pillars_config_path" not in config_src
    calendar_src = (skill / "core" / "catalyst_calendar.py").read_text(encoding="utf-8")
    assert "four_pillars.json" not in calendar_src
    assert "build_pillar_inflection" in calendar_src
